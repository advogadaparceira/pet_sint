"""Os números do texto que podem ser dado do caso (brief 060, seção 2; brief 061, seção 5).

O programa acha e numera; a IA diz o que cada um é. Vai todo número em algarismo, e o escrito
por extenso, de "dois" em diante, antes de uma palavra. O que está entre colchetes, em citação de
norma ou de julgado, em "doc. 3" ou na numeração de itens não chega à IA, nem o ordinal. O
algarismo grudado depois de letra ("m2") é parte do nome, e também não.
"""

from __future__ import annotations

import datetime
import re
from collections.abc import Iterator, Sequence
from decimal import Decimal

from campos.formatos import Candidato, TipoDoNumero
from fabrica.conferencia import citacoes

__all__ = ["Buscador", "Candidato"]

_ATE_19 = """zero um dois tres quatro cinco seis sete oito nove dez onze doze treze quatorze quinze
dezesseis dezessete dezoito dezenove""".split()
_DEZENAS = "vinte trinta quarenta cinquenta sessenta setenta oitenta noventa".split()
_CENTENAS = """cento duzentos trezentos quatrocentos quinhentos seiscentos setecentos oitocentos
novecentos""".split()
_VALOR = (
    {p: n for n, p in enumerate(_ATE_19)}
    | {p: 10 * n for n, p in enumerate(_DEZENAS, 2)}
    | {p: 100 * n for n, p in enumerate(_CENTENAS, 1)}
    | {f"{p[:-2]}as": 100 * n for n, p in enumerate(_CENTENAS, 1) if p != "cento"}
    | {"uma": 1, "duas": 2, "catorze": 14, "cem": 100}
)
_ESCALA = {
    "mil": 1_000,
    "milhao": 1_000_000,
    "milhoes": 1_000_000,
    "bilhao": 1_000_000_000,
    "bilhoes": 1_000_000_000,
}
_MESES = """janeiro fevereiro marco abril maio junho julho agosto setembro outubro novembro
dezembro""".split()


def _uma(palavras: Sequence[str]) -> str:
    return "(?:" + "|".join(sorted(palavras, key=len, reverse=True)) + ")"


_U = _uma([p for p, n in _VALOR.items() if 0 < n < 10])
_D = _uma([p for p, n in _VALOR.items() if 10 <= n < 20])
_T = rf"(?:{_uma(_DEZENAS)}(?:\s+e\s+{_U}\b)?)"
_C = _uma([p for p, n in _VALOR.items() if n >= 100])
_ATE_MIL = rf"(?:{_C}(?:\s+e\s+(?:{_T}|{_D}|{_U}))?|{_T}|{_D}|{_U})\b"
_LIGA = r"(?:\s+e\s+|,\s*|\s+)"
_ATE_MILHAO = rf"(?:(?:{_ATE_MIL}\s+)?mil\b(?:{_LIGA}{_ATE_MIL})?|{_ATE_MIL})"
EXTENSO = rf"(?:{_ATE_MIL}\s+(?:milh|bilh)(?:ao|oes)\b(?:{_LIGA}{_ATE_MILHAO})?|{_ATE_MILHAO})"
ALGARISMOS = r"(?:\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:,\d+)?)"
_ANTES = r"(?<![\w.,/$-])"
_GRANDE = r"(?:\s+(?P<escala>mil|milhao|milhoes|bilhao|bilhoes)\b)"

