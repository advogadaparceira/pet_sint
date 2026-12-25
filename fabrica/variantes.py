"""Variantes de elemento, com exemplos de cada uma na base (brief 038).

- Um elemento do catálogo pode ter variantes: tipos diferentes da mesma parte da
  petição. A variante é uma marca dentro do elemento; o código do catálogo não muda.
  As aprovadas pelo responsável estão em `dados/elementos/variantes_aprovadas.json`;
  as propostas pela IA e validadas na página, em `saida/elementos/variantes.jsonl`
  (só acrescentado). O programa usa as duas.
- Toda parte de elemento com variantes tem exatamente uma: a do marcador
  (`<!-- elemento: C04 | variante: C04-especiais -->`) ou, nas partes já escritas, a da
  classificação (`variante_atribuida`) ou da troca na página
  (`variante_corrigida_pelo_responsavel`), eventos do banco.
- Cobertura: para cada variante, cada tipo de peça em que o elemento aparece precisa
  de pelo menos uma petição aprovada com ela. A escolha da variante pedida a cada caso
  segue essa conta; `base --cobrir-variantes` monta os casos que faltam.
"""

from __future__ import annotations

import itertools
import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from pathlib import PurePosixPath

from pydantic import BaseModel, ValidationError

from fabrica import atualizacao, elementos, revisao_trechos
from fabrica.comum.api_claude import PEDIDOS, RESPOSTAS, ApiClaude, nome_do_pedido
from fabrica.comum.arquivos import Arquivos
from fabrica.comum.formatos import (
    ConfigVariantes,
    EventoExemplo,
    EventoVariante,
    FichaEscolha,
    MapaTipo,
    Pedido,
    Resposta,
    RespostaClassificacaoVariante,
    RespostaPropostaVariantes,
    VarianteElemento,
    VariantePedida,
    VariantesAprovadas,
)
from fabrica.conferencia import citacoes
from fabrica.estado import Servicos

__all__ = [
    "ErroVariantes",
    "LinhaCobertura",
    "Proposta",
    "classificar_rodada",
    "cobertura",
    "cobertura_em_markdown",
    "escolher",
    "estados",
    "ids",
    "ler_aprovadas",
    "nome_da_variante",
    "pedir",
    "propor_pendentes",
    "que_existe",
    "todas",
    "trocar",
    "validar",
]

DADOS = "dados/elementos/variantes_aprovadas.json"
EVENTOS = "saida/elementos/variantes.jsonl"
INSTRUCAO_CLASSIFICAR = "instrucoes/classificar_variante.md"
INSTRUCAO_PROPOR = "instrucoes/propor_variantes.md"
TAREFA_CLASSIFICAR = "classificar_variante"
TAREFA_PROPOR = "propor_variantes"
_ID = re.compile(r"^V(\d{4})$")
_ID_VARIANTE = re.compile(r"^[CDEGHIJK]\d{2}-[a-z0-9]+$")
# Brief 043: a resposta da classificação quando nenhuma variante descreve o texto. Não é
# variante: não vale no marcador, não entra na cobertura nem em `variantes_aprovadas.json`.
NENHUMA = "nenhuma_destas"
DECISOES = ("aprovar", "recusar", "desfazer")


class ErroVariantes(Exception):
    """Pedido que não faz sentido: variante desconhecida, decisão inválida."""


# ---------------------------------------------------------------------------
# As variantes: do arquivo de dados e as aprovadas na página
# ---------------------------------------------------------------------------


def ler_aprovadas(arquivos: Arquivos) -> VariantesAprovadas:
    return arquivos.ler_json(DADOS, VariantesAprovadas)


def ler_eventos(arquivos: Arquivos) -> list[EventoVariante]:
    return arquivos.ler_linhas(EVENTOS, EventoVariante)


@dataclass
class Proposta:
    id: str
    codigo: str
    tipos: str
    rodada: str
    caso: str | None
    trecho: str | None
    situacao: str = "pedida"  # pedida, pendente (proposta feita), aprovada ou recusada
    variantes: list[VarianteElemento] = field(default_factory=list)
    observacao: str = ""
    pedido: str = ""


