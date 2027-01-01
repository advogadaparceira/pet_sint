"""Os artigos citados numa linha, com parágrafo, inciso e alínea (brief 050).

O leitor da fábrica serve à petição, em que basta achar o artigo. Aqui cada parte tem de ser
conferida na página oficial: "art. 899, §§ 1º, 9º e 10" são três parágrafos, e não os arts. 9º e
10. O que esta leitura não entende sai com `lei` vazia, e nunca é confirmado.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass, replace

from fabrica.conferencia import citacao_completa

MAIOR_FAIXA = 150  # "arts. 189 a 211": artigos numa faixa só
MAIOR_PARAGRAFO = 60


@dataclass(frozen=True)
class Parte:
    artigo: str
    paragrafo: str = "caput"
    inciso: str | None = None
    alinea: str | None = None


@dataclass
class Citacao:
    inicio: int
    fim: int
    partes: list[Parte]  # vazia: o programa não entendeu
    lei: citacao_completa._Lei | None = None


_ROMANO = r"[IVXLCDM]+(?:-[A-Z])?(?![\w-])"
_FIM_DA_ALINEA = r"(?=\s*(?:[,;.)]|$)|\s+(?:e|a|ou)\s+(?:§|\d|[IVXLCDM]+\b|[a-z]\b\s*(?:[,;.)]|$)))"
_COMECO = re.compile(r"\b[Aa]rt(?P<varios>s)?(?:\.|igo(?P<artigos>s)?\b)\s*(?=\d)")
_PECA = re.compile(
    r"(?P<sinal>§§?)?\s*(?P<numero>\d{1,3}(?:\.\d{3})+|\d+)(?P<ordinal>[º°ª]|o\b)?"
    r"(?:-(?P<letra>[A-Z])\b)?"
    r"(?![\d/%]|\s+(?:dias|meses|anos|salários|horas)\b)"
    r"|(?P<unico>parágrafo\s+único)|(?P<caput>caput)\b"
    rf"|(?:incisos?\s+)?(?P<inciso>{_ROMANO})"
    r"|(?:(?:alíneas?|letras?)\s+)?[\"“](?P<entre_aspas>[a-z])[\"”]"
    rf"|(?:alíneas?\s+)?[\"“]?(?P<alinea>[a-z])[\"”]?{_FIM_DA_ALINEA}"
)
_ENTRE = re.compile(r"\s*,\s*e\s+|\s*,\s*|\s+(?:e|a|ou)\s+")
_SEGUINTES = re.compile(r"\s+e\s+(?:seguintes|ss\.|segs?\.)")
# Depois do que se leu, isto ainda parece parte da citação.
_SOBROU = re.compile(
    r"\s*(?:,\s*e|c/c|e|ou|a|,|/|-)?\s*(?:§|\d|[IVXLCDM]+\b|inciso|alínea|parágrafo)"
    r"(?!\d*\s*(?:dias|meses|anos))"
)
_DA_LEI = re.compile(r"\s*,?\s*(?:d[ao]s?|n[ao]s?)\s+")
_DEPOIS_DA_LEI = re.compile(r"\s*[,(]?\s*(?:n?os?\s+)?")
_JUNTAS = re.compile(r"\s*(?:,\s*e|,|e|ou|c/c)\s+(?:[noa]s?\s+|d[oa]s?\s+)?")
_VALORES = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}


def _do_romano(escrito: str) -> int:
    valores = [_VALORES[x] for x in escrito]
    seguintes = [*valores[1:], 0]
    return sum(-v if v < s else v for v, s in zip(valores, seguintes, strict=True))


def _em_romano(n: int) -> str:
    texto = ""
    pares = "M:1000 CM:900 D:500 CD:400 C:100 XC:90 L:50 XL:40 X:10 IX:9 V:5 IV:4 I:1"
    for par in pares.split():
        simbolo, _, valor = par.partition(":")
        texto += simbolo * (n // int(valor))
        n %= int(valor)
    return texto


def _numeros(de: str, ate: str) -> list[str]:
    """ "189" a "192", "197-A" a "197-E", "3-A" a "7"; vazia quando não dá para saber."""
    (a, _, letra_a), (b, _, letra_b) = de.partition("-"), ate.partition("-")
    if a == b and letra_a and letra_a < letra_b:
        return [f"{a}-{chr(c)}" for c in range(ord(letra_a), ord(letra_b) + 1)]
    if letra_b or not 0 < int(b) - int(a) <= MAIOR_FAIXA:
        return []
    return [de, *(str(n) for n in range(int(a) + 1, int(b) + 1))]


class _Leitura:
    """As partes de uma citação, da esquerda para a direita."""

    def __init__(self, varios: bool) -> None:
        self.varios = varios
        self.partes: list[Parte] = []
        self.ultima = ""  # a espécie da última peça
        self.paragrafos = False  # dentro de "§§ …", com a lista aberta
        self.abriu_varios = False  # a citação do artigo abriu com "§§" (brief 065)

    def por(self, m: re.Match[str], entre: str) -> bool:
        """Falso quando a peça não faz sentido ali."""
        faixa, fechou = entre == "a", entre.endswith("e")
        if m["numero"] is not None:
            return self._numero(m, faixa, entre)
        if not self.partes:
            return False
        atual = self.partes[-1]
        if m["unico"] is not None or m["caput"] is not None:
            qual = "unico" if m["unico"] is not None else "caput"
            self._descer(Parte(atual.artigo, qual), "artigo")
            self.ultima, self.paragrafos = "paragrafo", False
            return not faixa
        if m["inciso"] is not None:
            if faixa:
                return self._faixa_de_incisos(m["inciso"])
            novo = Parte(atual.artigo, atual.paragrafo, m["inciso"])
            self._descer(novo, "artigo", "paragrafo")
            self.ultima, self.paragrafos = "inciso", False
            return True
        # A alínea é sempre do que veio logo antes; "a" depois de vírgula pode ser artigo.
        if faixa or (fechou and self.ultima != "alinea"):
            return False
        alinea = m["entre_aspas"] or m["alinea"]
        self._descer(replace(atual, alinea=alinea), "artigo", "paragrafo", "inciso")
        self.ultima, self.paragrafos = "alinea", False
        return True

    def _descer(self, nova: Parte, *do_mesmo: str) -> None:
        """ "art. 319, III" é só o inciso: a parte mais exata toma o lugar da anterior."""
        if self.ultima in do_mesmo:
            self.partes.pop()
        self.partes.append(nova)

    def _faixa_de_incisos(self, ate: str) -> bool:
        atual = self.partes[-1]
        if self.ultima != "inciso" or atual.inciso is None or "-" in ate + atual.inciso:
            return False
        de, fim = _do_romano(atual.inciso), _do_romano(ate)
        self.partes += [replace(atual, inciso=_em_romano(n)) for n in range(de + 1, fim + 1)]
        return de < fim

    def _numero(self, m: re.Match[str], faixa: bool, entre: str) -> bool:
        numero = m["numero"].replace(".", "") + (f"-{m['letra']}" if m["letra"] else "")
        if m["sinal"] is not None:
            if not self.partes or faixa:
                return False
            self._descer(Parte(self.partes[-1].artigo, numero), "artigo")
            self.ultima, self.paragrafos = "paragrafo", m["sinal"] == "§§"
            self.abriu_varios = self.paragrafos
            return True
        if self.partes and self.paragrafos and self.ultima == "paragrafo":
            atual = self.partes[-1]
            if faixa:
                todos = _numeros(atual.paragrafo, numero)
                self.partes += [replace(atual, paragrafo=n) for n in todos[1:]]
                self.paragrafos = not self.varios
                return bool(todos)
            if not self.varios or entre != ",e":
                self.partes.append(replace(atual, paragrafo=numero))
                self.paragrafos = not (self.varios and entre == "e")
                return int(m["numero"].replace(".", "")) <= MAIOR_PARAGRAFO
        exato = bool(m["ordinal"] or m["letra"])
        if self.partes and self.ultima != "artigo" and not self.varios:
            if entre == ",e" and self.abriu_varios and exato:
                # "art. 334, §§ 4º, I, e 6º": o 6º é parágrafo (brief 065).
                self.partes.append(Parte(self.partes[-1].artigo, numero))
                self.ultima, self.paragrafos = "paragrafo", True
                return True
            # "art. 77, § 2º, V, "c", 6": o item fica na citação, e a norma é a alínea. Em
            # "art. 5º, § 1º, 2º", não se sabe se é artigo ou parágrafo.
            return self.ultima == "alinea" and entre == "," and not exato and len(numero) <= 2
        if faixa:
            if self.ultima != "artigo":
                return False
            todos = _numeros(self.partes[-1].artigo, numero)
            self.partes += [Parte(n) for n in todos[1:]]
            return bool(todos)
        # Depois de ", e", em "arts.", é artigo (brief 065). Sem o "e", não se sabe: em
        # "arts. 10, §§ 1º e 2º, 5º", o 5º pode ser parágrafo do 10.
        duvida = self.ultima == "paragrafo" and entre != ",e"
        if duvida and int(numero.split("-")[0]) <= MAIOR_PARAGRAFO:
            if int(numero.split("-")[0]) <= int(self.partes[-1].artigo.split("-")[0]):
                return False
        self.partes.append(Parte(numero))
        self.ultima, self.paragrafos = "artigo", False
        return True


def _uma(linha: str, comeco: re.Match[str]) -> Citacao:
    leitura = _Leitura(bool(comeco["varios"] or comeco["artigos"]))
    onde, fim, entre, entendeu = comeco.end(), comeco.end(), "", True
    while (peca := _PECA.match(linha, onde)) is not None:
        if not leitura.por(peca, entre):
            entendeu = False
        fim = peca.end()
        ligacao = _ENTRE.match(linha, fim)
        if ligacao is None:
            break
        onde, entre = ligacao.end(), "".join(ligacao.group().split())
    if (seguintes := _SEGUINTES.match(linha, fim)) is not None:
        fim = seguintes.end()
    if _SOBROU.match(linha, fim) is not None:
        entendeu = False
    return Citacao(comeco.start(), fim, leitura.partes if entendeu else [])


def ler(linha: str, leis: Sequence[citacao_completa._Lei]) -> list[Citacao]:
    """Cada citação da linha. A lei é a que vem logo depois ("do CPC") ou logo antes ("CPC, "),
    e vale para as citações ligadas por "e"."""
    lidas = [_uma(linha, m) for m in _COMECO.finditer(linha)]
    for c in lidas:
        depois = _DA_LEI.match(linha, c.fim)
        seguinte = [x for x in leis if depois and x.inicio <= depois.end() < x.fim]
        antes = [x for x in leis if _DEPOIS_DA_LEI.fullmatch(linha, x.fim, c.inicio)]
        c.lei = next(iter([*seguinte, *antes]), None)
    pares = list(zip(lidas, lidas[1:], strict=False))
    for a, b in pares:
        if b.lei is None and _JUNTAS.fullmatch(linha, a.fim, b.inicio):
            b.lei = a.lei
    for a, b in reversed(pares):
        if a.lei is None and _JUNTAS.fullmatch(linha, a.fim, b.inicio):
            a.lei = b.lei
    return lidas


def fora_do_artigo(linha: str, lidas: Sequence[Citacao]) -> list[re.Match[str]]:
    """Os parágrafos escritos fora de uma citação lida ("o § 3º do art. 14")."""
    return [
        m
        for m in re.finditer(
            rf"§§?\s*\d+[º°]?|\bincisos?\s+{_ROMANO}|\balíneas?\s+[\"“]?[a-z]\b", linha
        )
        if not any(c.inicio <= m.start() < c.fim for c in lidas)
    ]
