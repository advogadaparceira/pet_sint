"""Teste de aceite do brief 052, seções 1, 2 e 4: as normas de uma petição e os dados do brief."""

from __future__ import annotations

import datetime
import json
from pathlib import Path
from typing import Any

import pytest

from exportacao import classificacao, componentes, exportar, lista, normas
from exportacao.modelos import DADOS
from fabrica import acervo, elementos
from fabrica.comum.arquivos import Arquivos
from testes.apoio_acervo import com_lotes
from testes.test_base import Ambiente

RAIZ = Path(__file__).resolve().parent.parent
DIA = datetime.date(2027, 1, 1)


@pytest.fixture(scope="module")
def leitor() -> normas.LeitorDasPeticoes:
    return normas.LeitorDasPeticoes(Arquivos(RAIZ))


def citadas(
    leitor: normas.LeitorDasPeticoes, texto: str, completo: str | None = None
) -> dict[str, tuple[str, ...]]:
    """Chave (ou, sem ela, a norma) → como está escrita."""
    lidas = leitor.do_texto(texto, completo if completo is not None else texto)
    return {c.norma.chave or c.norma.norma: c.literais for c in lidas}


# A leitura ------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "escrita",
    [
        "Súmula 479 do Superior Tribunal de Justiça",
        "Súmula 479 do STJ",
        "STJ, Súmula 479",
    ],
)
def test_as_tres_formas_da_sumula_dao_a_mesma_norma(
    leitor: normas.LeitorDasPeticoes, escrita: str
) -> None:
    """Aceite 5."""
    lidas = citadas(leitor, f"O banco responde pela fraude ({escrita}).")
    assert lidas == {"STJ:SUMULA:479": (escrita,)}


def test_a_citacao_sai_como_esta_no_texto_e_sem_repetir(
    leitor: normas.LeitorDasPeticoes,
) -> None:
    texto = (
        "Nos termos do art. 300, § 3º, do Código de Processo Civil – Lei 13.105/2015.\n"
        "De novo: Código de Processo Civil – Lei 13.105/2015, art. 300, § 3º, e a Súmula 479 do "
        "STJ, e mais a Súmula 479 do STJ."
    )
    assert citadas(leitor, texto) == {
        "lei 13105 2015|300|3||": (
            "art. 300, § 3º, do Código de Processo Civil – Lei 13.105/2015",
            "Código de Processo Civil – Lei 13.105/2015, art. 300, § 3º",
        ),
        "STJ:SUMULA:479": ("Súmula 479 do STJ",),
    }


def test_o_texto_completado_so_diz_a_lei(leitor: normas.LeitorDasPeticoes) -> None:
    """O complemento não aparece na citação: ela é a do texto da petição."""
    original = "A culpa é do réu (art. 186), e cabe o CDC, art. 14."
    completo = (
        "A culpa é do réu (art. 186 da Lei 10.406/2002), e cabe o CDC – Lei 8.078/90, art. 14."
    )
    assert citadas(leitor, original, completo) == {
        "lei 10406 2002|186|caput||": ("art. 186",),
        "lei 8078 1990|14|caput||": ("CDC, art. 14",),
    }


def test_sumula_do_carf_e_enunciado_do_crps(leitor: normas.LeitorDasPeticoes) -> None:
    texto = (
        "Súmula CARF 188. Viola o Enunciado 12, inciso II, do CRPS e os Enunciados 11 e 13 do CRPS."
    )
    assert citadas(leitor, texto) == {
        "CARF:SUMULA:188": ("Súmula CARF 188",),
        "CRPS:ENUNCIADO:12": ("Enunciado 12, inciso II, do CRPS",),
        "CRPS:ENUNCIADO:11": ("Enunciados 11 e 13 do CRPS",),
        "CRPS:ENUNCIADO:13": ("Enunciados 11 e 13 do CRPS",),
    }


def test_o_que_nao_se_identifica_fica_como_nao_identificado(
    leitor: normas.LeitorDasPeticoes,
) -> None:
    lidas = leitor.do_texto(*["Veja o art. 168 da mesma lei, e a Súmula 262."] * 2)
    assert [(c.norma.chave, c.literais) for c in lidas] == [
        ("", ("art. 168",)),
        ("", ("Súmula 262",)),
    ]