def estados(arquivos: Arquivos) -> dict[str, Proposta]:
    lidas: dict[str, Proposta] = {}
    for e in ler_eventos(arquivos):
        if e.evento == "pedida":
            lidas[e.id] = Proposta(e.id, e.codigo, e.tipos, e.rodada, e.caso, e.trecho)
            continue
        p = lidas.get(e.id)
        if p is None:
            continue
        if e.evento == "proposta":
            p.situacao, p.variantes, p.pedido = "pendente", list(e.variantes), e.pedido
        elif e.evento == "aprovada":
            p.situacao, p.observacao = "aprovada", e.observacao
        elif e.evento == "recusada":
            p.situacao, p.observacao = "recusada", e.observacao
        elif e.evento == "validacao_desfeita":
            p.situacao = "pendente"
    return lidas


def todas(arquivos: Arquivos) -> dict[str, list[VarianteElemento]]:
    """Código → variantes, na ordem: as do arquivo de dados, depois as aprovadas na página."""
    por_codigo: dict[str, list[VarianteElemento]] = {}
    vistas: set[str] = set()
    aprovadas = [
        v for p in estados(arquivos).values() if p.situacao == "aprovada" for v in p.variantes
    ]
    for v in [*ler_aprovadas(arquivos).variantes, *aprovadas]:
        if v.id not in vistas:
            vistas.add(v.id)
            por_codigo.setdefault(v.codigo, []).append(v)
    return por_codigo


def ids(arquivos: Arquivos) -> dict[str, list[str]]:
    return {codigo: [v.id for v in lista] for codigo, lista in todas(arquivos).items()}


def que_existe(
    por_codigo: Mapping[str, Sequence[VarianteElemento]], codigo: str, variante: str | None
) -> str | None:
    """Brief 043: a variante, se ainda existe para o elemento; a de uma aprovação desfeita
    volta a "sem variante"."""
    return variante if variante in [v.id for v in por_codigo.get(codigo, [])] else None


def nome_da_variante(arquivos: Arquivos, variante: str | None) -> str:
    if variante is None:
        return ""
    lista = [v for vs in todas(arquivos).values() for v in vs]
    return next((v.nome for v in lista if v.id == variante), variante)


# ---------------------------------------------------------------------------
# Contagem, cobertura e escolha
# ---------------------------------------------------------------------------


def contagem(arquivos: Arquivos) -> dict[tuple[str, str, str], int]:
    """(código, variante, tipo de peça) → quantas petições aprovadas têm a combinação."""
    banco = elementos.Banco(arquivos)
    com: dict[tuple[str, str, str], set[tuple[str, str]]] = {}
    for rodada, ficha in atualizacao.peticoes(arquivos):
        _, lista = atualizacao.blocos_atuais(arquivos, rodada, ficha.id, banco)
        for b in lista:
            if b.variante is not None:
                com.setdefault((b.codigo, b.variante, ficha.tipo), set()).add((rodada, ficha.id))
    return {chave: len(peticoes) for chave, peticoes in com.items()}


@dataclass(frozen=True)
class LinhaCobertura:
    codigo: str
    variante: str
    nome: str
    tipo: str
    quantas: int

    @property
    def falta(self) -> bool:
        return self.quantas == 0


def cobertura(arquivos: Arquivos) -> list[LinhaCobertura]:
    """Cada variante, em cada tipo de peça em que o elemento aparece, com a contagem."""
    conta = contagem(arquivos)
    por_codigo = todas(arquivos)
    linhas: list[LinhaCobertura] = []
    for mapa_tipo in elementos.ler_mapa(arquivos).tipos:
        for codigo in elementos.codigos_dos_blocos(mapa_tipo):
            for v in por_codigo.get(codigo, []):
                linhas.append(
                    LinhaCobertura(
                        codigo,
                        v.id,
                        v.nome,
                        mapa_tipo.tipo,
                        conta.get((codigo, v.id, mapa_tipo.tipo), 0),
                    )
                )
    return sorted(linhas, key=lambda li: (li.codigo, li.tipo))


