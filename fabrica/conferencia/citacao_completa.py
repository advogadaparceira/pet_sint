"""A citação completa: toda lei com o número, e todo artigo com a lei (brief 061).

Decisão do responsável de 27/12/2026: "Citar somente CDC está errado, eu quero CDC e o número
da lei". Um agente pode receber só um pedaço da petição; por isso a citação é completa todas as
vezes. É o programa que completa, sem IA:

- o nome ou a sigla de `dados/normas/nomes_das_leis.json` ganha " – Lei 8.078/90";
- o artigo sem a lei ganha a lei, só quando há uma resposta: a única lei da ficha com aquele
  artigo, a única citada na petição ou a única da tabela de normas, nesta ordem.

O erro caro é pôr a lei errada num artigo. Na dúvida, o texto fica como está, e a citação vai
para a lista (`Falta`). Títulos (`#`), linhas de citação (`>`), colchetes e aspas não mudam.
Brief 062: a citação que ele não resolve e o responsável resolveu está, por petição, em
`dados/acervo/citacoes_resolvidas.json` (`resolver`).
Só `ler` lê arquivo.
"""

from __future__ import annotations

import functools
import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from typing import Final, Literal

from fabrica.comum.arquivos import Arquivos
from fabrica.comum.formatos import (
    CitacaoDaPeticao,
    CitacoesResolvidas,
    FormasDeNorma,
    LeiPeloNome,
    NomesDasLeis,
    TabelaNormas,
)
from fabrica.conferencia import citacoes

NOMES: Final = "dados/normas/nomes_das_leis.json"
RESOLVIDAS: Final = "dados/acervo/citacoes_resolvidas.json"  # brief 062

SEM_NUMERO = "nome de lei sem o número, e a lei não está em nomes_das_leis.json"
DE_OUTRA = "o nome está ligado a outra lei, ou a outra versão dela; falta o número"
SEM_TRIBUNAL = "regimento interno sem dizer de qual tribunal"
SEM_RESPOSTA = "artigo sem a lei: nem a ficha, nem a petição, nem a tabela dizem qual é"
MAIS_DE_UMA = "artigo sem a lei, e mais de uma lei tem esse artigo"
SEM_LER = "artigo sem a lei, escrito de um modo que o programa não lê"
NORMA_VAGA = "o que está escrito depois do artigo não diz a lei com o número"

Lei = str  # a chave: "lei 8078 1990", "constituicao federal", "regimento interno do tst"


@dataclass(frozen=True)
class Falta:
    """Uma citação que continua incompleta."""

    trecho: str
    frase: str
    motivo: str


@dataclass(frozen=True)
class Acrescimo:
    """O que o programa escreveu num ponto do texto."""

    trecho: str  # o que estava escrito
    novo: str
    frase: str  # a frase inteira, já completa


@dataclass(frozen=True)
class Completa:
    texto: str
    nomes: int = 0
    artigos: list[Acrescimo] = field(default_factory=list)
    faltam: list[Falta] = field(default_factory=list)
    trocas: list[Acrescimo] = field(default_factory=list)  # as de nome, para conferir


@dataclass(frozen=True)
class Dispositivo:
    """O que uma citação diz, já com a lei."""

    lei: Lei
    artigo: str
    paragrafo: str
    inciso: str | None

    def tem(self, artigo: str, paragrafo: str, inciso: str | None) -> bool:
        """O artigo é este, com o parágrafo e o inciso, se citados."""
        return (
            self.artigo == artigo
            and (paragrafo == "caput" or self.paragrafo == paragrafo)
            and (inciso is None or self.inciso == inciso)
        )


# ---------------------------------------------------------------------------
# As leis de uma linha
# ---------------------------------------------------------------------------

type _Especie = Literal["ato", "nome", "sem_numero", "outra", "regimento", "vago"]


@dataclass(frozen=True)
class _Lei:
    """Uma lei escrita na linha: pelo número, pelo nome ou pelos dois, lado a lado."""

    inicio: int
    fim: int
    lei: Lei
    completa: bool
    escrita: str
    nome: tuple[int, int] | None = None  # onde está o nome que ganha o número
    linha: LeiPeloNome | None = None
    motivo: str = ""  # por que falta e o programa não completa


