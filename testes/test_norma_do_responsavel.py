"""Teste de aceite do brief 056: as listas de normas impedem a IA de inventar; não limitam o
que o responsável escreve. A API é a falsa, e tudo fica em pasta temporária."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from fabrica import (
    atualizacao,
    elementos,
    erros_plantados,
    propagacao,
    revisao_fabrica,
    revisao_trechos,
)
from fabrica.comum.arquivos import Arquivos
from fabrica.comum.formatos import CorrecaoClassificada, NormaDoResponsavel
from fabrica.conferencia import citacoes
from testes import test_revisao_fabrica as da_fabrica
from testes.apoio_acervo import NORMAS, Lotes, classificada, com_lotes, situacoes, texto_atual
from testes.test_atualizacao import _aplicar, _aplicar_e_mandar, _decidir
from testes.test_base import (
    PETICAO_OK,
    RODADA,
    Ambiente,
    resposta_redacao,
    texto,
    triagem,
    trocas_conferidas,
)
from testes.test_integracao import MAN
from testes.test_interface import Pagina, _decisao, rodar_js
from testes.test_revisao import base_da_rodada

__all__ = ["base_da_rodada"]

RAIZ = Path(__file__).resolve().parent.parent
PLANALTO = "https://www.planalto.gov.br/ccivil_03/leis/l8078compilado.htm"
CASO_REAL = (
    "Sem manifestação de vontade do autor expressa violação do inc. III do art. 39 do CDC "
    "(Lei 8.078/90); não há contratação do pacote, e sem contratação não há obrigação de pagar."
)
MOTIVO = (
    "Não há fundamento jurídico expresso. As normas legais que fundamentam o parágrafo devem "
    "ser explícitas."
)
DE_FORA = (
    "Aplicam-se a Súmula 9.999 do STJ, o art. 5º da Lei 99.999/2030 e o REsp 7.777.777/SP "
    "ao pacote."
)
LINHA_CDC = (
    f"CDC;art. 39, I, III, IV, V e parágrafo único;{PLANALTO};24/12/2026;"
    "venda casada, serviço não pedido\n"
)
CINCO_C12 = "".join(
    f"<!-- elemento: C12 -->\n### Ponto {n}\n\n{t}\n\n"
    for n, t in enumerate(
        [
            "A relação é de consumo, nos termos do art. 2º do CDC.",
            "A cobrança tem de ser provada pela ré.",
            "A contratação por telefone não foi provada.",
            "O valor pago volta ao autor, conforme o art. 42 do CDC.",
            "O autor não pediu o pacote, e por isso não deve nada.",
        ],
        start=1,
    )
)
COM_CINCO = PETICAO_OK.replace(
    "<!-- elemento: C12 -->\nA cobrança de dívida inexistente é indevida.\n\n", CINCO_C12
)
C12_B07 = f"C12_{RODADA}_B07_9"


@pytest.fixture
def amb(tmp_path: Path) -> Ambiente:
    amb = Ambiente(tmp_path)
    amb.api.redacoes.append(texto(resposta_redacao(COM_CINCO)))
    amb.rodar(["B07"])
    return amb


@pytest.fixture
def lotes(amb: Ambiente) -> Lotes:
    feitos = com_lotes(amb)
    (feitos.raiz / "normas_conferidas.csv").write_text(NORMAS + LINHA_CDC, "utf-8-sig")
    return feitos


def _classificar(amb: Ambiente, **mudar: Any) -> None:
    amb.api.classificacoes.append(texto(classificada(**mudar)))


def _reprovar(amb: Ambiente, motivo: str = "", versao: str = "", trecho: int = 9) -> None:
    _decidir(amb, "B07", {trecho: ("reprovo", motivo, versao)})


def _linhas(amb: Ambiente) -> list[NormaDoResponsavel]:
    return amb.arquivos.ler_linhas(citacoes.DO_RESPONSAVEL, NormaDoResponsavel)


def _rotulos(amb: Ambiente) -> set[str]:
    normas = citacoes.normas(amb.arquivos)
    return {citacoes.rotulo(n, normas.tabela) for n in normas.do_responsavel}


def _bloqueadas(amb: Ambiente, texto_: str) -> list[str]:
    return citacoes.normas(amb.arquivos).bloqueadas(texto_)


def _da_b07(**campos: str) -> dict[str, str]:
    return _decisao(**{"id": "B07", "trecho": C12_B07, **campos})


# 1 e 2: grava, aplica e entra literalmente -------------------------------------


@pytest.mark.parametrize("escrito", [CASO_REAL, DE_FORA])
def test_o_texto_do_responsavel_e_gravado_e_aplicado(
    amb: Ambiente, lotes: Lotes, escrito: str
) -> None:
    pagina = Pagina(amb)
    status, dados = pagina.post("/api/decisao", _da_b07(motivo=MOTIVO, versao=escrito))
    assert status == 200, dados
    assert dados["lido"]["versao"] == escrito
    pagina.fechar()
    assert _aplicar(amb) == 0
    assert escrito in atualizacao.versao_atual(amb.arquivos, RODADA, "B07").marcada
    [versao] = atualizacao._versoes_corretas(amb.arquivos)
    assert versao.texto_novo == escrito
    exemplo = elementos.Banco(amb.arquivos).exemplo(versao.trecho_novo)
    assert exemplo is not None and exemplo.origem == "pessoa"
    # É causa da propagação e modelo para as próximas petições.
    assert any(c.versao_texto == escrito for c in propagacao.causas(amb.servicos))
    assert _bloqueadas(amb, escrito) == []


def test_escrito_direto_no_formulario_tambem_vale(amb: Ambiente, lotes: Lotes) -> None:
    _reprovar(amb, "", DE_FORA)
    assert _aplicar(amb) == 0
    assert DE_FORA in atualizacao.versao_atual(amb.arquivos, RODADA, "B07").marcada


def test_a_pagina_diz_a_norma_nova_em_uma_linha(amb: Ambiente, lotes: Lotes) -> None:
    pagina = Pagina(amb)
    _, dados = pagina.post("/api/decisao", _da_b07(versao=CASO_REAL))
    assert dados["normas_novas"] == ["art. 39, III, do CDC"]
    _, dados = pagina.post("/api/decisao", _da_b07(versao="O art. 42 do CDC proíbe a cobrança."))
    assert dados["normas_novas"] == []  # já está na tabela
    _, dados = pagina.post("/api/decisao", _da_b07(decisao="", versao=CASO_REAL))
    assert dados["normas_novas"] == []  # sem reprovação, nada vai valer
    html = pagina.get("/")
    pagina.fechar()
    dita = rodar_js(html, ["function fraseDaNorma"], 'fraseDaNorma(["art. 39, III, do CDC"])')
    assert dita == (
        "Norma nova na fábrica: art. 39, III, do CDC. Vai valer para as próximas petições."
    )


def test_na_peticao_da_fabrica(base_da_rodada: Path, tmp_path: Path) -> None:  # noqa: F811
    amb = da_fabrica._copiar(base_da_rodada, tmp_path / "fabrica")
    alvo = da_fabrica.peca(MAN)
    pagina = Pagina(amb, "e01")
    exposicao = next(t for t in da_fabrica.trechos(pagina, "e01", alvo) if t["codigo"] == "K27")
    pedido = _decisao(rodada="e01", id=alvo, trecho=exposicao["trecho"], versao=DE_FORA)
    pedido["motivo"] = "Diga a norma."  # brief 059: sem ele, não vira modelo
    assert pagina.post("/api/decisao", pedido)[0] == 200
    pagina.fechar()
    da_fabrica.aplicar(amb, "e01")
    textos = {e.texto for e in elementos.Banco(amb.arquivos).exemplos() if e.origem == "pessoa"}
    assert textos == {DE_FORA}
    assert "Súmula 9.999 do STJ" in _rotulos(amb)


def test_dado_que_parece_real_e_campo_de_fora_viram_aviso(amb: Ambiente, lotes: Lotes) -> None:
    escrito = (
        "### Ponto 5\n\nO autor, CPF 123.456.789-09, não pediu o pacote de [CAMPO QUE NÃO EXISTE]."
    )
    _classificar(amb, depende_do_caso=False)
    pagina = Pagina(amb)
    antigo = "### Ponto 5\n\nO autor não pediu o pacote, e por isso não deve nada."
    lotes.por("L01_02", ("C12", antigo))
    assert pagina.post("/api/decisao", _da_b07(motivo="Diga o CPF.", versao=escrito))[0] == 200
    status, _ = pagina.aplicar()
    andamento = pagina.esperar()
    pagina.fechar()
    assert status == 200 and andamento["erro"] is None, andamento
    assert escrito in atualizacao.versao_atual(amb.arquivos, RODADA, "B07").marcada
    assert escrito in texto_atual(amb, "L01_02")  # texto igual: a versão dele, literal
    assert any("123.456.789-09" in linha for linha in andamento["linhas"])


def test_resposta_a_duvida_com_norma_e_com_dado(amb: Ambiente, lotes: Lotes) -> None:
    alvo = "O pacote não foi pedido pelo autor."
    lotes.por("L01_01", ("C12", alvo))
    _classificar(amb, termos_de_busca=["o pacote não foi pedido"])
    _reprovar(amb, "Diga quem pediu.")
    nova = texto({"decisao": "atualiza", "trecho_novo": "Ninguém pediu.", "justificativa": "x"})
    amb.api.atualizacoes.append(nova)
    amb.api.trocas.append(trocas_conferidas("nao_serve"))
    assert _aplicar_e_mandar(amb) == 0
    [duvida] = propagacao.duvidas(amb.servicos)
    escrito = f"{DE_FORA} O CPF é 123.456.789-09."
    with pytest.raises(revisao_trechos.ErroRevisao, match="título"):
        propagacao.responder(duvida.id, "texto", f"## Do Pacote\n{escrito}", amb.servicos)
    volta = propagacao.responder(duvida.id, "texto", escrito, amb.servicos)
    assert volta.mudadas == ["L01_01"] and any("123.456.789-09" in a for a in volta.avisos)
    assert escrito in texto_atual(amb, "L01_01")
    assert _rotulos(amb) == {
        "Súmula 9.999 do STJ",
        "art. 5º da Lei 99.999/2030",
        "REsp 7.777.777/SP",
    }
    propagacao.desfazer("K0001", amb.servicos)  # a resposta desfeita leva a norma dela
    assert _rotulos(amb) == set()


def test_o_que_quebra_o_arquivo_impede_e_diz_o_que_fazer(amb: Ambiente) -> None:
    pagina = Pagina(amb)
    status, dados = pagina.post("/api/decisao", _da_b07(versao=f"## Do Direito\n{CASO_REAL}"))
    pagina.fechar()
    assert status == 400
    assert "## Do Direito" in dados["erro"] and "salve de novo" in dados["erro"]


# 3: a lista nova -----------------------------------------------------------------


def test_a_norma_entra_com_o_link_do_planalto(amb: Ambiente, lotes: Lotes) -> None:
    _reprovar(amb, MOTIVO, CASO_REAL)
    assert _aplicar(amb) == 0
    [n] = _linhas(amb)
    assert (n.diploma, n.artigo, n.paragrafo, n.inciso, n.alinea) == (
        "cdc",
        "39",
        "caput",
        "III",
        None,
    )
    assert (n.origem, n.correcao, n.fonte) == ("responsavel", "K0001", PLANALTO)
    assert n.trecho == "inc. III do art. 39 do CDC"
    assert n.o_que_diz == "venda casada, serviço não pedido"
    resultado = amb.raiz / "peticoes_para_aprovar" / RODADA / "resultado_da_revisao.md"
    assert "art. 39, III, do CDC" in resultado.read_text("utf-8")
    assert _aplicar(amb) == 0  # aplicar de novo não repete a linha
    assert len(_linhas(amb)) == 1


def test_sem_link_entra_com_a_fonte_vazia(amb: Ambiente, lotes: Lotes) -> None:
    _reprovar(amb, "", f"{DE_FORA} Vale também o art. 51 do CDC.")
    assert _aplicar(amb) == 0
    fontes = {citacoes.rotulo(n, citacoes.normas(amb.arquivos).tabela): n for n in _linhas(amb)}
    assert fontes["Súmula 9.999 do STJ"].fonte == ""
    assert fontes["Súmula 9.999 do STJ"].diploma is None
    assert fontes["art. 5º da Lei 99.999/2030"].diploma == "Lei 99.999/2030"
    assert fontes["art. 5º da Lei 99.999/2030"].fonte == ""
    assert fontes["art. 51 do CDC"].fonte == PLANALTO  # o link da mesma lei
    assert fontes["art. 51 do CDC"].o_que_diz == ""
    resultado = amb.raiz / "peticoes_para_aprovar" / RODADA / "resultado_da_revisao.md"
    assert "Súmula 9.999 do STJ: sem link" in resultado.read_text("utf-8")


# 4 e 5: o que a IA pode ----------------------------------------------------------


def test_vale_exatamente_o_que_ele_citou(amb: Ambiente, lotes: Lotes) -> None:
    _reprovar(amb, "", f"{CASO_REAL} {DE_FORA} Vale o art. 51 do CDC.")
    assert _aplicar(amb) == 0
    for passa in (
        "Conforme o art. 39, III, do CDC.",
        "Conforme o inciso III do artigo 39 da Lei 8.078/90.",
        "Conforme a Súmula 9.999 do STJ.",
        "Conforme o art. 5º da Lei nº 99.999, de 3 de maio de 2030.",
        "Conforme o REsp 7.777.777/SP.",
        "Conforme o art. 51 do CDC.",
    ):
        assert _bloqueadas(amb, passa) == [], passa
    for reprova in (
        "Conforme o art. 39, X, do CDC.",
        "Conforme o art. 39 do CDC.",
        "Conforme o art. 40 do CDC.",
        "Conforme o art. 51, IV, do CDC.",
        "Conforme a Súmula 9.999 do STF.",
        "Conforme a Súmula 9.998 do STJ.",
        "Conforme o art. 6º da Lei 99.999/2030.",
        "Conforme a Lei 99.998/2030.",
        "Conforme o REsp 7.777.778/SP.",
    ):
        assert _bloqueadas(amb, reprova), reprova


@pytest.mark.parametrize(
    ("norma", "passa"),
    [
        ("art. 39, III, do CDC", True),
        ("art. 39, X, do CDC", False),
        ("art. 40 do CDC", False),
        ("Súmula 9.999 do STJ", False),
    ],
)
@pytest.mark.parametrize("onde", ["b01_B03", "L01_01"])
def test_a_ia_que_leva_a_correcao_as_outras(
    amb: Ambiente, lotes: Lotes, norma: str, passa: bool, onde: str
) -> None:
    alvo = "A cobrança de dívida inexistente é indevida."
    if onde == "L01_01":
        lotes.por("L01_01", ("C12", alvo))
    else:
        amb.rodar(["B03"])
    _classificar(amb, termos_de_busca=["dívida inexistente"])
    _reprovar(amb, MOTIVO, CASO_REAL)
    novo = f"A cobrança de dívida inexistente é indevida, conforme o {norma}."
    amb.local.sempre_muda(novo)
    assert _aplicar(amb) == 0
    if passa:  # brief 061: a troca sai com o número da lei
        novo = novo.replace(" do CDC", " do CDC – Lei 8.078/90")
    assert (novo in texto_atual(amb, onde)) is passa
    assert [s for s, _ in situacoes(amb, "K0001")[onde]] == ["mudou" if passa else "duvida"]


def test_norma_que_ja_esta_na_peticao_ou_na_ficha_pode_ser_citada(
    amb: Ambiente, lotes: Lotes
) -> None:
    alvo = "A cobrança de dívida inexistente é indevida."
    for id_ in ("L01_01", "L01_02", "L01_03"):
        caminho = lotes.por(
            id_,
            ("C12", f"{alvo} Caso {id_}."),
            ("C13", "Pede, pela Lei 12.345/2099." if id_ == "L01_01" else "Pede."),
        ).with_suffix(".json")
        if id_ == "L01_02":
            ficha = {**json.loads(caminho.read_text("utf-8")), "normas": ["Lei 12.345/2099"]}
            caminho.write_text(json.dumps(ficha, ensure_ascii=False), "utf-8")
    _classificar(amb, termos_de_busca=["dívida inexistente"])
    _reprovar(amb, MOTIVO)
    novo = "A cobrança de dívida inexistente é indevida, pela Lei 12.345/2099."
    amb.local.sempre_muda(novo)
    assert _aplicar(amb) == 0
    mudadas = [i for i in ("L01_01", "L01_02", "L01_03") if novo in texto_atual(amb, i)]
    assert mudadas == ["L01_01", "L01_02"]


def test_o_pedido_leva_as_normas_e_o_que_cada_uma_diz(amb: Ambiente, lotes: Lotes) -> None:
    caminho = lotes.por("L01_01", ("C12", "A cobrança de dívida inexistente é indevida."))
    ficha = json.loads(caminho.with_suffix(".json").read_text("utf-8"))
    ficha["normas"] = ["CPP, art. 41"]
    caminho.with_suffix(".json").write_text(json.dumps(ficha, ensure_ascii=False), "utf-8")
    amb.rodar(["B03"])
    _classificar(amb, termos_de_busca=["dívida inexistente"])
    _reprovar(amb, MOTIVO, CASO_REAL)
    amb.local.sempre_muda("A cobrança de dívida inexistente é indevida. É venda casada.")
    assert _aplicar(amb) == 0
    pedidos = amb.local.pedidos("local_reescrever")
    assert len(pedidos) == 2
    for pedido in pedidos:
        assert "- art. 39, III, do CDC: venda casada, serviço não pedido" in pedido
    [do_lote] = [p for p in pedidos if "L01_01" in p]
    assert "- CPP, art. 41: denúncia" in do_lote
    instrucao = (RAIZ / "instrucoes/atualizar_trecho.md").read_text("utf-8")
    assert (
        "É proibido inventar norma. Só cite lei, artigo, súmula, tema, enunciado ou julgado "
        "que esteja na correção do revisor ou na lista recebida." in instrucao
    )


def test_a_ia_continua_sem_porta_para_norma_inventada(amb: Ambiente, lotes: Lotes) -> None:
    _reprovar(amb, "", CASO_REAL)
    assert _aplicar(amb) == 0
    banco = elementos.Banco(amb.arquivos)
    modelo = banco.exemplo(C12_B07)
    assert modelo is not None
    dela = modelo.model_copy(
        update={"id": f"C12_{RODADA}_B99_5", "texto": DE_FORA, "origem": "ia_forte"}
    )
    with pytest.raises(elementos.NormaForaDaLista):
        banco.gravar_exemplo(dela)


# 6: aprovar não é escrever -------------------------------------------------------


def test_aprovar_trecho_da_ia_nao_acrescenta_norma(amb: Ambiente, lotes: Lotes) -> None:
    lotes.por("L01_01", ("C12", "O pacote não foi pedido."))
    _classificar(amb, termos_de_busca=["o pacote não foi pedido"])
    _reprovar(amb, "Diga quem pediu.")
    # Está na lista dos lotes.
    dela = "Ninguém pediu, conforme o art. 41 do CPP – Decreto-Lei 3.689/41."
    nova = texto({"decisao": "atualiza", "trecho_novo": dela, "justificativa": "x"})
    amb.api.atualizacoes.append(nova)
    amb.api.trocas.append(trocas_conferidas("nao_serve"))
    assert _aplicar_e_mandar(amb) == 0
    [duvida] = propagacao.duvidas(amb.servicos)
    propagacao.responder(duvida.id, "proposta", "", amb.servicos)
    assert dela in texto_atual(amb, "L01_01")
    _decidir(amb, "B07", {5: ("aprovo", "", "")})
    assert _aplicar(amb) == 0
    assert _linhas(amb) == []


# 7: o leitor ----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("escrito", "esperado"),
    [
        ("inc. III do art. 39 do CDC", ("cdc", "39", "caput", "III", None)),
        ("inciso III do artigo 39 do CDC", ("cdc", "39", "caput", "III", None)),
        ("§ 1º do art. 18 do CDC", ("cdc", "18", "1", None, None)),
        ("parágrafo único do art. 42 do CDC", ("cdc", "42", "unico", None, None)),
        ("alínea a do inciso II do art. 5º da CF", ("cf", "5", "caput", "II", "a")),
        ("inciso II do § 1º do art. 18 do CDC", ("cdc", "18", "1", "II", None)),
        ("alínea “b” do inc. I do § 2º do art. 5º da CF", ("cf", "5", "2", "I", "b")),
        ("inc. III do art. 39 da Lei 8.078/90", ("cdc", "39", "caput", "III", None)),
        ("art. 39, inc. III, da Lei nº 8.078/90", ("cdc", "39", "caput", "III", None)),
    ],
)
def test_partes_antes_do_artigo(escrito: str, esperado: tuple[str | None, ...]) -> None:
    normas = citacoes.normas(Arquivos(RAIZ))
    leitura = citacoes.ler(f"Houve violação do {escrito}; e nada mais.", normas.tabela)
    [c] = leitura.resolvidas
    assert (c.diploma, c.artigo, c.paragrafo, c.inciso, c.alinea) == esperado
    assert leitura.nao_resolvidas == ()


def test_incisos_no_plural_antes_do_artigo() -> None:
    normas = citacoes.normas(Arquivos(RAIZ))
    leitura = citacoes.ler("Violou os incs. I e III do art. 39 do CDC.", normas.tabela)
    assert [c.inciso for c in leitura.resolvidas] == ["I", "III"]


# 8: a correção desfeita ------------------------------------------------------------


def test_desfeita_a_unica_correcao_a_norma_sai(amb: Ambiente, lotes: Lotes) -> None:
    amb.rodar(["B03"])
    _reprovar(amb, "", CASO_REAL)
    _decidir(amb, "B03", {5: ("reprovo", "", "É o que diz o art. 39, III, do CDC.")})
    assert _aplicar(amb) == 0
    assert _rotulos(amb) == {"art. 39, III, do CDC"}
    _decidir(amb, "B03", {5: ("", "", "")})  # o senhor desfez a de uma
    assert _aplicar(amb) == 0
    assert _rotulos(amb) == {"art. 39, III, do CDC"}  # a outra ainda a usa
    _decidir(amb, "B07", {9: ("", "", "")})
    assert _aplicar(amb) == 0
    assert _rotulos(amb) == set()
    assert _bloqueadas(amb, "Conforme o art. 39, III, do CDC.")
    assert [n.situacao for n in _linhas(amb)].count("saiu") == 2  # nada se apaga


def test_trocada_a_correcao_a_norma_antiga_sai(amb: Ambiente, lotes: Lotes) -> None:
    _reprovar(amb, "", CASO_REAL)
    assert _aplicar(amb) == 0
    _reprovar(amb, "", "É o que diz o art. 51 do CDC.")
    assert _aplicar(amb) == 0
    assert _rotulos(amb) == {"art. 51 do CDC"}


def test_so_o_motivo_tambem_conta(amb: Ambiente, lotes: Lotes) -> None:
    _reprovar(amb, "Cite o art. 39, III, do CDC.")
    assert _aplicar(amb) == 0
    assert _rotulos(amb) == {"art. 39, III, do CDC"}
    _decidir(amb, "B07", {9: ("aprovo", "", "")})
    assert _aplicar(amb) == 0
    assert _rotulos(amb) == set()


# 9: o que foi digitado não se perde --------------------------------------------------

_ARMARIO = (
    "(() => { const m = {}; return { getItem: (k) => (k in m ? m[k] : null), "
    "setItem: (k, v) => { m[k] = v; }, removeItem: (k) => { delete m[k]; } }; })()"
)


def test_rascunho_volta_quando_a_pagina_reabre(amb: Ambiente) -> None:
    pagina = Pagina(amb)
    html = pagina.get("/")
    pagina.fechar()
    funcoes = [
        "const GUARDADOS =",
        "function lerGuardados",
        "function guardarRascunho",
        "function rascunhosQueVoltam",
    ]
    digitado = json.dumps({"motivo": "", "versao": CASO_REAL}, ensure_ascii=False)
    passos = (
        f"(() => {{ const a = {_ARMARIO}; guardarRascunho(a, 'k1', {digitado}); "
        f"guardarRascunho(a, 'k2', {digitado}); guardarRascunho(a, 'k2', null); "
        "return [lerGuardados(a), rascunhosQueVoltam(a, {k1: {motivo: '', versao: ''}}), "
        f"rascunhosQueVoltam(a, {{k1: {digitado}}})]; }})()"
    )
    guardados, voltam, ja_salvo = rodar_js(html, funcoes, passos)
    assert list(guardados) == ["k1"] and guardados["k1"]["versao"] == CASO_REAL
    assert voltam == {"k1": {"motivo": "", "versao": CASO_REAL}}
    assert ja_salvo == {}  # o que o formulário já tem não volta como rascunho
    # Cada tecla guarda; só a gravação aceita, ou o senhor, descarta.
    assert "guardarRascunho(armario, k, estado.rascunhos[k])" in html
    salvar = html.split("async function salvarAgora")[1].split("\n}\n")[0]
    aceita, recusada = salvar.split("} catch (falha) {")
    assert "guardarRascunho(armario, k, null)" in aceita
    assert "guardarRascunho(armario, k, null)" not in recusada


# 10: falta de norma -------------------------------------------------------------------


def test_falta_de_norma_so_olha_secao_sem_norma(amb: Ambiente, lotes: Lotes) -> None:
    # Na base, a seção é a do `###`: a B07 tem duas sem norma além da reprovada, e a B03,
    # com as cinco, tem três.
    amb.api.redacoes.append(texto(resposta_redacao(COM_CINCO)))
    amb.rodar(["B03"])
    lotes.por("L01_01", ("C12", "O autor não deve."))
    lotes.por("L01_02", ("C12", "O autor não deve, pelo art. 14 do CDC."))
    lotes.por("L01_03", ("C12", "O autor não deve, pela Súmula 479 do STJ."))
    lotes.por("L01_04", ("C11", "O autor não deve."))  # outro elemento
    dois = lotes.por("L01_05", ("C12", "O autor não deve."), ("C12", "Diz o art. 14 do CDC."))
    junto = dois.read_text("utf-8").replace("## Bloco 2\n\n", "")
    dois.write_text(junto, "utf-8")  # a mesma seção `##`
    _classificar(amb, falta_de_norma=True, busca_completa=True)
    _reprovar(amb, MOTIVO, CASO_REAL)
    revisao_trechos.classificar_rodada(RODADA, amb.servicos)
    [alcance] = [a for a in revisao_trechos.estimar(RODADA, amb.servicos).alcances if a.ler]
    assert alcance.reescrever == 1 + 3
    amb.api.triagens += [triagem("mantem")] * 3
    assert _aplicar(amb) == 0
    olhadas = situacoes(amb, "K0001")
    assert set(olhadas) == {"L01_01", "b01_B03"} and len(olhadas["b01_B03"]) == 3


def test_falta_de_norma_vem_falsa_por_padrao_e_a_ia_tem_de_responder() -> None:
    assert CorrecaoClassificada.model_fields["falta_de_norma"].default is False
    assert "falta_de_norma" in CorrecaoClassificada.model_json_schema()["required"]
    assert "falta_de_norma" in (RAIZ / "instrucoes/classificar_correcao.md").read_text("utf-8")
    assert "sem tese jurídica" in (RAIZ / "instrucoes/triar_trechos.md").read_text("utf-8")


# 11: a rodada aberta antes --------------------------------------------------------------


def test_rodada_aberta_antes_nao_muda(amb: Ambiente, lotes: Lotes) -> None:
    revisao_fabrica.congelar_validacoes("r01", [], amb.servicos)
    _reprovar(amb, "", CASO_REAL)
    assert _aplicar(amb) == 0
    revisao_fabrica.congelar_validacoes("r02", [], amb.servicos)
    dita = "Conforme o art. 39, III, do CDC."

    def bloqueadas(rodada: str) -> list[str]:
        return revisao_fabrica.normas_da_rodada(rodada, amb.arquivos).bloqueadas(dita)

    assert bloqueadas("r01") and bloqueadas("r09")  # r09: aberta antes do brief 046
    assert bloqueadas("r02") == []
    _decidir(amb, "B07", {9: ("", "", "")})
    assert _aplicar(amb) == 0
    assert _bloqueadas(amb, dita) and bloqueadas("r02") == []


def test_a_copia_com_erro_usa_as_normas_da_rodada(
    base_da_rodada: Path,  # noqa: F811
    tmp_path: Path,
) -> None:
    amb = da_fabrica._copiar(base_da_rodada, tmp_path / "fabrica")
    [ref] = [
        r for r in erros_plantados.pecas_base("e01", amb.servicos) if r.id == da_fabrica.peca(MAN)
    ]
    dita = "Conforme o art. 39, III, do CDC."
    assert erros_plantados.material(ref, amb.servicos).conferir(dita).item.resposta == "nao_passa"
    norma = NormaDoResponsavel(
        situacao="entrou",
        trecho="art. 39, III, do CDC",
        diploma="cdc",
        artigo="39",
        paragrafo="caput",
        inciso="III",
        alinea=None,
        origem="responsavel",
        correcao="K0001",
        fonte="",
        o_que_diz="",
        data=amb.servicos.relogio(),
    )
    caminho = amb.raiz / revisao_fabrica.caminho_validacoes("e01")
    lida = {"rodada": "e01", "tipos": [], "quando": "2026-12-26T10:00:00Z"}
    if caminho.is_file():
        lida = json.loads(caminho.read_text("utf-8"))
    lida["normas"] = [norma.model_dump(mode="json")]
    caminho.write_text(json.dumps(lida), "utf-8")
    assert erros_plantados.material(ref, amb.servicos).conferir(dita).item.resposta == "passa"


def test_validacoes_gravadas_antes_deste_brief_continuam_validas(amb: Ambiente) -> None:
    caminho = amb.raiz / revisao_fabrica.caminho_validacoes("r01")
    caminho.parent.mkdir(parents=True, exist_ok=True)
    antiga = {"rodada": "r01", "tipos": [], "quando": "2026-12-20T10:00:00Z"}
    caminho.write_text(json.dumps(antiga), "utf-8")
    assert revisao_fabrica.normas_da_rodada("r01", amb.arquivos).do_responsavel == ()
