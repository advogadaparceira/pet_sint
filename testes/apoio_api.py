"""Apoio comum aos clientes falsos da API da Claude nos testes.

`ApiClaude.coletar` envia por `messages.stream(...)` e lê `get_final_message()`.
Os clientes falsos herdam `ComFluxo`, que responde ao `stream` com a mesma mensagem
que o `create` do cliente devolveria; o `create` é procurado na hora da chamada, então
o teste que troca o `create` do cliente troca também o que o `stream` devolve.
"""

from __future__ import annotations

from typing import Any


class FluxoFalso:
    """No lugar do `MessageStreamManager` do SDK: contexto com `get_final_message()`."""

    def __init__(self, mensagem: Any) -> None:
        self._mensagem = mensagem

    def __enter__(self) -> FluxoFalso:
        return self

    def __exit__(self, *excecao: object) -> None:
        return None

    def get_final_message(self) -> Any:
        return self._mensagem


class ComFluxo:
    """`stream(...)` dos clientes falsos, pelo `create` de cada um."""

    def stream(self, **argumentos: Any) -> FluxoFalso:
        return FluxoFalso(self.create(**argumentos))  # type: ignore[attr-defined]