def cobertura_em_markdown(linhas: Sequence[LinhaCobertura]) -> list[str]:
    saida = ["## Cobertura das variantes", ""]
    if not linhas:
        return [*saida, "Nenhum elemento com variantes.", ""]
    saida += [
        "| Elemento | Variante | Tipo de peça | Petições aprovadas |",
        "| --- | --- | --- | --- |",
    ]
    saida += [
        f"| {li.codigo} | {li.nome} | {li.tipo} | "
        f"{'0 — falta exemplo' if li.falta else li.quantas} |"
        for li in linhas
    ]
    return [*saida, ""]


def escolher(
    arquivos: Arquivos, tipo: str, mapa_tipo: MapaTipo, forcadas: Mapping[str, str]
) -> list[VariantePedida]:
    """A variante pedida a um caso, para cada elemento com variantes do tipo: a que ainda
    não tem petição aprovada no tipo (a primeira pela ordem); se todas têm, a que tem
    menos; no empate, a primeira. `forcadas`: código → variante (casos de cobertura)."""
    por_codigo = todas(arquivos)
    conta = contagem(arquivos)
    pedidas: list[VariantePedida] = []
    for codigo in elementos.codigos_dos_blocos(mapa_tipo):
        lista = por_codigo.get(codigo, [])
        if not lista:
            continue
        escolhida = next((v for v in lista if v.id == forcadas.get(codigo)), None)
        if escolhida is None:
            escolhida = min(lista, key=lambda v: conta.get((codigo, v.id, tipo), 0))
        pedidas.append(
            VariantePedida(
                codigo=codigo,
                variante=escolhida.id,
                nome=escolhida.nome,
                descricao=escolhida.descricao,
            )
        )
    return pedidas


# ---------------------------------------------------------------------------
# Pedido à API, com a regra da resposta fora do formato
# ---------------------------------------------------------------------------


def _pedir[M: BaseModel](
    api: ApiClaude,
    arquivos: Arquivos,
    caminho: str,
    modelo: type[M],
    aceita: Callable[[M], bool],
) -> tuple[M | None, str, str]:
    """(resposta, porquê da falta, nome do pedido que respondeu): t1 e um t2 igual."""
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
                lida = modelo.model_validate_json(conteudo)
            except ValidationError:
                lida = None
            if lida is not None and aceita(lida):
                return lida, "", nome
        if tentativa == 1:
            caminho = api.gravar_pedido_igual(caminho)
    return None, "resposta fora do formato duas vezes", ""


# ---------------------------------------------------------------------------
# Classificação das partes já escritas (seção 4)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ParteSemVariante:
    rodada: str
    ficha: FichaEscolha
    bloco: revisao_trechos.Bloco
    serie: int = 1  # brief 043: o pedido desta lista de variantes e deste texto

    @property
    def peca(self) -> str:
        sufixo = f"_n{self.serie}" if self.serie > 1 else ""
        return f"{self.rodada}_{self.ficha.id}_variante_p{self.bloco.parte}{sufixo}"


def _do_pedido(p: ParteSemVariante, arquivos: Arquivos) -> ParteSemVariante | None:
    """A parte com a série do pedido dela; None se os dois pedidos iguais já tiveram
    resposta e nenhuma valeu (fica para o responsável, na página).

    Brief 043: o pedido sem resposta não conta como falha, e é retomado; o pedido feito
    com outra lista de variantes, ou sobre outro texto, dá lugar a um novo.
    """
    partes = _partes_da_classificacao(p, arquivos)
    for serie in itertools.count(1):
        desta = replace(p, serie=serie)
        caminhos = [
            f"{PEDIDOS}/{nome_do_pedido(desta.peca, None, TAREFA_CLASSIFICAR, t)}.json"
            for t in (1, 2)
        ]
        if not arquivos.existe(caminhos[0]):
            return desta
        gravadas = {q.nome: q.texto for q in arquivos.ler_json(caminhos[0], Pedido).partes}
        if all(gravadas.get(nome) == partes[nome] for nome in ("estrutura", "conteudo")):
            return None if respondido(arquivos, caminhos[1]) else desta
    raise AssertionError("inalcançável")


