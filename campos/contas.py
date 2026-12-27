"""A conta de um campo calculado (brief 060, seção 2): só nomes de campos, números, `+`, `−`,
`×` e `÷`. O texto é lido símbolo por símbolo e nunca é executado como código."""

from __future__ import annotations

import re
from collections.abc import Collection, Mapping
from fractions import Fraction

_SIMBOLO = re.compile(
    r"\s*(?:(?P<nome>\[[^\[\]\n]+\])|(?P<numero>\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:,\d+)?)"
    r"|(?P<sinal>[+−×÷]))"
)
_COMECO = re.compile(r"\s*(\[[^\[\]\n]+\])\s*=")
_NOMES = re.compile(r"\[[^\[\]\n]+\]")


class ErroConta(Exception):
    """A conta não segue a forma, cita o que não existe ou não tem resultado."""


def numero(escrito: str) -> Fraction:
    return Fraction(escrito)


def _sem_o_comeco(conta: str, campo: str) -> str:
    """A IA pode escrever `[TOTAL] = ...`: só vale com o nome do próprio campo."""
    m = _COMECO.match(conta)
    if m is None:
        return conta
    if m[1] != campo:
        raise ErroConta(f"a conta é de outro campo, {m[1]}")
    return conta[m.end() :]


def nomes(conta: str, campo: str) -> set[str]:
    return set(_NOMES.findall(_sem_o_comeco(conta, campo)))


def calcular(conta: str, campo: str, valores: Mapping[str, str]) -> Fraction:
    """O resultado com os exemplos. `valores`: nome do campo → número com ponto decimal."""
    texto = _sem_o_comeco(conta, campo).strip()
    termos: list[Fraction] = []
    sinal, onde, espera_numero = "+", 0, True
    while onde < len(texto):
        m = _SIMBOLO.match(texto, onde)
        if m is None or bool(m["sinal"]) == espera_numero:
            raise ErroConta("a conta usa mais do que nomes de campos, números, +, −, × e ÷")
        onde = m.end()
        if m["sinal"]:
            sinal, espera_numero = m["sinal"], True
            continue
        if m["nome"] and m["nome"] not in valores:
            raise ErroConta(f"a conta cita {m['nome']}, que não é um campo com valor")
        lido = valores[m["nome"]] if m["nome"] else m["numero"].replace(".", "").replace(",", ".")
        valor, espera_numero = numero(lido), False
        if sinal == "÷" and valor == 0:
            raise ErroConta("a conta divide por zero")
        if sinal in "+−":
            termos.append(valor if sinal == "+" else -valor)
        else:
            termos[-1] = termos[-1] * valor if sinal == "×" else termos[-1] / valor
    if espera_numero:
        raise ErroConta("a conta está incompleta")
    return sum(termos, Fraction(0))


def escrito(valor: Fraction) -> str:
    """Com vírgula e duas casas: 1.234,50."""
    return f"{float(valor):,.2f}".translate(str.maketrans(",.", ".,"))


def depende_de_si(campo: str, usa: Mapping[str, Collection[str]]) -> bool:
    """Se, seguindo as contas, o campo volta a ele mesmo."""
    vistos: set[str] = set()
    fila = list(usa.get(campo, ()))
    while fila:
        nome = fila.pop()
        if nome == campo:
            return True
        if nome not in vistos:
            vistos.add(nome)
            fila += usa.get(nome, ())
    return False
