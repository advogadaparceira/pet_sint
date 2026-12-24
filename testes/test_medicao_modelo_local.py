"""Teste de aceite do brief 039: `scripts/medir_modelo_local.py`, com falsos."""

from __future__ import annotations

import datetime
import hashlib
import importlib.util
import json
import math
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from fabrica.comum.formatos import ParteDoPedido, Pedido, RespostaLocal, esquema_resposta
from fabrica.comum.modelo_local import ModeloLocal
from testes import apoio_config
from testes.test_modelo_local import Porteiro

RAIZ = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location(
    "medir_modelo_local", RAIZ / "scripts/medir_modelo_local.py"
)
assert _spec is not None and _spec.loader is not None
medir = importlib.util.module_from_spec(_spec)
sys.modules["medir_modelo_local"] = medir
_spec.loader.exec_module(medir)

MODELO = "gemma4:26b-mlx"
DIGEST = "ab" * 32
GB = 1_000_000_000
INICIO = datetime.datetime(2026, 12, 24, 10, 0)
PERGUNTA_ANTIGA = "A peça usa os fatos concretos da ficha, ou caberia em qualquer caso?"
FRASE = "O voo atrasou mais de quatro horas."
E01 = [
    ("peticao_inicial_jec", 1),
    ("peticao_inicial_jec", 2),
    ("peticao_inicial_jec", 3),
    ("embargos_declaracao", 1),
    ("embargos_declaracao", 2),
    ("embargos_declaracao", 3),
]


def _nome(tipo: str, versao: int) -> str:
    return f"e01_{tipo}_001_v{versao}_conferente_local_t1"


def _pedido(tipo: str, versao: int) -> Pedido:
    itens = [
        {"item": "coerencia", "pergunta": "Fatos, fundamentos e pedidos não se contradizem?"},
        {"item": "texto_generico", "pergunta": PERGUNTA_ANTIGA},
    ]
    peca = f"# Peça de teste {tipo} {versao}\n\n**O voo** atrasou\nmais de quatro horas.\n" + (
        f"Parágrafo {versao} da peça fictícia. " * 170
    )
    return Pedido(
        nome=_nome(tipo, versao),
        servico="local",
        rodada="e01",
        peca=f"e01_{tipo}_001",
        versao=versao,
        tarefa="conferente_local",
        tentativa=1,
        modelo="gemma3:27b",
        esforco=None,
        teto_saida=2000,
        partes=[
            ParteDoPedido(nome="instrucoes", texto="Instrução antiga de teste."),
            ParteDoPedido(
                nome="estrutura", texto=json.dumps({"itens": itens}, ensure_ascii=False, indent=2)
            ),
            ParteDoPedido(nome="ficha", texto='{"ficha": "de teste"}\n' * 300),
            ParteDoPedido(nome="conteudo", texto=peca),
        ],
        formato="RespostaLocal",
        esquema=esquema_resposta(RespostaLocal),
        criado_em=datetime.datetime(2026, 11, 28, tzinfo=datetime.UTC),
    )


def _itens(generico: str = "passa", trecho: str = FRASE) -> str:
    return json.dumps(
        {
            "itens": [
                {"item": "coerencia", "resposta": "passa", "trecho": "comentário do modelo"},
                {"item": "texto_generico", "resposta": generico, "trecho": trecho},
            ]
        },
        ensure_ascii=False,
    )


class Ollama:
    """Falso do HTTP: conta tokens a 3 caracteres e responde pelo número da chamada."""

    def __init__(self) -> None:
        self.corpos: list[dict[str, Any]] = []
        self.conteudo: Callable[[int], str] = lambda n: _itens()
        self.motivo: Callable[[int], str] = lambda n: "stop"
        self.falhas: dict[int, Exception] = {}

    def __call__(self, url: str, corpo: dict[str, Any]) -> dict[str, Any]:
        self.corpos.append(json.loads(json.dumps(corpo)))
        n = len(self.corpos)
        if n in self.falhas:
            raise self.falhas[n]
        return {
            "model": corpo["model"],
            "message": {"role": "assistant", "content": self.conteudo(n)},
            "done": True,
            "done_reason": self.motivo(n),
            "prompt_eval_count": math.ceil(len(corpo["messages"][0]["content"]) / 3),
            "prompt_eval_cached_count": 0,
            "eval_count": 100,
            "total_duration": 20 * GB,
            "load_duration": GB,
            "prompt_eval_duration": 9 * GB,
            "eval_duration": 10 * GB,
        }


