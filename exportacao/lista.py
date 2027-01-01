"""A lista de componentes que o pandora_96 recebe (brief 050).

Lê `dados/`, `saida/` e `exportacao/dados/`; só escreve em `saida/exportacoes/`. Elemento, tipo,
esqueleto e modelo novos entram pelos dados.

É proibida a norma inventada: o campo que cita norma sem confirmação na fonte oficial sai vazio,
e o relatório diz qual faltou. Quem confirma é `scripts/conferir_normas.py --lista`, que usa daqui
`normas_da_lista` e grava `RelatorioDasNormas`. A norma que o programa não sabe ler não tem
`chave`, e por isso nunca é confirmada.
"""

from __future__ import annotations

import datetime
import hashlib
import json
import re
from collections import Counter
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from exportacao import dispositivos
from exportacao.modelos import CAMPO, DADOS, ErroDosModelos, ModeloFormal, ler_modelos
from fabrica import elementos
from fabrica.comum import config
from fabrica.comum.arquivos import Arquivos, ErroArquivo
from fabrica.comum.formatos import (
    ROTULO_POR_NOME,
    CodigoElemento,
    ElementoCatalogo,
    GruposDeLeitura,
    Modelo,
    NomesDasLeis,
    VarianteElemento,
    VariantesAprovadas,
)
from fabrica.conferencia import citacao_completa, citacoes

ESQUELETOS = "esqueletos.json"
ESQUELETO_DO_TIPO = "esqueleto_do_tipo.json"
TEXTOS_DA_LISTA = "textos_da_lista.json"
GRUPOS = "dados/elementos/grupos_de_leitura.json"
VARIANTES = "dados/elementos/variantes_aprovadas.json"
EXPORTACOES = "saida/exportacoes"
VERSOES = f"{EXPORTACOES}/versoes_da_lista.json"
VERSOES_ANTERIORES = f"{EXPORTACOES}/.historico"
ARQUIVO = "componentes_petition.yaml"
NORMAS_OFICIAIS = "saida/normas_oficiais"
CONFIRMADA = "confirmada"  # a mesma palavra de scripts/conferir_normas.py
DA_LISTA = "lista"  # o escopo do relatório que conferiu os campos daqui

# Na lista → no catálogo. `fundamento` vem primeiro: ele diz a lei dos artigos dos outros.
CAMPOS = {
    "fundamento": "fundamento",
    "funcao": "funcao",
    "onde_aparece": "onde_aparece",
    "conteudo": "subelementos",
    "erros_comuns": "erros_comuns",
    "ordem_tipica": "ordem_tipica",
}
ORDEM_DOS_CAMPOS = ("funcao", "onde_aparece", "fundamento", "conteudo", "erros_comuns")
DA_VARIANTE = ("descricao", "quando_usar")


class ErroDaLista(Exception):
    """A lista não pode sair; o texto diz por quê."""


# ---------------------------------------------------------------------------
# Os formatos
# ---------------------------------------------------------------------------


class Passo(Modelo):
    texto: str
    codigo: CodigoElemento | None
    se_houver: bool


class Esqueleto(Modelo):
    id: str
    nome: str
    passos: list[Passo]


class Esqueletos(Modelo):
    versao: str
    origem: str
    esqueletos: list[Esqueleto]


class EsqueletoDoTipo(Modelo):
    tipo: str  # o nome curto, de `mapa_tipos.json`
    esqueleto: str
    rotulo: str | None = None  # só do tipo que a fábrica ainda não conhece


class EsqueletosDosTipos(Modelo):
    versao: str
    origem: str
    tipos: list[EsqueletoDoTipo]


class TipoDoMapa(Modelo):
    """O mesmo de `MapaTipo`, com qualquer tipo: o novo entra pelos dados."""

    tipo: str
    blocos: dict[str, list[str]]
    obrigatorios: list[CodigoElemento]
    peca_inteira: list[CodigoElemento]


class MapaAberto(Modelo):
    versao_catalogo: str
    tipos: list[TipoDoMapa]


class TrocaDeTexto(Modelo):
    elemento: CodigoElemento
    campo: str  # o nome na lista, um dos de `CAMPOS`
    sai: str
    entra: str


