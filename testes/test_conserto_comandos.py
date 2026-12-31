"""Teste de aceite do brief 062, seção 6: os quatro comandos, com a API falsa."""

from __future__ import annotations

import pytest

from conserto import __main__ as comando
from conserto.api import Registro
from testes.apoio_acervo import impressoes, texto_atual
from testes.test_conserto_montar import (
    CONSERTO,
    FATOS,
    IaFalsa,
    Oficina,
    amb,
    com_problemas,
    do_caixa,
    escrita,
    oficina,
    por,
    problema,
    troca,
)
from testes.test_revisao_lotes import Queda, _sem_credito, _sem_rede

__all__ = ["amb", "oficina"]
ID = "L06_034"
MILHAO = 1_000_000


def _tres(oficina: Oficina) -> None:
    """Uma grave que é consertada, uma grave em que nada muda e uma leve."""
    do_caixa(oficina.lotes)
    por(oficina.lotes, "L01_01", ("C11", FATOS))
    por(oficina.lotes, "L01_02", ("C11", FATOS))
    com_problemas(
        oficina.lotes,
        problema(ID),
        problema("L01_01", FATOS, tipo="Outro"),
        problema("L01_02", FATOS, gravidade="leve"),
    )
    oficina.ia.escritas[ID] = [CONSERTO]
    oficina.ia.escritas["L01_02"] = [escrita(troca("dez meses", "onze meses"))]


# 11 -----------------------------------------------------------------------------------------


def test_o_teste_nao_muda_o_banco_e_graves_nao_paga_de_novo(oficina: Oficina) -> None:
    _tres(oficina)
    antes = impressoes(oficina.lotes.raiz)
    assert oficina.rodar("teste") == 0
    acervo = oficina.amb.raiz / "saida" / "acervo"
    assert not (acervo / "versoes").exists() and not (acervo / "fichas").exists()
    [arquivo] = oficina.saida.glob("teste_*.md")
    texto = arquivo.read_text("utf-8")
    assert "Nada foi aplicado no banco." in texto and "L01_02" not in texto
    for parte in ("> **R$ 3.150,00**", "> **R$ 6.510,00**", "Quem conferiu: resolvido", "Contas: "):
        assert parte in texto
    pagos, gasto = len(oficina.ia.pedidos), oficina.gasto()
    assert pagos == 4 and len(oficina.perguntas) == 1

    assert oficina.rodar("graves") == 0
    assert (len(oficina.ia.pedidos), oficina.gasto()) == (pagos, gasto)
    assert len(oficina.perguntas) == 1  # sem nada a pagar, nada a perguntar
    assert "R$ 6.510,00" in texto_atual(oficina.amb, ID)
    assert "dez meses" in texto_atual(oficina.amb, "L01_02")

    assert oficina.rodar("tudo") == 0
    assert {i for _, i, _ in oficina.ia.pedidos[pagos:]} == {"L01_02"}
    assert "onze meses" in texto_atual(oficina.amb, "L01_02")
    assert impressoes(oficina.lotes.raiz) == antes
    pagos = len(oficina.ia.pedidos)
    for nome in ("teste", "graves", "tudo"):
        assert oficina.rodar(nome) == 0
    assert len(oficina.ia.pedidos) == pagos


def test_o_relatorio_e_a_situacao(oficina: Oficina) -> None:
    _tres(oficina)
    oficina.rodar("tudo")
    relatorio = (oficina.saida / "relatorio.md").read_text("utf-8")
    assert "Consertados: 2, em 2 petições." in relatorio
    assert "Ainda não vistos: 0." in relatorio
    pagos, oficina.tela = len(oficina.ia.pedidos), []
    assert oficina.rodar("situacao", com_api=False) == 0
    assert len(oficina.ia.pedidos) == pagos
    assert oficina.tela[0] == "Problemas confirmados: 3, em 3 petições."
    assert "Consertados: 2, em 2 petições." in oficina.tela
    assert any(linha.startswith("Gasto até agora: US$ ") for linha in oficina.tela)


def test_sem_chave_ou_com_nao_nada_e_enviado(oficina: Oficina) -> None:
    _tres(oficina)
    assert oficina.rodar("graves", com_api=False) == 2
    oficina.resposta = "n"
    for nome in ("teste", "graves", "tudo"):
        assert oficina.rodar(nome) == 0
    assert oficina.ia.pedidos == [] and oficina.perguntas == ["Seguir? (s/n) "] * 3
    custos = [linha for linha in oficina.tela if linha.startswith("Custo provável: US$ ")]
    assert len(custos) == 3 and all("Custo máximo: US$ " in linha for linha in custos)
    assert "2 petições a consertar, com 2 problemas." in oficina.tela


# 12 -----------------------------------------------------------------------------------------


