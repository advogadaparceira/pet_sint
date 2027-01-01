"""As normas de cada petição, para a conferência e para a exportação (brief 052).

`scripts/conferir_normas.py --peticoes` e `python -m exportacao exportar` leem por aqui, para as
duas verem as mesmas normas. A leitura junta a do `Leitor` da lista, a das súmulas com o tribunal
por extenso e a dos enunciados do CARF e do CRPS. O que nenhuma identifica fica sem `chave`.
"""

from __future__ import annotations

import difflib
import re
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from exportacao import lista
from exportacao.componentes import Dividida
from exportacao.modelos import DADOS
from fabrica import acervo
from fabrica.acervo import Peticao
from fabrica.comum.arquivos import Arquivos, ErroArquivo
from fabrica.comum.formatos import Modelo, NomesDasLeis
from fabrica.conferencia import citacao_completa, citacoes
from fabrica.estado import Servicos

DAS_PETICOES = "peticoes"  # o escopo do relatório que conferiu as petições
SITES = "sites_do_pandora_96.json"
# As listas do relatório de `scripts/conferir_normas.py`.
CONFIRMADA = lista.CONFIRMADA
NAO_EXISTE = "não existe"
REVOGADA = "revogada ou cancelada"
NAO_PROVADA = "não provada"
RETICENCIAS = "(...)"

TRIBUNAIS = {
    "STJ": "Superior Tribunal de Justiça",
    "STF": "Supremo Tribunal Federal",
    "TST": "Tribunal Superior do Trabalho",
    "TNU": "Turma Nacional de Uniformização",
    "TSE": "Tribunal Superior Eleitoral",
    "TCU": "Tribunal de Contas da União",
}


# ---------------------------------------------------------------------------
# Súmulas e temas
# ---------------------------------------------------------------------------

_TRIBUNAL = "|".join([*TRIBUNAIS, *TRIBUNAIS.values()])
_PRECEDENTE = re.compile(
    r"\b(?P<especie>(?i:s[úu]mulas?(?:\s+vinculantes?)?)|SV"
    r"|(?i:temas?(?:\s+repetitivos?|\s+de\s+repercuss[ãa]o\s+geral)?))"
    rf"(?:\s+(?:d[oa]\s+)?(?P<antes>{_TRIBUNAL}))?\s+(?:n(?:[.º°]|\.\s?º)s?\s*)?"
    r"(?P<numeros>\d+(?:\.\d{3})*(?:(?:\s*,\s*|\s+e\s+)\d+(?:\.\d{3})*)*)(?!\d)"
)
_DEPOIS = re.compile(rf"[^.;\n]{{0,60}}?\b(?P<tribunal>{_TRIBUNAL})\b")
_SIGLA = {nome: sigla for sigla, nome in TRIBUNAIS.items()}
_NUMERO = re.compile(r"\d+(?:\.\d{3})*")


def _precedentes(texto: str) -> list[tuple[str, str, int, int]]:
    """Como mostrar, o identificador e onde está, com o tribunal, se ele vem depois."""
    lidos = []
    for m in _PRECEDENTE.finditer(texto):
        especie = m["especie"].lower()
        proximo = _PRECEDENTE.search(texto, m.end())
        depois = _DEPOIS.match(texto, m.end(), proximo.start() if proximo else len(texto))
        dito = m["antes"] or (depois["tribunal"] if depois else "")
        tribunal = _SIGLA.get(dito, dito)
        fim = depois.end() if depois and not m["antes"] else m.end()
        if "vinculante" in especie or especie == "sv":
            tribunal, codigo, nome, fim = "STF", "SUMULA_VINCULANTE", "Súmula Vinculante", m.end()
        elif "tema" in especie:
            tribunal = "STF" if "geral" in especie else tribunal
            codigo, nome = ("TEMA_RG" if tribunal == "STF" else "TEMA_REPETITIVO"), "Tema"
        else:
            codigo, nome = "SUMULA", "Súmula"
        for numero in _NUMERO.findall(m["numeros"]):
            limpo = str(int(numero.replace(".", "")))
            mostrar = f"{nome} {limpo}" + (f" do {tribunal}" if tribunal else "")
            id_ = f"{tribunal}:{codigo}:{limpo}" if tribunal else ""
            lidos.append((mostrar, id_, m.start(), fim))
    return lidos


def precedentes_do_texto(texto: str) -> list[tuple[str, str]]:
    """(como mostrar, identificador do claw_precedentes); sem o tribunal, sem identificador."""
    return [(mostrar, id_) for mostrar, id_, _, _ in _precedentes(texto)]


