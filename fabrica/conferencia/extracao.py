"""Extração da peça pelo Haiku (ARQUITETURA §2.3 e §5.6; brief 017).

`EtapaExtracao` grava o pedido com a instrução de `instrucoes/extracao.md`, o
rascunho e a lista de naturezas de pedido do tipo, com o esquema de `Extracao`.
A resposta válida vira `saida/conferencias/<peça>_v<k>_extracao.json`; a resposta
fora do esquema volta "fora do formato", sem conserto. A extração não recebe a ficha.
O modelo aponta e o programa confere (brief 042): texto extraído que não está na peça
também é "fora do formato", e a ocorrência diz qual foi.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any, get_args

from pydantic import ValidationError

from fabrica.comum import normalizacao as norm
from fabrica.comum.formatos import (
    CatalogoTipos,
    Extracao,
    NaturezaEmbargos,
    NaturezaInicial,
    NaturezaManifestacao,
    Ocorrencia,
    Resposta,
    TipoCatalogo,
)
from fabrica.estado import FORA_DO_FORMATO, ErroServicos, RefPeca, Servicos

INSTRUCAO = "instrucoes/extracao.md"
CONFERENCIAS = "saida/conferencias"
RASCUNHOS = "saida/rascunhos"
FICHAS = "saida/fichas"
CATALOGO = "dados/catalogo/tipos.json"
TRECHO_NAO_ACHADO = "trecho_nao_achado"  # causa da ocorrência (brief 042)
NATUREZAS: dict[str, tuple[str, ...]] = {
    "peticao_inicial_jec": get_args(NaturezaInicial),
    "embargos_declaracao": get_args(NaturezaEmbargos),
    "manifestacao_ar_negativo": get_args(NaturezaManifestacao),
}


class ErroConferencia(Exception):
    """Arquivo da conferência que falta ou tipo fora do catálogo."""


def caminho_rascunho(peca: RefPeca) -> str:
    return f"{RASCUNHOS}/{peca.nome_versao}.md"


def caminho_ficha(peca: RefPeca) -> str:
    """A ficha da peça; a cópia do teste dos conferentes usa a da sua original."""
    return f"{FICHAS}/{peca.rodada}_{peca.tipo}_{peca.numero:03d}.json"


def caminho_etapa(peca: RefPeca, etapa: str) -> str:
    return f"{CONFERENCIAS}/{peca.nome_versao}_{etapa}.json"


def tipo_do_catalogo(tipo: str, servicos: Servicos) -> TipoCatalogo:
    for item in servicos.arquivos.ler_json(CATALOGO, CatalogoTipos).tipos:
        if item.nome_curto == tipo:
            return item
    raise ErroConferencia(f"tipo {tipo} fora do catálogo {CATALOGO}")


def api(servicos: Servicos) -> Any:
    if servicos.api_claude is None:
        raise ErroServicos(
            "a variável de ambiente ANTHROPIC_API_KEY não está definida: "
            "o passo precisa da API da Claude. Defina a variável e rode de novo."
        )
    return servicos.api_claude


def trechos_fora_da_peca(
    peca: RefPeca, etapa: str, trechos: Iterable[tuple[str, str]], servicos: Servicos
) -> bool:
    """Se algum trecho (rótulo, texto) não está na peça; a ocorrência diz quais."""
    rascunho = servicos.arquivos.ler_texto(caminho_rascunho(peca))
    faltam = [f"{r} {t!r}" for r, t in trechos if not norm.esta_na_peca(t, rascunho)]
    if faltam:
        agora = servicos.relogio()
        servicos.registro.ocorrencia(
            Ocorrencia(
                tipo="pausa",
                causa=TRECHO_NAO_ACHADO,
                inicio=agora,
                fim=agora,
                peca=peca.nome_versao,
                rodada=peca.rodada,
                detalhe=f"{etapa}: não está na peça: {'; '.join(faltam)}",
            )
        )
    return bool(faltam)


def _textos(extraida: Extracao) -> list[tuple[str, str]]:
    """O que foi copiado da peça. Ficam fora `pecas_anteriores` (palavras do modelo) e
    `data_peca` (data já convertida)."""
    textos = [
        *(("nomes", n.texto) for n in extraida.nomes),
        *(("documentos", d.texto) for d in extraida.documentos),
        *(("valores", v.texto) for v in extraida.valores),
        *(("datas", d.texto) for d in extraida.datas),
        *(("pedidos", p.texto) for p in extraida.pedidos),
    ]
    for campo, texto in (("comarca", extraida.comarca), ("juizo", extraida.juizo)):
        if texto is not None:
            textos.append((campo, texto))
    return textos


class EtapaExtracao:
    nome = "extracao"

    def aplica(self, peca: RefPeca, servicos: Servicos) -> bool:
        return servicos.arquivos.existe(caminho_rascunho(peca))

    def arquivo_resultado(self, peca: RefPeca) -> str:
        return caminho_etapa(peca, self.nome)

    def pedir(self, peca: RefPeca, servicos: Servicos) -> str | None:
        arquivos = servicos.arquivos
        naturezas = ", ".join(NATUREZAS[peca.tipo])
        caminho: str = api(servicos).gravar_pedido(
            rodada=peca.rodada,
            peca=peca.id,
            versao=peca.versao,
            tarefa="extracao",
            partes={
                "instrucoes": arquivos.ler_texto(INSTRUCAO),
                "estrutura": f"Naturezas de pedido do tipo: {naturezas}.",
                "conteudo": arquivos.ler_texto(caminho_rascunho(peca)),
            },
            modelo_resposta=Extracao,
        )
        return caminho

    def receber(self, peca: RefPeca, resposta: Any, servicos: Servicos) -> str | None:
        if not isinstance(resposta, Resposta):
            raise ErroConferencia(f"{peca.nome_versao}: resposta da extração fora do esperado")
        try:
            extraida = Extracao.model_validate_json(resposta.conteudo)
        except ValidationError:
            return FORA_DO_FORMATO
        if trechos_fora_da_peca(peca, self.nome, _textos(extraida), servicos):
            return FORA_DO_FORMATO
        servicos.arquivos.gravar_json(caminho_etapa(peca, self.nome), extraida)
        return None
