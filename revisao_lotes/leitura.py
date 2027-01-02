"""Leitura da pasta dos lotes: índice, petição, ficha, normas e ordem de envio."""

from __future__ import annotations

import csv
import functools
import hashlib
import json
import re
from collections import Counter
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

INDICE = "indice.csv"
NORMAS = "normas_conferidas.csv"
CONFERIDA = "conferida"
NOMES_IGUAIS = {"CF": "Constituição Federal", "CC": "Código Civil"}
SEM_LINHA = "sem linha na lista"
NOME_SEGURO = re.compile(r"[A-Za-z0-9_-]{1,50}")

COMECOS_DO_GRUPO_1 = (
    "Recurso",
    "Agravo",
    "Apelação",
    "Razões",
    "Contrarrazões",
    "Contraminuta",
    "Embargos",
    "Contestação",
    "Defesa",
    "Impugnação",
    "Resposta",
    "Habeas Corpus",
    "Revisão Criminal",
    "Carta Testemunhável",
    "Correição",
    "Reclamação ao Conselho",
    "Manifestação de Inconformidade",
    "Exceção",
)
AREAS_DO_GRUPO_2 = ("Penal", "Penal empresarial", "Execução penal", "Infância e juventude")
PALAVRAS_DO_GRUPO_3 = (
    "Improbidade",
    "Execução",
    "Cumprimento de Sentença",
    "Falência",
    "Recuperação",
)

Linha = Mapping[str, str]


@dataclass(frozen=True)
class Peticao:
    id: str
    lote: str
    tipo: str
    area: str
    texto: str
    ficha: str
    normas: str

    @property
    def sha256(self) -> str:
        return impressao(self.texto)


@dataclass(frozen=True)
class Lidos:
    peticoes: list[Peticao]  # na ordem de envio
    nao_lidas: list[tuple[str, str]]  # id e motivo
    conferidas: int


def impressao(texto: str) -> str:
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def ler_texto(caminho: Path) -> str:
    """O texto como está no disco, sem trocar a quebra de linha."""
    return caminho.read_bytes().decode("utf-8")


def caminho_da_peticao(pasta: Path, lote: str, ident: str) -> Path:
    return pasta / f"lote_{lote}" / f"{ident}.md"


# --- ordem de envio -----------------------------------------------------------------------


def grupo(tipo: str, area: str) -> int:
    if tipo.startswith(COMECOS_DO_GRUPO_1):
        return 1
    if area in AREAS_DO_GRUPO_2:
        return 2
    if any(palavra in tipo for palavra in PALAVRAS_DO_GRUPO_3):
        return 3
    return 4


def ordenar(peticoes: Iterable[Peticao]) -> list[Peticao]:
    """Pelo grupo; dentro dele, uma petição de cada tipo por vez, pela ordem do id."""
    vistas: Counter[tuple[int, str]] = Counter()
    chaves: list[tuple[int, int, str, Peticao]] = []
    for peticao in sorted(peticoes, key=lambda p: p.id):
        numero = grupo(peticao.tipo, peticao.area)
        chaves.append((numero, vistas[numero, peticao.tipo], peticao.id, peticao))
        vistas[numero, peticao.tipo] += 1
    return [peticao for *_, peticao in sorted(chaves, key=lambda c: c[:3])]


# --- normas ---------------------------------------------------------------------------------

_NUMERO = r"\d[\d.]*(?:\s*º)?(?:-[A-Z]\b)?"
_SEQUENCIA_DE_PARAGRAFOS = re.compile(
    rf"§§\s*{_NUMERO}(?:(?:\s*,\s*(?:[IVXLC]+\s*,\s*)?(?!e\b)|\s+e\s+|\s+a\s+){_NUMERO})*"
)
_PARAGRAFO = re.compile(rf"§\s*{_NUMERO}")
_ARTIGO = re.compile(r"(\d[\d.]*)(?:\s*º)?(?:-([A-Z])\b)?")
_ENTRE_ASPAS = re.compile(r"[\"“][^\"”]*[\"”]")
_NUMERADO = re.compile(r"(\D.*?)\s+(\d[\d.]*)")

Artigo = tuple[int, str]


def _artigo(achado: re.Match[str]) -> Artigo:
    return int(achado[1].replace(".", "")), achado[2] or ""


def _faixa(inicio: Artigo, fim: Artigo) -> set[Artigo]:
    if inicio[0] == fim[0] and inicio[1] and fim[1]:
        letras = range(ord(inicio[1]), ord(fim[1]) + 1)
        return {(inicio[0], chr(letra)) for letra in letras}
    return {(numero, "") for numero in range(inicio[0], fim[0] + 1)} | {inicio, fim}


