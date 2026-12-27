"""Catálogo de elementos, mapa dos tipos, marcadores e banco de exemplos (brief 033).

Usado pelos comandos que rodam fora da esteira: `base`, `revisao`, `elementos` e a página
de revisão. A esteira das rodadas não o usa.

- O catálogo v7 vem da seção 6 do documento em `docs/referencias/` e é gravado uma
  vez em `dados/elementos/catalogo_v7.json` (`python -m fabrica elementos --importar`).
  O catálogo e o mapa em uso são os da seção `[elementos]` do `config.toml` (brief 043).
- O mapa `dados/elementos/mapa_tipos.json` diz que códigos cada bloco da estrutura
  aceita, os obrigatórios e os que valem para a peça inteira.
- O redator marca cada parte da peça com `<!-- elemento: CÓDIGO -->`, numa linha
  própria; o programa confere a marcação e tira as linhas de marcador antes das
  regras do brief 032.
- O banco (`saida/banco_exemplos/`) guarda as partes das peças aprovadas, uma por
  arquivo, nunca reescrito, e os eventos de cada exemplo em `eventos.jsonl`, só
  acrescentado. Gravar um exemplo ou evento que já existe não grava de novo: a
  retomada não repete nada.
"""

from __future__ import annotations

import datetime
import functools
import os
import re
import secrets
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from pydantic import BaseModel

from fabrica.comum import config
from fabrica.comum.arquivos import RODADAS, Arquivos, ErroArquivo
from fabrica.comum.formatos import (
    CatalogoElementos,
    ComplementoCatalogo,
    ConfigBanco,
    ConfigElementos,
    ElementoCatalogo,
    EventoExemplo,
    ExemploElemento,
    MapaTipo,
    MapaTipos,
    Rodadas,
    VarianteElemento,
)
from fabrica.conferencia import citacoes

__all__ = [
    "Banco",
    "ErroCatalogo",
    "Parte",
    "banco_em_markdown",
    "variantes_em_markdown",
    "codigos_dos_blocos",
    "conferir_marcadores",
    "faixas",
    "ficha_do_elemento",
    "fichas_em_markdown",
    "importar",
    "ler_catalogo",
    "ler_marcadores",
    "ler_mapa",
    "mapa_do_tipo",
    "sem_marcadores",
]

CATALOGO = "dados/elementos/catalogo_v7.json"
MAPA = "dados/elementos/mapa_tipos.json"
# Brief 043, G8: o catálogo consolidado e o mapa dele; o config.toml diz qual está em uso.
CATALOGO_CONSOLIDADO = "dados/elementos/catalogo_v{versao}.json"
MAPA_CONSOLIDADO = "dados/elementos/mapa_tipos_v{versao}.json"
# Brief 037: liberações e elementos novos aprovados pelo responsável. O catálogo v7 e o
# mapa não mudam; quem lê os dois pelas funções abaixo recebe também o complemento.
COMPLEMENTO = "saida/elementos/complemento.json"
BANCO = "saida/banco_exemplos"
EXEMPLOS = f"{BANCO}/exemplos"
EVENTOS = f"{BANCO}/eventos.jsonl"
SEM_CODIGO = "sem_codigo"
VERSAO_IMPORTADA = "7"  # a do documento que `elementos --importar` lê
MODELO_APROVADO = "modelo aprovado pelo responsável"  # brief 035
_ID_CORRECAO = re.compile(r"^[KG]\d{4}$")  # brief 059: G é o que saiu dos lotes
# Brief 041: os eventos que mudam o estado de um trecho, por grupo. Em cada grupo vale o
# último; por isso o evento só é repetido se for igual ao último, e não a qualquer outro.
DECISAO = "decisao"
_GRUPO_DO_EVENTO = {
    "aprovado_pelo_responsavel": DECISAO,
    "reprovado_pelo_responsavel": DECISAO,
    "decisao_desfeita": DECISAO,
    "variante_atribuida": "variante",
    "variante_corrigida_pelo_responsavel": "variante",
    "nenhuma_variante": "variante",  # brief 043
    "elemento_atribuido": "elemento",
    "atribuicao_desfeita": "elemento",
}

# Conferência da importação (brief 033, seção "Importação").
TOTAL = 213
POR_FAMILIA = {"C": 36, "D": 25, "E": 22, "G": 27, "H": 22, "I": 22, "J": 30, "K": 29}
POR_PESO = {"ALTO": 128, "MEDIO": 72, "BAIXO": 13}
CAMPOS = {
    "Função": "funcao",
    "Onde aparece": "onde_aparece",
    "Fundamento": "fundamento",
    "Subelementos": "subelementos",
    "Consequência da falta ou do erro": "consequencia",
    "Erros comuns": "erros_comuns",
    "Ordem típica": "ordem_tipica",
    "Fontes que o trazem": "fontes",
}

