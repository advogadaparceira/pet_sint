"""Citações de lei: achar, resolver e conferir contra a tabela (ARQUITETURA §5.6).

`ler(texto, tabela)` acha cada citação, inclusive as compostas (com parte do
artigo, múltipla, por intervalo e elíptica), e a resolve em diploma, artigo e
parágrafo, com o inciso e a alínea. Artigo sem diploma nem expressão elíptica não é
adivinhado: vira citação não resolvida.

Brief 047, por decisão do responsável em 25/12/2026: é proibida a norma inventada, e o
que o programa não confirma reprova. `fora_da_lista` acha a menção a norma mesmo sem
artigo, pelas formas de `dados/normas/formas_de_norma.json`. `conferir` reprova a
citação não resolvida, o dispositivo fora da tabela, o inciso ou a alínea que o texto
conferido não traz e a menção fora da tabela. Dessas, só a citação não resolvida não
bloqueia as outras portas (`Conferencia.bloqueios`). Só `normas` lê arquivo.

Brief 056, por decisão do responsável em 26/12/2026: a lista impede a IA de inventar e não
limita o que ele escreve. A norma que ele usa numa correção e que não está na tabela fica em
`saida/acervo/normas_do_responsavel.jsonl` (`lidas` a acha no texto dele) e passa a valer
junto com a tabela, exatamente como ele a citou.
"""

from __future__ import annotations

import functools
import re
import unicodedata
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field
from typing import Final, Literal

from fabrica.comum.arquivos import Arquivos
from fabrica.comum.formatos import (
    Alerta,
    CitacaoNaoResolvida,
    CitacaoResolvida,
    Diploma,
    Dispositivo,
    Divergencia,
    FormasDeNorma,
    NormaDoResponsavel,
    ResultadoItem,
    TabelaNormas,
)

ITEM: Final = "citacao_fora_da_tabela"
TABELA = "dados/normas/tabela_normas.json"
FORMAS = "dados/normas/formas_de_norma.json"
DO_RESPONSAVEL = "saida/acervo/normas_do_responsavel.jsonl"
SEM_LEI = "artigo sem o nome da lei, ou de lei fora da tabela"
SEM_INCISO = "inciso ou alínea que não está no texto conferido"
FORA_DA_TABELA = "norma fora da tabela"
MAIOR_INTERVALO = 500  # mais do que isto, o intervalo não é lido artigo por artigo
EXTENSO = frozenset(
    """
    primeiro segundo terceiro quarto quinto sexto setimo oitavo nono decimo
    um dois tres quatro cinco seis sete oito nove dez onze doze treze quatorze quinze
    vinte trinta quarenta cinquenta cem cento mil
    """.split()
)
ANTES_DO_ARTIGO = frozenset({"no", "na", "nos", "nas", "pelo", "pela", "conforme", "segundo"})
_ROMANO = re.compile(r"^M{0,3}(CM|CD|D?C{0,3})(XC|XL|L?X{0,3})(IX|IV|V?I{0,3})$")

# Ordem das alternativas importa: elípticas e diplomas antes das palavras soltas.
_FIXOS: list[tuple[str, str]] = [
    ("ELIP_ARTIGO", r"(?i:\b(?:do|no|o)\s+(?:mesmo|referido|citado)\s+(?:artigo|dispositivo)\b)"),
    (
        "ELIP_DIPLOMA",
        r"(?i:\b(?:(?:do|da|o|a|no|na)\s+)?(?:mesm[oa]|referid[oa])\s+(?:diploma|codigo|lei)\b"
        r"|\bdaquel[ea]\s+(?:diploma|codigo|lei)\b)",
    ),
    ("AMBOS", r"(?i:\bamb[oa]s\s+d[oa]s?\b)"),
]
_DEPOIS: list[tuple[str, str]] = [
    ("ART", r"(?i:\barts?\.|\bartigos?\b)"),
    ("UNICO", r"(?i:\bparagrafo\s+unico\b)"),
    ("PARS", r"(?i:§§|\bparagrafos\b)"),
    ("PAR", r"(?i:§|\bparagrafo\b)"),
    ("CAPUT", r"(?i:\bcaput\b)"),
    ("INCISO", r"(?i:\bincisos?\b|\bincs?\.)"),
    ("ALINEA", r"(?i:\balineas?\s+[\"“']?(?P<letra>[a-z])\b[\"”']?)"),
    ("NUM", r"\b(?P<num>\d{1,3}(?:\.\d{3})+|\d+)(?:\s?[º°o](?!\w))?(?:-(?P<suf>[A-Z])\b)?"),
    ("ROMANO", r"\b[IVXLCDM]+\b"),
    ("E", r"(?i:\be\b)"),
    ("A", r"\ba\b"),
    ("DO", r"(?i:\bd[oa]s?\b)"),
    ("VIRGULA", r","),
    ("PALAVRA", r"\w+"),
    ("SINAL", r"[^\w\s]"),
]


def dobrar(texto: str) -> str:
    """Tira o acento de cada letra sem mudar o tamanho do texto (posições iguais)."""
    return "".join(unicodedata.normalize("NFD", c)[0] for c in texto)


@dataclass(frozen=True)
class _Token:
    tipo: str
    texto: str
    inicio: int
    fim: int
    valor: str = ""


@dataclass
class _Entrada:
    paragrafo: str = "caput"
    inciso: str | None = None
    alinea: str | None = None


@dataclass
class _Spec:
    artigo: str
    entradas: list[_Entrada]
    inicio: int
    fim: int
    diploma: str | None = None
    sem_diploma: bool = False  # elíptica sem citação anterior
    ilegivel: bool = False  # brief 047: intervalo que não dá para abrir


@dataclass(frozen=True)
class Leitura:
    resolvidas: tuple[CitacaoResolvida, ...]
    nao_resolvidas: tuple[CitacaoNaoResolvida, ...]


@dataclass(frozen=True)
class Conferencia:
    item: ResultadoItem
    resolvidas: tuple[CitacaoResolvida, ...]
    nao_resolvidas: tuple[CitacaoNaoResolvida, ...]
    alertas: list[Alerta] = field(default_factory=list)
    perguntas: list[str] = field(default_factory=list)
    # Brief 047: as divergências que fecham todas as portas; fica de fora o artigo sem o
    # nome da lei, que reprova só petição nova e publicação.
    bloqueios: list[Divergencia] = field(default_factory=list)


@dataclass(frozen=True)
class Mencao:
    """Brief 047: a menção a norma que não é diploma da tabela."""

    trecho: str
    posicao: int
    especie: Literal["ato", "nome", "outra"] = "outra"


