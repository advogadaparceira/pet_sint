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

A súmula do CARF e o enunciado do CRPS, que o claw_precedentes não tem, são lidos na página
oficial deles (brief 065). Fonte em PDF só é lida com o `pypdf`, que não é do projeto:
`uv run --with pypdf python scripts/conferir_normas.py …`. Sem ele, fica "não provada".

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
import importlib
import io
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
    if conteudo.startswith((b"\xff\xfe", b"\xfe\xff")):  # a marca do UTF-16 (brief 065)
        return conteudo.decode("utf-16", errors="replace")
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
    rf"^(?:§\s*(\d+){_ORDINAL}(?:\s*[-–]([A-Z])(?![a-zA-Z]))?|(Par[áa]grafo[\s-]+[úu]nico))",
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


def _numero_do_artigo(m: re.Match[str]) -> str:
    return m[1].replace(".", "") + (f"-{m[2]}" if m[2] else "")


def _nome_do_paragrafo(m: re.Match[str]) -> str:
    return "unico" if m[3] else m[1] + (f"-{m[2].upper()}" if m[2] else "")


def _artigos(texto: str) -> Artigos:
    """Artigo → os textos com esse número na página, cada um por parágrafo."""
    lidos: Artigos = defaultdict(list)
    for m, corpo in _dividir(_ARTIGO, texto)[1]:
        numero = _numero_do_artigo(m)
        caput, paragrafos = _dividir(_PARAGRAFO, corpo)
        partes = {"caput": caput}
        for p, dentro in paragrafos:
            partes.setdefault(_nome_do_paragrafo(p), dentro)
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
            return CONFIRMADA, dentro
    return situacao, ""


# O título da divisão seguinte, a rubrica do artigo seguinte e os avisos de vigência não são do
# artigo (brief 065). "Capítulo I do Título X, no que couber" é citação, e fica.
_DIVISAO = re.compile(
    r"(?:LIVRO|PARTE|T[ÍI]TULO|SUBT[ÍI]TULO|CAP[ÍI]TULO|SE[ÇC][ÃA]O|SUBSE[ÇC][ÃA]O)\s+"
    r"(?:[IVXLCDM]+(?:-[A-Z])?|[ÚU]NIC[OA])(?![\w-])(?!\s*,|\s+[a-zà-ÿ]+\s)",
    re.I,
)
_VIGENCIA = re.compile(r"\(?(?:Produção de efeitos?|Vigência)\)?", re.I)
_VIGENCIA_NO_FIM = re.compile(r"(?<=[.;:)])\s*(?:Produção de efeitos?|Vigência)$")
_NAO_E_RUBRICA = re.compile(
    rf"Pena\b|Art(?:igo)?\b|§|Par[áa]grafo\b|{_ROMANO}\s*[-–—]|[a-z]\s?\)|[^A-ZÀ-Ý]"
)
_CONTINUA = re.compile(r"(?:,|\b(?:[oae]|ou|d[oae]s?|n[oa]s?|aos?|às?|pel[oa]s?|em|com|por))$")
MAIOR_RUBRICA = 120


def _sem_o_titulo_seguinte(texto: str) -> str:
    """O texto de uma parte do artigo sem o que é do artigo seguinte. Só tira do fim."""
    linhas = [x for x in texto.split("\n") if x.strip()]

    def sobra(quantas: int) -> bool:
        return re.search(r"\w", "".join(linhas[:quantas])) is not None

    for i in range(1, len(linhas)):
        if _DIVISAO.match(linhas[i]) and sobra(i) and not _CONTINUA.search(linhas[i - 1]):
            del linhas[i:]
            break
    while linhas:
        ultima = linhas[-1].strip()
        rubrica = (
            len(ultima) <= MAIOR_RUBRICA
            and ultima[-1].isalnum()
            and not _NAO_E_RUBRICA.match(ultima)
            and not (len(linhas) > 1 and _CONTINUA.search(linhas[-2]))
        )
        if (rubrica or _VIGENCIA.fullmatch(ultima)) and sobra(len(linhas) - 1):
            linhas.pop()
        elif re.search(r"\w", sem := _VIGENCIA_NO_FIM.sub("", ultima)) and sem != ultima:
            linhas[-1] = sem  # "(Incluído pela Lei nº 1, de 2012) Vigência" numa linha só
        else:
            break
    return "\n".join(linhas)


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
    completa: bool = False  # veio inteira: o que não está nela não existe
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
            _sem_o_titulo_seguinte(_nos_artigos(self.artigos, c)[1]),
            _nos_artigos(self.com_marca, c)[1],
        )

    @staticmethod
    def _com_reticencias(limpo: str, marcado: str) -> str:
        """A marca nunca muda o que foi lido: se as duas leituras não dão o mesmo texto, vale a
        sem ela. Do fim da marcada sai o que já saiu da limpa."""
        limpo, marcado = " ".join(limpo.split()), " ".join(marcado.split())
        letras = len("".join(limpo.split()))
        vistas = fim = 0
        while fim < len(marcado) and vistas < letras:
            vistas += marcado[fim] not in f"{_PULOU} "
            fim += 1
        marcado = marcado[:fim]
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
        """O cabeçalho sem o título da primeira divisão, com "(...)" onde a leitura pulou um
        trecho riscado."""
        limpo = _sem_o_titulo_seguinte(_dividir(_ARTIGO, self.limpo)[0])
        if (titulo := _TITULO_DO_ATO.search(limpo)) is not None:
            return " ".join(limpo[titulo.start() :].split())  # sem o menu do site
        return self._com_reticencias(limpo, _dividir(_ARTIGO, self.marcado)[0])

    def tem_o_texto(self, pedaco: str) -> bool:
        return _comparavel(pedaco) in _comparavel(self.limpo)


