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
        # Brief 065, seção 3.
        ('art. 22, III, "a" e "b", da Lei 11.340/2006', "22|III|a 22|III|b"),
        ('art. 112, VI, "a", "b" e "d", e VIII, da LEP', "112|VI|a 112|VI|b 112|VI|d 112|VIII"),
        ("arts. 19, § 2º, e 22, III, “a” e “c”, da Lei", "19|2 22|III|a 22|III|c"),
        ('art. 593, III, letras "c" e "d", do CPP', "593|III|c 593|III|d"),
        ("arts. 121, caput, e 14, II, do CP", "121 14|II"),
        ("art. 334, §§ 4º, I, e 6º, do CPC", "334|4|I 334|6"),
        ("art. 157, §§ 2º, II e V, e 2º-A, I, do CP", "157|2|II 157|2|V 157|2-A|I"),
        ("arts. 20, § 11-A, e 20-B, I e III, da Lei", "20|11-A 20-B|I 20-B|III"),
        ("art. 334, §§ 4º, I, e 6, do CPC", "?"),
        ("art. 334, § 4º, I, e 6º, do CPC", "?"),
        ('art. 77, § 2º, V, "c", 6, da Lei', "77|2|V|c"),
        ('art. 77, § 2º, II e V, "c", 6, da Lei', "77|2|II 77|2|V|c"),
        ('art. 77, § 2º, V, "c", 6º, da Lei', "?"),
    ],
)
def test_cada_parte(texto: str, esperado: str | None) -> None:
    if esperado is None:
        esperado = "995|unico 1012|3 1012|4 1019|I"
    assert lidas(texto) == esperado.split()


def test_o_item_fica_na_citacao() -> None:
    """Brief 065: o item não entra na norma, mas a citação vai até ele."""
    texto = 'Vitalícia (art. 77, § 2º, V, "c", 6, da Lei 8.213/1991).'
    [lida] = dispositivos.ler(texto, [])
    assert texto[lida.inicio : lida.fim] == 'art. 77, § 2º, V, "c", 6'


def test_o_paragrafo_fora_do_artigo_nao_se_perde() -> None:
    texto = "O § 3º do art. 14 e o inciso II do art. 6º"
    soltos = dispositivos.fora_do_artigo(texto, dispositivos.ler(texto, []))
    assert [m.group() for m in soltos] == ["§ 3º", "inciso II"]
