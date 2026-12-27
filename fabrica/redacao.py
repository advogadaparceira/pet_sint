"""Redação (ARQUITETURA §5.5 e §7.1; brief 016).

`EtapaRedacao` segue a interface fixa das etapas (registro de decisão 002): `pedir`
grava o pedido ao redator da classe do tipo, com as partes na ordem fixa
(instruções, estrutura montada, trecho da tabela, ficha e, na refação, o motivo);
`receber` grava o rascunho com a marca no topo e os metadados de origem. Nunca
espera resposta. O texto enviado ao redator é lido de `instrucoes/redacao.md`.

Brief 046: depois da estrutura vão as correções e os modelos aprovados pelo responsável
que valem na rodada, e o conteúdo do bloco Endereçamento é escrito pelo programa.

Brief 061: o programa completa as citações (a lei, com o número) antes da conferência.
"""

from __future__ import annotations

from typing import Any

from fabrica import enderecamento, estado, estruturas, revisao_fabrica
from fabrica.comum import normalizacao as norm
from fabrica.comum.formatos import (
    CatalogoTipos,
    EstruturaMontada,
    Ficha,
    Rascunho,
    Resposta,
    TabelaNormas,
)
from fabrica.conferencia import regras
from fabrica.conferencia.regras import MARCA
from fabrica.estado import RefPeca, Servicos

INSTRUCAO = "instrucoes/redacao.md"
FICHAS = "saida/fichas"
RASCUNHOS = "saida/rascunhos"
RESPOSTAS = "saida/respostas"
CATALOGO = "dados/catalogo/tipos.json"
TABELA = "dados/normas/tabela_normas.json"


class ErroRedacao(Exception):
    """Versão fora do limite ou tipo fora do catálogo."""


def caminho_ficha(peca: RefPeca) -> str:
    return f"{FICHAS}/{peca.id}.json"


def caminho_estrutura(peca: RefPeca) -> str:
    return f"{estruturas.PASTA}/{peca.tipo}_estrutura.json"


def caminho_rascunho(peca: RefPeca) -> str:
    return f"{RASCUNHOS}/{peca.nome_versao}.md"


def caminho_metadados(peca: RefPeca) -> str:
    return f"{RASCUNHOS}/{peca.nome_versao}.json"


def tarefa_do_tipo(tipo: str, servicos: Servicos) -> str:
    catalogo = servicos.arquivos.ler_json(CATALOGO, CatalogoTipos)
    for item in catalogo.tipos:
        if item.nome_curto == tipo:
            return item.tarefa_redacao
    raise ErroRedacao(f"tipo {tipo} fora do catálogo {CATALOGO}")


def _conferir_versao(peca: RefPeca, servicos: Servicos) -> None:
    maxima = servicos.config.geral.volume.versoes_maximas
    if not 1 <= peca.versao <= maxima:
        raise ErroRedacao(f"{peca.nome_versao}: a versão vai de 1 a {maxima}")


def estrutura_da_peca(peca: RefPeca, servicos: Servicos) -> EstruturaMontada:
    return servicos.arquivos.ler_json(caminho_estrutura(peca), EstruturaMontada)


def com_enderecamento(peticao: str, formula: str, montada: EstruturaMontada) -> str:
    """Brief 046: a petição com a fórmula no lugar do conteúdo do bloco Endereçamento; sem
    o bloco, como chegou (a conferência acusa o que falta)."""
    bloco = next((b for b in montada.blocos if b.nome == regras.BLOCO_ENDERECAMENTO), None)
    if bloco is None:
        return peticao
    linhas = peticao.split("\n")
    com_titulo = [i for i, linha in enumerate(linhas) if regras.titulos(linha)]
    for n, i in enumerate(com_titulo):
        if norm.comparavel(regras.titulos(linhas[i])[0]) == norm.comparavel(bloco.titulo):
            fim = com_titulo[n + 1] if n + 1 < len(com_titulo) else len(linhas)
            return "\n".join([*linhas[: i + 1], "", formula, "", *linhas[fim:]])
    return peticao