class PaginaDePdf(Pagina):
    """No PDF não se vê o que está riscado. Se o que foi citado aparece com duas redações, não se
    sabe qual vale, e a norma não é provada (brief 065)."""

    def situacao(self, c: Citada) -> tuple[str, str]:
        return self._achar(c)[:2]

    def texto(self, c: Citada) -> str:
        return " ".join(_sem_o_titulo_seguinte(self._achar(c)[2]).split())

    def _achar(self, c: Citada) -> tuple[str, str, str]:
        if not self.artigos:
            return NAO_PROVADA, "a página não pôde ser dividida em artigos", ""
        redacoes = self._redacoes(c)
        achadas = [x for x in redacoes if x is not None]
        if not achadas:
            if self.completa:
                return NAO_EXISTE, "não está na página oficial", ""
            return NAO_PROVADA, PDF_COM_IMAGEM, ""
        if None in redacoes or len({"".join(x.split()) for _, x in achadas}) > 1:
            return NAO_PROVADA, DUAS_REDACOES, ""
        if achadas[0][0]:
            return REVOGADA, "a página diz que foi revogado ou vetado", ""
        return CONFIRMADA, "", achadas[0][1]

    def _redacoes(self, c: Citada) -> list[tuple[bool, str] | None]:
        """Cada redação do que foi citado, e se a página a diz revogada; None no artigo de mesmo
        número que não o tem."""
        lidas: list[tuple[bool, str] | None] = []
        for m, corpo in _dividir(_ARTIGO, self.limpo)[1]:
            if _numero_do_artigo(m) != c.artigo:
                continue
            caput, paragrafos = _dividir(_PARAGRAFO, corpo)
            morto = _revogado_no_fim(caput) and not paragrafos
            partes = [caput]
            if c.paragrafo != "caput":
                partes = [x for p, x in paragrafos if _nome_do_paragrafo(p) == c.paragrafo]
            do_artigo = [(morto or _revogado_no_fim(x), x) for x in partes]
            for padrao, qual in ((_INCISO, c.inciso), (_ALINEA, c.alinea)):
                if qual is not None:
                    do_artigo = [
                        (revogada or _revogado_no_fim(dentro), dentro)
                        for revogada, parte in do_artigo
                        for x, dentro in _dividir(padrao, parte)[1]
                        if next(g for g in x.groups() if g).lower() == qual.lower()
                    ]
            lidas += do_artigo or [None]
        return lidas


_NOTA_DE_REVOGADO = re.compile(r"\(\s*(?:revogad|vetad)[oa]\b[^()]*\)[\s.;]*$", re.I)


def _revogado_no_fim(parte: str) -> bool:
    """A nota fica no fim do texto que ela revoga; o inciso tem a dele."""
    em_si = _dividir(_INCISO, parte)[0]
    return bool(_REVOGADO.match(em_si) or _NOTA_DE_REVOGADO.search(em_si))


# ---------------------------------------------------------------------------
# O PDF (brief 065)
# ---------------------------------------------------------------------------

