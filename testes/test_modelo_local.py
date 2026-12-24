"""Teste de aceite do brief 007: `fabrica/comum/modelo_local.py`, com falsos."""

from __future__ import annotations

import dataclasses
import datetime
import json
import shutil
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest

from fabrica.comum import config
from fabrica.comum.arquivos import Arquivos
from fabrica.comum.config import Config
from fabrica.comum.formatos import ParteDoPedido, Pedido, Resposta, RespostaLocal, esquema_resposta
from fabrica.comum.modelo_local import ModeloLocal, Resultado
from fabrica.comum.porteiro_cliente import SemVez
from fabrica.comum.registro import Registro
from testes import apoio_config

RAIZ = Path(__file__).resolve().parent.parent
INICIO = datetime.datetime(2026, 11, 21, 23, 0, tzinfo=datetime.UTC)
PECA = "e01_embargos_declaracao_001"
ETIQUETA = "gemma3:27b"
URL = "http://127.0.0.1:11434/api/chat"
CONCEDIDA = "concedida"
SEM_FILA = "sem_fila"  # o arquivo do porteiro seguiu sem a fila: `na_fila` falso
RESPOSTA_OK = {"itens": [{"item": "coerencia", "resposta": "passa", "trecho": "t"}]}


class VezFalsa:
    """O que `vez_do_modelo` devolve, sem processo nem rede (brief 045)."""

    def __init__(self, porteiro: Porteiro, modelo: str) -> None:
        self.porteiro = porteiro
        self.modelo = modelo
        self.na_fila = False
        self.perguntas = 0

    def __enter__(self) -> VezFalsa:
        fila = self.porteiro
        resposta = fila.respostas.pop(0) if fila.respostas else fila.sempre
        if resposta not in (CONCEDIDA, SEM_FILA):
            raise SemVez(resposta, self.modelo)
        self.na_fila = fila.aberta = resposta == CONCEDIDA
        return self

    def __exit__(self, *_: object) -> None:
        self.porteiro.aberta = False
        self.porteiro.devolvidas += 1

    def deve_devolver(self) -> bool:
        self.perguntas += 1
        limites = self.porteiro.devolver_apos
        if not limites or self.perguntas < limites[0]:
            return False
        limites.pop(0)
        return True


class Porteiro:
    """Falso da fila do porteiro (brief 045). `respostas`, em ordem: CONCEDIDA, SEM_FILA ou a
    razão do `SemVez`; acabada a lista, vale `sempre`. `devolver_apos`: na primeira vez da
    lista, em qual pergunta o `deve_devolver` responde sim."""

    def __init__(self, respostas: Sequence[str] = (), sempre: str = CONCEDIDA) -> None:
        self.respostas = list(respostas)
        self.sempre = sempre
        self.devolver_apos: list[int] = []
        self.pedidos: list[dict[str, Any]] = []
        self.aberta = False
        self.devolvidas = 0

    def __call__(self, modelo: str, **opcoes: Any) -> Any:
        self.pedidos.append({"modelo": modelo, **opcoes})
        return VezFalsa(self, modelo)


def tags_do_config(lida: Any) -> Any:
    """A leitura falsa do `/api/tags`: o modelo e o digest do config.toml do teste."""
    local = lida.geral.modelo_local
    modelo = {"name": local.etiqueta_completa, "digest": local.digest}
    return lambda url: {"models": [modelo]}


class Ollama:
    """Falso do HTTP do Ollama."""

    def __init__(self, respostas: list[dict[str, Any] | Exception] | None = None) -> None:
        self.respostas = list(respostas or [])
        self.pedidos: list[tuple[str, dict[str, Any]]] = []

    def __call__(self, url: str, corpo: dict[str, Any]) -> dict[str, Any]:
        self.pedidos.append((url, corpo))
        resposta = self.respostas.pop(0)
        if isinstance(resposta, Exception):
            raise resposta
        return resposta


def resposta_ollama(conteudo: str, motivo: str = "stop") -> dict[str, Any]:
    return {
        "model": ETIQUETA,
        "message": {"role": "assistant", "content": conteudo},
        "done": True,
        "done_reason": motivo,
        "prompt_eval_count": 1200,
        "eval_count": 300,
    }


class Relogio:
    def __init__(self) -> None:
        self.agora = INICIO

    def __call__(self) -> datetime.datetime:
        self.agora += datetime.timedelta(seconds=2)
        return self.agora