# Brief 065, seção 3: o que o programa passa a identificar -----------------------------------------


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        (
            "Cabe recurso (art. 165, I, da Lei 14.133/2021), que suspende o ato (art. 168 da mesma "
            "lei).",
            {"lei 14133 2021|168|caput||": ("art. 168 da mesma lei",)},
        ),
        (
            "Vale o art. 206 do Código Civil – Lei 10.406/2002.\nE, pela Lei 9.099/1995, o "
            "art. 206-A do mesmo Código.",
            {"lei 10406 2002|206-A|caput||": ("art. 206-A do mesmo Código",)},
        ),
        (  # o nome do Código não está escrito: só a sigla
            "Vale o art. 906 do CPC – Lei 13.105/2015.\nComo exige o art. 105 do mesmo Código.",
            {"lei 13105 2015|105|caput||": ("art. 105 do mesmo Código",)},
        ),
        (
            "Vale o art. 33 da Lei 11.343/2006 e a Lei 9.099/1995.\nE o art. 48, § 5º, da mesma "
            "Lei 11.343/2006.",
            {"lei 11343 2006|48|5||": ("art. 48, § 5º, da mesma Lei 11.343/2006",)},
        ),
        (  # "mesma lei" nunca é um decreto
            "Vale o art. 2º da Lei 8.397/1992 e o art. 1º do Decreto 2.181/1997.\n"
            "E o art. 4º da mesma lei.",
            {"lei 8397 1992|4|caput||": ("art. 4º da mesma lei",)},
        ),
        (
            'Cabe a medida (art. 22, III, "a" e "b", da Lei 11.340/2006).',
            {
                "lei 11340 2006|22|caput|III|a": ('art. 22, III, "a" e "b", da Lei 11.340/2006',),
                "lei 11340 2006|22|caput|III|b": ('art. 22, III, "a" e "b", da Lei 11.340/2006',),
            },
        ),
        (
            'É vitalícia (art. 77, § 2º, V, "c", 6, da Lei 8.213/1991).',
            {"lei 8213 1991|77|2|V|c": ('art. 77, § 2º, V, "c", 6, da Lei 8.213/1991',)},
        ),
        (
            "Orientação Jurisprudencial 140 da Subseção I Especializada em Dissídios Individuais "
            "do TST",
            {
                "TST:OJ:SDI1:140": (
                    "Orientação Jurisprudencial 140 da Subseção I Especializada em Dissídios "
                    "Individuais do TST",
                )
            },
        ),
        (
            "Orientação Jurisprudencial 7 da Subseção II Especializada em Dissídios Individuais "
            "do TST",
            {
                "TST:OJ:SDI2:7": (
                    "Orientação Jurisprudencial 7 da Subseção II Especializada em Dissídios "
                    "Individuais do TST",
                )
            },
        ),
        (
            "## Por Que a Súmula 24 Não Se Aplica\nA Súmula 24 do TSE trata de prova.",
            {"TSE:SUMULA:24": ("Súmula 24", "Súmula 24 do TSE")},
        ),
        ("## Do Que a Lei Exige\nTexto.", {}),
        ("## Da Lei Especial Permite\nTexto.", {}),
        (
            "O art. 14, § 3º, do CDC – Lei 8.078/90 diz: o defeito inexiste (inciso I), ou o § 4º, "
            "ou a alínea “a”.",
            {},
        ),
        (
            "Vale o art. 87, parágrafo único, do Ato das Disposições Constitucionais Transitórias.",
            {
                "adct|87|unico||": (
                    "art. 87, parágrafo único, do Ato das Disposições Constitucionais Transitórias",
                )
            },
        ),
    ],
)
def test_as_formas_que_o_programa_nao_identificava(
    leitor: normas.LeitorDasPeticoes, texto: str, esperado: dict[str, tuple[str, ...]]
) -> None:
    lidas = citadas(leitor, texto)
    assert {k: v for k, v in lidas.items() if k in esperado} == esperado
    assert not [c.norma.norma for c in leitor.do_texto(texto, texto) if not c.norma.chave]


@pytest.mark.parametrize(
    ("texto", "fica"),
    [
        ("Veja o art. 168 da mesma lei.\nA Lei 9.099/1995 vem depois.", "art. 168"),
        ("Vale a Lei 9.099/1995.\nE o art. 105 do mesmo Código.", "art. 105"),
        ("## Da Lei Maria da Penha\nTexto.", "Lei Maria da Penha"),
        ("Do que a Lei Exige, pouco se sabe.", "Lei Exige"),
        ("O inciso II trata disso.", "inciso II"),
        ("A Súmula 24 do STJ, a Súmula 24 do TST e a Súmula 24.", "Súmula 24"),
        ("A Súmula Vinculante 24 e a Súmula 24.", "Súmula 24"),
        ("Orientação Jurisprudencial 7 da Seção Especializada.", "Orientação Jurisprudencial 7"),
    ],
)
def test_o_que_continua_sem_identificacao_sai_como_antes(
    leitor: normas.LeitorDasPeticoes, texto: str, fica: str
) -> None:
    assert [c.literais for c in leitor.do_texto(texto, texto) if not c.norma.chave] == [(fica,)]


