"""Brief 030: adaptação aos padrões da máquina e correções do teste real, um teste por linha.

Usa a pasta de integração do brief 018 (`testes/test_integracao.py`), com a API e o
modelo local falsos; o porteiro e o Ollama falsos do brief 007; e, para os scripts,
repositórios temporários como os de `test_entrega.py`. Nada chama rede.
"""

from __future__ import annotations

import builtins
import json
import shutil
import subprocess
import tomllib
from pathlib import Path
from typing import Any

import anthropic
import pytest

from fabrica import estado
from fabrica.comum import modelo_local
from fabrica.comum.modelo_local import ModeloLocal
from testes.test_integracao import (
    EMB,
    MAN,
    Integracao,
    ensaio_pelos_comandos,
    peca,
    preparar_e_abrir_ensaio,
)
from testes.test_modelo_local import (
    ETIQUETA,
    Ambiente,
    Ollama,
    Porteiro,
    pedido,
    preparar,
    resposta_ollama,
    tags_do_config,
)

RAIZ = Path(__file__).resolve().parent.parent
RESPOSTA_OK = json.dumps({"itens": [{"item": "coerencia", "resposta": "passa", "trecho": "t"}]})


@pytest.fixture
def integ(tmp_path: Path) -> Integracao:
    return Integracao(tmp_path)


def _pasta(tmp_path: Path, nome: str) -> Path:
    (tmp_path / nome).mkdir()
    return preparar(tmp_path / nome)


def _processo(saida: str, codigo: int = 0) -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess(args=[], returncode=codigo, stdout=saida, stderr="")


def _local_de_verdade(raiz: Path, executar: Any = None, tags: Any = None) -> Ambiente:
    """O `Ambiente` do brief 007, com o executor padrão do porteiro quando `executar` é None."""
    amb = Ambiente(raiz, Porteiro([]), Ollama([resposta_ollama(RESPOSTA_OK)]))
    opcoes: dict[str, Any] = {}
    if executar is not None:
        opcoes["executar"] = executar
    amb.local = ModeloLocal(
        amb.config,
        amb.arquivos,
        amb.registro,
        enviar=amb.ollama,
        tags=tags or tags_do_config(amb.config),
        dormir=amb.esperas.append,
        **opcoes,
    )
    return amb


# ---------------------------------------------------------------------------
# 1 e 2. Porteiro pelo comando completo, lido do JSON
# ---------------------------------------------------------------------------


def test_porteiro_pelo_comando_completo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    lido = tomllib.loads((RAIZ / "config/config.toml").read_text("utf-8"))["modelo_local"]
    assert lido["porteiro_python"] == "/opt/homebrew/bin/python3"
    assert lido["porteiro_caminho"] == "/Users/sidarta48/github/porteiro_local/bin/porteiro"
    assert lido["porteiro_tempo_limite_segundos"] == 30
    assert not hasattr(modelo_local, "TEMPO_LIMITE_PORTEIRO_SEGUNDOS")
    vistos: list[tuple[list[str], Any]] = []

    def rodar(comando: Any, **opcoes: Any) -> Any:
        vistos.append((list(comando), opcoes.get("timeout")))
        return _processo(json.dumps({"codigo_de_saida": 0, "razao": "cabe"}))

    monkeypatch.setattr(subprocess, "run", rodar)
    amb = _local_de_verdade(preparar(tmp_path))
    local = amb.config.geral.modelo_local
    assert amb.local.consultar_porteiro(ETIQUETA).resultado == "rodou"
    assert vistos == [
        (
            [
                local.porteiro_python,
                local.porteiro_caminho,
                "cabe",
                ETIQUETA,
                "--porta",
                "11434",
                "--json",
            ],
            local.porteiro_tempo_limite_segundos,
        )
    ]