class TextosDaLista(Modelo):
    """Brief 051: trocas que valem só na lista exportada; o catálogo não muda."""

    versao: str
    origem: str
    trocas: list[TrocaDeTexto]


class NormaConferida(Modelo):
    norma: str
    chave: str
    motivo: str
    link: str
    data: datetime.date
    texto_oficial: str
    peticoes: list[str]
    onde: list[str]  # os campos da lista que a citam


class RelatorioDasNormas(Modelo):
    """`saida/normas_oficiais/<data>/relatorio.json`."""

    data: datetime.date
    escopo: list[str]
    listas: dict[str, list[NormaConferida]]


class VersaoGravada(Modelo):
    versao: str
    sha256: str
    data: datetime.datetime


class VersoesDaLista(Modelo):
    versoes: list[VersaoGravada]


# ---------------------------------------------------------------------------
# As normas de um texto
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class NormaCitada:
    norma: str  # como mostrar
    chave: str = ""  # vazia: o programa não sabe qual é, e ela nunca é confirmada
    lei: str = ""
    artigo: str = ""
    paragrafo: str = ""
    inciso: str | None = None
    alinea: str | None = None


_TRIBUNAL = "STJ|STF|TST|TSE|TNU|TCU"
_ENUNCIADO = re.compile(
    rf"(?:\b(?P<antes>{_TRIBUNAL})\s*,?\s+)?"
    r"\b(?P<especie>[Ss]úmulas?(?:\s+[Vv]inculantes?)?|[Tt]emas?)\s+"
    r"(?P<numeros>\d+(?:\.\d{3})*(?:(?:\s*,\s*|\s+e\s+)\d+(?:\.\d{3})*)*)(?!\d)"
    rf"(?:\s+d[oa]\s+(?P<depois>{_TRIBUNAL})\b)?"
)
_MESMA_LISTA = re.compile(r"\s*(?:,|e)\s*")
_A_CONFERIR = re.compile(r"\[conferir[^\]]*\]?")
# Códigos que a tabela de nomes ainda não tem: sem o número, não se sabe completar.
_SEM_NOME = re.compile(r"\b(?:CPM|CPPM|CBA|RISTF|RISTJ|RITST)\b")


# Uma norma e onde ela está na linha.
NaLinha = tuple[NormaCitada, int, int]


def _enunciados(texto: str) -> list[NaLinha]:
    """As súmulas e os temas com tribunal, pelo código do claw_precedentes, e onde estão."""
    normas: list[NaLinha] = []
    seguinte: re.Match[str] | None = None
    dono = ""
    for m in reversed(list(_ENUNCIADO.finditer(texto))):
        # Em "Súmula 314 e Tema 566 do STJ", o tribunal é dos dois.
        junto = seguinte is not None and _MESMA_LISTA.fullmatch(
            texto, m.end(), seguinte.start("especie")
        )
        dono = m["antes"] or m["depois"] or (dono if junto and seguinte is not None else "")
        seguinte = m
        especie = m["especie"].lower()
        if "vinculante" in especie:
            dono, codigo, nome = "STF", "SUMULA_VINCULANTE", "Súmula Vinculante"
        elif especie.startswith("tema"):
            codigo, nome = ("TEMA_RG" if dono == "STF" else "TEMA_REPETITIVO"), "Tema"
        else:
            codigo, nome = "SUMULA", "Súmula"
        if not dono:
            continue
        numeros = [n.replace(".", "") for n in re.findall(r"\d+(?:\.\d{3})*", m["numeros"])]
        normas[:0] = [
            (NormaCitada(f"{nome} {n} do {dono}", f"{dono}:{codigo}:{int(n)}"), *m.span())
            for n in numeros
        ]
    return normas


def _do_artigo(artigo: str, paragrafo: str, inciso: str | None, alinea: str | None) -> str:
    numero, _, letra = artigo.partition("-")
    ponto = f"{int(numero):,}".replace(",", ".") if numero.isdigit() else numero
    texto = f"art. {ponto}" + ("º" if numero.isdigit() and int(numero) < 10 else "")
    texto += f"-{letra}" if letra else ""
    if paragrafo == "unico":
        texto += ", parágrafo único"
    elif paragrafo != "caput":
        texto += f", § {paragrafo}" + ("º" if paragrafo.isdigit() and int(paragrafo) < 10 else "")
    return texto + "".join(f", {x}" for x in (inciso, alinea) if x)


