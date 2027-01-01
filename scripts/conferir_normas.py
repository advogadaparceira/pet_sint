"""Confere as normas contra o texto oficial, sem IA (brief 047, parte f).

    uv run python scripts/conferir_normas.py --tabela
    uv run python scripts/conferir_normas.py --lotes <pasta> [--precedentes <arquivo.jsonl>]
    uv run python scripts/conferir_normas.py --lista [--precedentes <arquivo.jsonl>]
    uv run python scripts/conferir_normas.py --peticoes [--precedentes <arquivo.jsonl>]

`--tabela`: cada dispositivo de `dados/normas/tabela_normas.json` existe na página oficial
(campo `fonte`), e cada pedaço do texto conferido está nela. `--lotes`: o artigo, o
parágrafo, o inciso e a alínea citados nas petições `conferida` existem na página oficial.
`--lista` (brief 050): as normas dos campos da lista de componentes; o comando
`python -m exportacao lista` só entrega o campo com todas as normas confirmadas aqui.
`--peticoes` (brief 052): as normas de cada petição do banco, na versão atual; o comando
`python -m exportacao exportar` só deixa sair a petição com todas as normas vistas aqui.
`--precedentes`: cada súmula e tema está na exportação do claw_precedentes, em vigor.

Não usa a API nem o modelo local, não muda petição e não faz parte da fábrica. Baixa uma
página por vez, com 3 segundos entre elas, e guarda a cópia do dia. O relatório sai em
`saida/normas_oficiais/<data>/`, em texto e em `relatorio.json`. Na dúvida, o resultado é
"não provada", nunca "confirmada". Termina com 1 quando há norma que não existe, revogada ou
cancelada.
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
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ) not in sys.path:  # rodado como arquivo, fora do pacote
    sys.path.insert(0, str(RAIZ))

from exportacao import componentes, lista, normas  # noqa: E402
from exportacao.modelos import DADOS  # noqa: E402
from exportacao.normas import precedentes_do_texto  # noqa: E402
from fabrica import acervo  # noqa: E402
from fabrica.__main__ import montar_servicos  # noqa: E402
from fabrica.comum import config  # noqa: E402
from fabrica.comum.arquivos import Arquivos, ErroArquivo  # noqa: E402
from fabrica.comum.formatos import Diploma, FormasDeNorma, Modelo, TabelaNormas  # noqa: E402
from fabrica.conferencia import citacoes  # noqa: E402
from fabrica.estado import Servicos  # noqa: E402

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


# ---------------------------------------------------------------------------
# A página oficial
# ---------------------------------------------------------------------------

_RISCADO = {"strike", "s", "del"}
_BLOCO = {"p", "br", "div", "tr", "td", "li", "h1", "h2", "h3", "h4", "h5", "table", "blockquote"}
_MUDO = {"script", "style", "head", "title"}
# Entra no lugar do trecho riscado que a leitura pulou (brief 052); não existe nas páginas.
_PULOU = "\ue000"
# "2<sup>o</sup>" é como as páginas antigas escrevem "2º"; o pandora_96 lê assim (brief 052).
_ORDINAIS = {"o": "º", "a": "ª"}
_SEM_FIM = {"br", "img", "hr", "input", "meta", "link", "col", "area", "base", "wbr"}


class _Texto(HTMLParser):
    """O texto em linhas, com e sem o que está riscado."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.limpo: list[str] = []
        self.inteiro: list[str] = []
        self.marcado: list[str] = []  # o limpo, com `_PULOU` onde havia riscado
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
        texto = re.sub(r"\s+", " ", data)
        ordinal = _ORDINAIS.get(texto.strip().lower())
        if ordinal and any(tag == "sup" for tag, _ in self.abertas) and self._depois_de_numero():
            texto = ordinal
        self._por(texto, any(risca for _, risca in self.abertas))

    def _depois_de_numero(self) -> bool:
        return bool(self.inteiro) and self.inteiro[-1].rstrip()[-1:].isdigit()

    def _por(self, texto: str, riscado: bool) -> None:
        self.inteiro.append(texto)
        if not riscado:
            self.limpo.append(texto)
            self.marcado.append(texto)
        elif texto.strip():
            self.marcado.append(_PULOU)


