"""As normas de cada petição, para a conferência e para a exportação (brief 052).

`scripts/conferir_normas.py --peticoes` e `python -m exportacao exportar` leem por aqui, para as
duas verem as mesmas normas. A leitura junta a do `Leitor` da lista, a das súmulas com o tribunal
por extenso, a dos enunciados do CARF e do CRPS e a das orientações do TST. O que nenhuma identifica
fica sem `chave`.
"""

from __future__ import annotations

import difflib
import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from exportacao import dispositivos, lista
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


_ORIENTACAO = re.compile(
    r"\bOrientação\s+Jurisprudencial\s+(?:n[.º°]+\s*)?(?P<numero>\d+)\s+da\s+Subseção\s+"
    r"(?P<qual>II?)\s+Especializada\s+em\s+Dissídios\s+Individuais"
    r"(?:\s+do\s+(?:TST|Tribunal\s+Superior\s+do\s+Trabalho)\b)?"
)


def _das_subsecoes(linha: str) -> list[lista.NaLinha]:
    """As orientações jurisprudenciais do TST que dizem de qual subseção são (brief 065)."""
    return [
        (
            lista.NormaCitada(
                f"Orientação Jurisprudencial {m['numero']} da Subseção {m['qual']} Especializada "
                "em Dissídios Individuais do TST",
                f"TST:OJ:SDI{len(m['qual'])}:{int(m['numero'])}",
            ),
            *m.span(),
        )
        for m in _ORIENTACAO.finditer(linha)
    ]


# ---------------------------------------------------------------------------
# "da mesma lei" e "do mesmo Código" (brief 065)
# ---------------------------------------------------------------------------

_MESMA = re.compile(r"(?P<mesma>mesm[oa]\s+)(?P<que>lei\b|[Cc]ódigo\b)?")
# A lei que o programa não sabe qual é: depois dela, "a mesma lei" também não se sabe.
_OUTRA_LEI = re.compile(
    r"\b[Ll]ei\s+(?:(?:[Mm]unicipal|[Ee]stadual|[Dd]istrital|[Oo]rgânica)\b"
    r"|(?:n[.º°o]*\s*)?\[)"
)
_E_LEI = re.compile(r"(?:lei|lei complementar|decreto-lei) \d")


@dataclass
class _Anteriores:
    """A última lei e o último Código citados até aqui na petição, como se escrevem por inteiro.
    Vazio: nenhum, ou um que o programa não conhece."""

    lei: str = ""
    codigo: str = ""


