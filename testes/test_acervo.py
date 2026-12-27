"""Teste de aceite do brief 054: o banco inteiro, a regra de forma e as normas dos lotes.

Tudo com dados falsos e pasta temporária; nenhum teste fala com a API.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from fabrica import acervo, propagacao
from fabrica.comum.arquivos import PastaDeLeitura
from fabrica.comum.formatos import VersaoAcervo
from testes.apoio_acervo import (
    CRIMINAL,
    DA_RODADA,
    Lotes,
    aprovar_rodada,
    com_lotes,
    impressoes,
    texto_atual,
)
from testes.test_base import PETICAO_OK, Ambiente, sem_marcas

CORRIGIDO = CRIMINAL.replace("___", "[Nº]")


@pytest.fixture
def amb(tmp_path: Path) -> Ambiente:
    return Ambiente(tmp_path)


@pytest.fixture
def lotes(amb: Ambiente) -> Lotes:
    return com_lotes(amb)


def _levar(amb: Ambiente) -> None:
    propagacao.propagar(amb.servicos, lambda linha: None, so_de_graca=True)


# O alcance ----------------------------------------------------------------


def test_o_banco_tem_base_lotes_e_rodadas_publicadas(amb: Ambiente, lotes: Lotes) -> None:
    amb.rodar(["B01"])
    lotes.por("L01_01", ("C01", CRIMINAL), ("C04 | variante: C04-especiais", "Procuração."))
    lotes.por("L01_02", ("C01", CRIMINAL), situacao="reprovada")
    aprovar_rodada(amb)
    ensaio = amb.raiz / "saida" / "aprovadas" / "e01_peticao_inicial_jec_001_v1.md"
    ensaio.write_text(sem_marcas(PETICAO_OK), "utf-8")
    banco = acervo.ler(amb.servicos)
    assert {p.id: p.origem for p in banco.peticoes.values()} == {
        "b01_B01": acervo.BASE,
        "L01_01": acervo.LOTES,
        DA_RODADA: acervo.RODADAS,
    }
    assert banco.fora == [] and banco.avisos == []
    primeira, segunda = banco.peticoes["L01_01"].trechos
    assert (primeira.codigo, primeira.variante, primeira.texto) == ("C01", None, CRIMINAL)
    assert (segunda.codigo, segunda.variante) == ("C04", "C04-especiais")
    assert banco.peticoes["L01_01"].area == "Penal"


def test_rodada_aprovada_e_ainda_nao_publicada_fica_de_fora(amb: Ambiente) -> None:
    aprovar_rodada(amb, publicada=False)
    assert acervo.ler(amb.servicos).peticoes == {}


def test_pasta_dos_lotes_que_nao_existe_avisa_e_o_resto_funciona(amb: Ambiente) -> None:
    amb.rodar(["B01"])
    sumida = amb.raiz.parent / "nao_existe"
    amb.servicos = replace(amb.servicos, lotes=PastaDeLeitura(sumida))
    banco = acervo.ler(amb.servicos)
    assert list(banco.peticoes) == ["b01_B01"]
    [aviso] = banco.avisos
    assert "lotes" in aviso


# A versão nova ------------------------------------------------------------


def test_a_versao_nova_so_muda_o_trecho_e_guarda_a_origem(amb: Ambiente, lotes: Lotes) -> None:
    original = lotes.por("L01_01", ("C01", CRIMINAL), ("C11", "Fatos em ___ dias."))
    antes = impressoes(lotes.raiz)
    assert texto_atual(amb, "L01_01") == original.read_text("utf-8")
    _levar(amb)
    assert impressoes(lotes.raiz) == antes
    esperado = original.read_text("utf-8").replace(CRIMINAL, CORRIGIDO)
    assert texto_atual(amb, "L01_01") == esperado
    pasta = amb.raiz / "saida" / "acervo" / "versoes"
    assert sorted(c.name for c in pasta.iterdir()) == ["L01_01_r2.json", "L01_01_r2.md"]
    assert (pasta / "L01_01_r2.md").read_text("utf-8") == esperado
    versao = VersaoAcervo.model_validate_json((pasta / "L01_01_r2.json").read_text("utf-8"))
    assert (versao.causa, versao.camada, versao.acao) == ("F0001", "troca_de_forma", "trocar")
    assert (versao.texto_antigo, versao.texto_novo) == (CRIMINAL, CORRIGIDO)
    _levar(amb)  # de novo: nada a fazer
    assert len(list(pasta.iterdir())) == 2


def test_original_que_mudou_depois_da_versao_sai_do_alcance(amb: Ambiente, lotes: Lotes) -> None:
    """Aceite 11."""
    mudada = lotes.por("L01_01", ("C01", CRIMINAL))
    outra = lotes.por("L01_02", ("C01", CRIMINAL))
    _levar(amb)
    mudada.write_text(mudada.read_text("utf-8") + "\nLinha nova.\n", "utf-8")
    assert outra.is_file()
    banco = acervo.ler(amb.servicos)
    assert list(banco.peticoes) == ["L01_02"]
    [(id_, motivo)] = banco.fora
    assert id_ == "L01_01" and "mudou" in motivo
    with pytest.raises(acervo.ErroAcervo, match="mudou"):
        texto_atual(amb, "L01_01")


# A regra de forma ---------------------------------------------------------


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("DA ___ VARA CRIMINAL", "DA [Nº] VARA CRIMINAL"),
        ("da ___ª Vara do Trabalho", "da [Nº] Vara do Trabalho"),
        ("do ___º Juizado Especial", "do [Nº] Juizado Especial"),
        ("Tribunal Regional Federal da ___ Região", "Tribunal Regional Federal da [Nº] Região"),
        ("___ Turma, ___ Câmara", "[Nº] Turma, [Nº] Câmara"),
        ("___ Zona, ___ Junta, ___ Seção", "[Nº] Zona, [Nº] Junta, [Nº] Seção"),
        ("Em ___ dias", "Em ___ dias"),
        ("R$ ___ por mês", "R$ ___ por mês"),
        ("a ___ Varanda", "a ___ Varanda"),
        ("________ Vara", "________ Vara"),
    ],
)
def test_regra_do_numero_do_juizo(amb: Ambiente, texto: str, esperado: str) -> None:
    """Aceite 4."""
    [regra] = [r for r in propagacao.ler_regras(amb.arquivos) if r.id == "F0001"]
    novo, trocas = propagacao.aplicar_regra(regra, texto)
    assert novo == esperado
    assert trocas == texto.count("___") - esperado.count("___")


# As normas ----------------------------------------------------------------


@pytest.mark.parametrize(
    ("citacao", "passa"),
    [
        ("art. 319 do Código de Processo Civil", True),  # tabela da fábrica
        ("art. 41 do Código de Processo Penal", True),  # lotes, com link oficial
        ("Súmula 479 do STJ", True),
        ("art. 647 do Código de Processo Penal", False),  # nos lotes, sem link oficial
        ("art. 9999 do Código de Processo Penal", False),
        ("Súmula 9999 do STJ", False),
        ("art. 5º da Lei 12.345/2099", False),
    ],
)
def test_norma_nova_so_das_duas_listas(
    amb: Ambiente, lotes: Lotes, citacao: str, passa: bool
) -> None:
    normas = propagacao.Conferente(amb.servicos)._normas
    achados = normas.novas_sem_prova("Texto sem norma.", f"O pedido se apoia no {citacao}.")
    assert (achados == []) is passa, achados
    texto = f"O pedido se apoia no {citacao}."
    assert normas.novas_sem_prova(texto, texto) == []  # a que já estava não é nova
