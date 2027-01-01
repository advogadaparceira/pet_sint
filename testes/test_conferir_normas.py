"""Teste de aceite do brief 047, parte f: `scripts/conferir_normas.py`, com páginas falsas."""

from __future__ import annotations

import datetime
import io
import json
import shutil
import sys
import types
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))

import conferir_normas as cn  # noqa: E402

from exportacao import __main__ as exportacao  # noqa: E402
from exportacao import lista  # noqa: E402
from fabrica import acervo  # noqa: E402
from fabrica.comum.arquivos import Arquivos  # noqa: E402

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


# Brief 063: as páginas do Planalto como elas são ------------------------------------------------


@pytest.mark.parametrize("traco", ["-", "–"])
def test_a_palavra_depois_do_traco_nao_e_letra_do_artigo(traco: str) -> None:
    p = cn.ler_pagina(
        f"<p>Art. 40 {traco} O Juiz suspenderá.</p><p>§ 1º {traco} A petição será lida.</p>"
        f"<p>§ 1º{traco}A O acréscimo.</p><p>§ 2º {traco} E mais.</p>"
        f"<p>Art. 879. A conta.</p><p>Art. 879{traco}A O pagamento.</p>".encode()
    )
    assert list(p.artigos) == ["40", "879", "879-A"]
    assert list(p.artigos["40"][0]) == ["caput", "1", "1-A", "2"]
    assert p.texto(cn.Citada("40", "caput")) == f"{traco} O Juiz suspenderá."
    assert p.texto(cn.Citada("40", "1")) == f"{traco} A petição será lida."
    assert p.texto(cn.Citada("40", "1-A")) == "O acréscimo."
    assert p.texto(cn.Citada("879-A", "caput")) == "O pagamento."


INDICE_DA_CONSTITUICAO = (
    "<p>CONSTITUIÇÃO DA REPÚBLICA FEDERATIVA DO BRASIL DE 1988</p>"
    "<p><a href='#adct'>Ato das Disposições Constitucionais Transitórias</a></p>"
)
CORPO_DA_CONSTITUICAO = (
    "<p>Art. 5º Todos são iguais.</p><p>Art. 93. Lei complementar disporá:</p>"
    "<p>VIII - o ato de remoção;</p><p>IX todos os julgamentos serão públicos;</p>"
    "<p>X - as decisões, na forma do inciso IX todos os dias;</p><p>Art. 200. Ao sistema.</p>"
)
ADCT = (
    "<p>ATO DAS DISPOSIÇÕES CONSTITUCIONAIS TRANSITÓRIAS</p>"
    "<p>Art. 5º Não se aplica.</p><p>Art. 97. Precatórios.</p>"
)


def test_o_link_do_adct_no_indice_nao_e_o_comeco_dele() -> None:
    conteudo = (INDICE_DA_CONSTITUICAO + CORPO_DA_CONSTITUICAO + ADCT).encode()
    constituicao, adct = cn.ler_pagina(conteudo), cn.ler_pagina(conteudo, adct=True)
    assert list(constituicao.artigos) == ["5", "93", "200"]
    assert list(adct.artigos) == ["5", "97"]
    quinto = cn.Citada("5", "caput")
    assert constituicao.texto(quinto) == "Todos são iguais."
    assert adct.texto(quinto) == "Não se aplica."
    assert situacao(adct, "200") == cn.NAO_EXISTE
    assert situacao(constituicao, "97") == cn.NAO_EXISTE


@pytest.mark.parametrize("comeco", ["", INDICE_DA_CONSTITUICAO])
def test_sem_o_titulo_do_adct_nenhum_artigo_dele_se_confirma(comeco: str) -> None:
    conteudo = (comeco + CORPO_DA_CONSTITUICAO).encode()
    adct = cn.ler_pagina(conteudo, adct=True)
    assert adct.artigos == {}
    assert {situacao(adct, n) for n in ("5", "93", "200")} == {cn.NAO_PROVADA}
    assert list(cn.ler_pagina(conteudo).artigos) == ["5", "93", "200"]


def test_inciso_sem_traco_so_no_comeco_da_linha() -> None:
    p = cn.ler_pagina(CORPO_DA_CONSTITUICAO.encode())
    assert p.texto(cn.Citada("93", "caput", "VIII")) == "o ato de remoção;"
    assert p.texto(cn.Citada("93", "caput", "IX")) == "todos os julgamentos serão públicos;"
    assert p.texto(cn.Citada("93", "caput", "X")).endswith("do inciso IX todos os dias;")
    # No meio da linha, nem depois da pontuação; e palavra em maiúscula não é inciso.
    p = cn.ler_pagina(
        b"<p>Art. 1. (...) no inciso IX todos; X os demais.</p><p>II Dos Bens</p><p>V - y</p>"
    )
    assert situacao(p, "1", "caput", "V") == cn.CONFIRMADA
    for fora in ("IX", "X", "II"):
        assert situacao(p, "1", "caput", fora) == cn.NAO_EXISTE, fora


def test_pagina_sem_artigos_nunca_confirma() -> None:
    for conteudo in (INICIO[CP], b""):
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


# O relatório em dados e --lista (brief 050) --------------------------------------------


def _dados(raiz: Path, nome: str = "relatorio.json") -> lista.RelatorioDasNormas:
    texto = (raiz / "saida/normas_oficiais/2026-12-25" / nome).read_text("utf-8")
    return lista.RelatorioDasNormas.model_validate_json(texto)


