"""Base de petições-modelo, fora da esteira (brief 032): `python -m fabrica base`.

Para cada caso de `dados/base/casos_base.json`: o Opus escreve a petição-modelo
(tarefa `base_redacao`); o programa procura dado de identificação fora de campo
padrão, citação fora da tabela e termo de lei revogada; o Opus, numa chamada
separada, confere (tarefa `base_conferencia`). A versão reprovada é refeita uma
vez, com o motivo; reprovada de novo, o caso é descartado. A aprovada é gravada
com a marca na primeira linha e com a ficha de escolha.

Brief 033: o redator recebe as fichas do catálogo de elementos do tipo e os exemplos
do banco, marca cada parte da peça com o código do elemento e decide, para cada
exemplo, usar, adaptar ou recusar. O programa confere a marcação antes das regras do
032, que rodam sobre o texto sem marcadores. Cada parte da peça aprovada entra no
banco (`saida/banco_exemplos/`), logo depois da gravação da aprovada e antes do caso
seguinte. `--reprovar` retira do banco as partes de uma peça que o responsável
reprovar, sem chamar a API.

Exceção declarada à ARQUITETURA §7, só para este comando: este módulo chama
`gravar_pedido`, `gravar_pedido_igual` e `coletar` diretamente, fora do `estado.py`.
Tudo vai para `saida/base/<rodada>/`, nada é sobrescrito, e o comando é retomável:
o caso com desfecho gravado não é pedido de novo.
"""

from __future__ import annotations

import itertools
import json
import random
import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import PurePosixPath

from pydantic import BaseModel, ValidationError

from fabrica import (
    atualizacao,
    elementos,
    enderecamento,
    estruturas,
    guardrails,
    revisao_trechos,
    sugestao_elemento,
    variantes,
)
from fabrica.comum.api_claude import PEDIDOS, RESPOSTAS, ApiClaude, nome_do_pedido
from fabrica.comum.arquivos import Arquivos
from fabrica.comum.formatos import (
    Acrescimo,
    CamposPadrao,
    CasoBase,
    CasoCobertura,
    CasosBase,
    CasosCobertura,
    CatalogoElementos,
    CatalogoTipos,
    ConfigBase,
    Correcao,
    DesfechoBase,
    Divergencia,
    Enderecamentos,
    EventoBanco,
    EventoExemplo,
    ExemploElemento,
    Familia,
    FichaEscolha,
    ItemConferenciaBase,
    MapaTipo,
    MapaTipos,
    MarcaDaRodadaBase,
    OferecidosBase,
    Pedido,
    Perfil,
    RecusaExemplo,
    RecusasIgnoradasBase,
    Resposta,
    RespostaBase,
    RespostaConferenciaBase,
    ResultadoProgramaBase,
    TabelaNormas,
    TermosInequivocos,
    VariantePedida,
    VariantesDoCaso,
)
from fabrica.conferencia import citacao_completa, citacoes, regras
from fabrica.estado import Servicos

__all__ = [
    "Conferida",
    "DesfechoBase",
    "ErroBase",
    "Execucao",
    "Parada",
    "campos_fora",
    "caso_por_id",
    "cobrir_variantes",
    "conferir_peticao",
    "contexto",
    "itens_da_conferencia",
    "refazer",
    "regras_do_programa",
    "reprovar",
    "rodar",
]

PASTA = "saida/base"
CASOS = "dados/base/casos_base.json"
CAMPOS = "dados/base/campos_padrao.json"
CATALOGO = "dados/catalogo/tipos.json"
TABELA = "dados/normas/tabela_normas.json"
TERMOS = "dados/conferencia/termos_inequivocos.json"
COBERTURA = "casos_cobertura.json"  # brief 038: em saida/base/<rodada>/
INSTRUCAO_REDACAO = "instrucoes/base_redacao.md"
INSTRUCAO_CONFERENCIA = "instrucoes/base_conferencia.md"
TAREFA_REDACAO = "base_redacao"
TAREFA_CONFERENCIA = "base_conferencia"
PERGUNTAS_DE_CITACAO = "# Perguntas de citação"
_ITEM_PEDIDO = re.compile(r"^- (\w+)(?::|$)")
MARCA = regras.MARCA
RODADA = re.compile(r"^b\d{2}$")
MILIONESIMOS_POR_DOLAR = 100 * 1_000_000  # custo em milionésimos de centavo

ITENS: tuple[ItemConferenciaBase, ...] = (
    "cabimento",
    "competencia_enderecamento",
    "prazo_e_momento",
    "legitimidade",
    "pedidos",
    "fundamento",
    "coerencia",
    "pecas_anteriores",
    "argumentacao_suficiente",
    "texto_generico",
    "campos_padrao",
    "tese_serve_aos_fatos",
    "descricao_de_uso",
    "elementos",  # brief 033: pedido em todos os casos
)

# Dado de identificação procurado fora de colchetes (brief 032, passo 2).
_MESES = (
    "janeiro|fevereiro|março|marco|abril|maio|junho|julho|agosto|setembro|outubro|novembro|dezembro"
)
PADROES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("CPF", re.compile(r"(?<!\d)\d{3}\.?\d{3}\.?\d{3}-?\d{2}(?!\d)")),
    ("CNPJ", re.compile(r"(?<!\d)\d{2}\.?\d{3}\.?\d{3}/?\d{4}-?\d{2}(?!\d)")),
    (
        "número de processo",
        re.compile(r"(?<!\d)\d{7}-?\d{2}\.?\d{4}\.?\d\.?\d{2}\.?\d{4}(?!\d)"),
    ),
    ("CEP", re.compile(r"(?<!\d)\d{5}-\d{3}(?!\d)")),
    ("telefone", re.compile(r"(?<![\d.,])\(?\d{2}\)?\s?9?\d{4}-?\d{4}(?![\d.,])")),
    ("e-mail", re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")),
    ("OAB", re.compile(r"\bOAB\b[^\d\n]{0,12}\d")),
    ("data", re.compile(r"(?<![\d.])\d{1,2}/\d{1,2}/\d{2,4}(?![\d/])")),
    (
        "data por extenso",
        re.compile(rf"\b\d{{1,2}}º?\s+de\s+(?:{_MESES})\s+de\s+\d{{4}}\b", re.IGNORECASE),
    ),
)
_COLCHETES = re.compile(r"\[[^\[\]\n]*\]")


class ErroBase(Exception):
    """Pedido do comando que não faz sentido: rodada fora do padrão, caso desconhecido."""


@dataclass
class Execucao:
    desfechos: dict[str, DesfechoBase] = field(default_factory=dict)
    parada: str | None = None  # "pausa" ou "corte": o comando para e retoma depois
    relatorio: str | None = None
    pasta_de_aprovacao: str | None = None  # brief 035
    sugestoes: list[str] = field(default_factory=list)  # brief 037
    sem_sugestao: list[tuple[str, str]] = field(default_factory=list)  # trecho, porquê
    # Brief 043: variantes sem exemplo que a cobertura já montada da rodada não inclui.
    fora_da_cobertura: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class _Contexto:
    rodada: str
    servicos: Servicos
    api_ou_nada: ApiClaude | None  # None: só para a estimativa, que não envia nada
    tabela: TabelaNormas
    normas: citacoes.Normas  # brief 047: a tabela com as formas de citar
    termos: TermosInequivocos
    campos: CamposPadrao
    enderecamentos: Enderecamentos  # brief 043
    catalogo: CatalogoTipos
    catalogo_elementos: CatalogoElementos
    mapa: MapaTipos
    banco: elementos.Banco
    correcoes: list[Correcao]  # brief 035: as do revisor, lidas no começo do comando
    # Brief 061: None na rodada aberta antes da regra das citações, que não muda.
    completador: citacao_completa.Completador | None = None

    @property
    def api(self) -> ApiClaude:
        if self.api_ou_nada is None:
            raise ErroBase("sem a chave da API (variável ANTHROPIC_API_KEY)")
        return self.api_ou_nada

    def mapa_do_tipo(self, tipo: str) -> MapaTipo:
        return elementos.mapa_do_tipo(self.mapa, tipo)

    @property
    def pasta(self) -> str:
        return f"{PASTA}/{self.rodada}"


class Parada(Exception):
    """A coleta pausou (API) ou o gasto cortou: o comando para, retomável."""

    def __init__(self, situacao: str) -> None:
        super().__init__(situacao)
        self.situacao = situacao


_Parada = Parada


@dataclass(frozen=True)
class _Descarte:
    causa: str
    motivo: str


# ---------------------------------------------------------------------------
# Leitura dos dados
# ---------------------------------------------------------------------------


def ler_casos(arquivos: Arquivos) -> list[CasoBase]:
    return arquivos.ler_json(CASOS, CasosBase).casos


