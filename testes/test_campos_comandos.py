"""Teste de aceite do brief 060: os três comandos, com a API falsa e pasta temporária."""

from __future__ import annotations

import datetime
import json
import re
import shutil
from collections import Counter
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

import campos
from campos import __main__ as comando
from campos import api
from campos.api import ApiDosCampos, Montador, Registro
from campos.candidatos import Buscador
from campos.formatos import (
    Candidato,
    Config,
    ItemDoPedido,
    Mapa,
    NomeDoModelo,
    SemMapa,
    ler_config,
)
from fabrica import acervo
from testes.apoio_acervo import Lotes, com_lotes, impressoes
from testes.test_base import Ambiente
from testes.test_revisao_lotes import Queda, Resultado, Servidor, _mensagem, _sem_credito, _sem_rede

MILHAO = 1_000_000
RESUMO = {
    "problema": "Pessoa foi cobrada pelo que não devia e quer parar de pagar.",
    "resumo": "Pessoa foi cobrada pelo que não devia. Quer que a cobrança pare.",
    "momento": "ainda não há processo",
    "provas": ["contrato"],
}
_PETICAO = re.compile(r"^# Petição (\S+)$", re.M)
_NUMERO = re.compile(
    r"^(\d+) = (.+?) \(((?:valor em reais|percentual|data|ano|quantidade)[^;)]*)[;)]", re.M
)

Editar = Callable[[str, dict[str, Any], str], dict[str, Any] | None]


def _bloco(texto: str, titulo: str) -> str:
    achado = re.search(rf"^{titulo}:\n<<<MATERIAL [^\n]*\n(.*?)\n<<<FIM", texto, re.M | re.S)
    return achado[1] if achado else ""


class IaFalsa:
    """Cada número vira um campo só dele; `editar` estraga a resposta de uma petição."""

    def __init__(self) -> None:
        self.editar: Editar = lambda id_, resposta, texto: resposta
        self.papeis: dict[str, str] = {}
        self.pedidos: list[tuple[str, list[str]]] = []  # (o que pede, petições ou nomes)
        self.textos: list[str] = []
        self.modelos: list[str] = []  # o de cada pedido, na ordem de `pedidos`
        self.estraga: dict[str, set[str]] = {}  # modelo → petições ou nomes que ele erra
        self.saida = 2000

    def __call__(self, custom_id: str, parametros: dict[str, Any]) -> Resultado:
        textos = [b["text"] for b in parametros["messages"][0]["content"]]
        self.textos.append("\n".join(textos))
        modelo = "haiku" if "haiku" in parametros["model"] else "sonnet"
        self.modelos.append(modelo)
        estraga = self.estraga.get(modelo, set())
        peticoes = [(m[1], t) for t in textos if (m := _PETICAO.search(t))]
        if not peticoes:
            nomes = re.findall(r"^\d+ = (\[.+\])$", "\n".join(textos), re.M)
            self.pedidos.append(("nomes", nomes))
            itens = [
                {
                    "numero": n,
                    "dado": "nome",
                    "papel": "Não!" if x in estraga else self.papeis.get(x, "juizo"),
                    "ordem": 1,
                }
                for n, x in enumerate(nomes, 1)
            ]
            return "succeeded", _mensagem({"campos": itens}, 1000, self.saida)
        self.pedidos.append(("peticoes", [id_ for id_, _ in peticoes]))
        respostas = [
            feita
            for id_, t in peticoes
            if (feita := self.editar(id_, self._uma(id_, t), t)) is not None
            and (id_ not in estraga or not feita.update(problema=f"[ERRO DO {modelo}]"))
        ]
        return "succeeded", _mensagem({"peticoes": respostas}, 9000, self.saida)

    @staticmethod
    def _uma(id_: str, texto: str) -> dict[str, Any]:
        numeros = _NUMERO.findall(_bloco(texto, "Números"))
        dependem = re.findall(r"^\[.+\]$", _bloco(texto, "Campos que dependem"), re.M)
        return {
            "id": id_,
            "campos": [
                {
                    "nome": f"[DADO {n}{' POR EXTENSO' if 'extenso' in tipo else ''}]",
                    "ocorrencias": [int(n)],
                    "conta": "",
                }
                for n, _, tipo in numeros
            ],
            "ficam": [],
            "papeis": [{"campo": c, "papel": "polo_ativo", "ordem": 1} for c in dependem],
            **RESUMO,
        }


