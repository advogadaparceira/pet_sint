"""Formatos do conserto: configuração, respostas dos dois modelos e arquivos (brief 062)."""

from __future__ import annotations

import datetime
import tomllib
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

ARQUIVO_CONFIG = Path(__file__).with_name("config.toml")

NomeDoModelo = Literal["opus", "sonnet"]
Esforco = Literal["low", "medium", "high", "xhigh", "max"]
Tarefa = Literal["escrever", "conferir"]
Estado = Literal["consertado", "ja_resolvido", "nao_procede", "precisa_de_norma"]
CampoDaFicha = Literal[
    "situacao_de_fato",
    "quando_usar",
    "quando_nao_usar",
    "fatos_a_substituir",
    "pedidos",
    "normas",
]


class Modelo(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class ConfigDaTarefa(Modelo):
    modelo: NomeDoModelo
    esforco: Esforco
    teto_de_saida: int
    saida_provavel: int


class Config(Modelo):
    limite_total_dolares: float
    fracao_do_preco_em_lote: float
    peticoes_do_teste: int
    de_conta_no_teste: int
    de_pedido_no_teste: int
    alarmes_falsos: list[str]
    pedidos_por_onda: int
    ondas_abertas: int
    consulta_segundos: int
    caracteres_por_token_provavel: float
    caracteres_por_token_minimo: float
    fracao_provavel_de_voltas: float
    recados: list[str]
    escrever: ConfigDaTarefa
    conferir: ConfigDaTarefa

    def da_tarefa(self, tarefa: Tarefa) -> ConfigDaTarefa:
        return self.escrever if tarefa == "escrever" else self.conferir


def ler_config(caminho: Path = ARQUIVO_CONFIG) -> Config:
    return Config.model_validate(tomllib.loads(caminho.read_text("utf-8")))


# --- o que está em problemas_confirmados.csv --------------------------------------------------


class Problema(Modelo):
    chave: str  # a impressão do que a linha diz: a mesma linha é sempre o mesmo problema
    peticao: str
    tipo: str
    item: str
    grave: bool
    onde: str  # peticao ou ficha
    trecho: str
    problema: str
    correcao: str
    porque: str
    precisa_de_norma: bool


# --- o que responde quem escreve --------------------------------------------------------------


class ProblemaRespondido(Modelo):
    numero: int
    resposta: Estado
    porque: str
    norma_que_falta: str  # vazia, se não falta ou não se sabe qual


class Troca(Modelo):
    sai: str
    entra: str
    problemas: list[int]


class TrocaDaFicha(Modelo):
    campo: CampoDaFicha
    sai: str
    entra: str
    problemas: list[int]


class RespostaDoConserto(Modelo):
    problemas: list[ProblemaRespondido]
    trocas: list[Troca]
    trocas_da_ficha: list[TrocaDaFicha]


# --- o que responde quem confere --------------------------------------------------------------


class ProblemaConferido(Modelo):
    numero: int
    resolvido: bool
    porque: str


class NormaConferida(Modelo):
    numero: int
    sustenta: bool
    porque: str


class Fechamento(Modelo):
    fecham: bool
    porque: str


class Defeito(Modelo):
    especie: Literal["contradicao", "pedido_sem_fundamento", "fato_sem_prova", "confissao", "outro"]
    trecho: str
    porque: str


class RespostaDaConferencia(Modelo):
    problemas: list[ProblemaConferido]
    normas: list[NormaConferida]
    contas: Fechamento
    datas: Fechamento
    defeitos_novos: list[Defeito]


# --- pedidos/ e gasto.jsonl -------------------------------------------------------------------


class ItemDoPedido(Modelo):
    """O que foi enviado de uma petição. `chave` muda quando muda o texto, a ficha, a lista de
    problemas ou a de normas: o que se respondeu com outra chave não serve."""

    id: str
    chave: str
    problemas: list[str]  # as chaves, na ordem em que foram numeradas
    escrita: str = ""  # ao conferir: o pedido que escreveu o conserto


class PedidoGuardado(Modelo):
    custom_id: str
    tarefa: Tarefa
    modelo: NomeDoModelo
    receita: str  # impressão das instruções, dos formatos e dos modelos
    item: ItemDoPedido
    parametros: dict[str, Any]
    pior_caso: int  # em milionésimos de dólar


class Onda(Modelo):
    """`pedidos/onda_NNNN.json`: gravada antes do envio e nunca mudada."""

    numero: int
    preparada_em: datetime.datetime
    pedidos: list[PedidoGuardado]


class Desfecho(Modelo):
    """`motivo` vazio é resposta no formato; o que ela diz é conferido a cada leitura.
    `respondido` falso: volta para a fila como estava."""

    motivo: str = ""
    respondido: bool = True


class Passo(Modelo):
    """Uma linha de `pedidos/andamento.jsonl`: o que aconteceu com uma onda."""

    onda: int
    estado: Literal["enviada", "recolhida", "nao_enviada"]
    lote_id: str | None
    desfechos: dict[str, Desfecho]  # pedido → desfecho
    momento: datetime.datetime


class Gasto(Modelo):
    custom_id: str
    tarefa: Tarefa
    modelo: NomeDoModelo
    entrada: int
    saida: int  # o raciocínio já está aqui dentro
    custo_milionesimos: int
    momento: datetime.datetime


# --- resultados.jsonl -------------------------------------------------------------------------


class NormasVistas(Modelo):
    """`normas_vistas/<impressão>.json`: a lista conferida, como era quando se decidiu."""

    nomes: list[str]


class Resultado(Modelo):
    """O que se decidiu de uma petição, com os problemas que foram no pedido."""

    peticao: str
    situacao: Literal["consertada", "sem_mudanca", "espera_norma", "nao_consertada"]
    problemas: dict[str, Estado | Literal["recusado"]]  # chave → estado
    porques: dict[str, str]  # chave → o porquê de quem escreveu, ou o da recusa
    normas_que_faltam: dict[str, str]
    motivos: list[str]  # por que não foi consertada
    receita: str
    normas_vistas: str  # a lista de normas que valia (`normas_vistas/<impressão>.json`)
    escrita: str
    data: datetime.datetime
