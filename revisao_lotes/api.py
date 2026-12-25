"""Único arquivo da revisão dos lotes que fala com a API da Claude (brief 053).

Exceção à regra dos três arquivos que falam com o mundo de fora, por decisão do responsável de
25/12/2026. A chave chega em `montar_cliente` e não é guardada nem impressa aqui.

O envio vai sem as novas tentativas do SDK: depois de uma queda da rede, a API pode ter
recebido o pedido, e só a lista de lotes diz se recebeu.
"""

from __future__ import annotations

import datetime
import re
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from typing import Any

import anthropic
import httpx2  # vem com o SDK da Anthropic
from pydantic import BaseModel

from fabrica.comum import cerca
from fabrica.comum.formatos import ParteDoPedido
from revisao_lotes.formatos import (
    Config,
    Confirmacao,
    PedidoDaOnda,
    PrimeiraLeitura,
)

FORMATOS: dict[int, type[BaseModel]] = {1: PrimeiraLeitura, 2: Confirmacao}
PASSAGEIROS = (
    anthropic.APIConnectionError,
    anthropic.RateLimitError,
    anthropic.OverloadedError,
    anthropic.InternalServerError,
    httpx2.TransportError,
)
SEM_CREDITO = re.compile(r"credit balance|usage limit|spend limit|billing", re.IGNORECASE)
CHAVE = re.compile(r"sk-ant-[\w-]+")


class Passageiro(Exception):
    """Rede ou servidor: vale tentar de novo depois."""


class Parada(Exception):
    """Não adianta tentar de novo. O texto explica por quê, em português simples."""


@dataclass(frozen=True)
class LoteDaApi:
    id: str
    criado_em: datetime.datetime
    pedidos: int
    terminado: bool
    cancelado: bool


@dataclass(frozen=True)
class Recebido:
    custom_id: str
    tipo: str  # succeeded, errored, canceled ou expired
    mensagem: dict[str, Any] | None
    erro: str | None
    parada: str | None  # o erro é da conta, e não do pedido


def montar_cliente(chave: str) -> anthropic.Anthropic:
    return anthropic.Anthropic(api_key=chave)


def _explicar(tipo: str, mensagem: str) -> str | None:
    """O motivo, quando o erro é da conta: crédito, chave ou permissão."""
    if tipo == "billing_error" or SEM_CREDITO.search(mensagem):
        return "Acabou o crédito da API, ou a conta chegou ao limite de gasto."
    if tipo == "authentication_error":
        return "A API não aceitou a chave. Confira a variável ANTHROPIC_API_KEY."
    if tipo == "permission_error":
        return "A chave não tem permissão para este uso da API."
    return None


def _parada(erro: anthropic.APIError) -> Parada:
    corpo = erro.body if isinstance(erro.body, dict) else {}
    detalhe = corpo.get("error")
    detalhe = detalhe if isinstance(detalhe, dict) else {}
    tipo, mensagem = str(detalhe.get("type") or "erro"), str(detalhe.get("message") or "")
    motivo = _explicar(tipo, mensagem)
    limpa = CHAVE.sub("[chave]", f"{tipo}: {mensagem}")
    return Parada(motivo or f"A API recusou o pedido ({limpa}).")


def _chamar[T](acao: Callable[[], T]) -> T:
    try:
        return acao()
    except PASSAGEIROS as erro:
        if isinstance(erro, anthropic.APIStatusError) and SEM_CREDITO.search(erro.message):
            raise _parada(erro) from None
        raise Passageiro(type(erro).__name__) from None
    except anthropic.APIError as erro:
        raise _parada(erro) from None


def _do_lote(lote: Any) -> LoteDaApi:
    contagem = lote.request_counts
    return LoteDaApi(
        id=lote.id,
        criado_em=lote.created_at,
        pedidos=contagem.processing
        + contagem.succeeded
        + contagem.errored
        + contagem.canceled
        + contagem.expired,
        terminado=lote.processing_status == "ended",
        cancelado=lote.cancel_initiated_at is not None,
    )


