"""A página de correção para as petições da fábrica (brief 046).

As petições do ensaio (`eNN`) e da rodada (`rNN`) entram na mesma página e nos mesmos
formulários das petições-modelo (`bNN`), e o que o responsável valida nelas ensina a
fábrica: `congelar_validacoes` grava, ao abrir o ensaio ou a rodada, as correções e os
modelos aprovados que valem nela; a redação e a conferência por programa os leem daqui.

O texto da petição da fábrica nunca muda. `preparar` grava os formulários que faltam em
`peticoes_para_aprovar/<rodada>/`; `aplicar` leva os motivos e as versões corretas às
petições-modelo e ao banco e, quando a petição não tem mais nada a revisar, grava a
resposta do cartão em `saida/cartoes/`, uma vez só, no formato das perguntas do Terminal.
As decisões aplicadas ficam em `saida/correcoes/decisoes_da_fabrica.jsonl`, só acrescentado:
a aprovação de um trecho da fábrica não entra no banco de exemplos.
"""

from __future__ import annotations

import datetime
import itertools
import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Literal

from fabrica import (
    atualizacao,
    elementos,
    estruturas,
    guardrails,
    pendencia,
    propagacao,
    revisao,
    revisao_trechos,
)
from fabrica.comum import normalizacao as norm
from fabrica.comum.arquivos import RODADAS, Arquivos, ErroArquivo
from fabrica.comum.congelamento import Congelamento
from fabrica.comum.formatos import (
    Amostras,
    AplicacaoRevisao,
    AtualizacaoTrecho,
    Correcao,
    Divergencia,
    EstruturaMontada,
    EventoExemplo,
    ExemploElemento,
    Ficha,
    FichaEscolha,
    FichaQualquer,
    MapaTipo,
    OrigemVersao,
    RespostaAmostra,
    RespostasCartao,
    ResultadoProgramas,
    Rodadas,
    TipoCartao,
    ValidacoesRodada,
    ValidacoesTipo,
)
from fabrica.conferencia import citacao_completa, citacoes
from fabrica.estado import RefPeca, Servicos

__all__ = [
    "aplicar",
    "assinatura",
    "congelar_validacoes",
    "estimar",
    "normas_da_rodada",
    "novidades_da_rodada",
    "preparar",
    "rodada_inicial",
    "validacoes_em_markdown",
    "violacoes_da_peticao",
]

TIPOS_NO_PEDIDO = ("orientacao_ao_redator", "pergunta_ao_conferente")
MODELOS_APROVADOS = "## Modelos aprovados pelo revisor"


# ---------------------------------------------------------------------------
# As validações do responsável que valem numa rodada
# ---------------------------------------------------------------------------


def caminho_validacoes(rodada: str) -> str:
    return f"saida/preparacao/{rodada}_validacoes.json"


def _modelos(tipo: str, mapa_tipo: MapaTipo, servicos: Servicos) -> dict[str, list[str]]:
    """Elemento do tipo → os exemplos aprovados pelo responsável, na ordem do banco."""
    banco = elementos.Banco(servicos.arquivos)
    historicos = banco.historicos()
    limite = servicos.config.geral.banco.erros_para_sair
    aprovados = [
        e
        for e in revisao_trechos._aprovados_pelo_responsavel(banco)
        if e.tipo == tipo
        and historicos[e.id].oferecido(limite)
        and not banco.normas.bloqueadas(e.texto)  # brief 047
    ]
    aprovados.sort(
        key=lambda e: (-historicos[e.id].usos_aceitos, historicos[e.id].erros_apontados, e.id)
    )
    por_elemento = {
        codigo: [e.id for e in aprovados if e.codigo == codigo]
        for codigo in elementos.codigos_dos_blocos(mapa_tipo)
    }
    return {codigo: ids for codigo, ids in por_elemento.items() if ids}


def congelar_validacoes(rodada: str, tipos: Sequence[str], servicos: Servicos) -> None:
    """Grava, ao abrir o ensaio ou a rodada, o que vai valer nela, por tipo de peça. Brief
    059: das regras, só as que o responsável aprovou, com o texto aprovado."""
    arquivos = servicos.arquivos
    mapa = elementos.ler_mapa(arquivos)
    correcoes = guardrails.guardrails_vigentes(arquivos)
    lista = []
    for tipo in tipos:
        mapa_tipo = elementos.mapa_do_tipo(mapa, tipo)
        lista.append(
            ValidacoesTipo(
                tipo=tipo,  # type: ignore[arg-type]
                correcoes=[
                    c.id for c in correcoes if revisao_trechos._vale_para(c, tipo, mapa_tipo)
                ],
                modelos=_modelos(tipo, mapa_tipo, servicos),
            )
        )
    arquivos.gravar_json(
        caminho_validacoes(rodada),
        ValidacoesRodada(
            rodada=rodada,
            tipos=lista,
            quando=servicos.relogio(),
            normas=list(citacoes.normas(arquivos).do_responsavel),
            guardrails=correcoes,
            citacao_completa=True,
        ),
    )


def completador_da_rodada(rodada: str, arquivos: Arquivos) -> citacao_completa.Completador | None:
    """Brief 061: None na rodada aberta antes da regra das citações, que não muda."""
    caminho = caminho_validacoes(rodada)
    if not arquivos.existe(caminho):
        return None
    vale = arquivos.ler_json(caminho, ValidacoesRodada).citacao_completa
    return citacao_completa.ler(arquivos) if vale else None


def normas_da_rodada(rodada: str, arquivos: Arquivos) -> citacoes.Normas:
    """Brief 056: a tabela e as normas do responsável que valiam quando a rodada foi aberta."""
    caminho = caminho_validacoes(rodada)
    if not arquivos.existe(caminho):
        return citacoes.normas(arquivos, ())
    return citacoes.normas(arquivos, arquivos.ler_json(caminho, ValidacoesRodada).normas)


def _da_rodada(peca: RefPeca, arquivos: Arquivos) -> ValidacoesTipo | None:
    """None: rodada aberta antes do brief 046, que segue sem validações."""
    caminho = caminho_validacoes(peca.rodada)
    if not arquivos.existe(caminho):
        return None
    lida = arquivos.ler_json(caminho, ValidacoesRodada)
    return next((t for t in lida.tipos if t.tipo == peca.tipo), None)


def _correcoes(peca: RefPeca, valem: ValidacoesTipo, arquivos: Arquivos) -> list[Correcao]:
    """Com o texto que valia na abertura; na rodada aberta antes do brief 059, o original."""
    congeladas = arquivos.ler_json(caminho_validacoes(peca.rodada), ValidacoesRodada).guardrails
    ids = set(valem.correcoes)
    todas = congeladas if congeladas is not None else revisao_trechos.ler_correcoes(arquivos)
    return [c for c in todas if c.id in ids]