class Cena:
    def __init__(self, raiz: Path) -> None:
        self.raiz = raiz
        self.ollama = Ollama()
        self.porteiro = Porteiro()
        self.memoria: Callable[[], Any] = lambda: medir.Memoria(38 * GB, 0, 1)
        self.linhas: list[str] = []
        self.gets: list[str] = []

    def _tags(self, url: str) -> dict[str, Any]:
        self.gets.append(url)
        if url.endswith("/api/version"):
            return {"version": "0.0.teste"}
        return {"models": [{"name": MODELO, "digest": DIGEST}]}

    def enviar(self, url: str, corpo: dict[str, Any]) -> dict[str, Any]:
        assert self.porteiro.aberta, "envio ao Ollama fora da vez"
        return self.ollama(url, corpo)

    def rodar(self, num_ctx: int = 32768) -> int:
        codigo: int = medir.medir(
            self.raiz,
            MODELO,
            num_ctx,
            medir.Mundo(
                abrir_vez=self.porteiro,
                enviar=self.enviar,
                tags=self._tags,
                memoria=lambda: self.memoria(),
                agora=lambda: INICIO,
                escrever=self.linhas.append,
                intervalo=0.01,
            ),
        )
        return codigo

    @property
    def pastas(self) -> list[Path]:
        pasta = self.raiz / "saida/medicoes"
        return sorted(pasta.iterdir()) if pasta.exists() else []

    def chamadas(self, pasta: int = 0) -> list[dict[str, Any]]:
        texto = (self.pastas[pasta] / "chamadas.jsonl").read_text("utf-8")
        return [json.loads(linha) for linha in texto.splitlines()]

    def resumo(self, pasta: int = 0) -> str:
        return (self.pastas[pasta] / "resumo.md").read_text("utf-8")


@pytest.fixture
def cena(tmp_path: Path) -> Cena:
    (tmp_path / "config").mkdir()
    for nome in ("config.toml", "gasto.toml"):
        texto = (RAIZ / "config" / nome).read_text("utf-8")
        if nome == "config.toml":
            texto = apoio_config.provisorio(texto)
        (tmp_path / "config" / nome).write_text(texto, "utf-8")
    pedidos = tmp_path / "saida/pedidos"
    pedidos.mkdir(parents=True)
    for tipo, versao in E01:
        texto = _pedido(tipo, versao).model_dump_json(indent=2)
        (pedidos / f"{_nome(tipo, versao)}.json").write_text(texto, "utf-8")
    conferencias = tmp_path / "saida/conferencias"
    conferencias.mkdir()
    base = "e01_peticao_inicial_jec_001_v1"
    for sufixo, trecho in (("local", "trecho"), ("checklist", "trecho")):
        itens = [{"item": "texto_generico", "resposta": "nao_passa", trecho: f"do {sufixo}"}]
        dados: dict[str, Any] = {"itens": itens}
        if sufixo == "local":
            dados = {"resultado": "rodou", "respostas": dados}
        (conferencias / f"{base}_{sufixo}.json").write_text(json.dumps(dados), "utf-8")
    desempate = {
        "itens": [{"item": "texto_generico", "resposta": "passa", "justificativa": "do opus"}]
    }
    (conferencias / f"{base}_desempate.json").write_text(json.dumps(desempate), "utf-8")
    return Cena(tmp_path)


def _texto(corpo: dict[str, Any]) -> str:
    texto: str = corpo["messages"][0]["content"]
    return texto


def _original(tipo: str, versao: int) -> str:
    return ModeloLocal.texto_enviado(_pedido(tipo, versao))


# --- 1, 9 e 12: o que é enviado ----------------------------------------------------


def test_o_que_vai_ao_modelo(cena: Cena) -> None:
    assert cena.rodar() == 0
    corpos = cena.ollama.corpos
    assert len(corpos) == 14
    for corpo in corpos:
        assert corpo["think"] is False
        assert corpo["model"] == MODELO
        assert corpo["options"]["num_ctx"] == 32768
        assert "keep_alive" not in corpo and "keep_alive" not in corpo["options"]
    originais = [_original(t, v) for t, v in E01]
    enviados = [_texto(c) for c in corpos]
    assert enviados[:7] == [originais[0], *originais]


