"""Teste de aceite do brief 047, parte f: `scripts/conferir_normas.py`, com páginas falsas."""

from __future__ import annotations

import datetime
import json
import shutil
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))

import conferir_normas as cn  # noqa: E402

HOJE = datetime.date(2026, 12, 25)
CPC = "https://www.planalto.gov.br/cpc.htm"
CP = "https://www.planalto.gov.br/cp.htm"
FORA = "https://www.planalto.gov.br/fora.htm"
PDF = "https://www.planalto.gov.br/lei.pdf"
PAGINA_CPC = """<html><head><title>Art. 777. Título</title></head><body>
<p>Art. 300. A tutela de urgência será concedida quando houver
   elementos&nbsp;que evidenciem a &#8220;probabilidade&#8221; do direito.</p>
<p>§ 1<sup><u>o</u></sup> Para a concessão, o juiz pode exigir caução.</p>
<p><strike>§ 2º A tutela antiga.</strike></p>
<p>Art. 319. A petição inicial indicará:</p>
<p>I - o juízo;</p><p>II – os nomes; a) prenome; b) domicílio;</p>
<p>III - (Revogado pela Lei nº 1, de 2020);</p>
<p>Art. 400. (Revogado pela Lei nº 1, de 2020)</p>
<p><s>Art. 500. Texto antigo.</s></p>
<p>Art. 1.022. Cabem embargos:</p><p>Parágrafo único. Considera-se omissa:</p><p>I - x;</p>
<p>Art. 1.023-A. Artigo com letra.</p>
</body></html>"""
INICIO = {
    CPC: PAGINA_CPC.encode("cp1252"),
    CP: "<p>Página em manutenção.</p>".encode(),
    PDF: b"%PDF-1.7 Art. 1. x",
}


class Rede:
    """A internet falsa: conta os pedidos e as esperas."""

    def __init__(self) -> None:
        self.paginas = dict(INICIO)
        self.pedidos: list[str] = []
        self.esperas: list[float] = []

    def baixar(self, endereco: str) -> bytes:
        self.pedidos.append(endereco)
        if endereco not in self.paginas:
            raise OSError("não abriu")
        return self.paginas[endereco]


@pytest.fixture
def raiz(tmp_path: Path) -> Path:
    for nome in ("tabela_normas.json", "formas_de_norma.json"):
        destino = tmp_path / "dados/normas" / nome
        destino.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(RAIZ / "dados/normas" / nome, destino)
    return tmp_path


def rodar(raiz: Path, rede: Rede, *argumentos: str) -> tuple[int, dict[str, str]]:
    """O código de saída e o texto de cada lista do relatório mais novo."""
    codigo = cn.executar(argumentos, raiz, rede.baixar, rede.esperas.append, lambda: HOJE)
    achados = sorted(
        (raiz / "saida/normas_oficiais/2026-12-25").glob("relatorio*.md"),
        key=lambda p: (len(p.name), p.name),
    )
    listas = {}
    if achados:
        for parte in achados[-1].read_text("utf-8").split("\n## ")[1:]:
            titulo, _, resto = parte.partition("\n")
            listas[titulo] = resto
    return codigo, listas


def situacao(pagina: cn.Pagina, artigo: str, paragrafo: str = "caput", *resto: str) -> str:
    return pagina.situacao(cn.Citada(artigo, paragrafo, *resto))[0]


# A página --------------------------------------------------------------------


def test_leitura_da_pagina() -> None:
    p = cn.ler_pagina(INICIO[CPC])
    for certa in (
        ("300", "caput"),
        ("300", "1"),
        ("319", "caput", "I"),
        ("319", "caput", "II", "b"),
        ("1022", "unico", "I"),
        ("1023-A", "caput"),
    ):
        assert situacao(p, *certa) == cn.CONFIRMADA, certa
    for ausente in (
        ("999", "caput"),
        ("777", "caput"),
        ("300", "9"),
        ("319", "caput", "XV"),
        ("319", "caput", "II", "z"),
        ("1023", "caput"),
    ):
        assert situacao(p, *ausente) == cn.NAO_EXISTE, ausente
    for caida in (("400", "caput"), ("319", "caput", "III"), ("500", "caput"), ("300", "2")):
        assert situacao(p, *caida) == cn.REVOGADA, caida


def test_redacao_antiga_riscada_nao_conta_e_a_nova_conta() -> None:
    p = cn.ler_pagina(
        b"<p><strike>Art. 10. Antiga, com a palavra velha.</strike></p><p>Art. 10. Nova.</p>"
    )
    assert situacao(p, "10") == cn.CONFIRMADA
    assert p.tem_o_texto("Nova.") and not p.tem_o_texto("palavra velha")
    # Etiqueta de parágrafo dentro do riscado não termina o riscado.
    p = cn.ler_pagina(b"<p>Art. 1. A</p><strike><p>Art. 2. B</p><p>Art. 3. C</p></strike>")
    assert situacao(p, "3") == cn.REVOGADA
    p = cn.ler_pagina(b'<p>Art. 1. A</p><p style="text-decoration: line-through">Art. 2. B</p>')
    assert situacao(p, "2") == cn.REVOGADA
    p = cn.ler_pagina(b'<p>Art. 1. A<p style="text-decoration: line-through">Art. 2. B<p>Art. 3. C')
    assert (situacao(p, "2"), situacao(p, "3")) == (cn.REVOGADA, cn.CONFIRMADA)