def test_a_mesma_lei_e_a_mesma_sumula_valem_de_um_componente_para_outro(tmp_path: Path) -> None:
    amb = Ambiente(tmp_path)
    com_lotes(amb).por(
        "L01_01",
        ("C11", "Aplica-se a Súmula 72, nos termos do art. 165 da Lei 14.133/2021."),
        ("C12", "O recurso suspende o ato (art. 168 da mesma lei).\n\nÉ a Súmula 72 do TSE."),
    )
    p = acervo.ler(amb.servicos).peticoes["L01_01"]
    d = componentes.dividir(p, componentes.ler_grupos(amb.arquivos))
    lidas = normas.LeitorDasPeticoes(amb.arquivos).da_peticao(p, d)
    achadas = [[(c.norma.chave, c.literais) for c in x] for x in lidas]
    assert ("TSE:SUMULA:72", ("Súmula 72",)) in achadas[1]
    assert ("lei 14133 2021|168|caput||", ("art. 168 da mesma lei",)) in achadas[2]


def test_texto_oficial_sem_a_pontuacao_do_comeco() -> None:
    assert normas.texto_oficial(". A citação será feita") == "A citação será feita"
    assert normas.texto_oficial(" - (...) o juízo; (...)") == "o juízo;"
    assert normas.texto_oficial("") == ""


# O item de `normas` ---------------------------------------------------------------------------


def item(
    leitor: normas.LeitorDasPeticoes, texto: str, tmp_path: Path, **conferida: Any
) -> dict[str, Any]:
    amb = Ambiente(tmp_path)
    lotes = com_lotes(amb)
    with (lotes.raiz / "normas_conferidas.csv").open("a", encoding="utf-8") as arquivo:
        arquivo.write(
            "CARF;Súmula 188;https://www.gov.br/carf/sumulas;25/12/2026;frete\n"
            "CRPS;Enunciado 12;https://www.gov.br/previdencia/crps;25/12/2026;ruído\n"
            "STJ;Súmula 530;https://www.stj.jus.br/530;25/12/2026;juros\n"
            "Lei 11.101/2005;art. 6º;https://www.planalto.gov.br/l11101.htm;25/12/2026;x\n"
        )
    [citada] = leitor.do_texto(texto, texto)
    linha = None
    if conferida:
        campos = {"link": "", "texto_oficial": "", "motivo": "", "peticoes": [], "onde": []}
        situacao = conferida.pop("situacao")
        linha = (
            situacao,
            lista.NormaConferida.model_validate(
                {**campos, "norma": citada.norma.norma, "chave": citada.norma.chave, "data": DIA}
                | conferida
            ),
        )
    return normas.Montador(amb.servicos, leitor).item(citada, linha)


def test_item_de_lei_confirmada(leitor: normas.LeitorDasPeticoes, tmp_path: Path) -> None:
    texto = "art. 300, § 3º, do Código de Processo Civil – Lei 13.105/2015"
    feito = item(
        leitor,
        texto,
        tmp_path,
        situacao="confirmada",
        link="https://www.planalto.gov.br/l13105.htm",
        texto_oficial=". A tutela (...) não será concedida.",
    )
    assert feito == {
        "norm_type": "lei",
        "norm_identifier": "13105/2015",
        "document_title": "Código de Processo Civil (Lei 13.105/2015)",
        "dispositivo": "art. 300, § 3º",
        "citacao_literal": [texto],
        "main_text": "A tutela (...) não será concedida.",
        "texto_integral": False,
        "source_url": "https://www.planalto.gov.br/l13105.htm",
        "capturado_em": "2027-01-01",
        "current_status": "vigente",
        "conferencia": "confirmada",
    }