@dataclass(frozen=True)
class _Trocada:
    """A linha com a lei no lugar de "mesma lei", e de onde veio cada pedaço dela."""

    texto: str
    trocas: tuple[tuple[int, int, int, int], ...] = ()  # início e fim na nova; início e fim antes

    def antes(self, inicio: int, fim: int) -> tuple[int, int]:
        """Onde o trecho da linha nova está na de antes."""
        return self._ponto(inicio, False), self._ponto(fim, True)

    def _ponto(self, onde: int, no_fim: bool) -> int:
        desvio = 0
        for a, b, de, ate in self.trocas:
            if onde >= b:
                desvio = ate - b
            elif onde > a:
                return ate if no_fim else de
        return onde + desvio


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
        # A lei → o nome com "Código" e o número, como estão em nomes_das_leis.json.
        self._codigos: dict[str, tuple[str, str]] = {}
        for x in arquivos.ler_json(citacao_completa.NOMES, NomesDasLeis).leis:
            nome = next((n for n in x.nomes if "Código" in n), "")
            if nome and (lei := self.leitor.lei([x.lei])):
                self._codigos.setdefault(lei, (nome, x.lei))

    def da_peticao(self, p: Peticao, d: Dividida) -> list[list[Citada]]:
        """As normas de cada componente, na ordem deles. As citações são completadas só para
        saber de que lei é cada artigo."""
        textos = [d.texto[c.inicio : c.fim] for c in d.componentes]
        completos = self._completador.completar_partes(textos, p.normas, d.texto)
        return self._dos_textos(zip(textos, (c.texto for c in completos), strict=True))

    def do_texto(self, original: str, completo: str) -> list[Citada]:
        """As normas do texto, na ordem e sem repetir."""
        return self._dos_textos([(original, completo)])[0]

    def _dos_textos(self, textos: Iterable[tuple[str, str]]) -> list[list[Citada]]:
        """Cada texto é um componente da mesma petição: "a mesma lei" e a súmula sem o tribunal
        podem estar num, e a lei e o tribunal, em outro."""
        anteriores = _Anteriores()
        lidos: list[list[tuple[lista.NormaCitada, str]]] = []
        for original, completo in textos:
            pares = zip(original.split("\n"), completo.split("\n"), strict=True)
            lidos.append(
                [
                    (norma, _no_original(linha, completa, inicio, fim))
                    for linha, completa in pares
                    for norma, inicio, fim in self._da_linha(completa, anteriores)
                ]
            )
        sumulas = _sumulas_com_tribunal(norma for lido in lidos for norma, _ in lido)
        return [_sem_repetir(_sem_os_soltos(_com_tribunal(lido, sumulas))) for lido in lidos]

    def _trocar_a_mesma(self, linha: str, anteriores: _Anteriores) -> _Trocada:
        """A lei no lugar de "mesma lei", só onde um artigo a pede; e guarda a última da linha."""
        leis = self._completador._leis(linha)
        vistas = [(x.inicio, x.fim, self._por_inteiro(x)) for x in leis if self._conta(linha, x)]
        for m in _OUTRA_LEI.finditer(linha):
            if not any(inicio < m.end() and m.start() < fim for inicio, fim, _ in vistas):
                vistas.append((*m.span(), ""))
        vistas.sort()
        novo, trocas, lido, seguinte = "", [], 0, 0

        def passar_ate(onde: int) -> None:
            nonlocal seguinte
            while seguinte < len(vistas) and vistas[seguinte][0] < onde:
                inicio, fim, inteira = vistas[seguinte]
                anteriores.lei = inteira
                if "Código" in inteira + linha[inicio:fim]:
                    anteriores.codigo = inteira
                seguinte += 1

        for c in dispositivos.ler(linha, []):
            de = dispositivos._DA_LEI.match(linha, c.fim)
            a_mesma = _MESMA.match(linha, de.end()) if de is not None else None
            if a_mesma is None:
                continue
            inicio, fim = a_mesma.span()
            passar_ate(inicio)
            inteira, ja_diz = "", any(x.inicio == a_mesma.end("mesma") for x in leis)
            if ja_diz:
                fim = a_mesma.end("mesma")  # "da mesma Lei 11.343/2006"
            elif a_mesma["que"] is not None:
                inteira = anteriores.lei if a_mesma["que"] == "lei" else anteriores.codigo
            if inteira or ja_diz:
                novo += linha[lido:inicio] + inteira
                trocas.append((len(novo) - len(inteira), len(novo), inicio, fim))
                lido = fim
        passar_ate(len(linha))
        return _Trocada(novo + linha[lido:], tuple(trocas))

    def _conta(self, linha: str, x: citacao_completa._Lei) -> bool:
        """É uma lei, e não um decreto, um regimento ou um título ("Do Que a Lei Exige")."""
        if x.completa or x.linha is not None:
            return _E_LEI.match(x.lei) is not None
        return not linha.startswith("#")

    def _por_inteiro(self, x: citacao_completa._Lei) -> str:
        """Como se escreve, com o nome do Código e o número; vazio se não se sabe o número."""
        nomes = self._codigos.get(x.lei, ())
        if x.linha is not None:
            return f"{nomes[0] if nomes else x.escrita} – {x.linha.lei}"
        if not x.completa:
            return ""
        return f"{nomes[0]} – {nomes[1]}" if nomes else x.escrita

    def _da_linha(self, escrita: str, anteriores: _Anteriores) -> list[lista.NaLinha]:
        """O que mais de uma leitura acha entra uma vez, pela que o identificou."""
        trocada = self._trocar_a_mesma(escrita, anteriores)
        linha = trocada.texto
        nao_sao = self._nomes_de_titulo(linha)
        da_lista = [
            (com_adct(norma), inicio, fim)
            for norma, inicio, fim in self.leitor.da_linha(linha)
            if norma.chave or (inicio, fim) not in nao_sao
        ]
        conselhos = [*_dos_conselhos(linha), *_das_subsecoes(linha)]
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
        lidas = sorted([*ficam, *novas, *sem_tribunal], key=lambda x: x[1])
        return [(norma, *trocada.antes(inicio, fim)) for norma, inicio, fim in lidas]

    def _nomes_de_titulo(self, linha: str) -> set[tuple[int, int]]:
        """Num título, "Lei Exige" não é lei: sem o número, só conta o nome da tabela."""
        if not linha.startswith("#"):
            return set()
        return {
            (x.inicio, x.fim)
            for x in self._completador._leis(linha)
            if not x.completa and x.motivo == citacao_completa.SEM_NUMERO
        }