def blocos(pedido: PedidoDaOnda, instrucao: str) -> list[str]:
    """A instrução e, entre as marcas, o que é texto para revisar."""
    material = [
        ("Petição-modelo", ParteDoPedido(nome="conteudo", texto=pedido.material.peticao)),
        ("Ficha", ParteDoPedido(nome="ficha", texto=pedido.material.ficha)),
        ("Lista de normas", ParteDoPedido(nome="trecho", texto=pedido.material.normas)),
    ]
    if pedido.problemas is not None:
        material.append(("Problemas", ParteDoPedido(nome="motivo", texto=pedido.problemas)))
    return [instrucao, *(f"{titulo}:\n{cerca.texto_da_parte(p)}" for titulo, p in material)]


class Api:
    def __init__(self, cliente: Any, config: Config) -> None:
        self._cliente = cliente
        self._sem_repetir = cliente.with_options(max_retries=0)
        self._config = config

    def parametros(self, pedido: PedidoDaOnda, instrucao: str) -> dict[str, Any]:
        config = self._config
        teto = config.teto_primeira_leitura if pedido.leitura == 1 else config.teto_confirmacao
        esquema = anthropic.transform_schema(FORMATOS[pedido.leitura])
        conteudo = [{"type": "text", "text": texto} for texto in blocos(pedido, instrucao)]
        return {
            "model": config.modelo,
            "max_tokens": teto,
            "messages": [{"role": "user", "content": conteudo}],
            "output_config": {
                "effort": config.esforco,
                "format": {"type": "json_schema", "schema": esquema},
            },
        }

    def enviar_comum(self, parametros: dict[str, Any]) -> dict[str, Any]:
        mensagem = _chamar(lambda: self._sem_repetir.messages.create(**parametros))
        bruta: dict[str, Any] = mensagem.model_dump(mode="json")
        return bruta

    def criar_lote(self, pedidos: list[tuple[str, dict[str, Any]]]) -> str:
        requests = [{"custom_id": nome, "params": parametros} for nome, parametros in pedidos]
        lote = _chamar(lambda: self._sem_repetir.messages.batches.create(requests=requests))
        return str(lote.id)

    def consultar(self, lote_id: str) -> LoteDaApi:
        return _do_lote(_chamar(lambda: self._cliente.messages.batches.retrieve(lote_id)))

    def cancelar(self, lote_id: str) -> None:
        _chamar(lambda: self._cliente.messages.batches.cancel(lote_id))

    def criados_desde(self, momento: datetime.datetime) -> list[LoteDaApi]:
        """A lista da API vem do mais novo para o mais antigo."""

        def listar() -> list[LoteDaApi]:
            achados: list[LoteDaApi] = []
            for lote in self._cliente.messages.batches.list(limit=100):
                if lote.created_at < momento:
                    break
                achados.append(_do_lote(lote))
            return achados

        return _chamar(listar)

    def resultados(self, lote_id: str) -> Iterator[Recebido]:
        fluxo = iter(_chamar(lambda: self._cliente.messages.batches.results(lote_id)))
        fim = object()
        while (linha := _chamar(lambda: next(fluxo, fim))) is not fim:
            yield self._recebido(linha)

    @staticmethod
    def _recebido(linha: Any) -> Recebido:
        resultado = linha.result
        mensagem = erro = parada = None
        if resultado.type == "succeeded":
            mensagem = resultado.message.model_dump(mode="json")
        elif resultado.type == "errored":
            detalhe = resultado.error.error
            tipo, texto = str(detalhe.type), str(getattr(detalhe, "message", ""))
            erro = CHAVE.sub("[chave]", f"{tipo}: {texto}")
            parada = _explicar(tipo, texto)
        return Recebido(linha.custom_id, resultado.type, mensagem, erro, parada)
