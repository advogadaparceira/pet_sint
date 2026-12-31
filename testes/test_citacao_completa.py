"""Brief 061, parte A: toda citação de lei leva o número da lei."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from fabrica import acervo, elementos, estado, propagacao, redacao
from fabrica.comum.arquivos import Arquivos
from fabrica.comum.formatos import (
    CitacoesResolvidas,
    ConferenciaDeTrocas,
    ResultadoItem,
    ResultadoProgramaBase,
    ResultadoProgramas,
    TabelaNormas,
    TrocaDeTexto,
)
from fabrica.conferencia import citacao_completa, citacoes, regras
from testes.apoio_acervo import (
    DA_RODADA,
    Lotes,
    aprovar_rodada,
    classificada,
    com_lotes,
    impressoes,
    situacoes,
    texto_atual,
)
from testes.apoio_api import textos_do_envio
from testes.test_atualizacao import _aplicar, _decidir, _Sempre
from testes.test_base import (
    FATOS,
    PETICAO_OK,
    RODADA,
    Ambiente,
    _caso_do_pedido,
    resposta_conferencia,
    resposta_redacao,
    texto,
    triagem,
    trocas_conferidas,
)
from testes.test_fichas import Ambiente as AmbienteDaRodada
from testes.test_interface import Pagina, _numeros
from testes.test_redacao import PECA, REF, montar
from testes.test_redacao import conferencia as conferencia_da_peca

RAIZ = Path(__file__).resolve().parents[1]
ARQUIVOS = Arquivos(RAIZ)
C = citacao_completa.ler(ARQUIVOS)
TABELA = ARQUIVOS.ler_json(citacoes.TABELA, TabelaNormas)

# A tabela da seção 1 do brief, escrita de novo aqui: o arquivo de dados não se confere sozinho.
COMPLEMENTOS = {
    "Lei 8.078/90": ["CDC", "Código de Defesa do Consumidor"],
    "Lei 13.105/2015": ["CPC", "Código de Processo Civil"],
    "Lei 10.406/2002": ["CC", "Código Civil"],
    "Decreto-Lei 5.452/43": ["CLT", "Consolidação das Leis do Trabalho"],
    "Decreto-Lei 3.689/41": ["CPP", "Código de Processo Penal"],
    "Decreto-Lei 2.848/40": ["CP", "Código Penal"],
    "Lei 5.172/66": ["CTN", "Código Tributário Nacional", "Código Tributário"],
    "Lei 7.210/84": ["LEP", "Lei de Execução Penal"],
    "Lei 9.503/97": ["CTB", "Código de Trânsito Brasileiro", "Código de Trânsito"],
    "Lei 8.069/90": ["ECA", "Estatuto da Criança e do Adolescente"],
    "Lei 4.737/65": ["Código Eleitoral"],
    "Lei 12.651/2012": ["Código Florestal"],
    "Decreto-Lei 4.657/42": ["LINDB", "Lei de Introdução às Normas do Direito Brasileiro"],
    "Decreto-Lei 3.688/41": ["Lei das Contravenções Penais"],
    "Lei 10.741/2003": ["Estatuto da Pessoa Idosa", "Estatuto do Idoso"],
    "Lei 8.906/94": ["Estatuto da Advocacia"],
    "Lei 8.245/91": ["Lei do Inquilinato"],
    "Lei 11.340/2006": ["Lei Maria da Penha"],
    "Lei 9.099/95": ["Lei dos Juizados Especiais"],
}
PARES = [(nome, lei) for lei, nomes in COMPLEMENTOS.items() for nome in nomes]


def _texto(entrada: str, *ficha: str, peticao: str = "") -> str:
    return C.completar(entrada, ficha=ficha, peticao=peticao).texto


# --- 1 e 2: a forma ------------------------------------------------------------


@pytest.mark.parametrize(("nome", "lei"), PARES)
def test_cada_nome_da_tabela_ganha_o_numero(nome: str, lei: str) -> None:
    assert _texto(f"Aplica-se o art. 5º do {nome}.") == f"Aplica-se o art. 5º do {nome} – {lei}."
    assert _texto(f"({nome}, art. 5º, II)") == f"({nome} – {lei}, art. 5º, II)"
    assert _texto(f"O {nome} protege.") == f"O {nome} – {lei} protege."


@pytest.mark.parametrize(
    "nome", ["Constituição", "Constituição Federal", "Constituição da República"]
)
def test_a_constituicao(nome: str) -> None:
    assert _texto(f"(art. 5º, XL, da {nome})") == "(art. 5º, XL, da Constituição Federal de 1988)"
    assert _texto(f"**A {nome} mudou.**") == "**A Constituição Federal de 1988 mudou.**"


def test_a_sigla_da_constituicao() -> None:
    assert _texto("(CF, art. 5º)") == "(CF/1988, art. 5º)"


@pytest.mark.parametrize(
    ("antes", "depois"),
    [
        ("(art. 39, III, do CDC)", "(art. 39, III, do CDC – Lei 8.078/90)"),
        ("(CPC, art. 1.022, II)", "(CPC – Lei 13.105/2015, art. 1.022, II)"),
        (
            "arts. 186 e 927 do Código Civil",
            "arts. 186 e 927 do Código Civil – Lei 10.406/2002",
        ),
    ],
)
def test_os_exemplos_do_brief(antes: str, depois: str) -> None:
    assert _texto(antes) == depois


@pytest.mark.parametrize(
    "texto",
    [
        "art. 6º do CDC – Lei 8.078/90",
        "art. 6º do CDC - Lei nº 8.078/1990",
        "art. 6º do CDC (Lei 8.078/90)",
        "art. 6º do Código de Defesa do Consumidor, Lei n. 8.078/1990, protege",
        "Lei 8.078/1990 (Código de Defesa do Consumidor)",
        "Lei 8.078/90, o Código de Defesa do Consumidor, protege",
        "Código de Defesa do Consumidor (CDC – Lei 8.078/90)",
        "Código de Defesa do Consumidor (Lei nº 8.078, de 11 de setembro de 1990)",
        "**Código Civil** (Lei 10.406/2002)",
        "art. 3º da Lei 9.099/1995",
        "art. 5º da CF/88",
        "art. 5º da CF/1988",
        "art. 5º da Constituição Federal de 1988",
        "art. 5º da Constituição da República de 1988",
    ],
)
def test_ja_completa_nao_muda(texto: str) -> None:
    assert _texto(texto) == texto
    assert C.faltas(texto) == []


@pytest.mark.parametrize(
    "texto",
    [
        "## Fundamentos do CDC",
        "### 2. O CPC e o prazo",
        "> O art. 6º do CDC protege o consumidor.",
        "[ARTIGO DO CDC]",
        "A sentença disse: “aplica-se o CDC ao caso”.",
        'A sentença disse: "aplica-se o CDC ao caso".',
        "art. 159 do Código Civil de 1916",
        "art. 9º do Código Penal Militar",
        "art. 9º do Código de Processo Penal Militar",
        "art. 5º da Constituição do Estado",
        "art. 5º da Constituição do Estado de São Paulo",
        "Constituição Estadual",
        "A constituição do devedor em mora",
        "Constituição de advogado nos autos",
        "o antigo Código Civil",
        "CPC/1973",
        "o CC 123.456/SP, julgado pelo STJ",
        "art. 2º da Lei dos Juizados Especiais da Fazenda Pública",
    ],
)
def test_nao_se_mexe(texto: str) -> None:
    assert _texto(texto) == texto


def test_a_sigla_depois_do_nome_ganha_um_numero_so() -> None:
    antes = "O Código de Defesa do Consumidor (CDC) protege."
    assert _texto(antes) == "O Código de Defesa do Consumidor (CDC – Lei 8.078/90) protege."


def test_o_numero_de_outra_lei_ao_lado_nao_completa() -> None:
    assert _texto("do CDC, Lei 9.656/1998 e Lei 9.870/1999") == (
        "do CDC – Lei 8.078/90, Lei 9.656/1998 e Lei 9.870/1999"
    )
    duvida = "o Código Civil (Lei 3.071/1916)"
    assert _texto(duvida) == duvida


def test_o_nome_com_o_ano_da_propria_lei() -> None:
    assert _texto("art. 5º do CPC/2015") == "art. 5º do CPC/2015 – Lei 13.105/2015"
    assert _texto("o Código Civil de 2002") == "o Código Civil de 2002 – Lei 10.406/2002"
    assert _texto("do Código Civil Brasileiro.") == (
        "do Código Civil Brasileiro – Lei 10.406/2002."
    )


# --- a lista do que falta ----------------------------------------------------------


@pytest.mark.parametrize(
    "texto",
    [
        "art. 36, § 6º, do Regimento Interno do Tribunal.",
        "art. 36, § 6º, do Regimento Interno.",
        "art. 7º da LGPD",
        "a Lei Geral de Proteção de Dados",
        "o Código Penal Militar",
        "Lei do Superendividamento",
    ],
)
def test_nome_sem_numero_fora_da_tabela_vai_para_a_lista(texto: str) -> None:
    feita = C.completar(texto)
    assert feita.texto == texto
    [falta] = feita.faltam
    assert falta.trecho in texto and falta.motivo and falta.frase in texto


@pytest.mark.parametrize(
    "texto",
    [
        "art. 259 do Regimento Interno do TST",
        "art. 36 do Regimento Interno do Tribunal Superior Eleitoral",
        "Lei Complementar 123/2006",
        "Lei Estadual nº [NÚMERO DA LEI]",
        "art. 4º da Lei Municipal [Nº DA LEI MUNICIPAL]",
        "Contrato social e regimento interno da empresa",
        "a lei protege o consumidor",
        "art. 10 do ADCT",
        'art. 10, II, "b", do Ato das Disposições Constitucionais Transitórias',
        "art. 37 da mesma Lei 11.343/2006",
        'art. 77, § 2º, V, "c", 6, da Lei 8.213/1991',
    ],
)
def test_nome_completo_nao_vai_para_a_lista(texto: str) -> None:
    assert C.completar(texto).faltam == []


# --- 2: o artigo sem a lei -----------------------------------------------------------


@pytest.mark.parametrize(
    "texto",
    [
        "(art. 3º, caput e I, da Lei 9.099/1995)",
        '(art. 313, V, "a", da Lei 9.099/1995)',
        "(art. 36, § 8º, do Regimento Interno do Tribunal Superior Eleitoral)",
        "(art. 2º-A da Resolução 595/2024 do Conselho Nacional de Justiça)",
        "(art. 84, I-C, da Lei 11.101/2005)",
        '(arts. 33, § 2º, "c", e 44 da Lei 9.099/1995)',
    ],
)
def test_a_lei_escrita_depois_ja_basta(texto: str) -> None:
    feita = C.completar(texto, ficha=["CDC, art. 3º, I", "CPC, art. 84"])
    assert (feita.texto, feita.faltam) == (texto, [])


@pytest.mark.parametrize(
    ("antes", "ficha", "depois"),
    [
        ("(art. 927)", "Código Civil, art. 927", "(art. 927 do Código Civil – Lei 10.406/2002)"),
        ("(art. 292, V)", "CPC, art. 292, V e VI", "(art. 292, V, do CPC – Lei 13.105/2015)"),
        (
            "(arts. 186 e 927).",
            "Código Civil, arts. 186, 187 e 927",
            "(arts. 186 e 927 do Código Civil – Lei 10.406/2002).",
        ),
        (
            "O art. 18 alcança o vício.",
            "CDC, art. 18",
            "O art. 18 do CDC – Lei 8.078/90 alcança o vício.",
        ),
        ("(art. 12, I)", "Lei 8.429/1992, art. 12, I", "(art. 12, I, da Lei 8.429/1992)"),
        (
            '(art. 117, § 1º, "f")',
            "Lei 6.404/1976, art. 117, § 1º",
            '(art. 117, § 1º, "f", da Lei 6.404/1976)',
        ),
        (
            "(art. 5º, LV)",
            "Constituição Federal, art. 5º, LV",
            "(art. 5º, LV, da Constituição Federal de 1988)",
        ),
        (
            "(art. 89, § 3º)",
            "Regimento Interno do CRPS, art. 89, § 3º",
            "(art. 89, § 3º, do Regimento Interno do CRPS)",
        ),
        (
            "o § 3º do art. 14 afasta",
            "CDC, art. 14, § 3º",
            "o § 3º do art. 14 do CDC – Lei 8.078/90 afasta",
        ),
    ],
)
def test_a_lei_que_a_ficha_diz(antes: str, ficha: str, depois: str) -> None:
    feita = C.completar(antes, ficha=[ficha])
    assert feita.texto == depois
    assert len(feita.artigos) == 1 and feita.faltam == []


def test_duas_leis_da_ficha_com_o_mesmo_artigo_vao_para_a_lista() -> None:
    """Aceite 5: nem a petição nem a tabela desempatam."""
    ficha = ["CDC, art. 14", "Lei 9.099/1995, art. 14"]
    feita = C.completar("O pedido atende à regra (art. 14).", ficha=ficha, peticao="art. 14 do CDC")
    assert feita.texto == "O pedido atende à regra (art. 14)."
    [falta] = feita.faltam
    assert falta.trecho == "art. 14"
    assert falta.frase == "O pedido atende à regra (art. 14)."
    assert "mais de uma lei" in falta.motivo


def test_o_paragrafo_e_o_inciso_desempatam() -> None:
    ficha = ["CDC, art. 14, § 3º", "Lei 9.099/1995, art. 14, § 1º"]
    assert _texto("(art. 14, § 1º)", *ficha) == "(art. 14, § 1º, da Lei 9.099/1995)"


def test_a_ordem_ficha_peticao_tabela() -> None:
    peticao = "Pelo art. 62 da Lei 8.245/1991, cabe o pedido."
    assert _texto("(art. 62)", peticao=peticao) == "(art. 62 da Lei 8.245/1991)"
    assert _texto("(art. 944)") == "(art. 944 do Código Civil – Lei 10.406/2002)"


def test_o_mesmo_artigo_com_outro_paragrafo_na_peticao() -> None:
    peticao = "Cabe a sessão (art. 334, § 2º, do CPC)."
    assert _texto("(art. 334, § 7º)", peticao=peticao) == (
        "(art. 334, § 7º, do CPC – Lei 13.105/2015)"
    )
    outra = "Pelo art. 5º do CPC, as partes agem com boa-fé."
    assert _texto("A defesa é garantida (art. 5º, LV).", peticao=outra) == (
        "A defesa é garantida (art. 5º, LV)."
    )
    duas = f"{peticao} O art. 334 do Código Civil trata do depósito."
    assert _texto("(art. 334, § 7º)", peticao=duas) == "(art. 334, § 7º)"


def test_na_duvida_nao_completa() -> None:
    """O erro caro é pôr a lei errada: outra lei com o mesmo artigo na petição impede."""
    ficha = ["CDC, art. 14"]
    peticao = "Os documentos do art. 14 da Lei 9.099/1995 estão juntos."
    assert C.completar("(art. 14)", ficha=ficha, peticao=peticao).texto == "(art. 14)"


@pytest.mark.parametrize(
    "texto",
    [
        "| Artigo 2º do estatuto da associação |",
        "(art. 28-A do Decreto)",
        "(art. 1º, parágrafo único, I e II, da Resolução)",
        "Artigo primeiro",
        "art. 9.876",
    ],
)
def test_sem_resposta_certa_vai_para_a_lista(texto: str) -> None:
    ficha = ["CDC, art. 2º", "CPP, art. 28-A", "CPC, art. 1º, parágrafo único, I e II"]
    feita = C.completar(texto, ficha=ficha)
    assert feita.texto == texto
    assert len(feita.faltam) == 1


def test_o_artigo_entre_aspas_no_titulo_ou_na_citacao_nao_muda() -> None:
    for igual in ("## art. 927", "> art. 927", "disse “o art. 927 obriga a reparar”", "[art. 927]"):
        assert C.completar(igual).texto == igual
        assert C.faltas(igual) == []


# As 24 da base: o texto de cada uma, a petição de onde veio e a resposta do brief 052.
LEI_9099, CIVIL, CPC, CDC = (
    "da Lei 9.099/1995",
    "do Código Civil – Lei 10.406/2002",
    "do CPC – Lei 13.105/2015",
    "do CDC – Lei 8.078/90",
)
DA_BASE = [
    ("B01", "tem valor inferior a quarenta salários mínimos (art. 3º, I), e", LEI_9099),
    ("B01", "não está entre as excluídas pelo art. 3º, § 2º. A petição", LEI_9099),
    ("B01", "objeto e valor, como exige o art. 14, § 1º.", LEI_9099),
    ("B01", "configura ato ilícito (art. 186). Exercer", CIVIL),
    ("B01", "o que também é ilícito (art. 187). Quem", CIVIL),
    ("B01", "fica obrigado a repará-lo (art. 927).", CIVIL),
    *[
        (b, "a título de dano moral (art. 292, V). O valor", CPC)
        for b in ("B01", "B02", "B03", "B04", "B05", "B07", "B09")
    ],
    ("B02", "outra parcela a somar nos termos do art. 292, VI. O valor", CPC),
    ("B04", "responder por perdas e danos (art. 737), e o torna", CIVIL),
    ("B04", "causados às pessoas transportadas (art. 734).", CIVIL),
    ("B04", "o defeito inexiste (art. 14, § 3º, I): o voo", CDC),
    ("B06", "Pelo art. 18, caput, os fornecedores respondem", CDC),
    ("B06", "a disparidade que o art. 18 manda reparar. O autor", CDC),
    ("B06", "O art. 18 alcança justamente o vício", CDC),
    ("B07", "os limites da boa-fé (art. 187), e fica", CIVIL),
    ("B07", "obrigado a repará-lo (art. 927). A ré", CIVIL),
    ("B10", "Nenhuma excludente do art. 14, § 3º, se aplica: o defeito", CDC),
]
# O que cada petição cita com a lei escrita, com os mesmos artigos da base.
RESTO = {
    "B01": "Pelo art. 3º do CDC, a ré é fornecedora. Rege o procedimento a Lei 9.099/1995.",
    "B04": "Responde pelo art. 14 do CDC e pelo art. 14, § 3º, II, do CDC.",
    "B06": "O vício é tratado no art. 18, § 1º, do CDC e no art. 3º da Lei 9.099/1995.",
    "B10": "Responde pelo art. 14 do CDC, e a petição atende ao art. 14 da Lei 9.099/1995.",
}


@pytest.mark.parametrize(("peticao", "frase", "lei"), DA_BASE)
def test_as_citacoes_da_base_recebem_a_lei_certa(peticao: str, frase: str, lei: str) -> None:
    resto = RESTO.get(peticao, "Pelo art. 14 do CDC e pelo art. 186 do Código Civil.")
    novo = _texto(frase, peticao=resto)
    assert lei in novo
    assert novo.replace(f", {lei}", "").replace(f" {lei}", "") == frase


def test_a_da_base_com_a_lei_depois_fica_como_esta() -> None:
    """B05: a última lei citada antes daria CDC, errado."""
    frase = "de valor inferior a quarenta salários mínimos (art. 3º, caput e I, da Lei 9.099/1995)."
    assert _texto(frase, peticao="Pelo art. 3º do CDC, a ré é fornecedora.") == frase


# --- 3 e 6 ----------------------------------------------------------------------------

LONGO = """## Dos fundamentos do CDC