class Leitor:
    """Completa e lê as citações dos textos da lista."""

    def __init__(self, arquivos: Arquivos) -> None:
        normas = citacoes.normas(arquivos, ())
        nomes = arquivos.ler_json(citacao_completa.NOMES, NomesDasLeis)
        # Sem os artigos da tabela da fábrica: ela é das petições, e aqui daria a lei errada
        # ao "art. 2º" que o catálogo cita de outra.
        vazia = normas.tabela.model_copy(update={"dispositivos": []})
        self._completador = citacao_completa.Completador(nomes, vazia, normas.formas)
        self._formas = normas.formas
        self._da_tabela = {
            _chave(d.lei, d.artigo, d.paragrafo, d.inciso, None)
            for d in citacao_completa.ler(arquivos)._da_tabela
        }

    def completar(self, texto: str, fundamento: str = "") -> citacao_completa.Completa:
        """O artigo sem lei só recebe a que o fundamento do próprio elemento lhe dá."""
        ficha = [p.strip() for p in fundamento.split(";") if p.strip()]
        return self._completador.completar(texto, ficha, fundamento)

    def lei(self, formas: Iterable[str]) -> str:
        """Como o programa chama a lei que tem estes nomes; vazio se não a conhece."""
        for forma in formas:
            lidas = [x for x in self._completador._leis(forma) if x.completa or x.linha]
            if lidas:
                return lidas[0].lei
        return ""

    def na_tabela(self, norma: NormaCitada) -> bool:
        return norma.chave in self._da_tabela

    def normas(self, texto: str) -> list[NormaCitada]:
        """Toda norma do texto já completo, na ordem, sem repetir. Também a que está entre
        aspas ou colchetes."""
        achadas = [n for linha in texto.split("\n") for n, _, _ in self.da_linha(linha)]
        return list(dict.fromkeys(achadas))

    def da_linha(self, linha: str) -> Iterator[NaLinha]:
        """As normas da linha e onde cada uma está. O artigo vem com a lei, se ela está escrita."""
        leis = self._completador._leis(linha)
        citacoes_lidas = dispositivos.ler(linha, leis)
        com_artigo = {c.lei.lei for c in citacoes_lidas if c.lei is not None}
        for c in citacoes_lidas:
            trecho = linha[c.inicio : c.fim]
            if c.lei is None:
                yield NormaCitada(f"{trecho} (sem dizer de que lei é)"), c.inicio, c.fim
                continue
            inicio, fim = min(c.inicio, c.lei.inicio), max(c.fim, c.lei.fim)
            if not c.lei.completa:
                norma = NormaCitada(f"{trecho}, {c.lei.escrita} (sem o número da lei)")
                yield norma, inicio, fim
            elif not c.partes:
                norma = NormaCitada(f"{c.lei.escrita}, {trecho} (o programa não soube ler)")
                yield norma, inicio, fim
            else:
                for p in c.partes:
                    yield _dispositivo(c.lei.escrita, c.lei.lei, p), inicio, fim
        for solto in dispositivos.fora_do_artigo(linha, citacoes_lidas):
            yield NormaCitada(f"{solto.group()} (o programa não soube ler)"), *solto.span()
        for x in leis:
            if not x.completa:
                norma = NormaCitada(f"{linha[x.inicio : x.fim]} (sem o número da lei)")
                yield norma, x.inicio, x.fim
            elif x.lei not in com_artigo:
                yield NormaCitada(x.escrita, x.lei, x.lei), x.inicio, x.fim
        enunciados = _enunciados(linha)
        yield from enunciados
        for m in citacoes.fora_da_lista(linha, [], self._formas):
            if m.especie == "outra" and not any(a <= m.posicao < b for _, a, b in enunciados):
                norma = NormaCitada(f"{m.trecho} (o programa não sabe conferir)")
                yield norma, m.posicao, m.posicao + len(m.trecho)
        for sigla in _SEM_NOME.finditer(linha):
            yield NormaCitada(f"{sigla.group()} (sem o número da lei)"), *sigla.span()
        for aviso in _A_CONFERIR.finditer(linha):
            norma = NormaCitada(f"{aviso.group()} (o próprio catálogo manda conferir)")
            yield norma, *aviso.span()


