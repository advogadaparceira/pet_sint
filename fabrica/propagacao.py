"""A correção que vale para o banco inteiro (brief 054).

Uma causa é uma correção do responsável (`K0001`, com a versão correta, se ele a escreveu),
uma versão correta sem motivo (o id do exemplo dela) ou uma regra de forma (`F0001`, de
`dados/acervo/regras_de_forma.json`). Cada causa é comparada com os trechos do banco
(`acervo.py`) em três camadas:

1. Texto igual, sem IA: o trecho com o mesmo texto do reprovado, do mesmo elemento e da
   mesma variante, recebe a versão correta como o responsável a escreveu. Só se a
   correção não depende do caso.
2. Troca de forma, sem IA: as trocas de texto exato que a classificação propôs, se o
   programa as confirmar (`trocas_que_valem`); e as regras de forma.
3. Conteúdo, com IA: a triagem lê os textos candidatos, uma vez cada; o que muda é
   reescrito com a petição inteira à vista, e a troca só vale depois de confirmada (na
   petição-modelo, pela conferência completa dela). O texto idêntico em várias petições
   dos lotes e das rodadas, cuja correção não depende do caso, é reescrito e confirmado
   uma vez e vai para todas (brief 055).

Nas três, a troca que mude marca ou título, traga norma sem prova, dado que pareça real ou
colchete fora do padrão não é feita: o trecho fica como está e vai às dúvidas. Brief 056: o
texto que o responsável escreveu só não entra se mudar marca ou título; o resto é aviso.

As normas que ele escreve entram em `saida/acervo/normas_do_responsavel.jsonl`
(`acertar_normas`) enquanto a correção delas vale, e a IA pode citá-las. Se o erro é a falta
de norma, a IA só lê as seções que não citam nenhuma.

O que já foi feito é lido do disco, das versões e das linhas gravadas; nada é olhado nem
pedido duas vezes. Por isso aplicar de novo continua de onde parou, e a petição que entrou
no banco depois recebe as correções antigas.
"""

from __future__ import annotations

import contextlib
import datetime
import functools
import hashlib
import math
import re
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field, replace
from pathlib import PurePosixPath
from typing import Any, Literal

from pydantic import BaseModel, ValidationError

from fabrica import acervo, atualizacao, base, elementos, pendencia, revisao_fabrica
from fabrica import revisao_trechos as revisao
from fabrica.comum.api_claude import RESPOSTAS, ApiClaude
from fabrica.comum.arquivos import Arquivos
from fabrica.comum.formatos import (
    ROTULO_POR_NOME,
    AtualizacaoTrecho,
    CamadaDaTroca,
    Correcao,
    CorrecaoClassificada,
    ExemploElemento,
    NormaDoResponsavel,
    OrigemVersao,
    Propagacao,
    ReescritaUnica,
    RegraDeForma,
    RegrasDeForma,
    Reprovacao,
    Resposta,
    RespostaAtualizacao,
    RespostaConfirmacao,
    RespostaTriagem,
    TabelaNormas,
    Triagem,
    TrocaDeTexto,
)
from fabrica.comum.gasto import LimiteDaAplicacao
from fabrica.conferencia import citacoes
from fabrica.estado import Servicos

REGRAS = "dados/acervo/regras_de_forma.json"
PROPAGACAO = "saida/acervo/propagacao.jsonl"
TRIAGENS = "saida/acervo/triagens.jsonl"
REPROVACOES = "saida/acervo/reprovacoes.jsonl"
REESCRITAS = "saida/acervo/reescritas.jsonl"
INSTRUCAO_TRIAGEM = "instrucoes/triar_trechos.md"
INSTRUCAO_CONFIRMACAO = "instrucoes/confirmar_troca.md"
TRIAGEM, CONFIRMACAO = "triar_trechos", "confirmar_troca"
SEM_RESPOSTA = "a IA não respondeu sobre este trecho"
OUTRA_DEPOIS = "outra correção mexeu depois no mesmo trecho"
COMO_ACERTAR = (
    "Deixe as linhas que começam com “#” ou “<!--” iguais às do trecho e responda de novo"
)
_COLCHETES = re.compile(r"\[[^\[\]\n]*\]")

Onde = tuple[str, int]  # petição e parte
type Par = tuple[acervo.Peticao, acervo.Trecho]
Exato = tuple[str, str | None, str]  # elemento, variante e o texto, caractere por caractere


# ---------------------------------------------------------------------------
# As causas
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Causa:
    id: str
    nome: str
    rodada: str = ""
    caso: str = ""
    trecho: str = ""  # o reprovado
    codigo: str = ""
    tipo: str = ""  # nome curto do tipo de peça
    variante: str | None = None  # a do trecho reprovado
    reprovado: str = ""  # o texto reprovado
    correcao: Correcao | None = None
    versao: OrigemVersao | None = None
    versao_texto: str = ""  # a versão correta, já com as regras de forma
    classificada: CorrecaoClassificada | None = None
    trocas: tuple[TrocaDeTexto, ...] = ()
    descarte: str = ""  # por que as trocas propostas não valem
    regra: RegraDeForma | None = None

    @property
    def ids(self) -> set[str]:
        """Os nomes com que a causa pode estar gravada: até o brief 054, a versão correta
        com motivo era olhada à parte da correção."""
        return {self.id} | ({self.versao.causa} if self.versao is not None else set())

    @property
    def rotulo(self) -> str:
        return ROTULO_POR_NOME.get(self.tipo, self.tipo)

    @property
    def peticao(self) -> str:
        """A petição-modelo de onde a correção veio; vazio se veio da fábrica."""
        do_modelo = self.rodada and not revisao_fabrica.da_fabrica(self.rodada)
        return f"{self.rodada}_{self.caso}" if do_modelo else ""

    @property
    def escritos(self) -> list[str]:
        """O que o responsável escreveu nesta correção."""
        motivo = self.correcao.motivo if self.correcao is not None else ""
        return [x for x in (motivo, self.versao_texto) if x]

    @property
    def depende_do_caso(self) -> bool:
        return self.classificada is None or self.classificada.depende_do_caso


def ler_regras(arquivos: Arquivos) -> list[RegraDeForma]:
    return arquivos.ler_json(REGRAS, RegrasDeForma).regras


@functools.lru_cache(maxsize=64)
def _padrao_da_regra(lacunas: tuple[str, ...], antes_de: tuple[str, ...]) -> re.Pattern[str]:
    maiores = sorted(lacunas, key=len, reverse=True)
    lacuna = "|".join(re.escape(x) for x in maiores)
    palavras = "|".join(re.escape(x) for x in antes_de)
    return re.compile(rf"(?<![\w])(?:{lacuna})(?=\s+(?:{palavras})\b)", re.IGNORECASE)


def aplicar_regra(regra: RegraDeForma, texto: str) -> tuple[str, int]:
    padrao = _padrao_da_regra(tuple(regra.lacunas), tuple(regra.antes_de))
    return padrao.subn(lambda _: regra.para, texto)


def _com_as_regras(texto: str, regras: Iterable[RegraDeForma]) -> str:
    for regra in regras:
        texto, _ = aplicar_regra(regra, texto)
    return texto


def _inteiro(texto: str) -> str:
    """O texto exato, sem casar no meio de uma palavra."""
    antes = r"(?<!\w)" if re.match(r"\w", texto) else ""
    depois = r"(?!\w)" if re.search(r"\w\Z", texto) else ""
    return f"{antes}{re.escape(texto)}{depois}"


def trocar(texto: str, trocas: Sequence[TrocaDeTexto]) -> tuple[str, int]:
    """Uma passada só: o que uma troca escreveu não é trocado por outra, e onde o texto
    novo já está (`CEP` → `CEP nº`) nada muda."""
    if not trocas:
        return texto, 0
    para = {t.de: t.para for t in trocas}
    prontos = {t.para for t in trocas if t.para and t.de in t.para}
    ordem = [*sorted(prontos, key=len, reverse=True), *sorted(para, key=len, reverse=True)]
    feitas = 0

    def novo(m: re.Match[str]) -> str:
        nonlocal feitas
        if m.group() in prontos:
            return m.group()
        feitas += 1
        return para[m.group()]

    return re.sub("|".join(_inteiro(x) for x in ordem), novo, texto), feitas


def trocas_que_valem(
    trocas: Sequence[TrocaDeTexto], reprovado: str, versao: str, aprovados: Iterable[str]
) -> tuple[tuple[TrocaDeTexto, ...], str]:
    """As trocas propostas pela IA, se o programa as confirmar; senão, nenhuma e o porquê."""
    if not trocas:
        return (), ""
    if any(not t.de.strip() or t.de == t.para for t in trocas):
        return (), "a IA propôs uma troca vazia"
    for t in trocas:
        if t.de not in reprovado:
            return (), f"“{t.de}” não está no trecho reprovado"
    if versao and trocar(reprovado, trocas)[0].strip() != versao.strip():
        return (), "as trocas não levam o trecho reprovado à versão correta"
    for texto in aprovados:
        if trocar(texto, trocas)[1]:
            return (), "a troca mudaria um trecho que o senhor aprovou"
    return tuple(trocas), ""


def montar(
    id_: str,
    reprovado: ExemploElemento,
    texto_reprovado: str,
    correcao: Correcao | None,
    versao: OrigemVersao | None,
    texto_da_versao: str,
    classificada: CorrecaoClassificada | None,
    servicos: Servicos,
    aprovados: Iterable[str],
) -> Causa:
    versao_texto = _com_as_regras(texto_da_versao, ler_regras(servicos.arquivos))
    propostas = classificada.trocas if classificada is not None else []
    trocas, descarte = trocas_que_valem(propostas, texto_reprovado, texto_da_versao, aprovados)
    if correcao is not None:
        nome = correcao.classificada.texto
    else:
        nome = f"Versão correta escrita na petição {reprovado.caso}"
    return Causa(
        id=id_,
        nome=nome,
        rodada=reprovado.rodada,
        caso=reprovado.caso,
        trecho=reprovado.id,
        codigo=reprovado.codigo,
        tipo=reprovado.tipo,
        variante=reprovado.variante,
        reprovado=texto_reprovado,
        correcao=correcao,
        versao=versao,
        versao_texto=versao_texto,
        classificada=classificada,
        trocas=trocas,
        descarte=descarte,
    )


