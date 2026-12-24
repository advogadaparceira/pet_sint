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
gravada aqui, num temporário e depois renomeada. Nela, só o `LEIA-ME.md` e o
`resultado_da_revisao.md` são refeitos; a petição só muda de lugar (para
`a_refazer/`) e o formulário preenchido nunca é sobrescrito.
"""

from __future__ import annotations

import datetime
import os
import re
import secrets
import unicodedata
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Literal

from pydantic import ValidationError

from fabrica import atualizacao, elementos, variantes
from fabrica.comum.api_claude import RESPOSTAS, ApiClaude
from fabrica.comum.arquivos import Arquivos
from fabrica.comum.formatos import (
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
    PeticaoARefazer,
    PeticaoRefeita,
    Resposta,
)
from fabrica.conferencia.regras import MARCA
from fabrica.estado import Servicos

__all__ = [
    "Cancelada",
    "ErroRevisao",
    "Estimativa",
    "Parada",
    "TrechoMudou",
    "aplicar",
    "a_refazer_abertas",
    "atualizar_pasta",
    "estimar",
    "salvar_decisao",
    "do_alcance",
    "ler_correcoes",
    "ler_formulario",
    "motivo_de_refazer",
    "orientacoes_em_markdown",
    "perguntas_do_alcance",
    "preparar",
    "registrar_refeita",
    "violacoes",
]

PASTA_APROVACAO = "peticoes_para_aprovar"
A_REFAZER = "a_refazer"
LEIA_ME = "LEIA-ME.md"
RESULTADO = "resultado_da_revisao.md"
PASTA_BASE = "saida/base"
PASTA_CORRECOES = "saida/correcoes"
CORRECOES = f"{PASTA_CORRECOES}/correcoes.jsonl"
LISTA_A_REFAZER = f"{PASTA_CORRECOES}/a_refazer.jsonl"
REFEITAS = f"{PASTA_CORRECOES}/refeitas.jsonl"
INSTRUCAO = "instrucoes/classificar_correcao.md"
TAREFA = "classificar_correcao"
APROVADOS_NO_PEDIDO = 5  # brief 035, seção 4: até 5 trechos aprovados do mesmo elemento
RODADA = re.compile(r"^b\d{2}$")
SEM_ELEMENTO = "Trecho sem elemento do catálogo"
ITEM = "correcao_{id}"  # nome do item da conferência de uma pergunta ao conferente

APROVO = frozenset({"aprovo", "a", "ok", "sim"})
REPROVO = frozenset({"reprovo", "r", "não", "nao"})
_DECISAO = "Decisão:"
_MOTIVO = "Motivo:"
_VERSAO = "Versão correta:"  # brief 036
ATUALIZADO = "atualizado pelo agente"  # brief 036: no título do trecho trocado
CASO = re.compile(r"^B\d{2}(-[CDEGHIJK]\d{2}-[a-z0-9]+)?$")  # brief 038: caso de cobertura
# Linhas que quebrariam o formulário ou as partes da petição (brief 036).
_LINHA_PROIBIDA = re.compile(r"^(## |<!--|### Trecho |Decisão:|Motivo:|Versão correta:)")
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
    """A classificação pausou (API) ou o gasto cortou: o comando para, retomável."""

    def __init__(self, situacao: str) -> None:
        super().__init__(situacao)
        self.situacao = situacao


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


def _vale_para(correcao: Correcao, tipo: str, mapa_tipo: MapaTipo) -> bool:
    alcance = correcao.classificada.alcance
    if alcance == "todas":
        return True
    if alcance == "tipo_de_peca" or correcao.codigo == elementos.SEM_CODIGO:
        return correcao.tipo_peca == tipo
    # Elemento ou variante (brief 038): vale onde o elemento aparece.
    return correcao.codigo in elementos.codigos_dos_blocos(mapa_tipo)


def do_alcance(
    correcoes: Iterable[Correcao], tipo: str, mapa_tipo: MapaTipo, tipo_correcao: str
) -> list[Correcao]:
    """As correções de um tipo que valem para os pedidos de um tipo de peça."""
    return [
        c
        for c in correcoes
        if c.classificada.tipo == tipo_correcao and _vale_para(c, tipo, mapa_tipo)
    ]


def orientacoes_em_markdown(orientacoes: Sequence[Correcao]) -> str:
    """O título `## Correções do revisor` da parte `estrutura` do pedido de redação."""
    if not orientacoes:
        return ""
    linhas = ["## Correções do revisor", ""]
    linhas += [f"- {c.id}: {c.classificada.texto}" for c in orientacoes]
    return "\n".join(linhas) + "\n"


def perguntas_do_alcance(
    correcoes: Iterable[Correcao], tipo: str, mapa_tipo: MapaTipo
) -> list[tuple[str, str]]:
    """(nome do item, pergunta) de cada pergunta ao conferente do alcance."""
    return [
        (ITEM.format(id=c.id), c.classificada.texto)
        for c in do_alcance(correcoes, tipo, mapa_tipo, "pergunta_ao_conferente")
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
    peticao_marcada: str, tipo: str, mapa_tipo: MapaTipo, correcoes: Iterable[Correcao]
) -> list[tuple[Correcao, str]]:
    """O que as regras do programa do alcance acham na petição: (correção, trecho achado).

    O padrão proibido procura no texto sem marcadores, ou só nas partes do elemento
    quando o alcance é `elemento` (brief 038: só nas da variante, quando é `variante`).
    A fórmula obrigatória de alcance `elemento` ou `variante` é conferida na primeira
    linha não vazia de cada parte; a de outro alcance, no texto inteiro.
    """
    partes = elementos.ler_marcadores(peticao_marcada)
    limpo = elementos.sem_marcadores(peticao_marcada)
    achadas: list[tuple[Correcao, str]] = []
    for c in do_alcance(correcoes, tipo, mapa_tipo, "regra_do_programa"):
        regra = c.classificada
        do_elemento = regra.alcance in ("elemento", "variante")
        textos = (
            [
                p.texto
                for p in partes
                if p.codigo == c.codigo
                and (regra.alcance != "variante" or p.variante == c.variante)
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


def _violacao_no_exemplo(
    c: Correcao, exemplo: ExemploElemento, variante: str | None = None
) -> str | None:
    """A regra no trecho do banco: o padrão no alcance; a fórmula só a de elemento ou de
    variante. `variante`: a do exemplo (brief 038)."""
    regra = c.classificada
    if regra.tipo != "regra_do_programa":
        return None
    if regra.alcance in ("elemento", "variante") and exemplo.codigo != c.codigo:
        return None
    if regra.alcance == "variante" and variante != c.variante:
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
    """Vazio se a regra do programa é segura; senão, por que não é (brief 035, seção 4)."""
    if regra.tipo != "regra_do_programa":
        return ""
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
    """(rodada, caso) → ids das correções violadas, das petições ainda não refeitas."""
    refeitas = {(r.rodada_origem, r.caso) for r in arquivos.ler_linhas(REFEITAS, PeticaoRefeita)}
    abertas: dict[tuple[str, str], list[str]] = {}
    for linha in arquivos.ler_linhas(LISTA_A_REFAZER, PeticaoARefazer):
        chave = (linha.rodada, linha.caso)
        if chave in refeitas:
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
        (r.rodada_origem, r.caso) == (rodada_origem, caso)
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
                variante = dadas.get(candidato) or parte.variante or exemplo.variante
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


def _titulo_do_bloco(bloco: Bloco, catalogo: CatalogoElementos, atualizado: bool = False) -> str:
    nome = nome_do_elemento(bloco.codigo, catalogo)
    if atualizado:
        nome += f" — {ATUALIZADO}"
    return f"### Trecho {bloco.numero} de {bloco.total} — {nome} <!-- trecho: {bloco.trecho} -->"


def _linhas_da_decisao(decisao: str, motivo: str, versao: str) -> list[str]:
    motivo_linhas = motivo.split("\n") if motivo else [""]
    versao_linhas = versao.split("\n") if versao else [""]
    return [
        f"{_DECISAO} {decisao}",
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
) -> str:
    """O formulário; brief 036: com as decisões já escritas e os trechos trocados pelo
    agente marcados no título. Brief 041: o bloco com erro de preenchimento (`com_erro`)
    volta como o responsável o escreveu."""
    decisoes = decisoes or {}
    com_erro = com_erro or {}
    marcados = set(atualizados)
    linhas = [
        f"# Revisão de {ficha.id} — {ficha.rotulo}",
        "",
        "Em cada trecho, escreva na linha Decisão só aprovo ou reprovo. Ao reprovar, "
        "escreva o motivo do erro na linha Motivo, a versão correta do trecho na linha "
        "Versão correta, ou os dois (cada um pode ter várias linhas). Trecho com a linha "
        "Decisão vazia fica para depois.",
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
            )
        )
        linhas += [
            _titulo_do_bloco(bloco, catalogo, bloco.trecho in marcados),
            "",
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

    def linhas_escritas(self, texto: str) -> list[str]:
        """O que vem depois do texto do trecho: a decisão, o motivo e a versão correta,
        sem mudar nada."""
        linhas = list(self.linhas)
        while linhas and not linhas[0].strip():
            linhas = linhas[1:]
        do_texto = texto.splitlines()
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
            return f"a linha {linha[:30]!r} não pode começar assim"
    return ""


def ler_formulario(texto: str, nome: str) -> tuple[list[DecisaoLida], list[str]]:
    """As decisões do formulário e os erros, cada um com o trecho indicado."""
    lidos = ler_blocos(texto, nome)
    lidas = [
        DecisaoLida(b.numero, b.trecho, b.decisao, b.motivo, b.versao) for b in lidos if not b.erro
    ]
    return lidas, [b.erro for b in lidos if b.erro]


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
        onde_esta = ""
        for linha in linhas[onde + 1 if onde is not None else 0 :]:
            if linha.startswith(_VERSAO):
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
        if decisao == "reprovo" and not motivo and not versao:
            erro = "reprovo sem motivo e sem versão correta"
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
            )
        )

    for linha in texto.splitlines():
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
    _leia_me(rodada, fichas, pasta, abertas)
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
    return formulario(ficha, lista, catalogo, decisoes, atualizados, com_erro)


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
                    b.numero, b.trecho, b.decisao, b.motivo, b.versao
                )
        origens = atualizacao.origens_da_peticao(arquivos, rodada, caso)
        ultimas = banco.ultimas_decisoes()
        for bloco in lista:
            antigo = _escrito_antes_da_troca(bloco.trecho, escritos, origens)
            if antigo is None:
                continue
            anteriores[bloco.trecho] = DecisaoLida(
                bloco.numero, bloco.trecho, None, antigo.motivo, antigo.versao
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
    texto = _formulario_da_versao(arquivos, rodada, ficha, lista, catalogo, anteriores, com_erro)
    _guardar_copia(caminho, servicos.relogio())
    _gravar(caminho, texto, sobrescrever=True)
    nome = nome_da_peticao(ficha)
    destino = pasta / A_REFAZER / nome if (pasta / A_REFAZER / nome).exists() else pasta / nome
    _gravar(destino, f"{MARCA}\n\n{elementos.sem_marcadores(versao.marcada)}", sobrescrever=True)
    return avisos


def _escrito_antes_da_troca(
    trecho: str, escritos: Mapping[str, BlocoLido], origens: Sequence[OrigemVersao]
) -> BlocoLido | None:
    """O bloco do formulário que o trecho novo substitui, se o agente o trocou. A versão
    correta do responsável não herda nada: o texto dele já foi aplicado."""
    por_novo = {o.trecho_novo: o for o in origens}
    atual = trecho
    while atual not in escritos:
        origem = por_novo.get(atual)
        if origem is None or origem.origem != "correcao":
            return None
        atual = origem.trecho_antigo
    return escritos[atual] if atual != trecho else None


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
) -> tuple[str, str, str]:
    """Brief 036: grava uma decisão no formulário, na hora (a página usa isto).

    `decisao` vazia desfaz a decisão do trecho. Reprovar exige o motivo, a versão
    correta ou os dois. Correção depois da primeira abertura: trocar ou desfazer a
    decisão nunca apaga o texto escrito; sem motivo e sem versão no pedido, ficam os
    do formulário. Antes de gravar, a versão anterior do formulário vai para
    `.historico/`.

    Brief 041: `lido` é a decisão, o motivo e a versão que a página leu; se o formulário
    já tem outra coisa, nada é gravado (`TrechoMudou`). Devolve os três como ficaram.
    """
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
    if decisao == "reprovo" and not motivo and not versao:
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
    novas = linhas[:onde] + _linhas_da_decisao(decisao, motivo, versao) + [""] + linhas[fim:]
    _guardar_copia(caminho, arquivos.relogio())
    _gravar(caminho, "\n".join(novas), sobrescrever=True)
    return decisao, motivo, versao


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
        novo = _titulo_do_bloco(bloco, catalogo, f" — {ATUALIZADO} <!--" in linha)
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


def _revisados(pasta: Path, caso: str) -> tuple[int, int]:
    caminho = pasta / nome_do_formulario(caso)
    if not caminho.exists():
        return 0, 0
    texto = caminho.read_text(encoding="utf-8")
    total = sum(bool(_BLOCO.match(linha)) for linha in texto.splitlines())
    lidas, _ = ler_formulario(texto, caminho.name)
    return sum(d.decisao is not None for d in lidas), total


def _leia_me(
    rodada: str,
    fichas: Sequence[FichaEscolha],
    pasta: Path,
    abertas: dict[tuple[str, str], list[str]],
) -> None:
    linhas = [f"# Petições para aprovar — rodada {rodada}", "", "## Petições", ""]
    a_refazer: list[str] = []
    for ficha in fichas:
        nome = nome_da_peticao(ficha)
        feitos, total = _revisados(pasta, ficha.id)
        if (rodada, ficha.id) in abertas:
            arquivo = f"{A_REFAZER}/{nome}"
            a_refazer.append(f"- `{arquivo}`: viola {', '.join(abertas[(rodada, ficha.id)])}")
        else:
            arquivo = nome
        linhas.append(
            f"- `{arquivo}` — tipo: {ficha.rotulo}; matéria: {ficha.materia}; "
            f"tese: {ficha.tese}; trechos revisados: {feitos} de {total}"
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
        "2. No Terminal, na pasta `~/github/pet_sint`, rode:",
        "",
        f"   uv run python -m fabrica revisao --aplicar --rodada {rodada}",
        "",
        "   O trecho aprovado vira modelo para os trechos parecidos das outras petições. "
        "O reprovado vira uma correção que vale para todas as petições; a IA decide o "
        "tipo dela, e isso custa centavos por trecho reprovado.",
        f"3. Leia `{RESULTADO}`: as correções criadas e as petições que precisam ser refeitas.",
        "4. Para refazer essas petições, numa rodada nova (por exemplo b02):",
        "",
        "   uv run python -m fabrica base --rodada b02 --refazer",
        "",
    ]
    _gravar(pasta / LEIA_ME, "\n".join(linhas), sobrescrever=True)


# ---------------------------------------------------------------------------
# Aplicar a revisão
# ---------------------------------------------------------------------------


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
    custo_milionesimos: int = 0  # brief 036: o gasto desta aplicação
    arquivo: Path | None = None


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
            }
        )
    )


def _aprovados_pelo_responsavel(banco: elementos.Banco) -> list[ExemploElemento]:
    historicos = banco.historicos()
    return [
        e
        for e in banco.exemplos()
        if (h := historicos.get(e.id)) is not None and h.aprovado and not h.reprovado
    ]


def _sem_os(aprovados: Sequence[ExemploElemento], fora: Iterable[str]) -> list[ExemploElemento]:
    ids = set(fora)
    return [a for a in aprovados if a.id not in ids]


def _conteudo_da_classificacao(
    reprovado: ExemploElemento,
    motivo: str,
    aprovados: Sequence[ExemploElemento],
    versao: str = "",
) -> str:
    mesmos = sorted((a for a in aprovados if a.codigo == reprovado.codigo), key=lambda a: a.id)[
        :APROVADOS_NO_PEDIDO
    ]
    linhas = ["## Trecho reprovado", "", reprovado.texto, "", "## Motivo do revisor", "", motivo]
    if versao:  # brief 036, seção 5
        linhas += ["", "## Versão correta do revisor", "", versao]
    linhas += ["", "## Trechos do mesmo elemento aprovados pelo revisor", ""]
    if not mesmos:
        linhas.append("(nenhum)")
    for a in mesmos:
        linhas += [f"### {a.id}", "", a.texto, ""]
    return "\n".join(linhas) + "\n"


def _classificar(
    api: ApiClaude,
    arquivos: Arquivos,
    rodada: str,
    caso: str,
    reprovado: ExemploElemento,
    motivo: str,
    ficha: FichaEscolha,
    aprovados: Sequence[ExemploElemento],
    versao: str = "",
    variante_do_trecho: str | None = None,
    vez: int = 1,
) -> tuple[CorrecaoClassificada | None, str]:
    """A classificação da IA, ou None e o porquê (recusa, fora do formato depois do t2).

    `vez` (brief 041): a da correção deste trecho; da segunda em diante, com outro motivo,
    o pedido tem outro nome, para não reaproveitar a resposta dada ao motivo antigo.
    """
    catalogo = elementos.ler_catalogo_gravado(arquivos)
    estrutura = elementos.ficha_do_elemento(reprovado.codigo, catalogo)
    if variante_do_trecho:  # brief 038: as variantes do elemento e a do trecho
        lista = variantes.todas(arquivos).get(reprovado.codigo, [])
        estrutura = "\n".join(
            [
                estrutura.rstrip("\n"),
                "",
                *elementos.variantes_em_markdown(reprovado.codigo, lista),
                f"Variante do trecho reprovado: `{variante_do_trecho}`",
                "",
            ]
        )
    partes = {
        "instrucoes": arquivos.ler_texto(INSTRUCAO),
        "estrutura": estrutura,
        "ficha": f"tipo: {ficha.rotulo}\nmatéria: {ficha.materia}\ntese: {ficha.tese}\n",
        "conteudo": _conteudo_da_classificacao(reprovado, motivo, aprovados, versao),
    }
    peca = f"{rodada}_{caso}_{reprovado.id}" + (f"_n{vez}" if vez > 1 else "")
    caminho = api.gravar_pedido(rodada, peca, None, TAREFA, partes, CorrecaoClassificada)
    for tentativa in (1, 2):
        situacao = api.coletar(caminho)
        if situacao in ("pausa", "corte"):
            raise Parada(situacao)
        if situacao == "recusa":
            return None, "a IA recusou a classificação"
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
    return arquivos.ler_json(
        f"{PASTA_BASE}/{rodada}/aprovadas/{caso}_ficha_escolha.json", FichaEscolha
    )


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
    if servicos.api_claude is None:
        raise ErroRevisao("há trecho reprovado e falta a chave da API (variável ANTHROPIC_API_KEY)")
    ficha = _ficha(arquivos, rodada, caso)
    variante = elementos.Banco(arquivos).variante_de(reprovado)  # brief 038
    classificada, rebaixada = _classificar(
        servicos.api_claude,
        arquivos,
        rodada,
        caso,
        reprovado,
        motivo,
        ficha,
        aprovados,
        versao,
        variante,
        len(do_trecho) + 1,
    )
    if classificada is not None and classificada.alcance == "variante" and variante is None:
        classificada = classificada.model_copy(update={"alcance": "elemento"})
    if classificada is None:
        classificada = CorrecaoClassificada(
            tipo="orientacao_ao_redator",
            alcance="elemento",
            texto=motivo,
            padrao_proibido="",
            formula_obrigatoria="",
            justificativa=rebaixada,
        )
    else:
        porque = _insegura(classificada, reprovado, aprovados)
        if porque:
            rebaixada = f"regra do programa insegura: {porque}"
            classificada = classificada.model_copy(
                update={
                    "tipo": "orientacao_ao_redator",
                    "padrao_proibido": "",
                    "formula_obrigatoria": "",
                }
            )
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
        variante=variante,
    )
    arquivos.acrescentar_linha(CORRECOES, correcao)
    return correcao


def _reconferir(rodada: str, servicos: Servicos, resultado: ResultadoRevisao) -> set[str]:
    """As regras do programa sobre as aprovadas e os exemplos oferecidos, sem API.

    Devolve as rodadas cuja pasta de aprovação mudou.
    """
    arquivos = servicos.arquivos
    regras = [c for c in ler_correcoes(arquivos) if c.classificada.tipo == "regra_do_programa"]
    if not regras:
        return set()
    mapa: MapaTipos = elementos.ler_mapa(arquivos)
    abertas = a_refazer_abertas(arquivos)
    refeitas = {(r.rodada_origem, r.caso) for r in arquivos.ler_linhas(REFEITAS, PeticaoRefeita)}
    mudadas: set[str] = set()
    for caminho in arquivos.listar(PASTA_BASE, "*/aprovadas/*_ficha_escolha.json"):
        ficha = arquivos.ler_json(caminho, FichaEscolha)
        da_rodada = PurePosixPath(caminho).parts[2]
        chave = (da_rodada, ficha.id)
        if chave in refeitas:
            continue
        # Brief 036: a versão mais nova, com os trechos já consertados pelo agente.
        marcada = atualizacao.versao_atual(arquivos, da_rodada, ficha.id).marcada
        achadas = violacoes(marcada, ficha.tipo, elementos.mapa_do_tipo(mapa, ficha.tipo), regras)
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
        if chave in abertas:
            pasta = pasta_de_aprovacao(arquivos, da_rodada)
            if (pasta / nome_da_peticao(ficha)).exists():
                _mover_para_refazer(pasta, nome_da_peticao(ficha))
                mudadas.add(da_rodada)
    banco = elementos.Banco(arquivos)
    historicos = banco.historicos()
    for exemplo in banco.exemplos():
        h = historicos.get(exemplo.id)
        if h is not None and not h.oferecido:
            continue
        for c in regras:
            achado = _violacao_no_exemplo(c, exemplo, banco.variante_de(exemplo))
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
                resultado.exemplos_retirados.append((exemplo.id, c.id))
                break
    return mudadas


@dataclass(frozen=True)
class Estimativa:
    """Brief 036: antes de gastar, quantos trechos o agente vai olhar e quanto custa.

    Pessimista: cada trecho conta o pedido de atualização e uma conferência completa,
    com o teto de saída das tarefas. A correção ainda não classificada conta os trechos
    do mesmo elemento; a regra do programa pode olhar menos.
    """

    decisoes: int
    classificacoes: int
    versoes: int
    trechos: int
    custo_milionesimos: int
    limite_centavos: int
    avisos: tuple[str, ...] = ()  # brief 041: texto mudado que não é aplicado de novo

    @property
    def dolares(self) -> float:
        return self.custo_milionesimos / MILIONESIMOS_POR_DOLAR

    @property
    def aviso(self) -> bool:
        return self.custo_milionesimos > self.limite_centavos * MILIONESIMOS_POR_CENTAVO


MILIONESIMOS_POR_CENTAVO = 1_000_000
MILIONESIMOS_POR_DOLAR = 100 * MILIONESIMOS_POR_CENTAVO


def estimar(rodada: str, servicos: Servicos, novidades: Novidades | None = None) -> Estimativa:
    """A estimativa da aplicação das decisões novas da rodada, sem chamar a API."""
    _rodada(rodada)
    arquivos = servicos.arquivos
    banco = elementos.Banco(arquivos)
    if novidades is None:
        novidades = _novidades(rodada, arquivos, banco)
    novas = novidades.decisoes
    catalogo = elementos.ler_catalogo_gravado(arquivos)
    instrucao = arquivos.ler_texto(INSTRUCAO)
    existentes = {(c.rodada, c.caso, c.trecho, c.motivo) for c in ler_correcoes(arquivos)}
    todos = atualizacao.todos_os_trechos(arquivos, banco)
    custo = classificacoes = versoes = trechos = 0
    for caso, d in novas:
        reprovado = banco.exemplo(d.trecho) if d.decisao == "reprovo" else None
        if reprovado is None:
            continue
        if d.motivo and (rodada, caso, d.trecho, d.motivo) not in existentes:
            classificacoes += 1
            texto = instrucao + elementos.ficha_do_elemento(reprovado.codigo, catalogo)
            custo += atualizacao.custo_previsto(
                servicos, TAREFA, texto + reprovado.texto + d.motivo + d.versao
            )
        versoes += bool(d.versao)
        origens = int(bool(d.motivo)) + int(bool(d.versao))
        for alvo in atualizacao.mesmo_elemento(
            arquivos, banco, rodada, caso, reprovado.codigo, reprovado.tipo, todos
        ):
            trechos += origens
            custo += origens * atualizacao.custo_de_olhar(alvo, servicos)
    for origem in atualizacao.pendentes(arquivos):
        for alvo in atualizacao.alvos(origem, arquivos, banco, todos):
            trechos += 1
            custo += atualizacao.custo_de_olhar(alvo, servicos)
    return Estimativa(
        decisoes=len(novas),
        classificacoes=classificacoes,
        versoes=versoes,
        trechos=trechos,
        custo_milionesimos=custo,
        limite_centavos=servicos.config.geral.revisao.aviso_estimativa_centavos,
        avisos=tuple(novidades.avisos),
    )


def aplicar(
    rodada: str,
    servicos: Servicos,
    avisar: Callable[[str], None] = lambda linha: None,
    confirmar: Callable[[Estimativa], bool] = lambda estimativa: True,
) -> ResultadoRevisao:
    """Aplica as decisões novas dos formulários da rodada (briefs 035 e 036).

    Antes de gastar, `confirmar` recebe a estimativa; sem confirmação, nada é aplicado
    (`Cancelada`). Depois das decisões, o agente atualiza as petições parecidas.
    """
    _rodada(rodada)
    arquivos = servicos.arquivos
    pasta = pasta_de_aprovacao(arquivos, rodada)
    banco = elementos.Banco(arquivos)
    novidades = _novidades(rodada, arquivos, banco)
    novas = novidades.decisoes
    estimativa = estimar(rodada, servicos, novidades)
    if estimativa.custo_milionesimos > 0 and not confirmar(estimativa):
        raise Cancelada("o responsável não confirmou a estimativa; nada foi aplicado")
    inicio = servicos.gasto.total_gasto()
    resultado = ResultadoRevisao(avisos=list(novidades.avisos))
    for aviso in novidades.avisos:
        avisar(aviso)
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
            resultado.aprovados.append((caso, d.numero, d.trecho))
        elif aplicada is not None:  # brief 041: a decisão aplicada foi desfeita
            _evento(banco, d.trecho, "decisao_desfeita", rodada, caso, servicos)
            resultado.desfeitos.append((caso, d.numero, d.trecho, aplicada))
            avisar(f"{caso}, trecho {d.numero}: decisão desfeita ({aplicada})")
        if aplicada == "reprovo":
            for c in correcoes_antigas:
                if (c.rodada, c.caso, c.trecho) == (rodada, caso, d.trecho):
                    resultado.mantidas.append((caso, d.numero, c.id))
                    avisar(f"{caso}, trecho {d.numero}: a correção {c.id} continua valendo")
    # O trecho reprovado agora, mesmo aprovado antes, não vai como modelo à classificação.
    reprovados_agora = [d.trecho for _, d in novas if d.decisao == "reprovo"]
    for caso, d in novas:
        if d.decisao != "reprovo":
            continue
        reprovado = banco.exemplo(d.trecho)
        if reprovado is None:
            raise ErroRevisao(f"{caso}, trecho {d.numero}: {d.trecho} não está no banco")
        correcao: Correcao | None = None
        if d.motivo:
            aprovados = _sem_os(_aprovados_pelo_responsavel(banco), reprovados_agora)
            correcao = _criar_correcao(
                rodada, caso, reprovado, d.motivo, servicos, aprovados, d.versao
            )
            resultado.correcoes.append(correcao)
            avisar(
                f"{caso}, trecho {d.numero}: correção {correcao.id} ({correcao.classificada.tipo})"
            )
        motivo = d.motivo or atualizacao.VERSAO_CORRETA
        item = correcao.id if correcao is not None else None
        if d.versao:  # brief 036, seção 2: a versão correta entra literalmente
            origem = atualizacao.aplicar_versao(
                rodada, caso, d.trecho, d.versao, servicos, motivo, item
            )
            resultado.versoes.append(origem)
            avisar(f"{caso}, trecho {d.numero}: versão correta na versão r{origem.numero}")
        _evento(
            banco,
            d.trecho,
            "reprovado_pelo_responsavel",
            rodada,
            caso,
            servicos,
            motivo=motivo,
            item=item,
        )
        resultado.reprovados.append((caso, d.numero, d.trecho, motivo))
    # Brief 036, seção 3: as petições parecidas, trecho a trecho.
    andamento = atualizacao.atualizar_parecidos(servicos, avisar)
    resultado.atualizacoes = andamento.linhas
    resultado.avisos += andamento.avisos
    mudadas = _reconferir(rodada, servicos, resultado) | {rodada}
    abertas = a_refazer_abertas(arquivos)
    resultado.a_refazer = abertas
    for outra in sorted(mudadas):
        fichas = _aprovadas(arquivos, outra)
        pasta_outra = pasta_de_aprovacao(arquivos, outra)
        if fichas and pasta_outra.is_dir():
            _leia_me(outra, fichas, pasta_outra, abertas)
    resultado.custo_milionesimos = servicos.gasto.total_gasto() - inicio
    resultado.arquivo = pasta / RESULTADO
    _gravar(resultado.arquivo, _resultado_markdown(rodada, resultado), sobrescrever=True)
    return resultado


def _resultado_markdown(rodada: str, r: ResultadoRevisao) -> str:
    linhas = [f"# Resultado da revisão — rodada {rodada}", "", "## Trechos aprovados", ""]
    linhas += [
        f"- {caso}, trecho {n} (`{t}`): vira modelo para os trechos parecidos"
        for caso, n, t in r.aprovados
    ] or ["- nenhum novo"]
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
    linhas += _secoes_036(r)
    linhas += [
        "",
        "Para refazer as petições da lista, numa rodada nova (por exemplo b02):",
        "",
        "    uv run python -m fabrica base --rodada b02 --refazer",
        "",
    ]
    return "\n".join(linhas)


def _secoes_036(r: ResultadoRevisao) -> list[str]:
    """Versões corretas, atualização das parecidas e custo (brief 036)."""
    linhas = ["", "## Versões corretas aplicadas", ""]
    for v in r.versoes:
        linhas.append(
            f"- {v.caso}, `{v.trecho_antigo}` → `{v.trecho_novo}` (versão r{v.numero}): "
            "o trecho entrou como o senhor escreveu e vira modelo"
        )
        linhas += [f"  - aviso do programa: {a}" for a in v.avisos]
    if not r.versoes:
        linhas.append("- nenhuma")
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
    linhas += [
        "",
        "## Custo desta aplicação",
        "",
        f"- US$ {r.custo_milionesimos / MILIONESIMOS_POR_DOLAR:.2f}",
        "",
    ]
    return linhas