def validacoes_em_markdown(peca: RefPeca, ficha: FichaQualquer, servicos: Servicos) -> str:
    """As correções e os modelos, para depois da estrutura no pedido de redação; vazio
    quando não há nada validado para o tipo."""
    arquivos = servicos.arquivos
    valem = _da_rodada(peca, arquivos)
    if valem is None:
        return ""
    secoes: list[str] = []
    correcoes = [
        c for c in _correcoes(peca, valem, arquivos) if c.classificada.tipo in TIPOS_NO_PEDIDO
    ]
    if correcoes:
        secoes.append(revisao_trechos.orientacoes_em_markdown(correcoes))
    banco = elementos.Banco(arquivos)
    normas = normas_da_rodada(peca.rodada, arquivos)
    linhas: list[str] = []
    nomes = {e.codigo: e.nome for e in elementos.ler_catalogo_gravado(arquivos).elementos}
    for codigo, ids in valem.modelos.items():
        lidos = [
            e
            for id_ in ids
            if (e := banco.exemplo(id_)) is not None and not normas.bloqueadas(e.texto)
        ]
        # A ordem do banco: primeiro os da mesma matéria da ficha.
        lidos.sort(key=lambda e: e.materia != ficha.casa_matriz.materia)
        if lidos:
            linhas += [f"### {codigo} — {nomes.get(codigo, codigo)}", "", lidos[0].texto, ""]
    if linhas:
        secoes.append("\n".join([MODELOS_APROVADOS, "", *linhas]))
    return "".join(f"\n{s}" for s in secoes)


# ---------------------------------------------------------------------------
# Os blocos da petição da fábrica
# ---------------------------------------------------------------------------


def _nome_do_bloco(titulo: str, montada: EstruturaMontada) -> str:
    """O nome do bloco na estrutura do tipo; vazio se o título não é de nenhum."""
    return next(
        (b.nome for b in montada.blocos if norm.comparavel(b.titulo) == norm.comparavel(titulo)),
        "",
    )


def codigo_do_bloco(titulo: str, montada: EstruturaMontada, mapa_tipo: MapaTipo) -> str:
    """O primeiro código do bloco no mapa dos tipos; sem código, `sem_codigo`."""
    return _codigo(_nome_do_bloco(titulo, montada), mapa_tipo)


def _codigo(nome: str, mapa_tipo: MapaTipo) -> str:
    codigos = mapa_tipo.blocos.get(nome, [])
    return next((c for c in codigos if c != elementos.SEM_CODIGO), elementos.SEM_CODIGO)


def _marcada(rascunho: str, montada: EstruturaMontada, mapa_tipo: MapaTipo) -> str:
    """A petição com o marcador do elemento sob cada título, só em memória."""
    from fabrica.conferencia import regras  # aqui: aquele módulo usa este

    linhas = []
    for linha in rascunho.splitlines():
        linhas.append(linha)
        for titulo in regras.titulos(linha):
            codigo = codigo_do_bloco(titulo, montada, mapa_tipo)
            linhas += ["", f"<!-- elemento: {codigo} -->"]
    return "\n".join(linhas) + "\n"


def violacoes_da_peticao(
    peca: RefPeca, rascunho: str, montada: EstruturaMontada, arquivos: Arquivos
) -> list[Divergencia]:
    """As regras do programa que valem na rodada, aplicadas a cada bloco pelo elemento."""
    valem = _da_rodada(peca, arquivos)
    if valem is None or not valem.correcoes:
        return []
    mapa_tipo = elementos.mapa_do_tipo(elementos.ler_mapa(arquivos), peca.tipo)
    marcada = _marcada(rascunho, montada, mapa_tipo)
    correcoes = _correcoes(peca, valem, arquivos)
    achadas = revisao_trechos.violacoes(marcada, peca.tipo, mapa_tipo, correcoes)
    return [
        Divergencia(
            regra=f"correção do revisor {c.id}", extraido=achado, ficha=c.classificada.texto
        )
        for c, achado in achadas
    ]


# ---------------------------------------------------------------------------
# As petições da fábrica na página
# ---------------------------------------------------------------------------

RODADA = re.compile(r"^[er]\d{2}$")
_PETICAO = re.compile(
    r"^(?P<rodada>[er]\d{2})_(?P<tipo>[a-z_]+)_(?P<numero>\d{3})(?P<resto>_\w+)?$"
)
_TRECHO = re.compile(r"^(?P<peca>[er]\d{2}_[a-z_]+_\d{3})_v(?P<versao>\d)_(?P<nome>.+)$")
_VERSAO = re.compile(r"^_v(\d)$")
_FORMULARIO = "_revisao.md"
_CAMPO = re.compile(r"^(Decisão:|Só esta petição:|Motivo:|Versão correta:|### Trecho )")
DECISOES = "saida/correcoes/decisoes_da_fabrica.jsonl"
RESPONDIDA = "esta petição já foi respondida; a resposta não muda"
JA_RESPONDIDA = "Petição já respondida"
NAO_SE_APLICA = "Não se aplica: o erro não existe"
ANTES_DOS_BLOCOS = "Antes dos blocos"

FORMATO, DADO_REAL, CASO, CITACOES = (
    "cartao-formato",
    "cartao-dado-real",
    "cartao-caso",
    "cartao-citacoes",
)
EXISTE, GABARITO = "existe", "gabarito"
NOMES_DOS_CARTOES = {
    FORMATO: "Formato da petição",
    DADO_REAL: "Dado que pareça real",
    CASO: "Caso fictício",
    CITACOES: "Citações",
}
CARTOES_GERAIS: dict[TipoCartao, tuple[str, ...]] = {
    "ensaio": (FORMATO, DADO_REAL),
    "revisao": (DADO_REAL, CASO, CITACOES),
    "leitura_publicacao": (DADO_REAL,),
}
CARTOES_DAS_AMOSTRAS: dict[TipoCartao, dict[str, str]] = {
    "amostra_copias": {EXISTE: "O erro existe?", GABARITO: "É o erro do gabarito?"},
    "amostra_descartadas": {EXISTE: "O erro pedido existe?"},
}
_ROTULOS: dict[TipoCartao, str] = {
    "leitura_publicacao": "Leitura de publicação — ",
    "amostra_copias": "Amostra de cópias com erro — ",
    "amostra_descartadas": "Amostra das cópias descartadas — ",
}

Especie = Literal["modelo", "bloco", "geral", "amostra"]


@dataclass(frozen=True)
class Peticao:
    """Um item da lista à esquerda da página."""

    id: str  # o da petição, o da versão (leitura de publicação) ou o da cópia (amostra)
    cartao: TipoCartao
    ref: RefPeca  # a peça, na versão mostrada
    id_cartao: str  # o do arquivo de resposta


def da_fabrica(rodada: str) -> bool:
    return RODADA.match(rodada) is not None


def rodada_do_pedido(rodada: str) -> str:
    """Com que rodada o pedido da revisão é registrado. O da petição da fábrica tem nome
    próprio: não entra no custo por peça nem nas respostas fora do formato do ensaio."""
    return f"revisao_{rodada}" if da_fabrica(rodada) else rodada


def tipo_da_peticao(caso: str) -> str:
    achado = _PETICAO.match(caso)
    return achado["tipo"] if achado else ""


def especie_do_trecho(trecho: str) -> Especie:
    achado = _TRECHO.match(trecho)
    if achado:
        return "geral" if achado["nome"] in NOMES_DOS_CARTOES else "bloco"
    return "amostra" if re.match(r"^[er]\d{2}_", trecho) else "modelo"


