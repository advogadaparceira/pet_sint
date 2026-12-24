"""Teste de aceite do brief 012: itens de programa de `fabrica/conferencia/regras.py`.

Peças, extrações, fichas, estrutura e termos de exemplo escritos aqui.
"""

from __future__ import annotations

import datetime
import json
from pathlib import Path
from typing import Any

import pytest

from fabrica.comum import config, normalizacao
from fabrica.comum.arquivos import Arquivos
from fabrica.comum.formatos import (
    Bloco,
    Configuracao,
    EstruturaMontada,
    Extracao,
    Ficha,
    FichaInicial,
    FichaQualquer,
    PedidoExtraido,
    Perfil,
    TermosInequivocos,
    ValorExtraido,
)
from fabrica.conferencia import regras

RAIZ = Path(__file__).resolve().parent.parent
D = datetime.date
MARCA = "DOCUMENTO SINTÉTICO — FICTÍCIO"
FERIADOS = [D(2026, 11, 20), D(2026, 12, 25)]


def configuracao() -> Configuracao:
    return config.carregar(Arquivos(RAIZ)).geral


# ---------------------------------------------------------------------------
# Estrutura
# ---------------------------------------------------------------------------


def estrutura() -> EstruturaMontada:
    def b(nome: str, titulo: str, ordem: int, obrigatorio: bool = True) -> Bloco:
        return Bloco(nome=nome, titulo=titulo, ordem=ordem, obrigatorio=obrigatorio, descricao="d")

    return EstruturaMontada(
        tipo="peticao_inicial_jec",
        familia="peticao_inicial",
        perfil="juizado_especial_civel",
        blocos=[
            b("enderecamento", "Endereçamento", 10),
            b("fatos", "Dos Fatos", 20),
            b("tentativa_previa", "Da Tentativa Prévia", 25, obrigatorio=False),
            b("pedidos", "Dos Pedidos", 30),
            b("valor_causa", "Do Valor da Causa", 40),
        ],
        pedidos_acessorios_padrao=[],
    )


def rascunho(*titulos: str) -> str:
    corpo = "\n\n".join(f"## {t}\n\nTexto do bloco {t}." for t in titulos)
    return f"{MARCA}\n\n{corpo}\n"


COMPLETO = ("Endereçamento", "Dos Fatos", "Da Tentativa Prévia", "Dos Pedidos", "Do Valor da Causa")


def test_estrutura_completa_passa() -> None:
    r = regras.estrutura(rascunho(*COMPLETO), estrutura())
    assert (r.item, r.resposta, r.quem) == ("estrutura", "passa", "programa")
    # O bloco opcional pode faltar; o título é comparado sem diferença de maiúsculas e acentos.
    r = regras.estrutura(
        rascunho("ENDERECAMENTO", "dos fatos", "Dos Pedidos", "Do Valor da Causa"), estrutura()
    )
    assert r.resposta == "passa"


def test_estrutura_com_bloco_obrigatorio_faltando_reprova() -> None:
    r = regras.estrutura(rascunho("Endereçamento", "Dos Fatos", "Do Valor da Causa"), estrutura())
    assert r.resposta == "nao_passa"
    assert "Dos Pedidos" in r.trecho


def test_estrutura_fora_de_ordem_reprova() -> None:
    r = regras.estrutura(
        rascunho("Endereçamento", "Dos Pedidos", "Dos Fatos", "Do Valor da Causa"), estrutura()
    )
    assert r.resposta == "nao_passa"
    assert "ordem" in r.trecho
    # O título de terceiro nível não conta como bloco.
    texto = rascunho("Endereçamento", "Dos Fatos", "Do Valor da Causa").replace(
        "## Dos Fatos", "## Dos Fatos\n\n### Dos Pedidos"
    )
    assert regras.estrutura(texto, estrutura()).resposta == "nao_passa"


# ---------------------------------------------------------------------------
# Fichas de exemplo
# ---------------------------------------------------------------------------


def endereco() -> dict[str, Any]:
    return {
        "rua": "Rua Inventada",
        "numero": "1",
        "complemento": None,
        "bairro": "Bairro",
        "cidade": "Campinas",
        "estado": "SP",
        "cep": "13010-111",
    }