_SECAO_6 = "## 6. "
_FICHA = re.compile(
    r"^\*\*([CDEGHIJK]\d{2})\. (.+?)\*\* · nível (\d) · (.+?) · peso (ALTO|MÉDIO|BAIXO)\s*$"
)
_CAMPO = re.compile(r"^- ([^:]+): (.*)$")
# Brief 038: `<!-- elemento: C04 | variante: C04-especiais | base: … -->`.
_MARCADOR = re.compile(r"^<!-- elemento: (\S+?)(?: \| variante: (\S+?))?(?: \| base: (\S+))? -->$")
_TITULO = re.compile(r"^## (.*)$")


class ErroCatalogo(Exception):
    """Catálogo incompleto ou fora do esperado: a importação não grava nada."""


# ---------------------------------------------------------------------------
# Catálogo e mapa
# ---------------------------------------------------------------------------


def _fechar(ficha: dict[str, object] | None, lidas: list[ElementoCatalogo]) -> None:
    if ficha is None:
        return
    faltam = [nome for nome, campo in CAMPOS.items() if campo not in ficha]
    if faltam:
        raise ErroCatalogo(f"{ficha['codigo']}: falta {', '.join(faltam)}")
    lidas.append(ElementoCatalogo.model_validate(ficha))


def ler_catalogo(texto_md: str) -> CatalogoElementos:
    """Lê as fichas da seção 6 e confere os totais; recusa catálogo incompleto."""
    lidas: list[ElementoCatalogo] = []
    ficha: dict[str, object] | None = None
    dentro = False
    for linha in texto_md.splitlines():
        if linha.startswith(_SECAO_6):
            dentro = True
            continue
        if not dentro:
            continue
        if linha.startswith("## "):
            break
        cabecalho = _FICHA.match(linha)
        if cabecalho:
            _fechar(ficha, lidas)
            codigo, nome, nivel, presenca, peso = cabecalho.groups()
            ficha = {
                "codigo": codigo,
                "nome": nome,
                "familia": codigo[0],
                "nivel": int(nivel),
                "presenca": presenca,
                "peso": "MEDIO" if peso == "MÉDIO" else peso,
                "conferir": False,
            }
            continue
        if linha.startswith("#"):
            _fechar(ficha, lidas)
            ficha = None
            continue
        campo = _CAMPO.match(linha)
        if campo and ficha is not None:
            nome_campo, valor = campo.groups()
            if nome_campo not in CAMPOS:
                raise ErroCatalogo(f"{ficha['codigo']}: campo desconhecido {nome_campo!r}")
            ficha[CAMPOS[nome_campo]] = valor
            # Ponto aberto do catálogo: "[conferir]" ou "[conferir o alcance ...]".
            if "[conferir" in valor:
                ficha["conferir"] = True
    _fechar(ficha, lidas)
    _conferir_totais(lidas)
    return CatalogoElementos(versao=VERSAO_IMPORTADA, elementos=lidas)


def _conferir_totais(lidas: Sequence[ElementoCatalogo]) -> None:
    if len(lidas) != TOTAL:
        raise ErroCatalogo(f"o catálogo tem {len(lidas)} fichas, e não {TOTAL}")
    codigos = [e.codigo for e in lidas]
    repetidos = sorted({c for c in codigos if codigos.count(c) > 1})
    if repetidos:
        raise ErroCatalogo(f"código repetido: {', '.join(repetidos)}")
    familias = {f: sum(e.familia == f for e in lidas) for f in POR_FAMILIA}
    if familias != POR_FAMILIA:
        raise ErroCatalogo(f"totais por família diferentes do esperado: {familias}")
    pesos = {p: sum(e.peso == p for e in lidas) for p in POR_PESO}
    if pesos != POR_PESO:
        raise ErroCatalogo(f"totais por peso diferentes do esperado: {pesos}")


def importar(origem: Path, destino: Path, data: datetime.date, dono: str) -> CatalogoElementos:
    """Lê o catálogo `.md` e grava o `.json`, com a data e o dono (brief 043); erro antes
    de gravar qualquer coisa.

    Fora de `saida/`, por isso não passa por `Arquivos`: grava num temporário e troca
    o nome, e nunca sobrescreve.
    """
    catalogo = ler_catalogo(origem.read_text(encoding="utf-8"))
    catalogo = catalogo.model_copy(update={"data": data, "dono": dono})
    if destino.exists():
        raise ErroCatalogo(f"{destino.name} já existe; nunca se sobrescreve")
    _gravar_novo(destino, catalogo)
    return catalogo


