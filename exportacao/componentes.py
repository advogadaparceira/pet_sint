"""Os componentes de uma petição, por posição (brief 051, seção 1).

O texto é o da petição sem os marcadores, em NFC, com quebra de linha simples e sem espaço nas
pontas. Quem usa isto não muda mais nada nele: as posições contam os caracteres deste texto.
"""

from __future__ import annotations

import itertools
import re
import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from pathlib import Path

from exportacao.lista import GRUPOS
from exportacao.modelos import DADOS
from fabrica import elementos, revisao_fabrica
from fabrica.acervo import BASE, RODADAS, Peticao, Trecho
from fabrica.comum.arquivos import Arquivos
from fabrica.comum.formatos import CodigoElemento, GruposDeLeitura, Modelo
from fabrica.conferencia.regras import MARCA

GRUPO_DA_MARCA = "marca"
NOME_DA_MARCA = "Marca de documento sintético"
FUNCAO_DA_MARCA = "Avisar que o documento é fictício"
FORMAL, PROPRIO = "formal", "proprio"
CODIGOS = "codigos_dos_trechos.json"
_TITULO = re.compile(r"#{2,} ")
_SUBTITULO = "### "


class ErroDosComponentes(Exception):
    """Texto da petição que não está em componente nenhum."""


@dataclass(frozen=True)
class Componente:
    inicio: int
    fim: int  # exclusivo
    grupo: str
    codigo: str | None  # None na marca e no trecho sem código
    variante: str | None
    # Só na marca. O nome e a função dos outros são os da lista, pelo código.
    nome: str | None = None
    funcao: str | None = None


@dataclass(frozen=True)
class Dividida:
    texto: str
    componentes: list[Componente]


@dataclass(frozen=True)
class _Pedaco:
    """Linhas seguidas do texto; `trecho` None é a marca."""

    linhas: tuple[int, ...]
    trecho: Trecho | None


class CodigoDoTrecho(Modelo):
    peticao: str
    parte: int  # `Trecho.parte`
    codigo: CodigoElemento


class CodigosDosTrechos(Modelo):
    """Brief 052, seção 2.1: valem só na exportação, e só enquanto o trecho estiver sem código."""

    origem: str
    data: str
    trechos: list[CodigoDoTrecho]


def ler_codigos(pasta: Path = DADOS) -> dict[str, dict[int, str]]:
    """Petição → número do trecho → código."""
    lidos = CodigosDosTrechos.model_validate_json((pasta / CODIGOS).read_text("utf-8"))
    codigos: dict[str, dict[int, str]] = {}
    for x in lidos.trechos:
        codigos.setdefault(x.peticao, {})[x.parte] = x.codigo
    return codigos


def ler_grupos(arquivos: Arquivos) -> dict[str, str]:
    """Código → grupo de leitura; o que não está aqui é próprio."""
    lidos = arquivos.ler_json(GRUPOS, GruposDeLeitura)
    por_grupo = ((FORMAL, lidos.formal), ("repetido", lidos.repetido), (PROPRIO, lidos.proprio))
    return {codigo: grupo for grupo, codigos in por_grupo for codigo in codigos}


def _dono_de_cada_comeco(p: Peticao) -> dict[int, Trecho]:
    """A linha em que cada trecho do acervo começa: a do marcador, ou a do título na rodada."""
    if p.origem == RODADAS:
        comecos = [n for n, _ in revisao_fabrica.linhas_dos_titulos(p.texto)]
        return dict(zip(comecos, p.trechos, strict=True))
    comecos = [n for n, _ in elementos.faixas(p.texto)]
    if p.origem != BASE:
        return dict(zip(comecos, p.trechos, strict=True))
    # Na base, `parte` conta também o texto de antes do primeiro marcador.
    partes = [n for n, x in enumerate(elementos.ler_marcadores(p.texto), 1) if x.codigo]
    por_parte = {t.parte: t for t in p.trechos}
    return {n: por_parte[parte] for n, parte in zip(comecos, partes, strict=True)}


def _so_titulo(linhas: Sequence[str]) -> bool:
    return all(_TITULO.match(x) for x in linhas if x.strip())


