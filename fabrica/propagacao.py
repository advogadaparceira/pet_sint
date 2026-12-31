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
3. Conteúdo (brief 058): a API lê os textos candidatos, em grupos, e diz quais têm o
   problema; a LLM local reescreve só esses, com a petição inteira à vista; o programa
   confere o texto novo e, depois, a API confere as trocas, também em grupos. Nenhum texto
   de IA entra sem essa conferência. O texto idêntico em várias petições dos lotes e das
   rodadas é tratado uma vez só (brief 055).

A correção que obriga a escolher uma norma (`falta_de_norma`) não passa pela LLM local: o
que a API achou vira caso difícil, e ela só escreve depois do clique do responsável. Também
são casos difíceis o trecho que só se entende com a petição inteira, a resposta que não
serve e a troca recusada pelo programa ou pela API. Neles nada muda na petição. O
responsável os resolve (`responder`) ou os manda para a API (`mandar`): a proposta que ela
já tinha escrito é conferida primeiro, e só é escrita de novo se não servir. Problema antigo
em outro trecho não barra a troca: vai para a lista `vistos_desde`.

Nas três, a troca que mude marca ou título, traga norma sem prova, dado que pareça real ou
colchete fora do padrão não é feita: o trecho fica como está e é caso difícil. Brief 056: o
texto que o responsável escreveu só não entra se mudar marca ou título; o resto é aviso.

As normas que ele escreve entram em `saida/acervo/normas_do_responsavel.jsonl`
(`acertar_normas`) enquanto a correção delas vale, e a IA pode citá-las. Se o erro é a falta
de norma, a IA só lê as seções que não citam nenhuma. As que o motivo manda não usar
(`normas_proibidas`, brief 057) não entram na lista nem no trecho novo.

O que já foi feito é lido do disco, das versões e das linhas gravadas; nada é olhado nem
pedido duas vezes. Por isso aplicar de novo continua de onde parou, e a petição que entrou
no banco depois recebe as correções antigas.

