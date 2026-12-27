"""Teste de aceite do brief 059, seções 4 a 6: a correção que fica só numa petição, e os dois
avisos do programa.

API, Ollama e porteiro de mentira, pasta temporária: nenhum modelo é chamado.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from fabrica import atualizacao, elementos, propagacao, revisao_fabrica, revisao_trechos
from testes.apoio_acervo import Lotes, com_lotes, texto_atual
from testes.test_atualizacao import _aplicar
from testes.test_base import RODADA, Ambiente
from testes.test_interface import C11_B01, Pagina, _decisao, rodar_js
from testes.test_propagacao import CERTO, FATOS, TROCA, _classificar
from testes.test_revisao_fabrica import (
    CARTOES_DO_ENSAIO,
    MAN,
    VERSAO,
    base_com_modelos,
    base_da_rodada,
    decidir,
    id_do,
    peca,
)
from testes.test_revisao_fabrica import amb as com_fabrica

__all__ = ["base_com_modelos", "base_da_rodada", "com_fabrica"]

MOTIVO = "Diga que a inscrição foi indevida."
SO_AQUI = (
    "Sem o motivo, a correção fica só nesta petição. Para levar às outras, escreva qual regra "
    "foi violada."
)
REPETIDO = "Este trecho já foi corrigido por esse motivo. Se o texto está certo, clique em Aprovar."


@pytest.fixture
def amb(tmp_path: Path) -> Ambiente:
    return Ambiente(tmp_path)


@pytest.fixture
def lotes(amb: Ambiente) -> Lotes:
    return com_lotes(amb)


@pytest.fixture
def pagina(amb: Ambiente, lotes: Lotes) -> Iterator[Pagina]:
    """A B01, a B03 e uma petição de lote, com o mesmo texto nos fatos."""
    amb.rodar(["B01", "B03"])
    lotes.por("L01_01", ("C11", FATOS))
    aberta = Pagina(amb)
    yield aberta
    aberta.fechar()


def _formulario(amb: Ambiente) -> str:
    pasta = revisao_trechos.pasta_de_aprovacao(amb.arquivos, RODADA)
    return (pasta / "B01_revisao.md").read_text("utf-8")


def _chamadas(amb: Ambiente) -> tuple[int, int, int]:
    return len(amb.api.enviados), len(amb.local.enviados), len(amb.porteiro.pedidos)


def _outras(amb: Ambiente) -> list[str]:
    return [texto_atual(amb, x) for x in ("b01_B03", "L01_01")]


def _aplicar_na_pagina(pagina: Pagina) -> None:
    status, dados = pagina.aplicar()
    assert status == 200, dados
    assert pagina.esperar()["erro"] is None


# 8 e 9 --------------------------------------------------------------------


@pytest.mark.parametrize("motivo", [MOTIVO, ""])
def test_so_esta_peticao_muda_e_nada_e_chamado(amb: Ambiente, pagina: Pagina, motivo: str) -> None:
    antes, outras = _chamadas(amb), _outras(amb)
    marca = {"so_esta": True} if motivo else {}
    corpo: dict[str, Any] = {**_decisao(motivo=motivo, versao=CERTO), **marca}
    status, dados = pagina.post("/api/decisao", corpo)
    assert status == 200, dados
    escrito = _formulario(amb).split(f"<!-- trecho: {C11_B01} -->", 1)[1]
    com_linha = "Decisão: reprovo\nSó esta petição: sim\nMotivo:" in escrito
    assert com_linha == bool(motivo)
    estimativa = pagina.estimar()
    assert estimativa["dolares"] == 0 and estimativa["so_nesta"] == 1
    _aplicar_na_pagina(pagina)
    assert CERTO in texto_atual(amb, "b01_B01")
    assert _chamadas(amb) == antes and _outras(amb) == outras
    assert revisao_trechos.ler_correcoes(amb.arquivos) == []
    [origem] = atualizacao.todas_as_origens(amb.arquivos)
    assert origem.so_esta_peticao
    lida = pagina.get(f"/api/peticao?rodada={RODADA}&id=B01")["trechos"][3]
    assert lida["decisao"] == "aprovo" and lida["so_dela"]
    # Nem de exemplo ela serve para as próximas.
    assert not elementos.Banco(amb.arquivos).historico(origem.trecho_novo).oferecido(99)
    # As aplicações seguintes também não a levam a lugar nenhum.
    assert all(c.regra is not None for c in propagacao.causas(amb.servicos))
    trecho = next(
        t["trecho"]
        for t in pagina.get(f"/api/peticao?rodada={RODADA}&id=B03")["trechos"]
        if t["codigo"] == "C13"
    )
    outra = {**_decisao(trecho=trecho, decisao="aprovo"), "id": "B03"}
    assert pagina.post("/api/decisao", outra)[0] == 200
    _aplicar_na_pagina(pagina)
    assert _chamadas(amb) == antes and _outras(amb) == outras


def test_pelo_formulario_sem_a_linha_o_motivo_propaga_e_com_ela_nao(
    amb: Ambiente, pagina: Pagina
) -> None:
    pagina.post("/api/decisao", _decisao(motivo=MOTIVO, versao=CERTO))
    _classificar(amb, trocas=[TROCA], depende_do_caso=False)
    assert _aplicar(amb) == 0  # 10: motivo e versão correta juntos propagam como hoje
    assert [CERTO in t for t in _outras(amb)] == [True, True]
    assert [c.id for c in revisao_trechos.ler_correcoes(amb.arquivos)] == ["K0001"]


def test_a_marca_so_sai_com_salvar_correcao(amb: Ambiente, pagina: Pagina) -> None:
    corpo: dict[str, Any] = _decisao(motivo=MOTIVO, versao=CERTO)
    assert pagina.post("/api/decisao", {**corpo, "so_esta": True})[0] == 200
    assert "Só esta petição: sim" in _formulario(amb)
    assert pagina.post("/api/decisao", {**corpo, "versao": f"{CERTO} Mais."})[0] == 200
    assert "Só esta petição: sim" in _formulario(amb)  # saiu do campo
    lida = pagina.get(f"/api/peticao?rodada={RODADA}&id=B01")["trechos"][3]
    assert lida["so_esta"] is True
    assert pagina.post("/api/decisao", {**corpo, "so_esta": False})[0] == 200
    assert "Só esta petição" not in _formulario(amb)


@pytest.mark.parametrize("marca", [True, None])
def test_so_esta_peticao_exige_a_versao_correta(
    amb: Ambiente, pagina: Pagina, marca: bool | None
) -> None:
    corpo: dict[str, Any] = _decisao(motivo=MOTIVO, versao=CERTO)
    if marca is None:  # apagou a versão e saiu do campo: o motivo não pode virar regra
        assert pagina.post("/api/decisao", {**corpo, "so_esta": True})[0] == 200
    antes = _formulario(amb)
    pedido = {**corpo, "versao": ""} | ({} if marca is None else {"so_esta": marca})
    status, dados = pagina.post("/api/decisao", pedido)
    assert status == 400 and "versão correta" in dados["erro"]
    assert _formulario(amb) == antes


def test_leitura_da_linha_no_formulario() -> None:
    def bloco(marca: str, versao: str = "Texto certo.") -> str:
        return (
            f"### Trecho 1 de 1 — X (C11) <!-- trecho: {C11_B01} -->\n\ntexto\n\n"
            f"Decisão: reprovo\n{marca}Motivo: M\nVersão correta: {versao}\n"
        )

    [d], erros = revisao_trechos.ler_formulario(bloco(""), "B01_revisao.md")
    assert erros == [] and not d.so_esta and not d.fica_na_peticao and d.motivo == "M"
    [d], erros = revisao_trechos.ler_formulario(bloco("Só esta petição: sim\n"), "x.md")
    assert erros == [] and d.so_esta and d.fica_na_peticao
    assert (d.motivo, d.versao) == ("M", "Texto certo.")
    for ruim in (bloco("Só esta petição: talvez\n"), bloco("Só esta petição: sim\n", "")):
        lidas, erros = revisao_trechos.ler_formulario(ruim, "x.md")
        assert lidas == [] and len(erros) == 1
    assert "quebraria" in revisao_trechos.texto_invalido("Só esta petição: sim")


def test_so_esta_vale_nas_peticoes_da_fabrica(com_fabrica: Ambiente) -> None:  # noqa: F811
    amb = com_fabrica
    propagacao.propagar(amb.servicos)
    antes = _chamadas(amb)
    pagina = Pagina(amb, rodada="e01")
    pagina.fechar()
    caso = peca(MAN)
    trecho = id_do(amb, caso, "Do Aviso")
    revisao_trechos.salvar_decisao(
        amb.arquivos, "e01", caso, trecho, "reprovo", "Falta a data.", VERSAO, so_esta=True
    )
    for cartao in CARTOES_DO_ENSAIO:
        decidir(amb, caso, id_do(amb, caso, cartao), "aprovo")
    revisao_fabrica.classificar_rodada("e01", amb.servicos)
    revisao_fabrica.aplicar("e01", amb.servicos)
    assert _chamadas(amb) == antes
    assert revisao_trechos.ler_correcoes(amb.arquivos) == []
    assert revisao_fabrica.versoes_corretas(amb.arquivos) == []  # não virou modelo nem causa
    evento = revisao_fabrica._ultimas(amb.arquivos)[trecho]
    assert evento.so_esta_peticao and evento.versao_escrita == VERSAO
    assert revisao_fabrica.novidades_da_rodada("e01", amb.arquivos).decisoes == []


# 11 -----------------------------------------------------------------------

DA_B07 = (
    "A ré cobrou R$ 49,90 por mês, desde 12/03/2026, por serviço não solicitado. "
    "O CNPJ dela é 12.345.678/0001-99, e o processo, 0001234-56.2026.8.26.0100."
)


def test_dado_de_outra_peticao_e_avisado_e_nao_impede(amb: Ambiente, pagina: Pagina) -> None:
    status, dados = pagina.post("/api/decisao", _decisao(versao=DA_B07))
    assert status == 200
    assert dados["avisos"][0] == (
        "R$ 49,90 não aparece nesta petição. Confira se o texto é mesmo desta."
    )
    assert [a.split(" não aparece")[0] for a in dados["avisos"]] == [
        "R$ 49,90",
        "12/03/2026",
        "12.345.678/0001-99",
        "0001234-56.2026.8.26.0100",
    ]
    assert DA_B07 in _formulario(amb)
    # O que já está na petição, escrito de outro jeito, não é avisado.
    do_caso = _decisao(versao="A inscrição é de R$1380,00, e o fundamento é a Lei 9.099/1995.")
    assert pagina.post("/api/decisao", do_caso)[1]["avisos"] == []


def test_trecho_ja_corrigido_pelo_mesmo_motivo(amb: Ambiente, pagina: Pagina) -> None:
    pagina.post("/api/decisao", _decisao(motivo=MOTIVO, versao=CERTO))
    _classificar(amb, trocas=[TROCA], depende_do_caso=False)
    assert _aplicar(amb) == 0
    trecho = pagina.get(f"/api/peticao?rodada={RODADA}&id=B03")["trechos"][3]
    antes = trecho["decisao"], trecho["motivo"]
    corpo: dict[str, Any] = {
        **_decisao(trecho=trecho["trecho"], motivo=f" {MOTIVO.lower()} "),
        "id": "B03",
    }
    status, dados = pagina.post("/api/decisao", corpo)
    assert status == 200 and dados["repetido"] == REPETIDO and not dados["salvo"]
    trecho = pagina.get(f"/api/peticao?rodada={RODADA}&id=B03")["trechos"][3]
    assert (trecho["decisao"], trecho["motivo"]) == antes  # nada foi gravado
    # Outro motivo, ou a versão correta escrita: sem aviso.
    outro = pagina.post("/api/decisao", {**corpo, "motivo": "Falta a data."})[1]
    assert outro["salvo"] and outro["repetido"] == ""
    # O segundo clique em "Salvar correção" grava.
    status, dados = pagina.post("/api/decisao", {**corpo, "confirmado": True})
    assert status == 200 and dados["salvo"]


# 5 e o quadro -------------------------------------------------------------


def test_os_textos_dos_campos_e_do_quadro(pagina: Pagina) -> None:
    html = pagina.get("/")
    for frase in (
        "Qual regra foi violada? Ela será levada às outras petições",
        "O texto certo desta petição, escrito por inteiro",
        "Corrigir só esta petição",
        "Usar este texto",
        "Procurar erros repetidos nos lotes",
    ):
        assert frase in html, frase
    assert "em linguagem comum" not in html

    def dito(m: str, v: str, so: str) -> str:
        chamada = f"efeito({m!r}, {v!r}, {{so_esta: {so}}})"
        return str(rodar_js(html, ["const EFEITO =", "function efeito("], chamada))

    assert SO_AQUI in dito("", "Certo.", "false")
    assert "só nesta petição" in dito("M", "Certo.", "true")
    assert "só nesta petição" not in dito("M", "Certo.", "false")
