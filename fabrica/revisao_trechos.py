"""Revisão por trechos e pasta de aprovação (brief 035): `python -m fabrica revisao`.

- Pasta de aprovação: cada petição aprovada pela conferência do comando `base` é
  copiada, limpa, para `peticoes_para_aprovar/<rodada>/`, com um formulário de revisão
  ao lado (`<id>_revisao.md`, um bloco por trecho marcado) e um `LEIA-ME.md`.
- `revisao --aplicar`: lê os formulários. O trecho aprovado vira modelo (evento
  `aprovado_pelo_responsavel` no banco de exemplos); o reprovado sai do banco e o
  motivo do responsável vira uma correção, classificada pela IA (tarefa
  `classificar_correcao`): regra do programa, orientação ao redator ou pergunta ao
  conferente. As correções ficam em `saida/correcoes/correcoes.jsonl`, só acrescentado.
- Reconferência: logo depois, as regras do programa são aplicadas, sem API, a todas
  as petições aprovadas e a todos os exemplos ainda oferecidos; petição com o erro
  entra na lista "a refazer" (`saida/correcoes/a_refazer.jsonl`), que `base --refazer`
  consome e que só baixa quando a nova é aprovada (`saida/correcoes/refeitas.jsonl`).

Brief 036: o formulário ganha a linha `Versão correta:` (várias linhas, até o próximo
`###`); reprovar exige o motivo, a versão correta ou os dois. A versão correta entra
literalmente numa versão nova da petição, e o agente atualiza, trecho a trecho, as
petições parecidas (`fabrica/atualizacao.py`). A pasta de aprovação mostra sempre a
versão mais nova: a petição e o formulário são regravados quando ela muda.

Exceção declarada à regra de gravar só em `saida/`, como a importação do catálogo do
brief 033: a pasta `peticoes_para_aprovar/` fica fora de `saida/` e do git, e é
gravada aqui, num temporário e depois renomeada. Nela, a petição e o formulário são
regravados quando há versão nova ou decisão nova; o formulário e o
`resultado_da_revisao.md` anteriores ficam em `.historico/`. O texto que o responsável
escreveu nunca é apagado.
"""

from __future__ import annotations

import datetime
import fcntl
import itertools
import os
import re
import secrets
import unicodedata
from collections.abc import Callable, Collection, Iterable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from pathlib import Path, PurePosixPath
from typing import Literal

from pydantic import ValidationError

from fabrica import (
    acervo,
    atualizacao,
    base,
    elementos,
    guardrails,
    pendencia,
    propagacao,
    revisao_fabrica,
    variantes,
)
from fabrica.comum import normalizacao as norm
from fabrica.comum.api_claude import PEDIDOS, RESPOSTAS, ApiClaude, ErroApi, nome_do_pedido
from fabrica.comum.arquivos import Arquivos
from fabrica.comum.formatos import (
    AplicacaoRevisao,
    AtualizacaoTrecho,
    CatalogoElementos,
    Correcao,
    CorrecaoClassificada,
    EventoExemplo,
    ExemploElemento,
    FichaEscolha,
    MapaTipo,
    MapaTipos,
    OrigemVersao,
    Pedido,
    PeticaoARefazer,
    PeticaoRefeita,
    Propagacao,
    Reprovacao,
    Resposta,
    VersaoAcervo,
)
from fabrica.conferencia import citacoes
from fabrica.conferencia.regras import MARCA
from fabrica.estado import Servicos

__all__ = [
    "Cancelada",
    "ErroRevisao",
    "Estimativa",
    "Parada",
    "TrechoMudou",
    "acertar_pastas",
    "aplicar",
    "assinatura",
    "a_refazer_abertas",
    "atualizar_pasta",
    "estimar",
    "salvar_decisao",
    "do_alcance",
    "ler_correcoes",
    "ler_formulario",
    "motivo_de_refazer",
    "novidades_da_rodada",
    "orientacoes_em_markdown",
    "pagina_aberta",
    "perguntas_do_alcance",
    "preparar",
    "registrar_refeita",
    "travar_pagina",
    "violacoes",
]

PASTA_APROVACAO = "peticoes_para_aprovar"
PAGINA_ABERTA = f"{PASTA_APROVACAO}/.pagina_aberta"  # brief 046
A_REFAZER = "a_refazer"
LEIA_ME = "LEIA-ME.md"
RESULTADO = "resultado_da_revisao.md"
PASTA_BASE = "saida/base"
PASTA_CORRECOES = "saida/correcoes"
CORRECOES = f"{PASTA_CORRECOES}/correcoes.jsonl"
LISTA_A_REFAZER = f"{PASTA_CORRECOES}/a_refazer.jsonl"
NAO_ATUALIZADO = "O agente não conseguiu atualizar este trecho"  # brief 043
REFEITAS = f"{PASTA_CORRECOES}/refeitas.jsonl"
APLICACOES = f"{PASTA_CORRECOES}/aplicacoes.jsonl"  # brief 043
INSTRUCAO = "instrucoes/classificar_correcao.md"
TAREFA = "classificar_correcao"
APROVADOS_DO_ELEMENTO = "## Trechos do mesmo elemento aprovados pelo revisor"
RODADA = re.compile(r"^b\d{2}$")
SEM_ELEMENTO = "Trecho sem elemento do catálogo"
RECUSADA = "a IA recusou a classificação"
SEM_MOTIVO = "(o revisor não escreveu motivo; só a versão correta)"  # brief 054
ITEM = "correcao_{id}"  # nome do item da conferência de uma pergunta ao conferente

APROVO = frozenset({"aprovo", "a", "ok", "sim"})
REPROVO = frozenset({"reprovo", "r", "não", "nao"})
_DECISAO = "Decisão:"
_MOTIVO = "Motivo:"
_VERSAO = "Versão correta:"  # brief 036
_SO_ESTA = "Só esta petição:"  # brief 059: a correção não vai às outras
SO_ESTA_SEM_VERSAO = (
    "para corrigir só esta petição, escreva a versão correta; para corrigir pelo motivo, "
    "clique em Salvar correção"
)
ATUALIZADO = "atualizado pelo agente"  # brief 036: no título do trecho trocado
CASO = re.compile(r"^B\d{2}(-[CDEGHIJK]\d{2}-[a-z0-9]+)?$")  # brief 038: caso de cobertura
# Linhas que quebrariam o formulário ou as partes da petição (brief 036).
_LINHA_PROIBIDA = re.compile(
    r"^(## |<!--|### Trecho |Decisão:|Só esta petição:|Motivo:|Versão correta:)"
)
_BLOCO = re.compile(r"^### Trecho (\d+) de (\d+) — .*<!-- trecho: (\S+) -->\s*$")

NOMES_DOS_TIPOS = {
    "regra_do_programa": "regra do programa",
    "orientacao_ao_redator": "orientação ao redator",
    "pergunta_ao_conferente": "pergunta ao conferente",
}

Decisao = Literal["aprovo", "reprovo"]
_DECISAO_DO_EVENTO: dict[str, Decisao] = {
    "aprovado_pelo_responsavel": "aprovo",
    "reprovado_pelo_responsavel": "reprovo",
}


class ErroRevisao(Exception):
    """Pedido que não faz sentido: rodada fora do padrão, formulário com erro."""


class TrechoMudou(ErroRevisao):
    """Brief 041: o formulário mudou depois que a página leu o trecho."""


class Cancelada(Exception):
    """O responsável não confirmou a estimativa: nada foi aplicado (brief 036)."""


class Parada(Exception):
    """A classificação pausou (API), o gasto cortou ou a LLM local não está livre (brief
    057): o comando para, retomável. `faltam`: os trechos que ainda não foram tratados."""

    def __init__(self, situacao: str, faltam: int = 0) -> None:
        super().__init__(situacao)
        self.situacao = situacao
        self.faltam = faltam

    @property
    def frase(self) -> str:
        """Brief 057, seção 3: o que a página diz nas paradas que o botão Continuar resolve;
        vazia nas outras."""
        inicio = FRASES_DE_CONTINUAR.get(self.situacao, "")
        if not inicio:
            return ""
        faltam = "Falta 1 trecho. " if self.faltam == 1 else f"Faltam {self.faltam} trechos. "
        depois = "" if self.situacao == "interrompida" else " mais tarde"
        return f"{inicio} {faltam if self.faltam else ''}Clique em Continuar{depois}."


FRASES_DE_CONTINUAR = {
    "sem_api": "A API não respondeu; pode ser falta de crédito ou da chave. O que não depende "
    "dela já foi feito, e o que ela já fez está guardado.",  # brief 058
    "local_ocupada": "A LLM local está ocupada com outro projeto.",
    "local_falhou": "A LLM local não respondeu.",
    "interrompida": "O trabalho parou antes do fim.",
}


def _sem_marca(marcada: str) -> str:
    """O `<id>_marcada.md` sem a marca e a linha em branco do começo: a petição como veio."""
    prefixo = f"{MARCA}\n\n"
    return marcada[len(prefixo) :] if marcada.startswith(prefixo) else marcada


def _rodada(rodada: str) -> None:
    if not RODADA.match(rodada):
        raise ErroRevisao(f"rodada {rodada!r}: começa com b e tem dois dígitos (b01, b02...)")


# ---------------------------------------------------------------------------
# Correções: leitura, alcance e regras do programa
# ---------------------------------------------------------------------------


def ler_correcoes(arquivos: Arquivos) -> list[Correcao]:
    return arquivos.ler_linhas(CORRECOES, Correcao)


# Brief 043: elemento → as variantes que a petição tem (na redação, a pedida). None: a
# petição não é conhecida, e a correção de variante vale onde o elemento aparece.
VariantesDaPeticao = Mapping[str, Collection[str]]


def variantes_da_peticao(lista: Iterable[Bloco | elementos.Parte]) -> dict[str, set[str]]:
    achadas: dict[str, set[str]] = {}
    for b in lista:
        if b.codigo is not None and b.variante is not None:
            achadas.setdefault(b.codigo, set()).add(b.variante)
    return achadas


def _vale_para(
    correcao: Correcao,
    tipo: str,
    mapa_tipo: MapaTipo,
    da_peticao: VariantesDaPeticao | None = None,
) -> bool:
    alcance = correcao.classificada.alcance
    if alcance == "variante" and da_peticao is not None:
        return correcao.variante in da_peticao.get(correcao.codigo, ())
    if alcance == "todas":
        return True
    if alcance == "tipo_de_peca" or correcao.codigo == elementos.SEM_CODIGO:
        return correcao.tipo_peca == tipo
    # Elemento ou variante (brief 038): vale onde o elemento aparece.
    return correcao.codigo in elementos.codigos_dos_blocos(mapa_tipo)


def do_alcance(
    correcoes: Iterable[Correcao],
    tipo: str,
    mapa_tipo: MapaTipo,
    tipo_correcao: str,
    da_peticao: VariantesDaPeticao | None = None,
) -> list[Correcao]:
    """As correções de um tipo que valem para os pedidos de um tipo de peça."""
    return [
        c
        for c in correcoes
        if c.classificada.tipo == tipo_correcao and _vale_para(c, tipo, mapa_tipo, da_peticao)
    ]


def orientacoes_em_markdown(orientacoes: Sequence[Correcao]) -> str:
    """O título `## Correções do revisor` da parte `estrutura` do pedido de redação."""
    if not orientacoes:
        return ""
    linhas = ["## Correções do revisor", ""]
    linhas += [f"- {c.id}: {c.classificada.texto}" for c in orientacoes]
    return "\n".join(linhas) + "\n"


def perguntas_do_alcance(
    correcoes: Iterable[Correcao],
    tipo: str,
    mapa_tipo: MapaTipo,
    da_peticao: VariantesDaPeticao | None = None,
) -> list[tuple[str, str]]:
    """(nome do item, pergunta) de cada pergunta ao conferente do alcance."""
    return [
        (ITEM.format(id=c.id), c.classificada.texto)
        for c in do_alcance(correcoes, tipo, mapa_tipo, "pergunta_ao_conferente", da_peticao)
    ]


def _primeira_linha(texto: str) -> str:
    return next((linha for linha in texto.splitlines() if linha.strip()), "")


def _contem(texto: str, formula: str) -> bool:
    return elementos.normalizar(formula) in elementos.normalizar(texto)


def _procurar(padrao: str, texto: str) -> str | None:
    try:
        achado = re.search(padrao, texto, re.IGNORECASE)
    except re.error:
        return None
    return achado.group(0) if achado else None


def violacoes(
    peticao_marcada: str,
    tipo: str,
    mapa_tipo: MapaTipo,
    correcoes: Iterable[Correcao],
    valem: Mapping[int, Bloco] | None = None,
) -> list[tuple[Correcao, str]]:
    """O que as regras do programa do alcance acham na petição: (correção, trecho achado).

    O padrão proibido procura no texto sem marcadores, ou só nas partes do elemento
    quando o alcance é `elemento` (brief 038: só nas da variante, quando é `variante`).
    A fórmula obrigatória de alcance `elemento` ou `variante` é conferida na primeira
    linha não vazia de cada parte; a de outro alcance, no texto inteiro. `valem` (brief
    043): parte → o bloco com o elemento e a variante que valem pelo banco; sem ele, a
    petição ainda não está no banco, e valem os do marcador.
    """
    valem = valem or {}
    partes = [
        (dono.codigo, dono.variante, parte.texto)
        for n, parte in enumerate(elementos.ler_marcadores(peticao_marcada), start=1)
        for dono in (valem.get(n, parte),)
    ]
    limpo = elementos.sem_marcadores(peticao_marcada)
    achadas: list[tuple[Correcao, str]] = []
    for c in do_alcance(correcoes, tipo, mapa_tipo, "regra_do_programa"):
        regra = c.classificada
        do_elemento = regra.alcance in ("elemento", "variante")
        textos = (
            [
                texto
                for codigo, variante, texto in partes
                if codigo == c.codigo and (regra.alcance != "variante" or variante == c.variante)
            ]
            if do_elemento
            else [limpo]
        )
        if regra.padrao_proibido:
            achado = next(
                (a for t in textos if (a := _procurar(regra.padrao_proibido, t)) is not None),
                None,
            )
            if achado is not None:
                achadas.append((c, achado))
        if regra.formula_obrigatoria:
            if do_elemento:
                for texto in textos:
                    if not _contem(_primeira_linha(texto), regra.formula_obrigatoria):
                        achadas.append((c, _primeira_linha(texto)))
                        break
            elif not _contem(limpo, regra.formula_obrigatoria):
                achadas.append((c, f"falta: {regra.formula_obrigatoria}"))
    return achadas


def _violacao_no_exemplo(c: Correcao, exemplo: ExemploElemento) -> str | None:
    """A regra no trecho do banco: o padrão no alcance; a fórmula só a de elemento ou de
    variante. O exemplo vem de `_que_valem`."""
    regra = c.classificada
    if regra.tipo != "regra_do_programa":
        return None
    if regra.alcance in ("elemento", "variante") and exemplo.codigo != c.codigo:
        return None
    if regra.alcance == "variante" and exemplo.variante != c.variante:
        return None
    if regra.alcance == "elemento" and c.codigo == elementos.SEM_CODIGO:
        if exemplo.tipo != c.tipo_peca:
            return None
    if regra.alcance == "tipo_de_peca" and exemplo.tipo != c.tipo_peca:
        return None
    if regra.padrao_proibido:
        achado = _procurar(regra.padrao_proibido, exemplo.texto)
        if achado is not None:
            return achado
    if regra.formula_obrigatoria and regra.alcance in ("elemento", "variante"):
        linha = _primeira_linha(exemplo.texto)
        if not _contem(linha, regra.formula_obrigatoria):
            return linha
    return None