def ler_campos(arquivos: Arquivos) -> CamposPadrao:
    return arquivos.ler_json(CAMPOS, CamposPadrao)


def casos_de_cobertura(arquivos: Arquivos, rodada: str) -> list[CasoCobertura]:
    """Brief 038: os casos de cobertura de variante da rodada (fora de `casos_base.json`)."""
    caminho = f"{PASTA}/{rodada}/{COBERTURA}"
    if not arquivos.existe(caminho):
        return []
    return arquivos.ler_json(caminho, CasosCobertura).casos


def caso_por_id(arquivos: Arquivos, caso: str) -> CasoBase:
    """O caso de `casos_base.json` ou, o de cobertura, do `casos_cobertura.json` da rodada."""
    achado = next((c for c in ler_casos(arquivos) if c.id == caso), None)
    if achado is not None:
        return achado
    de_cobertura = _de_cobertura(arquivos, caso)
    if de_cobertura is not None:
        return de_cobertura.caso
    raise ErroBase(f"caso desconhecido: {caso}")


def _de_cobertura(arquivos: Arquivos, caso: str) -> CasoCobertura | None:
    """O id do caso de cobertura diz o caso copiado e a variante, em qualquer rodada."""
    for caminho in arquivos.listar(PASTA, f"*/{COBERTURA}"):
        for c in arquivos.ler_json(caminho, CasosCobertura).casos:
            if c.caso.id == caso:
                return c
    return None


# ---------------------------------------------------------------------------
# Programa
# ---------------------------------------------------------------------------


def campos_fora(texto: str) -> list[Divergencia]:
    """Cada dado de identificação achado fora de colchetes é uma divergência."""
    sem_campos = _COLCHETES.sub(" ", texto)
    achados: list[Divergencia] = []
    for nome, padrao in PADROES:
        for achado in padrao.finditer(sem_campos):
            achados.append(
                Divergencia(
                    regra=f"campo padrão: {nome}",
                    extraido=achado.group(0),
                    ficha="dado de identificação fora de campo padrão",
                )
            )
    return achados


def _programa(
    peticao: str, caso: CasoBase, oferecidos: Sequence[ExemploElemento], ctx: _Contexto
) -> ResultadoProgramaBase:
    # Brief 033: primeiro a marcação; as regras do 032 rodam sobre o texto sem marcadores.
    divergencias = [
        Divergencia(regra="elementos: marcação", extraido=frase, ficha="catálogo de elementos")
        for frase in elementos.conferir_marcadores(
            elementos.ler_marcadores(peticao),
            ctx.mapa_do_tipo(caso.tipo),
            {e.id: ctx.banco.codigo_de(e) for e in oferecidos},  # brief 037
            ctx.catalogo_elementos,
            variantes.ids(ctx.servicos.arquivos),  # brief 038
        )
    ]
    regras_ = _regras(
        peticao,
        caso.tipo,
        ctx.normas,
        ctx.termos,
        ctx.enderecamentos,
        ctx.mapa_do_tipo(caso.tipo),
        ctx.correcoes,
    )
    if ctx.completador is not None:  # brief 061
        divergencias += regras.incompletas(ctx.completador.faltas(peticao))
    return ResultadoProgramaBase(
        divergencias=divergencias + regras_.divergencias, perguntas=regras_.perguntas
    )


def _regras(
    marcada: str,
    tipo: str,
    normas: citacoes.Normas,
    termos_: TermosInequivocos,
    enderecamentos: Enderecamentos,
    mapa_tipo: MapaTipo,
    correcoes: Sequence[Correcao],
    valem: Mapping[int, revisao_trechos.Bloco] | None = None,
) -> ResultadoProgramaBase:
    peticao = elementos.sem_marcadores(marcada)
    divergencias = campos_fora(peticao)
    conferidas = normas.conferir(peticao)
    if conferidas.item.resposta == "nao_passa":
        divergencias += conferidas.item.divergencias
    termos = regras.termos_inequivocos(peticao, termos_)
    if termos.resposta == "nao_passa":
        divergencias += termos.divergencias
    # Brief 043: o endereçamento é a fórmula do tipo.
    divergencias += [
        Divergencia(
            regra="endereçamento",
            extraido=achado,
            ficha=f"use a fórmula fixa: {enderecamento.formula_do_tipo(tipo, enderecamentos)}",
        )
        for achado in enderecamento.fora_da_formula(marcada, tipo, enderecamentos, valem)
    ]
    # Brief 035: as regras do programa criadas pelas correções do revisor.
    divergencias += [
        Divergencia(regra=f"correção {c.id}", extraido=achado, ficha=c.classificada.texto)
        for c, achado in revisao_trechos.violacoes(marcada, tipo, mapa_tipo, correcoes, valem)
    ]
    return ResultadoProgramaBase(divergencias=divergencias, perguntas=list(conferidas.perguntas))


def regras_do_programa(
    marcada: str,
    tipo: str,
    servicos: Servicos,
    valem: Mapping[int, revisao_trechos.Bloco] | None = None,
) -> ResultadoProgramaBase:
    """As regras do brief 032 e as das correções, sem a conferência da marcação e sem
    API. Brief 036: rodam sobre a petição com um trecho trocado. `valem` (brief 043):
    parte → o bloco com o elemento e a variante que valem pelo banco."""
    arquivos = servicos.arquivos
    return _regras(
        marcada,
        tipo,
        citacoes.normas(arquivos),
        arquivos.ler_json(TERMOS, TermosInequivocos),
        enderecamento.ler(arquivos),
        elementos.mapa_do_tipo(elementos.ler_mapa(arquivos), tipo),
        guardrails.guardrails_vigentes(arquivos),
        valem,
    )


# ---------------------------------------------------------------------------
# Partes dos pedidos
# ---------------------------------------------------------------------------


def itens_da_conferencia(caso: CasoBase) -> list[ItemConferenciaBase]:
    """Os itens que se aplicam: `pecas_anteriores` só com peça anterior."""
    return [i for i in ITENS if i != "pecas_anteriores" or caso.peca_anterior is not None]


def _perguntas_do_revisor(
    caso: CasoBase, ctx: _Contexto, da_peticao: revisao_trechos.VariantesDaPeticao
) -> list[tuple[str, str]]:
    """Brief 035: (item `correcao_<id>`, pergunta) das perguntas ao conferente do alcance;
    brief 043: a de variante, só se a petição tem a variante."""
    return revisao_trechos.perguntas_do_alcance(
        ctx.correcoes, caso.tipo, ctx.mapa_do_tipo(caso.tipo), da_peticao
    )


def _estrutura_markdown(caso: CasoBase, ctx: _Contexto) -> str:
    tipo = next(t for t in ctx.catalogo.tipos if t.nome_curto == caso.tipo)
    arquivos = ctx.servicos.arquivos
    familia = arquivos.ler_json(f"dados/estruturas/familias/{tipo.familia}.json", Familia)
    perfil = arquivos.ler_json(f"dados/estruturas/perfis/{tipo.perfil}.json", Perfil)
    rel_acrescimo = f"dados/estruturas/acrescimos/{caso.tipo}.json"
    acrescimo = (
        arquivos.ler_json(rel_acrescimo, Acrescimo) if arquivos.existe(rel_acrescimo) else None
    )
    return estruturas.em_markdown(estruturas.montar(caso.tipo, familia, perfil, acrescimo))


def _lista_de_campos(campos: CamposPadrao) -> str:
    linhas = ["# Campos padrão", ""]
    linhas += [f"- {c}" for c in campos.campos]
    linhas += ["", "Campos de prefixo livre:", ""]
    linhas += [f"- {p}" for p in campos.prefixo_livre]
    return "\n".join(linhas) + "\n"


def _trecho(caso: CasoBase, ctx: _Contexto) -> str:
    geral = ctx.servicos.config.geral
    da_tabela = estruturas.trecho_da_tabela(
        ctx.tabela,
        caso.tipo,
        geral.trecho.teto_tokens,
        divisor=geral.api.divisor_caracteres_por_token,
    ).texto
    if not ctx.normas.do_responsavel:
        return da_tabela
    # Brief 056: valem como as da tabela, exatamente como estão escritas.
    linhas = [
        f"- {citacoes.rotulo(n, ctx.tabela)}{f': {n.o_que_diz}' if n.o_que_diz else ''}"
        for n in ctx.normas.do_responsavel
    ]
    titulo = "## Normas usadas pelo revisor (valem como as da tabela)"
    return "\n".join([da_tabela.rstrip("\n"), "", titulo, "", *linhas, ""])


def _fichas(caso: CasoBase, ctx: _Contexto) -> str:
    return elementos.fichas_em_markdown(
        ctx.mapa_do_tipo(caso.tipo),
        ctx.catalogo_elementos,
        variantes.todas(ctx.servicos.arquivos),  # brief 038
        ctx.normas,  # brief 047
    )