def test_corrigidos_mudam_so_a_instrucao_e_a_pergunta(cena: Cena) -> None:
    cena.rodar()
    pasta = RAIZ / "scripts/medicao_039"
    instrucao = (pasta / "conferente_local_corrigida.md").read_text("utf-8")
    pergunta = (pasta / "pergunta_texto_generico.txt").read_text("utf-8").strip()
    for corpo, (tipo, versao) in zip(cena.ollama.corpos[7:13], E01, strict=True):
        esperado = (
            _original(tipo, versao)
            .replace("Instrução antiga de teste.", instrucao, 1)
            .replace(PERGUNTA_ANTIGA, pergunta, 1)
        )
        assert _texto(corpo) == esperado


def test_textos_corrigidos_sao_os_do_brief_e_nao_estao_no_codigo() -> None:
    brief = (RAIZ / "docs/briefs/brief_039_medicao_do_gemma4_26b_2026-12-24.md").read_text("utf-8")
    citado = "\n".join(li[2:] if li.startswith("> ") else li[1:] for li in brief.splitlines())
    pasta = RAIZ / "scripts/medicao_039"
    instrucao = (pasta / "conferente_local_corrigida.md").read_text("utf-8").strip()
    pergunta = (pasta / "pergunta_texto_generico.txt").read_text("utf-8").strip()
    assert instrucao in citado
    assert f'"{pergunta}"' in brief
    codigo = (RAIZ / "scripts/medir_modelo_local.py").read_text("utf-8")
    assert pergunta not in codigo
    assert "copiado letra por letra" not in codigo and "quer dizer que a resposta" not in codigo


# --- 2, 3 e 4: caracteres, tokens e divisor -----------------------------------------


def test_caracteres_ao_lado_dos_tokens(cena: Cena) -> None:
    cena.rodar()
    for corpo, chamada in zip(cena.ollama.corpos, cena.chamadas(), strict=True):
        caracteres = len(_texto(corpo))
        assert chamada["caracteres"] == caracteres
        assert chamada["tokens_lidos"] == math.ceil(caracteres / 3)
        assert chamada["caracteres_por_token"] == round(caracteres / chamada["tokens_lidos"], 4)
        assert chamada["caracteres_do_esquema"] > 0


def _medida(numero: int, grupo: str, caracteres: int, lidos: int | None, cache: int | None) -> Any:
    return medir.Medida(
        numero=numero,
        grupo=grupo,
        pedido=f"p{numero}",
        caracteres=caracteres,
        tokens_lidos=lidos,
        tokens_reaproveitados=cache,
    )


TABELA = [
    (11166, 3868),
    (10740, 3764),
    (11225, 3911),
    (14713, 4719),
    (15474, 5017),
    (14441, 4699),
]


def test_divisor_da_tabela_do_brief() -> None:
    seis = [_medida(i, "e01", c, t, 0) for i, (c, t) in enumerate(TABELA, start=1)]
    conta = medir.calcular_divisor(seis, "total")
    assert conta.divisor == 2.7
    assert round(conta.menor, 2) == 2.85 and round(conta.maior, 2) == 3.12
    # As repetidas e as corrigidas não mudam o número; a longa entra.
    fora = [_medida(7, "repetido", 100, 100, 0), _medida(8, "corrigido", 100, 100, 0)]
    assert medir.calcular_divisor(seis + fora, "total") == conta
    longa = [_medida(9, "longo", 60000, 24000, 0)]
    assert medir.calcular_divisor(seis + longa, "total").divisor == 2.3


@pytest.mark.parametrize(
    ("primeira", "segunda", "esperado"),
    [
        ((3000, 0), (3000, 2990), "total"),
        ((3000, 0), (10, 2990), "soma"),
        ((3000, 0), (10, 100), "não conclusiva"),
        ((3000, 0), (10, None), "não conclusiva"),
        ((3000, 0), (None, None), "não conclusiva"),
    ],
)
def test_como_somar_os_tokens(primeira: Any, segunda: Any, esperado: str) -> None:
    a = _medida(1, "e01", 9000, *primeira)
    b = _medida(2, "repetido", 9000, *segunda)
    assert medir.como_somar(a, b) == esperado


def test_conta_segue_o_modo_de_somar() -> None:
    limpa = _medida(1, "e01", 9000, 3000, 0)
    com_cache = _medida(3, "e01", 9000, 1000, 2100)
    assert medir.calcular_divisor([limpa, com_cache], "soma").usadas == 2
    assert medir.calcular_divisor([limpa, com_cache], "soma").menor == 9000 / 3100
    assert medir.calcular_divisor([limpa, com_cache], "não conclusiva").usadas == 1
    assert medir.calcular_divisor([_medida(1, "e01", 9000, None, None)], "total") is None


# --- 5: respostas ruins -------------------------------------------------------------