def _insegura(
    regra: CorrecaoClassificada,
    reprovado: ExemploElemento,
    aprovados: Sequence[ExemploElemento],
) -> str:
    """Vazio se a regra do programa é segura; senão, por que não é (brief 035, seção 4).

    Brief 043: a regra de variante só é comparada com os aprovados da mesma variante."""
    if regra.tipo != "regra_do_programa":
        return ""
    if regra.alcance == "variante":
        aprovados = [
            a for a in aprovados if (a.codigo, a.variante) == (reprovado.codigo, reprovado.variante)
        ]
    if bool(regra.padrao_proibido) == bool(regra.formula_obrigatoria):
        return "a regra precisa de um padrão proibido ou de uma fórmula obrigatória, só um"
    if regra.padrao_proibido:
        try:
            re.compile(regra.padrao_proibido, re.IGNORECASE)
        except re.error as erro:
            return f"o padrão não compila ({erro})"
        if _procurar(regra.padrao_proibido, reprovado.texto) is None:
            return "o padrão não acha o erro no trecho reprovado"
        for a in aprovados:
            if _procurar(regra.padrao_proibido, a.texto) is not None:
                return f"o padrão acha texto no trecho aprovado {a.id}"
        return ""
    # Fórmula: falta no reprovado e está nos aprovados do mesmo elemento.
    formula = regra.formula_obrigatoria

    def tem(exemplo: ExemploElemento) -> bool:
        alvo = exemplo.texto
        if regra.alcance in ("elemento", "variante"):
            alvo = _primeira_linha(alvo)
        return _contem(alvo, formula)

    if tem(reprovado):
        return "a fórmula já está no trecho reprovado"
    for a in aprovados:
        mesmo_tipo = regra.alcance != "tipo_de_peca" or a.tipo == reprovado.tipo
        if a.codigo == reprovado.codigo and mesmo_tipo and not tem(a):
            return f"falta a fórmula no trecho aprovado {a.id}"
    return ""


# ---------------------------------------------------------------------------
# Lista "a refazer"
# ---------------------------------------------------------------------------


def a_refazer_abertas(arquivos: Arquivos) -> dict[tuple[str, str], list[str]]:
    """(rodada, caso) → ids das correções violadas, das petições ainda não refeitas.

    Brief 043: a petição consertada na própria rodada (`versao` na baixa) também sai; a
    violação achada depois da baixa abre de novo.
    """
    refeitas: set[tuple[str, str]] = set()
    consertadas: dict[tuple[str, str], datetime.datetime] = {}
    for r in arquivos.ler_linhas(REFEITAS, PeticaoRefeita):
        if r.versao is None:
            refeitas.add((r.rodada_origem, r.caso))
        else:
            consertadas[(r.rodada_origem, r.caso)] = r.quando
    abertas: dict[tuple[str, str], list[str]] = {}
    for linha in arquivos.ler_linhas(LISTA_A_REFAZER, PeticaoARefazer):
        chave = (linha.rodada, linha.caso)
        baixa = consertadas.get(chave)
        if chave in refeitas or (baixa is not None and linha.quando <= baixa):
            continue
        ids = abertas.setdefault(chave, [])
        ids += [i for i in linha.correcoes if i not in ids]
    return abertas


def registrar_refeita(
    arquivos: Arquivos,
    rodada_origem: str,
    caso: str,
    rodada_nova: str,
    quando: datetime.datetime,
) -> None:
    ja = any(
        (r.rodada_origem, r.caso, r.versao) == (rodada_origem, caso, None)
        for r in arquivos.ler_linhas(REFEITAS, PeticaoRefeita)
    )
    if not ja:
        arquivos.acrescentar_linha(
            REFEITAS,
            PeticaoRefeita(
                rodada_origem=rodada_origem, caso=caso, rodada_nova=rodada_nova, quando=quando
            ),
        )


def motivo_de_refazer(ids: Sequence[str], correcoes: Sequence[Correcao]) -> str:
    """O `motivo` do pedido de redação da petição refeita: as correções violadas."""
    por_id = {c.id: c for c in correcoes}
    linhas = ["Correções do revisor que a versão anterior desta petição violou:"]
    for i in ids:
        c = por_id.get(i)
        if c is not None:
            tipo = NOMES_DOS_TIPOS[c.classificada.tipo]
            linhas.append(f"- {c.id} ({tipo}): {c.classificada.texto}")
    return "\n".join(linhas) + "\n"


# ---------------------------------------------------------------------------
# Formulário de revisão
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Bloco:
    numero: int
    total: int
    trecho: str  # id do exemplo no banco
    codigo: str
    texto: str
    parte: int = 0  # brief 036: a posição da parte em `ler_marcadores`
    variante: str | None = None  # brief 038: a do banco (classificação, troca) ou a do marcador


def blocos(
    marcada: str,
    rodada: str,
    caso: str,
    banco: elementos.Banco,
    trocados: Mapping[int, str] | None = None,
) -> list[Bloco]:
    """Os trechos da petição na ordem, cada um com o exemplo do banco que o guarda.

    O exemplo é o criado pela parte (`<código>_<rodada>_<caso>_<n>`) ou, se a parte
    usou um exemplo sem mudança, o próprio exemplo de base. Brief 036: a parte trocada
    numa versão nova é guardada pelo exemplo novo (`trocados`: parte → exemplo).
    """
    trocados = trocados or {}
    atribuidos = banco.atribuicoes()  # brief 037: o código validado pelo responsável
    dadas = banco.variantes()  # brief 038: a variante da classificação ou da troca
    existentes = variantes.ids(banco.arquivos)  # brief 043: só a que ainda existe
    lidos: list[tuple[str, str, str, int, str | None]] = []
    for n, parte in enumerate(elementos.ler_marcadores(marcada), start=1):
        if parte.codigo is None:
            continue
        criado = f"{parte.codigo}_{rodada}_{caso}_{n}"
        for candidato in (trocados.get(n), criado, parte.base):
            if candidato is None:
                continue
            exemplo = banco.exemplo(candidato)
            if exemplo is not None:
                do_elemento = existentes.get(atribuidos.get(candidato, parte.codigo), [])
                possiveis = (dadas.get(candidato), parte.variante, exemplo.variante)
                variante = next((v for v in possiveis if v in do_elemento), None)
                lidos.append((candidato, parte.codigo, parte.texto, n, variante))
                break
    return [
        Bloco(
            numero=i,
            total=len(lidos),
            trecho=t,
            codigo=atribuidos.get(t, c),
            texto=x,
            parte=n,
            variante=v,
        )
        for i, (t, c, x, n, v) in enumerate(lidos, start=1)
    ]


def nome_do_elemento(codigo: str, catalogo: CatalogoElementos) -> str:
    if codigo == elementos.SEM_CODIGO:
        return SEM_ELEMENTO
    nomes = {e.codigo: e.nome for e in catalogo.elementos}
    return f"{nomes.get(codigo, codigo)} ({codigo})"


def _titulo_do_bloco(bloco: Bloco, nome: str, atualizado: bool = False) -> str:
    if atualizado:
        nome += f" — {ATUALIZADO}"
    return f"### Trecho {bloco.numero} de {bloco.total} — {nome} <!-- trecho: {bloco.trecho} -->"


def _linhas_da_decisao(decisao: str, motivo: str, versao: str, so_esta: bool = False) -> list[str]:
    motivo_linhas = motivo.split("\n") if motivo else [""]
    versao_linhas = versao.split("\n") if versao else [""]
    return [
        f"{_DECISAO} {decisao}",
        *([f"{_SO_ESTA} sim"] if so_esta else []),
        f"{_MOTIVO} {motivo_linhas[0]}",
        *motivo_linhas[1:],
        f"{_VERSAO} {versao_linhas[0]}",
        *versao_linhas[1:],
    ]


def formulario(
    ficha: FichaEscolha,
    lista: Sequence[Bloco],
    catalogo: CatalogoElementos,
    decisoes: Mapping[str, DecisaoLida] | None = None,
    atualizados: Iterable[str] = (),
    com_erro: Mapping[str, BlocoLido] | None = None,
    falhas: Mapping[str, str] | None = None,
    titulos: Mapping[str, str] | None = None,
) -> str:
    """O formulário; brief 036: com as decisões já escritas e os trechos trocados pelo
    agente marcados no título. Brief 041: o bloco com erro de preenchimento (`com_erro`)
    volta como o responsável o escreveu. Brief 043: `falhas`, trecho → a nota do que o
    agente não conseguiu atualizar, antes do texto do trecho. Brief 046: `titulos`, trecho
    → o nome dele na petição da fábrica, no lugar do nome do elemento."""
    decisoes = decisoes or {}
    titulos = titulos or {}
    falhas = falhas or {}
    com_erro = com_erro or {}
    marcados = set(atualizados)
    linhas = [
        f"# Revisão de {ficha.id} — {ficha.rotulo}",
        "",
        "Em cada trecho, escreva na linha Decisão só aprovo ou reprovo. Ao reprovar, "
        "escreva o motivo do erro na linha Motivo, a versão correta do trecho na linha "
        "Versão correta, ou os dois (cada um pode ter várias linhas). Sem o motivo, a "
        "correção fica só nesta petição. Trecho com a linha Decisão vazia fica para depois.",
        "",
    ]
    for bloco in lista:
        lida = decisoes.get(bloco.trecho)
        escritas = (
            com_erro[bloco.trecho].linhas_escritas(bloco.texto)
            if bloco.trecho in com_erro
            else _linhas_da_decisao(
                lida.decisao or "" if lida else "",
                lida.motivo if lida else "",
                lida.versao if lida else "",
                lida.so_esta if lida else False,
            )
        )
        linhas += [
            _titulo_do_bloco(
                bloco,
                titulos.get(bloco.trecho) or nome_do_elemento(bloco.codigo, catalogo),
                bloco.trecho in marcados,
            ),
            "",
            *([falhas[bloco.trecho], ""] if bloco.trecho in falhas else []),
            bloco.texto,
            "",
            *escritas,
            "",
        ]
    return "\n".join(linhas)


@dataclass(frozen=True)
class DecisaoLida:
    numero: int
    trecho: str
    decisao: Decisao | None  # None: ainda não revisado
    motivo: str
    versao: str = ""  # brief 036: a versão correta escrita pelo responsável
    so_esta: bool = False  # brief 059: a linha "Só esta petição: sim"

    @property
    def fica_na_peticao(self) -> bool:
        """Brief 059: a correção que não vai a nenhuma outra petição, nem é lida pela IA: a
        marcada e a que tem só a versão correta, sem o motivo."""
        return self.decisao == "reprovo" and bool(self.versao) and (self.so_esta or not self.motivo)


@dataclass(frozen=True)
class BlocoLido:
    """Brief 041: um bloco do formulário como está escrito, mesmo com erro."""

    numero: int
    trecho: str
    decisao: Decisao | None
    motivo: str
    versao: str
    erro: str  # vazio: bloco sem erro
    linhas: tuple[str, ...]  # o bloco inteiro, sem o título
    so_esta: bool = False  # brief 059

    @property
    def nota(self) -> str:
        """Brief 043: a nota do agente que não conseguiu atualizar o trecho, se houver."""
        primeira = next((linha for linha in self.linhas if linha.strip()), "")
        return primeira if primeira.startswith(NAO_ATUALIZADO) else ""

    def linhas_escritas(self, texto: str) -> list[str]:
        """O que vem depois do texto do trecho: a decisão, o motivo e a versão correta,
        sem mudar nada."""
        linhas = list(self.linhas)
        while linhas and (not linhas[0].strip() or linhas[0] == self.nota):
            linhas = linhas[1:]
        do_texto = texto.split("\n")  # brief 043: o formulário só quebra linha em `\n`
        while do_texto and not do_texto[-1]:
            do_texto = do_texto[:-1]
        if linhas[: len(do_texto)] == do_texto:
            linhas = linhas[len(do_texto) :]
        elif (onde := _linha_da_decisao(linhas)) is not None:
            linhas = linhas[onde:]
        while linhas and not linhas[0].strip():
            linhas = linhas[1:]
        while linhas and not linhas[-1].strip():
            linhas = linhas[:-1]
        return linhas


def _linha_da_decisao(linhas: Sequence[str]) -> int | None:
    return next((i for i in range(len(linhas) - 1, -1, -1) if linhas[i].startswith(_DECISAO)), None)


def texto_invalido(texto: str) -> str:
    """Vazio se o motivo ou a versão correta pode ir ao formulário; senão, o porquê."""
    for linha in texto.split("\n"):
        if _LINHA_PROIBIDA.match(linha):
            return (
                f"a linha “{linha[:30]}” quebraria o formulário. Mude o começo dela e salve de "
                "novo; o que o senhor escreveu continua no campo"
            )
    return ""


def ler_formulario(texto: str, nome: str) -> tuple[list[DecisaoLida], list[str]]:
    """As decisões do formulário e os erros, cada um com o trecho indicado."""
    lidos = ler_blocos(texto, nome)
    lidas = [
        DecisaoLida(b.numero, b.trecho, b.decisao, b.motivo, b.versao, b.so_esta)
        for b in lidos
        if not b.erro
    ]
    return lidas, [b.erro for b in lidos if b.erro]


def _falta_ao_reprovar(trecho: str, motivo: str, versao: str) -> str:
    """Vazio se a reprovação tem o que o trecho exige; senão, o que falta. Brief 046: o
    cartão geral exige o motivo, e o das amostras não exige nada."""
    especie = revisao_fabrica.especie_do_trecho(trecho)
    if especie == "amostra" or motivo:
        return ""
    if especie == "geral":
        return "reprovo sem motivo: neste cartão o motivo é obrigatório"
    return "" if versao else "reprovo sem motivo e sem versão correta"