def ficha(prazo: dict[str, Any] | None = None) -> FichaInicial:
    def parte(id_: str, papel: str, categoria: str) -> dict[str, Any]:
        pf = categoria == "pessoa_fisica"
        return {
            "id": id_,
            "papel": papel,
            "categoria": categoria,
            "nome": "Nome",
            "documento": "000",
            "estado_civil": None,
            "profissao": None,
            "endereco": endereco(),
            "email": "x@ficticio.example",
            "telefone": "t",
            "capaz": True if pf else None,
            "preso": False if pf else None,
        }

    dados = {
        "id": "t01_x_1",
        "tipo": "Petição Inicial em Juizado Especial Cível",
        "classe_risco": "medio",
        "casa_matriz": {
            "materia": "m",
            "tese": "t",
            "polo": "autor",
            "complexidade": "media",
            "momento": "m",
            "estilo": "detalhado",
        },
        "semente": 1,
        "processo": {
            "identificador_ficticio": "SINT-1",
            "numero_cnj": None,
            "rito": "juizado_especial_civel",
            "comarca": "Campinas",
            "uf": "SP",
            "juizo": "Juizado Especial Cível da Comarca de Campinas",
            "data_ajuizamento": "2026-11-17",
        },
        "partes": [
            parte("pa", "autor", "pessoa_fisica"),
            parte("pr", "reu", "pessoa_juridica_privada"),
        ],
        "advogado": {
            "nome": "Nome e Sobrenome do Advogado",
            "oab": "OAB/UF nº 000.000",
            "email": "a@ficticio.example",
            "telefone": "t",
            "endereco_escritorio": endereco(),
            "representa": "pa",
        },
        "fatos": [],
        "valores": [
            {"id": "v1", "descricao": "causa", "centavos": 6_484_000, "data_referencia": None}
        ],
        "provas": [],
        "valor_causa": "v1",
        "fundamentos": [],
        "momento_processual": {"fase": "f", "ultima_decisao": "d", "prazo": prazo},
        "pecas_anteriores": [],
        "data_peca": "2026-11-17",
        "local_peca": "Campinas",
        "pedidos": [],
        "materia": "m",
        "relacao_consumo": True,
        "inversao_onus_pedida": False,
        "tutela_urgencia": {"pedida": False, "fundamento": None},
        "tentativa_previa": None,
        "salario_minimo_referencia": 162_100,
    }
    lida = Ficha.model_validate_json(json.dumps(dados)).root
    assert isinstance(lida, FichaInicial)
    return lida


def extracao(**troca: Any) -> Extracao:
    campos: dict[str, Any] = {
        "nomes": [],
        "documentos": [],
        "valores": [],
        "datas": [],
        "comarca": None,
        "juizo": None,
        "pedidos": [],
        "pecas_anteriores": [],
        "data_peca": None,
    }
    campos.update(troca)
    return Extracao(**campos)


def valor_causa(texto: str, centavos: int) -> ValorExtraido:
    return ValorExtraido(texto=texto, centavos=centavos, lugar="valor_causa", pedido=None)


# ---------------------------------------------------------------------------
# Alçada
# ---------------------------------------------------------------------------


def test_alcada() -> None:
    acima = extracao(valores=[valor_causa("R$ 64.840,01", 6_484_001)])
    r = regras.alcada(acima, ficha(), configuracao())
    assert (r.item, r.resposta) == ("alcada", "nao_passa")
    assert r.divergencias[0].extraido == "6484001" and r.divergencias[0].ficha == "6484000"
    no_limite = extracao(valores=[valor_causa("R$ 64.840,00", 6_484_000)])
    assert regras.alcada(no_limite, ficha(), configuracao()).resposta == "passa"
    # Valores fora do lugar `valor_causa` não contam para a alçada.
    nos_fatos = extracao(
        valores=[
            valor_causa("R$ 64.840,00", 6_484_000),
            ValorExtraido(texto="R$ 70.000,00", centavos=7_000_000, lugar="fatos", pedido=None),
        ]
    )
    assert regras.alcada(nos_fatos, ficha(), configuracao()).resposta == "passa"
    # Sem valor da causa na peça, a alçada não é demonstrada.
    assert regras.alcada(extracao(), ficha(), configuracao()).resposta == "nao_passa"