def preparar(tmp_path: Path, etiqueta: str = ETIQUETA, digest: str = "sha256:abc") -> Path:
    (tmp_path / "config").mkdir()
    shutil.copy(RAIZ / "config/gasto.toml", tmp_path / "config/gasto.toml")
    texto = (RAIZ / "config/config.toml").read_text(encoding="utf-8")
    texto = apoio_config.provisorio(texto, etiqueta_completa=etiqueta, digest=digest)
    (tmp_path / "config/config.toml").write_text(texto, encoding="utf-8")
    return tmp_path


def com_local(lida: Config, **valores: Any) -> Config:
    """O config com valores próprios na seção [modelo_local]."""
    local = lida.geral.modelo_local.model_copy(update=valores)
    return dataclasses.replace(lida, geral=lida.geral.model_copy(update={"modelo_local": local}))


class Ambiente:
    def __init__(self, raiz: Path, porteiro: Porteiro, ollama: Ollama) -> None:
        self.porteiro = porteiro
        self.ollama = ollama
        relogio = Relogio()
        self.arquivos = Arquivos(raiz, relogio=relogio)
        # Brief 042: a janela e o divisor destes testes são deles, e não os do config.toml.
        self.config = com_local(
            config.carregar(self.arquivos), num_ctx=16_384, divisor_caracteres_por_token=3.0
        )
        self.registro = Registro(self.arquivos)
        self.local = ModeloLocal(
            self.config,
            self.arquivos,
            self.registro,
            abrir_vez=porteiro,
            enviar=ollama,
            relogio=relogio,
            tags=tags_do_config(self.config),
        )

    def conferir(self, pedido: Pedido) -> Resultado:
        """Uma conferência dentro de uma vez própria."""
        with self.local.vez():
            return self.local.conferir(pedido)


def pedido(texto: str = "Confira a peça.", teto: int = 2000) -> Pedido:
    return Pedido(
        nome=f"{PECA}_v1_conferente_local_t1",
        servico="local",
        rodada="e01",
        peca=PECA,
        versao=1,
        tarefa="conferente_local",
        tentativa=1,
        modelo=ETIQUETA,
        esforco=None,
        teto_saida=teto,
        partes=[ParteDoPedido(nome="instrucoes", texto=texto)],
        formato="RespostaLocal",
        esquema=esquema_resposta(RespostaLocal),
        criado_em=INICIO,
    )


@pytest.fixture
def raiz(tmp_path: Path) -> Path:
    return preparar(tmp_path)


# 1 ------------------------------------------------------------------------


def test_conferir_com_porteiro_indisponivel_nao_envia(raiz: Path) -> None:
    amb = Ambiente(raiz, Porteiro(["vez_nao_veio"]), Ollama())
    resultado = amb.conferir(pedido())
    assert (resultado.resultado, resultado.causa) == ("indisponivel", "porteiro")
    assert amb.ollama.pedidos == []


# 2 ------------------------------------------------------------------------


def test_estimativa_pessimista(raiz: Path) -> None:
    amb = Ambiente(raiz, Porteiro(), Ollama())
    assert amb.local.estimar_tokens("a" * 300, 100) == 200
    assert amb.local.estimar_tokens("a" * 301, 100) == 201  # arredonda para cima


def test_pedido_maior_que_o_contexto_nao_e_enviado(raiz: Path) -> None:
    amb = Ambiente(raiz, Porteiro(), Ollama())
    # 16384 de contexto: 3 * (16384 - 2000) + 3 caracteres dá 14385 + 2000 = 16385 tokens.
    texto = "a" * (3 * (16_384 - 2_000) + 3)
    resultado = amb.conferir(pedido(texto, teto=2_000))
    assert (resultado.resultado, resultado.causa) == ("indisponivel", "contexto")
    assert resultado.fracao_contexto == pytest.approx(16_385 / 16_384)
    assert amb.ollama.pedidos == []


def test_pedido_que_cabe_exatamente_e_enviado(raiz: Path) -> None:
    amb = Ambiente(raiz, Porteiro(), Ollama([resposta_ollama(json.dumps(RESPOSTA_OK))]))
    texto = "a" * (3 * (16_384 - 2_000))
    resultado = amb.conferir(pedido(texto, teto=2_000))
    assert resultado.resultado == "rodou"
    assert resultado.fracao_contexto == pytest.approx(1.0)


def test_fracao_do_contexto_informada(raiz: Path) -> None:
    amb = Ambiente(raiz, Porteiro(), Ollama([resposta_ollama(json.dumps(RESPOSTA_OK))]))
    texto = "a" * (3 * 10_288)  # 10288 + 2000 = 12288 = 75% de 16384
    resultado = amb.conferir(pedido(texto, teto=2_000))
    assert resultado.fracao_contexto == pytest.approx(0.75)