def test_espacos_tracos_e_aspas_nao_contam() -> None:
    p = cn.ler_pagina(INICIO[CPC])
    assert p.tem_o_texto('houver elementos que evidenciem a "probabilidade"  do direito')
    assert p.tem_o_texto("II - os nomes;")
    assert p.tem_o_texto("§ 1º Para a concessão")
    assert not p.tem_o_texto("houver elementos que comprovem")


def test_constituicao_e_adct_sao_lidos_separados() -> None:
    texto = (
        "<p>Art. 5º Todos são iguais.</p><p>ATO DAS DISPOSIÇÕES CONSTITUCIONAIS TRANSITÓRIAS</p>"
        "<p>Art. 97. Precatórios.</p>"
    ).encode()
    assert situacao(cn.ler_pagina(texto), "97") == cn.NAO_EXISTE
    assert situacao(cn.ler_pagina(texto, adct=True), "97") == cn.CONFIRMADA


def test_pagina_sem_artigos_nunca_confirma() -> None:
    for conteudo in (INICIO[CP], INICIO[PDF], b""):
        assert situacao(cn.ler_pagina(conteudo), "1") == cn.NAO_PROVADA


# --tabela -----------------------------------------------------------------------


def _tabela(raiz: Path, *linhas: tuple[str, str, str, str]) -> None:
    """(artigo, parágrafo, texto, fonte)"""
    caminho = raiz / "dados/normas/tabela_normas.json"
    dados = json.loads(caminho.read_text("utf-8"))
    modelo = next(d for d in dados["dispositivos"] if d["diploma"] == "cpc")
    dados["dispositivos"] = [
        {**modelo, "id": f"d{n}", "artigo": a, "paragrafo": p, "texto_vigente": t, "fonte": f}
        for n, (a, p, t, f) in enumerate(linhas)
    ]
    caminho.write_text(json.dumps(dados, ensure_ascii=False), "utf-8")


def test_tabela_com_um_caso_de_cada_lista(raiz: Path) -> None:
    _tabela(
        raiz,
        ("319", "caput", "A petição inicial indicará: (...) II - os nomes;", CPC),
        ("300", "caput", "A tutela será concedida sempre.", CPC),
        ("999", "caput", "Não há.", CPC),
        ("400", "caput", "Texto.", CPC),
        ("300", "§ 1º", "Para a concessão", FORA),
        ("300", "§ 1º", "Para a concessão", CP),
    )
    rede = Rede()
    codigo, listas = rodar(raiz, rede, "--tabela")
    assert codigo == 1
    assert "`d0`" in listas["Confirmada"]
    assert "`d1`" in listas["Não existe"] and "o texto da tabela não está" in listas["Não existe"]
    assert "`d2`" in listas["Não existe"]
    assert "`d3`" in listas["Revogada ou cancelada"]
    assert "`d4`" in listas["Não provada"] and "`d5`" in listas["Não provada"]


def test_uma_pagina_por_vez_com_pausa_e_copia_do_dia(raiz: Path) -> None:
    _tabela(
        raiz,
        ("319", "caput", "A petição inicial indicará:", CPC),
        ("300", "§ 1º", "Para a concessão", f"{CPC}#art300"),
        ("300", "§ 1º", "Para a concessão", FORA),
    )
    rede = Rede()
    assert rodar(raiz, rede, "--tabela")[0] == 0  # não provada não é erro
    assert rede.pedidos == [CPC, FORA] and rede.esperas == [3]
    assert rodar(raiz, rede, "--tabela")[0] == 0
    assert rede.pedidos == [CPC, FORA, FORA]  # só a que não abriu
    pasta = raiz / "saida/normas_oficiais/2026-12-25"
    assert (pasta / "relatorio.md").is_file() and (pasta / "relatorio_2.md").is_file()


# --lotes ------------------------------------------------------------------------


def _lotes(raiz: Path, **peticoes: str) -> Path:
    pasta = raiz / "lotes"
    (pasta / "lote_01").mkdir(parents=True)
    indice = ["id;lote;tipo;area;materia;tese;polo;situacao"]
    for nome, texto in peticoes.items():
        estado = "reprovada" if nome.startswith("R") else "conferida"
        indice.append(f"{nome};01;t;a;m;te;autor;{estado}")
        (pasta / f"lote_01/{nome}.md").write_text(texto, "utf-8")
    indice.append("L99;01;t;a;m;te;autor;conferida")  # sem arquivo
    (pasta / "indice.csv").write_text("\n".join(indice) + "\n", "utf-8")
    normas = [
        "diploma;dispositivo;fonte;data_da_consulta;o_que_diz",
        f"CPC;art. 300;{CPC};2026-12-20;x",
        f"CPP;art. 1;{FORA};2026-12-20;x",
        "STJ;Súmula 387;https://www.stj.jus.br/x.pdf;2026-12-20;x",
    ]
    (pasta / "normas_conferidas.csv").write_text("\n".join(normas) + "\n", "utf-8")
    return pasta


