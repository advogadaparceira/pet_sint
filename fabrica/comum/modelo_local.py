"""Único arquivo que fala com o Ollama (ARQUITETURA §7.2 e §5.12.4).

Todo pedido ao modelo acontece com a vez do porteiro na mão, aberta por `ModeloLocal.vez()`
uma vez por lote (brief 045). Quem pede, espera e devolve é `porteiro_cliente.py`, cópia sem
edição do arquivo do porteiro, que só este módulo usa.

Só informa o resultado (rodou, indisponível) e nunca decide o destino da peça: não sabe a
classe de risco nem a janela. Nunca inicia, para ou reinicia o Ollama. A vez e o HTTP chegam
por parâmetro, para que os testes os troquem por falsos.
"""

from __future__ import annotations

import contextlib
import datetime
import json
import math
import urllib.request
from collections.abc import Callable, Iterator
from dataclasses import dataclass, replace
from typing import Any

from pydantic import ValidationError

from fabrica.comum import cerca
from fabrica.comum.arquivos import Arquivos
from fabrica.comum.config import Config
from fabrica.comum.formatos import (
    MODELOS_RESPOSTA,
    CausaIndisponivel,
    Chamada,
    Modelo,
    Ocorrencia,
    Pedido,
    Resposta,
    RespostaLocal,
    ResultadoLocal,
    SituacaoResposta,
    Tokens,
)
from fabrica.comum.porteiro_cliente import SemVez, Vez, vez_do_modelo
from fabrica.comum.registro import Registro

ENDERECO = "127.0.0.1"
CAMINHO_CONVERSA = "/api/chat"
# Brief 030: o digest do modelo é conferido na lista de modelos do Ollama.
ENDERECO_TAGS = "localhost"
CAMINHO_TAGS = "/api/tags"
RESPOSTAS = "saida/respostas"
PROJETO = "pet_sint"  # o nome da fábrica na fila do porteiro
SEM_FILA = "porteiro sem resposta utilizável"  # o arquivo do porteiro seguiria sem a fila
MOTIVO_TAMANHO = "length"
LEITURA_INCOMPLETA = "leitura_incompleta"  # causa da ocorrência (brief 042, G1)
# Brief 027: estourar o tempo é falha como qualquer outra (modelo local indisponível).
TEMPO_LIMITE_OLLAMA_SEGUNDOS = 900
TEMPO_LIMITE_TAGS_SEGUNDOS = 30

AbrirVez = Callable[..., Vez]  # `vez_do_modelo`, ou a falsa dos testes
Enviar = Callable[[str, dict[str, Any]], dict[str, Any]]
Tags = Callable[[str], dict[str, Any]]


def _consultar_tags(url: str) -> dict[str, Any]:
    """GET no Ollama local, só leitura, sem proxy: a lista de modelos (brief 030)."""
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
class Resultado:
    """O que o módulo informa a quem chama (o conferente local, brief 017)."""

    resultado: ResultadoLocal
    causa: CausaIndisponivel | None
    situacao: SituacaoResposta | None
    respostas: RespostaLocal | None
    fracao_contexto: float
    duracao_segundos: float
    resposta: str | None  # caminho da resposta gravada, quando houve envio
    lida: Modelo | None = None  # brief 057: a resposta no formato que o pedido trouxe