def _chave(lei: str, artigo: str, paragrafo: str, inciso: str | None, alinea: str | None) -> str:
    return "|".join([lei, artigo, paragrafo, inciso or "", alinea or ""])


def _dispositivo(escrita: str, lei: str, p: dispositivos.Parte) -> NormaCitada:
    norma = f"{escrita}, {_do_artigo(p.artigo, p.paragrafo, p.inciso, p.alinea)}"
    chave = _chave(lei, p.artigo, p.paragrafo, p.inciso, p.alinea)
    return NormaCitada(norma, chave, lei, p.artigo, p.paragrafo, p.inciso, p.alinea)


def _sem_campos(texto: str) -> str:
    """O texto do modelo sem os colchetes: "art. 1.022, [INCISO], do CPC" é o art. 1.022."""
    return CAMPO.sub("", re.sub(rf",\s*{CAMPO.pattern}", "", texto))


# ---------------------------------------------------------------------------
# O que a lista lê
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Fontes:
    """Tudo o que entra na lista, já conferido entre si."""

    versao_do_catalogo: str
    elementos: list[ElementoCatalogo]
    formais: set[str]
    variantes: list[VarianteElemento]
    tipos: list[TipoDoMapa]
    rotulos: dict[str, str]
    esqueleto_do_tipo: dict[str, str]
    esqueletos: list[Esqueleto]
    modelos: list[ModeloFormal]
    nao_trocados: list[str]  # brief 051: as trocas de texto que não acharam o que trocar


def _dos_dados[M: Modelo](pasta: Path, nome: str, formato: type[M]) -> M:
    try:
        return formato.model_validate_json((pasta / nome).read_text("utf-8"))
    except (OSError, ValidationError) as erro:
        raise ErroDaLista(f"{nome}: {erro}") from erro


def _sem_repetir(oque: str, valores: Iterable[str]) -> None:
    repetidos = sorted(v for v, n in Counter(valores).items() if n > 1)
    if repetidos:
        raise ErroDaLista(f"{oque} repetido: {', '.join(repetidos)}")


def _existem(onde: str, valores: Iterable[str], conhecidos: set[str]) -> None:
    fora = sorted(set(valores) - conhecidos)
    if fora:
        raise ErroDaLista(f"{onde} aponta para o que não existe: {', '.join(fora)}")


def _ler_tipos(arquivos: Arquivos, versao: str) -> list[TipoDoMapa]:
    """Os tipos do mapa em uso. As liberações do complemento só mudam `blocos`, que não sai."""
    caminho = elementos._em_uso(arquivos).mapa
    mapa = arquivos.ler_json(caminho, MapaAberto)
    if mapa.versao_catalogo != versao:
        raise ErroDaLista(
            f"{caminho} é da versão {mapa.versao_catalogo}, e o catálogo, da versão {versao}"
        )
    return mapa.tipos


def trocar_textos(
    catalogo: Sequence[ElementoCatalogo], trocas: Sequence[TrocaDeTexto]
) -> tuple[list[ElementoCatalogo], list[str]]:
    """Os elementos com os textos da lista, e as trocas que não foram feitas, com o motivo: o
    catálogo pode ter mudado, ou o elemento pode não existir neste computador."""
    por_codigo = {e.codigo: e for e in catalogo}
    avisos = []
    for t in trocas:
        if t.campo not in CAMPOS:
            raise ErroDaLista(f"{TEXTOS_DA_LISTA}: campo que a lista não tem: {t.campo}")
        e, campo = por_codigo.get(t.elemento), CAMPOS[t.campo]
        vezes = getattr(e, campo).count(t.sai) if e is not None else 0
        if e is not None and vezes == 1:
            novo = getattr(e, campo).replace(t.sai, t.entra)
            por_codigo[t.elemento] = e.model_copy(update={campo: novo})
            continue
        motivo = f"o texto aparece {vezes} vezes" if vezes else "não achei o texto"
        motivo = motivo if e is not None else "o elemento não existe aqui"
        avisos.append(f'{t.elemento}, {t.campo}, "{t.sai.strip()}": {motivo}')
    return list(por_codigo.values()), avisos