def cartao_do_trecho(trecho: str) -> str:
    """O nome do cartão geral ou de amostra; vazio se o trecho é um bloco."""
    if especie_do_trecho(trecho) not in ("geral", "amostra"):
        return ""
    return trecho.rsplit("_", 1)[1]


def codigo_do_trecho(trecho: str, arquivos: Arquivos) -> str:
    """O elemento do trecho da fábrica, pelo bloco dele; vazio se o trecho não é dela."""
    especie = especie_do_trecho(trecho)
    if especie == "modelo":
        return ""
    achado = _TRECHO.match(trecho)
    if especie != "bloco" or achado is None:
        return elementos.SEM_CODIGO
    mapa_tipo = elementos.mapa_do_tipo(
        elementos.ler_mapa(arquivos), tipo_da_peticao(achado["peca"])
    )
    return _codigo(achado["nome"], mapa_tipo)


def _amostras(rodada: str, arquivos: Arquivos) -> Amostras | None:
    caminho = revisao.caminho_amostras(rodada)
    return arquivos.ler_json(caminho, Amostras) if arquivos.existe(caminho) else None


def _ultima_versao(peca: str, arquivos: Arquivos) -> int:
    """A da última tentativa com rascunho; a aprovada é sempre a última."""
    nomes = [
        c.rsplit("/", 1)[1].removesuffix(".md").removeprefix(peca)
        for c in arquivos.listar(revisao.RASCUNHOS, f"{peca}_v?.md")
    ]
    return max((int(m[1]) for n in nomes if (m := _VERSAO.match(n))), default=1)


def ler_peticao(caso: str, arquivos: Arquivos) -> Peticao:
    achado = _PETICAO.match(caso)
    if achado is None:
        raise revisao_trechos.ErroRevisao(f"{caso!r}: não é petição da fábrica")
    rodada, resto = achado["rodada"], achado["resto"] or ""
    ref = RefPeca(rodada, achado["tipo"], int(achado["numero"]))
    if not resto and rodada.startswith("e"):
        return Peticao(caso, "ensaio", ref.com_versao(_ultima_versao(caso, arquivos)), caso)
    if not resto:
        return Peticao(caso, "revisao", ref, caso)
    if versao := _VERSAO.match(resto):
        ref = ref.com_versao(int(versao[1]))
        return Peticao(caso, "leitura_publicacao", ref, f"{caso}_leitura_publicacao")
    amostras = _amostras(rodada, arquivos)
    if amostras is not None and caso in amostras.copias:
        return Peticao(caso, "amostra_copias", ref, f"{rodada}_amostra_copias")
    if amostras is not None and caso in amostras.descartadas:
        return Peticao(caso, "amostra_descartadas", ref, f"{rodada}_amostra_descartadas")
    raise revisao_trechos.ErroRevisao(f"{caso!r}: não está em nenhuma amostra da rodada {rodada}")


def _peticoes(rodada: str, servicos: Servicos) -> list[Peticao]:
    """As que já podem ser lidas. Do ensaio, só depois do veredito final da fábrica; da
    rodada, a primeira versão e, respondida ela, a leitura de publicação da refeita."""
    from fabrica import relatorios  # aqui: aquele módulo importa a esteira, que usa este

    arquivos = servicos.arquivos
    casos: list[str] = []
    for ref in revisao.pecas_conferidas(servicos, rodada):
        if rodada.startswith("r"):
            casos.append(ref.id)
            versao = revisao.leitura_de_publicacao(ref, servicos)
            casos += [ref.com_versao(versao).nome_versao] if versao is not None else []
        elif relatorios.encerrada(ref, servicos):
            casos.append(ref.id)
    amostras = _amostras(rodada, arquivos)
    if amostras is not None:
        casos += [*amostras.copias, *amostras.descartadas]
    return [ler_peticao(caso, arquivos) for caso in casos]


def respondida(peticao: Peticao, arquivos: Arquivos) -> bool:
    return arquivos.existe(revisao.caminho_respostas(peticao.id_cartao))


def _ficha(ref: RefPeca, arquivos: Arquivos) -> FichaQualquer:
    return arquivos.ler_json(f"saida/fichas/{ref.id}.json", Ficha).root


def ficha_da_peticao(caso: str, arquivos: Arquivos) -> FichaQualquer:
    return _ficha(ler_peticao(caso, arquivos).ref, arquivos)


def ficha_escolha(caso: str, arquivos: Arquivos) -> FichaEscolha:
    """A ficha da petição na forma que a página e a classificação usam; nunca é gravada."""
    peticao = ler_peticao(caso, arquivos)
    ficha = _ficha(peticao.ref, arquivos)
    return FichaEscolha(
        id=caso,
        tipo=peticao.ref.tipo,  # type: ignore[arg-type]
        rotulo=ficha.tipo,
        area="",
        materia=ficha.casa_matriz.materia,
        tese=ficha.casa_matriz.tese,
        rito=ficha.processo.rito,
        polo=ficha.casa_matriz.polo,
        situacao_de_fato="; ".join(f.descricao for f in ficha.fatos),
        quando_usar="",
        quando_nao_usar="",
        fatos_a_substituir=[],
        pedidos=[],
        versao_aprovada=peticao.ref.versao,
        rodada=peticao.ref.rodada,
        elementos=[],
        versao_catalogo=elementos.ler_catalogo_gravado(arquivos).versao,
    )


def rotulo_do_cartao(caso: str, arquivos: Arquivos) -> str:
    """O que vem antes do tipo da peça no nome da petição, na lista."""
    return _ROTULOS.get(ler_peticao(caso, arquivos).cartao, "")


def texto_da_peticao(caso: str, arquivos: Arquivos) -> str:
    ref = ler_peticao(caso, arquivos).ref
    return arquivos.ler_texto(f"{revisao.RASCUNHOS}/{ref.nome_versao}.md")


# ---------------------------------------------------------------------------
# Trechos e cartões
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class _Cartao:
    titulo: str
    bloco: revisao_trechos.Bloco


def _seguro(texto: str) -> str:
    """O texto sem linha que o formulário leria como campo ou como outro trecho."""
    linhas = texto.strip("\n").split("\n")
    return "\n".join(f" {li}" if _CAMPO.match(li) else li for li in linhas)


def _partes(rascunho: str) -> list[tuple[str, str]]:
    """(título, texto) de cada bloco `##`; o que vem antes do primeiro tem título vazio."""
    from fabrica.conferencia import regras  # aqui: aquele módulo usa este

    partes: list[tuple[str, list[str]]] = [("", [])]
    for linha in rascunho.split("\n"):
        if linha.strip() == regras.MARCA:
            continue
        titulos = regras.titulos(linha)
        if titulos:
            partes.append((titulos[0], []))
        else:
            partes[-1][1].append(linha)
    lidas = [(titulo, "\n".join(linhas).strip("\n")) for titulo, linhas in partes]
    return [(t, x) for t, x in lidas if t or x.strip()]


def linhas_dos_titulos(texto: str) -> list[tuple[int, str]]:
    """Brief 054: (número da linha, título) de cada bloco `##` da petição da fábrica."""
    from fabrica.conferencia import regras  # aqui: aquele módulo usa este

    return [
        (n, titulos[0])
        for n, linha in enumerate(texto.split("\n"))
        if (titulos := regras.titulos(linha))
    ]


