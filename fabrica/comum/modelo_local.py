"""Único arquivo que fala com o Ollama e com o `porteiro` (ARQUITETURA §7.2 e §5.12.4).

Só informa o resultado (rodou, esperou e rodou, indisponível) e nunca decide o
destino da peça: não sabe a classe de risco nem a janela. Nunca inicia, para ou
descarrega o Ollama nem um modelo. O acesso ao processo e ao HTTP chega por
parâmetro, para que os testes os troquem por falsos.
"""

from __future__ import annotations

import datetime
import json
import math
import subprocess
import time
import urllib.request
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

from pydantic import ValidationError

from fabrica.comum import cerca
from fabrica.comum.arquivos import Arquivos
from fabrica.comum.config import Config
from fabrica.comum.formatos import (
    MODELOS_RESPOSTA,
    CausaIndisponivel,
    Chamada,
    Ocorrencia,
    Pedido,
    Resposta,
    RespostaLocal,
    ResultadoLocal,
    SituacaoResposta,
    Tokens,
)
from fabrica.comum.registro import Registro

ENDERECO = "127.0.0.1"
CAMINHO_CONVERSA = "/api/chat"
# Brief 030: o digest do modelo é conferido na lista de modelos do Ollama.
ENDERECO_TAGS = "localhost"
CAMINHO_TAGS = "/api/tags"
CAMINHO_PS = "/api/ps"  # brief 043: os modelos que estão na memória
RESPOSTAS = "saida/respostas"
PORTEIRO_CABE = 0
PORTEIRO_ESPERE = 1
PORTEIRO_SEM_SERVIDOR = 2
PORTEIRO_FALHA = 3  # erro de uso ou falha do porteiro; também a saída ilegível e o tempo limite
MOTIVO_TAMANHO = "length"
LEITURA_INCOMPLETA = "leitura_incompleta"  # causa da ocorrência (brief 042, G1)
# Brief 027: estourar o tempo é falha como qualquer outra (modelo local indisponível).
TEMPO_LIMITE_OLLAMA_SEGUNDOS = 900
TEMPO_LIMITE_TAGS_SEGUNDOS = 30

Executar = Callable[[Sequence[str]], str]  # devolve a saída padrão do porteiro
Enviar = Callable[[str, dict[str, Any]], dict[str, Any]]
Tags = Callable[[str], dict[str, Any]]


def _executar_processo(comando: Sequence[str], tempo_limite: float) -> str:
    """Roda o `porteiro` e devolve a saída padrão; quem decide é o JSON (brief 030)."""
    return subprocess.run(
        list(comando), capture_output=True, text=True, check=False, timeout=tempo_limite
    ).stdout


def _consultar_tags(url: str) -> dict[str, Any]:
    """GET no Ollama local, só leitura, sem proxy: a lista de modelos (brief 030) e a dos
    que estão na memória (brief 043)."""
    abridor = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with abridor.open(url, timeout=TEMPO_LIMITE_TAGS_SEGUNDOS) as resposta:
        dados: dict[str, Any] = json.loads(resposta.read().decode("utf-8"))
    return dados


def _sem_prefixo(digest: str) -> str:
    return digest.removeprefix("sha256:")


