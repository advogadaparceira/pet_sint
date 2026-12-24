"""O que o responsável ainda precisa ler (brief 044).

A página de revisão e o LEIA-ME da pasta de aprovação contam pela mesma função,
`situacoes`. Ela só lê: nada é gravado no formulário nem no banco, e o trecho que sai da
conta não ganha aprovação. Os grupos de elementos ficam em
`dados/elementos/grupos_de_leitura.json`. Na dúvida, o trecho continua a revisar.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path

from fabrica import atualizacao, elementos, enderecamento, revisao_fabrica, revisao_trechos
from fabrica.comum.arquivos import Arquivos
from fabrica.comum.formatos import AtualizacaoTrecho, Enderecamentos, GruposDeLeitura

__all__ = ["GRUPOS", "Chave", "Situacao", "a_revisar", "igualar", "situacoes"]

GRUPOS = "dados/elementos/grupos_de_leitura.json"
A_REVISAR = "A revisar"
FORMULA = "Fórmula fixa definida pelo responsável"  # brief 045
PETICAO_REPROVADA = "Petição reprovada inteira"
_ROTULO_DA_DECISAO = {"aprovo": "Aprovado", "reprovo": "Reprovado"}

Chave = tuple[str, str, int]  # rodada, petição e número do trecho no formulário

_ENFASE = re.compile(r"(?<![\w_])(_{1,3})(?=[^\s_])(.+?)(?<=[^\s_])\1(?![\w_])")
_INICIO_DE_LINHA = re.compile(r"^\s*(?:(?:#{1,6}|>|[-+])\s+)+", re.MULTILINE)


@dataclass(frozen=True)
class Situacao:
    pendente: bool
    rotulo: str


@dataclass(frozen=True)
class _Trecho:
    rodada: str
    caso: str
    numero: int
    tipo: str
    trecho: str  # id do exemplo no banco
    codigo: str
    texto: str  # já igualado
    decisao: str | None
    com_problema: bool  # erro de preenchimento, ou o agente não conseguiu atualizar
    reprovada_inteira: bool
    na_formula: bool  # brief 045: endereçamento igual à fórmula fixa
    dispensa: str = ""  # brief 046: por que o trecho da fábrica não é mais perguntado

    @property
    def chave(self) -> Chave:
        return self.rodada, self.caso, self.numero

    @property
    def elemento_no_tipo(self) -> tuple[str, str]:
        return self.tipo, self.codigo


@dataclass(frozen=True)
class _Aprovado:
    rodada: str
    caso: str
    tipo: str
    trecho: str
    codigo: str
    texto: str  # já igualado


def igualar(texto: str) -> str:
    """O texto sem maiúsculas, acentos, espaços repetidos e marcas do Markdown. A lacuna
    `___` não é marca: continua no texto."""
    sem_marcas = _INICIO_DE_LINHA.sub("", texto).replace("*", "").replace("`", "")
    sem_marcas = _ENFASE.sub(r"\2", sem_marcas)
    sem_acento = "".join(
        c for c in unicodedata.normalize("NFD", sem_marcas) if not unicodedata.combining(c)
    )
    return elementos.normalizar(sem_acento.casefold())


def _texto(bloco: revisao_trechos.BlocoLido) -> str:
    """O texto do trecho no formulário, sem a nota do agente e sem a decisão."""
    linhas = list(bloco.linhas)
    onde = revisao_trechos._linha_da_decisao(linhas)
    return "\n".join(li for li in linhas[:onde] if not bloco.nota or li != bloco.nota)


def _ler_trechos(arquivos: Arquivos, banco: elementos.Banco) -> list[_Trecho]:
    """Todos os trechos dos formulários de todas as rodadas, como estão agora."""
    raiz = arquivos.raiz / revisao_trechos.PASTA_APROVACAO
    if not raiz.is_dir():
        return []
    atribuidos = banco.atribuicoes()
    nao_atualizados = {
        (a.rodada, a.caso, a.trecho)
        for a in arquivos.ler_linhas(atualizacao.ATUALIZACOES, AtualizacaoTrecho)
        if a.situacao == "a_revisar"
    }
    fixos = enderecamento.ler(arquivos)
    formulas: dict[str, str] = {tipo: igualar(f) for tipo, f in fixos.formulas.items()}
    trechos: list[_Trecho] = []
    pastas = sorted(p for p in raiz.iterdir() if p.is_dir())
    for pasta in (p for p in pastas if revisao_fabrica.da_fabrica(p.name)):  # brief 046
        trechos += _da_fabrica(arquivos, pasta, fixos)
    for pasta in (p for p in pastas if revisao_trechos.RODADA.match(p.name)):
        rodada = pasta.name
        tipos = {f.id: f.tipo for f in revisao_trechos._aprovadas(arquivos, rodada)}
        for caminho in sorted(pasta.glob("*_revisao.md")):
            caso = caminho.name.removesuffix("_revisao.md")
            if not revisao_trechos.CASO.match(caso):
                continue
            inteira = atualizacao.reprovada_inteira(arquivos, rodada, caso)
            for b in revisao_trechos.ler_blocos(caminho.read_text(encoding="utf-8"), caminho.name):
                codigo = atribuidos.get(b.trecho, elementos.codigo_do_exemplo(b.trecho))
                texto = igualar(_texto(b))
                trechos.append(
                    _Trecho(
                        rodada=rodada,
                        caso=caso,
                        numero=b.numero,
                        # Sem a ficha não se sabe o tipo: a petição não se junta a nenhuma.
                        tipo=tipos.get(caso, f"{rodada}/{caso}"),
                        trecho=b.trecho,
                        codigo=codigo,
                        texto=texto,
                        decisao=b.decisao,
                        com_problema=bool(b.erro) or (rodada, caso, b.trecho) in nao_atualizados,
                        reprovada_inteira=inteira,
                        na_formula=codigo == fixos.codigo
                        and texto == formulas.get(tipos.get(caso, "")),
                    )
                )
    return trechos


def _da_fabrica(arquivos: Arquivos, pasta: Path, fixos: Enderecamentos) -> list[_Trecho]:
    """Brief 046: os trechos das petições do ensaio ou da rodada. O elemento é o do bloco;
    os cartões gerais e os das amostras não têm elemento, e ficam a revisar."""
    trechos: list[_Trecho] = []
    for caminho in revisao_fabrica.formularios(arquivos, pasta.name):
        caso = revisao_fabrica.peticao_do_formulario(caminho.name)
        lidos = revisao_trechos.ler_blocos(caminho.read_text(encoding="utf-8"), caminho.name)
        dispensados = revisao_fabrica.dispensados(caso, lidos, arquivos)
        rito = revisao_fabrica.ficha_escolha(caso, arquivos).rito
        formula = igualar(enderecamento.formula_do_rito(rito, fixos))
        for b in lidos:
            codigo = revisao_fabrica.codigo_do_trecho(b.trecho, arquivos) or elementos.SEM_CODIGO
            texto = igualar(_texto(b))
            trechos.append(
                _Trecho(
                    rodada=pasta.name,
                    caso=caso,
                    numero=b.numero,
                    tipo=revisao_fabrica.tipo_da_peticao(caso),
                    trecho=b.trecho,
                    codigo=codigo,
                    texto=texto,
                    decisao=b.decisao,
                    com_problema=bool(b.erro),
                    reprovada_inteira=False,
                    na_formula=codigo == fixos.codigo and texto == formula,
                    dispensa=dispensados.get(b.trecho, ""),
                )
            )
    return trechos


def _ler_aprovados(
    arquivos: Arquivos, banco: elementos.Banco, trechos: Iterable[_Trecho]
) -> list[_Aprovado]:
    """Os trechos com `aprovo` no formulário e, dos que não estão mais em nenhum, os com
    aprovação ainda válida no banco. O que está escrito no formulário vale sobre o banco,
    também a decisão desfeita e ainda não aplicada. O trecho reprovado em alguma petição
    não serve de modelo, e a petição reprovada inteira também não."""
    trechos = list(trechos)
    escritos = {(t.rodada, t.caso, t.trecho) for t in trechos}
    do_banco = {
        (rodada, caso, trecho): evento.evento
        for (trecho, rodada, caso), evento in banco.ultimas_decisoes().items()
        if (rodada, caso, trecho) not in escritos
    }
    reprovados = {t.trecho for t in trechos if t.decisao == "reprovo"} | {
        trecho for (_, _, trecho), e in do_banco.items() if e == "reprovado_pelo_responsavel"
    }
    aprovados = [
        _Aprovado(t.rodada, t.caso, t.tipo, t.trecho, t.codigo, t.texto)
        for t in trechos
        if t.decisao == "aprovo" and not t.reprovada_inteira and t.trecho not in reprovados
    ]
    so_no_banco = [
        chave
        for chave, evento in do_banco.items()
        if evento == "aprovado_pelo_responsavel"
        and chave[2] not in reprovados
        and not atualizacao.reprovada_inteira(arquivos, chave[0], chave[1])
    ]
    if so_no_banco:
        historicos, atribuidos = banco.historicos(), banco.atribuicoes()
        for rodada, caso, trecho in so_no_banco:
            exemplo = banco.exemplo(trecho)
            if exemplo is None or historicos[trecho].retirado:
                continue
            codigo = atribuidos.get(trecho, exemplo.codigo)
            aprovados.append(
                _Aprovado(rodada, caso, exemplo.tipo, trecho, codigo, igualar(exemplo.texto))
            )
    return aprovados


def _mais_perto(t: _Trecho, modelos: Iterable[_Aprovado]) -> _Aprovado | None:
    """O da mesma rodada primeiro; depois, o da rodada e da petição de menor número."""
    ordem = sorted(modelos, key=lambda m: (m.rodada != t.rodada, m.rodada, m.caso))
    return ordem[0] if ordem else None


def _origem_aprovada(
    t: _Trecho, modelos: Iterable[_Aprovado], pais: Mapping[str, str | None]
) -> _Aprovado | None:
    """O aprovado a partir do qual o trecho foi feito, por quantos passos forem."""
    por_id: dict[str, list[_Aprovado]] = {}
    for m in modelos:
        por_id.setdefault(m.trecho, []).append(m)
    vistos: set[str] = set()
    atual: str | None = t.trecho
    while atual is not None and atual not in vistos:
        if atual in por_id:
            return _mais_perto(t, por_id[atual])
        vistos.add(atual)
        atual = pais.get(atual)
    return None


def _nome(rodada_da_pagina: str, rodada: str, caso: str) -> str:
    """A petição; de outra rodada, com a rodada, como no quadro das outras petições."""
    return caso if rodada == rodada_da_pagina else f"{caso} ({rodada})"


def situacoes(arquivos: Arquivos) -> dict[Chave, Situacao]:
    """A situação de cada trecho dos formulários de todas as rodadas. Vale a primeira
    regra que couber, na ordem da tabela da ARQUITETURA §7.8."""
    grupos = arquivos.ler_json(GRUPOS, GruposDeLeitura)
    formais, repetidos = set(grupos.formal), set(grupos.repetido)
    de_leitura_unica = formais | repetidos
    banco = elementos.Banco(arquivos)
    trechos = _ler_trechos(arquivos, banco)
    aprovados = _ler_aprovados(arquivos, banco, trechos)
    pais = {e.id: e.pai for e in banco.exemplos()}
    por_texto: dict[tuple[str, str], list[_Aprovado]] = {}
    por_elemento: dict[tuple[str, str], list[_Aprovado]] = {}
    for m in aprovados:
        por_elemento.setdefault((m.tipo, m.codigo), []).append(m)
        if m.texto and m.codigo != elementos.SEM_CODIGO:  # sem elemento não há "mesmo elemento"
            por_texto.setdefault((m.codigo, m.texto), []).append(m)

    def igual_a_um_aprovado(t: _Trecho) -> _Aprovado | None:
        return _mais_perto(t, por_texto.get((t.codigo, t.texto), []))

    # O formal e o repetido sem nenhum aprovado no tipo: só a petição de menor id fica a
    # revisar; do repetido, um trecho; do formal, todos os do elemento nela (brief 045).
    # O que é igual a um aprovado ou à fórmula já saiu da conta, e não pode ser o escolhido.
    a_ler: dict[tuple[str, str], _Trecho] = {}
    for t in sorted(trechos, key=lambda t: (t.caso, t.rodada, t.numero)):
        if (
            t.codigo in de_leitura_unica
            and t.decisao is None
            and not t.reprovada_inteira
            and not t.dispensa
            and (t.com_problema or not (t.na_formula or igual_a_um_aprovado(t)))
        ):
            a_ler.setdefault(t.elemento_no_tipo, t)

    def do_trecho(t: _Trecho) -> Situacao:
        if t.decisao is not None:
            return Situacao(False, _ROTULO_DA_DECISAO[t.decisao])
        if t.reprovada_inteira:
            return Situacao(False, PETICAO_REPROVADA)
        if t.dispensa:
            return Situacao(False, t.dispensa)
        if t.com_problema:
            return Situacao(True, A_REVISAR)
        if (igual := igual_a_um_aprovado(t)) is not None:
            return Situacao(False, f"Já validado na {_nome(t.rodada, igual.rodada, igual.caso)}")
        if t.na_formula:
            return Situacao(False, FORMULA)
        formal = t.codigo in formais
        if not formal and t.codigo not in repetidos:
            return Situacao(True, A_REVISAR)
        grupo = "Formal" if formal else "Repetido"
        modelos = por_elemento.get(t.elemento_no_tipo, [])
        if not formal and (origem := _origem_aprovada(t, modelos, pais)):
            # Brief 045: o texto é outro, e o responsável não o leu; leu só o modelo dele.
            onde = _nome(t.rodada, origem.rodada, origem.caso)
            return Situacao(False, f"Adaptado do modelo aprovado na {onde}")
        if (modelo := _mais_perto(t, modelos)) is not None:
            onde = _nome(t.rodada, modelo.rodada, modelo.caso)
            return Situacao(False, f"{grupo}: modelo já aprovado na {onde}")
        primeiro = a_ler[t.elemento_no_tipo]
        if primeiro == t or (formal and (primeiro.rodada, primeiro.caso) == (t.rodada, t.caso)):
            return Situacao(True, A_REVISAR)
        onde = _nome(t.rodada, primeiro.rodada, primeiro.caso)
        return Situacao(False, f"{grupo}: basta revisar o da {onde}")

    return {t.chave: do_trecho(t) for t in trechos}


def a_revisar(lidas: Mapping[Chave, Situacao], rodada: str, caso: str) -> int:
    """Quantos trechos da petição estão a revisar."""
    return sum(s.pendente for (r, c, _), s in lidas.items() if (r, c) == (rodada, caso))