def prevista(
    rodada: str,
    reprovado: ExemploElemento,
    motivo: str,
    versao: str,
    classificada: CorrecaoClassificada | None,
    servicos: Servicos,
    aprovados: Iterable[str],
) -> Causa:
    """Para a estimativa: a causa que a decisão ainda vai criar. Não é gravada."""
    correcao = None
    if motivo:
        orientacao = CorrecaoClassificada(
            tipo="orientacao_ao_redator",
            alcance="elemento",
            texto=motivo,
            padrao_proibido="",
            formula_obrigatoria="",
            justificativa="",
        )
        classificada = classificada or orientacao
        correcao = Correcao(
            id="K0000",
            data=servicos.relogio().date(),
            rodada=rodada,
            trecho=reprovado.id,
            caso=reprovado.caso,
            tipo_peca=reprovado.tipo,
            codigo=reprovado.codigo,
            motivo=motivo,
            classificada=classificada,
            rebaixada="",
            variante=reprovado.variante,
        )
    return montar(
        f"nova:{reprovado.id}",
        reprovado,
        reprovado.texto,
        correcao,
        None,
        versao,
        classificada,
        servicos,
        aprovados,
    )


def _reprovado_de(
    rodada: str, caso: str, trecho: str, banco: elementos.Banco, servicos: Servicos
) -> ExemploElemento | None:
    """O trecho reprovado na forma do banco, com o elemento e a variante que valem."""
    if revisao_fabrica.da_fabrica(rodada):
        try:
            return revisao_fabrica._reprovado(caso, trecho, servicos)
        except revisao.ErroRevisao:
            return None
    gravado = banco.exemplo(trecho)
    return revisao._que_valem([gravado], banco)[0] if gravado is not None else None


def causas(servicos: Servicos) -> list[Causa]:
    """Todas, na ordem em que valem: as regras de forma e, depois, as correções e as
    versões corretas, na ordem em que o responsável as fez."""
    arquivos = servicos.arquivos
    banco = elementos.Banco(arquivos)
    lista = [Causa(id=r.id, nome=r.nome, regra=r) for r in ler_regras(arquivos)]
    versoes = atualizacao._versoes_corretas(arquivos)
    da_correcao = {v.correcao: v for v in versoes if v.correcao}
    por_id = {v.causa: v for v in versoes}
    trecho_da_versao = {v.causa: v.trecho_antigo for v in versoes}
    for e in revisao_fabrica._decisoes(arquivos):  # na fábrica, a ligação está na decisão
        if e.novo_exemplo in por_id:
            trecho_da_versao[e.novo_exemplo] = e.exemplo
            if e.item:
                da_correcao[e.item] = por_id[e.novo_exemplo]
    modelos = revisao._aprovados_pelo_responsavel(banco)
    aprovados = [e.texto for e in modelos]
    com_k: set[str] = set()
    ordenadas: list[tuple[Any, Causa]] = []
    for c in revisao.ler_correcoes(arquivos):
        reprovado = _reprovado_de(c.rodada, c.caso, c.trecho, banco, servicos)
        if reprovado is None:
            continue
        reprovado = reprovado.model_copy(update={"codigo": c.codigo, "variante": c.variante})
        v = da_correcao.get(c.id)
        texto = v.texto_novo if v is not None else ""
        if v is not None:
            com_k.add(v.causa)
        causa = montar(
            c.id, reprovado, reprovado.texto, c, v, texto, c.classificada, servicos, aprovados
        )
        ordenadas.append(((c.data, 0, c.id), causa))
    lidas = arquivos.ler_linhas(REPROVACOES, Reprovacao)
    for v in versoes:
        if v.causa in com_k:
            continue
        trecho = trecho_da_versao[v.causa]
        reprovado = _reprovado_de(v.rodada, v.caso, trecho, banco, servicos)
        modelo = banco.exemplo(v.trecho_novo)
        if modelo is None:
            continue
        [modelo] = revisao._que_valem([modelo], banco)
        classificada = next(
            (
                r.classificada
                for r in reversed(lidas)
                if (r.rodada, r.caso, r.trecho) == (v.rodada, v.caso, trecho)
                and r.versao.strip() == v.texto_novo.strip()
            ),
            None,
        )
        if classificada is not None:
            classificada, _ = revisao.segura(classificada, reprovado or modelo, modelos)
        base_ = modelo.model_copy(update={"id": trecho})
        # Na fábrica, a versão escrita antes deste brief não diz de que trecho veio.
        texto = v.texto_antigo or (reprovado.texto if reprovado is not None else "")
        causa = montar(
            v.causa, base_, texto, None, v, v.texto_novo, classificada, servicos, aprovados
        )
        ordenadas.append(((v.data.date(), 1, v.data.isoformat()), causa))
    return [*lista, *(causa for _, causa in sorted(ordenadas, key=lambda par: par[0]))]


# ---------------------------------------------------------------------------
# O alcance
# ---------------------------------------------------------------------------


@functools.lru_cache(maxsize=60_000)
def _igualar(texto: str) -> str:
    return pendencia.igualar(texto)


def _do_mesmo_elemento(causa: Causa, p: acervo.Peticao, t: acervo.Trecho) -> bool:
    if t.codigo != causa.codigo:
        return False
    return causa.codigo != elementos.SEM_CODIGO or p.tipo == causa.rotulo


def _no_alcance(causa: Causa, p: acervo.Peticao, t: acervo.Trecho) -> bool:
    if causa.regra is not None:
        return True
    alcance = causa.classificada.alcance if causa.classificada is not None else "elemento"
    if alcance == "todas":
        return True
    if alcance == "tipo_de_peca":
        return p.tipo == causa.rotulo
    if not _do_mesmo_elemento(causa, p, t):
        return False
    # A versão correta sem motivo é modelo só da variante dela (brief 038).
    so_a_variante = alcance == "variante" or causa.correcao is None
    return not so_a_variante or t.variante == causa.variante


def _violado(causa: Causa, t: acervo.Trecho) -> bool:
    """A regra do programa acha a violação no texto, sem IA."""
    regra = causa.classificada
    if regra is None:
        return False
    if regra.padrao_proibido:
        return revisao._procurar(regra.padrao_proibido, t.texto) is not None
    if regra.formula_obrigatoria and regra.alcance in ("elemento", "variante"):
        return not revisao._contem(revisao._primeira_linha(t.texto), regra.formula_obrigatoria)
    return False


@dataclass(frozen=True)
class SemIA:
    texto: str
    camada: CamadaDaTroca
    ocorrencias: int


def sem_ia(causa: Causa, p: acervo.Peticao, t: acervo.Trecho) -> SemIA | None:
    """O texto novo do trecho pelas camadas 1 e 2, ou None."""
    if causa.regra is not None:
        novo, quantas = aplicar_regra(causa.regra, t.texto)
        return SemIA(novo, "troca_de_forma", quantas) if quantas else None
    if t.aprovado or not _no_alcance(causa, p, t):
        return None
    if (
        causa.versao_texto
        and not causa.depende_do_caso
        and causa.codigo != elementos.SEM_CODIGO
        and (t.codigo, t.variante) == (causa.codigo, causa.variante)
        and causa.reprovado
        and _igualar(t.texto) == _igualar(causa.reprovado)
        and t.texto != causa.versao_texto.strip("\n")
    ):
        return SemIA(causa.versao_texto.strip("\n"), "texto_igual", 1)
    novo, quantas = trocar(t.texto, causa.trocas)
    return SemIA(novo, "troca_de_forma", quantas) if quantas else None


type SemNorma = Callable[[acervo.Peticao, acervo.Trecho], bool]


def _candidato(causa: Causa, p: acervo.Peticao, t: acervo.Trecho, sem_norma: SemNorma) -> bool:
    """Camada 3: a IA tem de ler este texto? `sem_norma`: a seção do trecho não cita nenhuma."""
    if causa.regra is not None or p.id == causa.peticao:
        return False
    igual = _igualar(t.texto)
    if causa.versao_texto and igual == _igualar(causa.versao_texto):
        return False
    do_elemento = _do_mesmo_elemento(causa, p, t) and _no_alcance(causa, p, t)
    if causa.classificada is not None and causa.classificada.falta_de_norma:  # brief 056
        return do_elemento and sem_norma(p, t)
    if do_elemento and causa.reprovado and igual == _igualar(causa.reprovado):
        return True
    c = causa.classificada
    if c is None:
        return do_elemento
    if c.tipo == "regra_do_programa":
        if _no_alcance(causa, p, t) and _violado(causa, t):
            return True
        if not causa.versao_texto:
            return False
    if c.busca_completa:
        return do_elemento
    termos = [x for x in map(_igualar, c.termos_de_busca) if x]
    if termos:
        return _no_alcance(causa, p, t) and any(x in igual for x in termos)
    return do_elemento and not causa.trocas


# ---------------------------------------------------------------------------
# O que já foi feito
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Feita:
    """Uma versão gravada, da base ou do acervo, na mesma forma."""

    causa: str
    camada: str
    acao: Literal["trocar", "desfazer", "refazer"]
    antigo: str
    novo: str
    ocorrencias: int
    numero: int
    trecho_antigo: str = ""
    trecho_novo: str = ""


_ACOES: dict[str, Literal["trocar", "desfazer", "refazer"]] = {
    "desfazer": "desfazer",
    "refazer": "refazer",
}