def _enviar_http(url: str, corpo: dict[str, Any]) -> dict[str, Any]:
    """POST no Ollama local, sem passar por proxy nenhum."""
    abridor = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    pedido = urllib.request.Request(
        url,
        data=json.dumps(corpo).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with abridor.open(pedido, timeout=TEMPO_LIMITE_OLLAMA_SEGUNDOS) as resposta:
        dados: dict[str, Any] = json.loads(resposta.read().decode("utf-8"))
    return dados


def _agora() -> datetime.datetime:
    return datetime.datetime.now(datetime.UTC)


@dataclass(frozen=True)
class ResultadoPorteiro:
    resultado: ResultadoLocal
    causa: CausaIndisponivel | None


@dataclass(frozen=True)
class Resultado:
    """O que o módulo informa a quem chama (o conferente local, brief 017)."""

    resultado: ResultadoLocal
    causa: CausaIndisponivel | None
    situacao: SituacaoResposta | None
    respostas: RespostaLocal | None
    fracao_contexto: float
    duracao_segundos: float
    resposta: str | None  # caminho da resposta gravada, quando houve envio


class ModeloLocal:
    def __init__(
        self,
        config: Config,
        arquivos: Arquivos,
        registro: Registro,
        executar: Executar | None = None,
        enviar: Enviar = _enviar_http,
        relogio: Callable[[], datetime.datetime] = _agora,
        dormir: Callable[[float], None] = time.sleep,
        tags: Tags = _consultar_tags,
    ) -> None:
        self._local = config.geral.modelo_local
        self._arquivos = arquivos
        self._registro = registro
        tempo = self._local.porteiro_tempo_limite_segundos
        self._executar: Executar = executar or (lambda c: _executar_processo(c, tempo))
        self._enviar = enviar
        self._relogio = relogio
        self._dormir = dormir
        self._tags = tags
        # Brief 043: o "não cabe" que esgotou a espera vale até o fim do comando da fábrica.
        # Brief 030: o digest é conferido uma vez por comando.
        self._nao_cabe: ResultadoPorteiro | None = None
        self._modelo_conferido: bool | None = None

    @property
    def etiqueta(self) -> str | None:
        return self._local.etiqueta_completa

    def disponivel_na_configuracao(self) -> bool:
        """Etiqueta ou digest vazios: máquina sem Ollama, vale a válvula de escape."""
        return bool(self._local.etiqueta_completa) and bool(self._local.digest)

    # --- porteiro -----------------------------------------------------------

    def nova_consulta(self) -> None:
        """Esquece o que o comando anterior soube do porteiro e do digest."""
        self._nao_cabe = None
        self._modelo_conferido = None

    def _comando_porteiro(self, modelo: str) -> list[str]:
        local = self._local
        return [
            local.porteiro_python,
            local.porteiro_caminho,
            "cabe",
            modelo,
            "--porta",
            str(local.porta),
            "--json",
        ]

    def _ocorrencia(self, causa: str, detalhe: str, rodada: str | None, peca: str | None) -> None:
        self._registro.ocorrencia(
            Ocorrencia(
                tipo="pausa",
                causa=causa,
                inicio=self._relogio(),
                fim=None,
                peca=peca,
                rodada=rodada,
                detalhe=detalhe,
            )
        )

    def _codigo_do_porteiro(self, modelo: str) -> tuple[int, str]:
        """O `codigo_de_saida` do JSON e a razão; tudo que não é resposta legível vale 3."""
        try:
            saida = self._executar(self._comando_porteiro(modelo))
        except Exception as erro:  # ausente, com erro ou passou do tempo limite
            return PORTEIRO_FALHA, f"o porteiro não respondeu ({type(erro).__name__})"
        try:
            lido = json.loads(saida)
        except (TypeError, ValueError):
            return PORTEIRO_FALHA, "a saída do porteiro não é JSON"
        codigo = lido.get("codigo_de_saida") if isinstance(lido, dict) else None
        if type(codigo) is not int:
            return PORTEIRO_FALHA, "a resposta do porteiro não tem codigo_de_saida inteiro"
        if codigo not in (PORTEIRO_CABE, PORTEIRO_ESPERE, PORTEIRO_SEM_SERVIDOR):
            codigo = PORTEIRO_FALHA
        return codigo, str(lido.get("razao") or "")

    def consultar_porteiro(
        self, modelo: str, rodada: str | None = None, peca: str | None = None
    ) -> ResultadoPorteiro:
        """Pergunta ao porteiro, salvo depois de um "não cabe" que esgotou a espera: ele
        vale até `nova_consulta` (brief 043)."""
        return self._nao_cabe or self._consultar(modelo, rodada, peca)

    def _na_memoria(self, modelo: str) -> bool:
        """Brief 043: o modelo está carregado no Ollama desta porta? Leitura com erro ou
        ilegível vale como não: quem responde é o porteiro."""
        try:
            lido = self._tags(f"http://{ENDERECO_TAGS}:{self._local.porta}{CAMINHO_PS}")
            return any(modelo in (m.get("name"), m.get("model")) for m in lido["models"])
        except Exception:
            return False

    def _liberado(self, modelo: str, rodada: str | None, peca: str | None) -> ResultadoPorteiro:
        """Brief 043: uma consulta ao porteiro por carga do modelo, e não por conferência."""
        if self._na_memoria(modelo):
            return ResultadoPorteiro("rodou", None)
        return self.consultar_porteiro(modelo, rodada, peca)

    def _consultar(self, modelo: str, rodada: str | None, peca: str | None) -> ResultadoPorteiro:
        intervalo = self._local.porteiro_intervalo_segundos
        novas = (self._local.porteiro_espera_maxima_minutos * 60) // intervalo
        for tentativa in range(novas + 1):
            codigo, razao = self._codigo_do_porteiro(modelo)
            if codigo == PORTEIRO_CABE:
                return ResultadoPorteiro("rodou" if tentativa == 0 else "esperou_e_rodou", None)
            if codigo == PORTEIRO_ESPERE and tentativa < novas:
                self._dormir(intervalo)
                continue
            if codigo == PORTEIRO_FALHA:
                self._ocorrencia("porteiro", f"porteiro respondeu 3: {razao}", rodada, peca)
            resultado = ResultadoPorteiro("indisponivel", "porteiro")
            if codigo == PORTEIRO_ESPERE:
                self._nao_cabe = resultado
            return resultado
        raise AssertionError("inalcançável")

    def _confere_o_digest(self, rodada: str | None, peca: str | None) -> bool:
        """O digest do modelo no Ollama é o do config.toml? Uma vez por comando."""
        if self._modelo_conferido is not None:
            return self._modelo_conferido
        local = self._local
        esperado = _sem_prefixo(local.digest or "")
        url = f"http://{ENDERECO_TAGS}:{local.porta}{CAMINHO_TAGS}"
        detalhe: str | None = None
        try:
            modelos = self._tags(url).get("models") or []
            achado = next(
                (
                    m
                    for m in modelos
                    if isinstance(m, dict) and m.get("name") == local.etiqueta_completa
                ),
                None,
            )
            if achado is None:
                detalhe = f"modelo local não encontrado: {local.etiqueta_completa} fora de {url}"
            elif _sem_prefixo(str(achado.get("digest") or "")) != esperado:
                detalhe = (
                    "digest do modelo local diferente do config.toml: "
                    f"Ollama {achado.get('digest')}, config.toml {local.digest}"
                )
        except Exception as erro:
            detalhe = (
                f"modelo local não encontrado: a consulta a {url} falhou ({type(erro).__name__}); "
                f"config.toml {local.digest}"
            )
        if detalhe is not None:
            self._ocorrencia("falha", detalhe, rodada, peca)
        self._modelo_conferido = detalhe is None
        return self._modelo_conferido

    # --- contexto -----------------------------------------------------------

    def estimar_tokens(self, texto: str, teto_saida: int) -> int:
        """Estimativa pessimista: caracteres pelo divisor do config, para cima, mais o teto."""
        return math.ceil(len(texto) / self._local.divisor_caracteres_por_token) + teto_saida

    @staticmethod
    def texto_enviado(pedido: Pedido) -> str:
        """O texto que vai ao modelo; o condutor estima por ele também (brief 042)."""
        return "\n\n".join(cerca.texto_da_parte(parte) for parte in pedido.partes)

    # --- conferência ----------------------------------------------------------

    def conferir(self, pedido: Pedido) -> Resultado:
        if pedido.servico != "local":
            raise ValueError(f"{pedido.nome}: pedido não é do modelo local")
        texto = self.texto_enviado(pedido)
        estimativa = self.estimar_tokens(texto, pedido.teto_saida)
        fracao = estimativa / self._local.num_ctx
        etiqueta = self._local.etiqueta_completa
        if not self.disponivel_na_configuracao() or etiqueta is None:
            return Resultado("indisponivel", "falha", None, None, fracao, 0.0, None)
        if self._modelo_conferido is False:  # nenhum pedido sairá: não há o que perguntar
            return Resultado("indisponivel", "falha", None, None, fracao, 0.0, None)
        porteiro = self._liberado(etiqueta, pedido.rodada, pedido.peca)
        if porteiro.resultado == "indisponivel":
            return Resultado("indisponivel", porteiro.causa, None, None, fracao, 0.0, None)
        if not self._confere_o_digest(pedido.rodada, pedido.peca):
            return Resultado("indisponivel", "falha", None, None, fracao, 0.0, None)
        if estimativa > self._local.num_ctx:
            return Resultado("indisponivel", "contexto", None, None, fracao, 0.0, None)
        corpo: dict[str, Any] = {
            "model": etiqueta,
            "messages": [{"role": "user", "content": texto}],
            "format": pedido.esquema,
            "options": {"num_ctx": self._local.num_ctx, "num_predict": pedido.teto_saida},
            "stream": False,
            "think": False,  # brief 042: sem isso, o gemma4 gasta a saída raciocinando
        }
        url = f"http://{ENDERECO}:{self._local.porta}{CAMINHO_CONVERSA}"
        inicio = self._relogio()
        try:
            bruto = self._enviar(url, corpo)
            conteudo = str(bruto["message"]["content"])
        except Exception:
            return Resultado("indisponivel", "falha", None, None, fracao, 0.0, None)
        fim = self._relogio()
        duracao = (fim - inicio).total_seconds()
        motivo = bruto.get("done_reason")
        situacao, respostas = self._situacao(pedido, conteudo, motivo)
        tokens = Tokens(
            entrada=int(bruto.get("prompt_eval_count") or 0),
            cache=0,
            raciocinio=0,
            saida=int(bruto.get("eval_count") or 0),
        )
        if not self._leu_inteiro(pedido, tokens.entrada):
            situacao, respostas = "fora_do_formato", None
        caminho = f"{RESPOSTAS}/{pedido.nome}.json"
        self._arquivos.gravar_json(
            caminho,
            Resposta(
                pedido=pedido.nome,
                modelo=etiqueta,
                conteudo=conteudo,
                bruto=bruto,
                motivo_parada=str(motivo) if motivo is not None else None,
                tokens=tokens,
                situacao=situacao,
                recebida_em=fim,
            ),
        )
        self._registro.chamada(
            Chamada(
                rodada=pedido.rodada,
                peca=pedido.peca,
                pedido=pedido.nome,
                tarefa="conferente_local",
                modelo=etiqueta,
                tokens_entrada=tokens.entrada,
                tokens_cache=0,
                tokens_raciocinio=0,
                tokens_saida=tokens.saida,
                custo_milionesimos=0,
                duracao_segundos=duracao,
                momento=fim,
            )
        )
        return Resultado(porteiro.resultado, None, situacao, respostas, fracao, duracao, caminho)

    def _leu_inteiro(self, pedido: Pedido, lidos: int) -> bool:
        """Os tokens lidos ficaram longe do fim da janela? Sem contagem, não há como saber."""
        limite = self._local.fracao_maxima_contexto_lido * self._local.num_ctx
        if 0 < lidos < limite:
            return True
        detalhe = f"{pedido.nome}: {lidos} tokens lidos, janela de {self._local.num_ctx}"
        if lidos <= 0:
            detalhe = f"{pedido.nome}: resposta sem a contagem de tokens lidos"
        self._ocorrencia(LEITURA_INCOMPLETA, detalhe, pedido.rodada, pedido.peca)
        return False

    @staticmethod
    def _situacao(
        pedido: Pedido, conteudo: str, motivo: object
    ) -> tuple[SituacaoResposta, RespostaLocal | None]:
        if motivo == MOTIVO_TAMANHO or cerca.tem_marca(conteudo):
            return "fora_do_formato", None
        modelo = MODELOS_RESPOSTA.get(pedido.formato or "", RespostaLocal)
        try:
            lida = modelo.model_validate_json(conteudo)
        except ValidationError:
            return "fora_do_formato", None
        return "ok", lida if isinstance(lida, RespostaLocal) else None
