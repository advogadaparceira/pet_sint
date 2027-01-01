"""Brief 050: a leitura exata de cada parte citada, para a conferência na fonte oficial."""

from __future__ import annotations

import pytest

from exportacao import dispositivos


def lidas(texto: str) -> list[str]:
    achadas = []
    for c in dispositivos.ler(texto, []):
        achadas += [
            "|".join(x for x in (p.artigo, p.paragrafo, p.inciso or "", p.alinea or "") if x)
            for p in c.partes
        ] or ["?"]
    return [x.replace("|caput", "") for x in achadas]


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("art. 319, II, e §§ 1º a 3º", "319|II 319|1 319|2 319|3"),
        ("arts. 319, III, e 330, § 1º;", "319|III 330|1"),
        ("arts. 319, IV, 322 a 325, 141 e 492", "319|IV 322 323 324 325 141 492"),
        ("art. 899, §§ 1º, 9º e 10; TST", "899|1 899|9 899|10"),
        ("arts. 219, 1.003, §§ 5º e 6º", "219 1003|5 1003|6"),
        ("arts. 357, §§ 4º e 6º, e 450", "357|4 357|6 450"),
        ("arts. 487, III, b, 515, II e III, e 725, VIII", "487|III|b 515|II 515|III 725|VIII"),
        ("arts. 524 e 798, I, b", "524 798|I|b"),
        ("art. 897, a e § 1º", "897|a 897|1"),
        ("arts. 3º-A a 5º", "3-A 4 5"),
        ("arts. 46, 50 e 197-A a 197-C", "46 50 197-A 197-B 197-C"),
        ("art. 4º, I a V)", "4|I 4|II 4|III 4|IV 4|V"),
        ("art. 896, § 1º-A", "896|1-A"),
        ("arts. 995, parágrafo único, 1.012, §§ 3º e 4º, e 1.019, I", None),
        ("art. 305, parágrafo único, o juiz decide", "305|unico"),
        ("art. 5º, a lei manda", "5"),
        ("arts. 86 e seguintes", "86"),
        ("art. 523, § 1º, e multa", "523|1"),
        ("art. 5º, § 1º, 2º", "?"),
        ("arts. 10, §§ 1º e 2º, 5º", "?"),
        ("art. 900 a 100", "?"),
        ("art. 5º c/c 7º", "?"),
    ],
)
def test_cada_parte(texto: str, esperado: str | None) -> None:
    if esperado is None:
        esperado = "995|unico 1012|3 1012|4 1019|I"
    assert lidas(texto) == esperado.split()


def test_o_paragrafo_fora_do_artigo_nao_se_perde() -> None:
    texto = "O § 3º do art. 14 e o inciso II do art. 6º"
    soltos = dispositivos.fora_do_artigo(texto, dispositivos.ler(texto, []))
    assert [m.group() for m in soltos] == ["§ 3º", "inciso II"]