def _gravar_novo(destino: Path, objeto: BaseModel) -> None:
    destino.parent.mkdir(parents=True, exist_ok=True)
    temporario = destino.with_name(f"{destino.name}.tmp-{secrets.token_hex(6)}")
    with temporario.open("x", encoding="utf-8") as saida:
        saida.write(objeto.model_dump_json(indent=2) + "\n")
        saida.flush()
        os.fsync(saida.fileno())
    os.replace(temporario, destino)


@dataclass(frozen=True)
class Consolidado:
    catalogo: str
    mapa: str
    elementos: int
    novos: int


def consolidar(arquivos: Arquivos, versao: str, data: datetime.date, dono: str) -> Consolidado:
    """`elementos --consolidar`: o catálogo em uso mais os elementos novos aprovados, e o
    mapa com as liberações, em arquivos novos (brief 043, G8). Sem API.

    O mapa é gravado antes: sem o catálogo ao lado, a execução seguinte o aceita igual.
    """
    if not re.fullmatch(r"[1-9]\d*", versao):
        raise ErroCatalogo(f"versão {versao!r}: um número inteiro, como 8")
    abertas = [
        r.id
        for r in (arquivos.ler_json(RODADAS, Rodadas).rodadas if arquivos.existe(RODADAS) else [])
        if r.estado in ("aberta", "parada")
    ]
    if abertas:
        raise ErroCatalogo(
            f"a rodada {', '.join(abertas)} está em andamento, com `dados/` congelado"
        )
    em_uso = _em_uso(arquivos)
    lido = arquivos.ler_json(em_uso.catalogo, CatalogoElementos)
    somado = ler_catalogo_gravado(arquivos)
    catalogo = CatalogoElementos(versao=versao, data=data, dono=dono, elementos=somado.elementos)
    mapa = ler_mapa(arquivos).model_copy(update={"versao_catalogo": versao})
    destinos = (
        CATALOGO_CONSOLIDADO.format(versao=versao),
        MAPA_CONSOLIDADO.format(versao=versao),
    )
    caminho_do_catalogo, caminho_do_mapa = (arquivos.raiz / d for d in destinos)
    if caminho_do_catalogo.exists():
        raise ErroCatalogo(f"{destinos[0]} já existe; nunca se sobrescreve")
    if not caminho_do_mapa.exists():
        _gravar_novo(caminho_do_mapa, mapa)
    elif arquivos.ler_json(destinos[1], MapaTipos) != mapa:
        raise ErroCatalogo(f"{destinos[1]} já existe; nunca se sobrescreve")
    _gravar_novo(caminho_do_catalogo, catalogo)
    return Consolidado(
        *destinos,
        elementos=len(catalogo.elementos),
        novos=len(catalogo.elementos) - len(lido.elementos),
    )


def _em_uso(arquivos: Arquivos) -> ConfigElementos:
    """O catálogo e o mapa que o config.toml indica. Lido aqui porque quem lê o catálogo
    recebe só `arquivos`; durante um comando o config.toml não muda."""
    return config.carregar(arquivos).geral.elementos


def _complemento(arquivos: Arquivos) -> ComplementoCatalogo | None:
    if not arquivos.existe(COMPLEMENTO):
        return None
    return arquivos.ler_json(COMPLEMENTO, ComplementoCatalogo)


def ler_catalogo_gravado(arquivos: Arquivos) -> CatalogoElementos:
    """O catálogo em uso mais os elementos novos aprovados (brief 037); o já consolidado
    não entra de novo (brief 043)."""
    catalogo = arquivos.ler_json(_em_uso(arquivos).catalogo, CatalogoElementos)
    complemento = _complemento(arquivos)
    if complemento is None or not complemento.elementos_novos:
        return catalogo
    existentes = {e.codigo for e in catalogo.elementos}
    novos = [n.elemento for n in complemento.elementos_novos if n.codigo not in existentes]
    return catalogo.model_copy(update={"elementos": [*catalogo.elementos, *novos]})


def ler_mapa(arquivos: Arquivos) -> MapaTipos:
    """O mapa dos tipos mais as liberações aprovadas (brief 037)."""
    em_uso = _em_uso(arquivos)
    mapa = arquivos.ler_json(em_uso.mapa, MapaTipos)
    versao = arquivos.ler_json(em_uso.catalogo, CatalogoElementos).versao
    if mapa.versao_catalogo != versao:
        raise ErroCatalogo(
            f"{em_uso.mapa} é da versão {mapa.versao_catalogo} e {em_uso.catalogo}, da versão "
            f"{versao}: confira a seção [elementos] do config.toml"
        )
    complemento = _complemento(arquivos)
    if complemento is None or not complemento.liberacoes:
        return mapa
    tipos = []
    for mapa_tipo in mapa.tipos:
        blocos = {bloco: list(codigos) for bloco, codigos in mapa_tipo.blocos.items()}
        for li in complemento.liberacoes:
            if li.tipo == mapa_tipo.tipo and li.bloco in blocos:
                if li.codigo not in blocos[li.bloco]:
                    blocos[li.bloco].append(li.codigo)
        tipos.append(mapa_tipo.model_copy(update={"blocos": blocos}))
    return mapa.model_copy(update={"tipos": tipos})