def codigos_dos_titulos(titulos: Sequence[str], tipo: str, arquivos: Arquivos) -> list[str]:
    """Brief 054: o elemento de cada bloco, pelo título, como na página."""
    montada = arquivos.ler_json(f"{estruturas.PASTA}/{tipo}_estrutura.json", EstruturaMontada)
    mapa_tipo = elementos.mapa_do_tipo(elementos.ler_mapa(arquivos), tipo)
    return [codigo_do_bloco(titulo, montada, mapa_tipo) for titulo in titulos]


def _dos_blocos(peticao: Peticao, arquivos: Arquivos) -> list[_Cartao]:
    ref = peticao.ref
    montada = arquivos.ler_json(f"{estruturas.PASTA}/{ref.tipo}_estrutura.json", EstruturaMontada)
    mapa_tipo = elementos.mapa_do_tipo(elementos.ler_mapa(arquivos), ref.tipo)
    cartoes: list[_Cartao] = []
    usados: set[str] = set()
    for n, (titulo, texto) in enumerate(_partes(texto_da_peticao(peticao.id, arquivos)), start=1):
        nome = _nome_do_bloco(titulo, montada)
        if not nome or nome in usados:  # fora da estrutura do tipo, ou repetido
            nome = f"bloco-{n}"
        usados.add(nome)
        codigo = _codigo(nome, mapa_tipo)
        rotulo = titulo or ANTES_DOS_BLOCOS
        if codigo != elementos.SEM_CODIGO:
            rotulo += f" ({codigo})"
        id_ = f"{ref.nome_versao}_{nome}"
        cartoes.append(_Cartao(rotulo, revisao_trechos.Bloco(0, 0, id_, codigo, texto)))
    return cartoes


def _do_programa(ref: RefPeca, item: str, arquivos: Arquivos) -> list[str]:
    """O resultado de um item da conferência por programa, para o cartão."""
    caminho = f"{revisao.CONFERENCIAS}/{ref.nome_versao}_programas.json"
    if not arquivos.existe(caminho):
        return ["Sem resultado do programa nesta versão."]
    lidos = [r for r in arquivos.ler_json(caminho, ResultadoProgramas).itens if r.item == item]
    if not lidos:
        return ["Sem resultado do programa neste item."]
    linhas: list[str] = []
    for r in lidos:
        if r.resposta == "nao_passa":
            linhas.append(f"O programa achou: {r.trecho or 'ver abaixo'}")
            linhas += [f"- {d.regra}: {d.extraido} ({d.ficha})" for d in r.divergencias]
        else:
            linhas.append("O programa não achou nada de errado.")
    return linhas


def _texto_do_formato(ref: RefPeca, rascunho: str, arquivos: Arquivos) -> str:
    titulos = [titulo for titulo, _ in _partes(rascunho) if titulo]
    return "\n".join(
        [
            "Blocos presentes:",
            *([f"{n}. {titulo}" for n, titulo in enumerate(titulos, start=1)] or ["nenhum"]),
            "",
            "Conferência da estrutura:",
            *_do_programa(ref, "estrutura", arquivos),
        ]
    )


def texto_do_caso(peca: str, servicos: Servicos) -> str:
    """Os fatos, os valores e, nos embargos, a decisão com o defeito destacado."""
    from fabrica.erros_plantados import formatar_reais  # aqui: aquele módulo usa a esteira

    arquivos = servicos.arquivos
    ficha = _ficha(ler_peticao(peca, arquivos).ref, arquivos)
    linhas = ["Fatos:"]
    linhas += [f"- {f.data.strftime('%d/%m/%Y')}: {f.descricao}" for f in ficha.fatos]
    linhas += ["", "Valores:"]
    linhas += [f"- {v.descricao}: {formatar_reais(v.centavos)}" for v in ficha.valores] or [
        "- nenhum"
    ]
    return "\n".join([*linhas, "", *revisao._secao_decisao(ficha)]).rstrip("\n")


def _dos_cartoes_gerais(peticao: Peticao, servicos: Servicos) -> list[_Cartao]:
    ref, arquivos = peticao.ref, servicos.arquivos

    def texto(cartao: str) -> str:
        if cartao == FORMATO:
            return _texto_do_formato(ref, texto_da_peticao(peticao.id, arquivos), arquivos)
        if cartao == DADO_REAL:
            return "\n".join(_do_programa(ref, "dado_real", arquivos))
        if cartao == CASO:
            return texto_do_caso(ref.id, servicos)
        return "\n".join(revisao._secao_citacoes(ref, servicos))

    return [
        _Cartao(
            NOMES_DOS_CARTOES[c],
            revisao_trechos.Bloco(0, 0, f"{ref.nome_versao}_{c}", elementos.SEM_CODIGO, texto(c)),
        )
        for c in CARTOES_GERAIS[peticao.cartao]
    ]


def _das_amostras(peticao: Peticao, servicos: Servicos) -> list[_Cartao]:
    secao = (
        revisao.secao_da_copia
        if peticao.cartao == "amostra_copias"
        else revisao.secao_da_descartada
    )
    texto = "\n".join(secao(peticao.id, servicos))
    return [
        _Cartao(
            nome,
            revisao_trechos.Bloco(0, 0, f"{peticao.id}_{chave}", elementos.SEM_CODIGO, texto),
        )
        for chave, nome in CARTOES_DAS_AMOSTRAS[peticao.cartao].items()
    ]


def _cartoes(peticao: Peticao, servicos: Servicos) -> list[_Cartao]:
    if peticao.cartao in CARTOES_DAS_AMOSTRAS:
        lista = _das_amostras(peticao, servicos)
    else:
        lista = _dos_blocos(peticao, servicos.arquivos) + _dos_cartoes_gerais(peticao, servicos)
    return [
        replace(c, bloco=replace(c.bloco, numero=n, total=len(lista), texto=_seguro(c.bloco.texto)))
        for n, c in enumerate(lista, start=1)
    ]


# ---------------------------------------------------------------------------
# Formulários
# ---------------------------------------------------------------------------


def peticao_do_formulario(nome: str) -> str:
    return nome.removesuffix(_FORMULARIO)


def formularios(arquivos: Arquivos, rodada: str) -> list[Path]:
    pasta = revisao_trechos.pasta_de_aprovacao(arquivos, rodada)
    if not pasta.is_dir():
        return []
    return [
        c
        for c in sorted(pasta.glob(f"*{_FORMULARIO}"))
        if _PETICAO.match(c.name[: -len(_FORMULARIO)])
    ]


def _caminho_do_formulario(peticao: Peticao, arquivos: Arquivos) -> Path:
    pasta = revisao_trechos.pasta_de_aprovacao(arquivos, peticao.ref.rodada)
    return pasta / revisao_trechos.nome_do_formulario(peticao.id)


def _rodadas(arquivos: Arquivos) -> list[str]:
    nomes = {c.rsplit("/", 1)[1][:3] for c in arquivos.listar(revisao.CONFERENCIAS, "*_v1.json")}
    return sorted(n for n in nomes if da_fabrica(n))