def test_respostas_ruins_sao_contadas_e_a_medicao_segue(cena: Cena) -> None:
    cena.ollama.conteudo = lambda n: {3: "", 4: '{"itens": [', 5: "não é json"}.get(n, _itens())
    cena.ollama.motivo = lambda n: "length" if n == 4 else "stop"
    cena.ollama.falhas = {6: OSError("queda de teste")}
    assert cena.rodar() == 0
    situacoes = [c["situacao"] for c in cena.chamadas()]
    assert situacoes[:7] == [
        "válida",
        "válida",
        "vazia",
        "cortada",
        "fora do formato",
        "falha",
        "válida",
    ]
    assert len(situacoes) == 14
    assert "queda de teste" in cena.chamadas()[5]["erro"]
    assert "| Antes da correção | 6 | 2 | 1 | 1 | 1 | 1 |" in cena.resumo()
    assert "| Depois da correção | 6 | 6 | 0 | 0 | 0 | 0 |" in cena.resumo()


# --- 6 e 7: porteiro e memória --------------------------------------------------------


@pytest.mark.parametrize("razao", ["vez_nao_veio", "sem_servidor", "outro_modelo_na_memoria"])
def test_sem_a_vez_nao_mede(cena: Cena, razao: str) -> None:
    cena.porteiro.sempre = razao
    antes = _impressao(cena.raiz)
    assert cena.rodar() == 1
    assert len(cena.porteiro.pedidos) == 1
    assert cena.ollama.corpos == [] and cena.pastas == []
    assert not (cena.raiz / "saida/medicoes").exists() and _impressao(cena.raiz) == antes
    assert cena.linhas == [
        f"O porteiro não deu a vez: sem a vez para usar {MODELO} ({razao})",
        "Nada foi enviado ao Ollama.",
    ]


def test_uma_vez_para_as_14_chamadas_sem_esperar(cena: Cena) -> None:
    assert cena.rodar() == 0
    [pedido] = cena.porteiro.pedidos
    assert pedido == {"modelo": MODELO, "porta": 11434, "projeto": "pet_sint", "esperar_s": 0}
    assert len(cena.ollama.corpos) == 14
    assert cena.porteiro.devolvidas == 1 and not cena.porteiro.aberta
    # As leituras do Ollama vêm antes da vez.
    assert [g.rpartition("/")[2] for g in cena.gets] == ["tags", "version"]


def test_vez_pedida_de_volta_para_e_grava_o_resumo(cena: Cena) -> None:
    cena.porteiro.devolver_apos = [5]
    assert cena.rodar() == 3
    assert len(cena.ollama.corpos) == len(cena.chamadas()) == 5
    frase = "Fim: parou para devolver a vez antes da chamada 6. Rode de novo."
    assert frase in cena.linhas and frase in cena.resumo()
    assert cena.porteiro.devolvidas == 1 and len(cena.porteiro.pedidos) == 1


def test_vez_pedida_de_volta_depois_da_ultima_e_completa(cena: Cena) -> None:
    cena.porteiro.devolver_apos = [14]
    assert cena.rodar() == 0
    assert "Fim: completa." in cena.linhas


@pytest.mark.parametrize("ruim", [(1 * GB, 1), (30 * GB, 4)])
def test_memoria_baixa_para_antes_da_chamada_seguinte(cena: Cena, ruim: tuple[int, int]) -> None:
    cena.memoria = lambda: (
        medir.Memoria(ruim[0], 0, ruim[1])
        if len(cena.ollama.corpos) >= 3
        else medir.Memoria(38 * GB, 0, 1)
    )
    assert cena.rodar() == 2
    assert len(cena.ollama.corpos) == 3
    assert len(cena.chamadas()) == 3
    assert "parou por memória" in cena.resumo()
    assert "--num-ctx 16384" in cena.resumo()
    assert any("--num-ctx 16384" in linha for linha in cena.linhas)


def test_memoria_baixa_na_janela_menor_nao_manda_repetir(cena: Cena) -> None:
    cena.memoria = lambda: medir.Memoria(1 * GB, 0, 1)
    assert cena.rodar(16384) == 2
    assert cena.ollama.corpos == []
    assert "--num-ctx 16384" not in cena.resumo()