def test_o_json_tem_as_mesmas_listas_com_link_data_e_texto(raiz: Path) -> None:
    _tabela(raiz, ("300", "§ 1º", "Para a concessão", CPC), ("999", "caput", "Não há.", CPC))
    rodar(raiz, Rede(), "--tabela")
    rodar(raiz, Rede(), "--tabela")
    dados = _dados(raiz, "relatorio_2.json")
    assert dados == _dados(raiz)
    assert (dados.escopo, list(dados.listas)) == (["tabela"], list(cn.LISTAS))
    [certa] = dados.listas["confirmada"]
    assert (certa.link, certa.data) == (CPC, HOJE)
    assert certa.texto_oficial == "Para a concessão, o juiz pode exigir caução."
    [errada] = dados.listas["não existe"]
    assert "999" in errada.norma and errada.texto_oficial == ""


LEIS = {
    "https://www.planalto.gov.br/l13105.htm": ("LEI Nº 13.105, DE 16 DE MARÇO DE 2015.", 1100),
    "https://www.planalto.gov.br/l9099.htm": ("LEI Nº 9.099, DE 26 DE SETEMBRO DE 1995.", 97),
    # O endereço que os lotes dão para a Lei 8.245/1991 abre outra lei.
    "https://www.planalto.gov.br/l8245.htm": ("LEI Nº 8.009, DE 29 DE MARÇO DE 1990.", 90),
}


def _com_a_lista(raiz: Path, rede: Rede) -> Path:
    """Os dados de verdade, com páginas de lei inventadas."""
    shutil.copytree(RAIZ / "dados", raiz / "dados", dirs_exist_ok=True)
    shutil.copytree(RAIZ / "config", raiz / "config")
    for endereco, (titulo, ultimo) in LEIS.items():
        artigos = "".join(
            f"<p>Art. {n}. Texto {n}:</p>"
            + "".join(f"<p>{x} - inciso;</p>" for x in ("I", "II", "III", "IV", "V", "VI", "VII"))
            + "".join(f"<p>§ {p}º Parágrafo {p}.</p>" for p in range(1, 4))
            for n in range(1, ultimo)
        )
        rede.paginas[endereco] = f"<p>{titulo}</p><p>Vide Lei nº 1, de 2020</p>{artigos}".encode()
    lotes = raiz / "lotes"
    lotes.mkdir()
    linhas = ["diploma;dispositivo;fonte;data_da_consulta;o_que_diz"]
    linhas += [
        f"{nome};art. 1;https://www.planalto.gov.br/{pagina}.htm;2026-12-20;x"
        for nome, pagina in (("CPC", "l13105"), ("Lei 9.099/1995", "l9099"))
    ]
    linhas.append("Lei 8.245/1991;art. 1;https://www.planalto.gov.br/l8245.htm;2026-12-20;x")
    linhas.append("Lei 5.478/1968;art. 2;https://www.exemplo.com/l5478.htm;2026-12-20;x")
    (lotes / "normas_conferidas.csv").write_text("\n".join(linhas) + "\n", "utf-8")
    config = raiz / "config/config.toml"
    texto = config.read_text("utf-8")
    assert "~/github/pet_sint_lotes" in texto
    config.write_text(texto.replace("~/github/pet_sint_lotes", str(lotes)), "utf-8")
    return lotes


def test_lista_confere_os_campos_e_o_comando_lista_usa(raiz: Path) -> None:
    rede = Rede()
    _com_a_lista(raiz, rede)
    argumentos = ("--lista", "--precedentes", str(_precedentes(raiz)))
    assert rodar(raiz, rede, *argumentos)[0] == 1
    dados = _dados(raiz)
    assert dados.escopo == ["lista"]
    situacao_ = {x.norma: (s, x) for s, linhas in dados.listas.items() for x in linhas}
    achada, linha = situacao_["Lei 13.105/2015, art. 319, III"]
    assert achada == "confirmada" and "C11.fundamento" in linha.onde
    assert linha.link.endswith("/l13105.htm") and linha.texto_oficial == "inciso;"
    assert situacao_["Lei 8.245/1991, art. 59"][1].motivo == cn.OUTRA_LEI
    assert situacao_["Lei 5.478/1968, art. 2º"][1].motivo == cn.SEM_ENDERECO  # não é oficial
    assert not any("exemplo.com" in x for x in rede.pedidos)
    assert situacao_["Súmula 309 do STJ"][0] == "não existe"  # não está na exportação falsa
    assert all(not x.chave for x in dados.listas["não provada"] if "sem dizer" in x.norma)
    # Do relatório para a lista: campo todo confirmado sai inteiro; os outros, vazios.
    tela: list[str] = []
    assert exportacao.executar(["lista"], Arquivos(raiz), tela.append) == 0, tela
    [arquivo] = (raiz / "saida/exportacoes").glob("lista_*/componentes_petition.yaml")
    elementos = {e["codigo"]: e for e in json.loads(arquivo.read_text("utf-8"))["elementos"]}
    assert elementos["C15"]["fundamento"] == "CPC – Lei 13.105/2015, art. 319, VI"
    assert elementos["C29"]["fundamento"] == ""
    assert elementos["C29"]["campos_retirados"] == ["fundamento"]