def ler_blocos(texto: str, nome: str) -> list[BlocoLido]:
    """Todos os blocos do formulário, também os com erro (brief 041): o motivo e a versão
    correta são lidos mesmo quando a decisão não é reconhecida."""
    lidos: list[BlocoLido] = []
    atual: tuple[int, str] | None = None
    linhas: list[str] = []

    def fechar() -> None:
        if atual is None:
            return
        numero, trecho = atual
        onde = _linha_da_decisao(linhas)
        palavra = linhas[onde][len(_DECISAO) :].strip() if onde is not None else ""
        motivo_linhas: list[str] = []
        versao_linhas: list[str] = []
        so_esta = ""
        onde_esta = ""
        for linha in linhas[onde + 1 if onde is not None else 0 :]:
            if linha.startswith(_SO_ESTA) and not onde_esta:  # brief 059
                so_esta = linha[len(_SO_ESTA) :].strip().lower().rstrip(".!")
            elif linha.startswith(_VERSAO):
                onde_esta = "versao"
                versao_linhas.append(linha[len(_VERSAO) :])
            elif linha.startswith(_MOTIVO) and onde_esta != "versao":
                onde_esta = "motivo"
                motivo_linhas.append(linha[len(_MOTIVO) :])
            elif onde_esta == "motivo":
                motivo_linhas.append(linha)
            elif onde_esta == "versao":
                versao_linhas.append(linha)
        motivo = "\n".join(motivo_linhas).strip()
        versao = "\n".join(versao_linhas).strip()
        chave = palavra.lower().rstrip(".!")
        decisao: Decisao | None = None
        erro = ""
        if onde is None:
            erro = f"falta a linha {_DECISAO}"
        elif chave in APROVO:
            decisao = "aprovo"
        elif chave in REPROVO:
            decisao = "reprovo"
        elif chave:
            erro = f"decisão {palavra!r} não é aprovo nem reprovo"
        if so_esta not in ("", "sim", "não", "nao"):
            erro = erro or f"linha {_SO_ESTA} com {so_esta!r}: escreva sim ou tire a linha"
        elif decisao == "reprovo" and so_esta == "sim" and not versao:
            erro = SO_ESTA_SEM_VERSAO
        elif decisao == "reprovo" and (falta := _falta_ao_reprovar(trecho, motivo, versao)):
            erro = falta
        elif decisao == "reprovo" and (porque := texto_invalido(versao)):
            erro = f"versão correta com erro ({porque})"
        lidos.append(
            BlocoLido(
                numero=numero,
                trecho=trecho,
                decisao=None if erro else decisao,
                motivo=motivo,
                versao=versao,
                erro=f"{nome}, trecho {numero}: {erro}" if erro else "",
                linhas=tuple(linhas),
                so_esta=so_esta == "sim",
            )
        )

    for linha in texto.removesuffix("\n").split("\n"):  # brief 043: não em U+2028
        cabecalho = _BLOCO.match(linha)
        if cabecalho:
            fechar()
            atual, linhas = (int(cabecalho.group(1)), cabecalho.group(3)), []
        elif atual is not None:
            linhas.append(linha)
    fechar()
    return lidos


# ---------------------------------------------------------------------------
# Pasta de aprovação (fora de `saida/`)
# ---------------------------------------------------------------------------


def _gravar(caminho: Path, texto: str, sobrescrever: bool = False) -> bool:
    """Grava num temporário e renomeia; sem `sobrescrever`, não toca no que existe."""
    if caminho.exists() and not sobrescrever:
        return False
    caminho.parent.mkdir(parents=True, exist_ok=True)
    temporario = caminho.with_name(f".{caminho.name}.tmp-{secrets.token_hex(6)}")
    with temporario.open("x", encoding="utf-8") as saida:
        saida.write(texto)
        saida.flush()
        os.fsync(saida.fileno())
    os.replace(temporario, caminho)
    return True