_FORA = "\x00"
# Não têm número: o nome já diz tudo.
_SEM_LEI_PROPRIA = ("ADCT", "Ato das Disposições Constitucionais Transitórias")
_COLCHETES = re.compile(r"<!--.*?-->|\[[^\]\n]*\]")
# "a", entre aspas, é a alínea; a frase entre aspas é de outra pessoa.
_ASPAS = re.compile(r"“[^”\n]{4,}(?:”|$)|«[^»\n]{4,}(?:»|$)|\"[^\"\n]*(?:\"|$)")
_ESPECIES = {
    "lc": "lei complementar",
    "ec": "emenda constitucional",
    "in": "instrucao normativa",
    "mp": "medida provisoria",
}
_FEMININAS = (
    *("lei", "emenda", "instrucao", "medida", "resolucao", "portaria", "circular"),
    *("deliberacao", "norma", "constituicao", "lgpd", "convencao"),
)
_LIGACAO = re.compile(r"[*_]*\s*(?P<sinal>[–—-]|,|\()\s*(?:(?:[oa]|n[oa])\s+)?[*_]*(?:Lei\s+)?$")
_NUMERO_VAGO = re.compile(
    r"\b(?:Lei|Decreto|Resolução|Portaria|Instrução Normativa|Emenda|Medida Provisória)"
    r"(?:[ -][A-ZÀ-Ú][\w/]*)*(?:\s+n[.º°o]*)?\s*\x00+"
)
_REGIMENTO = re.compile(
    r"\bRegimento\s+Interno\b(?P<de>\s+d[oa]s?\s+(?:(?:[A-Z]{2,}[\w/-]*)|(?:Tribunal|Conselho|"
    r"Superior|Supremo|Turma|Câmara|Corte|Colégio)(?:\s+(?:d[aeo]s?\s+|e\s+)?(?:[A-ZÀ-Ú]\w*|"
    r"\d+ª))+(?:/[A-Z]{2})?))?"
)
_GENERICO = re.compile(
    r"\b(?:Código|Lei|Estatuto|Consolidação)(?:\s+(?:Geral|Orgânica))?"
    r"(?:\s+(?:d[aeo]s?|às|a))?\s+(?!Federal\b|Estadual\b|Municipal\b|Distrital\b|Complementar\b"
    r"|Delegada\b|Social\b|N[.º°o])[A-ZÀ-Ú]\w+(?:\s+(?:(?:d[aeo]s?|e|às|a)\s+)*[A-ZÀ-Ú]\w+)*"
)
_OUTRO_NOME = re.compile(
    r"\s+(?:d[aeo]s?\s+)?(?!Art|Súmula|É\b)[A-ZÀ-Ú]\w"
    r"|\s+(?:(?:d[aeo]s?|dest[ae]|dess[ae])\s+)?(?:munic[ií]p|estad(?:o|ua)|distrit|loca[il])"
)
_ANTIGA = re.compile(r"\b(?:antig[oa]|revogad[oa]|anterior|velh[oa]|extint[oa])\s+$", re.I)
_ANO_DEPOIS = re.compile(r"(?:/(?P<curto>\d{2}(?:\d{2})?)|\s+de\s+(?P<longo>\d{4}))(?!\d)")
# "Constituição de advogado" e "constituição em mora" não são a lei.
_DA_CONSTITUICAO = re.compile(
    r"\b(?:[aà]|[dn]?as?|[dn]a|pela|própria|[dn]?est[ae]|nossa)\s+$", re.I
)


def _ano(escrito: str) -> str:
    if len(escrito) == 4:
        return escrito
    return f"20{escrito}" if int(escrito) < 30 else f"19{escrito}"


def _mascarar(linha: str) -> str:
    """A linha no mesmo tamanho, sem o que está entre colchetes e entre aspas."""
    if linha.lstrip().startswith(("#", ">")):
        return _FORA * len(linha)

    def fora(m: re.Match[str]) -> str:
        curta = m.group().startswith('"') and len(m.group()) <= 4 and m.group().endswith('"')
        return m.group() if curta else _FORA * len(m.group())

    return _ASPAS.sub(fora, _COLCHETES.sub(fora, linha))