@functools.cache
def referencias(dispositivo: str) -> frozenset[tuple[str, Artigo]]:
    """Os artigos, a súmula ou o tema que o dispositivo nomeia, sem parágrafo nem inciso."""
    if not re.match(r"arts?\.", dispositivo):
        numerado = _NUMERADO.match(dispositivo)
        if numerado is None:
            return frozenset({(dispositivo, (0, ""))})
        return frozenset({(numerado[1], (int(numerado[2].replace(".", "")), ""))})
    achados: set[tuple[str, Artigo]] = set()
    for pedaco in re.split(r"\b(?=arts?\.)", dispositivo):
        texto = _PARAGRAFO.sub("", _SEQUENCIA_DE_PARAGRAFOS.sub("", _ENTRE_ASPAS.sub("", pedaco)))
        numeros = list(_ARTIGO.finditer(texto))
        if pedaco.startswith("art.") and numeros:
            achados.add(("art.", _artigo(numeros[0])))
        elif pedaco.startswith("arts."):
            for posicao, achado in enumerate(numeros):
                achados.add(("art.", _artigo(achado)))
                anterior = numeros[posicao - 1] if posicao else None
                if anterior and re.fullmatch(r"\s+a\s+", texto[anterior.end() : achado.start()]):
                    faixa = _faixa(_artigo(anterior), _artigo(achado))
                    achados |= {("art.", artigo) for artigo in faixa}
    return frozenset(achados)


def _diploma(nome: str) -> str:
    nome = " ".join(nome.split())
    return NOMES_IGUAIS.get(nome, nome)


def linhas_das_normas(norma: str, lista: Sequence[Linha]) -> list[Linha]:
    """O mesmo dispositivo; sem ele, todas as linhas do mesmo artigo, súmula ou tema."""
    nome, _, dispositivo = norma.partition(", ")
    dispositivo = " ".join(dispositivo.split())
    do_diploma = [linha for linha in lista if _diploma(linha["diploma"]) == _diploma(nome)]
    iguais = [x for x in do_diploma if " ".join(x["dispositivo"].split()) == dispositivo]
    if iguais:
        return iguais
    procuradas = referencias(dispositivo)
    return [x for x in do_diploma if procuradas & referencias(x["dispositivo"])]


def texto_das_normas(normas: Iterable[str], lista: Sequence[Linha]) -> str:
    partes: list[str] = []
    for norma in normas:
        linhas = linhas_das_normas(norma, lista)
        if not linhas:
            partes.append(f"- {norma}: {SEM_LINHA}")
            continue
        partes.append(f"- {norma}:")
        partes += [
            f"  - {x['diploma']}, {x['dispositivo']}. O que diz: {x['o_que_diz']}. "
            f"Fonte: {x['fonte']}. Consulta: {x['data_da_consulta']}."
            for x in linhas
        ]
    return "\n".join(partes)


# --- a pasta ------------------------------------------------------------------------------------


def _csv(caminho: Path) -> list[dict[str, str]]:
    with caminho.open(encoding="utf-8", newline="") as arquivo:
        return list(csv.DictReader(arquivo, delimiter=";"))


def _ler_peticao(pasta: Path, linha: Linha, lista: Sequence[Linha]) -> Peticao | str:
    """A petição, ou o motivo de não ter sido lida."""
    ident, lote = linha["id"], linha["lote"]
    if not (NOME_SEGURO.fullmatch(ident) and NOME_SEGURO.fullmatch(lote)):
        return "id ou lote com caractere que não serve para nome de arquivo"
    caminho = caminho_da_peticao(pasta, lote, ident)
    try:
        texto = ler_texto(caminho)
        ficha = ler_texto(caminho.with_suffix(".json"))
        normas = json.loads(ficha)["normas"]
    except OSError:
        return "arquivo da petição ou da ficha não encontrado"
    except (ValueError, KeyError, TypeError):
        return "ficha fora do formato"
    return Peticao(
        id=ident,
        lote=lote,
        tipo=linha["tipo"],
        area=linha["area"],
        texto=texto,
        ficha=ficha,
        normas=texto_das_normas(normas, lista),
    )


def lotes_do_indice(pasta: Path) -> set[str]:
    return {linha["lote"] for linha in _csv(pasta / INDICE)}


def ler_lotes(pasta: Path, lotes: Collection[str]) -> Lidos:
    """As petições conferidas desses lotes."""
    lista = _csv(pasta / NORMAS)
    conferidas = [
        x for x in _csv(pasta / INDICE) if x["situacao"] == CONFERIDA and x["lote"] in lotes
    ]
    peticoes: list[Peticao] = []
    nao_lidas: list[tuple[str, str]] = []
    for linha in conferidas:
        lida = _ler_peticao(pasta, linha, lista)
        if isinstance(lida, str):
            nao_lidas.append((linha["id"], lida))
        else:
            peticoes.append(lida)
    return Lidos(ordenar(peticoes), nao_lidas, len(conferidas))
