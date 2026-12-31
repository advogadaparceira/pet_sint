"""Teste de aceite do brief 062, seção 1: o que vai a quem conserta. E os apoios dos outros
testes do conserto: lotes, ficha e lista de problemas de mentira, e a API falsa."""

from __future__ import annotations

import csv
import json
import re
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

import pytest

from conserto import __main__ as comando
from conserto import montar
from conserto.api import ApiDoConserto, Registro
from conserto.formatos import Config, Resultado, ler_config
from testes.apoio_acervo import Lotes, com_lotes
from testes.test_base import Ambiente
from testes.test_revisao_lotes import Resultado as DaApi
from testes.test_revisao_lotes import Servidor, _mensagem

COLUNAS = (
    "id;lote;tipo;item;gravidade;onde;trecho;problema;correcao;porque;precisa_de_norma_nova"
).split(";")
_FONTE = "https://www.planalto.gov.br/x;25/12/2026"
NORMAS = f"""diploma;dispositivo;fonte;data_da_consulta;o_que_diz
CLT;art. 2º;{_FONTE};conceito de empregador, que assume o risco
CLT;art. 462, caput e § 1º;{_FONTE};descontos no salário, dano do empregado
CLT;art. 852-B, I;{_FONTE};rito sumaríssimo, pedido líquido
CPC;art. 300;{_FONTE};tutela de urgência
CPC;art. 323;{_FONTE};prestações que vencem no curso do processo
"""

FATOS = "A empresa descontou R$ 280,00 por mês, por dez meses, e R$ 350,00 pelo uniforme."
DIREITO = "A empresa só desconta o que a lei permite (art. 462 da CLT)."
TABELA = """| Pedido | Valor |
|---|---|
| a) devolver os descontos, dez meses | R$ 2.800,00 |
| b) devolver o desconto do uniforme | R$ 350,00 |
| **Total** | **R$ 3.150,00** |"""
PEDIDO_C = (
    "c) não fazer novos descontos, e devolver os descontos iguais feitos até a decisão "
    "(art. 323 do CPC)."
)
VALOR = "O valor da causa é de R$ 3.150,00 (art. 852-B, I, da CLT)."
FICHA = {
    "situacao_de_fato": "Operadora de caixa sofre descontos de R$ 280,00 por mês.",
    "quando_usar": "Quando há descontos sem autorização.",
    "quando_nao_usar": "Não serve se o contrato prevê o desconto.",
    "fatos_a_substituir": ["Valor e meses do desconto", "Salário"],
    "pedidos": ["Devolução de R$ 3.150,00", "Honorários de 15%"],
    "elementos": ["C11", "C12"],
    "normas": [
        "CLT, art. 2º",
        "CLT, art. 462, caput e § 1º",
        "CLT, art. 852-B, I",
        "CPC, art. 323",
    ],
    "situacao": "conferida",
}
SUMARISSIMO = "Reclamação Trabalhista em Rito Sumaríssimo"

Resposta = dict[str, Any]


def por(lotes: Lotes, id_: str, *trechos: tuple[str, str], tipo: str = "", **ficha: Any) -> Path:
    """Uma petição de lote com a ficha inteira."""
    caminho = lotes.por(id_, *trechos, tipo=tipo or f"Tipo de {id_}", area="Trabalhista")
    lida = json.loads(caminho.with_suffix(".json").read_text("utf-8")) | FICHA | ficha
    caminho.with_suffix(".json").write_text(json.dumps(lida, ensure_ascii=False, indent=2), "utf-8")
    return caminho


def do_caixa(lotes: Lotes, id_: str = "L06_034", **ficha: Any) -> Path:
    """A `L06_034`, reduzida: o pedido, a tabela e o valor da causa dependem um do outro."""
    return por(
        lotes,
        id_,
        ("C11", FATOS),
        ("C12", DIREITO),
        ("C26", TABELA),
        ("C13", PEDIDO_C),
        ("C14", VALOR),
        tipo=SUMARISSIMO,
        **ficha,
    )


