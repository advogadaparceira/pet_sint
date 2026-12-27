"""Teste de aceite do brief 037: sugestão de elemento validada pelo responsável.

Tudo com cliente falso da API e pasta temporária; nenhum teste fala com a API.
"""

from __future__ import annotations

import datetime
import json
from pathlib import Path
from typing import Any

import pytest

from fabrica import __main__ as principal
from fabrica import atualizacao, elementos, revisao_trechos, sugestao_elemento
from fabrica.comum.formatos import CatalogoElementos, EventoSugestao, Pedido, Rodadas
from fabrica.conferencia import citacoes
from testes.test_api_claude import erro_rede
from testes.test_arquivos import rodada
from testes.test_base import (
    CLASSIFICACAO_PADRAO,
    FICHA_SUGERIDA,
    PETICAO_AR,
    RODADA,
    Ambiente,
    _parte,
    malformada,
    mensagem,
    texto,
    trechos_do_pedido,
)
from testes.test_interface import Pagina
from testes.test_redacao import aprovar

AR = "manifestacao_ar_negativo"
TRECHO_B17 = f"sem_codigo_{RODADA}_B17_6"
TRECHO_B18 = f"sem_codigo_{RODADA}_B18_6"
DATA = datetime.date(2026, 12, 24)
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
    assert f"### {LIVRE} — " not in elementos.fichas_em_markdown(
        mapa_ar, catalogo, {}, citacoes.normas(amb.arquivos)
    )
    banco = elementos.Banco(amb.arquivos)
    assert LIVRE not in banco.escolher(AR, "x", mapa_ar, amb.numeros)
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
    assert [e.id for e in banco.escolher(AR, "x", _mapa_ar(amb), amb.numeros)[LIVRE]] == [
        TRECHO_B17
    ]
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
        _mapa_ar(amb), catalogo, {}, citacoes.normas(amb.arquivos)
    )
    assert [
        e.id
        for e in elementos.Banco(amb.arquivos).escolher(AR, "x", _mapa_ar(amb), amb.numeros)["K30"]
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


# Brief 043 ----------------------------------------------------------------


def _cair(argumentos: dict[str, Any]) -> Any:
    raise erro_rede()


def _na_peticao(amb: Ambiente, caso: str) -> revisao_trechos.Bloco:
    """O trecho do novo endereço (sexta parte) na versão mais nova da petição."""
    banco = elementos.Banco(amb.arquivos)
    _, lista = atualizacao.blocos_atuais(amb.arquivos, RODADA, caso, banco)
    return next(b for b in lista if b.parte == 6)


def _agrupar(amb: Ambiente) -> None:
    amb.api.sugestoes.append(_resposta(acao="mesma_sugestao", sugestao="S0001", ficha=None))


# A14


def test_elemento_validado_vale_na_correcao_e_na_versao_correta(amb: Ambiente) -> None:
    amb.rodar(["B17"])
    _validar(amb, "S0001", "aprovar")
    revisao_trechos.salvar_decisao(
        amb.arquivos, RODADA, "B17", TRECHO_B17, "reprovo", "Falta o CEP.", "Rua [NOVO ENDEREÇO]."
    )
    revisao_trechos.aplicar(RODADA, amb.servicos)
    [correcao] = revisao_trechos.ler_correcoes(amb.arquivos)
    assert correcao.codigo == "K30"
    pedido = amb.pedido(f"{RODADA}_B17_{TRECHO_B17}_classificar_correcao_t1")
    assert (_parte(pedido, "estrutura") or "").startswith("### K30 — ")
    novo = _na_peticao(amb, "B17")
    assert (novo.codigo, novo.texto) == ("K30", "Rua [NOVO ENDEREÇO].")
    banco = elementos.Banco(amb.arquivos)
    assert [e.id for e in banco.escolher(AR, "x", _mapa_ar(amb), amb.numeros)["K30"]] == [
        novo.trecho
    ]
    assert f"(K30) <!-- trecho: {novo.trecho} -->" in _formulario(amb, "B17")
    marcada = atualizacao.versao_atual(amb.arquivos, RODADA, "B17").marcada
    assert "<!-- elemento: sem_codigo" in marcada  # decisão do 037: o marcador não muda
    enviados = len(amb.api.enviados)
    assert _sugerir(amb) == 0 and len(amb.api.enviados) == enviados  # nenhuma sugestão nova
    # Desfeita a sugestão, o trecho novo também volta a ficar sem elemento, e é dela.
    _validar(amb, "S0001", "desfazer")
    assert _na_peticao(amb, "B17").codigo == elementos.SEM_CODIGO
    assert "Trecho sem elemento do catálogo" in _formulario(amb, "B17")
    assert _sugerir(amb) == 0 and len(amb.api.enviados) == enviados
    _validar(amb, "S0001", "aprovar")
    assert _na_peticao(amb, "B17").codigo == "K30"


def test_regra_do_elemento_validado_acha_o_erro_nas_outras_peticoes(amb: Ambiente) -> None:
    amb.rodar(["B17"])
    _agrupar(amb)
    amb.rodar(["B18"])
    _validar(amb, "S0001", "aprovar")
    regra = {
        **CLASSIFICACAO_PADRAO,
        "tipo": "regra_do_programa",
        "alcance": "elemento",
        "padrao_proibido": r"NOVO ENDEREÇO DA PARTE",
    }
    amb.api.classificacoes.append(texto(regra))
    aprovar(amb, "K0001", regra["texto"])
    revisao_trechos.salvar_decisao(
        amb.arquivos, RODADA, "B17", TRECHO_B17, "reprovo", "Use outro campo.", ""
    )
    revisao_trechos.aplicar(RODADA, amb.servicos)
    assert revisao_trechos.a_refazer_abertas(amb.arquivos) == {
        (RODADA, "B17"): ["K0001"],
        (RODADA, "B18"): ["K0001"],
    }
    assert not elementos.Banco(amb.arquivos).historico(TRECHO_B18).oferecido(2)


# A19


def test_trecho_agrupado_em_sugestao_aprovada_e_ligado_na_hora(amb: Ambiente) -> None:
    amb.rodar(["B17"])
    _validar(amb, "S0001", "aprovar")
    _agrupar(amb)
    amb.rodar(["B18"])
    assert elementos.Banco(amb.arquivos).codigo_de(TRECHO_B18) == "K30"
    assert f"(K30) <!-- trecho: {TRECHO_B18} -->" in _formulario(amb, "B18")


@pytest.mark.parametrize("onde", ["_refazer_complemento", "_ligar"])
@pytest.mark.parametrize("decisao", ["aprovar", "recusar", "desfazer"])
def test_repetir_a_validacao_completa_o_que_ficou_pela_metade(
    amb: Ambiente, monkeypatch: pytest.MonkeyPatch, decisao: str, onde: str
) -> None:
    amb.rodar(["B17"])
    if decisao != "aprovar":
        _validar(amb, "S0001", "aprovar")

    def cai(*argumentos: Any, **opcoes: Any) -> None:
        raise RuntimeError("caiu")

    with monkeypatch.context() as m:
        m.setattr(sugestao_elemento, onde, cai)
        with pytest.raises(RuntimeError):
            _validar(amb, "S0001", decisao)
    _validar(amb, "S0001", decisao)
    codigo = "K30" if decisao == "aprovar" else elementos.SEM_CODIGO
    assert elementos.Banco(amb.arquivos).codigo_de(TRECHO_B17) == codigo
    novos = [e.codigo for e in sugestao_elemento.ler_complemento(amb.arquivos).elementos_novos]
    assert novos == (["K30"] if decisao == "aprovar" else [])
    assert ("(K30)" in _formulario(amb, "B17")) == (decisao == "aprovar")
    eventos = elementos.Banco(amb.arquivos).eventos()
    _validar(amb, "S0001", decisao)  # completa, a repetição não grava mais nada
    assert elementos.Banco(amb.arquivos).eventos() == eventos


def test_recusar_de_novo_nao_desliga_o_trecho_de_outra_sugestao(amb: Ambiente) -> None:
    amb.rodar(["B17"])
    _validar(amb, "S0001", "recusar")
    assert _sugerir(amb) == 0
    _validar(amb, "S0002", "aprovar")
    codigo = elementos.Banco(amb.arquivos).codigo_de(TRECHO_B17)
    assert codigo != elementos.SEM_CODIGO
    _validar(amb, "S0001", "recusar")
    assert elementos.Banco(amb.arquivos).codigo_de(TRECHO_B17) == codigo


# A20


def test_segundo_pedido_de_sugestao_sem_resposta_e_retomado(amb: Ambiente) -> None:
    amb.api.sugestoes += [malformada()] + [_cair] * 4
    execucao = amb.rodar(["B17"])
    assert execucao.parada == "pausa" and _eventos(amb) == []
    assert len(_pedidos(amb)) == 2
    assert _sugerir(amb) == 0
    assert [e.trecho for e in _eventos(amb)] == [TRECHO_B17]
    assert len(_pedidos(amb)) == 2  # o mesmo t2, sem versão nova


def test_pedido_de_sugestao_com_outros_trechos_nao_e_retomado(amb: Ambiente) -> None:
    amb.api.sugestoes += [_cair] * 4
    amb.rodar(["B17"])
    revisao_trechos.preparar(RODADA, amb.servicos)
    revisao_trechos.salvar_decisao(
        amb.arquivos, RODADA, "B17", TRECHO_B17, "reprovo", "", "Rua [NOVO ENDEREÇO]."
    )
    revisao_trechos.aplicar(RODADA, amb.servicos)
    assert _sugerir(amb) == 0
    assert [e.trecho for e in _eventos(amb)] == [_na_peticao(amb, "B17").trecho]


# A32


def test_cada_liberacao_tem_a_data_da_aprovacao_dela(amb: Ambiente) -> None:
    amb.rodar(["B17", "B18"])
    _validar(amb, "S0001", "aprovar")
    _validar(amb, "S0002", "aprovar")
    datas = {e.id: e.data for e in _eventos(amb) if e.evento == "aprovada"}
    complemento = sugestao_elemento.ler_complemento(amb.arquivos)
    assert {li.sugestao: li.data for li in complemento.liberacoes} == datas
    assert {n.sugestao: n.data for n in complemento.elementos_novos} == datas


# A27


def test_estimativa_da_sugestao_conta_o_segundo_pedido(amb: Ambiente) -> None:
    amb.api.sugestoes += [malformada(), malformada()]
    amb.rodar(["B17"])
    previstos: list[int] = []

    def confirmar(chamadas: int, custo: int) -> bool:
        previstos.append(chamadas)
        return True

    amb.api.sugestoes.append(malformada())
    enviados = len(amb.api.enviados)
    sugestao_elemento.sugerir_rodada(RODADA, amb.servicos, confirmar)
    assert len(amb.api.enviados) - enviados == previstos[0] == 2


# Brief 043, G8, item 3 -----------------------------------------------------


CONSOLIDAR = ["elementos", "--consolidar", "--versao", "8"]
DO_CATALOGO = ["--data", "2026-12-24", "--dono", "Responsável"]


def _usar_a_versao_8(amb: Ambiente) -> Ambiente:
    """O que o responsável faz depois de consolidar: troca as duas linhas do config."""
    caminho = amb.raiz / "config" / "config.toml"
    texto_ = caminho.read_text("utf-8")
    for antes, depois in (
        ("elementos/catalogo_v7.json", "elementos/catalogo_v8.json"),
        ("elementos/mapa_tipos.json", "elementos/mapa_tipos_v8.json"),
    ):
        assert texto_.count(antes) == 1
        texto_ = texto_.replace(antes, depois)
    caminho.write_text(texto_, "utf-8")
    return amb


def _catalogo_com(amb: Ambiente) -> None:
    """Aprovados: um elemento novo (B17) e a liberação de um existente (B18)."""
    amb.rodar(["B17"])
    _validar(amb, "S0001", "aprovar")
    amb.api.sugestoes.append(_liberar())
    amb.rodar(["B18"])
    _validar(amb, "S0002", "aprovar")


def test_consolidar_grava_catalogo_e_mapa_novos(
    amb: Ambiente, capsys: pytest.CaptureFixture[str]
) -> None:
    _catalogo_com(amb)
    pasta = amb.raiz / "dados" / "elementos"
    antes = {c.name: c.read_bytes() for c in pasta.iterdir()}
    somado, mapa = elementos.ler_catalogo_gravado(amb.arquivos), elementos.ler_mapa(amb.arquivos)
    enviados = len(amb.api.enviados)
    assert principal.executar([*CONSOLIDAR, *DO_CATALOGO], amb.servicos) == 0
    assert len(amb.api.enviados) == enviados
    saida = capsys.readouterr().out
    assert "catalogo_v8.json" in saida and "mapa_tipos_v8.json" in saida and "config.toml" in saida
    depois = {c.name: c.read_bytes() for c in pasta.iterdir()}
    assert set(depois) - set(antes) == {"catalogo_v8.json", "mapa_tipos_v8.json"}
    assert {n: depois[n] for n in antes} == antes
    novo = CatalogoElementos.model_validate_json(depois["catalogo_v8.json"])
    assert (novo.versao, novo.data, novo.dono) == ("8", DATA, "Responsável")
    codigos = [e.codigo for e in novo.elementos]
    velho = CatalogoElementos.model_validate_json(antes["catalogo_v7.json"])
    assert codigos == [*(e.codigo for e in velho.elementos), "K30"]
    # Com o complemento antigo ainda em disco, nada entra duas vezes.
    exemplos = elementos.Banco(amb.arquivos).exemplos()
    _usar_a_versao_8(amb)
    lido = elementos.ler_catalogo_gravado(amb.arquivos)
    assert lido == novo and lido.elementos == somado.elementos
    novo_mapa = elementos.ler_mapa(amb.arquivos)
    assert novo_mapa.versao_catalogo == "8" and novo_mapa.tipos == mapa.tipos
    codigos_ar = elementos.codigos_dos_blocos(_mapa_ar(amb))
    assert codigos_ar.count("K30") == 1 and codigos_ar.count(LIVRE) == 1
    # O exemplo gravado com a versão 7 continua valendo; o novo leva a versão em uso.
    banco = elementos.Banco(amb.arquivos)
    assert banco.exemplos() == exemplos and {e.versao_catalogo for e in exemplos} == {"7"}
    oferecidos = banco.escolher(AR, "x", _mapa_ar(amb), amb.numeros)
    assert [e.id for e in oferecidos["K30"]] == [TRECHO_B17]
    amb.rodar(["B19"])
    criados = [e for e in banco.exemplos() if e.caso == "B19"]
    assert criados and {e.versao_catalogo for e in criados} == {"8"}
    pedido = amb.pedido(f"{RODADA}_B19_v1_base_redacao_t1")
    assert "## Elementos do catálogo (versão 8)" in (_parte(pedido, "estrutura") or "")


def test_consolidar_recusa_versao_que_existe_e_rodada_aberta(
    amb: Ambiente, capsys: pytest.CaptureFixture[str]
) -> None:
    pasta = amb.raiz / "dados" / "elementos"
    antes = sorted(pasta.iterdir())
    for argumentos in (
        ["elementos", "--consolidar", "--versao", "7", *DO_CATALOGO],
        ["elementos", "--consolidar", "--versao", "x8", *DO_CATALOGO],
        CONSOLIDAR,
        [*CONSOLIDAR, "--data", "2026-12-24"],
        ["elementos", "--consolidar", *DO_CATALOGO],
    ):
        assert principal.executar(argumentos, amb.servicos) == 2
    capsys.readouterr()
    aberta = rodada("aberta")
    amb.arquivos.regravar_rodadas(Rodadas(rodadas=[aberta]))
    assert principal.executar([*CONSOLIDAR, *DO_CATALOGO], amb.servicos) == 2
    assert "rodada e01" in capsys.readouterr().err
    assert sorted(pasta.iterdir()) == antes
    amb.arquivos.regravar_rodadas(Rodadas(rodadas=[rodada("encerrada")]))
    assert principal.executar([*CONSOLIDAR, *DO_CATALOGO], amb.servicos) == 0
    assert principal.executar([*CONSOLIDAR, *DO_CATALOGO], amb.servicos) == 2  # não sobrescreve


def test_mapa_de_outra_versao_e_recusado(amb: Ambiente) -> None:
    caminho = amb.raiz / "dados" / "elementos" / "mapa_tipos.json"
    antes = caminho.read_text("utf-8")
    caminho.write_text(antes.replace('"versao_catalogo": "7"', '"versao_catalogo": "8"'), "utf-8")
    with pytest.raises(elementos.ErroCatalogo, match="versão"):
        elementos.ler_mapa(amb.arquivos)
