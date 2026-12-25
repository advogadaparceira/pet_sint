"""Confere as normas contra o texto oficial, sem IA (brief 047, parte f).

    uv run python scripts/conferir_normas.py --tabela
    uv run python scripts/conferir_normas.py --lotes <pasta> [--precedentes <arquivo.jsonl>]

`--tabela`: cada dispositivo de `dados/normas/tabela_normas.json` existe na página oficial
(campo `fonte`), e cada pedaço do texto conferido está nela. `--lotes`: o artigo, o
parágrafo, o inciso e a alínea citados nas petições `conferida` existem na página oficial.
`--precedentes`: cada súmula e tema está na exportação do claw_precedentes, em vigor.

Não usa a API nem o modelo local, não muda petição e não faz parte da fábrica. Baixa uma
página por vez, com 3 segundos entre elas, e guarda a cópia do dia. O relatório sai em
`saida/normas_oficiais/<data>/`. Na dúvida, o resultado é "não provada", nunca
"confirmada". Termina com 1 quando há norma que não existe, revogada ou cancelada.
"""

from __future__ import annotations

import argparse
import csv
import datetime
import hashlib
import json
import re
import sys
import time
import urllib.request
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ) not in sys.path:  # rodado como arquivo, fora do pacote
    sys.path.insert(0, str(RAIZ))

from fabrica.comum.formatos import Diploma, FormasDeNorma, TabelaNormas  # noqa: E402
from fabrica.conferencia import citacoes  # noqa: E402

PAUSA_SEGUNDOS = 3
ESPERA_SEGUNDOS = 60
CONFIRMADA = "confirmada"
NAO_EXISTE = "não existe"
REVOGADA = "revogada ou cancelada"
NAO_PROVADA = "não provada"
LISTAS = (NAO_EXISTE, REVOGADA, NAO_PROVADA, CONFIRMADA)

Baixar = Callable[[str], bytes]

# Como as petições chamam os diplomas que a lista dos lotes traz pela sigla ou pelo número.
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
TRIBUNAIS = {
    "STJ": "Superior Tribunal de Justiça",
    "STF": "Supremo Tribunal Federal",
    "TST": "Tribunal Superior do Trabalho",
    "TNU": "Turma Nacional de Uniformização",
    "TSE": "Tribunal Superior Eleitoral",
    "TCU": "Tribunal de Contas da União",
}


# ---------------------------------------------------------------------------
# A página oficial
# ---------------------------------------------------------------------------

_RISCADO = {"strike", "s", "del"}
_BLOCO = {"p", "br", "div", "tr", "td", "li", "h1", "h2", "h3", "h4", "h5", "table", "blockquote"}
_MUDO = {"script", "style", "head", "title"}
_SEM_FIM = {"br", "img", "hr", "input", "meta", "link", "col", "area", "base", "wbr"}


