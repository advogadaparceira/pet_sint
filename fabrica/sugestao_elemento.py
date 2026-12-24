"""Sugestão de elemento para trecho sem elemento, validada pelo responsável (brief 037).

- Trecho marcado `sem_codigo` numa petição aprovada recebe uma sugestão da IA (tarefa
  `sugerir_elemento`, uma chamada por petição): liberar para o tipo de peça um elemento
  que já existe, criar um elemento novo (ficha completa, código reservado: o próximo
  livre da família, contando os pendentes) ou entrar numa sugestão já existente.
- Nada vale antes da validação do responsável, na página de revisão. As sugestões são
  eventos em `saida/elementos/sugestoes.jsonl`, só acrescentado.
- A cada validação, `saida/elementos/complemento.json` é refeito dos eventos (com cópia
  do anterior em `saida/elementos/.historico/`); `elementos.ler_catalogo_gravado` e
  `elementos.ler_mapa` somam o complemento ao catálogo v7 e ao mapa, que não mudam.
- Aprovar liga os trechos ao código: evento `elemento_atribuido` no banco e o nome do
  elemento no formulário de revisão, com a decisão do texto mantida.

Exceção declarada à regra de não sobrescrever em `saida/`: `complemento.json` é
regravado, como o `rodadas.json`, sempre com a cópia do anterior guardada antes.
"""

from __future__ import annotations

import datetime
import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import PurePosixPath

from pydantic import ValidationError

from fabrica import atualizacao, elementos, revisao_trechos, variantes
from fabrica.comum.api_claude import PEDIDOS, RESPOSTAS, ApiClaude
from fabrica.comum.arquivos import Arquivos
from fabrica.comum.formatos import (
    CatalogoElementos,
    ComplementoCatalogo,
    ElementoCatalogo,
    ElementoNovo,
    EventoExemplo,
    EventoSugestao,
    FichaEscolha,
    FichaSugerida,
    ItemSugestao,
    LiberacaoElemento,
    MapaTipo,
    Pedido,
    Resposta,
    RespostaSugestaoElemento,
)
from fabrica.estado import Servicos

__all__ = [
    "ErroSugestao",
    "Sugestao",
    "estados",
    "estimar_rodada",
    "ler_complemento",
    "reavaliar_gravadas",
    "sugerir_peticao",
    "sugerir_rodada",
    "validar",
]

SUGESTOES = "saida/elementos/sugestoes.jsonl"
COMPLEMENTO = elementos.COMPLEMENTO
INSTRUCAO = "instrucoes/sugerir_elemento.md"
TAREFA = "sugerir_elemento"
PASTA_BASE = "saida/base"
_ID = re.compile(r"^S(\d{4})$")
_TRECHO_PEDIDO = re.compile(r"^### Trecho sem elemento <!-- trecho: (\S+) -->$", re.MULTILINE)
DECISOES = ("aprovar", "recusar", "desfazer")


class ErroSugestao(Exception):
    """Pedido que não faz sentido: sugestão desconhecida, decisão inválida."""


# ---------------------------------------------------------------------------
# Estado das sugestões, a partir dos eventos
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class TrechoCoberto:
    rodada: str
    caso: str
    trecho: str


@dataclass
class Sugestao:
    id: str
    tipo_peca: str
    acao: str  # liberar_existente ou criar_novo
    codigo: str  # o existente, o reservado para o novo, ou vazio
    bloco: str
    ficha: FichaSugerida | None
    justificativa: str
    situacao: str = "pendente"  # pendente, aprovada ou recusada
    observacao: str = ""
    trechos: list[TrechoCoberto] = field(default_factory=list)
    validacoes: int = 0  # quantas vezes foi aprovada (eventos do banco não se repetem)
    aprovada_em: datetime.datetime | None = None  # brief 043: a data de cada liberação


def ler_eventos(arquivos: Arquivos) -> list[EventoSugestao]:
    return arquivos.ler_linhas(SUGESTOES, EventoSugestao)


