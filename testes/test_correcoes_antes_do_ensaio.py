"""Brief 027: as correções antes do ensaio, uma por teste.

Usa a pasta de integração do brief 018 (`testes/test_integracao.py`), com a API e o
modelo local falsos, e, onde basta, os módulos sozinhos.
"""

from __future__ import annotations

import datetime
import json
import subprocess
import urllib.request
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import anthropic
import httpx2
import pytest
from pydantic import TypeAdapter, ValidationError

from fabrica import estado
from fabrica.comum import modelo_local
from fabrica.comum.api_claude import ApiClaude
from fabrica.comum.arquivos import Arquivos
from fabrica.comum.formatos import (
    DataParcial,
    Extracao,
    Ocorrencia,
    RespostaChecklist,
    RespostaFichaInicial,
    esquema_resposta,
)
from fabrica.comum.registro import CHAMADAS
from testes.apoio_api import textos_do_envio
from testes.test_integracao import (
    EMB,
    MAN,
    Integracao,
    peca,
    preparar_e_abrir_ensaio,
)


@pytest.fixture
def integ(tmp_path: Path) -> Integracao:
    return Integracao(tmp_path)


def _pedido_http(url: str) -> httpx2.Request:
    return httpx2.Request("POST", url)


# ---------------------------------------------------------------------------
# 1. Trava contra dois comandos ao mesmo tempo
# ---------------------------------------------------------------------------


def test_segundo_comando_recusa_enquanto_o_primeiro_roda(
    integ: Integracao, capsys: pytest.CaptureFixture[str]
) -> None:
    # Brief 030: `revisar --resumo` só lê e não toma a trava; o `revisar` toma.
    with integ.arquivos.travar_comandos():
        assert integ.executar("revisar") == 3
    assert "outro comando da fábrica está rodando" in capsys.readouterr().err


def test_trava_solta_depois_do_comando(integ: Integracao) -> None:
    assert integ.executar("revisar", "--terminal") == 0
    assert integ.executar("revisar", "--terminal") == 0
    with integ.arquivos.travar_comandos():
        pass


# ---------------------------------------------------------------------------
# 2 e 3. Preparação que roda de novo; janela de 24 horas
# ---------------------------------------------------------------------------


def test_preparar_roda_duas_vezes(integ: Integracao) -> None:
    assert integ.executar("preparar") == 0
    assert integ.executar("preparar", "--semente", "11") == 0
    assert integ.existe("saida/preparacao/resumo.md")


def _servicos_com_janela(inicio: datetime.time, fim: datetime.time) -> Any:
    janela = SimpleNamespace(inicio=inicio, fim=fim)
    return SimpleNamespace(config=SimpleNamespace(geral=SimpleNamespace(janela_local=janela)))


def test_janela_com_inicio_igual_ao_fim_vale_24_horas() -> None:
    servicos = _servicos_com_janela(datetime.time(0, 0), datetime.time(0, 0))
    base = datetime.datetime(2026, 11, 28, tzinfo=datetime.UTC)
    for hora in range(24):
        for minuto in (0, 59):
            agora = base + datetime.timedelta(hours=hora, minutes=minuto)
            assert estado.dentro_da_janela(agora, servicos)
    noite = _servicos_com_janela(datetime.time(22, 0), datetime.time(6, 0))
    local = datetime.datetime(2026, 11, 28, 12, 0).astimezone()
    assert not estado.dentro_da_janela(local, noite)


# ---------------------------------------------------------------------------
# 4. Esquema de resposta aceito pela API
# ---------------------------------------------------------------------------


def test_esquema_enviado_sem_restricoes_recusadas() -> None:
    for modelo in (Extracao, RespostaChecklist, RespostaFichaInicial):
        bruto = esquema_resposta(modelo)
        pedido = SimpleNamespace(esforco="low", esquema=bruto)
        enviado = ApiClaude._saida(pedido)  # type: ignore[arg-type]
        texto = json.dumps(enviado)
        for palavra in ('"minimum"', '"maximum"', '"pattern"'):
            assert palavra not in texto, (modelo.__name__, palavra)
        assert enviado["format"] == {
            "type": "json_schema",
            "schema": anthropic.transform_schema(bruto),
        }
        assert enviado["effort"] == "low"