def ensaios_antigos(rodadas: Sequence[str], servicos: Servicos) -> set[str]:
    """Brief 054: os ensaios feitos com arquivos que já mudaram. As petições deles mostram
    a fábrica de antes, e as correções não chegam a elas."""
    arquivos = servicos.arquivos
    ensaios = {r for r in rodadas if r.startswith("e")}
    if not ensaios or not arquivos.existe(RODADAS):
        return set()
    try:
        agora = Congelamento(arquivos, servicos.registro, servicos.relogio).impressoes()
    except ErroArquivo:  # sem o git não dá para saber: o ensaio continua na página
        return set()
    gravadas = arquivos.ler_json(RODADAS, Rodadas).rodadas
    return {r.id for r in gravadas if r.id in ensaios and r.impressoes != agora}


def preparar(servicos: Servicos) -> int:
    """Grava o formulário de cada petição que falta, de todas as rodadas da fábrica, e
    devolve quantos. O que existe nunca é regravado."""
    arquivos = servicos.arquivos
    catalogo = None
    novos = 0
    for rodada in _rodadas(arquivos):
        for peticao in _peticoes(rodada, servicos):
            caminho = _caminho_do_formulario(peticao, arquivos)
            if caminho.exists():
                continue
            catalogo = catalogo or elementos.ler_catalogo_gravado(arquivos)
            cartoes = _cartoes(peticao, servicos)
            texto = revisao_trechos.formulario(
                ficha_escolha(peticao.id, arquivos),
                [c.bloco for c in cartoes],
                catalogo,
                titulos={c.bloco.trecho: c.titulo for c in cartoes},
            )
            novos += revisao_trechos._gravar(caminho, texto)
    return novos


def rodada_inicial(servicos: Servicos) -> str | None:
    """A rodada mais recente com algo a revisar; sem nenhuma, a mais recente. A ordem é a
    da primeira chamada de cada rodada à API ou ao modelo local."""
    preparar(servicos)
    arquivos = servicos.arquivos
    raiz = arquivos.raiz / revisao_trechos.PASTA_APROVACAO
    rodadas = [
        p.name
        for p in (raiz.iterdir() if raiz.is_dir() else [])
        if (da_fabrica(p.name) and formularios(arquivos, p.name))
        or (revisao_trechos.RODADA.match(p.name) and any(p.glob("B[0-9][0-9]*_revisao.md")))
    ]
    antigos = ensaios_antigos(rodadas, servicos)  # brief 054: fora da página
    rodadas = [r for r in rodadas if r not in antigos]
    comecos: dict[str, datetime.datetime] = {}
    for c in servicos.registro.chamadas():
        comecos.setdefault(c.rodada, c.momento)
    antiga = datetime.datetime.min.replace(tzinfo=datetime.UTC)
    rodadas.sort(key=lambda r: (comecos.get(r, antiga), "ber".index(r[0]), r), reverse=True)
    com_algo = {r for (r, _, _), s in pendencia.situacoes(arquivos).items() if s.pendente}
    return next((r for r in rodadas if r in com_algo), rodadas[0] if rodadas else None)


def conferir_peticao(rodada: str, caso: str, arquivos: Arquivos) -> None:
    """Antes de gravar uma decisão: a petição é da rodada e ainda não foi respondida."""
    peticao = ler_peticao(caso, arquivos)
    if peticao.ref.rodada != rodada:
        raise revisao_trechos.ErroRevisao(f"{caso}: não é da rodada {rodada}")
    if respondida(peticao, arquivos):
        raise revisao_trechos.ErroRevisao(RESPONDIDA)


def dispensados(
    caso: str, lidos: Sequence[revisao_trechos.BlocoLido], arquivos: Arquivos
) -> dict[str, str]:
    """Trecho → por que ele não é mais perguntado."""
    peticao = ler_peticao(caso, arquivos)
    if respondida(peticao, arquivos):
        return {b.trecho: JA_RESPONDIDA for b in lidos}
    if peticao.cartao == "amostra_copias":
        existe = next((b for b in lidos if cartao_do_trecho(b.trecho) == EXISTE), None)
        if existe is not None and existe.decisao == "reprovo":
            return {f"{caso}_{GABARITO}": NAO_SE_APLICA}
    return {}


# ---------------------------------------------------------------------------
# Decisões
# ---------------------------------------------------------------------------

_EVENTO: dict[revisao_trechos.Decisao | None, str] = {
    "aprovo": "aprovado_pelo_responsavel",
    "reprovo": "reprovado_pelo_responsavel",
    None: "decisao_desfeita",
}


def _decisoes(arquivos: Arquivos) -> list[EventoExemplo]:
    return arquivos.ler_linhas(DECISOES, EventoExemplo)


def _ultimas(arquivos: Arquivos) -> dict[str, EventoExemplo]:
    """Trecho → a última decisão aplicada."""
    return {e.exemplo: e for e in _decisoes(arquivos)}


def _aplicada(ultima: EventoExemplo | None) -> revisao_trechos.Decisao | None:
    return revisao_trechos._DECISAO_DO_EVENTO.get(ultima.evento) if ultima is not None else None


def _registrar(
    caso: str,
    d: revisao_trechos.DecisaoLida,
    servicos: Servicos,
    correcao: str | None = None,
    exemplo: str | None = None,
) -> None:
    servicos.arquivos.acrescentar_linha(
        DECISOES,
        EventoExemplo.model_validate(
            {
                "exemplo": d.trecho,
                "evento": _EVENTO[d.decisao],
                "rodada": caso[:3],
                "caso": caso,
                "versao": None,
                "motivo": d.motivo if d.decisao == "reprovo" else "",
                "novo_exemplo": exemplo,
                "item": correcao,
                "quando": servicos.relogio(),
                "so_esta_peticao": d.fica_na_peticao,
                "versao_escrita": d.versao if d.fica_na_peticao else "",
            }
        ),
    )


def _texto_mudou(d: revisao_trechos.DecisaoLida, ultima: EventoExemplo, arquivos: Arquivos) -> bool:
    """O motivo ou a versão correta escritos não são os da reprovação aplicada."""
    if d.motivo != ultima.motivo:
        return True
    if codigo_do_trecho(d.trecho, arquivos) == elementos.SEM_CODIGO:
        return False  # a versão correta fica só no formulário
    if ultima.so_esta_peticao:
        return d.versao != ultima.versao_escrita
    gravado = (
        elementos.Banco(arquivos).exemplo(ultima.novo_exemplo) if ultima.novo_exemplo else None
    )
    return d.versao != (gravado.texto if gravado is not None else "")


def novidades_da_rodada(rodada: str, arquivos: Arquivos) -> revisao_trechos.Novidades:
    """As decisões ainda não aplicadas das petições sem resposta (como `revisao_trechos`)."""
    conferir_rodada(rodada)
    caminhos = formularios(arquivos, rodada)
    if not caminhos:
        raise revisao_trechos.ErroRevisao(f"a rodada {rodada} não tem petição para revisar")
    erros: list[str] = []
    novas: list[tuple[str, revisao_trechos.DecisaoLida]] = []
    avisos: list[str] = []
    ultimas = _ultimas(arquivos)
    for caminho in caminhos:
        caso = peticao_do_formulario(caminho.name)
        if respondida(ler_peticao(caso, arquivos), arquivos):
            continue
        lidas, achados = revisao_trechos.ler_formulario(
            caminho.read_text(encoding="utf-8"), caminho.name
        )
        erros += achados
        for d in lidas:
            ultima = ultimas.get(d.trecho)
            if d.decisao != _aplicada(ultima):
                novas.append((caso, d))
            elif d.decisao == "reprovo" and ultima and _texto_mudou(d, ultima, arquivos):
                if especie_do_trecho(d.trecho) != "bloco":  # só a resposta o usa
                    novas.append((caso, d))
                    continue
                avisos.append(
                    f"{caso}, trecho {d.numero} (`{d.trecho}`): o motivo ou a versão correta "
                    "mudou depois de a reprovação ser aplicada, e o texto novo não foi "
                    "aplicado; ele continua no formulário"
                )
    if erros:
        raise revisao_trechos.ErroRevisao(
            "formulário com erro, nada foi aplicado:\n" + "\n".join(erros)
        )
    return revisao_trechos.Novidades(novas, avisos)