def ler_fontes(arquivos: Arquivos, pasta: Path = DADOS) -> Fontes:
    try:
        catalogo = elementos.ler_catalogo_gravado(arquivos)
        tipos = _ler_tipos(arquivos, catalogo.versao)
        grupos = arquivos.ler_json(GRUPOS, GruposDeLeitura)
        variantes = arquivos.ler_json(VARIANTES, VariantesAprovadas).variantes
        modelos = ler_modelos(pasta)
    except (ErroArquivo, elementos.ErroCatalogo, ErroDosModelos, config.ErroConfiguracao) as erro:
        raise ErroDaLista(str(erro)) from erro
    esqueletos = _dos_dados(pasta, ESQUELETOS, Esqueletos).esqueletos
    dos_tipos = _dos_dados(pasta, ESQUELETO_DO_TIPO, EsqueletosDosTipos).tipos
    codigos = {e.codigo for e in catalogo.elementos}
    _sem_repetir("código de elemento", (e.codigo for e in catalogo.elementos))
    _sem_repetir("id de esqueleto", (e.id for e in esqueletos))
    _sem_repetir("id de variante", (v.id for v in variantes))
    _sem_repetir("tipo de peça", (t.tipo for t in tipos))
    _sem_repetir(f"{ESQUELETO_DO_TIPO}: tipo", (t.tipo for t in dos_tipos))
    _existem(GRUPOS, grupos.formal, codigos)
    _existem(VARIANTES, (v.codigo for v in variantes), codigos)
    for e in esqueletos:
        _existem(f"o esqueleto {e.id}", (p.codigo for p in e.passos if p.codigo), codigos)
    for t in tipos:
        _existem(f"o tipo {t.tipo}", [*t.obrigatorios, *t.peca_inteira], codigos)
    nomes = {t.tipo for t in tipos}
    _existem(ESQUELETO_DO_TIPO, (t.tipo for t in dos_tipos), nomes)
    _existem(ESQUELETO_DO_TIPO, (t.esqueleto for t in dos_tipos), {e.id for e in esqueletos})
    sem = sorted(nomes - {t.tipo for t in dos_tipos})
    if sem:
        raise ErroDaLista(f"{ESQUELETO_DO_TIPO}: falta o esqueleto do tipo {', '.join(sem)}")
    rotulos = {t.tipo: t.rotulo or ROTULO_POR_NOME.get(t.tipo, "") for t in dos_tipos}
    sem = sorted(tipo for tipo, rotulo in rotulos.items() if not rotulo)
    if sem:
        raise ErroDaLista(f"{ESQUELETO_DO_TIPO}: falta o rótulo do tipo {', '.join(sem)}")
    _sem_repetir("rótulo de tipo", rotulos.values())
    for m in modelos:
        _existem(f"o modelo {m.id}", [m.codigo], codigos)
        _existem(f"o modelo {m.id}", m.tipos, set(rotulos.values()))
    trocas = _dos_dados(pasta, TEXTOS_DA_LISTA, TextosDaLista).trocas
    com_os_textos, nao_trocados = trocar_textos(catalogo.elementos, trocas)
    return Fontes(
        catalogo.versao,
        com_os_textos,
        set(grupos.formal),
        variantes,
        tipos,
        rotulos,
        {t.tipo: t.esqueleto for t in dos_tipos},
        esqueletos,
        modelos,
        nao_trocados,
    )


# ---------------------------------------------------------------------------
# Os textos que citam normas
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Texto:
    """Um campo da lista, já com as citações completas."""

    campo: str
    texto: str
    faltam: list[citacao_completa.Falta]
    normas: list[NormaCitada]


def _textos(leitor: Leitor, e: ElementoCatalogo) -> dict[str, Texto]:
    lidos: dict[str, Texto] = {}
    fundamento = ""
    for campo, no_catalogo in CAMPOS.items():
        feito = leitor.completar(getattr(e, no_catalogo), fundamento)
        fundamento = fundamento or feito.texto
        lidos[campo] = Texto(campo, feito.texto, feito.faltam, leitor.normas(feito.texto))
    return lidos