# ---------------------------------------------------------------------------
# 5. Arquivo oculto do Mac
# ---------------------------------------------------------------------------


def test_ds_store_nao_conta_como_arquivo_congelado(integ: Integracao) -> None:
    preparar_e_abrir_ensaio(integ)
    for pasta in ("dados", "instrucoes", "config", "fabrica"):
        (integ.raiz / pasta / ".DS_Store").write_bytes(b"\x00finder")
    (integ.raiz / "dados" / "._normas").write_bytes(b"\x00")
    assert integ.executar("avancar") == 0
    assert not integ.ocorrencias("congelamento")
    assert ".DS_Store" in (Path(__file__).resolve().parent.parent / ".gitignore").read_text()


# ---------------------------------------------------------------------------
# 6 e 7. Ensaio novo com o anterior parado; ensaio repetido por engano
# ---------------------------------------------------------------------------


def test_ensaio_novo_anda_com_o_anterior_parado(
    integ: Integracao, capsys: pytest.CaptureFixture[str]
) -> None:
    preparar_e_abrir_ensaio(integ)
    integ.local.falha = True
    integ.executar("avancar")
    alvo = integ.raiz / "instrucoes/checklist.md"
    alvo.write_text(alvo.read_text("utf-8") + "\n", "utf-8")
    integ.api.instrucoes[alvo.read_text("utf-8")] = "checklist"  # a API falsa reconhece
    subprocess.run(["git", "commit", "-qam", "conserto"], cwd=integ.raiz, check=True)
    integ.local.falha = False
    assert integ.executar("ensaio", "--novo", "--semente", "7") == 0
    capsys.readouterr()
    for _ in range(3):
        integ.executar("avancar")
    saida = capsys.readouterr()
    assert integ.arquivos.listar("saida/respostas", "e02_*")
    assert integ.arquivos.listar("saida/rascunhos", "e02_*_v1.md")
    assert "e01" in saida.err and "congelado" in saida.err


def test_ensaio_repetido_recusa_sem_novo(
    integ: Integracao, capsys: pytest.CaptureFixture[str]
) -> None:
    preparar_e_abrir_ensaio(integ)
    assert integ.executar("ensaio") == 1
    assert "e01" in capsys.readouterr().err
    assert integ.executar("ensaio", "--novo") == 0
    assert integ.arquivos.listar("saida/fichas", "e02_*_base.json")


# ---------------------------------------------------------------------------
# 8. Gasto não registrado
# ---------------------------------------------------------------------------


def test_tempo_limite_no_envio_vira_pausa_sem_reenvio(integ: Integracao) -> None:
    preparar_e_abrir_ensaio(integ)
    api = integ.servicos.api_claude
    assert api is not None
    api._dormir = lambda segundos: None
    envios: list[Any] = []

    def create(**argumentos: Any) -> Any:
        envios.append(argumentos)
        raise anthropic.APITimeoutError(request=_pedido_http("https://api.anthropic.com"))

    integ.api.create = create  # type: ignore[method-assign]
    assert integ.executar("avancar") == 0
    pausas = [o for o in integ.ocorrencias("api") if "cobrado" in o.detalhe]
    assert pausas
    # Um envio por peça, sem novas tentativas automáticas.
    assert len(envios) == len({textos_do_envio(e)[-1] for e in envios})


def test_resposta_gravada_sem_registro_registra_o_custo(
    integ: Integracao, monkeypatch: pytest.MonkeyPatch
) -> None:
    preparar_e_abrir_ensaio(integ)
    registro = integ.servicos.registro
    original = registro.chamada

    def cair(chamada: Any) -> None:
        raise RuntimeError("queda logo depois de gravar a resposta")

    monkeypatch.setattr(registro, "chamada", cair)
    with pytest.raises(RuntimeError):
        integ.executar("avancar")
    monkeypatch.setattr(registro, "chamada", original)
    respostas = integ.arquivos.listar("saida/respostas", "*.json")
    assert len(respostas) == 1
    nome = respostas[0].rsplit("/", 1)[-1].removesuffix(".json")
    integ.executar("avancar")
    assert any(c.pedido == nome for c in registro.chamadas())


# ---------------------------------------------------------------------------
# 9 e 10. Relatório do ensaio antes do teste; redação cortada duas vezes
# ---------------------------------------------------------------------------


