"""Revisão independente das petições dos lotes, pela API em lote (briefs 053 e 066).

Cliente falso no lugar do pacote `anthropic`, pasta temporária e petições inventadas.
Nenhum teste chama a API: o cliente falso guarda os lotes "no servidor", que continuam lá
quando o programa cai e volta.
"""

from __future__ import annotations

import csv
import datetime
import hashlib
import json
import re
from collections import Counter
from collections.abc import Callable, Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import anthropic
import httpx2
import pytest

from fabrica.comum.congelamento import ARQUIVOS_CONGELADOS, PASTAS_CONGELADAS
from revisao_lotes import __main__ as comando
from revisao_lotes import ondas as modulo_ondas
from revisao_lotes.api import Api
from revisao_lotes.formatos import Config, Onda, ler_config
from revisao_lotes.leitura import ler_lotes, linhas_das_normas, ordenar
from revisao_lotes.ondas import Programa
from revisao_lotes.relatorio import dolares

RAIZ = Path(__file__).resolve().parents[1]
BRT = datetime.timezone(datetime.timedelta(hours=-3))
INICIO = datetime.datetime(2027, 1, 2, 12, 0, tzinfo=BRT)
CHAVE = "sk-ant-segredo-de-teste"
MILHAO = 1_000_000


class Queda(BaseException):
    """O Mac desligou, ou o terminal foi fechado."""


# --- a pasta dos lotes ------------------------------------------------------------------


def _ficha(ident: str, tipo: str, area: str, normas: list[str]) -> dict[str, Any]:
    return {
        "id": ident,
        "tipo": tipo,
        "area": area,
        "quando_usar": f'Quando a parte {ident} precisa do pedido "simples".',
        "normas": normas,
        "situacao": "conferida",
    }


def _texto(ident: str) -> str:
    return f"DOCUMENTO SINTÉTICO — FICTÍCIO\n\nA parte de {ident} deve\nR$ 100,00 à outra.\n"


Linha = tuple[str, str, str]  # id, tipo, área


def _lotes(
    pasta: Path, linhas: list[Linha], normas: list[str] | None = None, situacao: str = "conferida"
) -> Path:
    pasta.mkdir(parents=True, exist_ok=True)
    indice = pasta / "indice.csv"
    if not indice.exists():
        indice.write_text("id;lote;tipo;area;materia;tese;polo;situacao\n", "utf-8")
    with indice.open("a", encoding="utf-8") as saida:
        for ident, tipo, area in linhas:
            lote = ident[1:3]
            saida.write(f"{ident};{lote};{tipo};{area};m;t;autor;{situacao}\n")
            (pasta / f"lote_{lote}").mkdir(exist_ok=True)
            base = pasta / f"lote_{lote}" / ident
            base.with_suffix(".md").write_text(_texto(ident), "utf-8")
            ficha = _ficha(ident, tipo, area, normas or ["CPC, art. 104"])
            base.with_suffix(".json").write_text(
                json.dumps(ficha, ensure_ascii=False, indent=2), "utf-8"
            )
    lista = pasta / "normas_conferidas.csv"
    if not lista.exists():
        lista.write_text(
            "diploma;dispositivo;fonte;data_da_consulta;o_que_diz\n"
            "CPC;art. 104;https://fonte.example/cpc;2026-12-24;procuração\n",
            "utf-8",
        )
    return pasta


def _muitas(quantas: int, tipo: str = "Pedido de Juntada de Documentos") -> list[Linha]:
    return [(f"L01_{n:03d}", tipo, "Cível") for n in range(1, quantas + 1)]


# --- o cliente falso --------------------------------------------------------------------

Resultado = tuple[str, Any]  # (tipo do resultado, mensagem ou erro)