class Mesa:
    def __init__(self, amb: Ambiente, lotes: Lotes) -> None:
        self.amb, self.lotes = amb, lotes
        self.servidor, self.ia = Servidor(), IaFalsa()
        self.servidor.responder = self.ia
        self.config: Config = ler_config()
        self.tela: list[str] = []
        self.perguntas: list[str] = []
        self.resposta = "s"

    @property
    def saida(self) -> Path:
        return self.amb.raiz / "saida" / "campos"

    def rodar(self, *argumentos: str, com_api: bool = True) -> int:
        def perguntar(texto: str) -> str:
            self.perguntas.append(texto)
            return self.resposta

        return comando.executar(
            list(argumentos),
            servicos=self.amb.servicos,
            config=self.config,
            api=ApiDosCampos(self.servidor) if com_api else None,
            relogio=self.servidor.relogio,
            dormir=self.servidor.dormir,
            mostrar=self.tela.append,
            perguntar=perguntar,
        )

    def tudo(self, modelo: str = "haiku") -> int:
        return self.rodar("tudo", "--modelo", modelo)

    def com_reserva(self) -> int:
        return self.rodar("tudo", "--modelo", "haiku", "--reserva", "sonnet")

    def do_modelo(self, modelo: str, o_que: str = "peticoes") -> list[list[str]]:
        """O que foi pedido a um modelo, pedido por pedido."""
        feitos = zip(self.ia.modelos, self.ia.pedidos, strict=True)
        return [sorted(ids) for m, (x, ids) in feitos if (m, x) == (modelo, o_que)]

    def mapas(self) -> list[Mapa]:
        return Registro(self.amb.raiz).mapas()

    def relatorio(self) -> str:
        return (self.saida / "relatorio.md").read_text("utf-8")

    def gasto(self) -> int:
        return sum(g.custo_milionesimos for g in Registro(self.amb.raiz).gastos())

    def peticoes_pedidas(self) -> list[list[str]]:
        return [ids for o_que, ids in self.ia.pedidos if o_que == "peticoes"]


@pytest.fixture
def amb(tmp_path: Path) -> Ambiente:
    return Ambiente(tmp_path)


@pytest.fixture
def mesa(amb: Ambiente) -> Mesa:
    return Mesa(amb, com_lotes(amb))


def _tres(mesa: Mesa) -> None:
    """O número 1 de cada petição é o do título, "Bloco 1" (brief 061: vai todo algarismo)."""
    mesa.lotes.por("L01_01", ("C11", "Deve R$ 500,00 em 5 (cinco) parcelas a [NOME DO AUTOR]."))
    mesa.lotes.por("L01_02", ("C11", "Pagou R$ 80,00 em 12/05/2024."))
    mesa.lotes.por("L01_03", ("C11", "Não há número aqui, [NOME DO REQUERIDO]."))


# o caminho inteiro --------------------------------------------------------------------------


def test_tudo_grava_o_mapa_e_quem_consome_le(mesa: Mesa, amb: Ambiente) -> None:
    _tres(mesa)
    mesa.ia.papeis = {"[NOME DO REQUERIDO]": "depende"}
    antes = campos.mapa_atual("L01_01", amb.servicos)
    assert isinstance(antes, SemMapa) and "L01_01" in antes.motivo
    assert mesa.tudo() == 0
    assert {m.id for m in mesa.mapas()} == {"L01_01", "L01_02", "L01_03"}
    lido = campos.mapa_atual("L01_01", amb.servicos)
    assert isinstance(lido, Mapa) and lido.modelo == "haiku"
    assert lido.resumo.problema == RESUMO["problema"]
    texto = campos.texto_para_o_agente("L01_01", amb.servicos)
    assert isinstance(texto, str)
    assert "Deve [DADO 2] em [DADO 3] ([DADO 4 POR EXTENSO]) parcelas a [NOME DO AUTOR]." in texto
    assert "<!-- elemento" not in texto
    # O papel que depende da petição vem no pedido dela.
    [requerido] = [m for m in mesa.mapas() if m.id == "L01_03"]
    assert [(p.campo, p.papel) for p in requerido.papeis] == [("[NOME DO REQUERIDO]", "polo_ativo")]
    equivalencias = {e.campo: e.papel for e in Registro(amb.raiz).equivalencias()}
    assert equivalencias["[NOME DO REQUERIDO]"] == "depende"
    assert equivalencias["[NOME DO AUTOR]"] == "juizo"
    assert "3 de 3" in mesa.relatorio()


def test_a_ficha_o_texto_e_os_numeros_vao_no_pedido(mesa: Mesa) -> None:
    _tres(mesa)
    mesa.tudo()
    [pedido] = [t for t in mesa.ia.textos if "# Petição L01_01" in t]
    assert "Situação inventada." in _bloco(pedido, "Ficha")
    assert "Deve R$ 500,00⟨2⟩ em 5⟨3⟩ (cinco⟨4⟩) parcelas" in _bloco(pedido, "Texto")
    assert "2 = R$ 500,00 (valor em reais)" in _bloco(pedido, "Números")
    assert "4 = cinco (quantidade, por extenso)" in _bloco(pedido, "Números")


def test_dez_por_pedido_e_nada_pago_de_novo(mesa: Mesa) -> None:
    for n in range(1, 24):
        mesa.lotes.por(f"L01_{n:02d}", ("C11", f"Deve R$ {n},00."))
    assert mesa.tudo("sonnet") == 0
    assert [len(ids) for ids in mesa.peticoes_pedidas()] in ([10, 10, 3], [3, 10, 10])
    enviados, gasto = len(mesa.servidor.enviados()), mesa.gasto()
    assert mesa.tudo() == 0 and mesa.tudo("sonnet") == 0 and mesa.com_reserva() == 0
    assert len(mesa.servidor.enviados()) == enviados and mesa.gasto() == gasto
    assert len(mesa.perguntas) == 1  # sem nada a pagar, nada a perguntar