class Completador:
    """As regras lidas uma vez; `completar` e `faltas` não guardam nada do texto."""

    def __init__(
        self,
        nomes: NomesDasLeis,
        tabela: TabelaNormas,
        formas: FormasDeNorma,
        resolvidas: Sequence[CitacaoDaPeticao] = (),
    ) -> None:
        self._resolvidas: dict[str, list[tuple[re.Pattern[str], CitacaoDaPeticao]]] = {}
        for x in resolvidas:
            # O que já está completo não casa: "art. 28 do Decreto 2.181/1997".
            seguinte = r"[\w-]|,?\s+(?:n[.º°o]*\s*)?\d|,?\s+d[ao]s?\s+[A-ZÀ-Ú]"
            if x.entra.startswith(x.sai):
                seguinte += f"|{re.escape(x.entra.removeprefix(x.sai))}"
            exato = re.compile(rf"(?<!\w){re.escape(x.sai)}(?!{seguinte})")
            self._resolvidas.setdefault(x.peticao, []).append((exato, x))
        self._atos = citacoes._expressoes(formas.model_dump_json()).atos
        self._por_nome: dict[str, tuple[LeiPeloNome, Lei]] = {}
        self._citar: dict[Lei, str] = {}
        for linha in nomes.leis:
            lei = self._chave_do_ato(linha.lei) or citacoes.igualar(linha.lei)
            for nome in linha.nomes:
                self._por_nome[nome] = linha, lei
            if linha.citar:
                em_si = linha.fica is not None
                self._citar[lei] = linha.citar if em_si else f"{linha.citar} – {linha.lei}"
        escritos = sorted(self._por_nome, key=len, reverse=True)
        self._nomes = re.compile(rf"(?<![\w/-])(?:{'|'.join(map(re.escape, escritos))})(?!\w)")
        em_expressao = "|".join(re.escape(re.escape(x)) for x in escritos)
        self._nomes_na_expressao = re.compile(rf"(?<!\w)(?:{em_expressao})(?!\w)")
        fora = sorted({*formas.nomes, *_SEM_LEI_PROPRIA} - set(escritos), key=len, reverse=True)
        self._sem_numero = re.compile(rf"(?<![\w/-])(?:{'|'.join(map(re.escape, fora))})(?!\w)")
        pares = [(nome, linha.lei) for nome, (linha, _) in self._por_nome.items() if not linha.fica]
        self._complementos = re.compile(
            "|".join(
                rf"(?<=(?<!\w){re.escape(nome)}) – {re.escape(lei)}(?![\d/])" for nome, lei in pares
            )
        )
        self._da_tabela = self._ler_tabela(tabela)

    def _ler_tabela(self, tabela: TabelaNormas) -> list[Dispositivo]:
        leis: dict[str, Lei] = {}
        for d in tabela.diplomas:
            lidas = [x for forma in [d.nome, *d.formas] for x in self._leis(forma)]
            certas = [x.lei for x in lidas if x.completa or x.linha is not None]
            leis[d.id] = certas[0] if certas else citacoes.igualar(d.nome)
        lista = []
        for x in tabela.dispositivos:
            _, artigo, paragrafo = citacoes.chave(x)
            texto = citacoes.dobrar(x.texto_vigente)
            incisos = re.findall(r"(?<![\w-])([IVXLCDM]+)\s*[-–—]", texto)
            for inciso in [None, *incisos]:
                lista.append(Dispositivo(leis[x.diploma], artigo, paragrafo, inciso))
        return lista

    # --- as leis da linha ------------------------------------------------------

    def _do_ato(self, m: re.Match[str]) -> Lei:
        especie = " ".join(citacoes._singular(citacoes.dobrar(m["especie"])).split())
        ano = m["ano"] or m["data"]
        numero = m["numero"].replace(".", "")
        return f"{_ESPECIES.get(especie, especie)} {numero} {_ano(ano) if ano else ''}".strip()

    def _chave_do_ato(self, escrito: str) -> Lei:
        m = self._atos.match(citacoes.dobrar(escrito))
        return self._do_ato(m) if m is not None else ""

    def _pelo_nome(self, linha: str, m: re.Match[str]) -> _Lei | None:
        """O nome da tabela; None se não é a lei."""
        nome, (dados, lei) = m.group(), self._por_nome[m.group()]
        inicio, fim = m.span()
        antes, depois = linha[:inicio], linha[fim:]
        constituicao = dados.fica is not None
        if nome.isupper() and re.match(r"\s+(?:n[.º°]\s*)?\d", depois):
            return None  # "CC 123.456" é conflito de competência
        if nome == "Constituição" and not _DA_CONSTITUICAO.search(antes):
            if _ANO_DEPOIS.match(depois) is None:
                return None
        brasileiro = re.match(r"\s+[Bb]rasileir[oa]\b", depois)
        if brasileiro is not None:
            fim += brasileiro.end()
            depois = linha[fim:]
        escrita = linha[inicio:fim]
        ano = _ANO_DEPOIS.match(depois)
        if ano is not None:
            certo = re.search(r"\d+$", dados.lei)
            fim += ano.end()
            escrita = linha[inicio:fim]
            if certo is None or _ano(ano["curto"] or ano["longo"]) != _ano(certo.group()):
                return self._outra(inicio, fim, escrita, constituicao)
            if constituicao:
                return _Lei(inicio, fim, lei, True, escrita)
        elif _OUTRO_NOME.match(depois) or _ANTIGA.search(antes):
            seguinte = re.match(r"\s+(?:d[aeo]s?\s+)?[A-ZÀ-Ú]\w+", depois)
            fim += seguinte.end() if seguinte is not None else 0
            return self._outra(inicio, fim, linha[inicio:fim], constituicao)
        elif constituicao and re.match(r"\s*\(1988\)", depois):
            return _Lei(inicio, fim, lei, True, escrita)
        elif constituicao and re.match(r"\s+(?:Estadual|estadual|anterior)\b", depois):
            return self._outra(inicio, fim, escrita, True)
        return _Lei(inicio, fim, lei, False, escrita, (inicio, fim), dados)

    @staticmethod
    def _outra(inicio: int, fim: int, escrita: str, constituicao: bool) -> _Lei:
        """Outra lei com o nome parecido. A Constituição de um Estado ou de outro ano já diz
        qual é; o código, sem o número, vai para a lista."""
        motivo = "" if constituicao else DE_OUTRA
        return _Lei(inicio, fim, citacoes.igualar(escrita), constituicao, escrita, motivo=motivo)

    def _soltas(self, linha: str) -> list[_Lei]:
        """Cada lei escrita, sem juntar o nome com o número."""
        lista: list[_Lei] = []
        ocupado: list[tuple[int, int]] = []

        def por(x: _Lei | None) -> None:
            if x is not None and not any(x.inicio < b and a < x.fim for a, b in ocupado):
                ocupado.append((x.inicio, x.fim))
                lista.append(x)

        dobrada = citacoes.dobrar(linha)
        for m in self._atos.finditer(dobrada):
            lei, fim = self._do_ato(m), m.end()
            por(_Lei(m.start(), fim, lei, True, linha[m.start() : fim]))
            while (outro := citacoes._OUTRO_ATO.match(dobrada, fim)) is not None:
                especie = lei.rsplit(" ", 2)[0]
                numero = f"{outro['numero'].replace('.', '')} {_ano(outro['ano'])}"
                onde = outro.start("numero")
                fim = outro.end()
                por(_Lei(onde, fim, f"{especie} {numero}", True, linha[onde:fim]))
        for m in _NUMERO_VAGO.finditer(linha):
            por(_Lei(*m.span(), citacoes.igualar(m.group()), True, m.group()))
        genericas = {m.start(): m for m in _GENERICO.finditer(linha)}
        for m in self._nomes.finditer(linha):
            if self._pelo_nome(linha, m) is not None:
                por(self._pelo_nome(linha, m))
                genericas.pop(m.start(), None)
        for m in _REGIMENTO.finditer(linha):
            motivo = "" if m["de"] else SEM_TRIBUNAL
            chave = citacoes.igualar(m.group())
            por(_Lei(*m.span(), chave, not motivo, m.group(), motivo=motivo))
        for m in [*self._sem_numero.finditer(linha), *genericas.values()]:
            completa = m.group() in _SEM_LEI_PROPRIA
            motivo = "" if completa else SEM_NUMERO
            chave = citacoes.igualar(m.group())
            por(_Lei(*m.span(), chave, completa, m.group(), motivo=motivo))
        return sorted(lista, key=lambda x: x.inicio)

    def _leis(self, linha: str) -> list[_Lei]:
        """As leis da linha; o nome e o número lado a lado são uma só."""
        juntas: list[_Lei] = []
        for x in self._soltas(linha):
            y = juntas[-1] if juntas else None
            ligacao = _LIGACAO.fullmatch(linha, y.fim, x.inicio) if y is not None else None
            if y is None or ligacao is None:
                juntas.append(x)
            elif x.lei == y.lei or (y.motivo and x.completa and not x.linha):
                fim = x.fim
                if ligacao["sinal"] == "(" and (fecha := re.match(r"[*_]*\)", linha[fim:])):
                    fim += fecha.end()
                completa = x.completa or y.completa
                nome, dados = (x.nome, x.linha) if x.nome else (y.nome, y.linha)
                escrita = y.escrita if y.completa else x.escrita
                juntas[-1] = _Lei(y.inicio, fim, x.lei, completa, escrita, nome, dados)
            elif y.nome and x.completa and ligacao["sinal"] != ",":
                # "Código Civil (Lei 3.071/1916)": o número ao lado é de outra lei.
                juntas[-1] = _Lei(y.inicio, y.fim, y.lei, False, y.escrita, motivo=DE_OUTRA)
                juntas.append(x)
            else:
                juntas.append(x)
        return juntas

    # --- os artigos da linha -----------------------------------------------------

    def _artigos(self, linha: str, leis: Sequence[_Lei]) -> _Artigos:
        if _TEM_ARTIGO.search(linha) is None:
            return _Artigos(linha, [], leis)
        return _Artigos(linha, citacoes._tokens(linha, []), leis)

    def citadas(self, texto: str) -> set[Dispositivo]:
        """Os artigos do texto que dizem de que lei são."""
        achadas: set[Dispositivo] = set()
        for linha in texto.split("\n"):
            lida = _mascarar(linha)
            if _TEM_ARTIGO.search(lida) is not None:
                achadas |= self._artigos(lida, self._leis(lida)).com_lei()
        return achadas

    @functools.lru_cache(maxsize=4096)  # noqa: B019 - o completador vive com o programa
    def _da_ficha(self, norma: str) -> tuple[frozenset[Dispositivo], str]:
        """Os dispositivos de uma linha da lista da ficha, e a lei como ela a escreve."""
        leis = self._leis(norma)
        return frozenset(self.citadas(norma)), leis[0].escrita if len(leis) == 1 else ""

    def _de_que_lei(
        self, grupo: _Grupo, ficha: Iterable[str], peticao: Iterable[Dispositivo]
    ) -> tuple[Lei, str]:
        """A única lei que tem os artigos do grupo, ou o motivo de não haver uma."""
        da_ficha = [d for n in ficha for d in self._da_ficha(n)[0]]
        citados = list(peticao)
        na_peticao = grupo.leis(citados)
        for fonte in (da_ficha, citados, self._da_tabela):
            leis = grupo.leis(fonte)
            if leis:
                # A mesma citação escrita com outra lei na petição também é dúvida.
                leis |= na_peticao
                return (leis.pop(), "") if len(leis) == 1 else ("", MAIS_DE_UMA)
        # A petição cita o artigo, com outro parágrafo ("art. 334, § 2º, do CPC" e, adiante,
        # "art. 334, § 7º"): serve se é a única lei com ele em tudo o que se conhece. Com
        # inciso, não: "art. 5º, LV" é da Constituição ainda que a petição cite outro art. 5º.
        so_artigos = _Grupo(0, 0, [(artigo, "caput", None) for artigo, _, _ in grupo.partes])
        leis = so_artigos.leis(citados)
        todas = so_artigos.leis([*da_ficha, *citados, *self._da_tabela])
        if leis and all(inciso is None for _, _, inciso in grupo.partes):
            return (leis.pop(), "") if len(todas) == 1 else ("", MAIS_DE_UMA)
        return "", SEM_RESPOSTA

    def _como_citar(self, lei: Lei, ficha: Iterable[str], escritas: dict[Lei, str]) -> str:
        if lei in self._citar:
            return self._citar[lei]
        for norma in ficha:
            dispositivos, escrita = self._da_ficha(norma)
            if escrita and any(d.lei == lei for d in dispositivos):
                escritas = {**escritas, lei: escrita}
                break
        escrita = escritas.get(lei) or _pelo_numero(lei)
        return f"{'da' if lei.startswith(_FEMININAS) else 'do'} {escrita}"

    def resolver(self, peticao: str, texto: str) -> Completa:
        """Brief 062: as citações desta petição que o responsável resolveu, sem as outras."""
        feitos: list[Acrescimo] = []
        for exato, x in self._resolvidas.get(peticao, []):
            linhas = texto.split("\n")
            for n, linha in enumerate(linhas):
                if linha.lstrip().startswith(("#", ">")):
                    continue
                nova, quantas = exato.subn(x.entra.replace("\\", r"\\"), linha)
                if quantas:
                    linhas[n] = nova
                    onde = nova.index(x.entra)
                    feitos += [Acrescimo(x.sai, x.entra, _frase(nova, onde))] * quantas
            texto = "\n".join(linhas)
        return Completa(texto, artigos=feitos)

    # --- completar -----------------------------------------------------------------

    def completar(
        self, texto: str, ficha: Sequence[str] = (), peticao: str | None = None
    ) -> Completa:
        """`ficha`: a lista de normas da ficha. `peticao`: a petição inteira."""
        [feita] = self.completar_partes([texto], ficha, peticao or "")
        return feita

    def completar_partes(
        self, partes: Sequence[str], ficha: Sequence[str] = (), peticao: str = ""
    ) -> list[Completa]:
        """As partes de uma petição. O que se completa numa é citação para as outras: repete-se
        até nada mais mudar, e por isso rodar de novo não muda nada."""
        feitas = [Completa(p) for p in partes]
        citadas = self.citadas(peticao)
        while True:
            citadas |= {d for f in feitas for d in self.citadas(f.texto)}
            novas = [self._uma_vez(f.texto, ficha, citadas) for f in feitas]
            mudou = any(n.texto != f.texto for n, f in zip(novas, feitas, strict=True))
            feitas = [
                Completa(
                    n.texto,
                    f.nomes + n.nomes,
                    [*f.artigos, *n.artigos],
                    n.faltam,
                    [*f.trocas, *n.trocas],
                )
                for n, f in zip(novas, feitas, strict=True)
            ]
            if not mudou:
                return feitas

    def _uma_vez(self, texto: str, ficha: Sequence[str], citadas: set[Dispositivo]) -> Completa:
        novas: list[str] = []
        total = Completa("")
        nomes = 0
        for linha in texto.split("\n"):
            feita = self._linha(linha, ficha, citadas)
            novas.append(feita.texto)
            nomes += feita.nomes
            total.artigos.extend(feita.artigos)
            total.faltam.extend(feita.faltam)
            total.trocas.extend(feita.trocas)
        return Completa("\n".join(novas), nomes, total.artigos, total.faltam, total.trocas)

    def _linha(self, linha: str, ficha: Sequence[str], citadas: set[Dispositivo]) -> Completa:
        lida = _mascarar(linha)
        leis = self._leis(lida)
        # (de, até, texto novo, trecho escrito, é artigo)
        edicoes: list[tuple[int, int, str, str, bool]] = []
        faltam: list[tuple[int, str, str]] = []
        for x in leis:
            if x.completa:
                continue
            if x.nome is None or x.linha is None:
                faltam.append((x.inicio, linha[x.inicio : x.fim], x.motivo))
                continue
            de, ate = x.nome
            escrito = linha[de:ate]
            novo = x.linha.fica or f"{escrito} – {x.linha.lei}"
            edicoes.append((de, ate, novo, escrito, False))
        for g in self._artigos(lida, leis).sem_lei():
            escrito = linha[g.inicio : g.fim]
            if g.motivo:
                faltam.append((g.inicio, escrito, g.motivo))
                continue
            lei, motivo = self._de_que_lei(g, ficha, citadas)
            if motivo:
                faltam.append((g.inicio, escrito, motivo))
                continue
            citar = self._como_citar(lei, ficha, {x.lei: x.escrita for x in leis if x.completa})
            virgula = ", " if g.com_partes else " "
            edicoes.append((g.fim, g.fim, f"{virgula}{citar}", escrito, True))
        if not edicoes and not faltam:
            return Completa(linha)
        novo = linha
        onde: list[tuple[int, str, str, bool]] = []
        for de, ate, texto, escrito, artigo in sorted(edicoes, reverse=True):
            novo = f"{novo[:de]}{texto}{novo[ate:]}"
            anda = len(texto) - (ate - de)
            onde = [(p + anda, e, n, a) for p, e, n, a in onde]
            onde.append((de, escrito, texto, artigo))
        feitos = [
            (Acrescimo(escrito, texto, _frase(novo, p)), artigo)
            for p, escrito, texto, artigo in reversed(onde)
        ]
        return Completa(
            novo,
            sum(not artigo for _, artigo in feitos),
            [a for a, artigo in feitos if artigo],
            [Falta(t, _frase(linha, p), m) for p, t, m in sorted(faltam)],
            [a for a, artigo in feitos if not artigo],
        )

    def faltas(self, texto: str) -> list[Falta]:
        """O que uma petição nova não pode ter: nome de lei sem o número e artigo sem a lei."""
        achadas: list[Falta] = []
        for linha in texto.split("\n"):
            lida = _mascarar(linha)
            leis = self._leis(lida)
            onde = [(x.inicio, x.fim, x.motivo or SEM_O_NUMERO) for x in leis if not x.completa]
            onde += [
                (g.inicio, g.fim, g.motivo or SEM_A_LEI)
                for g in self._artigos(lida, leis).sem_lei()
            ]
            achadas += [Falta(linha[a:b], _frase(linha, a), m) for a, b, m in sorted(onde)]
        return achadas

    def com_numero_opcional(self, padrao: str) -> str:
        """A expressão de um texto exato, que casa também com ele já completo: "do CDC" acha
        "do CDC – Lei 8.078/90" inteiro, e o número não fica sozinho atrás de outra lei."""
        return self._nomes_na_expressao.sub(self._mais_o_numero, padrao)

    def _mais_o_numero(self, m: re.Match[str]) -> str:
        dados, _ = self._por_nome[m.group().replace("\\ ", " ").replace("\\-", "-")]
        novo = f" – {dados.lei}" if dados.fica is None else dados.fica.removeprefix(m.group())
        return f"{m.group()}(?:{re.escape(novo)})?" if novo != dados.fica else m.group()

    def sem_numeros(self, texto: str) -> str:
        """O texto sem os complementos que a regra escreve depois dos nomes: serve para
        comparar com o que foi escrito antes dela."""
        return self._complementos.sub("", texto) if " – " in texto else texto