_DO_CONSELHO = re.compile(
    r"\b(?P<especie>[Ss]úmula|[Ee]nunciado)s?\s+(?:(?P<antes>CARF|CRPS)\s+)?(?:n[.º°]+\s*)?"
    r"(?P<numeros>\d+(?:(?:\s*,\s*|\s+e\s+)\d+)*)(?!\d)"
    r"(?:(?:\s*,\s*incisos?\s+[IVX]+(?:(?:\s*,\s*|\s+e\s+)[IVX]+)*\s*,?)?"
    r"\s+do\s+(?P<depois>CARF|CRPS)\b)?"
)


def _dos_conselhos(linha: str) -> list[lista.NaLinha]:
    """Os enunciados do CARF e do CRPS. O claw_precedentes não os tem, e a conferência não os
    prova; identificá-los serve para achar o link oficial deles na lista dos lotes."""
    lidos: list[lista.NaLinha] = []
    for m in _DO_CONSELHO.finditer(linha):
        orgao = m["antes"] or m["depois"]
        if orgao:
            especie = m["especie"].capitalize()
            codigo = citacoes.dobrar(especie).upper()
            lidos += [
                (lista.NormaCitada(f"{especie} {n} do {orgao}", f"{orgao}:{codigo}:{n}"), *m.span())
                for n in _NUMERO.findall(m["numeros"])
            ]
    return lidos


# ---------------------------------------------------------------------------
# As normas de uma petição
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Citada:
    """Uma norma de um componente e cada forma como está escrita no texto da petição."""

    norma: lista.NormaCitada
    literais: tuple[str, ...]


def _toca(a: lista.NaLinha, outras: Sequence[lista.NaLinha]) -> bool:
    return any(a[1] < fim and inicio < a[2] for _, inicio, fim in outras)


def _no_original(original: str, completa: str, inicio: int, fim: int) -> str:
    """O pedaço da linha completada, como está na linha da petição."""
    if original == completa:
        return original[inicio:fim]
    blocos = difflib.SequenceMatcher(None, completa, original, autojunk=False).get_matching_blocks()
    onde = [
        (b.b + max(inicio, b.a) - b.a, b.b + min(fim, b.a + b.size) - b.a)
        for b in blocos
        if max(inicio, b.a) < min(fim, b.a + b.size)
    ]
    return original[onde[0][0] : onde[-1][1]].strip() if onde else completa[inicio:fim]


class LeitorDasPeticoes:
    def __init__(self, arquivos: Arquivos) -> None:
        self.leitor = lista.Leitor(arquivos)
        self._completador = citacao_completa.ler(arquivos)

    def da_peticao(self, p: Peticao, d: Dividida) -> list[list[Citada]]:
        """As normas de cada componente, na ordem deles. As citações são completadas só para
        saber de que lei é cada artigo."""
        textos = [d.texto[c.inicio : c.fim] for c in d.componentes]
        completos = self._completador.completar_partes(textos, p.normas, d.texto)
        return [self.do_texto(t, c.texto) for t, c in zip(textos, completos, strict=True)]

    def do_texto(self, original: str, completo: str) -> list[Citada]:
        """As normas do texto, na ordem e sem repetir."""
        normas: dict[str, lista.NormaCitada] = {}
        literais: dict[str, dict[str, None]] = defaultdict(dict)
        pares = zip(original.split("\n"), completo.split("\n"), strict=True)
        for linha, completa in pares:
            for norma, inicio, fim in self._da_linha(completa):
                literal = _no_original(linha, completa, inicio, fim)
                qual = norma.chave or f"?{literal}"
                normas.setdefault(qual, norma)
                literais[qual][literal] = None
        return [Citada(n, tuple(literais[qual])) for qual, n in normas.items()]

    def _da_linha(self, linha: str) -> list[lista.NaLinha]:
        """O que mais de uma leitura acha entra uma vez, pela que o identificou."""
        da_lista = list(self.leitor.da_linha(linha))
        conselhos = _dos_conselhos(linha)
        precedentes: list[lista.NaLinha] = [
            (lista.NormaCitada(nome if id_ else f"{nome} (sem dizer de quem é)", id_), inicio, fim)
            for nome, id_, inicio, fim in _precedentes(linha)
        ]
        com_tribunal = [x for x in precedentes if x[0].chave and not _toca(x, conselhos)]
        sabidos = [*conselhos, *com_tribunal]
        ficam = [x for x in da_lista if x[0].chave or not _toca(x, sabidos)]
        sem_tribunal = [
            x for x in precedentes if not x[0].chave and not _toca(x, [*ficam, *conselhos])
        ]
        novas = [x for x in sabidos if not _toca(x, [y for y in ficam if y[0] == x[0]])]
        return sorted([*ficam, *novas, *sem_tribunal], key=lambda x: x[1])