def test_item_revogado_e_item_nao_provado(leitor: normas.LeitorDasPeticoes, tmp_path: Path) -> None:
    link = "https://www.planalto.gov.br/l11101.htm"
    texto = "Lei 11.101/2005, art. 6º"
    feito = item(leitor, texto, tmp_path / "a", situacao="revogada ou cancelada", link=link)
    assert (feito["current_status"], feito["conferencia"]) == ("revogada", "revogada")
    assert feito["document_title"] == "Lei 11.101/2005" and "main_text" not in feito
    # Não provada: o link é o da lista dos lotes, e nunca o da página que não confirmou.
    feito = item(
        leitor, texto, tmp_path / "b", situacao="não provada", link="https://www.gov.br/outra"
    )
    assert (feito["source_url"], feito["conferencia"]) == (link, "nao_provada")
    assert "current_status" not in feito and "texto_integral" not in feito


def test_item_de_sumula_e_de_fora_dos_sites(
    leitor: normas.LeitorDasPeticoes, tmp_path: Path
) -> None:
    feito = item(
        leitor,
        "Súmula 530 do STJ",
        tmp_path / "a",
        situacao="confirmada",
        link="https://scon.stj.jus.br/530",
        texto_oficial="Nos contratos",
    )
    assert feito["external_id"] == "STJ:SUMULA:530"
    assert (feito["norm_type"], feito["norm_identifier"]) == ("sumula", "530")
    assert feito["document_title"] == "Súmula 530 do STJ" and "dispositivo" not in feito
    assert feito["texto_integral"] is True
    feito = item(leitor, "Súmula CARF 188", tmp_path / "b", situacao="não provada")
    assert feito == {
        "norm_type": "sumula",
        "norm_identifier": "188",
        "document_title": "Súmula 188 do CARF",
        "citacao_literal": ["Súmula CARF 188"],
        "source_url": None,
        "link_oficial": "https://www.gov.br/carf/sumulas",
        "capturado_em": "2027-01-01",
        "conferencia": "nao_provada",
    }
    feito = item(leitor, "Enunciado 12 do CRPS", tmp_path / "c", situacao="não provada")
    assert (feito["norm_type"], feito["source_url"]) == ("outra", None)
    assert feito["link_oficial"] == "https://www.gov.br/previdencia/crps"


def test_item_do_carf_confirmado_e_da_orientacao_do_tst(
    leitor: normas.LeitorDasPeticoes, tmp_path: Path
) -> None:
    """Brief 065: o código do CARF não existe no claw_precedentes; o da orientação, sim."""
    feito = item(
        leitor,
        "Súmula CARF 188",
        tmp_path / "a",
        situacao="confirmada",
        link="https://www.gov.br/carf/sumulas",
        texto_oficial="É permitido o crédito.",
    )
    assert (feito["main_text"], feito["conferencia"]) == ("É permitido o crédito.", "confirmada")
    assert feito["link_oficial"] == "https://www.gov.br/carf/sumulas"
    assert "external_id" not in feito
    oj = (
        "Orientação Jurisprudencial 140 da Subseção I Especializada em Dissídios Individuais do TST"
    )
    feito = item(
        leitor,
        oj,
        tmp_path / "b",
        situacao="confirmada",
        link="https://www.tst.jus.br/livro",
        texto_oficial="Em caso de recolhimento insuficiente",
    )
    assert (feito["norm_type"], feito["norm_identifier"]) == ("outra", "140")
    assert feito["external_id"] == "TST:OJ:SDI1:140" and feito["citacao_literal"] == [oj]


def test_item_nao_identificado(leitor: normas.LeitorDasPeticoes, tmp_path: Path) -> None:
    assert item(leitor, "o art. 168 da mesma lei", tmp_path) == {
        "norm_type": "outra",
        "citacao_literal": ["art. 168"],
        "conferencia": "nao_identificada",
    }


