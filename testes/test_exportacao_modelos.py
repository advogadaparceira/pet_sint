"""Teste de aceite do brief 050: os modelos formais, e qual vale para cada componente."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from exportacao import modelos
from exportacao.modelos import ErroDosModelos, ModeloFormal, SemModelo, modelo_do_componente
from fabrica.comum.formatos import ROTULO_POR_NOME

TODOS = modelos.ler_modelos()
INICIAL, EMBARGOS, MANIFESTACAO = ROTULO_POR_NOME.values()
JUIZADO = "Juizado Especial Cível (Lei 9.099/1995)"
COMUM = "Procedimento comum, vara cível"
AUTORA = "[NOME DA PARTE AUTORA], já qualificada, na ação contra [NOME DA PARTE RÉ],"
RE = "[NOME DA PARTE RÉ], já qualificada, na ação de [NOME DA PARTE AUTORA],"


def escolher(codigo: str, tipo: str, **resto: str) -> str:
    achado = modelo_do_componente(codigo, tipo=tipo, modelos=TODOS, **resto)
    return achado.id if isinstance(achado, ModeloFormal) else f"sem modelo: {achado.motivo}"


def test_os_modelos_do_brief() -> None:
    assert len(TODOS) == 22 and len({m.id for m in TODOS}) == 22
    por_id = {m.id: m for m in TODOS}
    assert por_id["C08-assinatura"].texto == "[NOME DO ADVOGADO]\n[OAB/UF Nº]"
    assert por_id["C05-inicial-juizado"].texto == (
        "vem, com fundamento no art. 14 da Lei 9.099/1995 e no art. 319 do Código de Processo "
        "Civil – Lei 13.105/2015, propor [NOME DA AÇÃO]"
    )
    assert por_id["C07-local-data"].campos == ["[LOCAL]", "[DATA]"]
    assert por_id["C01-juizado"].tipos == [INICIAL, MANIFESTACAO]
    assert {m.id for m in TODOS if m.geral} == {
        *("C01-geral", "C02-processo", "C05-geral", "C06-demais", "C07-local-data"),
        *("C08-assinatura", "C10-intimacao"),
    }
    assert all(m.tipos == [] for m in TODOS if m.geral)


def test_campo_repetido_sai_uma_vez_e_na_ordem() -> None:
    m = ModeloFormal(id="x", codigo="C02", quando="q", geral=True, tipos=[], texto="[B] [A] [B]")
    assert m.campos == ["[B]", "[A]"]


@pytest.mark.parametrize(
    ("tipo", "rito", "variante", "texto", "esperados"),
    [
        (
            INICIAL,
            JUIZADO,
            "C04-especiais",
            "[NOME DA PARTE AUTORA], [QUALIFICAÇÃO DA PARTE AUTORA],",
            {
                **{"C01": "C01-juizado", "C03": "C03-autora-inicial"},
                **{"C04": "C04-especiais-inicial", "C05": "C05-inicial-juizado"},
                **{"C06": "C06-inicial", "C09": "C09-inicial"},
            },
        ),
        (
            EMBARGOS,
            COMUM,
            "C04-gerais",
            RE,
            {
                **{"C01": "C01-vara-civel", "C03": "C03-re-processo"},
                **{"C04": "C04-gerais-processo", "C05": "C05-embargos", "C06": "C06-demais"},
            },
        ),
        (
            MANIFESTACAO,
            JUIZADO,
            "C04-gerais",
            AUTORA,
            {
                **{"C01": "C01-juizado", "C03": "C03-autora-processo"},
                **{"C04": "C04-gerais-processo", "C05": "C05-manifestacao-ar", "C06": "C06-demais"},
            },
        ),
    ],
)
def test_cada_componente_da_base_tem_um_modelo(
    tipo: str, rito: str, variante: str, texto: str, esperados: dict[str, str]
) -> None:
    unicos = {"C02": "C02-processo", "C07": "C07-local-data"}
    unicos |= {"C08": "C08-assinatura", "C10": "C10-intimacao"}
    for codigo, id_ in (esperados | unicos).items():
        achado = escolher(codigo, tipo, rito=rito, variante=variante, texto=texto)
        assert achado == id_, codigo


def test_o_rito_vale_mais_que_o_tipo_no_enderecamento() -> None:
    assert escolher("C01", EMBARGOS, rito=JUIZADO) == "C01-juizado"
    assert escolher("C01", EMBARGOS, rito="juizado_especial_civel") == "C01-juizado"
    assert escolher("C01", "Recurso Especial", rito="recurso ao STJ") == "C01-geral"


def test_sem_modelo_nunca_escolhe_um_parecido() -> None:
    for codigo, tipo, resto in (
        ("C03", INICIAL, {"texto": "O autor, já qualificado,"}),  # sem o marcador da parte
        ("C03", "Recurso Especial", {"texto": AUTORA}),
        ("C04", EMBARGOS, {}),  # sem variante
        ("C04", EMBARGOS, {"variante": "C04-outra"}),
        ("C09", EMBARGOS, {}),
        ("C11", INICIAL, {}),
    ):
        achado = modelo_do_componente(codigo, tipo=tipo, modelos=TODOS, **resto)
        assert isinstance(achado, SemModelo) and codigo in achado.motivo, (codigo, achado)
    dois = [*TODOS, TODOS[0].model_copy(update={"id": "C01-outro"})]
    achado = modelo_do_componente("C01", tipo=INICIAL, rito=JUIZADO, modelos=dois)
    assert isinstance(achado, SemModelo) and "C01-outro" in achado.motivo


def test_arquivo_com_id_repetido_e_recusado(tmp_path: Path) -> None:
    dados = json.loads((modelos.DADOS / modelos.MODELOS).read_text("utf-8"))
    dados["modelos"].append(dados["modelos"][0])
    (tmp_path / modelos.MODELOS).write_text(json.dumps(dados), "utf-8")
    with pytest.raises(ErroDosModelos, match="C01-juizado"):
        modelos.ler_modelos(tmp_path)
