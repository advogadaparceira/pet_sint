"""Teste de aceite do brief 058: a API acha e confere, a LLM local escreve.

API, Ollama e porteiro de mentira, pasta temporária: nenhum modelo é chamado.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from fabrica import atualizacao, elementos, propagacao, revisao_trechos
from fabrica.comum.formatos import (
    AplicacaoRevisao,
    AtualizacaoTrecho,
    ConferenciaDeTrocas,
    Propagacao,
    RespostaAtualizacao,
    Triagem,
)
from testes.apoio_acervo import Lotes, com_lotes, situacoes, texto_atual
from testes.apoio_api import textos_do_envio
from testes.test_atualizacao import _aplicar, _decidir, _enviados, _pedidos
from testes.test_base import (
    RODADA,
    Ambiente,
    _parte,
    malformada,
    texto,
    triagem,
    trocas_conferidas,
    trocas_do_pedido,
)
from testes.test_interface import C11_B01, Pagina, _decisao, rodar_js
from testes.test_propagacao import CERTO, FATOS, NOVO, PARECIDO, _atualiza, _classificar, _reprovar
from testes.test_propagacao_local import CHEIO, _sem_credito

MOTIVO = "Diga que a inscrição foi indevida."
RAIZ = Path(__file__).resolve().parent.parent


@pytest.fixture
def amb(tmp_path: Path) -> Ambiente:
    novo = Ambiente(tmp_path)
    novo.api.sempre = "muda"  # a leitura da API acha o problema, salvo o que o teste diz
    return novo


@pytest.fixture
def lotes(amb: Ambiente) -> Lotes:
    return com_lotes(amb)


def _id(n: int) -> str:
    return f"L01_{n:02d}"


def _pronta(amb: Ambiente, lotes: Lotes, quantas: int, **mudar: Any) -> None:
    """A B01 com o trecho 4 reprovado e `quantas` petições de lote, cada uma com o seu texto."""
    amb.rodar(["B01"])
    for n in range(1, quantas + 1):
        lotes.por(_id(n), ("C11", f"{PARECIDO} Caso {n}."), ("C12", f"Provas da {n}."))
    _classificar(amb, **{"termos_de_busca": ["a inscrição"], **mudar})
    _reprovar(amb, MOTIVO)


def _casos(amb: Ambiente) -> list[propagacao.Duvida]:
    return propagacao.duvidas(amb.servicos)


def _mudadas(amb: Ambiente, quantas: int, novo: str = CHEIO) -> list[int]:
    return [n for n in range(1, quantas + 1) if novo in texto_atual(amb, _id(n))]


def _conferencias(amb: Ambiente) -> list[dict[str, Any]]:
    return _enviados(amb, "trocas_conferidas")


def _enviado(argumentos: dict[str, Any]) -> str:
    return "\n".join(textos_do_envio(argumentos))


# 1 ------------------------------------------------------------------------


def test_a_api_le_a_local_escreve_e_a_api_confere_em_grupos_de_dez(
    amb: Ambiente, lotes: Lotes
) -> None:
    _pronta(amb, lotes, 25)
    amb.api.triagens = [triagem(*["muda"] * 12, *["mantem"] * 8), triagem(*["mantem"] * 5)]
    amb.local.reescritas = [CHEIO]
    assert _aplicar(amb) == 0
    assert [len(re.findall(r"^### Trecho \d+$", _enviado(t), re.M)) for t in _lidas(amb)] == [20, 5]
    # A LLM local não lê nem confere: só escreve, e só os que têm o problema.
    assert {t for t, _ in amb.local.enviados} == {"local_reescrever"}
    assert len(amb.local.enviados) == 12 and len(amb.porteiro.pedidos) == 1
    assert [len(trocas_do_pedido(c)) for c in _conferencias(amb)] == [10, 2]
    assert len(_mudadas(amb, 25)) == 12 and _casos(amb) == []
    assert _enviados(amb, "trecho_novo") == []  # a API não escreveu nada
    # O que a conferência leva de cada troca.
    [primeira, *_] = trocas_do_pedido(_conferencias(amb)[0])
    for parte in ("tipo: ", "área: ", "rito: ", PARECIDO, CHEIO, "Situação inventada."):
        assert parte in primeira
    assert MOTIVO in _enviado(_conferencias(amb)[0])
    assert "Provas da 1." not in primeira  # a petição inteira não vai
    # Aplicar de novo não pede nada, a ninguém.
    antes = len(amb.api.enviados), len(amb.local.enviados)
    assert _aplicar(amb) == 0
    assert (len(amb.api.enviados), len(amb.local.enviados)) == antes


def _lidas(amb: Ambiente) -> list[dict[str, Any]]:
    return _enviados(amb, "triagem")


def test_na_peticao_modelo_a_conferencia_e_a_mesma(amb: Ambiente, lotes: Lotes) -> None:
    amb.rodar(["B01", "B03"])
    _classificar(amb, busca_completa=True)
    _reprovar(amb, MOTIVO)
    novo = FATOS.replace("a inscrição de", "a inscrição indevida de")
    amb.local.reescritas = [novo]
    inteiras = len(_enviados(amb, "itens"))
    assert _aplicar(amb) == 0
    assert novo in texto_atual(amb, "b01_B03")
    assert len(_enviados(amb, "itens")) == inteiras  # sem a conferência completa
    assert len(_conferencias(amb)) == 1


def test_a_instrucao_da_conferencia_diz_o_que_nao_e_defeito() -> None:
    instrucao = " ".join((RAIZ / "instrucoes/conferir_trocas.md").read_text("utf-8").split())
    for frase in ("nao_serve", "não é defeito", "resto da petição", "visto_em_outro_trecho"):
        assert frase.casefold() in instrucao.casefold()
    assert "que não estava no trecho antigo nem na correção" not in instrucao


# 2 ------------------------------------------------------------------------


def test_falta_de_norma_espera_o_clique(amb: Ambiente, lotes: Lotes) -> None:
    _pronta(amb, lotes, 3, falta_de_norma=True, termos_de_busca=[])
    amb.api.triagens = [triagem("muda", "mantem", "muda")]
    assert _aplicar(amb) == 0
    assert amb.local.enviados == [] and _conferencias(amb) == []
    assert _enviados(amb, "trecho_novo") == [] and _mudadas(amb, 3, "indevida") == []
    casos = _casos(amb)
    assert sorted(d.onde[0][0] for d in casos) == [_id(1), _id(3)]
    assert all(d.vai_a_api and d.proposta == "" and "norma" in d.motivo for d in casos)
    # O número e o custo de resolvê-los.
    envio = propagacao.estimar_envio([d.id for d in casos], amb.servicos)
    assert (envio.casos, envio.trechos) == (2, 2) and envio.maximo > 0
    # Com o clique, a API escreve e confere; o que ela já leu não é lido de novo.
    amb.api.atualizacoes = [_atualiza(f"{CHEIO} Caso 1."), _atualiza(f"{CHEIO} Caso 3.")]
    feito = propagacao.mandar([d.id for d in casos], amb.servicos)
    assert (feito.mudados, feito.dificeis) == (2, 0)
    assert len(_lidas(amb)) == 1 and len(_conferencias(amb)) == 1
    assert _mudadas(amb, 3) == [1, 3] and amb.local.enviados == []


# 3 ------------------------------------------------------------------------


def _como_antes(amb: Ambiente, n: int, motivo: str, proposta: str) -> None:
    """A linha de um caso que a API leu e escreveu antes deste brief, como está no disco."""
    antiga = {
        "causa": "K0001",
        "peticao": _id(n),
        "parte": 1,
        "situacao": "duvida",
        "camada": "conteudo",
        "motivo": motivo,
        "texto": f"{PARECIDO} Caso {n}.",
        "proposta": proposta,
        "quando": amb.servicos.relogio().isoformat(),
    }
    linha = Propagacao.model_validate_json(json.dumps(antiga))
    amb.arquivos.acrescentar_linha(propagacao.PROPAGACAO, linha)


def _ja_lidos(amb: Ambiente, lotes: Lotes, *respostas: str) -> None:
    """A K0001 criada, com a decisão da API para cada texto já gravada."""
    _pronta(amb, lotes, len(respostas))
    revisao_trechos.classificar_rodada(RODADA, amb.servicos)
    for n, resposta in enumerate(respostas, start=1):
        p = propagacao.Levantamento(amb.servicos).banco.peticoes[_id(n)]
        antiga = {
            "causa": "K0001",
            "grupo": propagacao._chave(p.trechos[0]),
            "contextos": [p.contexto],
            "resposta": resposta,
            "porque": "a API leu antes",
            "quando": amb.servicos.relogio().isoformat(),
        }
        lida = Triagem.model_validate_json(json.dumps(antiga))
        amb.arquivos.acrescentar_linha(propagacao.TRIAGENS, lida)


def test_decisao_da_api_ja_gravada_nao_e_paga_de_novo(amb: Ambiente, lotes: Lotes) -> None:
    _ja_lidos(amb, lotes, "muda", "mantem", "precisa_da_peticao")
    amb.local.reescritas = [CHEIO]
    assert _aplicar(amb) == 0
    assert _lidas(amb) == [] and len(amb.local.enviados) == 1
    feitas = situacoes(amb, "K0001")
    assert [feitas[_id(n)][0][0] for n in (1, 2, 3)] == ["mudou", "mantida", "duvida"]


def test_leitura_antiga_da_llm_local_nao_vale(amb: Ambiente, lotes: Lotes) -> None:
    _ja_lidos(amb, lotes, "mantem")
    caminho = amb.raiz / propagacao.TRIAGENS
    linha = json.loads(caminho.read_text("utf-8"))
    caminho.write_text(json.dumps({**linha, "quem": "local"}) + "\n", "utf-8")
    amb.local.reescritas = [CHEIO]
    assert _aplicar(amb) == 0
    assert len(_lidas(amb)) == 1 and _mudadas(amb, 1) == [1]


# 4 ------------------------------------------------------------------------


def test_nao_serve_nao_muda_e_vira_caso_dificil(amb: Ambiente, lotes: Lotes) -> None:
    _pronta(amb, lotes, 2)
    amb.local.reescritas = [CHEIO]
    amb.api.trocas = [trocas_conferidas("nao_serve", "serve")]
    assert _aplicar(amb) == 0
    assert _mudadas(amb, 2) == [2]
    [caso] = _casos(amb)
    assert caso.onde == [(_id(1), 1)] and caso.proposta == CHEIO and caso.vai_a_api
    assert "O rito desta petição é outro." in caso.motivo


# 5 ------------------------------------------------------------------------


@pytest.mark.parametrize("serve", [True, False])
def test_proposta_da_api_e_conferida_antes_de_ser_reescrita(
    amb: Ambiente, lotes: Lotes, serve: bool
) -> None:
    _ja_lidos(amb, lotes, "muda")
    _como_antes(amb, 1, "não confirmada: a norma não estava no trecho antigo", CHEIO)
    assert _aplicar(amb) == 0  # nada roda sozinho
    assert _conferencias(amb) == [] and amb.local.enviados == []
    [caso] = _casos(amb)
    assert caso.vai_a_api
    melhor = CHEIO.replace("continuava", "ainda continuava")
    amb.api.atualizacoes = [_atualiza(melhor)]
    amb.api.trocas = [trocas_conferidas("serve" if serve else "nao_serve"), trocas_conferidas()]
    propagacao.mandar([caso.id], amb.servicos)
    escritos = _enviados(amb, "trecho_novo")
    assert len(escritos) == (0 if serve else 1) and _lidas(amb) == []
    assert len(_conferencias(amb)) == (1 if serve else 2)
    assert (CHEIO if serve else melhor) in texto_atual(amb, _id(1)) and _casos(amb) == []
    if not serve:  # o pedido novo leva a proposta recusada e o porquê
        assert CHEIO in _enviado(escritos[0]) and "O rito desta petição" in _enviado(escritos[0])


def test_o_que_a_api_escreveu_e_recusou_nao_volta_a_ela(amb: Ambiente, lotes: Lotes) -> None:
    _ja_lidos(amb, lotes, "muda")
    _como_antes(amb, 1, "não confirmada", CHEIO)
    assert _aplicar(amb) == 0
    amb.api.atualizacoes = [_atualiza()]
    amb.api.trocas = [trocas_conferidas("nao_serve")] * 2
    propagacao.mandar([_casos(amb)[0].id], amb.servicos)
    [caso] = _casos(amb)
    assert caso.proposta == NOVO and not caso.vai_a_api
    assert PARECIDO in texto_atual(amb, _id(1))


def test_modelo_barrado_por_erro_em_outro_trecho_entra_no_mesmo_caminho(
    amb: Ambiente, lotes: Lotes
) -> None:
    """Como a B01 e a B09 da K0001: a linha "a revisar" não traz a proposta, que está na
    resposta gravada da API."""
    amb.rodar(["B01", "B03"])
    _classificar(amb, busca_completa=True)
    _reprovar(amb, MOTIVO)
    amb.api.triagens = [triagem("mantem")]
    assert _aplicar(amb) == 0
    novo = FATOS.replace("a inscrição de", "a inscrição indevida de")
    trecho = f"C11_{RODADA}_B03_4"
    api = amb.servicos.api_claude
    assert api is not None
    amb.api.atualizacoes = [_atualiza(novo)]
    partes = {"instrucoes": "i", "conteudo": "c"}
    peca = f"{RODADA}_B03_K0001_p4_{trecho}"
    api.coletar(api.gravar_pedido(RODADA, peca, 1, atualizacao.TAREFA, partes, RespostaAtualizacao))
    for origem in ("K0001", "C01_b01r9_B09_1"):  # a segunda correção não existe mais
        linha = AtualizacaoTrecho(
            origem=origem,
            rodada=RODADA,
            caso="B03",
            trecho=trecho,
            situacao="a_revisar",
            justificativa="",
            motivo="- conferência, item fundamento: art. 319, VII",
            versao=None,
            quando=amb.servicos.relogio(),
        )
        amb.arquivos.acrescentar_linha(atualizacao.ATUALIZACOES, linha)
    [caso] = _casos(amb)
    assert caso.onde == [("b01_B03", 4)] and caso.proposta == novo and caso.vai_a_api
    escritos = len(_enviados(amb, "trecho_novo"))
    propagacao.mandar([caso.id], amb.servicos)
    assert novo in texto_atual(amb, "b01_B03") and _casos(amb) == []
    assert len(_enviados(amb, "trecho_novo")) == escritos and len(_conferencias(amb)) == 1


# 6 ------------------------------------------------------------------------


def test_problema_em_outro_trecho_nao_barra_e_aparece_a_parte(amb: Ambiente, lotes: Lotes) -> None:
    _pronta(amb, lotes, 1)
    amb.local.reescritas = [CHEIO]
    amb.api.trocas = [trocas_conferidas("serve", visto="O pedido cita o art. 319, VII.")]
    feito = revisao_trechos.aplicar(RODADA, amb.servicos)
    assert _mudadas(amb, 1) == [1] and _casos(amb) == []
    assert feito.vistos == [f"{_id(1)}: O pedido cita o art. 319, VII."]
    pasta = amb.raiz / "peticoes_para_aprovar" / RODADA
    resultado = (pasta / "resultado_da_revisao.md").read_text("utf-8")
    parte = resultado.split("## Vistos em outros trechos", 1)[1].split("\n## ", 1)[0]
    assert "O pedido cita o art. 319, VII." in parte


# 7 ------------------------------------------------------------------------


def _so(*numeros: int) -> Any:
    itens = [
        {"numero": n, "porque": "ok", "resposta": "serve", "visto_em_outro_trecho": ""}
        for n in numeros
    ]
    return texto({"trocas_conferidas": itens})


@pytest.mark.parametrize("ruim", [_so(1), _so(1, 2, 2), malformada()])
def test_conferencia_com_numero_errado_tem_um_reenvio_e_depois_vira_caso_dificil(
    amb: Ambiente, lotes: Lotes, ruim: Any
) -> None:
    _pronta(amb, lotes, 2)
    amb.local.reescritas = [CHEIO]
    amb.api.trocas = [ruim, ruim]
    assert _aplicar(amb) == 0
    assert len(_conferencias(amb)) == 2
    assert 2 not in _mudadas(amb, 2)
    assert (_id(2), 1) in [o for d in _casos(amb) for o in d.onde]
    assert all(d.proposta == CHEIO for d in _casos(amb))


def test_conferencia_boa_no_reenvio_vale(amb: Ambiente, lotes: Lotes) -> None:
    _pronta(amb, lotes, 2)
    amb.local.reescritas = [CHEIO]
    amb.api.trocas = [_so(1), _so(2, 1)]
    assert _aplicar(amb) == 0
    assert _mudadas(amb, 2) == [1, 2] and _casos(amb) == []


# 8 ------------------------------------------------------------------------


@pytest.fixture
def pagina(amb: Ambiente, lotes: Lotes) -> Iterator[Pagina]:
    amb.rodar(["B01"])
    for n in range(1, 4):
        lotes.por(_id(n), ("C11", f"{PARECIDO} Caso {n}."))
    _classificar(amb, termos_de_busca=["a inscrição"])
    aberta = Pagina(amb)
    assert aberta.post("/api/decisao", _decisao(motivo=MOTIVO))[0] == 200
    yield aberta
    aberta.fechar()


def test_local_ocupada_guarda_a_leitura_e_continuar_termina(amb: Ambiente, pagina: Pagina) -> None:
    amb.local.reescritas = [CHEIO]
    amb.porteiro.respostas = ["vez_nao_veio"]
    pagina.aplicar()
    parado = pagina.esperar()
    assert "ocupada com outro projeto" in parado["erro"] and parado["continuar"] == RODADA
    assert len(_lidas(amb)) == 1 and _mudadas(amb, 3) == []
    status, dados = pagina.post("/api/continuar", {"rodada": RODADA})
    assert status == 200, dados
    assert pagina.esperar()["erro"] is None
    assert len(_lidas(amb)) == 1 and len(_conferencias(amb)) == 1
    assert _mudadas(amb, 3) == [1, 2, 3]


def test_continuar_nao_gasta_mais_do_que_foi_confirmado(amb: Ambiente, pagina: Pagina) -> None:
    amb.porteiro.respostas = ["vez_nao_veio"]
    pagina.aplicar()
    pagina.esperar()
    caminho = amb.raiz / revisao_trechos.APLICACOES
    [linha] = amb.arquivos.ler_linhas(revisao_trechos.APLICACOES, AplicacaoRevisao)
    assert linha.confirmado_milionesimos
    pouco = linha.model_copy(update={"confirmado_milionesimos": 1})
    caminho.write_text(pouco.model_dump_json() + "\n", "utf-8")
    status, dados = pagina.post("/api/continuar", {"rodada": RODADA})
    assert status == 400 and "Aplicar revisão" in dados["erro"]


# 9 ------------------------------------------------------------------------


@pytest.mark.parametrize("onde", ["leitura", "conferencia", "chave"])
def test_sem_credito_no_meio_nada_se_perde(amb: Ambiente, pagina: Pagina, onde: str) -> None:
    amb.local.reescritas = [CHEIO]
    pagina.classificar()
    if onde == "leitura":
        amb.api.triagens = [_sem_credito]
    elif onde == "conferencia":
        amb.api.trocas = [_sem_credito]
    pagina_, inteiros = pagina.http.estado, amb.servicos
    if onde == "chave":
        pagina_.servicos = replace(inteiros, api_claude=None)
    pagina.aplicar()
    parado = pagina.esperar()
    assert parado["erro"].startswith("A API não respondeu") and parado["continuar"] == RODADA
    assert _mudadas(amb, 3) == [] and _casos(amb) == []
    escritos = len(amb.local.enviados)
    assert escritos == (3 if onde == "conferencia" else 0)  # ela não assume a leitura
    pagina_.servicos = inteiros
    vezes = len(amb.porteiro.pedidos)
    assert pagina.post("/api/continuar", {"rodada": RODADA})[0] == 200
    assert pagina.esperar()["erro"] is None
    assert _mudadas(amb, 3) == [1, 2, 3]
    assert len(amb.local.enviados) == 3
    if onde == "conferencia":  # o que já está escrito não pede a vez de novo
        assert len(amb.porteiro.pedidos) == vezes


def test_sem_credito_as_camadas_sem_ia_rodam(amb: Ambiente, lotes: Lotes) -> None:
    amb.rodar(["B01"])
    lotes.por(_id(1), ("C11", FATOS))
    lotes.por(_id(2), ("C11", PARECIDO))
    _classificar(amb, depende_do_caso=False, termos_de_busca=["a inscrição"])
    _reprovar(amb, MOTIVO, CERTO)
    amb.api.triagens = [_sem_credito]
    with pytest.raises(revisao_trechos.Parada) as parada:
        revisao_trechos.aplicar(RODADA, amb.servicos)
    assert parada.value.situacao == "sem_api" and parada.value.faltam == 1
    assert CERTO in texto_atual(amb, _id(1)) and PARECIDO in texto_atual(amb, _id(2))


def test_limite_no_meio_da_conferencia_nao_paga_de_novo(amb: Ambiente, lotes: Lotes) -> None:
    _pronta(amb, lotes, 12)
    amb.local.reescritas = [CHEIO]
    amb.api.trocas = [trocas_conferidas(), _sem_credito]
    with pytest.raises(revisao_trechos.Parada):
        revisao_trechos.aplicar(RODADA, amb.servicos)
    assert len(_mudadas(amb, 12)) == 10
    assert _aplicar(amb) == 0
    assert len(_mudadas(amb, 12)) == 12 and len(amb.local.enviados) == 12
    gravadas = amb.arquivos.ler_linhas(propagacao.CONFERENCIAS, ConferenciaDeTrocas)
    assert [len(g.trocas) for g in gravadas] == [10, 2]


# 10 -----------------------------------------------------------------------


@pytest.mark.parametrize(("escritos", "recusados", "avisa"), [(10, 3, 1), (10, 2, 0), (9, 9, 0)])
def test_o_aviso_dos_vinte_por_cento(
    amb: Ambiente, lotes: Lotes, escritos: int, recusados: int, avisa: int
) -> None:
    amb.rodar(["B01"])
    for n in range(1, escritos + 1):
        lotes.por(_id(n), ("C11", f"{PARECIDO} Caso {n}."))
    _classificar(amb, termos_de_busca=["a inscrição"])
    pagina = Pagina(amb)
    pagina.post("/api/decisao", _decisao(motivo=MOTIVO))
    amb.local.reescritas = [CHEIO]
    amb.api.trocas = [trocas_conferidas(*["nao_serve"] * recusados)]
    pagina.aplicar()
    feito = pagina.esperar()
    casos = {d["id"] for d in pagina.get("/api/duvidas")["duvidas"]}
    pagina.fechar()
    assert feito["erro"] is None, feito
    da_local = feito["resultado"]["da_local"]
    assert da_local["frase"] == (
        f"A LLM local escreveu {escritos} trechos. A API aceitou {escritos - recusados} "
        f"e recusou {recusados}."
    )
    assert len(da_local["avisos"]) == avisa
    if avisa:
        [aviso] = da_local["avisos"]
        assert "não está servindo" in aviso["frase"] and set(aviso["casos"]) == casos
        assert len(casos) == recusados


def test_o_que_o_programa_barrou_aparece_na_conta(amb: Ambiente, lotes: Lotes) -> None:
    _pronta(amb, lotes, 2)
    amb.local.reescritas = [CHEIO, f"{CHEIO} Aplica-se a Lei 12.345/2099."]
    feito = revisao_trechos.aplicar(RODADA, amb.servicos)
    [dela] = feito.da_local
    assert (dela.escritos, dela.aceitos, dela.recusados, dela.barrados) == (2, 1, 0, 1)


# 11 -----------------------------------------------------------------------


SUB = "### Da inscrição"


def _sem_o_subtitulo(amb: Ambiente, lotes: Lotes, motivo: str) -> str:
    """O trecho 4 da B01 tinha subtítulo, e a versão correta entrou sem ele. Devolve o id do
    trecho de agora."""
    amb.rodar(["B01", "B03"])
    nova = atualizacao.trocar_sem_ia(
        RODADA, "B01", C11_B01, f"{SUB}\n\n{FATOS}", amb.servicos, "resposta", "X", "teste"
    )
    lotes.por(_id(1), ("C11", PARECIDO))
    _classificar(amb, termos_de_busca=["a inscrição de seu"], trocas=[])
    _decidir(amb, "B01", {4: ("reprovo", motivo, CERTO)})
    amb.api.triagens = [triagem("mantem", "mantem")]
    assert _aplicar(amb) == 0
    atual = atualizacao.trocados(amb.arquivos, RODADA, "B01")[4]
    assert atual != nova.trecho_novo
    return atual


@pytest.mark.parametrize("motivo", [MOTIVO, ""])
def test_repor_o_subtitulo_nao_chama_ia_e_nao_propaga(
    amb: Ambiente, lotes: Lotes, motivo: str
) -> None:
    trecho = _sem_o_subtitulo(amb, lotes, motivo)
    pagina = Pagina(amb)
    [visto] = [
        t
        for t in pagina.get(f"/api/peticao?rodada={RODADA}&id=B01")["trechos"]
        if t["trecho"] == trecho
    ]
    assert visto["subtitulo_a_repor"] == SUB
    antes = len(amb.api.enviados), len(amb.local.enviados)
    causas = [c.id for c in propagacao.causas(amb.servicos)]
    corpo = {"rodada": RODADA, "id": "B01", "trecho": trecho}
    assert pagina.post("/api/subtitulo", corpo)[0] == 200
    assert f"{SUB}\n\n{CERTO}" in texto_atual(amb, "b01_B01")
    trechos = pagina.get(f"/api/peticao?rodada={RODADA}&id=B01")["trechos"]
    quarto = next(t for t in trechos if t["numero"] == visto["numero"])
    assert quarto["subtitulo_a_repor"] == "" and quarto["decisao"] == "aprovo"
    assert pagina.post("/api/subtitulo", corpo)[0] == 400  # já reposto
    # Nada a classificar nem a propagar, agora e na aplicação seguinte.
    assert [c.id for c in propagacao.causas(amb.servicos)] == causas
    estimativa = pagina.estimar()
    pagina.fechar()
    assert (estimativa["decisoes"], estimativa["alcance"]) == (0, [])
    assert _aplicar(amb) == 0
    assert (len(amb.api.enviados), len(amb.local.enviados)) == antes
    assert FATOS in texto_atual(amb, "b01_B03") and PARECIDO in texto_atual(amb, _id(1))
    # A mesma correção, agora com o subtítulo, é o modelo.
    # Brief 059: sem o motivo, ela ficou só na petição e não é modelo.
    lidas = [c.versao_texto for c in propagacao.causas(amb.servicos) if c.regra is None]
    assert lidas == ([f"{SUB}\n\n{CERTO}"] if motivo else [])


@pytest.mark.parametrize(
    "versao", [f"### Dos fatos\n\n{FATOS}", FATOS.replace(", ", ",  "), FATOS.replace(". ", ".\n")]
)
def test_so_subtitulo_espacos_ou_quebras_nunca_propaga(
    amb: Ambiente, lotes: Lotes, versao: str
) -> None:
    amb.rodar(["B01", "B03"])
    lotes.por(_id(1), ("C11", FATOS))
    lotes.por(_id(2), ("C11", PARECIDO))
    _classificar(amb, depende_do_caso=False, busca_completa=True)
    _reprovar(amb, "Acerte a forma.", versao)
    assert _aplicar(amb) == 0
    assert _lidas(amb) == [] and amb.local.enviados == []
    assert set(situacoes(amb, "K0001")) <= {"b01_B01"} and _casos(amb) == []
    assert FATOS in texto_atual(amb, _id(1)) and FATOS in texto_atual(amb, "b01_B03")


# 12 -----------------------------------------------------------------------


@pytest.mark.parametrize("porta", ["local", "api", "modelo", "grupo", "proposta_antiga"])
def test_norma_inventada_continua_barrada(amb: Ambiente, lotes: Lotes, porta: str) -> None:
    inventada = "Lei 12.345/2099"
    ruim = f"{CHEIO} Aplica-se a {inventada}."
    alvo = _id(1)
    if porta == "modelo":
        amb.rodar(["B01", "B03"])
        _classificar(amb, busca_completa=True)
        _reprovar(amb, MOTIVO)
        alvo, ruim = "b01_B03", f"{FATOS} Aplica-se a {inventada}."
    elif porta == "grupo":
        amb.rodar(["B01"])
        for n in (1, 2, 3):
            lotes.por(_id(n), ("C11", PARECIDO))
        _classificar(amb, termos_de_busca=["a inscrição"])
        _reprovar(amb, MOTIVO)
        item = {"numero": 1, "resposta": "muda", "vale_para_todas": True, "porque": "igual"}
        amb.api.triagens = [texto({"triagem": [item]})]
    elif porta == "proposta_antiga":
        _ja_lidos(amb, lotes, "muda")
        _como_antes(amb, 1, "não confirmada", ruim)
    else:
        _pronta(amb, lotes, 1, falta_de_norma=porta == "api", termos_de_busca=["a inscrição"])
    amb.local.reescritas = [ruim]
    amb.api.atualizacoes = [_atualiza(ruim)] * 4
    assert _aplicar(amb) == 0
    if ids := [d.id for d in _casos(amb) if d.vai_a_api]:
        propagacao.mandar(ids, amb.servicos)
    assert inventada not in texto_atual(amb, alvo)
    assert _conferencias(amb) == []  # o programa barra antes de pagar a conferência
    assert _casos(amb)


# A estimativa e a página ---------------------------------------------------


def test_aplicar_mostra_o_custo_da_leitura_e_da_conferencia(amb: Ambiente, pagina: Pagina) -> None:
    pagina.classificar()
    estimativa = pagina.estimar()
    assert estimativa["dolares"] > 0
    [alcance] = estimativa["alcance"]
    assert (alcance["ler"], alcance["leituras"], alcance["conferencias"]) == (3, 1, 1)
    html = pagina.get("/")
    aplicar = html.split("async function aoAplicar(", 1)[1].split("\n}\n", 1)[0]
    assert "Custo máximo" in aplicar and "Custo provável" in aplicar
    assert "aviso_da_local" not in html
    amb.local.reescritas = [CHEIO]
    pagina.aplicar()
    assert pagina.esperar()["erro"] is None
    gasto = [c.custo_milionesimos for c in amb.servicos.registro.chamadas()]
    assert sum(gasto[-2:]) <= estimativa["dolares"] * 100 * 1_000_000


def test_a_aba_dos_casos_mostra_o_numero_e_o_custo(amb: Ambiente, pagina: Pagina) -> None:
    amb.api.triagens = [triagem("precisa_da_peticao", "mantem", "mantem")]
    pagina.aplicar()
    feito = pagina.esperar()["resultado"]
    assert feito["dificeis"] == 1 and feito["custo_dos_casos"]["maximo_dolares"] > 0
    enviados = len(amb.api.enviados)
    custo = pagina.get("/api/casos/custo")
    assert (custo["casos"], custo["trechos"]) == (1, 1) and custo["maximo_dolares"] > 0
    assert len(amb.api.enviados) == enviados


def test_a_pagina_tem_o_botao_do_subtitulo_e_o_dos_recusados(pagina: Pagina) -> None:
    html = pagina.get("/")
    cartao = html.split("function cartao(", 1)[1].split("\n}\n", 1)[0]
    assert '"Repor o subtítulo"' in cartao and "t.subtitulo_a_repor" in cartao
    assert '"Mandar os recusados para a API"' in html and "Vistos em outros trechos" in html
    efeito = rodar_js(
        html,
        ["const EFEITO = ", "const EFEITO_DA_FABRICA = ", "function efeito("],
        'efeito("motivo", "versão", {})',
    )
    assert "A API acha" in efeito and "A LLM local" in efeito and "a API confere" in efeito


def test_o_exemplo_que_a_local_escreveu_guarda_a_origem(amb: Ambiente, lotes: Lotes) -> None:
    amb.rodar(["B01", "B03"])
    _classificar(amb, busca_completa=True)
    _reprovar(amb, MOTIVO)
    amb.local.reescritas = [FATOS.replace("a inscrição de", "a inscrição indevida de")]
    assert _aplicar(amb) == 0
    lido = elementos.Banco(amb.arquivos).exemplo(f"C11_{RODADA}r2_B03_4")
    assert lido is not None and lido.origem == "ia_local"
    [pedido] = _pedidos(amb, "conferir_trocas")
    assert pedido.esforco == "medium" and _parte(pedido, "instrucoes")