SEM_LEITOR = "falta o leitor de PDF"
PDF_RUIM = "o PDF não pôde ser lido"
PDF_COM_IMAGEM = "não está no texto do PDF, que tem página sem texto"
DUAS_REDACOES = "o PDF traz mais de uma redação, e não mostra qual está riscada"

_NUMERO_DA_PAGINA = re.compile(r"(?:P[áa]gina\s+)?\d{1,4}(?:\s*(?:de|/)\s*\d{1,4})?", re.I)
_DO_SUMARIO = re.compile(r"(?:\.\s?){4,}\s*\d+$")
_PONTO_FINAL = re.compile(r"[.;:)”\"]$")
# Começam sempre uma linha nova.
_COMECA = re.compile(
    rf"Art(?:igo)?\.?\s*\d|(?:§\s*\d+{_ORDINAL}|Par[áa]grafo\s+[úu]nico)(?:\s*[-–.])*\s*[A-ZÀ-Ý(]"
    rf"|{_ROMANO}\s*[-–—]|ENUNCIADO\b"
    r"|(?:DESPACHO|RESOLUÇÃO|PORTARIA|INSTRUÇÃO|ATO|EDITAL)\b.*\bN[º°o.]"
)
# Começam, se a linha de antes acabou.
_TALVEZ_COMECE = re.compile(r"[A-ZÀ-Ý§(“\"]|[a-z]\s?\)")
_ARTIGO_NO_TITULO = re.compile(r"(?<=[A-ZÀ-Ý]{2}) (?=Art\.\s*\d)")


def _do_pdf(paginas: Sequence[str]) -> str:
    """O texto do PDF, com as linhas partidas juntas e sem o que se repete em toda página, o
    número da página e o sumário."""
    folhas = [[" ".join(x.split()) for x in p.split("\n") if x.strip()] for p in paginas]
    # Na ponta da página, e nunca o que começa um artigo: "ENUNCIADO 1" também se repete.
    vezes = Counter(y for f in folhas for y in {re.sub(r"\d+", "0", x) for x in [*f[:4], *f[-4:]]})
    de_toda_pagina = {x for x, n in vezes.items() if n > 1 and n > len(folhas) / 2}
    juntas: list[str] = []
    for folha in folhas:
        for x in folha:
            repetida = re.sub(r"\d+", "0", x) in de_toda_pagina and not _COMECA.match(x)
            if repetida or _NUMERO_DA_PAGINA.fullmatch(x) or _DO_SUMARIO.search(x):
                continue
            antes = juntas[-1] if juntas else ""
            if not antes or _comeca_outra(antes, x):
                juntas.append(x)
            else:
                partida = re.search(r"\w-$", antes) is not None
                juntas[-1] = antes + ("" if partida else " ") + x
    return _ARTIGO_NO_TITULO.sub("\n", "\n".join(juntas))


def _comeca_outra(antes: str, linha: str) -> bool:
    if _DIVISAO.match(linha):
        return not _CONTINUA.search(antes)
    if _COMECA.match(linha):
        # "nos termos do / Art. 5º da Lei": a frase não acabou. O inciso vem depois da vírgula.
        return antes.endswith(",") or not _CONTINUA.search(re.sub(r"; (?:e|ou)$", ";", antes))
    acabou = _PONTO_FINAL.search(antes) or re.search(r"[;,] (?:e|ou)$", antes)
    return acabou is not None and _TALVEZ_COMECE.match(linha) is not None


def _ler_pdf(conteudo: bytes) -> Pagina | str:
    """O `pypdf` não é do projeto: quem confere o traz no comando (`uv run --with pypdf`)."""
    try:
        pypdf = importlib.import_module("pypdf")
    except ImportError:
        return SEM_LEITOR
    try:
        paginas = [x.extract_text() or "" for x in pypdf.PdfReader(io.BytesIO(conteudo)).pages]
    except Exception:  # noqa: BLE001 - arquivo de fora, e cada defeito dele dá um erro próprio
        return PDF_RUIM
    texto = _do_pdf(paginas).replace("\xad", "").replace("\xa0", " ")
    texto = texto.replace("ﬁ", "fi").replace("ﬂ", "fl")  # letras que o PDF guarda juntas
    return PaginaDePdf(texto, texto, marcado=texto, completa=all(x.strip() for x in paginas))


