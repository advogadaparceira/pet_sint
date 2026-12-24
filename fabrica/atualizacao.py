"""Versões da petição e atualização das petições parecidas, por trecho (brief 036).

- Versões: nada em `saida/` é sobrescrito. A petição aprovada pela conferência
  (`saida/base/<rodada>/aprovadas/`) é a `r1`; cada mudança grava
  `saida/base/<rodada>/versoes/<id>_r<n>.md`, `<id>_r<n>_marcada.md` e `<id>_r<n>.json`
  (a origem da troca). O trecho trocado recebe um exemplo novo no banco, com o id
  `<código>_<rodada>r<n>_<caso>_<parte>` e `pai` = o trecho antigo; o marcador da parte
  passa a apontar para ele (`base:`).
- Versão correta do responsável: entra literalmente, numa versão nova; o que o
  programa achar vira aviso, e não impede a troca.
- Atualização: cada correção do revisor e cada versão correta é uma "origem". Para
  cada origem, o agente (tarefa `atualizar_trecho`) olha os trechos parecidos das
  outras petições aprovadas e decide manter ou atualizar. A troca passa pelas regras
  do programa e pela conferência completa (`base_conferencia`) antes de valer. Cada
  trecho olhado vira uma linha de `saida/correcoes/atualizacoes.jsonl`; a origem com
  todos os trechos olhados vai para `origens_concluidas.jsonl`, e a retomada não pede
  nada de novo.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import PurePosixPath

from pydantic import ValidationError

from fabrica import base, elementos, revisao_trechos
from fabrica.comum.api_claude import RESPOSTAS, ApiClaude
from fabrica.comum.arquivos import Arquivos
from fabrica.comum.formatos import (
    AtualizacaoTrecho,
    CasoBase,
    Correcao,
    EventoBanco,
    EventoExemplo,
    ExemploElemento,
    FichaEscolha,
    OrigemConcluida,
    OrigemVersao,
    Resposta,
    RespostaAtualizacao,
    RespostaBase,
    ResultadoProgramaBase,
)
from fabrica.conferencia.regras import MARCA
from fabrica.estado import Servicos

__all__ = [
    "ATUALIZACOES",
    "Alvo",
    "Origem",
    "Versao",
    "alvos",
    "aplicar_versao",
    "atualizar_parecidos",
    "ler_origem",
    "origens_da_peticao",
    "pendentes",
    "peticoes",
    "reprovada_inteira",
    "trocados",
    "versao_atual",
]

# Os mesmos caminhos de revisao_trechos.py, escritos aqui: os dois módulos se importam.
PASTA_BASE = "saida/base"
ATUALIZACOES = "saida/correcoes/atualizacoes.jsonl"
CONCLUIDAS = "saida/correcoes/origens_concluidas.jsonl"
INSTRUCAO = "instrucoes/atualizar_trecho.md"
TAREFA = "atualizar_trecho"
VERSAO_CORRETA = "versão correta do responsável"


# ---------------------------------------------------------------------------
# Versões da petição
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Versao:
    numero: int  # 1 é a aprovada pela conferência
    marcada: str  # o texto marcado, sem a marca da primeira linha


def pasta_de_versoes(rodada: str) -> str:
    return f"{PASTA_BASE}/{rodada}/versoes"


def _numero(caminho: str, caso: str) -> int | None:
    nome = PurePosixPath(caminho).name
    meio = nome.removeprefix(f"{caso}_r").removesuffix(".json")
    return int(meio) if meio.isdigit() else None


def origens_da_peticao(arquivos: Arquivos, rodada: str, caso: str) -> list[OrigemVersao]:
    """As origens das versões `r2` em diante, em ordem."""
    lidas = [
        arquivos.ler_json(c, OrigemVersao)
        for c in arquivos.listar(pasta_de_versoes(rodada), f"{caso}_r*.json")
        if _numero(c, caso) is not None
    ]
    return sorted(lidas, key=lambda o: o.numero)


def ler_origem(arquivos: Arquivos, rodada: str, caso: str, numero: int) -> OrigemVersao:
    return arquivos.ler_json(f"{pasta_de_versoes(rodada)}/{caso}_r{numero}.json", OrigemVersao)


def versao_atual(arquivos: Arquivos, rodada: str, caso: str) -> Versao:
    origens = origens_da_peticao(arquivos, rodada, caso)
    if origens:
        numero = origens[-1].numero
        texto = arquivos.ler_texto(f"{pasta_de_versoes(rodada)}/{caso}_r{numero}_marcada.md")
    else:
        numero = 1
        texto = arquivos.ler_texto(f"{PASTA_BASE}/{rodada}/aprovadas/{caso}_marcada.md")
    return Versao(numero=numero, marcada=revisao_trechos._sem_marca(texto))


def trocados(arquivos: Arquivos, rodada: str, caso: str) -> dict[int, str]:
    """Parte da petição → o exemplo que a guarda desde a última troca."""
    return {o.parte: o.trecho_novo for o in origens_da_peticao(arquivos, rodada, caso)}


def blocos_atuais(
    arquivos: Arquivos, rodada: str, caso: str, banco: elementos.Banco
) -> tuple[Versao, list[revisao_trechos.Bloco]]:
    versao = versao_atual(arquivos, rodada, caso)
    lista = revisao_trechos.blocos(
        versao.marcada, rodada, caso, banco, trocados(arquivos, rodada, caso)
    )
    return versao, lista


def trocar_parte(
    marcada: str, parte: int, codigo: str, novo_id: str, texto: str, variante: str | None = None
) -> str:
    """A petição com o texto da parte `parte` (posição em `ler_marcadores`) trocado.

    Brief 038: o marcador leva a variante da parte (a que vale no banco, pela
    classificação ou pela troca do responsável; senão a do marcador antigo); a versão
    correta de uma variante não converte o trecho em outra.
    """
    partes = elementos.ler_marcadores(marcada)
    deslocamento = 1 if partes and partes[0].codigo is None else 0
    inicio, fim = elementos.faixas(marcada)[parte - 1 - deslocamento]
    linhas = marcada.split("\n")
    corpo = linhas[inicio + 1 : fim]
    antes = next((i for i, li in enumerate(corpo) if li.strip()), len(corpo))
    depois = next((i for i, li in enumerate(reversed(corpo)) if li.strip()), 0)
    # O marcador mantém o código da parte (brief 037: o código validado de um trecho
    # sem elemento vale pelo banco, e a estrutura da petição não muda).
    marcador = partes[parte - 1].codigo or codigo
    variante = variante or partes[parte - 1].variante
    meio = f" | variante: {variante}" if variante else ""
    novo = [f"<!-- elemento: {marcador}{meio} | base: {novo_id} -->"]
    novo += [""] * antes + texto.strip("\n").split("\n") + [""] * depois
    return "\n".join(linhas[:inicio] + novo + linhas[fim:])


def _mesma_estrutura(antiga: str, nova: str) -> bool:
    return [p.codigo for p in elementos.ler_marcadores(antiga)] == [
        p.codigo for p in elementos.ler_marcadores(nova)
    ]


def _gravar_versao(arquivos: Arquivos, origem: OrigemVersao, marcada: str) -> None:
    pasta = pasta_de_versoes(origem.rodada)
    nome = f"{origem.caso}_r{origem.numero}"
    arquivos.gravar_texto(f"{pasta}/{nome}.md", f"{MARCA}\n\n{elementos.sem_marcadores(marcada)}")
    arquivos.gravar_texto(f"{pasta}/{nome}_marcada.md", f"{MARCA}\n\n{marcada}")
    arquivos.gravar_json(f"{pasta}/{nome}.json", origem)


def _ficha(arquivos: Arquivos, rodada: str, caso: str) -> FichaEscolha:
    return arquivos.ler_json(
        f"{PASTA_BASE}/{rodada}/aprovadas/{caso}_ficha_escolha.json", FichaEscolha
    )


def _evento(
    banco: elementos.Banco,
    exemplo: str,
    evento: EventoBanco,
    rodada: str,
    caso: str,
    versao: int,
    servicos: Servicos,
    motivo: str = "",
    novo_exemplo: str | None = None,
    item: str | None = None,
) -> None:
    banco.registrar(
        EventoExemplo(
            exemplo=exemplo,
            evento=evento,
            rodada=rodada,
            caso=caso,
            versao=versao,
            motivo=motivo,
            novo_exemplo=novo_exemplo,
            item=item,
            quando=servicos.relogio(),
        )
    )


def _trocar(
    servicos: Servicos,
    banco: elementos.Banco,
    ficha: FichaEscolha,
    rodada: str,
    versao: Versao,
    bloco: revisao_trechos.Bloco,
    texto: str,
) -> tuple[str, ExemploElemento]:
    """A petição nova (em memória) e o exemplo novo (ainda não gravado)."""
    numero = versao.numero + 1
    novo_id = f"{bloco.codigo}_{rodada}r{numero}_{ficha.id}_{bloco.parte}"
    nova = trocar_parte(versao.marcada, bloco.parte, bloco.codigo, novo_id, texto, bloco.variante)
    parte = elementos.ler_marcadores(nova)[bloco.parte - 1]
    exemplo = ExemploElemento(
        id=novo_id,
        codigo=bloco.codigo,
        tipo=ficha.tipo,
        materia=ficha.materia,
        tese=ficha.tese,
        polo=ficha.polo,
        bloco_titulo=parte.bloco_titulo,
        texto=parte.texto,
        rodada=rodada,
        caso=ficha.id,
        versao_aprovada=numero,
        pai=bloco.trecho,
        versao_catalogo=elementos.VERSAO,
        criado_em=servicos.relogio(),
        variante=parte.variante,  # brief 038
    )
    return nova, exemplo


def _divergencias_novas(antes: ResultadoProgramaBase, depois: ResultadoProgramaBase) -> list[str]:
    vistas = {(d.regra, d.extraido) for d in antes.divergencias}
    return [
        f"{d.regra}: {d.extraido} ({d.ficha})"
        for d in depois.divergencias
        if (d.regra, d.extraido) not in vistas
    ]


def aplicar_versao(
    rodada: str,
    caso: str,
    trecho: str,
    texto: str,
    servicos: Servicos,
    motivo: str = VERSAO_CORRETA,
    item: str | None = None,
) -> OrigemVersao:
    """A versão correta do responsável, literal, numa versão nova da petição (seção 2).

    O trecho antigo sai do banco aqui mesmo (`reprovado_pelo_responsavel`, com o
    `motivo` e o `item` que `aplicar` também grava): na retomada, a decisão já não está
    no formulário regravado.
    """
    arquivos = servicos.arquivos
    ja = next(
        (
            o
            for o in origens_da_peticao(arquivos, rodada, caso)
            if o.origem == "versao_correta" and o.trecho_antigo == trecho
        ),
        None,
    )
    if ja is not None:  # retomada: a versão foi gravada antes da interrupção
        return ja
    banco = elementos.Banco(arquivos)
    ficha = _ficha(arquivos, rodada, caso)
    versao, lista = blocos_atuais(arquivos, rodada, caso, banco)
    bloco = next((b for b in lista if b.trecho == trecho), None)
    if bloco is None:
        raise revisao_trechos.ErroRevisao(f"{caso}: o trecho {trecho} não está na petição")
    nova, exemplo = _trocar(servicos, banco, ficha, rodada, versao, bloco, texto)
    if not _mesma_estrutura(versao.marcada, nova):
        raise revisao_trechos.ErroRevisao(
            f"{caso}, trecho {bloco.numero}: a versão correta mudaria as partes da petição"
        )
    avisos = _divergencias_novas(
        base.regras_do_programa(versao.marcada, ficha.tipo, servicos),
        base.regras_do_programa(nova, ficha.tipo, servicos),
    )
    origem = OrigemVersao(
        caso=caso,
        rodada=rodada,
        numero=versao.numero + 1,
        origem="versao_correta",
        causa=exemplo.id,
        parte=bloco.parte,
        trecho_antigo=bloco.trecho,
        trecho_novo=exemplo.id,
        texto_antigo=bloco.texto,
        texto_novo=exemplo.texto,
        justificativa=VERSAO_CORRETA,
        avisos=avisos,
        data=servicos.relogio(),
    )
    banco.gravar_exemplo(exemplo)
    _evento(banco, exemplo.id, "criado", rodada, caso, origem.numero, servicos)
    _evento(banco, exemplo.id, "aprovado_pelo_responsavel", rodada, caso, origem.numero, servicos)
    _gravar_versao(arquivos, origem, nova)
    revisao_trechos._evento(
        banco,
        trecho,
        "reprovado_pelo_responsavel",
        rodada,
        caso,
        servicos,
        motivo=motivo,
        item=item,
    )
    revisao_trechos.atualizar_pasta(rodada, caso, servicos)
    return origem


# ---------------------------------------------------------------------------
# Quais trechos o agente olha
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Origem:
    """Uma correção do revisor (K0001) ou uma versão correta (id do exemplo novo)."""

    id: str
    rodada: str
    caso: str
    codigo: str
    tipo_peca: str
    correcao: Correcao | None
    versao: OrigemVersao | None
    # Brief 038: só os trechos desta variante (versão correta, ou correção de alcance
    # `variante`); None: todas as variantes.
    variante: str | None = None


@dataclass(frozen=True)
class Alvo:
    rodada: str
    ficha: FichaEscolha
    bloco: revisao_trechos.Bloco


def _concluidas(arquivos: Arquivos) -> set[str]:
    return {o.origem for o in arquivos.ler_linhas(CONCLUIDAS, OrigemConcluida)}


def _versoes_corretas(arquivos: Arquivos) -> list[OrigemVersao]:
    lidas = [
        arquivos.ler_json(c, OrigemVersao)
        for c in arquivos.listar(PASTA_BASE, "*/versoes/*_r*.json")
    ]
    return sorted(
        (o for o in lidas if o.origem == "versao_correta"), key=lambda o: (o.data, o.causa)
    )


def pendentes(arquivos: Arquivos) -> list[Origem]:
    """As origens com trechos ainda não olhados, na ordem de criação."""
    feitas = _concluidas(arquivos)
    lista = [
        Origem(
            c.id,
            c.rodada,
            c.caso,
            c.codigo,
            c.tipo_peca,
            c,
            None,
            c.variante if c.classificada.alcance == "variante" else None,
        )
        for c in revisao_trechos.ler_correcoes(arquivos)
        if c.id not in feitas
    ]
    banco = elementos.Banco(arquivos)
    for v in _versoes_corretas(arquivos):
        if v.causa not in feitas:
            tipo = _ficha(arquivos, v.rodada, v.caso).tipo
            codigo = elementos.codigo_do_exemplo(v.trecho_novo)
            variante = banco.variante_de(v.trecho_novo)  # brief 038: modelo daquela variante
            lista.append(Origem(v.causa, v.rodada, v.caso, codigo, tipo, None, v, variante))
    return lista


def reprovada_inteira(arquivos: Arquivos, rodada: str, caso: str) -> bool:
    """O responsável reprovou a petição inteira (`base --reprovar`)."""
    return arquivos.existe(f"{PASTA_BASE}/{rodada}/aprovadas/{caso}_reprovada_pelo_responsavel.md")


def peticoes(arquivos: Arquivos) -> list[tuple[str, FichaEscolha]]:
    """As petições aprovadas pela conferência, de todas as rodadas, menos as reprovadas
    pelo responsável (`base --reprovar`)."""
    achadas: list[tuple[str, FichaEscolha]] = []
    for caminho in arquivos.listar(PASTA_BASE, "*/aprovadas/*_ficha_escolha.json"):
        ficha = arquivos.ler_json(caminho, FichaEscolha)
        rodada = PurePosixPath(caminho).parts[2]
        if not reprovada_inteira(arquivos, rodada, ficha.id):
            achadas.append((rodada, ficha))
    return sorted(achadas, key=lambda par: (par[0], par[1].id))


def _do_mesmo_elemento(codigo: str, tipo_peca: str, alvo: Alvo) -> bool:
    if alvo.bloco.codigo != codigo:
        return False
    return codigo != elementos.SEM_CODIGO or alvo.ficha.tipo == tipo_peca


def _violado(correcao: Correcao, alvo: Alvo) -> bool:
    """A regra do programa acha a violação neste trecho (sem custo de IA)."""
    regra = correcao.classificada
    if regra.alcance in ("elemento", "variante") and not _do_mesmo_elemento(
        correcao.codigo, correcao.tipo_peca, alvo
    ):
        return False
    if regra.alcance == "tipo_de_peca" and alvo.ficha.tipo != correcao.tipo_peca:
        return False
    if regra.padrao_proibido:
        return revisao_trechos._procurar(regra.padrao_proibido, alvo.bloco.texto) is not None
    if regra.formula_obrigatoria and regra.alcance in ("elemento", "variante"):
        linha = revisao_trechos._primeira_linha(alvo.bloco.texto)
        return not revisao_trechos._contem(linha, regra.formula_obrigatoria)
    return False  # fórmula da petição inteira: não se acha num trecho


def _no_alcance(origem: Origem, alvo: Alvo) -> bool:
    if origem.variante is not None and alvo.bloco.variante != origem.variante:
        return False  # brief 038: só a mesma variante
    c = origem.correcao
    if c is None:  # versão correta: o mesmo elemento, em todos os tipos de peça
        return _do_mesmo_elemento(origem.codigo, origem.tipo_peca, alvo)
    if c.classificada.tipo == "regra_do_programa":
        return _violado(c, alvo)
    if c.classificada.alcance == "tipo_de_peca" and alvo.ficha.tipo != c.tipo_peca:
        return False
    return _do_mesmo_elemento(c.codigo, c.tipo_peca, alvo)


def todos_os_trechos(arquivos: Arquivos, banco: elementos.Banco) -> list[Alvo]:
    todos: list[Alvo] = []
    for rodada, ficha in peticoes(arquivos):
        _, lista = blocos_atuais(arquivos, rodada, ficha.id, banco)
        todos += [Alvo(rodada, ficha, b) for b in lista]
    return todos


def alvos(
    origem: Origem,
    arquivos: Arquivos,
    banco: elementos.Banco,
    todos: Sequence[Alvo] | None = None,
) -> list[Alvo]:
    """Os trechos que o agente ainda vai olhar para esta origem."""
    olhados = {
        (a.rodada, a.caso, a.trecho)
        for a in arquivos.ler_linhas(ATUALIZACOES, AtualizacaoTrecho)
        if a.origem == origem.id
    }
    criados = {
        o.trecho_novo
        for o in _todas_as_origens(arquivos)
        if o.origem == "correcao" and o.causa == origem.id
    }
    lista = todos if todos is not None else todos_os_trechos(arquivos, banco)
    return [
        a
        for a in lista
        if (a.rodada, a.ficha.id) != (origem.rodada, origem.caso)
        and (a.rodada, a.ficha.id, a.bloco.trecho) not in olhados
        and a.bloco.trecho not in criados
        and _no_alcance(origem, a)
    ]


def _todas_as_origens(arquivos: Arquivos) -> list[OrigemVersao]:
    return [
        arquivos.ler_json(c, OrigemVersao)
        for c in arquivos.listar(PASTA_BASE, "*/versoes/*_r*.json")
    ]


def mesmo_elemento(
    arquivos: Arquivos,
    banco: elementos.Banco,
    rodada: str,
    caso: str,
    codigo: str,
    tipo_peca: str,
    todos: Sequence[Alvo] | None = None,
) -> list[Alvo]:
    """Para a estimativa de uma correção ainda não classificada: o mesmo elemento."""
    lista = todos if todos is not None else todos_os_trechos(arquivos, banco)
    return [
        a
        for a in lista
        if (a.rodada, a.ficha.id) != (rodada, caso) and _do_mesmo_elemento(codigo, tipo_peca, a)
    ]


# ---------------------------------------------------------------------------
# O pedido ao agente
# ---------------------------------------------------------------------------


def _estrutura(origem: Origem, ficha: FichaEscolha, servicos: Servicos) -> str:
    arquivos = servicos.arquivos
    catalogo = elementos.ler_catalogo_gravado(arquivos)
    mapa_tipo = elementos.mapa_do_tipo(elementos.ler_mapa(arquivos), ficha.tipo)
    linhas = [elementos.ficha_do_elemento(origem.codigo, catalogo).rstrip("\n"), ""]
    linhas += ["## Regras fixas em vigor (correções do revisor)", ""]
    vigentes: list[Correcao] = []
    for tipo in revisao_trechos.NOMES_DOS_TIPOS:
        vigentes += revisao_trechos.do_alcance(
            revisao_trechos.ler_correcoes(arquivos), ficha.tipo, mapa_tipo, tipo
        )
    linhas += [
        f"- {c.id} ({revisao_trechos.NOMES_DOS_TIPOS[c.classificada.tipo]}): {c.classificada.texto}"
        for c in sorted(vigentes, key=lambda c: c.id)
    ] or ["(nenhuma)"]
    return "\n".join(linhas) + "\n"


def _caso(arquivos: Arquivos, caso: str) -> CasoBase:
    return base.caso_por_id(arquivos, caso)


def _conteudo(origem: Origem, alvo: Alvo, marcada: str, servicos: Servicos) -> str:
    arquivos = servicos.arquivos
    linhas = [
        "## Correção",
        "",
        f"Corrigida pelo revisor na petição {origem.caso} da rodada {origem.rodada}.",
        "",
    ]
    c = origem.correcao
    if c is not None:
        linhas += ["### Motivo do revisor", "", c.motivo, "", "### Regra", "", c.classificada.texto]
        if c.classificada.padrao_proibido:
            linhas.append(f"Padrão proibido: {c.classificada.padrao_proibido}")
        if c.classificada.formula_obrigatoria:
            linhas.append(f"Fórmula obrigatória: {c.classificada.formula_obrigatoria}")
        linhas.append("")
    v = origem.versao
    if v is not None:
        de_onde = _ficha(arquivos, v.rodada, v.caso)
        peticao = versao_atual(arquivos, v.rodada, v.caso).marcada
        linhas += [
            "### Versão correta (exemplo)",
            "",
            v.texto_novo,
            "",
            "### Caso de onde veio",
            "",
            f"tipo: {de_onde.rotulo}; matéria: {de_onde.materia}; tese: {de_onde.tese}",
            f"situação de fato: {de_onde.situacao_de_fato}",
            "",
            "### Petição de onde veio",
            "",
            elementos.sem_marcadores(peticao).strip(),
            "",
        ]
    linhas += [
        "## Trecho atual",
        "",
        alvo.bloco.texto,
        "",
        "## Petição inteira",
        "",
        elementos.sem_marcadores(marcada).strip(),
        "",
    ]
    return "\n".join(linhas)


def custo_previsto(servicos: Servicos, tarefa: str, texto: str) -> int:
    """Custo pessimista de um pedido, pelos caracteres (sem chamar a API)."""
    divisor = servicos.config.geral.api.divisor_caracteres_por_token
    gasto = servicos.gasto
    return gasto.custo_previsto(gasto.previsto(tarefa, math.ceil(len(texto) / divisor)))


def custo_de_olhar(alvo: Alvo, servicos: Servicos) -> int:
    """Um trecho olhado: o pedido de atualização e uma conferência completa."""
    arquivos = servicos.arquivos
    peticao = versao_atual(arquivos, alvo.rodada, alvo.ficha.id).marcada
    catalogo = elementos.ler_catalogo_gravado(arquivos)
    mapa_tipo = elementos.mapa_do_tipo(elementos.ler_mapa(arquivos), alvo.ficha.tipo)
    atualizar = (
        arquivos.ler_texto(INSTRUCAO)
        + elementos.ficha_do_elemento(alvo.bloco.codigo, catalogo)
        + peticao
        + alvo.bloco.texto
    )
    conferencia = (
        arquivos.ler_texto(base.INSTRUCAO_CONFERENCIA)
        + elementos.fichas_em_markdown(mapa_tipo, catalogo)
        + peticao
    )
    return custo_previsto(servicos, TAREFA, atualizar) + custo_previsto(
        servicos, base.TAREFA_CONFERENCIA, conferencia
    )


def _pedir(
    api: ApiClaude, arquivos: Arquivos, caminho: str
) -> tuple[RespostaAtualizacao | None, str]:
    """t1 e, fora do formato, um t2 igual; None e o porquê se não houve resposta."""
    for tentativa in (1, 2):
        situacao = api.coletar(caminho)
        if situacao in ("pausa", "corte"):
            raise revisao_trechos.Parada(situacao)
        if situacao == "recusa":
            return None, "a IA recusou a atualização"
        if situacao == "ok":
            nome = PurePosixPath(caminho).stem
            conteudo = arquivos.ler_json(f"{RESPOSTAS}/{nome}.json", Resposta).conteudo
            try:
                lida = RespostaAtualizacao.model_validate_json(conteudo)
            except ValidationError:
                lida = None
            if lida is not None and (lida.decisao == "mantem" or lida.trecho_novo.strip()):
                return lida, ""
        if tentativa == 1:
            caminho = api.gravar_pedido_igual(caminho)
    return None, "a resposta da IA veio fora do formato duas vezes"


# ---------------------------------------------------------------------------
# A atualização
# ---------------------------------------------------------------------------


@dataclass
class Andamento:
    """O que a atualização fez nesta aplicação (para o resultado e a página)."""

    linhas: list[AtualizacaoTrecho] = field(default_factory=list)
    trocas: list[OrigemVersao] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)  # brief 041: decisão não aplicada


def _registrar(
    arquivos: Arquivos, andamento: Andamento, linha: AtualizacaoTrecho
) -> AtualizacaoTrecho:
    arquivos.acrescentar_linha(ATUALIZACOES, linha)
    andamento.linhas.append(linha)
    return linha


def _um_trecho(
    origem: Origem,
    alvo: Alvo,
    servicos: Servicos,
    contextos: dict[str, object],
    andamento: Andamento,
) -> AtualizacaoTrecho:
    arquivos = servicos.arquivos
    api = servicos.api_claude
    if api is None:
        raise revisao_trechos.ErroRevisao(
            "há trechos para o agente olhar e falta a chave da API (variável ANTHROPIC_API_KEY)"
        )
    banco = elementos.Banco(arquivos)
    rodada, ficha = alvo.rodada, alvo.ficha

    def linha(
        situacao: str, justificativa: str, motivo: str = "", versao: int | None = None
    ) -> AtualizacaoTrecho:
        return _registrar(
            arquivos,
            andamento,
            AtualizacaoTrecho.model_validate(
                {
                    "origem": origem.id,
                    "rodada": rodada,
                    "caso": ficha.id,
                    "trecho": alvo.bloco.trecho,
                    "situacao": situacao,
                    "justificativa": justificativa,
                    "motivo": motivo,
                    "versao": versao,
                    "quando": servicos.relogio(),
                }
            ),
        )

    versao = versao_atual(arquivos, rodada, ficha.id)
    caso = _caso(arquivos, ficha.id)
    # Brief 041: o trecho entra no nome dos pedidos; se o responsável o trocar antes da
    # retomada, a resposta dada sobre o texto antigo não é usada no novo.
    peca = f"{rodada}_{ficha.id}_{origem.id}_p{alvo.bloco.parte}_{alvo.bloco.trecho}"
    partes = {
        "instrucoes": arquivos.ler_texto(INSTRUCAO),
        "estrutura": _estrutura(origem, ficha, servicos),
        "ficha": caso.model_dump_json(indent=2),
        "conteudo": _conteudo(origem, alvo, versao.marcada, servicos),
    }
    antes = base.regras_do_programa(versao.marcada, ficha.tipo, servicos)
    motivo = ""
    for pedido_n in (1, 2):
        if motivo:
            partes["motivo"] = motivo
        caminho = api.gravar_pedido(rodada, peca, pedido_n, TAREFA, partes, RespostaAtualizacao)
        resposta, porque = _pedir(api, arquivos, caminho)
        if resposta is None:
            return linha("a_revisar", "", porque)
        if resposta.decisao == "mantem":
            return linha("mantido", resposta.justificativa)
        nova, exemplo = _trocar(
            servicos, banco, ficha, rodada, versao, alvo.bloco, resposta.trecho_novo
        )
        if not _mesma_estrutura(versao.marcada, nova):
            novas = ["o trecho novo mudou as partes da petição (título ## ou marcador)"]
        else:
            novas = _divergencias_novas(antes, base.regras_do_programa(nova, ficha.tipo, servicos))
        if not novas:
            break
        motivo = "O programa achou no trecho novo:\n" + "\n".join(f"- {n}" for n in novas)
        if pedido_n == 2:
            return linha("a_revisar", resposta.justificativa, motivo)
    else:  # pragma: no cover - o laço sempre sai por return ou break
        raise AssertionError("inalcançável")
    ctx = contextos.get(rodada)
    if ctx is None:
        ctx = base.contexto(rodada, servicos)
        contextos[rodada] = ctx
    programa = base.regras_do_programa(nova, ficha.tipo, servicos)
    conferida_resposta = RespostaBase(
        peticao=nova,
        quando_usar=ficha.quando_usar,
        quando_nao_usar=ficha.quando_nao_usar,
        fatos_a_substituir=list(ficha.fatos_a_substituir),
        pedidos=list(ficha.pedidos),
        recusas=[],
    )
    try:
        conferida = base.conferir_peticao(
            ctx,  # type: ignore[arg-type]
            caso,
            peca,
            pedido_n,
            conferida_resposta,
            programa,
        )
    except base.Parada as parada:
        raise revisao_trechos.Parada(parada.situacao) from None
    if not conferida.aprovada:
        return linha("a_revisar", resposta.justificativa, conferida.motivo.strip())
    origem_versao = OrigemVersao(
        caso=ficha.id,
        rodada=rodada,
        numero=versao.numero + 1,
        origem="correcao",
        causa=origem.id,
        parte=alvo.bloco.parte,
        trecho_antigo=alvo.bloco.trecho,
        trecho_novo=exemplo.id,
        texto_antigo=alvo.bloco.texto,
        texto_novo=exemplo.texto,
        justificativa=resposta.justificativa,
        avisos=[],
        data=servicos.relogio(),
    )
    banco.gravar_exemplo(exemplo)
    _evento(banco, exemplo.id, "criado", rodada, ficha.id, origem_versao.numero, servicos)
    _evento(
        banco,
        alvo.bloco.trecho,
        "atualizado_por_correcao",
        rodada,
        ficha.id,
        origem_versao.numero,
        servicos,
        motivo=resposta.justificativa,
        novo_exemplo=exemplo.id,
        item=origem.id,
    )
    _gravar_versao(arquivos, origem_versao, nova)
    andamento.trocas.append(origem_versao)
    andamento.avisos += revisao_trechos.atualizar_pasta(rodada, ficha.id, servicos)
    return linha("atualizado", resposta.justificativa, versao=origem_versao.numero)


def atualizar_parecidos(
    servicos: Servicos, avisar: Callable[[str], None] = lambda linha: None
) -> Andamento:
    """Olha, para cada origem pendente, os trechos parecidos (seção 3)."""
    arquivos = servicos.arquivos
    andamento = Andamento()
    contextos: dict[str, object] = {}
    for origem in pendentes(arquivos):
        banco = elementos.Banco(arquivos)
        for alvo in alvos(origem, arquivos, banco):
            # A petição pode ter mudado por um trecho anterior: o trecho é relido.
            _, lista = blocos_atuais(arquivos, alvo.rodada, alvo.ficha.id, banco)
            atual = next((b for b in lista if b.parte == alvo.bloco.parte), None)
            if atual is None or atual.trecho != alvo.bloco.trecho:
                continue
            ditos = len(andamento.avisos)
            feita = _um_trecho(origem, alvo, servicos, contextos, andamento)
            avisar(
                f"{feita.rodada} {feita.caso}, trecho {alvo.bloco.codigo}: {feita.situacao} "
                f"({origem.id})"
            )
            for aviso in andamento.avisos[ditos:]:
                avisar(aviso)
        arquivos.acrescentar_linha(
            CONCLUIDAS, OrigemConcluida(origem=origem.id, quando=servicos.relogio())
        )
    return andamento