@dataclass(frozen=True)
class NormaLida:
    """Brief 056: uma norma de um texto do responsável, como o leitor a entendeu."""

    trecho: str
    diploma: str | None = None  # None: súmula, tema, julgado, jurisprudência
    artigo: str | None = None  # None: a lei sem artigo
    paragrafo: str | None = None
    inciso: str | None = None
    alinea: str | None = None


Chave = tuple[str, ...]


def chave_da_norma(n: NormaLida | NormaDoResponsavel) -> Chave:
    """O que faz de duas citações a mesma norma; sem a lei, só o texto igual."""
    if n.diploma is None:
        return ("", igualar(n.trecho))
    return (n.diploma, n.artigo or "", n.paragrafo or "", n.inciso or "", n.alinea or "")


def igualar(texto: str) -> str:
    """Sem acento, maiúscula nem espaço repetido."""
    return " ".join(dobrar(texto).lower().split())


# Como cada lei da lista dos lotes também é citada; os mesmos nomes de
# `scripts/conferir_normas.py`.
OUTRAS_FORMAS = {
    "CPP": ["Código de Processo Penal", "Decreto-Lei 3.689/1941"],
    "CP": ["Código Penal", "Decreto-Lei 2.848/1940"],
    "CLT": ["Consolidação das Leis do Trabalho", "Decreto-Lei 5.452/1943"],
    "CTN": ["Código Tributário Nacional", "Lei 5.172/1966"],
    "CTB": ["Código de Trânsito Brasileiro", "Lei 9.503/1997"],
    "LEP": ["Lei de Execução Penal", "Lei 7.210/1984"],
    "LINDB": ["Lei de Introdução às Normas do Direito Brasileiro", "Decreto-Lei 4.657/1942"],
    "Código Eleitoral": ["Lei 4.737/1965"],
    "ADCT": ["Ato das Disposições Constitucionais Transitórias"],
    "Lei 8.069/1990": ["ECA", "Estatuto da Criança e do Adolescente"],
    "Lei 10.741/2003": ["Estatuto da Pessoa Idosa", "Estatuto do Idoso"],
    "Lei 8.906/1994": ["Estatuto da Advocacia"],
    "Lei 8.245/1991": ["Lei do Inquilinato"],
    "Lei 11.340/2006": ["Lei Maria da Penha"],
}


def _diplomas_de_fora(
    nomes: Sequence[str | None], tabela: TabelaNormas | Sequence[Diploma]
) -> list[Diploma]:
    """As leis citadas pelo responsável que a tabela não tem, na forma dela."""
    da_tabela = tabela.diplomas if isinstance(tabela, TabelaNormas) else tabela
    ids = {d.id for d in da_tabela}
    return [
        Diploma(id=nome, nome=nome, formas=[nome, *OUTRAS_FORMAS.get(nome, [])])
        for nome in dict.fromkeys(nomes)
        if nome is not None and nome not in ids
    ]


def _forma(forma: str) -> str:
    partes = [re.escape(p) for p in dobrar(forma).split()]
    corpo = r"\s+".join(partes)
    sensivel = forma.isupper() or not any(c.islower() for c in forma)
    padrao = rf"(?<![\w/]){corpo}(?!\w)(?!/\d)"
    return padrao if sensivel else f"(?i:{padrao})"


_ATO_DA_TABELA = re.compile(
    r"(?P<especie>[A-Za-z][A-Za-z -]*?)\s+(?:n[.º°]*\s*)?(?P<numero>\d[\d.]*)/(?P<ano>\d{4})"
)


def _atos(formas: Sequence[tuple[str, str]]) -> dict[tuple[str, str, str], str]:
    """Brief 047: (espécie, número sem ponto, ano) → o diploma da tabela."""
    lidos = {}
    for forma, id_ in formas:
        m = _ATO_DA_TABELA.fullmatch(dobrar(forma))
        if m is not None:
            numero = m["numero"].replace(".", "")
            lidos[(m["especie"].lower(), numero, m["ano"])] = id_
    return lidos


def _regex_do_ato(especie: str, numero: str, ano: str) -> str:
    """ "Lei nº 8.078, de 11 de setembro de 1990", "Lei Federal n.º 8.078/90", "Lei 8.078"."""
    com_ponto = f"{int(numero):,}".replace(",", r"\.?")
    nome = r"\s+".join(re.escape(p) for p in especie.split())
    return (
        rf"(?i:(?<![\w-]){nome}(?:\s+federal)?\s+(?:n(?:\.\s?[º°]|[.º°])\s*)?{com_ponto}"
        rf"(?:/(?:{ano}|{ano[2:]})(?!\d)|{_DATA}{ano}\b|\s+de\s+{ano}\b"
        rf"|(?![\d/º°]|\.\d|{_DATA}\d|\s+de\s+\d{{4}})))"
    )


_DATA = r",?\s+de\s+\d{1,2}[º°]?\s+de\s+[a-z]+\s+de\s+"


def _padrao(diplomas: Sequence[Diploma]) -> tuple[re.Pattern[str], dict[str, str]]:
    return _padrao_das_formas(tuple((f, d.id) for d in diplomas for f in [*d.formas, d.nome]))


@functools.lru_cache(maxsize=8)
def _padrao_das_formas(
    lidas: tuple[tuple[str, str], ...],
) -> tuple[re.Pattern[str], dict[str, str]]:
    formas = sorted(lidas, key=lambda x: len(x[0]), reverse=True)
    grupos: list[str] = []
    ids: dict[str, str] = {}
    for tipo, regex in _FIXOS:
        grupos.append(f"(?P<{tipo}>{regex})")
    for i, (forma, id_) in enumerate(formas):
        nome = f"DIP{i}"
        ids[nome] = id_
        grupos.append(f"(?P<{nome}>{_forma(forma)})")
    for i, (ato, id_) in enumerate(_atos(formas).items()):
        nome = f"ATO{i}"
        ids[nome] = id_
        grupos.append(f"(?P<{nome}>{_regex_do_ato(*ato)})")
    for tipo, regex in _DEPOIS:
        grupos.append(f"(?P<{tipo}>{regex})")
    return re.compile("|".join(grupos)), ids