def respondido(arquivos: Arquivos, caminho_do_pedido: str) -> bool:
    return arquivos.existe(f"{RESPOSTAS}/{PurePosixPath(caminho_do_pedido).name}")


def _oferecidas(ids_: Iterable[str]) -> str:
    return ", ".join(sorted(ids_))


def _sem_variante(arquivos: Arquivos, rodada: str) -> list[ParteSemVariante]:
    """As partes de elemento com variantes, sem variante, das petições da rodada; sem as
    que já tiveram os dois pedidos recusados (ficam para o responsável, na página)."""
    banco = elementos.Banco(arquivos)
    com_variantes = todas(arquivos)
    nenhuma = banco.nenhuma_variante()  # brief 043
    achadas: list[ParteSemVariante] = []
    vistos: set[str] = set()
    for r, ficha in atualizacao.peticoes(arquivos):
        if r != rodada:
            continue
        _, lista = atualizacao.blocos_atuais(arquivos, rodada, ficha.id, banco)
        for b in lista:
            if b.codigo not in com_variantes or b.variante is not None or b.trecho in vistos:
                continue
            vistos.add(b.trecho)
            dita = nenhuma.get(b.trecho)
            if dita is not None and dita.item == _oferecidas(v.id for v in com_variantes[b.codigo]):
                continue  # nenhuma serviu, e as variantes ainda são as mesmas
            parte = _do_pedido(ParteSemVariante(rodada, ficha, b), arquivos)
            if parte is not None:
                achadas.append(parte)
    return achadas


def _partes_da_classificacao(p: ParteSemVariante, arquivos: Arquivos) -> dict[str, str]:
    catalogo = elementos.ler_catalogo_gravado(arquivos)
    estrutura = elementos.ficha_do_elemento(
        p.bloco.codigo, catalogo, citacoes.normas(arquivos)
    ).rstrip("\n")
    lista = todas(arquivos).get(p.bloco.codigo, [])
    return {
        "instrucoes": arquivos.ler_texto(INSTRUCAO_CLASSIFICAR),
        "estrutura": "\n".join(
            [estrutura, "", *elementos.variantes_em_markdown(p.bloco.codigo, lista)]
        ),
        "ficha": (
            f"tipo: {p.ficha.tipo} ({p.ficha.rotulo})\nmatéria: {p.ficha.materia}\n"
            f"tese: {p.ficha.tese}\npedidos: {'; '.join(p.ficha.pedidos)}\n"
        ),
        "conteudo": f"## Parte da petição {p.ficha.id}\n\n{p.bloco.texto}\n",
    }


@dataclass
class Classificadas:
    atribuidas: list[tuple[str, str]] = field(default_factory=list)  # trecho, variante
    sem_variante: list[tuple[str, str]] = field(default_factory=list)  # trecho, porquê