def conferir_rodada(rodada: str) -> None:
    if not da_fabrica(rodada):
        raise revisao_trechos.ErroRevisao(
            f"rodada {rodada!r}: começa com e ou r e tem dois dígitos (e01, r01...)"
        )


# ---------------------------------------------------------------------------
# Estimativa
# ---------------------------------------------------------------------------


def _reprovado(caso: str, trecho: str, servicos: Servicos) -> ExemploElemento:
    """O bloco reprovado na forma do banco, para a classificação; não é gravado."""
    arquivos = servicos.arquivos
    peticao, ficha = ler_peticao(caso, arquivos), ficha_escolha(caso, arquivos)
    achado = next((c for c in _dos_blocos(peticao, arquivos) if c.bloco.trecho == trecho), None)
    if achado is None:
        raise revisao_trechos.ErroRevisao(f"{caso}: o trecho {trecho} não está na petição")
    return ExemploElemento(
        id=trecho,
        codigo=achado.bloco.codigo,
        tipo=ficha.tipo,
        materia=ficha.materia,
        tese=ficha.tese,
        polo=ficha.polo,
        bloco_titulo=achado.titulo.removesuffix(f" ({achado.bloco.codigo})"),
        texto=achado.bloco.texto,
        rodada=ficha.rodada,
        caso=caso,
        versao_aprovada=ficha.versao_aprovada,
        pai=None,
        versao_catalogo=ficha.versao_catalogo,
        criado_em=servicos.relogio(),
    )


def _vai_ao_banco(d: revisao_trechos.DecisaoLida, codigo: str) -> bool:
    """Brief 059: a que fica só na petição não vira modelo."""
    return bool(d.versao) and codigo != elementos.SEM_CODIGO and not d.fica_na_peticao


def _a_estimar(
    novas: Sequence[tuple[str, revisao_trechos.DecisaoLida]], servicos: Servicos
) -> list[revisao_trechos.AEstimar]:
    """Brief 054: as reprovações de bloco; a dos cartões gerais não vira correção."""
    lista = []
    for caso, d in novas:
        if d.decisao != "reprovo" or especie_do_trecho(d.trecho) != "bloco":
            continue
        reprovado = _reprovado(caso, d.trecho, servicos)
        versao = d.versao if _vai_ao_banco(d, reprovado.codigo) else ""
        if d.motivo or versao:
            lista.append(revisao_trechos.AEstimar(caso, d, reprovado, versao))
    return lista


def _aprovados(servicos: Servicos) -> list[ExemploElemento]:
    return revisao_trechos._aprovados_pelo_responsavel(elementos.Banco(servicos.arquivos))


def classificar_rodada(
    rodada: str,
    servicos: Servicos,
    avisar: Callable[[str], None] = lambda linha: None,
    controle: propagacao.Controle | None = None,
) -> None:
    lista = _a_estimar(novidades_da_rodada(rodada, servicos.arquivos).decisoes, servicos)
    revisao_trechos.classificar(rodada, servicos, lista, _aprovados(servicos), avisar, controle)


def estimar(
    rodada: str, servicos: Servicos, novidades: revisao_trechos.Novidades | None = None
) -> revisao_trechos.Estimativa:
    """A estimativa de `revisao_trechos.estimar`, para as decisões da rodada da fábrica."""
    if novidades is None:
        novidades = novidades_da_rodada(rodada, servicos.arquivos)
    lista = _a_estimar(novidades.decisoes, servicos)
    e = revisao_trechos.estimar_lista(rodada, servicos, novidades, lista, _aprovados(servicos))
    faltam = _prontos(rodada, servicos)
    avisos = (f"{c}: sem nada a revisar; a resposta vai ser gravada" for c in faltam)
    return replace(e, avisos=(*e.avisos, *avisos), retomar=e.retomar or bool(faltam))


def assinatura(
    rodada: str, servicos: Servicos, novidades: revisao_trechos.Novidades | None = None
) -> str:
    """O que a aplicação faria agora. A página só aplica o que foi estimado."""
    if novidades is None:
        novidades = novidades_da_rodada(rodada, servicos.arquivos)
    return revisao_trechos.assinatura_das(rodada, servicos, novidades)


# ---------------------------------------------------------------------------
# Versão correta: exemplo do banco
# ---------------------------------------------------------------------------


def versoes_corretas(arquivos: Arquivos) -> list[OrigemVersao]:
    """As versões corretas escritas nas petições da fábrica que ainda valem, na forma das
    origens da atualização das petições-modelo. São lidas do banco: a petição da fábrica
    não ganha versão nova."""
    banco = elementos.Banco(arquivos)
    ultimas = banco.ultimas_decisoes()
    return [
        OrigemVersao(
            caso=e.caso,
            rodada=e.rodada,
            numero=2,
            origem="versao_correta",
            causa=e.id,
            parte=1,
            trecho_antigo=e.id,
            trecho_novo=e.id,
            texto_antigo="",
            texto_novo=e.texto,
            justificativa=atualizacao.VERSAO_CORRETA,
            avisos=[],
            data=e.criado_em,
        )
        for e in banco.exemplos()
        if da_fabrica(e.rodada)
        and (u := ultimas.get((e.id, e.rodada, e.caso))) is not None
        and u.evento == "aprovado_pelo_responsavel"
    ]


def _gravar_no_banco(reprovado: ExemploElemento, versao: str, servicos: Servicos) -> str:
    """O exemplo novo, já aprovado. Outra versão correta do mesmo trecho, escrita antes,
    deixa de valer. Na retomada, o que já está gravado fica como está."""
    banco = elementos.Banco(servicos.arquivos)
    caso, rodada = reprovado.caso, reprovado.rodada
    achado = _TRECHO.match(reprovado.id)
    assert achado is not None
    # O id do banco tem quatro partes separadas por sublinhado: as daqui levam hífen.
    onde = f"{achado['peca']}_v{achado['versao']}".replace("_", "-")
    bloco = achado["nome"].replace("_", "-")

    def nome(n: int) -> str:
        return f"{reprovado.codigo}_{rodada}{f'r{n}' if n > 1 else ''}_{onde}_{bloco}"

    anteriores: list[str] = []
    for n in itertools.count(1):
        id_ = nome(n)
        gravado = banco.exemplo(id_)
        if gravado is None or gravado.texto == versao:
            break
        anteriores.append(id_)
    banco.gravar_exemplo(
        reprovado.model_copy(update={"id": id_, "texto": versao, "origem": "pessoa"})
    )
    revisao_trechos._evento(banco, id_, "criado", rodada, caso, servicos)
    revisao_trechos._evento(banco, id_, "aprovado_pelo_responsavel", rodada, caso, servicos)
    posteriores = itertools.takewhile(
        lambda x: banco.exemplo(x) is not None, (nome(n + k) for k in itertools.count(1))
    )
    for outro in [*anteriores, *posteriores]:
        revisao_trechos._evento(
            banco,
            outro,
            "reprovado_pelo_responsavel",
            rodada,
            caso,
            servicos,
            motivo=atualizacao.VERSAO_CORRETA,
        )
    return id_