Brief 062: `P0001` é o conserto dos erros confirmados nos lotes. Quem o escreve e o aplica é o
pacote `conserto/`; aqui ele só aparece na página, é desfeito, com a petição inteira de uma vez,
e não faz a IA ler de novo o trecho que mudou.
"""

from __future__ import annotations

import contextlib
import datetime
import functools
import hashlib
import itertools
import json
import math
import re
from collections import Counter
from collections.abc import Callable, Collection, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field, replace
from pathlib import PurePosixPath
from typing import Any, Literal

from pydantic import BaseModel, ValidationError

from fabrica import acervo, atualizacao, base, elementos, guardrails, pendencia, revisao_fabrica
from fabrica import revisao_trechos as revisao
from fabrica.comum.api_claude import PEDIDOS, RESPOSTAS, ApiClaude, ErroApi, nome_do_pedido
from fabrica.comum.arquivos import Arquivos
from fabrica.comum.formatos import (
    ROTULO_POR_NOME,
    AtualizacaoTrecho,
    CamadaDaTroca,
    CamposDaFicha,
    ConferenciaDeTrocas,
    Correcao,
    CorrecaoClassificada,
    ExemploElemento,
    ItemTrocaConferida,
    NormaConferida,
    NormaDoResponsavel,
    OrigemVersao,
    ParteDoPedido,
    Pedido,
    Propagacao,
    QuemRespondeu,
    ReescritaUnica,
    RegraDeForma,
    RegrasDeForma,
    Reprovacao,
    Resposta,
    RespostaAtualizacao,
    RespostaConferencia,
    RespostaJaAtende,
    RespostaReescrita,
    RespostaTemOProblema,
    RespostaTriagem,
    TabelaNormas,
    Triagem,
    TrocaConferida,
    TrocaDeTexto,
    esquema_resposta,
)
from fabrica.comum.gasto import LimiteDaAplicacao
from fabrica.conferencia import citacao_completa, citacoes
from fabrica.estado import Servicos

REGRAS = "dados/acervo/regras_de_forma.json"
PROPAGACAO = "saida/acervo/propagacao.jsonl"
TRIAGENS = "saida/acervo/triagens.jsonl"
REPROVACOES = "saida/acervo/reprovacoes.jsonl"
REESCRITAS = "saida/acervo/reescritas.jsonl"
INSTRUCAO_TRIAGEM = "instrucoes/triar_trechos.md"
INSTRUCAO_CONFERENCIA = "instrucoes/conferir_trocas.md"
CONFERENCIAS = "saida/acervo/conferencias.jsonl"  # brief 058
TRIAGEM, CONFERENCIA = "triar_trechos", "conferir_trocas"
CITACOES_A_COMPLETAR = "saida/acervo/citacoes_a_completar.md"  # brief 061
MEDICOES = "saida/medicoes"
# Brief 057: as tarefas da LLM local. As duas perguntas só servem à medição (brief 058).
LOCAL_TEM, LOCAL_ATENDE = "local_tem_o_problema", "local_ja_atende"
LOCAL_REESCREVER = "local_reescrever"
FORA_DO_FORMATO = "a LLM local respondeu fora do formato duas vezes"
NAO_CABE = "o pedido não cabe na janela da LLM local"
SEM_CHAVE = "falta a chave da API (variável ANTHROPIC_API_KEY)"
SEM_RESPOSTA = "a IA não respondeu sobre este trecho"
NORMA_SEM_JULGAMENTO = "a API não julgou todas as normas que o texto novo acrescenta"  # brief 059
ESCOLHER_NORMA = (
    "a correção obriga a escolher uma norma: a API só escreve depois do seu clique em “Mandar "
    "para a API”"
)
SEM_API = (
    "a API não respondeu. O que ela já fez está guardado, e o que falta continua na lista: "
    "mande de novo mais tarde"
)
JA_RESOLVIDO = "um dos casos já foi resolvido; abra a aba de novo"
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
    # Brief 059: o texto que o responsável aprovou para a regra, e as normas que ele escreveu
    # nele. A triagem continua com o original, para não refazer leitura já paga.
    aprovado: str = ""
    normas_do_aprovado: tuple[str, ...] = ()

    @property
    def das_citacoes(self) -> bool:
        """Brief 061: a regra que põe a lei e o número em toda citação."""
        return self.regra is not None and self.regra.especie == "citacao_completa"

    @property
    def com_o_aprovado(self) -> Causa:
        """A causa como vai a quem escreve e a quem confere."""
        if not self.aprovado or self.correcao is None:
            return self
        correcao = guardrails.com_o_texto(self.correcao, self.aprovado)
        return replace(self, correcao=correcao, classificada=correcao.classificada)

    @property
    def so_de_forma(self) -> bool:
        """Brief 058: só mudaram o subtítulo, os espaços ou as quebras de linha. Não propaga."""
        return bool(self.versao_texto and self.reprovado) and (
            _sem_forma(self.versao_texto) == _sem_forma(self.reprovado)
        )

    @property
    def escolhe_norma(self) -> bool:
        """Brief 058: escolher a lei é da API, e só depois do clique do responsável."""
        return self.classificada is not None and self.classificada.falta_de_norma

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
        return [x for x in (motivo, self.versao_texto, *self.normas_do_aprovado) if x]

    @property
    def proibidas(self) -> tuple[str, ...]:
        """Brief 057: as normas que o motivo manda não usar."""
        return tuple(self.classificada.normas_proibidas) if self.classificada is not None else ()

    @property
    def depende_do_caso(self) -> bool:
        return self.classificada is None or self.classificada.depende_do_caso


CONSERTO = Causa(id="P0001", nome="Erros confirmados na revisão dos lotes")  # brief 062
FICHA = 0  # a parte da ficha, no conserto: as da petição começam em 1


def _sem_titulos(texto: str) -> str:
    return "\n".join(li for li in texto.split("\n") if not li.lstrip().startswith("#"))


def _sem_forma(texto: str) -> str:
    return "".join(_sem_titulos(texto).split())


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


def _com_as_regras(texto: str, arquivos: Arquivos) -> str:
    for regra in ler_regras(arquivos):
        if regra.especie == "citacao_completa":
            texto = citacao_completa.ler(arquivos).completar(texto, peticao=texto).texto
        else:
            texto, _ = aplicar_regra(regra, texto)
    return texto


@functools.lru_cache(maxsize=4096)
def _completar(
    completador: citacao_completa.Completador,
    trechos: tuple[str, ...],
    normas: tuple[str, ...],
    texto: str,
) -> tuple[citacao_completa.Completa, ...]:
    return tuple(completador.completar_partes(trechos, normas, texto))


def completas(
    p: acervo.Peticao, completador: citacao_completa.Completador
) -> dict[int, citacao_completa.Completa]:
    """Brief 061: cada trecho da petição, por parte, com as citações completas. É a petição
    inteira de uma vez: o que se completa num trecho diz a lei do artigo de outro. Brief 062:
    antes, as citações que o responsável resolveu nesta petição."""
    resolvidas = [completador.resolver(p.id, t.texto) for t in p.trechos]
    feitas = _completar(completador, tuple(r.texto for r in resolvidas), p.normas, p.texto)
    return {
        t.parte: replace(f, artigos=[*r.artigos, *f.artigos]) if r.artigos else f
        for t, r, f in zip(p.trechos, resolvidas, feitas, strict=True)
    }


def _inteiro(texto: str) -> str:
    """O texto exato, sem casar no meio de uma palavra."""
    antes = r"(?<!\w)" if re.match(r"\w", texto) else ""
    depois = r"(?!\w)" if re.search(r"\w\Z", texto) else ""
    return f"{antes}{re.escape(texto)}{depois}"


def trocar(
    texto: str,
    trocas: Sequence[TrocaDeTexto],
    completador: citacao_completa.Completador | None = None,
) -> tuple[str, int]:
    """Uma passada só: o que uma troca escreveu não é trocado por outra, e onde o texto
    novo já está (`CEP` → `CEP nº`) nada muda. Brief 061: com o `completador`, a troca acha
    também o texto a que a regra das citações já deu o número da lei."""
    if not trocas:
        return texto, 0
    para = {t.de: t.para for t in trocas}
    prontos = {t.para for t in trocas if t.para and t.de in t.para}
    ordem = [*sorted(prontos, key=len, reverse=True), *sorted(para, key=len, reverse=True)]
    feitas = 0

    def novo(m: re.Match[str]) -> str:
        nonlocal feitas
        achado = ordem[(m.lastindex or 1) - 1]
        if achado in prontos:
            return m.group()
        feitas += 1
        return para[achado]

    padroes = [_inteiro(x) for x in ordem]
    if completador is not None:
        padroes = [completador.com_numero_opcional(x) for x in padroes]
    return re.sub("|".join(f"({x})" for x in padroes), novo, texto), feitas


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
    modelo: str = "",
) -> Causa:
    """`modelo`: a versão correta com o subtítulo reposto (brief 058); as trocas propostas
    foram lidas contra o texto sem ele."""
    versao_texto = _com_as_regras(modelo or texto_da_versao, servicos.arquivos)
    propostas = classificada.trocas if classificada is not None else []
    trocas, descarte = trocas_que_valem(propostas, texto_reprovado, texto_da_versao, aprovados)
    if trocas and not texto_da_versao:  # com a versão correta, as trocas levam só a ela
        motivo = correcao.motivo if correcao is not None else ""
        trazidas = acervo.NormasDosLotes(servicos).lidas("\n".join(t.para for t in trocas))
        escritas = acervo.NormasDosLotes(servicos).lidas(f"{texto_reprovado}\n{motivo}")
        if any(not any(_mesma_norma(n, e) for e in escritas) for n in trazidas):
            trocas, descarte = (), "a IA propôs uma troca com norma que o senhor não escreveu"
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
    repostos = atualizacao.subtitulos_repostos(arquivos)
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
    textos = guardrails.textos_aprovados(arquivos)  # brief 059
    normas = guardrails.normas_do_responsavel(servicos)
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
            c.id,
            reprovado,
            reprovado.texto,
            c,
            v,
            texto,
            c.classificada,
            servicos,
            aprovados,
            repostos.get(v.causa, "") if v is not None else "",
        )
        causa = replace(
            causa,
            aprovado=textos.get(c.id, ""),
            normas_do_aprovado=tuple(normas.get(c.id, ())),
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
            v.causa,
            base_,
            texto,
            None,
            v,
            v.texto_novo,
            classificada,
            servicos,
            aprovados,
            repostos.get(v.causa, ""),
        )
        ordenadas.append(((v.data.date(), 1, v.data.isoformat()), causa))
    return [*lista, *(causa for _, causa in sorted(ordenadas, key=lambda par: par[0]))]


# ---------------------------------------------------------------------------
# O alcance
# ---------------------------------------------------------------------------


@functools.lru_cache(maxsize=60_000)
def _igualar(texto: str) -> str:
    """Brief 061: o número da lei não conta; um dos textos pode ser de antes da regra."""
    return pendencia.igualar(citacao_completa.sem_complementos(texto))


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


def sem_ia(
    causa: Causa,
    p: acervo.Peticao,
    t: acervo.Trecho,
    completador: citacao_completa.Completador,
    prontas: Mapping[int, citacao_completa.Completa],
) -> SemIA | None:
    """O texto novo do trecho pelas camadas 1 e 2, ou None. `prontas`: para a regra das
    citações, os trechos da petição já completos (`completas`)."""
    if causa.das_citacoes:
        feita = prontas[t.parte]
        quantas = feita.nomes + len(feita.artigos)
        return SemIA(feita.texto, "troca_de_forma", quantas) if feita.texto != t.texto else None
    if causa.regra is not None:
        novo, quantas = aplicar_regra(causa.regra, t.texto)
        return SemIA(novo, "troca_de_forma", quantas) if quantas else None
    if t.aprovado or causa.so_de_forma or not _no_alcance(causa, p, t):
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
    novo, quantas = trocar(t.texto, causa.trocas, completador)
    return SemIA(novo, "troca_de_forma", quantas) if quantas else None


type SemNorma = Callable[[acervo.Peticao, acervo.Trecho], bool]


def _candidato(causa: Causa, p: acervo.Peticao, t: acervo.Trecho, sem_norma: SemNorma) -> bool:
    """Camada 3: a IA tem de ler este texto? `sem_norma`: a seção do trecho não cita nenhuma."""
    if causa.regra is not None or causa.so_de_forma or p.id == causa.peticao:
        return False
    igual = _igualar(t.texto)
    sem_titulos = _igualar(_sem_titulos(t.texto))
    if causa.versao_texto and sem_titulos == _igualar(_sem_titulos(causa.versao_texto)):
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
    termos = [x for x in map(pendencia.igualar, c.termos_de_busca) if x]
    if termos:
        inteiro = pendencia.igualar(t.texto)  # brief 061: o termo pode ser o número da lei
        return _no_alcance(causa, p, t) and any(x in igual or x in inteiro for x in termos)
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
    ja_lidas: frozenset[str] = frozenset()  # brief 062


_ACOES: dict[str, Literal["trocar", "desfazer", "refazer"]] = {
    "desfazer": "desfazer",
    "refazer": "refazer",
}


def _proposta_gravada(a: AtualizacaoTrecho, parte: int, arquivos: Arquivos) -> str:
    """O último texto que a API escreveu para o trecho, na resposta guardada; ou vazio."""
    nome = f"{a.rodada}_{a.caso}_{a.origem}_p{parte}_{a.trecho}_v*_{atualizacao.TAREFA}_t*.json"
    proposta = ""
    for caminho in arquivos.listar(RESPOSTAS, nome):
        with contextlib.suppress(ValidationError):
            conteudo = arquivos.ler_json(caminho, Resposta).conteudo
            lida = RespostaAtualizacao.model_validate_json(conteudo)
            if lida.decisao == "atualiza":
                proposta = lida.trecho_novo.strip("\n") or proposta
    return proposta


def _barrada_antes(a: AtualizacaoTrecho, id_: str, t: acervo.Trecho, proposta: str) -> Propagacao:
    """Só em memória: a linha gravada continua a de `atualizacoes.jsonl`."""
    return Propagacao(
        causa=a.origem,
        peticao=id_,
        parte=t.parte,
        situacao="duvida",
        camada="conteudo",
        motivo=a.motivo,
        texto=t.texto,
        proposta=proposta,
        quando=a.quando,
    )


class Historico:
    """O que está no disco, por petição e parte."""

    def __init__(self, arquivos: Arquivos) -> None:
        self.arquivos = arquivos
        self._das_citacoes = {r.id for r in ler_regras(arquivos) if r.especie == "citacao_completa"}
        self.feitas: dict[Onde, list[Feita]] = {}
        self._parte_de: dict[tuple[str, str], int] = {}
        origens = sorted(atualizacao.todas_as_origens(arquivos), key=lambda o: o.numero)
        for o in origens:
            id_ = f"{o.rodada}_{o.caso}"
            for trecho in (o.trecho_antigo, o.trecho_novo):
                self._parte_de[id_, trecho] = o.parte
            # A versão do próprio responsável, a fórmula e o subtítulo ficam na pilha, sem causa.
            sem_causa = ("versao_correta", "enderecamento", "subtitulo")
            causa = "" if o.origem in sem_causa else o.causa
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
        gravadas = acervo.gravadas(arquivos)
        for das_fichas in gravadas.fichas.values():
            for f in das_fichas:
                antiga, nova = f.antiga.model_dump_json(), f.nova.model_dump_json()
                feita = Feita(f.causa, "conteudo", f.acao, antiga, nova, 1, f.numero)
                self._somar((f.peticao, FICHA), feita)
        for lista in gravadas.textos.values():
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
                        ja_lidas=frozenset(v.ja_lidas),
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

    def situar(self, peticoes: Collection[acervo.Peticao]) -> None:
        """A parte dos trechos olhados que nunca foram trocados. Brief 058: o trecho "a
        revisar" que a API tinha escrito, barrado pela conferência da petição inteira, é um
        caso difícil com a proposta dela."""
        for p in peticoes:
            if p.origem != acervo.BASE:
                continue
            for t in p.trechos:
                for a in self._sem_parte.get((p.id, t.exemplo), []):
                    self.olhados[a.origem, p.id, t.parte] = a
        por_onde = {
            (p.id, t.parte): t for p in peticoes if p.origem == acervo.BASE for t in p.trechos
        }
        for (causa, id_, parte), a in self.olhados.items():
            atual = por_onde.get((id_, parte))
            chave = (causa, id_, parte)
            if a.situacao != "a_revisar" or atual is None or atual.exemplo != a.trecho:
                continue
            if chave in self.linhas:
                continue
            if proposta := _proposta_gravada(a, parte, self.arquivos):
                self.linhas[chave] = _barrada_antes(a, id_, atual, proposta)

    def por_cima(self, onde: Onde) -> list[Feita]:
        """As trocas que ainda valem no trecho, a mais nova no fim."""
        pilha: list[Feita] = []
        for f in self.feitas.get(onde, []):
            if f.acao == "desfazer" and f.causa == CONSERTO.id:
                del pilha[self._fundo_do_conserto(pilha) :]
            elif f.acao == "desfazer":
                # Brief 061: a correção é desfeita também com a regra das citações por cima.
                n = len(pilha) - 1
                while n > 0 and pilha[n].causa in self._das_citacoes - {f.causa}:
                    n -= 1
                del pilha[max(n, 0) :]
            else:
                pilha.append(f)
        return pilha

    def _fundo_do_conserto(self, pilha: Sequence[Feita]) -> int:
        """Brief 062: onde começa, no alto da pilha, o que o desfazer do conserto tira: todos os
        consertos seguidos, com a regra das citações entre eles e por cima. Sem conserto no
        alto, o tamanho da pilha."""
        fundo = n = len(pilha)
        while n > 0 and pilha[n - 1].causa in {CONSERTO.id, *self._das_citacoes}:
            n -= 1
            if pilha[n].causa == CONSERTO.id:
                fundo = n
        return fundo

    def do_conserto(self, onde: Onde) -> list[Feita]:
        """O que está no alto da pilha a partir do primeiro conserto que ainda vale."""
        pilha = self.por_cima(onde)
        return pilha[self._fundo_do_conserto(pilha) :]

    def ja_lidas(self, onde: Onde, texto: str) -> frozenset[str]:
        """As correções que não alcançavam o trecho antes do conserto, enquanto o texto é o
        dele: não o leem de novo."""
        do_conserto = self.do_conserto(onde)
        if not do_conserto or do_conserto[-1].novo != texto:
            return frozenset()
        return next(f.ja_lidas for f in reversed(do_conserto) if f.causa == CONSERTO.id)

    def textos_anteriores(self, onde: Onde, texto: str) -> list[str]:
        """O que o trecho dizia antes da regra das citações e antes do conserto: a leitura já
        paga sobre um destes textos continua valendo."""
        antes = [self.antes_das_citacoes(onde, texto)]
        do_conserto = self.do_conserto(onde)
        if do_conserto and do_conserto[-1].novo == texto:
            pilha = self.por_cima(onde)
            antes += [f.antigo for f in reversed(do_conserto)]
            abaixo = pilha[: len(pilha) - len(do_conserto)]
            if abaixo and abaixo[-1].causa in self._das_citacoes:
                antes.append(abaixo[-1].antigo)
        return list(dict.fromkeys(antes))

    def antes_das_citacoes(self, onde: Onde, texto: str) -> str:
        """Brief 061: o texto que o trecho tinha antes de a regra completar as citações."""
        pilha = self.por_cima(onde)
        ultima = pilha[-1] if pilha else None
        if ultima is None or ultima.causa not in self._das_citacoes or ultima.novo != texto:
            return texto
        return ultima.antigo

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

    def resolvida(self, x: Propagacao) -> bool:
        """Brief 057: a troca do caso difícil foi gravada, e a queda veio antes da linha que
        o fecha."""
        feitas = self.feitas.get((x.peticao, x.parte), [])
        return any((f.causa, f.acao, f.antigo) == (x.causa, "trocar", x.texto) for f in feitas)

    def parte_do_reprovado(self, causa: Causa) -> int | None:
        return self._parte_de.get((causa.peticao, causa.trecho))


# ---------------------------------------------------------------------------
# A conferência do programa
# ---------------------------------------------------------------------------


def _mesma_norma(a: citacoes.NormaLida, b: citacoes.NormaLida) -> bool:
    """A mesma citação. A lei sem artigo é a lei de qualquer artigo dela; a súmula sem o
    tribunal é a do mesmo número."""
    if a.diploma is None or b.diploma is None:
        if a.diploma is not b.diploma:
            return False
        delas = [[c for _, c in acervo._enunciados(n.trecho)] for n in (a, b)]
        if not all(delas):
            return citacoes.igualar(a.trecho) == citacoes.igualar(b.trecho)
        return any(
            x[:2] == y[:2] and (x[2] == y[2] or not x[2] or not y[2])
            for x in delas[0]
            for y in delas[1]
        )
    if a.artigo is None:
        return a.diploma == b.diploma
    return citacoes.chave_da_norma(a) == citacoes.chave_da_norma(b)


def _proibe(proibida: citacoes.NormaLida, norma: citacoes.NormaLida) -> bool:
    """ "não use o art. 39" vale também para o inciso III dele."""
    if proibida.diploma is None or norma.diploma is None:
        return _mesma_norma(proibida, norma)
    if proibida.diploma != norma.diploma:
        return False
    if proibida.artigo is None:
        return True
    inteiro = proibida.paragrafo in (None, "caput") and proibida.inciso is None
    if inteiro:
        return proibida.artigo == norma.artigo
    pares = [
        (proibida.artigo, norma.artigo),
        (proibida.paragrafo, norma.paragrafo),
        (proibida.inciso, norma.inciso),
        (proibida.alinea, norma.alinea),
    ]
    return all(x is None or x == y for x, y in pares)


def normas_proibidas(causa: Causa, lotes: acervo.NormasDosLotes) -> list[citacoes.NormaLida]:
    """As que o motivo manda não usar, menos as que o responsável usou na versão correta."""
    if not causa.proibidas:
        return []
    usadas = lotes.lidas(causa.versao_texto)
    lidas = [n for escrita in causa.proibidas for n in lotes.lidas(escrita)]
    return [n for n in lidas if not any(_proibe(n, u) for u in usadas)]


def _palavras(texto: str) -> Counter[str]:
    return Counter(re.findall(r"\w+", _igualar(texto)))


def fracao_removida(antigo: str, novo: str) -> float:
    """Brief 057: a parte das palavras do trecho antigo que sumiu do novo."""
    antes = _palavras(antigo)
    return (antes - _palavras(novo)).total() / antes.total() if antes else 0.0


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
        fora += self.proibidas(causa, novo)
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

    def proibidas(self, causa: Causa, novo: str) -> list[str]:
        """Brief 057: as normas do trecho novo que o motivo manda não usar."""
        proibidas = normas_proibidas(causa, self._normas)
        return [
            f"norma que a correção manda não usar: {n.trecho}"
            for n in (self._normas.lidas(novo) if proibidas else [])
            if any(_proibe(x, n) for x in proibidas)
        ]

    @functools.cached_property
    def completador(self) -> citacao_completa.Completador:
        return citacao_completa.ler(self.servicos.arquivos)

    def incompletas(self, antigo: str, novo: str) -> list[str]:
        """Brief 061: a citação do texto novo sem o número da lei, ou sem a lei. A que o
        trecho antigo já tinha está na lista das citações a completar."""
        ja = {citacoes.igualar(f.trecho) for f in self.completador.faltas(antigo)}
        return [
            f"citação incompleta: {f.trecho} ({f.motivo})"
            for f in self.completador.faltas(novo)
            if citacoes.igualar(f.trecho) not in ja
        ]

    def alem_do_pedido(self, causa: Causa, p: acervo.Peticao, antigo: str, novo: str) -> list[str]:
        """Brief 057: o que só se exige da LLM local. A norma, mesmo confirmada nas listas,
        tem de estar na correção, na petição ou na ficha dela; e a reescrita não pode tirar
        palavras demais."""
        fora: list[str] = []
        # Brief 061: o número que o programa pôs depois do nome não é outra norma.
        novas = self._normas.lidas(self.completador.sem_numeros(novo))
        if novas:
            textos = [p.texto, *causa.escritos, *p.normas]
            textos.append(self.completador.sem_numeros(p.texto))
            ja = [n for texto in textos for n in self._normas.lidas(texto)]
            fora += [
                f"norma que não está na correção nem na petição: {n.trecho}"
                for n in novas
                if not any(_mesma_norma(n, x) for x in ja)
            ]
        tirada = fracao_removida(antigo, novo)
        if tirada > self.servicos.config.geral.acervo.fracao_maxima_removida:
            fora.append(f"a reescrita tirou {tirada:.0%} das palavras do trecho")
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
    # Brief 058: o que a API já tinha escrito é conferido antes de escrever de novo.
    propostas: list[tuple[acervo.Peticao, acervo.Trecho, str]] = field(default_factory=list)
    desfeitas: int = 0
    _por_chave: dict[str, Grupo] = field(default_factory=dict)

    @property
    def trechos(self) -> int:
        """Brief 057: os que passam pela camada 3, para o andamento."""
        por_ler = sum(len(g.trechos) for g in self.grupos)
        return por_ler + len(self.respondidos) + len(self.prontos) + len(self.propostas)

    def somar(
        self,
        p: acervo.Peticao,
        t: acervo.Trecho,
        triagens: Mapping[tuple[str, str, str], Triagem],
        reescritas: Mapping[tuple[str, Exato], ReescritaUnica],
        antes: Sequence[str],
    ) -> None:
        """Um trecho para a camada 3, com o que a IA já respondeu sobre o texto dele.
        `antes`: os textos anteriores, o primeiro sem as citações completas (brief 061) e os
        outros de antes do conserto (brief 062); a leitura já paga vale. A reescrita pronta só
        vale para o primeiro: a dos outros apagaria o conserto."""
        anterior = replace(t, texto=antes[0])
        pronta = reescritas.get((self.causa.id, _exato(t)))
        pronta = pronta or reescritas.get((self.causa.id, _exato(anterior)))
        lidas = (
            triagens.get((self.causa.id, _chave(replace(t, texto=x)), p.contexto))
            for x in (t.texto, *antes)
        )
        lida = next((x for x in lidas if x is not None), None)
        if pronta is not None and p.origem != acervo.BASE:
            self.prontos.append((p, t, pronta))
        elif lida is not None:
            self.respondidos.append((p, t, lida))
        else:
            chave = _chave(t)
            if chave not in self._por_chave:
                self._por_chave[chave] = Grupo(chave)
                self.grupos.append(self._por_chave[chave])
            self._por_chave[chave].trechos.append((p, t))


def _impressao(texto: str, tamanho: int = 12) -> str:
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()[:tamanho]


def _chave(t: acervo.Trecho) -> str:
    return _impressao(f"{t.codigo}|{t.variante}|{pendencia.igualar(t.texto)}")


def _exato(t: acervo.Trecho) -> Exato:
    return t.codigo, t.variante, t.texto


def _reescritas(
    arquivos: Arquivos, sem_duvidas: bool = False
) -> dict[tuple[str, Exato], ReescritaUnica]:
    """O que a API escreveu ou conferiu (brief 058). `sem_duvidas`: só o que se resolveu, ou
    o que ela já tentou escrever e não conseguiu."""
    return {
        (x.causa, (x.codigo, x.variante, x.texto_antigo)): x
        for x in arquivos.ler_linhas(REESCRITAS, ReescritaUnica)
        if (x.quem == "api" or x.conferida)
        and not (sem_duvidas and x.situacao == "duvida" and not x.esgotada)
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


def _triagens(arquivos: Arquivos, com_falhas: bool = False) -> dict[tuple[str, str, str], Triagem]:
    """(causa, texto, contexto) → a resposta que vale. Brief 058: só as da API; as da LLM
    local, gravadas antes dele, não valem. `com_falhas`: também a que não veio."""
    lidas: dict[tuple[str, str, str], Triagem] = {}
    for x in arquivos.ler_linhas(TRIAGENS, Triagem):
        if x.quem == "api" and (com_falhas or x.resposta != "sem_resposta"):
            lidas |= {(x.causa, x.grupo, contexto): x for contexto in x.contextos}
    return lidas


def _falta(
    causa: Causa,
    banco: acervo.Acervo,
    historico: Historico,
    triagens: Mapping[tuple[str, str, str], Triagem],
    reescritas: Mapping[tuple[str, Exato], ReescritaUnica],
    sem_norma: SemNorma,
    completador: citacao_completa.Completador,
) -> Falta:
    falta = Falta(causa)
    do_reprovado = historico.parte_do_reprovado(causa)
    for p in banco.peticoes.values():
        prontas = completas(p, completador) if causa.das_citacoes else {}
        for t in p.trechos:
            onde = (p.id, t.parte)
            if historico.visto(causa, onde):
                ultima = historico.ultima_da(causa, onde)
                falta.desfeitas += ultima is not None and ultima.acao == "desfazer"
                continue
            if p.id == causa.peticao and (t.exemplo == causa.trecho or t.parte == do_reprovado):
                continue
            novo = sem_ia(causa, p, t, completador, prontas)
            if novo is not None:
                (falta.iguais if novo.camada == "texto_igual" else falta.formas).add(p.id)
            elif causa.id not in historico.ja_lidas(onde, t.texto) and _candidato(
                causa, p, t, sem_norma
            ):
                antes = historico.textos_anteriores(onde, t.texto)
                falta.somar(p, t, triagens, reescritas, antes)
    return falta


@dataclass(frozen=True)
class Alcance:
    """O que a página mostra de uma causa antes de aplicar. Brief 058: paga-se a leitura e a
    conferência; a LLM local escreve sem custo. A reescrita só custa no que o responsável
    manda para a API."""

    causa: str
    nome: str
    iguais: int
    formas: int
    ler: int  # textos que a IA lê
    custo_triagem: int
    reescrever: int  # trechos que a IA pode vir a reescrever
    custo_reescrita: int
    custo_por_trecho: int  # o maior
    envios: int
    desfeitas: int
    descarte: str
    prontas: int = 0  # brief 055: petições com o texto que a IA já reescreveu para todas
    provavel: int | None = None  # brief 055: o custo esperado; None se não há como saber
    trechos: int = 0  # brief 057: os trechos com esses textos
    leituras: int = 0  # brief 058: os pedidos, sem contar a repetição
    conferencias: int = 0
    custo_conferencia: int = 0
    escolhe_norma: bool = False  # brief 058: só escreve depois do clique

    @property
    def custo(self) -> int:
        return self.custo_triagem + self.custo_reescrita + self.custo_conferencia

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
            trechos=0,
            leituras=0,
            conferencias=0,
            custo_conferencia=0,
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
            causa,
            self.banco,
            self.historico,
            self.triagens,
            self.reescritas,
            self._sem_norma,
            citacao_completa.ler(self.servicos.arquivos),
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
        """O que "Aplicar revisão" faz com a causa: a API lê e confere, a LLM local escreve."""
        falta = self.falta(causa)
        custo_triagem, leituras = self._custo_de_ler(falta)
        por_ler = [par for g in falta.grupos for par in g.trechos]
        a_escrever = [*por_ler, *((p, t) for p, t, x in falta.respondidos if x.resposta == "muda")]
        custo_conferencia, conferencias = 0, 0
        if causa.escolhe_norma:
            esperados = {TRIAGEM: leituras}
        else:
            custo_conferencia, conferencias = self._custo_de_conferir(causa, a_escrever)
            esperados = {
                TRIAGEM: leituras,
                CONFERENCIA: self._em_lotes(self._textos(falta)),
            }
        return Alcance(
            causa=causa.id,
            nome=causa.nome,
            iguais=len(falta.iguais),
            formas=len(falta.formas),
            ler=len(falta.grupos),
            custo_triagem=custo_triagem,
            reescrever=len(a_escrever),
            custo_reescrita=0,
            custo_por_trecho=0,
            envios=atualizacao.TENTATIVAS * (leituras + conferencias),
            desfeitas=falta.desfeitas,
            descarte=causa.descarte,
            prontas=len({p.id for p, _, _ in falta.prontos}),
            provavel=self._provavel(esperados, custo_triagem + custo_conferencia),
            trechos=len(por_ler) + len(falta.respondidos),
            leituras=leituras,
            conferencias=conferencias,
            custo_conferencia=custo_conferencia,
            escolhe_norma=causa.escolhe_norma,
        )

    def nao_alcancam(
        self, lista: Iterable[Causa], p: acervo.Peticao, t: acervo.Trecho
    ) -> list[str]:
        """Brief 062: das correções já feitas, as que nada têm a fazer neste trecho como ele
        está. O conserto não as faz ler o texto novo."""
        completador = citacao_completa.ler(self.servicos.arquivos)
        return [
            causa.id
            for causa in lista
            if causa.regra is None
            and sem_ia(causa, p, t, completador, {}) is None
            and not _candidato(causa, p, t, self._sem_norma)
        ]

    def da_api(self, causa: Causa, onde: Iterable[Onde]) -> Falta:
        """Brief 057, seção 4: só estes trechos, com o que a API já tiver respondido. Brief
        058: a proposta que ela já escreveu vem antes de tudo."""
        arquivos = self.servicos.arquivos
        triagens, reescritas = _triagens(arquivos, True), _reescritas(arquivos, True)
        falta = Falta(causa)
        for peticao, parte in sorted(onde):
            p = self.banco.peticoes.get(peticao)
            t = p.trecho(parte) if p is not None else None
            if p is None or t is None:
                continue
            x = self.historico.linha(causa, (peticao, parte))
            da_api = x is not None and (x.camada, x.quem) == ("conteudo", "api")
            antes = self.historico.textos_anteriores((peticao, parte), t.texto)
            anterior = replace(t, texto=antes[0])
            decidida = any((causa.id, _exato(y)) in reescritas for y in (t, anterior))
            if x is not None and da_api and x.proposta and not decidida:
                falta.propostas.append((p, t, x.proposta))
            else:
                falta.somar(p, t, triagens, reescritas, antes)
        return falta

    def alcance_da_api(self, falta: Falta) -> Alcance:
        """O que custa mandar estes trechos para a API."""
        causa = falta.causa
        custo_triagem, leituras = self._custo_de_ler(falta)
        outros = [(p, t) for g in falta.grupos for p, t in g.trechos]
        outros += [(p, t) for p, t, x in falta.respondidos if x.resposta != "mantem"]
        prontas = [(p, t) for p, t, _ in falta.propostas]
        # O pior caso: nenhuma proposta serve, e todas são escritas e conferidas de novo.
        a_reescrever = [*prontas, *outros]
        custos = [self._custo_de_reescrever(causa, p, t) for p, t in a_reescrever]
        primeira, lotes = self._custo_de_conferir(causa, prontas)
        segunda, mais = self._custo_de_conferir(causa, a_reescrever)
        textos = self._textos(falta)
        esperados = {
            TRIAGEM: leituras,
            atualizacao.TAREFA: textos,
            CONFERENCIA: self._em_lotes(len(prontas)) + self._em_lotes(textos),
        }
        pedidos = leituras + lotes + mais + atualizacao.PEDIDOS_AO_AGENTE * len(a_reescrever)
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
            envios=atualizacao.TENTATIVAS * pedidos,
            desfeitas=falta.desfeitas,
            descarte=causa.descarte,
            prontas=len({p.id for p, _, _ in falta.prontos}),
            provavel=self._provavel(esperados, custo_triagem + sum(custos) + primeira + segunda),
            trechos=falta.trechos,
            leituras=leituras,
            conferencias=lotes + mais,
            custo_conferencia=primeira + segunda,
            escolhe_norma=causa.escolhe_norma,
        )

    def _custo_de_ler(self, falta: Falta) -> tuple[int, int]:
        """O custo máximo da leitura e quantos pedidos ela faz."""
        custo = quantos = 0
        for lote in _lotes(falta.grupos, self.servicos):
            partes = _partes_da_triagem(falta.causa, lote, self.servicos)
            custo += atualizacao.TENTATIVAS * atualizacao.custo_previsto(
                self.servicos, TRIAGEM, partes, RespostaTriagem
            )
            quantos += 1
        return custo, quantos

    def _em_lotes(self, trocas: int) -> int:
        return math.ceil(trocas / self.servicos.config.geral.acervo.trocas_por_conferencia)

    def _custo_de_conferir(self, causa: Causa, pares: Sequence[Par]) -> tuple[int, int]:
        """O máximo: todos os trechos mudam, cada um com um texto só dele. O texto novo ainda
        não existe: conta como o dobro do antigo."""
        if not pares:
            return 0, 0
        arquivos = self.servicos.arquivos
        cabeca = len(arquivos.ler_texto(INSTRUCAO_CONFERENCIA))
        cabeca += len("\n".join(_cabeca_da_conferencia(causa, self.normas)))
        # Brief 059: o texto novo pode acrescentar todas as normas da correção.
        da_correcao = self.normas.acrescentadas("", "\n".join(causa.escritos))
        acrescentadas = len("\n".join(self.normas.em_secao(1, da_correcao)))
        custo = quantos = 0
        tamanho = self.servicos.config.geral.acervo.trocas_por_conferencia
        for lote in itertools.batched(pares, tamanho):
            caracteres = cabeca + sum(self._tamanho_da_troca(p, t) + acrescentadas for p, t in lote)
            custo += atualizacao.TENTATIVAS * atualizacao._custo_de(
                self.servicos, CONFERENCIA, caracteres, RespostaConferencia
            )
            quantos += 1
        return custo, quantos

    def _tamanho_da_troca(self, p: acervo.Peticao, t: acervo.Trecho) -> int:
        linhas = _troca_do_pedido(1, [(p, t)], t.texto, [p], self.normas, self.servicos.arquivos)
        return len("\n".join(linhas)) + len(t.texto)

    @staticmethod
    def _textos(falta: Falta) -> int:
        """Quantos textos se escrevem. Do ainda não lido, conta que muda e serve a todas as
        petições (brief 055)."""
        por_ler = [par for g in falta.grupos for par in g.trechos]
        triados = [x for x in falta.respondidos if x[2].resposta != "mantem"]
        da_base = sum(p.origem == acervo.BASE for p, _ in por_ler)
        unicos = len({_exato(t) for p, t in por_ler if p.origem != acervo.BASE})
        juntos = _de_uma_vez(triados)
        sozinhos = sum(
            p.origem == acervo.BASE
            or not (x.resposta == "muda" and x.vale_para_todas and _exato(t) in juntos)
            for p, t, x in triados
        )
        return da_base + unicos + len(juntos) + sozinhos

    @functools.cached_property
    def _medias(self) -> dict[str, float]:
        """O custo médio real de uma chamada de cada tarefa, em `saida/registro/`."""
        custos: dict[str, list[int]] = {}
        for c in self.servicos.registro.chamadas():
            custos.setdefault(c.tarefa, []).append(c.custo_milionesimos)
        return {tarefa: sum(lista) / len(lista) for tarefa, lista in custos.items()}

    def _provavel(self, pedidos: Mapping[str, int], maximo: int) -> int | None:
        """Brief 055: os pedidos esperados vezes o custo médio de cada tarefa, sem passar do
        máximo. Sem média da tarefa, vale a de uma parecida."""
        parecidas = {
            TRIAGEM: (TRIAGEM, CONFERENCIA),
            CONFERENCIA: (CONFERENCIA, TRIAGEM),
        }
        total = 0.0
        for tarefa, quantos in pedidos.items():
            tarefas = (*parecidas.get(tarefa, (tarefa,)), atualizacao.TAREFA)
            media = next((m for x in tarefas if (m := self._medias.get(x)) is not None), None)
            if quantos and media is None:
                return None
            total += quantos * (media or 0)
        return min(math.ceil(total), maximo)

    def _custo_de_reescrever(self, causa: Causa, p: acervo.Peticao, t: acervo.Trecho) -> int:
        """O pior caso: dois pedidos, cada um repetido, e o segundo com o porquê da recusa."""
        normas = self.normas.em_markdown(causa, [p])
        if p.origem == acervo.BASE:
            origem, alvo = _origem(causa, t), _alvo(p, t, self.servicos)
            return self._modelos.custo(origem, [alvo], normas) if alvo is not None else 0
        caracteres = self._cabeca(causa, t.codigo) + len(p.ficha) + len(p.texto)
        olhar = atualizacao._custo_de(
            self.servicos,
            atualizacao.TAREFA,
            # O trecho e, na segunda vez, a proposta recusada, que pode ser maior que ele.
            caracteres + 3 * len(t.texto) + len("\n".join(normas)),
            RespostaAtualizacao,
        )
        return atualizacao.PEDIDOS_AO_AGENTE * atualizacao.TENTATIVAS * olhar

    def _cabeca(self, causa: Causa, codigo: str) -> int:
        """O tamanho do que é igual em todos os pedidos da causa para o elemento."""
        guardados: dict[tuple[str, str], int] = self.__dict__.setdefault("_cabecas", {})
        if (causa.id, codigo) not in guardados:
            arquivos = self.servicos.arquivos
            guardados[causa.id, codigo] = (
                len(arquivos.ler_texto(atualizacao.INSTRUCAO))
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
        self._dos_textos: dict[str, dict[str, citacoes.NormaLida]] = {}
        self._dos_artigos: dict[tuple[str | None, str], list[str]] = {}  # brief 059
        self._completador = citacao_completa.ler(servicos.arquivos)

    def _do_texto(self, texto: str) -> dict[str, citacoes.NormaLida]:
        """A linha do pedido → a norma dela."""
        if texto not in self._dos_textos:
            self._dos_textos[texto] = {self._lotes.em_linha(n): n for n in self._lotes.lidas(texto)}
        return self._dos_textos[texto]

    def _da_peticao(self, p: acervo.Peticao, proibidas: Sequence[citacoes.NormaLida]) -> list[str]:
        """Nos lotes, a lista da ficha; sem ela, o que o texto cita."""
        if not p.normas:
            return self._que_podem(p.texto, proibidas)
        return [
            self._lotes.da_ficha(n)
            for n in p.normas
            if not proibidas or not self._proibida(self._lotes.lidas(n), proibidas)
        ]

    @staticmethod
    def _proibida(
        normas: Iterable[citacoes.NormaLida], proibidas: Sequence[citacoes.NormaLida]
    ) -> bool:
        return any(_proibe(x, n) for n in normas for x in proibidas)

    def _que_podem(self, texto: str, proibidas: Sequence[citacoes.NormaLida]) -> list[str]:
        """Brief 057: sem as que o motivo manda não usar."""
        return [
            linha
            for linha, n in self._do_texto(texto).items()
            if not self._proibida([n], proibidas)
        ]

    def em_markdown(self, causa: Causa, peticoes: Sequence[acervo.Peticao]) -> list[str]:
        """A seção do pedido. Com várias petições, só as normas que todas elas têm."""
        proibidas = normas_proibidas(causa, self._lotes)
        da_correcao = [n for x in causa.escritos for n in self._que_podem(x, proibidas)]
        listas = [self._da_peticao(p, proibidas) for p in peticoes]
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

    def da_correcao(self, causa: Causa) -> list[str]:
        """Brief 058: as que a correção cita, com o que cada uma diz."""
        proibidas = normas_proibidas(causa, self._lotes)
        lidas = [n for x in causa.escritos for n in self._que_podem(x, proibidas)]
        return list(dict.fromkeys(lidas))

    def da_troca(self, p: acervo.Peticao, novo: str) -> list[str]:
        """Brief 058: as que a petição já cita e as do texto novo, com o que cada uma diz."""
        return list(dict.fromkeys([*self._da_peticao(p, ()), *self._do_texto(novo)]))

    def acrescentadas(self, antigo: str, novo: str) -> list[citacoes.NormaLida]:
        """Brief 059: as que o texto novo cita e o antigo não, uma vez cada. O nome da lei
        sozinho só conta se nenhum artigo dela está nos dois textos."""
        # Brief 061: o número da lei que o programa pôs depois do nome não é norma nova.
        antes = list(self._do_texto(self._completador.sem_numeros(antigo)).values())
        depois = list(self._do_texto(self._completador.sem_numeros(novo)).values())
        ja = {citacoes.chave_da_norma(n) for n in antes}
        leis = {n.diploma for n in [*antes, *depois] if n.artigo is not None}
        novas = {
            citacoes.chave_da_norma(n): n
            for n in depois
            if citacoes.chave_da_norma(n) not in ja and not (n.artigo is None and n.diploma in leis)
        }
        return list(novas.values())

    def em_secao(self, k: int, acrescentadas: Sequence[citacoes.NormaLida]) -> list[str]:
        """As normas a julgar numa troca, numeradas, cada uma com o que a lista diz dela e das
        outras partes do mesmo artigo: a regra que está num inciso não é do caput."""
        linhas = [f"### Normas acrescentadas pelo texto novo da troca {k}", ""]
        for n, norma in enumerate(acrescentadas, start=1):
            linhas.append(f"{n}. {self._lotes.em_linha(norma)}")
            linhas += [f"   - no mesmo artigo, {x}" for x in self._do_mesmo_artigo(norma)]
        return [*linhas, *([] if acrescentadas else ["(nenhuma)"]), ""]

    def rotulo(self, n: citacoes.NormaLida) -> str:
        return citacoes.rotulo(n, self.tabela.tabela)

    def _do_mesmo_artigo(self, norma: citacoes.NormaLida) -> list[str]:
        """O que a tabela e a lista dizem das outras partes do artigo."""
        if norma.artigo is None:
            return []
        chave = (norma.diploma, norma.artigo)
        if chave not in self._dos_artigos:
            da_tabela = [
                f"{self.rotulo(citacoes.NormaLida('', d.diploma, d.artigo, d.paragrafo))}: "
                f"{d.assunto}"
                for d in self.tabela.tabela.dispositivos
                if (d.diploma, d.artigo) == chave
            ]
            self._dos_artigos[chave] = [*da_tabela, *self._da_lista_dos_lotes(norma)]
        diz = self._lotes.em_linha(norma).partition(": ")[2]
        return list(
            dict.fromkeys(x for x in self._dos_artigos[chave] if x.partition(": ")[2] != diz)
        )

    def _da_lista_dos_lotes(self, norma: citacoes.NormaLida) -> list[str]:
        lei = self._lotes._da_lista(norma)
        if lei is None or norma.artigo is None:
            return []
        numero = norma.artigo.partition("-")[0]
        achadas = []
        for x in self._lotes._linhas:
            dispositivo = x["dispositivo"]
            if x["diploma"] != lei.id or numero not in dispositivo.replace(".", ""):
                continue
            lidas = citacoes.ler(f"{dispositivo} do {lei.formas[0]}", [lei]).resolvidas
            if any(c.artigo == norma.artigo for c in lidas):
                achadas.append(f"{dispositivo}: {x['o_que_diz'].strip()}")
        return achadas


def _ficha(p: acervo.Peticao, arquivos: Arquivos) -> str:
    if p.origem != acervo.BASE:
        return p.ficha
    _, caso = acervo.da_base(p.id)
    return atualizacao._caso(arquivos, caso).model_dump_json(indent=2)


def _cabeca_da_conferencia(causa: Causa, normas: NormasDoPedido) -> list[str]:
    citadas = [f"- {n}" for n in normas.da_correcao(causa)] or ["- (nenhuma)"]
    return [
        *_correcao_em_resumo(causa.com_o_aprovado),
        "### Normas que a correção cita",
        "",
        *citadas,
        "",
    ]


def _troca_do_pedido(
    n: int,
    pares: Sequence[Par],
    novo: str,
    amostra: Sequence[acervo.Peticao],
    normas: NormasDoPedido,
    arquivos: Arquivos,
) -> list[str]:
    """Uma troca do pedido de conferência (brief 058). `amostra`: as petições cujas fichas
    vão, quando o mesmo trecho aparece em várias."""
    t = pares[0][1]
    linhas = [f"## Troca {n}", "", f"Elemento: {t.codigo}", "Aparece em:"]
    linhas += [f"- {contexto}" for contexto in _contextos(pares)]
    linhas += ["", f"### Texto antigo da troca {n}", "", t.texto, ""]
    linhas += [f"### Texto novo da troca {n}", "", novo, ""]
    for k, p in enumerate(amostra, start=1):
        qual = f" ({k} de {len(amostra)})" if len(amostra) > 1 else ""
        linhas += [f"### Ficha do caso{qual}", "", _ficha(p, arquivos).strip(), ""]
        citadas = [f"- {x}" for x in normas.da_troca(p, novo)] or ["- (nenhuma)"]
        linhas += [f"### Normas que a petição cita{qual}", "", *citadas, ""]
    return [*linhas, *normas.em_secao(n, normas.acrescentadas(t.texto, novo))]


def _cabeca_do_pedido(causa: Causa, codigo: str, servicos: Servicos) -> list[str]:
    """A correção como vai à reescrita, com a petição de onde a versão correta veio. A da
    causa ainda não aplicada, na estimativa, é a mesma sem essa petição."""
    causa = causa.com_o_aprovado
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
# A LLM local (brief 057)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Controle:
    """O andamento que a página mostra e a ordem de parar, vista entre um pedido e outro."""

    parar: Callable[[], bool] = lambda: False
    progresso: Callable[[int, int], None] = lambda feitos, total: None


class DevolverAVez(Exception):
    """O porteiro pediu a vez de volta: o lote fecha, e o que falta volta à fila."""


class FaltaAVez(Exception):
    """O pedido não está no disco, e a vez do modelo ainda não foi pedida (brief 058)."""


class LLMLocal:
    """Os pedidos ao modelo do `[modelo_local]`, um texto por pedido, sempre com a vez aberta.
    O nome do pedido sai do conteúdo: depois de uma queda, a resposta que já chegou é lida do
    disco, e não pedida de novo."""

    def __init__(self, servicos: Servicos, controle: Controle | None = None) -> None:
        self.modelo = servicos.modelo_local
        self._servicos = servicos
        self._controle = controle or Controle()
        self._com_a_vez = False

    def pedir[R: BaseModel](
        self,
        rodada: str,
        assunto: str,
        tarefa: str,
        partes: Mapping[str, str],
        modelo: type[R],
        serve: Callable[[R], bool] = lambda r: True,
    ) -> tuple[R | None, str]:
        """A resposta no formato, ou None e o porquê: fora do formato duas vezes, ou grande
        demais para a janela."""
        arquivos = self._servicos.arquivos
        inteiro = "\n".join([self.modelo.etiqueta or "", *partes.values()])
        peca = f"{assunto}_{_impressao(inteiro)}"
        for tentativa in range(1, atualizacao.TENTATIVAS + 1):
            nome = nome_do_pedido(peca, None, tarefa, tentativa)
            caminho = f"{RESPOSTAS}/{nome}.json"
            if not arquivos.existe(caminho):
                pedido = self._pedido(nome, rodada, peca, tarefa, tentativa, partes, modelo)
                if not self._enviar(pedido):
                    return None, NAO_CABE
            gravada = arquivos.ler_json(caminho, Resposta)
            if gravada.situacao == "ok":
                with contextlib.suppress(ValidationError):
                    lida = modelo.model_validate_json(gravada.conteudo)
                    if serve(lida):
                        return lida, ""
        return None, FORA_DO_FORMATO

    def _pedido(
        self,
        nome: str,
        rodada: str,
        peca: str,
        tarefa: str,
        tentativa: int,
        partes: Mapping[str, str],
        modelo: type[BaseModel],
    ) -> Pedido:
        geral = self._servicos.config.geral
        return Pedido.model_validate(
            {
                "nome": nome,
                "servico": "local",
                "rodada": rodada,
                "peca": peca,
                "versao": None,
                "tarefa": tarefa,
                "tentativa": tentativa,
                "modelo": geral.modelo_local.nome,
                "esforco": None,
                "teto_saida": geral.acervo.teto_saida_local_tokens,
                "partes": [
                    ParteDoPedido.model_validate({"nome": n, "texto": t}) for n, t in partes.items()
                ],
                "formato": modelo.__name__,
                "esquema": esquema_resposta(modelo),
                "criado_em": self._servicos.relogio(),
            }
        )

    def _enviar(self, pedido: Pedido) -> bool:
        """False se o pedido não cabe na janela; as outras faltas param o trabalho."""
        if self._controle.parar():
            raise revisao.Parada("interrompida")
        if not self._com_a_vez:
            raise FaltaAVez
        # Pelo menos um pedido por vez concedida, para o trabalho sempre andar.
        if self.modelo.conferidas and self.modelo.deve_devolver():
            raise DevolverAVez
        caminho = f"{PEDIDOS}/{pedido.nome}.json"
        if not self._servicos.arquivos.existe(caminho):
            self._servicos.arquivos.gravar_json(caminho, pedido)
        feito = self.modelo.pedir(pedido)
        if feito.resultado == "rodou":
            return True
        if feito.causa == "contexto":
            return False
        raise revisao.Parada("local_ocupada" if feito.causa == "porteiro" else "local_falhou")

    def com_a_vez(self, trabalho: Callable[[], None], de_novo: Callable[[], None]) -> None:
        """Uma vez por lote. Pedida de volta, a vez é devolvida, `de_novo` relê o que mudou
        e o resto entra na fila outra vez."""
        self.modelo.nova_consulta()
        if not self.modelo.disponivel_na_configuracao():
            raise revisao.Parada("local_falhou")
        while True:
            try:
                with self.modelo.vez() as concedida:
                    if not concedida:
                        raise revisao.Parada("local_ocupada")
                    self._com_a_vez = True
                    trabalho()
                return
            except DevolverAVez:
                de_novo()
            finally:
                self._com_a_vez = False


def _partes_da_pergunta(
    causa: Causa, t: acervo.Trecho, contextos: Sequence[str], tarefa: str, arquivos: Arquivos
) -> dict[str, str]:
    linhas = [*_correcao_em_resumo(causa), "## Trecho de outra petição", ""]
    linhas += [f"Elemento: {t.codigo}", "Aparece em:", *(f"- {c}" for c in contextos)]
    return {
        "instrucoes": arquivos.ler_texto(f"instrucoes/{tarefa}.md"),
        "conteudo": "\n".join([*linhas, "", t.texto, ""]),
    }


def perguntar(
    local: LLMLocal, causa: Causa, t: acervo.Trecho, contextos: Sequence[str], arquivos: Arquivos
) -> tuple[Literal["muda", "mantem", "dificil"], str]:
    """As duas perguntas, em pedidos separados, só para a medição: desde o brief 058, quem lê
    os trechos é a API."""
    rodada = revisao_fabrica.rodada_do_pedido(causa.rodada)
    assunto = f"acervo_{causa.id}"
    partes = _partes_da_pergunta(causa, t, contextos, LOCAL_TEM, arquivos)
    tem, porque = local.pedir(rodada, assunto, LOCAL_TEM, partes, RespostaTemOProblema)
    if tem is None:
        return "dificil", porque
    if tem.resposta == "preciso_ver_mais":
        return "dificil", f"a LLM local pediu para ver mais: {tem.porque}"
    partes = _partes_da_pergunta(causa, t, contextos, LOCAL_ATENDE, arquivos)
    atende, porque = local.pedir(rodada, assunto, LOCAL_ATENDE, partes, RespostaJaAtende)
    if atende is None:
        return "dificil", porque
    if atende.resposta == "preciso_ver_mais":
        return "dificil", f"a LLM local pediu para ver mais: {atende.porque}"
    if tem.resposta == "tem" and atende.resposta == "nao_atende":
        return "muda", tem.porque
    if tem.resposta == "nao_tem" and atende.resposta == "atende":
        return "mantem", atende.porque
    if tem.resposta == "tem":
        return "dificil", (
            "as respostas da LLM local não combinam: o trecho teria o problema e já atenderia "
            "à correção"
        )
    return "dificil", (
        "as respostas da LLM local não combinam: o trecho não teria o problema, mas não "
        "atenderia à correção"
    )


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


@dataclass(frozen=True)
class Escrita:
    """Brief 058: um texto novo, com os trechos de texto idêntico em que ele entraria."""

    pares: list[Par]
    novo: str
    justificativa: str
    quem: QuemRespondeu
    passam: list[Par] = field(default_factory=list)  # os que o programa já aceitou


PROPOSTA_CONFERIDA = "proposta da API, conferida depois"


def _conferida(
    e: Escrita,
    resposta: Literal["serve", "nao_serve", "sem_resposta", "barrada"],
    porque: str,
    visto: str = "",
) -> TrocaConferida:
    _, t = e.pares[0]
    return TrocaConferida(
        codigo=t.codigo,
        variante=t.variante,
        onde=[f"{p.id}:{x.parte}" for p, x in e.passam or e.pares],
        texto_antigo=t.texto,
        texto_novo=e.novo,
        quem=e.quem,
        resposta=resposta,
        porque=porque,
        visto=visto,
    )


def _julgou_todas(i: ItemTrocaConferida, novas: Sequence[citacoes.NormaLida]) -> bool:
    """Brief 059: cada norma acrescentada, uma vez só."""
    return sorted(x.norma for x in i.normas_acrescentadas) == list(range(1, len(novas) + 1))


def _com_as_normas(
    e: Escrita, i: ItemTrocaConferida, rotulos: Sequence[str], julgou: bool
) -> TrocaConferida:
    """Brief 059: uma norma que não sustenta a frase recusa a troca, mesmo que a resposta
    geral diga que ela serve; e, sem o julgamento de todas, a troca não entra."""
    visto = i.visto_em_outro_trecho.strip()
    if not julgou:
        if i.resposta == "nao_serve":
            return _conferida(e, "nao_serve", i.porque, visto)
        return _conferida(e, "sem_resposta", NORMA_SEM_JULGAMENTO, visto)
    normas = [
        NormaConferida(
            norma=rotulos[x.norma - 1], frase=x.frase, porque=x.porque, sustenta=x.sustenta
        )
        for x in sorted(i.normas_acrescentadas, key=lambda x: x.norma)
    ]
    fracas = [
        f"a norma {x.norma} não sustenta a frase “{x.frase}”: {x.porque}"
        for x in normas
        if x.sustenta == "nao"
    ]
    if not fracas:
        lida = _conferida(e, i.resposta, i.porque, visto)
    else:
        geral = [i.porque] if i.resposta == "nao_serve" else []
        lida = _conferida(e, "nao_serve", "; ".join([*geral, *fracas]), visto)
    return lida.model_copy(update={"normas": normas})


def _chave_da_troca(x: TrocaConferida) -> tuple[str, str, tuple[str, ...]]:
    return x.texto_antigo, x.texto_novo, tuple(x.onde)


def _da_recusa(x: TrocaConferida) -> str:
    if x.resposta == "sem_resposta":
        return f"a API não respondeu na conferência da troca: {x.porque}"
    return f"a API não aceitou a troca: {x.porque}"


def _da_proposta(proposta: str, porque: str) -> str:
    """A parte do pedido que diz por que o texto anterior não serviu."""
    return f"### Trecho novo recusado\n\n{proposta}\n\n### Por que foi recusado\n\n{porque}"


class _Aplicacao:
    """As camadas 1 e 2, do programa, e a 3, das duas IAs. `_PelaApi`: os casos difíceis."""

    quem: QuemRespondeu = "local"

    def __init__(
        self,
        servicos: Servicos,
        avisar: Callable[[str], None],
        controle: Controle | None = None,
    ) -> None:
        self.servicos = servicos
        self.arquivos = servicos.arquivos
        self.avisar = avisar
        self.controle = controle or Controle()
        self.local = LLMLocal(servicos, self.controle)
        self.andamento = atualizacao.Andamento()
        self.conferente = Conferente(servicos)
        self._ditos: set[str] = set()
        self._feitos = self._total = 0
        regras = ler_regras(servicos.arquivos)
        self._das_citacoes = next(
            (Causa(id=r.id, nome=r.nome, regra=r) for r in regras if r.especie != "lacuna"), None
        )
        self._ler_banco()

    def _ler_banco(self) -> None:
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
        quem: QuemRespondeu | None = None,
        esgotada: bool = False,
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
                "quem": quem or self.quem,
                "esgotada": esgotada,
            }
        )
        self.arquivos.acrescentar_linha(PROPAGACAO, linha)
        self.historico.linhas[causa.id, p.id, t.parte] = linha

    # --- camadas 1 e 2 --------------------------------------------------------

    def completo(self, p: acervo.Peticao, t: acervo.Trecho, novo: str) -> str:
        """Brief 061: o texto novo com as citações completas, como se escreve nesta petição;
        igual, onde o responsável desfez a regra."""
        regra = self._das_citacoes
        if regra is None or self.historico.visto(regra, (p.id, t.parte)):
            return novo
        completador = self.conferente.completador
        resolvido = completador.resolver(p.id, novo).texto  # brief 062
        return completador.completar(resolvido, p.normas, p.texto).texto

    def _completo_para(self, pares: Sequence[Par], novo: str) -> str:
        """Num grupo de petições, só o que vale em todas: o nome com o número, e a lei que o
        próprio texto ou a tabela diz. O resto se completa em cada uma."""
        if len(pares) == 1:
            return self.completo(*pares[0], novo)
        if self._das_citacoes is None:
            return novo
        return self.conferente.completador.completar(novo, peticao=novo).texto

    def _completar_as_citacoes(self, causa: Causa) -> int:
        """Brief 061: a regra das citações no banco inteiro. O que o programa não completou
        vai para a lista, e não vira caso difícil."""
        mudadas: set[str] = set()
        faltam: list[tuple[str, acervo.Trecho, citacao_completa.Falta]] = []
        conhecidas = {i for c in causas(self.servicos) for i in c.ids}
        for id_ in list(self.banco.peticoes):
            prontas = completas(self.banco.peticoes[id_], self.conferente.completador)
            for parte, feita in prontas.items():
                p = self.banco.peticoes[id_]
                t = p.trecho(parte)
                if t is None or self.historico.visto(causa, (id_, parte)):
                    continue
                faltam += [(id_, t, f) for f in feita.faltam]
                novo = sem_ia(causa, p, t, self.conferente.completador, prontas)
                if novo is None:
                    continue
                if motivo := self._nao_cabe(p, t, novo.texto):
                    faltam.append((id_, t, citacao_completa.Falta("trecho inteiro", "", motivo)))
                    continue
                self.trocar(causa, p, t, novo.texto, novo.camada, novo.ocorrencias, causa.nome)
                _levar_os_casos(self.historico, p, t, novo.texto, conhecidas, self.completo)
                mudadas.add(id_)
        _gravar_citacoes_a_completar(faltam, self.servicos)
        return len(mudadas)

    def _nao_cabe(self, p: acervo.Peticao, t: acervo.Trecho, novo: str) -> str:
        """O trecho completo que estragaria a petição, ou que o banco da base não aceitaria."""
        if quebra := self.conferente.quebra(t, novo):
            return quebra
        if p.origem != acervo.BASE:
            return ""
        bloqueadas = self.conferente._banco.normas.bloqueadas
        ja = len(bloqueadas(t.texto))
        fora = bloqueadas(novo)
        return f"norma fora da tabela: {'; '.join(fora)}" if len(fora) > ja else ""

    def sem_ia(self, causa: Causa) -> int:
        """As trocas de graça da causa; devolve em quantas petições."""
        if causa.das_citacoes:
            return self._completar_as_citacoes(causa)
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
                novo = sem_ia(causa, p, t, self.conferente.completador, {})
                if novo is None:
                    continue
                novo = replace(novo, texto=self.completo(p, t, novo.texto))
                if novo.texto == t.texto:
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

    def _rodada(self, causa: Causa) -> str:
        return revisao_fabrica.rodada_do_pedido(causa.rodada)

    def _contar(self, trechos: int) -> None:
        self._feitos += trechos
        self.controle.progresso(min(self._feitos, self._total), self._total)

    def _api(self) -> ApiClaude:
        api = self.servicos.api_claude
        if api is None:
            raise revisao.Parada("sem_api")
        return api

    @contextlib.contextmanager
    def _pela_api(self) -> Iterator[None]:
        """Brief 058: sem crédito ou com a API fora, o trabalho para com o que já tem gravado."""
        try:
            yield
        except ErroApi as erro:
            self.avisar(f"API: {erro}")
            raise revisao.Parada("sem_api") from None

    def _atual(self, id_: str, lido: acervo.Trecho) -> Par | None:
        """O trecho como está agora, ou None se outro trabalho mudou o texto dele."""
        p = self.banco.peticoes[id_]
        t = p.trecho(lido.parte)
        return (p, t) if t is not None and t.texto == lido.texto else None

    def com_ia(self, causa: Causa) -> None:
        """Brief 058: a API lê, a LLM local escreve, o programa e a API conferem."""
        falta = self.levantamento.falta(causa)
        for p, t, pronta in falta.prontos:
            self._levar(causa, p.id, t, pronta)
        self._contar(len(falta.prontos))
        a_escrever: list[list[Par]] = []
        for lida, pares in self._separar(causa, [*falta.respondidos, *self._ler(causa, falta)]):
            if lida.resposta == "muda" and not causa.escolhe_norma:
                a_escrever.append(pares)
                continue
            motivo = {
                "muda": f"{ESCOLHER_NORMA}. O que ela achou: {lida.porque}",
                "sem_resposta": f"{SEM_RESPOSTA}: {lida.porque}",
            }.get(lida.resposta, f"só dá para saber lendo a petição inteira: {lida.porque}")
            for p, t in pares:
                self._linha(causa, p, t, "duvida", "conteudo", motivo, quem="api")
            self._contar(len(pares))
        escritas = self._escrever_pela_local(causa, a_escrever)
        for e, lida_ in self._conferir_e_trocar(causa, escritas):
            self._deixar(causa, e.pares, _da_recusa(lida_), e.novo, e.quem)

    def _ler(
        self, causa: Causa, falta: Falta
    ) -> list[tuple[acervo.Peticao, acervo.Trecho, Triagem]]:
        """O que a API ainda não leu, em grupos."""
        respondidos = []
        for lote in _lotes(falta.grupos, self.servicos):
            for grupo, lida in zip(lote, self.triar(causa, lote), strict=True):
                respondidos += [(p, t, lida) for p, t in grupo.trechos]
        return respondidos

    def triar(self, causa: Causa, lote: Sequence[Grupo]) -> list[Triagem]:
        partes = _partes_da_triagem(causa, lote, self.servicos)
        peca = f"acervo_{causa.id}_tri_{_impressao(partes['conteudo'])}"
        api = self._api()
        numeros = list(range(1, len(lote) + 1))
        with self._pela_api():
            caminho = api.gravar_pedido(
                self._rodada(causa), peca, None, TRIAGEM, partes, RespostaTriagem
            )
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

    def _separar(
        self, causa: Causa, respondidos: Sequence[tuple[acervo.Peticao, acervo.Trecho, Triagem]]
    ) -> list[tuple[Triagem, list[Par]]]:
        """O que fica como está é registrado aqui; o resto, em grupos que têm um texto novo só
        (brief 055). O trecho que mudou enquanto isso fica para a próxima vez."""
        juntos, postos = _de_uma_vez(respondidos), set()
        grupos: list[tuple[Triagem, list[Par]]] = []
        for p, t, lida in respondidos:
            do_grupo = lida.resposta == "muda" and lida.vale_para_todas and p.origem != acervo.BASE
            chave = _exato(t)
            if do_grupo and chave in juntos:
                if chave in postos:
                    continue
                postos.add(chave)
                pares = [x for q, s in juntos[chave] if (x := self._atual(q.id, s)) is not None]
                self._contar(len(juntos[chave]) - len(pares))
                if pares:
                    grupos.append((lida, pares))
                continue
            par = self._atual(p.id, t)
            if par is not None and lida.resposta != "mantem":
                grupos.append((lida, [par]))
                continue
            if par is not None:
                self._manter(causa, *par, lida.porque, lida.quem)
            self._contar(1)
        return grupos

    def _escrever_pela_local(self, causa: Causa, grupos: Sequence[list[Par]]) -> list[Escrita]:
        """Tudo o que a causa tem para escrever, numa vez só. A resposta que já está no disco
        não pede a vez; nenhuma petição muda enquanto ela está aberta."""
        respostas: dict[int, tuple[RespostaReescrita | None, str]] = {}

        def trabalho() -> None:
            for n, pares in enumerate(grupos):
                if n not in respostas:
                    respostas[n] = self._pedir_a_local(causa, pares)
                    escritos = self._feitos + sum(len(grupos[k]) for k in respostas)
                    self.controle.progresso(min(escritos, self._total), self._total)

        try:
            trabalho()
        except FaltaAVez:
            faltam = len(grupos) - len(respostas)
            self.avisar(
                f"{causa.id}: {faltam} trecho(s) para a LLM local escrever; esperando a vez"
            )
            self.local.com_a_vez(
                trabalho,
                lambda: self.avisar(
                    "LLM local: outro projeto pediu a vez; o que falta volta à fila"
                ),
            )
        escritas = []
        for n, pares in enumerate(grupos):
            resposta, porque = respostas[n]
            if resposta is None:
                self._deixar(causa, pares, porque, "", "local")
                continue
            novo = self._completo_para(pares, resposta.trecho_novo.strip("\n"))
            if novo == pares[0][1].texto:
                porque = f"a LLM local não achou o que mudar no trecho: {resposta.justificativa}"
                self._deixar(causa, pares, porque, "", "local")
                continue
            escrita = Escrita(pares, novo, resposta.justificativa, "local")
            passam, motivo, proposta = self._passam(causa, escrita)
            if passam:
                escritas.append(replace(escrita, passam=passam))
                continue
            self._gravar_conferencia(causa, [_conferida(escrita, "barrada", motivo)])
            self._deixar(causa, pares, motivo, proposta, "local")
        return escritas

    def _pedir_a_local(
        self, causa: Causa, pares: Sequence[Par]
    ) -> tuple[RespostaReescrita | None, str]:
        p, t = pares[0]
        normas = self.levantamento.normas.em_markdown(causa, [q for q, _ in pares])
        inteira = elementos.sem_marcadores(p.texto).strip()
        partes = {
            "instrucoes": self.arquivos.ler_texto(f"instrucoes/{LOCAL_REESCREVER}.md"),
            "estrutura": _cartao(t.codigo, self.arquivos),
            "ficha": _ficha(p, self.arquivos),
            "conteudo": "\n".join(
                [
                    *_correcao_em_resumo(causa.com_o_aprovado),
                    *normas,
                    *("## Trecho a reescrever", "", t.texto, ""),
                    *("## Petição inteira", "", inteira, ""),
                ]
            ),
        }
        return self.local.pedir(
            self._rodada(causa),
            f"acervo_{causa.id}",
            LOCAL_REESCREVER,
            partes,
            RespostaReescrita,
            lambda r: bool(r.trecho_novo.strip()),
        )

    def _passam(self, causa: Causa, e: Escrita) -> tuple[list[Par], str, str]:
        """Os trechos em que o programa aceita o texto novo; se nenhum, o porquê e a proposta
        que o responsável ainda pode aceitar."""
        duros = [self._achados(causa, p, t, e.novo, e.quem) for p, t in e.pares]
        servem = [par for par, dela in zip(e.pares, duros, strict=True) if not dela]
        if not servem:
            return [], "; ".join(duros[0]), ""
        leves = [self._alem(causa, p, t, e.novo, e.quem) for p, t in servem]
        passam = [par for par, dela in zip(servem, leves, strict=True) if not dela]
        return passam, "" if passam else "; ".join(leves[0]), e.novo

    # A conferência da API ------------------------------------------------------

    def _conferir_e_trocar(
        self, causa: Causa, escritas: Sequence[Escrita]
    ) -> list[tuple[Escrita, TrocaConferida]]:
        """Só entra na petição o texto que a API aceitou; devolve os que ela não aceitou. O
        que já foi conferido não é pago de novo."""
        gravadas = [
            g
            for g in self.arquivos.ler_linhas(CONFERENCIAS, ConferenciaDeTrocas)
            if g.causa == causa.id
        ]
        normas = self.levantamento.normas
        # Brief 059: a aceita antes sem o julgamento das normas acrescentadas não vale mais.
        ja = {
            _chave_da_troca(x): x
            for g in gravadas
            for x in g.trocas
            if x.resposta == "nao_serve"
            or x.resposta == "serve"
            and len(x.normas) == len(normas.acrescentadas(x.texto_antigo, x.texto_novo))
        }
        recusadas, pendentes = [], []

        def resolver(e: Escrita, lida: TrocaConferida) -> None:
            if lida.resposta == "serve":
                self._aplicar(causa, e)
            else:
                recusadas.append((e, lida))

        for e in escritas:
            decidida = ja.get(_chave_da_troca(_conferida(e, "sem_resposta", "")))
            if decidida is None:
                pendentes.append(e)
            else:
                resolver(e, decidida)
        tamanho = self.servicos.config.geral.acervo.trocas_por_conferencia
        for lote in itertools.batched(pendentes, tamanho):
            for e, lida in zip(lote, self._conferir(causa, lote, gravadas), strict=True):
                resolver(e, lida)
        return recusadas

    def _conferir(
        self, causa: Causa, lote: Sequence[Escrita], gravadas: Sequence[ConferenciaDeTrocas]
    ) -> list[TrocaConferida]:
        """Um pedido, gravado inteiro antes de qualquer troca."""
        normas = self.levantamento.normas
        linhas = _cabeca_da_conferencia(causa, normas)
        quantas = self.servicos.config.geral.acervo.peticoes_por_confirmacao
        for n, e in enumerate(lote, start=1):
            amostra = _amostra(e.passam, quantas)
            linhas += _troca_do_pedido(n, e.passam, e.novo, amostra, normas, self.arquivos)
        novas = [normas.acrescentadas(e.pares[0][1].texto, e.novo) for e in lote]  # brief 059
        partes = {
            "instrucoes": self.arquivos.ler_texto(INSTRUCAO_CONFERENCIA),
            "conteudo": "\n".join(linhas),
        }
        peca = f"acervo_{causa.id}_conf_{_impressao(partes['conteudo'])}"
        # O mesmo grupo que já ficou sem resposta é um pedido novo, com outro nome.
        chaves = {_chave_da_troca(_conferida(e, "sem_resposta", "")) for e in lote}
        vez = 1 + sum({_chave_da_troca(x) for x in g.trocas} == chaves for g in gravadas)
        api, numeros = self._api(), list(range(1, len(lote) + 1))
        with self._pela_api():
            caminho = api.gravar_pedido(
                self._rodada(causa), peca, vez, CONFERENCIA, partes, RespostaConferencia
            )
            resposta, porque = _pedir(
                api,
                self.arquivos,
                caminho,
                RespostaConferencia,
                lambda r: (
                    sorted(i.numero for i in r.trocas_conferidas) == numeros
                    and all(_julgou_todas(i, novas[i.numero - 1]) for i in r.trocas_conferidas)
                ),
            )
        itens = resposta.trocas_conferidas if resposta is not None else []
        feitas = []
        for n, (e, dela_) in enumerate(zip(lote, novas, strict=True), start=1):
            dela = [i for i in itens if i.numero == n]
            if len(dela) == 1:
                rotulos = [normas.rotulo(x) for x in dela_]
                feitas.append(_com_as_normas(e, dela[0], rotulos, _julgou_todas(dela[0], dela_)))
            else:
                feitas.append(_conferida(e, "sem_resposta", porque or SEM_RESPOSTA))
        self._gravar_conferencia(causa, feitas)
        return feitas

    def _gravar_conferencia(self, causa: Causa, trocas: list[TrocaConferida]) -> None:
        linha = ConferenciaDeTrocas(causa=causa.id, trocas=trocas, quando=self.servicos.relogio())
        self.arquivos.acrescentar_linha(CONFERENCIAS, linha)

    # O que se decidiu ----------------------------------------------------------

    def _uma_para_todas(
        self,
        causa: Causa,
        pares: Sequence[Par],
        situacao: str,
        novo: str,
        motivo: str,
        quem: QuemRespondeu,
        esgotada: bool = False,
    ) -> None:
        """Brief 055: a decisão sobre o texto idêntico de várias petições, gravada antes da
        primeira troca: depois de uma queda, e para a petição que entrar no banco mais tarde,
        nada é pedido de novo."""
        _, t = pares[0]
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
                "quem": quem,
                "conferida": True,
                "esgotada": esgotada,
            }
        )
        self.arquivos.acrescentar_linha(REESCRITAS, decidida)
        for p, t in pares:
            self._levar(causa, p.id, t, decidida)
        self._contar(len(pares))

    def _aplicar(self, causa: Causa, e: Escrita) -> None:
        """A troca que a API aceitou."""
        if len(e.pares) > 1:
            self._uma_para_todas(causa, e.pares, "confirmada", e.novo, e.justificativa, e.quem)
            return
        [(p, t)] = e.pares
        par = self._atual(p.id, t)
        if par is not None:
            # A petição pode ter mudado desde a primeira conferência do programa.
            achados = self._achados(causa, *par, e.novo, e.quem)
            if achados:
                self._linha(causa, *par, "duvida", "conteudo", "; ".join(achados), quem=e.quem)
            else:
                self._trocar_pela_ia(causa, *par, e.novo, e.justificativa, e.quem)
        self._contar(1)

    def _deixar(
        self,
        causa: Causa,
        pares: Sequence[Par],
        motivo: str,
        proposta: str,
        quem: QuemRespondeu,
        esgotada: bool = False,
    ) -> None:
        """O trecho não muda, e o caso é do responsável."""
        if len(pares) > 1:
            self._uma_para_todas(causa, pares, "duvida", proposta, motivo, quem, esgotada)
            return
        [(p, t)] = pares
        par = self._atual(p.id, t)
        if par is not None:
            self._linha(causa, *par, "duvida", "conteudo", motivo, proposta, quem, esgotada)
        self._contar(1)

    def _levar(
        self,
        causa: Causa,
        id_: str,
        lido: acervo.Trecho,
        decidida: ReescritaUnica,
    ) -> None:
        """A decisão do grupo numa das petições, depois da conferência do programa nela."""
        par = self._atual(id_, lido)
        if par is None:
            return
        p, t = par
        quem = decidida.quem
        novo, motivo = decidida.texto_novo, decidida.motivo
        if decidida.situacao == "mantida":
            self._linha(causa, p, t, "mantido", "conteudo", motivo, quem=quem)
            return
        achados = self._achados(causa, p, t, novo, quem) if novo else []
        if achados:
            motivo, novo = "; ".join(achados), ""
        elif decidida.situacao == "confirmada":
            alem = self._alem(causa, p, t, novo, quem)
            if not alem:
                self._trocar_pela_ia(causa, p, t, novo, motivo, quem)
                return
            motivo = "; ".join(alem)
        esgotada = decidida.esgotada
        self._linha(causa, p, t, "duvida", "conteudo", motivo, novo, quem, esgotada)

    def _manter(
        self, causa: Causa, p: acervo.Peticao, t: acervo.Trecho, porque: str, quem: QuemRespondeu
    ) -> None:
        if p.origem != acervo.BASE:
            self._linha(causa, p, t, "mantido", "conteudo", porque, quem=quem)
            return
        alvo = _alvo(p, t, self.servicos)
        if alvo is not None:
            feita = atualizacao.registrar_olhado(
                causa.id, alvo, "mantido", porque, "", None, self.servicos, self.andamento
            )
            self._no_modelo(causa, p, t, feita)

    def _no_modelo(
        self, causa: Causa, p: acervo.Peticao, t: acervo.Trecho, feita: AtualizacaoTrecho
    ) -> None:
        """O que se decidiu numa petição-modelo."""
        self.historico.olhados[causa.id, p.id, t.parte] = feita
        self._fechar(causa, p, t)
        self.avisar(
            f"{feita.rodada} {feita.caso}, trecho {t.codigo}: {feita.situacao} ({causa.id})"
        )

    def _fechar(self, causa: Causa, p: acervo.Peticao, t: acervo.Trecho) -> None:
        """O caso difícil que a API resolveu sai da lista."""
        aberta = self.historico.linha(causa, (p.id, t.parte))
        if aberta is not None and aberta.situacao == "duvida":
            self._linha(causa, p, t, "respondida", aberta.camada, "api", quem="api")

    def _trocar_no_modelo(
        self,
        causa: Causa,
        p: acervo.Peticao,
        t: acervo.Trecho,
        novo: str,
        motivo: str,
        quem: QuemRespondeu,
    ) -> None:
        """A troca já conferida, gravada como versão nova da petição-modelo."""
        origem, alvo = _origem(causa, t), _alvo(p, t, self.servicos)
        if alvo is None:
            return
        ditos = len(self.andamento.avisos)
        trocada = atualizacao.trocar_no_modelo(origem, alvo, novo, self.servicos, quem)
        feita = atualizacao.gravar_no_modelo(
            origem, alvo, trocada, motivo, self.servicos, self.andamento
        )
        self.banco.reler_da_base(p.id)
        self._no_modelo(causa, p, t, feita)
        for aviso in self.andamento.avisos[ditos:]:
            self.avisar(aviso)

    def _achados(
        self, causa: Causa, p: acervo.Peticao, t: acervo.Trecho, novo: str, quem: QuemRespondeu
    ) -> list[str]:
        """O que o programa acha no trecho que a IA escreveu. O da API para uma petição-modelo
        segue só as regras dos modelos, que aceitam campo novo entre colchetes. Brief 061: as
        citações são completadas antes; a que ainda faltar recusa o texto."""
        novo = self.completo(p, t, novo)
        do_modelo = p.origem == acervo.BASE and quem == "api"
        achados = [] if do_modelo else self.conferente.achados(causa, p, t, novo)
        achados += self.conferente.incompletas(t.texto, novo)
        classificada = causa.classificada
        if (
            classificada is not None
            and classificada.tipo == "regra_do_programa"
            and _violado(causa, acervo.Trecho(t.parte, t.codigo, t.variante, novo))
        ):
            achados.append(f"o trecho continua contra a regra: {classificada.texto}")
        if p.origem == acervo.BASE and novo.strip():
            alvo = _alvo(p, t, self.servicos)
            if alvo is not None:
                origem = _origem(causa, t)
                trocada = atualizacao.trocar_no_modelo(origem, alvo, novo, self.servicos)
                achados += [a for a in trocada.achados if a not in achados]
        return achados

    def _alem(
        self, causa: Causa, p: acervo.Peticao, t: acervo.Trecho, novo: str, quem: QuemRespondeu
    ) -> list[str]:
        """O que só se exige da LLM local; a proposta ainda pode ser aceita pelo responsável."""
        if quem == "api":
            return []
        return self.conferente.alem_do_pedido(causa, p, t.texto, novo)

    def _trocar_pela_ia(
        self,
        causa: Causa,
        p: acervo.Peticao,
        t: acervo.Trecho,
        novo: str,
        motivo: str,
        quem: QuemRespondeu,
    ) -> None:
        novo = self.completo(p, t, novo)
        if p.origem == acervo.BASE:
            self._trocar_no_modelo(causa, p, t, novo, motivo, quem)
            return
        self.trocar(causa, p, t, novo, "conteudo", 1, motivo)
        self._fechar(causa, p, t)

    # --- tudo -----------------------------------------------------------------

    def tudo(self, so_de_graca: bool) -> None:
        lista = causas(self.servicos)
        for causa in lista:
            quantas = self.sem_ia(causa)
            if quantas:
                self.avisar(f"{causa.id}: {quantas} petição(ões) mudada(s) sem IA")
        if so_de_graca:
            return
        self._ler_banco()  # o que as trocas de graça gravaram
        self._levar_pela_ia(lista)

    def _levar_pela_ia(self, lista: Sequence[Causa]) -> None:
        """A camada 3 de cada causa, na ordem. A parada diz quantos trechos faltam; aplicar de
        novo continua dali."""
        self._feitos = 0
        self._total = sum(self.levantamento.falta(c).trechos for c in lista)
        if not self._total:
            return
        self._contar(0)
        try:
            for causa in lista:
                self.com_ia(causa)
        except revisao.Parada as parada:
            if self.local.modelo.recusa:
                self.avisar(f"LLM local: {self.local.modelo.recusa}")
            resto = max(1, self._total - self._feitos)
            raise revisao.Parada(parada.situacao, resto) from None


class _PelaApi(_Aplicacao):
    """Brief 057, seção 4: os casos difíceis que o responsável mandou para a API. Brief 058:
    ela confere o que já tinha escrito, escreve o que faltar e confere de novo."""

    quem: QuemRespondeu = "api"

    def levar(self, falta: Falta) -> None:
        causa = falta.causa
        for p, t, pronta in falta.prontos:
            self._levar(causa, p.id, t, pronta)
        self._contar(len(falta.prontos))
        a_escrever = self._conferir_propostas(causa, falta)
        lidos = [*falta.respondidos, *self._ler(causa, falta)]
        for _, pares in self._separar(causa, lidos):
            p, t = pares[0]
            antes = self.historico.linha(causa, (p.id, t.parte))
            recusada = antes is not None and antes.camada == "conteudo" and antes.proposta
            motivo = _da_proposta(antes.proposta, antes.motivo) if antes and recusada else ""
            a_escrever.append((pares, motivo))
        tamanho = self.servicos.config.geral.acervo.trocas_por_conferencia
        for lote in itertools.batched(a_escrever, tamanho):
            escritas = [e for pares, motivo in lote if (e := self._escrever(causa, pares, motivo))]
            for e, lida in self._conferir_e_trocar(causa, escritas):
                resolvida = lida.resposta == "nao_serve"
                self._deixar(causa, e.pares, _da_recusa(lida), e.novo, "api", resolvida)

    def _conferir_propostas(self, causa: Causa, falta: Falta) -> list[tuple[list[Par], str]]:
        """Brief 058, seção 5: a conferência do que a API já tinha escrito. Devolve o que não
        serviu, para escrever de novo, com o porquê."""
        triagens = _triagens(self.arquivos)
        grupos: dict[tuple[object, ...], tuple[str, list[Par]]] = {}
        for p, t, proposta in falta.propostas:
            lida = triagens.get((causa.id, _chave(t), p.contexto))
            juntos = lida is not None and lida.resposta == "muda" and lida.vale_para_todas
            chave: tuple[object, ...] = (p.id, t.parte)
            if juntos and p.origem != acervo.BASE:
                chave = (_exato(t), proposta)
            grupos.setdefault(chave, (proposta, []))[1].append((p, t))
        de_novo, escritas = [], []
        for proposta, pares in grupos.values():
            novo = self._completo_para(pares, proposta.strip("\n"))
            e = Escrita(pares, novo, PROPOSTA_CONFERIDA, "api")
            passam, motivo, _ = self._passam(causa, e)
            if passam:
                escritas.append(replace(e, passam=passam))
            else:
                de_novo.append((pares, _da_proposta(proposta, motivo)))
        for e, lida_ in self._conferir_e_trocar(causa, escritas):
            if lida_.resposta == "nao_serve":
                de_novo.append((e.pares, _da_proposta(e.novo, lida_.porque)))
            else:
                self._deixar(causa, e.pares, _da_recusa(lida_), e.novo, "api")
        return de_novo

    def _escrever(self, causa: Causa, pares: list[Par], recusa: str) -> Escrita | None:
        """Até dois pedidos: o segundo leva o que o programa achou no primeiro. None se não há
        texto novo a conferir."""
        api = self._api()
        partes = self._partes_de_escrever(causa, pares)
        motivos = [recusa] if recusa else []
        for vez in range(1, atualizacao.PEDIDOS_AO_AGENTE + 1):
            if motivos:
                partes["motivo"] = "\n\n".join(motivos)
            # O nome sai do pedido inteiro: a resposta a outro pedido nunca é usada neste.
            peca = f"acervo_{causa.id}_esc_{_impressao('\n'.join(partes.values()))}"
            with self._pela_api():
                caminho = api.gravar_pedido(
                    self._rodada(causa), peca, vez, atualizacao.TAREFA, partes, RespostaAtualizacao
                )
                resposta, porque = atualizacao._pedir(api, self.arquivos, caminho)
            if resposta is None:
                self._deixar(causa, pares, porque, "", "api", True)
                return None
            novo = self._completo_para(pares, resposta.trecho_novo.strip("\n"))
            if resposta.decisao == "mantem" or novo == pares[0][1].texto:
                self._fica(causa, pares, resposta.justificativa)
                return None
            escrita = Escrita(pares, novo, resposta.justificativa, "api")
            passam, motivo, _ = self._passam(causa, escrita)
            if passam:
                return replace(escrita, passam=passam)
            motivos = [*([recusa] if recusa else []), f"O programa achou no trecho novo:\n{motivo}"]
        self._deixar(causa, pares, motivo, "", "api", True)
        return None

    def _fica(self, causa: Causa, pares: Sequence[Par], porque: str) -> None:
        """A API leu a petição inteira e não mudou o trecho."""
        if len(pares) > 1:
            self._uma_para_todas(causa, pares, "mantida", "", porque, "api")
            return
        par = self._atual(pares[0][0].id, pares[0][1])
        if par is not None:
            self._manter(causa, *par, porque, "api")
        self._contar(1)

    def _partes_de_escrever(self, causa: Causa, pares: Sequence[Par]) -> dict[str, str]:
        p, t = pares[0]
        normas = self.levantamento.normas.em_markdown(causa, [q for q, _ in pares])
        if p.origem == acervo.BASE:
            alvo = _alvo(p, t, self.servicos)
            assert alvo is not None  # o trecho é o atual: `_separar` e `_conferir_propostas`
            return atualizacao.partes_do_pedido(_origem(causa, t), alvo, self.servicos, normas)
        aparece: list[str] = []
        if len(pares) > 1:
            contextos = [f"- {contexto}" for contexto in _contextos(pares)]
            aparece = ["## Petições em que este mesmo trecho aparece", "", *contextos, ""]
        qual = " (uma delas)" if aparece else ""
        corpo = [
            *_cabeca_do_pedido(causa, t.codigo, self.servicos),
            *normas,
            *("## Trecho atual", "", t.texto, ""),
            *aparece,
            *(f"## Petição inteira{qual}", "", elementos.sem_marcadores(p.texto).strip(), ""),
        ]
        return {
            "instrucoes": self.arquivos.ler_texto(atualizacao.INSTRUCAO),
            "estrutura": _cartao(t.codigo, self.arquivos),
            "ficha": p.ficha,
            "conteudo": "\n".join(corpo),
        }


def propagar(
    servicos: Servicos,
    avisar: Callable[[str], None] = lambda linha: None,
    so_de_graca: bool = False,
    controle: Controle | None = None,
) -> atualizacao.Andamento:
    """Leva ao banco inteiro o que falta de cada causa. `so_de_graca`: só as camadas 1 e 2,
    sem nenhuma IA (o botão "Levar ao banco o que já foi decidido")."""
    acertar_normas(servicos, avisar)  # brief 056: antes de conferir qualquer troca
    aplicacao = _Aplicacao(servicos, avisar, controle)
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
    todas = atualizacao.todas_as_origens(arquivos)
    versoes = {
        (o.trecho_antigo, o.rodada, o.caso): o for o in todas if o.origem == "versao_correta"
    }
    # Brief 061: a regra de forma por cima dá outro nome ao trecho, e a decisão desfeita depois
    # é a desse nome.
    formas = {
        (o.trecho_antigo, o.rodada, o.caso): o.trecho_novo
        for o in todas
        if o.origem == "troca_de_forma"
    }

    def vale(trecho: str, rodada: str, caso: str) -> bool:
        vistos: set[str] = set()
        while trecho and trecho not in vistos:
            ultima = ultimas.get((trecho, rodada, caso))
            if ultima is None or ultima.evento != "aprovado_pelo_responsavel":
                return False  # a versão correta foi desfeita ou trocada por outra
            vistos.add(trecho)
            trecho = formas.get((trecho, rodada, caso), "")
        return True

    lista: list[tuple[str, str]] = []
    for onde, e in ultimas.items():
        # Com versão, o evento é o da petição inteira; os da fábrica vêm a seguir.
        if e.evento != "reprovado_pelo_responsavel" or e.versao is not None:
            continue
        if revisao_fabrica.da_fabrica(e.rodada):
            continue
        v = versoes.get(onde)
        if v is not None:
            if not vale(v.trecho_novo, *onde[1:]):
                continue
            lista.append((e.item or v.causa, v.texto_novo))
        lista.append((e.item or e.exemplo, e.motivo))
    for trecho, e in revisao_fabrica._ultimas(arquivos).items():
        do_bloco = revisao_fabrica.especie_do_trecho(trecho) == "bloco"
        if e.evento != "reprovado_pelo_responsavel" or not do_bloco:
            continue
        modelo = banco.exemplo(e.novo_exemplo) if e.novo_exemplo else None
        textos = [e.motivo, modelo.texto if modelo is not None else "", e.versao_escrita]
        lista += [(e.item or e.novo_exemplo or trecho, x) for x in textos]
    linhas = {(x.causa, x.peticao, x.parte): x for x in arquivos.ler_linhas(PROPAGACAO, Propagacao)}
    respostas = [x for x in linhas.values() if (x.situacao, x.motivo) == ("respondida", "texto")]
    if respostas:
        feitas = Historico(arquivos).feitas
        for x in respostas:
            delas = [f for f in feitas.get((x.peticao, x.parte), []) if f.causa == x.causa]
            if not delas or delas[-1].acao != "desfazer":
                lista.append((x.causa, x.proposta))
    # Brief 059: as normas que ele escreveu no texto de um guardrail aprovado.
    for id_, normas in guardrails.normas_do_responsavel(servicos).items():
        lista += [(id_, n) for n in normas]
    return [(id_, texto) for id_, texto in lista if texto.strip()]


def _proibidas_do_motivo(servicos: Servicos) -> dict[str, list[str]]:
    """Motivo → as normas que a leitura da correção disse que ele manda não usar."""
    arquivos = servicos.arquivos
    lidas = [(r.motivo, r.classificada) for r in arquivos.ler_linhas(REPROVACOES, Reprovacao)]
    lidas += [(c.motivo, c.classificada) for c in revisao.ler_correcoes(arquivos)]
    return {
        motivo.strip(): classificada.normas_proibidas
        for motivo, classificada in lidas
        if classificada is not None and classificada.normas_proibidas
    }


def acertar_normas(servicos: Servicos, avisar: Callable[[str], None] = lambda linha: None) -> None:
    """Põe `normas_do_responsavel.jsonl` de acordo com o que ele escreveu e ainda vale: uma
    linha para cada norma que entra e para cada uma que sai. O link é achado aqui; sem ele, a
    norma entra do mesmo modo. Repetir não grava nada."""
    arquivos = servicos.arquivos
    tabela = citacoes.normas(arquivos).tabela
    lotes = acervo.NormasDosLotes(servicos)
    usadas: dict[tuple[str, citacoes.Chave], citacoes.NormaLida] = {}
    proibidas = _proibidas_do_motivo(servicos)
    for id_, texto in _escritos_do_responsavel(servicos):
        fora = [n for escrita in proibidas.get(texto.strip(), []) for n in lotes.lidas(escrita)]
        for n in lotes.lidas(texto):
            if any(_proibe(f, n) for f in fora):  # brief 057: "não use a Lei X"
                continue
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
    if id_ == CONSERTO.id:
        return CONSERTO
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
    if id_ == CONSERTO.id:  # os trechos dependem um do outro: `parte` não conta
        return _voltar_o_conserto(servicos, acao, peticao)
    causa = _causa(id_, servicos)
    banco, historico = acervo.ler(servicos), Historico(servicos.arquivos)
    completador = citacao_completa.ler(servicos.arquivos)
    if causa.das_citacoes:
        historico.situar(banco.peticoes.values())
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
        volta = ultima.antigo
        por_cima = pilha[-1:] != [ultima] if acao == "desfazer" else t.texto != ultima.novo
        antes = historico.antes_das_citacoes(onde, t.texto)
        if acao == "desfazer" and pilha[-2:-1] == [ultima] and antes == ultima.novo != t.texto:
            # Brief 061: por cima só está a regra das citações; ela continua valendo.
            por_cima = False
            volta = completador.completar(volta, p.normas, p.texto).texto
        elif t.texto != ultima.novo:
            por_cima = True
        if por_cima:
            nao.append((p.id, OUTRA_DEPOIS))
            continue
        banco.trocar(
            p,
            t,
            volta,
            causa.id,
            _camada(historico, causa, onde),
            acao=acao,
            ocorrencias=ultima.ocorrencias,
            justificativa=f"{acao} {causa.id}, a pedido do responsável",
            restaura=ultima.trecho_antigo or None,
        )
        if causa.das_citacoes:
            _levar_os_casos(historico, p, t, volta, None, lambda _p, _t, proposta: proposta)
        mudadas[p.id] = None
    acertar_normas(servicos)  # brief 056: a resposta desfeita leva as normas dela
    return Volta(list(mudadas), nao)


def _voltar_o_conserto(
    servicos: Servicos, acao: Literal["desfazer", "refazer"], peticao: str | None
) -> Volta:
    """Brief 062: o conserto volta com a petição inteira, com a ficha, ou não volta. Se outra
    correção mexeu depois num dos trechos, tudo fica como está."""
    banco, historico = acervo.ler(servicos), Historico(servicos.arquivos)
    completador = citacao_completa.ler(servicos.arquivos)
    fora = dict(banco.fora)
    por_peticao: dict[str, list[int]] = {}
    for id_, parte in sorted(historico.feitas):
        ultima = historico.ultima_da(CONSERTO, (id_, parte))
        if peticao in (None, id_) and ultima is not None:
            por_peticao.setdefault(id_, [])
            if (ultima.acao == "desfazer") == (acao == "refazer"):
                por_peticao[id_].append(parte)
    mudadas: list[str] = []
    nao: list[tuple[str, str]] = []
    for id_, partes in por_peticao.items():
        if not partes:
            continue
        p = banco.peticoes.get(id_)
        if p is None:
            nao.append((id_, fora.get(id_, "a petição não está mais no banco")))
            continue
        novos: dict[int, str] = {}
        ficha = None
        for parte in partes:
            volta = _volta_do_conserto(historico, completador, p, parte, acao)
            if volta is None:
                nao.append((id_, OUTRA_DEPOIS))
                break
            if parte == FICHA:
                ficha = CamposDaFicha.model_validate_json(volta)
            else:
                novos[parte] = volta
        else:
            dito = f"{acao} {CONSERTO.id}, a pedido do responsável"
            banco.trocar_juntas(
                p,
                novos,
                ficha,
                CONSERTO.id,
                f"{acao} {servicos.relogio().isoformat()}",
                acao=acao,
                justificativas=dict.fromkeys(partes, dito),
            )
            mover_os_casos(historico, p, novos)
            mudadas.append(id_)
    acertar_normas(servicos)
    return Volta(mudadas, nao)


def _volta_do_conserto(
    historico: Historico,
    completador: citacao_completa.Completador,
    p: acervo.Peticao,
    parte: int,
    acao: Literal["desfazer", "refazer"],
) -> str | None:
    """O texto a que a parte volta; None se outra correção mexeu nela depois."""
    trecho = p.trecho(parte)
    if parte == FICHA:
        atual = acervo.campos_da_ficha(p.ficha_inteira).model_dump_json()
    elif trecho is not None:
        atual = trecho.texto
    else:
        return None
    if acao == "refazer":
        ultima = historico.ultima_da(CONSERTO, (p.id, parte))
        return ultima.antigo if ultima is not None and ultima.novo == atual else None
    do_conserto = historico.do_conserto((p.id, parte))
    if not do_conserto or do_conserto[-1].novo != atual:
        return None
    volta = do_conserto[0].antigo
    if any(f.causa != CONSERTO.id for f in do_conserto):  # brief 061: a regra continua valendo
        volta = completador.resolver(p.id, volta).texto
        volta = completador.completar(volta, p.normas, p.texto).texto
    return volta


def mover_os_casos(historico: Historico, p: acervo.Peticao, novos: Mapping[int, str]) -> None:
    """Brief 062: o caso difícil de um trecho consertado continua aberto, com o texto novo e sem
    a proposta, que foi escrita sobre o antigo e apagaria o conserto. No desfazer, ele volta
    com a proposta que tinha."""
    abertos = [
        x
        for (_, id_, parte), x in historico.linhas.items()
        if id_ == p.id and parte in novos and x.situacao == "duvida"
    ]
    if not abertos:
        return
    lidas = historico.arquivos.ler_linhas(PROPAGACAO, Propagacao)
    for x in abertos:
        t = p.trecho(x.parte)
        if t is None or x.texto != t.texto or historico.resolvida(x):
            continue
        novo = novos[x.parte]
        do_texto = [
            y.proposta
            for y in lidas
            if (y.causa, y.peticao, y.parte, y.texto) == (x.causa, x.peticao, x.parte, novo)
        ]
        proposta = do_texto[-1] if do_texto else ""
        linha = x.model_copy(update={"texto": novo, "proposta": proposta})
        historico.arquivos.acrescentar_linha(PROPAGACAO, linha)
        historico.linhas[x.causa, x.peticao, x.parte] = linha


def _levar_os_casos(
    historico: Historico,
    p: acervo.Peticao,
    t: acervo.Trecho,
    novo: str,
    conhecidas: Collection[str] | None,
    completo: Callable[[acervo.Peticao, acervo.Trecho, str], str],
) -> None:
    """Brief 061: o caso difícil do trecho em que só as citações mudaram continua aberto, com
    o texto novo. Sem isto, a resposta do responsável diria que outra correção mexeu nele."""
    for (causa, id_, parte), x in list(historico.linhas.items()):
        aberta = x.situacao == "duvida" and x.texto == t.texto and not historico.resolvida(x)
        if (id_, parte) != (p.id, t.parte) or not aberta:
            continue
        if conhecidas is not None and causa not in conhecidas:
            continue
        proposta = completo(p, t, x.proposta) if x.proposta else ""
        linha = x.model_copy(update={"texto": novo, "proposta": proposta})
        historico.arquivos.acrescentar_linha(PROPAGACAO, linha)
        historico.linhas[causa, id_, parte] = linha


def _gravar_citacoes_a_completar(
    faltam: Sequence[tuple[str, acervo.Trecho, citacao_completa.Falta]], servicos: Servicos
) -> None:
    """A lista do que a regra não completou, refeita a cada vez que ela passa; a anterior fica
    em `.historico/`."""
    linhas = [
        "# Citações a completar",
        "",
        f"{len(faltam)} citação(ões) sem o número da lei, ou sem a lei, que o programa não "
        "completou porque não há uma resposta só. Nada aqui precisa ser respondido.",
        "",
    ]
    for id_, dela in itertools.groupby(faltam, key=lambda x: x[0]):
        linhas += [f"## {id_}", ""]
        for _, t, f in dela:
            linhas.append(f"- trecho {t.parte} ({t.codigo}), “{f.trecho}”: {f.motivo}")
            linhas += [f"  - Frase: {f.frase}"] if f.frase else []
        linhas.append("")
    texto = "\n".join(linhas)
    if faltam or servicos.arquivos.existe(CITACOES_A_COMPLETAR):
        revisao._regravar(servicos.arquivos.raiz / CITACOES_A_COMPLETAR, texto, servicos.relogio())


def citacoes_a_completar(arquivos: Arquivos) -> int:
    """Quantas a regra deixou na lista, da última vez que passou."""
    if not arquivos.existe(CITACOES_A_COMPLETAR):
        return 0
    texto = arquivos.ler_texto(CITACOES_A_COMPLETAR)
    return sum(linha.startswith("- trecho ") for linha in texto.split("\n"))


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
    for causa in [*causas(servicos), CONSERTO]:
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
        if onde[1] == FICHA:
            antes, depois = _fichas_lado_a_lado(antes, depois)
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
        linha = historico.linhas.get((id_, peticao, parte))
        if linha is not None:
            if linha.situacao != "respondida":  # brief 057: o caso difícil mais novo que o olhado
                continue
            itens = [i for i in itens if (i.peticao, i.parte) != (peticao, parte)]
        p = banco.peticoes.get(peticao)
        t = p.trecho(parte) if p is not None else None
        situacao = "duvida" if a.situacao == "a_revisar" else "mantida"
        motivo = a.motivo or a.justificativa
        itens.append(Item(peticao, parte, situacao, "conteudo", t.texto if t else "", "", motivo))
    return sorted(itens, key=lambda i: (i.peticao, i.parte))


def _fichas_lado_a_lado(antiga: str, nova: str) -> tuple[str, str]:
    """Só os campos que mudaram e, nas listas, só as linhas."""
    antes, depois = json.loads(antiga), json.loads(nova)
    lados: tuple[list[str], list[str]] = [], []
    for campo in antes:
        if antes[campo] == depois[campo]:
            continue
        nome = campo.replace("_", " ")
        for lado, este, outro in zip(
            lados, (antes, depois), (depois[campo], antes[campo]), strict=True
        ):
            valor = este[campo]
            if isinstance(valor, list):
                valor = "\n".join(f"- {x}" for x in valor if x not in outro) or "(nada)"
                lado.append(f"{nome}:\n{valor}")
            else:
                lado.append(f"{nome}: {valor}")
    return "\n\n".join(lados[0]), "\n\n".join(lados[1])


# ---------------------------------------------------------------------------
# Os casos difíceis (até o brief 057, "dúvidas")
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Duvida:
    """Um caso difícil: vale para todos os trechos de texto igual."""

    id: str
    causa: str
    nome: str
    texto: str
    proposta: str
    motivo: str
    onde: list[Onde]
    vai_a_api: bool = True  # brief 057


def _vai_a_api(causa: Causa | None, x: Propagacao) -> bool:
    """A regra de forma não tem correção para a API ler; e o trecho que ela já escreveu,
    conferiu e não resolveu teria a mesma resposta (brief 058)."""
    return causa is not None and causa.regra is None and not x.esgotada


def duvidas(servicos: Servicos) -> list[Duvida]:
    """Os que esperam o responsável. São opcionais: não contam em "a revisar"."""
    historico = Historico(servicos.arquivos)
    gravadas = set(historico.linhas)
    banco = acervo.Acervo(servicos)
    banco._ler_base()
    historico.situar(banco.peticoes.values())
    por_id = {i: c for c in causas(servicos) for i in c.ids}
    grupos: dict[str, list[Propagacao]] = {}
    for onde, x in historico.linhas.items():
        if onde not in gravadas and x.causa not in por_id:
            continue  # brief 058: barrada antes, de uma correção que não existe mais
        if x.situacao == "duvida" and not historico.resolvida(x):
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
            all(_vai_a_api(por_id.get(x.causa), x) for x in linhas),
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
        raise revisao.ErroRevisao(JA_RESOLVIDO)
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
            completo = aplicacao.completo(p, t, novo)  # brief 061
            achados = aplicacao.conferente.achados(causa, p, t, completo)
            if resposta == "texto":
                quebra = aplicacao.conferente.quebra(t, novo)
                avisos += [a for a in achados if a != quebra and a not in avisos]
                achados = [f"{quebra}. {COMO_ACERTAR}"] if quebra else []
            if achados:
                raise revisao.ErroRevisao(f"nada mudou. {p.id}: {'; '.join(achados)}")
    mudadas = []
    for p, t, linha in pares:
        completo = aplicacao.completo(p, t, novo)
        if resposta != "fica" and completo != t.texto:
            atual = aplicacao.banco.peticoes[p.id]
            aplicacao.trocar(causa, atual, t, completo, "resposta", 1, "resposta do responsável")
            mudadas.append(p.id)
        aplicacao._linha(causa, p, t, "respondida", linha.camada, resposta, novo, linha.quem)
    for peticao, _ in nao:
        for (c, id_da_linha, _parte), x in list(aplicacao.historico.linhas.items()):
            if (c, id_da_linha) == (duvida.causa, peticao) and x.situacao == "duvida":
                respondida = x.model_copy(
                    update={"situacao": "respondida", "quando": servicos.relogio()}
                )
                servicos.arquivos.acrescentar_linha(PROPAGACAO, respondida)
    acertar_normas(servicos)
    return Volta(list(dict.fromkeys(mudadas)), nao, avisos)


@dataclass(frozen=True)
class Envio:
    """Brief 057, seção 4: o que custa mandar os casos escolhidos para a API."""

    casos: int
    trechos: int
    provavel: int | None  # milionésimos de centavo; None se não há como saber
    maximo: int  # nunca passa do limite por aplicação


@dataclass(frozen=True)
class Enviados:
    """O que a API fez com eles."""

    mudados: int
    mantidos: int
    dificeis: int  # trechos que continuam casos difíceis
    vistos: list[str] = field(default_factory=list)  # brief 058: problemas em outros trechos


def _escolhidos(
    ids: Sequence[str], servicos: Servicos, levantamento: Levantamento
) -> tuple[list[Duvida], list[Falta]]:
    """Os casos escolhidos e, por causa, os trechos deles. O trecho que mudou depois não vai."""
    pedidos = set(ids)
    casos = [d for d in duvidas(servicos) if d.id in pedidos]
    if not casos:
        raise revisao.ErroRevisao("escolha ao menos um caso para mandar para a API")
    if len(casos) != len(pedidos):
        raise revisao.ErroRevisao(JA_RESOLVIDO)
    if any(not d.vai_a_api for d in casos):
        raise revisao.ErroRevisao(
            "um dos casos não pode ir para a API: ela já tentou, ou é uma regra de forma"
        )
    por_id = {i: c for c in causas(servicos) for i in c.ids}
    onde: dict[str, list[Onde]] = {}
    for d in casos:
        for peticao, parte in d.onde:
            p = levantamento.banco.peticoes.get(peticao)
            t = p.trecho(parte) if p is not None else None
            linha = levantamento.historico.linhas[d.causa, peticao, parte]
            if t is not None and t.texto == linha.texto:
                onde.setdefault(d.causa, []).append((peticao, parte))
    if not onde:
        raise revisao.ErroRevisao(
            "o trecho mudou depois, por outra correção: clique em “Deixar como está”"
        )
    return casos, [levantamento.da_api(por_id[causa], lista) for causa, lista in onde.items()]


def estimar_envio(ids: Sequence[str], servicos: Servicos) -> Envio:
    levantamento = Levantamento(servicos)
    casos, faltas = _escolhidos(ids, servicos, levantamento)
    alcances = [levantamento.alcance_da_api(f) for f in faltas]
    maximo, provavel = previsao(alcances, servicos), previsao_provavel(alcances)
    return Envio(
        casos=len(casos),
        trechos=sum(f.trechos for f in faltas),
        provavel=min(provavel, maximo) if provavel is not None else None,
        maximo=maximo,
    )


def custo_dos_casos(servicos: Servicos) -> Envio | None:
    """Brief 058, seção 2: o que custa resolver todos os casos difíceis que podem ir para a
    API; None se não há nenhum. Não pede nada."""
    ids = [d.id for d in duvidas(servicos) if d.vai_a_api]
    if not ids:
        return None
    try:
        return estimar_envio(ids, servicos)
    except revisao.ErroRevisao:  # todos os trechos mudaram depois, por outra correção
        return None


def mandar(
    ids: Sequence[str],
    servicos: Servicos,
    avisar: Callable[[str], None] = lambda linha: None,
    controle: Controle | None = None,
) -> Enviados:
    """Manda para a API só os casos escolhidos, até o limite por aplicação. O que ela
    resolver sai da lista; o que não resolver continua caso difícil, com o motivo novo.
    Parado no meio, o que faltou continua na lista; mandado de novo, não é cobrado de novo."""
    if servicos.api_claude is None:
        raise revisao.ErroRevisao(SEM_CHAVE)
    comeco = servicos.relogio()
    aplicacao = _PelaApi(servicos, avisar, controle)
    _, faltas = _escolhidos(ids, servicos, aplicacao.levantamento)
    onde = [
        (f.causa, p, t.parte)
        for f in faltas
        for p, t in [
            *(par for g in f.grupos for par in g.trechos),
            *((p, t) for p, t, _ in f.respondidos),
            *((p, t) for p, t, _ in f.prontos),
            *((p, t) for p, t, _ in f.propostas),
        ]
    ]
    aplicacao._total = len(onde)
    aplicacao._contar(0)
    try:
        with com_limite(servicos):
            for falta in faltas:
                aplicacao.levar(falta)
    except revisao.Parada as parada:
        if parada.situacao != "sem_api":
            raise
        raise revisao.ErroRevisao(SEM_API) from None
    linhas = [aplicacao.historico.linha(causa, (p.id, parte)) for causa, p, parte in onde]
    dificeis = sum(x is not None and x.situacao == "duvida" for x in linhas)
    mudados = sum(
        (atual := aplicacao.banco.peticoes[p.id].trecho(parte)) is not None
        and atual != p.trecho(parte)
        for _, p, parte in onde
    )
    vistos = vistos_desde(comeco, servicos.arquivos)
    return Enviados(mudados, len(onde) - mudados - dificeis, dificeis, vistos)


# ---------------------------------------------------------------------------
# A LLM local medida enquanto trabalha (brief 058, seção 4)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class DaLocal:
    """O que a LLM local escreveu por uma correção, e o que se aproveitou."""

    causa: str
    nome: str
    aceitos: int
    recusados: int  # pela API
    barrados: int  # pelo programa, antes de a API ver
    sem_resposta: int
    onde: frozenset[str]  # petição:parte dos recusados

    @property
    def escritos(self) -> int:
        return self.aceitos + self.recusados + self.barrados + self.sem_resposta


def _conferidas_desde(
    quando: datetime.datetime, arquivos: Arquivos
) -> dict[tuple[str, tuple[str, str, tuple[str, ...]]], TrocaConferida]:
    """(causa, troca) → a última resposta: a troca repetida depois de uma queda conta uma vez."""
    return {
        (g.causa, _chave_da_troca(x)): x
        for g in arquivos.ler_linhas(CONFERENCIAS, ConferenciaDeTrocas)
        if g.quando >= quando
        for x in g.trocas
    }


def da_local_desde(quando: datetime.datetime, servicos: Servicos) -> list[DaLocal]:
    por_causa: dict[str, list[TrocaConferida]] = {}
    for (causa, _), x in _conferidas_desde(quando, servicos.arquivos).items():
        if x.quem == "local":
            por_causa.setdefault(causa, []).append(x)
    if not por_causa:
        return []
    nomes = {i: c.nome for c in causas(servicos) for i in c.ids}
    feitas = []
    for causa, trocas in sorted(por_causa.items()):
        conta = Counter(x.resposta for x in trocas)
        recusadas = {o for x in trocas if x.resposta == "nao_serve" for o in x.onde}
        feitas.append(
            DaLocal(
                causa,
                nomes.get(causa, causa),
                conta["serve"],
                conta["nao_serve"],
                conta["barrada"],
                conta["sem_resposta"],
                frozenset(recusadas),
            )
        )
    return feitas


def frase_da_local(lista: Sequence[DaLocal]) -> str:
    """Vazia se ela não escreveu nada."""
    escritos = sum(x.escritos for x in lista)
    if not escritos:
        return ""
    aceitos, recusados = sum(x.aceitos for x in lista), sum(x.recusados for x in lista)
    frase = (
        f"A LLM local escreveu {escritos} trecho{'s' if escritos > 1 else ''}. "
        f"A API aceitou {aceitos} e recusou {recusados}."
    )
    if barrados := sum(x.barrados for x in lista):
        frase += f" O programa barrou {barrados} antes da API."
    if sem := sum(x.sem_resposta for x in lista):
        frase += f" {sem} ficaram sem resposta da API."
    return frase


def avisos_da_local(lista: Sequence[DaLocal], servicos: Servicos) -> list[tuple[str, str]]:
    """(causa, frase) das correções em que a API recusou demais."""
    acervo_ = servicos.config.geral.acervo
    return [
        (
            x.causa,
            f"A LLM local não está servindo para este tipo de correção ({x.nome}): a API "
            f"recusou {x.recusados} dos {x.escritos} trechos que ela escreveu.",
        )
        for x in lista
        if x.escritos >= acervo_.escritos_para_avisar
        and x.recusados / x.escritos > acervo_.fracao_maxima_recusada
    ]


def casos_recusados(x: DaLocal, servicos: Servicos) -> list[str]:
    """Os casos difíceis que ainda podem ir para a API, dos que ela recusou à LLM local."""
    return [
        d.id
        for d in duvidas(servicos)
        if d.causa == x.causa and d.vai_a_api and any(f"{p}:{n}" in x.onde for p, n in d.onde)
    ]


def vistos_desde(quando: datetime.datetime, arquivos: Arquivos) -> list[str]:
    """Brief 058, seção 3: os problemas antigos que a API viu fora dos trechos trocados."""
    vistos = []
    for (_, _), x in _conferidas_desde(quando, arquivos).items():
        if x.visto:
            peticoes = dict.fromkeys(o.rsplit(":", 1)[0] for o in x.onde)
            vistos.append(f"{', '.join(peticoes)}: {x.visto}")
    return list(dict.fromkeys(vistos))


def previsao(alcances: Iterable[Alcance], servicos: Servicos) -> int:
    """O máximo que se pode gastar com o banco de uma vez: nunca passa do limite."""
    limite = servicos.config.geral.acervo.limite_por_aplicacao_centavos
    total = sum(a.custo for a in alcances)
    return min(total, limite * revisao.MILIONESIMOS_POR_CENTAVO)


def previsao_provavel(alcances: Iterable[Alcance]) -> int | None:
    """Brief 055: o custo esperado de levar tudo ao banco, mesmo que não caiba num envio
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
