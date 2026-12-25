"""Formatos da revisão dos lotes: configuração, respostas do modelo e arquivos das ondas."""

from __future__ import annotations

import datetime
import tomllib
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict

ARQUIVO_CONFIG = Path(__file__).with_name("config.toml")

Item = Literal[
    "cabimento",
    "competencia",
    "prazo",
    "legitimidade",
    "pedidos",
    "fundamento",
    "contas_e_datas",
    "contradicao",
    "admissao",
    "ficha",
]
Gravidade = Literal["grave", "media", "leve"]
Desfecho = Literal[
    "ok",
    # O modelo respondeu, ou a API deu erro naquele pedido: um reenvio, e depois `sem_leitura`.
    "fora_do_formato",
    "cortada",
    "recusa",
    "erro",
    # Não foi processado nem cobrado: volta para a fila como estava.
    "expirada",
    "cancelada",
    "devolvida",
]
RUINS: frozenset[str] = frozenset({"fora_do_formato", "cortada", "recusa", "erro"})


class Modelo(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Config(Modelo):
    pasta_dos_lotes: str
    modelo: str
    esforco: Literal["low", "medium", "high", "xhigh", "max"]
    teto_primeira_leitura: int
    teto_confirmacao: int
    limite_total_dolares: int
    limite_primeira_leitura_dolares: int
    preco_entrada_lote: int
    preco_saida_lote: int
    preco_entrada_comum: int
    preco_saida_comum: int
    caracteres_por_token: float
    peticoes_por_onda: int
    ondas_abertas: int
    peticoes_do_teste: int
    consulta_segundos: int
    ultima_onda_ate: datetime.datetime
    cancelar_em: datetime.datetime


def ler_config(caminho: Path = ARQUIVO_CONFIG) -> Config:
    return Config.model_validate(tomllib.loads(caminho.read_text("utf-8")))


# --- o que o modelo responde --------------------------------------------------------------


class Problema(Modelo):
    item: Item
    gravidade: Gravidade
    onde: Literal["peticao", "ficha"]
    trecho: str
    problema: str
    correcao: str
    base: Literal[
        "conta", "contradicao_no_texto", "lista_de_normas", "regra_processual", "lembranca"
    ]
    certeza: Literal["alta", "media"]
    precisa_de_norma_nova: bool


class PrimeiraLeitura(Modelo):
    problemas: list[Problema]


class RespostaDaConfirmacao(Modelo):
    numero: int
    resultado: Literal["confirmado", "nao_procede", "conferir_na_fonte"]
    porque: str
    correcao: str
    gravidade: Gravidade | None


class Confirmacao(Modelo):
    respostas: list[RespostaDaConfirmacao]


# --- os arquivos das ondas ------------------------------------------------------------------


class Material(Modelo):
    """O que foi lido, guardado para a segunda leitura ver exatamente o mesmo texto."""

    peticao: str
    ficha: str
    normas: str


class PedidoDaOnda(Modelo):
    custom_id: str
    id: str
    lote: str
    tipo: str
    leitura: Literal[1, 2]
    sha256: str
    material: Material
    problemas: str | None  # só na confirmação: a lista numerada que foi no pedido
    numeros: list[int]  # posição, na primeira resposta, de cada problema numerado
    pior_caso: int  # em milionésimos de dólar


class Onda(Modelo):
    numero: int
    modo: Literal["comum", "lote"]
    leitura: Literal[1, 2]
    estado: Literal["preparada", "enviada", "recolhida", "nao_enviada", "interrompida"]
    preparada_em: datetime.datetime
    lote_id: str | None
    pedidos: list[PedidoDaOnda]
    resultados: dict[str, Desfecho]


class Gasto(Modelo):
    custom_id: str
    onda: int
    modo: Literal["comum", "lote"]
    leitura: Literal[1, 2]
    entrada: int
    saida: int  # o raciocínio já está aqui dentro
    custo_milionesimos: int
    momento: datetime.datetime