class ModeloLocal:
    def __init__(
        self,
        config: Config,
        arquivos: Arquivos,
        registro: Registro,
        abrir_vez: AbrirVez | None = None,
        enviar: Enviar = _enviar_http,
        relogio: Callable[[], datetime.datetime] = _agora,
        tags: Tags = _consultar_tags,
    ) -> None:
        self._local = config.geral.modelo_local
        self._arquivos = arquivos
        self._registro = registro
        self._abrir_vez: AbrirVez = abrir_vez or vez_do_modelo
        self._enviar = enviar
        self._relogio = relogio
        self._tags = tags
        self._vez: Vez | None = None
        self.conferidas = 0  # respostas recebidas desde que a vez atual, ou a última, abriu
        self.nova_consulta()

    @property
    def etiqueta(self) -> str | None:
        return self._local.etiqueta_completa

    def disponivel_na_configuracao(self) -> bool:
        """Etiqueta ou digest vazios: máquina sem Ollama, vale a válvula de escape."""
        return bool(self._local.etiqueta_completa) and bool(self._local.digest)

    # --- a vez do porteiro (brief 045) ---------------------------------------

    def nova_consulta(self) -> None:
        """Esquece o que o comando anterior soube da vez e do digest: os dois valem por
        comando da fábrica."""
        self.recusa: str | None = None  # por que a vez não veio neste comando
        self.recusadas = 0  # conferências não feitas por falta da vez neste comando
        self._modelo_conferido: bool | None = None

    def precisa_da_vez(self) -> bool:
        """O envio depende só da vez? Não, se ela já está aberta, se já foi recusada neste
        comando ou se nenhum pedido sairia de qualquer modo."""
        return (
            self.disponivel_na_configuracao()
            and self._modelo_conferido is not False
            and self._vez is None
            and self.recusa is None
        )

    @contextlib.contextmanager
    def vez(self) -> Iterator[bool]:
        """A vez de usar o modelo, uma por lote; entrega se ela foi concedida. Recusada,
        nada é enviado, e o mesmo comando não pede de novo. Na saída, também com erro ou
        interrupção, o arquivo do porteiro devolve a vez e tira o modelo da memória quando
        o porteiro manda."""
        if self._vez is not None:
            raise RuntimeError("erro de programa: já há outra vez aberta")
        etiqueta = self._local.etiqueta_completa
        if etiqueta is None:
            raise RuntimeError("erro de programa: vez pedida sem etiqueta no config.toml")
        self.conferidas = 0
        if self.recusa is not None:
            yield False
            return
        with contextlib.ExitStack() as pilha:
            try:
                vez = pilha.enter_context(
                    self._abrir_vez(
                        etiqueta,
                        porta=self._local.porta,
                        projeto=PROJETO,
                        esperar_s=self._local.porteiro_espera_maxima_minutos * 60,
                    )
                )
            except SemVez as erro:
                self._recusar(str(erro))
            else:
                if vez.na_fila:
                    self._vez = vez
                else:
                    pilha.close()  # sem a fila, a fábrica não usa o modelo: sai na hora
                    self._recusar(SEM_FILA)
            try:
                yield self._vez is not None
            finally:
                self._vez = None

    def deve_devolver(self) -> bool:
        """O porteiro pediu a vez de volta? Pergunte depois de cada conferência."""
        return self._vez is not None and self._vez.deve_devolver()

    def _recusar(self, texto: str) -> None:
        self.recusa = texto
        self._ocorrencia("porteiro", texto, None, None)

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
        """O pedido do conferente local: só vale a resposta no formato dele."""
        feito = self.pedir(pedido)
        lida = feito.lida
        return replace(feito, respostas=lida if isinstance(lida, RespostaLocal) else None)

    def pedir(self, pedido: Pedido) -> Resultado:
        """Brief 057: qualquer pedido ao modelo local, com a resposta validada no formato que
        ele traz. Só com a vez aberta."""
        if pedido.servico != "local":
            raise ValueError(f"{pedido.nome}: pedido não é do modelo local")
        texto = self.texto_enviado(pedido)
        estimativa = self.estimar_tokens(texto, pedido.teto_saida)
        fracao = estimativa / self._local.num_ctx
        etiqueta = self._local.etiqueta_completa
        if not self.disponivel_na_configuracao() or etiqueta is None:
            return Resultado("indisponivel", "falha", None, None, fracao, 0.0, None)
        if self._modelo_conferido is False:  # nenhum pedido sairá: não há o que conferir
            return Resultado("indisponivel", "falha", None, None, fracao, 0.0, None)
        if self.recusa is not None:
            self.recusadas += 1
            return Resultado("indisponivel", "porteiro", None, None, fracao, 0.0, None)
        if self._vez is None:  # a trava do brief 045: sem a vez, nada é enviado
            raise RuntimeError(f"erro de programa: {pedido.nome} sem a vez do modelo local")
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
        situacao, lida = self._situacao(pedido, conteudo, motivo)
        tokens = Tokens(
            entrada=int(bruto.get("prompt_eval_count") or 0),
            cache=0,
            raciocinio=0,
            saida=int(bruto.get("eval_count") or 0),
        )
        if not self._leu_inteiro(pedido, tokens.entrada):
            situacao, lida = "fora_do_formato", None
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
                tarefa=pedido.tarefa,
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
        self.conferidas += 1
        return Resultado("rodou", None, situacao, None, fracao, duracao, caminho, lida)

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
    ) -> tuple[SituacaoResposta, Modelo | None]:
        if motivo == MOTIVO_TAMANHO or cerca.tem_marca(conteudo):
            return "fora_do_formato", None
        modelo = MODELOS_RESPOSTA.get(pedido.formato or "", RespostaLocal)
        try:
            return "ok", modelo.model_validate_json(conteudo)
        except ValidationError:
            return "fora_do_formato", None