def problema(id_: str, trecho: str = VALOR, **mudar: str) -> dict[str, str]:
    return {
        "id": id_,
        "lote": id_[1:3],
        "tipo": SUMARISSIMO,
        "item": "pedidos",
        "gravidade": "grave",
        "onde": "peticao",
        "trecho": trecho,
        "problema": "As parcelas que vencem no processo ficaram sem valor.",
        "correcao": "Inclua a linha c.1 na tabela e corrija o total para R$ 6.510,00.",
        "porque": "12 × R$ 280,00 = R$ 3.360,00.",
        "precisa_de_norma_nova": "não",
        **mudar,
    }


def com_problemas(lotes: Lotes, *linhas: dict[str, str]) -> None:
    caminho = lotes.raiz / montar.PROBLEMAS
    caminho.parent.mkdir(exist_ok=True)
    with caminho.open("w", encoding="utf-8-sig", newline="") as arquivo:
        escritor = csv.DictWriter(arquivo, COLUNAS, delimiter=";")
        escritor.writeheader()
        escritor.writerows(linhas)


def troca(sai: str, entra: str, *problemas: int) -> dict[str, Any]:
    return {"sai": sai, "entra": entra, "problemas": list(problemas or (1,))}


def da_ficha(campo: str, sai: str, entra: str, *problemas: int) -> dict[str, Any]:
    return {"campo": campo, **troca(sai, entra, *problemas)}


def escrita(
    *trocas: dict[str, Any],
    ficha: Sequence[dict[str, Any]] = (),
    respostas: Sequence[str] = ("consertado",),
    falta: str = "",
) -> Resposta:
    return {
        "problemas": [
            {
                "numero": n,
                "resposta": r,
                "porque": f"SEGREDO DE QUEM ESCREVEU {n}.",
                "norma_que_falta": falta if r == "precisa_de_norma" else "",
            }
            for n, r in enumerate(respostas, 1)
        ],
        "trocas": list(trocas),
        "trocas_da_ficha": list(ficha),
    }


# O conserto inteiro da `L06_034`: tabela, pedido, valor da causa e ficha.
LINHA_B = "| b) devolver o desconto do uniforme | R$ 350,00 |"
CONSERTO = escrita(
    troca(LINHA_B, f"{LINHA_B}\n| c.1) doze parcelas de R$ 280,00 | R$ 3.360,00 |"),
    troca("**R$ 3.150,00**", "**R$ 6.510,00**"),
    troca("O valor da causa é de R$ 3.150,00", "O valor da causa é de R$ 6.510,00"),
    ficha=[da_ficha("pedidos", "Devolução de R$ 3.150,00", "Devolução de R$ 6.510,00")],
)


def bloco(texto: str, titulo: str) -> str:
    achado = re.search(rf"^{titulo}:\n<<<MATERIAL [^\n]*\n(.*?)\n<<<FIM", texto, re.M | re.S)
    return achado[1] if achado else ""


