"""Teste de aceite do brief 037: sugestão de elemento validada pelo responsável.

Tudo com cliente falso da API e pasta temporária; nenhum teste fala com a API.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from fabrica import __main__ as principal
from fabrica import elementos, revisao_trechos, sugestao_elemento
from fabrica.comum.formatos import EventoSugestao, Pedido
from testes.test_base import (
    FICHA_SUGERIDA,
    PETICAO_AR,
    RODADA,
    Ambiente,
    _parte,
    malformada,
    mensagem,
    trechos_do_pedido,
)
from testes.test_interface import Pagina

AR = "manifestacao_ar_negativo"
TRECHO_B17 = f"sem_codigo_{RODADA}_B17_6"
TRECHO_B18 = f"sem_codigo_{RODADA}_B18_6"
LIVRE = "C15"  # no catálogo, sem [conferir], fora dos blocos do tipo AR


@pytest.fixture
def amb(tmp_path: Path) -> Ambiente:
    return Ambiente(tmp_path)


def _pedidos(amb: Ambiente) -> list[Pedido]:
    return [amb.pedido(Path(c).stem) for c in amb.pedidos("*_sugerir_elemento_t*.json")]


def _eventos(amb: Ambiente) -> list[EventoSugestao]:
    return amb.arquivos.ler_linhas(sugestao_elemento.SUGESTOES, EventoSugestao)


def _resposta(**campos: Any) -> Any:
    """Uma resposta com um item por trecho do pedido, com os campos pedidos."""

    def responder(argumentos: dict[str, Any]) -> Any:
        itens = [
            {
                "trecho": trecho,
                "acao": "criar_novo",
                "codigo": "",
                "sugestao": "",
                "ficha": FICHA_SUGERIDA,
                "bloco": "novo_endereco",
                "justificativa": "Justificativa da IA.",
                **campos,
            }
            for trecho in trechos_do_pedido(argumentos)
        ]
        return mensagem(json.dumps({"sugestoes_de_elemento": itens}, ensure_ascii=False))

    return responder


def _liberar(codigo: str = LIVRE) -> Any:
    return _resposta(acao="liberar_existente", codigo=codigo, ficha=None)


def _validar(amb: Ambiente, id_: str, decisao: str, observacao: str = "") -> None:
    sugestao_elemento.validar(id_, decisao, observacao, amb.servicos)


def _sugerir(amb: Ambiente, resposta: str = "s") -> int:
    argumentos = ["elementos", "--sugerir", "--rodada", RODADA]
    return principal.executar(argumentos, amb.servicos, lambda pergunta: resposta)


def _mapa_ar(amb: Ambiente) -> Any:
    return elementos.mapa_do_tipo(elementos.ler_mapa(amb.arquivos), AR)


def _formulario(amb: Ambiente, caso: str) -> str:
    return (amb.raiz / "peticoes_para_aprovar" / RODADA / f"{caso}_revisao.md").read_text("utf-8")


# 1 ------------------------------------------------------------------------


def test_sugestao_gerada_na_producao_so_com_trecho_sem_elemento(amb: Ambiente) -> None:
    amb.rodar(["B01", "B17"])
    [pedido] = _pedidos(amb)  # B01 não tem trecho sem elemento
    assert pedido.tarefa == "sugerir_elemento" and pedido.formato == "RespostaSugestaoElemento"
    assert pedido.esforco == "medium" and pedido.teto_saida == 8000
    assert pedido.peca.startswith(f"{RODADA}_B17")
    assert [p.nome for p in pedido.partes] == ["instrucoes", "estrutura", "ficha", "conteudo"]
    instrucao = (amb.raiz / "instrucoes" / "sugerir_elemento.md").read_text("utf-8")
    assert instrucao.startswith("# Sugestão de elemento para trecho sem elemento do catálogo")
    assert _parte(pedido, "instrucoes") == instrucao
    estrutura = _parte(pedido, "estrutura") or ""
    assert "| C01 | Endereçamento | 1 |" in estrutura and "novo_endereco" in estrutura
    ficha = _parte(pedido, "ficha") or ""
    assert f"tipo: {AR}" in ficha and "matéria:" in ficha and "rito:" in ficha
    conteudo = _parte(pedido, "conteudo") or ""
    assert f"<!-- trecho: {TRECHO_B17} -->" in conteudo
    assert "[NOVO ENDEREÇO DA PARTE RÉ]" in conteudo
    assert "Do Novo Endereço" in conteudo and "O aviso voltou sem entrega." in conteudo
    [evento] = _eventos(amb)
    assert (evento.id, evento.evento, evento.trecho, evento.caso) == (
        "S0001",
        "sugerida",
        TRECHO_B17,
        "B17",
    )
    assert evento.acao == "criar_novo" and evento.codigo == "K30"


# 2 ------------------------------------------------------------------------


def test_sugerir_para_rodada_existente(amb: Ambiente) -> None:
    amb.api.sugestoes += [malformada(), malformada()]  # na produção, sem sugestão
    amb.rodar(["B17"])
    assert _eventos(amb) == []
    relatorio = (amb.pasta() / "relatorio.md").read_text("utf-8")
    assert f"{TRECHO_B17}: sem sugestão (resposta fora do formato duas vezes)" in relatorio
    enviados = len(amb.api.enviados)
    assert _sugerir(amb, "n") == 1  # sem confirmação, nada é pedido
    assert len(amb.api.enviados) == enviados
    assert _sugerir(amb, "s") == 0
    assert [e.trecho for e in _eventos(amb)] == [TRECHO_B17]
    enviados = len(amb.api.enviados)
    assert _sugerir(amb, "s") == 0  # a petição já tem sugestão: nada a pedir
    assert len(amb.api.enviados) == enviados


# 3 ------------------------------------------------------------------------


def test_agrupamento_em_sugestao_existente(amb: Ambiente) -> None:
    amb.rodar(["B17"])
    amb.api.sugestoes.append(_resposta(acao="mesma_sugestao", sugestao="S0001", ficha=None))
    amb.rodar(["B18"])
    pedido = next(p for p in _pedidos(amb) if p.peca.startswith(f"{RODADA}_B18"))
    estrutura = _parte(pedido, "estrutura") or ""
    assert "S0001" in estrutura and FICHA_SUGERIDA["nome"] in estrutura
    agrupado = _eventos(amb)[-1]
    assert (agrupado.id, agrupado.evento, agrupado.trecho) == (
        "S0001",
        "trecho_agrupado",
        TRECHO_B18,
    )
    [s] = sugestao_elemento.estados(amb.arquivos).values()
    assert [t.trecho for t in s.trechos] == [TRECHO_B17, TRECHO_B18]


# 4 ------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("codigo", "porque"), [("C99", "não está no catálogo"), ("E03", "[conferir]")]
)
def test_codigo_inexistente_ou_conferir_vira_criar_novo(
    amb: Ambiente, codigo: str, porque: str
) -> None:
    amb.api.sugestoes.append(_liberar(codigo))
    amb.rodar(["B17"])
    [s] = sugestao_elemento.estados(amb.arquivos).values()
    assert s.acao == "criar_novo" and s.ficha is None and s.codigo == ""
    assert porque in s.justificativa
    with pytest.raises(sugestao_elemento.ErroSugestao):
        _validar(amb, s.id, "aprovar")


# 5 ------------------------------------------------------------------------


def test_codigo_novo_e_o_proximo_livre_da_familia(amb: Ambiente) -> None:
    amb.rodar(["B17", "B18"])
    estados = sugestao_elemento.estados(amb.arquivos)
    assert [s.codigo for s in estados.values()] == ["K30", "K31"]  # o pendente conta
    _validar(amb, "S0002", "recusar")
    amb.rodar(["B19"])  # o K31 recusado fica vago
    assert sugestao_elemento.estados(amb.arquivos)["S0003"].codigo == "K31"


# 6 ------------------------------------------------------------------------


def test_nada_vale_antes_da_aprovacao(amb: Ambiente) -> None:
    amb.api.sugestoes.append(_liberar())
    amb.rodar(["B17"])
    mapa_ar = _mapa_ar(amb)
    assert LIVRE not in elementos.codigos_dos_blocos(mapa_ar)
    catalogo = elementos.ler_catalogo_gravado(amb.arquivos)
    assert f"### {LIVRE} — " not in elementos.fichas_em_markdown(mapa_ar, catalogo)
    banco = elementos.Banco(amb.arquivos)
    assert LIVRE not in banco.escolher(AR, "x", mapa_ar)
    marcada = PETICAO_AR.replace("elemento: sem_codigo", f"elemento: {LIVRE}")
    divergencias = elementos.conferir_marcadores(
        elementos.ler_marcadores(marcada), mapa_ar, {}, catalogo
    )
    assert f"código {LIVRE} fora dos blocos do tipo {AR}" in divergencias
    assert "Trecho sem elemento do catálogo" in _formulario(amb, "B17")


# 7 ------------------------------------------------------------------------


def test_aprovar_liberacao_liga_trechos_e_libera_para_o_tipo(amb: Ambiente) -> None:
    amb.api.sugestoes.append(_liberar())
    amb.rodar(["B17"])
    caminho = amb.raiz / "peticoes_para_aprovar" / RODADA / "B17_revisao.md"
    texto = caminho.read_text("utf-8").replace("Decisão: \n", "Decisão: aprovo\n")
    caminho.write_text(texto, "utf-8")
    _validar(amb, "S0001", "aprovar", "Pode liberar.")
    complemento = sugestao_elemento.ler_complemento(amb.arquivos)
    assert [(li.tipo, li.bloco, li.codigo) for li in complemento.liberacoes] == [
        (AR, "novo_endereco", LIVRE)
    ]
    assert complemento.elementos_novos == []
    assert LIVRE in _mapa_ar(amb).blocos["novo_endereco"]
    banco = elementos.Banco(amb.arquivos)
    assert banco.codigo_de(TRECHO_B17) == LIVRE
    assert [e.id for e in banco.escolher(AR, "x", _mapa_ar(amb))[LIVRE]] == [TRECHO_B17]
    formulario = _formulario(amb, "B17")
    nomes = {e.codigo: e.nome for e in elementos.ler_catalogo_gravado(amb.arquivos).elementos}
    assert f"— {nomes[LIVRE]} ({LIVRE}) <!-- trecho: {TRECHO_B17} -->" in formulario
    lidas, _ = revisao_trechos.ler_formulario(formulario, "B17_revisao.md")
    assert all(d.decisao == "aprovo" for d in lidas)  # a decisão do texto continua
    historico = amb.raiz / "peticoes_para_aprovar" / RODADA / ".historico"
    assert list(historico.glob("B17_revisao_*.md"))
    # Segundo clique não desfaz; desfazer só pelo pedido próprio.
    _validar(amb, "S0001", "aprovar")
    assert sugestao_elemento.estados(amb.arquivos)["S0001"].situacao == "aprovada"
    _validar(amb, "S0001", "desfazer")
    assert sugestao_elemento.estados(amb.arquivos)["S0001"].situacao == "pendente"
    assert LIVRE not in elementos.codigos_dos_blocos(_mapa_ar(amb))
    assert elementos.Banco(amb.arquivos).codigo_de(TRECHO_B17) == elementos.SEM_CODIGO
    assert "Trecho sem elemento do catálogo" in _formulario(amb, "B17")


# 8 ------------------------------------------------------------------------


def test_aprovar_elemento_novo_entra_nas_fichas_e_no_banco(amb: Ambiente) -> None:
    amb.rodar(["B17"])
    _validar(amb, "S0001", "aprovar")
    [novo] = sugestao_elemento.ler_complemento(amb.arquivos).elementos_novos
    assert novo.codigo == "K30" and novo.sugestao == "S0001"
    assert novo.elemento.nome == FICHA_SUGERIDA["nome"] and novo.elemento.familia == "K"
    catalogo = elementos.ler_catalogo_gravado(amb.arquivos)
    assert f"### K30 — {FICHA_SUGERIDA['nome']}" in elementos.fichas_em_markdown(
        _mapa_ar(amb), catalogo
    )
    assert [
        e.id for e in elementos.Banco(amb.arquivos).escolher(AR, "x", _mapa_ar(amb))["K30"]
    ] == [TRECHO_B17]
    amb.rodar(["B18"])
    pedido = amb.pedido(f"{RODADA}_B18_v1_base_redacao_t1")
    assert f"### K30 — {FICHA_SUGERIDA['nome']}" in (_parte(pedido, "estrutura") or "")
    assert f"#### {TRECHO_B17}" in (_parte(pedido, "conteudo") or "")


# 9 ------------------------------------------------------------------------


def test_recusar_mantem_sem_elemento_e_passa_observacao_a_ia(amb: Ambiente) -> None:
    amb.rodar(["B17"])
    _validar(amb, "S0001", "recusar", "Isto é pedido, não elemento novo.")
    [s] = sugestao_elemento.estados(amb.arquivos).values()
    assert s.situacao == "recusada" and s.observacao == "Isto é pedido, não elemento novo."
    assert sugestao_elemento.ler_complemento(amb.arquivos).elementos_novos == []
    assert elementos.Banco(amb.arquivos).codigo_de(TRECHO_B17) == elementos.SEM_CODIGO
    assert _sugerir(amb) == 0  # o trecho volta a precisar de sugestão
    ultimo = sorted(_pedidos(amb), key=lambda p: p.criado_em)[-1]
    estrutura = _parte(ultimo, "estrutura") or ""
    assert "recusada" in estrutura and "Isto é pedido, não elemento novo." in estrutura


# 10 -----------------------------------------------------------------------


def test_catalogo_v7_e_mapa_nao_mudam(amb: Ambiente) -> None:
    arquivos = [amb.raiz / elementos.CATALOGO, amb.raiz / elementos.MAPA]
    antes = [a.read_bytes() for a in arquivos]
    amb.api.sugestoes.append(_liberar())
    amb.rodar(["B17", "B18"])
    _validar(amb, "S0001", "aprovar")
    _validar(amb, "S0002", "aprovar")
    assert [a.read_bytes() for a in arquivos] == antes


# 11 -----------------------------------------------------------------------


def test_pagina_mostra_e_valida_sugestoes(amb: Ambiente) -> None:
    amb.api.sugestoes.append(_liberar())
    amb.rodar(["B17"])
    pagina = Pagina(amb)
    try:
        html = pagina.get("/")
        for texto in (
            "Sugestões de elemento",
            "Aprovar sugestão",
            "Recusar sugestão",
            "Observação",
            "Desfazer aprovação da sugestão",
            "Usar o elemento existente: ",
            "Criar elemento novo: ",
        ):
            assert texto in html
        lista = pagina.get("/api/sugestoes")
        [s] = lista["sugestoes"]
        assert s["id"] == "S0001" and s["situacao"] == "pendente" and s["codigo"] == LIVRE
        assert s["nome"] and s["trechos"][0]["trecho"] == TRECHO_B17
        assert s["trechos"][0]["id"] == "B17" and s["justificativa"]
        assert lista["pendentes"] == 1
        peticoes = pagina.get(f"/api/peticoes?rodada={RODADA}")["peticoes"]
        assert [p["sugestoes"] for p in peticoes] == [1]
        corpo = {"id": "S0001", "decisao": "aprovar", "observacao": "ok"}
        assert pagina.post("/api/sugestao", corpo)[0] == 200
        assert pagina.post("/api/sugestao", corpo)[0] == 200  # segundo clique: nada muda
        assert pagina.get("/api/sugestoes")["sugestoes"][0]["situacao"] == "aprovada"
        status, _ = pagina.post("/api/sugestao", {"id": "S0001", "decisao": "talvez"})
        assert status == 400
        pagina.post("/api/sugestao", {"id": "S0001", "decisao": "desfazer", "observacao": ""})
        assert pagina.get("/api/sugestoes")["sugestoes"][0]["situacao"] == "pendente"
        # O complemento regravado tem cópia antes de cada gravação.
        historico = amb.raiz / "saida" / "elementos" / ".historico"
        assert len(list(historico.glob("complemento_*.json"))) >= 1
    finally:
        pagina.fechar()


# 12 (correção do 037) -----------------------------------------------------


@pytest.mark.parametrize(
    ("codigo", "sugestao"),
    [("S0001", "Mesma função de requerer a citação no novo endereço."), ("", "S0001"),
     ("S0001", "S0001")],
)  # fmt: skip
def test_mesma_sugestao_aceita_o_id_no_codigo_ou_na_sugestao(
    amb: Ambiente, codigo: str, sugestao: str
) -> None:
    amb.rodar(["B17"])
    resposta = _resposta(acao="mesma_sugestao", codigo=codigo, sugestao=sugestao, ficha=None)
    amb.api.sugestoes.append(resposta)
    amb.rodar(["B18"])
    agrupado = _eventos(amb)[-1]
    assert (agrupado.id, agrupado.evento, agrupado.trecho) == (
        "S0001",
        "trecho_agrupado",
        TRECHO_B18,
    )


@pytest.mark.parametrize(
    ("codigo", "sugestao"),
    [("", "Texto sem id."), ("Texto sem id.", ""), ("S0001", "S0002"), ("C15", "")],
)
def test_mesma_sugestao_sem_id_ou_com_dois_ids_e_fora_do_formato(
    amb: Ambiente, codigo: str, sugestao: str
) -> None:
    amb.rodar(["B17"])
    resposta = _resposta(acao="mesma_sugestao", codigo=codigo, sugestao=sugestao, ficha=None)
    amb.api.sugestoes += [resposta, resposta]
    execucao = amb.rodar(["B18"])
    assert [e.trecho for e in _eventos(amb)] == [TRECHO_B17]
    assert execucao.sem_sugestao == [(TRECHO_B18, "resposta fora do formato duas vezes")]


# 13 (correção do 037) -----------------------------------------------------


def test_retomada_reavalia_respostas_gravadas_sem_chamar_a_api(
    amb: Ambiente, monkeypatch: pytest.MonkeyPatch
) -> None:
    amb.rodar(["B17"])
    resposta = _resposta(
        acao="mesma_sugestao", codigo="S0001", sugestao="Texto descritivo.", ficha=None
    )
    amb.api.sugestoes += [resposta, resposta]
    with monkeypatch.context() as m:  # a regra antiga recusava as duas respostas
        m.setattr(sugestao_elemento, "_aceita", lambda *a, **k: False)
        amb.rodar(["B18"])
    assert [e.trecho for e in _eventos(amb)] == [TRECHO_B17]
    gravadas = sorted(Path(c).stem for c in amb.pedidos("*B18*_sugerir_elemento_t*.json"))
    assert len(gravadas) == 2
    enviados = len(amb.api.enviados)
    perguntas: list[str] = []

    def responder(pergunta: str) -> str:
        perguntas.append(pergunta)
        return "n"

    argumentos = ["elementos", "--sugerir", "--rodada", RODADA]
    assert principal.executar(argumentos, amb.servicos, responder) == 0
    assert len(amb.api.enviados) == enviados and perguntas == []  # nenhum pedido novo
    agrupado = _eventos(amb)[-1]
    assert (agrupado.id, agrupado.evento, agrupado.trecho) == (
        "S0001",
        "trecho_agrupado",
        TRECHO_B18,
    )
    assert agrupado.pedido == gravadas[0]  # a primeira resposta gravada que vale
    assert len(_pedidos(amb)) == 3  # B17 e as duas tentativas da B18; nenhum pedido novo
    assert _sugerir(amb, "s") == 0  # de novo: nada a reavaliar nem a pedir
    assert len(_eventos(amb)) == 2