# 3 ------------------------------------------------------------------------


def test_num_ctx_explicito_e_esquema_no_formato(raiz: Path) -> None:
    amb = Ambiente(raiz, Porteiro(), Ollama([resposta_ollama(json.dumps(RESPOSTA_OK))]))
    resultado = amb.conferir(pedido())
    assert resultado.resultado == "rodou" and resultado.situacao == "ok"
    url, corpo = amb.ollama.pedidos[0]
    assert url == URL
    assert corpo["model"] == ETIQUETA
    assert corpo["options"]["num_ctx"] == 16_384
    assert corpo["options"]["num_predict"] == 2_000
    assert corpo["format"] == esquema_resposta(RespostaLocal)
    assert corpo["stream"] is False
    assert corpo["think"] is False  # brief 042: sem isso o gemma4 gasta a saída raciocinando
    assert set(corpo) == {"model", "messages", "format", "options", "stream", "think"}


def test_resposta_gravada_como_chegou(raiz: Path) -> None:
    conteudo = json.dumps(RESPOSTA_OK, indent=4) + "\n "
    amb = Ambiente(raiz, Porteiro(), Ollama([resposta_ollama(conteudo)]))
    resultado = amb.conferir(pedido())
    assert resultado.resultado == "rodou"
    assert resultado.respostas == RespostaLocal.model_validate_json(conteudo)
    assert resultado.duracao_segundos > 0
    gravada = amb.arquivos.ler_json(f"saida/respostas/{PECA}_v1_conferente_local_t1.json", Resposta)
    assert gravada.conteudo == conteudo
    assert gravada.situacao == "ok"
    chamadas = amb.registro.chamadas()
    assert [(c.tarefa, c.custo_milionesimos) for c in chamadas] == [("conferente_local", 0)]


# 4 ------------------------------------------------------------------------


def test_encerrada_por_tamanho_e_fora_do_formato(raiz: Path) -> None:
    amb = Ambiente(raiz, Porteiro(), Ollama([resposta_ollama('{"itens": [', "length")]))
    resultado = amb.conferir(pedido())
    assert resultado.resultado == "rodou"
    assert resultado.situacao == "fora_do_formato"
    assert resultado.respostas is None


def test_fora_do_esquema_e_fora_do_formato(raiz: Path) -> None:
    ruim = json.dumps({"itens": [{"item": "estilo", "resposta": "passa", "trecho": "t"}]})
    amb = Ambiente(raiz, Porteiro(), Ollama([resposta_ollama(ruim)]))
    resultado = amb.conferir(pedido())
    assert resultado.situacao == "fora_do_formato"
    gravada = amb.arquivos.ler_json(f"saida/respostas/{PECA}_v1_conferente_local_t1.json", Resposta)
    assert gravada.conteudo == ruim


def test_falha_do_ollama_indisponivel(raiz: Path) -> None:
    amb = Ambiente(raiz, Porteiro(), Ollama([OSError("conexão recusada")]))
    resultado = amb.conferir(pedido())
    assert (resultado.resultado, resultado.causa) == ("indisponivel", "falha")


# 5 ------------------------------------------------------------------------


@pytest.mark.parametrize(("etiqueta", "digest"), [("", "sha256:abc"), (ETIQUETA, ""), ("", "")])
def test_sem_etiqueta_ou_digest_indisponivel_sem_chamar(
    tmp_path: Path, etiqueta: str, digest: str
) -> None:
    amb = Ambiente(preparar(tmp_path, etiqueta, digest), Porteiro(), Ollama())
    resultado = amb.local.conferir(pedido())
    assert resultado.resultado == "indisponivel"
    assert amb.porteiro.pedidos == [] and amb.ollama.pedidos == []


def test_configuracao_com_etiqueta_e_digest_vazios_fica_indisponivel(tmp_path: Path) -> None:
    (tmp_path / "config").mkdir()
    shutil.copy(RAIZ / "config/gasto.toml", tmp_path / "config/gasto.toml")
    texto = (RAIZ / "config/config.toml").read_text(encoding="utf-8")
    (tmp_path / "config/config.toml").write_text(apoio_config.provisorio(texto), "utf-8")
    amb = Ambiente(tmp_path, Porteiro(), Ollama())
    assert not amb.local.disponivel_na_configuracao()


# 6 ------------------------------------------------------------------------


