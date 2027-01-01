"""Teste de aceite do brief 051, seção 1: os componentes de uma petição, por posição."""

from __future__ import annotations

import unicodedata
from dataclasses import replace
from pathlib import Path

import pytest

from exportacao import componentes, paragrafos
from exportacao.componentes import Componente, Dividida
from fabrica import acervo, elementos
from fabrica.conferencia.regras import MARCA
from testes.apoio_acervo import DA_RODADA, aprovar_rodada, com_lotes
from testes.test_base import Ambiente


@pytest.fixture
def amb(tmp_path: Path) -> Ambiente:
    return Ambiente(tmp_path)


def dividir(amb: Ambiente, id_: str) -> Dividida:
    p = acervo.ler(amb.servicos).peticoes[id_]
    feita = componentes.dividir(p, componentes.ler_grupos(amb.arquivos))
    conferir(feita)
    return feita


def conferir(d: Dividida) -> None:
    """Aceites 1 e 2: as posições, a cobertura e nenhum parágrafo em dois componentes."""
    todos = paragrafos.dos_componentes(d.texto, d.componentes)
    for faixas in (d.componentes, todos):
        coberto = 0
        for x in faixas:
            trecho = d.texto[x.inicio : x.fim]
            assert trecho and trecho == trecho.strip()
            assert not d.texto[coberto : x.inicio].strip()
            coberto = max(coberto, x.fim)
        assert not d.texto[coberto:].strip()
    fins = [0, *(c.fim for c in d.componentes)]
    assert all(c.inicio >= fim for c, fim in zip(d.componentes, fins, strict=False))
    assert all(p.componente.inicio <= p.inicio < p.fim <= p.componente.fim for p in todos)


def textos(d: Dividida) -> list[tuple[str | None, str]]:
    return [(c.codigo, d.texto[c.inicio : c.fim]) for c in d.componentes]


def de_lote(amb: Ambiente, corpo: str) -> Dividida:
    """Uma petição dos lotes com este texto."""
    lotes = com_lotes(amb)
    lotes.por("L01_01", ("C01", "x")).write_bytes(corpo.encode("utf-8"))
    return dividir(amb, "L01_01")


def test_peticao_dos_lotes(amb: Ambiente) -> None:
    lotes = com_lotes(amb)
    lotes.por(
        "L01_01",
        ("C01", "AO JUÍZO DA [Nº] VARA"),
        ("C04 | variante: C04-especiais", "Procuração.\n\nOutra linha."),
        ("C14", "Pedidos à ré."),
    )
    d = dividir(amb, "L01_01")
    assert textos(d) == [
        (None, MARCA),
        ("C01", "## Bloco 1\n\nAO JUÍZO DA [Nº] VARA"),
        ("C04", "## Bloco 2\n\nProcuração.\n\nOutra linha."),
        ("C14", "## Bloco 3\n\nPedidos à ré."),
    ]
    assert [c.grupo for c in d.componentes] == ["marca", "formal", "formal", "repetido"]
    assert [c.variante for c in d.componentes] == [None, None, "C04-especiais", None]
    marca = d.componentes[0]
    assert (marca.nome, marca.funcao) == (
        "Marca de documento sintético",
        "Avisar que o documento é fictício",
    )
    assert "<!--" not in d.texto


def test_subtitulos_abrem_componente_e_titulo_sozinho_vai_para_o_seguinte(amb: Ambiente) -> None:
    d = de_lote(
        amb,
        f"{MARCA}\n\n## Dos fatos\n\n<!-- elemento: C11 -->\nCompra.\n\n### Do defeito\n\n"
        "Não ligou.\n\n## Do Direito\n\n<!-- elemento: C12 | variante: C12-x -->\n"
        "### Da troca\n\nTroca.\n\n\n### Do prazo\n\nPrazo.\n\n### Do dano\n\n"
        "<!-- elemento: C13 -->\nDano.\n",
    )
    assert textos(d)[1:] == [
        ("C11", "## Dos fatos\n\nCompra."),
        ("C11", "### Do defeito\n\nNão ligou."),
        ("C12", "## Do Direito\n\n### Da troca\n\nTroca."),
        ("C12", "### Do prazo\n\nPrazo."),
        ("C13", "### Do dano\n\nDano."),
    ]
    assert [c.variante for c in d.componentes[3:]] == ["C12-x", "C12-x", None]


