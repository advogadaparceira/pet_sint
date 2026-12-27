"""Teste de aceite dos briefs 060 e 061: os números que o programa separa para virar campo."""

from __future__ import annotations

from pathlib import Path

import pytest

from campos.candidatos import Buscador, Candidato
from campos.formatos import ler_config
from fabrica.comum.arquivos import Arquivos
from fabrica.conferencia import citacoes

RAIZ = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def buscador(tmp_path_factory: pytest.TempPathFactory) -> Buscador:
    normas = citacoes.normas(Arquivos(RAIZ), do_responsavel=())
    return Buscador(ler_config().unidades, normas)


def _achados(buscador: Buscador, texto: str) -> list[tuple[str, str, bool]]:
    lidos = buscador.achar(texto)
    assert [c.numero for c in lidos] == list(range(1, len(lidos) + 1))
    assert all(texto[c.inicio : c.fim] == c.texto for c in lidos)
    return [(c.texto, c.valor, c.extenso) for c in lidos]


# 1, as formas -----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("no valor de R$ 49,90 por mês", [("R$ 49,90", "49.9", False)]),
        ("o total de R$ 3.798,40.", [("R$ 3.798,40", "3798.4", False)]),
        ("vendeu por R$ 10 mil", [("R$ 10 mil", "10000", False)]),
        ("vale R$ 1,5 milhão", [("R$ 1,5 milhão", "1500000", False)]),
        ("vale R$ 2 milhões hoje", [("R$ 2 milhões", "2000000", False)]),
        ("pagou 500 reais", [("500 reais", "500", False)]),
        (
            "R$ 3.000,00 (três mil reais) de dano",
            [("R$ 3.000,00", "3000", False), ("três mil reais", "3000", True)],
        ),
        (
            "R$ 1.250,40 (mil, duzentos e cinquenta reais e quarenta centavos)",
            [
                ("R$ 1.250,40", "1250.4", False),
                ("mil, duzentos e cinquenta reais e quarenta centavos", "1250.4", True),
            ],
        ),
        ("mais de 70% sobre a mensalidade", [("70", "70", False)]),
        ("juros de 1,5 % ao mês", [("1,5", "1.5", False)]),
        ("10% (dez por cento)", [("10", "10", False), ("dez", "10", True)]),
        ("em 12/05/2024, assinou", [("12/05/2024", "2024-05-12", False)]),
        ("em 12 de maio de 2024", [("12 de maio de 2024", "2024-05-12", False)]),
        ("em 1º de março de 2023", [("1º de março de 2023", "2023-03-01", False)]),
        ("em 8 faturas consecutivas", [("8", "8", False)]),
        ("durante oito meses", [("oito", "8", True)]),
        ("Vinte e cinco pessoas viram", [("Vinte e cinco", "25", True)]),
        ("por 6 longos anos", [("6", "6", False)]),
        ("em 5 (cinco) dias", [("5", "5", False), ("cinco", "5", True)]),
        ("de quarenta salários mínimos", [("quarenta", "40", True)]),
        ("em 1.200 parcelas", [("1.200", "1200", False)]),
        ("(8 × R$ 49,90)", [("8", "8", False), ("R$ 49,90", "49.9", False)]),
        ("12 x R$ 10,00", [("12", "12", False), ("R$ 10,00", "10", False)]),
        # Brief 061: todo número em algarismo, com unidade ou sem ela.
        ("tinha 78 empregados", [("78", "78", False)]),
        ("ouviu 13 testemunhas.", [("13", "13", False)]),
        ("em 2024, foi demitido", [("2024", "2024", False)]),
        ("de 9 e 13 anos", [("9", "9", False), ("13", "13", False)]),
        ("entre 10 e 15 dias", [("10", "10", False), ("15", "15", False)]),
        ("das 8h às 18h", [("8", "8", False), ("18", "18", False)]),
        ("às 22h15, na praça", [("22", "22", False), ("15", "15", False)]),
        ("aos 0min12s", [("0", "0", False), ("12", "12", False)]),
        ("férias de 8/12", [("8", "8", False), ("12", "12", False)]),
        ("de 0,6 hectare", [("0,6", "0.6", False)]),
        ("a 1.700 quilômetros", [("1.700", "1700", False)]),
        ("o lote 14-A", [("14", "14", False)]),
        ("guardado a 5 °C", [("5", "5", False)]),
        ("no total de 11.", [("11", "11", False)]),
        ("tem 19 mil habitantes", [("19 mil", "19000", False)]),
        ("são 2 milhões de votos", [("2 milhões", "2000000", False)]),
        ("com treze testemunhas", [("treze", "13", True)]),
        ("os dois requisitos", [("dois", "2", True)]),
        ("(oito meses)", [("oito", "8", True)]),
        ("em três (3) vias", [("três", "3", True), ("3", "3", False)]),
        ("as **duas** partes", [("duas", "2", True)]),
    ],
)
def test_cada_forma_e_candidata(
    buscador: Buscador, texto: str, esperado: list[tuple[str, str, bool]]
) -> None:
    assert _achados(buscador, texto) == esperado