def _precedentes(raiz: Path) -> Path:
    caminho = raiz / "canonico.jsonl"
    linhas = [
        ("STJ:SUMULA:387", "vigente"),
        ("STJ:SUMULA:212", "cancelado"),
        ("STJ:TEMA_REPETITIVO:1061", "alterado"),
        ("STF:TEMA_RG:1043", None),
        ("STF:SUMULA_VINCULANTE:11", "vigente"),
    ]
    caminho.write_text(
        "".join(
            json.dumps({"external_id": i, "situacao": {"convertida": s}}) + "\n" for i, s in linhas
        ),
        "utf-8",
    )
    return caminho


def test_lotes_com_um_caso_de_cada_lista(raiz: Path) -> None:
    pasta = _lotes(
        raiz,
        L01="Pede com base no art. 300 do CPC e no art. 999 do CPC.",
        L02="Conforme o art. 400 do CPC e o art. 999 do CPC. Veja o art. 312 do CPP.",
        L03="Conforme o art. 12. A Lei 99.999/2030 e a Convenção de Montreal regem.",
        R04="Conforme o art. 888 do CPC.",
    )
    rede = Rede()
    codigo, listas = rodar(raiz, rede, "--lotes", str(pasta))
    assert codigo == 1
    assert "CPC, art. 300 |" in listas["Confirmada"]
    assert "CPC, art. 999 |" in listas["Não existe"] and "L01, L02" in listas["Não existe"]
    assert "CPC, art. 400 |" in listas["Revogada ou cancelada"]
    provar = listas["Não provada"]
    for norma in ("CPP, art. 312", "art. 12", "Lei 99.999/2030", "Convenção de Montreal"):
        assert norma in provar, norma
    assert not any("888" in lista for lista in listas.values())  # só as conferidas
    relatorio = raiz / "saida/normas_oficiais/2026-12-25/relatorio.md"
    assert "Petições sem arquivo legível: 1." in relatorio.read_text("utf-8")
    assert "https://www.stj.jus.br/x.pdf" not in rede.pedidos


def test_precedentes_pela_exportacao(raiz: Path) -> None:
    pasta = _lotes(
        raiz,
        L01="Aplica-se a Súmula 387 do STJ e o Tema 1.061 do STJ. Incide a Súmula Vinculante 11.",
        L02="Aplica-se a Súmula 212 do STJ. E a Súmula 9.999 do STJ.",
        L03="Conforme o Tema 1.043 do STF. A Súmula 5 é clara. A Súmula 7 do TNU também.",
    )
    argumentos = ("--lotes", str(pasta), "--precedentes", str(_precedentes(raiz)))
    codigo, listas = rodar(raiz, Rede(), *argumentos)
    assert codigo == 1
    for norma in ("Súmula 387 do STJ", "Tema 1061 do STJ", "Súmula Vinculante 11 do STF"):
        assert norma in listas["Confirmada"], norma
    assert "Súmula 9999 do STJ" in listas["Não existe"]
    assert "Súmula 212 do STJ" in listas["Revogada ou cancelada"]
    for norma in ("Tema 1043 do STF", "Súmula 5 |", "Súmula 7 do TNU"):
        assert norma in listas["Não provada"], norma


def test_sem_a_exportacao_a_sumula_fica_nao_provada(raiz: Path) -> None:
    pasta = _lotes(raiz, L01="Aplica-se a Súmula 387 do STJ.")
    codigo, listas = rodar(raiz, Rede(), "--lotes", str(pasta))
    assert codigo == 0 and "Súmula 387 do STJ" in listas["Não provada"]


def test_varios_numeros_e_tribunal_por_extenso() -> None:
    lidos = cn.precedentes_do_texto(
        "Súmulas 5 e 7 do Superior Tribunal de Justiça; Tema de Repercussão Geral 1.234."
    )
    assert [i for _, i in lidos] == ["STJ:SUMULA:5", "STJ:SUMULA:7", "STF:TEMA_RG:1234"]


# O comando ------------------------------------------------------------------------


def test_argumentos_errados(raiz: Path) -> None:
    rede = Rede()
    assert rodar(raiz, rede)[0] == 2
    assert rodar(raiz, rede, "--tabela", "--precedentes", "x.jsonl")[0] == 2
    assert rodar(raiz, rede, "--lotes", str(raiz / "nada"))[0] == 2
    assert rede.pedidos == []


def test_nao_muda_as_peticoes(raiz: Path) -> None:
    pasta = _lotes(raiz, L01="Pede com base no art. 999 do CPC.")
    antes = {p: p.read_bytes() for p in pasta.rglob("*") if p.is_file()}
    rodar(raiz, Rede(), "--lotes", str(pasta))
    assert {p: p.read_bytes() for p in pasta.rglob("*") if p.is_file()} == antes
