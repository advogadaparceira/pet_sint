"""A LLM local de mentira (brief 057): responde pela tarefa que o esquema do pedido mostra."""

from __future__ import annotations

import json
from collections.abc import Callable, Sequence
from typing import Any

from testes.test_modelo_local import resposta_ollama

MUDA = ("tem", "nao_atende")
MANTEM = ("nao_tem", "atende")
NAO_COMBINA = ("tem", "atende")

LIDA = {
    "tipo": "orientacao_ao_redator",
    "alcance": "elemento",
    "texto": "Regra lida pela LLM local.",
    "padrao_proibido": None,
    "por_que_este_alcance": "O motivo fala do trecho.",
    "depende_do_caso": True,
    "trocas": [],
    "termos_de_busca": [],
    "busca_completa": False,
    "falta_de_norma": False,
    "normas_proibidas": [],
}


class LocalDeTeste:
    """No lugar do HTTP do Ollama. `decisoes`, uma por texto lido, na ordem: as respostas das
    duas perguntas; sem mais nenhuma, vale `sempre`. `reescritas`: o trecho novo de cada
    pedido; a última se repete. `confirmacoes`: na ordem; sem mais nenhuma, vale
    `confirma`."""

    def __init__(self) -> None:
        self.decisoes: list[tuple[str, str]] = []
        self.sempre = MANTEM
        self.pelo_texto: dict[str, tuple[str, str]] = {}  # pedaço do texto → a decisão
        self.reescritas: list[str] = []
        self.confirmacoes: list[str] = []
        self.confirma = "serve"  # sem mais nenhuma na fila
        self.leituras: list[dict[str, Any]] = []
        self.cruas: dict[str, list[Any]] = {}  # tarefa → respostas postas como estão
        self.ao_pedir: Callable[[str], None] = lambda tarefa: None
        self.enviados: list[tuple[str, str]] = []  # (tarefa, texto enviado)
        self._atende = ""
        self._gasta = False  # a última reescrita já serviu

    def muda(self, *novos: str) -> None:
        """Cada texto lido muda, e a reescrita é a que se diz."""
        if self._gasta:
            self.reescritas, self._gasta = [], False
        self.decisoes += [MUDA] * len(novos)
        self.reescritas += novos

    def sempre_muda(self, novo: str) -> None:
        self.sempre = MUDA
        self.reescritas = [novo]

    def pedidos(self, tarefa: str) -> list[str]:
        return [texto for t, texto in self.enviados if t == tarefa]

    def __call__(self, url: str, corpo: dict[str, Any]) -> dict[str, Any]:
        propriedades = corpo["format"]["properties"]
        texto = "\n".join(m["content"] for m in corpo["messages"])
        dados: dict[str, Any]
        if "padrao_proibido" in propriedades:
            tarefa = "local_classificar"
            dados = self.leituras.pop(0) if self.leituras else LIDA
        elif "trecho_novo" in propriedades:
            tarefa = "local_reescrever"
            muitas = len(self.reescritas) > 1
            novo = self.reescritas.pop(0) if muitas else self.reescritas[0]
            self._gasta = not muitas
            dados = {"justificativa": "Pela regra.", "trecho_novo": novo}
        elif "confirmacao" in propriedades:
            tarefa = "local_confirmar"
            resposta = self.confirmacoes.pop(0) if self.confirmacoes else self.confirma
            dados = {"porque": "O rito desta petição é outro.", "confirmacao": resposta}
        elif "nao_tem" in json.dumps(propriedades):
            tarefa = "local_tem_o_problema"
            sempre = next((d for t, d in self.pelo_texto.items() if t in texto), self.sempre)
            tem, self._atende = self.decisoes.pop(0) if self.decisoes else sempre
            dados = {"porque": "por causa da correção", "resposta": tem}
        else:
            tarefa = "local_ja_atende"
            dados = {"porque": "por causa da correção", "resposta": self._atende}
        self.ao_pedir(tarefa)
        self.enviados.append((tarefa, texto))
        if self.cruas.get(tarefa):
            crua = self.cruas[tarefa].pop(0)
            if isinstance(crua, Exception):
                raise crua
            return resposta_ollama(crua)
        return resposta_ollama(json.dumps(dados, ensure_ascii=False))


def tarefas(enviados: Sequence[tuple[str, str]]) -> list[str]:
    return [t for t, _ in enviados]
