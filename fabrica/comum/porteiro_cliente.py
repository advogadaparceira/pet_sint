# Origem: ~/github/porteiro_local/cliente/porteiro_cliente.py
# Versão: 0.4.0
# Copie este arquivo inteiro para o seu projeto, com este cabeçalho, sem editar.
# Para mudar algo, mude na origem e copie de novo.
"""Pede a vez ao porteiro antes de usar um modelo do Ollama, e devolve ao fim.

Só biblioteca padrão. Uso::

    with vez_do_modelo("gemma4:26b-mlx", porta=11434, projeto="meu_projeto") as vez:
        for item in itens:
            processar(item)
            if vez.deve_devolver():
                break          # o que faltou fica para a próxima vez

Sem a vez, a entrada levanta ``SemVez``: não carregue o modelo, deixe o trabalho
pendente e avise de forma visível. Com uma pessoa esperando, passe ``tela=True``.

Um item que demore mais de 30 minutos sem chamar ``deve_devolver`` pode perder a
vez, se houver alguém esperando.
"""

from __future__ import annotations

import json
import logging
import os
import subprocess
import time
import urllib.request
from collections.abc import Sequence
from types import TracebackType
from typing import Any

VERSAO = "0.4.0"

PORTEIRO = (
    "/opt/homebrew/bin/python3",
    "/Users/sidarta48/github/porteiro_local/bin/porteiro",
)
ESPERA_LOTE_S = 900
ESPERA_TELA_S = 120
SOBRA_DA_ESPERA_S = 60
LIMITE_CURTO_S = 30
LIMITE_DO_OLLAMA_S = 10
INTERVALO_DE_RENOVAR_S = 30.0

registro = logging.getLogger("porteiro_cliente")
_cronometro = time.monotonic


class SemVez(Exception):
    """O modelo não pode ser usado agora. ``razao`` e os outros campos dizem por quê."""

    def __init__(
        self,
        razao: str,
        modelo: str,
        ocupada_por: dict[str, Any] | None = None,
        modelos_fora_da_fila: Sequence[dict[str, Any]] = (),
        posicao: int | None = None,
    ) -> None:
        self.razao = razao
        self.modelo = modelo
        self.ocupada_por = ocupada_por
        self.modelos_fora_da_fila = list(modelos_fora_da_fila)
        self.posicao = posicao
        partes = [f"sem a vez para usar {modelo} ({razao})"]
        if ocupada_por:
            partes.append(
                f"com a vez: {ocupada_por.get('projeto')}, {ocupada_por.get('modelo')}, "
                f"desde {ocupada_por.get('desde')}"
            )
        for item in self.modelos_fora_da_fila:
            partes.append(f"na memória: {item.get('modelo')}, porta {item.get('porta')}")
        super().__init__("; ".join(partes))