def test_alcada_vem_do_salario_da_ficha() -> None:
    outra = ficha().model_copy(update={"salario_minimo_referencia": 100_000})
    no_limite_antigo = extracao(valores=[valor_causa("R$ 64.840,00", 6_484_000)])
    assert regras.alcada(no_limite_antigo, outra, configuracao()).resposta == "nao_passa"


# ---------------------------------------------------------------------------
# Prazo
# ---------------------------------------------------------------------------

# Intimação na quarta 18/11; 5 dias úteis com o feriado de 20/11 no meio: termo em 26/11.
PRAZO = {"inicio": "2026-11-18", "dias_uteis": 5, "termo_final": "2026-11-26"}


def test_prazo_no_termo_final_passa() -> None:
    r = regras.prazo(extracao(data_peca="2026-11-26"), ficha(PRAZO), FERIADOS)
    assert (r.item, r.resposta) == ("prazo", "passa")


def test_prazo_um_dia_util_depois_reprova() -> None:
    r = regras.prazo(extracao(data_peca="2026-11-27"), ficha(PRAZO), FERIADOS)
    assert r.resposta == "nao_passa"
    assert r.divergencias[0].extraido == "2026-11-27"
    assert r.divergencias[0].ficha == "2026-11-26"


def test_prazo_e_calculado_com_os_feriados_recebidos() -> None:
    # Sem o feriado, o termo é 25/11 e a peça de 26/11 fica fora.
    assert regras.prazo(extracao(data_peca="2026-11-26"), ficha(PRAZO), []).resposta == (
        "nao_passa"
    )
    # O termo é recalculado, não lido da ficha.
    errado = {**PRAZO, "termo_final": "2026-12-31"}
    r = regras.prazo(extracao(data_peca="2026-11-27"), ficha(errado), FERIADOS)
    assert r.resposta == "nao_passa"


def test_prazo_sem_data_completa_reprova() -> None:
    assert regras.prazo(extracao(data_peca="2026-11"), ficha(PRAZO), FERIADOS).resposta == (
        "nao_passa"
    )
    assert regras.prazo(extracao(), ficha(PRAZO), FERIADOS).resposta == "nao_passa"


def test_prazo_sem_prazo_na_ficha_e_erro() -> None:
    with pytest.raises(regras.ErroRegras):
        regras.prazo(extracao(data_peca="2026-11-26"), ficha(), FERIADOS)


# ---------------------------------------------------------------------------
# Termos inequívocos e marca
# ---------------------------------------------------------------------------

TERMOS = TermosInequivocos.model_validate_json(
    json.dumps(
        {
            "termos": [
                {
                    "termo": "citação por edital",
                    "motivo": "o juizado não admite",
                    "norma": "Lei 9.099",
                },
                {"termo": "reconvenção", "motivo": "o juizado não admite", "norma": "Lei 9.099"},
                {"termo": "réu revel", "motivo": "exemplo", "norma": "exemplo"},
            ]
        }
    )
)


@pytest.mark.parametrize(
    "forma",
    [
        "citação por edital",
        "citacao por edital",
        "CITAÇÃO POR EDITAL",
        "Citação  por\nedital",
        "reconvenção",
        "RECONVENCAO",
        "réu revel",
        "reu revel",
        "RÉU REVEL",
    ],
)
def test_termo_inequivoco_reprova(forma: str) -> None:
    texto = f"{MARCA}\n\n## Dos Pedidos\n\nRequer a {forma} da parte.\n"
    r = regras.termos_inequivocos(texto, TERMOS)
    assert (r.item, r.resposta) == ("termos_inequivocos", "nao_passa")
    assert r.divergencias


def test_peca_sem_termos_inequivocos_passa() -> None:
    texto = f"{MARCA}\n\nO réu revelou o endereço; a citação pelo correio foi pedida.\n"
    r = regras.termos_inequivocos(texto, TERMOS)
    assert r.resposta == "passa" and r.divergencias == []