def _da_variante(leitor: Leitor, v: VarianteElemento) -> dict[str, Texto]:
    feitos = {c: leitor.completar(getattr(v, c)) for c in DA_VARIANTE}
    return {
        c: Texto(f"variantes.{v.id}.{c}", f.texto, f.faltam, leitor.normas(f.texto))
        for c, f in feitos.items()
    }


def normas_da_lista(arquivos: Arquivos, pasta: Path = DADOS) -> dict[NormaCitada, list[str]]:
    """Cada norma que a lista cita, e onde: "C01.fundamento" ou "modelo C05-embargos"."""
    fontes, leitor = ler_fontes(arquivos, pasta), Leitor(arquivos)
    citadas: dict[NormaCitada, list[str]] = {}
    for e in fontes.elementos:
        textos = list(_textos(leitor, e).values())
        for v in fontes.variantes:
            if v.codigo == e.codigo:
                textos += _da_variante(leitor, v).values()
        for t in textos:
            for n in t.normas:
                citadas.setdefault(n, []).append(f"{e.codigo}.{t.campo}")
    for m in fontes.modelos:
        for n in leitor.normas(_sem_campos(m.texto)):
            citadas.setdefault(n, []).append(f"modelo {m.id}")
    return citadas


_NOME_DO_RELATORIO = re.compile(r"/(\d{4}-\d{2}-\d{2})/relatorio(?:_(\d+))?\.json$")


def ultimo_relatorio(
    arquivos: Arquivos, escopo: str = DA_LISTA
) -> tuple[str, RelatorioDasNormas] | None:
    """O mais recente dos que conferiram a lista ou, no brief 052, as petições. O que só olhou a
    tabela ou os lotes não diz nada dos campos daqui."""
    achados = []
    for caminho in arquivos.listar(NORMAS_OFICIAIS, "*/relatorio*.json"):
        if (m := _NOME_DO_RELATORIO.search(caminho)) is not None:
            achados.append((m[1], int(m[2] or 1), caminho))
    for _, _, caminho in sorted(achados, reverse=True):
        lido = arquivos.ler_json(caminho, RelatorioDasNormas)
        if escopo in lido.escopo:
            return caminho, lido
    return None


# ---------------------------------------------------------------------------
# A lista
# ---------------------------------------------------------------------------


@dataclass
class Retirado:
    codigo: str
    nome: str
    campo: str
    normas: list[NormaCitada]


@dataclass
class Montada:
    conteudo: dict[str, Any]
    retirados: list[Retirado] = field(default_factory=list)
    incompletas: list[tuple[str, str, citacao_completa.Falta]] = field(default_factory=list)

    @property
    def sha256(self) -> str:
        """Do conteúdo, sem a versão."""
        sem = {k: v for k, v in self.conteudo.items() if k != "versao"}
        texto = json.dumps(sem, ensure_ascii=False, sort_keys=True)
        return f"sha256:{hashlib.sha256(texto.encode()).hexdigest()}"


def montar(fontes: Fontes, leitor: Leitor, confirmadas: set[str]) -> Montada:
    _conferir_modelos(fontes.modelos, leitor, confirmadas)
    montada = Montada({"lista": "peticao", "versao": ""})
    montada.conteudo["elementos"] = [
        _elemento(n, e, fontes, leitor, confirmadas, montada)
        for n, e in enumerate(fontes.elementos, 1)
    ]
    montada.conteudo["esqueletos"] = [e.model_dump() for e in fontes.esqueletos]
    montada.conteudo["tipos_de_peca"] = [
        {
            "tipo": fontes.rotulos[t.tipo],
            "esqueleto": fontes.esqueleto_do_tipo[t.tipo],
            "obrigatorios": list(t.obrigatorios),
            "da_peca_inteira": list(t.peca_inteira),
        }
        for t in fontes.tipos
    ]
    montada.conteudo["modelos"] = [
        m.model_dump(exclude={"rito", "parte", "variante"}) | {"campos": m.campos}
        for m in fontes.modelos
    ]
    return montada