def test_nfc_quebra_de_linha_e_pontas(amb: Ambiente) -> None:
    solta = unicodedata.normalize("NFD", "Ação da consumidora à loja.")
    d = de_lote(
        amb, f"\n{MARCA}\n\n## Dos fatos\n\n<!-- elemento: C11 -->\n{solta}  \r\nFim.\r\n \n"
    )
    assert d.texto == f"{MARCA}\n\n## Dos fatos\n\nAção da consumidora à loja.  \nFim."
    assert textos(d)[1] == ("C11", "## Dos fatos\n\nAção da consumidora à loja.  \nFim.")


def test_trecho_sem_codigo(amb: Ambiente) -> None:
    """Aceite 4: fica sem código, e os parágrafos dele saem do mesmo modo."""
    lotes = com_lotes(amb)
    lotes.por("L01_01", ("sem_codigo", "Um trecho."), ("K27", "Próprio."), ("D01", "Fora."))
    d = dividir(amb, "L01_01")
    assert [(c.codigo, c.grupo) for c in d.componentes[1:]] == [
        *((None, "proprio"), ("K27", "proprio"), ("D01", "proprio"))
    ]
    assert len(paragrafos.dos_componentes(d.texto, d.componentes)) == 4


def test_o_codigo_da_tabela_so_vale_no_trecho_sem_codigo(amb: Ambiente) -> None:
    """Brief 052, seção 2.1: pelo número do trecho, e o código do banco vence."""
    lotes = com_lotes(amb)
    lotes.por("L01_01", ("C01", "AO JUÍZO"), ("sem_codigo", "Um."), ("sem_codigo", "Dois."))
    p = acervo.ler(amb.servicos).peticoes["L01_01"]
    primeiro, segundo, _ = (x.parte for x in p.trechos)
    d = componentes.dividir(
        p, componentes.ler_grupos(amb.arquivos), {primeiro: "C12", segundo: "C01"}
    )
    assert [(c.codigo, c.grupo) for c in d.componentes[1:]] == [
        *(("C01", "formal"), ("C01", "formal"), (None, "proprio")),
    ]


def test_o_codigo_e_o_do_acervo_e_nao_o_do_marcador(amb: Ambiente) -> None:
    """Aceite 4: o acervo já traz o elemento que o responsável atribuiu."""
    amb.rodar(["B01"])
    p = acervo.ler(amb.servicos).peticoes["b01_B01"]
    atribuido = replace(p.trechos[0], codigo="K30", variante="K30-x")
    d = componentes.dividir(replace(p, trechos=(atribuido, *p.trechos[1:])), {})
    assert (d.componentes[1].codigo, d.componentes[1].variante) == ("K30", "K30-x")


def test_base_recebe_a_linha_da_marca_como_no_arquivo(amb: Ambiente) -> None:
    amb.rodar(["B01"])
    d = dividir(amb, "b01_B01")
    p = acervo.ler(amb.servicos).peticoes["b01_B01"]
    assert MARCA not in p.texto
    assert d.texto == f"{MARCA}\n\n{elementos.sem_marcadores(p.texto)}".strip()
    assert d.componentes[0] == Componente(
        *(0, len(MARCA), "marca", None, None),
        nome="Marca de documento sintético",
        funcao="Avisar que o documento é fictício",
    )
    codigos = list(dict.fromkeys(c.codigo for c in d.componentes[1:]))
    assert codigos == list(dict.fromkeys(t.codigo for t in p.trechos))


def test_rodada_usa_os_trechos_do_acervo_com_o_titulo(amb: Ambiente) -> None:
    aprovar_rodada(amb, C01="AO JUÍZO")
    d = dividir(amb, DA_RODADA)
    p = acervo.ler(amb.servicos).peticoes[DA_RODADA]
    assert [c.codigo for c in d.componentes[1:]] == [
        None if t.codigo == "sem_codigo" else t.codigo for t in p.trechos
    ]
    assert all(texto.startswith("## ") for _, texto in textos(d)[1:])
    assert d.texto == p.texto.strip()


def test_texto_antes_do_primeiro_trecho_e_recusado(amb: Ambiente) -> None:
    with pytest.raises(componentes.ErroDosComponentes, match="Solto"):
        de_lote(amb, f"{MARCA}\n\nSolto.\n\n<!-- elemento: C11 -->\nFatos.\n")