_NUMERO_ACRESCENTADO = re.compile(r"(?<=[^\W\d]) – (?:Decreto-)?Lei \d[\d.]*/\d{2,4}(?!\d)")
_CONSTITUICAO = re.compile(
    r"\bConstituição(?: Federal| da República(?: Federativa do Brasil)?)?(?: de 1988)?(?!\w)"
)


def sem_complementos(texto: str) -> str:
    """Só para comparar dois textos, um deles escrito antes da regra: sem nenhum número depois
    do nome da lei, e com a Constituição escrita de um modo só."""
    sem = _CONSTITUICAO.sub("Constituição Federal", _NUMERO_ACRESCENTADO.sub("", texto))
    return re.sub(r"\bCF/(?:19)?88\b", "CF", sem)


SEM_O_NUMERO = "nome de lei sem o número da lei"
SEM_A_LEI = "artigo sem dizer de que lei é"


def _pelo_numero(lei: Lei) -> str:
    """ "lei 9099 1995" → "Lei 9.099/1995"."""
    especie, numero, ano = (lei.rsplit(" ", 2) + ["", ""])[:3]
    if not numero.isdigit():
        return lei
    nome = "-".join(p.capitalize() for p in especie.split("-")) if "-" in especie else ""
    nome = nome or " ".join(p.capitalize() for p in especie.split())
    return f"{nome} {int(numero):,}".replace(",", ".") + (f"/{ano}" if ano else "")