def _conferir_modelos(
    modelos: Sequence[ModeloFormal], leitor: Leitor, confirmadas: set[str]
) -> None:
    for m in modelos:
        texto = _sem_campos(m.texto)
        completo = leitor.completar(texto)
        if completo.texto != texto:
            escritos = ", ".join(x.trecho for x in [*completo.trocas, *completo.artigos])
            raise ErroDaLista(f"o modelo {m.id} cita lei sem o número: {escritos}")
        fora = [
            n.norma
            for n in leitor.normas(texto)
            if not leitor.na_tabela(n) and n.chave not in confirmadas
        ]
        if fora:
            raise ErroDaLista(f"o modelo {m.id} cita norma não confirmada: {'; '.join(fora)}")


def _elemento(
    ordem: int,
    e: ElementoCatalogo,
    fontes: Fontes,
    leitor: Leitor,
    confirmadas: set[str],
    montada: Montada,
) -> dict[str, Any]:
    retirados: list[str] = []

    def sair(t: Texto) -> str:
        montada.incompletas += [(e.codigo, t.campo, f) for f in t.faltam]
        faltam = [n for n in t.normas if n.chave not in confirmadas]
        if not faltam:
            return t.texto
        retirados.append(t.campo)
        montada.retirados.append(Retirado(e.codigo, e.nome, t.campo, faltam))
        return ""

    textos = _textos(leitor, e)
    saem = {campo: sair(textos[campo]) for campo in (*ORDEM_DOS_CAMPOS, "ordem_tipica")}
    variantes = [
        {"id": v.id, "nome": v.nome}
        | {campo: sair(t) for campo, t in _da_variante(leitor, v).items()}
        for v in fontes.variantes
        if v.codigo == e.codigo
    ]
    saem["funcao"] = saem["funcao"] or e.nome  # o pandora_96 exige função
    return {
        "codigo": e.codigo,
        "nome": e.nome,
        "familia": e.familia,
        **{campo: saem[campo] for campo in ORDEM_DOS_CAMPOS},
        "ordem": ordem,
        "ordem_tipica": saem["ordem_tipica"],
        "formal": e.codigo in fontes.formais,
        "variantes": variantes,
    } | ({"campos_retirados": retirados} if retirados else {})


# ---------------------------------------------------------------------------
# A versão e a gravação
# ---------------------------------------------------------------------------


def _versoes(arquivos: Arquivos) -> list[VersaoGravada]:
    if not arquivos.existe(VERSOES):
        return []
    return arquivos.ler_json(VERSOES, VersoesDaLista).versoes


def _proxima(versoes: Sequence[VersaoGravada], catalogo: str) -> str:
    numeros = [
        int(v.versao.rsplit(".", 1)[1]) for v in versoes if v.versao.startswith(f"{catalogo}.")
    ]
    return f"{catalogo}.{max(numeros, default=0) + 1}"


def _regravar_versoes(arquivos: Arquivos, versoes: list[VersaoGravada]) -> None:
    """A cópia do anterior vai para `.historico/`, como a do complemento do catálogo."""
    if arquivos.existe(VERSOES):
        copia = f"{VERSOES_ANTERIORES}/versoes_da_lista_{versoes[-2].versao}.json"
        if not arquivos.existe(copia):
            arquivos.gravar_bytes(copia, arquivos.ler_bytes(VERSOES))
    texto = VersoesDaLista(versoes=versoes).model_dump_json(indent=2) + "\n"
    arquivos._gravar(arquivos._caminho(VERSOES, ("saida",)), texto.encode(), sobrescrever=True)


@dataclass(frozen=True)
class Gravada:
    pasta: str
    versao: str
    montada: Montada
    relatorio_das_normas: str | None
    nao_trocados: list[str]