# ---------------------------------------------------------------------------
# Resposta do cartão
# ---------------------------------------------------------------------------


def _por_cartao(rodada: str, servicos: Servicos) -> dict[str, list[Peticao]]:
    """Id do cartão → as petições que o respondem; as amostras têm uma por cópia."""
    grupos: dict[str, list[Peticao]] = {}
    for p in _peticoes(rodada, servicos):
        grupos.setdefault(p.id_cartao, []).append(p)
    return grupos


def _prontos(rodada: str, servicos: Servicos) -> dict[str, list[Peticao]]:
    """Os cartões sem resposta e sem nada a revisar."""
    arquivos = servicos.arquivos
    situacoes = pendencia.situacoes(arquivos)
    com_formulario = {caso for r, caso, _ in situacoes if r == rodada}
    return {
        id_: grupo
        for id_, grupo in _por_cartao(rodada, servicos).items()
        if not respondida(grupo[0], arquivos)
        and all(p.id in com_formulario for p in grupo)
        and not any(pendencia.a_revisar(situacoes, rodada, p.id) for p in grupo)
    }


def _lidos(peticao: Peticao, arquivos: Arquivos) -> dict[str, revisao_trechos.BlocoLido]:
    caminho = _caminho_do_formulario(peticao, arquivos)
    texto = caminho.read_text(encoding="utf-8")
    return {b.trecho: b for b in revisao_trechos.ler_blocos(texto, caminho.name)}


def _resposta(grupo: Sequence[Peticao], servicos: Servicos) -> RespostasCartao:
    """A resposta do cartão, tirada das decisões do formulário."""
    arquivos = servicos.arquivos
    primeira = grupo[0]
    if primeira.cartao in CARTOES_DAS_AMOSTRAS:
        amostra = []
        for p in grupo:
            lidos = _lidos(p, arquivos)
            existe = lidos[f"{p.id}_{EXISTE}"].decisao == "aprovo"
            do_gabarito = lidos.get(f"{p.id}_{GABARITO}")
            amostra.append(
                RespostaAmostra(
                    copia=p.id,
                    erro_existe=existe,
                    erro_do_gabarito=(
                        do_gabarito.decisao == "aprovo" if existe and do_gabarito else None
                    ),
                )
            )
        return revisao._respostas_cartao(
            primeira.id_cartao, primeira.cartao, servicos, amostra=amostra
        )
    lidos = _lidos(primeira, arquivos)
    gerais = {cartao_do_trecho(t): b for t, b in lidos.items() if cartao_do_trecho(t)}

    def reprovado(cartao: str) -> str | None:
        """O motivo, se o cartão foi reprovado."""
        return gerais[cartao].motivo if gerais[cartao].decisao == "reprovo" else None

    dado = reprovado(DADO_REAL)
    campos: dict[str, object] = {"dado_real": dado is not None, "dado_real_trecho": dado}
    if primeira.cartao == "ensaio":
        errado = reprovado(FORMATO)
        campos |= {"formato_certo": errado is None, "formato_errado": errado}
    else:
        com_erro = any(b.decisao == "reprovo" for t, b in lidos.items() if not cartao_do_trecho(t))
        campos["veredito_peca"] = "reprovada" if com_erro else "aprovada"
    if primeira.cartao == "revisao":
        campos["veredito_ficha"] = "aprovada" if reprovado(CASO) is None else "reprovada"
        citadas = (reprovado(CITACOES) or "").split(";")
        campos["citacoes_nao_resolvidas"] = [c.strip() for c in citadas if c.strip()]
    return revisao._respostas_cartao(primeira.id_cartao, primeira.cartao, servicos, **campos)


def _responder(rodada: str, servicos: Servicos, avisar: Callable[[str], None]) -> None:
    for id_, grupo in _prontos(rodada, servicos).items():
        revisao.gravar_respostas(_resposta(grupo, servicos), servicos)
        avisar(f"{id_}: resposta gravada")
    # A segunda etapa e a concordância, também as que uma interrupção deixou por fazer.
    for ref in revisao.pecas_conferidas(servicos, rodada):
        if rodada.startswith("r") and revisao._respostas(ref.id, servicos) is not None:
            revisao.depois_da_revisao(ref.id, servicos)


# ---------------------------------------------------------------------------
# Aplicar a revisão
# ---------------------------------------------------------------------------


def aplicar(
    rodada: str,
    servicos: Servicos,
    avisar: Callable[[str], None] = lambda linha: None,
    confirmar: Callable[[revisao_trechos.Estimativa], bool] = lambda estimativa: True,
    controle: propagacao.Controle | None = None,
) -> revisao_trechos.ResultadoRevisao:
    """O "Aplicar revisão" numa rodada da fábrica: os mesmos passos de
    `revisao_trechos.aplicar`, sem versão nova da petição e com a resposta do cartão."""
    conferir_rodada(rodada)
    arquivos = servicos.arquivos
    atualizacao.completar(servicos)
    acertos = revisao_trechos.acertar_pastas(servicos)
    novidades = novidades_da_rodada(rodada, arquivos)
    lista = _a_estimar(novidades.decisoes, servicos)
    revisao_trechos.classificar(rodada, servicos, lista, _aprovados(servicos), avisar, controle)
    estimativa = estimar(rodada, servicos, novidades)
    if estimativa.pede_confirmacao and not confirmar(estimativa):
        raise revisao_trechos.Cancelada(
            "o responsável não confirmou a estimativa; nada foi aplicado"
        )
    inicio = revisao_trechos._aplicacao_aberta(rodada, arquivos)
    com_marca = inicio is not None or bool(novidades.decisoes) or estimativa.retomar
    if inicio is None:
        inicio = _marcas(rodada, "iniciada", servicos, estimativa)
        if com_marca:
            arquivos.acrescentar_linha(revisao_trechos.APLICACOES, inicio)
    avisos = [*acertos, *novidades.avisos]
    for aviso in avisos:
        avisar(aviso)
    with propagacao.com_limite(servicos):
        _aplicar_decisoes(rodada, novidades.decisoes, servicos, avisar)
        _responder(rodada, servicos, avisar)
        # Brief 054: o banco inteiro.
        andamento = propagacao.propagar(servicos, avisar, controle=controle)
        reconferido = revisao_trechos._reconferir(rodada, servicos)
    abertas = revisao_trechos.a_refazer_abertas(arquivos)
    revisao_trechos._refazer_leia_mes(arquivos, reconferido.pastas, abertas)
    preparar(servicos)  # a leitura de publicação que a resposta abriu
    resultado = _resultado_desde(inicio, servicos)
    resultado.avisos = [*avisos, *andamento.avisos, *resultado.avisos]
    resultado.fora = andamento.fora
    resultado.a_refazer = abertas
    destino = revisao_trechos.pasta_de_aprovacao(arquivos, rodada) / revisao_trechos.RESULTADO
    if resultado.tem_novidade or reconferido.lista_mudou:
        texto = revisao_trechos._resultado_markdown(rodada, resultado, da_fabrica=True)
        revisao_trechos._regravar(destino, texto, servicos.relogio())
    resultado.arquivo = destino if destino.is_file() else None
    if com_marca:
        arquivos.acrescentar_linha(
            revisao_trechos.APLICACOES, _marcas(rodada, "concluida", servicos)
        )
    return resultado