def _decodificar(conteudo: bytes) -> str:
    try:
        return conteudo.decode("utf-8")
    except UnicodeDecodeError:
        return conteudo.decode("cp1252", errors="replace")


def _linhas(partes: Iterable[str]) -> str:
    texto = "".join(partes).replace("\xad", "").replace("\xa0", " ")
    return "\n".join(li for x in texto.split("\n") if (li := " ".join(x.split())))


def _linhas_marcadas(partes: Iterable[str]) -> str:
    """Como `_linhas`; a marca da ponta da linha vai para uma linha só dela, e o "Art." ou o "§"
    continua no começo da sua."""
    linhas = []
    for linha in _linhas(partes).split("\n"):
        miolo = linha.strip(f"{_PULOU} ")
        antes, _, depois = linha.partition(miolo) if miolo else (linha, "", "")
        linhas += [_PULOU] if _PULOU in antes else []
        linhas += [miolo] if miolo else []
        linhas += [_PULOU] if _PULOU in depois else []
    return "\n".join(linhas)


_ORDINAL = r"\s*(?:[ºª°]|o\b|O\b)?"
# A letra do número vem colada no traço (brief 063): em "Art. 40 - O Juiz", o "O" é do texto.
# A página da CLT tem "Art. . 189" e "Art . 195" (brief 052).
_ARTIGO = re.compile(
    rf"^Art(?:igo)?(?:\s*\.)*\s*(\d+(?:\.\d{{3}})*){_ORDINAL}(?:\s*[-–]([A-Z]{{1,2}})(?![a-zA-Z]))?",
    re.M,
)
_PARAGRAFO = re.compile(
    rf"^(?:§\s*(\d+){_ORDINAL}(?:\s*[-–]([A-Z])(?![a-zA-Z]))?|(Par[áa]grafo\s+[úu]nico))",
    re.M | re.I,
)
_ROMANO = r"[IVXLCDM]+(?:-[A-Z])?"
# A página da Constituição tem inciso sem o traço ("IX todos os julgamentos"): só no começo da
# linha e antes de letra minúscula. A do Código de Processo Penal tem "Vl" e "Il", com a letra "l"
# no lugar do "I" (brief 052).
_INCISO = re.compile(
    rf"(?:^|(?<=[;:.,]\s))([IVXLCDMl]+(?:-[A-Z])?)\s*[-–—]|^({_ROMANO}) (?=[a-zà-öø-ÿ])",
    re.M,
)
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