def mapa_do_tipo(mapa: MapaTipos, tipo: str) -> MapaTipo:
    return next(t for t in mapa.tipos if t.tipo == tipo)


def codigos_dos_blocos(mapa_tipo: MapaTipo) -> list[str]:
    """A união dos códigos dos blocos, na ordem do mapa, sem `sem_codigo`."""
    vistos: list[str] = []
    for codigos in mapa_tipo.blocos.values():
        for codigo in codigos:
            if codigo != SEM_CODIGO and codigo not in vistos:
                vistos.append(codigo)
    return vistos


def _aceita_sem_codigo(mapa_tipo: MapaTipo) -> bool:
    return any(SEM_CODIGO in codigos for codigos in mapa_tipo.blocos.values())


def _ficha_markdown(e: ElementoCatalogo, normas: citacoes.Normas) -> list[str]:
    """A ficha para os pedidos à IA. Brief 047: sem a linha "Fundamento" e sem as frases
    com norma fora da tabela; a IA só recebe a norma que pode citar. A página de revisão
    lê a ficha inteira, do catálogo."""
    consequencia = normas.sem_as_de_fora(e.consequencia)
    erros = normas.sem_as_de_fora(e.erros_comuns)
    return [
        f"### {e.codigo} — {e.nome}",
        "",
        f"- Nível: {e.nivel}; presença: {e.presenca}; peso: {e.peso}",
        f"- Função: {e.funcao}",
        f"- Subelementos: {e.subelementos}",
        *([f"- Consequência da falta ou do erro: {consequencia}"] if consequencia else []),
        *([f"- Erros comuns: {erros}"] if erros else []),
        f"- Ordem típica: {e.ordem_tipica}",
        "",
    ]


def ficha_do_elemento(codigo: str, catalogo: CatalogoElementos, normas: citacoes.Normas) -> str:
    """A ficha de um código, para o pedido de classificação de correção (brief 035)."""
    elemento = next((e for e in catalogo.elementos if e.codigo == codigo), None)
    if elemento is None:
        return "Trecho sem elemento do catálogo.\n"
    return "\n".join(_ficha_markdown(elemento, normas))


def variantes_em_markdown(codigo: str, lista: Sequence[VarianteElemento]) -> list[str]:
    """Brief 038: as variantes de um elemento, com a descrição e o "quando usar"."""
    if not lista:
        return []
    linhas = [
        f"Variantes de {codigo}:",
        "",
    ]
    for v in lista:
        linhas += [
            f"- `{v.id}` — {v.nome}: {v.descricao} Quando usar: {v.quando_usar}",
        ]
    return [*linhas, ""]


def fichas_em_markdown(
    mapa_tipo: MapaTipo,
    catalogo: CatalogoElementos,
    variantes: Mapping[str, Sequence[VarianteElemento]] | None,
    normas: citacoes.Normas,
) -> str:
    """As fichas do tipo, para o pedido de redação e o de conferência; brief 038: com as
    variantes de cada elemento que as tem."""
    variantes = variantes or {}
    por_codigo = {e.codigo: e for e in catalogo.elementos}
    linhas = [
        f"## Elementos do catálogo (versão {catalogo.versao})",
        "",
        "| Bloco | Códigos |",
        "| --- | --- |",
        *(f"| `{bloco}` | {', '.join(c)} |" for bloco, c in mapa_tipo.blocos.items()),
        "",
        f"Obrigatórios: {', '.join(mapa_tipo.obrigatorios)}",
        "",
    ]
    for codigo in codigos_dos_blocos(mapa_tipo):
        linhas += _ficha_markdown(por_codigo[codigo], normas)
        linhas += variantes_em_markdown(codigo, variantes.get(codigo, []))
    if mapa_tipo.peca_inteira:
        linhas += ["## Elementos que valem para a peça inteira", ""]
        for codigo in mapa_tipo.peca_inteira:
            linhas += _ficha_markdown(por_codigo[codigo], normas)
    return "\n".join(linhas)


# ---------------------------------------------------------------------------
# Marcadores
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Parte:
    """Uma parte marcada; `codigo` None é o texto antes do primeiro marcador."""

    codigo: str | None
    base: str | None
    bloco_titulo: str
    texto: str
    variante: str | None = None  # brief 038


def _aparar(linhas: list[str]) -> str:
    while linhas and not linhas[0].strip():
        linhas = linhas[1:]
    while linhas and not linhas[-1].strip():
        linhas = linhas[:-1]
    return "\n".join(linhas)