def _mensagem(
    conteudo: Any, entrada: int = 1500, saida: int = 2000, parada: str = "end_turn"
) -> dict[str, Any]:
    texto = conteudo if isinstance(conteudo, str) else json.dumps(conteudo, ensure_ascii=False)
    return {
        "id": "msg_falsa",
        "content": [{"type": "thinking", "thinking": ""}, {"type": "text", "text": texto}],
        "stop_reason": parada,
        "usage": {
            "input_tokens": entrada,
            "cache_creation_input_tokens": 0,
            "cache_read_input_tokens": 0,
            "output_tokens": saida,
            "output_tokens_details": {"thinking_tokens": saida // 2},
        },
    }


def _problema(ident: str, **mudancas: Any) -> dict[str, Any]:
    problema = {
        "item": "contas_e_datas",
        "gravidade": "grave",
        "onde": "peticao",
        "trecho": f"A parte de {ident} deve R$ 100,00",
        "problema": "A soma está errada.",
        "correcao": "deve R$ 200,00",
        "base": "conta",
        "certeza": "alta",
        "precisa_de_norma_nova": False,
    }
    return problema | mudancas


def _resposta(numero: int, resultado: str = "confirmado", **mudancas: Any) -> dict[str, Any]:
    resposta = {
        "numero": numero,
        "resultado": resultado,
        "porque": "Refeita a conta.",
        "correcao": "deve R$ 300,00",
        "gravidade": "grave" if resultado == "confirmado" else None,
    }
    return resposta | mudancas


def _erro(classe: Any, situacao: int, tipo: str, mensagem: str) -> Exception:
    corpo = {"type": "error", "error": {"type": tipo, "message": mensagem}}
    pedido = httpx2.Request("POST", "https://api.example/v1")
    erro: Exception = classe(
        mensagem, response=httpx2.Response(situacao, request=pedido), body=corpo
    )
    return erro


def _sem_credito() -> Exception:
    return _erro(
        anthropic.BadRequestError,
        400,
        "invalid_request_error",
        "Your credit balance is too low to access the Anthropic API.",
    )


def _sem_rede() -> Exception:
    return anthropic.APIConnectionError(request=httpx2.Request("POST", "https://api.example/v1"))


class Objeto(SimpleNamespace):
    def model_dump(self, mode: str = "json") -> Any:
        return self.bruto


class Servidor:
    """A API do outro lado: os lotes ficam aqui quando o programa cai."""

    def __init__(self) -> None:
        self.agora = INICIO
        self.lotes: dict[str, SimpleNamespace] = {}
        self.comuns: list[dict[str, Any]] = []
        self.demora = datetime.timedelta(minutes=10)
        self.responder: Callable[[str, dict[str, Any]], Resultado] = self.sem_problema
        self.responder_comum: Callable[[dict[str, Any]], Any] = lambda _: _mensagem(
            {"problemas": []}
        )
        self.ao_criar: Callable[[list[Any]], None] = lambda _: None
        self.depois_de_criar: Callable[[str], None] = lambda _: None
        self.no_recolhimento: Callable[[int], None] = lambda _: None
        self.cancelados: list[str] = []
        self.messages = SimpleNamespace(create=self._create, batches=self)

    @staticmethod
    def sem_problema(custom_id: str, _: dict[str, Any]) -> Resultado:
        return "succeeded", _mensagem({"problemas": []})

    def relogio(self) -> datetime.datetime:
        return self.agora

    def dormir(self, segundos: float) -> None:
        self.agora += datetime.timedelta(seconds=segundos)

    # O programa pede o cliente sem novas tentativas para o que pode ser cobrado.
    def with_options(self, **opcoes: Any) -> Servidor:
        assert opcoes == {"max_retries": 0}
        return self

    def _create(self, **pedido: Any) -> Any:
        self.comuns.append(pedido)
        resposta = self.responder_comum(pedido)
        if isinstance(resposta, BaseException):
            raise resposta
        return Objeto(bruto=resposta)

    def _lote(self, ident: str) -> SimpleNamespace:
        lote = self.lotes[ident]
        if lote.processing_status != "ended" and (
            lote.cancel_initiated_at or self.agora >= lote.created_at + self.demora
        ):
            lote.processing_status = "ended"
        return lote

    def create(self, *, requests: list[Any]) -> Any:
        requests = list(requests)
        self.ao_criar(requests)
        ident = f"msgbatch_{len(self.lotes) + 1:03d}"
        contagem = dict.fromkeys(("processing", "succeeded", "errored", "canceled", "expired"), 0)
        contagem["processing"] = len(requests)
        self.lotes[ident] = SimpleNamespace(
            id=ident,
            created_at=self.agora.astimezone(datetime.UTC),
            processing_status="in_progress",
            cancel_initiated_at=None,
            request_counts=SimpleNamespace(**contagem),
            pedidos=requests,
        )
        self.depois_de_criar(ident)
        return self.lotes[ident]

    def retrieve(self, ident: str) -> Any:
        return self._lote(ident)

    def list(self, *, limit: int = 20) -> Iterator[Any]:
        return iter(sorted(self.lotes.values(), key=lambda x: x.created_at, reverse=True))

    def cancel(self, ident: str) -> Any:
        self.cancelados.append(ident)
        self.lotes[ident].cancel_initiated_at = self.agora
        return self.lotes[ident]

    def results(self, ident: str) -> Iterator[Any]:
        lote = self._lote(ident)
        assert lote.processing_status == "ended"
        for posicao, pedido in enumerate(reversed(lote.pedidos)):  # fora de ordem
            self.no_recolhimento(posicao)
            custom_id = pedido["custom_id"]
            tipo, valor = self.responder(custom_id, pedido["params"])
            if tipo == "succeeded":
                resultado = SimpleNamespace(type=tipo, message=Objeto(bruto=valor))
            elif tipo == "errored":
                erro = SimpleNamespace(type=valor[0], message=valor[1])
                resultado = SimpleNamespace(type=tipo, error=SimpleNamespace(error=erro))
            else:
                resultado = SimpleNamespace(type=tipo)
            yield SimpleNamespace(custom_id=custom_id, result=resultado)

    def enviados(self) -> list[str]:
        return [p["custom_id"] for lote in self.lotes.values() for p in lote.pedidos]


@pytest.fixture
def servidor() -> Servidor:
    return Servidor()


@pytest.fixture
def config() -> Config:
    return ler_config()


class Mesa:
    def __init__(self, pasta: Path, servidor: Servidor, config: Config) -> None:
        self.pasta, self.servidor, self.config = pasta, servidor, config
        self.tela: list[str] = []
        self.saida = pasta / "revisao_api"

    def rodar(self, *lotes: str, limite: int = 75) -> int:
        return Programa(
            pasta=self.pasta,
            lotes=lotes or ("01",),
            limite_dolares=limite,
            config=self.config,
            api=Api(self.servidor, self.config),
            relogio=self.servidor.relogio,
            dormir=self.servidor.dormir,
            mostrar=self.tela.append,
        ).rodar()

    def tabela(self, nome: str) -> list[dict[str, str]]:
        with (self.saida / nome).open(encoding="utf-8", newline="") as arquivo:
            return list(csv.DictReader(arquivo, delimiter=";"))

    def ondas(self) -> list[Onda]:
        return [
            Onda.model_validate_json(c.read_text("utf-8"))
            for c in sorted((self.saida / "ondas").glob("*.json"))
        ]

    def gastos(self) -> list[dict[str, Any]]:
        linhas = (self.saida / "gasto.jsonl").read_text("utf-8").splitlines()
        return [json.loads(linha) for linha in linhas]

    def relatorio(self) -> str:
        return (self.saida / "relatorio.md").read_text("utf-8")


@pytest.fixture
def mesa(tmp_path: Path, servidor: Servidor, config: Config) -> Callable[..., Mesa]:
    def montar(linhas: list[Linha], **opcoes: Any) -> Mesa:
        return Mesa(_lotes(tmp_path / "lotes", linhas, **opcoes), servidor, config)

    return montar


def _com_problemas(
    primeira: Callable[[str], list[dict[str, Any]]],
    segunda: Callable[[str], list[dict[str, Any]]] = lambda _: [_resposta(1)],
) -> Callable[[str, dict[str, Any]], Resultado]:
    def responder(custom_id: str, _: dict[str, Any]) -> Resultado:
        ident = custom_id.removeprefix("r_")[3:]
        if "p1_" in custom_id:
            return "succeeded", _mensagem({"problemas": primeira(ident)})
        return "succeeded", _mensagem({"respostas": segunda(ident)})

    return responder


# --- 1. ordem de envio ------------------------------------------------------------------


def test_ordem_segue_os_quatro_grupos_e_alterna_os_tipos(tmp_path: Path) -> None:
    linhas = [
        ("L01_01", "Réplica", "Cível"),
        ("L01_02", "Pedido de Recuperação Judicial", "Empresarial"),
        ("L01_03", "Pedido de Indulto", "Execução penal"),
        ("L01_04", "Apelação", "Cível"),
        ("L01_05", "Apelação", "Cível"),
        ("L01_06", "Contestação", "Trabalhista"),
        ("L01_07", "Reclamação Trabalhista em Rito Ordinário", "Trabalhista"),
        ("L01_08", "Reclamação ao Conselho Pleno do CRPS", "Previdenciário"),
        ("L01_09", "Petição Inicial de Ação de Improbidade Administrativa", "Administrativo"),
        ("L01_10", "Contestação", "Cível"),
        ("L01_11", "Representação por Ato Infracional", "Infância e juventude"),
        ("L01_12", "Requerimento de Cumprimento de Sentença de Alimentos", "Família"),
    ]
    lidos = ler_lotes(_lotes(tmp_path / "lotes", linhas), {"01"})
    assert [p.id for p in lidos.peticoes] == [
        *("L01_04", "L01_06", "L01_08", "L01_05", "L01_10"),  # grupo 1, um de cada tipo por vez
        *("L01_03", "L01_11"),  # grupo 2
        *("L01_02", "L01_09", "L01_12"),  # grupo 3
        *("L01_01", "L01_07"),  # grupo 4
    ]
    assert ordenar(reversed(lidos.peticoes)) == lidos.peticoes


def test_so_entram_as_conferidas_e_a_falta_de_arquivo_aparece(tmp_path: Path) -> None:
    pasta = _lotes(tmp_path / "lotes", _muitas(2))
    _lotes(pasta, [("L02_01", "Réplica", "Cível")], situacao="com_pendencia")
    (pasta / "lote_01/L01_002.json").unlink()
    lidos = ler_lotes(pasta, {"01", "02"})
    assert [p.id for p in lidos.peticoes] == ["L01_001"]
    assert lidos.conferidas == 2
    assert [ident for ident, _ in lidos.nao_lidas] == ["L01_002"]


# --- 2. normas ----------------------------------------------------------------------------

LISTA = [
    ("CPC", "art. 40", "quarenta"),
    ("CPC", "art. 406", "quatrocentos e seis"),
    ("CPC", "art. 85, § 2º", "honorários, § 2º"),
    ("CPC", "art. 85, § 14", "honorários, § 14"),
    ("CPC", "arts. 125 a 129", "denunciação"),
    ("Constituição Federal", "art. 5º, LV", "ampla defesa"),
    ("Código Civil", "art. 1.699", "alimentos"),
    ("CLT", "arts. 223-B a 223-D", "dano"),
    ("STJ", "Súmula 150", "do STJ"),
    ("STF", "Súmula 150", "do STF"),
    ("STF", "Súmula Vinculante 5", "vinculante"),
    ("STF", "Súmula 5", "comum"),
    ("STJ", "Tema 1.051 (só na ficha)", "tema"),
    ("TST", "Orientação Jurisprudencial SDI-1 95", "oj"),
    ("CPP", "arts. 268 e 269", "assistente"),
    ("CPP", "art. 3º-B, VII", "garantias"),
    ("CPP", "art. 3º", "analogia"),
]


@pytest.mark.parametrize(
    ("norma", "esperado"),
    [
        ("CPC, art. 40", ["quarenta"]),
        ("CPC, art. 40, § 4º", ["quarenta"]),
        ("CPC, art. 406", ["quatrocentos e seis"]),
        ("CPC, art. 85, § 2º", ["honorários, § 2º"]),  # o mesmo dispositivo basta
        ("CPC, art. 85", ["honorários, § 2º", "honorários, § 14"]),
        ("CPC, art. 127", ["denunciação"]),
        ("CPC, art. 14", []),  # o 14 da lista é parágrafo
        ("CF, art. 5º, LV", ["ampla defesa"]),
        ("CF, art. 5º, XXXV", ["ampla defesa"]),
        ("CC, art. 1.699", ["alimentos"]),
        ("Código Civil, art. 1.699, parágrafo único", ["alimentos"]),
        ("CLT, art. 223-C", ["dano"]),
        ("CLT, art. 223", []),
        ("STJ, Súmula 150", ["do STJ"]),
        ("STF, Súmula Vinculante 5", ["vinculante"]),
        ("STJ, Tema 1.051", ["tema"]),
        ("TST, Orientação Jurisprudencial SDI-1 95", ["oj"]),
        ("CPP, arts. 31, 268 e 269", ["assistente"]),
        ("CPP, arts. 3º-B, VII, e 156, I", ["garantias"]),
        ("CPP, arts. 2º, § 3º, e 9º", []),
        ("Lei 1/2000, art. 40", []),
    ],
)
def test_norma_achada_por_dispositivo_por_artigo_e_pelos_nomes_iguais(
    norma: str, esperado: list[str]
) -> None:
    lista = [
        {
            "diploma": diploma,
            "dispositivo": dispositivo,
            "fonte": "https://fonte.example",
            "data_da_consulta": "2026-12-24",
            "o_que_diz": diz,
        }
        for diploma, dispositivo, diz in LISTA
    ]
    assert [linha["o_que_diz"] for linha in linhas_das_normas(norma, lista)] == esperado


def test_o_pedido_leva_a_peticao_a_ficha_e_as_normas_entre_marcas(
    mesa: Callable[..., Mesa], servidor: Servidor
) -> None:
    m = mesa(_muitas(4), normas=["CPC, art. 104", "Lei 1/2000, art. 9º"])
    assert m.rodar() == 0
    pedido = servidor.comuns[0]
    assert pedido["model"] == "claude-opus-5-5"
    assert pedido["max_tokens"] == 12000
    assert pedido["output_config"]["effort"] == "high"
    assert pedido["output_config"]["format"]["type"] == "json_schema"
    assert not {"tools", "thinking", "temperature", "system"} & set(pedido)
    blocos = [b["text"] for b in pedido["messages"][0]["content"]]
    instrucao = (RAIZ / "revisao_lotes/instrucoes/leitura.md").read_text("utf-8")
    assert blocos[0] == instrucao.replace("{hoje}", "02/01/2027")
    assert "<<<MATERIAL" not in blocos[0]
    assert all("<<<MATERIAL" in b and "<<<FIM" in b for b in blocos[1:])
    juntos = "\n".join(blocos[1:])
    assert _texto("L01_001") in juntos
    assert "quando_usar" in juntos
    assert "https://fonte.example/cpc" in juntos and "2026-12-24" in juntos
    assert re.search(r"Lei 1/2000, art\. 9º.*sem linha na lista", juntos)
    # No lote, o mesmo pedido.
    (lote,) = servidor.lotes.values()
    assert set(lote.pedidos[0]["params"]) == set(pedido)


def test_das_instrucoes_do_053_so_mudam_as_duas_datas() -> None:
    brief = next((RAIZ / "docs/briefs").glob("brief_053_*.md")).read_text("utf-8")
    blocos = re.findall(r"(?:^>.*\n)+", brief, flags=re.M)
    citados = [
        "\n".join(linha.removeprefix(">").removeprefix(" ") for linha in b.splitlines()) + "\n"
        for b in blocos
    ]
    for nome, antiga in zip(("leitura.md", "confirmacao.md"), citados, strict=False):
        assert antiga.count("25/12/2026") == antiga.count("oficial em dezembro de 2026") == 1
        nova = antiga.replace("25/12/2026", "{hoje}").replace(
            "oficial em dezembro de 2026", "oficial entre dezembro de 2026 e hoje"
        )
        assert (RAIZ / "revisao_lotes/instrucoes" / nome).read_text("utf-8") == nova


def test_a_data_da_instrucao_e_a_do_dia_do_envio(
    mesa: Callable[..., Mesa], servidor: Servidor
) -> None:
    m = mesa(_muitas(20))

    def cair(_: list[Any]) -> None:
        raise Queda

    servidor.ao_criar = cair
    with pytest.raises(Queda):
        m.rodar()
    # A onda gravada num dia e enviada no outro leva a data do envio.
    servidor.ao_criar = lambda _: None
    servidor.responder = _com_problemas(lambda i: [_problema(i)])
    servidor.agora += datetime.timedelta(days=1)
    assert m.rodar() == 0
    pedidos = {p["custom_id"]: p["params"] for x in servidor.lotes.values() for p in x.pedidos}
    for nome in ("p1_L01_010", "p2_L01_010"):
        instrucao = pedidos[nome]["messages"][0]["content"][0]["text"]
        assert "Hoje é 03/01/2027." in instrucao and "{hoje}" not in instrucao


# --- 3. respostas fora de ordem ------------------------------------------------------------


def test_respostas_fora_de_ordem_vao_para_a_peticao_certa(
    mesa: Callable[..., Mesa], servidor: Servidor
) -> None:
    m = mesa(_muitas(9))
    servidor.responder = _com_problemas(
        lambda i: [_problema(i, problema=f"só de {i}")] if i in ("L01_005", "L01_008") else [],
        lambda i: [_resposta(1, porque=f"porque de {i}")],
    )
    assert m.rodar() == 0
    linhas = m.tabela("problemas_confirmados.csv")
    assert [(x["id"], x["problema"], x["porque"]) for x in linhas] == [
        ("L01_005", "só de L01_005", "porque de L01_005"),
        ("L01_008", "só de L01_008", "porque de L01_008"),
    ]
    assert linhas[0]["correcao"] == "deve R$ 300,00"
    assert list(linhas[0]) == (
        "id;lote;tipo;item;gravidade;onde;trecho;problema;correcao;porque;precisa_de_norma_nova"
    ).split(";")


def test_a_confirmacao_nao_diz_a_gravidade_nem_a_certeza(
    mesa: Callable[..., Mesa], servidor: Servidor
) -> None:
    m = mesa(_muitas(4))
    servidor.responder = _com_problemas(
        lambda i: (
            [
                _problema(i, gravidade="leve", problema="é leve"),
                _problema(i, gravidade="media", problema="é médio"),
            ]
            if i == "L01_004"
            else []
        )
    )
    assert m.rodar() == 0
    pedidos = {p["custom_id"]: p["params"] for x in servidor.lotes.values() for p in x.pedidos}
    segundo = pedidos["p2_L01_004"]
    assert segundo["max_tokens"] == 8000
    blocos = [b["text"] for b in segundo["messages"][0]["content"]]
    primeiro = [b["text"] for b in pedidos["p1_L01_004"]["messages"][0]["content"]]
    assert blocos[1:4] == primeiro[1:4]
    assert "é médio" in blocos[4] and "é leve" not in blocos[4]
    assert not re.search(r"gravidade|certeza|\bmedia\b|\balta\b", blocos[4])
    assert [x["problema"] for x in m.tabela("sem_confirmacao.csv")] == ["é leve"]


# --- 4. a trava ---------------------------------------------------------------------------


def _vigiar(m: Mesa, limite: int) -> list[int]:
    """Em cada criação de lote: gasto real + pior caso de tudo o que está aberto."""
    totais: list[int] = []

    def conferir(_: list[Any]) -> None:
        gasto = sum(g["custo_milionesimos"] for g in m.gastos())
        aberto = [
            p.pior_caso
            for onda in m.ondas()
            if onda.estado in ("preparada", "enviada")
            for p in onda.pedidos
        ]
        totais.append(gasto + sum(aberto))
        assert totais[-1] <= limite

    m.servidor.ao_criar = conferir
    return totais


def test_a_trava_reduz_a_onda_e_nunca_passa_do_limite(
    mesa: Callable[..., Mesa], servidor: Servidor
) -> None:
    m = mesa(_muitas(700))
    caro = _mensagem({"problemas": []}, entrada=1500, saida=11000)
    servidor.responder = lambda *_: ("succeeded", caro)
    totais = _vigiar(m, 60 * MILHAO)  # 80% de 75
    assert m.rodar() == 0
    abertas = [len(x.pedidos) for x in servidor.lotes.values()]
    assert abertas[0] == 150 and min(abertas) < 150
    assert len(totais) == len(abertas)
    assert 0 < sum(g["custo_milionesimos"] for g in m.gastos()) <= 60 * MILHAO
    assert "não cabe" in m.relatorio()
    assert len(set(servidor.enviados())) == len(servidor.enviados()) < 700


def test_a_trava_conta_as_duas_ondas_abertas_e_o_total_com_a_confirmacao(
    mesa: Callable[..., Mesa], servidor: Servidor
) -> None:
    m = mesa(_muitas(500))
    servidor.responder = lambda c, _: (
        "succeeded",
        _mensagem({"problemas": [_problema(c.split("_", 1)[1])]}, saida=3000)
        if "p1_" in c
        else _mensagem({"respostas": [_resposta(1)]}, saida=7500),
    )
    abertas_juntas: list[int] = []
    _vigiar(m, 30 * MILHAO)
    vigia = servidor.ao_criar

    def conferir(pedidos: list[Any]) -> None:
        vigia(pedidos)
        abertas_juntas.append(sum(o.estado in ("preparada", "enviada") for o in m.ondas()))

    servidor.ao_criar = conferir
    assert m.rodar(limite=30) == 0
    assert max(abertas_juntas) == 2
    por_leitura = Counter[int]()
    for gasto in m.gastos():
        por_leitura[gasto["leitura"]] += gasto["custo_milionesimos"]
    assert por_leitura[1] <= 24 * MILHAO
    assert 0 < por_leitura[2] and por_leitura.total() <= 30 * MILHAO
    sem = m.tabela("sem_confirmacao.csv")
    assert sem and {x["motivo"] for x in sem} == {"sem segunda leitura"}


def test_o_gasto_nao_soma_o_raciocinio_duas_vezes(
    mesa: Callable[..., Mesa], servidor: Servidor
) -> None:
    m = mesa(_muitas(4))
    assert m.rodar() == 0
    custos = [(g["modo"], g["custo_milionesimos"]) for g in m.gastos()]
    assert custos == [("comum", 1500 * 4 + 2000 * 20)] * 3 + [("lote", 1500 * 2 + 2000 * 10)]


# --- 5. quedas ----------------------------------------------------------------------------


def _conferir_sem_repeticao(m: Mesa, servidor: Servidor, quantas: int) -> None:
    enviados = servidor.enviados()
    assert len(enviados) == len(set(enviados)) == quantas - 3  # três foram no teste do formato
    assert len({g["custom_id"] for g in m.gastos()}) == len(m.gastos()) == quantas
    assert f"| Lidas na primeira leitura | {quantas} |" in m.relatorio()


def test_queda_antes_do_envio(mesa: Callable[..., Mesa], servidor: Servidor) -> None:
    m = mesa(_muitas(20))

    def cair(_: list[Any]) -> None:
        raise Queda

    servidor.ao_criar = cair
    with pytest.raises(Queda):
        m.rodar()
    assert m.ondas()[-1].estado == "preparada" and not servidor.lotes
    servidor.ao_criar = lambda _: None
    assert m.rodar() == 0
    _conferir_sem_repeticao(m, servidor, 20)


def test_queda_logo_depois_do_envio_adota_o_lote(
    mesa: Callable[..., Mesa], servidor: Servidor
) -> None:
    m = mesa(_muitas(20))

    def cair(_: str) -> None:
        raise Queda

    servidor.depois_de_criar = cair
    with pytest.raises(Queda):
        m.rodar()
    assert m.ondas()[-1].lote_id is None and len(servidor.lotes) == 1
    servidor.depois_de_criar = lambda _: None
    servidor.agora += datetime.timedelta(minutes=30)
    assert m.rodar() == 0
    assert len(servidor.lotes) == 1
    _conferir_sem_repeticao(m, servidor, 20)


def test_queda_com_dois_lotes_possiveis_para_e_explica(
    mesa: Callable[..., Mesa], servidor: Servidor
) -> None:
    m = mesa(_muitas(20))

    def cair(_: str) -> None:
        raise Queda

    servidor.depois_de_criar = cair
    with pytest.raises(Queda):
        m.rodar()
    servidor.depois_de_criar = lambda _: None
    servidor.create(requests=next(iter(servidor.lotes.values())).pedidos)
    assert m.rodar() == 1
    assert len(servidor.lotes) == 2
    assert "mais de um lote" in "\n".join(m.tela)
    # Cancelado um deles no site, o programa segue com o outro.
    servidor.cancel("msgbatch_002")
    assert m.rodar() == 0
    assert m.ondas()[-1].lote_id == "msgbatch_001"


@pytest.mark.parametrize("posicao", [0, 7, 16])
def test_queda_no_recolhimento(mesa: Callable[..., Mesa], servidor: Servidor, posicao: int) -> None:
    m = mesa(_muitas(20))

    def cair(numero: int) -> None:
        if numero == posicao:
            raise Queda

    servidor.no_recolhimento = cair
    with pytest.raises(Queda):
        m.rodar()
    servidor.no_recolhimento = lambda _: None
    assert m.rodar() == 0
    _conferir_sem_repeticao(m, servidor, 20)


def test_queda_no_meio_do_registro_do_gasto(
    mesa: Callable[..., Mesa], servidor: Servidor, monkeypatch: pytest.MonkeyPatch
) -> None:
    m = mesa(_muitas(20))
    original = modulo_ondas.Registro.anotar_gasto
    vezes = [0]

    def anotar(self: Any, *args: Any) -> None:
        vezes[0] += 1
        if vezes[0] == 9:
            with (m.saida / "gasto.jsonl").open("a", encoding="utf-8") as arquivo:
                arquivo.write('{"custom_id": "p1_L0')  # a linha ficou pela metade
            raise Queda
        original(self, *args)

    monkeypatch.setattr(modulo_ondas.Registro, "anotar_gasto", anotar)
    with pytest.raises(Queda):
        m.rodar()
    monkeypatch.undo()
    assert m.rodar() == 0
    linhas = (m.saida / "gasto.jsonl").read_text("utf-8").splitlines()
    boas = [json.loads(x) for x in linhas if x.endswith("}")]
    assert len(boas) == len({x["custom_id"] for x in boas}) == 20
    assert len(servidor.enviados()) == 17


def test_queda_no_teste_do_formato_reserva_o_que_pode_ter_sido_cobrado(
    mesa: Callable[..., Mesa], servidor: Servidor
) -> None:
    m = mesa(_muitas(6))
    servidor.responder_comum = lambda _: Queda()
    with pytest.raises(Queda):
        m.rodar()
    servidor.responder_comum = lambda _: _mensagem({"problemas": []})
    assert m.rodar() == 0
    assert m.ondas()[0].estado == "interrompida"
    assert "pode ter sido cobrado" in m.relatorio()


def test_rede_que_cai_no_envio_nao_duplica_o_lote(
    mesa: Callable[..., Mesa], servidor: Servidor
) -> None:
    m = mesa(_muitas(20))
    falhas = [True]

    def cair(_: str) -> None:
        if falhas.pop() if falhas else False:
            raise _sem_rede()

    servidor.depois_de_criar = cair
    assert m.rodar() == 0
    assert len(servidor.lotes) == 1
    _conferir_sem_repeticao(m, servidor, 20)


# --- 6. cada desfecho com o seu destino -----------------------------------------------------


def test_cada_desfecho_tem_o_destino_certo(mesa: Callable[..., Mesa], servidor: Servidor) -> None:
    m = mesa(_muitas(12))
    boa = ("succeeded", _mensagem({"problemas": []}))
    primeira: dict[str, Resultado] = {
        "L01_004": ("succeeded", _mensagem("não é JSON")),
        "L01_005": ("succeeded", _mensagem({"problemas": []}, parada="max_tokens")),
        "L01_006": ("succeeded", _mensagem("", parada="refusal")),
        "L01_007": ("expired", None),
        "L01_008": ("canceled", None),
        "L01_009": ("errored", ("api_error", "falha interna")),
        "L01_010": ("succeeded", _mensagem({"problemas": [{"item": "x"}]})),
    }
    sempre_ruim = ("L01_010",)
    vistos: Counter[str] = Counter()

    def responder(custom_id: str, _: dict[str, Any]) -> Resultado:
        ident = custom_id.removeprefix("r_")[3:]
        vistos[ident] += 1
        if vistos[ident] == 1 or ident in sempre_ruim:
            return primeira.get(ident, boa)
        return boa

    servidor.responder = responder
    assert m.rodar() == 0
    enviados = Counter(servidor.enviados())
    for ident in ("L01_004", "L01_005", "L01_006", "L01_009", "L01_010"):
        assert enviados[f"p1_{ident}"] == 1 and enviados[f"r_p1_{ident}"] == 1
    for ident in ("L01_007", "L01_008"):  # não foi cobrado: volta para a fila como estava
        assert enviados[f"p1_{ident}"] == 2 and enviados[f"r_p1_{ident}"] == 0
    cobrados = {g["custom_id"] for g in m.gastos()}
    assert "p1_L01_004" in cobrados and "p1_L01_009" not in cobrados
    texto = m.relatorio()
    assert "| Lidas na primeira leitura | 11 |" in texto
    assert re.search(r"L01_010.*sem_leitura", texto)
    # Cada resposta fica guardada como chegou.
    guardada = json.loads((m.saida / "respostas/p1_L01_004.json").read_text("utf-8"))
    assert guardada["content"][1]["text"] == "não é JSON"


@pytest.mark.parametrize(
    "respostas",
    [[], [_resposta(1)], [_resposta(1), _resposta(1)], [_resposta(1), _resposta(2), _resposta(3)]],
)
def test_confirmacao_sem_todos_os_numeros_e_reenviada_uma_vez(
    mesa: Callable[..., Mesa], servidor: Servidor, respostas: list[dict[str, Any]]
) -> None:
    m = mesa(_muitas(4))
    servidor.responder = _com_problemas(
        lambda i: [_problema(i), _problema(i, item="prazo")], lambda _: respostas
    )
    assert m.rodar() == 0
    assert [c for c in servidor.enviados() if "p2_" in c] == ["p2_L01_004", "r_p2_L01_004"]
    assert not m.tabela("problemas_confirmados.csv")
    assert len(m.tabela("sem_confirmacao.csv")) == 2


# --- 7. o trecho e as listas ------------------------------------------------------------------


def test_trecho_que_nao_existe_nao_vai_a_confirmacao(
    mesa: Callable[..., Mesa], servidor: Servidor
) -> None:
    m = mesa(_muitas(5))
    servidor.responder = _com_problemas(
        lambda i: {
            "L01_004": [_problema(i, trecho="frase que ninguém escreveu"), _problema(i)],
            "L01_005": [_problema(i, trecho="")],
        }[i]
    )
    assert m.rodar() == 0
    assert [c for c in servidor.enviados() if "p2_" in c] == ["p2_L01_004"]
    assert len(m.tabela("problemas_confirmados.csv")) == 1
    assert [(x["id"], x["motivo"]) for x in m.tabela("sem_confirmacao.csv")] == [
        ("L01_004", "trecho_nao_achado"),
        ("L01_005", "trecho_nao_achado"),
    ]


def test_trecho_da_ficha_com_aspas_e_achado(mesa: Callable[..., Mesa], servidor: Servidor) -> None:
    m = mesa(_muitas(4))
    servidor.responder = _com_problemas(
        lambda i: [_problema(i, onde="ficha", trecho=f'a parte {i} precisa do pedido "simples".')]
    )
    assert m.rodar() == 0
    assert len(m.tabela("problemas_confirmados.csv")) == 1


def test_cada_resultado_vai_para_a_sua_lista(mesa: Callable[..., Mesa], servidor: Servidor) -> None:
    m = mesa(_muitas(4))
    servidor.responder = _com_problemas(
        lambda i: [
            _problema(i, problema="confirmado médio"),
            _problema(i, problema="não procede"),
            _problema(i, problema="na fonte"),
            _problema(i, problema="de lembrança", base="lembranca"),
            _problema(i, problema="lembrança descartada", base="lembranca"),
            _problema(i, problema="lembrança leve", base="lembranca", gravidade="leve"),
            _problema(i, problema="confirmado grave"),
        ],
        lambda _: [
            _resposta(1, gravidade="media"),
            _resposta(2, "nao_procede"),
            _resposta(3, "conferir_na_fonte"),
            _resposta(4),
            _resposta(5, "nao_procede"),
            _resposta(6, correcao=""),
        ],
    )
    assert m.rodar() == 0
    confirmados = m.tabela("problemas_confirmados.csv")
    assert [(x["problema"], x["gravidade"], x["correcao"]) for x in confirmados] == [
        ("confirmado grave", "grave", "deve R$ 200,00"),  # sem correção nova, vale a primeira
        ("confirmado médio", "media", "deve R$ 300,00"),
    ]
    assert {x["problema"] for x in m.tabela("conferir_na_fonte.csv")} == {
        "na fonte",
        "de lembrança",
        "lembrança leve",
    }
    assert not m.tabela("sem_confirmacao.csv")


# --- 8 a 10. paradas ----------------------------------------------------------------------------


def test_teste_do_formato_usa_tres_grupos(mesa: Callable[..., Mesa], servidor: Servidor) -> None:
    linhas = [
        ("L01_01", "Apelação", "Cível"),
        ("L01_02", "Contestação", "Cível"),
        ("L01_03", "Pedido de Indulto", "Penal"),
        ("L01_04", "Pedido de Falência", "Empresarial"),
        ("L01_05", "Réplica", "Cível"),
    ]
    m = mesa(linhas)
    assert m.rodar() == 0
    testadas = [o.pedidos[0].id for o in m.ondas() if o.modo == "comum"]
    assert testadas == ["L01_01", "L01_03", "L01_04"]
    assert sorted(servidor.enviados()) == ["p1_L01_02", "p1_L01_05"]


@pytest.mark.parametrize(
    "resposta",
    [
        _mensagem("fora do formato"),
        _erro(anthropic.BadRequestError, 400, "invalid_request_error", "schema inválido"),
        _erro(anthropic.AuthenticationError, 401, "authentication_error", "invalid x-api-key"),
    ],
)
def test_teste_do_formato_que_falha_nao_abre_onda(
    mesa: Callable[..., Mesa], servidor: Servidor, resposta: Any
) -> None:
    m = mesa(_muitas(20))
    servidor.responder_comum = lambda _: resposta
    assert m.rodar() == 1
    assert not servidor.lotes and len(servidor.comuns) == 1
    assert "teste do formato" in "\n".join(m.tela)


@pytest.mark.parametrize(
    "erro",
    [
        _sem_credito(),
        _erro(anthropic.PaymentRequiredError, 402, "billing_error", "billing"),
        _erro(anthropic.PermissionDeniedError, 403, "permission_error", "no"),
    ],
)
def test_falta_de_credito_recolhe_o_enviado_e_fecha_o_relatorio(
    mesa: Callable[..., Mesa], servidor: Servidor, erro: Exception
) -> None:
    m = mesa(_muitas(200))
    tentativas: list[int] = []

    def negar(pedidos: list[Any]) -> None:
        tentativas.append(len(pedidos))
        if len(tentativas) == 2:
            raise erro

    servidor.ao_criar = negar
    assert m.rodar() == 1
    assert tentativas == [150, 47]
    assert "| Lidas na primeira leitura | 153 |" in m.relatorio()
    assert re.search(r"crédito|permissão", "\n".join(m.tela))
    # Com crédito de novo, o mesmo comando continua do ponto em que parou.
    assert m.rodar() == 0
    assert "| Lidas na primeira leitura | 200 |" in m.relatorio()
    assert len(set(servidor.enviados())) == len(servidor.enviados()) == 197


def test_falta_de_credito_dentro_do_lote_devolve_a_peticao(
    mesa: Callable[..., Mesa], servidor: Servidor
) -> None:
    m = mesa(_muitas(6))
    servidor.responder = lambda *_: ("errored", ("billing_error", "credit balance is too low"))
    assert m.rodar() == 1
    assert len(servidor.lotes) == 1
    servidor.responder = servidor.sem_problema
    assert m.rodar() == 0
    assert sorted(servidor.enviados()) == sorted([f"p1_L01_00{n}" for n in (4, 5, 6)] * 2)


# --- 11 a 13. o que não pode acontecer ------------------------------------------------------------


def _impressoes(pasta: Path) -> dict[str, str]:
    return {
        str(c.relative_to(pasta)): hashlib.sha256(c.read_bytes()).hexdigest()
        for c in sorted(pasta.rglob("*"))
        if c.is_file() and "revisao_api" not in c.parts
    }


def test_so_escreve_em_revisao_api_e_o_relatorio_leva_a_versao_lida(
    mesa: Callable[..., Mesa], servidor: Servidor, tmp_path: Path
) -> None:
    m = mesa(_muitas(8))
    antes = _impressoes(tmp_path)
    servidor.responder = _com_problemas(lambda i: [_problema(i)])
    assert m.rodar() == 0
    assert _impressoes(tmp_path) == antes
    impressao = antes["lotes/lote_01/L01_005.md"]
    assert impressao in m.relatorio()
    # A petição corrigida depois aparece como leitura da versão antiga, e não é relida.
    (m.pasta / "lote_01/L01_005.md").write_text("outra", "utf-8")
    enviados = len(servidor.enviados())
    assert m.rodar() == 0
    assert re.search(rf"L01_005.*{impressao}.*versão antiga", m.relatorio())
    assert len(servidor.enviados()) == enviados


def test_gravacao_fora_da_pasta_e_recusada(tmp_path: Path) -> None:
    registro = modulo_ondas.Registro(tmp_path / "revisao_api")
    with pytest.raises(ValueError, match="fora"):
        registro.gravar("../indice.csv", "x")


def test_a_chave_nao_aparece_em_arquivo_nem_na_tela(
    tmp_path: Path, servidor: Servidor, monkeypatch: pytest.MonkeyPatch, capsys: Any
) -> None:
    pasta = _lotes(tmp_path / "lotes", _muitas(5))
    recebidas: list[str] = []

    def cliente(chave: str) -> Servidor:
        recebidas.append(chave)
        return servidor

    servidor.responder_comum = lambda _: _erro(
        anthropic.AuthenticationError, 401, "authentication_error", f"invalid x-api-key {CHAVE}"
    )
    monkeypatch.setenv("ANTHROPIC_API_KEY", CHAVE)
    monkeypatch.setattr(comando, "montar_cliente", cliente)
    monkeypatch.setattr(comando, "_agora", servidor.relogio)
    monkeypatch.setattr(comando, "_dormir", servidor.dormir)
    assert comando.main(["--pasta", str(pasta), "--lote", "01"]) == 1
    servidor.responder_comum = lambda _: _mensagem({"problemas": []})
    assert comando.main(["--pasta", str(pasta), "--lote", "01"]) == 0
    assert recebidas == [CHAVE, CHAVE]
    saida = capsys.readouterr()
    assert CHAVE not in saida.out + saida.err
    for arquivo in (pasta / "revisao_api").rglob("*"):
        if arquivo.is_file():
            assert CHAVE not in arquivo.read_text("utf-8")


def test_sem_a_chave_o_comando_explica_e_nao_grava(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: Any
) -> None:
    pasta = _lotes(tmp_path / "lotes", _muitas(5))
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert comando.main(["--pasta", str(pasta), "--lote", "01"]) == 2
    assert "ANTHROPIC_API_KEY" in capsys.readouterr().out
    assert not (pasta / "revisao_api").exists()


def test_dois_comandos_ao_mesmo_tempo_nao(mesa: Callable[..., Mesa], servidor: Servidor) -> None:
    m = mesa(_muitas(5))
    with modulo_ondas.Registro(m.saida).trava():
        assert m.rodar() == 1
    assert not servidor.comuns
    assert "já está rodando" in "\n".join(m.tela)


def test_control_c_grava_o_relatorio_e_diz_como_continuar(
    mesa: Callable[..., Mesa], servidor: Servidor, monkeypatch: pytest.MonkeyPatch
) -> None:
    m = mesa(_muitas(20))

    def parar(_: float) -> None:
        raise KeyboardInterrupt

    original = servidor.dormir
    servidor.dormir = parar  # type: ignore[method-assign]
    assert m.rodar() == 130
    assert "mesmo comando" in "\n".join(m.tela)
    assert not servidor.cancelados
    servidor.dormir = original  # type: ignore[method-assign]
    assert m.rodar() == 0
    _conferir_sem_repeticao(m, servidor, 20)


def test_os_valores_do_config_sao_os_do_brief(config: Config) -> None:
    assert (config.limite_por_lote_dolares, config.fracao_da_primeira_leitura) == (6, 0.8)
    assert (config.preco_entrada_lote, config.preco_saida_lote) == (2, 10)
    assert (config.preco_entrada_comum, config.preco_saida_comum) == (4, 20)
    assert (config.peticoes_por_onda, config.ondas_abertas, config.consulta_segundos) == (
        150,
        2,
        60,
    )
    # A comparação com os lotes antigos depende do mesmo modelo e do mesmo esforço.
    assert (config.modelo, config.esforco) == ("claude-opus-5-5", "high")
    assert (config.teto_primeira_leitura, config.teto_confirmacao) == (12000, 8000)


def test_a_revisao_fica_fora_do_congelamento_e_so_api_fala_com_a_api() -> None:
    congelados = (*PASTAS_CONGELADAS, *ARQUIVOS_CONGELADOS, "fabrica", "pyproject.toml")
    assert not any("revisao_lotes".startswith(c) for c in congelados)
    for modulo in (RAIZ / "revisao_lotes").glob("*.py"):
        if modulo.name != "api.py":
            assert not re.search(r"^\s*(import|from) (anthropic|httpx)", modulo.read_text(), re.M)
    assert "mypy fabrica revisao_lotes" in (RAIZ / "scripts/verificar.sh").read_text().replace(
        "$MYPY", "mypy"
    )


# --- brief 066: só os lotes pedidos ---------------------------------------------------------------


def _do_lote(lote: str, quantas: int) -> list[Linha]:
    return [(f"L{lote}_{n:03d}", "Réplica", "Cível") for n in range(1, quantas + 1)]


@pytest.fixture
def no_terminal(
    tmp_path: Path, servidor: Servidor, monkeypatch: pytest.MonkeyPatch
) -> Callable[..., int]:
    """O comando inteiro, com a API falsa."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", CHAVE)
    monkeypatch.setattr(comando, "montar_cliente", lambda _: servidor)
    monkeypatch.setattr(comando, "_agora", servidor.relogio)
    monkeypatch.setattr(comando, "_dormir", servidor.dormir)
    return lambda *resto: comando.main(["--pasta", str(tmp_path / "lotes"), *resto])


def test_sem_lote_o_comando_explica_o_uso_e_nao_envia(
    tmp_path: Path, servidor: Servidor, no_terminal: Callable[..., int], capsys: Any
) -> None:
    pasta = _lotes(tmp_path / "lotes", _do_lote("20", 5))
    assert no_terminal() == 2
    assert "--lote 20" in capsys.readouterr().out
    assert not servidor.comuns and not servidor.lotes and not (pasta / "revisao_api").exists()


@pytest.mark.parametrize("escrito", ["20", "lote_20"])
def test_so_os_lotes_pedidos_entram_na_fila(
    tmp_path: Path, servidor: Servidor, no_terminal: Callable[..., int], escrito: str
) -> None:
    pasta = _lotes(tmp_path / "lotes", _do_lote("19", 5) + _do_lote("20", 5) + _do_lote("21", 5))
    _lotes(pasta, [("L20_099", "Réplica", "Cível")], situacao="com_pendencia")
    assert no_terminal("--lote", escrito) == 0
    lidas = {json.loads(x)["custom_id"] for x in (pasta / "revisao_api/gasto.jsonl").open()}
    assert lidas == {f"p1_L20_00{n}" for n in range(1, 6)}
    assert no_terminal("--lote", escrito) == 0  # o que já foi lido não é lido de novo
    assert len(servidor.comuns) + len(servidor.enviados()) == 5


def test_lote_pode_ser_repetido(
    tmp_path: Path, servidor: Servidor, no_terminal: Callable[..., int]
) -> None:
    _lotes(tmp_path / "lotes", _do_lote("20", 5) + _do_lote("21", 5) + _do_lote("22", 5))
    assert no_terminal("--lote", "20", "--lote", "lote_22") == 0
    assert {c[3:6] for c in servidor.enviados()} == {"L20", "L22"}


def test_lote_fora_do_indice_nao_envia_nada_de_nenhum(
    tmp_path: Path, servidor: Servidor, no_terminal: Callable[..., int], capsys: Any
) -> None:
    pasta = _lotes(tmp_path / "lotes", _do_lote("20", 5))
    assert no_terminal("--lote", "20", "--lote", "77") == 2
    tela = capsys.readouterr().out
    assert "77" in tela and "Nada foi enviado" in tela
    assert not servidor.comuns and not servidor.lotes and not (pasta / "revisao_api").exists()


@pytest.mark.parametrize(
    "resto", [["--lote", "vinte"], ["--lote", "20", "--limite", "0"], ["--lote", "20x"]]
)
def test_lote_ou_limite_que_nao_serve_e_recusado(
    tmp_path: Path, servidor: Servidor, no_terminal: Callable[..., int], resto: list[str]
) -> None:
    _lotes(tmp_path / "lotes", _do_lote("20", 5))
    with pytest.raises(SystemExit):
        no_terminal(*resto)
    assert not servidor.comuns and not servidor.lotes


@pytest.mark.parametrize(
    ("resto", "limite"),
    [
        (["--lote", "20"], "US$ 6,00"),
        (["--lote", "20", "--lote", "21"], "US$ 12,00"),
        (["--lote", "20", "--lote", "lote_20"], "US$ 6,00"),  # o mesmo lote, uma vez só
        (["--lote", "20", "--lote", "21", "--limite", "10"], "US$ 10,00"),
    ],
)
def test_o_limite_e_por_lote_ou_o_que_foi_pedido(
    tmp_path: Path, no_terminal: Callable[..., int], capsys: Any, resto: list[str], limite: str
) -> None:
    _lotes(tmp_path / "lotes", _do_lote("20", 4) + _do_lote("21", 4))
    assert no_terminal(*resto) == 0
    assert f"Limite: {limite}." in capsys.readouterr().out


def test_onda_aberta_de_outro_lote_e_recolhida_e_nada_dele_e_enviado(
    mesa: Callable[..., Mesa], servidor: Servidor
) -> None:
    m = mesa(_do_lote("20", 10) + _do_lote("21", 6))
    servidor.responder = _com_problemas(lambda i: [_problema(i)])
    original = servidor.dormir

    def parar(_: float) -> None:
        raise KeyboardInterrupt

    servidor.dormir = parar  # type: ignore[method-assign]
    assert m.rodar("20") == 130
    servidor.dormir = original  # type: ignore[method-assign]
    antes = len(servidor.enviados())
    assert m.rodar("21") == 0
    assert all(o.estado == "recolhida" for o in m.ondas())
    assert {c.split("_")[1] for c in servidor.enviados()[antes:]} == {"L21"}
    assert "p1_L20_010" in {g["custom_id"] for g in m.gastos()}
    # A confirmação do lote 20 sai quando ele é pedido.
    assert m.rodar("20") == 0
    assert "p2_L20_010" in servidor.enviados()


def test_onda_de_outro_lote_que_nao_chegou_a_sair_nao_sai(
    mesa: Callable[..., Mesa], servidor: Servidor
) -> None:
    m = mesa(_do_lote("20", 10) + _do_lote("21", 6))

    def cair(_: list[Any]) -> None:
        raise Queda

    servidor.ao_criar = cair
    with pytest.raises(Queda):
        m.rodar("20")
    servidor.ao_criar = lambda _: None
    assert m.rodar("21") == 0
    assert {c[3:6] for c in servidor.enviados()} == {"L21"}
    assert "nao_enviada" in {o.estado for o in m.ondas()}
    assert m.rodar("20") == 0
    assert len(servidor.enviados()) == len(set(servidor.enviados())) == 6 + 7


def test_onda_que_nao_saiu_so_sai_se_couber_no_limite_de_agora(
    mesa: Callable[..., Mesa], servidor: Servidor
) -> None:
    m = mesa(_do_lote("20", 60))

    def cair(_: list[Any]) -> None:
        raise Queda

    servidor.ao_criar = cair
    with pytest.raises(Queda):
        m.rodar("20", limite=20)
    _vigiar(m, 2 * MILHAO)
    assert m.rodar("20", limite=2) == 0
    assert servidor.lotes


def test_o_gasto_dos_outros_lotes_nao_conta_no_limite(
    mesa: Callable[..., Mesa], servidor: Servidor
) -> None:
    m = mesa(_do_lote("19", 200) + _do_lote("20", 10))
    caro = _mensagem({"problemas": []}, saida=9000)
    servidor.responder = lambda *_: ("succeeded", caro)
    assert m.rodar("19", limite=75) == 0
    antigo = sum(g["custo_milionesimos"] for g in m.gastos())
    assert antigo > 6 * MILHAO
    assert m.rodar("20", limite=6) == 0
    lidas = [g for g in m.gastos() if "L20" in g["custom_id"]]
    assert len(lidas) == 10
    # O total do relatório soma tudo; o limite é só dos lotes pedidos.
    total = antigo + sum(g["custo_milionesimos"] for g in lidas)
    assert f"| Total | {dolares(total)} |" in m.relatorio()
    assert f"| Lotes pedidos (20) | {dolares(total - antigo)} de US$ 6,00 |" in m.relatorio()


def test_o_que_o_lote_ja_gastou_conta_no_limite_dele(
    mesa: Callable[..., Mesa], servidor: Servidor
) -> None:
    m = mesa(_do_lote("20", 200))
    servidor.responder = lambda *_: ("succeeded", _mensagem({"problemas": []}, saida=11000))
    assert m.rodar("20", limite=6) == 0
    gasto = sum(g["custo_milionesimos"] for g in m.gastos())
    assert gasto <= 6 * MILHAO * 0.8
    assert m.rodar("20", limite=6) == 0
    assert sum(g["custo_milionesimos"] for g in m.gastos()) == gasto
    assert "não cabe" in m.relatorio()


def test_a_tabela_por_lote_soma_os_antigos_e_aparece_no_terminal(
    mesa: Callable[..., Mesa], servidor: Servidor
) -> None:
    m = mesa(_do_lote("01", 4) + _do_lote("19", 4) + _do_lote("20", 8) + _do_lote("21", 4))
    com = {
        "L01_004": [{}, {}],  # uma petição, dois problemas
        "L19_004": [{}],
        "L20_007": [{}, {"item": "prazo"}],
        "L20_008": [{"gravidade": "media"}],
    }
    servidor.responder = _com_problemas(
        lambda i: [_problema(i, **x) for x in com.get(i, [])],
        lambda i: [
            _resposta(n, gravidade=x.get("gravidade", "grave")) for n, x in enumerate(com[i], 1)
        ],
    )
    assert m.rodar("01", "19") == 0
    antigas = m.tabela("problemas_confirmados.csv")
    assert m.rodar("21") == 0
    m.tela.clear()
    assert m.rodar("20") == 0

    def gasto(*lotes: str) -> str:
        return dolares(
            sum(g["custo_milionesimos"] for g in m.gastos() if g["custom_id"][4:6] in lotes)
        )

    texto = m.relatorio()
    tabela = texto.split("## Por lote\n\n")[1].split("\n\n")[0].splitlines()
    assert tabela == [
        "| Lote | Lidas | Com problema confirmado | Parte das lidas | Problemas graves | Gasto |",
        "|---|---|---|---|---|---|",
        f"| 01 | 4 | 1 | 25,0% | 2 | {gasto('01')} |",
        f"| 19 | 4 | 1 | 25,0% | 1 | {gasto('19')} |",
        f"| 20 | 8 | 2 | 25,0% | 2 | {gasto('20')} |",
        f"| 21 | 4 | 0 | 0,0% | 0 | {gasto('21')} |",
        f"| 1 a 19, somados | 8 | 2 | 25,0% | 3 | {gasto('01', '19')} |",
    ]
    assert texto.index("## Resumo") < texto.index("## Por lote") < texto.index("## Gasto")
    tela = "\n".join(m.tela)
    assert f"Lote 20: 8 lidas, 2 com problema confirmado (25,0%), 2 graves, {gasto('20')}" in tela
    assert "Lotes 1 a 19, somados: 8 lidas, 2 com problema confirmado (25,0%), 3 graves" in tela
    assert "Lote 21" not in tela and "Lote 19" not in tela
    # As linhas antigas das listas não mudam.
    agora = m.tabela("problemas_confirmados.csv")
    assert [x for x in agora if x["lote"] in ("01", "19")] == antigas
    assert len(agora) == len(antigas) + 3


def test_lote_pedido_e_ainda_sem_leitura_aparece_sem_porcentagem(
    mesa: Callable[..., Mesa], servidor: Servidor
) -> None:
    m = mesa([], situacao="conferida")
    _lotes(m.pasta, _do_lote("20", 3), situacao="com_pendencia")
    assert m.rodar("20") == 0
    assert "| 20 | 0 | 0 | — | 0 | US$ 0,00 |" in m.relatorio()
    assert "somados" not in m.relatorio()


def test_o_que_falta_em_lote_que_ninguem_pediu_nao_entra_no_relatorio(
    mesa: Callable[..., Mesa], servidor: Servidor
) -> None:
    m = mesa(_do_lote("19", 4) + _do_lote("20", 4) + _do_lote("21", 4))
    assert m.rodar("19") == 0
    assert m.rodar("20") == 0
    texto = m.relatorio()
    assert "| Lidas na primeira leitura | 8 |" in texto
    assert "| Não lidas | 0 |" in texto
    assert "L21" not in texto