class Historico:
    """O que está no disco, por petição e parte."""

    def __init__(self, arquivos: Arquivos) -> None:
        self.arquivos = arquivos
        self.feitas: dict[Onde, list[Feita]] = {}
        self._parte_de: dict[tuple[str, str], int] = {}
        origens = sorted(atualizacao.todas_as_origens(arquivos), key=lambda o: o.numero)
        for o in origens:
            id_ = f"{o.rodada}_{o.caso}"
            for trecho in (o.trecho_antigo, o.trecho_novo):
                self._parte_de[id_, trecho] = o.parte
            # A versão do próprio responsável e a fórmula ficam na pilha, sem causa.
            causa = "" if o.origem in ("versao_correta", "enderecamento") else o.causa
            camada = "conteudo" if o.origem == "correcao" else o.origem
            self._somar(
                (id_, o.parte),
                Feita(
                    causa,
                    camada,
                    _ACOES.get(o.origem, "trocar"),
                    o.texto_antigo,
                    o.texto_novo,
                    o.ocorrencias,
                    o.numero,
                    o.trecho_antigo,
                    o.trecho_novo,
                ),
            )
        for lista in acervo._versoes(arquivos).values():
            for v in lista:
                self._somar(
                    (v.peticao, v.parte),
                    Feita(
                        v.causa,
                        v.camada,
                        v.acao,
                        v.texto_antigo,
                        v.texto_novo,
                        v.ocorrencias,
                        v.numero,
                    ),
                )
        self.linhas: dict[tuple[str, str, int], Propagacao] = {
            (x.causa, x.peticao, x.parte): x for x in arquivos.ler_linhas(PROPAGACAO, Propagacao)
        }
        self.olhados: dict[tuple[str, str, int], AtualizacaoTrecho] = {}
        self._sem_parte: dict[tuple[str, str], list[AtualizacaoTrecho]] = {}
        for a in arquivos.ler_linhas(atualizacao.ATUALIZACOES, AtualizacaoTrecho):
            id_ = f"{a.rodada}_{a.caso}"
            parte = self._parte_de.get((id_, a.trecho))
            if parte is None:  # nunca foi trocado: a parte é a do trecho atual
                self._sem_parte.setdefault((id_, a.trecho), []).append(a)
            else:
                self.olhados[a.origem, id_, parte] = a

    def _somar(self, onde: Onde, feita: Feita) -> None:
        self.feitas.setdefault(onde, []).append(feita)

    def situar(self, peticoes: Iterable[acervo.Peticao]) -> None:
        """A parte dos trechos olhados que nunca foram trocados."""
        for p in peticoes:
            if p.origem != acervo.BASE:
                continue
            for t in p.trechos:
                for a in self._sem_parte.get((p.id, t.exemplo), []):
                    self.olhados[a.origem, p.id, t.parte] = a

    def por_cima(self, onde: Onde) -> list[Feita]:
        """As trocas que ainda valem no trecho, a mais nova no fim."""
        pilha: list[Feita] = []
        for f in self.feitas.get(onde, []):
            if f.acao == "desfazer":
                pilha.pop()
            else:
                pilha.append(f)
        return pilha

    def ultima_da(self, causa: Causa, onde: Onde) -> Feita | None:
        dela = [f for f in self.feitas.get(onde, []) if f.causa and f.causa in causa.ids]
        return dela[-1] if dela else None

    def linha(self, causa: Causa, onde: Onde) -> Propagacao | None:
        return next((x for i in causa.ids if (x := self.linhas.get((i, *onde)))), None)

    def olhado(self, causa: Causa, onde: Onde) -> AtualizacaoTrecho | None:
        return next((x for i in causa.ids if (x := self.olhados.get((i, *onde)))), None)

    def visto(self, causa: Causa, onde: Onde) -> bool:
        """A causa já passou por este trecho. A regra de forma volta ao trecho que outra
        correção reescreveu, salvo se o responsável a desfez ali ou respondeu à dúvida."""
        ultima = self.ultima_da(causa, onde)
        if causa.regra is not None and ultima is not None:
            return ultima.acao == "desfazer"
        return (
            ultima is not None
            or self.linha(causa, onde) is not None
            or self.olhado(causa, onde) is not None
        )

    def parte_do_reprovado(self, causa: Causa) -> int | None:
        return self._parte_de.get((causa.peticao, causa.trecho))


# ---------------------------------------------------------------------------
# A conferência do programa
# ---------------------------------------------------------------------------


class Conferente:
    """O que o programa exige de toda troca, nas três camadas."""

    def __init__(self, servicos: Servicos) -> None:
        self.servicos = servicos
        campos = base.ler_campos(servicos.arquivos)
        self._campos, self._prefixos = set(campos.campos), tuple(campos.prefixo_livre)
        self._banco = elementos.Banco(servicos.arquivos)

    @functools.cached_property
    def _normas(self) -> acervo.NormasDosLotes:
        return acervo.NormasDosLotes(self.servicos)

    def quebra(self, t: acervo.Trecho, novo: str) -> str:
        """O que nem o texto do responsável pode fazer com o arquivo; vazio se nada."""
        if not novo.strip():
            return "o trecho ficaria vazio"
        if acervo.estrutura(t.texto) != acervo.estrutura(novo):
            return "a troca mudaria as marcas ou os títulos da petição"
        return ""

    def achados(self, causa: Causa, p: acervo.Peticao, t: acervo.Trecho, novo: str) -> list[str]:
        if not novo.strip():
            return [self.quebra(t, novo)]
        fora = [quebra] if (quebra := self.quebra(t, novo)) else []
        return fora + self.do_conteudo(causa, p, t, novo)

    def do_conteudo(
        self, causa: Causa, p: acervo.Peticao, t: acervo.Trecho, novo: str
    ) -> list[str]:
        fora: list[str] = []
        normas = self._normas.novas_sem_prova(t.texto, novo)
        if normas:  # brief 056: valem também as da petição inteira, da ficha e da correção
            ja = "\n".join([p.texto, *p.normas, *causa.escritos])
            normas = self._normas.novas_sem_prova(ja, novo)
        if p.origem == acervo.BASE:  # o trecho vai ao banco, que só aceita a tabela da fábrica
            normas += [n for n in self._banco.normas.bloqueadas(novo) if n not in normas]
        fora += [f"norma sem prova: {n}" for n in normas]
        antigos = {(d.regra, d.extraido) for d in base.campos_fora(t.texto)}
        fora += [
            f"dado que parece real ({d.regra}): {d.extraido}"
            for d in base.campos_fora(novo)
            if (d.regra, d.extraido) not in antigos
        ]
        conhecidos = {
            campo
            for texto in (p.texto, causa.versao_texto, causa.regra.para if causa.regra else "")
            for campo in _COLCHETES.findall(texto)
        }
        fora += [
            f"campo fora do padrão: {campo}"
            for campo in dict.fromkeys(_COLCHETES.findall(novo))
            if campo not in self._campos | conhecidos and not campo.startswith(self._prefixos)
        ]
        return fora


# ---------------------------------------------------------------------------
# O levantamento: o que falta fazer
# ---------------------------------------------------------------------------


@dataclass
class Grupo:
    """Trechos de texto igual: a IA lê o texto uma vez."""

    chave: str
    trechos: list[Par] = field(default_factory=list)

    @property
    def contextos(self) -> list[str]:
        return sorted({p.contexto for p, _ in self.trechos})


@dataclass
class Falta:
    """O que uma causa ainda tem a fazer no banco."""

    causa: Causa
    iguais: set[str] = field(default_factory=set)  # petições
    formas: set[str] = field(default_factory=set)
    grupos: list[Grupo] = field(default_factory=list)  # a triagem ainda não leu
    respondidos: list[tuple[acervo.Peticao, acervo.Trecho, Triagem]] = field(default_factory=list)
    # Brief 055: o mesmo texto já foi reescrito, uma vez para todas; não há o que pedir.
    prontos: list[tuple[acervo.Peticao, acervo.Trecho, ReescritaUnica]] = field(
        default_factory=list
    )
    desfeitas: int = 0

    @property
    def ha(self) -> bool:
        return bool(self.iguais or self.formas or self.grupos or self.respondidos or self.prontos)


def _impressao(texto: str, tamanho: int = 12) -> str:
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()[:tamanho]


def _chave(t: acervo.Trecho) -> str:
    return _impressao(f"{t.codigo}|{t.variante}|{_igualar(t.texto)}")


def _exato(t: acervo.Trecho) -> Exato:
    return t.codigo, t.variante, t.texto


def _reescritas(arquivos: Arquivos) -> dict[tuple[str, Exato], ReescritaUnica]:
    return {
        (x.causa, (x.codigo, x.variante, x.texto_antigo)): x
        for x in arquivos.ler_linhas(REESCRITAS, ReescritaUnica)
    }


def _repetidos(pares: Iterable[Par]) -> dict[Exato, list[Par]]:
    """Os textos idênticos em duas ou mais petições de fora da base (brief 055)."""
    grupos: dict[Exato, list[Par]] = {}
    for p, t in pares:
        if p.origem != acervo.BASE:
            grupos.setdefault(_exato(t), []).append((p, t))
    return {k: g for k, g in grupos.items() if len({p.id for p, _ in g}) > 1}


def _de_uma_vez(
    respondidos: Iterable[tuple[acervo.Peticao, acervo.Trecho, Triagem]],
) -> dict[Exato, list[Par]]:
    """Dos trechos já triados, os que a IA reescreve uma vez para todas as petições."""
    return _repetidos(
        (p, t) for p, t, x in respondidos if x.resposta == "muda" and x.vale_para_todas
    )


def _triagens(arquivos: Arquivos) -> dict[tuple[str, str, str], Triagem]:
    """(causa, texto, contexto) → a resposta que vale."""
    lidas: dict[tuple[str, str, str], Triagem] = {}
    for x in arquivos.ler_linhas(TRIAGENS, Triagem):
        if x.resposta != "sem_resposta":
            lidas |= {(x.causa, x.grupo, contexto): x for contexto in x.contextos}
    return lidas


def _falta(
    causa: Causa,
    banco: acervo.Acervo,
    historico: Historico,
    triagens: Mapping[tuple[str, str, str], Triagem],
    reescritas: Mapping[tuple[str, Exato], ReescritaUnica],
    sem_norma: SemNorma,
) -> Falta:
    falta = Falta(causa)
    grupos: dict[str, Grupo] = {}
    do_reprovado = historico.parte_do_reprovado(causa)
    for p in banco.peticoes.values():
        for t in p.trechos:
            onde = (p.id, t.parte)
            if historico.visto(causa, onde):
                ultima = historico.ultima_da(causa, onde)
                falta.desfeitas += ultima is not None and ultima.acao == "desfazer"
                continue
            if p.id == causa.peticao and (t.exemplo == causa.trecho or t.parte == do_reprovado):
                continue
            novo = sem_ia(causa, p, t)
            if novo is not None:
                (falta.iguais if novo.camada == "texto_igual" else falta.formas).add(p.id)
            elif _candidato(causa, p, t, sem_norma):
                pronta = reescritas.get((causa.id, _exato(t)))
                if pronta is not None and p.origem != acervo.BASE:
                    falta.prontos.append((p, t, pronta))
                    continue
                lida = triagens.get((causa.id, _chave(t), p.contexto))
                if lida is not None:
                    falta.respondidos.append((p, t, lida))
                else:
                    grupo = grupos.setdefault(_chave(t), Grupo(_chave(t)))
                    grupo.trechos.append((p, t))
    falta.grupos = list(grupos.values())
    return falta