def _nos_artigos(artigos: Artigos, c: Citada) -> tuple[str, str]:
    """`CONFIRMADA`, `REVOGADA` ou `NAO_EXISTE`, e o texto do que foi citado."""
    situacao = NAO_EXISTE
    for partes in artigos.get(c.artigo, []):
        caput = partes["caput"]
        if _REVOGADO.match(caput) and len(partes) == 1:
            situacao = REVOGADA
            continue
        dentro = partes.get(c.paragrafo)
        niveis = [dentro]
        if dentro is not None and c.inciso is not None:
            incisos = {
                (m[1] or m[2]).replace("l", "I"): t
                for m, t in reversed(_dividir(_INCISO, dentro)[1])
            }
            dentro = incisos.get(c.inciso)
            niveis.append(dentro)
        if dentro is not None and c.alinea is not None:
            alineas = {m[1]: t for m, t in reversed(_dividir(_ALINEA, dentro)[1])}
            dentro = alineas.get(c.alinea.lower())
            niveis.append(dentro)
        if any(n is not None and _REVOGADO.match(n) for n in niveis):
            situacao = REVOGADA
        elif dentro is not None:
            return CONFIRMADA, " ".join(dentro.split())
    return situacao, ""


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
    marcado: str = ""
    artigos: Artigos = field(init=False)
    com_riscado: Artigos = field(init=False)
    com_marca: Artigos = field(init=False)

    def __post_init__(self) -> None:
        self.artigos = _artigos(self._parte(self.limpo))
        self.com_riscado = _artigos(self._parte(self.inteiro))
        self.com_marca = _artigos(self._parte(self.marcado))

    def _parte(self, texto: str) -> str:
        """A página da Constituição traz o ADCT, que repete os números dos artigos. O título
        vem depois do primeiro artigo; antes dele, no índice, é só o link."""
        primeiro = _ARTIGO.search(texto)
        m = _ADCT.search(texto, primeiro.end()) if primeiro else None
        if m is None:
            return "" if self.adct else texto
        return texto[m.start() :] if self.adct else texto[: m.start()]

    def situacao(self, c: Citada) -> tuple[str, str]:
        if not self.com_riscado:
            return NAO_PROVADA, "a página não pôde ser dividida em artigos"
        achada, _ = _nos_artigos(self.artigos, c)
        if achada == REVOGADA:
            return achada, "a página diz que foi revogado ou vetado"
        if achada == NAO_EXISTE:
            if _nos_artigos(self.com_riscado, c)[0] != NAO_EXISTE:
                return REVOGADA, "só aparece riscado na página: é redação antiga"
            return achada, "não está na página oficial"
        return achada, ""

    def texto(self, c: Citada) -> str:
        """O texto oficial do que foi citado, sem o número, e com "(...)" onde a leitura pulou
        um trecho riscado: fora daí, ele está contínuo na página."""
        return self._com_reticencias(
            _nos_artigos(self.artigos, c)[1], _nos_artigos(self.com_marca, c)[1]
        )

    @staticmethod
    def _com_reticencias(limpo: str, marcado: str) -> str:
        """A marca nunca muda o que foi lido: se as duas leituras não dão o mesmo texto, vale a
        sem ela."""
        if "".join(marcado.replace(_PULOU, "").split()) != "".join(limpo.split()):
            return limpo
        texto = marcado.strip(f"{_PULOU} ")
        return re.sub(rf"\s*{_PULOU}(?:\s|{_PULOU})*", " (...) ", texto)

    @property
    def cabecalho(self) -> str:
        """O que vem antes do primeiro artigo, numa linha: a espécie, o número e a data."""
        return " ".join(_dividir(_ARTIGO, self.limpo)[0].split())

    @property
    def texto_do_cabecalho(self) -> str:
        """O cabeçalho, com "(...)" onde a leitura pulou um trecho riscado."""
        marcado = " ".join(_dividir(_ARTIGO, self.marcado)[0].split())
        return self._com_reticencias(self.cabecalho, marcado)

    def tem_o_texto(self, pedaco: str) -> bool:
        return _comparavel(pedaco) in _comparavel(self.limpo)


def ler_pagina(conteudo: bytes, adct: bool = False) -> Pagina:
    leitor = _Texto()
    if not conteudo.startswith(b"%PDF"):
        leitor.feed(_decodificar(conteudo))
        leitor.close()
    return Pagina(
        _linhas(leitor.limpo), _linhas(leitor.inteiro), adct, _linhas_marcadas(leitor.marcado)
    )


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
    chave: str = ""  # como a lista de componentes identifica a norma
    link: str = ""  # quando a fonte é outra, como o código do claw_precedentes
    texto: str = ""
    onde: list[str] = field(default_factory=list)