def test_lista_sem_a_pasta_dos_lotes_avisa(raiz: Path, capsys: pytest.CaptureFixture[str]) -> None:
    lotes = _com_a_lista(raiz, Rede())
    (lotes / "normas_conferidas.csv").unlink()
    assert rodar(raiz, Rede(), "--lista")[0] == 0
    assert "não achei" in capsys.readouterr().out
    assert _dados(raiz).listas["confirmada"] == []


@pytest.mark.parametrize(
    ("cabecalho", "lei", "serve"),
    [
        ("DECRETO-LEI N.º 5.452, DE 1º DE MAIO DE 1943", "decreto-lei 5452 1943", True),
        ("Casa Civil<br>LEI COMPLEMENTAR Nº 64,<br>DE 18 DE MAIO DE 1990", "lei 64 1990", False),
        ("LEI COMPLEMENTAR Nº 64, DE<br>18 DE MAIO DE 1990", "lei complementar 64 1990", True),
        (
            "CONSTITUIÇÃO DA REPÚBLICA FEDERATIVA DO BRASIL DE 1988",
            "constituicao federal de 1988",
            True,
        ),
        ("LEI Nº 8.078, DE 11 DE MAIO DE 1990. Vide Lei 9.099, de 1995", "lei 9099 1995", False),
        ("Página não encontrada", "lei 9099 1995", False),
    ],
)
def test_a_pagina_tem_de_ser_a_da_lei(cabecalho: str, lei: str, serve: bool) -> None:
    pagina = cn.ler_pagina(f"<p>{cabecalho}</p><p>Art. 1º Texto.</p>".encode())
    assert cn.e_da_lei(pagina, lei) is serve


# Brief 051: os endereços das leis que faltavam ----------------------------------------------------

LEI_DA_ACAO_POPULAR = "https://www.planalto.gov.br/ccivil_03/leis/l4717.htm"


def test_os_enderecos_novos_vem_depois_dos_que_ja_existiam(raiz: Path) -> None:
    lotes = _com_a_lista(raiz, Rede())
    avulsos = cn.EnderecosOficiais.model_validate_json(cn.ENDERECOS.read_text("utf-8")).enderecos
    assert len({x.lei for x in avulsos}) == len(avulsos) == 23
    leitor = lista.Leitor(Arquivos(raiz))
    tabela = cn.TabelaNormas.model_validate_json(
        (raiz / "dados/normas/tabela_normas.json").read_text("utf-8")
    )
    linhas = cn._csv(lotes / "normas_conferidas.csv")
    antes = cn.paginas_das_leis(leitor, tabela, linhas)
    repetido = cn.EnderecoOficial(lei="Lei 9.099/1995", endereco=CP, data=HOJE)
    depois = cn.paginas_das_leis(leitor, tabela, linhas, [*avulsos, repetido])
    assert all(depois[lei][: len(paginas)] == paginas for lei, paginas in antes.items())
    assert depois["lei 9099 1995"] == [*antes["lei 9099 1995"], CP]
    assert all(depois[leitor.lei([x.lei])] == [x.endereco] for x in avulsos)


def test_o_endereco_novo_nao_confirma_sozinho(raiz: Path) -> None:
    """Aceite 12: com a página da lei, confirma; com a de outra ou sem abrir, não prova."""

    def situacao_da_lei(rede: Rede) -> dict[str, str]:
        rodar(raiz, rede, "--lista")
        nome = max((raiz / "saida/normas_oficiais/2026-12-25").glob("*.json")).name
        shutil.rmtree(raiz / "saida/normas_oficiais/2026-12-25/paginas")
        return {
            x.motivo: s
            for s, linhas in _dados(raiz, nome).listas.items()
            for x in linhas
            if x.chave.startswith("lei 4717 1965")
        }

    rede = Rede()
    _com_a_lista(raiz, rede)
    assert situacao_da_lei(rede) == {"a página não abriu (OSError)": "não provada"}
    artigos = "".join(f"<p>Art. {n}. Texto.</p><p>§ 3º Outro.</p>" for n in range(1, 30))
    rede.paginas[LEI_DA_ACAO_POPULAR] = f"<p>LEI Nº 4.348, DE 1964.</p>{artigos}".encode()
    assert situacao_da_lei(rede) == {cn.OUTRA_LEI: "não provada"}
    rede.paginas[LEI_DA_ACAO_POPULAR] = f"<p>LEI Nº 4.717, DE 1965.</p>{artigos}".encode()
    assert situacao_da_lei(rede) == {"": "confirmada"}


# --peticoes e o trecho riscado no meio (brief 052) -------------------------------------


def test_trecho_riscado_no_meio_vira_reticencias() -> None:
    """Aceite 7: cada pedaço está, contínuo, na página inteira, com o riscado."""
    pagina = cn.ler_pagina(
        b"<p>Art. 1. O juiz <strike>podera</strike> decidira.</p>"
        b"<p><strike>I - o antigo;</strike></p><p>I - o novo;</p><p>II - outro;</p>"
        b"<p>Art. 2. Tudo inteiro.</p><p><strike>Art. 3. Velho.</strike></p>"
        b"<p><strike>Art. 3. Mais velho.</strike> Art. 3. O novo <s> </s>texto.</p>"
    )
    certo = "O juiz (...) decidira. (...) I - o novo; II - outro;"
    assert pagina.texto(cn.Citada("1", "caput")).lstrip(". ") == certo
    assert pagina.texto(cn.Citada("1", "caput", "I")) == "o novo;"
    assert pagina.texto(cn.Citada("2", "caput")).lstrip(". ") == "Tudo inteiro."
    assert pagina.texto(cn.Citada("3", "caput")).lstrip(". ") == "O novo texto."
    achatada = "".join(pagina.inteiro.split())
    assert "".join(certo.split()) not in achatada.replace("(...)", "")
    for pedaco in certo.split("(...)"):
        assert "".join(pedaco.split()) in achatada