def classificar_rodada(
    rodada: str,
    servicos: Servicos,
    confirmar: Callable[[int, int], bool] = lambda chamadas, custo: True,
    avisar: Callable[[str], None] = lambda linha: None,
) -> Classificadas | None:
    """`elementos --classificar-variantes --rodada bNN`. None: sem confirmação."""
    revisao_trechos._rodada(rodada)
    arquivos = servicos.arquivos
    partes = _sem_variante(arquivos, rodada)
    feitas = Classificadas()
    if not partes:
        return feitas
    custo = atualizacao.TENTATIVAS * sum(
        atualizacao.custo_previsto(
            servicos,
            TAREFA_CLASSIFICAR,
            _partes_da_classificacao(p, arquivos),
            RespostaClassificacaoVariante,
        )
        for p in partes
    )
    if not confirmar(atualizacao.TENTATIVAS * len(partes), custo):
        return None
    api = servicos.api_claude
    if api is None:
        raise ErroVariantes("falta a chave da API (variável ANTHROPIC_API_KEY)")
    banco = elementos.Banco(arquivos)
    validas = ids(arquivos)
    for p in partes:
        caminho = api.gravar_pedido(
            rodada,
            p.peca,
            None,
            TAREFA_CLASSIFICAR,
            _partes_da_classificacao(p, arquivos),
            RespostaClassificacaoVariante,
        )
        aceitas = validas.get(p.bloco.codigo, [])

        def aceita(r: RespostaClassificacaoVariante, aceitas: list[str] = aceitas) -> bool:
            return r.variante in aceitas or r.variante == NENHUMA

        lida, porque, _ = _pedir(api, arquivos, caminho, RespostaClassificacaoVariante, aceita)
        if lida is None:
            feitas.sem_variante.append((p.bloco.trecho, porque))
            avisar(f"{p.ficha.id}: {p.bloco.trecho} sem variante ({porque})")
            continue
        nenhuma = lida.variante == NENHUMA  # brief 043
        banco.registrar(
            EventoExemplo(
                exemplo=p.bloco.trecho,
                evento="nenhuma_variante" if nenhuma else "variante_atribuida",
                rodada=rodada,
                caso=p.ficha.id,
                versao=None,
                motivo=lida.justificativa,
                novo_exemplo=None,
                item=_oferecidas(aceitas) if nenhuma else lida.variante,
                quando=servicos.relogio(),
            )
        )
        if nenhuma:
            feitas.sem_variante.append((p.bloco.trecho, lida.justificativa))
            avisar(f"{p.ficha.id}: {p.bloco.trecho} sem variante ({lida.justificativa})")
            continue
        feitas.atribuidas.append((p.bloco.trecho, lida.variante))
        avisar(f"{p.ficha.id}: {p.bloco.trecho} → {lida.variante}")
    return feitas


# ---------------------------------------------------------------------------
# Troca de variante pelo responsável, na página (seção 5)
# ---------------------------------------------------------------------------


def trocar(rodada: str, caso: str, trecho: str, variante: str, servicos: Servicos) -> None:
    """Grava `variante_corrigida_pelo_responsavel`; vale como correção do banco, sem API."""
    arquivos = servicos.arquivos
    banco = elementos.Banco(arquivos)
    if banco.exemplo(trecho) is None:
        raise ErroVariantes(f"trecho desconhecido: {trecho}")
    codigo = banco.codigo_de(trecho)
    validas = ids(arquivos).get(codigo, [])
    if not validas:
        raise ErroVariantes(f"o elemento {codigo} não tem variantes")
    if variante not in validas:
        raise ErroVariantes(f"variante {variante} não existe para {codigo}")
    if banco.variante_de(trecho) == variante:
        return
    gravou = banco.registrar(
        EventoExemplo(
            exemplo=trecho,
            evento="variante_corrigida_pelo_responsavel",
            rodada=rodada,
            caso=caso,
            versao=None,
            motivo="trocada pelo responsável na página de revisão",
            novo_exemplo=None,
            item=variante,
            quando=servicos.relogio(),
        )
    )
    if not gravou:  # brief 041: nunca dizer "trocada" sem ter gravado
        raise ErroVariantes(f"a troca da variante de {trecho} não foi gravada")


# ---------------------------------------------------------------------------
# Variantes novas: pedido na página, proposta da IA e validação (seção 5)
# ---------------------------------------------------------------------------