def test_relatorio_do_ensaio_recusa_sem_o_teste(
    integ: Integracao, capsys: pytest.CaptureFixture[str]
) -> None:
    preparar_e_abrir_ensaio(integ)
    assert integ.executar("relatorio", "--rodada", "e01") == 1
    assert "teste dos conferentes" in capsys.readouterr().err
    assert not integ.existe("saida/relatorios/relatorio_e01.md")


def test_redacao_cortada_duas_vezes_gera_ficha_nova(integ: Integracao) -> None:
    preparar_e_abrir_ensaio(integ)
    original = integ.api.create
    cortadas = {"n": 0}

    def create(**argumentos: Any) -> Any:
        mensagem = original(**argumentos)
        instrucao, tipo, _ = integ.api.chamadas[-1]
        if instrucao.startswith("redacao") and tipo == MAN and cortadas["n"] < 2:
            cortadas["n"] += 1
            return mensagem.model_copy(update={"stop_reason": "max_tokens"})
        return mensagem

    integ.api.create = create  # type: ignore[method-assign]
    integ.avancar_ate_parar(30)
    assert cortadas["n"] == 2
    assert integ.existe(f"saida/fichas/{peca(MAN)}_descartada.json")
    assert integ.existe(f"saida/fichas/{peca(MAN, 2)}_base.json")
    assert integ.existe(f"saida/rascunhos/{peca(MAN, 2)}_v1.md")


# ---------------------------------------------------------------------------
# 11. Erros da API com a causa; erro 500 com nova tentativa
# ---------------------------------------------------------------------------


def _erro_400() -> anthropic.BadRequestError:
    corpo = {
        "type": "error",
        "error": {"type": "invalid_request_error", "message": "credit balance is too low"},
    }
    resposta = httpx2.Response(
        400,
        request=_pedido_http("https://api.anthropic.com/v1/messages/count_tokens"),
        json=corpo,
        headers={"request-id": "req_ficticio_1"},
    )
    return anthropic.BadRequestError("Error code: 400", response=resposta, body=corpo)


def test_erro_da_api_mostra_a_causa(integ: Integracao, capsys: pytest.CaptureFixture[str]) -> None:
    preparar_e_abrir_ensaio(integ)

    def count_tokens(**argumentos: Any) -> Any:
        raise _erro_400()

    integ.api.count_tokens = count_tokens  # type: ignore[method-assign]
    capsys.readouterr()
    assert integ.executar("avancar") == 2
    erro = capsys.readouterr().err
    assert "invalid_request_error" in erro
    assert "credit balance is too low" in erro
    assert "Traceback" not in erro


def test_erro_500_tem_nova_tentativa(integ: Integracao) -> None:
    preparar_e_abrir_ensaio(integ)
    api = integ.servicos.api_claude
    assert api is not None
    esperas: list[float] = []
    api._dormir = esperas.append
    original = integ.api.create
    falhas = {"n": 0}

    def create(**argumentos: Any) -> Any:
        if falhas["n"] == 0:
            falhas["n"] += 1
            resposta = httpx2.Response(
                500, request=_pedido_http("https://api.anthropic.com/v1/messages")
            )
            raise anthropic.InternalServerError("Error code: 500", response=resposta, body=None)
        return original(**argumentos)

    integ.api.create = create  # type: ignore[method-assign]
    assert integ.executar("avancar") == 0
    assert esperas
    assert integ.arquivos.listar("saida/respostas", "*.json")


# ---------------------------------------------------------------------------
# 12. Control+C entre o pedido e o marcador
# ---------------------------------------------------------------------------


def test_interrupcao_entre_pedido_e_marcador_retoma(
    integ: Integracao, monkeypatch: pytest.MonkeyPatch
) -> None:
    preparar_e_abrir_ensaio(integ)
    real = estado.registrar_pedido
    vezes = {"n": 0}

    def interromper(ref: Any, etapa: str, caminho: str, arquivos: Any) -> None:
        if etapa == "redacao" and vezes["n"] == 0:
            vezes["n"] = 1
            raise KeyboardInterrupt
        real(ref, etapa, caminho, arquivos)

    monkeypatch.setattr(estado, "registrar_pedido", interromper)
    with pytest.raises(KeyboardInterrupt):
        integ.executar("avancar")
    integ.avancar_ate_parar(30)
    assert len(integ.arquivos.listar("saida/rascunhos", "e01_*_v1.md")) == 3