def partes_do_pedido(peca: RefPeca, servicos: Servicos) -> dict[str, str]:
    """As partes do pedido, na ordem fixa."""
    arquivos = servicos.arquivos
    tabela = arquivos.ler_json(TABELA, TabelaNormas)
    geral = servicos.config.geral
    trecho = estruturas.trecho_da_tabela(
        tabela,
        peca.tipo,  # type: ignore[arg-type]
        geral.trecho.teto_tokens,
        divisor=geral.api.divisor_caracteres_por_token,
    )
    ficha = arquivos.ler_json(caminho_ficha(peca), Ficha).root
    validacoes = revisao_fabrica.validacoes_em_markdown(peca, ficha, servicos)  # brief 046
    partes = {
        "instrucoes": arquivos.ler_texto(INSTRUCAO),
        "estrutura": arquivos.ler_texto(caminho_estrutura(peca)) + validacoes,
        "trecho": trecho.texto,
        "ficha": arquivos.ler_texto(caminho_ficha(peca)),
    }
    motivo = estado.motivo_da_refacao(peca, arquivos)
    if motivo is not None:
        partes["motivo"] = motivo
    return partes


class EtapaRedacao:
    nome = "redacao"

    def aplica(self, peca: RefPeca, servicos: Servicos) -> bool:
        return peca.copia is None and servicos.arquivos.existe(caminho_ficha(peca))

    def arquivo_resultado(self, peca: RefPeca) -> str:
        return caminho_rascunho(peca)

    def pedir(self, peca: RefPeca, servicos: Servicos) -> str | None:
        _conferir_versao(peca, servicos)
        partes = partes_do_pedido(peca, servicos)
        if servicos.api_claude is None:
            raise estado.ErroServicos(
                "a variável de ambiente ANTHROPIC_API_KEY não está definida: "
                "o passo precisa da API da Claude. Defina a variável e rode de novo."
            )
        return servicos.api_claude.gravar_pedido(
            rodada=peca.rodada,
            peca=peca.id,
            versao=peca.versao,
            tarefa=tarefa_do_tipo(peca.tipo, servicos),
            partes=partes,
            modelo_resposta=None,
        )

    def receber(self, peca: RefPeca, resposta: Any, servicos: Servicos) -> str | None:
        _conferir_versao(peca, servicos)
        if not isinstance(resposta, Resposta):
            raise ErroRedacao(f"{peca.nome_versao}: resposta da redação fora do esperado")
        arquivos = servicos.arquivos
        rito = arquivos.ler_json(caminho_ficha(peca), Ficha).root.processo.rito
        formula = enderecamento.formula_do_rito(rito, enderecamento.ler(arquivos))
        peticao = com_enderecamento(resposta.conteudo, formula, estrutura_da_peca(peca, servicos))
        completador = revisao_fabrica.completador_da_rodada(peca.rodada, arquivos)
        if completador is not None:  # brief 061: a resposta fica guardada como chegou
            peticao = completador.completar(peticao, peticao=peticao).texto
        arquivos.gravar_texto(caminho_rascunho(peca), f"{MARCA}\n\n{peticao}")
        arquivos.gravar_json(
            caminho_metadados(peca),
            Rascunho(
                peca=peca.id,
                versao=peca.versao,
                ficha=caminho_ficha(peca),
                estrutura=caminho_estrutura(peca),
                versao_instrucoes=arquivos.impressao(INSTRUCAO),
                modelo=resposta.modelo,
                tarefa=tarefa_do_tipo(peca.tipo, servicos),  # type: ignore[arg-type]
                resposta=f"{RESPOSTAS}/{resposta.pedido}.json",
                motivo_refacao=estado.motivo_da_refacao(peca, arquivos),
            ),
        )
        return None