def _variantes_do_caso(caso: CasoBase, ctx: _Contexto) -> list[VariantePedida]:
    """Brief 038: a variante pedida de cada elemento com variantes do tipo.

    Gravada em `<id>_variantes.json` antes do primeiro pedido: a versão 2 e a retomada
    pedem a mesma. O caso de cobertura pede a variante que veio cobrir.
    """
    arquivos = ctx.servicos.arquivos
    caminho = f"{ctx.pasta}/{caso.id}_variantes.json"
    if arquivos.existe(caminho):
        return arquivos.ler_json(caminho, VariantesDoCaso).variantes_pedidas
    cobre = _de_cobertura(arquivos, caso.id)  # brief 043: de qualquer rodada (`--refazer`)
    forcadas = {cobre.codigo: cobre.variante} if cobre is not None else {}
    pedidas = variantes.escolher(arquivos, caso.tipo, ctx.mapa_do_tipo(caso.tipo), forcadas)
    arquivos.gravar_json(caminho, VariantesDoCaso(variantes_pedidas=pedidas))
    return pedidas


def _sufixo(serie: int) -> str:
    """Brief 041: o pedido de redação trocado antes do envio (`_n2`, `_n3`...)."""
    return "" if serie == 1 else f"_n{serie}"


def _caminho_dos_oferecidos(caso: CasoBase, versao: int, serie: int, ctx: _Contexto) -> str:
    return f"{ctx.pasta}/{caso.id}_v{versao}{_sufixo(serie)}_oferecidos.json"


def _ultima_serie(caso: CasoBase, versao: int, ctx: _Contexto) -> int:
    """A última lista de exemplos gravada para a versão; 0 se não há nenhuma."""
    serie = 0
    while ctx.servicos.arquivos.existe(_caminho_dos_oferecidos(caso, versao, serie + 1, ctx)):
        serie += 1
    return serie


def _retirados(ids: Sequence[str], ctx: _Contexto) -> set[str]:
    """Brief 041: os exemplos que saíram do banco (reprovados, trocados, com erro)."""
    historicos = ctx.banco.historicos()
    return {i for i in ids if (h := historicos.get(i)) is not None and h.retirado}


def _com_norma_fora_da_lista(ids: Sequence[str], ctx: _Contexto) -> set[str]:
    """Brief 047: os exemplos que não vão a pedido nenhum."""
    lidos = [e for i in ids if (e := ctx.banco.exemplo(i)) is not None]
    return {e.id for e in lidos if ctx.normas.bloqueadas(e.texto)}


def _oferecidos(
    caso: CasoBase,
    versao: int,
    ctx: _Contexto,
    pedidas: Sequence[VariantePedida] = (),
    serie: int = 1,
) -> list[ExemploElemento]:
    """Os exemplos escolhidos no primeiro pedido do caso; a versão 2 recebe os mesmos,
    menos os que saíram do banco desde então (brief 041).

    Gravados em `<id>_v<k>_oferecidos.json` antes do pedido: a retomada lê o arquivo e
    não escolhe de novo. A lista da `serie` seguinte é a anterior, filtrada.
    """
    arquivos = ctx.servicos.arquivos
    caminho = _caminho_dos_oferecidos(caso, versao, serie, ctx)
    if arquivos.existe(caminho):
        ids = arquivos.ler_json(caminho, OferecidosBase).exemplos
    else:
        if serie > 1:
            anterior = _caminho_dos_oferecidos(caso, versao, serie - 1, ctx)
            ids = arquivos.ler_json(anterior, OferecidosBase).exemplos
        elif versao == 1:
            escolhidos = ctx.banco.escolher(
                caso.tipo,
                caso.materia,
                ctx.mapa_do_tipo(caso.tipo),
                ctx.servicos.config.geral.banco,
                {p.codigo: p.variante for p in pedidas},  # brief 038
            )
            ids = [e.id for lista in escolhidos.values() for e in lista]
        else:
            anterior = _caminho_dos_oferecidos(caso, 1, _ultima_serie(caso, 1, ctx), ctx)
            ids = arquivos.ler_json(anterior, OferecidosBase).exemplos
        fora = _retirados(ids, ctx) | _com_norma_fora_da_lista(ids, ctx)
        ids = [i for i in ids if i not in fora]
        arquivos.gravar_json(caminho, OferecidosBase(exemplos=ids))
    lidos = [ctx.banco.exemplo(i) for i in ids]
    return [e for e in lidos if e is not None]


def _banco_markdown(oferecidos: Sequence[ExemploElemento], ctx: _Contexto) -> str:
    agrupados: dict[str, list[ExemploElemento]] = {}
    for e in oferecidos:
        agrupados.setdefault(ctx.banco.codigo_de(e), []).append(e)
    return elementos.banco_em_markdown(agrupados, ctx.banco, ctx.catalogo_elementos)


def _ficha(caso: CasoBase) -> str:
    return caso.model_dump_json(indent=2)


def _ficha_da_redacao(caso: CasoBase, pedidas: Sequence[VariantePedida]) -> str:
    """Brief 038: a ficha do pedido de redação leva as variantes pedidas."""
    dados = {**caso.model_dump(), "variantes_pedidas": [p.model_dump() for p in pedidas]}
    return json.dumps(dados, ensure_ascii=False, indent=2)


def _estrutura_conferencia(
    caso: CasoBase, perguntas: Sequence[str], do_revisor: Sequence[tuple[str, str]]
) -> str:
    linhas = ["# Itens", ""]
    linhas += [f"- {i}" for i in itens_da_conferencia(caso)]
    if do_revisor:
        linhas += ["", "# Perguntas do revisor", ""]
        linhas += [f"- {item}: {pergunta}" for item, pergunta in do_revisor]
    linhas += ["", PERGUNTAS_DE_CITACAO, ""]
    linhas += [f"- {p}" for p in perguntas] or ["(nenhuma)"]
    return "\n".join(linhas) + "\n"


# ---------------------------------------------------------------------------
# Coleta com a regra da resposta fora do formato
# ---------------------------------------------------------------------------


def _conteudo(ctx: _Contexto, caminho_pedido: str) -> str:
    nome = PurePosixPath(caminho_pedido).stem
    resposta = ctx.servicos.arquivos.ler_json(f"{RESPOSTAS}/{nome}.json", Resposta)
    return resposta.conteudo


def _pedir[M: BaseModel](
    ctx: _Contexto,
    caminho_t1: str,
    modelo: type[M],
    aceita: Callable[[M], bool],
) -> M | _Descarte:
    """t1 e, se fora do formato, um t2 igual; recusa descarta na hora (brief 030)."""
    lida = _coletar(ctx, caminho_t1, modelo, aceita)
    if lida is not None:
        return lida
    caminho = ctx.api.gravar_pedido_igual(caminho_t1)
    lida = _coletar(ctx, caminho, modelo, aceita)
    return lida if lida is not None else _fora_do_formato(caminho)


def _fora_do_formato(caminho: str) -> _Descarte:
    return _Descarte("formato", f"{PurePosixPath(caminho).stem}: resposta fora do formato")


def _coletar[M: BaseModel](
    ctx: _Contexto, caminho: str, modelo: type[M], aceita: Callable[[M], bool]
) -> M | _Descarte | None:
    """A resposta de um pedido; None se veio fora do formato."""
    situacao = ctx.api.coletar(caminho)
    if situacao in ("pausa", "corte"):
        raise _Parada(situacao)
    if situacao == "recusa":
        return _Descarte("recusa", f"{PurePosixPath(caminho).stem}: recusa da API")
    if situacao == "ok":
        try:
            lida = modelo.model_validate_json(_conteudo(ctx, caminho))
        except ValidationError:
            return None
        if aceita(lida):
            return lida
    return None


def _respondido(ctx: _Contexto, caminho: str) -> bool:
    return ctx.servicos.arquivos.existe(f"{RESPOSTAS}/{PurePosixPath(caminho).name}")