def _tokens(texto: str, diplomas: Sequence[Diploma]) -> list[_Token]:
    padrao, ids = _padrao(diplomas)
    tokens: list[_Token] = []
    for m in padrao.finditer(dobrar(texto)):
        tipo = m.lastgroup or "SINAL"
        valor = ""
        if tipo in ids:
            valor, tipo = ids[tipo], "DIPLOMA"
        elif tipo == "NUM":
            valor = m.group("num").replace(".", "") + (
                f"-{m.group('suf')}" if m.group("suf") else ""
            )
        elif tipo == "ALINEA":
            valor = m.group("letra")
        elif tipo == "ROMANO" and not _ROMANO.match(m.group()):
            tipo = "PALAVRA"
        tokens.append(_Token(tipo, texto[m.start() : m.end()], m.start(), m.end(), valor))
    tokens.append(_Token("FIM", "", len(texto), len(texto)))
    return _com_o_numero(texto, tokens)


def _com_o_numero(texto: str, tokens: Sequence[_Token]) -> list[_Token]:
    """Brief 061: "CDC – Lei 8.078/90" é uma lei só; o número não vale para o artigo que vem
    depois."""
    juntos: list[_Token] = []
    for t in tokens:
        if (
            t.tipo == "DIPLOMA"
            and len(juntos) > 1
            and juntos[-1].texto == "–"
            and (juntos[-2].tipo, juntos[-2].valor) == ("DIPLOMA", t.valor)
        ):
            juntos.pop()
            nome = juntos.pop()
            t = _Token("DIPLOMA", texto[nome.inicio : t.fim], nome.inicio, t.fim, t.valor)
        juntos.append(t)
    return juntos


def _int_romano(r: str) -> int:
    valores = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}
    total = 0
    for i, c in enumerate(r):
        v = valores[c]
        total += -v if i + 1 < len(r) and valores[r[i + 1]] > v else v
    return total


def _romano(n: int) -> str:
    pares = [
        (1000, "M"),
        (900, "CM"),
        (500, "D"),
        (400, "CD"),
        (100, "C"),
        (90, "XC"),
        (50, "L"),
        (40, "XL"),
        (10, "X"),
        (9, "IX"),
        (5, "V"),
        (4, "IV"),
        (1, "I"),
    ]
    saida = ""
    for valor, letras in pares:
        while n >= valor:
            saida += letras
            n -= valor
    return saida


def _intervalo(inicio: str, fim: str) -> list[str] | None:
    """Brief 047: "319" a "321" e "855-B" a "855-E", artigo por artigo. None: letra com
    números diferentes, de trás para a frente ou grande demais."""
    (n1, _, l1), (n2, _, l2) = inicio.partition("-"), fim.partition("-")
    if l1 or l2:
        if n1 != n2 or not l1 or not l2 or l1 > l2:
            return None
        return [f"{n1}-{chr(c)}" for c in range(ord(l1), ord(l2) + 1)]
    if len(n1) > 6 or len(n2) > 6 or not 0 <= int(n2) - int(n1) <= MAIOR_INTERVALO:
        return None
    return [str(n) for n in range(int(n1), int(n2) + 1)]


_DO_ARTIGO = ("PAR", "PARS", "UNICO", "CAPUT")