def _marcas(
    rodada: str,
    situacao: str,
    servicos: Servicos,
    estimativa: revisao_trechos.Estimativa | None = None,
) -> AplicacaoRevisao:
    """`eventos` conta as decisões da fábrica, e não os eventos do banco."""
    marcas = revisao_trechos._marcas(rodada, situacao, servicos, estimativa)
    return marcas.model_copy(update={"eventos": len(_decisoes(servicos.arquivos))})


def _aplicar_decisoes(
    rodada: str,
    novas: Sequence[tuple[str, revisao_trechos.DecisaoLida]],
    servicos: Servicos,
    avisar: Callable[[str], None],
) -> None:
    arquivos = servicos.arquivos
    ultimas = _ultimas(arquivos)
    for caso, d in novas:
        if d.decisao == "reprovo":
            continue
        ultima = ultimas.get(d.trecho)
        _registrar(caso, d, servicos)
        if _aplicada(ultima) == "reprovo" and ultima is not None:
            for vale in (ultima.item, ultima.novo_exemplo):
                if vale is not None:
                    avisar(f"{caso}, trecho {d.numero}: {vale} continua valendo")
    banco = elementos.Banco(arquivos)
    for caso, d in novas:
        if d.decisao != "reprovo":
            continue
        if especie_do_trecho(d.trecho) != "bloco":
            _registrar(caso, d, servicos)
            continue
        reprovado = _reprovado(caso, d.trecho, servicos)
        correcao = exemplo = None
        if d.fica_na_peticao:  # brief 059
            avisar(_so_no_registro(caso, d.numero, d.trecho))
        elif d.motivo:
            criada = revisao_trechos._criar_correcao(
                rodada,
                caso,
                reprovado,
                d.motivo,
                servicos,
                revisao_trechos._aprovados_pelo_responsavel(banco),
                d.versao,
            )
            correcao = criada.id
            avisar(f"{caso}, trecho {d.numero}: correção {criada.id} ({criada.classificada.tipo})")
        if _vai_ao_banco(d, reprovado.codigo):
            exemplo = _gravar_no_banco(reprovado, d.versao, servicos)
            avisar(f"{caso}, trecho {d.numero}: a versão correta virou modelo ({exemplo})")
        _registrar(caso, d, servicos, correcao, exemplo)


def _so_no_registro(caso: str, numero: int, trecho: str) -> str:
    """Brief 059: o texto da petição da fábrica não muda (brief 046)."""
    return (
        f"{caso}, trecho {numero} (`{trecho}`): a versão correta fica registrada só nesta "
        "petição; não vira modelo e não vai a nenhuma outra"
    )


def _sem_elemento(
    caso: str, numero: int, trecho: str, lidos: Mapping[str, revisao_trechos.BlocoLido]
) -> str:
    """O aviso da versão correta escrita num bloco sem elemento; vazio se não é o caso."""
    b = lidos.get(trecho)
    if b is None or not b.versao:
        return ""
    return (
        f"{caso}, trecho {numero} (`{trecho}`): o bloco está sem elemento do catálogo, e a "
        "versão correta fica só no formulário"
    )


def _resultado_desde(
    inicio: AplicacaoRevisao, servicos: Servicos
) -> revisao_trechos.ResultadoRevisao:
    """O que a aplicação fez desde o começo dela, lido do que está gravado."""
    arquivos = servicos.arquivos
    rodada = inicio.rodada
    r = revisao_trechos.ResultadoRevisao()
    todas = revisao_trechos.ler_correcoes(arquivos)
    por_id = {c.id: c for c in todas}
    usadas = [c.id for c in todas[inicio.correcoes :] if c.rodada == rodada]
    formulario: dict[str, dict[str, revisao_trechos.BlocoLido]] = {}
    anteriores: dict[str, EventoExemplo] = {}
    for n, e in enumerate(_decisoes(arquivos)):
        antes = anteriores.get(e.exemplo)
        anteriores[e.exemplo] = e
        if n < inicio.eventos or e.rodada != rodada:
            continue
        if e.caso not in formulario:
            formulario[e.caso] = _lidos(ler_peticao(e.caso, arquivos), arquivos)
        lidos = formulario[e.caso]
        numero = lidos[e.exemplo].numero if e.exemplo in lidos else 0
        decisao, aplicada = _aplicada(e), _aplicada(antes)
        if decisao == "aprovo":
            r.aprovados.append((e.caso, numero, e.exemplo))
        elif decisao == "reprovo":
            motivo = e.motivo or (
                atualizacao.VERSAO_CORRETA if especie_do_trecho(e.exemplo) == "bloco" else "não"
            )
            r.reprovados.append((e.caso, numero, e.exemplo, motivo))
            if e.item in por_id and e.item not in usadas:
                usadas.append(e.item)
            if e.so_esta_peticao and especie_do_trecho(e.exemplo) == "bloco":
                r.avisos.append(_so_no_registro(e.caso, numero, e.exemplo))
            elif (
                especie_do_trecho(e.exemplo) == "bloco"
                and codigo_do_trecho(e.exemplo, arquivos) == elementos.SEM_CODIGO
                and (aviso := _sem_elemento(e.caso, numero, e.exemplo, lidos))
            ):
                r.avisos.append(aviso)
        elif aplicada is not None:
            r.desfeitos.append((e.caso, numero, e.exemplo, aplicada))
        if aplicada == "reprovo" and decisao != "reprovo" and antes is not None and antes.item:
            r.mantidas.append((e.caso, numero, antes.item))
    r.correcoes = [por_id[i] for i in usadas]
    r.exemplos_retirados = [
        (e.exemplo, e.item)
        for e in elementos.Banco(arquivos).eventos()
        if e.evento == "erro_apontado" and e.item in por_id and e.quando >= inicio.quando
    ]
    r.versoes = [
        v for v in versoes_corretas(arquivos) if v.rodada == rodada and v.data >= inicio.quando
    ]
    r.atualizacoes = arquivos.ler_linhas(atualizacao.ATUALIZACOES, AtualizacaoTrecho)[
        inicio.atualizacoes :
    ]
    r.no_banco = revisao_trechos.no_banco_desde(inicio.quando, arquivos)
    r.normas = propagacao.normas_desde(inicio.quando, arquivos)
    r.da_local = propagacao.da_local_desde(inicio.quando, servicos)
    r.vistos = propagacao.vistos_desde(inicio.quando, arquivos)
    r.custo_milionesimos = servicos.gasto.total_gasto() - inicio.gasto_milionesimos
    return r