def _redigir(
    caso: CasoBase,
    versao: int,
    ctx: _Contexto,
    pedidas: Sequence[VariantePedida],
    partes: Mapping[str, str],
) -> tuple[RespostaBase | _Descarte, list[ExemploElemento]]:
    """A redação de uma versão e os exemplos do pedido que foi de fato respondido.

    Brief 041: nenhum pedido enviado leva exemplo que saiu do banco. O pedido ainda sem
    resposta que traga um deles (o t1 ou o t2) fica como está, sem envio, e um pedido
    novo, com outro nome, toma o lugar dele. O pedido respondido não muda. O limite de
    duas tentativas continua: o que toma o lugar do t2 é a segunda.
    """
    ultima = _ultima_serie(caso, versao, ctx)
    falhou = False  # a primeira tentativa já veio fora do formato
    serie = 0
    while True:
        serie += 1
        oferecidos = _oferecidos(caso, versao, ctx, pedidas, serie)
        peca = f"{ctx.rodada}_{caso.id}{_sufixo(serie)}"
        t1 = f"{PEDIDOS}/{nome_do_pedido(peca, versao, TAREFA_REDACAO, 1)}.json"
        t2 = f"{PEDIDOS}/{nome_do_pedido(peca, versao, TAREFA_REDACAO, 2)}.json"
        trocar = serie < ultima or bool(_retirados([e.id for e in oferecidos], ctx))
        caminho = t1
        for caminho in (t1,) if falhou else (t1, t2):
            if trocar and not _respondido(ctx, caminho):
                break
            if caminho == t1:
                conteudo = {"conteudo": _banco_markdown(oferecidos, ctx)}
                ctx.api.gravar_pedido(
                    ctx.rodada, peca, versao, TAREFA_REDACAO, {**partes, **conteudo}, RespostaBase
                )
            else:
                ctx.api.gravar_pedido_igual(t1)
            lida = _coletar(ctx, caminho, RespostaBase, lambda r: True)
            if lida is not None:
                return lida, oferecidos
        else:
            return _fora_do_formato(caminho), oferecidos
        falhou = falhou or _respondido(ctx, t1)


# ---------------------------------------------------------------------------
# Um caso
# ---------------------------------------------------------------------------


def _completa(itens: Sequence[str], perguntas: int) -> Callable[[RespostaConferenciaBase], bool]:
    """Exatamente os itens pedidos e uma resposta por pergunta de citação."""
    pedidos = sorted(itens)

    def completa(resposta: RespostaConferenciaBase) -> bool:
        itens = sorted(i.item for i in resposta.itens)
        return itens == pedidos and len(resposta.citacoes) == perguntas

    return completa


def _motivo(programa: ResultadoProgramaBase, conferida: RespostaConferenciaBase) -> str:
    linhas = [f"- programa, {d.regra}: {d.extraido} ({d.ficha})" for d in programa.divergencias]
    linhas += [
        f"- conferência, item {i.item}: {i.trecho}"
        for i in conferida.itens
        if i.resposta == "nao_passa"
    ]
    linhas += [
        f"- conferência, citação: {c.pergunta}: {c.trecho}"
        for c in conferida.citacoes
        if c.resposta == "nao_passa"
    ]
    return "\n".join(linhas) + "\n"


def _itens_do_pedido(ctx: _Contexto, caminho: str) -> list[str]:
    """Brief 043: os itens que o pedido gravado pediu, com as perguntas do revisor."""
    partes = ctx.servicos.arquivos.ler_json(caminho, Pedido).partes
    estrutura = next(p.texto for p in partes if p.nome == "estrutura")
    antes = estrutura.split(f"\n{PERGUNTAS_DE_CITACAO}\n", 1)[0].split("\n")
    return [achado.group(1) for linha in antes if (achado := _ITEM_PEDIDO.match(linha))]


def _gravar_conferencia(
    ctx: _Contexto,
    peca: str,
    versao: int,
    partes: Mapping[str, str],
    do_revisor: Sequence[tuple[str, str]],
) -> str:
    """O pedido de conferência a enviar. Brief 043: se o gravado ainda não teve resposta e
    falta nele uma pergunta do revisor que vale para a petição, um pedido novo, com outro
    nome (`_n2`, `_n3`...), toma o lugar dele. O que já teve resposta não muda."""
    arquivos = ctx.servicos.arquivos
    itens = {i for i, _ in do_revisor}
    for serie in itertools.count(1):
        desta = f"{peca}{_sufixo(serie)}"
        caminho = f"{PEDIDOS}/{nome_do_pedido(desta, versao, TAREFA_CONFERENCIA, 1)}.json"
        gravado = arquivos.existe(caminho)
        if not gravado or _respondido(ctx, caminho) or itens <= {*_itens_do_pedido(ctx, caminho)}:
            return ctx.api.gravar_pedido(
                ctx.rodada, desta, versao, TAREFA_CONFERENCIA, partes, RespostaConferenciaBase
            )
    raise AssertionError("inalcançável")


def _partes_da_conferencia(
    caso: CasoBase,
    resposta: RespostaBase,
    perguntas: Sequence[str],
    do_revisor: Sequence[tuple[str, str]],
    ctx: _Contexto,
) -> dict[str, str]:
    return {
        "instrucoes": ctx.servicos.arquivos.ler_texto(INSTRUCAO_CONFERENCIA),
        "estrutura": _estrutura_conferencia(caso, perguntas, do_revisor)
        + "\n"
        + enderecamento.em_markdown(caso.tipo, ctx.enderecamentos)
        + "\n"
        + _fichas(caso, ctx),
        "trecho": _trecho(caso, ctx),
        "ficha": _ficha(caso),
        "conteudo": resposta.model_dump_json(indent=2),
    }


def _conferir(
    ctx: _Contexto,
    caso: CasoBase,
    peca: str,
    versao: int,
    resposta: RespostaBase,
    programa: ResultadoProgramaBase,
    da_peticao: revisao_trechos.VariantesDaPeticao,
) -> RespostaConferenciaBase | _Descarte:
    """A conferência de uma petição escrita, com o t2 da resposta fora do formato."""
    do_revisor = _perguntas_do_revisor(caso, ctx, da_peticao)
    pedido = _gravar_conferencia(
        ctx,
        peca,
        versao,
        _partes_da_conferencia(caso, resposta, programa.perguntas, do_revisor, ctx),
        do_revisor,
    )
    # A resposta é conferida contra o que o pedido gravado pediu, e não contra as
    # correções de agora (brief 043).
    completa = _completa(_itens_do_pedido(ctx, pedido), len(programa.perguntas))
    return _pedir(ctx, pedido, RespostaConferenciaBase, completa)


def _partes_da_redacao(
    caso: CasoBase, pedidas: Sequence[VariantePedida], ctx: _Contexto
) -> dict[str, str]:
    """O pedido de redação, sem os exemplos do banco e sem o motivo."""
    estrutura = _estrutura_markdown(caso, ctx) + "\n" + _lista_de_campos(ctx.campos)
    estrutura += "\n" + enderecamento.em_markdown(caso.tipo, ctx.enderecamentos)
    estrutura += "\n" + _fichas(caso, ctx)
    orientacoes = revisao_trechos.orientacoes_em_markdown(
        revisao_trechos.do_alcance(
            ctx.correcoes,
            caso.tipo,
            ctx.mapa_do_tipo(caso.tipo),
            "orientacao_ao_redator",
            {p.codigo: {p.variante} for p in pedidas},  # brief 043
        )
    )
    if orientacoes:
        estrutura += "\n" + orientacoes
    return {
        "instrucoes": ctx.servicos.arquivos.ler_texto(INSTRUCAO_REDACAO),
        "estrutura": estrutura,
        "trecho": _trecho(caso, ctx),
        "ficha": _ficha_da_redacao(caso, pedidas),
    }


def _com_as_citacoes(redigida: RespostaBase, ctx: _Contexto) -> RespostaBase:
    """Brief 061: o programa põe a lei e o número antes da conferência; a resposta da IA fica
    guardada como chegou."""
    if ctx.completador is None:
        return redigida
    texto = redigida.peticao
    completa = ctx.completador.completar(texto, peticao=texto).texto
    return redigida.model_copy(update={"peticao": completa})


def _caso(caso: CasoBase, ctx: _Contexto, motivo: str | None = None) -> DesfechoBase:
    """`motivo`: brief 035, as correções violadas, no primeiro pedido da petição refeita."""
    arquivos = ctx.servicos.arquivos
    peca = f"{ctx.rodada}_{caso.id}"
    pedidas = _variantes_do_caso(caso, ctx)  # brief 038
    da_redacao = _partes_da_redacao(caso, pedidas, ctx)
    versoes = ctx.servicos.config.geral.base.versoes
    for versao in range(1, versoes + 1):
        partes = dict(da_redacao)
        if motivo is not None:
            partes["motivo"] = motivo
        redigida, oferecidos = _redigir(caso, versao, ctx, pedidas, partes)
        if isinstance(redigida, _Descarte):
            return _descarte(caso, versao, redigida)
        redigida = _com_as_citacoes(redigida, ctx)

        caminho_programa = f"{ctx.pasta}/{caso.id}_v{versao}_programa.json"
        if arquivos.existe(caminho_programa):
            programa = arquivos.ler_json(caminho_programa, ResultadoProgramaBase)
        else:
            programa = _programa(redigida.peticao, caso, oferecidos, ctx)
            arquivos.gravar_json(caminho_programa, programa)

        da_peticao = revisao_trechos.variantes_da_peticao(
            elementos.ler_marcadores(redigida.peticao)
        )
        conferida = _conferir(ctx, caso, peca, versao, redigida, programa, da_peticao)
        if isinstance(conferida, _Descarte):
            return _descarte(caso, versao, conferida)

        aprovada = (
            not programa.divergencias
            and all(i.resposta == "passa" for i in conferida.itens)
            and all(c.resposta == "passa" for c in conferida.citacoes)
        )
        if aprovada:
            _gravar_aprovada(caso, versao, redigida, ctx)
            _atualizar_banco(caso, versao, redigida, oferecidos, ctx)
            return DesfechoBase(
                id=caso.id, situacao="aprovada", versao=versao, causa=None, motivo=None
            )
        _erros_apontados(caso, versao, redigida, oferecidos, conferida, ctx)
        motivo = _motivo(programa, conferida)
    return _descarte(caso, versoes, _Descarte("conteúdo", motivo or ""))