def _frase(linha: str, posicao: int) -> str:
    for inicio, fim in citacoes._frases(linha):
        if inicio <= posicao < fim or fim == len(linha):
            return linha[inicio:fim].strip()
    return linha.strip()


# ---------------------------------------------------------------------------
# Os artigos sem lei de uma linha
# ---------------------------------------------------------------------------

_TEM_ARTIGO = re.compile(r"\b[Aa]rt(?:s?\.|igos?\b)|\bARTS?\.|\bARTIGOS?\b")
_ALINEA = r"(?:(?:al[ií]neas?|letras?)\s+)?[\"“][a-z][\"”]|(?:al[ií]neas?|letras?)\s+[a-z]\b"
_PARTE = (
    rf"(?:(?:{_ALINEA})(?:\s*,\s*\d{{1,2}}(?![\d.,/]*\d))?|(?:incisos?\s+)?[IVXLCDM]+\b"
    r"|§§?\s*\d+[º°o]?(?:-[A-Z])?|caput\b|parágrafo único)"
)
# As partes que o leitor não lê e que ainda são do artigo: ", "a" e "c"", " e II", "-C".
_RESTO = re.compile(rf"(?:-[A-Z]\b|(?:\s*,\s*e\s+|\s*,\s*|\s+e\s+|\s+a\s+|\s+ou\s+){_PARTE})+")
_SEGUINTES = re.compile(r"\s+e\s+(?:seguintes|ss\.|segs?\.)")
# "arts. 33, § 2º, "c", e 44 do Código Penal": o 44 é do mesmo grupo, e a lei vale para os dois.
_MAIS_ARTIGOS = re.compile(
    rf"(?:(?:\s*,\s*e\s+|\s*,\s*|\s+e\s+)\d[\d.]*[º°o]?(?:-[A-Z]\b)?(?:{_RESTO.pattern})?)+"
)
_NAO_LIDO = re.compile(
    r"\s*(?:,\s*e|c/c|e|ou|,|/)\s*(?:arts?\.\s*)?\d+(?![\d.,]*\s*(?:%|dias|meses|anos))"
)
_DA_NORMA = re.compile(
    r"[*_)]*\s*,?\s*(?:d[ao]s?|n[ao]s?|dest[ae]|daquel[ae])\s+"
    r"(?:(?:mesm|referid|citad|própri)[oa]\s+)?"
)
_DE_ALGO = re.compile(r"\s*,?\s*(?:d[ao]s?|dest[ae]|daquel[ae])\s+")