class _Texto(HTMLParser):
    """O texto em linhas, com e sem o que está riscado."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.limpo: list[str] = []
        self.inteiro: list[str] = []
        self.abertas: list[tuple[str, bool]] = []  # etiqueta e se risca

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in _BLOCO:
            self._por("\n", False)
        if tag == "p":  # um parágrafo novo fecha o anterior, mesmo sem a etiqueta de fim
            self._fechar("p")
        if tag not in _SEM_FIM:
            estilo = (dict(attrs).get("style") or "").replace(" ", "").lower()
            self.abertas.append((tag, tag in _RISCADO or "line-through" in estilo))

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in _BLOCO:
            self._por("\n", False)

    def handle_endtag(self, tag: str) -> None:
        self._fechar(tag)
        if tag in _BLOCO:
            self._por("\n", False)

    def _fechar(self, tag: str) -> None:
        for i in range(len(self.abertas) - 1, -1, -1):
            if self.abertas[i][0] == tag:
                # Só fecha esta: as páginas do Planalto trocam a ordem das etiquetas, e um
                # riscado aberto não pode acabar porque um parágrafo acabou.
                del self.abertas[i]
                return

    def handle_data(self, data: str) -> None:
        if any(tag in _MUDO for tag, _ in self.abertas):
            return
        self._por(re.sub(r"\s+", " ", data), any(risca for _, risca in self.abertas))

    def _por(self, texto: str, riscado: bool) -> None:
        self.inteiro.append(texto)
        if not riscado:
            self.limpo.append(texto)


def _decodificar(conteudo: bytes) -> str:
    try:
        return conteudo.decode("utf-8")
    except UnicodeDecodeError:
        return conteudo.decode("cp1252", errors="replace")


def _linhas(partes: Iterable[str]) -> str:
    texto = "".join(partes).replace("\xad", "").replace("\xa0", " ")
    return "\n".join(li for x in texto.split("\n") if (li := " ".join(x.split())))


_ORDINAL = r"\s*(?:[ºª°]|o\b|O\b)?"
_ARTIGO = re.compile(
    rf"^Art(?:igo)?\.?\s*(\d+(?:\.\d{{3}})*){_ORDINAL}(?:\s*[-–]\s*([A-Z]{{1,2}})(?![a-zA-Z]))?",
    re.M,
)
_PARAGRAFO = re.compile(
    rf"^(?:§\s*(\d+){_ORDINAL}(?:\s*[-–]\s*([A-Z])(?![a-zA-Z]))?|(Par[áa]grafo\s+[úu]nico))",
    re.M | re.I,
)
_INCISO = re.compile(r"(?:^|(?<=[;:.,]\s))([IVXLCDM]+(?:-[A-Z])?)\s*[-–—]", re.M)
_ALINEA = re.compile(r"(?:^|(?<=[;:.,]\s))([a-z])\s?\)", re.M)
_REVOGADO = re.compile(r"^[\s.:\-–—()]*(revogad[oa]|vetad[oa])", re.I)
_ADCT = re.compile(r"^ATO DAS DISPOSI[ÇC][ÕO]ES CONSTITUCIONAIS TRANSIT[ÓO]RIAS", re.M | re.I)


def _dividir(padrao: re.Pattern[str], texto: str) -> tuple[str, list[tuple[re.Match[str], str]]]:
    """O que vem antes do primeiro achado, e cada achado com o texto até o seguinte."""
    achados = list(padrao.finditer(texto))
    if not achados:
        return texto, []
    fins = [m.start() for m in achados[1:]] + [len(texto)]
    return texto[: achados[0].start()], [
        (m, texto[m.end() : fim]) for m, fim in zip(achados, fins, strict=True)
    ]


Artigos = dict[str, list[dict[str, str]]]


def _artigos(texto: str) -> Artigos:
    """Artigo → os textos com esse número na página, cada um por parágrafo."""
    lidos: Artigos = defaultdict(list)
    for m, corpo in _dividir(_ARTIGO, texto)[1]:
        numero = m[1].replace(".", "") + (f"-{m[2]}" if m[2] else "")
        caput, paragrafos = _dividir(_PARAGRAFO, corpo)
        partes = {"caput": caput}
        for p, dentro in paragrafos:
            nome = "unico" if p[3] else p[1] + (f"-{p[2].upper()}" if p[2] else "")
            partes.setdefault(nome, dentro)
        lidos[numero].append(partes)
    return dict(lidos)


@dataclass(frozen=True)
class Citada:
    artigo: str
    paragrafo: str
    inciso: str | None = None
    alinea: str | None = None

    def __str__(self) -> str:
        numero, _, letra = self.artigo.partition("-")
        ponto = f"{int(numero):,}".replace(",", ".") if numero.isdigit() else numero
        texto = f"art. {ponto}" + ("º" if numero.isdigit() and int(numero) < 10 else "")
        texto += f"-{letra}" if letra else ""
        if self.paragrafo == "unico":
            texto += ", parágrafo único"
        elif self.paragrafo != "caput":
            texto += f", § {self.paragrafo}"
        texto += f", {self.inciso}" if self.inciso else ""
        return texto + (f", {self.alinea}" if self.alinea else "")


def _nos_artigos(artigos: Artigos, c: Citada) -> str:
    """`CONFIRMADA`, `REVOGADA` ou `NAO_EXISTE`, no texto de um artigo."""
    situacao = NAO_EXISTE
    for partes in artigos.get(c.artigo, []):
        caput = partes["caput"]
        if _REVOGADO.match(caput) and len(partes) == 1:
            situacao = REVOGADA
            continue
        dentro = partes.get(c.paragrafo)
        niveis = [dentro]
        if dentro is not None and c.inciso is not None:
            incisos = {m[1]: t for m, t in reversed(_dividir(_INCISO, dentro)[1])}
            dentro = incisos.get(c.inciso)
            niveis.append(dentro)
        if dentro is not None and c.alinea is not None:
            alineas = {m[1]: t for m, t in reversed(_dividir(_ALINEA, dentro)[1])}
            dentro = alineas.get(c.alinea.lower())
            niveis.append(dentro)
        if any(n is not None and _REVOGADO.match(n) for n in niveis):
            situacao = REVOGADA
        elif dentro is not None:
            return CONFIRMADA
    return situacao


_NOTA = re.compile(
    r"\((?:Reda[çc][ãa]o|Inclu[íi]d|Vide|Vig[êe]ncia|Regulament|Renumerad|Promulga|Acrescid)[^()]*\)",
    re.I,
)


def _comparavel(texto: str) -> str:
    """Sem espaço, sem as notas de redação da página, e com um traço e uma aspa só."""
    texto = _NOTA.sub("", texto)
    texto = re.sub(r"[-‐‑‒–—―]", "-", texto)
    texto = re.sub(r"[\"“”‘’'`´]", "'", texto)
    texto = re.sub(r"(?<=\d)\s*(?:[ºª°]|o\b)", "", texto)
    return re.sub(r"\s+", "", texto).casefold()


@dataclass
class Pagina:
    """A página oficial lida. Sem artigo nenhum, ela não prova nada."""

    limpo: str
    inteiro: str
    adct: bool = False
    artigos: Artigos = field(init=False)
    com_riscado: Artigos = field(init=False)

    def __post_init__(self) -> None:
        self.artigos = _artigos(self._parte(self.limpo))
        self.com_riscado = _artigos(self._parte(self.inteiro))

    def _parte(self, texto: str) -> str:
        """A página da Constituição traz o ADCT, que repete os números dos artigos."""
        m = _ADCT.search(texto)
        if m is None:
            return texto
        return texto[m.start() :] if self.adct else texto[: m.start()]

    def situacao(self, c: Citada) -> tuple[str, str]:
        if not self.com_riscado:
            return NAO_PROVADA, "a página não pôde ser dividida em artigos"
        achada = _nos_artigos(self.artigos, c)
        if achada == REVOGADA:
            return achada, "a página diz que foi revogado ou vetado"
        if achada == NAO_EXISTE:
            if _nos_artigos(self.com_riscado, c) != NAO_EXISTE:
                return REVOGADA, "só aparece riscado na página: é redação antiga"
            return achada, "não está na página oficial"
        return achada, ""

    def tem_o_texto(self, pedaco: str) -> bool:
        return _comparavel(pedaco) in _comparavel(self.limpo)


def ler_pagina(conteudo: bytes, adct: bool = False) -> Pagina:
    leitor = _Texto()
    if not conteudo.startswith(b"%PDF"):
        leitor.feed(_decodificar(conteudo))
        leitor.close()
    return Pagina(_linhas(leitor.limpo), _linhas(leitor.inteiro), adct)


def _da_internet(endereco: str) -> bytes:
    pedido = urllib.request.Request(
        endereco, headers={"User-Agent": "Mozilla/5.0 (conferencia de normas)"}
    )
    with urllib.request.urlopen(pedido, timeout=ESPERA_SEGUNDOS) as resposta:
        lida: bytes = resposta.read()
    return lida


class Paginas:
    """Uma página por vez, com pausa; a cópia do dia não é baixada de novo."""

    def __init__(
        self,
        pasta: Path,
        baixar: Baixar = _da_internet,
        esperar: Callable[[float], None] = time.sleep,
        avisar: Callable[[str], None] = lambda linha: None,
    ) -> None:
        self.pasta, self.baixar, self.esperar, self.avisar = pasta, baixar, esperar, avisar
        self.lidas: dict[tuple[str, bool], Pagina | str] = {}
        self.pedidas = 0

    def ler(self, fonte: str, adct: bool = False) -> Pagina | str:
        """A página, ou por que não abriu."""
        endereco = fonte.split("#", 1)[0].strip()
        chave = (endereco, adct)
        if chave not in self.lidas:
            conteudo = self._conteudo(endereco)
            self.lidas[chave] = (
                conteudo if isinstance(conteudo, str) else ler_pagina(conteudo, adct)
            )
        return self.lidas[chave]

    def _conteudo(self, endereco: str) -> bytes | str:
        if not endereco.startswith(("https://", "http://")):
            return "sem endereço de página oficial"
        copia = self.pasta / f"{hashlib.sha256(endereco.encode()).hexdigest()[:24]}.pagina"
        if copia.is_file():
            return copia.read_bytes()
        if self.pedidas:
            self.esperar(PAUSA_SEGUNDOS)
        self.pedidas += 1
        self.avisar(f"página {self.pedidas}: {endereco}")
        try:
            conteudo = self.baixar(endereco)
        except (OSError, ValueError) as erro:  # inclui erro HTTP e endereço malformado
            return f"a página não abriu ({type(erro).__name__})"
        self.pasta.mkdir(parents=True, exist_ok=True)
        temporaria = copia.with_suffix(".tmp")
        temporaria.write_bytes(conteudo)
        temporaria.replace(copia)
        return conteudo


# ---------------------------------------------------------------------------
# O resultado
# ---------------------------------------------------------------------------


@dataclass
class Linha:
    norma: str
    situacao: str
    motivo: str = ""
    fonte: str = ""
    peticoes: set[str] = field(default_factory=set)


def relatorio(linhas: Sequence[Linha], quando: datetime.date, oque: str, nao_lidas: int) -> str:
    por_lista = {s: [x for x in linhas if x.situacao == s] for s in LISTAS}
    texto = ["# Conferência das normas no texto oficial", "", f"Data: {quando}. {oque}", ""]
    texto += ["| Resultado | Normas |", "|---|---|"]
    texto += [f"| {s} | {len(por_lista[s])} |" for s in LISTAS]
    texto += ["", "**Não provada** não quer dizer errada: o programa não conseguiu conferir."]
    if nao_lidas:
        texto += ["", f"Petições sem arquivo legível: {nao_lidas}."]
    for s in LISTAS:
        texto += ["", f"## {s.capitalize()}", ""]
        if not por_lista[s]:
            texto.append("Nenhuma.")
            continue
        confirmada = s == CONFIRMADA
        texto += ["| Norma | Fonte |", "|---|---|"] if confirmada else []
        texto += (
            [] if confirmada else ["| Norma | Por quê | Fonte | Petições |", "|---|---|---|---|"]
        )
        for x in sorted(por_lista[s], key=lambda x: (-len(x.peticoes), x.norma)):
            norma = x.norma.replace("|", "/")
            if confirmada:
                texto.append(f"| {norma} | {x.fonte} |")
            else:
                quais = ", ".join(sorted(x.peticoes)) or "—"
                texto.append(f"| {norma} | {x.motivo} | {x.fonte} | {quais} |")
    return "\n".join(texto) + "\n"


def gravar(pasta: Path, texto: str) -> Path:
    """`relatorio.md`; na segunda vez do dia, `relatorio_2.md`: nada é sobrescrito."""
    pasta.mkdir(parents=True, exist_ok=True)
    n = 1
    while (caminho := pasta / f"relatorio{f'_{n}' if n > 1 else ''}.md").exists():
        n += 1
    temporario = caminho.with_suffix(".tmp")
    temporario.write_text(texto, encoding="utf-8")
    temporario.replace(caminho)
    return caminho


# ---------------------------------------------------------------------------
# --tabela
# ---------------------------------------------------------------------------


def conferir_tabela(tabela: TabelaNormas, paginas: Paginas) -> list[Linha]:
    nomes = {d.id: d.nome for d in tabela.diplomas}
    linhas = []
    for d in tabela.dispositivos:
        _, artigo, paragrafo = citacoes.chave(d)
        c = Citada(artigo, paragrafo)
        pagina = paginas.ler(d.fonte)
        if isinstance(pagina, str):
            situacao, motivo = NAO_PROVADA, pagina
        else:
            situacao, motivo = pagina.situacao(c)
            pedacos = [p.strip() for p in d.texto_vigente.split("(...)") if p.strip()]
            faltam = [p for p in pedacos if not pagina.tem_o_texto(p)]
            if situacao == CONFIRMADA and faltam:
                situacao = NAO_EXISTE
                motivo = f'o texto da tabela não está na página: "{faltam[0][:80]}"'
        linhas.append(
            Linha(f"{nomes.get(d.diploma, d.diploma)}, {c} (`{d.id}`)", situacao, motivo, d.fonte)
        )
    return linhas


# ---------------------------------------------------------------------------
# --lotes
# ---------------------------------------------------------------------------


def _csv(caminho: Path) -> list[dict[str, str]]:
    with caminho.open(encoding="utf-8-sig", newline="") as arquivo:
        return list(csv.DictReader(arquivo, delimiter=";"))


def diplomas_dos_lotes(
    linhas: Sequence[dict[str, str]], tabela: TabelaNormas
) -> tuple[list[Diploma], dict[str, list[str]]]:
    """Os diplomas da lista, com as formas de citar, e as páginas de cada um, a mais usada
    primeiro. O tribunal, que só tem súmula, tema e julgado, fica de fora."""
    fontes: dict[str, Counter[str]] = defaultdict(Counter)
    for x in linhas:
        if x["dispositivo"].strip().lower().startswith("art"):
            fontes[x["diploma"]][x["fonte"].split("#", 1)[0].strip()] += 1
    da_tabela = [[d.nome, *d.formas] for d in tabela.diplomas]
    diplomas = []
    for nome in fontes:
        formas = [nome, *OUTRAS_FORMAS.get(nome, [])]
        formas += [f for grupo in da_tabela if nome in grupo for f in grupo if f != nome]
        diplomas.append(Diploma(id=nome, nome=nome, formas=list(dict.fromkeys(formas))))
    return diplomas, {n: [f for f, _ in c.most_common()] for n, c in fontes.items()}


_NUMERO_DO_ATO = re.compile(r"(\d[\d.]*)(?:-[A-Z])?/\d{4}")


def _presentes(texto: str, diplomas: Sequence[Diploma]) -> list[Diploma]:
    """Só os diplomas que podem estar no texto: com a lista inteira, a leitura demora muito."""
    liso = " ".join(citacoes.dobrar(texto).lower().split())
    numeros = liso.replace(".", "")
    ficam = []
    for d in diplomas:
        for forma in d.formas:
            ato = _NUMERO_DO_ATO.search(forma)
            if (
                ato[1].replace(".", "") in numeros
                if ato
                else citacoes.dobrar(forma).lower() in liso
            ):
                ficam.append(d)
                break
    return ficam


def _na_fonte(diploma: str, c: Citada, fontes: Sequence[str], paginas: Paginas) -> Linha:
    """A segunda página do diploma só é baixada se a primeira não confirma."""
    achadas: list[Linha] = []
    for fonte in fontes:
        pagina = paginas.ler(fonte, adct=diploma == "ADCT")
        situacao, motivo = (NAO_PROVADA, pagina) if isinstance(pagina, str) else pagina.situacao(c)
        achadas.append(Linha(f"{diploma}, {c}", situacao, motivo, fonte))
        if situacao == CONFIRMADA:
            return achadas[-1]
    # Uma página que não abriu pode ter o que falta nas outras: não dá para dizer que não existe.
    for s in (REVOGADA, NAO_PROVADA, NAO_EXISTE):
        for linha in achadas:
            if linha.situacao == s:
                return linha
    return Linha(f"{diploma}, {c}", NAO_PROVADA, "sem página na lista dos lotes")


_TRIBUNAL = "|".join([*TRIBUNAIS, *TRIBUNAIS.values()])
_PRECEDENTE = re.compile(
    r"\b(?P<especie>(?i:s[úu]mulas?(?:\s+vinculantes?)?)|SV"
    r"|(?i:temas?(?:\s+repetitivos?|\s+de\s+repercuss[ãa]o\s+geral)?))"
    rf"(?:\s+(?:d[oa]\s+)?(?P<antes>{_TRIBUNAL}))?\s+(?:n(?:[.º°]|\.\s?º)s?\s*)?"
    r"(?P<numeros>\d+(?:\.\d{3})*(?:(?:\s*,\s*|\s+e\s+)\d+(?:\.\d{3})*)*)(?!\d)"
)
_DEPOIS = re.compile(rf"[^.;\n]{{0,60}}?\b(?P<tribunal>{_TRIBUNAL})\b")
_SIGLA = {nome: sigla for sigla, nome in TRIBUNAIS.items()}


def precedentes_do_texto(texto: str) -> list[tuple[str, str]]:
    """(como mostrar, identificador do claw_precedentes); sem o tribunal, sem identificador."""
    lidos: list[tuple[str, str]] = []
    for m in _PRECEDENTE.finditer(texto):
        especie = m["especie"].lower()
        proximo = _PRECEDENTE.search(texto, m.end())
        depois = _DEPOIS.match(texto, m.end(), proximo.start() if proximo else len(texto))
        dito = m["antes"] or (depois["tribunal"] if depois else "")
        tribunal = _SIGLA.get(dito, dito)
        if "vinculante" in especie or especie == "sv":
            tribunal, codigo, nome = "STF", "SUMULA_VINCULANTE", "Súmula Vinculante"
        elif "tema" in especie:
            tribunal = "STF" if "geral" in especie else tribunal
            codigo, nome = ("TEMA_RG" if tribunal == "STF" else "TEMA_REPETITIVO"), "Tema"
        else:
            codigo, nome = "SUMULA", "Súmula"
        for numero in re.findall(r"\d+(?:\.\d{3})*", m["numeros"]):
            limpo = str(int(numero.replace(".", "")))
            mostrar = f"{nome} {limpo}" + (f" do {tribunal}" if tribunal else "")
            lidos.append((mostrar, f"{tribunal}:{codigo}:{limpo}" if tribunal else ""))
    return lidos


def ler_precedentes(caminho: Path) -> dict[str, str | None]:
    """Identificador → a situação convertida."""
    lidos: dict[str, str | None] = {}
    with caminho.open(encoding="utf-8") as arquivo:
        for linha in arquivo:
            if linha.strip():
                dados = json.loads(linha)
                lidos[dados["external_id"]] = (dados.get("situacao") or {}).get("convertida")
    return lidos


def conferir_precedente(nome: str, id_: str, exportacao: dict[str, str | None] | None) -> Linha:
    if exportacao is None:
        return Linha(nome, NAO_PROVADA, "rode com --precedentes para conferir súmula e tema")
    if not id_:
        return Linha(nome, NAO_PROVADA, "a petição não diz de qual tribunal é")
    familia = id_.rsplit(":", 1)[0] + ":"
    if not any(x.startswith(familia) for x in exportacao):
        return Linha(nome, NAO_PROVADA, "a exportação não cobre este tribunal", id_)
    if id_ not in exportacao:
        return Linha(nome, NAO_EXISTE, "não está na exportação do claw_precedentes", id_)
    situacao = exportacao[id_]
    if situacao in ("vigente", "alterado"):
        return Linha(nome, CONFIRMADA, "", id_)
    if situacao in ("cancelado", "superado"):
        return Linha(nome, REVOGADA, f"situação: {situacao}", id_)
    return Linha(nome, NAO_PROVADA, f"situação: {situacao or 'sem registro'}", id_)


_E_PRECEDENTE = re.compile(r"(?i:s[úu]mula|tema)|SV\b")
_SEM_FONTE = re.compile(r"(?i:entendimento|jurisprud[êe]ncia|precedentes?\b)")
SEM_PAGINA = "sem página na lista dos lotes; o programa só confere lei, súmula e tema"


def conferir_lotes(
    pasta: Path,
    tabela: TabelaNormas,
    formas: FormasDeNorma,
    paginas: Paginas,
    exportacao: dict[str, str | None] | None = None,
) -> tuple[list[Linha], int, int]:
    """As linhas, quantas petições foram lidas e quantas não tinham arquivo legível."""
    diplomas, fontes = diplomas_dos_lotes(_csv(pasta / "normas_conferidas.csv"), tabela)
    # Primeiro lê todas as petições; depois confere cada norma uma vez só.
    citadas: dict[tuple[str, Citada], set[str]] = defaultdict(set)
    precedentes: dict[tuple[str, str], set[str]] = defaultdict(set)
    soltas: dict[tuple[str, str], set[str]] = defaultdict(set)
    lidas = nao_lidas = 0
    for linha in _csv(pasta / "indice.csv"):
        if linha["situacao"] != "conferida":
            continue
        id_ = linha["id"]
        try:
            texto = (pasta / f"lote_{linha['lote']}" / f"{id_}.md").read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            nao_lidas += 1
            continue
        lidas += 1
        presentes = _presentes(texto, diplomas)
        leitura = citacoes.ler(texto, presentes)
        for c in leitura.resolvidas:
            citadas[c.diploma, Citada(c.artigo, c.paragrafo, c.inciso, c.alinea)].add(id_)
        for n in leitura.nao_resolvidas:
            soltas[n.trecho, citacoes.SEM_LEI.replace("tabela", "lista dos lotes")].add(id_)
        for f in citacoes.fora_da_lista(texto, presentes, formas):
            if not _SEM_FONTE.search(f.trecho) and not _E_PRECEDENTE.match(f.trecho):
                soltas[f.trecho, SEM_PAGINA].add(id_)
        for achado in precedentes_do_texto(texto):
            precedentes[achado].add(id_)
    linhas = []
    for (diploma, citada), quem in sorted(citadas.items(), key=lambda x: (x[0][0], str(x[0][1]))):
        conferida = _na_fonte(diploma, citada, fontes[diploma], paginas)
        conferida.peticoes = quem
        linhas.append(conferida)
    for (nome, ident), quem in precedentes.items():
        conferida = conferir_precedente(nome, ident, exportacao)
        conferida.peticoes = quem
        linhas.append(conferida)
    linhas += [Linha(n, NAO_PROVADA, porque, "", q) for (n, porque), q in soltas.items()]
    return linhas, lidas, nao_lidas


# ---------------------------------------------------------------------------
# O comando
# ---------------------------------------------------------------------------


def executar(
    argumentos: Sequence[str],
    raiz: Path = RAIZ,
    baixar: Baixar = _da_internet,
    esperar: Callable[[float], None] = time.sleep,
    hoje: Callable[[], datetime.date] = datetime.date.today,
) -> int:
    leitor = argparse.ArgumentParser(prog="conferir_normas.py", description=__doc__)
    leitor.add_argument("--tabela", action="store_true")
    leitor.add_argument("--lotes", type=Path)
    leitor.add_argument("--precedentes", type=Path)
    try:
        opcoes = leitor.parse_args(argumentos)
    except SystemExit as saida:
        return int(saida.code or 0)
    if not opcoes.tabela and opcoes.lotes is None:
        leitor.print_usage(sys.stderr)
        return 2
    if opcoes.precedentes is not None and opcoes.lotes is None:
        print("--precedentes só vale junto com --lotes", file=sys.stderr)
        return 2
    lidos = [
        *(
            [opcoes.lotes / n for n in ("indice.csv", "normas_conferidas.csv")]
            if opcoes.lotes
            else []
        ),
        *([opcoes.precedentes] if opcoes.precedentes else []),
    ]
    for caminho in lidos:
        if not caminho.is_file():
            print(f"não achei o arquivo {caminho}", file=sys.stderr)
            return 2
    tabela = TabelaNormas.model_validate_json((raiz / citacoes.TABELA).read_text("utf-8"))
    formas = FormasDeNorma.model_validate_json((raiz / citacoes.FORMAS).read_text("utf-8"))
    dia = hoje()
    pasta = raiz / "saida/normas_oficiais" / dia.isoformat()
    paginas = Paginas(pasta / "paginas", baixar, esperar, lambda x: print(x, flush=True))
    linhas: list[Linha] = []
    oque: list[str] = []
    nao_lidas = 0
    if opcoes.tabela:
        linhas += conferir_tabela(tabela, paginas)
        oque.append(f"Tabela da fábrica, versão {tabela.versao}.")
    if opcoes.lotes is not None:
        exportacao = ler_precedentes(opcoes.precedentes) if opcoes.precedentes else None
        dos_lotes, lidas, nao_lidas = conferir_lotes(
            opcoes.lotes, tabela, formas, paginas, exportacao
        )
        linhas += dos_lotes
        oque.append(f"Petições dos lotes lidas: {lidas}.")
    caminho = gravar(pasta, relatorio(linhas, dia, " ".join(oque), nao_lidas))
    contagem = Counter(x.situacao for x in linhas)
    print("; ".join(f"{s}: {contagem[s]}" for s in LISTAS))
    print(f"relatório: {caminho}")
    return 1 if contagem[NAO_EXISTE] or contagem[REVOGADA] else 0


if __name__ == "__main__":
    raise SystemExit(executar(sys.argv[1:]))