def estados(arquivos: Arquivos) -> dict[str, Sugestao]:
    lidos: dict[str, Sugestao] = {}
    for e in ler_eventos(arquivos):
        if e.evento == "sugerida":
            lidos[e.id] = Sugestao(
                e.id, e.tipo_peca, e.acao, e.codigo, e.bloco, e.ficha, e.justificativa
            )
        s = lidos.get(e.id)
        if s is None:
            continue
        if e.evento in ("sugerida", "trecho_agrupado") and e.trecho and e.caso:
            coberto = TrechoCoberto(e.rodada, e.caso, e.trecho)
            if coberto not in s.trechos:
                s.trechos.append(coberto)
        elif e.evento == "aprovada":
            s.situacao, s.observacao = "aprovada", e.observacao
            s.validacoes += 1
            s.aprovada_em = e.data
        elif e.evento == "recusada":
            s.situacao, s.observacao = "recusada", e.observacao
        elif e.evento == "validacao_desfeita":
            s.situacao = "pendente"
            if e.codigo:
                s.codigo = e.codigo
    return lidos


def _proximo_id(arquivos: Arquivos) -> str:
    numeros = [int(m.group(1)) for e in ler_eventos(arquivos) if (m := _ID.match(e.id))]
    return f"S{max(numeros, default=0) + 1:04d}"


def _codigos_ocupados(arquivos: Arquivos, fora: str = "") -> set[str]:
    """Catálogo em uso, elementos novos aprovados e códigos reservados pelos pendentes."""
    ocupados = {e.codigo for e in elementos.ler_catalogo_gravado(arquivos).elementos}
    for s in estados(arquivos).values():
        if s.id != fora and s.acao == "criar_novo" and s.codigo and s.situacao != "recusada":
            ocupados.add(s.codigo)
    return ocupados


def proximo_codigo(arquivos: Arquivos, familia: str, fora: str = "") -> str:
    """O próximo número livre no fim da família (regra 7 do catálogo)."""
    numeros = [int(c[1:]) for c in _codigos_ocupados(arquivos, fora) if c[0] == familia]
    return f"{familia}{max(numeros, default=0) + 1:02d}"


# ---------------------------------------------------------------------------
# Complemento do catálogo
# ---------------------------------------------------------------------------


def ler_complemento(arquivos: Arquivos) -> ComplementoCatalogo:
    if not arquivos.existe(COMPLEMENTO):
        versao = elementos.ler_catalogo_gravado(arquivos).versao
        return ComplementoCatalogo(versao_catalogo=versao, liberacoes=[], elementos_novos=[])
    return arquivos.ler_json(COMPLEMENTO, ComplementoCatalogo)


def _elemento(codigo: str, ficha: FichaSugerida, id_: str) -> ElementoCatalogo:
    return ElementoCatalogo(
        codigo=codigo,
        nome=ficha.nome,
        familia=codigo[0],
        nivel=ficha.nivel,
        presenca=ficha.presenca,
        peso=ficha.peso,
        funcao=ficha.funcao,
        onde_aparece=ficha.onde_aparece,
        fundamento=ficha.fundamento,
        subelementos=ficha.subelementos,
        consequencia=ficha.consequencia,
        erros_comuns=ficha.erros_comuns,
        ordem_tipica=ficha.ordem_tipica,
        fontes=f"Sugestão {id_} da IA, aprovada pelo responsável (brief 037)",
        conferir=False,
    )


def _refazer_complemento(servicos: Servicos) -> None:
    arquivos = servicos.arquivos
    liberacoes: list[LiberacaoElemento] = []
    novos: list[ElementoNovo] = []
    for s in estados(arquivos).values():
        if s.situacao != "aprovada" or not s.codigo or s.aprovada_em is None:
            continue
        liberacoes.append(
            LiberacaoElemento.model_validate(
                {
                    "tipo": s.tipo_peca,
                    "bloco": s.bloco,
                    "codigo": s.codigo,
                    "sugestao": s.id,
                    "data": s.aprovada_em,
                }
            )
        )
        if s.acao == "criar_novo" and s.ficha is not None:
            origem = s.trechos[0] if s.trechos else None
            novos.append(
                ElementoNovo(
                    codigo=s.codigo,
                    elemento=_elemento(s.codigo, s.ficha, s.id),
                    sugestao=s.id,
                    origem=(
                        f"rodada {origem.rodada}, {origem.caso}, trecho {origem.trecho}"
                        if origem
                        else ""
                    ),
                    data=s.aprovada_em,
                )
            )
    versao = elementos.ler_catalogo_gravado(arquivos).versao
    complemento = ComplementoCatalogo(
        versao_catalogo=versao, liberacoes=liberacoes, elementos_novos=novos
    )
    if complemento == ler_complemento(arquivos):
        return  # brief 043: a validação repetida não regrava o que já está certo
    arquivos.regravar_complemento(complemento)