class _Leitor:
    def __init__(self, texto: str, diplomas: Sequence[Diploma]) -> None:
        self.texto = texto
        self.t = _tokens(texto, diplomas)
        self.usados: set[int] = set()
        self.ultimo_diploma: str | None = None
        self.ultimo_artigo: tuple[str, str] | None = None
        self.resolvidas: list[CitacaoResolvida] = []
        self.nao_resolvidas: list[CitacaoNaoResolvida] = []

    def tipo(self, i: int) -> str:
        return self.t[i].tipo if i < len(self.t) else "FIM"

    # --- partes do artigo -----------------------------------------------------

    def _romanos(self, j: int) -> tuple[list[str], int]:
        romanos = [self.t[j].texto]
        j += 1
        while True:
            if self.tipo(j) == "E" and self.tipo(j + 1) == "ROMANO":
                romanos.append(self.t[j + 1].texto)
                j += 2
            elif self.tipo(j) == "A" and self.tipo(j + 1) == "ROMANO":
                inicio, fim = _int_romano(romanos[-1]), _int_romano(self.t[j + 1].texto)
                romanos += [_romano(n) for n in range(inicio + 1, fim + 1)]
                if fim < inicio:  # brief 047: de trás para a frente, os dois são lidos
                    romanos.append(self.t[j + 1].texto)
                j += 2
            else:
                return romanos, j

    def _paragrafos(self, j: int, plural: bool) -> tuple[list[str], int]:
        numeros = [self.t[j].valor]
        j += 1
        while plural:
            if self.tipo(j) == "E" and self.tipo(j + 1) == "NUM":
                numeros.append(self.t[j + 1].valor)
                j += 2
            elif self.tipo(j) == "A" and self.tipo(j + 1) == "NUM":
                intervalo = _intervalo(numeros[-1], self.t[j + 1].valor)
                # Brief 047: o que não dá para abrir fica como está, e não se confirma.
                numeros += (intervalo or [f"{numeros[-1]} a {self.t[j + 1].valor}"])[
                    1 if intervalo else 0 :
                ]
                j += 2
            else:
                break
        return numeros, j

    def partes(self, j: int) -> tuple[list[_Entrada], int]:
        """Lê caput, parágrafos, incisos e alíneas; devolve as entradas e onde parou."""
        entradas: list[_Entrada] = []
        inicio_partes = {"CAPUT", "UNICO", "PAR", "PARS", "INCISO", "ROMANO", "ALINEA"}
        while True:
            k = j
            if self.tipo(k) == "VIRGULA":
                k += 1
            if self.tipo(k) == "E" and self.tipo(k + 1) in inicio_partes - {"ROMANO"}:
                k += 1
            tipo = self.tipo(k)
            if tipo == "CAPUT":
                entradas.append(_Entrada("caput"))
                j = k + 1
            elif tipo == "UNICO":
                entradas.append(_Entrada("unico"))
                j = k + 1
            elif tipo in ("PAR", "PARS") and self.tipo(k + 1) == "NUM":
                numeros, j = self._paragrafos(k + 1, tipo == "PARS")
                entradas += [_Entrada(n) for n in numeros]
            elif tipo == "ROMANO" or (tipo == "INCISO" and self.tipo(k + 1) == "ROMANO"):
                romanos, j = self._romanos(k + 1 if tipo == "INCISO" else k)
                if entradas and entradas[-1].inciso is None:
                    entradas[-1].inciso = romanos.pop(0)
                paragrafo = entradas[-1].paragrafo if entradas else "caput"
                entradas += [_Entrada(paragrafo, r) for r in romanos]
            elif tipo == "ALINEA":
                if not entradas:
                    entradas.append(_Entrada())
                entradas[-1].alinea = self.t[k].valor
                j = k + 1
            else:
                return entradas, j

    # --- diploma depois e antes -----------------------------------------------

    def diploma_depois(self, j: int) -> tuple[str | None, bool, bool, int]:
        """(diploma, é elíptica sem anterior, vale para o grupo todo, onde parou)."""
        k = j + 1 if self.tipo(j) == "VIRGULA" else j
        if self.tipo(k) == "DO" and self.tipo(k + 1) == "DIPLOMA":
            self.usados.add(k + 1)
            return self.t[k + 1].valor, False, False, k + 2
        if self.tipo(k) == "AMBOS" and self.tipo(k + 1) == "DIPLOMA":
            self.usados.add(k + 1)
            return self.t[k + 1].valor, False, True, k + 2
        if self.tipo(k) == "ELIP_DIPLOMA":
            self.usados.add(k)
            return self.ultimo_diploma, self.ultimo_diploma is None, False, k + 1
        return None, False, False, j

    def diploma_antes(self, i: int) -> tuple[str | None, bool]:
        k = i - 1
        while k >= 0 and (
            self.t[k].tipo in ("VIRGULA",)
            or self.t[k].texto == "("
            or (
                self.t[k].tipo in ("PALAVRA", "DO")
                and dobrar(self.t[k].texto).lower() in ANTES_DO_ARTIGO
            )
        ):
            k -= 1
        if k < 0 or k in self.usados:
            return None, False
        if self.t[k].tipo == "DIPLOMA":
            self.usados.add(k)
            return self.t[k].valor, False
        if self.t[k].tipo == "ELIP_DIPLOMA":
            self.usados.add(k)
            return self.ultimo_diploma, self.ultimo_diploma is None
        return None, False

    # --- emitir ---------------------------------------------------------------

    def emitir(self, specs: list[_Spec], inicio: int, fim: int) -> None:
        trecho = self.texto[inicio:fim]
        for s in specs:
            if s.diploma is None or s.ilegivel:
                self.nao_resolvidas.append(
                    CitacaoNaoResolvida(trecho=self.texto[s.inicio : s.fim], posicao=s.inicio)
                )
                continue
            for e in s.entradas or [_Entrada()]:
                self.resolvidas.append(
                    CitacaoResolvida(
                        diploma=s.diploma,
                        artigo=s.artigo,
                        paragrafo=e.paragrafo,
                        inciso=e.inciso,
                        alinea=e.alinea,
                        trecho=trecho,
                        posicao=inicio,
                    )
                )
            self.ultimo_diploma = s.diploma
            self.ultimo_artigo = (s.artigo, s.diploma)

    def _atribuir(self, specs: list[_Spec], diploma: str | None, falhou: bool) -> None:
        for s in specs:
            if s.diploma is None and not s.sem_diploma:
                s.diploma = diploma
                s.sem_diploma = falhou
        if diploma is not None:
            self.ultimo_diploma = diploma

    # --- grupos ---------------------------------------------------------------

    def grupo(self, i: int) -> int:
        """Lê um grupo que começa em "art."; devolve o índice seguinte."""
        if self.tipo(i + 1) != "NUM":
            palavra = dobrar(self.t[i + 1].texto).lower() if i + 1 < len(self.t) else ""
            if palavra in EXTENSO:
                fim = self.t[i + 1].fim
                self.nao_resolvidas.append(
                    CitacaoNaoResolvida(
                        trecho=self.texto[self.t[i].inicio : fim], posicao=self.t[i].inicio
                    )
                )
                return i + 2
            return i + 1
        specs: list[_Spec] = []
        j = i + 1
        fim = self.t[i].fim
        while True:
            num = self.t[j]
            if self.tipo(j + 1) == "A" and self.tipo(j + 2) == "NUM":
                ultimo = self.t[j + 2]
                artigos = _intervalo(num.valor, ultimo.valor)
                for artigo in artigos or [num.valor]:
                    specs.append(
                        _Spec(artigo, [], num.inicio, ultimo.fim, ilegivel=artigos is None)
                    )
                j += 3
            else:
                entradas, j = self.partes(j + 1)
                specs.append(_Spec(num.valor, entradas, self.t[i].inicio, self.t[j - 1].fim))
                self._marcar_o_que_nao_leu(specs[-1], j)
            fim = self.t[j - 1].fim
            diploma, falhou, _, depois = self.diploma_depois(j)
            if depois != j:
                self._atribuir(specs, diploma, falhou)
                j = depois
                j = self._partes_depois_da_lei(specs[-1], j)
                fim = self.t[j - 1].fim
            pulos = (
                (("VIRGULA", "NUM"), 1),
                (("E", "NUM"), 1),
                (("VIRGULA", "E", "NUM"), 2),
                (("E", "ART", "NUM"), 2),
                (("VIRGULA", "E", "ART", "NUM"), 3),
            )
            for padrao, salto in pulos:
                if all(self.tipo(j + n) == p for n, p in enumerate(padrao)):
                    j += salto
                    break
            else:
                break
        pendentes = [s for s in specs if s.diploma is None and not s.sem_diploma]
        if pendentes:
            diploma, falhou = self.diploma_antes(i)
            self._atribuir(pendentes, diploma, falhou)
        self.emitir(specs, self.t[i].inicio, fim)
        return j

    def _marcar_o_que_nao_leu(self, spec: _Spec, j: int) -> None:
        """Brief 047: "inciso oitavo" e "§ terceiro" não são lidos: o artigo não se confirma."""
        k = j + 1 if self.tipo(j) == "VIRGULA" else j
        if self.tipo(k) in ("INCISO", "PAR", "PARS") and self.tipo(k + 1) == "PALAVRA":
            spec.ilegivel = True

    def _partes_depois_da_lei(self, spec: _Spec, j: int) -> int:
        """Brief 047: "art. 300 do CPC, inciso XV": as partes escritas depois da lei são do
        artigo, salvo se pertencem ao que vem a seguir ("e § 2º do mesmo artigo")."""
        entradas, depois = self.partes(j)
        self._marcar_o_que_nao_leu(spec, j)
        if not entradas or self.tipo(depois) in ("ELIP_ARTIGO", "DO"):
            return j
        spec.entradas += entradas
        return depois

    def _de_dentro_para_fora(self, entradas: list[_Entrada], j: int) -> int:
        """Brief 056: "alínea a do inciso II do § 1º do art. 5º": cada parte escrita depois
        completa as que vieram antes."""
        while self.tipo(j) == "DO" and self.tipo(j + 1) in ("INCISO", *_DO_ARTIGO):
            de_fora, depois = self.partes(j + 1)
            if len(de_fora) != 1:
                break
            for e in entradas:
                e.inciso = e.inciso or de_fora[0].inciso
                if e.paragrafo == "caput":
                    e.paragrafo = de_fora[0].paragrafo
            j = depois
        return j

    def prefixo(self, i: int) -> int:
        """ "§ 3º do art. 218", "o inciso VIII do art. 6º", "§ 2º do mesmo artigo"."""
        entradas, j = self.partes(i - 1 if self.tipo(i - 1) == "VIRGULA" else i)
        if not entradas:
            return i + 1
        j = self._de_dentro_para_fora(entradas, j)
        inicio = self.t[i].inicio
        if self.tipo(j) == "ELIP_ARTIGO":
            fim = self.t[j].fim
            if self.ultimo_artigo is None:
                self.nao_resolvidas.append(
                    CitacaoNaoResolvida(trecho=self.texto[inicio:fim], posicao=inicio)
                )
                return j + 1
            artigo, anterior = self.ultimo_artigo
            self.emitir([_Spec(artigo, entradas, inicio, fim, anterior)], inicio, fim)
            return j + 1
        if self.tipo(j) == "DO" and self.tipo(j + 1) == "ART" and self.tipo(j + 2) == "NUM":
            num = self.t[j + 2]
            spec = _Spec(num.valor, entradas, inicio, num.fim)
            fim = num.fim
            diploma, falhou, _, depois = self.diploma_depois(j + 3)
            if depois != j + 3:
                self._atribuir([spec], diploma, falhou)
                fim = self.t[depois - 1].fim
            else:
                diploma, falhou = self.diploma_antes(i)
                self._atribuir([spec], diploma, falhou)
            self.emitir([spec], inicio, fim)
            return max(depois, j + 3)
        return i + 1

    def ler(self) -> Leitura:
        i = 0
        while i < len(self.t):
            tipo = self.t[i].tipo
            if tipo == "ART":
                i = self.grupo(i)
            elif tipo in ("INCISO", "ALINEA", *_DO_ARTIGO):
                i = self.prefixo(i)
            else:
                i += 1
        return Leitura(tuple(self.resolvidas), tuple(self.nao_resolvidas))