@dataclass(frozen=True)
class Conferida:
    """A conferência completa de uma petição já escrita (brief 036)."""

    aprovada: bool
    motivo: str  # os itens reprovados, ou por que não houve resposta


def conferir_peticao(
    ctx: _Contexto,
    caso: CasoBase,
    peca: str,
    versao: int,
    resposta: RespostaBase,
    programa: ResultadoProgramaBase,
    da_peticao: revisao_trechos.VariantesDaPeticao,
) -> Conferida:
    """A tarefa `base_conferencia` sobre uma petição pronta, como no `_caso`.

    Recusa ou resposta fora do formato duas vezes: não aprovada, com o porquê.
    """
    conferida = _conferir(ctx, caso, peca, versao, resposta, programa, da_peticao)
    if isinstance(conferida, _Descarte):
        return Conferida(aprovada=False, motivo=f"conferência sem resposta: {conferida.motivo}")
    sem_programa = ResultadoProgramaBase(divergencias=[], perguntas=programa.perguntas)
    motivo = _motivo(sem_programa, conferida)
    aprovada = all(i.resposta == "passa" for i in conferida.itens) and all(
        c.resposta == "passa" for c in conferida.citacoes
    )
    return Conferida(aprovada=aprovada, motivo="" if aprovada else motivo)


def _descarte(caso: CasoBase, versao: int, descarte: _Descarte) -> DesfechoBase:
    return DesfechoBase(
        id=caso.id,
        situacao="descartada",
        versao=versao,
        causa=descarte.causa,  # type: ignore[arg-type]
        motivo=descarte.motivo,
    )


def _gravar_aprovada(caso: CasoBase, versao: int, redigida: RespostaBase, ctx: _Contexto) -> None:
    arquivos = ctx.servicos.arquivos
    pasta = f"{ctx.pasta}/aprovadas"
    caminho = f"{pasta}/{caso.id}.md"
    if not arquivos.existe(caminho):
        texto = elementos.sem_marcadores(redigida.peticao)
        arquivos.gravar_texto(caminho, f"{MARCA}\n\n{texto}")
    marcada = f"{pasta}/{caso.id}_marcada.md"
    if not arquivos.existe(marcada):
        arquivos.gravar_texto(marcada, f"{MARCA}\n\n{redigida.peticao}")
    caminho_ficha = f"{pasta}/{caso.id}_ficha_escolha.json"
    if not arquivos.existe(caminho_ficha):
        arquivos.gravar_json(
            caminho_ficha,
            FichaEscolha(
                id=caso.id,
                tipo=caso.tipo,
                rotulo=caso.rotulo,
                area=caso.area,
                materia=caso.materia,
                tese=caso.tese,
                rito=caso.rito,
                polo=caso.polo,
                situacao_de_fato=caso.situacao_de_fato,
                quando_usar=redigida.quando_usar,
                quando_nao_usar=redigida.quando_nao_usar,
                fatos_a_substituir=list(redigida.fatos_a_substituir),
                pedidos=list(redigida.pedidos),
                versao_aprovada=versao,
                rodada=ctx.rodada,
                elementos=_codigos_presentes(redigida.peticao),
                versao_catalogo=ctx.catalogo_elementos.versao,
            ),
        )


def _codigos_presentes(peticao: str) -> list[str]:
    """Códigos na ordem da primeira aparição, sem repetir e sem `sem_codigo`."""
    vistos: list[str] = []
    for parte in elementos.ler_marcadores(peticao):
        if parte.codigo not in (None, elementos.SEM_CODIGO) and parte.codigo not in vistos:
            vistos.append(parte.codigo)
    return vistos


# ---------------------------------------------------------------------------
# Banco de exemplos (brief 033)
# ---------------------------------------------------------------------------


def _evento(
    ctx: _Contexto,
    caso: CasoBase,
    versao: int,
    exemplo: str,
    evento: EventoBanco,
    motivo: str = "",
    novo_exemplo: str | None = None,
    item: str | None = None,
) -> None:
    ctx.banco.registrar(
        EventoExemplo(
            exemplo=exemplo,
            evento=evento,
            rodada=ctx.rodada,
            caso=caso.id,
            versao=versao,
            motivo=motivo,
            novo_exemplo=novo_exemplo,
            item=item,
            quando=ctx.servicos.relogio(),
        )
    )


def _erros_apontados(
    caso: CasoBase,
    versao: int,
    redigida: RespostaBase,
    oferecidos: Sequence[ExemploElemento],
    conferida: RespostaConferenciaBase,
    ctx: _Contexto,
) -> None:
    """Item reprovado cujo trecho está numa parte com `base`: erro no exemplo da base."""
    ids = {e.id for e in oferecidos}
    partes = [p for p in elementos.ler_marcadores(redigida.peticao) if p.base in ids]
    for item in conferida.itens:
        trecho = elementos.normalizar(item.trecho)
        if item.resposta != "nao_passa" or not trecho:
            continue
        for parte in partes:
            if parte.base is not None and trecho in elementos.normalizar(parte.texto):
                motivo = f"{item.item}: {trecho}"
                _evento(ctx, caso, versao, parte.base, "erro_apontado", motivo, item=item.item)


def _atualizar_banco(
    caso: CasoBase,
    versao: int,
    redigida: RespostaBase,
    oferecidos: Sequence[ExemploElemento],
    ctx: _Contexto,
) -> None:
    """Cada parte da peça aprovada vira exemplo, ou uso do exemplo de base.

    Exemplo e evento já gravados não são gravados de novo: na retomada, o caso que já
    tem a aprovada não repete nada.
    """
    por_id = {e.id: e for e in oferecidos}
    citados: set[str] = set()
    for n, parte in enumerate(elementos.ler_marcadores(redigida.peticao), start=1):
        # Brief 047: petição conferida antes desta regra não leva ao banco norma fora da lista.
        if parte.codigo is None or ctx.normas.bloqueadas(parte.texto):
            continue
        base_ = por_id.get(parte.base) if parte.base is not None else None
        if base_ is not None:
            citados.add(base_.id)
            if elementos.normalizar(parte.texto) == elementos.normalizar(base_.texto):
                _evento(ctx, caso, versao, base_.id, "usado")
                continue
        novo = ExemploElemento(
            id=f"{parte.codigo}_{ctx.rodada}_{caso.id}_{n}",
            codigo=parte.codigo,
            tipo=caso.tipo,
            materia=caso.materia,
            tese=caso.tese,
            polo=caso.polo,
            bloco_titulo=parte.bloco_titulo,
            texto=parte.texto,
            rodada=ctx.rodada,
            caso=caso.id,
            versao_aprovada=versao,
            pai=base_.id if base_ is not None else None,
            versao_catalogo=ctx.catalogo_elementos.versao,
            criado_em=ctx.servicos.relogio(),
            variante=parte.variante,  # brief 038
            origem="ia_forte",  # brief 043
        )
        ctx.banco.gravar_exemplo(novo)
        _evento(ctx, caso, versao, novo.id, "criado")
        if base_ is not None:
            _evento(ctx, caso, versao, base_.id, "adaptado", novo_exemplo=novo.id)
    ignoradas: list[RecusaExemplo] = []
    for recusa in redigida.recusas:
        if recusa.exemplo in por_id:
            citados.add(recusa.exemplo)
            _evento(ctx, caso, versao, recusa.exemplo, "recusado", recusa.motivo)
        else:
            ignoradas.append(recusa)
    for e in oferecidos:
        if e.id not in citados:
            _evento(ctx, caso, versao, e.id, "recusado", "não usado, sem motivo")
    caminho = f"{ctx.pasta}/{caso.id}_recusas_ignoradas.json"
    if ignoradas and not ctx.servicos.arquivos.existe(caminho):
        ctx.servicos.arquivos.gravar_json(caminho, RecusasIgnoradasBase(recusas=ignoradas))