_REAIS = re.compile(rf"(?i)(?<!\w)R\$\s*(?P<n>{ALGARISMOS}){_GRANDE}?")
_REAIS_DEPOIS = re.compile(rf"(?i){_ANTES}(?P<n>{ALGARISMOS}){_GRANDE}?(?:\s+de)?\s+rea(?:l|is)\b")
_REAIS_EXTENSO = re.compile(
    rf"(?i)(?<!\w)(?:(?P<r>{EXTENSO})(?:\s+de)?\s+rea(?:l|is)\b"
    rf"(?:\s+e\s+(?P<c>{_ATE_MIL})\s+centavos?\b)?|(?P<so>{_ATE_MIL})\s+centavos?\b)"
)
_PERCENTUAL = re.compile(rf"(?i){_ANTES}(?P<n>{ALGARISMOS})(?=\s?%|\s+por\s+cento\b)")
_PERCENTUAL_EXTENSO = re.compile(rf"(?i)(?<!\w)(?P<e>{EXTENSO})(?=\s+por\s+cento\b)")
_DATA = re.compile(r"(?<![\d/.-])(?P<d>\d{1,2})([/.-])(?P<m>\d{1,2})\2(?P<a>\d{4}|\d{2})(?![\d/-])")
_DATA_ISO = re.compile(r"(?<![\d/.-])(?P<a>\d{4})-(?P<m>\d{2})-(?P<d>\d{2})(?![\d/-])")
_DATA_EXTENSO = re.compile(
    rf"(?i)(?<!\d)(?P<d>\d{{1,2}})[º°]?\s+de\s+(?P<mes>{_uma(_MESES)})\s+de\s+(?P<a>\d{{4}})\b"
)
# Os minutos vêm grudados na hora: "22h15", "0min12s".
_NUMERO = re.compile(
    rf"(?i)(?:(?<![\da-z])|(?<=\dh)|(?<=\dmin))(?P<n>(?>{ALGARISMOS}))(?!\s?(?:[ºª]|°(?!\s?C)))"
    rf"{_GRANDE}?"
)
_ANO = re.compile(r"(?:19|20)\d\d")
_DEPOIS_DO_EXTENSO = r"(?:\s*\(\d[^()\n]*\))?[*_]*[^\S\n]+[*_\"“]*[^\W\d_]"
_EXTENSO = re.compile(rf"(?i)(?<!\w)(?P<e>(?>{EXTENSO}))(?={_DEPOIS_DO_EXTENSO})")
_ENTRE_PARENTESES = re.compile(rf"(?i)\s?%?\s*\((?P<e>{EXTENSO})\)")

_COLCHETES = re.compile(r"\[[^\[\]\n]*\]")
_DOCUMENTO = re.compile(
    r"(?i)\b(?:docs?\.|documentos?|anexos?|fls?\.|folhas?|itens|item|id\.?)\s*(?:n[.º°]*\s*)?"
    r"\d+(?:\s*(?:,|e|a|-|–)\s*\d+)*(?!\w|,\d|\.\d)"
)
_NUMERACAO = re.compile(r"(?m)^[ \t]*(?:[#>*_-]+[ \t]*)*\d+(?:\.\d+)*(?:[.)]|\s?[-–—])(?=[\s*_])")
# O que o leitor de citações não junta (brief 061): a segunda súmula da lista, o parágrafo sem o
# artigo e o que vem depois da alínea ("art. 77, § 2º, V, "c", 6, da Lei 8.213/1991").
# Em "Súmula 43 e 15 dias", o 15 não é da lista: vem antes de outra palavra.
_LISTA = r"\d+(?!\w)(?:\s*,\s*\d+(?!\w))*(?:\s+[ea]\s+\d+(?![\w%]|\s+(?!d[aeo]s?\b)[a-z]))?"
_DE_NORMA = re.compile(
    rf"(?i)\b(?:sumulas?|enunciados?|temas?)\s+(?:vinculantes?\s+)?(?:n[.º°]*s?\s*)?{_LISTA}"
    rf"|§\s*{_LISTA}"
    r"|[\"“”][a-z][\"“”],\s*(?:e\s+)?\d+(?=\s*(?:[,);]|d[aeo]\s+(?:lei|codigo|decreto|C[A-Z]+\b)))"
)
# O ano que faz parte do nome da lei: "Constituição Federal de 1988", "CF/1988", "a lei de 2026".
_LEI_COM_ANO = re.compile(
    r"(?i)\b(?:constituicao(?:\s+(?:federal|da\s+republica(?:\s+federativa\s+do\s+brasil)?))?"
    r"|codigo\s+(?:de\s+(?:processo|defesa|transito)\s+)?[a-z]+(?:\s+(?:nacional|brasileiro))?"
    r"|leis?|decretos?|resoluc(?:ao|oes)|portarias?|medidas?\s+provisorias?|emendas?)"
    r"\s+de\s+(?:19|20)\d\d\b|\b(?:CF|CPC|CC|CP|CPP|CLT|CDC|CTN)\s?/\s?(?:\d{4}|\d\d)\b"
)
_UMA_VEZ_QUE = re.compile(r"(?i)\buma\s+vez\s+que\b")
_JULGADO_EM = re.compile(
    r"(?i)(?:julgad[oa]s?|publicad[oa]s?|j\.|DJe?|DJU)\s*(?:em|de|no)?\s*(?:DJe?\s+de\s+)?"
    r"(?P<data>\d{1,2}[/.-]\d{1,2}[/.-]\d{2,4}|\d{1,2}[º°]?\s+de\s+\w+\s+de\s+\d{4})"
)