def ler_pagina(conteudo: bytes, adct: bool = False) -> Pagina | str:
    """A página, ou por que não foi lida."""
    if conteudo.startswith(b"%PDF"):
        return _ler_pdf(conteudo)
    html = _decodificar(conteudo)
    leitor = _Texto()
    leitor.feed(html)
    leitor.close()
    return Pagina(
        _linhas(leitor.limpo),
        _linhas(leitor.inteiro),
        adct,
        _linhas_marcadas(leitor.marcado),
        completa="</html" in html.lower(),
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
    return _sem_confirmar(achadas) or Linha(
        f"{diploma}, {c}", NAO_PROVADA, "sem página na lista dos lotes"
    )


def _sem_confirmar(achadas: Sequence[Linha]) -> Linha | None:
    """Uma página que não abriu pode ter o que falta nas outras: não dá para dizer que não
    existe."""
    for s in (REVOGADA, NAO_PROVADA, NAO_EXISTE):
        for linha in achadas:
            if linha.situacao == s:
                return linha
    return None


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


# Brief 065: a espécie, o número e a data no título do ato, com o nome do órgão no meio. A nota
# "redação dada pela Resolução n. 617/2025", que vem antes do título, não tem esta forma.
_ORGAO_NO_TITULO = r"(?:(?:\s*[-–/]\s*|\s+)(?:E\s+)?[A-ZÀ-Ý]{2,}\b)*"
_TITULO_DO_ATO = re.compile(
    r"^(?P<especie>EMENDA\s+CONSTITUCIONAL|PORTARIA|INSTRU[ÇC][ÃA]O\s+NORMATIVA|RESOLU[ÇC][ÃA]O)"
    rf"(?P<conjunta>\s+CONJUNTA)?{_ORGAO_NO_TITULO}\s*N\s*[.º°o]*\s*(?P<numero>\d[\d.]*\d|\d)"
    rf"{_ORGAO_NO_TITULO}\s*,?\s*DE\s+(?:\d{{1,2}}\s*[º°o]?\s+DE\s+[A-ZÇ]+\s+DE\s+)?"
    r"(?P<ano>1[89]\d\d|20\d\d)\b",
    re.M | re.I,
)
_ORGAOS = {
    "CNJ": "Conselho Nacional de Justiça",
    "CNMP": "Conselho Nacional do Ministério Público",
    "TCU": "Tribunal de Contas da União",
    "TSE": "Tribunal Superior Eleitoral",
    "INSS": "Instituto Nacional do Seguro Social",
    "MDS": "Assistência Social, Família e Combate à Fome",
}
_SIGLA_NA_CITACAO = re.compile(r"\b[A-Z]{3,}\b")
_REGIMENTOS = {
    "regimento interno do crps": "regimento interno do conselho de recursos da previdencia social"
}


def _liso(texto: str) -> str:
    return " ".join(citacoes.dobrar(texto).lower().split())


def e_da_lei(pagina: Pagina, lei: str, norma: str = "", endereco: str = "") -> bool:
    """O endereço vem de uma lista: antes de confirmar, a página tem de dizer de que lei é. Em
    `norma`, a citação como está escrita: o órgão dela tem de estar no cabeçalho ou no endereço."""
    if lei.startswith("constituicao federal") or lei == "adct":
        return _CONSTITUICAO.search(pagina.cabecalho) is not None
    if lei in _REGIMENTOS:
        return _REGIMENTOS[lei] in _liso(pagina.cabecalho)
    titulo = _TITULO_DO_ATO.search(_dividir(_ARTIGO, pagina.limpo)[0])
    if titulo is not None and _e_o_ato(titulo, lei, norma):
        return _e_do_orgao(pagina, norma, endereco)
    ato = _ATO_NO_CABECALHO.search(pagina.cabecalho)
    if ato is None or lei != _ato_do_cabecalho(ato):
        return False
    return not lei.startswith("resolucao") or _e_do_orgao(pagina, norma, endereco)


def _ato_do_cabecalho(m: re.Match[str]) -> str:
    return f"{_liso(m['especie'])} {m['numero'].replace('.', '')} {m['ano']}"


def _e_o_ato(titulo: re.Match[str], lei: str, norma: str) -> bool:
    """O ato conjunto tem numeração própria: "Instrução Normativa 1/2026" não é a conjunta."""
    conjunta = "conjunta" in f"{lei} {_liso(norma)}"
    mesmo = _ato_do_cabecalho(titulo) == lei.replace("portaria conjunta", "portaria")
    return mesmo and conjunta == (titulo["conjunta"] is not None)


def _e_do_orgao(pagina: Pagina, norma: str, endereco: str) -> bool:
    cabecalho = _liso(pagina.cabecalho)
    onde = set(re.findall(r"\w+", f"{cabecalho} {endereco.lower()}"))
    return all(
        sigla.lower() in onde or _liso(_ORGAOS.get(sigla, sigla)) in cabecalho
        for sigla in _SIGLA_NA_CITACAO.findall(norma.partition(", art.")[0])
    )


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
    lei = normas.com_adct(n).lei
    achadas: list[Linha] = []
    for endereco in enderecos:
        pagina = paginas.ler(endereco, adct=lei == "adct")
        linha = Linha(n.norma, NAO_PROVADA, "", endereco)
        if isinstance(pagina, str):
            linha.motivo = pagina
        elif not e_da_lei(pagina, lei, n.norma, endereco):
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
    return _sem_confirmar(achadas) or Linha(n.norma, NAO_PROVADA, SEM_ENDERECO)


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
    das_leis = paginas_das_leis(leitor, tabela, linhas_dos_lotes, avulsos)
    return das_leis | paginas_dos_conselhos(linhas_dos_lotes)


# ---------------------------------------------------------------------------
# As súmulas do CARF e os enunciados do CRPS (brief 065)
# ---------------------------------------------------------------------------

PAGINA_DO_CARF = (
    "https://www.gov.br/carf/pt-br/jurisprudencia/sumulas-carf/"
    "sumulas-consolidadas-com-os-acordaos-precedentes"
)
SEM_ENUNCIADOS = "a página não traz os enunciados"
PELA_METADE = "não está no que se leu, e a página não veio inteira"
SEM_SEPARAR = "o programa não soube separar o enunciado na página"
# Como começa cada enunciado.
_CONSELHOS = {
    "CARF": re.compile(
        r"^S[úu]mula\s+CARF\s+n\s*[.º°o]*\s*(?P<numero>\d+)(?![\d/])\s*(?P<resto>$|[(:.–-].*$)",
        re.M | re.I,
    ),
    "CRPS": re.compile(
        r"^ENUNCIADO\s+(?:CRPS\s+)?(?:N\s*[.º°o]*\s*)?(?P<numero>\d+)(?![\d/])(?P<resto>.*)$", re.M
    ),
}
_FIM_DO_ENUNCIADO = re.compile(r"^Ac[óo]rd[ãa](?:os|o)\s+Precedentes?\b", re.M | re.I)
_DENTRO = r"[^()]*(?:\([^()]*\)[^()]*)*"
_NOTA_DO_CONSELHO = re.compile(
    rf"\((?={_DENTRO}\b(?:vinculante|s[úu]mula\s+(?:revogad|revisad|cancelad)a)\b){_DENTRO}\)\.?",
    re.I,
)
_LINHA_DE_NOTA = re.compile(
    r"^(?:Aprovad[oa]\b|S[úu]mula\s+(?:revogad|revisad|cancelad)a\b).*$", re.M
)
_SUMULA_REVOGADA = re.compile(r"\bs[úu]mula\s+(?:revogada|cancelada)\b", re.I)
_TITULO_COM_DATA = re.compile(
    r"^(?:DESPACHO|RESOLUÇÃO|PORTARIA|INSTRUÇÃO|ATO|EDITAL|PUBLICAD[OA])\b.*?"
    r"(?:\b(?P<dia>\d{1,2})[º°]?\s+DE\s+(?P<mes>[A-ZÇ]+)\s+DE\s+(?P<ano>\d{4})"
    r"|\b(?P<d>\d{1,2})[/.](?P<m>\d{1,2})[/.](?P<a>\d{4}))\b",
    re.M | re.I,
)
_MESES = (
    *("janeiro", "fevereiro", "marco", "abril", "maio", "junho", "julho", "agosto"),
    *("setembro", "outubro", "novembro", "dezembro"),
)


@dataclass(frozen=True)
class _DoConselho:
    texto: str
    revogado: bool
    quando: tuple[int, int, int] | None  # a data do ato que o publicou


def _data(m: re.Match[str]) -> tuple[int, int, int] | None:
    if m["a"]:
        return int(m["a"]), int(m["m"]), int(m["d"])
    mes = _liso(m["mes"])
    return (int(m["ano"]), _MESES.index(mes) + 1, int(m["dia"])) if mes in _MESES else None


def _enunciados_da_pagina(texto: str, orgao: str) -> dict[int, list[_DoConselho]]:
    """Número → cada vez que o enunciado aparece com texto. O índice de links não traz texto."""
    lidos: dict[int, list[_DoConselho]] = defaultdict(list)
    datas = list(_TITULO_COM_DATA.finditer(texto)) if orgao == "CRPS" else []
    for m, corpo in _dividir(_CONSELHOS[orgao], texto)[1]:
        seguinte = next((d.start() - m.end() for d in datas if d.start() >= m.end()), len(corpo))
        corpo = f"{m['resto']}\n{_FIM_DO_ENUNCIADO.split(corpo[:seguinte], maxsplit=1)[0]}"
        if not re.search(r"\w", corpo):
            continue
        revogado = _SUMULA_REVOGADA.search(corpo) is not None
        corpo = _LINHA_DE_NOTA.sub("", _NOTA_DO_CONSELHO.sub("", corpo))
        revogado = revogado or _REVOGADO.match(corpo) is not None
        revogado = revogado or _NOTA_DE_REVOGADO.search(corpo) is not None
        limpo = " ".join(_sem_o_titulo_seguinte(corpo.lstrip(" .:–-\n")).split())
        antes = [d for d in datas if d.start() < m.start()]
        lidos[int(m["numero"])].append(
            _DoConselho(limpo, revogado, _data(antes[-1]) if antes else None)
        )
    return lidos


def _o_ultimo(achados: Sequence[_DoConselho]) -> _DoConselho | None:
    """O publicado por último: pela data do ato ou, sem data nenhuma, pela ordem da página. None
    se uns têm data e outros não, e eles são diferentes."""
    if all(x.quando for x in achados):
        return max(enumerate(achados), key=lambda x: (x[1].quando or (0, 0, 0), x[0]))[1]
    if not any(x.quando for x in achados) or len({(x.texto, x.revogado) for x in achados}) == 1:
        return achados[-1]
    return None


def _do_conselho(
    n: lista.NormaCitada, orgao: str, enderecos: Sequence[str], paginas: Paginas
) -> Linha:
    achadas = []
    for endereco in enderecos:
        linha = Linha(n.norma, NAO_PROVADA, "", endereco)
        achadas.append(linha)
        pagina = paginas.ler(endereco)
        if isinstance(pagina, str):
            linha.motivo = pagina
            continue
        todos = _enunciados_da_pagina(pagina.limpo, orgao)
        achados = todos.get(int(n.chave.rpartition(":")[2]), [])
        if not todos:
            linha.motivo = SEM_ENUNCIADOS
        elif not achados and pagina.completa:
            linha.situacao, linha.motivo = NAO_EXISTE, "não está na página oficial"
        elif not achados:
            linha.motivo = PELA_METADE
        elif (ultimo := _o_ultimo(achados)) is None:
            linha.motivo = "a página traz mais de uma redação, e não diz qual é a última"
        elif ultimo.revogado:
            linha.situacao, linha.texto = REVOGADA, ultimo.texto
            linha.motivo = "a página diz que foi revogado"
        elif not ultimo.texto:
            linha.motivo = SEM_SEPARAR
        else:
            linha.situacao, linha.texto = CONFIRMADA, ultimo.texto
            return linha
    return _sem_confirmar(achadas) or Linha(n.norma, NAO_PROVADA, SEM_ENDERECO)


def paginas_dos_conselhos(linhas: Sequence[dict[str, str]]) -> dict[str, list[str]]:
    """A página do CARF é uma só, e está aqui; a do CRPS é a que os lotes usaram."""
    do_crps = Counter(
        x["fonte"].split("#", 1)[0].strip() for x in linhas if x["diploma"].strip() == "CRPS"
    )
    return {
        "CARF": [PAGINA_DO_CARF],
        "CRPS": [e for e, _ in do_crps.most_common() if _OFICIAL.match(e)],
    }


def _conferir(
    n: lista.NormaCitada,
    enderecos: Mapping[str, Sequence[str]],
    paginas: Paginas,
    exportacao: Mapping[str, Enunciado] | None,
) -> Linha:
    if not n.chave:
        linha = Linha(n.norma, NAO_PROVADA, "o programa não sabe que norma é")
    elif n.lei:
        linha = _da_lista(n, enderecos.get(normas.com_adct(n).lei, []), paginas)
    elif (orgao := n.chave.partition(":")[0]) in _CONSELHOS:
        linha = _do_conselho(n, orgao, enderecos.get(orgao, []), paginas)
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
