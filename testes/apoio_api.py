"""Apoio comum aos clientes falsos da API da Claude nos testes.

`ApiClaude.coletar` envia por `messages.stream(...)` e lê `get_final_message()`.
Os clientes falsos herdam `ComFluxo`, que responde ao `stream` com a mesma mensagem
que o `create` do cliente devolveria; o `create` é procurado na hora da chamada, então
o teste que troca o `create` do cliente troca também o que o `stream` devolve.

Um erro levantado pelo `create` é o do começo do envio. Para falhar no meio da resposta,
depois de ela começar a chegar, o cliente devolve `NoMeio(erro)` (brief 042).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

import anthropic
import httpx2

REQUISICAO = httpx2.Request("POST", "https://api.anthropic.com/v1/messages")


@dataclass(frozen=True)
class NoMeio:
    """O erro que `get_final_message` levanta, com a resposta já em curso."""

    erro: Exception


def evento_de_erro(tipo: str) -> Exception:
    """O que o SDK levanta quando a API manda um evento `error` numa resposta 200."""
    corpo = {"type": "error", "error": {"type": tipo, "message": "Mensagem da API"}}
    resposta = httpx2.Response(200, request=REQUISICAO)
    cliente = anthropic.Anthropic(api_key="chave-falsa-do-teste")
    return cliente._make_status_error(str(corpo), body=corpo, response=resposta)


class FluxoFalso:
    """No lugar do `MessageStreamManager` do SDK: contexto com `get_final_message()`."""

    def __init__(self, mensagem: Any) -> None:
        self._mensagem = mensagem

    def __enter__(self) -> FluxoFalso:
        return self

    def __exit__(self, *excecao: object) -> None:
        return None

    def get_final_message(self) -> Any:
        if isinstance(self._mensagem, NoMeio):
            raise self._mensagem.erro
        return self._mensagem


class ComFluxo:
    """`stream(...)` dos clientes falsos, pelo `create` de cada um."""

    def stream(self, **argumentos: Any) -> FluxoFalso:
        return FluxoFalso(self.create(**argumentos))  # type: ignore[attr-defined]


_CERCADO = re.compile(r"<<<MATERIAL (\w+ [0-9a-f]{12})>>>\n(.*)\n<<<FIM \1>>>", re.DOTALL)


def textos_do_envio(argumentos: dict[str, Any]) -> list[str]:
    """Os textos das partes, sem as marcas do brief 042 (`test_cerca.py` confere as marcas)."""
    textos = [bloco["text"] for bloco in argumentos["messages"][0]["content"]]
    return [achado[2] if (achado := _CERCADO.fullmatch(t)) else t for t in textos]