# ---------------------------------------------------------------------------
# O pedido à IA
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class TrechoSemElemento:
    rodada: str
    ficha: FichaEscolha
    bloco: revisao_trechos.Bloco
    titulo: str  # o título da seção onde está
    antes: str  # o trecho vizinho anterior, ou vazio
    depois: str  # o trecho vizinho seguinte, ou vazio


def _com_os_trocados(arquivos: Arquivos, trechos: Sequence[TrechoCoberto]) -> list[TrechoCoberto]:
    """Brief 043: os trechos cobertos e os que tomaram o lugar deles em versões novas."""
    novos = {
        (o.rodada, o.caso, o.trecho_antigo): o.trecho_novo
        for o in atualizacao.todas_as_origens(arquivos)
    }
    achados = list(trechos)
    for t in achados:  # a lista cresce com o trecho novo de cada troca
        novo = novos.get((t.rodada, t.caso, t.trecho))
        if novo is not None and (coberto := TrechoCoberto(t.rodada, t.caso, novo)) not in achados:
            achados.append(coberto)
    return achados


def _cobertos(arquivos: Arquivos) -> set[str]:
    vivas = [s for s in estados(arquivos).values() if s.situacao in ("pendente", "aprovada")]
    return {t.trecho for t in _com_os_trocados(arquivos, [t for s in vivas for t in s.trechos])}


def trechos_sem_sugestao(arquivos: Arquivos, rodada: str, caso: str) -> list[TrechoSemElemento]:
    """Os trechos sem elemento da versão mais nova da petição, sem sugestão viva."""
    banco = elementos.Banco(arquivos)
    ficha = atualizacao._ficha(arquivos, rodada, caso)
    versao, lista = atualizacao.blocos_atuais(arquivos, rodada, caso, banco)
    partes = elementos.ler_marcadores(versao.marcada)
    cobertos = _cobertos(arquivos)
    achados: list[TrechoSemElemento] = []
    for b in lista:
        if b.codigo != elementos.SEM_CODIGO or b.trecho in cobertos:
            continue
        i = b.parte - 1
        achados.append(
            TrechoSemElemento(
                rodada=rodada,
                ficha=ficha,
                bloco=b,
                titulo=partes[i].bloco_titulo,
                antes=partes[i - 1].texto if i > 0 and partes[i - 1].codigo else "",
                depois=partes[i + 1].texto if i + 1 < len(partes) else "",
            )
        )
    return achados


def _indice(catalogo: CatalogoElementos) -> list[str]:
    linhas = [f"## Índice do catálogo (versão {catalogo.versao} e elementos novos aprovados)", ""]
    for familia in sorted({e.familia for e in catalogo.elementos}):
        linhas += [
            f"### Família {familia}",
            "",
            "| Código | Elemento | Nível | Presença | Peso |",
            "|---|---|---|---|---|",
        ]
        linhas += [
            f"| {e.codigo} | {e.nome} | {e.nivel} | {e.presenca} | {e.peso} |"
            + (" [conferir]" if e.conferir else "")
            for e in catalogo.elementos
            if e.familia == familia
        ]
        linhas.append("")
    return linhas


def _nome(s: Sugestao, catalogo: CatalogoElementos) -> str:
    if s.acao == "criar_novo":
        return s.ficha.nome if s.ficha else "(sem ficha)"
    return next((e.nome for e in catalogo.elementos if e.codigo == s.codigo), s.codigo)