def test_leitura_da_memoria() -> None:
    saidas = {
        "vm_stat": "Mach Virtual Memory Statistics: (page size of 16384 bytes)\n"
        "Pages free:      100.\nPages active:   900.\nPages inactive:  200.\n"
        "Pages speculative:   50.\n",
        "vm.swapusage": "total = 10240,00M  used = 1024,50M  free = 9215,50M  (encrypted)",
        "kern.memorystatus_vm_pressure_level": "2",
    }
    lida = medir.ler_memoria(lambda c: saidas[c[-1].rsplit("/", 1)[-1]])
    assert lida == medir.Memoria(350 * 16384, int(1024.5 * 1024 * 1024), 2)
    assert medir.ler_memoria(lambda c: "") == medir.Memoria(None, None, None)


# --- 8: o que é gravado ---------------------------------------------------------------


def _impressao(raiz: Path) -> dict[str, str]:
    return {
        str(p.relative_to(raiz)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(raiz.rglob("*"))
        if p.is_file() and "medicoes" not in p.parts
    }


def test_grava_so_na_pasta_da_medicao(cena: Cena) -> None:
    antes = _impressao(cena.raiz)
    cena.rodar()
    primeira = {p: p.read_bytes() for p in cena.pastas[0].rglob("*") if p.is_file()}
    cena.rodar()
    assert len(cena.pastas) == 2
    assert all(p.read_bytes() == b for p, b in primeira.items())
    assert _impressao(cena.raiz) == antes
    assert not (cena.raiz / "saida/registro").exists()
    assert not (cena.raiz / "saida/respostas").exists()


def test_falta_pedido_do_e01(cena: Cena) -> None:
    (cena.raiz / f"saida/pedidos/{_nome('embargos_declaracao', 2)}.json").unlink()
    assert cena.rodar() == 1
    assert cena.porteiro.pedidos == [] and cena.ollama.corpos == []
    assert any(_nome("embargos_declaracao", 2) in linha for linha in cena.linhas)


def test_modelo_que_o_ollama_nao_tem(cena: Cena) -> None:
    cena._tags = lambda url: {"models": []}  # type: ignore[method-assign]
    assert cena.rodar() == 1
    assert cena.ollama.corpos == [] and cena.pastas == []


def test_interrupcao_guarda_o_que_mediu(cena: Cena) -> None:
    cena.ollama.falhas = {4: KeyboardInterrupt()}  # type: ignore[dict-item]
    assert cena.rodar() == 130
    assert len(cena.chamadas()) == 3
    assert "interrompida" in cena.resumo()


def test_erro_do_programa_nao_sai_como_completa(
    cena: Cena, monkeypatch: pytest.MonkeyPatch
) -> None:
    def quebrar(*argumentos: Any) -> bool:
        raise RuntimeError("erro de teste")

    monkeypatch.setattr(medir, "trecho_na_peca", quebrar)
    with pytest.raises(RuntimeError):
        cena.rodar()
    assert "- Fim: parou por erro do programa." in cena.resumo()


# --- 10: pedido longo ------------------------------------------------------------------


@pytest.mark.parametrize(("num_ctx", "alvo"), [(32768, 60000), (16384, 30000)])
def test_tamanho_do_pedido_longo(cena: Cena, num_ctx: int, alvo: int) -> None:
    cena.rodar(num_ctx)
    texto = _texto(cena.ollama.corpos[-1])
    pecas = [_pedido("embargos_declaracao", v).partes[3].texto for v in (1, 2, 3)]
    assert abs(len(texto) - alvo) <= max(len(p) for p in pecas) / 2 + 2
    inteiras = sum(texto.count(p) for p in pecas)
    assert inteiras == texto.count("# Peça de teste") >= 3


# --- 11: quadro e trechos ----------------------------------------------------------------


def test_quadro_com_antes_e_depois(cena: Cena) -> None:
    # Antes (chamadas 1 a 7), reprova com comentário; depois, aprova com trecho da peça.
    cena.ollama.conteudo = lambda n: (
        _itens("nao_passa", "comentário | solto") if n < 8 else _itens()
    )
    cena.rodar()
    resumo = cena.resumo()
    assert "| texto_generico | nao_passa | passa | nao_passa | nao_passa | passa |" in resumo
    assert "do local" in resumo and "do checklist" in resumo and "do opus" in resumo
    assert "`texto_generico` com `nao_passa`: 6 de 6 antes, 0 de 6 depois" in resumo
    assert "| Antes da correção | 6 | 6 |" in resumo
    assert "| Depois da correção | 0 | 0 |" in resumo


def test_trecho_na_peca() -> None:
    peca = _pedido("embargos_declaracao", 1).partes[3].texto
    assert medir.trecho_na_peca("o VOO atrasou mais de quatro horas", peca)
    assert not medir.trecho_na_peca("o voo ... quatro horas", peca)
    assert not medir.trecho_na_peca("  ", peca)