def gravar(arquivos: Arquivos, nova_versao: bool = False, pasta: Path = DADOS) -> Gravada:
    """Monta e grava a lista; `ErroDaLista` antes de gravar qualquer coisa."""
    fontes, leitor = ler_fontes(arquivos, pasta), Leitor(arquivos)
    relatorio = ultimo_relatorio(arquivos)
    linhas = relatorio[1].listas.get(CONFIRMADA, []) if relatorio is not None else []
    montada = montar(fontes, leitor, {x.chave for x in linhas if x.chave})
    versoes, sha = _versoes(arquivos), montada.sha256
    agora = arquivos.relogio()
    if versoes and versoes[-1].sha256 == sha:
        versao = versoes[-1].versao
    else:
        versao = _proxima(versoes, fontes.versao_do_catalogo)
        if versoes and not nova_versao:
            raise ErroDaLista(
                f"o conteúdo mudou desde a versão {versoes[-1].versao}, e nada foi gravado. "
                f"A próxima é a {versao}: rode de novo com --nova-versao."
            )
        # A versão antes da pasta: um número nunca nomeia dois conteúdos.
        _regravar_versoes(
            arquivos, [*versoes, VersaoGravada(versao=versao, sha256=sha, data=agora)]
        )
    montada.conteudo["versao"] = versao
    destino = f"{EXPORTACOES}/lista_{agora.astimezone().strftime('%Y%m%d-%H%M%S')}"
    das_normas = relatorio[0] if relatorio is not None else None
    gravada = Gravada(destino, versao, montada, das_normas, fontes.nao_trocados)
    texto = json.dumps(montada.conteudo, ensure_ascii=False, indent=2) + "\n"
    arquivos.gravar_texto(f"{destino}/relatorio.md", em_markdown(gravada))
    arquivos.gravar_texto(f"{destino}/{ARQUIVO}", texto)
    return gravada


SEM_CONFERENCIA = (
    "Nenhuma norma da lista foi conferida ainda, e todo campo que cita norma saiu vazio. "
    "Rode antes: uv run python scripts/conferir_normas.py --lista"
)


def resumo(g: Gravada) -> list[str]:
    conteudo = g.montada.conteudo
    quantos = ", ".join(
        f"{len(conteudo[chave])} {nome}"
        for chave, nome in (
            ("elementos", "elementos"),
            ("esqueletos", "esqueletos"),
            ("tipos_de_peca", "tipos de peça"),
            ("modelos", "modelos"),
        )
    )
    linhas = [f"Versão {g.versao}: {quantos}."]
    if g.relatorio_das_normas is None:
        linhas.append(SEM_CONFERENCIA)
    else:
        linhas.append(f"Normas conferidas em {g.relatorio_das_normas}.")
    linhas.append(f"Campos vazios por norma não confirmada: {len(g.montada.retirados)}.")
    linhas.append(f"Citações que o programa não completou: {len(g.montada.incompletas)}.")
    if g.nao_trocados:
        linhas.append(
            f"Aviso: trocas de texto que não foram feitas: {len(g.nao_trocados)}. "
            "O relatorio.md diz quais."
        )
    return linhas


def em_markdown(g: Gravada) -> str:
    def celula(texto: str) -> str:
        return " ".join(texto.split()).replace("|", "/")

    linhas = ["# Lista de componentes", "", *(f"- {x}" for x in resumo(g)), ""]
    linhas += ["## Campos vazios", ""]
    if g.montada.retirados:
        linhas += ["| Elemento | Campo | Falta confirmar |", "|---|---|---|"]
        linhas += [
            f"| {r.codigo} {celula(r.nome)} | {r.campo} | "
            f"{celula('; '.join(n.norma for n in r.normas))} |"
            for r in g.montada.retirados
        ]
    else:
        linhas.append("Nenhum.")
    linhas += ["", "## Citações que o programa não completou", ""]
    if g.montada.incompletas:
        linhas += ["| Elemento | Campo | Citação | Por quê | Frase |", "|---|---|---|---|---|"]
        linhas += [
            f"| {codigo} | {campo} | {celula(f.trecho)} | {celula(f.motivo)} | {celula(f.frase)} |"
            for codigo, campo, f in g.montada.incompletas
        ]
    else:
        linhas.append("Nenhuma.")
    linhas += ["", "## Trocas de texto que não foram feitas", ""]
    linhas += [f"- {celula(x)}" for x in g.nao_trocados] or ["Nenhuma."]
    return "\n".join(linhas) + "\n"