def _estrutura(tipo: str, mapa_tipo: MapaTipo, arquivos: Arquivos) -> str:
    catalogo = elementos.ler_catalogo_gravado(arquivos)
    linhas = _indice(catalogo)
    linhas += [f"## Mapa do tipo {tipo}", "", "| Bloco | Códigos |", "| --- | --- |"]
    linhas += [f"| `{b}` | {', '.join(c)} |" for b, c in mapa_tipo.blocos.items()]
    linhas += ["", f"Obrigatórios: {', '.join(mapa_tipo.obrigatorios)}", ""]
    do_tipo = [s for s in estados(arquivos).values() if s.tipo_peca == tipo]
    vivas = [s for s in do_tipo if s.situacao != "recusada"]
    linhas += ["## Sugestões já existentes deste tipo de peça (pendentes e aprovadas)", ""]
    for s in vivas:
        linhas.append(
            f"- {s.id} ({s.situacao}): {s.acao}, {s.codigo or 'sem código'} — "
            f"{_nome(s, catalogo)}; bloco {s.bloco}; "
            f"função: {s.ficha.funcao if s.ficha else '(ver a ficha do código)'}; "
            f"trechos: {', '.join(t.trecho for t in s.trechos)}"
        )
    if not vivas:
        linhas.append("(nenhuma)")
    recusadas = [s for s in do_tipo if s.situacao == "recusada"]
    linhas += ["", "## Sugestões recusadas pelo revisor", ""]
    for s in recusadas:
        linhas.append(
            f"- {s.id}: {s.acao}, {s.codigo or 'sem código'} — {_nome(s, catalogo)}; "
            f"trechos: {', '.join(t.trecho for t in s.trechos)}; "
            f"observação do revisor: {s.observacao or '(nenhuma)'}"
        )
    if not recusadas:
        linhas.append("(nenhuma)")
    return "\n".join(linhas) + "\n"


def _conteudo(trechos: Sequence[TrechoSemElemento]) -> str:
    linhas = ["## Trechos sem elemento", ""]
    for t in trechos:
        linhas += [
            f"### Trecho sem elemento <!-- trecho: {t.bloco.trecho} -->",
            "",
            f"Seção: {t.titulo or '(sem título)'}",
            "",
            t.bloco.texto,
            "",
            "Trecho anterior:",
            "",
            t.antes or "(nenhum)",
            "",
            "Trecho seguinte:",
            "",
            t.depois or "(nenhum)",
            "",
        ]
    return "\n".join(linhas)


def _caminho_do_pedido(
    api: ApiClaude, arquivos: Arquivos, rodada: str, caso: str, partes: dict[str, str]
) -> str:
    """O pedido desta vez: o último, se ainda não deu resultado nem falhou; senão um novo.

    Brief 043: falhou é ter as duas respostas fora do formato; o segundo pedido gravado e
    sem resposta é retomado. O pedido feito para outros trechos dá lugar a um novo."""
    peca = f"{rodada}_{caso}_sugestao"
    feitos = sorted(
        (int(m.group(1)), c)
        for c in arquivos.listar(PEDIDOS, f"{peca}_v*_{TAREFA}_t1.json")
        if (m := re.search(r"_v(\d+)_", PurePosixPath(c).name))
    )
    usados = {e.pedido for e in ler_eventos(arquivos)}
    if feitos:
        numero, caminho = feitos[-1]
        nome = PurePosixPath(caminho).stem
        t2 = f"{PEDIDOS}/{nome[: -len('_t1')]}_t2.json"
        gravadas = arquivos.ler_json(caminho, Pedido).partes
        pedidos = _TRECHO_PEDIDO.findall(next(p.texto for p in gravadas if p.nome == "conteudo"))
        mesmos = pedidos == _TRECHO_PEDIDO.findall(partes["conteudo"])
        if mesmos and nome not in usados and not variantes.respondido(arquivos, t2):
            return caminho
        versao = numero + 1
    else:
        versao = 1
    return api.gravar_pedido(rodada, peca, versao, TAREFA, partes, RespostaSugestaoElemento)


def _id_da_mesma(item: ItemSugestao) -> str:
    """Com `mesma_sugestao`, o id (S + 4 dígitos) do campo `sugestao` ou do `codigo`.

    Correção do 037, decidida pelo responsável: vale o campo que tiver o padrão. Vazio se
    nenhum tiver ou se os dois tiverem ids diferentes (fora do formato).
    """
    ids = {c for c in (item.sugestao, item.codigo) if _ID.match(c)}
    return ids.pop() if len(ids) == 1 else ""