def ler(texto: str, tabela: TabelaNormas | Sequence[Diploma]) -> Leitura:
    """Todas as citações do texto, na ordem, resolvidas ou não."""
    diplomas = tabela.diplomas if isinstance(tabela, TabelaNormas) else list(tabela)
    return _Leitor(texto, diplomas).ler()


# ---------------------------------------------------------------------------
# Conferência contra a tabela
# ---------------------------------------------------------------------------


def _artigo(artigo: str) -> str:
    m = re.match(r"\s*(\d[\d.]*)\s*[º°o]?\s*(?:-\s*([A-Za-z]))?", artigo)
    if m is None:
        return artigo.strip()
    return m.group(1).replace(".", "") + (f"-{m.group(2).upper()}" if m.group(2) else "")


def _paragrafo(paragrafo: str) -> str:
    texto = dobrar(paragrafo).strip().lower()
    if texto in ("", "caput"):
        return "caput"
    if "unico" in texto:
        return "unico"
    numero = re.search(r"\d+", texto)
    return numero.group() if numero else texto


def chave(dispositivo: Dispositivo) -> tuple[str, str, str]:
    """Diploma, artigo e parágrafo do dispositivo, na forma da citação resolvida."""
    return (dispositivo.diploma, _artigo(dispositivo.artigo), _paragrafo(dispositivo.paragrafo))


def pergunta(citacao: CitacaoNaoResolvida) -> str:
    return (
        f'A peça cita "{citacao.trecho}" (posição {citacao.posicao}) sem que o programa '
        "reconheça o diploma. A que dispositivo se refere, e ele está no trecho da tabela "
        "do tipo?"
    )


def _tem_as_partes(citacao: CitacaoResolvida, dispositivos: Sequence[Dispositivo]) -> bool:
    """Brief 047: o inciso e a alínea estão escritos no texto conferido do dispositivo."""
    if citacao.inciso is None and citacao.alinea is None:
        return True
    for d in dispositivos:
        texto = dobrar(d.texto_vigente)
        if citacao.inciso is not None:
            comeco = re.search(rf"(?<![\w-]){citacao.inciso}\s*[-–—]", texto)
            if comeco is None:
                continue
            # A alínea é a do inciso: vale só até o inciso seguinte.
            proximo = re.compile(r"(?<![\w-])[IVXLCDM]+\s*[-–—]").search(texto, comeco.end())
            texto = texto[comeco.end() : proximo.start() if proximo else len(texto)]
        if citacao.alinea is None or re.search(rf"(?<!\w){citacao.alinea.lower()}\)", texto):
            return True
    return False


# --- menção a norma, com ou sem artigo (brief 047) ----------------------------

_FORA_DA_LEITURA = re.compile(r"<!--.*?-->|\[[^\]\n]*\]", re.S)
_NUMERO = r"(?:n(?:\.\s?[º°o](?!\w)|[.º°])\s*|numero\s+)"
_QUALIDADES = (
    r"(?:federal|estadual|distrital|municipal|ordinaria|normativ[ao]|conjunt[ao]"
    r"|administrativ[ao]|legislativo|civel|repetitivo)"
)
# "Resolução do Contrato nº 12" fala de um contrato, não de uma norma.
_NAO_E_ORGAO = r"(?!(?i:contrato|acordo|recurso|processo|termo|pedido|negocio)\b)"
_ORGAO = (
    r"(?:d[aeo]s?\s+)?" + _NAO_E_ORGAO + r"[A-Z][\w./-]*"
    r"(?:\s+(?:d[aeo]s?\s+|e\s+)?" + _NAO_E_ORGAO + r"[A-Z][\w./-]*){0,6}"
)
_MEIO = (
    rf"(?:\s+(?i:{_QUALIDADES})){{0,2}}"
    rf"(?:\s+(?i:{_NUMERO})?|\s*-\s*|\s+{_ORGAO}\s*,?\s+(?i:{_NUMERO})"
    rf"|\s+(?:d[aeo]s?\s+)?[A-Z][A-Z/-]+(?:-\d+)?\s+)"
)
_ALGARISMOS = r"(?P<numero>\d+(?:\.\d{3})*)(?!\d|\s?[º°])"
_ANO = (
    r"(?:\s?/\s?(?P<ano>\d{4}|\d{2})(?!\d)"
    r"|(?i:,?\s+de(?:\s+\d{1,2}[º°]?\s+de\s+[a-z]+\s+de)?)\s+(?P<data>\d{4})\b)?"
)
_OUTRO_ATO = re.compile(
    rf"\s*(?:,|\be\b|\bou\b)\s*(?i:{_NUMERO})?{_ALGARISMOS}"
    r"\s?/\s?(?P<ano>\d{4}|\d{2})(?!\d)"
)
_FIM_DA_FRASE = re.compile(r"[.!?;](?=[*\"”)]*\s+[*\"“(]*[A-Z]|\s*$)|\n", re.M)


