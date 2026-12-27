"""Teste de aceite do brief 060: os números que o programa separa para virar campo."""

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
        "o processo tramita na 3ª Vara, sala 12",
        "na oitava fatura",
        "uma vez que a ré confessou",
    ],
)
def test_fica_fora(buscador: Buscador, texto: str) -> None:
    assert _achados(buscador, texto) == []


def test_a_exclusao_so_tira_o_que_e_dela(buscador: Buscador) -> None:
    texto = (
        "1. No prazo do art. 335 do CPC, de 15 dias, o réu pagou R$ 200,00 (doc. 2).\n"
        "30 dias depois, a jurisprudência que fixa R$ 5.000,00 foi citada pelo STJ."
    )
    assert [c.texto for c in buscador.achar(texto)] == ["15", "R$ 200,00", "30", "R$ 5.000,00"]


def test_candidato_diz_o_tipo(buscador: Buscador) -> None:
    lidos: list[Candidato] = buscador.achar("R$ 5,00, 10%, 12/05/2024 e 3 dias")
    assert [c.tipo for c in lidos] == ["reais", "percentual", "data", "quantidade"]