@dataclass
class _Grupo:
    """Um ou mais artigos citados juntos, sem a lei."""

    inicio: int
    fim: int
    partes: list[tuple[str, str, str | None]]  # artigo, parágrafo e inciso
    com_partes: bool = False
    motivo: str = ""

    def leis(self, dispositivos: Iterable[Dispositivo]) -> set[Lei]:
        """As leis que têm todos os artigos do grupo."""
        lista = list(dispositivos)
        por_parte = [{d.lei for d in lista if d.tem(*parte)} for parte in self.partes]
        return set.intersection(*por_parte) if por_parte else set()


class _Artigos(citacoes._Leitor):
    """O leitor de citações, com todas as leis da linha, e não só as da tabela."""

    def __init__(self, linha: str, tokens: list[citacoes._Token], leis: Sequence[_Lei]) -> None:
        super().__init__("", [])
        self.texto, self.leis_da_linha = linha, leis
        self.t = _com_as_leis(linha, tokens, leis) if tokens else self.t
        self.sem: list[_Grupo] = []
        self.ler()

    def emitir(self, specs: list[citacoes._Spec], inicio: int, fim: int) -> None:
        super().emitir(specs, inicio, fim)
        soltos = [s for s in specs if s.diploma is None and not s.sem_diploma]
        if not soltos:
            return
        partes = [
            (s.artigo, e.paragrafo, e.inciso)
            for s in soltos
            for e in s.entradas or [citacoes._Entrada()]
        ]
        ultimo = soltos[-1]
        ate = max(s.fim for s in soltos)
        grupo = _Grupo(self._comeco(inicio, ate), ate, partes)
        # "§ 3º do art. 14": as partes vêm antes, e a lei segue o artigo sem vírgula.
        antes = citacoes.dobrar(self.texto[grupo.inicio : grupo.fim]).lower()
        grupo.com_partes = bool(ultimo.entradas) and antes.startswith("art")
        if any(s.ilegivel for s in soltos):
            grupo.motivo = SEM_LER
        self.sem.append(grupo)

    def _comeco(self, inicio: int, fim: int) -> int:
        """Em "art. 6º do CDC, e art. 14", o que falta começa depois da lei já escrita."""
        dentro = [t for t in self.t if inicio <= t.inicio < fim]
        leis = [n for n, t in enumerate(dentro) if t.tipo == "DIPLOMA"]
        if not leis:
            return inicio
        resto = [t.inicio for t in dentro[leis[-1] + 1 :] if t.tipo in ("ART", "NUM")]
        return resto[0] if resto else inicio

    def com_lei(self) -> set[Dispositivo]:
        lidos = {Dispositivo(c.diploma, c.artigo, c.paragrafo, c.inciso) for c in self.resolvidas}
        for g in self.sem_lei(com_a_escrita_depois=True):
            if g.motivo.startswith("="):
                lidos |= {Dispositivo(g.motivo[1:], *parte) for parte in g.partes}
        return lidos

    def sem_lei(self, com_a_escrita_depois: bool = False) -> list[_Grupo]:
        """Os grupos sem lei. A lei escrita depois, na mesma frase e antes de outro artigo,
        já basta."""
        achados: list[_Grupo] = []
        for g in self.sem:
            resto = _RESTO.match(self.texto, g.fim)
            fim, com_partes = g.fim, g.com_partes
            if resto is not None:
                fim, com_partes = resto.end(), True
            if (seguintes := _SEGUINTES.match(self.texto, fim)) is not None:
                fim = seguintes.end()
            outros = _MAIS_ARTIGOS.match(self.texto, fim)
            lei = self._escrita_depois(outros.end() if outros is not None else fim)
            if lei is not None:
                if com_a_escrita_depois:
                    achados.append(_Grupo(g.inicio, fim, g.partes, motivo=f"={lei.lei}"))
                continue
            motivo = g.motivo
            if not motivo and _NAO_LIDO.match(self.texto, fim) is not None:
                motivo = SEM_LER
            if not motivo and _DE_ALGO.match(self.texto, fim) is not None:
                motivo = NORMA_VAGA
            achados.append(_Grupo(g.inicio, fim, g.partes, com_partes, motivo))
        for n in self.nao_resolvidas:  # "artigo primeiro"
            if re.fullmatch(r"(?i)art(?:s?\.|igos?)\s*[^\W\d]+", n.trecho):
                achados.append(_Grupo(n.posicao, n.posicao + len(n.trecho), [], motivo=SEM_LER))
        return achados

    def _escrita_depois(self, fim: int) -> _Lei | None:
        ligacao = _DA_NORMA.match(self.texto, fim)
        if ligacao is None:
            return None
        onde = ligacao.end()
        return next((x for x in self.leis_da_linha if x.inicio <= onde < x.fim), None)