# ---------------------------------------------------------------------------
# Relatório
# ---------------------------------------------------------------------------


def sortear(aprovados: Sequence[str], numeros: ConfigBase) -> list[str]:
    """Os casos aprovados para leitura opcional, com a semente fixa do config."""
    gerador = random.Random(numeros.semente_do_sorteio)
    ordenados = sorted(aprovados)
    return sorted(gerador.sample(ordenados, min(numeros.lidos_no_sorteio, len(ordenados))))


def _linha(caso: CasoBase, desfecho: DesfechoBase | None) -> str:
    if desfecho is None:
        return f"- {caso.id}: ainda não rodado"
    if desfecho.situacao == "aprovada":
        return f"- {caso.id}: aprovada na versão {desfecho.versao}"
    motivo = (desfecho.motivo or "").strip().replace("\n", " ")
    return f"- {caso.id}: descartada ({desfecho.causa}) na versão {desfecho.versao}: {motivo}"


def _relatorio(ctx: _Contexto, casos: Sequence[CasoBase], execucao: Execucao | None = None) -> str:
    arquivos = ctx.servicos.arquivos
    desfechos = {
        c.id: arquivos.ler_json(f"{ctx.pasta}/{c.id}_desfecho.json", DesfechoBase)
        for c in casos
        if arquivos.existe(f"{ctx.pasta}/{c.id}_desfecho.json")
    }
    custo = sum(
        c.custo_milionesimos for c in ctx.servicos.registro.chamadas() if c.rodada == ctx.rodada
    )
    aprovados = [i for i, d in desfechos.items() if d.situacao == "aprovada"]
    numeros = ctx.servicos.config.geral.base
    linhas = [
        f"# Base de petições-modelo — rodada {ctx.rodada}",
        "",
        f"- Aprovadas: {len(aprovados)}; descartadas: "
        f"{sum(d.situacao == 'descartada' for d in desfechos.values())}; "
        f"ainda não rodadas: {len(casos) - len(desfechos)}.",
        f"- Custo da rodada: US$ {custo / MILIONESIMOS_POR_DOLAR:.2f} "
        f"(somado de `saida/registro/chamadas.jsonl`).",
        "",
        "## Casos",
        "",
        *(_linha(c, desfechos.get(c.id)) for c in casos),
        "",
        f"## Leitura opcional (sorteio com a semente {numeros.semente_do_sorteio})",
        "",
        *(f"- {i}: `aprovadas/{i}.md`" for i in sortear(aprovados, numeros)),
        "",
        *_secao_banco(ctx, casos),
        *variantes.cobertura_em_markdown(variantes.cobertura(arquivos)),  # brief 038
        *_secao_trocas(ctx, desfechos),
        *_secao_reprovadas(ctx, casos),
        *_secao_sugestoes(execucao),
    ]
    nome = "relatorio.md"
    numero = 1
    while arquivos.existe(f"{ctx.pasta}/{nome}"):
        numero += 1
        nome = f"relatorio_{numero}.md"
    caminho = f"{ctx.pasta}/{nome}"
    arquivos.gravar_texto(caminho, "\n".join(linhas))
    return caminho


def _secao_banco(ctx: _Contexto, casos: Sequence[CasoBase]) -> list[str]:
    eventos = [e for e in ctx.banco.eventos() if e.rodada == ctx.rodada]
    exemplos = ctx.banco.exemplos()

    def conta(nome: str) -> int:
        return sum(e.evento == nome for e in eventos)

    linhas = [
        "## Banco de exemplos",
        "",
        f"- Exemplos criados: {conta('criado')}",
        f"- Exemplos usados: {conta('usado')}",
        f"- Exemplos adaptados: {conta('adaptado')}",
        f"- Exemplos recusados: {conta('recusado')}",
        f"- Erros apontados: {conta('erro_apontado')}",
        f"- Partes sem_codigo: "
        f"{sum(e.codigo == elementos.SEM_CODIGO and e.rodada == ctx.rodada for e in exemplos)}",
        "- Obrigatórios sem exemplo no banco:",
    ]
    for mapa_tipo in ctx.mapa.tipos:
        com_exemplo = {e.codigo for e in exemplos if e.tipo == mapa_tipo.tipo}
        faltam = [c for c in mapa_tipo.obrigatorios if c not in com_exemplo]
        linhas.append(f"  - {mapa_tipo.tipo}: {', '.join(faltam) or 'nenhum'}")
    linhas.append("- Recusas de exemplo não oferecido (ignoradas):")
    ignoradas = []
    for caso in casos:
        caminho = f"{ctx.pasta}/{caso.id}_recusas_ignoradas.json"
        if ctx.servicos.arquivos.existe(caminho):
            lidas = ctx.servicos.arquivos.ler_json(caminho, RecusasIgnoradasBase).recusas
            ignoradas += [f"  - {caso.id}: {r.exemplo} ({r.motivo})" for r in lidas]
    return [*linhas, *(ignoradas or ["  - nenhuma"]), ""]


def _secao_sugestoes(execucao: Execucao | None) -> list[str]:
    """Brief 037: as sugestões de elemento desta execução e os trechos que ficaram sem."""
    linhas = ["## Sugestões de elemento (a validar na página de revisão)", ""]
    sugestoes = execucao.sugestoes if execucao else []
    sem = execucao.sem_sugestao if execucao else []
    linhas += [f"- {s}" for s in sugestoes] or ["- nenhuma nova"]
    linhas += [f"- {trecho}: sem sugestão ({porque})" for trecho, porque in sem]
    return [*linhas, ""]


def _redacao_respondida(caso: str, versao: int, ctx: _Contexto) -> RespostaBase | None:
    """A última resposta de redação da versão que veio no formato."""
    arquivos = ctx.servicos.arquivos
    lida: RespostaBase | None = None
    for serie in itertools.count(1):
        peca = f"{ctx.rodada}_{caso}{_sufixo(serie)}"
        nomes = [nome_do_pedido(peca, versao, TAREFA_REDACAO, t) for t in (1, 2)]
        for nome in nomes:
            if arquivos.existe(f"{RESPOSTAS}/{nome}.json"):
                try:
                    lida = RespostaBase.model_validate_json(_conteudo(ctx, nome))
                except ValidationError:
                    continue
        if not arquivos.existe(f"{PEDIDOS}/{nomes[0]}.json"):
            return lida
    raise AssertionError("inalcançável")


def _secao_trocas(ctx: _Contexto, desfechos: Mapping[str, DesfechoBase]) -> list[str]:
    """Brief 043, A35: onde o redator usou outra variante que não a pedida, e por quê."""
    linhas = ["## Trocas de variante", ""]
    for id_, desfecho in desfechos.items():
        if desfecho.versao is None:
            continue
        redigida = _redacao_respondida(id_, desfecho.versao, ctx)
        for t in redigida.trocas_de_variante if redigida else []:
            linhas.append(
                f"- {id_}, {t.codigo}: pedida {t.pedida}, usada {t.usada}: {_numa_linha(t.motivo)}"
            )
    if len(linhas) == 2:
        linhas.append("- nenhuma")
    return [*linhas, ""]


def _numa_linha(texto: str) -> str:
    return " ".join(texto.split())


def _secao_reprovadas(ctx: _Contexto, casos: Sequence[CasoBase]) -> list[str]:
    linhas = ["## Reprovadas pelo responsável", ""]
    for caso in casos:
        caminho = _nota_de_reprovacao(ctx.pasta, caso.id)
        if ctx.servicos.arquivos.existe(caminho):
            texto = ctx.servicos.arquivos.ler_texto(caminho)
            # Brief 043: o motivo inteiro, também com mais de uma linha.
            motivo = texto.split(PREFIXO_MOTIVO, 1)[-1].rsplit(f"\n{PREFIXO_EXEMPLOS}", 1)[0]
            motivo = motivo.replace("\n", "\n  ")
            linhas.append(f"- {caso.id}: {motivo}")
    if len(linhas) == 2:
        linhas.append("- nenhuma")
    return [*linhas, ""]


# ---------------------------------------------------------------------------
# Reprovação pelo responsável (brief 033)
# ---------------------------------------------------------------------------

PREFIXO_MOTIVO = "- Motivo: "
PREFIXO_EXEMPLOS = "- Exemplos retirados do banco: "


def _nota_de_reprovacao(pasta: str, caso: str) -> str:
    return f"{pasta}/aprovadas/{caso}_reprovada_pelo_responsavel.md"


@dataclass(frozen=True)
class Reprovacao:
    nota: str
    exemplos: list[str]
    nova: bool  # False: a peça já estava reprovada, e nada foi gravado