def _evento(
    servicos: Servicos,
    p: Proposta,
    evento: str,
    variantes: Sequence[VarianteElemento] = (),
    observacao: str = "",
    pedido: str = "",
) -> None:
    servicos.arquivos.acrescentar_linha(
        EVENTOS,
        EventoVariante.model_validate(
            {
                "id": p.id,
                "evento": evento,
                "data": servicos.relogio(),
                "codigo": p.codigo,
                "tipos": p.tipos,
                "rodada": p.rodada,
                "caso": p.caso,
                "trecho": p.trecho,
                "variantes": [v.model_dump() for v in variantes],
                "observacao": observacao,
                "pedido": pedido,
            }
        ),
    )


def pedir(
    codigo: str, tipos: str, rodada: str, caso: str, trecho: str, servicos: Servicos
) -> Proposta:
    """ "Este elemento tem tipos diferentes": grava o pedido; a proposta é do comando
    `elementos --propor-variantes`. Pedido aberto do mesmo elemento não se repete; com
    outro texto, é recusado, para o texto novo não se perder calado (brief 041)."""
    arquivos = servicos.arquivos
    revisao_trechos._rodada(rodada)
    catalogo = {e.codigo for e in elementos.ler_catalogo_gravado(arquivos).elementos}
    if codigo not in catalogo:
        raise ErroVariantes(f"o trecho não tem elemento do catálogo ({codigo})")
    abertos = [
        p
        for p in estados(arquivos).values()
        if p.codigo == codigo and p.situacao in ("pedida", "pendente")
    ]
    if abertos:
        aberto = abertos[0]
        novo = elementos.normalizar(tipos)
        if novo and novo != elementos.normalizar(aberto.tipos):
            raise ErroVariantes(
                f"já há o pedido {aberto.id} aberto para o elemento {codigo}, com o texto: "
                f"“{aberto.tipos or '(vazio)'}”. O texto novo não foi gravado"
            )
        return aberto
    numeros = [int(m.group(1)) for e in ler_eventos(arquivos) if (m := _ID.match(e.id))]
    p = Proposta(f"V{max(numeros, default=0) + 1:04d}", codigo, tipos.strip(), rodada, caso, trecho)
    _evento(servicos, p, "pedida")
    return p


def _partes_da_proposta(p: Proposta, servicos: Servicos) -> dict[str, str]:
    arquivos = servicos.arquivos
    no_pedido = servicos.config.geral.variantes.trechos_na_proposta
    catalogo = elementos.ler_catalogo_gravado(arquivos)
    banco = elementos.Banco(arquivos)
    historicos = banco.historicos()
    trechos = [
        e
        for e in banco.exemplos()
        if banco.codigo_de(e) == p.codigo
        and not ((h := historicos.get(e.id)) is not None and (h.reprovado or h.substituido))
        and not banco.normas.bloqueadas(e.texto)  # brief 047
    ]
    vistos: set[str] = set()
    linhas = ["## Indicação do revisor", "", p.tipos or "(nenhuma)", ""]
    linhas += ["## Trechos já escritos", ""]
    for e in sorted(trechos, key=lambda e: e.id):
        if len(vistos) >= no_pedido or elementos.normalizar(e.texto) in vistos:
            continue
        vistos.add(elementos.normalizar(e.texto))
        linhas += [f"### {e.id} ({e.tipo})", "", e.texto, ""]
    return {
        "instrucoes": arquivos.ler_texto(INSTRUCAO_PROPOR),
        "estrutura": elementos.ficha_do_elemento(p.codigo, catalogo, banco.normas),
        "conteudo": "\n".join(linhas),
    }


def _caminho_da_proposta(api: ApiClaude, servicos: Servicos, p: Proposta) -> str:
    """O pedido desta vez: o último, se ainda não falhou duas vezes; senão um novo."""
    arquivos = servicos.arquivos
    peca = f"variantes_{p.id}"
    feitos = sorted(
        (int(m.group(1)), c)
        for c in arquivos.listar(PEDIDOS, f"{peca}_v*_{TAREFA_PROPOR}_t1.json")
        if (m := re.search(r"_v(\d+)_", PurePosixPath(c).name))
    )
    if feitos:
        numero, caminho = feitos[-1]
        t2 = caminho.replace("_t1.json", "_t2.json")
        if not respondido(arquivos, t2):  # brief 043: sem resposta, é retomado
            return caminho
        versao = numero + 1
    else:
        versao = 1
    partes = _partes_da_proposta(p, servicos)
    return api.gravar_pedido(
        p.rodada, peca, versao, TAREFA_PROPOR, partes, RespostaPropostaVariantes
    )