UNIDADES = """dias meses anos horas minutos semanas parcelas faturas prestações vezes salários
medidas pessoas"""


@pytest.mark.parametrize("unidade", UNIDADES.split())
def test_cada_unidade_do_brief(buscador: Buscador, unidade: str) -> None:
    assert _achados(buscador, f"foram 3 {unidade}.") == [("3", "3", False)]


def test_o_mesmo_valor_em_duas_formas(buscador: Buscador) -> None:
    a, b, c = buscador.achar("R$ 10 mil, ou R$ 10.000,00, ou dez mil reais")
    assert a.valor == b.valor == c.valor
    assert {a.tipo, b.tipo, c.tipo} == {"reais"}


# 1, o que fica fora -----------------------------------------------------------------------


@pytest.mark.parametrize(
    "texto",
    [
        "conforme o art. 42 do CDC",
        "os arts. 291 e 292, VI, do Código de Processo Civil",
        "comprovante anexo (doc. 3)",
        "faturas e extratos (docs. 5 e 6)",
        "a Súmula 479 do STJ",
        "1. Desde então, a linha está ativa.",
        "2. Documento de identidade e CPF do autor;",
        "## 3. Dos Pedidos",
        "a Lei nº 8.078, de 11 de setembro de 1990, protege",
        "a Lei nº 7.210, de 11 de julho de 1984, diz",
        "o REsp 1.234.567/SP, julgado em 10/10/2019, decidiu",
        "em [PRAZO DE 15 DIAS], pagar [VALOR DE R$ 10,00]",
        "o processo tramita na 3ª Vara",
        "na oitava fatura",
        "uma vez que a ré confessou",
        # Brief 061
        "art. 42",
        "Lei 8.078/90",
        "doc. 3",
        "1. Os fatos",
        "na primeira audiência",
        "o art. 39, III, do CDC – Lei 8.078/90",
        "nos termos do Código Civil – Lei 10.406/2002",
        "a Constituição Federal de 1988 e a CF/1988",
        "o art. 5º, II, da Constituição Federal de 1988",
        "a Constituição de 1988 e o Código Civil de 1916",
        "o Código de Processo Civil de 2015",
        "a lei de 2026 e os decretos de 2025",
        "as Súmulas 43 e 54 do STJ",
        "as Súmulas 227, 362 e 475",
        "os Enunciados 11, 12 e 13 do CRPS",
        'a pensão é vitalícia (art. 77, § 2º, V, "c", 6, da Lei 8.213/1991)',
        '(arts. 33, § 2º, "c", e 44 do Código Penal – Decreto-Lei 2.848/40)',
        "as contas vêm depois (§ 11), com a ressalva dos §§ 13 e 14",
        "o 13º salário e a 44ª semanal",
        "uma testemunha e um acordo",
        "eram vinte e cinco.",
        "medida em m2",
    ],
)
def test_fica_fora(buscador: Buscador, texto: str) -> None:
    assert _achados(buscador, texto) == []


def test_a_exclusao_nao_leva_o_numero_do_caso_que_vem_perto(buscador: Buscador) -> None:
    """Brief 061."""
    texto = (
        'Pela Súmula 43 e em 15 dias, na lista "a", 12 garrafas; a mudança da lei em 2024 '
        "alcança os 3 contratos (§ 2º) e 5 casas."
    )
    assert [c.texto for c in buscador.achar(texto)] == ["15", "12", "2024", "3", "5"]


def test_a_exclusao_so_tira_o_que_e_dela(buscador: Buscador) -> None:
    texto = (
        "1. No prazo do art. 335 do CPC, de 15 dias, o réu pagou R$ 200,00 (doc. 2).\n"
        "30 dias depois, a jurisprudência que fixa R$ 5.000,00 foi citada pelo STJ."
    )
    assert [c.texto for c in buscador.achar(texto)] == ["15", "R$ 200,00", "30", "R$ 5.000,00"]


def test_candidato_diz_o_tipo(buscador: Buscador) -> None:
    lidos: list[Candidato] = buscador.achar("R$ 5,00, 10%, 12/05/2024, 3 dias e 2019")
    assert [c.tipo for c in lidos] == ["reais", "percentual", "data", "quantidade", "ano"]


# Brief 061 ---------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("texto", "tipo"),
    [
        ("em 1900", "ano"),
        ("desde 2099", "ano"),
        ("em 1899", "quantidade"),
        ("em 2100", "quantidade"),
        ("há 2000 dias", "quantidade"),
        ("são 2.024 nomes", "quantidade"),
    ],
)
def test_ano_solto_tem_tipo_proprio(buscador: Buscador, texto: str, tipo: str) -> None:
    [achado] = buscador.achar(texto)
    assert achado.tipo == tipo


def test_numero_em_celula_de_tabela(buscador: Buscador) -> None:
    texto = "| Cargo | Vagas |\n|---|---|\n| Professora | 20 |\n| **Total** | **34** |"
    assert [c.texto for c in buscador.achar(texto)] == ["20", "34"]