def _aceita(
    resposta: RespostaSugestaoElemento,
    pedidos: set[str],
    mapa_tipo: MapaTipo,
    tipo: str,
    arquivos: Arquivos,
) -> bool:
    itens = resposta.sugestoes_de_elemento
    if sorted(i.trecho for i in itens) != sorted(pedidos):
        return False
    vivas = {s.id for s in estados(arquivos).values() if s.situacao != "recusada"}
    vivas_do_tipo = {
        s.id for s in estados(arquivos).values() if s.id in vivas and s.tipo_peca == tipo
    }
    for i in itens:
        if i.acao == "mesma_sugestao":
            if _id_da_mesma(i) not in vivas_do_tipo:
                return False
            continue
        if i.bloco not in mapa_tipo.blocos:
            return False
        if i.acao == "liberar_existente" and not i.codigo:
            return False
        if i.acao == "criar_novo" and i.ficha is None:
            return False
    return True


def _pedir(
    api: ApiClaude,
    arquivos: Arquivos,
    caminho: str,
    aceita: Callable[[RespostaSugestaoElemento], bool],
) -> tuple[RespostaSugestaoElemento | None, str, str]:
    """(resposta, porquê da falta, nome do pedido que respondeu)."""
    for tentativa in (1, 2):
        situacao = api.coletar(caminho)
        if situacao in ("pausa", "corte"):
            raise revisao_trechos.Parada(situacao)
        if situacao == "recusa":
            return None, "a IA recusou o pedido", ""
        nome = PurePosixPath(caminho).stem
        if situacao == "ok":
            conteudo = arquivos.ler_json(f"{RESPOSTAS}/{nome}.json", Resposta).conteudo
            try:
                lida = RespostaSugestaoElemento.model_validate_json(conteudo)
            except ValidationError:
                lida = None
            if lida is not None and aceita(lida):
                return lida, "", nome
        if tentativa == 1:
            caminho = api.gravar_pedido_igual(caminho)
    return None, "resposta fora do formato duas vezes", ""


def _evento(
    servicos: Servicos,
    id_: str,
    evento: str,
    rodada: str,
    caso: str | None,
    trecho: str | None,
    s: Sugestao | ItemSugestao,
    tipo_peca: str,
    acao: str,
    codigo: str,
    justificativa: str,
    observacao: str = "",
    pedido: str = "",
) -> None:
    servicos.arquivos.acrescentar_linha(
        SUGESTOES,
        EventoSugestao.model_validate(
            {
                "id": id_,
                "evento": evento,
                "data": servicos.relogio(),
                "rodada": rodada,
                "caso": caso,
                "trecho": trecho,
                "tipo_peca": tipo_peca,
                "acao": acao,
                "codigo": codigo,
                "bloco": s.bloco,
                "ficha": s.ficha.model_dump() if s.ficha else None,
                "justificativa": justificativa,
                "observacao": observacao,
                "pedido": pedido,
            }
        ),
    )


def _registrar_resposta(
    servicos: Servicos,
    trechos: Sequence[TrechoSemElemento],
    resposta: RespostaSugestaoElemento,
    pedido: str,
) -> list[str]:
    arquivos = servicos.arquivos
    catalogo = elementos.ler_catalogo_gravado(arquivos)
    por_codigo = {e.codigo: e for e in catalogo.elementos}
    por_trecho = {t.bloco.trecho: t for t in trechos}
    ids: list[str] = []
    for item in resposta.sugestoes_de_elemento:
        t = por_trecho[item.trecho]
        tipo, caso = t.ficha.tipo, t.ficha.id
        if item.acao == "mesma_sugestao":
            s = estados(arquivos)[_id_da_mesma(item)]
            _evento(
                servicos, s.id, "trecho_agrupado", t.rodada, caso, item.trecho, s,
                s.tipo_peca, s.acao, s.codigo, item.justificativa, pedido=pedido,
            )  # fmt: skip
            if s.situacao == "aprovada":  # brief 043: já vale para o trecho novo
                _ligar(estados(arquivos)[s.id], servicos, ligar=True)
            ids.append(s.id)
            continue
        acao, codigo, justificativa = item.acao, item.codigo, item.justificativa
        if acao == "liberar_existente":
            elemento = por_codigo.get(codigo)
            porque = (
                "não está no catálogo"
                if elemento is None
                else "tem a marca [conferir] no catálogo"
                if elemento.conferir
                else ""
            )
            if porque:  # recusado pelo programa: vira criar_novo, sem ficha
                justificativa = (
                    f"Recusada pelo programa: a IA sugeriu liberar {codigo}, que {porque}. "
                    f"Justificativa da IA: {item.justificativa}"
                )
                acao, codigo = "criar_novo", ""
        elif item.ficha is not None:
            codigo = proximo_codigo(arquivos, item.ficha.familia)
        id_ = _proximo_id(arquivos)
        _evento(
            servicos, id_, "sugerida", t.rodada, caso, item.trecho, item, tipo, acao,
            codigo, justificativa, pedido=pedido,
        )  # fmt: skip
        ids.append(id_)
    return ids