A ré é fornecedora (art. 3º do CDC). O dano é certo (art. 927). O Código Civil manda reparar
(arts. 186 e 187 do Código Civil; art. 6º, VI, do CDC, e art. 14).

> O CDC protege.

O prazo é de cinco dias (CPC, art. 1.023), contado na forma do art. 219 do CPC e do art. 224.
A Constituição garante a defesa (art. 5º, LV, da Constituição Federal), art. 6º, VIII, do CDC."""


def test_duas_vezes_da_o_mesmo_texto() -> None:
    uma = C.completar(LONGO, peticao=LONGO)
    duas = C.completar(uma.texto, peticao=uma.texto)
    assert uma.texto != LONGO
    assert duas.texto == uma.texto and duas.nomes == 0 and duas.artigos == []


def _normas(texto: str) -> list[tuple[str, ...]]:
    return [citacoes.chave_da_citacao(c) for c in citacoes.ler(texto, TABELA).resolvidas]


def test_o_leitor_acha_as_mesmas_normas() -> None:
    feita = C.completar(LONGO, peticao=LONGO)
    antes, depois = _normas(LONGO), _normas(feita.texto)
    for norma in antes:
        depois.remove(norma)
    assert sorted(depois) == [
        ("cc", "927", "caput", "", ""),
        ("cpc", "224", "caput", "", ""),
    ]
    assert len(feita.artigos) == 2
    assert [f.trecho for f in feita.faltam] == ["art. 14"]


def test_o_numero_depois_do_nome_nao_da_lei_ao_artigo_seguinte() -> None:
    """O leitor toma o nome com o número por uma lei só, já usada no artigo de antes."""
    for escrita in ("art. 6º do CDC, art. 927", "art. 6º do CDC – Lei 8.078/90, art. 927"):
        lida = citacoes.ler(escrita, TABELA)
        assert [(c.diploma, c.artigo) for c in lida.resolvidas] == [("cdc", "6")]
        assert [n.trecho for n in lida.nao_resolvidas] == ["art. 927"]
    lida = citacoes.ler("art. 300 do CPC – Lei 13.105/2015, § 1º", TABELA)
    assert [c.paragrafo for c in lida.resolvidas] == ["1"]


def test_sem_os_numeros() -> None:
    """Para comparar com o que foi escrito antes da regra."""
    assert C.sem_numeros("art. 6º do CDC – Lei 8.078/90 e CPC (Lei 13.105/2015)") == (
        "art. 6º do CDC e CPC (Lei 13.105/2015)"
    )


# --- 3: a regra no banco ---------------------------------------------------------

INCOMPLETO = "A inscrição ofende o art. 14 do CDC. Cabe a tutela (art. 300 do CPC)."
COMPLETO = (
    "A inscrição ofende o art. 14 do CDC – Lei 8.078/90. Cabe a tutela (art. 300 do "
    "CPC – Lei 13.105/2015)."
)
SEM_RESPOSTA = "Aplica-se o art. 9999."


@pytest.fixture
def amb(tmp_path: Path) -> Ambiente:
    return Ambiente(tmp_path)


@pytest.fixture
def lotes(amb: Ambiente) -> Lotes:
    return com_lotes(amb)


def _rodada_antiga(amb: Ambiente) -> None:
    """A rodada `b01` já tinha sido aberta quando a regra chegou: a petição entra sem ela."""
    amb.arquivos.gravar_texto(f"saida/pedidos/{RODADA}_antigo.json", "{}")


def _base_com(amb: Ambiente, texto_dos_fatos: str = INCOMPLETO) -> None:
    _rodada_antiga(amb)
    peticao = PETICAO_OK.replace(FATOS, texto_dos_fatos)
    amb.api.redacoes = _Sempre([texto(resposta_redacao(peticao))])
    amb.rodar(["B01"])


def _levar(amb: Ambiente) -> None:
    propagacao.propagar(amb.servicos, lambda linha: None, so_de_graca=True)


def test_a_regra_completa_a_base_os_lotes_e_a_rodada(amb: Ambiente, lotes: Lotes) -> None:
    _base_com(amb)
    original = lotes.por("L01_01", ("C11", INCOMPLETO), ("C12", f"{SEM_RESPOSTA} (art. 300)"))
    aprovada = aprovar_rodada(amb, C11=INCOMPLETO)
    antes = impressoes(lotes.raiz, aprovada.parent)
    enviados = len(amb.api.enviados)
    _levar(amb)
    for id_ in ("b01_B01", "L01_01", DA_RODADA):
        assert COMPLETO in texto_atual(amb, id_), id_
    assert "(art. 300 do CPC – Lei 13.105/2015)" in texto_atual(amb, "L01_01")
    assert impressoes(lotes.raiz, aprovada.parent) == antes and original.is_file()
    assert situacoes(amb, "F0002")["L01_01"] == [("mudou", "troca_de_forma")] * 2
    # O que ficou sem resposta vai para a lista, e não vira caso difícil.
    lista = amb.raiz / propagacao.CITACOES_A_COMPLETAR
    escrita = lista.read_text("utf-8")
    assert "L01_01" in escrita and "art. 9999" in escrita and "Frase:" in escrita
    assert propagacao.citacoes_a_completar(amb.arquivos) == 1
    assert propagacao.duvidas(amb.servicos) == []
    # De novo: nada muda, nem a lista.
    pastas = [amb.raiz / "saida", amb.raiz / "peticoes_para_aprovar"]
    depois = impressoes(*pastas)
    _levar(amb)
    assert impressoes(*pastas) == depois
    assert len(amb.api.enviados) == enviados and amb.local.enviados == []


def test_a_ficha_do_lote_diz_a_lei(amb: Ambiente, lotes: Lotes) -> None:
    caminho = lotes.por("L01_01", ("C11", "O locatário paga em dia (art. 23, I)."))
    ficha = json.loads(caminho.with_suffix(".json").read_text("utf-8"))
    ficha["normas"] = ["art. 23, I, da Lei 8.245/1991"]
    caminho.with_suffix(".json").write_text(json.dumps(ficha), "utf-8")
    _levar(amb)
    assert "(art. 23, I, da Lei 8.245/1991)" in texto_atual(amb, "L01_01")


def test_o_aprovado_continua_aprovado_e_desfazer_devolve(amb: Ambiente, lotes: Lotes) -> None:
    _base_com(amb)
    lotes.por("L01_01", ("C11", INCOMPLETO))
    _decidir(amb, "B01", {4: ("aprovo", "", "")})
    assert _aplicar(amb) == 0
    pagina = Pagina(amb)
    try:
        peticao = pagina.get(f"/api/peticao?rodada={RODADA}&id=B01")["trechos"]
        [trecho] = [t for t in peticao if t["codigo"] == "C11"]
        assert COMPLETO in trecho["texto"] and trecho["decisao"] == "aprovo"
        banco = acervo.ler(amb.servicos)
        assert [t.aprovado for t in banco.peticoes["b01_B01"].trechos if t.codigo == "C11"] == [
            True
        ]
        numeros = _numeros(pagina)
        volta = propagacao.desfazer("F0002", amb.servicos)
        assert set(volta.mudadas) == {"b01_B01", "L01_01"} and volta.nao_mudadas == []
        assert all(INCOMPLETO in texto_atual(amb, i) for i in ("b01_B01", "L01_01"))
        assert _numeros(pagina) == numeros
        _levar(amb)  # desfeita pelo responsável: a regra não volta sozinha
        assert INCOMPLETO in texto_atual(amb, "L01_01")
        propagacao.refazer("F0002", amb.servicos)
        assert COMPLETO in texto_atual(amb, "b01_B01")
        assert _numeros(pagina) == numeros
    finally:
        pagina.fechar()


def test_levar_ao_banco_nao_muda_o_total_a_revisar(amb: Ambiente, lotes: Lotes) -> None:
    _base_com(amb)
    lotes.por("L01_01", ("C11", f"{INCOMPLETO} {SEM_RESPOSTA}"))
    pagina = Pagina(amb)
    try:
        antes = _numeros(pagina)
        _, estimativa = pagina.post("/api/levar/estimar", {})
        assert estimativa["dolares"] == 0
        [alcance] = estimativa["alcance"]
        assert (alcance["causa"], alcance["formas"]) == ("F0002", 2)
        assert pagina.post("/api/levar", {"codigo": estimativa["codigo"]})[0] == 200
        assert pagina.esperar()["erro"] is None
        assert _numeros(pagina) == antes
        assert pagina.get("/api/propagacao")["citacoes_a_completar"] == 1
    finally:
        pagina.fechar()


# --- a regra e as outras correções -----------------------------------------------


def _corrigir(amb: Ambiente, trocas: list[dict[str, str]]) -> None:
    """Uma correção que troca texto sem IA, feita quando a regra das citações não existia."""
    amb.api.classificacoes.append(
        texto(classificada(trocas=trocas, depende_do_caso=True, termos_de_busca=["inexistente"]))
    )
    _decidir(amb, "B01", {4: ("reprovo", "Corrija a forma.", "")})


def _sem_a_regra(amb: Ambiente) -> str:
    """Tira a F0002 dos dados e devolve o arquivo inteiro, para pô-lo de volta."""
    caminho = amb.raiz / propagacao.REGRAS
    inteiro = caminho.read_text("utf-8")
    lido = json.loads(inteiro)
    lido["regras"] = [r for r in lido["regras"] if r["id"] != "F0002"]
    caminho.write_text(json.dumps(lido, ensure_ascii=False), "utf-8")
    return inteiro


def test_desfazer_a_correcao_que_ficou_por_baixo_da_regra(amb: Ambiente, lotes: Lotes) -> None:
    _base_com(amb)
    lotes.por("L01_01", ("C11", INCOMPLETO))
    inteiro = _sem_a_regra(amb)
    _corrigir(amb, [{"de": "Cabe a tutela", "para": "É devida a tutela"}])
    assert _aplicar(amb) == 0
    assert "É devida a tutela (art. 300 do CPC)." in texto_atual(amb, "L01_01")
    (amb.raiz / propagacao.REGRAS).write_text(inteiro, "utf-8")
    _levar(amb)
    trocado = COMPLETO.replace("Cabe a tutela", "É devida a tutela")
    assert trocado in texto_atual(amb, "L01_01")
    volta = propagacao.desfazer("K0001", amb.servicos, "L01_01")
    assert volta.nao_mudadas == [] and COMPLETO in texto_atual(amb, "L01_01")
    _levar(amb)
    assert COMPLETO in texto_atual(amb, "L01_01")
    propagacao.refazer("K0001", amb.servicos, "L01_01")
    assert trocado in texto_atual(amb, "L01_01")


def test_a_troca_acha_o_texto_ja_completo_e_nao_deixa_o_numero_da_outra_lei(
    amb: Ambiente, lotes: Lotes
) -> None:
    """O erro caro: "do CDC – Lei 8.078/90" trocado para "do Código Civil – Lei 8.078/90"."""
    _base_com(amb)
    lotes.por("L01_01", ("C11", INCOMPLETO))
    _levar(amb)
    troca = {"de": "art. 14 do CDC", "para": "art. 187 do Código Civil"}
    feita, quantas = propagacao.trocar(COMPLETO, [TrocaDeTexto(**troca)], C)
    assert quantas == 1 and "8.078" not in feita
    assert propagacao.trocar(INCOMPLETO, [TrocaDeTexto(**troca)], C) == (
        INCOMPLETO.replace(troca["de"], troca["para"]),
        1,
    )
    posta = {"de": "do CDC", "para": "do CDC – Lei 8.078/90"}
    assert propagacao.trocar(COMPLETO, [TrocaDeTexto(**posta)], C) == (COMPLETO, 0)


def test_o_caso_dificil_continua_respondivel(amb: Ambiente, lotes: Lotes) -> None:
    _base_com(amb)
    lotes.por("L01_01", ("C11", INCOMPLETO))
    inteiro = _sem_a_regra(amb)
    proposta = INCOMPLETO.replace("ofende", "fere")
    amb.api.classificacoes.append(texto(classificada(termos_de_busca=["a inscrição"])))
    amb.api.triagens = _Sempre([triagem("muda")])
    amb.local.sempre_muda(proposta)
    amb.api.trocas = _Sempre([trocas_conferidas("nao_serve")])
    _decidir(amb, "B01", {4: ("reprovo", "Escreva fere.", "")})
    assert _aplicar(amb) == 0
    assert [d.texto for d in propagacao.duvidas(amb.servicos)] == [INCOMPLETO]
    (amb.raiz / propagacao.REGRAS).write_text(inteiro, "utf-8")
    _levar(amb)
    [duvida] = propagacao.duvidas(amb.servicos)
    assert (duvida.texto, duvida.proposta) == (COMPLETO, COMPLETO.replace("ofende", "fere"))
    volta = propagacao.responder(duvida.id, "proposta", "", amb.servicos)
    assert volta.mudadas == ["L01_01"] and duvida.proposta in texto_atual(amb, "L01_01")


@pytest.mark.parametrize("quem", ["local", "api"])
def test_o_que_a_ia_reescreve_sai_completo(amb: Ambiente, lotes: Lotes, quem: str) -> None:
    _base_com(amb)
    lotes.por("L01_01", ("C11", INCOMPLETO))
    novo = INCOMPLETO.replace("ofende", "fere")
    amb.api.classificacoes.append(texto(classificada(termos_de_busca=["a inscrição"])))
    amb.api.triagens = _Sempre([triagem("muda")])
    ruim = f"{novo} Veja o art. 9999."
    amb.local.sempre_muda(novo if quem == "local" else ruim)
    resposta = {"decisao": "atualiza", "trecho_novo": novo, "justificativa": "Pela regra."}
    amb.api.atualizacoes = _Sempre([texto(resposta)])
    amb.api.trocas = _Sempre([trocas_conferidas("serve")])
    _decidir(amb, "B01", {4: ("reprovo", "Escreva fere.", "")})
    assert _aplicar(amb) == 0
    if quem == "api":  # o texto da local, com artigo sem lei, foi recusado
        [duvida] = propagacao.duvidas(amb.servicos)
        assert "art. 9999" in duvida.motivo
        propagacao.mandar([duvida.id], amb.servicos)
    assert COMPLETO.replace("ofende", "fere") in texto_atual(amb, "L01_01")
    # O número acrescentado não foi julgado como norma nova.
    lidas = amb.arquivos.ler_linhas(propagacao.CONFERENCIAS, ConferenciaDeTrocas)
    assert [x.normas for g in lidas for x in g.trocas if x.resposta == "serve"] == [[]]


def test_a_versao_correta_do_responsavel_sai_completa(amb: Ambiente, lotes: Lotes) -> None:
    _base_com(amb)
    lotes.por("L01_01", ("C11", INCOMPLETO))
    versao = f"{INCOMPLETO} Fica assim."
    amb.api.classificacoes.append(texto(classificada(depende_do_caso=False)))
    _decidir(amb, "B01", {4: ("reprovo", "Diga assim.", versao)})
    assert _aplicar(amb) == 0
    for id_ in ("b01_B01", "L01_01"):
        assert f"{COMPLETO} Fica assim." in texto_atual(amb, id_), id_


# --- 4: as petições novas da base ---------------------------------------------------

SEM_LEI_CERTA = "A cobrança é indevida (art. 9999)."


def _redigir(amb: Ambiente, *fatos: str) -> None:
    for escritos in fatos:
        amb.api.redacoes.append(texto(resposta_redacao(PETICAO_OK.replace(FATOS, escritos))))


def test_a_peticao_nova_sai_completa_sem_reenvio(amb: Ambiente) -> None:
    _redigir(amb, INCOMPLETO)
    amb.rodar(["B01"])
    assert amb.desfecho("B01").situacao == "aprovada" and amb.desfecho("B01").versao == 1
    assert COMPLETO in (amb.pasta() / "aprovadas/B01.md").read_text("utf-8")
    assert COMPLETO in (amb.pasta() / "aprovadas/B01_marcada.md").read_text("utf-8")
    [exemplo] = [e for e in elementos.Banco(amb.arquivos).exemplos() if e.codigo == "C11"]
    assert COMPLETO in exemplo.texto
    # A resposta da IA fica guardada como chegou.
    respostas = "".join(
        amb.arquivos.ler_texto(c) for c in amb.arquivos.listar("saida/respostas", "*.json")
    )
    assert INCOMPLETO in respostas and COMPLETO not in respostas


def test_a_peticao_nova_com_artigo_sem_lei_e_recusada_com_o_motivo(amb: Ambiente) -> None:
    def conferir(argumentos: dict[str, Any]) -> Any:
        """A IA responde à pergunta sobre a citação, e a deixa passar: quem recusa é o programa."""
        enviado = "\n".join(textos_do_envio(argumentos))
        [pergunta] = [x for x in enviado.split("\n") if "art. 9999" in x and x.endswith("?")]
        dados = resposta_conferencia(_caso_do_pedido(argumentos))
        dados["citacoes"] = [
            {"pergunta": pergunta.removeprefix("- "), "resposta": "passa", "trecho": "x"}
        ]
        return texto(dados)(argumentos)

    _redigir(amb, SEM_LEI_CERTA, INCOMPLETO)
    amb.api.conferencias.append(conferir)
    amb.rodar(["B01"])
    assert amb.desfecho("B01").versao == 2
    programa = amb.arquivos.ler_json(
        f"saida/base/{RODADA}/B01_v1_programa.json", ResultadoProgramaBase
    )
    achadas = [d for d in programa.divergencias if d.regra == "citação incompleta"]
    assert ["art. 9999" in d.extraido for d in achadas] == [True]
    segundo = amb.pedido(f"{RODADA}_B01_v2_base_redacao_t1")
    motivo = next(p.texto for p in segundo.partes if p.nome == "motivo")
    assert "art. 9999" in motivo and "citação incompleta" in motivo


def test_a_rodada_da_base_aberta_antes_nao_muda(amb: Ambiente) -> None:
    _rodada_antiga(amb)
    _redigir(amb, INCOMPLETO)
    amb.rodar(["B01"])
    assert INCOMPLETO in (amb.pasta() / "aprovadas/B01.md").read_text("utf-8")


# --- 4: as peças das rodadas ----------------------------------------------------------


def _receber(amb: AmbienteDaRodada, escrito: str) -> tuple[str, ResultadoItem]:
    """A resposta do redator recebida e conferida pelo programa."""
    montada = redacao.estrutura_da_peca(REF, amb.servicos)
    blocos = [
        f"## {b.titulo}\n\n{escrito if b.nome == 'fatos' else 'Texto do bloco.'}\n"
        for b in montada.blocos
    ]
    amb.cliente.fila = ["\n".join(blocos)]
    estado.avancar([redacao.EtapaRedacao()], amb.servicos, [REF])
    vazia = conferencia_da_peca(REF, "aprovada").extracao
    amb.arquivos.gravar_json(f"saida/conferencias/{PECA}_v1_extracao.json", vazia)
    regras.EtapaProgramas().pedir(REF, amb.servicos)
    lido = amb.arquivos.ler_json(f"saida/conferencias/{PECA}_v1_programas.json", ResultadoProgramas)
    [item] = [i for i in lido.itens if i.item == "citacao_fora_da_tabela"]
    return amb.arquivos.ler_texto(redacao.caminho_rascunho(REF)), item


def test_a_peca_da_rodada_sai_completa(tmp_path: Path) -> None:
    rascunho, item = _receber(montar(tmp_path), INCOMPLETO)
    assert COMPLETO in rascunho and item.resposta == "passa"


def test_a_peca_da_rodada_com_artigo_sem_lei_e_recusada(tmp_path: Path) -> None:
    _, item = _receber(montar(tmp_path), SEM_LEI_CERTA)
    assert item.resposta == "nao_passa"
    assert any(
        d.regra == "citação incompleta" and "art. 9999" in d.extraido for d in item.divergencias
    )


def test_a_rodada_aberta_antes_nao_muda(tmp_path: Path) -> None:
    amb = montar(tmp_path)
    caminho = amb.raiz / "saida/preparacao/e01_validacoes.json"
    lida = json.loads(caminho.read_text("utf-8"))
    assert lida.pop("citacao_completa") is True
    caminho.write_text(json.dumps(lida), "utf-8")
    rascunho, item = _receber(amb, f"{INCOMPLETO} Cabe a Lei do Inquilinato.")
    assert INCOMPLETO in rascunho
    assert all(d.regra != "citação incompleta" for d in item.divergencias)


# --- brief 062, parte B: as citações que faltaram --------------------------------------


# A tabela do brief, escrita de novo aqui.
RESOLVIDAS = [
    (
        "L05_47_v2",
        "art. 1º, parágrafo único, I e II, da Resolução",
        "art. 1º, parágrafo único, I e II, da Resolução CNJ 586/2024",
    ),
    ("L08_01_v2", "art. 28-A do Decreto", "art. 28-A do Decreto 2.181/1997"),
    ("L08_02_v2", "art. 45 do Decreto", "art. 45 do Decreto 2.181/1997"),
    ("L08_02_v2", "art. 28 do Decreto", "art. 28 do Decreto 2.181/1997"),
    ("L08_10_v2", "art. 40, § 2º, do Decreto", "art. 40, § 2º, do Decreto 2.181/1997"),
    ("L08_10_v2", "arts. 25 e 28 do Decreto", "arts. 25 e 28 do Decreto 2.181/1997"),
    ("L08_21_v2", "art. 144-A, §§ 1º e 2º", "art. 144-A, §§ 1º e 2º, do Decreto 6.514/2008"),
    ("L08_23_v2", "art. 144-A, §§ 1º e 2º", "art. 144-A, §§ 1º e 2º, do Decreto 6.514/2008"),
    ("L08_25", "art. 144-A, § 1º", "art. 144-A, § 1º, do Decreto 6.514/2008"),
    ("L08_31_v2", "arts. 4º e 123 do Decreto", "arts. 4º e 123 do Decreto 6.514/2008"),
    ("L08_35_v2", "art. 4º do Decreto", "art. 4º do Decreto 6.514/2008"),
    (
        "L08_44",
        "art. 36, § 6º, do Regimento Interno",
        "art. 36, § 6º, do Regimento Interno do TSE",
    ),
    (
        "L08_45_v2",
        "art. 36, § 7º, do Regimento Interno",
        "art. 36, § 7º, do Regimento Interno do TSE",
    ),
    ("L10_014_v2", "art. 8º da resolução", "art. 8º da Resolução TCU 344/2022"),
]


@pytest.mark.parametrize(("peticao", "sai", "entra"), RESOLVIDAS)
def test_a_citacao_resolvida_vale_so_para_a_peticao_dela(
    peticao: str, sai: str, entra: str
) -> None:
    antes, depois = f"Cabe o pedido ({sai}).", f"Cabe o pedido ({entra})."
    feita = C.resolver(peticao, antes)
    assert feita.texto == depois
    assert [(a.trecho, a.novo, a.frase) for a in feita.artigos] == [(sai, entra, depois)]
    assert C.resolver(peticao, depois).texto == depois  # já completa: não muda
    assert C.resolver("L01_01", antes).texto == antes
    assert C.completar(depois).texto == depois


def test_sao_as_catorze_do_brief() -> None:
    lidas = ARQUIVOS.ler_json(citacao_completa.RESOLVIDAS, CitacoesResolvidas).citacoes
    assert [(x.peticao, x.sai, x.entra) for x in lidas] == RESOLVIDAS


def test_a_outra_frase_que_ja_traz_a_lei_nao_muda() -> None:
    texto = (
        "O prazo é de 60 dias (art. 144-A, § 1º, do Decreto 6.514/2008).\nVeja o art. 144-A, § 1º."
    )
    primeira, segunda = C.resolver("L08_25", texto).texto.split("\n")
    assert primeira == texto.split("\n")[0]
    assert segunda == "Veja o art. 144-A, § 1º, do Decreto 6.514/2008."


def test_o_codigo_tributario_sozinho_e_o_nacional() -> None:
    assert C.completar("O Código Tributário diz o mesmo.").texto == (
        "O Código Tributário – Lei 5.172/66 diz o mesmo."
    )


@pytest.mark.parametrize(
    "dono",
    ["do Município", "do município", "Municipal", "municipal", "Estadual", "do Estado", "local"],
)
def test_o_codigo_tributario_de_outro_fica_como_esta(dono: str) -> None:
    texto = f"O art. 12 do Código Tributário {dono} diz o mesmo."
    assert C.completar(texto).texto == texto


def test_a_regra_leva_a_resolvida_ao_banco_e_desfaz(amb: Ambiente, lotes: Lotes) -> None:
    lotes.por("L08_25", ("C11", "Peço prazo (art. 144-A, § 1º)."))
    antes = texto_atual(amb, "L08_25")
    _levar(amb)
    assert "(art. 144-A, § 1º, do Decreto 6.514/2008)" in texto_atual(amb, "L08_25")
    assert propagacao.citacoes_a_completar(amb.arquivos) == 0
    propagacao.desfazer("F0002", amb.servicos)
    assert texto_atual(amb, "L08_25") == antes


# --- 4: as instruções -------------------------------------------------------------------


@pytest.mark.parametrize(
    "nome",
    ["base_redacao", "redacao", "atualizar_trecho", "local_reescrever", "classificar_correcao"],
)
def test_as_instrucoes_pedem_a_citacao_completa_e_dao_o_exemplo(nome: str) -> None:
    instrucao = (RAIZ / f"instrucoes/{nome}.md").read_text("utf-8")
    assert "art. 39, III, do CDC – Lei 8.078/90" in instrucao
    assert "todas as vezes" in instrucao
    assert C.faltas(instrucao.replace("“", "").replace('"', "")) == []


def test_o_numero_acrescentado_nao_e_defeito_na_conferencia() -> None:
    instrucao = (RAIZ / "instrucoes/conferir_trocas.md").read_text("utf-8")
    _, _, depois = instrucao.partition("Não é defeito:")
    assert "o número da lei acrescentado" in depois.partition("Se você notar")[0]