def ler_marcadores(peticao: str) -> list[Parte]:
    """As partes em ordem. Uma parte vai do marcador até o próximo marcador ou o
    próximo título `##`. O texto antes do primeiro marcador que não seja título `##`
    nem linha em branco volta como parte sem código."""
    partes: list[Parte] = []
    titulo = ""
    atual: tuple[str, str | None, str, str | None] | None = None
    linhas: list[str] = []
    antes: list[str] = []

    def fechar() -> None:
        if atual is not None:
            partes.append(Parte(atual[0], atual[1], atual[2], _aparar(linhas), atual[3]))

    for linha in peticao.split("\n"):
        marcador = _MARCADOR.match(linha)
        cabecalho = _TITULO.match(linha)
        if marcador:
            fechar()
            atual = (marcador.group(1), marcador.group(3), titulo, marcador.group(2))
            linhas = []
        elif cabecalho:
            fechar()
            atual, linhas = None, []
            titulo = cabecalho.group(1).strip()
        elif atual is not None:
            linhas.append(linha)
        elif not partes and linha.strip():
            antes.append(linha)
    fechar()
    if antes:
        partes.insert(0, Parte(None, None, "", _aparar(antes)))
    return partes


def faixas(peticao: str) -> list[tuple[int, int]]:
    """Brief 036: (linha do marcador, fim exclusivo) de cada parte com marcador, na
    ordem de `ler_marcadores`; as linhas são as de `peticao.split("\\n")`."""
    achadas: list[tuple[int, int]] = []
    atual: int | None = None
    for i, linha in enumerate(peticao.split("\n")):
        if _MARCADOR.match(linha) or _TITULO.match(linha):
            if atual is not None:
                achadas.append((atual, i))
            atual = i if _MARCADOR.match(linha) else None
    if atual is not None:
        achadas.append((atual, len(peticao.split("\n"))))
    return achadas


def sem_marcadores(peticao: str) -> str:
    """O texto sem as linhas de marcador; as demais linhas ficam idênticas."""
    return "".join(
        linha
        for linha in re.findall(r"[^\n]*\n|[^\n]+", peticao)  # brief 043: só `\n` quebra linha
        if not _MARCADOR.match(linha.rstrip("\r\n"))
    )


def conferir_marcadores(
    partes: Sequence[Parte],
    mapa_tipo: MapaTipo,
    oferecidos: Mapping[str, str],
    catalogo: CatalogoElementos,
    variantes: Mapping[str, Sequence[str]] | None = None,
) -> list[str]:
    """As divergências de marcação, uma frase cada (decisão 8 do brief 033).

    `oferecidos`: id do exemplo oferecido no pedido → código dele. `variantes` (brief
    038): código → ids das variantes; com ele, a parte de elemento com variantes precisa
    de uma variante que exista, e a de elemento sem variantes não pode ter variante.
    Variante diferente da pedida não é divergência.
    """
    no_catalogo = {e.codigo for e in catalogo.elementos}
    uniao = set(codigos_dos_blocos(mapa_tipo))
    divergencias: list[str] = []
    for parte in partes:
        codigo = parte.codigo
        if codigo is None:
            divergencias.append("texto sem marcador antes do primeiro marcador")
            continue
        if codigo == SEM_CODIGO:
            if not _aceita_sem_codigo(mapa_tipo):
                divergencias.append(f"{SEM_CODIGO} fora dos blocos do tipo {mapa_tipo.tipo}")
        elif codigo not in no_catalogo:
            divergencias.append(f"código {codigo} fora do catálogo")
        elif codigo not in uniao:
            divergencias.append(f"código {codigo} fora dos blocos do tipo {mapa_tipo.tipo}")
        if variantes is not None:
            divergencias += _divergencias_de_variante(parte, variantes)
        if parte.base is not None:
            if parte.base not in oferecidos:
                divergencias.append(f"base {parte.base} não foi oferecida neste pedido")
            elif oferecidos[parte.base] != codigo:
                divergencias.append(
                    f"base {parte.base} é do código {oferecidos[parte.base]}, e a parte é {codigo}"
                )
    marcados = {p.codigo for p in partes}
    for codigo in mapa_tipo.obrigatorios:
        if codigo not in marcados:
            divergencias.append(f"elemento obrigatório {codigo} sem parte marcada")
    return divergencias


def _divergencias_de_variante(parte: Parte, variantes: Mapping[str, Sequence[str]]) -> list[str]:
    codigo = parte.codigo or ""
    ids = variantes.get(codigo, [])
    if not ids:
        if parte.variante is not None:
            return [f"variante {parte.variante} em elemento sem variantes"]
        return []
    if parte.variante is None:
        return [f"elemento {codigo} sem variante"]
    if parte.variante not in ids:
        return [f"variante {parte.variante} não existe para {codigo}"]
    return []