_PONTA = re.compile(r"^(?:[\s.,;:–—-]|\(\.\.\.\))+|(?:\s|\(\.\.\.\))+$")


def texto_oficial(texto: str) -> str:
    """O texto da página sem a pontuação do começo e sem "(...)" nas pontas."""
    return _PONTA.sub("", texto)


# ---------------------------------------------------------------------------
# O item de `normas`
# ---------------------------------------------------------------------------


class SitesDoPandora(Modelo):
    """Os sites em que o pandora_96 aceita o link de cada tipo de fonte."""

    origem: str
    commit: str
    data: str
    norma: list[str]
    jurisprudencia: list[str]


def ler_sites(pasta: Path = DADOS) -> SitesDoPandora:
    return SitesDoPandora.model_validate_json((pasta / SITES).read_text("utf-8"))


def do_site(link: str, sites: Sequence[str]) -> bool:
    """O endereço é de um dos sites, por parte inteira do nome: "jus.br" não é "falsojus.br"."""
    endereco = urlsplit(link.strip())
    nome = (endereco.hostname or "").lower()
    return endereco.scheme in ("http", "https") and any(
        nome == s or nome.endswith(f".{s}") for s in sites
    )


# O começo da lei no `Leitor` → `norm_type` e, quando o número e o ano bastam, como se escreve.
_ESPECIES = {
    "lei complementar": ("lei_complementar", "Lei Complementar"),
    "lei": ("lei", "Lei"),
    "decreto-lei": ("decreto_lei", "Decreto-Lei"),
    "decreto": ("decreto", "Decreto"),
    "medida provisoria": ("medida_provisoria", "Medida Provisória"),
    "emenda constitucional": ("emenda_constitucional", "Emenda Constitucional"),
    "constituicao federal de": ("constituicao", ""),
    "resolucao": ("resolucao", ""),
    "portaria conjunta": ("portaria", ""),
    "portaria": ("portaria", ""),
    "instrucao normativa": ("instrucao_normativa", ""),
    "regimento interno": ("regimento", ""),
}
_LEI_COM_NUMERO = re.compile(r"(?P<especie>.+?) (?P<numero>\d[\w-]*)(?: (?P<ano>\d{4}))?")
_DO_ENUNCIADO = re.compile(
    r"(?P<especie>súmula vinculante|súmula|tema|enunciado)\s+(?P<numero>\d[\d.]*)\b", re.I
)


def _com_ponto(numero: str) -> str:
    inteiro, traco, resto = numero.partition("-")
    return f"{int(inteiro):,}".replace(",", ".") + traco + resto if inteiro.isdigit() else numero


def _id_do_enunciado(orgao: str, dispositivo: str) -> str:
    """O identificador do que a lista dos lotes chama de "STF" e "Tema 1.009"."""
    m = _DO_ENUNCIADO.match(dispositivo.strip())
    if m is None:
        return ""
    codigo = {
        "súmula": "SUMULA",
        "súmula vinculante": "SUMULA_VINCULANTE",
        "enunciado": "ENUNCIADO",
        "tema": "TEMA_RG" if orgao == "STF" else "TEMA_REPETITIVO",
    }[m["especie"].lower()]
    return f"{orgao}:{codigo}:{int(m['numero'].replace('.', ''))}"


Conferida = tuple[str, lista.NormaConferida]  # a lista do relatório em que está, e a linha