@dataclass(frozen=True)
class Alcance:
    """O que a página mostra de uma causa antes de aplicar."""

    causa: str
    nome: str
    iguais: int
    formas: int
    ler: int  # textos que a triagem lê
    custo_triagem: int
    reescrever: int  # trechos que a IA pode vir a reescrever
    custo_reescrita: int
    custo_por_trecho: int  # o maior
    envios: int
    desfeitas: int
    descarte: str
    prontas: int = 0  # brief 055: petições com o texto que a IA já reescreveu para todas
    provavel: int | None = None  # brief 055: o custo esperado; None se não há como saber

    @property
    def ha(self) -> bool:
        return bool(self.iguais or self.formas or self.ler or self.reescrever or self.prontas)

    def sem_a_ia(self) -> Alcance:
        """Só as trocas de graça, para o botão que não usa a IA."""
        return replace(
            self,
            ler=0,
            custo_triagem=0,
            reescrever=0,
            custo_reescrita=0,
            custo_por_trecho=0,
            envios=0,
            prontas=0,
            provavel=0,
        )


class Levantamento:
    """O banco e o que falta fazer nele, sem gravar nem pedir nada."""

    def __init__(self, servicos: Servicos) -> None:
        self.servicos = servicos
        self.banco = acervo.ler(servicos)
        self.historico = Historico(servicos.arquivos)
        self.historico.situar(self.banco.peticoes.values())
        self.triagens = _triagens(servicos.arquivos)
        self.reescritas = _reescritas(servicos.arquivos)
        self._modelos = atualizacao.Estimador(servicos)

    def falta(self, causa: Causa) -> Falta:
        return _falta(
            causa, self.banco, self.historico, self.triagens, self.reescritas, self._sem_norma
        )

    @functools.cached_property
    def normas(self) -> NormasDoPedido:
        return NormasDoPedido(self.servicos)

    @functools.cached_property
    def _secoes(self) -> dict[str, bool]:
        return {}

    def _sem_norma(self, p: acervo.Peticao, t: acervo.Trecho) -> bool:
        """Brief 056: a seção do trecho não cita norma nenhuma."""
        secao = acervo.secao(p, t)
        if secao not in self._secoes:
            self._secoes[secao] = not self.normas.tabela.cita(secao)
        return self._secoes[secao]

    def alcance(self, causa: Causa) -> Alcance:
        falta = self.falta(causa)
        custo_triagem = envios = 0
        for lote in _lotes(falta.grupos, self.servicos):
            partes = _partes_da_triagem(causa, lote, self.servicos)
            custo_triagem += atualizacao.TENTATIVAS * atualizacao.custo_previsto(
                self.servicos, TRIAGEM, partes, RespostaTriagem
            )
            envios += atualizacao.TENTATIVAS
        a_reescrever = [(p, t) for g in falta.grupos for p, t in g.trechos]
        a_reescrever += [(p, t) for p, t, x in falta.respondidos if x.resposta != "mantem"]
        custos = [self._custo_de_reescrever(causa, p, t) for p, t in a_reescrever]
        return Alcance(
            causa=causa.id,
            nome=causa.nome,
            iguais=len(falta.iguais),
            formas=len(falta.formas),
            ler=len(falta.grupos),
            custo_triagem=custo_triagem,
            reescrever=len(a_reescrever),
            custo_reescrita=sum(custos),
            custo_por_trecho=max(custos, default=0),
            envios=envios + atualizacao.ENVIOS_POR_TRECHO * len(a_reescrever),
            desfeitas=falta.desfeitas,
            descarte=causa.descarte,
            prontas=len({p.id for p, _, _ in falta.prontos}),
            provavel=self._provavel(falta, custo_triagem + sum(custos)),
        )

    @functools.cached_property
    def _medias(self) -> dict[str, float]:
        """O custo médio real de uma chamada de cada tarefa, em `saida/registro/`."""
        custos: dict[str, list[int]] = {}
        for c in self.servicos.registro.chamadas():
            custos.setdefault(c.tarefa, []).append(c.custo_milionesimos)
        return {tarefa: sum(lista) / len(lista) for tarefa, lista in custos.items()}

    def _provavel(self, falta: Falta, maximo: int) -> int | None:
        """Brief 055: os pedidos esperados vezes o custo médio de cada tarefa, sem passar do
        máximo. Do texto ainda não triado, conta que muda e serve a todas as petições."""
        por_ler = [par for g in falta.grupos for par in g.trechos]
        triados = [x for x in falta.respondidos if x[2].resposta != "mantem"]
        da_base = sum(p.origem == acervo.BASE for p, _ in por_ler)
        da_base += sum(p.origem == acervo.BASE for p, _, _ in triados)
        unicos = len({_exato(t) for p, t in por_ler if p.origem != acervo.BASE})
        juntos = _de_uma_vez(triados)
        sozinhos = sum(
            p.origem != acervo.BASE
            and not (x.resposta == "muda" and x.vale_para_todas and _exato(t) in juntos)
            for p, t, x in triados
        )
        de_fora = unicos + len(juntos) + sozinhos
        pedidos = {
            TRIAGEM: sum(1 for _ in _lotes(falta.grupos, self.servicos)),
            atualizacao.TAREFA: da_base + de_fora,
            base.TAREFA_CONFERENCIA: da_base,
            CONFIRMACAO: de_fora,
        }
        total = 0.0
        for tarefa, quantos in pedidos.items():
            media = self._medias.get(tarefa, self._medias.get(atualizacao.TAREFA))
            if quantos and media is None:
                return None
            total += quantos * (media or 0)
        return min(math.ceil(total), maximo)

    def _custo_de_reescrever(self, causa: Causa, p: acervo.Peticao, t: acervo.Trecho) -> int:
        """O pior caso: dois pedidos, cada um repetido, e a confirmação, repetida."""
        normas = self.normas.em_markdown(causa, [p])
        if p.origem == acervo.BASE:
            origem, alvo = _origem(causa, t), _alvo(p, t, self.servicos)
            return self._modelos.custo(origem, [alvo], normas) if alvo is not None else 0
        cabeca = self._cabeca(causa, t.codigo)
        caracteres = cabeca + len(p.ficha) + len(p.texto) + len(t.texto)
        olhar = atualizacao._custo_de(
            self.servicos,
            atualizacao.TAREFA,
            caracteres + len("\n".join(normas)),
            RespostaAtualizacao,
        )
        conferir = atualizacao._custo_de(
            self.servicos, CONFIRMACAO, caracteres + len(t.texto), RespostaConfirmacao
        )
        pedidos = atualizacao.PEDIDOS_AO_AGENTE * atualizacao.TENTATIVAS
        return pedidos * olhar + atualizacao.TENTATIVAS * conferir

    def _cabeca(self, causa: Causa, codigo: str) -> int:
        """O tamanho do que é igual em todos os pedidos da causa para o elemento."""
        guardados: dict[tuple[str, str], int] = self.__dict__.setdefault("_cabecas", {})
        if (causa.id, codigo) not in guardados:
            arquivos = self.servicos.arquivos
            guardados[causa.id, codigo] = (
                max(
                    len(arquivos.ler_texto(atualizacao.INSTRUCAO)),
                    len(arquivos.ler_texto(INSTRUCAO_CONFIRMACAO)),
                )
                + len(_cartao(codigo, arquivos))
                + len("\n".join(_cabeca_do_pedido(causa, codigo, self.servicos)))
            )
        return guardados[causa.id, codigo]


def _origem(causa: Causa, t: acervo.Trecho) -> atualizacao.Origem:
    return atualizacao.Origem(
        causa.id, causa.rodada, causa.caso, t.codigo, causa.tipo, causa.correcao, causa.versao
    )


def _alvo(p: acervo.Peticao, t: acervo.Trecho, servicos: Servicos) -> atualizacao.Alvo | None:
    rodada, caso = acervo.da_base(p.id)
    arquivos = servicos.arquivos
    _, lista = atualizacao.blocos_atuais(arquivos, rodada, caso, elementos.Banco(arquivos))
    bloco = next((b for b in lista if b.trecho == t.exemplo and b.parte == t.parte), None)
    if bloco is None:
        return None
    return atualizacao.Alvo(rodada, atualizacao._ficha(arquivos, rodada, caso), bloco)


# ---------------------------------------------------------------------------
# Os pedidos à IA
# ---------------------------------------------------------------------------


def _cartao(codigo: str, arquivos: Arquivos) -> str:
    catalogo = elementos.ler_catalogo_gravado(arquivos)
    return elementos.ficha_do_elemento(codigo, catalogo, citacoes.normas(arquivos))


class NormasDoPedido:
    """Brief 056, seção 4: as normas que a IA pode citar no trecho novo, além das listas que
    já podia usar: as da correção do responsável e as que já estão na petição."""

    def __init__(self, servicos: Servicos) -> None:
        self.tabela = citacoes.normas(servicos.arquivos)
        self._lotes = acervo.NormasDosLotes(servicos)
        self._dos_textos: dict[str, list[str]] = {}

    def _do_texto(self, texto: str) -> list[str]:
        if texto not in self._dos_textos:
            self._dos_textos[texto] = [self._lotes.em_linha(n) for n in self._lotes.lidas(texto)]
        return self._dos_textos[texto]

    def _da_peticao(self, p: acervo.Peticao) -> list[str]:
        """Nos lotes, a lista da ficha; sem ela, o que o texto cita."""
        if p.normas:
            return [self._lotes.da_ficha(n) for n in p.normas]
        return self._do_texto(p.texto)

    def em_markdown(self, causa: Causa, peticoes: Sequence[acervo.Peticao]) -> list[str]:
        """A seção do pedido. Com várias petições, só as normas que todas elas têm."""
        da_correcao = [n for escrito in causa.escritos for n in self._do_texto(escrito)]
        listas = [self._da_peticao(p) for p in peticoes]
        de_todas = [n for n in listas[0] if all(n in outra for outra in listas[1:])]
        linhas = ["## Lista de normas que o trecho novo pode citar", ""]
        for titulo, normas in (
            ("Da correção do revisor:", da_correcao),
            ("Da própria petição:", de_todas),
        ):
            linhas += [titulo, *(f"- {n}" for n in dict.fromkeys(normas)), ""]
            if not normas:
                linhas[-1:] = ["- (nenhuma)", ""]
        return linhas