def test_marca() -> None:
    assert regras.marca(rascunho(*COMPLETO)).resposta == "passa"
    sem = rascunho(*COMPLETO).replace(MARCA + "\n", "")
    r = regras.marca(sem)
    assert (r.item, r.resposta) == ("marca", "nao_passa")
    # A linha é exata: sem acento ou com hífen comum não vale.
    assert regras.marca("DOCUMENTO SINTETICO — FICTICIO\n\ntexto").resposta == "nao_passa"
    assert regras.marca("DOCUMENTO SINTÉTICO - FICTÍCIO\n\ntexto").resposta == "nao_passa"
    assert regras.marca(f"Texto com {MARCA} no meio da linha.").resposta == "nao_passa"


# ---------------------------------------------------------------------------
# Tudo junto e normalização sobre cópia
# ---------------------------------------------------------------------------


def test_conferir_devolve_os_itens_pedidos_na_ordem() -> None:
    texto = rascunho(*COMPLETO)
    perfil = Perfil(
        id="p",
        familia="peticao_inicial",
        blocos=[],
        retirar=[],
        ajustar=[],
        pedidos_acessorios_padrao=[],
    )
    e = extracao(valores=[valor_causa("R$ 64.840,00", 6_484_000)])
    itens = regras.conferir(
        texto,
        e,
        ficha(),
        estrutura(),
        perfil,
        TERMOS,
        FERIADOS,
        configuracao(),
        ["marca", "estrutura", "alcada", "termos_inequivocos", "coerencia_ficha"],
    )
    assert [i.item for i in itens] == [
        "marca",
        "estrutura",
        "alcada",
        "termos_inequivocos",
        "coerencia_ficha",
    ]
    assert all(i.resposta == "passa" for i in itens), itens
    with pytest.raises(regras.ErroRegras):
        regras.conferir(
            texto, e, ficha(), estrutura(), perfil, TERMOS, FERIADOS, configuracao(), ["cabimento"]
        )


def test_normalizacao_nao_muda_o_texto() -> None:
    original = "Citação  POR Edital, R$ 1.500,00"
    copia = str(original)
    assert normalizacao.comparavel(original) == "citacao por edital, r$ 1.500,00"
    assert original == copia
    assert normalizacao.centavos_em_algarismos("R$ 1.500,5") == 150050
    assert normalizacao.centavos_em_algarismos("sem valor") is None
    assert normalizacao.juizo("JEC de Campinas") == normalizacao.juizo(
        "Juizado Especial Cível da Comarca de Campinas"
    )


# ---------------------------------------------------------------------------
# Brief 042, parte a: pedidos equivalentes e acessórios, com os perfis de dados/
# ---------------------------------------------------------------------------

PERFIL_DO_TIPO = {
    "inicial": "inicial_juizado_especial_civel",
    "embargos": "recurso_primeiro_grau",
    "manifestacao": "intermediaria_processo_em_curso",
}
DESPESAS = (
    "a condenação da parte ré à restituição das despesas com alimentação, "
    "no valor de R$ 180,00 (cento e oitenta reais)"
)
OMISSAO = (
    "o acolhimento dos embargos de declaração, para suprir a omissão quanto ao pedido de "
    "assistência material"
)
MORAIS = "indenização por danos morais, no valor de R$ 3.000,00 (três mil reais)"


def _perfil(tipo: str) -> Perfil:
    caminho = f"dados/estruturas/perfis/{PERFIL_DO_TIPO[tipo]}.json"
    return Arquivos(RAIZ).ler_json(caminho, Perfil)


def _com_pedidos(*pedidos: tuple[str, str | None]) -> FichaQualquer:
    """A ficha de exemplo com estes pedidos (natureza, id do valor) e os valores do e01."""

    class Falso:
        def __init__(self, natureza: str, valor: str | None) -> None:
            self.natureza, self.valor = natureza, valor

    base = ficha()
    valores = [
        base.valores[0].model_copy(update={"id": i, "centavos": c})
        for i, c in (("v1", 18_000), ("v2", 300_000), ("v3", 50_000))
    ]
    return base.model_copy(
        update={"valores": valores, "pedidos": [Falso(n, v) for n, v in pedidos]}
    )