def test_o_pedido_usa_o_modelo_e_o_formato(mesa: Mesa) -> None:
    _tres(mesa)
    mesa.tudo("sonnet")
    modelos = mesa.amb.servicos.config.geral.modelos
    for lote in mesa.servidor.lotes.values():
        for p in lote.pedidos:
            parametros = p["params"]
            assert parametros["model"] == modelos.sonnet.id
            assert parametros["output_config"]["format"]["type"] == "json_schema"
            assert set(parametros) == {"model", "max_tokens", "messages", "output_config"}


# 5 ------------------------------------------------------------------------------------------


def test_um_reenvio_so_da_peticao_e_depois_pendente(mesa: Mesa) -> None:
    """Com o Haiku, uma petição por pedido (brief 064): os três primeiros são os novos."""
    _tres(mesa)

    def editar(id_: str, resposta: dict[str, Any], texto: str) -> dict[str, Any]:
        if id_ == "L01_01" or (id_ == "L01_02" and "Por que voltou:" not in texto):
            resposta["campos"] = resposta["campos"][1:]
        return resposta

    mesa.ia.editar = editar
    assert mesa.tudo() == 0
    assert sorted(mesa.peticoes_pedidas()[3:]) == [["L01_01"], ["L01_02"]]
    reenvio = next(t for t in mesa.ia.textos if "Por que voltou:" in t and "L01_01" in t)
    assert "1" in _bloco(reenvio, "Por que voltou")
    assert {m.id for m in mesa.mapas()} == {"L01_02", "L01_03"}
    assert "L01_01" in mesa.relatorio().partition("## Pendentes")[2]
    quantos = len(mesa.servidor.enviados())
    assert mesa.tudo() == 0 and len(mesa.servidor.enviados()) == quantos
    sem = campos.mapa_atual("L01_01", mesa.amb.servicos)
    assert isinstance(sem, SemMapa) and "pendente" in sem.motivo


@pytest.mark.parametrize("como", ["faltou", "repetiu", "cortou", "outro formato"])
def test_resposta_sem_a_peticao_volta_uma_vez(mesa: Mesa, como: str) -> None:
    _tres(mesa)
    normal, feitos = mesa.ia, []

    def responder(custom_id: str, parametros: dict[str, Any]) -> Resultado:
        tipo, mensagem = normal(custom_id, parametros)
        corpo = json.loads(mensagem["content"][1]["text"])
        if "peticoes" in corpo and not feitos:
            feitos.append(custom_id)
            if como == "faltou":
                corpo["peticoes"] = corpo["peticoes"][:2]
            elif como == "repetiu":
                corpo["peticoes"].append(corpo["peticoes"][2])
            elif como == "outro formato":
                corpo = {"nada": 1}
            return tipo, _mensagem(corpo, parada="max_tokens" if como == "cortou" else "end_turn")
        return tipo, mensagem

    mesa.servidor.responder = responder
    assert mesa.tudo("sonnet") == 0
    assert len(mesa.mapas()) == 3
    todas = [["L01_01"], ["L01_02"], ["L01_03"]]
    voltaram = [["L01_03"]] if como in ("faltou", "repetiu") else todas
    assert sorted(mesa.peticoes_pedidas()[1:]) == voltaram


# 6 ------------------------------------------------------------------------------------------


def test_conta_que_nao_fecha_aparece_no_relatorio(mesa: Mesa) -> None:
    mesa.lotes.por("L01_01", ("C11", "Foram 3 parcelas de R$ 10,00: R$ 40,00."))

    def editar(id_: str, resposta: dict[str, Any], texto: str) -> dict[str, Any]:
        resposta["campos"][2]["conta"] = "[DADO 1] × [DADO 2]"
        return resposta

    mesa.ia.editar = editar
    mesa.tudo()
    lista = mesa.relatorio().partition("## Contas que não fecham")[2]
    assert "L01_01" in lista and "[DADO 1] × [DADO 2]" in lista
    assert len(mesa.peticoes_pedidas()) == 1


# 10 e 11 ------------------------------------------------------------------------------------


def _corrigir(mesa: Mesa, id_: str, novo: str) -> None:
    banco = acervo.ler(mesa.amb.servicos)
    p = banco.peticoes[id_]
    banco.trocar(p, p.trechos[0], novo, "K0001", "resposta")


def test_peticao_corrigida(mesa: Mesa, amb: Ambiente) -> None:
    _tres(mesa)
    mesa.lotes.por("L01_04", ("C11", "Deve R$ 7,00. Nada mais disse."))
    mesa.tudo()
    enviados = len(mesa.servidor.enviados())
    _corrigir(mesa, "L01_04", "Antes de tudo, é preciso dizer. Deve R$ 7,00. Nada mais disse.")
    # Quem consome já recebe as posições novas, mesmo antes do comando, e nada é gravado.
    texto = campos.texto_para_o_agente("L01_04", amb.servicos)
    assert isinstance(texto, str) and "Deve [DADO 2]. Nada" in texto
    assert len(mesa.mapas()) == 4
    assert mesa.tudo() == 0
    assert len(mesa.servidor.enviados()) == enviados and len(mesa.perguntas) == 1
    assert [(m.id, m.versao, m.origem) for m in mesa.mapas()][-1] == ("L01_04", 2, "posicoes")
    _corrigir(mesa, "L01_04", "Deve R$ 9,00.")
    assert isinstance(campos.mapa_atual("L01_04", amb.servicos), SemMapa)
    mesa.tudo()
    assert mesa.peticoes_pedidas()[-1] == ["L01_04"]