def test_erro_de_digitacao_da_pagina_nao_apaga_a_norma() -> None:
    """As formas que estão nas páginas do CPP e da CLT: a norma existe."""
    pagina = cn.ler_pagina(
        "<p>Art. 253. Outro.</p><p>Art. 254. O juiz dar-se-á por suspeito:</p>"
        "<p>V - se for credor;</p><p>Vl&nbsp;-&nbsp;se for sócio.</p>"
        "<p>Art. . 255 - Serão insalubres.</p><p>Art . 256 - A perícia.</p>"
        "<p>§ 2º - Arguida em juízo.</p>".encode()
    )
    assert pagina.situacao(cn.Citada("254", "caput", "VI"))[0] == "confirmada"
    assert pagina.texto(cn.Citada("254", "caput", "VI")) == "se for sócio."
    assert pagina.situacao(cn.Citada("255", "caput"))[0] == "confirmada"
    assert pagina.situacao(cn.Citada("256", "2"))[0] == "confirmada"
    assert pagina.situacao(cn.Citada("254", "caput", "VII"))[0] == "não existe"


def test_ordinal_escrito_com_a_letra_no_alto() -> None:
    pagina = cn.ler_pagina(
        "<p>Art. 9<sup>o</sup> Vale o § 1 <sup><u>o</u></sup> do art. 3o"
        " e a <sup>a</sup>.</p>".encode()
    )
    assert pagina.texto(cn.Citada("9", "caput")) == "Vale o § 1 º do art. 3o e a a."


def _com_o_banco(raiz: Path, rede: Rede) -> None:
    """Uma petição dos lotes corrigida, e as páginas de lei inventadas."""
    from testes.apoio_acervo import Lotes

    lotes = _com_a_lista(raiz, rede)
    [pagina] = [x for e, x in rede.paginas.items() if "l13105" in e]
    da_lei = "https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2015/lei/l13105.htm"
    rede.paginas[da_lei] = pagina  # as duas páginas da lei abrem
    normas = (lotes / "normas_conferidas.csv").read_text("utf-8")
    shutil.rmtree(lotes)
    banco = Lotes(lotes)
    (lotes / "normas_conferidas.csv").write_text(normas, "utf-8")
    banco.por("L01_01", ("C12", "Vale o art. 319, III, do CPC – Lei 13.105/2015."))
    banco.por("L01_02", ("C12", "O art. 9999 do CPC – Lei 13.105/2015 e a Súmula 479 do STJ."))
    banco.por("L01_03", ("C12", "STJ, Súmula 479, e o art. 168 da mesma lei."))
    servicos = exportacao.montar_servicos(raiz)
    lido = acervo.ler(servicos)
    p = lido.peticoes["L01_01"]
    lido.trocar(p, p.trechos[0], "Vale o art. 320 do CPC – Lei 13.105/2015.", "c1", "texto_igual")