@contextmanager
def travar_pagina(arquivos: Arquivos) -> Iterator[None]:
    """Brief 046: presa enquanto a página está aberta, para o outro comando saber que é
    ela que ocupa a fábrica. O sistema a solta quando o processo termina."""
    caminho = arquivos.raiz / PAGINA_ABERTA
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with caminho.open("a") as trava:
        fcntl.flock(trava.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            yield
        finally:
            fcntl.flock(trava.fileno(), fcntl.LOCK_UN)


def pagina_aberta(arquivos: Arquivos) -> bool:
    caminho = arquivos.raiz / PAGINA_ABERTA
    if not caminho.is_file():
        return False
    with caminho.open("a") as trava:
        try:
            fcntl.flock(trava.fileno(), fcntl.LOCK_SH | fcntl.LOCK_NB)
        except BlockingIOError:
            return True
        fcntl.flock(trava.fileno(), fcntl.LOCK_UN)
        return False


def _slug(texto: str) -> str:
    sem_acento = "".join(
        c for c in unicodedata.normalize("NFKD", texto) if not unicodedata.combining(c)
    )
    return re.sub(r"[^a-z0-9]+", "_", sem_acento.lower()).strip("_")


def nome_da_peticao(ficha: FichaEscolha) -> str:
    return f"{ficha.id}_{ficha.tipo}_{_slug(ficha.materia)}.md"


def nome_do_formulario(caso: str) -> str:
    return f"{caso}_revisao.md"


def pasta_de_aprovacao(arquivos: Arquivos, rodada: str) -> Path:
    return arquivos.raiz / PASTA_APROVACAO / rodada


def _aprovadas(arquivos: Arquivos, rodada: str) -> list[FichaEscolha]:
    pasta = f"{PASTA_BASE}/{rodada}/aprovadas"
    return [
        arquivos.ler_json(c, FichaEscolha) for c in arquivos.listar(pasta, "*_ficha_escolha.json")
    ]


def _mover_para_refazer(pasta: Path, nome: str) -> None:
    origem = pasta / nome
    destino = pasta / A_REFAZER / nome
    if origem.exists() and not destino.exists():
        destino.parent.mkdir(parents=True, exist_ok=True)
        os.replace(origem, destino)


@dataclass(frozen=True)
class Preparo:
    pasta: Path
    peticoes: int
    formularios_novos: int


def preparar(rodada: str, servicos: Servicos) -> Preparo:
    """Grava a pasta de aprovação da rodada a partir de `saida/base/<rodada>/aprovadas/`.

    Não chama a API; o formulário que já existe não é sobrescrito.
    """
    _rodada(rodada)
    arquivos = servicos.arquivos
    fichas = _aprovadas(arquivos, rodada)
    if not fichas:
        raise ErroRevisao(f"a rodada {rodada} não tem petição aprovada")
    pasta = pasta_de_aprovacao(arquivos, rodada)
    banco = elementos.Banco(arquivos)
    catalogo = elementos.ler_catalogo_gravado(arquivos)
    abertas = a_refazer_abertas(arquivos)
    novos = 0
    for ficha in fichas:
        nome = nome_da_peticao(ficha)
        # Brief 036: a vitrine mostra a versão mais nova da petição.
        versao, lista = atualizacao.blocos_atuais(arquivos, rodada, ficha.id, banco)
        limpa = f"{MARCA}\n\n{elementos.sem_marcadores(versao.marcada)}"
        if (rodada, ficha.id) in abertas:
            _mover_para_refazer(pasta, nome)
            if not (pasta / A_REFAZER / nome).exists():
                _gravar(pasta / A_REFAZER / nome, limpa)
        elif not (pasta / A_REFAZER / nome).exists():
            _gravar(pasta / nome, limpa)
        aplicadas = (
            {}
            if atualizacao.reprovada_inteira(arquivos, rodada, ficha.id)
            else _decisoes_do_banco(banco, rodada, ficha.id, lista)
        )
        texto = _formulario_da_versao(arquivos, rodada, ficha, lista, catalogo, aplicadas)
        if _gravar(pasta / nome_do_formulario(ficha.id), texto):
            novos += 1
    _leia_me(arquivos, rodada, fichas, pasta, abertas)
    return Preparo(pasta=pasta, peticoes=len(fichas), formularios_novos=novos)


def _decisoes_do_banco(
    banco: elementos.Banco, rodada: str, caso: str, lista: Sequence[Bloco]
) -> dict[str, DecisaoLida]:
    """Brief 041: as decisões já aplicadas, para o formulário gravado do zero. Sem elas,
    as linhas vazias contariam como decisões desfeitas pelo responsável."""
    ultimas = banco.ultimas_decisoes()
    lidas: dict[str, DecisaoLida] = {}
    for bloco in lista:
        ultima = ultimas.get((bloco.trecho, rodada, caso))
        if ultima is None:
            continue
        decisao = _DECISAO_DO_EVENTO.get(ultima.evento)
        motivo = ultima.motivo if decisao == "reprovo" else ""
        lidas[bloco.trecho] = DecisaoLida(bloco.numero, bloco.trecho, decisao, motivo)
    return lidas


def _formulario_da_versao(
    arquivos: Arquivos,
    rodada: str,
    ficha: FichaEscolha,
    lista: Sequence[Bloco],
    catalogo: CatalogoElementos,
    anteriores: Mapping[str, DecisaoLida],
    com_erro: Mapping[str, BlocoLido] | None = None,
) -> str:
    """O formulário da versão mais nova: decisões mantidas, a versão correta do
    responsável aprovada e os trechos do agente marcados (brief 036)."""
    decisoes = dict(anteriores)
    origens = atualizacao.origens_da_peticao(arquivos, rodada, ficha.id)
    for o in origens:
        if o.origem == "versao_correta" and o.trecho_novo not in decisoes:
            decisoes[o.trecho_novo] = DecisaoLida(0, o.trecho_novo, "aprovo", "")
    atualizados = [o.trecho_novo for o in origens if o.origem == "correcao"]
    falhas = notas_do_agente(arquivos, rodada, ficha.id)
    return formulario(ficha, lista, catalogo, decisoes, atualizados, com_erro, falhas)


def notas_do_agente(arquivos: Arquivos, rodada: str, caso: str) -> dict[str, str]:
    """Brief 043: trecho → a nota da última atualização que o agente não conseguiu fazer."""
    return {
        a.trecho: f"{NAO_ATUALIZADO} ({a.origem}): {elementos.normalizar(a.motivo)}"
        for a in arquivos.ler_linhas(atualizacao.ATUALIZACOES, AtualizacaoTrecho)
        if (a.rodada, a.caso, a.situacao) == (rodada, caso, "a_revisar")
    }


def _voltar_a_revisar(
    rodada: str,
    caso: str,
    escritos: Mapping[str, BlocoLido],
    anteriores: dict[str, DecisaoLida],
    servicos: Servicos,
    banco: elementos.Banco,
) -> None:
    """Brief 043: a aprovação do trecho que o agente tentou mudar e não conseguiu fica sem
    efeito, no formulário e no banco, uma vez por falha: a nota escrita no bloco diz que a
    falha já foi tratada. A reprovação do responsável continua."""
    for trecho, nota in notas_do_agente(servicos.arquivos, rodada, caso).items():
        lida, escrito = anteriores.get(trecho), escritos.get(trecho)
        if lida is None or escrito is None or escrito.nota == nota or lida.decisao != "aprovo":
            continue
        anteriores[trecho] = replace(lida, decisao=None)
        ultima = banco.ultimas_decisoes().get((trecho, rodada, caso))
        if ultima is not None and ultima.evento == "aprovado_pelo_responsavel":
            _evento(banco, trecho, "decisao_desfeita", rodada, caso, servicos, motivo=nota)


def atualizar_pasta(rodada: str, caso: str, servicos: Servicos) -> list[str]:
    """Brief 036: a petição e o formulário da pasta de aprovação na versão mais nova.

    Trechos que não mudaram mantêm a decisão, também a escrita com erro; os trocados pelo
    agente voltam a "a revisar". Brief 041: o motivo e a versão correta escritos no trecho
    trocado passam para o novo, com a decisão vazia. Devolve um aviso por trecho trocado
    que tinha decisão ou texto ainda não aplicados.
    """
    arquivos = servicos.arquivos
    pasta = pasta_de_aprovacao(arquivos, rodada)
    if not pasta.is_dir():
        return []
    ficha = _ficha(arquivos, rodada, caso)
    banco = elementos.Banco(arquivos)
    catalogo = elementos.ler_catalogo_gravado(arquivos)
    versao, lista = atualizacao.blocos_atuais(arquivos, rodada, caso, banco)
    caminho = pasta / nome_do_formulario(caso)
    anteriores: dict[str, DecisaoLida] = {}
    com_erro: dict[str, BlocoLido] = {}
    avisos: list[str] = []
    if caminho.exists():
        escritos = {
            b.trecho: b for b in ler_blocos(caminho.read_text(encoding="utf-8"), caminho.name)
        }
        for b in escritos.values():
            if b.erro:
                com_erro[b.trecho] = b
            else:
                anteriores[b.trecho] = DecisaoLida(
                    b.numero, b.trecho, b.decisao, b.motivo, b.versao, b.so_esta
                )
        origens = atualizacao.origens_da_peticao(arquivos, rodada, caso)
        ultimas = banco.ultimas_decisoes()
        for bloco in lista:
            achado = _escrito_antes_da_troca(bloco.trecho, escritos, origens)
            if achado is None:
                continue
            antigo, primeira = achado
            if primeira.origem == "versao_correta":
                mudada = _mudou_depois_da_versao(bloco, antigo, primeira)
                if mudada is not None:
                    anteriores[bloco.trecho] = mudada
                    avisos.append(
                        f"rodada {rodada}, {caso}, trecho {bloco.numero} (`{bloco.trecho}`): a "
                        "versão correta escrita antes já entrou na petição, e o que foi escrito "
                        "depois da interrupção passou para o trecho novo"
                    )
                continue
            if primeira.origem in atualizacao.SEM_IA - {"enderecamento"}:  # brief 054
                ultima = ultimas.get((bloco.trecho, rodada, caso))
                anteriores[bloco.trecho] = _com_a_correcao(bloco, antigo, primeira, ultima)
                if antigo.erro or antigo.decisao == "reprovo":
                    avisos.append(
                        f"rodada {rodada}, {caso}, trecho {bloco.numero} (`{bloco.trecho}`): "
                        f"{primeira.causa} mudou o trecho, que tinha uma reprovação ainda não "
                        "aplicada; a decisão ficou vazia, e o que estava escrito continua no "
                        "formulário"
                    )
                continue
            if primeira.origem == "enderecamento":
                anteriores[bloco.trecho] = _com_a_formula(bloco, antigo, primeira)
                if antigo.erro or antigo.decisao == "reprovo":
                    avisos.append(
                        f"rodada {rodada}, {caso}, trecho {bloco.numero} (`{bloco.trecho}`): o "
                        "endereçamento reprovado foi trocado pela fórmula do tipo; a decisão "
                        "ficou vazia, e o que estava escrito continua no formulário"
                    )
                continue
            anteriores[bloco.trecho] = DecisaoLida(
                bloco.numero, bloco.trecho, None, antigo.motivo, antigo.versao, antigo.so_esta
            )
            pendente = _nao_aplicado(antigo, ultimas.get((antigo.trecho, rodada, caso)), origens)
            if pendente:
                avisos.append(
                    f"rodada {rodada}, {caso}, trecho {bloco.numero} (`{bloco.trecho}`): o "
                    f"agente trocou o trecho, que tinha {pendente}, não aplicada; confira de novo"
                    + (
                        " (o texto escrito continua no formulário)"
                        if antigo.motivo or antigo.versao
                        else ""
                    )
                )
        _voltar_a_revisar(rodada, caso, escritos, anteriores, servicos, banco)
    texto = _formulario_da_versao(arquivos, rodada, ficha, lista, catalogo, anteriores, com_erro)
    _regravar(caminho, texto, servicos.relogio())
    nome = nome_da_peticao(ficha)
    destino = pasta / A_REFAZER / nome if (pasta / A_REFAZER / nome).exists() else pasta / nome
    _gravar(destino, f"{MARCA}\n\n{elementos.sem_marcadores(versao.marcada)}", sobrescrever=True)
    return avisos


def _escrito_antes_da_troca(
    trecho: str, escritos: Mapping[str, BlocoLido], origens: Sequence[OrigemVersao]
) -> tuple[BlocoLido, OrigemVersao] | None:
    """O bloco do formulário que o trecho novo substitui e a troca que o tirou da petição."""
    atual: str = trecho
    origem: OrigemVersao | None = None
    for o in reversed(origens):  # da troca mais nova para a mais antiga
        if atual in escritos:
            break
        if o.trecho_novo == atual:
            atual, origem = o.trecho_antigo, o
    if origem is None or atual not in escritos:
        return None
    return escritos[atual], origem


def _com_a_formula(bloco: Bloco, antigo: BlocoLido, troca: OrigemVersao) -> DecisaoLida:
    """Brief 043: o endereçamento trocado pela fórmula do tipo. O aprovado continua
    aprovado; no reprovado a decisão fica vazia, porque o texto reprovado saiu."""
    aprovado = antigo.decisao == "aprovo" and not antigo.erro and bloco.trecho == troca.trecho_novo
    return DecisaoLida(
        bloco.numero,
        bloco.trecho,
        "aprovo" if aprovado else None,
        antigo.motivo,
        antigo.versao,
        antigo.so_esta,
    )


def _com_a_correcao(
    bloco: Bloco, antigo: BlocoLido, troca: OrigemVersao, ultima: EventoExemplo | None
) -> DecisaoLida:
    """Brief 054: a troca sem IA mantém a aprovação, também a que ainda não foi aplicada;
    o desfazer e o refazer trazem a decisão do trecho que volta."""
    do_banco = ultima is not None and ultima.evento == "aprovado_pelo_responsavel"
    na_pagina = (
        troca.restaura is None
        and antigo.decisao == "aprovo"
        and not antigo.erro
        and bloco.trecho == troca.trecho_novo
    )
    decisao: Decisao | None = "aprovo" if do_banco or na_pagina else None
    return DecisaoLida(
        bloco.numero, bloco.trecho, decisao, antigo.motivo, antigo.versao, antigo.so_esta
    )


def _mudou_depois_da_versao(
    bloco: Bloco, antigo: BlocoLido, versao: OrigemVersao
) -> DecisaoLida | None:
    """Brief 043: o formulário ainda traz o trecho que a versão correta trocou. Nada
    mudou nele: a versão já foi aplicada, e não há o que herdar (None). O responsável
    escreveu outra versão correta antes de retomar: ela passa a valer sobre o trecho
    novo. Outra mudança: o texto fica, e a decisão volta a ele."""
    outro_motivo = bool(versao.motivo) and antigo.motivo not in ("", versao.motivo)
    mesma_versao = antigo.versao.strip() == versao.texto_novo.strip()
    if antigo.decisao == "reprovo" and mesma_versao and not outro_motivo:
        return None
    motivo = antigo.motivo if outro_motivo or not versao.motivo else ""
    decisao: Decisao | None = None
    if antigo.decisao == "reprovo" and antigo.versao and not mesma_versao:
        decisao = "reprovo" if bloco.trecho == versao.trecho_novo else None
        if decisao is not None:  # brief 059: sem o motivo, ela ficaria só nesta petição
            motivo = antigo.motivo
    return DecisaoLida(bloco.numero, bloco.trecho, decisao, motivo, antigo.versao, antigo.so_esta)


def _regravar(caminho: Path, texto: str, quando: datetime.datetime) -> bool:
    """Regrava com a cópia do anterior em `.historico/`; igual ao que está, não grava."""
    if caminho.is_file() and caminho.read_text(encoding="utf-8") == texto:
        return False
    _guardar_copia(caminho, quando)
    return _gravar(caminho, texto, sobrescrever=True)


def acertar_pastas(servicos: Servicos) -> list[str]:
    """Brief 043: no começo de cada aplicação, os formulários e as petições de todas as
    pastas de aprovação na versão mais nova. Uma interrupção pode tê-los deixado atrás."""
    arquivos = servicos.arquivos
    banco = elementos.Banco(arquivos)
    avisos: list[str] = []
    for rodada, ficha in atualizacao.peticoes(arquivos):
        pasta = pasta_de_aprovacao(arquivos, rodada)
        caminho = pasta / nome_do_formulario(ficha.id)
        notas = notas_do_agente(arquivos, rodada, ficha.id)
        mudadas = atualizacao.origens_da_peticao(arquivos, rodada, ficha.id)
        if not caminho.is_file() or not (notas or mudadas):
            continue
        versao, lista = atualizacao.blocos_atuais(arquivos, rodada, ficha.id, banco)
        lidos = ler_blocos(caminho.read_text(encoding="utf-8"), caminho.name)
        nome = nome_da_peticao(ficha)
        gravada = next((p for p in (pasta / A_REFAZER / nome, pasta / nome) if p.is_file()), None)
        limpa = f"{MARCA}\n\n{elementos.sem_marcadores(versao.marcada)}"
        faltam_notas = any(b.nota != notas.get(b.trecho, "") for b in lidos)
        if (
            [b.trecho for b in lidos] != [b.trecho for b in lista]
            or faltam_notas
            or (gravada is not None and gravada.read_text(encoding="utf-8") != limpa)
        ):
            avisos += atualizar_pasta(rodada, ficha.id, servicos)
    return avisos


def _texto_nao_aplicado(
    lida: BlocoLido | DecisaoLida, ultima: EventoExemplo | None, origens: Sequence[OrigemVersao]
) -> bool:
    """O motivo ou a versão correta escritos não são os da última decisão aplicada."""
    motivo_aplicado = ultima.motivo if ultima is not None else ""
    if lida.motivo and lida.motivo != motivo_aplicado:
        return True
    return bool(lida.versao) and not any(
        o.origem == "versao_correta" and o.trecho_antigo == lida.trecho for o in origens
    )


def _nao_aplicado(
    b: BlocoLido, ultima: EventoExemplo | None, origens: Sequence[OrigemVersao]
) -> str:
    """O que havia de não aplicado no bloco, para o aviso; vazio se nada."""
    aplicada = _DECISAO_DO_EVENTO.get(ultima.evento) if ultima is not None else None
    if b.erro:
        return "decisão com erro de preenchimento"
    if b.decisao is not None and b.decisao != aplicada:
        return f"a decisão {b.decisao}"
    if _texto_nao_aplicado(b, ultima, origens):
        return "correção escrita"
    return ""


def salvar_decisao(
    arquivos: Arquivos,
    rodada: str,
    caso: str,
    trecho: str,
    decisao: str,
    motivo: str,
    versao: str,
    lido: tuple[str, str, str] | None = None,
    so_esta: bool | None = None,
) -> tuple[str, str, str]:
    """Brief 036: grava uma decisão no formulário, na hora (a página usa isto).

    `decisao` vazia desfaz a decisão do trecho. Reprovar exige o motivo, a versão
    correta ou os dois. Correção depois da primeira abertura: trocar ou desfazer a
    decisão nunca apaga o texto escrito; sem motivo e sem versão no pedido, ficam os
    do formulário. Antes de gravar, a versão anterior do formulário vai para
    `.historico/`.

    Brief 041: `lido` é a decisão, o motivo e a versão que a página leu; se o formulário
    já tem outra coisa, nada é gravado (`TrechoMudou`). Devolve os três como ficaram.

    Brief 059: `so_esta` põe ou tira a marca "Só esta petição"; None, ao sair do campo,
    deixa a que está no formulário.
    """
    if revisao_fabrica.da_fabrica(rodada):  # brief 046
        revisao_fabrica.conferir_peticao(rodada, caso, arquivos)
    else:
        _rodada(rodada)
        if not CASO.match(caso):
            raise ErroRevisao(f"petição {caso!r}: B e dois dígitos (B01, B02...)")
    if decisao not in ("aprovo", "reprovo", ""):
        raise ErroRevisao(f"decisão {decisao!r}: aprovo, reprovo ou vazia")
    motivo, versao = motivo.strip(), versao.strip()
    caminho = pasta_de_aprovacao(arquivos, rodada) / nome_do_formulario(caso)
    if not caminho.is_file():
        raise ErroRevisao(f"{caso}: não há formulário de revisão na rodada {rodada}")
    texto_atual = caminho.read_text(encoding="utf-8")
    escrita = next((b for b in ler_blocos(texto_atual, caminho.name) if b.trecho == trecho), None)
    if escrita is not None and lido is not None:
        agora = (escrita.decisao or "", escrita.motivo, escrita.versao)
        if agora != lido:
            raise TrechoMudou(
                "este trecho mudou depois que a página foi aberta; nada foi gravado. No "
                f"formulário agora: decisão: {agora[0] or '(vazia)'}; motivo: "
                f"{agora[1] or '(vazio)'}; versão correta: {agora[2] or '(vazia)'}"
            )
    if not motivo and not versao and escrita is not None:
        motivo, versao = escrita.motivo, escrita.versao
    if so_esta is None:
        so_esta = escrita is not None and escrita.so_esta
    if decisao == "reprovo" and so_esta and not versao:
        raise ErroRevisao(SO_ESTA_SEM_VERSAO)
    if decisao == "reprovo" and _falta_ao_reprovar(trecho, motivo, versao):
        if revisao_fabrica.especie_do_trecho(trecho) == "geral":
            raise ErroRevisao("ao reprovar este cartão, escreva o motivo")
        raise ErroRevisao("ao reprovar, preencha o motivo do erro, a versão correta ou os dois")
    for nome_campo, texto in (("motivo", motivo), ("versão correta", versao)):
        porque = texto_invalido(texto)
        if porque:
            raise ErroRevisao(f"{nome_campo}: {porque}")
    linhas = texto_atual.split("\n")
    inicio = next(
        (
            i
            for i, linha in enumerate(linhas)
            if (achado := _BLOCO.match(linha)) and achado.group(3) == trecho
        ),
        None,
    )
    if inicio is None:
        raise ErroRevisao(f"{caso}: o trecho {trecho} não está no formulário")
    fim = next((i for i in range(inicio + 1, len(linhas)) if _BLOCO.match(linhas[i])), len(linhas))
    onde = next((i for i in range(fim - 1, inicio, -1) if linhas[i].startswith(_DECISAO)), None)
    if onde is None:
        raise ErroRevisao(f"{caso}, trecho {trecho}: falta a linha {_DECISAO}")
    escritas = _linhas_da_decisao(decisao, motivo, versao, so_esta)
    novas = [*linhas[:onde], *escritas, "", *linhas[fim:]]
    _guardar_copia(caminho, arquivos.relogio())
    _gravar(caminho, "\n".join(novas), sobrescrever=True)
    return decisao, motivo, versao


# ---------------------------------------------------------------------------
# Os dois avisos antes de salvar (brief 059): do programa, de graça, e não impedem
# ---------------------------------------------------------------------------

JA_CORRIGIDO = (
    "Este trecho já foi corrigido por esse motivo. Se o texto está certo, clique em Aprovar."
)
_CNPJ_COM_LETRAS = re.compile(
    r"(?<!\w)[0-9A-Z]{2}\.[0-9A-Z]{3}\.[0-9A-Z]{3}/[0-9A-Z]{4}-\d{2}(?!\d)"
)
_DATA_ISO = re.compile(r"(?<!\d)(\d{4})-(\d{2})-(\d{2})(?!\d)")
_DATA_POR_EXTENSO = re.compile(r"(\d{1,2})º?\s+de\s+(\w+)\s+de\s+(\d{4})")
_MESES = "janeiro fevereiro marco abril maio junho julho agosto setembro outubro novembro dezembro"


def _dados_do_texto(texto: str) -> dict[tuple[str, str], str]:
    """O valor em reais, a data, o CPF, o CNPJ e o número de processo, na ordem do texto: a
    forma que se compara → como está escrito."""
    achados: list[tuple[int, tuple[str, str], str]] = []
    for m in norm._EM_REAIS.finditer(texto):
        achados.append((m.start(), ("valor", str(norm.centavos_em_algarismos(m.group()))), m[0]))
    padroes = dict(base.PADROES)
    for nome in ("CPF", "CNPJ", "número de processo"):
        for m in padroes[nome].finditer(texto):
            achados.append((m.start(), ("documento", norm.so_digitos_e_letras(m[0])), m[0]))
    for m in _CNPJ_COM_LETRAS.finditer(texto):
        achados.append((m.start(), ("documento", norm.so_digitos_e_letras(m[0])), m[0]))
    for m in padroes["data"].finditer(texto):
        dia, mes, ano = m[0].split("/")
        achados.append((m.start(), _data(f"20{ano}" if len(ano) == 2 else ano, mes, dia), m[0]))
    for m in _DATA_ISO.finditer(texto):
        achados.append((m.start(), _data(*m.groups()), m[0]))
    meses = _MESES.split()
    for m in padroes["data por extenso"].finditer(texto):
        lida = _DATA_POR_EXTENSO.match(norm.comparavel(m[0]))
        if lida is not None and lida[2] in meses:
            achados.append(
                (m.start(), _data(lida[3], str(meses.index(lida[2]) + 1), lida[1]), m[0])
            )
    dados: dict[tuple[str, str], str] = {}
    for _, chave, escrito in sorted(achados):
        dados.setdefault(chave, escrito)
    return dados


def _data(ano: str, mes: str, dia: str) -> tuple[str, str]:
    return "data", f"{ano}-{int(mes):02d}-{int(dia):02d}"


def dados_da_peticao(arquivos: Arquivos, rodada: str, caso: str) -> set[tuple[str, str]]:
    """Os dados que a petição e a ficha dela trazem."""
    if revisao_fabrica.da_fabrica(rodada):
        texto = revisao_fabrica.texto_da_peticao(caso, arquivos)
        ficha = revisao_fabrica.ficha_da_peticao(caso, arquivos).model_dump_json()
        centavos = {("valor", x) for x in re.findall(r'"\w*centavos":\s*(\d+)', ficha)}
    else:
        texto = atualizacao.versao_atual(arquivos, rodada, caso).marcada
        ficha = "\n".join(
            [
                _ficha(arquivos, rodada, caso).model_dump_json(),
                atualizacao._caso(arquivos, caso).model_dump_json(),
            ]
        )
        centavos = set()
    return {*_dados_do_texto(f"{texto}\n{ficha}"), *centavos}


def dados_de_outra_peticao(versao: str, da_peticao: Collection[tuple[str, str]]) -> list[str]:
    """Brief 059, seção 6: o texto pode ser o de outra petição, colado aqui por engano."""
    return [
        f"{escrito} não aparece nesta petição. Confira se o texto é mesmo desta."
        for chave, escrito in _dados_do_texto(versao).items()
        if chave not in da_peticao
    ]


def _motivos_da_troca(o: OrigemVersao, arquivos: Arquivos) -> list[str]:
    """O que o responsável escreveu ao fazer a correção que trocou o trecho."""
    correcoes = {c.id: c.motivo for c in ler_correcoes(arquivos)}
    if o.origem == "versao_correta":
        return [o.motivo, correcoes.get(o.correcao or "", "")]
    da_versao = [
        v.motivo
        for v in atualizacao.todas_as_origens(arquivos)
        if v.origem == "versao_correta" and v.causa == o.causa
    ]
    return [correcoes.get(o.causa, ""), *da_versao]


def ja_corrigido(
    arquivos: Arquivos, rodada: str, caso: str, trecho: str, motivo: str, versao: str
) -> bool:
    """Brief 059, seção 6: a reprovação só repete o motivo da correção que já mudou este
    trecho. A petição da fábrica não ganha versão nova, e nela nada foi corrigido."""

    def igualar(texto: str) -> str:
        return norm.comparavel(texto).strip(" .;")

    if not motivo.strip() or versao.strip() or revisao_fabrica.da_fabrica(rodada):
        return False
    caminho = pasta_de_aprovacao(arquivos, rodada) / nome_do_formulario(caso)
    lidos = ler_blocos(caminho.read_text(encoding="utf-8"), nome_do_formulario(caso))
    escrito = next((b for b in lidos if b.trecho == trecho), None)
    if escrito is not None and escrito.decisao == "reprovo":
        if igualar(escrito.motivo) == igualar(motivo):
            return False  # o responsável já confirmou
    atual, desfeitas = trecho, set()
    for o in reversed(atualizacao.origens_da_peticao(arquivos, rodada, caso)):
        if o.trecho_novo != atual:
            continue
        atual = o.trecho_antigo
        if o.origem == "desfazer":
            desfeitas.add(o.causa)
        elif o.causa in desfeitas:
            desfeitas.discard(o.causa)
        elif igualar(motivo) in {igualar(m) for m in _motivos_da_troca(o, arquivos) if m}:
            return True
    return False


HISTORICO = ".historico"


def renomear_trechos(
    arquivos: Arquivos,
    rodada: str,
    caso: str,
    codigos: Mapping[str, str],
    catalogo: CatalogoElementos,
) -> None:
    """Brief 037: o título dos trechos ligados (ou desligados) a um elemento validado.

    Só o título muda; o texto e a decisão do trecho continuam. Cópia antes de gravar.
    """
    caminho = pasta_de_aprovacao(arquivos, rodada) / nome_do_formulario(caso)
    if not caminho.is_file():
        return
    linhas = caminho.read_text(encoding="utf-8").split("\n")
    mudou = False
    for i, linha in enumerate(linhas):
        achado = _BLOCO.match(linha)
        if not achado or achado.group(3) not in codigos:
            continue
        bloco = Bloco(
            numero=int(achado.group(1)),
            total=int(achado.group(2)),
            trecho=achado.group(3),
            codigo=codigos[achado.group(3)],
            texto="",
        )
        nome = nome_do_elemento(bloco.codigo, catalogo)
        novo = _titulo_do_bloco(bloco, nome, f" — {ATUALIZADO} <!--" in linha)
        if novo != linha:
            linhas[i], mudou = novo, True
    if mudou:
        _guardar_copia(caminho, arquivos.relogio())
        _gravar(caminho, "\n".join(linhas), sobrescrever=True)


def _guardar_copia(caminho: Path, quando: datetime.datetime) -> Path | None:
    """O formulário como está, em `.historico/<id>_revisao_<data e hora>.md`, antes de
    ser regravado. As cópias nunca são apagadas nem sobrescritas pelo programa."""
    if not caminho.is_file():
        return None
    pasta = caminho.parent / HISTORICO
    carimbo = quando.astimezone().strftime("%Y-%m-%d_%H-%M-%S-%f")  # na hora local do Mac
    base_nome = f"{caminho.stem}_{carimbo}"
    destino = pasta / f"{base_nome}.md"
    numero = 1
    while destino.exists():
        numero += 1
        destino = pasta / f"{base_nome}_{numero}.md"
    _gravar(destino, caminho.read_text(encoding="utf-8"))
    return destino


def _leia_me(
    arquivos: Arquivos,
    rodada: str,
    fichas: Sequence[FichaEscolha],
    pasta: Path,
    abertas: dict[tuple[str, str], list[str]],
) -> None:
    linhas = [f"# Petições para aprovar — rodada {rodada}", "", "## Petições", ""]
    a_refazer: list[str] = []
    situacoes = pendencia.situacoes(arquivos)  # brief 044: o mesmo número da página
    for ficha in fichas:
        nome = nome_da_peticao(ficha)
        if (rodada, ficha.id) in abertas:
            arquivo = f"{A_REFAZER}/{nome}"
            a_refazer.append(f"- `{arquivo}`: viola {', '.join(abertas[(rodada, ficha.id)])}")
        else:
            arquivo = nome
        linhas.append(
            f"- `{arquivo}` — tipo: {ficha.rotulo}; matéria: {ficha.materia}; "
            f"tese: {ficha.tese}; a revisar: {pendencia.a_revisar(situacoes, rodada, ficha.id)}"
        )
    linhas += ["", "## A refazer", "", *(a_refazer or ["- nenhuma"]), ""]
    linhas += [
        "## Como revisar",
        "",
        "1. Leia a petição. No arquivo `<id>_revisao.md` dela, escreva `aprovo` ou "
        "`reprovo` na linha Decisão de cada trecho; ao reprovar, escreva o motivo na linha "
        "Motivo, a versão correta na linha Versão correta, ou os dois. Pode revisar só "
        "alguns trechos e continuar depois. Ou, no navegador: "
        f"`uv run python -m fabrica revisar --rodada {rodada}`.",
        "2. No Terminal, na pasta do projeto, rode:",
        "",
        f"   uv run python -m fabrica revisao --aplicar --rodada {rodada}",
        "",
        "   O trecho aprovado vira modelo para os trechos parecidos das outras petições. "
        "O reprovado com motivo vira uma correção, que a IA lê (custa centavos) e leva às "
        "petições que já existem; nas próximas, ela só vale depois que o senhor a aprovar, "
        "na aba Guardrails da página. O reprovado só com a versão correta, ou com a linha "
        "`Só esta petição: sim` depois de Decisão, muda só esta petição, sem IA.",
        f"3. Leia `{RESULTADO}`: as correções criadas e as petições que precisam ser refeitas.",
        "4. Para refazer essas petições, numa rodada nova (por exemplo b02):",
        "",
        "   uv run python -m fabrica base --rodada b02 --refazer",
        "",
    ]
    _gravar(pasta / LEIA_ME, "\n".join(linhas), sobrescrever=True)


def _refazer_leia_mes(
    arquivos: Arquivos, rodadas: Iterable[str], abertas: dict[tuple[str, str], list[str]]
) -> None:
    for rodada in sorted(rodadas):
        fichas = _aprovadas(arquivos, rodada)
        pasta = pasta_de_aprovacao(arquivos, rodada)
        if fichas and pasta.is_dir():
            _leia_me(arquivos, rodada, fichas, pasta, abertas)


# ---------------------------------------------------------------------------
# Aplicar a revisão
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class NoBanco:
    """Brief 054: em quantas petições uma correção fez cada coisa."""

    causa: str
    contas: dict[str, int]


@dataclass
class ResultadoRevisao:
    aprovados: list[tuple[str, int, str]] = field(default_factory=list)  # caso, nº, trecho
    reprovados: list[tuple[str, int, str, str]] = field(default_factory=list)  # + motivo
    correcoes: list[Correcao] = field(default_factory=list)
    a_refazer: dict[tuple[str, str], list[str]] = field(default_factory=dict)
    exemplos_retirados: list[tuple[str, str]] = field(default_factory=list)  # exemplo, correção
    # Brief 041: caso, nº, trecho e a decisão que foi desfeita; as correções que continuam
    # valendo depois de a reprovação que as criou ser trocada ou desfeita; e os avisos.
    desfeitos: list[tuple[str, int, str, Decisao]] = field(default_factory=list)
    mantidas: list[tuple[str, int, str]] = field(default_factory=list)  # + id da correção
    avisos: list[str] = field(default_factory=list)
    versoes: list[OrigemVersao] = field(default_factory=list)  # brief 036
    atualizacoes: list[AtualizacaoTrecho] = field(default_factory=list)  # brief 036
    no_banco: list[NoBanco] = field(default_factory=list)  # brief 054
    fora: list[str] = field(default_factory=list)  # brief 054: petições fora do alcance
    normas: list[str] = field(default_factory=list)  # brief 056: as que entraram e saíram
    # Brief 058: o que a LLM local escreveu, com o que a API aceitou; e os problemas antigos
    # que a API viu fora dos trechos trocados.
    da_local: list[propagacao.DaLocal] = field(default_factory=list)
    vistos: list[str] = field(default_factory=list)
    custo_milionesimos: int = 0  # brief 036: o gasto desta aplicação
    arquivo: Path | None = None

    @property
    def tem_novidade(self) -> bool:
        """Brief 043: sem nada novo, o resultado anterior fica como está."""
        return any(
            (
                self.aprovados,
                self.reprovados,
                self.desfeitos,
                self.correcoes,
                self.versoes,
                self.atualizacoes,
                self.exemplos_retirados,
                self.no_banco,
                self.normas,
                self.vistos,
            )
        )


@dataclass(frozen=True)
class Reconferencia:
    """O que a reconferência mudou: as pastas de aprovação e a lista "a refazer"."""

    pastas: set[str]
    lista_mudou: bool


@dataclass(frozen=True)
class Novidades:
    """O que há de novo nos formulários. Decisão None: a já aplicada foi desfeita."""

    decisoes: list[tuple[str, DecisaoLida]]
    avisos: list[str]


def _uma_por_trecho(decisoes: Sequence[DecisaoLida]) -> list[DecisaoLida]:
    """Uma decisão por trecho: a petição que usa o mesmo exemplo em duas partes tem dois
    blocos com o mesmo id. A reprovação vale sobre a aprovação, e as duas sobre a vazia."""
    peso = {"reprovo": 2, "aprovo": 1, None: 0}
    por_trecho: dict[str, DecisaoLida] = {}
    for d in decisoes:
        outra = por_trecho.get(d.trecho)
        if outra is None or peso[d.decisao] > peso[outra.decisao]:
            por_trecho[d.trecho] = d
    return list(por_trecho.values())


def _novidades(rodada: str, arquivos: Arquivos, banco: elementos.Banco) -> Novidades:
    """Brief 041: é nova a decisão diferente da última aplicada para o mesmo trecho,
    rodada e petição, e também a decisão aplicada que o responsável desfez. A petição
    reprovada inteira (`base --reprovar`) fica fora."""
    pasta = pasta_de_aprovacao(arquivos, rodada)
    formularios = sorted(pasta.glob("B[0-9][0-9]*_revisao.md"))  # brief 038: B01-C04-…
    if not formularios:
        raise ErroRevisao(
            f"{PASTA_APROVACAO}/{rodada}/ não tem formulário de revisão: "
            f"rode antes `revisao --preparar --rodada {rodada}`"
        )
    erros: list[str] = []
    lidas: list[tuple[str, DecisaoLida]] = []
    for caminho in formularios:
        caso = caminho.name.split("_", 1)[0]
        decisoes, achados = ler_formulario(caminho.read_text(encoding="utf-8"), caminho.name)
        erros += achados
        if not atualizacao.reprovada_inteira(arquivos, rodada, caso):
            lidas += [(caso, d) for d in _uma_por_trecho(decisoes)]
    if erros:
        raise ErroRevisao("formulário com erro, nada foi aplicado:\n" + "\n".join(erros))
    ultimas = banco.ultimas_decisoes()
    novas: list[tuple[str, DecisaoLida]] = []
    avisos: list[str] = []
    for caso, d in lidas:
        ultima = ultimas.get((d.trecho, rodada, caso))
        aplicada = _DECISAO_DO_EVENTO.get(ultima.evento) if ultima is not None else None
        if d.decisao != aplicada:
            novas.append((caso, d))
        elif d.decisao == "reprovo" and _texto_nao_aplicado(
            d, ultima, atualizacao.origens_da_peticao(arquivos, rodada, caso)
        ):
            avisos.append(
                f"{caso}, trecho {d.numero} (`{d.trecho}`): o motivo ou a versão correta mudou "
                "depois de a reprovação ser aplicada, e o texto novo não foi aplicado; ele "
                "continua no formulário"
            )
    return Novidades(novas, avisos)


def _evento(
    banco: elementos.Banco,
    exemplo: str,
    evento: str,
    rodada: str,
    caso: str,
    servicos: Servicos,
    motivo: str = "",
    item: str | None = None,
    so_esta: bool = False,
) -> None:
    banco.registrar(
        EventoExemplo.model_validate(
            {
                "exemplo": exemplo,
                "evento": evento,
                "rodada": rodada,
                "caso": caso,
                "versao": None,
                "motivo": motivo,
                "novo_exemplo": None,
                "item": item,
                "quando": servicos.relogio(),
                "so_esta_peticao": so_esta,
            }
        )
    )


def _que_valem(
    exemplos: Iterable[ExemploElemento], banco: elementos.Banco
) -> list[ExemploElemento]:
    """Brief 043: os exemplos com o elemento e a variante que valem pelo banco (validação,
    classificação ou troca do responsável), e não os que o marcador tinha."""
    atribuidos, dadas = banco.atribuicoes(), banco.variantes()
    existentes = variantes.ids(banco.arquivos)
    valem: list[ExemploElemento] = []
    for e in exemplos:
        codigo = atribuidos.get(e.id, e.codigo)
        do_elemento = existentes.get(codigo, [])
        variante = next((v for v in (dadas.get(e.id), e.variante) if v in do_elemento), None)
        valem.append(e.model_copy(update={"codigo": codigo, "variante": variante}))
    return valem


def _aprovados_pelo_responsavel(banco: elementos.Banco) -> list[ExemploElemento]:
    historicos = banco.historicos()
    return [
        e
        for e in _que_valem(banco.exemplos(), banco)
        if (h := historicos.get(e.id)) is not None
        and h.aprovado
        and not h.so_desta_peticao  # brief 059
        and not (h.reprovado or h.fora_da_formula)
    ]


def _sem_os(aprovados: Sequence[ExemploElemento], fora: Iterable[str]) -> list[ExemploElemento]:
    ids = set(fora)
    return [a for a in aprovados if a.id not in ids]


def _conteudo_da_classificacao(
    reprovado: ExemploElemento,
    motivo: str,
    aprovados: Sequence[ExemploElemento],
    versao: str,
    no_pedido: int,
) -> str:
    mesmos = sorted((a for a in aprovados if a.codigo == reprovado.codigo), key=lambda a: a.id)[
        :no_pedido
    ]
    linhas = ["## Trecho reprovado", "", reprovado.texto, "", "## Motivo do revisor", "", motivo]
    if versao:  # brief 036, seção 5
        linhas += ["", "## Versão correta do revisor", "", versao]
    linhas += ["", APROVADOS_DO_ELEMENTO, ""]
    if not mesmos:
        linhas.append("(nenhum)")
    for a in mesmos:
        linhas += [f"### {a.id}", "", a.texto, ""]
    return "\n".join(linhas) + "\n"


def _mesma_reprovacao(arquivos: Arquivos, nome: str, conteudo: str) -> bool:
    """Brief 043: o pedido gravado com este nome, se houver, é do mesmo trecho, motivo e
    versão correta. Os modelos aprovados podem ter mudado desde então."""
    caminho = f"{PEDIDOS}/{nome}.json"
    if not arquivos.existe(caminho):
        return True
    partes = arquivos.ler_json(caminho, Pedido).partes
    gravado = next((p.texto for p in partes if p.nome == "conteudo"), "")
    return _antes_dos_aprovados(gravado) == _antes_dos_aprovados(conteudo)


def _antes_dos_aprovados(conteudo: str) -> str:
    return conteudo.rsplit(f"\n{APROVADOS_DO_ELEMENTO}\n", 1)[0]


def _partes_da_classificacao(
    reprovado: ExemploElemento,
    motivo: str,
    ficha: FichaEscolha,
    aprovados: Sequence[ExemploElemento],
    versao: str,
    servicos: Servicos,
) -> dict[str, str]:
    arquivos = servicos.arquivos
    catalogo = elementos.ler_catalogo_gravado(arquivos)
    normas = citacoes.normas(arquivos)
    estrutura = elementos.ficha_do_elemento(reprovado.codigo, catalogo, normas)
    # Brief 047: o modelo com norma fora da lista não vai ao pedido.
    aprovados = [
        a for a in aprovados if a.codigo == reprovado.codigo and not normas.bloqueadas(a.texto)
    ]
    if reprovado.variante:  # brief 038: as variantes do elemento e a do trecho
        lista = variantes.todas(arquivos).get(reprovado.codigo, [])
        estrutura = "\n".join(
            [
                estrutura.rstrip("\n"),
                "",
                *elementos.variantes_em_markdown(reprovado.codigo, lista),
                f"Variante do trecho reprovado: `{reprovado.variante}`",
                "",
            ]
        )
    no_pedido = servicos.config.geral.revisao.aprovados_no_pedido
    return {
        "instrucoes": arquivos.ler_texto(INSTRUCAO),
        "estrutura": estrutura,
        "ficha": f"tipo: {ficha.rotulo}\nmatéria: {ficha.materia}\ntese: {ficha.tese}\n",
        "conteudo": _conteudo_da_classificacao(reprovado, motivo, aprovados, versao, no_pedido),
    }


def _classificar(
    api: ApiClaude,
    servicos: Servicos,
    rodada: str,
    caso: str,
    reprovado: ExemploElemento,
    motivo: str,
    ficha: FichaEscolha,
    aprovados: Sequence[ExemploElemento],
    versao: str = "",
    vez: int = 1,
) -> tuple[CorrecaoClassificada | None, str]:
    """A classificação da IA, ou None e o porquê (recusa, fora do formato depois do t2).

    `vez` (brief 041): a da correção deste trecho; da segunda em diante, com outro motivo,
    o pedido tem outro nome, para não reaproveitar a resposta dada ao motivo antigo.
    Brief 043: também quando o motivo ou a versão mudou com o pedido ainda sem correção.
    """
    arquivos = servicos.arquivos
    rodada = revisao_fabrica.rodada_do_pedido(rodada)  # brief 046
    partes = _partes_da_classificacao(reprovado, motivo, ficha, aprovados, versao, servicos)
    for n in itertools.count(vez):
        peca = f"{rodada}_{caso}_{reprovado.id}" + (f"_n{n}" if n > 1 else "")
        if _mesma_reprovacao(arquivos, nome_do_pedido(peca, None, TAREFA, 1), partes["conteudo"]):
            break
    caminho = api.gravar_pedido(rodada, peca, None, TAREFA, partes, CorrecaoClassificada)
    for tentativa in (1, 2):
        situacao = api.coletar(caminho)
        if situacao in ("pausa", "corte"):
            raise Parada(situacao)
        if situacao == "recusa":
            return None, RECUSADA
        if situacao == "ok":
            nome = PurePosixPath(caminho).stem
            conteudo = arquivos.ler_json(f"{RESPOSTAS}/{nome}.json", Resposta).conteudo
            try:
                return CorrecaoClassificada.model_validate_json(conteudo), ""
            except ValidationError:
                pass
        if tentativa == 1:
            caminho = api.gravar_pedido_igual(caminho)
    return None, "a resposta da IA veio fora do formato duas vezes"


def _ficha(arquivos: Arquivos, rodada: str, caso: str) -> FichaEscolha:
    if revisao_fabrica.da_fabrica(rodada):  # brief 046
        return revisao_fabrica.ficha_escolha(caso, arquivos)
    return arquivos.ler_json(
        f"{PASTA_BASE}/{rodada}/aprovadas/{caso}_ficha_escolha.json", FichaEscolha
    )


def segura(
    classificada: CorrecaoClassificada,
    reprovado: ExemploElemento,
    aprovados: Sequence[ExemploElemento],
) -> tuple[CorrecaoClassificada, str]:
    """A classificação como ela vale, e por que mudou: a regra do programa insegura vira
    orientação ao redator, e o alcance de variante, num trecho sem variante, o do elemento."""
    if classificada.alcance == "variante" and reprovado.variante is None:
        classificada = classificada.model_copy(update={"alcance": "elemento"})
    porque = _insegura(classificada, reprovado, aprovados)
    if not porque:
        return classificada, ""
    orientacao = {
        "tipo": "orientacao_ao_redator",
        "padrao_proibido": "",
        "formula_obrigatoria": "",
    }
    return classificada.model_copy(update=orientacao), f"regra do programa insegura: {porque}"


def _reprovacao_lida(
    arquivos: Arquivos, rodada: str, caso: str, trecho: str, motivo: str, versao: str
) -> Reprovacao | None:
    chave = (rodada, caso, trecho, motivo, versao)
    lidas = arquivos.ler_linhas(propagacao.REPROVACOES, Reprovacao)
    return next(
        (r for r in lidas if (r.rodada, r.caso, r.trecho, r.motivo, r.versao) == chave), None
    )


def _classificar_pela_local(
    local: propagacao.LLMLocal,
    servicos: Servicos,
    rodada: str,
    caso: str,
    reprovado: ExemploElemento,
    motivo: str,
    ficha: FichaEscolha,
    aprovados: Sequence[ExemploElemento],
    versao: str,
) -> tuple[CorrecaoClassificada | None, str]:
    """Brief 057, seção 5: a mesma leitura, com a mesma instrução, quando a API não a faz."""
    partes = _partes_da_classificacao(reprovado, motivo, ficha, aprovados, versao, servicos)
    return local.pedir(
        revisao_fabrica.rodada_do_pedido(rodada),
        f"{rodada}_{caso}_{reprovado.id}",
        "local_classificar",
        partes,
        CorrecaoClassificada,
    )


class SemApi(ErroRevisao):
    """Brief 057: a API não leu a correção (sem chave, sem crédito ou com recusa)."""


def classificar_reprovacao(
    rodada: str,
    caso: str,
    reprovado: ExemploElemento,
    motivo: str,
    versao: str,
    servicos: Servicos,
    aprovados: Sequence[ExemploElemento],
    local: propagacao.LLMLocal | None = None,
) -> Reprovacao:
    """Brief 054: toda reprovação é classificada, também a que só tem a versão correta, e
    uma vez só: a resposta fica guardada, mesmo que a aplicação seja cancelada. Brief 057:
    quem lê é a API; se ela não lê (`SemApi`), quem chama passa `local`, com a vez aberta."""
    arquivos = servicos.arquivos
    lida = _reprovacao_lida(arquivos, rodada, caso, reprovado.id, motivo, versao)
    if lida is not None:
        return lida
    ficha = _ficha(arquivos, rodada, caso)
    dito = motivo or SEM_MOTIVO
    if local is not None:
        classificada, porque = _classificar_pela_local(
            local, servicos, rodada, caso, reprovado, dito, ficha, aprovados, versao
        )
    else:
        api = servicos.api_claude
        if api is None:
            raise SemApi(propagacao.SEM_CHAVE)
        vez = 1 + sum(
            (c.rodada, c.caso, c.trecho) == (rodada, caso, reprovado.id)
            for c in ler_correcoes(arquivos)
        )
        try:
            classificada, porque = _classificar(
                api, servicos, rodada, caso, reprovado, dito, ficha, aprovados, versao, vez
            )
        except ErroApi as erro:
            raise SemApi(str(erro)) from None
        if porque == RECUSADA:
            raise SemApi(porque)
    nova = Reprovacao(
        rodada=rodada,
        caso=caso,
        trecho=reprovado.id,
        texto=reprovado.texto,
        motivo=motivo,
        versao=versao,
        classificada=classificada,
        porque=porque,
        quando=servicos.relogio(),
        quem="api" if local is None else "local",
    )
    arquivos.acrescentar_linha(propagacao.REPROVACOES, nova)
    return nova


def _criar_correcao(
    rodada: str,
    caso: str,
    reprovado: ExemploElemento,
    motivo: str,
    servicos: Servicos,
    aprovados: Sequence[ExemploElemento],
    versao: str = "",
) -> Correcao:
    arquivos = servicos.arquivos
    existentes = ler_correcoes(arquivos)
    do_trecho = [
        c for c in existentes if (c.rodada, c.caso, c.trecho) == (rodada, caso, reprovado.id)
    ]
    ja = next((c for c in do_trecho if c.motivo == motivo), None)
    if ja is not None:  # retomada, ou reprovado de novo pelo mesmo motivo (brief 041)
        return ja
    lida = classificar_reprovacao(rodada, caso, reprovado, motivo, versao, servicos, aprovados)
    if lida.classificada is None:
        rebaixada = lida.porque
        classificada = CorrecaoClassificada(
            tipo="orientacao_ao_redator",
            alcance="elemento",
            texto=motivo,
            padrao_proibido="",
            formula_obrigatoria="",
            justificativa=rebaixada,
        )
    else:
        classificada, rebaixada = segura(lida.classificada, reprovado, aprovados)
    correcao = Correcao(
        id=f"K{len(existentes) + 1:04d}",
        data=servicos.relogio().date(),
        rodada=rodada,
        trecho=reprovado.id,
        caso=caso,
        tipo_peca=reprovado.tipo,
        codigo=reprovado.codigo,
        motivo=motivo,
        classificada=classificada,
        rebaixada=rebaixada,
        variante=reprovado.variante,  # brief 038; a que vale (`_que_valem`)
    )
    arquivos.acrescentar_linha(CORRECOES, correcao)
    return correcao


def _reconferir(rodada: str, servicos: Servicos) -> Reconferencia:
    """As regras do programa sobre as aprovadas e os exemplos oferecidos, sem API."""
    arquivos = servicos.arquivos
    vigentes = guardrails.guardrails_vigentes(arquivos)  # brief 059
    regras = [c for c in vigentes if c.classificada.tipo == "regra_do_programa"]
    abertas = a_refazer_abertas(arquivos)
    if not regras and not abertas:
        return Reconferencia(set(), False)
    lista_mudou = False
    mapa: MapaTipos = elementos.ler_mapa(arquivos)
    refeitas = {
        (r.rodada_origem, r.caso)
        for r in arquivos.ler_linhas(REFEITAS, PeticaoRefeita)
        if r.versao is None
    }
    banco = elementos.Banco(arquivos)
    mudadas: set[str] = set()
    for caminho in arquivos.listar(PASTA_BASE, "*/aprovadas/*_ficha_escolha.json"):
        ficha = arquivos.ler_json(caminho, FichaEscolha)
        da_rodada = PurePosixPath(caminho).parts[2]
        chave = (da_rodada, ficha.id)
        if chave in refeitas:
            continue
        # Brief 036: a versão mais nova, com os trechos já consertados pelo agente.
        versao, lista = atualizacao.blocos_atuais(arquivos, da_rodada, ficha.id, banco)
        achadas = violacoes(
            versao.marcada,
            ficha.tipo,
            elementos.mapa_do_tipo(mapa, ficha.tipo),
            regras,
            {b.parte: b for b in lista},
        )
        novas = [c.id for c, _ in achadas if c.id not in abertas.get(chave, [])]
        novas = list(dict.fromkeys(novas))
        if novas:
            arquivos.acrescentar_linha(
                LISTA_A_REFAZER,
                PeticaoARefazer(
                    rodada=da_rodada, caso=ficha.id, correcoes=novas, quando=servicos.relogio()
                ),
            )
            abertas.setdefault(chave, []).extend(novas)
            lista_mudou = True
        elif chave in abertas and not achadas:  # brief 043: a versão mais nova a consertou
            arquivos.acrescentar_linha(
                REFEITAS,
                PeticaoRefeita(
                    rodada_origem=da_rodada,
                    caso=ficha.id,
                    rodada_nova=da_rodada,
                    quando=servicos.relogio(),
                    versao=versao.numero,
                ),
            )
            del abertas[chave]
            lista_mudou = True
        pasta, nome = pasta_de_aprovacao(arquivos, da_rodada), nome_da_peticao(ficha)
        if chave in abertas and (pasta / nome).exists():
            _mover_para_refazer(pasta, nome)
            mudadas.add(da_rodada)
        elif chave not in abertas and (pasta / A_REFAZER / nome).exists():
            os.replace(pasta / A_REFAZER / nome, pasta / nome)
            mudadas.add(da_rodada)
    historicos = banco.historicos()
    limite = servicos.config.geral.banco.erros_para_sair
    for exemplo in _que_valem(banco.exemplos(), banco):
        h = historicos.get(exemplo.id)
        if h is not None and not h.oferecido(limite):
            continue
        for c in regras:
            achado = _violacao_no_exemplo(c, exemplo)
            if achado is not None:
                _evento(
                    banco,
                    exemplo.id,
                    "erro_apontado",
                    rodada,
                    exemplo.caso,
                    servicos,
                    motivo=f"{c.classificada.texto} (achado: {achado})",
                    item=c.id,
                )
                break
    return Reconferencia(mudadas, lista_mudou)


@dataclass(frozen=True)
class Estimativa:
    """Brief 036: antes de gastar, quantos trechos o agente vai olhar e quanto custa.

    Pessimista (brief 043): `chamadas` é o máximo de envios. Conta, com o teto de saída das
    tarefas, o segundo pedido e a repetição da resposta fora do formato, e a conferência de
    cada trecho. Brief 054: `alcances` diz, por correção, o que muda no banco inteiro; a
    correção ainda não classificada conta só a classificação, que vem antes da
    confirmação. O custo das petições parecidas nunca passa do limite por aplicação.
    """

    decisoes: int
    classificacoes: int
    versoes: int
    trechos: int
    chamadas: int
    custo_milionesimos: int
    limite_centavos: int
    avisos: tuple[str, ...] = ()  # brief 041: texto mudado que não é aplicado de novo
    retomar: bool = False  # brief 043: há o que fazer mesmo sem decisão nova
    alcances: tuple[propagacao.Alcance, ...] = ()  # brief 054
    interrompida: bool = False  # brief 054: a aplicação anterior parou antes do fim
    fora: tuple[str, ...] = ()  # brief 054: o que do banco ficou de fora, com o motivo
    # Brief 057: as regras que a LLM local leu no lugar da API, para o senhor conferir.
    lidas_pela_local: tuple[str, ...] = ()
    so_nesta: int = 0  # brief 059: as que mudam só a petição delas, sem IA

    @property
    def dolares(self) -> float:
        return self.custo_milionesimos / MILIONESIMOS_POR_DOLAR

    @property
    def pede_confirmacao(self) -> bool:
        return self.custo_milionesimos > 0 or bool(self.alcances)

    @property
    def aviso(self) -> bool:
        return self.custo_milionesimos > self.limite_centavos * MILIONESIMOS_POR_CENTAVO


MILIONESIMOS_POR_CENTAVO = 1_000_000
MILIONESIMOS_POR_DOLAR = 100 * MILIONESIMOS_POR_CENTAVO


@dataclass(frozen=True)
class AEstimar:
    """Brief 054: uma reprovação que a aplicação vai tratar."""

    caso: str
    decisao: DecisaoLida
    reprovado: ExemploElemento
    versao: str  # a que vira modelo; vazia se não há ou se não entra no banco


def _a_estimar(novas: Sequence[tuple[str, DecisaoLida]], banco: elementos.Banco) -> list[AEstimar]:
    lista = []
    for caso, d in novas:
        exemplo = banco.exemplo(d.trecho) if d.decisao == "reprovo" else None
        if exemplo is not None:
            lista.append(AEstimar(caso, d, _que_valem([exemplo], banco)[0], d.versao))
    return lista


def aprovados_para(
    novas: Sequence[tuple[str, DecisaoLida]], banco: elementos.Banco
) -> list[ExemploElemento]:
    """Os aprovados como ficam depois das decisões novas, que são aplicadas antes da
    classificação valer: com os aprovados agora e sem os reprovados agora."""
    reprovados = [d.trecho for _, d in novas if d.decisao == "reprovo"]
    antes = _aprovados_pelo_responsavel(banco)
    ids = {a.id for a in antes}
    agora = [
        e
        for _, d in novas
        if d.decisao == "aprovo" and d.trecho not in ids and (e := banco.exemplo(d.trecho))
    ]
    return _sem_os([*antes, *_que_valem(agora, banco)], reprovados)


def _ja_tem_correcao(rodada: str, a: AEstimar, correcoes: Sequence[Correcao]) -> Correcao | None:
    chave = (rodada, a.caso, a.decisao.trecho, a.decisao.motivo)
    return next((c for c in correcoes if (c.rodada, c.caso, c.trecho, c.motivo) == chave), None)


def classificar(
    rodada: str,
    servicos: Servicos,
    lista: Sequence[AEstimar],
    aprovados: Sequence[ExemploElemento],
    avisar: Callable[[str], None] = lambda linha: None,
    controle: propagacao.Controle | None = None,
) -> None:
    """Brief 054, seção 5: o primeiro passo do "Aplicar revisão". Custa alguns centavos e
    fica guardado: a correção cancelada não é cobrada de novo. Brief 057: o que a API não lê,
    por falta de chave, de crédito ou por recusa, a LLM local lê, numa vez só."""
    correcoes = ler_correcoes(servicos.arquivos)
    lista = [a for a in lista if not a.decisao.fica_na_peticao]  # brief 059: sem IA

    def ler(a: AEstimar, local: propagacao.LLMLocal | None = None) -> None:
        d = a.decisao
        classificar_reprovacao(
            rodada, a.caso, a.reprovado, d.motivo, d.versao, servicos, aprovados, local
        )
        por = " pela LLM local" if local is not None else ""
        avisar(f"{a.caso}, trecho {d.numero}: correção classificada{por}")

    sem_api: list[AEstimar] = []
    with propagacao.com_limite(servicos):
        for a in lista:
            if a.decisao.motivo and _ja_tem_correcao(rodada, a, correcoes) is not None:
                continue
            try:
                ler(a)
            except SemApi as erro:
                avisar(f"{a.caso}, trecho {a.decisao.numero}: {erro}; a LLM local vai ler")
                sem_api.append(a)
    if not sem_api:
        return
    local = propagacao.LLMLocal(servicos, controle)

    def trabalho() -> None:
        for a in sem_api:
            ler(a, local)  # a já lida volta do disco

    try:
        local.com_a_vez(trabalho, lambda: None)
    except Parada as parada:
        if parada.situacao == "interrompida":
            raise
        raise ErroRevisao(
            "a correção não foi lida: a API não respondeu e a LLM local está ocupada ou "
            "desligada. Nada foi aplicado; tente de novo mais tarde"
        ) from None


def classificar_rodada(
    rodada: str,
    servicos: Servicos,
    avisar: Callable[[str], None] = lambda linha: None,
    controle: propagacao.Controle | None = None,
) -> None:
    _rodada(rodada)
    banco = elementos.Banco(servicos.arquivos)
    novas = _novidades(rodada, servicos.arquivos, banco).decisoes
    lista = _a_estimar(novas, banco)
    classificar(rodada, servicos, lista, aprovados_para(novas, banco), avisar, controle)


def estimar(rodada: str, servicos: Servicos, novidades: Novidades | None = None) -> Estimativa:
    """A estimativa da aplicação das decisões novas da rodada, sem chamar a API."""
    _rodada(rodada)
    arquivos = servicos.arquivos
    banco = elementos.Banco(arquivos)
    if novidades is None:
        novidades = _novidades(rodada, arquivos, banco)
    lista = _a_estimar(novidades.decisoes, banco)
    return estimar_lista(
        rodada, servicos, novidades, lista, aprovados_para(novidades.decisoes, banco)
    )


def estimar_lista(
    rodada: str,
    servicos: Servicos,
    novidades: Novidades,
    lista: Sequence[AEstimar],
    aprovados: Sequence[ExemploElemento],
) -> Estimativa:
    arquivos = servicos.arquivos
    correcoes = ler_correcoes(arquivos)
    levantamento = propagacao.Levantamento(servicos)
    custo = classificacoes = 0
    causas = propagacao.causas(servicos)
    textos = [a.texto for a in aprovados]
    trocadas: set[tuple[str, str]] = set()  # a petição e o trecho com versão correta nova
    da_local: list[str] = []
    for a in lista:
        d = a.decisao
        if d.fica_na_peticao:  # brief 059: não é causa; a versão que ela troca deixa de ser
            trocadas.add((a.caso, d.trecho))
            continue
        ja = _ja_tem_correcao(rodada, a, correcoes) if d.motivo else None
        classificada = ja.classificada if ja is not None else None
        if ja is None:
            lida = _reprovacao_lida(arquivos, rodada, a.caso, d.trecho, d.motivo, d.versao)
            if lida is None:
                classificacoes += 1
                partes = _partes_da_classificacao(
                    a.reprovado,
                    d.motivo or SEM_MOTIVO,
                    _ficha(arquivos, rodada, a.caso),
                    aprovados,
                    d.versao,
                    servicos,
                )
                custo += atualizacao.TENTATIVAS * atualizacao.custo_previsto(
                    servicos, TAREFA, partes, CorrecaoClassificada
                )
                continue
            if lida.classificada is not None:
                classificada, _ = segura(lida.classificada, a.reprovado, aprovados)
                if lida.quem == "local":
                    da_local.append(f"{a.caso}, trecho {d.numero}: {classificada.texto}")
        elif not a.versao:
            continue  # a correção já existe e está entre as causas
        if not d.motivo and not a.versao:
            continue  # brief 046: versão de um bloco sem elemento, que não é modelo
        causas = [c for c in causas if ja is None or c.id != ja.id]
        causas.append(
            propagacao.prevista(
                rodada, a.reprovado, d.motivo, a.versao, classificada, servicos, textos
            )
        )
        if a.versao:
            trocadas.add((a.caso, d.trecho))
    # A versão correta que o responsável está trocando agora já não é modelo.
    causas = [
        c for c in causas if c.versao is None or (c.caso, c.versao.trecho_novo) not in trocadas
    ]
    alcances = tuple(x for c in causas if (x := levantamento.alcance(c)).ha)
    interrompida = _aplicacao_aberta(rodada, arquivos) is not None
    do_banco = levantamento.banco
    return Estimativa(
        decisoes=len(novidades.decisoes),
        classificacoes=classificacoes,
        versoes=sum(bool(a.versao) for a in lista),
        trechos=sum(x.reescrever for x in alcances),
        chamadas=atualizacao.TENTATIVAS * classificacoes + sum(x.envios for x in alcances),
        custo_milionesimos=custo + propagacao.previsao(alcances, servicos),
        limite_centavos=servicos.config.geral.revisao.aviso_estimativa_centavos,
        avisos=tuple(novidades.avisos),
        retomar=interrompida or bool(alcances),
        alcances=alcances,
        interrompida=interrompida,
        fora=(*do_banco.avisos, *(f"{id_}: {motivo}" for id_, motivo in do_banco.fora)),
        lidas_pela_local=tuple(da_local),
        so_nesta=sum(d.fica_na_peticao for _, d in novidades.decisoes),
    )


def assinatura(rodada: str, servicos: Servicos, novidades: Novidades | None = None) -> str:
    """Brief 043: o que a aplicação faria agora. A página só aplica o que foi estimado."""
    if novidades is None:
        novidades = novidades_da_rodada(rodada, servicos.arquivos)
    return assinatura_das(rodada, servicos, novidades)


def assinatura_das(rodada: str, servicos: Servicos, novidades: Novidades) -> str:
    causas = [c.id for c in propagacao.causas(servicos)]
    return repr((rodada, novidades.decisoes, novidades.avisos, causas))


def novidades_da_rodada(rodada: str, arquivos: Arquivos) -> Novidades:
    _rodada(rodada)
    return _novidades(rodada, arquivos, elementos.Banco(arquivos))


def _aplicacao_aberta(rodada: str, arquivos: Arquivos) -> AplicacaoRevisao | None:
    """A última aplicação da rodada, se foi interrompida antes do fim (brief 043)."""
    da_rodada = [a for a in arquivos.ler_linhas(APLICACOES, AplicacaoRevisao) if a.rodada == rodada]
    return da_rodada[-1] if da_rodada and da_rodada[-1].situacao == "iniciada" else None


def _marcas(
    rodada: str, situacao: str, servicos: Servicos, estimativa: Estimativa | None = None
) -> AplicacaoRevisao:
    arquivos = servicos.arquivos
    return AplicacaoRevisao.model_validate(
        {
            "rodada": rodada,
            "situacao": situacao,
            "eventos": len(elementos.Banco(arquivos).eventos()),
            "correcoes": len(ler_correcoes(arquivos)),
            "atualizacoes": len(arquivos.ler_linhas(atualizacao.ATUALIZACOES, AtualizacaoTrecho)),
            "gasto_milionesimos": servicos.gasto.total_gasto(),
            "quando": servicos.relogio(),
            "confirmado_milionesimos": (
                estimativa.custo_milionesimos if estimativa is not None else None
            ),
        }
    )


def cabe_continuar(rodada: str, estimativa: Estimativa, servicos: Servicos) -> bool:
    """Brief 058: o que falta, com o já gasto, não passa do que o responsável confirmou."""
    inicio = _aplicacao_aberta(rodada, servicos.arquivos)
    if inicio is None:
        return False
    gasto = servicos.gasto.total_gasto() - inicio.gasto_milionesimos
    confirmado = inicio.confirmado_milionesimos or 0
    return not estimativa.custo_milionesimos or (
        gasto + estimativa.custo_milionesimos <= confirmado
    )


def aplicar(
    rodada: str,
    servicos: Servicos,
    avisar: Callable[[str], None] = lambda linha: None,
    confirmar: Callable[[Estimativa], bool] = lambda estimativa: True,
    controle: propagacao.Controle | None = None,
) -> ResultadoRevisao:
    """Aplica as decisões novas dos formulários da rodada (briefs 035 e 036).

    Antes de gastar, `confirmar` recebe a estimativa; sem confirmação, nada é aplicado
    (`Cancelada`). Depois das decisões, as petições parecidas: a API lê os trechos, a LLM
    local escreve e a API confere (brief 058).
    """
    _rodada(rodada)
    arquivos = servicos.arquivos
    pasta = pasta_de_aprovacao(arquivos, rodada)
    banco = elementos.Banco(arquivos)
    # Brief 043: o que uma interrupção deixou pela metade é terminado antes de ler as
    # decisões; os formulários passam a ser os da versão mais nova de cada petição.
    atualizacao.completar(servicos)
    acertos = acertar_pastas(servicos)
    novidades = _novidades(rodada, arquivos, banco)
    novas = novidades.decisoes
    lista, aprovados = _a_estimar(novas, banco), aprovados_para(novas, banco)
    classificar(rodada, servicos, lista, aprovados, avisar, controle)
    estimativa = estimar_lista(rodada, servicos, novidades, lista, aprovados)
    if estimativa.pede_confirmacao and not confirmar(estimativa):
        raise Cancelada("o responsável não confirmou a estimativa; nada foi aplicado")
    inicio = _aplicacao_aberta(rodada, arquivos)
    com_marca = inicio is not None or bool(novas) or estimativa.retomar
    if inicio is None:
        inicio = _marcas(rodada, "iniciada", servicos, estimativa)
        if com_marca:
            arquivos.acrescentar_linha(APLICACOES, inicio)
    avisos = [*acertos, *novidades.avisos]
    for aviso in avisos:
        avisar(aviso)
    with propagacao.com_limite(servicos):
        _aplicar_decisoes(rodada, novas, servicos, avisar)
        # Brief 054: o banco inteiro, e não só as petições-modelo.
        andamento = propagacao.propagar(servicos, avisar, controle=controle)
        avisos += andamento.avisos
        reconferido = _reconferir(rodada, servicos)
    mudadas = reconferido.pastas | {rodada}
    abertas = a_refazer_abertas(arquivos)
    _refazer_leia_mes(arquivos, mudadas, abertas)
    resultado = _resultado_desde(inicio, servicos)
    resultado.avisos, resultado.fora = avisos, andamento.fora
    resultado.a_refazer = abertas
    destino = pasta / RESULTADO
    if resultado.tem_novidade or reconferido.lista_mudou:
        _regravar(destino, _resultado_markdown(rodada, resultado), servicos.relogio())
    resultado.arquivo = destino if destino.is_file() else None
    if com_marca:
        arquivos.acrescentar_linha(APLICACOES, _marcas(rodada, "concluida", servicos))
    return resultado


def levar(servicos: Servicos, avisar: Callable[[str], None] = lambda linha: None) -> None:
    """Brief 054, seção 5: "Levar ao banco o que já foi decidido". Só as trocas sem IA das
    correções e regras que já existem; nenhuma decisão nova é aplicada."""
    atualizacao.completar(servicos)
    for aviso in acertar_pastas(servicos):
        avisar(aviso)
    andamento = propagacao.propagar(servicos, avisar, so_de_graca=True)
    for aviso in andamento.avisos:
        avisar(aviso)


def estimar_levar(servicos: Servicos) -> Estimativa:
    """O que o botão mudaria: só as trocas de graça."""
    levantamento = propagacao.Levantamento(servicos)
    alcances = []
    for causa in propagacao.causas(servicos):
        lido = levantamento.alcance(causa)
        if lido.iguais or lido.formas:
            alcances.append(lido.sem_a_ia())
    return Estimativa(
        decisoes=0,
        classificacoes=0,
        versoes=0,
        trechos=0,
        chamadas=0,
        custo_milionesimos=0,
        limite_centavos=servicos.config.geral.revisao.aviso_estimativa_centavos,
        retomar=bool(alcances),
        alcances=tuple(alcances),
        fora=(
            *levantamento.banco.avisos,
            *(f"{id_}: {motivo}" for id_, motivo in levantamento.banco.fora),
        ),
    )


def _aplicar_decisoes(
    rodada: str,
    novas: Sequence[tuple[str, DecisaoLida]],
    servicos: Servicos,
    avisar: Callable[[str], None],
) -> None:
    arquivos = servicos.arquivos
    banco = elementos.Banco(arquivos)
    ultimas = banco.ultimas_decisoes()
    correcoes_antigas = ler_correcoes(arquivos)
    # Primeiro as aprovações: o trecho aprovado agora já protege contra regra insegura.
    for caso, d in novas:
        if d.decisao == "reprovo":
            continue
        ultima = ultimas.get((d.trecho, rodada, caso))
        aplicada = _DECISAO_DO_EVENTO.get(ultima.evento) if ultima is not None else None
        if d.decisao == "aprovo":
            _evento(banco, d.trecho, "aprovado_pelo_responsavel", rodada, caso, servicos)
        elif aplicada is not None:  # brief 041: a decisão aplicada foi desfeita
            _evento(banco, d.trecho, "decisao_desfeita", rodada, caso, servicos)
            avisar(f"{caso}, trecho {d.numero}: decisão desfeita ({aplicada})")
        if aplicada == "reprovo":
            for c in correcoes_antigas:
                if (c.rodada, c.caso, c.trecho) == (rodada, caso, d.trecho):
                    avisar(f"{caso}, trecho {d.numero}: a correção {c.id} continua valendo")
    # O trecho reprovado agora, mesmo aprovado antes, não vai como modelo à classificação.
    reprovados_agora = [d.trecho for _, d in novas if d.decisao == "reprovo"]
    for caso, d in novas:
        if d.decisao != "reprovo":
            continue
        gravado = banco.exemplo(d.trecho)
        if gravado is None:
            raise ErroRevisao(f"{caso}, trecho {d.numero}: {d.trecho} não está no banco")
        [reprovado] = _que_valem([gravado], banco)
        correcao: Correcao | None = None
        if d.motivo and not d.fica_na_peticao:
            aprovados = _sem_os(_aprovados_pelo_responsavel(banco), reprovados_agora)
            correcao = _criar_correcao(
                rodada, caso, reprovado, d.motivo, servicos, aprovados, d.versao
            )
            avisar(
                f"{caso}, trecho {d.numero}: correção {correcao.id} ({correcao.classificada.tipo})"
            )
        motivo = d.motivo or atualizacao.VERSAO_CORRETA
        item = correcao.id if correcao is not None else None
        if d.versao:  # brief 036, seção 2: a versão correta entra literalmente
            origem = atualizacao.aplicar_versao(
                rodada, caso, d.trecho, d.versao, servicos, motivo, item, d.fica_na_peticao
            )
            so = ", só nesta petição" if d.fica_na_peticao else ""
            avisar(f"{caso}, trecho {d.numero}: versão correta na versão r{origem.numero}{so}")
        _evento(
            banco,
            d.trecho,
            "reprovado_pelo_responsavel",
            rodada,
            caso,
            servicos,
            motivo=motivo,
            item=item,
            so_esta=d.fica_na_peticao,
        )


def _numeros_dos_trechos(
    rodada: str, caso: str, arquivos: Arquivos, banco: elementos.Banco
) -> dict[str, int]:
    """Trecho → o número dele no formulário; também os que já foram trocados."""
    _, lista = atualizacao.blocos_atuais(arquivos, rodada, caso, banco)
    da_parte = {b.parte: b.numero for b in lista}
    numeros: dict[str, int] = {}
    for o in atualizacao.origens_da_peticao(arquivos, rodada, caso):
        for trecho in (o.trecho_antigo, o.trecho_novo):
            numeros.setdefault(trecho, da_parte.get(o.parte, 0))
    for b in lista:
        numeros.setdefault(b.trecho, b.numero)
    return numeros


def _resultado_desde(inicio: AplicacaoRevisao, servicos: Servicos) -> ResultadoRevisao:
    """Brief 043: o que a aplicação fez desde o começo dela, lido do que está gravado;
    assim a retomada mostra também o que foi aplicado antes da parada."""
    arquivos = servicos.arquivos
    banco = elementos.Banco(arquivos)
    rodada = inicio.rodada
    r = ResultadoRevisao()
    todas = ler_correcoes(arquivos)
    por_id = {c.id: c for c in todas}
    numeros: dict[str, dict[str, int]] = {}
    anteriores: dict[tuple[str, str, str], str] = {}
    usadas = [c.id for c in todas[inicio.correcoes :] if c.rodada == rodada]
    for n, e in enumerate(banco.eventos()):
        chave = (e.exemplo, e.rodada, e.caso)
        antes = _DECISAO_DO_EVENTO.get(anteriores.get(chave, ""))
        if e.evento in _DECISAO_DO_EVENTO or e.evento == "decisao_desfeita":
            anteriores[chave] = e.evento
        if n < inicio.eventos:
            continue
        if e.evento == "erro_apontado" and e.item in por_id:
            r.exemplos_retirados.append((e.exemplo, e.item))
        # Os eventos com versão são os da petição inteira ou do exemplo da versão nova.
        if e.rodada != rodada or e.versao is not None:
            continue
        if e.caso not in numeros:
            numeros[e.caso] = _numeros_dos_trechos(rodada, e.caso, arquivos, banco)
        numero = numeros[e.caso].get(e.exemplo, 0)
        if e.evento == "aprovado_pelo_responsavel":
            r.aprovados.append((e.caso, numero, e.exemplo))
        elif e.evento == "reprovado_pelo_responsavel":
            r.reprovados.append((e.caso, numero, e.exemplo, e.motivo))
            if e.item in por_id and e.item not in usadas:
                usadas.append(e.item)
        elif e.evento == "decisao_desfeita" and antes is not None:
            r.desfeitos.append((e.caso, numero, e.exemplo, antes))
        else:
            continue
        if antes == "reprovo" and e.evento != "reprovado_pelo_responsavel":
            r.mantidas += [
                (e.caso, numero, c.id)
                for c in todas
                if (c.rodada, c.caso, c.trecho) == (rodada, e.caso, e.exemplo)
            ]
    r.correcoes = [por_id[i] for i in usadas]
    for o in atualizacao.todas_as_origens(arquivos):
        if o.rodada == rodada and o.origem == "versao_correta" and o.data >= inicio.quando:
            r.versoes.append(o)
    r.versoes.sort(key=lambda o: o.data)
    linhas = arquivos.ler_linhas(atualizacao.ATUALIZACOES, AtualizacaoTrecho)
    r.atualizacoes = linhas[inicio.atualizacoes :]
    r.no_banco = no_banco_desde(inicio.quando, arquivos)
    r.normas = propagacao.normas_desde(inicio.quando, arquivos)
    r.da_local = propagacao.da_local_desde(inicio.quando, servicos)
    r.vistos = propagacao.vistos_desde(inicio.quando, arquivos)
    r.custo_milionesimos = servicos.gasto.total_gasto() - inicio.gasto_milionesimos
    return r


def no_banco_desde(quando: datetime.datetime, arquivos: Arquivos) -> list[NoBanco]:
    """Brief 054: o que as correções fizeram, desde `quando`, sem passar pela IA das
    petições-modelo: nelas, as trocas de graça; nos lotes e nas rodadas, tudo."""
    contas: dict[str, dict[str, set[str]]] = {}

    def somar(causa: str, camada: str, peticao: str) -> None:
        contas.setdefault(causa, {}).setdefault(camada, set()).add(peticao)

    for o in atualizacao.todas_as_origens(arquivos):
        if o.data >= quando and o.origem in ("texto_igual", "troca_de_forma"):
            somar(o.causa, o.origem, f"{o.rodada}_{o.caso}")
    for caminho in arquivos.listar(acervo.VERSOES, "*_r*.json"):
        v = arquivos.ler_json(caminho, VersaoAcervo)
        if v.data >= quando and v.acao == "trocar":
            somar(v.causa, v.camada, v.peticao)
    for x in arquivos.ler_linhas(propagacao.PROPAGACAO, Propagacao):
        if x.quando >= quando and x.situacao in ("mantido", "duvida"):
            somar(x.causa, x.situacao, x.peticao)
    return [
        NoBanco(causa, {camada: len(ids) for camada, ids in dela.items()})
        for causa, dela in sorted(contas.items())
    ]


def _resultado_markdown(rodada: str, r: ResultadoRevisao, da_fabrica: bool = False) -> str:
    """Brief 046: na rodada da fábrica (`da_fabrica`) o texto da petição não muda, e a
    aprovação conta só para a pendência e a resposta."""
    do_aprovado = "aprovado" if da_fabrica else "vira modelo para os trechos parecidos"
    linhas = [f"# Resultado da revisão — rodada {rodada}", "", "## Trechos aprovados", ""]
    linhas += [f"- {caso}, trecho {n} (`{t}`): {do_aprovado}" for caso, n, t in r.aprovados] or [
        "- nenhum novo"
    ]
    linhas += ["", "## Trechos reprovados", ""]
    linhas += [
        f"- {caso}, trecho {n} (`{t}`): {motivo}" for caso, n, t, motivo in r.reprovados
    ] or ["- nenhum novo"]
    if r.desfeitos:  # brief 041
        nomes = {"aprovo": "a aprovação foi desfeita", "reprovo": "a reprovação foi desfeita"}
        linhas += ["", "## Decisões desfeitas", ""]
        linhas += [f"- {caso}, trecho {n} (`{t}`): {nomes[d]}" for caso, n, t, d in r.desfeitos]
    if r.mantidas:
        linhas += ["", "## Correções que continuam valendo", ""]
        linhas += [
            f"- {caso}, trecho {n}: a reprovação mudou, mas a correção {k} continua valendo"
            for caso, n, k in r.mantidas
        ]
    if r.avisos:
        linhas += ["", "## Texto escrito e ainda não aplicado", ""]
        linhas += [f"- {a}" for a in r.avisos]
    linhas += ["", "## Correções criadas", ""]
    for c in r.correcoes:
        k = c.classificada
        linhas.append(
            f"- {c.id} — {NOMES_DOS_TIPOS[k.tipo]}, alcance {k.alcance} "
            f"(trecho `{c.trecho}`): {k.texto}"
        )
        if k.padrao_proibido:
            linhas.append(f"  - padrão proibido: `{k.padrao_proibido}`")
        if k.formula_obrigatoria:
            linhas.append(f'  - fórmula obrigatória: "{k.formula_obrigatoria}"')
        if c.rebaixada:
            linhas.append(f"  - virou orientação ao redator: {c.rebaixada}")
    if not r.correcoes:
        linhas.append("- nenhuma nova")
    linhas += ["", "## Petições que precisam ser refeitas", ""]
    linhas += [
        f"- rodada {rodada_}, {caso}: viola {', '.join(ids)}"
        for (rodada_, caso), ids in sorted(r.a_refazer.items())
    ] or ["- nenhuma"]
    linhas += ["", "## Exemplos do banco retirados pelas regras do programa", ""]
    linhas += [f"- `{e}`: {c}" for e, c in r.exemplos_retirados] or ["- nenhum"]
    linhas += _secoes_036(r, da_fabrica)
    linhas += [
        "",
        "Para refazer as petições da lista, numa rodada nova (por exemplo b02):",
        "",
        "    uv run python -m fabrica base --rodada b02 --refazer",
        "",
    ]
    return "\n".join(linhas)


def _secoes_036(r: ResultadoRevisao, da_fabrica: bool) -> list[str]:
    """Versões corretas, atualização das parecidas e custo (brief 036)."""
    linhas = ["", "## Versões corretas aplicadas", ""]
    for v in r.versoes:
        if da_fabrica:
            linhas.append(
                f"- {v.caso}: `{v.trecho_novo}` entrou no banco como o senhor escreveu e vira "
                "modelo; o texto da petição não muda"
            )
            continue
        linhas.append(
            f"- {v.caso}, `{v.trecho_antigo}` → `{v.trecho_novo}` (versão r{v.numero}): "
            "o trecho entrou como o senhor escreveu"
            + (", só nesta petição" if v.so_esta_peticao else " e vira modelo")
        )
        linhas += [f"  - aviso do programa: {a}" for a in v.avisos]
    if not r.versoes:
        linhas.append("- nenhuma")
    if r.normas:  # brief 056
        linhas += ["", "## Normas novas na fábrica", "", *(f"- {n}" for n in r.normas)]
    feitas = r.atualizacoes
    contagem = {s: sum(a.situacao == s for a in feitas) for s in ("atualizado", "mantido")}
    pendentes = [a for a in feitas if a.situacao == "a_revisar"]
    linhas += [
        "",
        "## Atualização das petições parecidas",
        "",
        f"- Trechos olhados: {len(feitas)}; atualizados: {contagem['atualizado']}; "
        f"mantidos: {contagem['mantido']}; a revisar pelo senhor: {len(pendentes)}",
    ]

    def onde(a: AtualizacaoTrecho) -> str:
        codigo = elementos.codigo_do_exemplo(a.trecho)
        return f"- rodada {a.rodada}, {a.caso}, trecho {codigo} (`{a.trecho}`), por {a.origem}"

    atualizados = [a for a in feitas if a.situacao == "atualizado"]
    if atualizados:
        linhas += ["", '### Atualizados pelo agente (voltam a "a revisar")', ""]
        linhas += [f"{onde(a)}, versão r{a.versao}: {a.justificativa}" for a in atualizados]
    if pendentes:
        linhas += ["", "### A revisar pelo senhor (a petição não mudou)", ""]
        for a in pendentes:
            linhas.append(f"{onde(a)}: {a.motivo.splitlines()[0] if a.motivo else ''}")
            linhas += [f"  {li}" for li in a.motivo.splitlines()[1:]]
    nomes = {
        "texto_igual": "texto igual, sem IA",
        "troca_de_forma": "troca de forma, sem IA",
        "conteudo": "conteúdo, conferido pela API",
        "mantido": "mantidas",
        "duvida": "casos difíceis",
    }
    if r.no_banco or r.fora:  # brief 054
        linhas += ["", "## Banco inteiro: petições por correção", ""]
        for x in r.no_banco:
            contas = "; ".join(f"{nomes.get(k, k)}: {n}" for k, n in sorted(x.contas.items()))
            linhas.append(f"- {x.causa} — {contas}")
        linhas += [f"- fora do alcance — {motivo}" for motivo in r.fora]
    if frase := propagacao.frase_da_local(r.da_local):  # brief 058
        linhas += ["", "## O que a LLM local escreveu", "", f"- {frase}"]
    if r.vistos:
        linhas += ["", "## Vistos em outros trechos", ""]
        linhas += ["Problemas que já estavam na petição, fora do trecho trocado. Nada mudou."]
        linhas += ["", *(f"- {x}" for x in r.vistos)]
    linhas += [
        "",
        "## Custo desta aplicação",
        "",
        f"- US$ {r.custo_milionesimos / MILIONESIMOS_POR_DOLAR:.2f}",
        "",
    ]
    return linhas