# ---------------------------------------------------------------------------
# Banco de exemplos
# ---------------------------------------------------------------------------


def normalizar(texto: str) -> str:
    """Sem espaços repetidos nem linhas em branco nas pontas, para comparar."""
    return " ".join(texto.split())


def codigo_do_exemplo(id_: str) -> str:
    """O id é `<codigo>_<rodada>_<caso>_<n>`; `sem_codigo` também tem sublinhado."""
    return id_.rsplit("_", 3)[0]


class NormaForaDaLista(ErroArquivo):
    """Brief 047: o texto cita norma que não está na tabela conferida."""


def nao_gravei(trecho: str) -> str:
    return f"Não gravei: a norma {trecho} não está na lista conferida."


@dataclass(frozen=True)
class Historico:
    usos_aceitos: int
    recusas: int
    erros_apontados: int
    reprovado: bool
    aprovado: bool = False  # brief 035: trecho aprovado pelo responsável
    violou_correcao: bool = False  # brief 035: erro achado pela regra de uma correção
    # Brief 036: trocado pelo agente por um trecho novo; brief 043: o aprovado, só quando
    # nenhuma petição aprovada o usa mais.
    substituido: bool = False
    # Brief 043: endereçamento diferente da fórmula do tipo; sai mesmo aprovado e em uso.
    fora_da_formula: bool = False
    # Brief 059: a correção que o responsável fez só na petição dele. Vale nela, e não serve
    # de exemplo para nenhuma outra.
    so_desta_peticao: bool = False

    @property
    def retirado(self) -> bool:
        """Reprovado, com erro de correção, substituído ou fora da fórmula: saiu do banco."""
        return self.reprovado or self.violou_correcao or self.substituido or self.fora_da_formula

    def oferecido(self, erros_para_sair: int) -> bool:
        """O retirado sai; aprovado não conta o limite de erros (`[banco]` do config)."""
        if self.retirado or self.so_desta_peticao:
            return False
        return self.aprovado or self.erros_apontados < erros_para_sair


def _chave(evento: EventoExemplo) -> tuple[object, ...]:
    return tuple(v for k, v in evento.model_dump().items() if k != "quando")


