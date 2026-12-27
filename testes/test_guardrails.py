"""Teste de aceite do brief 059, seções 1 a 3 e 7: o guardrail só vale depois de aprovado.

API, Ollama e porteiro de mentira, pasta temporária: nenhum modelo é chamado.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from fabrica import __main__ as principal
from fabrica import atualizacao, base, elementos, guardrails, propagacao, revisao_trechos
from fabrica.comum.formatos import ConferenciaDeTrocas, ValidacoesRodada
from fabrica.conferencia import citacoes
from testes.apoio_acervo import NORMAS, Lotes, com_lotes, texto_atual
from testes.apoio_api import textos_do_envio
from testes.test_atualizacao import _aplicar, _enviados
from testes.test_base import (
    PETICAO_OK,
    Ambiente,
    malformada,
    texto,
    triagem,
    trocas_conferidas,
)
from testes.test_interface import Pagina
from testes.test_propagacao import PARECIDO, _classificar, _reprovar
from testes.test_propagacao_local import CHEIO
from testes.test_redacao import INICIAL, REF, corrigir, divergencias, montar, pedido

NOVO_TEXTO = "Texto corrigido pelo responsável."
RAIZ = Path(__file__).resolve().parent.parent


@pytest.fixture
def amb(tmp_path: Path) -> Ambiente:
    novo = Ambiente(tmp_path)
    novo.api.sempre = "muda"
    return novo


@pytest.fixture
def lotes(amb: Ambiente) -> Lotes:
    return com_lotes(amb)


def _tres(amb: Any, aprovados: bool = False) -> None:
    """Uma correção de cada tipo: ao redator, ao conferente e do programa."""
    corrigir(amb, "K0001", "orientacao_ao_redator", aprovado=aprovados)
    corrigir(amb, "K0002", "pergunta_ao_conferente", aprovado=aprovados)
    corrigir(amb, "K0003", "regra_do_programa", padrao_proibido=r"Lei 9\.099", aprovado=aprovados)


def _onde_aparecem(amb: Ambiente, caso: str = "B01") -> dict[str, str]:
    """O que cada uma das quatro portas usa, depois de rodar o caso."""
    amb.rodar([caso])
    nome = next(p for p in amb.pedidos("*base_redacao*") if f"{caso}_v1" in p)
    redacao = amb.arquivos.ler_texto(nome)
    nome = next(p for p in amb.pedidos("*base_conferencia*") if f"{caso}_v1" in p)
    conferencia = amb.arquivos.ler_texto(nome)
    programa = base.regras_do_programa(PETICAO_OK, INICIAL, amb.servicos)
    ficha = atualizacao._ficha(amb.arquivos, "b01", "B01")
    origem = atualizacao.Origem("K0001", "b01", "B01", "C11", INICIAL, None, None)
    return {
        "redacao": redacao,
        "conferencia": conferencia,
        "programa": " ".join(f"{d.regra} {d.ficha}" for d in programa.divergencias),
        "em_vigor": atualizacao._estrutura(origem, ficha, amb.servicos, {}),
    }


DAS_PORTAS = {
    "redacao": "K0001",
    "conferencia": "K0002",
    "programa": "K0003",
    "em_vigor": "K0001",
}

# 1 ------------------------------------------------------------------------


@pytest.mark.parametrize("situacao", ["a_aprovar", "desligado"])
def test_sem_aprovacao_nao_entra_em_porta_nenhuma(amb: Ambiente, situacao: str) -> None:
    _tres(amb)
    if situacao == "desligado":
        for id_ in ("K0001", "K0002", "K0003"):
            guardrails.decidir(id_, "aprovar", "", amb.servicos)
            guardrails.decidir(id_, "desligar", "", amb.servicos)
    assert guardrails.guardrails_vigentes(amb.arquivos) == []
    for porta, dito in _onde_aparecem(amb).items():
        assert not re.search(r"K000\d", dito), porta


# 2 ------------------------------------------------------------------------


def test_aprovado_com_texto_corrigido_vale_nos_quatro_lugares(amb: Ambiente) -> None:
    _tres(amb)
    amb.rodar(["B01"])  # a petição aprovada antes, em que a atualização se apoia
    for id_ in ("K0001", "K0002", "K0003"):
        guardrails.decidir(id_, "corrigir", f"{NOVO_TEXTO} ({id_})", amb.servicos)
    amb.api.conferencias.append(_conferencia_com("K0002"))
    for porta, dito in _onde_aparecem(amb, "B03").items():
        id_ = DAS_PORTAS[porta]
        assert f"{NOVO_TEXTO} ({id_})" in dito, porta
        assert f"Texto da {id_}." not in dito, porta


def _conferencia_com(id_: str) -> Any:
    from testes.test_base import _caso_do_pedido, resposta_conferencia

    def responder(argumentos: dict[str, Any]) -> Any:
        dados = resposta_conferencia(_caso_do_pedido(argumentos))
        dados["itens"].append({"item": f"correcao_{id_}", "resposta": "passa", "trecho": "x"})
        return texto(dados)(argumentos)

    return responder


# 3 ------------------------------------------------------------------------


def _duas(amb: Any) -> None:
    corrigir(amb, "K0001", "orientacao_ao_redator")
    corrigir(amb, "K0003", "regra_do_programa", padrao_proibido=r"Lei 9\.099")
    corrigir(amb, "K0005", "orientacao_ao_redator", aprovado=False)


def test_rodada_aberta_segue_com_o_texto_da_abertura(tmp_path: Path) -> None:
    amb = montar(tmp_path, _duas)
    lida = amb.arquivos.ler_json("saida/preparacao/e01_validacoes.json", ValidacoesRodada)
    assert lida.guardrails is not None and [c.id for c in lida.guardrails] == ["K0001", "K0003"]
    guardrails.decidir("K0001", "corrigir", NOVO_TEXTO, amb.servicos)
    guardrails.decidir("K0003", "desligar", "", amb.servicos)
    guardrails.decidir("K0005", "aprovar", "", amb.servicos)
    parte = next(x.texto for x in pedido(amb, REF).partes if x.nome == "estrutura")
    assert "K0001: Texto da K0001." in parte
    assert NOVO_TEXTO not in parte and "K0005" not in parte
    [d] = divergencias(amb, "A cobrança segue a Lei 9.099/1995.")
    assert "Texto da K0003." in d.ficha


def test_rodada_antiga_sem_o_campo_abre_como_antes(tmp_path: Path) -> None:
    amb = montar(tmp_path, _duas)
    caminho = amb.raiz / "saida/preparacao/e01_validacoes.json"
    dados = json.loads(caminho.read_text("utf-8"))
    del dados["guardrails"]
    caminho.write_text(json.dumps(dados), "utf-8")
    guardrails.decidir("K0001", "corrigir", NOVO_TEXTO, amb.servicos)
    parte = next(x.texto for x in pedido(amb, REF).partes if x.nome == "estrutura")
    assert "K0001: Texto da K0001." in parte and NOVO_TEXTO not in parte
    assert len(divergencias(amb, "A cobrança segue a Lei 9.099/1995.")) == 1


def test_abrir_o_ensaio_avisa_quantos_esperam(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    amb = montar(tmp_path, _duas)
    capsys.readouterr()
    assert principal.executar(["ensaio", "--novo"], amb.servicos) == 0
    assert "1 guardrail espera a sua aprovação" in capsys.readouterr().out


# 4 ------------------------------------------------------------------------


def _com_caso_dificil(amb: Ambiente, lotes: Lotes) -> None:
    amb.rodar(["B01"])
    for n in (1, 2):
        lotes.por(f"L01_0{n}", ("C11", f"{PARECIDO} Caso {n}."))
    _classificar(amb, termos_de_busca=["a inscrição"], texto="Regra que a IA leu.")
    _reprovar(amb, "Diga que a inscrição foi indevida.")
    amb.local.reescritas = [CHEIO]
    amb.api.trocas = [trocas_conferidas("nao_serve", "serve")]
    assert _aplicar(amb) == 0


def test_decidir_nao_chama_ia_nem_muda_peticao_nem_rele(amb: Ambiente, lotes: Lotes) -> None:
    _com_caso_dificil(amb, lotes)
    antes = len(amb.api.enviados), len(amb.local.enviados)
    textos = [texto_atual(amb, x) for x in ("b01_B01", "L01_01", "L01_02")]
    guardrails.decidir("K0001", "aprovar", "", amb.servicos)
    guardrails.decidir("K0001", "corrigir", NOVO_TEXTO, amb.servicos)
    guardrails.decidir("K0001", "desligar", "", amb.servicos)
    guardrails.decidir("K0001", "ligar", "", amb.servicos)
    assert _aplicar(amb) == 0  # nem a aplicação seguinte pede de novo o que já foi pago
    assert (len(amb.api.enviados), len(amb.local.enviados)) == antes
    assert [texto_atual(amb, x) for x in ("b01_B01", "L01_01", "L01_02")] == textos


def test_caso_dificil_usa_o_texto_aprovado_na_escrita_e_na_conferencia(
    amb: Ambiente, lotes: Lotes
) -> None:
    _com_caso_dificil(amb, lotes)
    guardrails.decidir("K0001", "corrigir", NOVO_TEXTO, amb.servicos)
    lidas = len(_enviados(amb, "triagem"))
    [caso] = propagacao.duvidas(amb.servicos)
    melhor = CHEIO.replace("continuava", "ainda continuava")
    amb.api.atualizacoes = [
        texto({"decisao": "atualiza", "trecho_novo": melhor, "justificativa": "Pela regra."})
    ]
    propagacao.mandar([caso.id], amb.servicos)
    for campo in ("trecho_novo", "trocas_conferidas"):
        ultimo = "\n".join(textos_do_envio(_enviados(amb, campo)[-1]))
        assert NOVO_TEXTO in ultimo and "Regra que a IA leu." not in ultimo
    assert len(_enviados(amb, "triagem")) == lidas
    assert melhor in texto_atual(amb, "L01_01")


def test_propagacao_nao_espera_a_aprovacao(amb: Ambiente, lotes: Lotes) -> None:
    _com_caso_dificil(amb, lotes)
    assert guardrails.guardrails_vigentes(amb.arquivos) == []
    assert CHEIO in texto_atual(amb, "L01_02")


# 5 e a aba ----------------------------------------------------------------


def _sugerido() -> str:
    dados = json.loads((RAIZ / guardrails.SUGERIDOS).read_text("utf-8"))
    return next(s["texto"] for s in dados["sugestoes"] if s["id"] == "K0001")


@pytest.fixture
def pagina(amb: Ambiente, lotes: Lotes) -> Iterator[Pagina]:
    amb.rodar(["B01"])
    _tres(amb)
    aberta = Pagina(amb)
    yield aberta
    aberta.fechar()


def test_a_aba_mostra_o_que_espera_e_usar_este_texto_grava_e_aprova(
    amb: Ambiente, pagina: Pagina
) -> None:
    lida = pagina.get("/api/guardrails")
    assert lida["esperam"] == 3
    cartoes = {c["id"]: c for c in lida["cartoes"]}
    assert cartoes["K0001"]["sugerido"] == _sugerido()
    assert cartoes["K0001"]["situacao"] == "a_aprovar"
    assert "C11" not in cartoes["K0001"]["onde_vale"]
    assert "quem escreve" in cartoes["K0001"]["uso"] and cartoes["K0001"]["motivo"]
    assert "quem confere" in cartoes["K0002"]["uso"]
    assert "o programa procura por: Lei 9" in cartoes["K0003"]["uso"]
    enviados = len(amb.api.enviados)
    corpo = {"id": "K0001", "acao": "corrigir", "texto": _sugerido()}
    status, dados = pagina.post("/api/guardrail", corpo)
    assert status == 200, dados
    assert dados["esperam"] == 2 and "Vale para as próximas petições" in dados["frase"]
    [vigente] = guardrails.guardrails_vigentes(amb.arquivos)
    assert (vigente.id, vigente.classificada.texto) == ("K0001", _sugerido())
    assert len(amb.api.enviados) == enviados
    [linha] = guardrails.decisoes(amb.arquivos)
    assert linha.texto_anterior == "Texto da K0001." and linha.situacao == "aprovado"


def test_acao_que_nao_cabe_e_recusada(amb: Ambiente, pagina: Pagina) -> None:
    for corpo in (
        {"id": "K0099", "acao": "aprovar"},
        {"id": "K0001", "acao": "corrigir", "texto": "  "},
        {"id": "K0001", "acao": "ligar"},
        {"id": "K0001", "acao": "apagar"},
    ):
        status, dados = pagina.post("/api/guardrail", corpo)
        assert status == 400 and dados["erro"], corpo
    assert guardrails.decisoes(amb.arquivos) == []


def test_norma_fora_da_lista_e_avisada(amb: Ambiente, pagina: Pagina) -> None:
    fora = "Cite o art. 5º da Lei 12.345/2099."
    corrigir(amb, "K0004", "orientacao_ao_redator", aprovado=False, texto=fora)
    cartoes = {c["id"]: c for c in pagina.get("/api/guardrails")["cartoes"]}
    [norma] = cartoes["K0004"]["normas"]
    assert norma["aviso"] == "A IA citou esta norma. Confira antes de aprovar"
    # Só aprovada, a norma da IA continua fora da lista da fábrica.
    pagina.post("/api/guardrail", {"id": "K0004", "acao": "aprovar"})
    assert citacoes.normas(amb.arquivos).bloqueadas("Conforme o art. 5º da Lei 12.345/2099.")
    # Escrita pelo responsável, segue a regra do brief 056.
    escrito = "Cite sempre o art. 5º da Lei 54.321/2098."
    pagina.post("/api/guardrail", {"id": "K0004", "acao": "corrigir", "texto": escrito})
    assert not citacoes.normas(amb.arquivos).bloqueadas("Conforme o art. 5º da Lei 54.321/2098.")
    assert citacoes.normas(amb.arquivos).bloqueadas("Conforme o art. 5º da Lei 12.345/2099.")
    pagina.post("/api/guardrail", {"id": "K0004", "acao": "desligar"})
    assert citacoes.normas(amb.arquivos).bloqueadas("Conforme o art. 5º da Lei 54.321/2098.")


# 6 e 7: as propostas ------------------------------------------------------

CABECALHO = "id;lote;tipo;item;gravidade;onde;trecho;problema;correcao;porque;precisa_de_norma_nova"


def _problemas(lotes: Lotes, *linhas: tuple[str, str, str]) -> None:
    """(petição, onde, problema)."""
    pasta = lotes.raiz / "revisao_api"
    pasta.mkdir(exist_ok=True)
    corpo = [
        f'{p};01;Mandado de Segurança;fundamento;grave;{onde};"Trecho; da {p}.";{dito};c;p;nao'
        for p, onde, dito in linhas
    ]
    (pasta / "problemas_confirmados.csv").write_text(
        "\n".join([CABECALHO, *corpo]) + "\n", "utf-8-sig"
    )


REPETIDO = "O pedido não repete o valor dos fatos, exigido pelo art. 41 do CPP."


def _com_problemas(lotes: Lotes) -> None:
    _problemas(
        lotes,
        *((f"L01_0{n}", "peticao", REPETIDO) for n in (1, 2, 3)),
        ("L01_03", "peticao", "Outro problema."),
        ("L01_04", "ficha", "Problema da ficha."),
        *((x, "peticao", "Alarme falso.") for x in ("L10_051_v2", "L10_054", "L10_055")),
        ("L06_049", "peticao", "Alarme falso."),
    )


def _proposta(ids: list[str], **mudar: Any) -> dict[str, Any]:
    return {
        "texto": "O pedido repete o valor dos fatos.",
        "tipo": "orientacao_ao_redator",
        "onde_vale": "todas",
        "tipo_de_peca": "",
        "elemento": "",
        "problemas": ids,
        **mudar,
    }


TRES = ["L01_01.1", "L01_02.1", "L01_03.1"]


def _propostas(amb: Ambiente, *lista: dict[str, Any]) -> None:
    amb.api.guardrails = [texto({"propostas_de_guardrail": list(lista)})]


def test_o_pedido_leva_so_os_problemas_das_peticoes(amb: Ambiente, lotes: Lotes) -> None:
    _com_problemas(lotes)
    corrigir(amb, "K0001", "orientacao_ao_redator", aprovado=False)
    estimativa = guardrails.estimar(amb.servicos)
    assert (estimativa.problemas, estimativa.peticoes) == (4, 3)
    assert 0 < estimativa.provavel < estimativa.maximo
    guardrails.procurar(amb.servicos)
    [enviado] = _enviados(amb, "propostas_de_guardrail")
    dito = "\n".join(textos_do_envio(enviado))
    assert all(f"L01_0{n}" in dito for n in (1, 2, 3)) and "Trecho; da L01_01." in dito
    assert "Alarme falso" not in dito and "L06_049" not in dito and "L10_05" not in dito
    assert "Problema da ficha" not in dito and "L01_04" not in dito
    assert "Texto da K0001." in dito  # para não repetir


@pytest.mark.parametrize(
    ("mudar", "porque"),
    [
        ({"problemas": ["L01_01.1", "L01_03.1", "L01_03.2"]}, "2 petições"),
        ({"problemas": [*TRES, "L09_99.1"]}, "L09_99.1"),
        ({"texto": "Cite o art. 319 do CPC."}, "art. 319"),
        ({"texto": "Cite o art. 319."}, "art. 319"),
        ({"onde_vale": "elemento", "elemento": "C99"}, "C99"),
        ({"onde_vale": "tipo_de_peca", "tipo_de_peca": "Peça inventada"}, "Peça inventada"),
    ],
)
def test_proposta_que_falha_e_descartada_com_o_porque(
    amb: Ambiente, lotes: Lotes, mudar: dict[str, Any], porque: str
) -> None:
    _com_problemas(lotes)
    boa = _proposta(TRES, texto="O pedido segue o art. 41 do CPP.")
    _propostas(amb, _proposta(TRES, **mudar), boa)
    lida = guardrails.procurar(amb.servicos)
    assert [p.id for p in lida.propostas] == ["G0001"]
    [fora] = lida.descartadas
    assert porque in fora.porque


def test_proposta_entra_sem_valer_e_aprovada_vale(amb: Ambiente, lotes: Lotes) -> None:
    _com_problemas(lotes)
    do_elemento = _proposta(TRES, onde_vale="elemento", elemento="C13")
    pergunta = _proposta(TRES, tipo="pergunta_ao_conferente", texto="O pedido repete o valor?")
    _propostas(amb, do_elemento, pergunta)
    amb.rodar(["B01"])
    antes = texto_atual(amb, "b01_B01")
    guardrails.procurar(amb.servicos)
    assert guardrails.guardrails_vigentes(amb.arquivos) == []
    assert guardrails.esperam(amb.arquivos) == 2
    cartoes = {c.id: c for c in guardrails.cartoes(amb.servicos)}
    assert [p.peticao for p in cartoes["G0001"].problemas] == ["L01_01", "L01_02", "L01_03"]
    assert "C13" not in cartoes["G0001"].onde_vale
    assert cartoes["G0002"].onde_vale == "em todas as petições"
    for id_ in ("G0001", "G0002"):
        guardrails.decidir(id_, "aprovar", "", amb.servicos)
    amb.api.conferencias.append(_conferencia_com("G0002"))
    base.rodar("b02", ["B01"], amb.servicos)
    partes = {
        t: next(amb.arquivos.ler_texto(p) for p in amb.pedidos(f"*{t}*") if "b02_B01" in p)
        for t in ("base_redacao", "base_conferencia")
    }
    assert "G0001: O pedido repete o valor dos fatos." in partes["base_redacao"]
    assert "correcao_G0002" in partes["base_conferencia"]
    assert amb.arquivos.existe("saida/base/b02/aprovadas/B01_ficha_escolha.json")
    assert texto_atual(amb, "b01_B01") == antes
    assert elementos.Banco(amb.arquivos).historicos()  # o item G é lido como o K


def test_o_mesmo_arquivo_e_pago_uma_vez_so(amb: Ambiente, lotes: Lotes) -> None:
    _com_problemas(lotes)
    _propostas(amb, _proposta(TRES))
    guardrails.procurar(amb.servicos)
    guardrails.procurar(amb.servicos)
    assert len(_enviados(amb, "propostas_de_guardrail")) == 1
    assert guardrails.estimar(amb.servicos).ja_lido
    assert len(guardrails.propostas(amb.arquivos)) == 1
    # Um arquivo novo, com o mesmo cabeçalho, pode ser lido depois.
    _problemas(lotes, *((f"L02_0{n}", "peticao", REPETIDO) for n in (1, 2, 3, 4)))
    outra = _proposta([f"L02_0{n}.1" for n in (1, 2, 3)], texto="Some os valores dos pedidos.")
    _propostas(amb, outra)
    assert not guardrails.estimar(amb.servicos).ja_lido
    assert [p.id for p in guardrails.procurar(amb.servicos).propostas] == ["G0002"]


def test_resposta_fora_do_formato_tem_um_reenvio(amb: Ambiente, lotes: Lotes) -> None:
    _com_problemas(lotes)
    amb.api.guardrails = [malformada(), malformada()]
    with pytest.raises(guardrails.ErroGuardrails):
        guardrails.procurar(amb.servicos)
    assert len(_enviados(amb, "propostas_de_guardrail")) == 2
    assert guardrails.propostas(amb.arquivos) == []


def test_a_pagina_mostra_o_custo_e_so_roda_com_a_confirmacao(
    amb: Ambiente, lotes: Lotes, pagina: Pagina
) -> None:
    _com_problemas(lotes)
    _propostas(amb, _proposta(TRES))
    status, dados = pagina.post("/api/guardrails/procurar", {"codigo": "outro"})
    assert status == 400 and _enviados(amb, "propostas_de_guardrail") == []
    status, dados = pagina.post("/api/guardrails/estimar", {})
    assert status == 200 and dados["problemas"] == 4 and dados["provavel"] < dados["maximo"]
    assert _enviados(amb, "propostas_de_guardrail") == []
    status, dados = pagina.post("/api/guardrails/procurar", {"codigo": dados["codigo"]})
    assert status == 200, dados
    assert pagina.esperar()["erro"] is None
    assert pagina.get("/api/guardrails")["esperam"] == 4


# 12 -----------------------------------------------------------------------

DOS_CASOS = NORMAS + (
    "Lei 8.429/1992;art. 9º, I, IV, VII e XI;https://www.planalto.gov.br/ccivil_03/leis/l8429.htm"
    ";25/12/2026;enriquecimento ilícito: uso de máquina e servidor\n"
    "Lei 8.429/1992;art. 17-B;https://www.planalto.gov.br/ccivil_03/leis/l8429.htm;25/12/2026"
    ";acordo de não persecução civil\n"
    "Lei 8.429/1992;art. 17-B, I;https://www.planalto.gov.br/ccivil_03/leis/l8429.htm"
    ";25/12/2026;ressarcimento integral\n"
    "Lei 8.429/1992;art. 17-B, § 1º, III;https://www.planalto.gov.br/ccivil_03/leis/l8429.htm"
    ";25/12/2026;homologação do juiz\n"
    "CPC;art. 75;https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2015/lei/l13105.htm"
    ";25/12/2026;quem representa o Município em juízo\n"
)
L09_27 = (
    "O município pode propor esta ação, porque foi ele o prejudicado.",
    "O município pode propor esta ação, porque foi ele o prejudicado: o réu usou em proveito "
    "próprio máquina e servidor municipais (art. 9º, IV, da Lei 8.429/1992), e o município está "
    "em juízo representado por seu procurador (art. 75 do Código de Processo Civil – Lei "
    "13.105/2015).",
)
L09_50 = (
    "O município foi o prejudicado. Por isso, pode propor a ação e também o acordo.",
    "O município foi o prejudicado. Por isso, pode propor a ação e também o acordo de não "
    "persecução civil. O acordo exige o ressarcimento integral do dano (art. 17-B, caput, da Lei "
    "8.429/1992) e só vale depois de homologado pelo juiz (art. 17-B, § 1º, III, da mesma lei).",
)


def _da_norma(amb: Ambiente, lotes: Lotes, par: tuple[str, str], *respostas: Any) -> None:
    (lotes.raiz / "normas_conferidas.csv").write_text(DOS_CASOS, "utf-8-sig")
    amb.rodar(["B01"])
    # As normas já estão em outra parte da petição: por isso o programa não as barra.
    citadas = " ".join(re.findall(r"\(([^)]*art\. [^)]*)\)", par[1]))
    lotes.por("L09_27", ("C11", par[0]), ("C12", citadas.replace("mesma lei", "Lei 8.429/1992")))
    _classificar(amb, termos_de_busca=["município"])
    _reprovar(amb, "Diga a norma em que a afirmação se apoia.")
    amb.api.triagens = [triagem("muda")]
    amb.local.reescritas = [par[1]]
    amb.api.trocas = list(respostas)
    assert _aplicar(amb) == 0


@pytest.mark.parametrize(("par", "quantas"), [(L09_27, 2), (L09_50, 2)])
def test_uma_norma_que_nao_sustenta_recusa_a_troca(
    amb: Ambiente, lotes: Lotes, par: tuple[str, str], quantas: int
) -> None:
    _da_norma(amb, lotes, par, trocas_conferidas("serve", nao_sustentam=[1]))
    [enviado] = _enviados(amb, "trocas_conferidas")
    dito = "\n".join(textos_do_envio(enviado))
    acrescentadas = dito.split("### Normas acrescentadas pelo texto novo da troca 1", 1)[1]
    acrescentadas = acrescentadas.split("\n### ", 1)[0]
    assert len(re.findall(r"^\d+\. ", acrescentadas, re.M)) == quantas
    if par is L09_50:  # o que a lista diz do inciso vai junto com o caput
        assert "ressarcimento integral" in acrescentadas
    assert texto_atual(amb, "L09_27").count(par[0]) == 1
    [caso] = propagacao.duvidas(amb.servicos)
    assert caso.proposta == par[1] and "não sustenta" in caso.motivo
    [linha] = amb.arquivos.ler_linhas(propagacao.CONFERENCIAS, ConferenciaDeTrocas)
    assert linha.trocas[0].resposta == "nao_serve"
    assert [n.sustenta for n in linha.trocas[0].normas] == ["nao", "sim"]


def test_com_todas_as_normas_sustentando_a_troca_entra(amb: Ambiente, lotes: Lotes) -> None:
    _da_norma(amb, lotes, L09_27, trocas_conferidas("serve"))
    assert L09_27[1] in texto_atual(amb, "L09_27")


def test_norma_nao_julgada_tem_um_reenvio_e_depois_vira_caso_dificil(
    amb: Ambiente, lotes: Lotes
) -> None:
    faltou = trocas_conferidas("serve", nao_julgadas=[2])
    _da_norma(amb, lotes, L09_27, faltou, faltou)
    assert len(_enviados(amb, "trocas_conferidas")) == 2
    assert L09_27[1] not in texto_atual(amb, "L09_27")
    [caso] = propagacao.duvidas(amb.servicos)
    assert caso.proposta == L09_27[1]


def test_a_instrucao_da_conferencia_pede_norma_por_norma() -> None:
    instrucao = " ".join((RAIZ / "instrucoes/conferir_trocas.md").read_text("utf-8").split())
    for frase in ("mesmo assunto não basta", "inciso", "caput", "e não a sua lembrança"):
        assert frase in instrucao


# 13 -----------------------------------------------------------------------


def test_norma_inventada_pela_ia_continua_barrada(amb: Ambiente, lotes: Lotes) -> None:
    inventada = f"{L09_27[0]} Aplica-se a Lei 12.345/2099."
    _da_norma(amb, lotes, (L09_27[0], inventada))
    assert _enviados(amb, "trocas_conferidas") == []  # o programa barra antes da API
    assert "12.345" not in texto_atual(amb, "L09_27")


def test_correcoes_continua_como_estava(amb: Ambiente) -> None:
    _tres(amb)
    caminho = amb.raiz / revisao_trechos.CORRECOES
    antes = caminho.read_bytes()
    guardrails.decidir("K0001", "corrigir", NOVO_TEXTO, amb.servicos)
    assert caminho.read_bytes() == antes