def reprovar(rodada: str, caso_id: str, motivo: str, servicos: Servicos) -> Reprovacao:
    """Retira do banco os exemplos de uma peça aprovada que o responsável reprovou.

    Não chama a API. Marca com `reprovado_pelo_responsavel` os exemplos criados pela
    peça e os que ela usou sem mudança; os arquivos da peça ficam onde estão.
    """
    if not RODADA.match(rodada):
        raise ErroBase(f"rodada {rodada!r}: começa com b e tem dois dígitos (b01, b02...)")
    if not motivo.strip():
        raise ErroBase("--reprovar exige --motivo com texto")
    arquivos = servicos.arquivos
    pasta = f"{PASTA}/{rodada}"
    if not arquivos.existe(f"{pasta}/aprovadas/{caso_id}.md"):
        raise ErroBase(f"{caso_id}: não há peça aprovada na rodada {rodada}")
    nota = _nota_de_reprovacao(pasta, caso_id)
    if arquivos.existe(nota):
        return Reprovacao(nota=nota, exemplos=[], nova=False)
    ficha = arquivos.ler_json(f"{pasta}/aprovadas/{caso_id}_ficha_escolha.json", FichaEscolha)
    banco = elementos.Banco(arquivos)
    alvo = [e.id for e in banco.exemplos() if e.rodada == rodada and e.caso == caso_id]
    alvo += [
        e.exemplo
        for e in banco.eventos()
        if e.evento == "usado" and e.rodada == rodada and e.caso == caso_id
    ]
    alvo = list(dict.fromkeys(alvo))
    agora = servicos.relogio()
    for exemplo in alvo:
        banco.registrar(
            EventoExemplo(
                exemplo=exemplo,
                evento="reprovado_pelo_responsavel",
                rodada=rodada,
                caso=caso_id,
                versao=ficha.versao_aprovada,
                motivo=motivo.strip(),
                novo_exemplo=None,
                item=None,
                quando=agora,
            )
        )
    arquivos.gravar_texto(
        nota,
        f"# {caso_id} reprovada pelo responsável\n\n"
        f"- Data: {agora.date().isoformat()}\n"
        f"{PREFIXO_MOTIVO}{motivo.strip()}\n"
        f"{PREFIXO_EXEMPLOS}{', '.join(alvo) or 'nenhum'}\n",
    )
    return Reprovacao(nota=nota, exemplos=alvo, nova=True)


# ---------------------------------------------------------------------------
# Comando
# ---------------------------------------------------------------------------


def contexto(rodada: str, servicos: Servicos) -> _Contexto:
    """O contexto dos pedidos de uma rodada (brief 036: também para a atualização)."""
    return _contexto(rodada, servicos)


def _contexto(rodada: str, servicos: Servicos, estimativa: bool = False) -> _Contexto:
    if servicos.api_claude is None and not estimativa:
        raise ErroBase("sem a chave da API (variável ANTHROPIC_API_KEY)")
    arquivos = servicos.arquivos
    return _Contexto(
        rodada=rodada,
        servicos=servicos,
        api_ou_nada=servicos.api_claude,
        tabela=arquivos.ler_json(TABELA, TabelaNormas),
        normas=citacoes.normas(arquivos),
        termos=arquivos.ler_json(TERMOS, TermosInequivocos),
        campos=ler_campos(arquivos),
        enderecamentos=enderecamento.ler(arquivos),
        catalogo=arquivos.ler_json(CATALOGO, CatalogoTipos),
        catalogo_elementos=elementos.ler_catalogo_gravado(arquivos),
        mapa=elementos.ler_mapa(arquivos),
        banco=elementos.Banco(arquivos),
        correcoes=guardrails.guardrails_vigentes(arquivos),
        completador=citacao_completa.ler(arquivos) if _com_a_regra(rodada, arquivos) else None,
    )


def _caminho_da_marca(rodada: str) -> str:
    return f"{PASTA}/{rodada}/marca_da_rodada.json"


def _com_a_regra(rodada: str, arquivos: Arquivos) -> bool:
    """Brief 061: a rodada aberta com a regra das citações, ou que ainda não pediu nada."""
    caminho = _caminho_da_marca(rodada)
    if arquivos.existe(caminho):
        return arquivos.ler_json(caminho, MarcaDaRodadaBase).citacao_completa
    return not arquivos.listar(PEDIDOS, f"{rodada}_*.json")


def _marcar(ctx: _Contexto) -> None:
    """Antes do primeiro pedido da rodada."""
    arquivos, caminho = ctx.servicos.arquivos, _caminho_da_marca(ctx.rodada)
    if ctx.completador is not None and not arquivos.existe(caminho):
        quando = ctx.servicos.relogio()
        arquivos.gravar_json(
            caminho,
            MarcaDaRodadaBase(rodada=ctx.rodada, citacao_completa=True, quando=quando),
        )


def _rodar_casos(
    ctx: _Contexto,
    casos: Sequence[CasoBase],
    motivos: dict[str, str],
    avisar: Callable[[str], None],
    no_relatorio: Sequence[CasoBase],
) -> Execucao:
    arquivos = ctx.servicos.arquivos
    _marcar(ctx)
    execucao = Execucao()
    for caso in casos:
        caminho = f"{ctx.pasta}/{caso.id}_desfecho.json"
        if arquivos.existe(caminho):
            execucao.desfechos[caso.id] = arquivos.ler_json(caminho, DesfechoBase)
            continue
        try:
            desfecho = _caso(caso, ctx, motivos.get(caso.id))
        except _Parada as parada:
            execucao.parada = parada.situacao
            avisar(f"{caso.id}: parado ({parada.situacao}); rode o comando de novo para retomar")
            return execucao
        arquivos.gravar_json(caminho, desfecho)
        execucao.desfechos[caso.id] = desfecho
        avisar(_linha(caso, desfecho)[2:])
        if desfecho.situacao == "aprovada":
            # Brief 037: trecho sem elemento ganha uma sugestão da IA, a validar.
            try:
                feita = sugestao_elemento.sugerir_peticao(ctx.rodada, caso.id, ctx.servicos)
            except revisao_trechos.Parada as parada:
                execucao.parada = parada.situacao
                avisar(
                    f"{caso.id}: sugestão de elemento parada ({parada.situacao}); "
                    f"rode `elementos --sugerir --rodada {ctx.rodada}` para retomar"
                )
                return execucao
            execucao.sugestoes += [s for s in feita.sugestoes if s not in execucao.sugestoes]
            execucao.sem_sugestao += feita.sem_sugestao
            for id_ in dict.fromkeys(feita.sugestoes):
                avisar(f"{caso.id}: sugestão de elemento {id_}, a validar na página")
    execucao.relatorio = _relatorio(ctx, no_relatorio, execucao)
    # Brief 035: as aprovadas vão para a pasta de aprovação, com o formulário.
    if any(d.situacao == "aprovada" for d in execucao.desfechos.values()):
        execucao.pasta_de_aprovacao = str(revisao_trechos.preparar(ctx.rodada, ctx.servicos).pasta)
    return execucao


def rodar(
    rodada: str,
    escolhidos: Sequence[str] | None,
    servicos: Servicos,
    avisar: Callable[[str], None] = lambda linha: None,
) -> Execucao:
    if not RODADA.match(rodada):
        raise ErroBase(f"rodada {rodada!r}: começa com b e tem dois dígitos (b01, b02...)")
    todos = ler_casos(servicos.arquivos)
    ids = [c.id for c in todos]
    if escolhidos is not None:
        desconhecidos = [i for i in escolhidos if i not in ids]
        if desconhecidos or not escolhidos:
            raise ErroBase(f"caso desconhecido: {', '.join(desconhecidos) or '(nenhum)'}")
    casos = [c for c in todos if escolhidos is None or c.id in escolhidos]
    cobertura = [c.caso for c in casos_de_cobertura(servicos.arquivos, rodada)]  # brief 038
    return _rodar_casos(_contexto(rodada, servicos), casos, {}, avisar, [*todos, *cobertura])


# ---------------------------------------------------------------------------
# Cobertura das variantes (brief 038, seção 3)
# ---------------------------------------------------------------------------


def montar_cobertura(arquivos: Arquivos) -> list[CasoCobertura]:
    """Um caso para cada combinação (elemento, variante, tipo) sem petição aprovada: a
    cópia do caso aprovado do mesmo tipo com menos petições (no empate, o de menor id),
    com o id `<id>-<variante>` e a variante pedida. Sem caso aprovado do tipo, nada."""
    por_original: dict[str, int] = {}
    for _, ficha in atualizacao.peticoes(arquivos):
        original = ficha.id.split("-", 1)[0]
        por_original[original] = por_original.get(original, 0) + 1
    casos = ler_casos(arquivos)
    novos: list[CasoCobertura] = []
    for linha in variantes.cobertura(arquivos):
        if not linha.falta:
            continue
        candidatos = [c for c in casos if c.tipo == linha.tipo and c.id in por_original]
        if not candidatos:
            continue
        origem = min(candidatos, key=lambda c: (por_original[c.id], c.id))
        por_original[origem.id] += 1
        novos.append(
            CasoCobertura(
                caso=origem.model_copy(update={"id": f"{origem.id}-{linha.variante}"}),
                codigo=linha.codigo,
                variante=linha.variante,
            )
        )
    return novos