class Banco:
    """`saida/banco_exemplos/`, comum a todas as rodadas."""

    def __init__(self, arquivos: Arquivos) -> None:
        self.arquivos = arquivos

    @staticmethod
    def caminho(id_: str) -> str:
        return f"{EXEMPLOS}/{codigo_do_exemplo(id_)}/{id_}.json"

    def exemplos(self) -> list[ExemploElemento]:
        return [
            self.arquivos.ler_json(c, ExemploElemento)
            for c in self.arquivos.listar(EXEMPLOS, "*/*.json")
        ]

    def atribuicoes(self) -> dict[str, str]:
        """Brief 037: trecho sem elemento → o código validado pelo responsável."""
        atribuidos: dict[str, str] = {}
        for e in self.eventos():
            if e.evento == "elemento_atribuido" and e.item:
                atribuidos[e.exemplo] = e.item
            elif e.evento == "atribuicao_desfeita":
                atribuidos.pop(e.exemplo, None)
        return atribuidos

    def atribuicao(self, exemplo: str) -> EventoExemplo | None:
        """Brief 043: o último evento de atribuição ou de desfazer a atribuição do trecho."""
        return next(
            (
                e
                for e in reversed(self.eventos())
                if e.exemplo == exemplo
                and e.evento in ("elemento_atribuido", "atribuicao_desfeita")
            ),
            None,
        )

    def codigo_de(self, exemplo: str | ExemploElemento) -> str:
        """O código que vale para o exemplo: o atribuído, se houver; senão o dele."""
        id_ = exemplo if isinstance(exemplo, str) else exemplo.id
        if isinstance(exemplo, ExemploElemento):
            codigo = exemplo.codigo
        else:
            from fabrica import revisao_fabrica  # aqui: aquele módulo importa este

            # Brief 046: o trecho da petição da fábrica não está no banco.
            codigo = revisao_fabrica.codigo_do_trecho(id_, self.arquivos) or codigo_do_exemplo(id_)
        return self.atribuicoes().get(id_, codigo)

    def variantes(self) -> dict[str, str]:
        """Brief 038: exemplo → a variante dada pela classificação ou pelo responsável
        (o último evento vale; brief 043: `nenhuma_variante` tira a que havia)."""
        dadas: dict[str, str] = {}
        for e in self.eventos():
            if e.evento in ("variante_atribuida", "variante_corrigida_pelo_responsavel") and e.item:
                dadas[e.exemplo] = e.item
            elif e.evento == "nenhuma_variante":
                dadas.pop(e.exemplo, None)
        return dadas

    def nenhuma_variante(self) -> dict[str, EventoExemplo]:
        """Brief 043: exemplo → o evento da classificação que não achou variante, se nada
        a mudou depois. O `item` traz as variantes oferecidas."""
        ultimos = {
            e.exemplo: e for e in self.eventos() if _GRUPO_DO_EVENTO.get(e.evento) == "variante"
        }
        return {x: e for x, e in ultimos.items() if e.evento == "nenhuma_variante"}

    def variante_de(self, exemplo: str | ExemploElemento) -> str | None:
        """A variante que vale para o exemplo: a dos eventos; senão a do marcador."""
        id_ = exemplo if isinstance(exemplo, str) else exemplo.id
        dada = self.variantes().get(id_)
        if dada is not None:
            return dada
        lido = self.exemplo(id_) if isinstance(exemplo, str) else exemplo
        return lido.variante if lido is not None else None

    def exemplo(self, id_: str) -> ExemploElemento | None:
        caminho = self.caminho(id_)
        if not self.arquivos.existe(caminho):
            return None
        return self.arquivos.ler_json(caminho, ExemploElemento)

    @functools.cached_property
    def normas(self) -> citacoes.Normas:
        return citacoes.normas(self.arquivos)

    def eventos(self) -> list[EventoExemplo]:
        return self.arquivos.ler_linhas(EVENTOS, EventoExemplo)

    def gravar_exemplo(self, exemplo: ExemploElemento) -> bool:
        """Grava uma vez; se já existe, não grava de novo (retomada). Brief 047: com norma
        fora da lista, não grava; brief 056: salvo o texto do responsável."""
        if exemplo.origem is None:  # brief 043, G5
            raise ErroArquivo(
                f"{exemplo.id}: exemplo novo sem origem (ia_forte, ia_local ou pessoa)"
            )
        caminho = self.caminho(exemplo.id)
        if self.arquivos.existe(caminho):
            return False
        fora = self.normas.bloqueadas(exemplo.texto)
        if fora and exemplo.origem != "pessoa":
            raise NormaForaDaLista(f"{exemplo.id}: {nao_gravei(fora[0])}")
        self.arquivos.gravar_json(caminho, exemplo)
        return True

    def registrar(self, evento: EventoExemplo) -> bool:
        """Acrescenta o evento, salvo se repetido (a retomada não grava de novo)."""
        if self._repetido(evento):
            return False
        self.arquivos.acrescentar_linha(EVENTOS, evento)
        return True

    def _repetido(self, evento: EventoExemplo) -> bool:
        """Igual (fora o horário) a um já gravado. Brief 041: o evento que muda o estado
        do trecho, só se for igual ao último do grupo dele para a mesma petição."""
        chave = _chave(evento)
        grupo = _GRUPO_DO_EVENTO.get(evento.evento)
        if grupo is None:
            return any(_chave(e) == chave for e in self.eventos())
        do_grupo = [
            e
            for e in self.eventos()
            if e.exemplo == evento.exemplo and _GRUPO_DO_EVENTO.get(e.evento) == grupo
        ]
        da_peticao = [e for e in do_grupo if (e.rodada, e.caso) == (evento.rodada, evento.caso)]
        if not da_peticao or _chave(da_peticao[-1]) != chave:
            return False
        # A variante e o elemento valem para o trecho, em todas as petições: se outra
        # petição mudou o valor depois, o evento não é repetido.
        return grupo == DECISAO or do_grupo[-1].item == evento.item

    def ultimas_decisoes(self) -> dict[tuple[str, str, str], EventoExemplo]:
        """Brief 041: (trecho, rodada, petição) → a última decisão aplicada."""
        return {
            (e.exemplo, e.rodada, e.caso): e
            for e in self.eventos()
            if _GRUPO_DO_EVENTO.get(e.evento) == DECISAO
        }

    def historicos(self) -> dict[str, Historico]:
        """O histórico de cada exemplo. Brief 041: de cada petição vale a última decisão
        do responsável; na divergência entre petições, a reprovação tira o trecho.

        Brief 043 (T1): o trecho aprovado pelo responsável só sai por troca quando nenhuma
        petição aprovada o usa mais. A regra é da leitura: os eventos não mudam, e ela
        vale também para as trocas já feitas."""
        contagem: dict[str, dict[str, int]] = {}
        violados: set[str] = set()
        ultimas: dict[str, set[str]] = {}
        so_desta: dict[str, bool] = {}  # brief 059
        for (exemplo, _, _), ultima in self.ultimas_decisoes().items():
            ultimas.setdefault(exemplo, set()).add(ultima.evento)
            if ultima.evento == "aprovado_pelo_responsavel":
                so_desta[exemplo] = so_desta.get(exemplo, True) and ultima.so_esta_peticao
        for e in self.eventos():
            por_evento = contagem.setdefault(e.exemplo, {})
            por_evento[e.evento] = por_evento.get(e.evento, 0) + 1
            if e.evento == "erro_apontado" and _ID_CORRECAO.match(e.item or ""):
                violados.add(e.exemplo)
        aprovados = {
            exemplo
            for exemplo, eventos in ultimas.items()
            if "aprovado_pelo_responsavel" in eventos
            and "reprovado_pelo_responsavel" not in eventos
        }
        trocados = {x for x, c in contagem.items() if c.get("atualizado_por_correcao", 0) > 0}
        if trocados & aprovados:
            from fabrica import atualizacao  # aqui: aquele módulo importa este

            trocados -= aprovados & atualizacao.em_uso(self.arquivos, self)
        return {
            exemplo: Historico(
                usos_aceitos=c.get("usado", 0) + c.get("adaptado", 0),
                recusas=c.get("recusado", 0),
                erros_apontados=c.get("erro_apontado", 0),
                reprovado="reprovado_pelo_responsavel" in ultimas.get(exemplo, ()),
                aprovado=exemplo in aprovados,
                violou_correcao=exemplo in violados,
                substituido=exemplo in trocados,
                fora_da_formula=c.get("fora_da_formula", 0) > 0,
                so_desta_peticao=so_desta.get(exemplo, False),
            )
            for exemplo, c in contagem.items()
        }

    def historico(self, id_: str) -> Historico:
        return self.historicos().get(id_, Historico(0, 0, 0, False))

    def escolher(
        self,
        tipo: str,
        materia: str,
        mapa_tipo: MapaTipo,
        numeros: ConfigBanco,
        variantes_pedidas: Mapping[str, str] | None = None,
    ) -> dict[str, list[ExemploElemento]]:
        """Até `oferecidos_por_codigo` exemplos por código da união dos blocos do tipo (sem
        `sem_codigo`).

        Brief 035: o aprovado pelo responsável vem antes de todos os outros. Brief 038:
        do código com variante pedida, só exemplos da mesma variante. Brief 047: o que traz
        norma fora da lista não é oferecido.
        """
        historicos = self.historicos()
        vazio = Historico(0, 0, 0, False)
        exemplos = self.exemplos()
        atribuidos = self.atribuicoes()  # brief 037
        pedidas = variantes_pedidas or {}
        dadas = self.variantes()
        escolhidos: dict[str, list[ExemploElemento]] = {}
        for codigo in codigos_dos_blocos(mapa_tipo):
            candidatos = [
                e
                for e in exemplos
                if e.tipo == tipo
                and atribuidos.get(e.id, e.codigo) == codigo
                and historicos.get(e.id, vazio).oferecido(numeros.erros_para_sair)
                and (codigo not in pedidas or dadas.get(e.id, e.variante) == pedidas[codigo])
                and not self.normas.bloqueadas(e.texto)
            ]
            candidatos.sort(
                key=lambda e: (
                    not historicos.get(e.id, vazio).aprovado,
                    e.materia != materia,
                    -historicos.get(e.id, vazio).usos_aceitos,
                    historicos.get(e.id, vazio).erros_apontados,
                    e.id,
                )
            )
            if candidatos:
                escolhidos[codigo] = candidatos[: numeros.oferecidos_por_codigo]
        return escolhidos