def em_dados(
    linhas: Sequence[Linha], quando: datetime.date, escopo: list[str]
) -> lista.RelatorioDasNormas:
    """O mesmo relatório, para programa ler."""
    listas: dict[str, list[lista.NormaConferida]] = {s: [] for s in LISTAS}
    for x in linhas:
        link = x.link or (x.fonte if x.fonte.startswith("http") else "")
        listas[x.situacao].append(
            lista.NormaConferida(
                norma=x.norma,
                chave=x.chave,
                motivo=x.motivo,
                link=link,
                data=quando,
                texto_oficial=x.texto,
                peticoes=sorted(x.peticoes),
                onde=x.onde,
            )
        )
    return lista.RelatorioDasNormas(data=quando, escopo=escopo, listas=listas)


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
        onde = "Petições e campos da lista" if any(x.onde for x in linhas) else "Petições"
        texto += (
            [] if confirmada else [f"| Norma | Por quê | Fonte | {onde} |", "|---|---|---|---|"]
        )
        for x in sorted(por_lista[s], key=lambda x: (-len(x.peticoes), x.norma)):
            norma = x.norma.replace("|", "/")
            if confirmada:
                texto.append(f"| {norma} | {x.fonte} |")
            else:
                quais = ", ".join([*sorted(x.peticoes), *x.onde]) or "—"
                texto.append(f"| {norma} | {x.motivo} | {x.fonte} | {quais} |")
    return "\n".join(texto) + "\n"


def gravar(pasta: Path, texto: str, dados: lista.RelatorioDasNormas) -> Path:
    """`relatorio.md` e `relatorio.json`; na segunda vez do dia, `relatorio_2`: nada é
    sobrescrito."""
    pasta.mkdir(parents=True, exist_ok=True)
    n = 1
    while any(
        (caminho := pasta / f"relatorio{f'_{n}' if n > 1 else ''}{fim}").exists()
        for fim in (".json", ".md")
    ):
        n += 1
    for destino, conteudo in (
        (caminho.with_suffix(".json"), dados.model_dump_json(indent=2) + "\n"),
        (caminho, texto),
    ):
        temporario = destino.with_suffix(".tmp")
        temporario.write_text(conteudo, encoding="utf-8")
        temporario.replace(destino)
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
        linha = Linha(f"{nomes.get(d.diploma, d.diploma)}, {c} (`{d.id}`)", situacao, motivo)
        linha.fonte = d.fonte
        linha.texto = "" if isinstance(pagina, str) else pagina.texto(c)
        linhas.append(linha)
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
        achadas[-1].texto = "" if isinstance(pagina, str) else pagina.texto(c)
        if situacao == CONFIRMADA:
            return achadas[-1]
    # Uma página que não abriu pode ter o que falta nas outras: não dá para dizer que não existe.
    for s in (REVOGADA, NAO_PROVADA, NAO_EXISTE):
        for linha in achadas:
            if linha.situacao == s:
                return linha
    return Linha(f"{diploma}, {c}", NAO_PROVADA, "sem página na lista dos lotes")


@dataclass(frozen=True)
class Enunciado:
    situacao: str | None  # a convertida pelo claw_precedentes
    texto: str
    link: str


def ler_precedentes(caminho: Path) -> dict[str, Enunciado]:
    """Pelo identificador."""
    lidos: dict[str, Enunciado] = {}
    with caminho.open(encoding="utf-8") as arquivo:
        for linha in arquivo:
            if linha.strip():
                dados = json.loads(linha)
                origem = dados.get("origem") or {}
                lidos[dados["external_id"]] = Enunciado(
                    (dados.get("situacao") or {}).get("convertida"),
                    dados.get("texto") or "",
                    origem.get("url_pagina") or origem.get("url") or "",
                )
    return lidos


def conferir_precedente(nome: str, id_: str, exportacao: Mapping[str, Enunciado] | None) -> Linha:
    if exportacao is None:
        return Linha(nome, NAO_PROVADA, "rode com --precedentes para conferir súmula e tema")
    if not id_:
        return Linha(nome, NAO_PROVADA, "a petição não diz de qual tribunal é")
    familia = id_.rsplit(":", 1)[0] + ":"
    if not any(x.startswith(familia) for x in exportacao):
        return Linha(nome, NAO_PROVADA, "a exportação não cobre este tribunal", id_)
    if id_ not in exportacao:
        return Linha(nome, NAO_EXISTE, "não está na exportação do claw_precedentes", id_)
    achado = exportacao[id_]
    linha = Linha(nome, NAO_PROVADA, "", id_, link=achado.link, texto=achado.texto)
    if achado.situacao in ("vigente", "alterado"):
        linha.situacao = CONFIRMADA
    else:
        linha.motivo = f"situação: {achado.situacao or 'sem registro'}"
        if achado.situacao in ("cancelado", "superado"):
            linha.situacao = REVOGADA
    return linha