@pytest.mark.parametrize(
    ("escrita", "tipo", "numero", "titulo"),
    [
        ("Lei Complementar 64/1990, art. 1º", "lei_complementar", "64/1990", None),
        ("Decreto 6.514/2008, art. 1º", "decreto", "6514/2008", None),
        (
            "Código Penal – Decreto-Lei 2.848/40, art. 1º",
            "decreto_lei",
            "2848/1940",
            "Código Penal (Decreto-Lei 2.848/1940)",
        ),
        (
            "Emenda Constitucional 103/2019, art. 1º",
            "emenda_constitucional",
            "103/2019",
            None,
        ),
        ("Resolução CNJ 213/2015, art. 1º", "resolucao", "213/2015", None),
        ("Portaria PGFN 33/2018, art. 1º", "portaria", "33/2018", None),
        (
            "Instrução Normativa RFB 2.055/2021, art. 1º",
            "instrucao_normativa",
            "2055/2021",
            None,
        ),
        ("Regimento Interno do CARF, art. 1º", "regimento", None, "Regimento Interno do CARF"),
        (
            "Constituição Federal de 1988, art. 1º",
            "constituicao",
            "1988",
            "Constituição Federal de 1988",
        ),
    ],
)
def test_especie_numero_e_nome_da_lei(
    leitor: normas.LeitorDasPeticoes,
    tmp_path: Path,
    escrita: str,
    tipo: str,
    numero: str | None,
    titulo: str | None,
) -> None:
    feito = item(leitor, escrita, tmp_path, situacao="não provada")
    assert (feito["norm_type"], feito.get("norm_identifier")) == (tipo, numero)
    assert feito["document_title"] == (titulo or escrita.removesuffix(", art. 1º"))
    assert feito["dispositivo"] == "art. 1º"


# Os dados do brief (aceite 2) -----------------------------------------------------------------


def test_as_tabelas_do_brief_tem_o_tamanho_certo_e_apontam_para_o_que_existe() -> None:
    catalogo = {e.codigo for e in elementos.ler_catalogo_gravado(Arquivos(RAIZ)).elementos}
    codigos = componentes.ler_codigos(DADOS)
    assert sum(len(x) for x in codigos.values()) == 152
    assert len(codigos) == 77
    assert {c for x in codigos.values() for c in x.values()} == {"C08", "C11", "C12", "C13"}
    assert {c for x in codigos.values() for c in x.values()} <= catalogo
    a_mao = classificacao.ler_a_mao(DADOS)
    areas = set(classificacao.ler_perguntas().areas)
    assert len(a_mao.paragrafos) == len(a_mao.por_chave) == 41
    assert {x.legal_category_2 for x in a_mao.paragrafos} <= areas
    assert (a_mao.origem, a_mao.confianca) == ("claude_2027-01-01", 0.8)
    ramos = exportar.ler_ramos(DADOS)
    assert len(ramos) == 22 and set(ramos.values()) == {"privado", "publico"}
    assert set(exportar.ler_fora(DADOS)) == {"L17_053", "L07_081"}


def test_as_tabelas_sao_as_do_brief() -> None:
    brief = (
        RAIZ / "docs/briefs/brief_052_exportacao_para_o_pandora_96_2027-01-01_v4.md"
    ).read_text("utf-8")
    for peticao, partes in componentes.ler_codigos(DADOS).items():
        for parte, codigo in partes.items():
            [linha] = [x for x in brief.splitlines() if x.startswith(f"**{codigo} (")]
            assert f" {peticao}:{parte} " in f"{linha} "
    for x in classificacao.ler_a_mao(DADOS).paragrafos:
        certa = f"| {x.chave} | {x.legal_category_2} | {x.legal_category_3} | {x.descriptor} |"
        assert certa in brief


def test_os_sites_sao_os_do_pandora_96() -> None:
    lidos = json.loads((DADOS / "sites_do_pandora_96.json").read_text("utf-8"))
    assert lidos["norma"] == ["gov.br", "leg.br", "jus.br", "mp.br"]
    assert lidos["jurisprudencia"] == ["jus.br", "tcu.gov.br"]
    sites = normas.ler_sites(DADOS)
    assert normas.do_site("https://scon.stj.jus.br/x", sites.jurisprudencia)
    assert not normas.do_site("https://www.falsojus.br/x", sites.jurisprudencia)
    assert not normas.do_site("https://www.gov.br/carf", sites.jurisprudencia)


def test_o_banco_de_teste_le_a_mesma_norma_nas_duas_pontas(tmp_path: Path) -> None:
    """A conferência e a exportação usam a mesma leitura, por componente."""
    amb = Ambiente(tmp_path)
    com_lotes(amb).por(
        "L01_01",
        ("C11", "Sem norma."),
        ("C12", "Vale a Súmula 479 do STJ.\n\nVale o art. 41 do CPP – Decreto-Lei 3.689/41."),
    )
    p = acervo.ler(amb.servicos).peticoes["L01_01"]
    d = componentes.dividir(p, componentes.ler_grupos(amb.arquivos))
    lidas = normas.LeitorDasPeticoes(amb.arquivos).da_peticao(p, d)
    assert [[c.norma.chave for c in x] for x in lidas] == [
        [],
        [],
        ["STJ:SUMULA:479", "decreto-lei 3689 1941|41|caput||"],
    ]