def _cabeca_do_pedido(causa: Causa, codigo: str, servicos: Servicos) -> list[str]:
    """A correção como vai à reescrita, com a petição de onde a versão correta veio. A da
    causa ainda não aplicada, na estimativa, é a mesma sem essa petição."""
    if causa.versao is None and causa.versao_texto:
        return _correcao_em_resumo(causa)
    origem = atualizacao.Origem(
        causa.id, causa.rodada, causa.caso, codigo, causa.tipo, causa.correcao, causa.versao
    )
    return atualizacao._cabeca(origem, servicos.arquivos)


def _correcao_em_resumo(causa: Causa) -> list[str]:
    linhas = ["## Correção do revisor", ""]
    if causa.correcao is not None:
        linhas += ["### Motivo", "", causa.correcao.motivo, ""]
    if causa.classificada is not None:
        linhas += ["### Regra", "", causa.classificada.texto, ""]
    linhas += ["### Trecho reprovado", "", causa.reprovado, ""]
    if causa.versao_texto:
        linhas += ["### Versão correta", "", causa.versao_texto, ""]
    return linhas


def _lotes(grupos: Sequence[Grupo], servicos: Servicos) -> Iterator[Sequence[Grupo]]:
    tamanho = servicos.config.geral.acervo.trechos_por_triagem
    for i in range(0, len(grupos), tamanho):
        yield grupos[i : i + tamanho]


def _partes_da_triagem(causa: Causa, lote: Sequence[Grupo], servicos: Servicos) -> dict[str, str]:
    arquivos = servicos.arquivos
    linhas = [*_correcao_em_resumo(causa), "## Trechos", ""]
    for n, grupo in enumerate(lote, start=1):
        trecho = grupo.trechos[0][1]
        linhas += [f"### Trecho {n}", "", f"Elemento: {trecho.codigo}", "Aparece em:"]
        linhas += [f"- {contexto}" for contexto in grupo.contextos]
        linhas += ["", trecho.texto, ""]
    return {
        "instrucoes": arquivos.ler_texto(INSTRUCAO_TRIAGEM),
        "estrutura": _cartao(causa.codigo, arquivos),
        "conteudo": "\n".join(linhas),
    }


def _contextos(pares: Iterable[Par]) -> list[str]:
    return sorted({p.contexto for p, _ in pares})


def _amostra(pares: Iterable[Par], quantas: int) -> list[acervo.Peticao]:
    """As petições que a confirmação do grupo lê: primeiro uma de cada tipo, depois uma de
    cada área e rito que faltar e, por fim, as outras."""
    todas = list({p.id: p for p, _ in pares}.values())
    por_tipo = {p.tipo: p for p in reversed(todas)}
    por_contexto = {p.contexto: p for p in reversed(todas)}
    ordem = [
        *(p for p in todas if por_tipo[p.tipo] is p),
        *(p for p in todas if por_contexto[p.contexto] is p),
        *todas,
    ]
    return list({p.id: p for p in ordem}.values())[:quantas]


def _pedir[R: BaseModel](
    api: ApiClaude, arquivos: Arquivos, caminho: str, modelo: type[R], serve: Callable[[R], bool]
) -> tuple[R | None, str]:
    """t1 e, fora do formato, um t2 igual. Com o t2 também fora, devolve a última resposta
    que pôde ser lida, mesmo que `serve` a recuse: quem chama decide o que aproveitar."""
    lida: R | None = None
    for tentativa in range(1, atualizacao.TENTATIVAS + 1):
        situacao = api.coletar(caminho)
        if situacao in ("pausa", "corte"):
            raise revisao.Parada(situacao)
        if situacao == "recusa":
            return None, "a IA recusou o pedido"
        if situacao == "ok":
            nome = PurePosixPath(caminho).stem
            conteudo = arquivos.ler_json(f"{RESPOSTAS}/{nome}.json", Resposta).conteudo
            with contextlib.suppress(ValidationError):
                lida = modelo.model_validate_json(conteudo)
                if serve(lida):
                    return lida, ""
        if tentativa < atualizacao.TENTATIVAS:
            caminho = api.gravar_pedido_igual(caminho)
    return lida, "a resposta da IA veio fora do formato duas vezes"


# ---------------------------------------------------------------------------
# A propagação
# ---------------------------------------------------------------------------


@contextlib.contextmanager
def com_limite(servicos: Servicos) -> Iterator[None]:
    """Seção 4: um "Aplicar revisão" gasta até o limite do `config.toml` e para."""
    limite = servicos.config.geral.acervo.limite_por_aplicacao_centavos
    try:
        with servicos.gasto.limitar(limite):
            yield
    except LimiteDaAplicacao:
        raise revisao.Parada("limite") from None