def test_o_limite_para_antes_do_pedido_que_o_passaria(oficina: Oficina) -> None:
    assert oficina.config.limite_total_dolares == 20
    for n in range(1, 9):
        por(oficina.lotes, f"L01_{n:02d}", ("C11", FATOS))
    com_problemas(oficina.lotes, *(problema(f"L01_{n:02d}", FATOS) for n in range(1, 9)))
    mesa = oficina.mesa()
    caso = mesa.caso("L01_01")
    assert caso is not None
    um = mesa.montador.pior_caso("escrever", comando.texto_para_escrever(caso))
    limite = um * 3.5 / MILHAO
    oficina.config = oficina.config.model_copy(update={"limite_total_dolares": limite})
    oficina.ia.saida = 12000
    assert oficina.rodar("tudo") == 0
    assert 0 < len(oficina.ia.pedidos) < 8
    assert oficina.gasto() <= limite * MILHAO
    assert any("Parou no limite de gasto: faltam" in linha for linha in oficina.tela)


# retomada -----------------------------------------------------------------------------------


def test_queda_logo_depois_do_envio_nao_paga_duas_vezes(oficina: Oficina) -> None:
    _tres(oficina)

    def cair(_: str) -> None:
        oficina.servidor.depois_de_criar = lambda _: None
        raise Queda

    oficina.servidor.depois_de_criar = cair
    with pytest.raises(Queda):
        oficina.rodar("graves")
    assert oficina.rodar("graves") == 0
    assert len(oficina.ia.de("escrever")) == 2
    assert any("já estava na API" in linha for linha in oficina.tela)
    assert "R$ 6.510,00" in texto_atual(oficina.amb, ID)


@pytest.mark.parametrize("onde", [0, 1])
def test_queda_no_recolhimento_nao_conta_o_gasto_duas_vezes(oficina: Oficina, onde: int) -> None:
    _tres(oficina)

    def cair(posicao: int) -> None:
        if posicao == onde:
            oficina.servidor.no_recolhimento = lambda _: None
            raise Queda

    oficina.servidor.no_recolhimento = cair
    with pytest.raises(Queda):
        oficina.rodar("graves")
    assert oficina.rodar("graves") == 0
    pagos = [g.custom_id for g in Registro(oficina.amb.raiz).pagos()]
    assert len(pagos) == len(set(pagos)) == 4


def test_sem_credito_para_e_o_que_estava_pronto_e_aplicado(oficina: Oficina) -> None:
    _tres(oficina)

    def acabou(pedidos: list[object]) -> None:
        if len(oficina.servidor.lotes) == 1:
            raise _sem_credito()

    oficina.servidor.ao_criar = acabou
    assert oficina.rodar("graves") == 1
    assert any("Acabou o crédito" in linha for linha in oficina.tela)
    oficina.servidor.ao_criar = lambda _: None
    assert oficina.rodar("graves") == 0
    assert len(oficina.ia.de("escrever")) == 2 and "R$ 6.510,00" in texto_atual(oficina.amb, ID)


def test_sem_rede_no_envio_confere_antes_de_mandar_de_novo(oficina: Oficina) -> None:
    _tres(oficina)

    def cair(_: list[object]) -> None:
        oficina.servidor.ao_criar = lambda _: None
        raise _sem_rede()

    oficina.servidor.ao_criar = cair
    assert oficina.rodar("graves") == 0
    assert len(oficina.ia.de("escrever")) == 2


def test_a_instrucao_nova_leva_de_novo_a_que_nao_foi_consertada(
    oficina: Oficina, monkeypatch: pytest.MonkeyPatch
) -> None:
    _tres(oficina)
    nao = {"fecham": False, "porque": "Não."}
    um = "Problemas:\n<<<MATERIAL x\n### Problema 1 (x)\nSituação: y\n<<<FIM"
    oficina.ia.conferencias[ID] = [IaFalsa.aceita(um, contas=nao)]
    oficina.rodar("graves")
    assert oficina.resultados()[ID].situacao == "nao_consertada"
    oficina.ia.conferencias.clear()
    pagos = len(oficina.ia.pedidos)
    config = oficina.config
    oficina.config = config.model_copy(update={"recados": [*config.recados, "[novo"]})
    assert oficina.rodar("graves") == 0
    assert {i for _, i, _ in oficina.ia.pedidos[pagos:]} == {ID}
    assert oficina.resultados()[ID].situacao == "consertada"


def test_problema_de_peticao_fora_do_banco_e_avisado(oficina: Oficina) -> None:
    _tres(oficina)
    com_problemas(oficina.lotes, problema(ID), problema("L09_99"))
    assert oficina.rodar("tudo") == 0
    assert any(linha.startswith("L09_99: ") for linha in oficina.tela)