def _divergencias(
    tipo: str, da_ficha: list[tuple[str, str | None]], da_peca: list[tuple[str, str]]
) -> list[tuple[str, str]]:
    extraida = extracao(
        pedidos=[PedidoExtraido(natureza=n, texto=t) for n, t in da_peca]  # type: ignore[arg-type]
    )
    achadas = regras._pedidos(extraida, _com_pedidos(*da_ficha), _perfil(tipo))
    return [(d.regra, d.ficha if d.regra == "pedido faltando" else d.extraido) for d in achadas]


INICIAL: list[tuple[str, str | None]] = [("danos_materiais", "v1"), ("danos_morais", "v2")]
EMBARGOS: list[tuple[str, str | None]] = [
    ("suprir_omissao", None),
    ("intimacao_parte_contraria", None),
]
INTIMACAO = ("intimacao_parte_contraria", "a intimação da parte embargada")


def test_casos_do_e01_que_passam() -> None:
    # 3: o acolhimento que fala da omissão é o pedido da ficha.
    assert _divergencias("embargos", EMBARGOS, [("acolhimento_embargos", OMISSAO), INTIMACAO]) == []
    # 6 a 9: a restituição com o valor do pedido da ficha; 10 a 12: a inversão do ônus.
    peca = [
        ("citacao_reu", "a citação da parte ré"),
        ("inversao_onus", "a inversão do ônus da prova"),
        ("restituicao_simples", DESPESAS),
        ("danos_morais", MORAIS),
        ("producao_provas", "a produção de provas"),
    ]
    assert _divergencias("inicial", INICIAL, peca) == []
    # 4 e 5: a ciência na manifestação.
    nova: list[tuple[str, str | None]] = [("nova_citacao_novo_endereco", None)]
    feita = ("nova_citacao_novo_endereco", "nova citação no endereço informado")
    assert _divergencias("manifestacao", nova, [("ciencia", "a ciência do juízo"), feita]) == []


def test_casos_do_e01_que_continuam_reprovando() -> None:
    certa = ("suprir_omissao", OMISSAO)
    modificativo = ("efeito_modificativo", "o reconhecimento do efeito modificativo")
    assert _divergencias("embargos", EMBARGOS, [certa, INTIMACAO, modificativo]) == [
        ("pedido a mais", "efeito_modificativo")
    ]
    outro = ("outro", "o reconhecimento de que os embargos interrompem o prazo")
    assert _divergencias("embargos", EMBARGOS, [certa, INTIMACAO, outro]) == [
        ("pedido outro", outro[1])
    ]


@pytest.mark.parametrize(
    ("natureza", "texto"),
    [
        ("restituicao_simples", DESPESAS.replace("180,00", "190,00")),
        ("restituicao_simples", "a restituição das despesas com alimentação"),
        ("restituicao_simples", "a restituição, com base no art. 180 do Código"),
        ("restituicao_simples", "a restituição em dobro das despesas, no valor de R$ 180,00"),
        ("restituicao_em_dobro", DESPESAS),
    ],
)
def test_restituicao_que_nao_e_o_pedido_da_ficha(natureza: str, texto: str) -> None:
    achadas = _divergencias("inicial", INICIAL, [(natureza, texto), ("danos_morais", MORAIS)])
    assert achadas == [("pedido faltando", "danos_materiais"), ("pedido a mais", natureza)]


@pytest.mark.parametrize(
    "texto",
    [
        "o acolhimento dos embargos de declaração",
        "o acolhimento dos embargos, para sanar a contradição entre os fundamentos",
        "o acolhimento dos embargos, com o compromisso de respeito ao contraditório",
    ],
)
def test_acolhimento_sem_o_defeito_da_ficha_reprova(texto: str) -> None:
    peca = [("acolhimento_embargos", texto), INTIMACAO]
    assert _divergencias("embargos", EMBARGOS, peca) == [("pedido faltando", "suprir_omissao")]


@pytest.mark.parametrize(
    ("natureza", "texto"),
    [
        ("suprir_omissao", "o acolhimento, para suprir as omissões apontadas"),
        ("eliminar_contradicao", "o acolhimento, para eliminar a CONTRADIÇÃO apontada"),
        ("esclarecer_obscuridade", "o acolhimento, para esclarecer a obscuridade"),
        ("corrigir_erro_material", "o acolhimento, para corrigir o erro material"),
    ],
)
def test_acolhimento_com_o_mesmo_defeito_passa(natureza: str, texto: str) -> None:
    assert _divergencias("embargos", [(natureza, None)], [("acolhimento_embargos", texto)]) == []