_ADCT = "ato das disposicoes constitucionais transitorias"


def com_adct(n: lista.NormaCitada) -> lista.NormaCitada:
    """Por extenso ou pela sigla, é o mesmo "adct"."""
    if n.lei != _ADCT:
        return n
    return replace(n, lei="adct", chave="adct" + n.chave.removeprefix(_ADCT))


_SEM_TRIBUNAL = re.compile(r"Súmula (?P<numero>\d+(?:\.\d{3})*) \(")
_SOLTO = re.compile(r"(?:§§?|incisos?\b|alíneas?\b)")


def _sumulas_com_tribunal(normas: Iterable[lista.NormaCitada]) -> dict[str, lista.NormaCitada]:
    """Número → a súmula, quando a petição só cita uma com ele."""
    achadas: dict[str, dict[str, lista.NormaCitada]] = defaultdict(dict)
    for n in normas:
        if ":SUMULA" in n.chave:
            achadas[n.chave.rpartition(":")[2]][n.chave] = n
    unicas = {numero: list(x.values())[0] for numero, x in achadas.items() if len(x) == 1}
    return {numero: n for numero, n in unicas.items() if ":SUMULA:" in n.chave}


def _com_tribunal(
    lido: Iterable[tuple[lista.NormaCitada, str]], sumulas: Mapping[str, lista.NormaCitada]
) -> list[tuple[lista.NormaCitada, str]]:
    feitos = []
    for norma, literal in lido:
        m = None if norma.chave else _SEM_TRIBUNAL.match(norma.norma)
        numero = m["numero"].replace(".", "") if m is not None else ""
        feitos.append((sumulas.get(numero, norma), literal))
    return feitos


def _sem_os_soltos(
    lido: list[tuple[lista.NormaCitada, str]],
) -> list[tuple[lista.NormaCitada, str]]:
    """O "inciso II" solto não gera item, se o componente já tem norma identificada."""
    if not any(norma.chave for norma, _ in lido):
        return lido
    return [x for x in lido if x[0].chave or _SOLTO.match(x[0].norma) is None]


def _sem_repetir(lido: Iterable[tuple[lista.NormaCitada, str]]) -> list[Citada]:
    normas: dict[str, lista.NormaCitada] = {}
    literais: dict[str, dict[str, None]] = defaultdict(dict)
    for norma, literal in lido:
        qual = norma.chave or f"?{literal}"
        normas.setdefault(qual, norma)
        literais[qual][literal] = None
    return [Citada(n, tuple(literais[qual])) for qual, n in normas.items()]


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
            # Só o que o claw_precedentes tem: o código do CARF e o do CRPS não existem lá.
            dos_conselhos = n.chave.startswith(("CARF:", "CRPS:"))
            if not n.lei and linha.texto_oficial and not dos_conselhos:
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
        _, codigo, *_, numero = n.chave.split(":")
        tipo = codigo.partition("_")[0].lower()
        return {
            "norm_type": tipo if tipo in ("sumula", "tema") else "outra",
            "norm_identifier": numero,
            "document_title": n.norma,
        }


def por_chave(relatorio: lista.RelatorioDasNormas) -> Mapping[str, Conferida]:
    return {x.chave: (s, x) for s, linhas in relatorio.listas.items() for x in linhas if x.chave}