def test_porteiro_le_o_codigo_do_json(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # O processo sai com 1, mas o JSON diz 0: vale o JSON.
    monkeypatch.setattr(
        subprocess, "run", lambda c, **o: _processo(json.dumps({"codigo_de_saida": 0}), 1)
    )
    amb = _local_de_verdade(preparar(tmp_path))
    assert amb.local.consultar_porteiro(ETIQUETA).resultado == "rodou"
    # O processo sai com 0, mas o JSON diz 1: espera e consulta de novo.
    saidas = [json.dumps({"codigo_de_saida": 1}), json.dumps({"codigo_de_saida": 0})]
    monkeypatch.setattr(subprocess, "run", lambda c, **o: _processo(saidas.pop(0), 0))
    amb = _local_de_verdade(_pasta(tmp_path, "b"))
    resultado = amb.local.consultar_porteiro(ETIQUETA)
    assert (resultado.resultado, amb.esperas) == ("esperou_e_rodou", [60])
    # 2 fica indisponível, sem esperar.
    monkeypatch.setattr(
        subprocess, "run", lambda c, **o: _processo(json.dumps({"codigo_de_saida": 2}), 2)
    )
    amb = _local_de_verdade(_pasta(tmp_path, "c"))
    resultado = amb.local.consultar_porteiro(ETIQUETA)
    assert (resultado.resultado, resultado.causa, amb.esperas) == ("indisponivel", "porteiro", [])


@pytest.mark.parametrize(
    "saida",
    [
        "isto não é JSON",
        json.dumps({"cabe": True}),
        json.dumps({"codigo_de_saida": "0"}),
        json.dumps({"codigo_de_saida": 3, "razao": "python_antigo"}),
    ],
)
def test_porteiro_sem_json_vale_3(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, saida: str
) -> None:
    monkeypatch.setattr(subprocess, "run", lambda c, **o: _processo(saida, 0))
    amb = _local_de_verdade(preparar(tmp_path))
    resultado = amb.local.consultar_porteiro(ETIQUETA)
    assert (resultado.resultado, resultado.causa, amb.esperas) == ("indisponivel", "porteiro", [])
    ocorrencias = [o for o in amb.registro.ocorrencias() if o.causa == "porteiro"]
    assert len(ocorrencias) == 1
    if "python_antigo" in saida:
        assert "python_antigo" in ocorrencias[0].detalhe


def test_porteiro_tempo_limite_vale_3(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def demorar(comando: Any, **opcoes: Any) -> Any:
        raise subprocess.TimeoutExpired(comando, opcoes.get("timeout") or 0)

    monkeypatch.setattr(subprocess, "run", demorar)
    amb = _local_de_verdade(preparar(tmp_path))
    resultado = amb.local.consultar_porteiro(ETIQUETA)
    assert (resultado.resultado, resultado.causa, amb.esperas) == ("indisponivel", "porteiro", [])
    assert [o.causa for o in amb.registro.ocorrencias()] == ["porteiro"]


# ---------------------------------------------------------------------------
# 3. Uma consulta por carga do modelo (brief 043; era uma por comando)
# ---------------------------------------------------------------------------


def test_porteiro_consultado_uma_vez_por_carga(integ: Integracao) -> None:
    preparar_e_abrir_ensaio(integ)
    contagem = {"n": 0}
    original = integ.local.executar

    def contar(comando: Any) -> str:
        contagem["n"] += 1
        return original(comando)

    integ.servicos.modelo_local._executar = contar
    por_avancar: list[int] = []
    for vez in range(30):
        # No primeiro avancar o porteiro diz que não cabe até o fim da espera (16 consultas):
        # as peças médias e altas esperam, e o avancar seguinte precisa consultar de novo.
        integ.local.nao_cabe = vez == 0
        integ.local.na_memoria = False  # entre um comando e outro, o modelo saiu da memória
        antes = contagem["n"]
        assert integ.executar("avancar") == 0
        por_avancar.append(contagem["n"] - antes)
    assert integ.local.envios >= 2  # houve mais de uma conferência local
    assert por_avancar[0] == 16 and max(por_avancar[1:]) == 1
    # Duas conferências seguidas, com o modelo na memória, consultam uma vez só.
    amb = Ambiente(
        _pasta(integ.raiz.parent, "unidade"),
        Porteiro([0, 0]),
        Ollama([resposta_ollama(RESPOSTA_OK)] * 3),
    )
    amb.local.conferir(pedido())
    amb.local.conferir(pedido().model_copy(update={"nome": "outro_v1_conferente_local_t1"}))
    assert len(amb.porteiro.comandos) == 1
    amb.ollama.na_memoria = False
    amb.local.conferir(pedido().model_copy(update={"nome": "mais_v1_conferente_local_t1"}))
    assert len(amb.porteiro.comandos) == 2


# ---------------------------------------------------------------------------
# 4. Digest conferido
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "modelos",
    [
        [{"name": ETIQUETA, "digest": "outro"}],
        [{"name": "gemma3:12b", "digest": "abc"}],
        RuntimeError("o Ollama não respondeu"),
    ],
    ids=["digest_diferente", "modelo_ausente", "erro_na_consulta"],
)
def test_digest_diferente_deixa_indisponivel(tmp_path: Path, modelos: Any) -> None:
    def tags(url: str) -> dict[str, Any]:
        if isinstance(modelos, Exception):
            raise modelos
        return {"models": [] if url.endswith("/api/ps") else modelos}

    amb = _local_de_verdade(preparar(tmp_path), executar=Porteiro([0]), tags=tags)
    for nome in ("a_v1_conferente_local_t1", "b_v1_conferente_local_t1"):
        resultado = amb.local.conferir(pedido().model_copy(update={"nome": nome}))
        assert (resultado.resultado, resultado.causa) == ("indisponivel", "falha")
    assert amb.ollama.pedidos == []
    detalhes = [o.detalhe for o in amb.registro.ocorrencias()]
    assert len(detalhes) == 1
    assert "digest do modelo local" in detalhes[0] or "não encontrado" in detalhes[0]


def test_digest_igual_segue(tmp_path: Path) -> None:
    urls: list[str] = []

    def tags(url: str) -> dict[str, Any]:
        urls.append(url)
        return {"models": [{"name": ETIQUETA, "digest": "abc"}]}  # sem o prefixo sha256:

    amb = _local_de_verdade(preparar(tmp_path), executar=Porteiro([]), tags=tags)
    resultado = amb.local.conferir(pedido())
    assert (resultado.resultado, resultado.situacao) == ("rodou", "ok")
    assert urls == ["http://localhost:11434/api/ps", "http://localhost:11434/api/tags"]


# ---------------------------------------------------------------------------
# 5. Recusa sem segundo pedido
# ---------------------------------------------------------------------------


def _recusar(integ: Integracao, instrucao: str, tipo: str) -> dict[str, int]:
    original = integ.api.create
    recusas = {"n": 0}

    def create(**argumentos: Any) -> anthropic.types.Message:
        mensagem = original(**argumentos)
        chamada, tipo_da_chamada, _ = integ.api.chamadas[-1]
        if chamada == instrucao and tipo_da_chamada == tipo:
            recusas["n"] += 1
            return mensagem.model_copy(update={"stop_reason": "refusal", "content": []})
        return mensagem

    integ.api.create = create  # type: ignore[method-assign]
    return recusas


def test_recusa_nao_gera_t2(integ: Integracao) -> None:
    preparar_e_abrir_ensaio(integ)
    recusas = _recusar(integ, "opus_desempate", EMB)
    integ.avancar_ate_parar(30)
    assert recusas["n"] == 1
    assert integ.arquivos.listar("saida/pedidos", f"{peca(EMB)}_v1_conferencia_opus_t1.json")
    assert not integ.arquivos.listar("saida/pedidos", f"{peca(EMB)}_*_t2.json")
    assert [o.peca for o in integ.ocorrencias("recusa")] == [f"{peca(EMB)}_v1"]


def test_recusa_vai_ao_destino_fora_do_formato(integ: Integracao) -> None:
    preparar_e_abrir_ensaio(integ)
    _recusar(integ, "opus_desempate", EMB)
    integ.avancar_ate_parar(30)
    destino = integ.arquivos.ler_texto(f"saida/conducao/{peca(EMB)}_v1_destino.txt").strip()
    assert destino == estado.REPROVADA_FORMATO
    # A resposta fora do formato comum continua com o t2.
    assert estado._destino_do_formato  # a regra de 5.12.8 é a mesma


def test_ensaio_reprova_com_recusa_sem_t2(
    integ: Integracao, capsys: pytest.CaptureFixture[str]
) -> None:
    _recusar(integ, "plantar_erro_opus", MAN)
    assert ensaio_pelos_comandos(integ) == 1
    erro = capsys.readouterr().err
    assert "recusa da API no pedido" in erro
    assert not integ.arquivos.listar("saida/pedidos", "*_copia_com_erro_t2.json")


# ---------------------------------------------------------------------------
# 6 e 7. Frase que provoca a recusa; zip na raiz
# ---------------------------------------------------------------------------


def test_instrucoes_sem_treino_de_modelos() -> None:
    for arquivo in sorted((RAIZ / "instrucoes").glob("*.md")):
        texto = arquivo.read_text("utf-8")
        assert "treino de modelos" not in texto, arquivo.name
    for nome in ("opus_desempate.md", "plantar_erro.md", "redacao.md"):
        texto = (RAIZ / "instrucoes" / nome).read_text("utf-8")
        assert "peça processual brasileira fictícia" in texto, nome
    ficha = (RAIZ / "instrucoes/ficha.md").read_text("utf-8")
    assert "o caso fictício de uma peça processual brasileira." in ficha


def test_gitignore_ignora_zip() -> None:
    linhas = (RAIZ / ".gitignore").read_text("utf-8").splitlines()
    assert "*.zip" in linhas


# ---------------------------------------------------------------------------
# 8 e 9. Trava e leitura; janela de 24 horas
# ---------------------------------------------------------------------------


def test_revisar_resumo_roda_com_a_trava_tomada(
    integ: Integracao, capsys: pytest.CaptureFixture[str]
) -> None:
    with integ.arquivos.travar_comandos():
        assert integ.executar("revisar", "--resumo") == 0
        assert integ.executar("revisar") == 3
        assert integ.executar("avancar") == 3
    assert "outro comando da fábrica está rodando" in capsys.readouterr().err


def test_config_janela_24_horas() -> None:
    janela = tomllib.loads((RAIZ / "config/config.toml").read_text("utf-8"))["janela_local"]
    assert janela["inicio"] == janela["fim"] == "00:00"
    linha = next(
        li
        for li in (RAIZ / "config/config.toml").read_text("utf-8").splitlines()
        if li.startswith("fim =")
    )
    assert "início igual ao fim vale 24 horas" in linha


# ---------------------------------------------------------------------------
# 10 e 11. `preparar` valida antes de apagar; linhas "passo:" na hora
# ---------------------------------------------------------------------------


def test_preparar_com_dado_invalido_nao_apaga_a_anterior(integ: Integracao) -> None:
    assert integ.executar("preparar") == 0
    antes = {c: integ.arquivos.ler_texto(c) for c in integ.arquivos.listar("saida/preparacao", "*")}
    assert antes
    tabela = integ.raiz / "dados/normas/tabela_normas.json"
    tabela.write_text("{ isto não é JSON", "utf-8")
    assert integ.executar("preparar") == 1
    depois = {
        c: integ.arquivos.ler_texto(c) for c in integ.arquivos.listar("saida/preparacao", "*")
    }
    assert depois == antes


def test_aviso_de_passo_com_flush(integ: Integracao, monkeypatch: pytest.MonkeyPatch) -> None:
    preparar_e_abrir_ensaio(integ)
    linhas: list[tuple[str, Any]] = []
    original = builtins.print

    def gravar(*partes: Any, **opcoes: Any) -> None:
        texto = " ".join(str(p) for p in partes)
        if texto.startswith("passo: "):
            linhas.append((texto, opcoes.get("flush")))
        original(*partes, **opcoes)

    monkeypatch.setattr(builtins, "print", gravar)
    integ.avancar_ate_parar(30)
    assert linhas
    assert all(flush is True for _, flush in linhas)


# ---------------------------------------------------------------------------
# Scripts: verificar.sh e entregar.sh
# ---------------------------------------------------------------------------

BASH = shutil.which("bash") or "/bin/bash"


def test_verificar_acha_as_ferramentas_no_venv(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    (repo / "scripts").mkdir(parents=True)
    (repo / ".venv/bin").mkdir(parents=True)
    shutil.copy(RAIZ / "scripts/verificar.sh", repo / "scripts/verificar.sh")
    log = repo / "chamadas.log"
    for ferramenta in ("ruff", "mypy", "pytest"):
        falsa = repo / ".venv/bin" / ferramenta
        falsa.write_text(f'#!/bin/sh\necho "{ferramenta} $*" >> "{log}"\n', "utf-8")
        falsa.chmod(0o755)
    ambiente = {"PATH": "/usr/bin:/bin", "HOME": str(tmp_path)}
    resultado = subprocess.run(
        [BASH, "scripts/verificar.sh"], cwd=repo, env=ambiente, capture_output=True, text=True
    )
    assert resultado.returncode == 0, resultado.stderr
    assert log.read_text("utf-8").splitlines() == [
        "ruff check",
        "ruff format --check",
        "mypy fabrica",
        "pytest testes",
    ]
    # Sem .venv, sem a ferramenta no caminho e sem uv: para e manda rodar `uv sync`.
    shutil.rmtree(repo / ".venv")
    resultado = subprocess.run(
        [BASH, "scripts/verificar.sh"], cwd=repo, env=ambiente, capture_output=True, text=True
    )
    assert resultado.returncode != 0
    assert "uv sync" in resultado.stderr


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=repo, check=True, capture_output=True, text=True
    ).stdout


def _repo_de_entrega(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    (repo / "scripts").mkdir(parents=True)
    (repo / "docs/docs").mkdir(parents=True)
    _git(repo, "init", "-q")
    _git(repo, "config", "user.name", "Teste")
    _git(repo, "config", "user.email", "teste@teste.example")
    _git(repo, "config", "commit.gpgsign", "false")
    shutil.copy(RAIZ / "scripts/entregar.sh", repo / "scripts/entregar.sh")
    (repo / "scripts/verificar.sh").write_text("#!/usr/bin/env bash\nexit 0\n", "utf-8")
    for script in ("entregar.sh", "verificar.sh"):
        (repo / "scripts" / script).chmod(0o755)
    (repo / "antigo.txt").write_text("a remover\n", "utf-8")
    (repo / "docs/velho.md").write_text("documento a remover\n", "utf-8")
    _git(repo, "add", "scripts/entregar.sh", "scripts/verificar.sh", "antigo.txt", "docs/velho.md")
    _git(repo, "commit", "-q", "-m", "base")
    return repo


def _relatorio(repo: Path, linhas: list[str]) -> None:
    corpo = "\n".join(linhas) + "\n\nBrief 001: entrega de teste\n\nSegunda linha.\n"
    (repo / "docs/docs/doc_001_teste_2026-11-28.md").write_text(
        "# Relatório\n\n## RELATÓRIO FINAL\n"
        "- Lista de arquivos para `git add` e texto do commit:\n\n"
        f"```\n{corpo}```\n",
        "utf-8",
    )


def _entregar(repo: Path, *argumentos: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [BASH, "scripts/entregar.sh", *argumentos], cwd=repo, capture_output=True, text=True
    )


def _commit(repo: Path, referencia: str) -> tuple[str, list[str]]:
    mensagem = _git(repo, "log", "-1", "--format=%B", referencia).strip()
    nomes = _git(repo, "show", "--name-status", "--format=", referencia).splitlines()
    return mensagem, sorted(n for n in nomes if n)


def test_entrega_separa_codigo_e_documentos(tmp_path: Path) -> None:
    repo = _repo_de_entrega(tmp_path)
    (repo / "novo.py").write_text("x = 1\n", "utf-8")
    (repo / "LEIA.md").write_text("documento da raiz\n", "utf-8")
    _relatorio(
        repo,
        [
            "novo.py",
            "LEIA.md",
            "docs/docs/doc_001_teste_2026-11-28.md",
            "remover: antigo.txt",
            "remover: docs/velho.md",
        ],
    )
    resultado = _entregar(repo, "001")
    assert resultado.returncode == 0, resultado.stderr
    assert int(_git(repo, "rev-list", "--count", "HEAD")) == 3
    codigo, documentos = _commit(repo, "HEAD~1"), _commit(repo, "HEAD")
    assert codigo[0] == "Brief 001: entrega de teste (código)\n\nSegunda linha."
    assert codigo[1] == ["A\tnovo.py", "D\tantigo.txt"]
    assert documentos[0] == "Brief 001: entrega de teste (documentos)\n\nSegunda linha."
    assert documentos[1] == [
        "A\tLEIA.md",
        "A\tdocs/docs/doc_001_teste_2026-11-28.md",
        "D\tdocs/velho.md",
    ]
    assert _git(repo, "status", "--porcelain") == ""


def test_entrega_so_documentos_um_commit(tmp_path: Path) -> None:
    repo = _repo_de_entrega(tmp_path)
    _relatorio(repo, ["docs/docs/doc_001_teste_2026-11-28.md"])
    resultado = _entregar(repo, "001")
    assert resultado.returncode == 0, resultado.stderr
    assert int(_git(repo, "rev-list", "--count", "HEAD")) == 2
    mensagem, nomes = _commit(repo, "HEAD")
    assert mensagem == "Brief 001: entrega de teste\n\nSegunda linha."
    assert nomes == ["A\tdocs/docs/doc_001_teste_2026-11-28.md"]


def test_entregar_documentos_recusa_codigo(tmp_path: Path) -> None:
    repo = _repo_de_entrega(tmp_path)
    (repo / "docs/novo.md").write_text("documento\n", "utf-8")
    (repo / "codigo.py").write_text("x = 1\n", "utf-8")
    resultado = _entregar(repo, "--documentos", "Documentos: teste")
    assert resultado.returncode != 0
    assert "codigo.py" in resultado.stderr
    assert int(_git(repo, "rev-list", "--count", "HEAD")) == 1
    (repo / "codigo.py").unlink()
    resultado = _entregar(repo, "--documentos", "Documentos: teste")
    assert resultado.returncode == 0, resultado.stderr
    mensagem, nomes = _commit(repo, "HEAD")
    assert mensagem == "Documentos: teste"
    assert nomes == ["A\tdocs/novo.md"]