def _proposta_aceita(
    codigo: str, existentes: set[str], numeros: ConfigVariantes
) -> Callable[[RespostaPropostaVariantes], bool]:
    def aceita(r: RespostaPropostaVariantes) -> bool:
        novos = [v.id for v in r.variantes]
        return (
            numeros.minimo_na_proposta <= len(novos) <= numeros.maximo_na_proposta
            and len(set(novos)) == len(novos)
            and all(_ID_VARIANTE.match(i) and i.startswith(f"{codigo}-") for i in novos)
            and not existentes & set(novos)
        )

    return aceita


def propor_pendentes(
    servicos: Servicos,
    confirmar: Callable[[int, int], bool] = lambda chamadas, custo: True,
    avisar: Callable[[str], None] = lambda linha: None,
) -> list[str] | None:
    """`elementos --propor-variantes`: uma pergunta por pedido ainda sem proposta.

    Devolve os ids com proposta nova; None se o responsável não confirmar.
    """
    arquivos = servicos.arquivos
    pedidos = [p for p in estados(arquivos).values() if p.situacao == "pedida"]
    if not pedidos:
        return []
    custo = atualizacao.TENTATIVAS * sum(
        atualizacao.custo_previsto(
            servicos, TAREFA_PROPOR, _partes_da_proposta(p, servicos), RespostaPropostaVariantes
        )
        for p in pedidos
    )
    if not confirmar(atualizacao.TENTATIVAS * len(pedidos), custo):
        return None
    api = servicos.api_claude
    if api is None:
        raise ErroVariantes("falta a chave da API (variável ANTHROPIC_API_KEY)")
    feitas: list[str] = []
    existentes = {v.id for lista in todas(arquivos).values() for v in lista}
    for p in pedidos:
        caminho = _caminho_da_proposta(api, servicos, p)
        lida, porque, nome = _pedir(
            api,
            arquivos,
            caminho,
            RespostaPropostaVariantes,
            _proposta_aceita(p.codigo, existentes, servicos.config.geral.variantes),
        )
        if lida is None:
            avisar(f"{p.id} ({p.codigo}): sem proposta ({porque}); rode de novo para pedir outra")
            continue
        propostas = [
            VarianteElemento(
                codigo=p.codigo,
                id=v.id,
                nome=v.nome,
                descricao=v.descricao,
                quando_usar=v.quando_usar,
            )
            for v in lida.variantes
        ]
        _evento(servicos, p, "proposta", propostas, pedido=nome)
        feitas.append(p.id)
        avisar(f"{p.id} ({p.codigo}): {len(propostas)} variante(s) a validar na página")
    return feitas


def validar(id_: str, decisao: str, observacao: str, servicos: Servicos) -> Proposta:
    """Aprovar, recusar ou desfazer a validação; repetir a decisão não muda nada."""
    if decisao not in DECISOES:
        raise ErroVariantes(f"decisão {decisao!r}: aprovar, recusar ou desfazer")
    p = estados(servicos.arquivos).get(id_)
    if p is None:
        raise ErroVariantes(f"proposta desconhecida: {id_}")
    if p.situacao == "pedida":
        raise ErroVariantes(f"{id_}: a IA ainda não propôs as variantes")
    alvo = {"aprovar": "aprovada", "recusar": "recusada", "desfazer": "pendente"}[decisao]
    if p.situacao == alvo:
        return p
    evento = {
        "aprovar": "aprovada",
        "recusar": "recusada",
        "desfazer": "validacao_desfeita",
    }[decisao]
    _evento(servicos, p, evento, observacao=observacao.strip())
    return estados(servicos.arquivos)[id_]