def test_so_conversa_no_127_e_sem_keep_alive(raiz: Path) -> None:
    amb = Ambiente(
        raiz,
        Porteiro(),
        Ollama([resposta_ollama(json.dumps(RESPOSTA_OK)), resposta_ollama("{", "length")]),
    )
    amb.conferir(pedido())
    amb.conferir(pedido().model_copy(update={"nome": f"{PECA}_v2_conferente_local_t1"}))
    assert [url for url, _ in amb.ollama.pedidos] == [URL] * 2
    for _, corpo in amb.ollama.pedidos:
        assert "keep_alive" not in json.dumps(corpo)


def test_pedido_que_nao_e_local_recusado(raiz: Path) -> None:
    amb = Ambiente(raiz, Porteiro(), Ollama())
    with pytest.raises(ValueError):
        amb.local.conferir(pedido().model_copy(update={"servico": "claude"}))


# Brief 042, G1: leitura integral ------------------------------------------------


def com_tokens(tokens: object) -> dict[str, Any]:
    resposta = resposta_ollama(json.dumps(RESPOSTA_OK))
    if tokens is None:
        del resposta["prompt_eval_count"]
    else:
        resposta["prompt_eval_count"] = tokens
    return resposta


def test_janela_com_94_por_cento_passa(raiz: Path) -> None:
    amb = Ambiente(raiz, Porteiro(), Ollama([com_tokens(16_384 * 94 // 100)]))
    resultado = amb.conferir(pedido())
    assert resultado.situacao == "ok" and resultado.respostas is not None
    assert amb.registro.ocorrencias() == []


@pytest.mark.parametrize("tokens", [16_384 * 95 // 100 + 1, 16_384, 0, None])
def test_janela_cheia_ou_sem_contagem_e_fora_do_formato(raiz: Path, tokens: object) -> None:
    amb = Ambiente(raiz, Porteiro(), Ollama([com_tokens(tokens)]))
    resultado = amb.conferir(pedido())
    assert resultado.resultado == "rodou"
    assert resultado.situacao == "fora_do_formato" and resultado.respostas is None
    gravada = amb.arquivos.ler_json(f"saida/respostas/{PECA}_v1_conferente_local_t1.json", Resposta)
    assert gravada.situacao == "fora_do_formato"  # a retomada relê a mesma situação
    [ocorrencia] = amb.registro.ocorrencias()
    assert ocorrencia.causa == "leitura_incompleta"
    assert f"{PECA}_v1_conferente_local_t1" in ocorrencia.detalhe


def test_tokens_reaproveitados_nao_se_somam(raiz: Path) -> None:
    # Conclusão de viabilidade: vale o `prompt_eval_count` sozinho.
    resposta = com_tokens(9_000) | {"prompt_eval_cached_count": 8_500}
    amb = Ambiente(raiz, Porteiro(), Ollama([resposta]))
    assert amb.conferir(pedido()).situacao == "ok"


def test_estimativa_com_divisor_quebrado(raiz: Path) -> None:
    amb = Ambiente(raiz, Porteiro(), Ollama())
    local = ModeloLocal(
        com_local(amb.config, divisor_caracteres_por_token=2.7), amb.arquivos, amb.registro
    )
    assert local.estimar_tokens("a" * 1_000, 100) == 471  # 370,37 para cima


# Brief 042, parte e: o modelo da conclusão de viabilidade -----------------------


def test_config_real_traz_o_modelo_aprovado() -> None:
    local = config.carregar(Arquivos(RAIZ)).geral.modelo_local
    assert local.nome == local.etiqueta_completa == "gemma4:26b-mlx"
    assert local.digest == "f0fc7e0ae4947d382989b1f57db3d098a86b87c5b6e9523b9561ba81a2a64879"
    assert (local.num_ctx, local.divisor_caracteres_por_token) == (32_768, 2.7)
    assert local.fracao_maxima_contexto_lido == 0.95


def test_pedido_leva_o_modelo_e_a_janela_do_config_real(tmp_path: Path) -> None:
    arquivos = Arquivos(tmp_path)
    real = config.carregar(Arquivos(RAIZ))
    ollama = Ollama([resposta_ollama(json.dumps(RESPOSTA_OK))])
    modelo = ModeloLocal(
        real,
        arquivos,
        Registro(arquivos),
        abrir_vez=Porteiro(),
        enviar=ollama,
        tags=tags_do_config(real),
    )
    with modelo.vez():
        assert modelo.conferir(pedido()).situacao == "ok"
    [(_, corpo)] = ollama.pedidos
    local = real.geral.modelo_local
    assert corpo["model"] == local.etiqueta_completa
    assert corpo["options"]["num_ctx"] == local.num_ctx
    assert corpo["think"] is False and "keep_alive" not in corpo