def _palavras(forma: str, plural: bool = True) -> str:
    """A forma como expressão: sigla na grafia exata; palavra sem maiúscula nem acento,
    também no plural."""
    partes = dobrar(forma).split()
    if forma.isupper():
        return r"\s+".join(re.escape(p) for p in partes)
    lidas = []
    for p in partes:
        p = re.escape(p)
        if plural and p.endswith("cao"):
            p = f"{p[:-2]}(?:ao|oes)"
        elif plural and not p.endswith("s") and len(p) > 2:
            p += "s?"
        lidas.append(p)
    return "(?i:" + r"\s+".join(lidas) + ")"


def _uma_de(formas: Sequence[str], plural: bool = True) -> str:
    return "|".join(_palavras(f, plural) for f in sorted(formas, key=len, reverse=True))


def _qualidade(forma: str) -> str:
    """ "pacífica" também acha "pacífico" e "pacíficas"."""
    lida = dobrar(forma).lower()
    return (f"{lida[:-1]}[ao]" if lida[-1] in "ao" else lida) + "s?"


@dataclass(frozen=True)
class _Mencoes:
    atos: re.Pattern[str]
    nomes: re.Pattern[str]
    enunciados: re.Pattern[str]
    julgados: re.Pattern[str]
    jurisprudencia: re.Pattern[str]
    da_jurisprudencia: re.Pattern[str]


@functools.lru_cache(maxsize=8)
def _expressoes(formas_json: str) -> _Mencoes:
    f = FormasDeNorma.model_validate_json(formas_json)
    termos = "|".join(f"{dobrar(x).lower().removesuffix('s')}s?" for x in f.jurisprudencia)
    qualidades = "|".join(_qualidade(x) for x in f.qualidades)
    return _Mencoes(
        atos=re.compile(rf"(?<![\w-])(?P<especie>{_uma_de(f.atos)}){_MEIO}{_ALGARISMOS}{_ANO}"),
        nomes=re.compile(rf"(?<!\w)(?:{_uma_de(f.nomes, plural=False)})(?!\w)"),
        enunciados=re.compile(rf"(?<![\w-])(?:{_uma_de(f.enunciados)}){_MEIO}{_ALGARISMOS}"),
        julgados=re.compile(
            rf"(?<![\w/-])(?:{'|'.join(map(re.escape, f.julgados))})"
            rf"(?:\s+(?i:{_NUMERO})?|\s*-\s*){_ALGARISMOS}(?:/[A-Z]{{2}}\b)?"
        ),
        jurisprudencia=re.compile(rf"(?i:\b(?:{termos})\b)"),
        da_jurisprudencia=re.compile(
            rf"(?i:\b(?:{qualidades})\b)|(?<!\w)(?:{_uma_de(f.tribunais, plural=False)})(?!\w)"
        ),
    )


def _frases(texto: str) -> Iterator[tuple[int, int]]:
    inicio = 0
    for m in _FIM_DA_FRASE.finditer(texto):
        yield inicio, m.end()
        inicio = m.end()
    yield inicio, len(texto)


def _singular(especie: str) -> str:
    lida = " ".join(p.removesuffix("s") for p in especie.lower().split())
    return re.sub(r"coe(?=$| )", "cao", lida)


def fora_da_lista(
    texto: str, tabela: TabelaNormas | Sequence[Diploma], formas: FormasDeNorma
) -> list[Mencao]:
    """Brief 047: toda menção a norma que não é diploma da tabela, com ou sem artigo, na
    ordem do texto. Marcadores de elemento e campos entre colchetes não são lidos."""
    diplomas = tabela.diplomas if isinstance(tabela, TabelaNormas) else list(tabela)
    lido = _FORA_DA_LEITURA.sub(lambda m: re.sub(r"[^\n]", " ", m.group()), dobrar(texto))
    da_tabela = [(t.inicio, t.fim) for t in _tokens(lido, diplomas) if t.tipo == "DIPLOMA"]
    e = _expressoes(formas.model_dump_json())
    atos = _atos([(f, d.id) for d in diplomas for f in [*d.formas, d.nome]])
    achados: list[tuple[int, int]] = []
    especies: dict[tuple[int, int], Literal["ato", "nome", "outra"]] = {}

    def na_tabela(especie: str, m: re.Match[str]) -> bool:
        ano = m["ano"] or m.groupdict().get("data")
        numero = m["numero"].replace(".", "")
        return any(
            (especie, numero) == (e_, n_) and (ano is None or ano in (a_, a_[2:]))
            for e_, n_, a_ in atos
        )

    for m in e.atos.finditer(lido):
        especie = _singular(m["especie"])
        if not na_tabela(especie, m):
            achados.append(m.span())
            especies[m.span()] = "ato"
        fim = m.end()
        # "Leis 8.078/1990 e 99.999/2030": cada número da lista é conferido.
        while (outro := _OUTRO_ATO.match(lido, fim)) is not None:
            if not na_tabela(especie, outro):
                achados.append((outro.start("numero"), outro.end()))
            fim = outro.end()
    for padrao in (e.nomes, e.enunciados, e.julgados):
        achados += [m.span() for m in padrao.finditer(lido)]
    especies |= {m.span(): "nome" for m in e.nomes.finditer(lido)}
    for inicio, fim in _frases(lido):
        termo = e.jurisprudencia.search(lido, inicio, fim)
        quem = e.da_jurisprudencia.search(lido, inicio, fim)
        if termo is not None and quem is not None:
            achados.append((min(termo.start(), quem.start()), max(termo.end(), quem.end())))
    mencoes: list[Mencao] = []
    ate = -1
    for inicio, fim in sorted(set(achados), key=lambda x: (x[0], -x[1])):
        if fim <= ate or any(a <= inicio and fim <= b for a, b in da_tabela):
            continue  # já dito por uma menção maior, ou diploma da tabela
        especie_ = especies.get((inicio, fim), "outra")
        mencoes.append(Mencao(texto[inicio:fim], inicio, especie_))
        ate = max(ate, fim)
    return mencoes