def _com_as_leis(
    linha: str, tokens: Sequence[citacoes._Token], leis: Sequence[_Lei]
) -> list[citacoes._Token]:
    """Os símbolos do leitor, com um só no lugar de cada lei."""
    lista = [t for t in tokens if not any(x.inicio < t.fim and t.inicio < x.fim for x in leis)]
    lista += [
        citacoes._Token("DIPLOMA", linha[x.inicio : x.fim], x.inicio, x.fim, x.lei) for x in leis
    ]
    return sorted(lista, key=lambda t: (t.inicio, t.tipo == "FIM"))


@functools.lru_cache(maxsize=4)
def _montado(nomes: str, tabela: str, formas: str, resolvidas: str) -> Completador:
    return Completador(
        NomesDasLeis.model_validate_json(nomes),
        TabelaNormas.model_validate_json(tabela),
        FormasDeNorma.model_validate_json(formas),
        CitacoesResolvidas.model_validate_json(resolvidas).citacoes,
    )


def ler(arquivos: Arquivos) -> Completador:
    """O mesmo objeto enquanto os quatro arquivos não mudam."""
    normas = citacoes.normas(arquivos, ())
    nomes = arquivos.ler_json(NOMES, NomesDasLeis)
    resolvidas = CitacoesResolvidas(versao="", citacoes=[])
    if arquivos.existe(RESOLVIDAS):
        resolvidas = arquivos.ler_json(RESOLVIDAS, CitacoesResolvidas)
    return _montado(
        nomes.model_dump_json(),
        normas.tabela.model_dump_json(),
        normas.formas.model_dump_json(),
        resolvidas.model_dump_json(),
    )
