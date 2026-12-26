"""Teste de aceite do brief 057: a propagação pela LLM local e os casos difíceis.

API, Ollama e porteiro de mentira, pasta temporária: nenhum modelo é chamado.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path
from typing import Any

import anthropic
import httpx2
import pytest

from fabrica import acervo, propagacao, revisao_trechos
from fabrica.comum.formatos import (
    ComparacaoLocal,
    NormaDoResponsavel,
    Reprovacao,
    Triagem,
)
from fabrica.conferencia import citacoes
from testes.apoio_acervo import Lotes, classificada, com_lotes, impressoes, situacoes, texto_atual
from testes.apoio_local import MANTEM, MUDA, NAO_COMBINA, tarefas
from testes.test_api_claude import REQUISICAO
from testes.test_atualizacao import Interrompido, _enviados
from testes.test_base import RODADA, Ambiente, recusa, triagem
from testes.test_interface import C11_B01, Pagina, _decisao, rodar_js
from testes.test_propagacao import (
    CERTO,
    FATOS,
    NOVO,
    PARECIDO,
    _atualiza,
    _classificar,
    _com_config,
    _confirma,
    _reprovar,
)

RAIZ = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location(
    "comparar_triagem_local", RAIZ / "scripts/comparar_triagem_local.py"
)
assert _spec is not None and _spec.loader is not None
comparar = importlib.util.module_from_spec(_spec)
sys.modules["comparar_triagem_local"] = comparar
_spec.loader.exec_module(comparar)

MOTIVO = "Diga que a inscrição foi indevida."
ID = "L01_01"
# Tira só "Caso N." do trecho: abaixo dos 30%.
CHEIO = PARECIDO.replace("a inscrição de", "a inscrição indevida de")


@pytest.fixture
def amb(tmp_path: Path) -> Ambiente:
    return Ambiente(tmp_path)


@pytest.fixture
def lotes(amb: Ambiente) -> Lotes:
    return com_lotes(amb)


def _pronta(amb: Ambiente, lotes: Lotes, *textos: str, **mudar: Any) -> None:
    """A B01 com o trecho 4 reprovado, e uma petição de lote por texto."""
    amb.rodar(["B01"])
    for n, lido in enumerate(textos, start=1):
        lotes.por(f"L01_{n:02d}", ("C11", lido), ("C12", f"Provas da {n}."))
    _classificar(amb, **{"termos_de_busca": ["a inscrição"], **mudar})
    _reprovar(amb, MOTIVO)


def _aplicar(amb: Ambiente) -> revisao_trechos.ResultadoRevisao:
    return revisao_trechos.aplicar(RODADA, amb.servicos)


def _versoes(amb: Ambiente) -> list[str]:
    pasta = amb.raiz / "saida" / "acervo" / "versoes"
    return sorted(c.name for c in pasta.glob("*")) if pasta.exists() else []


def _casos(amb: Ambiente) -> list[propagacao.Duvida]:
    return propagacao.duvidas(amb.servicos)


# 1 ------------------------------------------------------------------------


def test_88_trechos_e_nenhum_vai_para_a_api(amb: Ambiente, lotes: Lotes) -> None:
    _pronta(amb, lotes, *(f"{PARECIDO} Caso {n}." for n in range(1, 89)))
    amb.local.decisoes = [MUDA, NAO_COMBINA]
    amb.local.reescritas = [f"{NOVO} Caso 1."]
    enviados = len(amb.api.enviados)
    _aplicar(amb)
    assert len(amb.api.enviados) == enviados + 1  # só a leitura da correção
    assert "padrao_proibido" in json.dumps(amb.api.enviados[-1]["output_config"])
    assert len(amb.local.pedidos("local_tem_o_problema")) == 88
    assert len(amb.local.pedidos("local_ja_atende")) == 88
    assert len(amb.local.pedidos("local_reescrever")) == 1
    assert len(amb.porteiro.pedidos) == 1  # uma vez só, por lote
    assert NOVO in texto_atual(amb, ID) and [d.onde for d in _casos(amb)] == [[("L01_02", 1)]]
    # Aplicar de novo não pede nada, a ninguém.
    antes = len(amb.local.enviados)
    _aplicar(amb)
    assert (len(amb.local.enviados), len(amb.api.enviados)) == (antes, enviados + 1)


# 2 e 3 ---------------------------------------------------------------------


@pytest.mark.parametrize(
    ("respostas", "situacao"),
    [
        (MUDA, "mudou"),
        (MANTEM, "mantida"),
        (NAO_COMBINA, "duvida"),
        (("nao_tem", "nao_atende"), "duvida"),
        (("preciso_ver_mais", "atende"), "duvida"),
        (("tem", "preciso_ver_mais"), "duvida"),
    ],
)
def test_as_combinacoes_das_duas_perguntas(
    amb: Ambiente, lotes: Lotes, respostas: tuple[str, str], situacao: str
) -> None:
    _pronta(amb, lotes, PARECIDO)
    amb.local.decisoes = [respostas]
    amb.local.reescritas = [NOVO]
    _aplicar(amb)
    assert situacoes(amb, "K0001")[ID] == [(situacao, "conteudo")]
    assert (NOVO if situacao == "mudou" else PARECIDO) in texto_atual(amb, ID)
    casos = _casos(amb)
    assert len(casos) == (situacao == "duvida")
    assert all(c.motivo and "\n" not in c.motivo and c.vai_a_api for c in casos)


CURTO = "[NOME DO IMPETRANTE] soube em [DATA]."


@pytest.mark.parametrize(
    ("caso", "diz", "proposta"),
    [
        ("tem_fora_do_formato", propagacao.FORA_DO_FORMATO, ""),
        ("atende_fora_do_formato", propagacao.FORA_DO_FORMATO, ""),
        ("reescrita_fora_do_formato", propagacao.FORA_DO_FORMATO, ""),
        ("confirmacao_fora_do_formato", propagacao.FORA_DO_FORMATO, NOVO),
        ("dado_que_parece_real", "", ""),
        ("norma_de_fora", "12.345/2099", None),
        ("remove_mais_de_30", "54%", CURTO),
        ("nao_confirma", "O rito desta petição é outro.", NOVO),
        ("igual_ao_antigo", "", ""),
        ("nao_cabe", propagacao.NAO_CABE, ""),
    ],
)
def test_cada_condicao_leva_a_caso_dificil_sem_mudar(
    amb: Ambiente, lotes: Lotes, caso: str, diz: str, proposta: str | None
) -> None:
    lido = PARECIDO if caso != "nao_cabe" else f"{PARECIDO} " + "Texto longo. " * 20_000
    _pronta(amb, lotes, lido)
    local = amb.local
    novos = {
        "dado_que_parece_real": NOVO.replace("[DATA]", "10/03/2026"),
        "norma_de_fora": NOVO + " Aplica-se a Lei 12.345/2099.",
        "remove_mais_de_30": CURTO,
        "igual_ao_antigo": PARECIDO,
    }
    local.sempre_muda(novos.get(caso, NOVO))
    if caso.endswith("fora_do_formato"):
        tarefa = {
            "tem": "local_tem_o_problema",
            "atende": "local_ja_atende",
            "reescrita": "local_reescrever",
            "confirmacao": "local_confirmar",
        }[caso.split("_")[0]]
        local.cruas[tarefa] = ["não é JSON"] * 2  # um novo pedido, e só
    if caso == "nao_confirma":
        local.confirmacoes = ["nao_serve"]
    enviados = len(amb.api.enviados)
    _aplicar(amb)
    assert len(amb.api.enviados) == enviados + 1
    assert lido.strip() in texto_atual(amb, ID) and _versoes(amb) == []
    [dificil] = _casos(amb)
    assert diz in dificil.motivo and dificil.motivo
    if proposta is not None:
        assert dificil.proposta == proposta
    if caso.endswith("fora_do_formato"):
        assert local.cruas[tarefa] == [] and len(local.pedidos(tarefa)) == 2


def test_uma_resposta_fora_do_formato_e_pedida_de_novo_e_vale(amb: Ambiente, lotes: Lotes) -> None:
    _pronta(amb, lotes, PARECIDO)
    amb.local.sempre_muda(NOVO)
    amb.local.cruas["local_reescrever"] = ["não é JSON"]
    _aplicar(amb)
    assert NOVO in texto_atual(amb, ID) and _casos(amb) == []


def test_na_peticao_modelo_o_caso_dificil_nao_conta_em_a_revisar(
    amb: Ambiente, lotes: Lotes
) -> None:
    amb.rodar(["B01", "B03"])
    _classificar(amb, busca_completa=True)
    _reprovar(amb, MOTIVO)
    pagina = Pagina(amb)
    antes = pagina.get(f"/api/peticoes?rodada={RODADA}")["peticoes"][1]["a_revisar"]
    amb.local.sempre = NAO_COMBINA
    _aplicar(amb)
    assert [d.onde[0][0] for d in _casos(amb)] == ["b01_B03"]
    depois = pagina.get(f"/api/peticoes?rodada={RODADA}")["peticoes"][1]["a_revisar"]
    pagina.fechar()
    assert depois == antes and FATOS in texto_atual(amb, "b01_B03")


# 4 ------------------------------------------------------------------------


@pytest.mark.parametrize("porta", ["lote", "modelo", "grupo", "proposta", "troca_da_leitura"])
def test_norma_inventada_pela_local_nao_entra(amb: Ambiente, lotes: Lotes, porta: str) -> None:
    inventada = "Lei 12.345/2099"
    ruim = f"{NOVO} Aplica-se a {inventada}."
    if porta == "modelo":
        amb.rodar(["B01", "B03"])
        _classificar(amb, busca_completa=True)
        _reprovar(amb, MOTIVO)
        ruim = f"{FATOS} Aplica-se a {inventada}."
    elif porta == "troca_da_leitura":  # a leitura local da correção propõe a troca
        amb.rodar(["B01"])
        lotes.por(ID, ("C11", PARECIDO))
        amb.api.classificacoes = [recusa()]
        trocas = [{"de": "a inscrição de", "para": f"a inscrição, contra a {inventada}, de"}]
        amb.local.leituras = [{**_lida(), "trocas": trocas, "termos_de_busca": ["a inscrição"]}]
        _reprovar(amb, MOTIVO)
    else:
        _pronta(amb, lotes, *[PARECIDO] * (3 if porta == "grupo" else 1))
    amb.local.sempre_muda(ruim)
    _aplicar(amb)
    alvo = "b01_B03" if porta == "modelo" else ID
    assert inventada not in texto_atual(amb, alvo)
    if porta == "proposta":
        [dificil] = _casos(amb)
        assert inventada not in dificil.proposta
    assert citacoes.normas(amb.arquivos).bloqueadas(f"Aplica-se a {inventada}.")


# 5 ------------------------------------------------------------------------


@pytest.fixture
def pagina(amb: Ambiente, lotes: Lotes) -> Iterator[Pagina]:
    amb.rodar(["B01"])
    for n in range(1, 4):
        lotes.por(f"L01_0{n}", ("C11", f"{PARECIDO} Caso {n}."))
    _classificar(amb, termos_de_busca=["a inscrição"])
    aberta = Pagina(amb)
    assert aberta.post("/api/decisao", _decisao(motivo=MOTIVO))[0] == 200
    yield aberta
    aberta.fechar()


def test_sem_a_vez_nada_e_enviado_e_continuar_termina(amb: Ambiente, pagina: Pagina) -> None:
    amb.porteiro.respostas = ["vez_nao_veio"]
    amb.local.sempre_muda(CHEIO)
    assert pagina.aplicar()[0] == 200
    parado = pagina.esperar()
    assert parado["erro"] == (
        "A LLM local está ocupada com outro projeto. Faltam 3 trechos. "
        "Clique em Continuar mais tarde."
    )
    assert parado["continuar"] == RODADA and amb.local.enviados == []
    lidas = len(amb.api.enviados)
    assert _enviados(amb, "triagem") == _enviados(amb, "trecho_novo") == []
    # A página reaberta sabe que há trabalho parado.
    assert pagina.get(f"/api/peticoes?rodada={RODADA}")["interrompida"] is True
    assert pagina.post("/api/continuar", {"rodada": RODADA})[0] == 200
    feito = pagina.esperar()
    assert feito["erro"] is None and feito["trechos"] == "3 de 3 trechos"
    assert all(CHEIO in texto_atual(amb, f"L01_0{n}") for n in (1, 2, 3))
    assert len(amb.api.enviados) == lidas
    assert pagina.get(f"/api/peticoes?rodada={RODADA}")["interrompida"] is False
    assert pagina.post("/api/continuar", {"rodada": RODADA})[0] == 400  # não há mais nada


def test_continuar_nao_aplica_decisao_nova(amb: Ambiente, pagina: Pagina) -> None:
    amb.porteiro.respostas = ["vez_nao_veio"]
    pagina.aplicar()
    pagina.esperar()
    c12 = C11_B01.replace("C11", "C12").replace("_4", "_5")
    assert pagina.post("/api/decisao", _decisao(trecho=c12, motivo="Outro erro."))[0] == 200
    status, dados = pagina.post("/api/continuar", {"rodada": RODADA})
    assert status == 400 and "Aplicar revisão" in dados["erro"]


# 6 ------------------------------------------------------------------------


def _tres(amb: Ambiente, lotes: Lotes) -> None:
    _pronta(amb, lotes, *(f"{PARECIDO} Caso {n}." for n in range(1, 4)))
    amb.local.sempre_muda(CHEIO)


def _so_uma_vez(amb: Ambiente) -> None:
    """Nenhum pedido foi enviado duas vezes, e os três trechos mudaram uma vez."""
    assert len(set(amb.local.enviados)) == len(amb.local.enviados)
    assert all(CHEIO in texto_atual(amb, f"L01_0{n}") for n in (1, 2, 3))
    assert [v for v in _versoes(amb) if v.endswith("_r3.json")] == []


def test_vez_pedida_de_volta_no_meio(amb: Ambiente, lotes: Lotes) -> None:
    _tres(amb, lotes)
    amb.porteiro.devolver_apos = [3, 1]
    _aplicar(amb)
    assert len(amb.porteiro.pedidos) == 3 and amb.porteiro.devolvidas == 3
    assert not amb.porteiro.aberta
    _so_uma_vez(amb)


def test_vez_devolvida_e_nao_dada_de_novo(amb: Ambiente, lotes: Lotes) -> None:
    _tres(amb, lotes)
    amb.porteiro.devolver_apos = [6]
    amb.porteiro.respostas = ["concedida", "vez_nao_veio"]
    with pytest.raises(revisao_trechos.Parada) as parada:
        _aplicar(amb)
    assert parada.value.situacao == "local_ocupada" and 0 < parada.value.faltam < 3
    _aplicar(amb)
    _so_uma_vez(amb)


@pytest.mark.parametrize("pedido", range(1, 13))
def test_queda_em_cada_pedido(amb: Ambiente, lotes: Lotes, pedido: int) -> None:
    _tres(amb, lotes)
    feitos = {"n": 0}

    def cair(tarefa: str) -> None:
        feitos["n"] += 1
        if feitos["n"] == pedido:
            raise Interrompido

    amb.local.ao_pedir = cair
    with pytest.raises(Interrompido):
        _aplicar(amb)
    amb.local.ao_pedir = lambda tarefa: None
    _aplicar(amb)
    _so_uma_vez(amb)


def test_fechar_a_pagina_para_sem_perder(amb: Ambiente, pagina: Pagina) -> None:
    amb.local.sempre_muda(CHEIO)
    amb.local.ao_pedir = lambda tarefa: (
        pagina.http.estado.parar.set() if len(amb.local.enviados) == 4 else None
    )
    pagina.aplicar()
    parado = pagina.esperar()
    assert parado["erro"].startswith("O trabalho parou antes do fim.")
    assert parado["continuar"] == RODADA and len(amb.local.enviados) == 5
    assert pagina.post("/api/parar", {})[0] == 200
    pagina.post("/api/continuar", {"rodada": RODADA})
    assert pagina.esperar()["erro"] is None
    _so_uma_vez(amb)


# 7 ------------------------------------------------------------------------


@pytest.fixture
def dificeis(amb: Ambiente, pagina: Pagina) -> Pagina:
    amb.local.sempre = NAO_COMBINA
    pagina.aplicar()
    assert pagina.esperar()["erro"] is None
    return pagina


def _lista(pagina: Pagina) -> dict[str, str]:
    """Petição → id do caso difícil dela."""
    return {d["peticoes"][0]: d["id"] for d in pagina.get("/api/duvidas")["duvidas"]}


def test_mandar_para_a_api_so_os_escolhidos_e_depois_de_confirmar(
    amb: Ambiente, dificeis: Pagina
) -> None:
    enviados = len(amb.api.enviados)
    casos = _lista(dificeis)
    assert len(casos) == 3
    ids = [casos["L01_01"], casos["L01_03"]]
    status, custo = dificeis.post("/api/casos/estimar", {"ids": ids})
    assert status == 200 and (custo["casos"], custo["trechos"]) == (2, 2)
    assert 0 < custo["maximo_dolares"] <= custo["limite_dolares"] == 10.0
    assert len(amb.api.enviados) == enviados  # estimar não envia
    for corpo in (
        {"ids": ids, "codigo": "inventado"},
        {"ids": [casos["L01_02"]], "codigo": custo["codigo"]},  # não é o que foi mostrado
    ):
        assert dificeis.post("/api/casos/mandar", corpo)[0] == 400
    assert len(amb.api.enviados) == enviados
    _, custo = dificeis.post("/api/casos/estimar", {"ids": ids})
    amb.api.triagens = [triagem("muda", "mantem")]
    amb.api.atualizacoes = [_atualiza()]
    corpo = {"ids": ids, "codigo": custo["codigo"]}
    assert dificeis.post("/api/casos/mandar", corpo)[0] == 200
    feito = dificeis.esperar()
    assert feito["erro"] is None, feito
    assert (feito["resultado"]["mudados"], feito["resultado"]["mantidos"]) == (1, 1)
    levado = json.dumps(amb.api.enviados[enviados:], ensure_ascii=False)
    assert "Caso 1." in levado and "Caso 3." in levado and "Caso 2." not in levado
    assert NOVO in texto_atual(amb, "L01_01") and "Caso 3." in texto_atual(amb, "L01_03")
    assert list(_lista(dificeis)) == ["L01_02"]
    assert dificeis.post("/api/casos/mandar", corpo)[0] == 400  # o código vale uma vez


def test_o_caso_que_a_api_nao_resolveu_continua_e_nao_volta_a_ela(
    amb: Ambiente, dificeis: Pagina
) -> None:
    amb.api.triagens = [triagem("muda")]
    amb.api.atualizacoes = [_atualiza()]
    amb.api.confirmacoes = [_confirma("nao_serve")]
    id_ = _lista(dificeis)["L01_01"]
    feito = propagacao.mandar([id_], amb.servicos)
    assert (feito.mudados, feito.mantidos, feito.dificeis) == (0, 0, 1)
    [caso] = [d for d in _casos(amb) if d.onde == [("L01_01", 1)]]
    assert not caso.vai_a_api and caso.proposta == NOVO
    with pytest.raises(revisao_trechos.ErroRevisao):
        propagacao.mandar([caso.id], amb.servicos)


def test_mandar_respeita_o_limite(amb: Ambiente, dificeis: Pagina) -> None:
    geral = amb.servicos.config.geral
    baixo = geral.acervo.model_copy(update={"limite_por_aplicacao_centavos": 1})
    servicos = _com_config(amb, geral.model_copy(update={"acervo": baixo}))
    ids = list(_lista(dificeis).values())
    amb.api.triagens = [triagem()]
    amb.api.atualizacoes = [_atualiza()] * 3
    with pytest.raises(revisao_trechos.Parada) as parada:
        propagacao.mandar(ids, servicos)
    assert parada.value.situacao == "limite"
    assert _casos(amb)  # o que faltou continua na lista
    faltam = [d.id for d in _casos(amb)]
    propagacao.mandar(faltam, amb.servicos)
    assert len(_enviados(amb, "triagem")) == 1  # o que ela já leu não é cobrado de novo


def test_sem_clique_o_caso_dificil_nao_impede_nada(amb: Ambiente, dificeis: Pagina) -> None:
    enviados = len(amb.api.enviados), len(amb.local.enviados)
    _aplicar(amb)
    assert (len(amb.api.enviados), len(amb.local.enviados)) == enviados
    assert len(_lista(dificeis)) == 3


# 8 ------------------------------------------------------------------------


def _lida(**mudar: Any) -> dict[str, Any]:
    return {**classificada(), "normas_proibidas": [], "falta_de_norma": False, **mudar}


def _sem_credito(argumentos: dict[str, Any]) -> Any:
    raise anthropic.BadRequestError(
        "Your credit balance is too low",
        response=httpx2.Response(400, request=REQUISICAO),
        body=None,
    )


@pytest.mark.parametrize("falta", ["credito", "chave", "recusa"])
def test_sem_a_api_a_llm_local_le_a_correcao_e_a_pagina_avisa(
    amb: Ambiente, pagina: Pagina, falta: str
) -> None:
    amb.api.classificacoes = [_sem_credito if falta == "credito" else recusa()]
    if falta == "chave":
        pagina.http.estado.servicos = replace(amb.servicos, api_claude=None)
    amb.local.leituras = [_lida(texto="Diga que foi indevida.", termos_de_busca=["a inscrição"])]
    amb.local.sempre_muda(CHEIO)
    pagina.classificar()
    estimativa = pagina.estimar()
    assert estimativa["lidas_pela_local"] == ["B01, trecho 4: Diga que foi indevida."]
    [lida] = amb.arquivos.ler_linhas(propagacao.REPROVACOES, Reprovacao)
    assert lida.quem == "local"
    assert pagina.aplicar()[0] == 200
    assert pagina.esperar()["erro"] is None
    assert CHEIO in texto_atual(amb, ID)
    aplicar = pagina.get("/").split("async function aoAplicar(", 1)[1].split("\n}", 1)[0]
    assert (
        "Regra lida pela LLM local. Confira o texto dela antes de confirmar." in aplicar
        and "e.lidas_pela_local.length" in aplicar
    )


# 9 ------------------------------------------------------------------------


def test_norma_proibida_nao_entra_na_lista_nem_no_trecho(amb: Ambiente, lotes: Lotes) -> None:
    amb.rodar(["B01"])
    lotes.por(ID, ("C11", PARECIDO))
    proibida, pedida = "Lei 12.345/2099", "Lei 13.999/2098"
    _classificar(amb, termos_de_busca=["a inscrição"], normas_proibidas=[proibida])
    _reprovar(amb, f"Não use a {proibida}; cite a {pedida}.")
    amb.local.sempre_muda(f"{NOVO} Aplica-se a {proibida}.")
    _aplicar(amb)
    linhas = amb.arquivos.ler_linhas(citacoes.DO_RESPONSAVEL, NormaDoResponsavel)
    assert [n.diploma or n.trecho for n in linhas if "12.345" in (n.diploma or n.trecho)] == []
    assert len(linhas) == 1
    normas = citacoes.normas(amb.arquivos)
    assert normas.bloqueadas(f"Conforme a {proibida}.")
    assert not normas.bloqueadas(f"Conforme a {pedida}.")
    assert proibida not in texto_atual(amb, ID) and len(_casos(amb)) == 1


# 10 -----------------------------------------------------------------------


def _trecho_js(**campos: Any) -> str:
    base = {"decisao": "reprovo", "versao": CERTO, "texto": FATOS, "fabrica": False}
    return json.dumps({**base, **campos}, ensure_ascii=False)


def test_correcao_salva_aparece_antes_do_texto_atual(pagina: Pagina) -> None:
    html = pagina.get("/")
    funcao = ["function correcaoNaoAplicada("]
    for trecho, esperado in (
        (_trecho_js(), True),
        (_trecho_js(versao=""), False),
        (_trecho_js(texto=CERTO), False),
        (_trecho_js(decisao=""), False),
        (_trecho_js(fabrica=True), False),  # o texto da petição da fábrica não muda
    ):
        assert rodar_js(html, funcao, f"correcaoNaoAplicada({trecho})") is esperado
    cartao = html.split("function cartao(", 1)[1].split("\n}\n", 1)[0]
    correcao = cartao.index('"Sua correção, ainda não aplicada"')
    rotulo = cartao.index('"Texto atual da petição. Muda quando você clicar em Aplicar revisão"')
    assert correcao < rotulo < cartao.index('naoAplicada ? " atual" : ""')


def test_subtitulo_perdido_avisa_e_o_botao_o_devolve(pagina: Pagina) -> None:
    html = pagina.get("/")
    falta = ["function subtituloQueFalta("]
    texto_ = json.dumps("### Do dano\n\nHouve dano.")
    assert rodar_js(html, falta, f'subtituloQueFalta({texto_}, "Houve dano moral.")') == (
        "### Do dano"
    )
    assert rodar_js(html, falta, f'subtituloQueFalta({texto_}, "### Outro\\n\\nTexto.")') == ""
    assert rodar_js(html, falta, 'subtituloQueFalta("Houve dano.", "Houve.")') == ""
    novo = rodar_js(html, ["function comSubtitulo("], 'comSubtitulo("### Do dano", "Houve.")')
    assert novo == "### Do dano\n\nHouve."
    salvar = html.split("async function salvarAgora(", 1)[1].split("\n}\n", 1)[0]
    # O aviso vem depois de salvar: não impede nada.
    assert salvar.index('enviar("/api/decisao"') < salvar.index("avisarSubtitulo(")
    assert '"Manter o subtítulo"' in html


def test_campo_cresce_null_some_e_o_quadro_diz_quem_faz(pagina: Pagina) -> None:
    html = pagina.get("/")
    cartao = html.split("function cartao(", 1)[1].split("\n}\n", 1)[0]
    assert cartao.count("crescer(") == 2  # ao abrir e ao digitar
    assert rodar_js(html, ["function semVazios("], "semVazios([1, null, undefined, 2])") == [1, 2]
    parecidos = html.split("function desenharParecidos(", 1)[1].split("\n}\n", 1)[0]
    assert "replaceChildren(...semVazios(filhos))" in parecidos
    efeito = rodar_js(
        html,
        ["const EFEITO = ", "const EFEITO_DA_FABRICA = ", "function efeito("],
        'efeito("motivo", "versão", {})',
    )
    for quem in ("API lê a correção", "programa troca", "LLM local", "Casos difíceis"):
        assert quem in efeito


def test_a_pagina_tem_a_aba_os_botoes_e_o_andamento(pagina: Pagina) -> None:
    html = pagina.get("/")
    assert "Dúvida" not in html and '"Casos difíceis ("' in html
    assert '"Mandar para a API"' in html and '"Selecionar todos ("' in html
    assert 'sendBeacon("/api/parar"' in html and 'id="continuar"' in html
    mandar = html.split("async function aoMandar(", 1)[1].split("\n}\n", 1)[0]
    assert "Custo provável" in mandar and "Custo máximo" in mandar
    assert "/api/casos/mandar" not in mandar  # só depois da confirmação


# 11 -----------------------------------------------------------------------


@pytest.mark.parametrize("resposta", ["muda", "mantem", "precisa_da_peticao"])
def test_decisao_da_api_ja_gravada_vale(amb: Ambiente, lotes: Lotes, resposta: str) -> None:
    _pronta(amb, lotes, PARECIDO)
    revisao_trechos.classificar_rodada(RODADA, amb.servicos)
    p = acervo.ler(amb.servicos).peticoes[ID]
    antiga = {
        "causa": "K0001",
        "grupo": propagacao._chave(p.trechos[0]),
        "contextos": [p.contexto],
        "resposta": resposta,
        "porque": "a API leu antes",
        "quando": amb.servicos.relogio().isoformat(),
        "vale_para_todas": True,
    }  # sem "quem": é como as de antes deste brief estão no disco
    amb.arquivos.acrescentar_linha(
        propagacao.TRIAGENS, Triagem.model_validate_json(json.dumps(antiga))
    )
    amb.local.reescritas = [NOVO]
    enviados = len(amb.api.enviados)
    _aplicar(amb)
    assert len(amb.api.enviados) == enviados
    assert amb.local.pedidos("local_tem_o_problema") == []
    esperado = {"muda": "mudou", "mantem": "mantida", "precisa_da_peticao": "duvida"}
    assert situacoes(amb, "K0001")[ID] == [(esperado[resposta], "conteudo")]


# 12 -----------------------------------------------------------------------


def _decididas_pela_api(amb: Ambiente, lotes: Lotes, *respostas: str) -> None:
    """Uma correção aplicada, com os textos já lidos pela API, como antes deste brief."""
    amb.rodar(["B01"])
    for n in range(1, len(respostas) + 1):
        lotes.por(f"L01_{n:02d}", ("C11", f"{PARECIDO} Caso {n}."))
    _classificar(amb, termos_de_busca=["a inscrição"])
    _reprovar(amb, MOTIVO)
    amb.porteiro.respostas = ["vez_nao_veio"]
    with pytest.raises(revisao_trechos.Parada):
        _aplicar(amb)
    for n, resposta in enumerate(respostas, start=1):
        p = acervo.ler(amb.servicos).peticoes[f"L01_{n:02d}"]
        linha = Triagem.model_validate(
            {
                "causa": "K0001",
                "grupo": propagacao._chave(p.trechos[0]),
                "contextos": [p.contexto],
                "resposta": resposta,
                "porque": "a API leu",
                "quando": amb.servicos.relogio(),
            }
        )
        amb.arquivos.acrescentar_linha(propagacao.TRIAGENS, linha)


def _peticoes(amb: Ambiente, lotes: Lotes) -> dict[str, str]:
    saida = amb.raiz / "saida"
    return impressoes(
        lotes.raiz,
        saida / "base",
        saida / "acervo",
        saida / "banco",
        amb.raiz / "peticoes_para_aprovar",
    )


def test_a_comparacao_nao_muda_peticao_nem_chama_a_api(amb: Ambiente, lotes: Lotes) -> None:
    _decididas_pela_api(amb, lotes, "muda", "muda", "mantem", "mantem", "precisa_da_peticao")
    amb.local.decisoes = [MUDA, MANTEM, MANTEM, MUDA, NAO_COMBINA]
    antes, enviados = _peticoes(amb, lotes), len(amb.api.enviados)
    dito: list[str] = []
    assert comparar.rodar(None, amb.servicos, dito.append) == 0
    assert _peticoes(amb, lotes) == antes and len(amb.api.enviados) == enviados
    assert set(tarefas(amb.local.enviados)) == {"local_tem_o_problema", "local_ja_atende"}
    [caminho] = amb.arquivos.listar(propagacao.MEDICOES, "*_triagem_local_K0001.json")
    medida = amb.arquivos.ler_json(caminho, ComparacaoLocal)
    assert (medida.acerto, medida.serve, len(medida.itens)) == (0.5, False, 5)
    relatorio = next(d for d in dito if d.startswith("# "))
    assert "As duas concordaram em 3." in relatorio
    assert "deixou passar 1 deles" in relatorio and f"{PARECIDO} Caso 2." in relatorio
    assert "mandou 1 para os casos difíceis" in relatorio and "ainda não serve" in relatorio
    # A página avisa ao aplicar.
    pagina = Pagina(amb)
    aviso = pagina.estimar()["aviso_da_local"]
    pagina.fechar()
    assert "ainda não serve" in aviso and "50%" in aviso and "90%" in aviso


def test_a_comparacao_que_passa_nao_deixa_aviso(amb: Ambiente, lotes: Lotes) -> None:
    _decididas_pela_api(amb, lotes, "muda", "muda")
    amb.local.decisoes = [MUDA, NAO_COMBINA]  # separar também conta
    assert comparar.rodar("K0001", amb.servicos, lambda linha: None) == 0
    assert propagacao.aviso_da_medicao(amb.servicos) == ""
    medida = propagacao.ultima_comparacao(amb.servicos)
    assert medida is not None and medida.serve


def test_sem_decisao_da_api_a_comparacao_diz_e_termina(amb: Ambiente, dificeis: Pagina) -> None:
    dito: list[str] = []
    assert comparar.rodar(None, amb.servicos, dito.append) == 0
    assert dito == [comparar.NENHUMA]
    # O que só chegou à API depois de a LLM local separar não mede nada.
    amb.api.triagens = [triagem("mantem")]
    propagacao.mandar([_lista(dificeis)["L01_01"]], amb.servicos)
    antes = len(amb.local.enviados)
    assert comparar.rodar(None, amb.servicos, dito.append) == 0
    assert dito[1:] == [comparar.SEM_DECISOES] and len(amb.local.enviados) == antes
    assert amb.arquivos.listar(propagacao.MEDICOES, "*") == []


def test_comparacao_sem_a_vez_nao_grava(amb: Ambiente, lotes: Lotes) -> None:
    _decididas_pela_api(amb, lotes, "muda")
    amb.porteiro.respostas = ["vez_nao_veio"]
    dito: list[str] = []
    assert comparar.rodar("K0001", amb.servicos, dito.append) == 1
    assert "ocupada com outro projeto" in dito[-1] and amb.local.enviados == []
    assert amb.arquivos.listar(propagacao.MEDICOES, "*") == []


def test_o_programa_so_usa_o_modelo_pela_vez_da_fabrica() -> None:
    codigo = (RAIZ / "scripts/comparar_triagem_local.py").read_text("utf-8")
    assert "porteiro_cliente" not in codigo and "api_claude=None" in codigo