# "Súmula 532" é de um tribunal: o texto igual vai até o nome dele.
_DONO = re.compile(
    r"[ \t]*\([ \t]*[A-Z]{2,}[ \t]*\)"
    r"|(?:[ \t]+(?i:da[ \t]+repercussao[ \t]+geral))?[ \t]+d[aeo]s?[ \t]+[A-Z][\w/-]*"
    r"(?:[ \t]+(?:d[aeo]s?[ \t]+)?[A-Z][\w/-]*)*"
)


def _com_o_dono(texto: str, m: Mencao) -> str:
    fim = m.posicao + len(m.trecho)
    dono = _DONO.match(dobrar(texto), fim)
    return texto[m.posicao : dono.end() if dono is not None else fim]


def chave_da_citacao(c: CitacaoResolvida) -> Chave:
    return (c.diploma, c.artigo, c.paragrafo, c.inciso or "", c.alinea or "")


def conferir(
    texto: str,
    tabela: TabelaNormas,
    formas: FormasDeNorma,
    do_responsavel: Sequence[NormaDoResponsavel] = (),
) -> Conferencia:
    """`citacao_fora_da_tabela`: reprova tudo o que não se confirma na tabela (brief 047) nem
    nas normas do responsável (brief 056), exatamente como ele as citou.
    A citação não resolvida continua também como alerta e pergunta ao checklist."""
    diplomas = [*tabela.diplomas, *_diplomas_de_fora([n.diploma for n in do_responsavel], tabela)]
    dele = {chave_da_norma(n) for n in do_responsavel}
    leitura = ler(texto, diplomas)
    por_chave: dict[tuple[str, str, str], list[Dispositivo]] = {}
    for d in tabela.dispositivos:
        por_chave.setdefault(chave(d), []).append(d)
    achadas: list[tuple[int, Divergencia]] = []
    vistos: set[tuple[object, ...]] = set()
    for c in leitura.resolvidas:
        if chave_da_citacao(c) in dele:
            continue
        dispositivos = por_chave.get((c.diploma, c.artigo, c.paragrafo))
        onde = f"{c.diploma}, art. {c.artigo}, {c.paragrafo}"
        # Uma divergência por dispositivo; por inciso, só quando o dispositivo existe.
        marca: tuple[object, ...] = (c.posicao, c.diploma, c.artigo, c.paragrafo)
        if dispositivos is None:
            regra, ficha = "citação fora da tabela", f"{onde}: não está na tabela {tabela.versao}"
        elif not _tem_as_partes(c, dispositivos):
            marca = (*marca, c.inciso, c.alinea)
            partes = [f"inciso {c.inciso}"] if c.inciso else []
            partes += [f"alínea {c.alinea}"] if c.alinea else []
            regra = SEM_INCISO
            ficha = f"{onde}: o texto da tabela {tabela.versao} não traz {', '.join(partes)}"
        else:
            continue
        if marca not in vistos:
            vistos.add(marca)
            achadas.append((c.posicao, Divergencia(regra=regra, extraido=c.trecho, ficha=ficha)))
    for f in fora_da_lista(texto, diplomas, formas):
        if ("", igualar(_com_o_dono(texto, f))) in dele:
            continue
        ficha = f"não está na tabela {tabela.versao}"
        achadas.append(
            (f.posicao, Divergencia(regra=FORA_DA_TABELA, extraido=f.trecho, ficha=ficha))
        )
    bloqueios = [d for _, d in sorted(achadas, key=lambda x: x[0])]
    sem_lei = {
        n.posicao: Divergencia(
            regra=SEM_LEI, extraido=n.trecho, ficha="diga de qual lei da tabela é o artigo"
        )
        for n in leitura.nao_resolvidas
    }
    divergencias = [*bloqueios, *sem_lei.values()]
    item = ResultadoItem(
        item=ITEM,
        resposta="nao_passa" if divergencias else "passa",
        quem="programa",
        trecho="; ".join(d.extraido for d in divergencias) or "toda norma citada está na tabela",
        divergencias=divergencias,
    )
    alertas = [
        Alerta(item=ITEM, origem="citacoes.py", texto=f"citação não reconhecida: {n.trecho}")
        for n in leitura.nao_resolvidas
    ]
    return Conferencia(
        item=item,
        resolvidas=leitura.resolvidas,
        nao_resolvidas=leitura.nao_resolvidas,
        alertas=alertas,
        perguntas=[pergunta(n) for n in leitura.nao_resolvidas],
        bloqueios=bloqueios,
    )


# ---------------------------------------------------------------------------
# As portas por onde o texto entra (brief 047)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Normas:
    """A tabela conferida, as normas do responsável e as formas de citar, lidas juntas."""

    tabela: TabelaNormas
    formas: FormasDeNorma
    do_responsavel: tuple[NormaDoResponsavel, ...] = ()  # brief 056

    @property
    def diplomas(self) -> list[Diploma]:
        """As leis da tabela e as que só o responsável citou."""
        de_fora = _diplomas_de_fora([n.diploma for n in self.do_responsavel], self.tabela)
        return [*self.tabela.diplomas, *de_fora]

    def conferir(self, texto: str) -> Conferencia:
        return conferir(texto, self.tabela, self.formas, self.do_responsavel)

    def cita(self, texto: str) -> bool:
        """Brief 056: o texto cita alguma norma, qualquer que seja, com ou sem artigo."""
        leitura = ler(texto, self.diplomas)
        return bool(
            leitura.resolvidas
            or leitura.nao_resolvidas
            or fora_da_lista(texto, self.diplomas, self.formas)
            or any(t.tipo == "DIPLOMA" for t in _tokens(texto, self.diplomas))
        )

    def bloqueadas(self, texto: str) -> list[str]:
        """Os trechos com norma fora da lista: o que os traz não entra por porta nenhuma."""
        return [d.extraido for d in self.conferir(texto).bloqueios]

    def sem_as_de_fora(self, texto: str) -> str:
        """O texto da ficha sem as frases que citam norma que não está na tabela, ou artigo
        sem dizer de qual lei; vazio, se nada sobra."""
        lida = self.conferir(texto)
        trechos = [d.extraido for d in lida.item.divergencias]
        frases = [f.strip() for f in re.split(r"(?<=;)|(?<=[^t]\.)\s+(?=[A-ZÀ-Ú])", texto)]
        ficam = [f for f in frases if f and not any(x in f for x in trechos)]
        return " ".join(ficam).rstrip("; ")