def test_mapa_de_versao_antiga_da_regra_volta_para_a_fila(
    mesa: Mesa, amb: Ambiente, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Brief 061: a mesma petição, com outra regra dos candidatos, precisa de mapa novo."""
    _tres(mesa)
    mesa.tudo()
    assert {m.regra for m in mesa.mapas()} == {Buscador.regra}
    enviados = len(mesa.peticoes_pedidas())
    monkeypatch.setattr(Buscador, "regra", Buscador.regra + 1)
    velho = campos.mapa_atual("L01_01", amb.servicos)
    assert isinstance(velho, SemMapa) and "novo" in velho.motivo
    assert mesa.tudo() == 0
    # Vai como nova, e não como reenvio.
    assert sorted(mesa.peticoes_pedidas()[enviados:]) == [["L01_01"], ["L01_02"], ["L01_03"]]
    assert isinstance(campos.mapa_atual("L01_01", amb.servicos), Mapa)
    assert len(mesa.mapas()) == 6
    mesa.tudo()
    assert len(mesa.peticoes_pedidas()) == enviados + 3


def test_nome_conhecido_nao_e_perguntado_de_novo(mesa: Mesa) -> None:
    _tres(mesa)
    mesa.tudo()
    mesa.lotes.por("L01_04", ("C11", "[NOME DO AUTOR] e [NOME DO PERITO]."))
    mesa.tudo()
    assert [nomes for o_que, nomes in mesa.ia.pedidos if o_que == "nomes"][1:] == [
        ["[NOME DO PERITO]"]
    ]


def test_nome_sem_resposta_boa_volta_uma_vez(mesa: Mesa) -> None:
    _tres(mesa)
    mesa.ia.papeis = {"[NOME DO AUTOR]": "Polo Ativo!"}
    mesa.tudo()
    pedidos = [nomes for o_que, nomes in mesa.ia.pedidos if o_que == "nomes"]
    assert pedidos[1:] == [["[NOME DO AUTOR]"]]
    assert "[NOME DO AUTOR]" in mesa.relatorio().partition("## Pendentes")[2]


# 12, o dinheiro e a queda -------------------------------------------------------------------


def _muitas(mesa: Mesa, quantas: int = 30) -> None:
    for n in range(1, quantas + 1):
        mesa.lotes.por(f"L01_{n:02d}", ("C11", f"Deve R$ {n},00."))


def test_o_limite_para_antes_do_pedido_que_o_passaria(mesa: Mesa) -> None:
    _muitas(mesa)
    mesa.ia.saida = 20_000
    mesa.config = mesa.config.model_copy(update={"limite_total_dolares": 0.012})
    assert mesa.tudo("haiku") == 0
    assert 0 < mesa.gasto() <= 0.012 * MILHAO
    assert 0 < len(mesa.mapas()) < 30
    assert any("limite" in linha and "faltam" in linha for linha in mesa.tela)
    assert "faltam" in mesa.relatorio()


@pytest.mark.parametrize("quando", ["antes", "depois", "no recolhimento"])
def test_queda_e_volta_nao_pagam_duas_vezes(mesa: Mesa, quando: str) -> None:
    _muitas(mesa)
    mesa.config = mesa.config.model_copy(
        update={"pedidos_por_onda": 1 if quando != "no recolhimento" else 3}
    )
    cair = [True]

    def cai(_: Any) -> None:
        if cair and len(mesa.servidor.lotes) >= (2 if quando == "depois" else 1):
            cair.clear()
            raise Queda

    if quando == "antes":
        mesa.servidor.ao_criar = cai
    elif quando == "depois":
        mesa.servidor.depois_de_criar = cai
    else:
        mesa.servidor.no_recolhimento = lambda n: cai(None) if n == 1 else None  # a segunda
    with pytest.raises(Queda):
        mesa.tudo()
    assert mesa.tudo() == 0
    assert len(mesa.mapas()) == 30 and len({m.id for m in mesa.mapas()}) == 30
    pedidas = [
        id_
        for lote in mesa.servidor.lotes.values()
        for p in lote.pedidos
        for b in p["params"]["messages"][0]["content"]
        for id_ in _PETICAO.findall(b["text"])
    ]
    assert sorted(pedidas) == sorted({m.id for m in mesa.mapas()})
    gastos = Registro(mesa.amb.raiz).gastos()
    assert len({g.custom_id for g in gastos}) == len(gastos) == len(mesa.servidor.enviados())


def test_dois_terminais_ao_mesmo_tempo(mesa: Mesa) -> None:
    _tres(mesa)
    with Registro(mesa.amb.raiz).trava():
        assert mesa.tudo() == 1
    assert mesa.servidor.lotes == {} and "outro terminal" in mesa.tela[-1]


def test_sem_credito_e_sem_rede(mesa: Mesa) -> None:
    _tres(mesa)

    def sem_credito(_: Any) -> None:
        raise _sem_credito()

    mesa.servidor.ao_criar = sem_credito
    assert mesa.tudo() == 1
    assert "crédito" in " ".join(mesa.tela)
    falhas = [1]

    def sem_rede(_: Any) -> None:
        if falhas:
            falhas.pop()
            raise _sem_rede()

    mesa.servidor.ao_criar = sem_rede
    assert mesa.tudo() == 0
    assert len(mesa.mapas()) == 3


def test_formato_recusado_pela_api_para_e_nao_vira_pendencia(mesa: Mesa) -> None:
    _tres(mesa)
    mesa.servidor.responder = lambda *_: ("errored", ("invalid_request_error", "schema"))
    assert mesa.tudo() == 1
    assert mesa.gasto() == 0
    mesa.servidor.responder = mesa.ia
    assert mesa.tudo() == 0 and len(mesa.mapas()) == 3


# Brief 064: o pedido por modelo e a reserva --------------------------------------------------


def _itens(quantos: int, numeros: int) -> list[ItemDoPedido]:
    um = Candidato(
        numero=1, inicio=0, fim=1, texto="1", tipo="quantidade", valor="1", extenso=False
    )
    return [ItemDoPedido(id=f"P{n}", candidatos=[um] * numeros) for n in range(quantos)]


@pytest.mark.parametrize(
    ("modelo", "peticoes", "numeros", "teto"),
    [
        ("haiku", 1, 10, 24_000 + 1500 + 4000),
        ("haiku", 1, 200, 64_000),
        ("sonnet", 10, 3, 6000 + 15_000 + 3000),
        ("sonnet", 10, 500, 64_000),
    ],
)
def test_o_teto_e_o_custo_sao_os_do_modelo(
    mesa: Mesa, modelo: NomeDoModelo, peticoes: int, numeros: int, teto: int
) -> None:
    """Aceite 3."""
    montador = Montador(mesa.config, mesa.amb.servicos.config.geral.modelos)
    itens = _itens(peticoes, numeros)
    pedido = montador.pedido("mapas", modelo, itens, ["x"])
    assert pedido.parametros["max_tokens"] == teto
    entrada = montador.entrada_maxima("mapas", ["x"])
    assert pedido.pior_caso == montador.custo(modelo, entrada, teto)
    nomes = montador.pedido("equivalencias", modelo, _itens(7, 0), ["x"])
    assert nomes.parametros["max_tokens"] == (24_000 if modelo == "haiku" else 6000) + 700
    # O provável: no Haiku, 4.000 por pedido e 120 por número; no Sonnet, como antes.
    ao_todo = peticoes * numeros
    saida = 4000 + 120 * ao_todo if modelo == "haiku" else 2000 + 600 * peticoes + 40 * ao_todo
    so_a_entrada = montador.provavel("mapas", modelo, [], ["x"])
    sem_itens = 4000 if modelo == "haiku" else 2000
    diferenca = montador.provavel("mapas", modelo, itens, ["x"]) - so_a_entrada
    assert abs(diferenca - montador.custo(modelo, 0, saida - sem_itens)) <= 1


def test_uma_peticao_por_pedido_no_haiku_e_dez_no_sonnet(mesa: Mesa) -> None:
    """Aceite 3, no envio."""
    _muitas(mesa, 12)
    mesa.resposta = "n"
    mesa.tudo("haiku")
    mesa.resposta = "s"
    mesa.ia.estraga = {"haiku": {f"L01_{n:02d}" for n in range(1, 13)}}
    assert mesa.com_reserva() == 0
    assert {len(ids) for ids in mesa.do_modelo("haiku")} == {1}
    assert sorted(len(ids) for ids in mesa.do_modelo("sonnet")) == [2, 10]
    esforcos = {
        (p["params"]["model"], p["params"]["output_config"]["effort"])
        for lote in mesa.servidor.lotes.values()
        for p in lote.pedidos
    }
    modelos = mesa.amb.servicos.config.geral.modelos
    assert esforcos == {(modelos.haiku.id, "medium"), (modelos.sonnet.id, "low")}


def test_a_reserva_recebe_so_o_que_o_haiku_nao_resolveu(mesa: Mesa) -> None:
    """Aceite 5."""
    _tres(mesa)
    mesa.ia.estraga = {"haiku": {"L01_01", "L01_02"}, "sonnet": {"L01_02"}}
    assert mesa.com_reserva() == 0
    assert sorted(mesa.do_modelo("haiku")) == [
        *(["L01_01"], ["L01_01"], ["L01_02"], ["L01_02"], ["L01_03"])
    ]
    assert mesa.do_modelo("sonnet") == [["L01_01", "L01_02"], ["L01_02"]]
    # O primeiro pedido à reserva é limpo; só o reenvio leva o motivo, e o dela.
    da_reserva = [t for m, t in zip(mesa.ia.modelos, mesa.ia.textos, strict=True) if m == "sonnet"]
    assert ["Por que voltou:" in t for t in da_reserva] == [False, True]
    assert {m.id: m.modelo for m in mesa.mapas()} == {"L01_01": "sonnet", "L01_03": "haiku"}
    assert "L01_02" in mesa.relatorio().partition("## Pendentes")[2]
    sem = campos.mapa_atual("L01_02", mesa.amb.servicos)
    assert isinstance(sem, SemMapa) and "pendente" in sem.motivo and "colchetes" in sem.motivo
    assert len(mesa.perguntas) == 1
    # De novo, nada a enviar.
    enviados = len(mesa.servidor.enviados())
    assert mesa.com_reserva() == 0
    assert len(mesa.servidor.enviados()) == enviados and len(mesa.perguntas) == 1


def test_nome_de_campo_tambem_vai_a_reserva_antes_das_peticoes(mesa: Mesa) -> None:
    _tres(mesa)
    mesa.ia.papeis = {"[NOME DO REQUERIDO]": "depende"}
    mesa.ia.estraga = {"haiku": {"[NOME DO REQUERIDO]"}}
    assert mesa.com_reserva() == 0
    assert mesa.do_modelo("sonnet", "nomes") == [["[NOME DO REQUERIDO]"]]
    assert mesa.do_modelo("sonnet") == []
    # A petição já sai sabendo que o papel depende dela.
    [requerido] = [m for m in mesa.mapas() if m.id == "L01_03"]
    assert [p.campo for p in requerido.papeis] == ["[NOME DO REQUERIDO]"]


def test_uma_pergunta_so_com_o_custo_da_reserva(mesa: Mesa) -> None:
    _tres(mesa)
    mesa.resposta = "n"
    assert mesa.com_reserva() == 0
    tela = "\n".join(mesa.tela)
    assert "provável" in tela and "máximo" in tela
    assert "sobrar do limite" in tela and "por petição no sonnet" in tela
    assert mesa.perguntas == ["Seguir? (s/n) "] and mesa.servidor.lotes == {}


def test_o_relatorio_diz_o_que_cada_modelo_resolveu_e_quanto_custou(mesa: Mesa) -> None:
    _tres(mesa)
    mesa.rodar("amostra", "--modelo", "haiku")
    mesa.ia.estraga = {"haiku": {"L01_01"}}
    assert mesa.com_reserva() == 0
    gastos = [g for g in Registro(mesa.amb.raiz).gastos() if g.tarefa != "amostra"]
    for modelo, quantas in (("haiku", 2), ("sonnet", 1)):
        custo = comando.dolares(sum(g.custo_milionesimos for g in gastos if g.modelo == modelo))
        [linha] = [x for x in mesa.relatorio().splitlines() if x.startswith(f"- Pelo {modelo}:")]
        assert f"{quantas} petiç" in linha and custo in linha


@pytest.mark.parametrize("quando", ["antes", "depois", "no recolhimento"])
def test_queda_durante_a_reserva(mesa: Mesa, quando: str) -> None:
    """Aceite 6."""
    _muitas(mesa, 12)
    mesa.config = mesa.config.model_copy(update={"pedidos_por_onda": 1})
    todas = {f"L01_{n:02d}" for n in range(1, 13)}
    mesa.ia.estraga = {"haiku": todas}
    modelos = mesa.amb.servicos.config.geral.modelos
    cair = [True]

    def cai(_: Any) -> None:
        da_reserva = [
            lote
            for lote in mesa.servidor.lotes.values()
            if lote.pedidos[0]["params"]["model"] == modelos.sonnet.id
        ]
        if cair and da_reserva:
            cair.clear()
            raise Queda

    if quando == "antes":
        mesa.servidor.ao_criar = cai
    elif quando == "depois":
        mesa.servidor.depois_de_criar = cai
    else:
        mesa.servidor.no_recolhimento = lambda n: cai(None)
    with pytest.raises(Queda):
        mesa.com_reserva()
    assert not cair
    assert mesa.com_reserva() == 0
    assert {m.id for m in mesa.mapas()} == todas and len(mesa.mapas()) == 12
    assert {m.modelo for m in mesa.mapas()} == {"sonnet"}
    enviadas = Counter(
        (p["params"]["model"], id_)
        for lote in mesa.servidor.lotes.values()
        for p in lote.pedidos
        for b in p["params"]["messages"][0]["content"]
        for id_ in _PETICAO.findall(b["text"])
    )
    assert enviadas == Counter(
        {(modelos.haiku.id, x): 2 for x in todas} | {(modelos.sonnet.id, x): 1 for x in todas}
    )
    gastos = Registro(mesa.amb.raiz).gastos()
    assert len({g.custom_id for g in gastos}) == len(gastos) == len(mesa.servidor.enviados())


def test_o_limite_e_um_so_para_os_dois_modelos(mesa: Mesa) -> None:
    """Aceite 7."""
    _muitas(mesa, 30)
    mesa.ia.estraga = {"haiku": {f"L01_{n:02d}" for n in range(1, 31)}}
    mesa.ia.saida = 20_000
    sem_limite = mesa.config
    for limite in (0.1, 0.5):
        mesa.config = sem_limite.model_copy(update={"limite_total_dolares": limite})
        maior = []
        mesa.servidor.ao_criar = lambda _, x=maior: x.append(mesa.gasto())
        assert mesa.com_reserva() == 0
        assert 0 < mesa.gasto() <= limite * MILHAO
        assert any("limite" in linha and "faltam" in linha for linha in mesa.tela)
        # Com pouco, o Haiku nem termina; com mais, a reserva começa e para.
        assert ("sonnet" in mesa.ia.modelos) == (limite == 0.5)
    assert 0 < len(mesa.mapas()) < 30
    [aviso] = [x for x in mesa.relatorio().splitlines() if "Parou no limite" in x]
    assert f"faltam {30 - len(mesa.mapas())} petições" in aviso


@pytest.mark.parametrize(
    "argumentos",
    [
        ("tudo", "--modelo", "haiku", "--reserva", "haiku"),
        ("tudo", "--reserva", "sonnet"),
        ("amostra", "--reserva", "sonnet"),
        ("situacao", "--reserva", "sonnet"),
    ],
)
def test_reserva_que_nao_serve_e_recusada(mesa: Mesa, argumentos: tuple[str, ...]) -> None:
    _tres(mesa)
    assert mesa.rodar(*argumentos) == 2
    assert mesa.perguntas == [] and mesa.servidor.lotes == {}


def test_os_arquivos_da_amostra_de_31_12_continuam_lidos(mesa: Mesa) -> None:
    """Aceite 8: no formato em que o brief 060 os gravou."""
    item = {
        **{"id": "L08_32_v2", "versao": 2, "regra": 2, "sha256": "a" * 64, "texto": "1 x"},
        "candidatos": [
            {
                **{"numero": 1, "inicio": 0, "fim": 1, "texto": "1"},
                **{"tipo": "quantidade", "valor": "1", "extenso": False},
            }
        ],
        "dependem": [],
    }
    pedido = {
        **{"custom_id": "campos_0001_001", "tarefa": "amostra", "modelo": "haiku"},
        **{"receita": "fc63e8eb03012337", "itens": [item], "pior_caso": 17238},
        "parametros": {"model": "claude-haiku-5-5", "max_tokens": 7800},
    }
    momento = "2026-12-31T23:47:32.860222Z"
    onda = {"numero": 1, "preparada_em": momento, "pedidos": [pedido]}
    passo = {
        **{"onda": 1, "estado": "recolhida", "lote_id": "msgbatch_1", "momento": momento},
        "desfechos": {
            "campos_0001_001": {
                "L08_32_v2": {"motivo": "a resposta veio cortada", "respondido": True}
            }
        },
    }
    gasto = {
        **{"custom_id": "campos_0001_001", "tarefa": "amostra", "modelo": "haiku"},
        **{"entrada": 44611, "saida": 15673, "custo_milionesimos": 12297, "momento": momento},
    }
    (mesa.saida / "pedidos").mkdir(parents=True)
    (mesa.saida / "pedidos/onda_0001.json").write_text(json.dumps(onda), "utf-8")
    (mesa.saida / "pedidos/andamento.jsonl").write_text(json.dumps(passo) + "\n", "utf-8")
    (mesa.saida / "gasto.jsonl").write_text(json.dumps(gasto) + "\n", "utf-8")
    _tres(mesa)
    assert mesa.rodar("situacao", com_api=False) == 0
    assert "US$ 0,01" in "\n".join(mesa.tela)
    assert mesa.com_reserva() == 0
    assert len(mesa.mapas()) == 3
    assert Registro(mesa.amb.raiz).ondas()[1].numero == 2


# os comandos --------------------------------------------------------------------------------


def test_tudo_sem_modelo_para_e_pede(mesa: Mesa) -> None:
    _tres(mesa)
    assert mesa.rodar("tudo") == 2
    assert "--modelo" in mesa.tela[-1] and "amostra" in mesa.tela[-1]
    assert mesa.perguntas == [] and mesa.servidor.lotes == {}


def test_o_custo_aparece_antes_e_sem_o_sim_nada_sai(mesa: Mesa) -> None:
    _tres(mesa)
    mesa.resposta = "n"
    assert mesa.tudo() == 0
    tela = "\n".join(mesa.tela)
    assert "3 petições" in tela and "provável" in tela and "máximo" in tela
    assert mesa.perguntas == ["Seguir? (s/n) "] and mesa.servidor.lotes == {}


def test_sem_a_chave_nada_e_enviado(mesa: Mesa) -> None:
    _tres(mesa)
    assert mesa.rodar("tudo", "--modelo", "haiku", com_api=False) == 2
    assert "ANTHROPIC_API_KEY" in mesa.tela[-1]


def test_situacao_nao_gasta_nem_grava(mesa: Mesa) -> None:
    _tres(mesa)
    assert mesa.rodar("situacao", com_api=False) == 0
    assert not mesa.saida.exists()
    mesa.tudo()
    antes = impressoes(mesa.saida)
    mesa.tela.clear()
    mesa.lotes.por("L01_04", ("C11", "Deve R$ 1,00."))
    assert mesa.rodar("situacao", com_api=False) == 0
    tela = "\n".join(mesa.tela)
    assert "3 de 4" in tela and "US$" in tela
    assert impressoes(mesa.saida) == antes


# a amostra ----------------------------------------------------------------------------------


def test_escolha_da_amostra(mesa: Mesa) -> None:
    def banco(id_: str, lote: str, area: str, quantos: int) -> comando.Escolhivel:
        return comando.Escolhivel(id_, lote, area, quantos)

    lidas = [
        banco("L01_01", "01", "Cível", 3),
        banco("L01_02", "01", "Penal", 9),
        banco("L02_01", "02", "Cível", 5),
        banco("L02_02", "02", "Família", 1),
        banco("L02_03", "02", "Família", 2),
        banco("L02_04", "02", "Fiscal", 4),
        banco("b01_B02", "", "Consumidor", 1),
        banco("b01_B01", "", "Consumidor", 8),
    ]
    # A de mais números de cada lote e, das áreas que ficaram de fora, a maior.
    assert comando.escolher(lidas, da_base=20, dos_lotes=3) == [
        "b01_B01",
        "b01_B02",
        "L01_02",
        "L02_01",
        "L02_03",
    ]


def test_amostra_com_os_dois_modelos_lado_a_lado(mesa: Mesa) -> None:
    _tres(mesa)

    def editar(id_: str, resposta: dict[str, Any], texto: str) -> dict[str, Any]:
        if "Por que voltou:" not in texto and id_ == "L01_01":
            resposta["campos"] = []
        return resposta

    mesa.ia.editar = editar
    assert mesa.rodar("amostra") == 0
    [arquivo] = mesa.saida.glob("amostra_*.md")
    texto = arquivo.read_text("utf-8")
    assert "|  | haiku | sonnet |" in texto
    assert "Aprovadas de primeira" in texto and "Com reenvio" in texto
    linha = next(li for li in texto.splitlines() if li.startswith("| Deve [DADO 2] em"))
    assert linha.count("Deve [DADO 2] em [DADO 3]") == 2
    assert RESUMO["problema"] in texto
    assert mesa.mapas() == [] and not (mesa.saida / "mapas.jsonl").exists()
    assert Registro(mesa.amb.raiz).equivalencias() == []
    # A mesma amostra outra vez: refaz o arquivo, sem pagar.
    enviados = len(mesa.servidor.enviados())
    mesa.servidor.agora += datetime.timedelta(minutes=5)
    assert mesa.rodar("amostra") == 0
    assert len(mesa.servidor.enviados()) == enviados
    assert len(list(mesa.saida.glob("amostra_*.md"))) == 2


def test_amostra_com_um_modelo_so(mesa: Mesa) -> None:
    """Brief 064, seção 5."""
    _tres(mesa)
    assert mesa.rodar("amostra", "--modelo", "haiku") == 0
    assert set(mesa.ia.modelos) == {"haiku"}
    assert "3 com o haiku" in "\n".join(mesa.tela) and "sonnet" not in "\n".join(mesa.tela)
    [arquivo] = mesa.saida.glob("amostra_*.md")
    texto = arquivo.read_text("utf-8")
    assert "|  | haiku |" in texto and "sonnet" not in texto


# 13 -----------------------------------------------------------------------------------------


def test_so_grava_na_pasta_dele(mesa: Mesa, amb: Ambiente) -> None:
    _tres(mesa)
    amb.rodar(["B01"])
    antes = impressoes(amb.raiz, mesa.lotes.raiz)
    mesa.rodar("amostra")
    mesa.tudo()
    mesa.rodar("situacao")
    depois = impressoes(amb.raiz, mesa.lotes.raiz)
    novos = {Path(c).relative_to(amb.raiz).parts[:2] for c in depois if c not in antes}
    assert novos == {("saida", "campos")}
    assert {c: depois[c] for c in antes} == antes
    assert any(m.id == "b01_B01" for m in mesa.mapas())


def test_registro_nao_grava_fora_da_pasta(mesa: Mesa) -> None:
    with pytest.raises(ValueError):
        Registro(mesa.amb.raiz).gravar_novo("../fora.md", "x")


# Brief 065, seção 4: a instrução nova --------------------------------------------------------


def test_instrucao_nova_so_manda_de_novo_a_pendente(
    mesa: Mesa, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Aceite 5: quem tem mapa não volta; a pendente, que já gastou as duas vezes, volta."""
    _tres(mesa)
    mesa.ia.estraga = {"sonnet": {"L01_02"}}
    assert mesa.tudo("sonnet") == 0
    antes = mesa.saida.joinpath("mapas.jsonl").read_bytes()
    assert mesa.tudo("sonnet") == 0
    pedidos = len(mesa.ia.pedidos)
    nova = tmp_path / "instrucoes"
    shutil.copytree(api.INSTRUCOES, nova)
    with (nova / "mapear.md").open("a", encoding="utf-8") as arquivo:
        arquivo.write("\nMais uma linha.\n")
    monkeypatch.setattr(api, "INSTRUCOES", nova)
    mesa.ia.estraga = {}
    assert mesa.tudo("sonnet") == 0
    assert mesa.ia.pedidos[pedidos:] == [("peticoes", ["L01_02"])]
    assert mesa.saida.joinpath("mapas.jsonl").read_bytes().startswith(antes)