def _decimal(algarismos: str, escala: str | None = None) -> Decimal:
    lido = Decimal(algarismos.replace(".", "").replace(",", "."))
    return lido * _ESCALA[escala.lower()] if escala else lido


def _por_extenso(texto: str) -> Decimal:
    """O texto já passou pela forma `EXTENSO`: só soma e multiplica."""
    total = parcial = 0
    for palavra in re.findall(r"\w+", texto.lower()):
        if palavra in _ESCALA:
            total += (parcial or 1) * _ESCALA[palavra]
            parcial = 0
        elif palavra != "e":
            parcial += _VALOR[palavra]
    return Decimal(total + parcial)


def _escrito(valor: Decimal) -> str:
    return f"{valor.normalize():f}"


def _data(dia: str, mes: str, ano: str) -> str | None:
    cheio = int(ano) + (2000 if len(ano) == 2 else 0)
    try:
        return datetime.date(cheio, int(mes), int(dia)).isoformat()
    except ValueError:
        return None


Achado = tuple[int, int, TipoDoNumero, str, bool]  # início, fim, tipo, valor e por extenso


class Buscador:
    regra = 2  # muda quando muda o que é candidato: o mapa de outra regra volta para a fila

    def __init__(self, unidades: Sequence[str], normas: citacoes.Normas) -> None:
        unidade = _uma([re.escape(citacoes.dobrar(u).lower()) for u in unidades])
        # "Um mês" é quantidade, e "um acordo" não: entre os dois cabe uma palavra.
        self._com_unidade = re.compile(rf"(?i)(?:\s+(?!{EXTENSO})[^\W\d]+)?\s+{unidade}\b")
        self._unidade = re.compile(rf"(?i)(?:\s*\({EXTENSO}\))?\s+{unidade}\b")
        self._normas = normas

    def achar(self, texto: str) -> list[Candidato]:
        """Os candidatos do texto, na ordem, numerados a partir de 1."""
        lido = citacoes.dobrar(texto)
        fora = list(self._fora(texto, lido))
        ficam: list[Achado] = []
        # Na sobreposição, vale o que veio primeiro: dinheiro, data, percentual e quantidade.
        for achado in self._achados(lido):
            inicio, fim = achado[:2]
            ocupados = [*fora, *((a, b) for a, b, *_ in ficam)]
            if not any(inicio < b and a < fim for a, b in ocupados):
                ficam.append(achado)
        return [
            Candidato(
                numero=n,
                inicio=inicio,
                fim=fim,
                texto=texto[inicio:fim],
                tipo=tipo,
                valor=valor,
                extenso=extenso,
            )
            for n, (inicio, fim, tipo, valor, extenso) in enumerate(sorted(ficam), start=1)
        ]

    def _achados(self, lido: str) -> Iterator[Achado]:
        for padrao in (_REAIS, _REAIS_DEPOIS):
            for m in padrao.finditer(lido):
                valor = _escrito(_decimal(m["n"], m["escala"]))
                yield m.start(), m.end(), "reais", valor, False
                if padrao is _REAIS:
                    yield from self._entre_parenteses(lido, m.end(), "reais")
        for m in _REAIS_EXTENSO.finditer(lido):
            reais = _por_extenso(m["r"]) if m["r"] else Decimal(0)
            centavos = m["c"] or m["so"]
            reais += _por_extenso(centavos) / 100 if centavos else 0
            yield m.start(), m.end(), "reais", _escrito(reais), True
        for padrao in (_DATA, _DATA_ISO, _DATA_EXTENSO):
            for m in padrao.finditer(lido):
                por_nome = m.groupdict().get("mes")
                mes = str(_MESES.index(por_nome.lower()) + 1) if por_nome else m["m"]
                if (data := _data(m["d"], mes, m["a"])) is not None:
                    yield m.start(), m.end(), "data", data, False
        for m in _PERCENTUAL.finditer(lido):
            yield m.start(), m.end(), "percentual", _escrito(_decimal(m["n"])), False
            yield from self._entre_parenteses(lido, m.end(), "percentual")
        for m in _PERCENTUAL_EXTENSO.finditer(lido):
            yield m.start(), m.end(), "percentual", _escrito(_por_extenso(m["e"])), True
        for m in _NUMERO.finditer(lido):
            ano = _ANO.fullmatch(m["n"]) and not self._unidade.match(lido, m.end())
            tipo: TipoDoNumero = "ano" if ano else "quantidade"
            yield m.start(), m.end(), tipo, _escrito(_decimal(m["n"], m["escala"])), False
            yield from self._entre_parenteses(lido, m.end(), tipo)
        for m in _EXTENSO.finditer(lido):
            lidas = _por_extenso(m["e"])
            if lidas > 1 or self._com_unidade.match(lido, m.end()):
                yield m.start(), m.end(), "quantidade", _escrito(lidas), True

    @staticmethod
    def _entre_parenteses(lido: str, fim: int, tipo: TipoDoNumero) -> Iterator[Achado]:
        """O valor por extenso entre parênteses, logo depois do algarismo."""
        if (m := _ENTRE_PARENTESES.match(lido, fim)) is not None:
            yield (*m.span("e"), tipo, _escrito(_por_extenso(m["e"])), True)

    def _fora(self, texto: str, lido: str) -> Iterator[tuple[int, int]]:
        for padrao in (_COLCHETES, _DOCUMENTO, _NUMERACAO, _DE_NORMA, _LEI_COM_ANO, _UMA_VEZ_QUE):
            for m in padrao.finditer(lido):
                yield m.span()
        for m in _JULGADO_EM.finditer(lido):
            yield m.span("data")
        leis = self._normas.diplomas
        leitura = citacoes.ler(texto, leis)
        for c in leitura.resolvidas:
            yield c.posicao, c.posicao + len(c.trecho)
        for n in leitura.nao_resolvidas:
            yield n.posicao, n.posicao + len(n.trecho)
        for t in citacoes._tokens(texto, leis):
            if t.tipo == "DIPLOMA":
                yield t.inicio, t.fim
        for mencao in citacoes.fora_da_lista(texto, leis, self._normas.formas):
            # A menção à jurisprudência em geral abrange a frase entre a palavra e o tribunal:
            # o número que está nela pode ser do caso, e quem diz é a IA.
            if re.search(r"\d(?:/[A-Z]{2})?$", mencao.trecho) or mencao.especie != "outra":
                yield mencao.posicao, mencao.posicao + len(mencao.trecho)