class _Aplicacao:
    def __init__(self, servicos: Servicos, avisar: Callable[[str], None]) -> None:
        self.servicos = servicos
        self.arquivos = servicos.arquivos
        self.avisar = avisar
        self.andamento = atualizacao.Andamento()
        self.conferente = Conferente(servicos)
        self._contextos: dict[str, object] = {}
        self._ditos: set[str] = set()
        self._ler()

    def _ler(self) -> None:
        self.levantamento = Levantamento(self.servicos)
        self.banco = self.levantamento.banco
        self.historico = self.levantamento.historico

    def _linha(
        self,
        causa: Causa,
        p: acervo.Peticao,
        t: acervo.Trecho,
        situacao: str,
        camada: CamadaDaTroca,
        motivo: str,
        proposta: str = "",
    ) -> None:
        linha = Propagacao.model_validate(
            {
                "causa": causa.id,
                "peticao": p.id,
                "parte": t.parte,
                "situacao": situacao,
                "camada": camada,
                "motivo": motivo,
                "texto": t.texto,
                "proposta": proposta,
                "quando": self.servicos.relogio(),
            }
        )
        self.arquivos.acrescentar_linha(PROPAGACAO, linha)
        self.historico.linhas[causa.id, p.id, t.parte] = linha

    # --- camadas 1 e 2 --------------------------------------------------------

    def sem_ia(self, causa: Causa) -> int:
        """As trocas de graça da causa; devolve em quantas petições."""
        mudadas: set[str] = set()
        do_reprovado = self.historico.parte_do_reprovado(causa)
        for id_ in list(self.banco.peticoes):
            for parte in [t.parte for t in self.banco.peticoes[id_].trechos]:
                p = self.banco.peticoes[id_]
                t = p.trecho(parte)
                if t is None or self.historico.visto(causa, (id_, parte)):
                    continue
                if id_ == causa.peticao and (t.exemplo == causa.trecho or parte == do_reprovado):
                    continue
                novo = sem_ia(causa, p, t)
                if novo is None:
                    continue
                achados = self.conferente.achados(causa, p, t, novo.texto)
                if novo.camada == "texto_igual":  # brief 056: o texto é do responsável
                    achados = self._so_o_que_quebra(causa, t, novo.texto, achados)
                if achados:
                    self._linha(causa, p, t, "duvida", novo.camada, "; ".join(achados))
                    continue
                self.trocar(causa, p, t, novo.texto, novo.camada, novo.ocorrencias, causa.nome)
                mudadas.add(id_)
        return len(mudadas)

    def _so_o_que_quebra(
        self, causa: Causa, t: acervo.Trecho, novo: str, achados: Sequence[str]
    ) -> list[str]:
        """O que sobra contra o texto do responsável; o resto vira aviso, dito uma vez."""
        quebra = self.conferente.quebra(t, novo)
        for achado in achados:
            aviso = f"{causa.id}, aviso sobre o texto que o senhor escreveu: {achado}"
            if achado != quebra and aviso not in self._ditos:
                self._ditos.add(aviso)
                self.avisar(aviso)
        return [quebra] if quebra else []

    def trocar(
        self,
        causa: Causa,
        p: acervo.Peticao,
        t: acervo.Trecho,
        novo: str,
        camada: CamadaDaTroca,
        ocorrencias: int,
        justificativa: str,
    ) -> None:
        """O exemplo da versão correta é usado de novo quando o texto é o mesmo."""
        existente = None
        if p.origem == acervo.BASE and causa.versao is not None and camada == "texto_igual":
            gravado = elementos.Banco(self.arquivos).exemplo(causa.versao.trecho_novo)
            if gravado is not None and gravado.texto == novo:
                existente = gravado.id
        self.banco.trocar(
            p,
            t,
            novo,
            causa.id,
            camada,
            ocorrencias=ocorrencias,
            justificativa=justificativa,
            exemplo=existente,
        )

    # --- camada 3 -------------------------------------------------------------

    def _api(self) -> ApiClaude:
        api = self.servicos.api_claude
        if api is None:
            raise revisao.ErroRevisao(
                "há trechos para a IA ler e falta a chave da API (variável ANTHROPIC_API_KEY)"
            )
        return api

    def _rodada(self, causa: Causa) -> str:
        return revisao_fabrica.rodada_do_pedido(causa.rodada)

    def triar(self, causa: Causa, lote: Sequence[Grupo]) -> list[Triagem]:
        partes = _partes_da_triagem(causa, lote, self.servicos)
        peca = f"acervo_{causa.id}_tri_{_impressao(partes['conteudo'])}"
        api = self._api()
        caminho = api.gravar_pedido(
            self._rodada(causa), peca, None, TRIAGEM, partes, RespostaTriagem
        )
        numeros = list(range(1, len(lote) + 1))
        resposta, porque = _pedir(
            api,
            self.arquivos,
            caminho,
            RespostaTriagem,
            lambda r: sorted(i.numero for i in r.triagem) == numeros,
        )
        itens = resposta.triagem if resposta is not None else []
        feitas = []
        for n, grupo in enumerate(lote, start=1):
            dele = [i for i in itens if i.numero == n]
            unico = dele[0] if len(dele) == 1 else None
            linha = Triagem(
                causa=causa.id,
                grupo=grupo.chave,
                contextos=grupo.contextos,
                resposta=unico.resposta if unico is not None else "sem_resposta",
                porque=unico.porque if unico is not None else (porque or SEM_RESPOSTA),
                quando=self.servicos.relogio(),
                vale_para_todas=unico is not None and unico.vale_para_todas,
            )
            self.arquivos.acrescentar_linha(TRIAGENS, linha)
            feitas.append(linha)
        return feitas

    def com_ia(self, causa: Causa) -> None:
        falta = self.levantamento.falta(causa)
        for p, t, pronta in falta.prontos:
            self._levar(causa, p.id, t, pronta)
        respondidos = list(falta.respondidos)
        for lote in _lotes(falta.grupos, self.servicos):
            for grupo, lida in zip(lote, self.triar(causa, lote), strict=True):
                respondidos += [(p, t, lida) for p, t in grupo.trechos]
        juntos, feitos = _de_uma_vez(respondidos), set()
        for p, t, lida in respondidos:
            chave = _exato(t)
            if not (lida.resposta == "muda" and lida.vale_para_todas and chave in juntos):
                self._um(causa, p.id, t, lida)
            elif p.origem == acervo.BASE:
                self._um(causa, p.id, t, lida)
            elif chave not in feitos:
                feitos.add(chave)
                self._reescrever_uma_vez(causa, juntos[chave])

    def _um(self, causa: Causa, id_: str, lido: acervo.Trecho, triagem: Triagem) -> None:
        p = self.banco.peticoes[id_]
        t = p.trecho(lido.parte)
        if t is None or t.texto != lido.texto:  # mudou por outro trecho: a próxima vez olha
            return
        if p.origem == acervo.BASE:
            self._um_modelo(causa, p, t, triagem)
            return
        if triagem.resposta == "mantem":
            self._linha(causa, p, t, "mantido", "conteudo", triagem.porque)
        elif triagem.resposta == "sem_resposta":
            self._linha(causa, p, t, "duvida", "conteudo", f"{SEM_RESPOSTA}: {triagem.porque}")
        else:
            self._reescrever(causa, p, t)

    def _um_modelo(
        self, causa: Causa, p: acervo.Peticao, t: acervo.Trecho, triagem: Triagem
    ) -> None:
        """Petição-modelo: a reescrita e a conferência completa do brief 036."""
        alvo = _alvo(p, t, self.servicos)
        if alvo is None:
            return
        ditos = len(self.andamento.avisos)
        if triagem.resposta in ("mantem", "sem_resposta"):
            mantem = triagem.resposta == "mantem"
            feita = atualizacao.registrar_olhado(
                causa.id,
                alvo,
                "mantido" if mantem else "a_revisar",
                triagem.porque if mantem else "",
                "" if mantem else f"{SEM_RESPOSTA}: {triagem.porque}",
                None,
                self.servicos,
                self.andamento,
            )
        else:
            feita = atualizacao._um_trecho(
                _origem(causa, t),
                alvo,
                self.servicos,
                self._contextos,
                self.andamento,
                self.levantamento.normas.em_markdown(causa, [p]),
            )
            self.banco.reler_da_base(p.id)
        self.historico.olhados[causa.id, p.id, t.parte] = feita
        self.avisar(
            f"{feita.rodada} {feita.caso}, trecho {t.codigo}: {feita.situacao} ({causa.id})"
        )
        for aviso in self.andamento.avisos[ditos:]:
            self.avisar(aviso)

    def _achados(self, causa: Causa, p: acervo.Peticao, t: acervo.Trecho, novo: str) -> list[str]:
        """O que o programa acha no trecho que a IA escreveu."""
        achados = self.conferente.achados(causa, p, t, novo)
        classificada = causa.classificada
        if (
            classificada is not None
            and classificada.tipo == "regra_do_programa"
            and _violado(causa, acervo.Trecho(t.parte, t.codigo, t.variante, novo))
        ):
            achados.append(f"o trecho continua contra a regra: {classificada.texto}")
        return achados

    def _reescrever_uma_vez(self, causa: Causa, pares: Sequence[Par]) -> None:
        """Brief 055: um pedido de reescrita e um de confirmação para o texto idêntico em
        várias petições. A decisão é gravada antes da primeira troca: depois de uma queda,
        e para a petição que entrar no banco mais tarde, nada é pedido de novo."""
        _, t = pares[0]
        situacao, novo, motivo = self._decidir_uma_vez(causa, pares)
        decidida = ReescritaUnica.model_validate(
            {
                "causa": causa.id,
                "codigo": t.codigo,
                "variante": t.variante,
                "contextos": _contextos(pares),
                "situacao": situacao,
                "texto_antigo": t.texto,
                "texto_novo": novo,
                "motivo": motivo,
                "quando": self.servicos.relogio(),
            }
        )
        self.arquivos.acrescentar_linha(REESCRITAS, decidida)
        for p, t in pares:
            self._levar(causa, p.id, t, decidida)

    def _decidir_uma_vez(self, causa: Causa, pares: Sequence[Par]) -> tuple[str, str, str]:
        """A situação do grupo, o texto novo e o porquê; não grava nada além dos pedidos."""
        api, arquivos, rodada = self._api(), self.arquivos, self._rodada(causa)
        p, t = pares[0]
        cabeca = _cabeca_do_pedido(causa, t.codigo, self.servicos)

        def pedido(instrucao: str, ficha: str, corpo: Sequence[str]) -> tuple[str, dict[str, str]]:
            partes = {
                "instrucoes": arquivos.ler_texto(instrucao),
                "estrutura": _cartao(t.codigo, arquivos),
                "ficha": ficha,
                "conteudo": "\n".join([*cabeca, *corpo, ""]),
            }
            # Com outras petições no grupo, o pedido é outro, e o nome também.
            impressao = _impressao(partes["ficha"] + partes["conteudo"])
            return f"acervo_{causa.id}_grupo_{impressao}", partes

        aparece = [f"- {contexto}" for contexto in _contextos(pares)]
        normas = self.levantamento.normas.em_markdown(causa, [q for q, _ in pares])
        inteira = elementos.sem_marcadores(p.texto).strip()
        peca, partes = pedido(
            atualizacao.INSTRUCAO,
            p.ficha,
            [
                *normas,
                *("## Trecho atual", "", t.texto, ""),
                *("## Petições em que este mesmo trecho aparece", "", *aparece, ""),
                *("## Petição inteira (uma delas)", "", inteira),
            ],
        )
        caminho = api.gravar_pedido(
            rodada, peca, 1, atualizacao.TAREFA, partes, RespostaAtualizacao
        )
        resposta, porque = atualizacao._pedir(api, arquivos, caminho)
        if resposta is None:
            return "duvida", "", porque
        novo = resposta.trecho_novo.strip("\n")
        if resposta.decisao == "mantem" or novo == t.texto:
            return "mantida", "", resposta.justificativa
        achados = [self._achados(causa, *par, novo) for par in pares]
        passaram = [par for par, dela in zip(pares, achados, strict=True) if not dela]
        if not passaram:
            return "duvida", "", "; ".join(achados[0])
        fichas, corpo = [], ["## Trecho antigo", "", t.texto, "", "## Trecho novo", "", novo, ""]
        amostra = _amostra(passaram, self.servicos.config.geral.acervo.peticoes_por_confirmacao)
        for n, dela in enumerate(amostra, start=1):
            titulo = f"Petição inteira {n} de {len(amostra)}"
            fichas += [f"### {titulo}", "", dela.ficha, ""]
            inteira = elementos.sem_marcadores(self._com_o_novo(dela, passaram, novo)).strip()
            corpo += [f"## {titulo}", "", inteira, ""]
        peca, partes = pedido(INSTRUCAO_CONFIRMACAO, "\n".join(fichas), corpo)
        caminho = api.gravar_pedido(rodada, peca, 1, CONFIRMACAO, partes, RespostaConfirmacao)
        lida, porque = _pedir(api, arquivos, caminho, RespostaConfirmacao, lambda r: True)
        if lida is None or lida.confirmacao == "nao_serve":
            return "duvida", novo, f"não confirmada: {lida.porque if lida is not None else porque}"
        return "confirmada", novo, resposta.justificativa

    def _com_o_novo(self, p: acervo.Peticao, pares: Iterable[Par], novo: str) -> str:
        """A petição com o texto novo em todos os trechos dela que estão no grupo. De trás
        para a frente: trocar um trecho não muda as linhas dos que vêm antes."""
        dela = [t for q, t in pares if q.id == p.id]
        for t in sorted(dela, key=lambda t: t.parte, reverse=True):
            p = replace(p, texto=self.banco.previa(p, t, novo))
        return p.texto

    def _levar(self, causa: Causa, id_: str, lido: acervo.Trecho, decidida: ReescritaUnica) -> None:
        """A decisão do grupo numa das petições, depois da conferência do programa nela."""
        p = self.banco.peticoes[id_]
        t = p.trecho(lido.parte)
        if t is None or t.texto != lido.texto:  # mudou por outro trecho: a próxima vez olha
            return
        novo, motivo = decidida.texto_novo, decidida.motivo
        if decidida.situacao == "mantida":
            self._linha(causa, p, t, "mantido", "conteudo", motivo)
            return
        achados = self._achados(causa, p, t, novo) if novo else []
        if achados:
            self._linha(causa, p, t, "duvida", "conteudo", "; ".join(achados))
        elif decidida.situacao == "duvida":
            self._linha(causa, p, t, "duvida", "conteudo", motivo, novo)
        else:
            self.trocar(causa, p, t, novo, "conteudo", 1, motivo)

    def _reescrever(self, causa: Causa, p: acervo.Peticao, t: acervo.Trecho) -> None:
        """Lotes e rodadas aprovadas: a reescrita com a petição inteira e a confirmação."""
        api, arquivos = self._api(), self.arquivos
        peca = f"acervo_{p.id}_{causa.id}_p{t.parte}_{_impressao(t.texto, 8)}"
        cabeca = _cabeca_do_pedido(causa, t.codigo, self.servicos)

        def conteudo(
            titulo: str, trecho: Sequence[str], peticao: str, normas: Sequence[str] = ()
        ) -> str:
            corpo = [f"## {titulo}", "", *trecho, "", "## Petição inteira", ""]
            inteira = elementos.sem_marcadores(peticao).strip()
            return "\n".join([*cabeca, *normas, *corpo, inteira, ""])

        partes = {
            "instrucoes": arquivos.ler_texto(atualizacao.INSTRUCAO),
            "estrutura": _cartao(t.codigo, arquivos),
            "ficha": p.ficha,
            "conteudo": conteudo(
                "Trecho atual",
                [t.texto],
                p.texto,
                self.levantamento.normas.em_markdown(causa, [p]),
            ),
        }
        rodada = self._rodada(causa)
        for vez in range(1, atualizacao.PEDIDOS_AO_AGENTE + 1):
            caminho = api.gravar_pedido(
                rodada, peca, vez, atualizacao.TAREFA, partes, RespostaAtualizacao
            )
            resposta, porque = atualizacao._pedir(api, arquivos, caminho)
            if resposta is None:
                self._linha(causa, p, t, "duvida", "conteudo", porque)
                return
            novo = resposta.trecho_novo.strip("\n")
            if resposta.decisao == "mantem" or novo == t.texto:
                self._linha(causa, p, t, "mantido", "conteudo", resposta.justificativa)
                return
            achados = self._achados(causa, p, t, novo)
            if not achados:
                break
            partes["motivo"] = "O programa achou no trecho novo:\n" + "\n".join(
                f"- {a}" for a in achados
            )
        else:
            self._linha(causa, p, t, "duvida", "conteudo", "; ".join(achados))
            return
        partes = {
            "instrucoes": arquivos.ler_texto(INSTRUCAO_CONFIRMACAO),
            "estrutura": partes["estrutura"],
            "ficha": p.ficha,
            "conteudo": conteudo(
                "Trecho antigo",
                [t.texto, "", "## Trecho novo", "", novo],
                self.banco.previa(p, t, novo),
            ),
        }
        caminho = api.gravar_pedido(rodada, peca, vez, CONFIRMACAO, partes, RespostaConfirmacao)
        lida, porque = _pedir(api, arquivos, caminho, RespostaConfirmacao, lambda r: True)
        if lida is None or lida.confirmacao == "nao_serve":
            motivo = f"não confirmada: {lida.porque if lida is not None else porque}"
            self._linha(causa, p, t, "duvida", "conteudo", motivo, novo)
            return
        self.trocar(causa, p, t, novo, "conteudo", 1, resposta.justificativa)

    # --- tudo -----------------------------------------------------------------

    def tudo(self, so_de_graca: bool) -> None:
        lista = causas(self.servicos)
        for causa in lista:
            quantas = self.sem_ia(causa)
            if quantas:
                self.avisar(f"{causa.id}: {quantas} petição(ões) mudada(s) sem IA")
        if so_de_graca:
            return
        self._ler()  # o que as trocas de graça gravaram
        for causa in lista:
            self.com_ia(causa)