@dataclass
class Feita:
    sugestoes: list[str] = field(default_factory=list)
    sem_sugestao: list[tuple[str, str]] = field(default_factory=list)  # trecho, porquê


def _ler_resposta(arquivos: Arquivos, nome: str) -> RespostaSugestaoElemento | None:
    """A resposta gravada do pedido, se chegou no formato do esquema."""
    caminho = f"{RESPOSTAS}/{nome}.json"
    if not arquivos.existe(caminho):
        return None
    gravada = arquivos.ler_json(caminho, Resposta)
    if gravada.situacao != "ok":
        return None
    try:
        return RespostaSugestaoElemento.model_validate_json(gravada.conteudo)
    except ValidationError:
        return None


def reavaliar_gravadas(rodada: str, caso: str, servicos: Servicos) -> Feita:
    """Relê, pela regra atual, as respostas já gravadas que foram recusadas como fora do
    formato, antes de qualquer pedido novo (correção do 037). Não chama a API.

    Só entram as versões de pedido de que nenhuma tentativa foi usada; a primeira
    resposta que vale (versão e tentativa em ordem) é registrada, com o nome do pedido.
    """
    arquivos = servicos.arquivos
    feita = Feita()
    trechos = trechos_sem_sugestao(arquivos, rodada, caso)
    if not trechos:
        return feita
    tipo = trechos[0].ficha.tipo
    mapa_tipo = elementos.mapa_do_tipo(elementos.ler_mapa(arquivos), tipo)
    pedidos = {t.bloco.trecho for t in trechos}
    usados = {e.pedido for e in ler_eventos(arquivos)}
    versoes: dict[int, list[tuple[int, str]]] = {}
    for c in arquivos.listar(PEDIDOS, f"{rodada}_{caso}_sugestao_v*_{TAREFA}_t*.json"):
        nome = PurePosixPath(c).stem
        if m := re.search(r"_v(\d+)_.*_t(\d+)$", nome):
            versoes.setdefault(int(m.group(1)), []).append((int(m.group(2)), nome))
    for _, tentativas in sorted(versoes.items()):
        if any(nome in usados for _, nome in tentativas):
            continue
        for _, nome in sorted(tentativas):
            lida = _ler_resposta(arquivos, nome)
            if lida is not None and _aceita(lida, pedidos, mapa_tipo, tipo, arquivos):
                feita.sugestoes = _registrar_resposta(servicos, trechos, lida, nome)
                return feita
    return feita


def _partes(
    ficha: FichaEscolha, mapa_tipo: MapaTipo, conteudo: str, arquivos: Arquivos
) -> dict[str, str]:
    return {
        "instrucoes": arquivos.ler_texto(INSTRUCAO),
        "estrutura": _estrutura(ficha.tipo, mapa_tipo, arquivos),
        "ficha": (
            f"tipo: {ficha.tipo} ({ficha.rotulo})\nmatéria: {ficha.materia}\n"
            f"tese: {ficha.tese}\nrito: {ficha.rito}\n"
        ),
        "conteudo": conteudo,
    }