def que_valem(linhas: Sequence[NormaDoResponsavel]) -> tuple[NormaDoResponsavel, ...]:
    """Brief 056: uma linha por norma que alguma correção em vigor ainda usa."""
    ultimas = {(n.correcao, chave_da_norma(n)): n for n in linhas}
    valem: dict[Chave, NormaDoResponsavel] = {}
    for n in ultimas.values():
        if n.situacao == "entrou":
            valem.setdefault(chave_da_norma(n), n)
    return tuple(valem.values())


def normas(
    arquivos: Arquivos, do_responsavel: Sequence[NormaDoResponsavel] | None = None
) -> Normas:
    """O ponto único de leitura: a tabela da fábrica mais as normas do responsável que valem
    agora ou, com `do_responsavel`, as que valiam na abertura de uma rodada."""
    if do_responsavel is None:
        do_responsavel = que_valem(arquivos.ler_linhas(DO_RESPONSAVEL, NormaDoResponsavel))
    return Normas(
        arquivos.ler_json(TABELA, TabelaNormas),
        arquivos.ler_json(FORMAS, FormasDeNorma),
        tuple(do_responsavel),
    )


# ---------------------------------------------------------------------------
# O que o responsável cita (brief 056)
# ---------------------------------------------------------------------------


def _e_o_diploma(trecho: str, diploma: Diploma) -> bool:
    lidos = [t for t in _tokens(trecho, [diploma]) if t.tipo != "FIM"]
    return len(lidos) == 1 and lidos[0].tipo == "DIPLOMA"


def _diploma_da_mencao(m: Mencao, conhecidos: Sequence[Diploma], formas: FormasDeNorma) -> Diploma:
    """A lei da lista dos lotes, se for uma delas; senão, a que ele escreveu, na forma mais
    curta ("Lei 99.999/2030") quando ela diz o mesmo."""
    achado = next((d for d in conhecidos if _e_o_diploma(m.trecho, d)), None)
    if achado is not None:
        return achado
    nome = m.trecho
    lido = _expressoes(formas.model_dump_json()).atos.fullmatch(dobrar(m.trecho))
    if lido is not None and len(ano := lido["ano"] or lido["data"] or "") == 4:
        especie = m.trecho[lido.start("especie") : lido.end("especie")]
        curto = f"{especie} {lido['numero']}/{ano}"
        if _e_o_diploma(m.trecho, Diploma(id=curto, nome=curto, formas=[curto])):
            nome = curto
    return Diploma(id=nome, nome=nome, formas=[nome])


def lidas(
    texto: str,
    tabela: TabelaNormas,
    formas: FormasDeNorma,
    conhecidos: Sequence[Diploma] = (),
) -> list[NormaLida]:
    """Toda norma citada no texto, uma vez cada, na ordem. `conhecidos`: as leis de fora da
    tabela que já têm nome. O artigo sem o nome da lei não identifica norma e fica de fora."""
    mencoes = fora_da_lista(texto, tabela, formas)
    das_mencoes = {
        m.posicao: _diploma_da_mencao(m, conhecidos, formas)
        for m in mencoes
        if m.especie != "outra"
    }
    diplomas = {d.id: d for d in [*tabela.diplomas, *das_mencoes.values()]}
    achadas: list[tuple[int, NormaLida]] = []
    com_artigo: list[tuple[int, int]] = []
    for c in ler(texto, list(diplomas.values())).resolvidas:
        com_artigo.append((c.posicao, c.posicao + len(c.trecho)))
        norma = NormaLida(c.trecho, c.diploma, c.artigo, c.paragrafo, c.inciso, c.alinea)
        achadas.append((c.posicao, norma))
    for m in mencoes:
        diploma = das_mencoes.get(m.posicao)
        if diploma is None:
            achadas.append((m.posicao, NormaLida(_com_o_dono(texto, m))))
        elif not any(a <= m.posicao < b for a, b in com_artigo):
            achadas.append((m.posicao, NormaLida(m.trecho, diploma.id)))
    unicas: dict[Chave, NormaLida] = {}
    for _, norma in sorted(achadas, key=lambda x: x[0]):
        unicas.setdefault(chave_da_norma(norma), norma)
    return list(unicas.values())


def na_tabela(norma: NormaLida, tabela: TabelaNormas) -> Dispositivo | None:
    """O dispositivo da tabela da fábrica que confirma a norma, com o inciso e a alínea."""
    if norma.diploma is None or norma.artigo is None or norma.paragrafo is None:
        return None
    citacao = CitacaoResolvida(
        diploma=norma.diploma,
        artigo=norma.artigo,
        paragrafo=norma.paragrafo,
        inciso=norma.inciso,
        alinea=norma.alinea,
        trecho=norma.trecho,
        posicao=0,
    )
    onde = (norma.diploma, norma.artigo, norma.paragrafo)
    return next(
        (d for d in tabela.dispositivos if chave(d) == onde and _tem_as_partes(citacao, [d])), None
    )


_DELAS = re.compile(
    r"(?:Lei|LC|LEP|LINDB|LGPD|CLT|CF|Constituicao|Consolidacao|Resolucao|Portaria|Medida|MP"
    r"|Emenda|EC|Instrucao|IN|Circular|Deliberacao|Norma|NR|Convencao)\b",
    re.IGNORECASE,
)


def rotulo(n: NormaLida | NormaDoResponsavel, tabela: TabelaNormas) -> str:
    """ "art. 39, III, do CDC", para a página, o relatório e os pedidos à IA."""
    if n.diploma is None:
        return n.trecho
    lei = next((d.formas[0] for d in tabela.diplomas if d.id == n.diploma), n.diploma)
    if n.artigo is None:
        return lei
    partes = [f"art. {_ordinal(n.artigo)}"]
    if n.paragrafo == "unico":
        partes.append("parágrafo único")
    elif n.paragrafo not in (None, "caput"):
        partes.append(f"§ {_ordinal(n.paragrafo or '')}")
    partes += [n.inciso] if n.inciso else []
    partes += [f"alínea {n.alinea}"] if n.alinea else []
    liga = "da" if _DELAS.match(dobrar(lei)) else "do"
    return f"{', '.join(partes)}{',' if len(partes) > 1 else ''} {liga} {lei}"


def _ordinal(numero: str) -> str:
    return f"{numero}º" if numero.isdigit() and int(numero) < 10 else numero