def propagar(
    servicos: Servicos,
    avisar: Callable[[str], None] = lambda linha: None,
    so_de_graca: bool = False,
) -> atualizacao.Andamento:
    """Leva ao banco inteiro o que falta de cada causa. `so_de_graca`: só as camadas 1 e 2,
    sem API (o botão "Levar ao banco o que já foi decidido")."""
    acertar_normas(servicos, avisar)  # brief 056: antes de conferir qualquer troca
    aplicacao = _Aplicacao(servicos, avisar)
    banco = aplicacao.banco
    aplicacao.andamento.fora += [*banco.avisos, *(f"{i}: {m}" for i, m in banco.fora)]
    for motivo in aplicacao.andamento.fora:
        avisar(motivo)
    aplicacao.tudo(so_de_graca)
    return aplicacao.andamento


# ---------------------------------------------------------------------------
# As normas do responsável (brief 056)
# ---------------------------------------------------------------------------


def _escritos_do_responsavel(servicos: Servicos) -> list[tuple[str, str]]:
    """(correção, texto) de tudo o que ele escreveu e continua valendo: o motivo e a versão
    correta das reprovações não desfeitas nem trocadas, e as respostas às dúvidas. Aprovar o
    que a IA escreveu, inclusive a proposta de uma dúvida, não conta."""
    arquivos = servicos.arquivos
    banco = elementos.Banco(arquivos)
    ultimas = banco.ultimas_decisoes()
    versoes = {
        (o.trecho_antigo, o.rodada, o.caso): o
        for o in atualizacao.todas_as_origens(arquivos)
        if o.origem == "versao_correta"
    }
    lista: list[tuple[str, str]] = []
    for onde, e in ultimas.items():
        # Com versão, o evento é o da petição inteira; os da fábrica vêm a seguir.
        if e.evento != "reprovado_pelo_responsavel" or e.versao is not None:
            continue
        if revisao_fabrica.da_fabrica(e.rodada):
            continue
        v = versoes.get(onde)
        if v is not None:
            depois = ultimas.get((v.trecho_novo, *onde[1:]))
            if depois is None or depois.evento != "aprovado_pelo_responsavel":
                continue  # a versão correta foi desfeita ou trocada por outra
            lista.append((e.item or v.causa, v.texto_novo))
        lista.append((e.item or e.exemplo, e.motivo))
    for trecho, e in revisao_fabrica._ultimas(arquivos).items():
        do_bloco = revisao_fabrica.especie_do_trecho(trecho) == "bloco"
        if e.evento != "reprovado_pelo_responsavel" or not do_bloco:
            continue
        modelo = banco.exemplo(e.novo_exemplo) if e.novo_exemplo else None
        textos = [e.motivo, modelo.texto if modelo is not None else ""]
        lista += [(e.item or e.novo_exemplo or trecho, x) for x in textos]
    linhas = {(x.causa, x.peticao, x.parte): x for x in arquivos.ler_linhas(PROPAGACAO, Propagacao)}
    respostas = [x for x in linhas.values() if (x.situacao, x.motivo) == ("respondida", "texto")]
    if respostas:
        feitas = Historico(arquivos).feitas
        for x in respostas:
            delas = [f for f in feitas.get((x.peticao, x.parte), []) if f.causa == x.causa]
            if not delas or delas[-1].acao != "desfazer":
                lista.append((x.causa, x.proposta))
    return [(id_, texto) for id_, texto in lista if texto.strip()]


def acertar_normas(servicos: Servicos, avisar: Callable[[str], None] = lambda linha: None) -> None:
    """Põe `normas_do_responsavel.jsonl` de acordo com o que ele escreveu e ainda vale: uma
    linha para cada norma que entra e para cada uma que sai. O link é achado aqui; sem ele, a
    norma entra do mesmo modo. Repetir não grava nada."""
    arquivos = servicos.arquivos
    tabela = citacoes.normas(arquivos).tabela
    lotes = acervo.NormasDosLotes(servicos)
    usadas: dict[tuple[str, citacoes.Chave], citacoes.NormaLida] = {}
    for id_, texto in _escritos_do_responsavel(servicos):
        for n in lotes.lidas(texto):
            if citacoes.na_tabela(n, tabela) is None:
                usadas.setdefault((id_, citacoes.chave_da_norma(n)), n)
    gravadas = {
        (n.correcao, citacoes.chave_da_norma(n)): n
        for n in arquivos.ler_linhas(citacoes.DO_RESPONSAVEL, NormaDoResponsavel)
    }
    antes = {onde for onde, n in gravadas.items() if n.situacao == "entrou"}
    for onde, n in usadas.items():
        if onde in antes:
            continue
        fonte, diz = lotes.prova(n)
        nova = NormaDoResponsavel(
            situacao="entrou",
            trecho=n.trecho,
            diploma=n.diploma,
            artigo=n.artigo,
            paragrafo=n.paragrafo,
            inciso=n.inciso,
            alinea=n.alinea,
            origem="responsavel",
            correcao=onde[0],
            fonte=fonte,
            o_que_diz=diz,
            data=servicos.relogio(),
        )
        arquivos.acrescentar_linha(citacoes.DO_RESPONSAVEL, nova)
        avisar(f"norma nova na fábrica: {_com_a_fonte(nova, tabela)}")
    for onde in gravadas:
        if onde in antes and onde not in usadas:
            velha = gravadas[onde].model_copy(
                update={"situacao": "saiu", "data": servicos.relogio()}
            )
            arquivos.acrescentar_linha(citacoes.DO_RESPONSAVEL, velha)


def _com_a_fonte(n: NormaDoResponsavel, tabela: TabelaNormas) -> str:
    return f"{citacoes.rotulo(n, tabela)}: {n.fonte or 'sem link'}"


def normas_novas(texto: str, servicos: Servicos) -> list[str]:
    """As que o texto do responsável acrescenta à fábrica, para a frase da página."""
    normas = citacoes.normas(servicos.arquivos)
    if not normas.bloqueadas(texto):
        return []
    ja = {citacoes.chave_da_norma(n) for n in normas.do_responsavel}
    return [
        citacoes.rotulo(n, normas.tabela)
        for n in acervo.NormasDosLotes(servicos).lidas(texto)
        if citacoes.na_tabela(n, normas.tabela) is None and citacoes.chave_da_norma(n) not in ja
    ]


def normas_desde(quando: datetime.datetime, arquivos: Arquivos) -> list[str]:
    """As que entraram e as que saíram, para o relatório da aplicação."""
    tabela = citacoes.normas(arquivos).tabela
    linhas = arquivos.ler_linhas(citacoes.DO_RESPONSAVEL, NormaDoResponsavel)
    valem = {citacoes.chave_da_norma(n) for n in citacoes.que_valem(linhas)}
    ditas = [
        f"{_com_a_fonte(n, tabela)} (correção {n.correcao})"
        if n.situacao == "entrou"
        else f"{citacoes.rotulo(n, tabela)}: saiu, porque nenhuma correção a usa mais"
        for n in linhas
        if n.data >= quando and (n.situacao == "entrou") == (citacoes.chave_da_norma(n) in valem)
    ]
    return list(dict.fromkeys(ditas))


# ---------------------------------------------------------------------------
# Desfazer e refazer
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Volta:
    """O resultado do desfazer ou do refazer."""

    mudadas: list[str]
    nao_mudadas: list[tuple[str, str]]  # petição e motivo
    avisos: list[str] = field(default_factory=list)  # brief 056: sobre o texto do responsável