def banco_em_markdown(
    escolhidos: Mapping[str, Sequence[ExemploElemento]],
    banco: Banco,
    catalogo: CatalogoElementos,
) -> str:
    """Os exemplos oferecidos, para a parte `conteudo` do pedido de redação."""
    linhas = ["## Exemplos do banco", ""]
    com_exemplo = {c: lista for c, lista in escolhidos.items() if lista}
    if not com_exemplo:
        return "\n".join([*linhas, "Nenhum exemplo aprovado ainda para este tipo.", ""])
    nomes = {e.codigo: e.nome for e in catalogo.elementos}
    historicos = banco.historicos()
    vazio = Historico(0, 0, 0, False)
    for codigo, lista in com_exemplo.items():
        linhas += [f"### {codigo} — {nomes.get(codigo, codigo)}", ""]
        for e in lista:
            h = historicos.get(e.id, vazio)
            variante = banco.variante_de(e)  # brief 038
            linhas += [
                f"#### {e.id}" + (f" — {MODELO_APROVADO}" if h.aprovado else ""),
                "",
                f"matéria: {e.materia}; tese: {e.tese}; usos aceitos: {h.usos_aceitos}; "
                f"erros apontados: {h.erros_apontados}"
                + (f"; variante: {variante}" if variante else ""),
                "",
                e.texto,
                "",
            ]
    return "\n".join(linhas)