def _pedacos(
    linhas: Sequence[str], donos: Mapping[int, Trecho], marcadas: set[int]
) -> list[_Pedaco]:
    """As linhas do texto separadas onde um componente começa."""
    comecos: dict[int, Trecho] = {}
    for n, trecho in donos.items():
        inicio = n
        for i in range(n - 1, -1, -1):  # o título logo antes do marcador é dele
            if n in marcadas and _TITULO.match(linhas[i]):
                inicio = i
            elif linhas[i].strip():
                break
        comecos[inicio] = trecho
    pedacos: list[_Pedaco] = []
    atual: list[int] = []
    dono: Trecho | None = None

    def fechar() -> None:
        nonlocal atual
        com_texto = [linhas[i] for i in atual if linhas[i].strip()]
        if com_texto and dono is None:
            raise ErroDosComponentes(f"texto antes do primeiro trecho: {com_texto[0][:80]!r}")
        if com_texto:
            pedacos.append(_Pedaco(tuple(atual), dono))
        atual = []

    for i, linha in enumerate(linhas):
        if linha.strip() == MARCA:
            fechar()
            pedacos.append(_Pedaco((i,), None))
            continue
        if i in comecos or linha.startswith(_SUBTITULO):
            fechar()
            dono = comecos.get(i, dono)
        if i not in marcadas:
            atual.append(i)
    fechar()
    return _juntar_titulos(pedacos, linhas)


def _juntar_titulos(pedacos: Sequence[_Pedaco], linhas: Sequence[str]) -> list[_Pedaco]:
    """O pedaço que só tem título vai para o seguinte."""
    juntos: list[_Pedaco] = []
    antes: tuple[int, ...] = ()
    for pedaco, seguinte in itertools.zip_longest(pedacos, pedacos[1:]):
        inteiro = replace(pedaco, linhas=(*antes, *pedaco.linhas))
        antes = ()
        tem_seguinte = seguinte is not None and seguinte.trecho is not None
        if (
            pedaco.trecho is not None
            and tem_seguinte
            and _so_titulo([linhas[i] for i in inteiro.linhas])
        ):
            antes = inteiro.linhas
        else:
            juntos.append(inteiro)
    return juntos


def _limpa(linha: str) -> str:
    return unicodedata.normalize("NFC", linha.removesuffix("\r").replace("\r", "\n"))


def dividir(
    p: Peticao, grupos: Mapping[str, str], codigos: Mapping[int, str] | None = None
) -> Dividida:
    """O texto da petição e os componentes dela, na ordem. `codigos`: os dos trechos que o banco
    tem sem código, pelo número do trecho."""
    linhas = p.texto.split("\n")
    donos = _dono_de_cada_comeco(p)
    marcadas = set() if p.origem == RODADAS else set(donos)
    if not any(x.strip() == MARCA for x in linhas):  # a base, no acervo, vem sem ela
        linhas = [MARCA, "", *linhas]
        donos = {n + 2: t for n, t in donos.items()}
        marcadas = {n + 2 for n in marcadas}
    pedacos = _pedacos(linhas, donos, marcadas)
    limpas = {i: _limpa(x) for i, x in enumerate(linhas) if i not in marcadas}
    onde: dict[int, int] = {}
    posicao = 0
    for i, linha in limpas.items():
        onde[i] = posicao
        posicao += len(linha) + 1
    bruto = "\n".join(limpas.values())
    texto = bruto.strip()
    sobra = len(bruto) - len(bruto.lstrip())
    componentes = []
    for pedaco in pedacos:
        de, ultima = onde[pedaco.linhas[0]], pedaco.linhas[-1]
        dele = bruto[de : onde[ultima] + len(limpas[ultima])]
        inicio = de + len(dele) - len(dele.lstrip()) - sobra
        fim = inicio + len(dele.strip())
        componentes.append(_componente(inicio, fim, pedaco.trecho, grupos, codigos or {}))
    return Dividida(texto, componentes)


def _componente(
    inicio: int,
    fim: int,
    trecho: Trecho | None,
    grupos: Mapping[str, str],
    codigos: Mapping[int, str],
) -> Componente:
    if trecho is None:
        return Componente(inicio, fim, GRUPO_DA_MARCA, None, None, NOME_DA_MARCA, FUNCAO_DA_MARCA)
    sem_codigo = trecho.codigo == elementos.SEM_CODIGO
    codigo = codigos.get(trecho.parte) if sem_codigo else trecho.codigo
    grupo = grupos.get(codigo or "", PROPRIO)
    return Componente(inicio, fim, grupo, codigo, trecho.variante)