def custo_de_sugerir(ficha: FichaEscolha, conteudo: str, servicos: Servicos) -> int:
    """O custo pessimista de uma petição, com o segundo pedido (brief 043)."""
    arquivos = servicos.arquivos
    mapa_tipo = elementos.mapa_do_tipo(elementos.ler_mapa(arquivos), ficha.tipo)
    partes = _partes(ficha, mapa_tipo, conteudo, arquivos)
    uma = atualizacao.custo_previsto(servicos, TAREFA, partes, RespostaSugestaoElemento)
    return atualizacao.TENTATIVAS * uma


def sugerir_peticao(rodada: str, caso: str, servicos: Servicos) -> Feita:
    """Uma chamada para os trechos sem elemento (e sem sugestão viva) da petição."""
    arquivos = servicos.arquivos
    feita = reavaliar_gravadas(rodada, caso, servicos)
    trechos = trechos_sem_sugestao(arquivos, rodada, caso)
    if not trechos:
        return feita
    api = servicos.api_claude
    if api is None:
        raise ErroSugestao("falta a chave da API (variável ANTHROPIC_API_KEY)")
    ficha = trechos[0].ficha
    mapa_tipo = elementos.mapa_do_tipo(elementos.ler_mapa(arquivos), ficha.tipo)
    partes = _partes(ficha, mapa_tipo, _conteudo(trechos), arquivos)
    caminho = _caminho_do_pedido(api, arquivos, rodada, caso, partes)
    pedidos = {t.bloco.trecho for t in trechos}
    resposta, porque, nome = _pedir(
        api,
        arquivos,
        caminho,
        lambda r: _aceita(r, pedidos, mapa_tipo, ficha.tipo, arquivos),
    )
    if resposta is None:
        feita.sem_sugestao = [(t, porque) for t in sorted(pedidos)]
        return feita
    feita.sugestoes += _registrar_resposta(servicos, trechos, resposta, nome)
    return feita


def _peticoes_da_rodada(arquivos: Arquivos, rodada: str) -> list[str]:
    return [
        caso for r, ficha in atualizacao.peticoes(arquivos) if r == rodada for caso in [ficha.id]
    ]


def estimar_rodada(rodada: str, servicos: Servicos) -> tuple[int, int]:
    """(chamadas, custo em milionésimos de centavo), sem chamar a API."""
    arquivos = servicos.arquivos
    chamadas = custo = 0
    for caso in _peticoes_da_rodada(arquivos, rodada):
        trechos = trechos_sem_sugestao(arquivos, rodada, caso)
        if not trechos:
            continue
        chamadas += atualizacao.TENTATIVAS
        custo += custo_de_sugerir(trechos[0].ficha, _conteudo(trechos), servicos)
    return chamadas, custo


def sugerir_rodada(
    rodada: str,
    servicos: Servicos,
    confirmar: Callable[[int, int], bool] = lambda chamadas, custo: True,
    avisar: Callable[[str], None] = lambda linha: None,
) -> Feita | None:
    """`elementos --sugerir`: as petições aprovadas da rodada que ainda precisam.

    Devolve None se o responsável não confirmar a estimativa.
    """
    revisao_trechos._rodada(rodada)
    arquivos = servicos.arquivos
    if not _peticoes_da_rodada(arquivos, rodada):
        raise ErroSugestao(f"a rodada {rodada} não tem petição aprovada")
    total = Feita()

    def somar(caso: str, feita: Feita) -> None:
        total.sugestoes += feita.sugestoes
        total.sem_sugestao += feita.sem_sugestao
        for id_ in dict.fromkeys(feita.sugestoes):
            avisar(f"{caso}: sugestão {id_}")
        for trecho, porque in feita.sem_sugestao:
            avisar(f"{caso}: {trecho} sem sugestão ({porque})")

    # Correção do 037: as respostas já gravadas, pela regra atual, antes da estimativa.
    for caso in _peticoes_da_rodada(arquivos, rodada):
        somar(caso, reavaliar_gravadas(rodada, caso, servicos))
    chamadas, custo = estimar_rodada(rodada, servicos)
    if chamadas == 0:
        return total
    if not confirmar(chamadas, custo):
        return None if not total.sugestoes else total
    for caso in _peticoes_da_rodada(arquivos, rodada):
        somar(caso, sugerir_peticao(rodada, caso, servicos))
    return total