def custo_de_conferir(caso: CasoBase, resposta: RespostaBase, servicos: Servicos) -> int:
    """Brief 043: o custo pessimista de um envio da conferência de uma petição escrita,
    com todas as perguntas do revisor que podem valer para ela."""
    ctx = _contexto("estimativa", servicos, estimativa=True)
    return _custo_de_conferir(caso, resposta, ctx)


def _custo_de_conferir(caso: CasoBase, resposta: RespostaBase, ctx: _Contexto) -> int:
    do_revisor = revisao_trechos.perguntas_do_alcance(
        ctx.correcoes, caso.tipo, ctx.mapa_do_tipo(caso.tipo)
    )
    partes = _partes_da_conferencia(caso, resposta, [], do_revisor, ctx)
    return atualizacao.custo_previsto(
        ctx.servicos, TAREFA_CONFERENCIA, partes, RespostaConferenciaBase
    )


def _estimar_cobertura(casos: Sequence[CasoCobertura], servicos: Servicos) -> tuple[int, int]:
    """(envios, custo pessimista): as versões todas, cada pedido com o segundo, e a
    sugestão de elemento da petição aprovada. A petição ainda não escrita conta o tamanho
    da maior aprovada do mesmo tipo (brief 043)."""
    ctx = _contexto("estimativa", servicos, estimativa=True)
    versoes = servicos.config.geral.base.versoes
    chamadas = custo = 0
    for c in casos:
        caso = c.caso
        do_tipo = [
            (atualizacao.versao_atual(servicos.arquivos, r, f.id).marcada, f)
            for r, f in atualizacao.peticoes(servicos.arquivos)
            if f.tipo == caso.tipo
        ]
        maior, ficha = max(do_tipo, key=lambda par: len(par[0]))
        mapa_tipo = ctx.mapa_do_tipo(caso.tipo)
        exemplos = ctx.banco.escolher(
            caso.tipo, caso.materia, mapa_tipo, servicos.config.geral.banco
        )
        redacao = {
            **_partes_da_redacao(caso, [], ctx),
            "conteudo": elementos.banco_em_markdown(exemplos, ctx.banco, ctx.catalogo_elementos),
        }
        custo += (
            versoes
            * atualizacao.TENTATIVAS
            * (
                atualizacao.custo_previsto(servicos, TAREFA_REDACAO, redacao, RespostaBase)
                + _custo_de_conferir(caso, atualizacao.para_conferir(maior, ficha), ctx)
            )
        )
        custo += sugestao_elemento.custo_de_sugerir(ficha, maior, servicos)
        chamadas += (2 * versoes + 1) * atualizacao.TENTATIVAS
    return chamadas, custo


def _fora_da_cobertura(casos: Sequence[CasoCobertura], arquivos: Arquivos) -> list[str]:
    """Brief 043, A33: o que falta cobrir e a cobertura já montada da rodada não tem."""
    montados = {(c.codigo, c.variante, c.caso.tipo) for c in casos}
    return [
        f"{c.variante} em {c.caso.tipo}"
        for c in montar_cobertura(arquivos)
        if (c.codigo, c.variante, c.caso.tipo) not in montados
    ]


def cobrir_variantes(
    rodada: str,
    servicos: Servicos,
    confirmar: Callable[[int, int], bool] = lambda chamadas, custo: True,
    avisar: Callable[[str], None] = lambda linha: None,
) -> Execucao | None:
    """`base --rodada bNN --cobrir-variantes`: monta e roda os casos de cobertura.

    Os casos ficam em `saida/base/<rodada>/casos_cobertura.json`, gravado uma vez, depois
    da confirmação; a retomada roda os que ainda não têm desfecho. None: sem confirmação.
    """
    if not RODADA.match(rodada):
        raise ErroBase(f"rodada {rodada!r}: começa com b e tem dois dígitos (b01, b02...)")
    arquivos = servicos.arquivos
    caminho = f"{PASTA}/{rodada}/{COBERTURA}"
    gravados = arquivos.existe(caminho)
    casos = casos_de_cobertura(arquivos, rodada) if gravados else montar_cobertura(arquivos)
    pendentes = [
        c for c in casos if not arquivos.existe(f"{PASTA}/{rodada}/{c.caso.id}_desfecho.json")
    ]
    fora = _fora_da_cobertura(casos, arquivos) if gravados else []
    if not pendentes:
        return Execucao(fora_da_cobertura=fora)
    avisar(f"{len(pendentes)} caso(s) de cobertura a rodar")
    if not confirmar(*_estimar_cobertura(pendentes, servicos)):
        return None
    if not gravados:
        arquivos.gravar_json(caminho, CasosCobertura(casos=casos))
    for c in pendentes:
        avisar(f"{c.caso.id}: cobre {c.variante} em {c.caso.tipo}")
    todos = [*ler_casos(arquivos), *(c.caso for c in casos)]
    execucao = _rodar_casos(
        _contexto(rodada, servicos), [c.caso for c in pendentes], {}, avisar, todos
    )
    execucao.fora_da_cobertura = fora
    return execucao


def _pedida_por_refazer(arquivos: Arquivos, rodada: str, caso: str) -> bool:
    """O primeiro pedido de redação do caso leva as correções a cumprir no `motivo`."""
    nome = nome_do_pedido(f"{rodada}_{caso}", 1, TAREFA_REDACAO, 1)
    caminho = f"{PEDIDOS}/{nome}.json"
    return arquivos.existe(caminho) and any(
        p.nome == "motivo" for p in arquivos.ler_json(caminho, Pedido).partes
    )


def refazer(
    rodada: str, servicos: Servicos, avisar: Callable[[str], None] = lambda linha: None
) -> Execucao:
    """Refaz, numa rodada nova, as petições da lista "a refazer" (brief 035, seção 6).

    Cada uma recebe no `motivo` do primeiro pedido as correções que violou. A lista só
    baixa quando a nova for aprovada. Brief 043: entram também os casos de cobertura; e a
    rodada em que o caso já foi rodado por outro comando, ou já foi refeito e descartado,
    é recusada, porque nada seria pedido de novo.
    """
    if not RODADA.match(rodada):
        raise ErroBase(f"rodada {rodada!r}: começa com b e tem dois dígitos (b01, b02...)")
    arquivos = servicos.arquivos
    abertas = revisao_trechos.a_refazer_abertas(arquivos)
    origens = sorted({r for r, _ in abertas})
    if rodada in origens:
        raise ErroBase(f"a rodada {rodada} tem petição a refazer; use uma rodada nova")
    violadas: dict[str, list[str]] = {}
    for (_, caso_id), ids in sorted(abertas.items()):
        lista = violadas.setdefault(caso_id, [])
        lista += [i for i in ids if i not in lista]
    casos = [c for c in ler_casos(arquivos) if c.id in violadas]
    casos += [caso_por_id(arquivos, i) for i in violadas if i not in {c.id for c in casos}]
    if not casos:
        return Execucao()
    feitos = [c for c in casos if arquivos.existe(f"{PASTA}/{rodada}/{c.id}_desfecho.json")]
    de_outro_comando = [c.id for c in feitos if not _pedida_por_refazer(arquivos, rodada, c.id)]
    aprovadas = [
        c.id
        for c in feitos
        if arquivos.ler_json(f"{PASTA}/{rodada}/{c.id}_desfecho.json", DesfechoBase).situacao
        == "aprovada"
    ]
    if de_outro_comando or (len(feitos) == len(casos) and not aprovadas):
        raise ErroBase(
            f"a rodada {rodada} já rodou {', '.join(de_outro_comando or [c.id for c in feitos])}; "
            "use uma rodada nova"
        )
    ctx = _contexto(rodada, servicos)
    motivos = {
        c.id: revisao_trechos.motivo_de_refazer(violadas[c.id], ctx.correcoes) for c in casos
    }
    execucao = _rodar_casos(ctx, casos, motivos, avisar, casos)
    for (origem, caso_id), _ in sorted(abertas.items()):
        desfecho = execucao.desfechos.get(caso_id)
        if desfecho is not None and desfecho.situacao == "aprovada":
            revisao_trechos.registrar_refeita(arquivos, origem, caso_id, rodada, servicos.relogio())
    return execucao