class Montador:
    """Escreve cada norma como o pandora_96 a recebe."""

    def __init__(self, servicos: Servicos, leitor: LeitorDasPeticoes, pasta: Path = DADOS) -> None:
        self._leitor = leitor.leitor
        self._sites = ler_sites(pasta)
        nomes = servicos.arquivos.ler_json(citacao_completa.NOMES, NomesDasLeis)
        self._nomes: dict[str, str] = {}
        for x in nomes.leis:
            por_extenso = next((n for n in x.nomes if not n.isupper()), "")
            if por_extenso and (lei := self._leitor.lei([x.lei])):
                self._nomes.setdefault(lei, por_extenso)
        self._links = self._dos_lotes(servicos)

    def _dos_lotes(self, servicos: Servicos) -> dict[str, str]:
        """Lei ou identificador do enunciado → o link oficial mais usado nos lotes."""
        pasta = servicos.lotes
        try:
            linhas = acervo._csv(pasta.ler_bytes(acervo.NORMAS)) if pasta is not None else []
        except ErroArquivo:
            linhas = []
        leis: dict[str, str] = {}
        usados: dict[str, Counter[str]] = defaultdict(Counter)
        for x in linhas:
            diploma, dispositivo = x["diploma"].strip(), x["dispositivo"].strip()
            link = x["fonte"].split("#", 1)[0].strip()
            if not do_site(link, self._sites.norma):
                continue
            if dispositivo.lower().startswith("art"):
                if diploma not in leis:
                    formas = [diploma, *citacoes.OUTRAS_FORMAS.get(diploma, [])]
                    leis[diploma] = self._leitor.lei(formas)
                qual = leis[diploma]
            else:
                qual = _id_do_enunciado(_SIGLA.get(diploma, diploma), dispositivo)
            if qual:
                usados[qual][link] += 1
        return {qual: links.most_common(1)[0][0] for qual, links in usados.items()}

    def item(self, citada: Citada, conferida: Conferida | None) -> dict[str, Any]:
        n = citada.norma
        literais = list(citada.literais)
        if not n.chave:
            return {
                "norm_type": "outra",
                "citacao_literal": literais,
                "conferencia": "nao_identificada",
            }
        feito = self._da_lei(n) if n.lei else self._do_enunciado(n)
        feito["citacao_literal"] = literais
        situacao, linha = conferida if conferida is not None else (NAO_PROVADA, None)
        provada = linha is not None and situacao in (CONFIRMADA, REVOGADA)
        texto = texto_oficial(linha.texto_oficial) if linha is not None and provada else ""
        if texto:
            feito |= {"main_text": texto, "texto_integral": RETICENCIAS not in texto}
        link = linha.link if linha is not None and provada else ""
        feito |= self._link(link or self._links.get(n.lei or n.chave, ""), enunciado=not n.lei)
        if linha is not None:
            feito["capturado_em"] = linha.data.isoformat()
            # Só o que o claw_precedentes tem: o código de outro não existiria lá.
            if not n.lei and linha.texto_oficial:
                feito["external_id"] = n.chave
        if provada:
            feito["current_status"] = "vigente" if situacao == CONFIRMADA else "revogada"
        feito["conferencia"] = {CONFIRMADA: "confirmada", REVOGADA: "revogada"}.get(
            situacao, "nao_provada"
        )
        return feito

    def _link(self, link: str, enunciado: bool) -> dict[str, str | None]:
        aceitos = self._sites.jurisprudencia if enunciado else self._sites.norma
        if do_site(link, aceitos):
            return {"source_url": link}
        if do_site(link, self._sites.norma):  # oficial, mas o pandora_96 não aceita neste tipo
            return {"source_url": None, "link_oficial": link}
        return {"source_url": None}

    def _da_lei(self, n: lista.NormaCitada) -> dict[str, Any]:
        escrita = n.norma.partition(", art.")[0]
        m = _LEI_COM_NUMERO.fullmatch(n.lei)
        especie = m["especie"] if m is not None else "regimento interno"
        sem_numero = m is None and not n.lei.startswith(especie)
        tipo, como = ("outra", "") if sem_numero else _ESPECIES.get(especie, ("outra", ""))
        feito: dict[str, Any] = {"norm_type": tipo}
        nome = escrita
        if m is not None:
            ano = m["ano"]
            feito["norm_identifier"] = m["numero"] + (f"/{ano}" if ano else "")
            if como:
                nome = f"{como} {_com_ponto(m['numero'])}" + (f"/{ano}" if ano else "")
        conhecida = self._nomes.get(n.lei)
        tem_numero = tipo != "constituicao"
        feito["document_title"] = f"{conhecida} ({nome})" if conhecida and tem_numero else nome
        if n.artigo:
            feito["dispositivo"] = lista._do_artigo(n.artigo, n.paragrafo, n.inciso, n.alinea)
        return feito

    def _do_enunciado(self, n: lista.NormaCitada) -> dict[str, Any]:
        _, codigo, numero = n.chave.split(":")
        tipo = codigo.partition("_")[0].lower()
        return {
            "norm_type": tipo if tipo in ("sumula", "tema") else "outra",
            "norm_identifier": numero,
            "document_title": n.norma,
        }


def por_chave(relatorio: lista.RelatorioDasNormas) -> Mapping[str, Conferida]:
    return {x.chave: (s, x) for s, linhas in relatorio.listas.items() for x in linhas if x.chave}