def _causa(id_: str, servicos: Servicos) -> Causa:
    """A causa pelo id; a que já não vale como modelo ainda pode ser desfeita."""
    achada = next((c for c in causas(servicos) if id_ in c.ids), None)
    return achada if achada is not None else Causa(id=id_, nome=id_)


def desfazer(
    id_: str, servicos: Servicos, peticao: str | None = None, parte: int | None = None
) -> Volta:
    """O texto anterior numa versão nova, em todas as petições que a causa mudou ou só
    numa. Se outra correção mexeu depois no mesmo trecho, ele fica como está."""
    return _voltar(id_, servicos, "desfazer", peticao, parte)


def refazer(
    id_: str, servicos: Servicos, peticao: str | None = None, parte: int | None = None
) -> Volta:
    """O texto da correção de novo, onde o responsável a desfez, sem pedir nada à IA."""
    return _voltar(id_, servicos, "refazer", peticao, parte)


def _voltar(
    id_: str,
    servicos: Servicos,
    acao: Literal["desfazer", "refazer"],
    peticao: str | None,
    parte: int | None,
) -> Volta:
    causa = _causa(id_, servicos)
    banco, historico = acervo.ler(servicos), Historico(servicos.arquivos)
    fora = dict(banco.fora)
    mudadas: dict[str, None] = {}
    nao: list[tuple[str, str]] = []
    for onde in sorted(historico.feitas):
        if peticao is not None and onde[0] != peticao or parte not in (None, onde[1]):
            continue
        ultima = historico.ultima_da(causa, onde)
        if ultima is None or (ultima.acao == "desfazer") != (acao == "refazer"):
            continue
        p = banco.peticoes.get(onde[0])
        t = p.trecho(onde[1]) if p is not None else None
        if p is None or t is None:
            nao.append((onde[0], fora.get(onde[0], "a petição não está mais no banco")))
            continue
        pilha = historico.por_cima(onde)
        # Em `ultima` de um desfazer, o texto antigo é o da correção, e o novo, o anterior.
        por_cima = pilha[-1:] != [ultima] if acao == "desfazer" else t.texto != ultima.novo
        if por_cima or t.texto != ultima.novo:
            nao.append((p.id, OUTRA_DEPOIS))
            continue
        banco.trocar(
            p,
            t,
            ultima.antigo,
            causa.id,
            _camada(historico, causa, onde),
            acao=acao,
            ocorrencias=ultima.ocorrencias,
            justificativa=f"{acao} {causa.id}, a pedido do responsável",
            restaura=ultima.trecho_antigo or None,
        )
        mudadas[p.id] = None
    acertar_normas(servicos)  # brief 056: a resposta desfeita leva as normas dela
    return Volta(list(mudadas), nao)


def _camada(historico: Historico, causa: Causa, onde: Onde) -> CamadaDaTroca:
    primeira = next(f for f in historico.feitas[onde] if f.causa in causa.ids)
    return primeira.camada  # type: ignore[return-value]


# ---------------------------------------------------------------------------
# O resultado, por causa
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Item:
    peticao: str
    parte: int
    situacao: Literal["mudou", "desfeita", "mantida", "duvida"]
    camada: str
    antes: str
    depois: str
    motivo: str


def resultado(servicos: Servicos) -> list[tuple[Causa, list[Item]]]:
    """O que cada causa fez no banco, lido do disco; os lotes não são lidos."""
    historico = Historico(servicos.arquivos)
    banco = acervo.Acervo(servicos)
    banco._ler_base()
    historico.situar(banco.peticoes.values())
    lista = []
    for causa in causas(servicos):
        itens = _itens(causa, historico, banco)
        if itens:
            lista.append((causa, itens))
    return lista


def _itens(causa: Causa, historico: Historico, banco: acervo.Acervo) -> list[Item]:
    itens: list[Item] = []
    for onde in historico.feitas:
        ultima = historico.ultima_da(causa, onde)
        if ultima is None:
            continue
        desfeita = ultima.acao == "desfazer"
        antes, depois = ultima.antigo, ultima.novo
        itens.append(
            Item(
                *onde,
                "desfeita" if desfeita else "mudou",
                _camada(historico, causa, onde),
                antes,
                depois,
                "",
            )
        )
    com_versao = {(i.peticao, i.parte) for i in itens}
    for (id_, peticao, parte), x in historico.linhas.items():
        if id_ in causa.ids and (peticao, parte) not in com_versao:
            situacao: Any = "duvida" if x.situacao == "duvida" else "mantida"
            itens.append(Item(peticao, parte, situacao, x.camada, x.texto, x.proposta, x.motivo))
    for (id_, peticao, parte), a in historico.olhados.items():
        if id_ not in causa.ids or (peticao, parte) in com_versao or a.situacao == "atualizado":
            continue
        p = banco.peticoes.get(peticao)
        t = p.trecho(parte) if p is not None else None
        situacao = "duvida" if a.situacao == "a_revisar" else "mantida"
        motivo = a.motivo or a.justificativa
        itens.append(Item(peticao, parte, situacao, "conteudo", t.texto if t else "", "", motivo))
    return sorted(itens, key=lambda i: (i.peticao, i.parte))


# ---------------------------------------------------------------------------
# As dúvidas
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Duvida:
    """Uma pergunta para todos os trechos de texto igual."""

    id: str
    causa: str
    nome: str
    texto: str
    proposta: str
    motivo: str
    onde: list[Onde]


def duvidas(servicos: Servicos) -> list[Duvida]:
    """As que esperam o responsável. São opcionais: não contam em "a revisar"."""
    historico = Historico(servicos.arquivos)
    por_id = {i: c for c in causas(servicos) for i in c.ids}
    grupos: dict[str, list[Propagacao]] = {}
    for x in historico.linhas.values():
        if x.situacao == "duvida":
            chave = _impressao(f"{x.causa}|{_igualar(x.texto)}|{x.proposta}|{x.camada}")
            grupos.setdefault(chave, []).append(x)
    return [
        Duvida(
            chave,
            linhas[0].causa,
            por_id[linhas[0].causa].nome if linhas[0].causa in por_id else linhas[0].causa,
            linhas[0].texto,
            linhas[0].proposta,
            linhas[0].motivo,
            [(x.peticao, x.parte) for x in linhas],
        )
        for chave, linhas in sorted(grupos.items())
    ]


def responder(
    id_: str, resposta: Literal["fica", "proposta", "texto"], texto: str, servicos: Servicos
) -> Volta:
    """A resposta do responsável vale para o grupo inteiro. A proposta da IA passa pela mesma
    conferência do programa; com algum achado, nada muda e a frase diz o porquê. Brief 056:
    no texto dele, só impede o que mudaria as marcas ou os títulos; o resto é aviso."""
    duvida = next((d for d in duvidas(servicos) if d.id == id_), None)
    if duvida is None:
        raise revisao.ErroRevisao("esta dúvida já foi respondida")
    aplicacao = _Aplicacao(servicos, lambda linha: None)
    causa = _causa(duvida.causa, servicos)
    novo = duvida.proposta if resposta == "proposta" else texto.strip("\n")
    pares = []
    avisos: list[str] = []
    nao: list[tuple[str, str]] = []
    fora = dict(aplicacao.banco.fora)
    for peticao, parte in duvida.onde:
        p = aplicacao.banco.peticoes.get(peticao)
        t = p.trecho(parte) if p is not None else None
        linha = aplicacao.historico.linhas[duvida.causa, peticao, parte]
        if p is None or t is None:
            nao.append((peticao, fora.get(peticao, "a petição não está mais no banco")))
        elif t.texto != linha.texto:
            nao.append((peticao, OUTRA_DEPOIS))
        else:
            pares.append((p, t, linha))
    if resposta != "fica":
        if not novo.strip():
            raise revisao.ErroRevisao("escreva o texto do trecho")
        for p, t, _ in pares:
            achados = aplicacao.conferente.achados(causa, p, t, novo)
            if resposta == "texto":
                quebra = aplicacao.conferente.quebra(t, novo)
                avisos += [a for a in achados if a != quebra and a not in avisos]
                achados = [f"{quebra}. {COMO_ACERTAR}"] if quebra else []
            if achados:
                raise revisao.ErroRevisao(f"nada mudou. {p.id}: {'; '.join(achados)}")
    mudadas = []
    for p, t, linha in pares:
        if resposta != "fica" and novo != t.texto:
            atual = aplicacao.banco.peticoes[p.id]
            aplicacao.trocar(causa, atual, t, novo, "resposta", 1, "resposta do responsável")
            mudadas.append(p.id)
        aplicacao._linha(causa, p, t, "respondida", linha.camada, resposta, novo)
    for peticao, _ in nao:
        for (c, id_da_linha, _parte), x in list(aplicacao.historico.linhas.items()):
            if (c, id_da_linha) == (duvida.causa, peticao) and x.situacao == "duvida":
                respondida = x.model_copy(
                    update={"situacao": "respondida", "quando": servicos.relogio()}
                )
                servicos.arquivos.acrescentar_linha(PROPAGACAO, respondida)
    acertar_normas(servicos)
    return Volta(list(dict.fromkeys(mudadas)), nao, avisos)


def previsao(alcances: Iterable[Alcance], servicos: Servicos) -> int:
    """O máximo que um "Aplicar revisão" pode gastar com o banco: nunca passa do limite."""
    limite = servicos.config.geral.acervo.limite_por_aplicacao_centavos
    total = sum(a.custo_triagem + a.custo_reescrita for a in alcances)
    return min(total, limite * revisao.MILIONESIMOS_POR_CENTAVO)


def previsao_provavel(alcances: Iterable[Alcance]) -> int | None:
    """Brief 055: o custo esperado de levar tudo ao banco, mesmo que não caiba numa aplicação
    só. None se não há chamada anterior de que tirar a média."""
    total = 0
    for a in alcances:
        if a.provavel is None:
            return None
        total += a.provavel
    return total


def em_dolares(milionesimos: int) -> float:
    """Para cima, no centavo: o que a página diz é o máximo."""
    return math.ceil(milionesimos / revisao.MILIONESIMOS_POR_CENTAVO) / 100