# ---------------------------------------------------------------------------
# Validação pelo responsável
# ---------------------------------------------------------------------------


def _ligar(s: Sugestao, servicos: Servicos, ligar: bool) -> None:
    """Liga (ou desliga) os trechos cobertos ao código: banco e formulário.

    Brief 043: pode ser repetido; só grava o que falta, e só desliga o trecho que foi esta
    sugestão que ligou."""
    arquivos = servicos.arquivos
    banco = elementos.Banco(arquivos)
    catalogo = elementos.ler_catalogo_gravado(arquivos)
    por_peticao: dict[tuple[str, str], dict[str, str]] = {}
    for t in _com_os_trocados(arquivos, s.trechos):
        atual = banco.atribuicao(t.trecho)
        desta = atual is not None and atual.motivo.startswith(f"sugestão {s.id},")
        ligado = atual is not None and atual.evento == "elemento_atribuido"
        if ligar or (ligado and desta):
            banco.registrar(
                EventoExemplo(
                    exemplo=t.trecho,
                    evento="elemento_atribuido" if ligar else "atribuicao_desfeita",
                    rodada=t.rodada,
                    caso=t.caso,
                    versao=None,
                    motivo=f"sugestão {s.id}, validação {s.validacoes}",
                    novo_exemplo=None,
                    item=s.codigo if ligar else None,
                    quando=servicos.relogio(),
                )
            )
        codigo = banco.codigo_de(t.trecho)
        por_peticao.setdefault((t.rodada, t.caso), {})[t.trecho] = codigo
    for (rodada, caso), codigos in por_peticao.items():
        revisao_trechos.renomear_trechos(arquivos, rodada, caso, codigos, catalogo)


def _completar(s: Sugestao, servicos: Servicos) -> None:
    """Brief 043: o que a situação da sugestão manda gravar, se ainda falta: o complemento
    do catálogo, os trechos ligados (ou desligados) e o título deles no formulário."""
    _refazer_complemento(servicos)
    _ligar(s, servicos, ligar=s.situacao == "aprovada")


def validar(id_: str, decisao: str, observacao: str, servicos: Servicos) -> Sugestao:
    """Aprovar, recusar ou desfazer a validação. Repetir a mesma decisão não muda nada, ou
    completa o que uma interrupção deixou pela metade (brief 043)."""
    if decisao not in DECISOES:
        raise ErroSugestao(f"decisão {decisao!r}: aprovar, recusar ou desfazer")
    arquivos = servicos.arquivos
    s = estados(arquivos).get(id_)
    if s is None:
        raise ErroSugestao(f"sugestão {id_!r} desconhecida")
    observacao = observacao.strip()
    primeiro = s.trechos[0] if s.trechos else TrechoCoberto("", "", "")

    def gravar(evento: str, codigo: str = "") -> None:
        _evento(
            servicos, s.id, evento, primeiro.rodada, primeiro.caso or None, None, s,
            s.tipo_peca, s.acao, codigo, s.justificativa, observacao=observacao,
        )  # fmt: skip

    if decisao == "aprovar":
        if s.situacao == "aprovada":
            _completar(s, servicos)
            return s
        if s.acao == "criar_novo" and (s.ficha is None or not s.codigo):
            raise ErroSugestao(
                f"{s.id}: a IA não escreveu a ficha do elemento novo; recuse para que ela "
                "sugira de novo"
            )
        gravar("aprovada")
    elif decisao == "recusar":
        if s.situacao == "recusada":
            _completar(s, servicos)
            return s
        gravar("recusada")
    else:  # desfazer
        if s.situacao == "pendente":
            _completar(s, servicos)
            return s
        codigo = ""
        if s.situacao == "recusada" and s.acao == "criar_novo" and s.codigo and s.ficha:
            # O código ficou vago na recusa; se outro o tomou, reserva o próximo livre.
            if s.codigo in _codigos_ocupados(arquivos, fora=s.id):
                codigo = proximo_codigo(arquivos, s.ficha.familia, fora=s.id)
        gravar("validacao_desfeita", codigo)
    validada = estados(arquivos)[s.id]
    _completar(validada, servicos)
    return validada