_E_PRECEDENTE = re.compile(r"(?i:s[úu]mula|tema)|SV\b")
_SEM_FONTE = re.compile(r"(?i:entendimento|jurisprud[êe]ncia|precedentes?\b)")
SEM_PAGINA = "sem página na lista dos lotes; o programa só confere lei, súmula e tema"


def conferir_lotes(
    pasta: Path,
    tabela: TabelaNormas,
    formas: FormasDeNorma,
    paginas: Paginas,
    exportacao: Mapping[str, Enunciado] | None = None,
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
# --lista
# ---------------------------------------------------------------------------

ENDERECOS = DADOS / "enderecos_oficiais.json"


class EnderecoOficial(Modelo):
    lei: str
    endereco: str
    data: datetime.date  # quando foi aberto ou achado


class EnderecosOficiais(Modelo):
    """Brief 051: as leis que a tabela e os lotes não têm. O endereço não confirma nada
    sozinho: a página ainda tem de dizer de que lei é."""

    versao: str
    origem: str
    enderecos: list[EnderecoOficial]


_OFICIAL = re.compile(r"https?://[^/]+\.(?:gov|jus|leg|mp)\.br/")
_ATO_NO_CABECALHO = re.compile(
    r"\b(?P<especie>LEI COMPLEMENTAR|DECRETO-LEI|LEI|DECRETO|RESOLU[ÇC][ÃA]O)\b\D{0,60}?"
    r"(?P<numero>\d[\d.]*\d|\d)\b.{0,60}?\b(?P<ano>1[89]\d\d|20\d\d)\b",
    re.I,
)
_CONSTITUICAO = re.compile(r"CONSTITUI[ÇC][ÃA]O DA REP[ÚU]BLICA FEDERATIVA DO BRASIL DE 1988", re.I)
OUTRA_LEI = "a página não é a desta lei"
SEM_ENDERECO = "o programa não tem o endereço oficial desta lei"


def e_da_lei(pagina: Pagina, lei: str) -> bool:
    """O endereço vem de uma lista: antes de confirmar, a página tem de dizer de que lei é."""
    if lei.startswith("constituicao federal") or lei == "adct":
        return _CONSTITUICAO.search(pagina.cabecalho) is not None
    ato = _ATO_NO_CABECALHO.search(pagina.cabecalho)
    if ato is None:
        return False
    especie = citacoes.dobrar(ato["especie"]).lower()
    return lei == f"{especie} {ato['numero'].replace('.', '')} {ato['ano']}"


def paginas_das_leis(
    leitor: lista.Leitor,
    tabela: TabelaNormas,
    linhas: Sequence[dict[str, str]],
    avulsos: Sequence[EnderecoOficial] = (),
) -> dict[str, list[str]]:
    """Lei → os endereços oficiais dela: o da tabela da fábrica primeiro, depois os que os lotes
    usaram e, por último, os `avulsos`. Dos lotes só se lê a lista de normas."""
    paginas: dict[str, list[str]] = defaultdict(list)
    for d in tabela.diplomas:
        do_diploma = Counter(
            x.fonte.split("#")[0] for x in tabela.dispositivos if x.diploma == d.id
        )
        paginas[leitor.lei([d.nome, *d.formas])] += [f for f, _ in do_diploma.most_common()]
    diplomas, fontes = diplomas_dos_lotes(linhas, tabela)
    for d in diplomas:
        paginas[leitor.lei(d.formas)] += fontes[d.nome]
    for x in avulsos:
        paginas[leitor.lei([x.lei])].append(x.endereco)
    return {
        lei: list(dict.fromkeys(e for e in enderecos if _OFICIAL.match(e)))
        for lei, enderecos in paginas.items()
        if lei
    }


def _da_lista(n: lista.NormaCitada, enderecos: Sequence[str], paginas: Paginas) -> Linha:
    """Uma norma de lei, na primeira página que a confirma."""
    c = Citada(n.artigo, n.paragrafo, n.inciso, n.alinea)
    achadas: list[Linha] = []
    for endereco in enderecos:
        pagina = paginas.ler(endereco, adct=n.lei == "adct")
        linha = Linha(n.norma, NAO_PROVADA, "", endereco)
        if isinstance(pagina, str):
            linha.motivo = pagina
        elif not e_da_lei(pagina, n.lei):
            linha.motivo = OUTRA_LEI
        elif n.artigo:
            linha.situacao, linha.motivo = pagina.situacao(c)
            linha.texto = pagina.texto(c)
        elif pagina.artigos:  # a lei inteira
            linha.situacao, linha.texto = CONFIRMADA, pagina.texto_do_cabecalho
        else:
            linha.motivo = "a página não pôde ser dividida em artigos"
        achadas.append(linha)
        if linha.situacao == CONFIRMADA:
            return linha
    for s in (REVOGADA, NAO_PROVADA, NAO_EXISTE):
        for linha in achadas:
            if linha.situacao == s:
                return linha
    return Linha(n.norma, NAO_PROVADA, SEM_ENDERECO)


def _enderecos(
    arquivos: Arquivos,
    leitor: lista.Leitor,
    tabela: TabelaNormas,
    avisar: Callable[[str], None],
) -> dict[str, list[str]]:
    acervo = Path(config.carregar(arquivos).geral.acervo.pasta_dos_lotes).expanduser()
    dos_lotes = acervo / "normas_conferidas.csv"
    if not dos_lotes.is_file():
        avisar(f"não achei {dos_lotes}: ficam sem página as leis que só os lotes trazem")
    avulsos = EnderecosOficiais.model_validate_json(ENDERECOS.read_text("utf-8")).enderecos
    linhas_dos_lotes = _csv(dos_lotes) if dos_lotes.is_file() else []
    return paginas_das_leis(leitor, tabela, linhas_dos_lotes, avulsos)


def _conferir(
    n: lista.NormaCitada,
    enderecos: Mapping[str, Sequence[str]],
    paginas: Paginas,
    exportacao: Mapping[str, Enunciado] | None,
) -> Linha:
    if not n.chave:
        linha = Linha(n.norma, NAO_PROVADA, "o programa não sabe que norma é")
    elif n.lei:
        linha = _da_lista(n, enderecos.get(n.lei, []), paginas)
    else:
        linha = conferir_precedente(n.norma, n.chave, exportacao)
    linha.chave = n.chave
    return linha


def conferir_lista(
    arquivos: Arquivos,
    tabela: TabelaNormas,
    paginas: Paginas,
    exportacao: Mapping[str, Enunciado] | None,
    avisar: Callable[[str], None],
) -> list[Linha]:
    enderecos = _enderecos(arquivos, lista.Leitor(arquivos), tabela, avisar)
    linhas = []
    for n, onde in lista.normas_da_lista(arquivos).items():
        linha = _conferir(n, enderecos, paginas, exportacao)
        linha.onde = onde
        linhas.append(linha)
    return linhas


# ---------------------------------------------------------------------------
# --peticoes
# ---------------------------------------------------------------------------


def conferir_peticoes(
    servicos: Servicos,
    tabela: TabelaNormas,
    paginas: Paginas,
    exportacao: Mapping[str, Enunciado] | None,
    avisar: Callable[[str], None],
) -> tuple[list[Linha], int, int]:
    """Brief 052: as normas da versão atual de cada petição do banco. As linhas, quantas petições
    foram lidas e quantas ficaram de fora."""
    arquivos = servicos.arquivos
    leitor = normas.LeitorDasPeticoes(arquivos)
    enderecos = _enderecos(arquivos, leitor.leitor, tabela, avisar)
    grupos = componentes.ler_grupos(arquivos)
    banco = acervo.ler(servicos)
    for aviso in [*banco.avisos, *(f"{id_} ficou de fora: {m}" for id_, m in banco.fora)]:
        avisar(aviso)
    # Primeiro lê todas as petições; depois confere cada norma uma vez só, lei por lei.
    citadas: dict[str, lista.NormaCitada] = {}
    quem: dict[str, set[str]] = defaultdict(set)
    for p in banco.peticoes.values():
        for do_componente in leitor.da_peticao(p, componentes.dividir(p, grupos)):
            for c in do_componente:
                qual = c.norma.chave or f"?{c.norma.norma}"
                citadas.setdefault(qual, c.norma)
                quem[qual].add(p.id)
    linhas = []
    for qual in sorted(citadas):
        linha = _conferir(citadas[qual], enderecos, paginas, exportacao)
        linha.peticoes = quem[qual]
        linhas.append(linha)
    return linhas, len(banco.peticoes), len(banco.fora)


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
    leitor.add_argument("--lista", action="store_true")
    leitor.add_argument("--peticoes", action="store_true")
    leitor.add_argument("--precedentes", type=Path)
    try:
        opcoes = leitor.parse_args(argumentos)
    except SystemExit as saida:
        return int(saida.code or 0)
    com_precedentes = opcoes.lista or opcoes.peticoes or opcoes.lotes is not None
    if not opcoes.tabela and not com_precedentes:
        leitor.print_usage(sys.stderr)
        return 2
    if opcoes.precedentes is not None and not com_precedentes:
        print("--precedentes só vale junto com --lotes, --lista ou --peticoes", file=sys.stderr)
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
    exportacao = ler_precedentes(opcoes.precedentes) if opcoes.precedentes else None
    if opcoes.lista:
        try:
            da_lista = conferir_lista(Arquivos(raiz), tabela, paginas, exportacao, print)
        except (lista.ErroDaLista, ErroArquivo, config.ErroConfiguracao) as erro:
            print(f"a lista não pôde ser lida: {erro}", file=sys.stderr)
            return 2
        linhas += da_lista
        oque.append(f"Normas da lista de componentes: {len(da_lista)}.")
    if opcoes.peticoes:
        try:
            das_peticoes, lidas, nao_lidas = conferir_peticoes(
                montar_servicos(raiz), tabela, paginas, exportacao, print
            )
        except (acervo.ErroAcervo, ErroArquivo, config.ErroConfiguracao) as erro:
            print(f"as petições não puderam ser lidas: {erro}", file=sys.stderr)
            return 2
        linhas += das_peticoes
        oque.append(f"Petições do banco lidas: {lidas}. Normas delas: {len(das_peticoes)}.")
    if opcoes.lotes is not None:
        dos_lotes, lidas, sem_arquivo = conferir_lotes(
            opcoes.lotes, tabela, formas, paginas, exportacao
        )
        nao_lidas += sem_arquivo
        linhas += dos_lotes
        oque.append(f"Petições dos lotes lidas: {lidas}.")
    escopos = ("tabela", lista.DA_LISTA, normas.DAS_PETICOES, "lotes")
    escopo = [n for n in escopos if getattr(opcoes, n)]
    texto = relatorio(linhas, dia, " ".join(oque), nao_lidas)
    caminho = gravar(pasta, texto, em_dados(linhas, dia, escopo))
    contagem = Counter(x.situacao for x in linhas)
    print("; ".join(f"{s}: {contagem[s]}" for s in LISTAS))
    print(f"relatório: {caminho}")
    return 1 if contagem[NAO_EXISTE] or contagem[REVOGADA] else 0


if __name__ == "__main__":
    raise SystemExit(executar(sys.argv[1:]))