def test_equivalencia_e_de_um_para_um() -> None:
    # Dois pedidos na ficha e um só na peça, nas duas equivalências.
    dois: list[tuple[str, str | None]] = [("danos_materiais", "v1"), ("restituicao_simples", "v1")]
    assert _divergencias("inicial", dois, [("restituicao_simples", DESPESAS)]) == [
        ("pedido faltando", "danos_materiais")
    ]
    materiais: list[tuple[str, str | None]] = [("danos_materiais", "v1"), ("danos_materiais", "v3")]
    um = "a restituição de R$ 180,00 e de R$ 500,00"
    assert _divergencias("inicial", materiais, [("restituicao_simples", um)]) == [
        ("pedido faltando", "danos_materiais")
    ]
    defeitos: list[tuple[str, str | None]] = [
        ("suprir_omissao", None),
        ("eliminar_contradicao", None),
    ]
    os_dois = "o acolhimento, para suprir a omissão e eliminar a contradição"
    assert _divergencias("embargos", defeitos, [("acolhimento_embargos", os_dois)]) == [
        ("pedido faltando", "eliminar_contradicao")
    ]
    # Cada restituição com o seu par: o pedido igual não toma o lugar do equivalente.
    peca = [
        ("danos_materiais", "o ressarcimento de R$ 500,00"),
        ("restituicao_simples", DESPESAS),
    ]
    assert _divergencias("inicial", materiais, peca) == []


@pytest.mark.parametrize(
    ("tipo", "natureza"), [("manifestacao", "ciencia"), ("inicial", "inversao_onus")]
)
def test_acessorio_da_ficha_que_falta_reprova(tipo: str, natureza: str) -> None:
    assert _divergencias(tipo, [(natureza, None)], []) == [("pedido faltando", natureza)]
    assert _divergencias(tipo, [], []) == []


def test_outro_pedido_a_mais_continua_reprovando() -> None:
    dobro = ("restituicao_em_dobro", "a restituição em dobro")
    assert _divergencias("inicial", [], [dobro]) == [("pedido a mais", "restituicao_em_dobro")]
    prazo = ("concessao_prazo", "a concessão de prazo")
    assert _divergencias("manifestacao", [], [prazo]) == [("pedido a mais", "concessao_prazo")]
    for tipo in PERFIL_DO_TIPO:
        assert _divergencias(tipo, [], [("outro", "x")]) == [("pedido outro", "x")]


def test_perfis_com_os_acessorios_decididos() -> None:
    assert _perfil("manifestacao").pedidos_acessorios_padrao == ["ciencia"]
    assert _perfil("inicial").pedidos_acessorios_padrao == [
        "citacao_reu",
        "producao_provas",
        "inversao_onus",
    ]
    assert _perfil("embargos").pedidos_acessorios_padrao == [
        "acolhimento_embargos",
        "intimacao_parte_contraria",
    ]


# ---------------------------------------------------------------------------
# Brief 046, d.4: local e data uma vez só, no Encerramento
# ---------------------------------------------------------------------------


def com_encerramento(dos_pedidos: str = "", encerramento: str = "") -> tuple[str, EstruturaMontada]:
    montada = estrutura()
    fecho = Bloco(
        nome="fecho", titulo="Encerramento", ordem=50, obrigatorio=True, descricao="fecho"
    )
    montada = montada.model_copy(update={"blocos": [*montada.blocos, fecho]})
    texto = rascunho(*COMPLETO, "Encerramento")
    texto = texto.replace("Texto do bloco Dos Pedidos.", f"Pede.\n\n{dos_pedidos}")
    return texto.replace("Texto do bloco Encerramento.", f"Termos.\n\n{encerramento}"), montada


LOCAL_E_DATA = "Rio de Janeiro, 29 de junho de 2026."


def test_local_e_data_uma_vez_no_encerramento_passa() -> None:
    for linha in (LOCAL_E_DATA, f"**{LOCAL_E_DATA}**", "Recife/PE, 1º de março de 2026"):
        r = regras.estrutura(*com_encerramento(encerramento=linha))
        assert r.resposta == "passa", linha
    # Data no meio da frase não é a linha de local e data.
    frase = "Em Recife, a cobrança de 10 de março de 2026 foi contestada."
    r = regras.estrutura(*com_encerramento(frase, LOCAL_E_DATA))
    assert r.resposta == "passa"


