"""Teste de aceite do brief 051, seção 2: o corte em parágrafos, igual ao do pandora_96."""

from __future__ import annotations

import json
from typing import Any

import pytest

from exportacao import paragrafos
from exportacao.componentes import Componente
from exportacao.modelos import DADOS

ARQUIVO = json.loads((DADOS / "exemplos_de_corte_v1.json").read_text("utf-8"))
EXEMPLOS: list[dict[str, Any]] = ARQUIVO["exemplos"]
CASOS = {
    *("texto_curto", "exatos_800", "exatos_801", "duas_janelas", "tres_janelas"),
    *("ultima_janela_menor_que_100", "dois_artigos", "um_so_artigo"),
    *("abertura_curta_antes_do_primeiro_artigo", "artigo_longo_com_dois_paragrafos"),
    *("artigo_longo_com_um_paragrafo", "artigo_longo_sem_paragrafo", "letra_acentuada"),
    *("espaco_e_linha_em_branco_nas_pontas", "artigo_no_meio_da_frase"),
}


@pytest.mark.parametrize("exemplo", EXEMPLOS, ids=[e["id"] for e in EXEMPLOS])
def test_exemplos_de_corte(exemplo: dict[str, Any]) -> None:
    """Aceite 3: as posições do arquivo saíram do programa do pandora_96."""
    texto = exemplo["texto"]
    faixas = paragrafos.cortar(texto)
    assert faixas == [(p["inicio"], p["fim"]) for p in exemplo["paragrafos"]]
    coberto = 0
    for inicio, fim in faixas:
        assert texto[inicio:fim] == texto[inicio:fim].strip() != ""
        assert not texto[coberto:inicio].strip()
        coberto = fim
    assert not texto[coberto:].strip()


def test_o_arquivo_tem_todos_os_casos_do_brief() -> None:
    assert set(ARQUIVO) == {"versao_da_regra", "exemplos"}
    assert ARQUIVO["versao_da_regra"] == paragrafos.VERSAO_DA_REGRA
    por_id = {e["id"]: e for e in EXEMPLOS}
    assert set(por_id) >= CASOS and len(por_id) == len(EXEMPLOS)
    assert [len(por_id[f"exatos_{n}"]["texto"]) for n in (800, 801)] == [800, 801]
    ultima = por_id["ultima_janela_menor_que_100"]["paragrafos"][-1]
    assert ultima["fim"] - ultima["inicio"] < 100


def test_nenhum_paragrafo_cruza_componentes() -> None:
    texto = "Art. 1º Um.\nArt. 2º Dois.\n\nOutro componente."
    comeco = texto.index("Outro")
    partes = [
        Componente(0, comeco - 2, "proprio", "C11", None),
        Componente(comeco, len(texto), "proprio", "C12", None),
    ]
    lidos = paragrafos.dos_componentes(texto, partes)
    assert [texto[p.inicio : p.fim] for p in lidos] == [
        *("Art. 1º Um.", "Art. 2º Dois.", "Outro componente.")
    ]
    assert [p.componente.codigo for p in lidos] == ["C11", "C11", "C12"]