def test_peticoes_confere_a_versao_atual_do_banco(
    raiz: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    rede = Rede()
    _com_o_banco(raiz, rede)
    assert rodar(raiz, rede, "--peticoes", "--precedentes", str(_precedentes(raiz)))[0] == 1
    dados = _dados(raiz)
    assert dados.escopo == ["peticoes"]
    achadas = {x.norma: (s, x) for s, linhas in dados.listas.items() for x in linhas}
    situacao_, linha = achadas["Lei 13.105/2015, art. 320"]  # a corrigida, e não a original
    assert (situacao_, linha.peticoes) == ("confirmada", ["L01_01"])
    assert not any("art. 319" in x for x in achadas)
    assert achadas["Lei 13.105/2015, art. 9.999"][0] == "não existe"
    [sumula] = [x for _, x in achadas.values() if x.chave == "STJ:SUMULA:479"]
    assert sumula.peticoes == ["L01_02", "L01_03"]
    [solta] = [x for s, x in achadas.values() if s == "não provada" and not x.chave]
    assert "art. 168" in solta.norma and solta.peticoes == ["L01_03"]
    # A cópia do dia serve de novo.
    pedidas = len(rede.pedidos)
    assert rodar(raiz, rede, "--peticoes")[0] == 1
    assert len(rede.pedidos) == pedidas == 2


# Brief 065, seção 1: o título da lei fora do texto oficial -----------------------------------


def _textos(corpo: str, *citadas: tuple[str, ...]) -> list[str]:
    linhas = "".join(f"<p>{x}</p>" for x in corpo.split("\n"))
    pagina = cn.ler_pagina(linhas.encode())
    return [pagina.texto(cn.Citada(*c)).lstrip(". ") for c in citadas]


@pytest.mark.parametrize(
    "cauda",
    [
        "Seção II\nDo Pedido",
        "SEÇÃO II - DO PEDIDO",
        "CAPÍTULO III\nDAS PROVAS\nSeção I\nDisposições Gerais",
        "TÍTULO ÚNICO",
        "Subseção Única\nDo que sobra (ou não).",
        "LIVRO IV\nDos Recursos",
        "SUBTÍTULO II\nDa Empresa",
        "PARTE II\nDo Resto",
        "Parte Especial\nTítulo I\nDos Crimes",
        "Produção de efeitos",
        "(Produção de efeito)",
        "Vigência",
        "(Vigência)",
        "Dano qualificado",
        "Dano qualificado\nVigência\nCAPÍTULO II\nDo Resto",
    ],
)
def test_o_titulo_seguinte_sai_do_fim_de_cada_parte(cauda: str) -> None:
    for corpo, citada, certo in (
        ("Art. 1. O pedido é certo.", ("1", "caput"), "O pedido é certo."),
        ("Art. 1. Caput.\n§ 1º O valor.", ("1", "1"), "O valor."),
        ("Art. 1. São:\nI - um;\nII - dois.", ("1", "caput", "II"), "dois."),
        ("Art. 1. São:\nI - um:\na) letra.", ("1", "caput", "I", "a"), "letra."),
        ("Art. 1. São:\nI - um;\nII - dois.", ("1", "caput"), "São: I - um; II - dois."),
    ):
        assert _textos(f"{corpo}\n{cauda}\nArt. 2. Outro.", citada) == [certo], (corpo, cauda)


def test_o_link_de_vigencia_na_mesma_linha_tambem_sai() -> None:
    """As páginas escrevem "(Incluído pela Lei nº 1, de 2012) Vigência" numa linha só."""
    corpo = (
        "Art. 1. O juiz decide. (Incluído pela Lei nº 1, de 2012) Vigência\nArt. 2. Há vigência\n"
        "Art. 3. É nota da página. (Vigência)"
    )
    assert _textos(corpo, ("1", "caput"), ("2", "caput"), ("3", "caput")) == [
        "O juiz decide. (Incluído pela Lei nº 1, de 2012)",
        "Há vigência",
        "É nota da página. (Vigência)",
    ]


@pytest.mark.parametrize(
    "fim",
    [
        "no Capítulo I do Título X do Livro I.",
        "Capítulo I do Título X, no que couber.",
        "Pena - detenção, de um a seis meses",
        "Pena: multa",
        "O juiz decidirá em cinco dias.",
        "(Redação dada pela Lei nº 1)",
        "II - o segundo, sem ponto",
        "a) a letra, sem ponto",
        "e a parte que continua",
        f"Uma frase longa {'muito longa ' * 12}sem ponto",
    ],
)
def test_o_que_nao_e_titulo_fica(fim: str) -> None:
    [texto] = _textos(f"Art. 1. Aplica-se o disposto:\nI - um;\n{fim}\nArt. 2. x.", ("1", "caput"))
    assert texto.endswith(" ".join(fim.split()))


def test_o_cabecalho_sai_sem_o_menu_do_site_e_sem_o_primeiro_titulo() -> None:
    pagina = cn.ler_pagina(
        "<p>Ir ao conteúdo</p><p>EMENDA CONSTITUCIONAL Nº 141, DE 2026</p><p>Altera o art. 7º.</p>"
        "<p>TÍTULO I</p><p>Do Começo</p><p>Art. 1º Texto.</p>".encode()
    )
    assert pagina.texto_do_cabecalho == "EMENDA CONSTITUCIONAL Nº 141, DE 2026 Altera o art. 7º."


def test_parte_que_e_so_titulo_nao_fica_vazia() -> None:
    assert _textos("Art. 1. Vigência\nArt. 2. x.", ("1", "caput")) == ["Vigência"]


def test_o_titulo_depois_do_trecho_riscado_tambem_sai() -> None:
    pagina = cn.ler_pagina(
        "<p>Art. 1. O juiz <s>pode</s> decide.</p><p><s>Parágrafo único. Velho.</s></p>"
        "<p>Seção II</p><p><s>Do Velho</s></p><p>Do Pedido</p><p>Art. 2. x.</p>".encode()
    )
    assert pagina.texto(cn.Citada("1", "caput")).lstrip(". ") == "O juiz (...) decide."


# Brief 065, seção 2: as páginas que o programa não soube ler ---------------------------------


@pytest.mark.parametrize("codigo", ["utf-16", "utf-16-be", "utf-16-le"])
def test_pagina_em_utf_16(codigo: str) -> None:
    marca = {"utf-16": b"", "utf-16-be": b"\xfe\xff", "utf-16-le": b"\xff\xfe"}[codigo]
    html = "<p>LEI Nº 11.340, DE 7 DE AGOSTO DE 2006.</p><p>Art. 5º Configura violência.</p>"
    pagina = cn.ler_pagina(marca + html.encode(codigo))
    assert cn.e_da_lei(pagina, "lei 11340 2006")
    assert pagina.texto(cn.Citada("5", "caput")) == "Configura violência."


def test_paragrafo_unico_com_hifen() -> None:
    pagina = cn.ler_pagina(
        "<p>Art. 60. Se o plano envolver:</p><p>Parágrafo-único. O objeto estará livre.</p>"
        "<p><s>Parágrafo único. O velho.</s></p>".encode()
    )
    assert pagina.situacao(cn.Citada("60", "unico")) == (cn.CONFIRMADA, "")
    assert "O objeto estará livre." in pagina.texto(cn.Citada("60", "unico"))


CNJ = "https://atos.cnj.jus.br/files/x.pdf"


@pytest.mark.parametrize(
    ("cabecalho", "escrita", "lei", "endereco", "serve"),
    [
        (
            "EMENDA CONSTITUCIONAL Nº 103, DE 12 DE NOVEMBRO DE 2019",
            "EC 103/2019",
            "emenda constitucional 103 2019",
            FORA,
            True,
        ),
        (
            "RESOLUÇÃO - TCU Nº 344, DE 11 DE OUTUBRO DE 2022.",
            "Resolução TCU 344/2022",
            "resolucao 344 2022",
            FORA,
            True,
        ),
        (
            "INSTITUTO NACIONAL<br>INSTRUÇÃO NORMATIVA PRES/INSS Nº 138, DE 10 DE<br>NOVEMBRO "
            "DE 2022 (*)",
            "Instrução Normativa PRES/INSS 138/2022",
            "instrucao normativa 138 2022",
            FORA,
            True,
        ),
        (
            "PORTARIA CONJUNTA MDS/INSS Nº 34, DE 9 DE OUTUBRO DE 2025",
            "Portaria Conjunta MDS/INSS 34/2025",
            "portaria conjunta 34 2025",
            FORA,
            True,
        ),
        (
            "PORTARIA MPS Nº 125, DE 26 DE JANEIRO DE 2026.",
            "Portaria MPS 125/2026",
            "portaria 125 2026",
            FORA,
            True,
        ),
        (
            "INSTRUÇÃO NORMATIVA CONJUNTA Nº 1/SNBA/SENARC/MDS E INSS, DE 25 DE<br>JUNHO DE 2026.",
            "Instrução Normativa Conjunta 1/2026",
            "instrucao normativa 1 2026",
            FORA,
            True,
        ),
        (  # conjunta é outro ato, com o mesmo número
            "INSTRUÇÃO NORMATIVA CONJUNTA Nº 1, DE 25 DE JUNHO DE 2026.",
            "Instrução Normativa 1/2026",
            "instrucao normativa 1 2026",
            FORA,
            False,
        ),
        (  # a alteração vem antes do título
            "Texto compilado a partir da redação dada<br>pela Resolução n. 617/2025.<br>"
            "RESOLUÇÃO Nº 547, DE 22 DE FEVEREIRO DE 2024",
            "Resolução CNJ 547/2024",
            "resolucao 547 2024",
            CNJ,
            True,
        ),
        (  # o órgão por extenso
            "CONSELHO NACIONAL DO MINISTÉRIO PÚBLICO<br>RESOLUÇÃO Nº 181, DE 7 DE AGOSTO DE 2017.",
            "Resolução CNMP 181/2017",
            "resolucao 181 2017",
            FORA,
            True,
        ),
        (  # de outro órgão
            "RESOLUÇÃO Nº 547, DE 22 DE FEVEREIRO DE 2024",
            "Resolução TSE 547/2024",
            "resolucao 547 2024",
            CNJ,
            False,
        ),
        (
            "RESOLUÇÃO Nº 547, DE 22 DE FEVEREIRO DE 2023",
            "Resolução CNJ 547/2024",
            "resolucao 547 2024",
            CNJ,
            False,
        ),
        (
            "PORTARIA MPS Nº 125, DE 26 DE JANEIRO DE 2026. Aprova o Regimento Interno do Conselho "
            "de Recursos da Previdência Social - CRPS.",
            "Regimento Interno do CRPS",
            "regimento interno do crps",
            FORA,
            True,
        ),
        ("Aprova o Regimento Interno do Tribunal.", "", "regimento interno do crps", FORA, False),
    ],
)
def test_o_cabecalho_de_cada_especie(
    cabecalho: str, escrita: str, lei: str, endereco: str, serve: bool
) -> None:
    pagina = cn.ler_pagina(f"<p>{cabecalho}</p><p>Art. 1º Texto.</p>".encode())
    assert cn.e_da_lei(pagina, lei, f"{escrita}, art. 1º", endereco) is serve


# 2.1, o PDF -----------------------------------------------------------------------------------


class _PdfFalso:
    """O `pypdf`, com as páginas separadas por "\\f"."""

    def __init__(self, arquivo: io.BytesIO) -> None:
        texto = arquivo.read().decode("utf-8").removeprefix("%PDF")
        if texto == "ruim":
            raise ValueError("arquivo quebrado")
        self.pages = [types.SimpleNamespace(extract_text=lambda t=t: t) for t in texto.split("\f")]


@pytest.fixture
def com_pypdf(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "pypdf", types.SimpleNamespace(PdfReader=_PdfFalso))  # type: ignore[arg-type]


def _do_pdf(texto: str) -> cn.Pagina:
    pagina = cn.ler_pagina(f"%PDF{texto}".encode())
    assert isinstance(pagina, cn.Pagina)
    return pagina


def test_sem_o_leitor_o_pdf_nao_e_provado(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "pypdf", None)  # importar dá erro, como sem ele
    assert cn.ler_pagina(b"%PDF-1.7 Art. 1. x") == "falta o leitor de PDF"
    linha = cn._na_fonte("X", cn.Citada("1", "caput"), [PDF], cn.Paginas(tmp_path, Rede().baixar))
    assert (linha.situacao, linha.motivo) == (cn.NAO_PROVADA, "falta o leitor de PDF")


@pytest.mark.usefixtures("com_pypdf")
def test_pdf_com_sumario_rodape_e_linha_partida() -> None:
    topo = "MINISTÉRIO DA PREVIDÊNCIA\n"
    pagina = _do_pdf(
        f"{topo}SUMÁRIO\nArt. 75. Da diligência ........ 2\nCAPÍTULO I - DO RECURSO ..... 3\n1\f"
        f"{topo}Aprova o Regimento Interno do Conselho de Recursos da Previdência Social - CRPS.\n"
        "CAPÍTULO I\nDO RECURSO Art. 74. Cabe recurso, nos termos do\n"
        "§ 1º do art. 126 da Lei, e do que está no pré-\njulgado.\n2\f"
        f"{topo}§ 1º O prazo é de trinta\ndias:\nI - corridos; ou\nII - úteis, na forma\n"
        "do regulamento.\nSeção II - Da Diligência\n \nArt. 75. Cabe diligência. \n3"
    )
    assert cn.e_da_lei(pagina, "regimento interno do crps")
    textos = [
        pagina.texto(cn.Citada(*c)).lstrip(". ")
        for c in (("74", "caput"), ("74", "1"), ("74", "1", "II"), ("75", "caput"))
    ]
    assert textos == [
        "Cabe recurso, nos termos do § 1º do art. 126 da Lei, e do que está no pré-julgado.",
        "O prazo é de trinta dias: I - corridos; ou II - úteis, na forma do regulamento.",
        "úteis, na forma do regulamento.",
        "Cabe diligência.",
    ]
    assert situacao(pagina, "76") == cn.NAO_EXISTE


@pytest.mark.usefixtures("com_pypdf")
def test_pdf_com_duas_redacoes_nao_prova() -> None:
    """No PDF não se vê o que está riscado: com duas redações, não se sabe qual vale."""
    pagina = _do_pdf(
        "Art. 1º O antigo.\nI - um;\nII - dois.\nArt. 1º O novo.\nI - um;\n"
        "Art. 2º Um só.\n§ 1º Velho.\n§ 1º Novo.\n§ 2º Certo.\n"
        "§ 3º Morto. (Revogado pela Resolução nº 9, de 2020)"
    )
    assert pagina.situacao(cn.Citada("1", "caput")) == (cn.NAO_PROVADA, cn.DUAS_REDACOES)
    assert pagina.texto(cn.Citada("1", "caput")) == ""
    assert situacao(pagina, "1", "caput", "I") == cn.CONFIRMADA
    assert situacao(pagina, "1", "caput", "II") == cn.NAO_PROVADA
    assert situacao(pagina, "1", "caput", "III") == cn.NAO_EXISTE
    assert situacao(pagina, "2", "1") == cn.NAO_PROVADA
    assert situacao(pagina, "2", "2") == cn.CONFIRMADA
    assert situacao(pagina, "2", "3") == cn.REVOGADA
    assert situacao(pagina, "2") == cn.CONFIRMADA


@pytest.mark.usefixtures("com_pypdf")
def test_pdf_que_nao_se_le_inteiro() -> None:
    assert cn.ler_pagina(b"%PDFruim") == "o PDF não pôde ser lido"
    pagina = _do_pdf("Art. 1º Um.\f \fArt. 3º Três.")  # uma página é só imagem
    assert situacao(pagina, "1") == cn.CONFIRMADA
    assert pagina.situacao(cn.Citada("2", "caput")) == (cn.NAO_PROVADA, cn.PDF_COM_IMAGEM)


# 2.2, as súmulas do CARF e os enunciados do CRPS ------------------------------------------------

CARF = (
    "https://www.gov.br/carf/pt-br/jurisprudencia/sumulas-carf/"
    "sumulas-consolidadas-com-os-acordaos-precedentes"
)
CRPS = "https://www.gov.br/previdencia/enunciados.pdf"
PAGINA_CARF = """<html><body><p>Súmulas do CARF</p>
<p><a>Súmula CARF nº 11</a></p><p><a>Súmula CARF nº 108</a></p>
<h3>Súmula CARF nº 11</h3><p>Aprovada pelo Pleno em 2006</p>
<p>Não se aplica a prescrição intercorrente no processo administrativo fiscal.
<b>(Vinculante, conforme <a>Portaria MF nº 277</a>, de 07/06/2018, DOU de 08/06/2018).</b></p>
<p>Acórdãos Precedentes:</p><p>Acórdão nº 103-21113, de 05/12/2002</p>
<h3>Súmula CARF n° 108</h3><p>Aprovada pela 1ª Turma da CSRF em 03/09/2018</p>
<p>Incidem juros moratórios, à taxa Selic, sobre a multa de ofício.</p>
<p>Acórdãos Precedentes:</p><p>CSRF/04-00.651, que cita a Súmula CARF nº 4.</p>
<h3>Súmula CARF nº 119</h3><p>No caso de multas, a retroatividade é aferida assim.
(Súmula revogada conforme Ata da Sessão Extraordinária de 06/08/2021, DOU de 16/08/2021)</p>
<p>Acórdãos Precedentes:</p><p>x</p>
<h3>Súmula CARF nº 120</h3><p>Não é válida a intimação.</p>
<p>Súmula revogada pela Portaria nº 1, de 2022.</p><p>Acórdãos Precedentes:</p><p>x</p>
<h3>Súmula CARF nº 121</h3><p>Aprovada em 2018. Súmula revisada em 2021.</p>
<p>A isenção vale para a cegueira. (Súmula revisada conforme Ata de 2021, DOU de 2021).
(Efeito vinculante revogado pela Portaria ME nº 9.910, de 17/08/2021).</p>
<p>Acórdãos Precedentes:</p><p>x</p></body></html>"""
PDF_CRPS = (
    "%PDFCONSELHO DE RECURSOS DA PREVIDÊNCIA SOCIAL\n"
    "DESPACHO Nº 37, DE 7 DE NOVEMBRO DE 2019\nENUNCIADO 01\nA Previdência deve conceder\n"
    "o melhor benefício.\nI - Satisfeitos os requisitos.\nENUNCIADO Nº 5.\nO velho.\n1\f"
    "RESOLUÇÃO Nº 12, DE 23 DE JULHO DE 2026\nENUNCIADO CRPS Nº 5 O novo texto\ndo enunciado.\n"
    "ENUNCIADO CRPS Nº 19\n(Revogado)\n2\f"
    "DESPACHO Nº 1, DE 3 DE MARÇO DE 2020\nENUNCIADO 5\nO do meio.\n3"
)


def _do_conselho(rede: Rede, tmp_path: Path, orgao: str, numero: int) -> cn.Linha:
    codigo = {"CARF": "SUMULA", "CRPS": "ENUNCIADO"}[orgao]
    norma = lista.NormaCitada(f"{numero} do {orgao}", f"{orgao}:{codigo}:{numero}")
    paginas = cn.Paginas(tmp_path / "p", rede.baixar, lambda s: None)
    return cn._conferir(norma, {"CARF": [CARF], "CRPS": [CRPS]}, paginas, None)


def test_sumulas_do_carf(tmp_path: Path) -> None:
    rede = Rede()
    rede.paginas[CARF] = PAGINA_CARF.encode()
    lidas = {n: _do_conselho(rede, tmp_path, "CARF", n) for n in (11, 108, 119, 120, 121, 4)}
    assert {n: x.situacao for n, x in lidas.items()} == {
        11: cn.CONFIRMADA,
        108: cn.CONFIRMADA,
        119: cn.REVOGADA,
        120: cn.REVOGADA,
        121: cn.CONFIRMADA,
        4: cn.NAO_EXISTE,
    }
    assert lidas[11].texto == (
        "Não se aplica a prescrição intercorrente no processo administrativo fiscal."
    )
    assert lidas[108].texto == "Incidem juros moratórios, à taxa Selic, sobre a multa de ofício."
    assert lidas[121].texto == "A isenção vale para a cegueira."
    assert {x.fonte for x in lidas.values()} == {CARF}


def test_pagina_sem_sumula_ou_cortada_nao_prova(tmp_path: Path) -> None:
    rede = Rede()
    rede.paginas[CARF] = b"<html><p>Em manuten\xc3\xa7\xc3\xa3o. S\xc3\xbamula CARF.</p></html>"
    assert _do_conselho(rede, tmp_path / "a", "CARF", 11).situacao == cn.NAO_PROVADA
    rede.paginas[CARF] = PAGINA_CARF.split("<h3>Súmula CARF nº 119")[0].encode()
    assert _do_conselho(rede, tmp_path / "b", "CARF", 11).situacao == cn.CONFIRMADA
    assert _do_conselho(rede, tmp_path / "b", "CARF", 119).situacao == cn.NAO_PROVADA
    del rede.paginas[CARF]
    assert "não abriu" in _do_conselho(rede, tmp_path / "c", "CARF", 11).motivo


@pytest.mark.usefixtures("com_pypdf")
def test_enunciados_do_crps(tmp_path: Path) -> None:
    rede = Rede()
    rede.paginas[CRPS] = PDF_CRPS.encode()
    lidas = {n: _do_conselho(rede, tmp_path, "CRPS", n) for n in (1, 5, 19, 20)}
    assert {n: x.situacao for n, x in lidas.items()} == {
        1: cn.CONFIRMADA,
        5: cn.CONFIRMADA,
        19: cn.REVOGADA,
        20: cn.NAO_EXISTE,
    }
    assert lidas[1].texto == (
        "A Previdência deve conceder o melhor benefício. I - Satisfeitos os requisitos."
    )
    assert lidas[5].texto == "O novo texto do enunciado."  # o publicado por último


def test_os_enderecos_dos_conselhos_vem_dos_lotes() -> None:
    linhas = [
        {"diploma": "CRPS", "dispositivo": "Enunciado 5", "fonte": f"{CRPS}#x"},
        {"diploma": "CRPS", "dispositivo": "Enunciado 6", "fonte": "https://outro.com/x.pdf"},
        {"diploma": "STJ", "dispositivo": "Súmula 1", "fonte": "https://www.stj.jus.br/1"},
    ]
    assert cn.paginas_dos_conselhos(linhas) == {"CARF": [CARF], "CRPS": [CRPS]}


# 2.3, os endereços novos ------------------------------------------------------------------------


def test_os_enderecos_do_brief_065() -> None:
    lidos = cn.EnderecosOficiais.model_validate_json(cn.ENDERECOS.read_text("utf-8")).enderecos
    brief = (RAIZ / "docs/briefs/brief_065_ajustes_antes_do_primeiro_lote_2027-01-01.md").read_text(
        "utf-8"
    )
    novos = [x for x in lidos if x.data == datetime.date(2027, 1, 1)]
    assert len(novos) == 7
    for x in novos:
        assert f"| {x.lei} | `{x.endereco}` |" in brief