class Vez:
    """A vez de um modelo. Criada por ``vez_do_modelo`` e usada com ``with``."""

    def __init__(
        self,
        modelo: str,
        porta: int,
        projeto: str,
        tela: bool,
        esperar_s: int | None,
        modelos_de_embedding: Sequence[str],
    ) -> None:
        self.modelo = modelo
        self.porta = porta
        self.projeto = projeto
        self._tela = tela
        self._espera = esperar_s
        if self._espera is None:
            self._espera = ESPERA_TELA_S if tela else ESPERA_LOTE_S
        self._embeddings = {_completo(nome) for nome in modelos_de_embedding}
        self._senha: str | None = None
        self._tirar_ao_sair = False
        self._devolver = False
        self._perguntado_em = 0.0

    @property
    def na_fila(self) -> bool:
        """Se a vez foi dada pelo porteiro. Falso quando se seguiu sem a fila."""
        return self._senha is not None

    def __enter__(self) -> Vez:
        if _completo(self.modelo) in self._embeddings:
            return self
        opcoes = ["--porta", str(self.porta), "--projeto", self.projeto, "--pid", str(os.getpid())]
        opcoes += ["--esperar-s", str(self._espera)]
        if self._tela:
            opcoes.append("--tela")
        resposta = _porteiro(
            ["pedir", self.modelo, *opcoes], (self._espera or 0) + SOBRA_DA_ESPERA_S
        )

        codigo = None if resposta is None else resposta.get("codigo_de_saida")
        if resposta is not None and codigo == 0:
            senha = resposta.get("senha")
            if isinstance(senha, str) and senha:
                self._senha = senha
                self._perguntado_em = _cronometro()
                return self
            if resposta.get("razao") == "nao_precisa_de_vez":
                return self
        if resposta is not None and codigo in (1, 2):
            raise SemVez(
                str(resposta.get("razao")),
                self.modelo,
                resposta.get("ocupada_por"),
                resposta.get("modelos_fora_da_fila") or (),
                resposta.get("posicao"),
            )
        self._entrar_sem_a_fila(None if resposta is None else resposta.get("razao"))
        return self

    def __exit__(
        self,
        tipo: type[BaseException] | None,
        erro: BaseException | None,
        rastro: TracebackType | None,
    ) -> None:
        # Primeiro devolver, depois tirar: é a resposta do porteiro que diz se
        # outro projeto ainda usa o mesmo modelo.
        tirar = self._tirar_ao_sair
        if self._senha is not None:
            resposta = _porteiro(["devolver", self._senha], LIMITE_CURTO_S)
            if resposta is None or resposta.get("codigo_de_saida") != 0:
                registro.warning(
                    "porteiro: não deu para devolver a vez de %s; ela é liberada quando este "
                    "processo acabar",
                    self.modelo,
                )
            else:
                tirar = resposta.get("tirar_da_memoria") is True
        if tirar:
            _tirar_da_memoria(self.modelo, self.porta)

    def deve_devolver(self) -> bool:
        """Se é hora de parar e sair do ``with``. Chame depois de cada item.

        Pergunta ao porteiro no máximo uma vez a cada 30 segundos.
        """
        if self._senha is None or self._devolver:
            return self._devolver
        agora = _cronometro()
        if agora - self._perguntado_em < INTERVALO_DE_RENOVAR_S:
            return False
        self._perguntado_em = agora
        resposta = _porteiro(["renovar", self._senha], LIMITE_CURTO_S)
        if resposta is None:
            registro.warning("porteiro: não respondeu ao renovar a vez de %s", self.modelo)
        else:
            self._devolver = resposta.get("devolver_agora") is True
        return self._devolver

    def _entrar_sem_a_fila(self, razao: object) -> None:
        """O porteiro falhou: só segue se não houver outro modelo de texto."""
        carregados = _modelos_carregados(self.porta)
        if carregados is None:
            raise SemVez("memoria_ilegivel", self.modelo)
        deste = _completo(self.modelo)
        outros = sorted(carregados - self._embeddings - {deste})
        if outros:
            raise SemVez(
                "outro_modelo_na_memoria",
                self.modelo,
                modelos_fora_da_fila=[{"modelo": nome, "porta": self.porta} for nome in outros],
            )
        self._tirar_ao_sair = deste not in carregados
        registro.warning(
            "porteiro: sem resposta utilizável (%s); usando %s sem a fila",
            razao or "ausente",
            self.modelo,
        )


def vez_do_modelo(
    modelo: str,
    *,
    porta: int,
    projeto: str,
    tela: bool = False,
    esperar_s: int | None = None,
    modelos_de_embedding: Sequence[str] = ("bge-m3",),
) -> Vez:
    """A vez de usar um modelo, para abrir com ``with``.

    ``esperar_s`` é o prazo na fila; sem ele, 15 minutos em lote e 2 com
    ``tela=True``. ``modelos_de_embedding`` são os que não disputam a memória.
    """
    return Vez(modelo, porta, projeto, tela, esperar_s, modelos_de_embedding)


def _completo(nome: str) -> str:
    limpo = nome.strip()
    return limpo if ":" in limpo else f"{limpo}:latest"


def _porteiro(argumentos: Sequence[str], limite_s: float) -> dict[str, Any] | None:
    """Chama ``porteiro vez ...``. ``None``: ausente, travado ou ilegível."""
    try:
        processo = subprocess.run(
            [*PORTEIRO, "vez", *argumentos, "--json"],
            capture_output=True,
            text=True,
            timeout=limite_s,
            check=False,
        )
        dados = json.loads(processo.stdout)
    except (OSError, subprocess.SubprocessError, ValueError):
        return None
    return dados if isinstance(dados, dict) else None


def _modelos_carregados(porta: int) -> set[str] | None:
    """Os modelos na memória daquela porta. ``None``: não deu para saber."""
    pedido = urllib.request.Request(f"http://127.0.0.1:{porta}/api/ps", method="GET")
    try:
        with urllib.request.urlopen(pedido, timeout=LIMITE_DO_OLLAMA_S) as resposta:
            modelos = json.loads(resposta.read())["models"]
        return {_completo(str(item["name"])) for item in modelos}
    except Exception:
        return None


def _tirar_da_memoria(modelo: str, porta: int) -> None:
    """Pede ao Ollama que solte o modelo. Falhar só gera aviso."""
    pedido = urllib.request.Request(
        f"http://127.0.0.1:{porta}/api/generate",
        data=json.dumps({"model": modelo, "keep_alive": 0}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(pedido, timeout=LIMITE_DO_OLLAMA_S) as resposta:
            resposta.read()
    except Exception as erro:
        registro.warning("porteiro: não deu para tirar %s da memória: %s", modelo, erro)