class IaFalsa:
    """Quem escreve e quem confere. Cada petição tem a sua fila; a última resposta se repete."""

    def __init__(self) -> None:
        self.escritas: dict[str, list[Any]] = {}
        self.conferencias: dict[str, list[Any]] = {}
        self.pedidos: list[tuple[str, str, str]] = []  # (tarefa, petição, texto)
        self.ao_receber: Callable[[str, str], None] = lambda tarefa, id_: None
        self.saida = 2000

    def __call__(self, custom_id: str, parametros: dict[str, Any]) -> DaApi:
        texto = parametros["messages"][0]["content"][1]["text"]
        id_ = re.findall(r"^# Petição (\S+)$", texto, re.M)[0]
        tarefa = "conferir" if "\nTrocas feitas:\n" in texto else "escrever"
        self.pedidos.append((tarefa, id_, texto))
        self.ao_receber(tarefa, id_)
        fila = (self.escritas if tarefa == "escrever" else self.conferencias).get(id_, [])
        if fila:
            corpo = fila.pop(0) if len(fila) > 1 else fila[0]
        else:
            corpo = self.sem_mudar(texto) if tarefa == "escrever" else self.aceita(texto)
        return "succeeded", _mensagem(corpo, 9000, self.saida)

    @staticmethod
    def sem_mudar(texto: str) -> Resposta:
        quantos = len(re.findall(r"^### Problema \d+", texto, re.M))
        return escrita(respostas=["nao_procede"] * quantos)

    @staticmethod
    def aceita(texto: str, **mudar: Any) -> Resposta:
        problemas = [
            int(n)
            for n, situacao in re.findall(
                r"^### Problema (\d+) .*?^Situação: ([^\n]+)",
                bloco(texto, "Problemas"),
                re.M | re.S,
            )
            if "à espera" not in situacao
        ]
        normas = re.findall(r"^(\d+)\. ", bloco(texto, "Normas acrescentadas"), re.M)
        return {
            "problemas": [{"numero": n, "resolvido": True, "porque": "Lido."} for n in problemas],
            "normas": [{"numero": int(n), "sustenta": True, "porque": "Lida."} for n in normas],
            "contas": {"fecham": True, "porque": "Refeitas."},
            "datas": {"fecham": True, "porque": "Refeitas."},
            "defeitos_novos": [],
        } | mudar

    def de(self, tarefa: str, id_: str = "") -> list[str]:
        return [t for x, i, t in self.pedidos if x == tarefa and id_ in ("", i)]


class Oficina:
    def __init__(self, amb: Ambiente, lotes: Lotes) -> None:
        self.amb, self.lotes = amb, lotes
        (lotes.raiz / "normas_conferidas.csv").write_text(NORMAS, "utf-8-sig")
        self.servidor, self.ia = Servidor(), IaFalsa()
        self.servidor.responder = self.ia
        self.config: Config = ler_config()
        self.tela: list[str] = []
        self.perguntas: list[str] = []
        self.resposta = "s"

    @property
    def saida(self) -> Path:
        return self.amb.raiz / "saida" / "conserto"

    def rodar(self, nome: str, com_api: bool = True) -> int:
        def perguntar(texto: str) -> str:
            self.perguntas.append(texto)
            return self.resposta

        return comando.executar(
            [nome],
            servicos=self.amb.servicos,
            config=self.config,
            api=ApiDoConserto(self.servidor) if com_api else None,
            relogio=self.servidor.relogio,
            dormir=self.servidor.dormir,
            mostrar=self.tela.append,
            perguntar=perguntar,
        )

    def mesa(self) -> comando.Bancada:
        return comando.Bancada(self.amb.servicos, self.config)

    def resultados(self) -> dict[str, Resultado]:
        """O último de cada petição."""
        return {r.peticao: r for r in Registro(self.amb.raiz).resultados()}

    def gasto(self) -> int:
        return sum(g.custo_milionesimos for g in Registro(self.amb.raiz).pagos())


@pytest.fixture
def amb(tmp_path: Path) -> Ambiente:
    return Ambiente(tmp_path)


@pytest.fixture
def oficina(amb: Ambiente) -> Oficina:
    return Oficina(amb, com_lotes(amb))


# 1 ------------------------------------------------------------------------------------------


def test_os_alarmes_falsos_nao_vao_e_a_peticao_vai_num_pedido_so(oficina: Oficina) -> None:
    do_caixa(oficina.lotes)
    falsos = ["L10_051_v2", "L10_054", "L10_055", "L06_049"]
    assert oficina.config.alarmes_falsos == falsos
    for id_ in falsos:
        por(oficina.lotes, id_, ("C11", FATOS))
    com_problemas(
        oficina.lotes,
        problema("L06_034"),
        problema("L06_034", DIREITO, problema="Outro.", gravidade="leve"),
        problema("L06_034", FATOS, problema="Mais um.", onde="ficha", gravidade="média"),
        *(problema(id_, FATOS) for id_ in falsos),
    )
    assert oficina.rodar("tudo") == 0
    [pedido] = oficina.ia.de("escrever")
    assert re.findall(r"^### Problema (\d+) \((.+)\)$", pedido, re.M) == [
        ("1", "na petição"),
        ("2", "na petição"),
        ("3", "na ficha"),
    ]
    assert {i for _, i, _ in oficina.ia.pedidos} == {"L06_034"}