def test_local_e_data_repetidos_ou_fora_do_encerramento_reprova() -> None:
    duas = regras.estrutura(*com_encerramento(LOCAL_E_DATA, LOCAL_E_DATA))
    assert duas.resposta == "nao_passa"
    assert [d.regra for d in duas.divergencias] == ["local e data"]
    fora = regras.estrutura(*com_encerramento(LOCAL_E_DATA, "Advogado."))
    assert [(d.regra, d.extraido) for d in fora.divergencias] == [
        ("local e data", f"{LOCAL_E_DATA} (em Dos Pedidos)")
    ]
    no_mesmo = regras.estrutura(*com_encerramento("", f"{LOCAL_E_DATA}\n\nAdv.\n\n{LOCAL_E_DATA}"))
    assert no_mesmo.resposta == "nao_passa"


# ---------------------------------------------------------------------------
# Brief 046, d.1: o endereçamento escrito pelo programa
# ---------------------------------------------------------------------------


def _enderecada(bloco: str, juizo: str | None, comarca: str | None, rito: str) -> str:
    montada = estrutura()
    perfil = Perfil(
        id="p",
        familia="peticao_inicial",
        blocos=[],
        retirar=[],
        ajustar=[],
        pedidos_acessorios_padrao=[],
    )
    texto = rascunho(*COMPLETO).replace("Texto do bloco Endereçamento.", bloco)
    f = ficha()
    f = f.model_copy(update={"processo": f.processo.model_copy(update={"rito": rito})})
    e = extracao(valores=[valor_causa("R$ 64.840,00", 6_484_000)], juizo=juizo, comarca=comarca)
    [item] = regras.conferir(
        texto, e, f, montada, perfil, TERMOS, FERIADOS, configuracao(), ["coerencia_ficha"]
    )
    return item.resposta


def test_formulas_do_rito_sao_as_do_arquivo() -> None:
    from fabrica import enderecamento

    lidas = enderecamento.ler(Arquivos(RAIZ))
    assert set(regras.FORMULAS_DO_RITO) == {"juizado_especial_civel", "procedimento_comum"}
    for rito, formula in regras.FORMULAS_DO_RITO.items():
        assert formula == enderecamento.formula_do_rito(rito, lidas)
    assert "JUIZADO ESPECIAL CÍVEL" in regras.FORMULAS_DO_RITO["juizado_especial_civel"]
    assert "VARA CÍVEL" in regras.FORMULAS_DO_RITO["procedimento_comum"]


@pytest.mark.parametrize("rito", ["juizado_especial_civel", "procedimento_comum"])
def test_enderecamento_com_a_formula_nao_e_comparado(rito: str) -> None:
    formula = regras.FORMULAS_DO_RITO[rito]
    juizo = formula.removeprefix("AO ")
    assert _enderecada(formula, juizo, "[CIDADE/UF]", rito) == "passa"
    assert _enderecada(formula, juizo.partition(" DA COMARCA")[0], None, rito) == "passa"
    # A comarca lida de outro lugar da peça continua comparada com a ficha.
    assert _enderecada(formula, juizo, "Campinas", rito) == "passa"
    assert _enderecada(formula, juizo, "Recife", rito) == "nao_passa"


def test_enderecamento_diferente_da_formula_continua_comparado() -> None:
    rito = "juizado_especial_civel"
    formula = regras.FORMULAS_DO_RITO[rito]
    trocado = formula.replace(
        "JUIZADO ESPECIAL CÍVEL DA COMARCA DE [CIDADE/UF]",
        "Vara da Fazenda Pública da Comarca de Campinas",
    )
    juizo = "Vara da Fazenda Pública da Comarca de Campinas"
    assert _enderecada(trocado, juizo, "Campinas", rito) == "nao_passa"
    # A fórmula do outro rito não é a deste.
    outra = regras.FORMULAS_DO_RITO["procedimento_comum"]
    assert _enderecada(outra, outra.removeprefix("AO "), None, rito) == "nao_passa"
