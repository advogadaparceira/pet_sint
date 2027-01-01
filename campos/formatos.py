"""Formatos dos campos com nome: configuração, resposta do modelo e arquivos (brief 060)."""

from __future__ import annotations

import datetime
import tomllib
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

ARQUIVO_CONFIG = Path(__file__).with_name("config.toml")

NomeDoModelo = Literal["haiku", "sonnet"]
MODELOS: tuple[NomeDoModelo, ...] = ("haiku", "sonnet")
TipoDoNumero = Literal["reais", "percentual", "data", "ano", "quantidade"]
Motivo = Literal["lei", "praxe", "outro"]
Dado = Literal[
    "nome",
    "documento",
    "endereco",
    "qualificacao",
    "data",
    "numero",
    "valor",
    "lugar",
    "outro",
]
DEPENDE = "depende"  # o papel do nome de campo que muda de petição para petição
Esforco = Literal["low", "medium", "high", "xhigh", "max"]


class Modelo(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class DoModelo(Modelo):
    """O tamanho do pedido, o teto e a saída provável de um modelo (brief 064)."""

    esforco: Esforco
    peticoes_por_pedido: int
    teto_fixo: int
    teto_por_peticao: int
    teto_por_candidato: int
    teto_de_saida_maximo: int
    saida_provavel_fixa: int
    saida_provavel_por_peticao: int
    saida_provavel_por_candidato: int


class Config(Modelo):
    limite_total_dolares: float
    fracao_do_preco_em_lote: float
    nomes_por_pedido: int
    amostra_da_base: int
    amostra_dos_lotes: int
    tamanho_do_resumo: int
    tolerancia_da_conta: str
    pedidos_por_onda: int
    ondas_abertas: int
    consulta_segundos: int
    teto_por_nome: int
    caracteres_por_token_provavel: float
    caracteres_por_token_minimo: float
    saida_provavel_por_nome: int
    unidades: list[str]
    modelos: dict[NomeDoModelo, DoModelo]


def ler_config(caminho: Path = ARQUIVO_CONFIG) -> Config:
    return Config.model_validate(tomllib.loads(caminho.read_text("utf-8")))


# --- o que o programa acha no texto -----------------------------------------------------------


class Candidato(Modelo):
    numero: int
    inicio: int
    fim: int
    texto: str
    tipo: TipoDoNumero
    valor: str  # decimal com ponto, ou a data em ano-mês-dia
    extenso: bool


# --- o que o modelo responde ------------------------------------------------------------------


class CampoRespondido(Modelo):
    nome: str
    ocorrencias: list[int]
    conta: str  # vazia quando o dado não é calculado


class FicaRespondido(Modelo):
    ocorrencias: list[int]
    motivo: Motivo


class PapelNaPeticao(Modelo):
    campo: str
    papel: str
    ordem: int


class MapaRespondido(Modelo):
    id: str
    campos: list[CampoRespondido]
    ficam: list[FicaRespondido]
    papeis: list[PapelNaPeticao]
    problema: str
    resumo: str
    momento: str
    provas: list[str]


class RespostaDosMapas(Modelo):
    peticoes: list[MapaRespondido]


class NomeRespondido(Modelo):
    numero: int
    dado: Dado
    papel: str
    ordem: int


class RespostaDosNomes(Modelo):
    campos: list[NomeRespondido]


# --- mapas.jsonl e equivalencias.jsonl --------------------------------------------------------


class Ocorrencia(Modelo):
    numero: int
    inicio: int
    fim: int
    texto: str


class Campo(Modelo):
    nome: str
    exemplo: str  # o dado como aparece na primeira ocorrência
    tipo: TipoDoNumero
    ocorrencias: list[Ocorrencia]
    conta: str | None


class Fica(Ocorrencia):
    motivo: Motivo


class ContaFora(Modelo):
    campo: str
    conta: str
    porque: str


class Resumo(Modelo):
    problema: str
    resumo: str
    momento: str
    provas: list[str]


class Mapa(Modelo):
    """O mapa de uma versão de uma petição. As posições contam os caracteres do texto dela sem
    os marcadores de elemento."""

    id: str
    versao: int
    regra: int = 1  # a versão da regra dos candidatos; o brief 061 é a 2
    sha256: str
    frases_sha256: str  # as frases com número, na ordem: iguais, só as posições mudam
    campos: list[Campo]
    ficam: list[Fica]
    contas_fora: list[ContaFora]
    papeis: list[PapelNaPeticao]
    resumo: Resumo
    modelo: NomeDoModelo
    origem: Literal["api", "posicoes"]
    data: datetime.datetime


class SemMapa(Modelo):
    """Por que a versão atual da petição não tem mapa."""

    id: str
    motivo: str


class Equivalencia(Modelo):
    campo: str
    dado: Dado
    papel: str
    ordem: int
    modelo: NomeDoModelo
    data: datetime.datetime


# --- pedidos/ e gasto.jsonl -------------------------------------------------------------------

Tarefa = Literal["amostra", "mapas", "equivalencias"]


class ItemDoPedido(Modelo):
    """Uma petição do pedido, ou um nome de campo (só o `id`). Guarda o que foi enviado: a
    petição pode mudar enquanto a resposta não chega."""

    id: str
    versao: int = 0
    regra: int = 1
    sha256: str = ""
    texto: str = ""
    candidatos: list[Candidato] = []
    dependem: list[str] = []


class PedidoGuardado(Modelo):
    custom_id: str
    tarefa: Tarefa
    modelo: NomeDoModelo
    receita: str  # impressão da instrução, do formato e dos números do pedido
    itens: list[ItemDoPedido]
    parametros: dict[str, Any]
    pior_caso: int  # em milionésimos de dólar


class Onda(Modelo):
    """`pedidos/onda_NNNN.json`: gravada antes do envio e nunca mudada."""

    numero: int
    preparada_em: datetime.datetime
    pedidos: list[PedidoGuardado]


class Desfecho(Modelo):
    """`motivo` vazio é resposta boa. `respondido` falso: volta para a fila como estava."""

    motivo: str = ""
    respondido: bool = True


class Passo(Modelo):
    """Uma linha de `pedidos/andamento.jsonl`: o que aconteceu com uma onda."""

    onda: int
    estado: Literal["enviada", "recolhida", "nao_enviada"]
    lote_id: str | None
    desfechos: dict[str, dict[str, Desfecho]]  # pedido → petição ou nome → desfecho
    momento: datetime.datetime

    @property
    def lote_aberto(self) -> bool:
        return self.estado == "enviada"


class Gasto(Modelo):
    custom_id: str
    tarefa: Tarefa
    modelo: NomeDoModelo
    entrada: int
    saida: int  # o raciocínio já está aqui dentro
    custo_milionesimos: int
    momento: datetime.datetime