def test_o_que_vai_a_quem_escreve(oficina: Oficina) -> None:
    do_caixa(oficina.lotes)
    com_problemas(oficina.lotes, problema("L06_034", correcao="Citar o art. 300 do CPC."))
    oficina.rodar("tudo")
    [pedido] = oficina.ia.de("escrever")
    assert VALOR in bloco(pedido, "Texto") and "<!-- elemento: C14 -->" in bloco(pedido, "Texto")
    assert json.loads(bloco(pedido, "Ficha"))["pedidos"] == FICHA["pedidos"]
    for parte in ("Trecho apontado: ", "Problema: ", "Correção proposta: ", "Por quê: 12 ×"):
        assert parte in bloco(pedido, "Problemas")
    permitidas = bloco(pedido, "Normas permitidas")
    assert "- CPC, art. 323: prestações que vencem no curso do processo" in permitidas
    assert "- CPC, art. 300: tutela de urgência" in permitidas  # a que a correção cita


def test_a_norma_que_a_correcao_cita_e_nao_foi_conferida_nao_vai(oficina: Oficina) -> None:
    do_caixa(oficina.lotes)
    com_problemas(oficina.lotes, problema("L06_034", correcao="Citar o art. 301 do CPC."))
    oficina.rodar("tudo")
    [pedido] = oficina.ia.de("escrever")
    assert "301" not in bloco(pedido, "Normas permitidas")


def test_o_pedido_usa_o_modelo_o_esforco_e_o_formato_do_config(oficina: Oficina) -> None:
    do_caixa(oficina.lotes)
    com_problemas(oficina.lotes, problema("L06_034"))
    oficina.ia.escritas["L06_034"] = [CONSERTO]
    oficina.rodar("tudo")
    modelos = oficina.amb.servicos.config.geral.modelos
    pedidos = [p["params"] for lote in oficina.servidor.lotes.values() for p in lote.pedidos]
    assert [p["model"] for p in pedidos] == [modelos.sonnet.id, modelos.opus.id]
    for p in pedidos:
        assert p["output_config"]["effort"] == "medium"
        assert p["output_config"]["format"]["type"] == "json_schema"
        assert set(p) == {"model", "max_tokens", "messages", "output_config"}


def test_as_do_teste_tem_conta_pedido_e_tipos_diferentes(oficina: Oficina) -> None:
    itens = ["fundamento"] * 14 + ["pedidos"] * 3 + ["contas_e_datas"] * 3
    linhas = []
    for n, item in enumerate(itens, 1):
        id_ = f"L01_{n:02d}"
        por(oficina.lotes, id_, ("C11", FATOS))
        tipo = f"Tipo {n % 12}"
        linhas.append(problema(id_, FATOS, item=item, tipo=tipo))
    linhas.append(problema("L01_99", FATOS, gravidade="leve"))
    com_problemas(oficina.lotes, *linhas)
    lidos = montar.ler_problemas(oficina.amb.servicos, oficina.config)
    escolhidas = comando.escolher(lidos, oficina.config)
    assert len(escolhidas) == 10 and "L01_99" not in escolhidas
    de = {id_: lidos[id_][0] for id_ in escolhidas}
    assert len({x.tipo for x in de.values()}) == 10
    assert sum(x.item == "contas_e_datas" for x in de.values()) >= 2
    assert sum(x.item == "pedidos" for x in de.values()) >= 2
    assert escolhidas == comando.escolher(lidos, oficina.config)