# ---------------------------------------------------------------------------
# 13. `erros` com peça sem a extração da primeira versão
# ---------------------------------------------------------------------------


def test_erros_pula_peca_sem_extracao(integ: Integracao) -> None:
    preparar_e_abrir_ensaio(integ)
    integ.api.especiais[("extracao", MAN)] = [lambda t: "não é json", lambda t: "não é json"]
    integ.avancar_ate_parar(30)
    assert not integ.existe(f"saida/conferencias/{peca(MAN)}_v1_extracao.json")
    assert integ.executar("erros", "--rodada", "e01") == 0
    assert not integ.arquivos.listar("saida/erros", f"{peca(MAN)}_*")
    assert integ.arquivos.listar("saida/erros", f"{peca(EMB)}_*")


# ---------------------------------------------------------------------------
# 14. Uma linha por passo; tempo limite no Ollama e no porteiro
# ---------------------------------------------------------------------------


def test_avancar_escreve_uma_linha_por_passo(
    integ: Integracao, capsys: pytest.CaptureFixture[str]
) -> None:
    preparar_e_abrir_ensaio(integ)
    capsys.readouterr()
    assert integ.executar("avancar") == 0
    linhas = [li for li in capsys.readouterr().out.splitlines() if li.startswith("passo: ")]
    assert any(peca(MAN) in li and "ficha" in li for li in linhas)


def test_ollama_com_tempo_limite(monkeypatch: pytest.MonkeyPatch) -> None:
    vistos: dict[str, Any] = {}

    class Abridor:
        def open(self, pedido: Any, timeout: float | None = None) -> Any:
            vistos["ollama"] = timeout
            raise TimeoutError("o Ollama não respondeu")

    monkeypatch.setattr(urllib.request, "build_opener", lambda *a: Abridor())
    with pytest.raises(TimeoutError):
        modelo_local._enviar_http("http://127.0.0.1:11434/api/chat", {})
    assert vistos["ollama"] == modelo_local.TEMPO_LIMITE_OLLAMA_SEGUNDOS == 900

    def rodar(comando: Any, **opcoes: Any) -> Any:
        vistos["porteiro"] = opcoes.get("timeout")
        return SimpleNamespace(returncode=0, stdout='{"codigo_de_saida": 0}')

    monkeypatch.setattr(subprocess, "run", rodar)
    # Brief 030: o tempo limite do porteiro vem do config.toml e a saída é o JSON.
    assert modelo_local._executar_processo(["porteiro"], 30) == '{"codigo_de_saida": 0}'
    assert vistos["porteiro"] == 30


# ---------------------------------------------------------------------------
# 15. Data impossível; linha cortada no registro
# ---------------------------------------------------------------------------


def test_data_impossivel_e_fora_do_formato() -> None:
    datas = TypeAdapter(DataParcial)
    assert datas.validate_python("2026-02-28") == "2026-02-28"
    assert datas.validate_python("2026-02") == "2026-02"
    for impossivel in ("2026-02-30", "2026-13", "2026-00-10", "2026-04-31"):
        with pytest.raises(ValidationError):
            datas.validate_python(impossivel)


def test_linha_cortada_nao_estraga_a_seguinte(tmp_path: Path) -> None:
    arquivos = Arquivos(tmp_path)
    caminho = tmp_path / CHAMADAS
    caminho.parent.mkdir(parents=True)
    ocorrencia = Ocorrencia(
        tipo="pausa",
        causa="api",
        inicio=datetime.datetime(2026, 11, 28, tzinfo=datetime.UTC),
        fim=None,
        peca=None,
        rodada="e01",
        detalhe="primeira",
    )
    caminho.write_text(ocorrencia.model_dump_json() + "\n" + '{"tipo": "pau', "utf-8")
    arquivos.acrescentar_linha(CHAMADAS, ocorrencia.model_copy(update={"detalhe": "segunda"}))
    lidas = arquivos.ler_linhas(CHAMADAS, Ocorrencia)
    assert [o.detalhe for o in lidas] == ["primeira", "segunda"]
