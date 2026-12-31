"""O corte em parágrafos: a regra do pandora_96, versão 1, dentro de cada componente (brief 051).

Reescrita da regra de `sub_stage_1_paragraphs/parser.py`, sem importar o pandora_96. Os dois
projetos conferem a sua contra `dados/exemplos_de_corte_v1.json`, com posições que saíram do
programa de lá. Mudar a regra é fazer a versão 2 do arquivo.

O pedaço curto só se junta ao seguinte na abertura, antes do primeiro artigo. O artigo curto fica
sozinho, como no pandora_96.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass

from exportacao.componentes import Componente

VERSAO_DA_REGRA = "1"
_ARTIGO = re.compile(r"^\s*(?:Art\.?|ARTIGO)\s*\d+", re.MULTILINE | re.IGNORECASE)
_PARAGRAFO_DE_LEI = re.compile(r"^\s*§\s*\d+", re.MULTILINE)
_ABERTURA_MINIMA = 50
_ARTIGO_MAXIMO = 1500
_JANELA = 800
_REPETIDOS = 100

Faixa = tuple[int, int]  # começo e fim exclusivo


@dataclass(frozen=True)
class Paragrafo:
    inicio: int
    fim: int
    componente: Componente


def _sem_pontas(texto: str, inicio: int, fim: int) -> list[Faixa]:
    """A faixa sem o espaço das pontas; nenhuma, se só tem espaço."""
    pedaco = texto[inicio:fim]
    limpo = pedaco.strip()
    if not limpo:
        return []
    comeco = inicio + len(pedaco) - len(pedaco.lstrip())
    return [(comeco, comeco + len(limpo))]


def _janelas(texto: str, inicio: int, fim: int) -> list[Faixa]:
    faixas: list[Faixa] = []
    while True:
        ate = min(inicio + _JANELA, fim)
        faixas += _sem_pontas(texto, inicio, ate)
        if ate == fim:
            return faixas
        inicio += _JANELA - _REPETIDOS


def _nos_comecos(texto: str, comecos: Sequence[int], fim: int) -> list[Faixa]:
    limites = [*comecos[1:], fim]
    return [
        f for de, ate in zip(comecos, limites, strict=True) for f in _sem_pontas(texto, de, ate)
    ]


def _do_artigo(texto: str, inicio: int, fim: int) -> list[Faixa]:
    if fim - inicio <= _ARTIGO_MAXIMO:
        return [(inicio, fim)]
    achados = [inicio + m.start() for m in _PARAGRAFO_DE_LEI.finditer(texto[inicio:fim])]
    if len(achados) < 2:
        return _janelas(texto, inicio, fim)
    return [*_sem_pontas(texto, inicio, achados[0]), *_nos_comecos(texto, achados, fim)]


def cortar(texto: str) -> list[Faixa]:
    """Os parágrafos do texto de um componente, na ordem."""
    inteiro = _sem_pontas(texto, 0, len(texto))
    if not inteiro:
        return []
    [(inicio, fim)] = inteiro
    # A procura é no texto sem as pontas: o `^` vale no começo dele.
    artigos = [inicio + m.start() for m in _ARTIGO.finditer(texto[inicio:fim])]
    if len(artigos) < 2:
        return inteiro if fim - inicio <= _JANELA else _janelas(texto, inicio, fim)
    abertura = _sem_pontas(texto, inicio, artigos[0])
    if abertura and abertura[0][1] - abertura[0][0] < _ABERTURA_MINIMA:
        artigos[0], abertura = inicio, []
    faixas = [*abertura, *_nos_comecos(texto, artigos, fim)]
    return [f for de, ate in faixas for f in _do_artigo(texto, de, ate)]


def dos_componentes(texto: str, componentes: Sequence[Componente]) -> list[Paragrafo]:
    """Os parágrafos da petição, com as posições nela. Nenhum cruza dois componentes."""
    return [
        Paragrafo(c.inicio + de, c.inicio + ate, c)
        for c in componentes
        for de, ate in cortar(texto[c.inicio : c.fim])
    ]
