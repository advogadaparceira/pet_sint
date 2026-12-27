"""Teste de aceite do brief 038: variantes de elemento, com exemplos de cada uma na base.

Tudo com cliente falso da API e pasta temporária; nenhum teste fala com a API.
"""

from __future__ import annotations

import datetime
import json
import re
from pathlib import Path
from typing import Any

import pytest

from fabrica import __main__ as principal
from fabrica import atualizacao, elementos, revisao_trechos, variantes
from fabrica.comum.formatos import (
    AtualizacaoTrecho,
    Correcao,
    EventoExemplo,
    Pedido,
    ResultadoProgramaBase,
    VariantesDoCaso,
)
from testes.test_api_claude import erro_rede
from testes.test_base import (
    CLASSIFICACAO_PADRAO,
    PETICAO_OK,
    RODADA,
    Ambiente,
    _caso_do_pedido,
    _parte,
    _variante_pedida,
    com_variante,
    malformada,
    mensagem,
    resposta_conferencia,
    resposta_redacao,
    texto,
)
from testes.test_interface import Pagina
from testes.test_redacao import aprovar

INICIAL = "peticao_inicial_jec"
GERAIS = "C04-gerais"
ESPECIAIS = "C04-especiais"
C04_B01 = f"C04_{RODADA}_B01_3"


@pytest.fixture
def amb(tmp_path: Path) -> Ambiente:
    return Ambiente(tmp_path)


def _pedidas(amb: Ambiente, caso: str) -> dict[str, str]:
    lidas = amb.arquivos.ler_json(f"saida/base/{RODADA}/{caso}_variantes.json", VariantesDoCaso)
    return {v.codigo: v.variante for v in lidas.variantes_pedidas}


def _pedidos(amb: Ambiente, tarefa: str) -> list[Pedido]:
    return [amb.pedido(Path(c).stem) for c in amb.pedidos(f"*_{tarefa}_t*.json")]


def _eventos(amb: Ambiente) -> list[EventoExemplo]:
    return elementos.Banco(amb.arquivos).eventos()


def _cobertura(amb: Ambiente) -> dict[tuple[str, str, str], int]:
    return {
        (li.codigo, li.variante, li.tipo): li.quantas for li in variantes.cobertura(amb.arquivos)
    }


def _redacao_sem_variante() -> Any:
    """A petição do tipo inicial com a C04 sem variante (como as já feitas)."""
    dados = resposta_redacao(PETICAO_OK, variante=None)
    return lambda argumentos: mensagem(json.dumps(dados, ensure_ascii=False))


def _comando(amb: Ambiente, argumentos: list[str], resposta: str = "s") -> int:
    return principal.executar(argumentos, amb.servicos, lambda pergunta: resposta)


# 1 ------------------------------------------------------------------------


def test_variantes_aprovadas_validas(amb: Ambiente) -> None:
    lidas = variantes.ler_aprovadas(amb.arquivos)
    assert lidas.versao == "2026-12-09"
    assert lidas.origem == "aprovadas pelo responsável em 09/12/2026"
    assert [(v.codigo, v.id) for v in lidas.variantes] == [("C04", GERAIS), ("C04", ESPECIAIS)]
    ids = [v.id for v in lidas.variantes]
    assert len(ids) == len(set(ids))
    catalogo = {e.codigo for e in elementos.ler_catalogo_gravado(amb.arquivos).elementos}
    assert all(v.codigo in catalogo for v in lidas.variantes)
    assert lidas.variantes[1].nome == "Poderes gerais e especiais"
    assert "art. 105 do CPC" in lidas.variantes[1].descricao
    # O programa usa as do arquivo mais as aprovadas na página: hoje, só as do arquivo.
    assert [v.id for v in variantes.todas(amb.arquivos)["C04"]] == [GERAIS, ESPECIAIS]


# 2 ------------------------------------------------------------------------


def test_escolha_cobre_variante_sem_exemplo_primeiro(amb: Ambiente) -> None:
    amb.rodar(["B01"])
    assert _pedidas(amb, "B01") == {"C04": GERAIS}  # nenhuma tem exemplo: a primeira
    amb.rodar(["B02"])
    assert _pedidas(amb, "B02") == {"C04": ESPECIAIS}  # a que ainda não tem nenhuma
    # Cada tipo de peça conta à parte.
    amb.rodar(["B11"])
    assert _pedidas(amb, "B11") == {"C04": GERAIS}


# 3 ------------------------------------------------------------------------


def test_escolha_equilibra_quando_todas_tem_exemplo(amb: Ambiente) -> None:
    amb.rodar(["B01", "B02", "B03", "B04", "B05"])
    escolhidas = [_pedidas(amb, c)["C04"] for c in ("B01", "B02", "B03", "B04", "B05")]
    # Depois de cobrir as duas: a de menos petições; no empate, a primeira do arquivo.
    assert escolhidas == [GERAIS, ESPECIAIS, GERAIS, ESPECIAIS, GERAIS]


# 4 ------------------------------------------------------------------------


def test_pedido_de_redacao_traz_variante_pedida_e_fichas_com_variantes(amb: Ambiente) -> None:
    amb.rodar(["B01"])
    pedido = next(p for p in _pedidos(amb, "base_redacao") if p.peca == f"{RODADA}_B01")
    ficha = json.loads(_parte(pedido, "ficha") or "{}")
    assert ficha["id"] == "B01"
    assert ficha["variantes_pedidas"] == [
        {
            "codigo": "C04",
            "variante": GERAIS,
            "nome": "Poderes gerais do foro",
            "descricao": "Procuração só com os poderes gerais do foro, para conduzir o processo "
            "(CPC, art. 105, caput).",
        }
    ]
    estrutura = _parte(pedido, "estrutura") or ""
    assert GERAIS in estrutura and ESPECIAIS in estrutura
    assert "Quando a petição pede ou prevê acordo" in estrutura
    assert "| variante:" not in estrutura  # brief 043: a ordem é da instrução
    instrucao = (amb.raiz / "instrucoes" / "base_redacao.md").read_text("utf-8")
    assert _parte(pedido, "instrucoes") == instrucao
    assert (
        "Se o caso pedir uma variante de elemento, escreva a parte nessa variante e marque-a no "
        "marcador. Se o caso exigir outra variante, use a outra e explique em "
        "trocas_de_variante." in instrucao
    )
    conferencia = (amb.raiz / "instrucoes" / "base_conferencia.md").read_text("utf-8")
    assert "variante usada combina com o caso e com os pedidos" in conferencia
    # A parte aprovada entra no banco com a variante.
    exemplo = elementos.Banco(amb.arquivos).exemplo(C04_B01)
    assert exemplo is not None and exemplo.variante == GERAIS


# 5 ------------------------------------------------------------------------


def test_marcador_sem_variante_ou_inexistente_e_divergencia(amb: Ambiente) -> None:
    mapa = elementos.mapa_do_tipo(elementos.ler_mapa(amb.arquivos), INICIAL)
    catalogo = elementos.ler_catalogo_gravado(amb.arquivos)
    todas = {"C04": [GERAIS, ESPECIAIS]}

    def divergencias(peticao: str) -> list[str]:
        partes = elementos.ler_marcadores(peticao)
        return elementos.conferir_marcadores(partes, mapa, {}, catalogo, todas)

    com = com_variante(PETICAO_OK, GERAIS)
    assert divergencias(com) == []
    assert "elemento C04 sem variante" in divergencias(PETICAO_OK)
    errada = com_variante(PETICAO_OK, "C04-x")
    assert "variante C04-x não existe para C04" in divergencias(errada)
    sobra = com.replace("<!-- elemento: C11 -->", "<!-- elemento: C11 | variante: C11-a -->")
    assert "variante C11-a em elemento sem variantes" in divergencias(sobra)
    # A variante e a base juntas no marcador.
    [parte] = [
        p
        for p in elementos.ler_marcadores(
            f"<!-- elemento: C04 | variante: {GERAIS} | base: X -->\nT"
        )
    ]
    assert (parte.codigo, parte.variante, parte.base, parte.texto) == ("C04", GERAIS, "X", "T")
    # Na produção: a petição sem variante é reprovada pelo programa.
    amb.api.redacoes += [_redacao_sem_variante(), _redacao_sem_variante()]
    amb.rodar(["B01"])
    programa = amb.arquivos.ler_json(
        f"saida/base/{RODADA}/B01_v1_programa.json", ResultadoProgramaBase
    )
    assert any(d.extraido == "elemento C04 sem variante" for d in programa.divergencias)


# 6 ------------------------------------------------------------------------


def test_troca_de_variante_com_motivo_nao_reprova(amb: Ambiente) -> None:
    dados = resposta_redacao(PETICAO_OK, variante=ESPECIAIS)
    dados["trocas_de_variante"] = [
        {
            "codigo": "C04",
            "pedida": GERAIS,
            "usada": ESPECIAIS,
            "motivo": "O caso pede o levantamento de valores.",
        }
    ]
    amb.api.redacoes.append(texto(dados))
    execucao = amb.rodar(["B01"])
    assert execucao.desfechos["B01"].situacao == "aprovada"
    assert _pedidas(amb, "B01") == {"C04": GERAIS}
    programa = amb.arquivos.ler_json(
        f"saida/base/{RODADA}/B01_v1_programa.json", ResultadoProgramaBase
    )
    assert programa.divergencias == []
    exemplo = elementos.Banco(amb.arquivos).exemplo(C04_B01)
    assert exemplo is not None and exemplo.variante == ESPECIAIS
    assert _cobertura(amb)[("C04", ESPECIAIS, INICIAL)] == 1


# 7 ------------------------------------------------------------------------


def test_banco_so_oferece_exemplos_da_mesma_variante(amb: Ambiente) -> None:
    amb.rodar(["B01", "B02"])  # B01 com a geral, B02 com a especial
    amb.rodar(["B03"])  # pede a geral de novo
    assert _pedidas(amb, "B03") == {"C04": GERAIS}
    oferecidos = json.loads((amb.pasta() / "B03_v1_oferecidos.json").read_text("utf-8"))
    c04 = [i for i in oferecidos["exemplos"] if i.startswith("C04_")]
    assert c04 == [C04_B01]
    banco = elementos.Banco(amb.arquivos)
    mapa = elementos.mapa_do_tipo(elementos.ler_mapa(amb.arquivos), INICIAL)
    escolhidos = banco.escolher(INICIAL, "x", mapa, amb.numeros, {"C04": ESPECIAIS})
    assert [e.id for e in escolhidos["C04"]] == [f"C04_{RODADA}_B02_3"]


# 8 ------------------------------------------------------------------------


def test_tabela_de_cobertura_aponta_falta_de_exemplo(amb: Ambiente) -> None:
    execucao = amb.rodar(["B01"])
    cobertura = _cobertura(amb)
    assert cobertura[("C04", GERAIS, INICIAL)] == 1
    assert cobertura[("C04", ESPECIAIS, INICIAL)] == 0
    assert cobertura[("C04", GERAIS, "embargos_declaracao")] == 0
    relatorio = Path(amb.raiz / (execucao.relatorio or "")).read_text("utf-8")
    assert "## Cobertura das variantes" in relatorio
    assert "| C04 | Poderes gerais do foro | peticao_inicial_jec | 1 |" in relatorio
    assert (
        "| C04 | Poderes gerais e especiais | peticao_inicial_jec | 0 — falta exemplo |"
        in relatorio
    )
    pagina = Pagina(amb)
    try:
        linhas = pagina.get("/api/variantes")["cobertura"]
        especial = next(li for li in linhas if (li["variante"], li["tipo"]) == (ESPECIAIS, INICIAL))
        assert especial["quantas"] == 0 and especial["falta"] is True
        assert "Cobertura das variantes" in pagina.get("/")
        assert "falta exemplo" in pagina.get("/")
    finally:
        pagina.fechar()


# 9 ------------------------------------------------------------------------


def test_cobrir_variantes_monta_casos_e_pede_confirmacao(amb: Ambiente) -> None:
    amb.rodar(["B01"])  # a geral do tipo inicial; a especial e os outros tipos sem exemplo
    enviados = len(amb.api.enviados)
    argumentos = ["base", "--rodada", RODADA, "--cobrir-variantes"]
    assert _comando(amb, argumentos, "n") == 1  # sem confirmação, nada é pedido
    assert len(amb.api.enviados) == enviados
    assert not (amb.pasta() / "casos_cobertura.json").exists()
    assert _comando(amb, argumentos, "s") == 0
    casos = json.loads((amb.pasta() / "casos_cobertura.json").read_text("utf-8"))["casos"]
    assert [(c["caso"]["id"], c["variante"]) for c in casos] == [("B01-C04-especiais", ESPECIAIS)]
    assert casos[0]["caso"]["tipo"] == INICIAL
    assert _pedidas(amb, "B01-C04-especiais") == {"C04": ESPECIAIS}
    desfecho = json.loads((amb.pasta() / "B01-C04-especiais_desfecho.json").read_text("utf-8"))
    assert desfecho["situacao"] == "aprovada"
    assert (amb.pasta() / "aprovadas" / "B01-C04-especiais.md").exists()
    assert _cobertura(amb)[("C04", ESPECIAIS, INICIAL)] == 1
    # O arquivo dos casos do responsável não muda.
    original = (amb.raiz / "dados" / "base" / "casos_base.json").read_text("utf-8")
    assert "B01-C04" not in original
    # De novo: nada a cobrir com caso aprovado do tipo, nada pedido.
    enviados = len(amb.api.enviados)
    assert _comando(amb, argumentos, "s") == 0
    assert len(amb.api.enviados) == enviados


# 10 -----------------------------------------------------------------------


def test_classificar_variantes_das_peticoes_feitas(
    amb: Ambiente, monkeypatch: pytest.MonkeyPatch
) -> None:
    with monkeypatch.context() as m:  # como antes do brief: nenhum elemento com variantes
        m.setattr(variantes, "todas", lambda arquivos: {})
        amb.api.redacoes.append(_redacao_sem_variante())
        amb.rodar(["B01"])
    marcada = (amb.pasta() / "aprovadas" / "B01_marcada.md").read_text("utf-8")
    assert "<!-- elemento: C04 -->" in marcada
    assert _cobertura(amb)[("C04", GERAIS, INICIAL)] == 0
    argumentos = ["elementos", "--classificar-variantes", "--rodada", RODADA]
    enviados = len(amb.api.enviados)
    assert _comando(amb, argumentos, "n") == 1
    assert len(amb.api.enviados) == enviados
    amb.api.variantes.append(texto({"variante": ESPECIAIS, "justificativa": "Tem poderes."}))
    assert _comando(amb, argumentos, "s") == 0
    [pedido] = _pedidos(amb, "classificar_variante")
    assert pedido.formato == "RespostaClassificacaoVariante"
    assert pedido.esforco == "low" and pedido.teto_saida == 2000
    instrucao = (amb.raiz / "instrucoes" / "classificar_variante.md").read_text("utf-8")
    assert instrucao.startswith("# Classificação de variante de elemento")
    assert _parte(pedido, "instrucoes") == instrucao
    assert GERAIS in (_parte(pedido, "estrutura") or "")
    assert "Por seu advogado" in (_parte(pedido, "conteudo") or "")
    [evento] = [e for e in _eventos(amb) if e.evento == "variante_atribuida"]
    assert (evento.exemplo, evento.item) == (C04_B01, ESPECIAIS)
    # A petição gravada não é reescrita; a cobertura passa a contar a variante.
    assert (amb.pasta() / "aprovadas" / "B01_marcada.md").read_text("utf-8") == marcada
    assert _cobertura(amb)[("C04", ESPECIAIS, INICIAL)] == 1
    # De novo: nada a classificar, nada pedido.
    enviados = len(amb.api.enviados)
    assert _comando(amb, argumentos, "s") == 0
    assert len(amb.api.enviados) == enviados


def test_classificacao_com_variante_inexistente_fica_sem_variante(
    amb: Ambiente, monkeypatch: pytest.MonkeyPatch
) -> None:
    with monkeypatch.context() as m:
        m.setattr(variantes, "todas", lambda arquivos: {})
        amb.api.redacoes.append(_redacao_sem_variante())
        amb.rodar(["B01"])
    errada = texto({"variante": "C04-outra", "justificativa": "?"})
    amb.api.variantes += [errada, errada]
    argumentos = ["elementos", "--classificar-variantes", "--rodada", RODADA]
    assert _comando(amb, argumentos, "s") == 0
    assert len(_pedidos(amb, "classificar_variante")) == 2  # um pedido igual
    assert not [e for e in _eventos(amb) if e.evento == "variante_atribuida"]
    pagina = Pagina(amb)
    try:
        trechos = pagina.get(f"/api/peticao?rodada={RODADA}&id=B01")["trechos"]
        c04 = next(t for t in trechos if t["trecho"] == C04_B01)
        assert c04["variante"] is None and [v["id"] for v in c04["variantes"]] == [
            GERAIS,
            ESPECIAIS,
        ]
    finally:
        pagina.fechar()


# 11 -----------------------------------------------------------------------


def test_trocar_variante_na_pagina(amb: Ambiente) -> None:
    amb.rodar(["B01"])
    formulario = amb.raiz / "peticoes_para_aprovar" / RODADA / "B01_revisao.md"
    antes = formulario.read_text("utf-8")
    pagina = Pagina(amb)
    try:
        html = pagina.get("/")
        assert "Trocar variante" in html and "Variante: " in html
        trechos = pagina.get(f"/api/peticao?rodada={RODADA}&id=B01")["trechos"]
        c04 = next(t for t in trechos if t["trecho"] == C04_B01)
        assert (c04["variante"], c04["variante_nome"]) == (GERAIS, "Poderes gerais do foro")
        corpo = {"rodada": RODADA, "id": "B01", "trecho": C04_B01, "variante": ESPECIAIS}
        status, _ = pagina.post("/api/variante", corpo)
        assert status == 200
        trechos = pagina.get(f"/api/peticao?rodada={RODADA}&id=B01")["trechos"]
        c04 = next(t for t in trechos if t["trecho"] == C04_B01)
        assert c04["variante"] == ESPECIAIS
        status, _ = pagina.post("/api/variante", {**corpo, "variante": "C04-x"})
        assert status == 400
        c11 = next(t for t in trechos if t["codigo"] == "C11")
        status, _ = pagina.post("/api/variante", {**corpo, "trecho": c11["trecho"]})
        assert status == 400  # o elemento não tem variantes
        # O painel do mesmo trecho mostra a variante de cada um.
        parecidos = pagina.get(f"/api/parecidos?trecho={C04_B01}")
        assert parecidos["variantes"] == [
            {"id": GERAIS, "nome": "Poderes gerais do foro"},
            {"id": ESPECIAIS, "nome": "Poderes gerais e especiais"},
        ]
        assert parecidos["trechos"][0]["variante"] == ESPECIAIS
    finally:
        pagina.fechar()
    [evento] = [e for e in _eventos(amb) if e.evento == "variante_corrigida_pelo_responsavel"]
    assert (evento.exemplo, evento.item) == (C04_B01, ESPECIAIS)
    assert formulario.read_text("utf-8") == antes  # o formulário do responsável não muda
    assert _cobertura(amb)[("C04", ESPECIAIS, INICIAL)] == 1


# 12 -----------------------------------------------------------------------


def _proposta(codigo: str = "C11", n: int = 2) -> Any:
    palavras = ["simples", "detalhados", "cronologicos", "tecnicos"]
    return texto(
        {
            "variantes": [
                {
                    "id": f"{codigo}-{palavras[i]}",
                    "nome": f"Fatos {palavras[i]}",
                    "descricao": f"Fatos narrados de modo {palavras[i]}.",
                    "quando_usar": f"Quando o caso pede fatos {palavras[i]}.",
                }
                for i in range(n)
            ]
        }
    )


def test_pedido_e_validacao_de_variantes_novas(amb: Ambiente) -> None:
    amb.rodar(["B01"])
    c11 = f"C11_{RODADA}_B01_4"
    pagina = Pagina(amb)
    try:
        html = pagina.get("/")
        for texto_ in (
            "Este elemento tem tipos diferentes",
            "Quais tipos?",
            "Pedir proposta de variantes",
            "Variantes a validar",
            "Aprovar variantes",
            "Recusar",
        ):
            assert texto_ in html
        corpo = {"rodada": RODADA, "id": "B01", "trecho": c11, "tipos": "Simples ou detalhados."}
        status, resposta = pagina.post("/api/variantes/pedir", corpo)
        assert status == 200 and resposta["id"] == "V0001"
        assert pagina.post("/api/variantes/pedir", corpo)[1]["id"] == "V0001"  # nada repete
    finally:
        pagina.fechar()
    argumentos = ["elementos", "--propor-variantes"]
    enviados = len(amb.api.enviados)
    assert _comando(amb, argumentos, "n") == 1
    assert len(amb.api.enviados) == enviados
    amb.api.propostas += [_proposta(n=1), _proposta()]  # a primeira, com uma só: fora do formato
    assert _comando(amb, argumentos, "s") == 0
    pedidos = _pedidos(amb, "propor_variantes")
    assert len(pedidos) == 2 and pedidos[0].formato == "RespostaPropostaVariantes"
    assert pedidos[0].esforco == "medium" and pedidos[0].teto_saida == 6000
    instrucao = (amb.raiz / "instrucoes" / "propor_variantes.md").read_text("utf-8")
    assert instrucao.startswith("# Proposta de variantes de elemento")
    assert _parte(pedidos[0], "instrucoes") == instrucao
    assert "### C11 — " in (_parte(pedidos[0], "estrutura") or "")
    conteudo = _parte(pedidos[0], "conteudo") or ""
    assert "Simples ou detalhados." in conteudo and "inscrição de R$ 1.380,00" in conteudo
    [proposta] = variantes.estados(amb.arquivos).values()
    assert proposta.situacao == "pendente"
    assert [v.id for v in proposta.variantes] == ["C11-simples", "C11-detalhados"]
    assert "C11" not in variantes.todas(amb.arquivos)  # nada vale antes da validação
    pagina = Pagina(amb)
    try:
        lista = pagina.get("/api/variantes")
        assert lista["pendentes"] == 1 and lista["propostas"][0]["id"] == "V0001"
        corpo = {"id": "V0001", "decisao": "aprovar", "observacao": "Bom."}
        assert pagina.post("/api/variantes/validar", corpo)[0] == 200
        assert pagina.post("/api/variantes/validar", corpo)[0] == 200  # segundo clique: nada
        assert pagina.get("/api/variantes")["propostas"][0]["situacao"] == "aprovada"
        status, _ = pagina.post("/api/variantes/validar", {**corpo, "decisao": "talvez"})
        assert status == 400
    finally:
        pagina.fechar()
    assert [v.id for v in variantes.todas(amb.arquivos)["C11"]] == ["C11-simples", "C11-detalhados"]
    assert _cobertura(amb)[("C11", "C11-simples", INICIAL)] == 0
    # A partir daqui, as partes do C11 entram na classificação.
    amb.api.variantes.append(texto({"variante": "C11-detalhados", "justificativa": "Detalha."}))
    classificar = ["elementos", "--classificar-variantes", "--rodada", RODADA]
    assert _comando(amb, classificar, "s") == 0
    assert _cobertura(amb)[("C11", "C11-detalhados", INICIAL)] == 1
    # Uma proposta de novo para o mesmo pedido não é feita.
    enviados = len(amb.api.enviados)
    assert _comando(amb, argumentos, "s") == 0
    assert len(amb.api.enviados) == enviados


# 13 -----------------------------------------------------------------------


def _decidir(amb: Ambiente, caso: str, numero: int, motivo: str) -> None:
    caminho = amb.raiz / "peticoes_para_aprovar" / RODADA / f"{caso}_revisao.md"
    saida: list[str] = []
    atual = 0
    for linha in caminho.read_text("utf-8").split("\n"):
        achado = re.match(r"^### Trecho (\d+) de", linha)
        if achado:
            atual = int(achado.group(1))
        if atual == numero and linha.startswith("Decisão:"):
            linha = "Decisão: reprovo"
        elif atual == numero and linha.startswith("Motivo:"):
            linha = f"Motivo: {motivo}"
        saida.append(linha)
    caminho.write_text("\n".join(saida), "utf-8")


@pytest.mark.parametrize(
    ("alcance", "olhados"), [("variante", ["B03"]), ("elemento", ["B02", "B03"])]
)
def test_correcao_de_alcance_variante_so_atualiza_a_mesma_variante(
    amb: Ambiente, alcance: str, olhados: list[str]
) -> None:
    amb.rodar(["B01", "B02", "B03"])  # C04: geral, especial, geral
    amb.api.classificacoes.append(
        texto(
            {
                "tipo": "orientacao_ao_redator",
                "alcance": alcance,
                "texto": "Na procuração só de poderes gerais, diga que é para o foro em geral.",
                "padrao_proibido": "",
                "formula_obrigatoria": "",
                "justificativa": "só desta variante" if alcance == "variante" else "do elemento",
            }
        )
    )
    _decidir(amb, "B01", 3, "Faltou dizer que a procuração é para o foro em geral.")
    argumentos = ["revisao", "--aplicar", "--rodada", RODADA]
    assert _comando(amb, argumentos, "s") == 0
    [correcao] = revisao_trechos.ler_correcoes(amb.arquivos)
    assert correcao.classificada.alcance == alcance and correcao.variante == GERAIS
    [classificacao] = _pedidos(amb, "classificar_correcao")
    assert GERAIS in (_parte(classificacao, "estrutura") or "")
    linhas = amb.arquivos.ler_linhas("saida/correcoes/atualizacoes.jsonl", AtualizacaoTrecho)
    assert sorted(a.caso for a in linhas) == olhados
    assert all(a.trecho.startswith("C04_") for a in linhas)


# Brief 041 ----------------------------------------------------------------


# A4


def test_trocar_voltar_e_trocar_de_novo_vale(amb: Ambiente) -> None:
    amb.rodar(["B01"])
    for variante in (ESPECIAIS, GERAIS, ESPECIAIS):
        variantes.trocar(RODADA, "B01", C04_B01, variante, amb.servicos)
        assert elementos.Banco(amb.arquivos).variante_de(C04_B01) == variante
    eventos = _eventos(amb)
    variantes.trocar(RODADA, "B01", C04_B01, ESPECIAIS, amb.servicos)
    assert _eventos(amb) == eventos


def test_troca_do_mesmo_trecho_por_duas_peticoes(amb: Ambiente) -> None:
    amb.rodar(["B01", "B03"])  # o trecho é um só no banco: vale a última troca
    trocas = (("B03", ESPECIAIS), ("B01", GERAIS), ("B03", ESPECIAIS))
    for caso, variante in trocas:
        variantes.trocar(RODADA, caso, C04_B01, variante, amb.servicos)
        assert elementos.Banco(amb.arquivos).variante_de(C04_B01) == variante


def test_troca_que_nao_foi_gravada_e_erro(amb: Ambiente, monkeypatch: pytest.MonkeyPatch) -> None:
    amb.rodar(["B01"])
    monkeypatch.setattr(elementos.Banco, "registrar", lambda self, evento: False)
    pagina = Pagina(amb)
    try:
        corpo = {"rodada": RODADA, "id": "B01", "trecho": C04_B01, "variante": ESPECIAIS}
        status, resposta = pagina.post("/api/variante", corpo)
        assert status == 400 and "não foi gravada" in resposta["erro"]
    finally:
        pagina.fechar()


# A9


def test_segundo_pedido_de_tipos_com_outro_texto_e_recusado(amb: Ambiente) -> None:
    amb.rodar(["B01"])
    pagina = Pagina(amb)
    corpo = {"rodada": RODADA, "id": "B01", "trecho": f"C11_{RODADA}_B01_4"}
    try:
        status, primeiro = pagina.post("/api/variantes/pedir", {**corpo, "tipos": "com data"})
        assert status == 200 and primeiro["id"] == "V0001"
        status, recusa = pagina.post("/api/variantes/pedir", {**corpo, "tipos": "sem data"})
        assert status == 400
        assert "V0001" in recusa["erro"] and "com data" in recusa["erro"]
        # O mesmo texto, ou nenhum, devolve o pedido aberto.
        for tipos in (" com data ", ""):
            status, igual = pagina.post("/api/variantes/pedir", {**corpo, "tipos": tipos})
            assert status == 200 and igual["id"] == "V0001"
        assert len(variantes.ler_eventos(amb.arquivos)) == 1
    finally:
        pagina.fechar()


# Brief 043 ----------------------------------------------------------------

CLASSIFICAR = ["elementos", "--classificar-variantes", "--rodada", RODADA]
PROPOR = ["elementos", "--propor-variantes"]


def _cair(argumentos: dict[str, Any]) -> Any:
    raise erro_rede()


def _correcao_de_variante(amb: Ambiente, variante: str, **classificada: str) -> None:
    """Uma correção de alcance `variante` da C04, gravada como a classificação gravaria."""
    amb.arquivos.acrescentar_linha(
        revisao_trechos.CORRECOES,
        Correcao.model_validate(
            {
                "id": "K0001",
                "data": datetime.date(2026, 12, 3),
                "rodada": RODADA,
                "trecho": C04_B01,
                "caso": "B01",
                "tipo_peca": INICIAL,
                "codigo": "C04",
                "motivo": "m",
                "classificada": {**CLASSIFICACAO_PADRAO, "alcance": "variante", **classificada},
                "rebaixada": "",
                "variante": variante,
            }
        ),
    )
    aprovar(amb, "K0001", classificada.get("texto", CLASSIFICACAO_PADRAO["texto"]))


# A15


def _responder_ao_revisor(argumentos: dict[str, Any]) -> Any:
    """A conferência que passa, com a pergunta K0001 respondida só se foi pedida."""
    dados = resposta_conferencia(_caso_do_pedido(argumentos))
    if "correcao_K0001" in json.dumps(argumentos, ensure_ascii=False):
        dados["itens"].append({"item": "correcao_K0001", "resposta": "passa", "trecho": "t"})
    return mensagem(json.dumps(dados, ensure_ascii=False))


@pytest.mark.parametrize(
    ("tipo", "pedido", "marca"),
    [
        ("pergunta_ao_conferente", "base_conferencia", "- correcao_K0001: Só da especial."),
        ("orientacao_ao_redator", "base_redacao", "- K0001: Só da especial."),
    ],
)
def test_pergunta_e_orientacao_so_para_a_peticao_com_a_variante(
    amb: Ambiente, tipo: str, pedido: str, marca: str
) -> None:
    amb.rodar(["B01"])
    _correcao_de_variante(amb, ESPECIAIS, tipo=tipo, texto="Só da especial.")
    amb.api.conferencias += [_responder_ao_revisor] * 2
    amb.rodar(["B02", "B03"])
    assert _pedidas(amb, "B02") == {"C04": ESPECIAIS} and _pedidas(amb, "B03") == {"C04": GERAIS}
    com, sem = (
        _parte(amb.pedido(f"{RODADA}_{caso}_v1_{pedido}_t1"), "estrutura") or ""
        for caso in ("B02", "B03")
    )
    assert marca in com and marca not in sem
    assert amb.desfecho("B02").situacao == amb.desfecho("B03").situacao == "aprovada"


def test_regra_de_variante_usa_a_variante_que_vale_no_banco(amb: Ambiente) -> None:
    amb.rodar(["B01"])  # o marcador diz geral; o responsável troca para a especial
    variantes.trocar(RODADA, "B01", C04_B01, ESPECIAIS, amb.servicos)
    _correcao_de_variante(
        amb, ESPECIAIS, tipo="regra_do_programa", padrao_proibido="Por seu advogado"
    )
    revisao_trechos.aplicar(RODADA, amb.servicos)
    assert revisao_trechos.a_refazer_abertas(amb.arquivos) == {(RODADA, "B01"): ["K0001"]}


@pytest.mark.parametrize(
    ("alcance", "tipo"),
    [("variante", "regra_do_programa"), ("elemento", "orientacao_ao_redator")],
)
def test_regra_de_variante_so_e_comparada_com_aprovados_dela(
    amb: Ambiente, alcance: str, tipo: str
) -> None:
    amb.rodar(["B01", "B02"])  # geral e especial, com o mesmo texto
    [especial] = [e.id for e in elementos.Banco(amb.arquivos).exemplos() if e.variante == ESPECIAIS]
    for caso, trecho, decisao in (("B01", C04_B01, "aprovo"), ("B02", especial, "reprovo")):
        motivo = "Diga os poderes." if decisao == "reprovo" else ""
        revisao_trechos.salvar_decisao(amb.arquivos, RODADA, caso, trecho, decisao, motivo, "")
    regra = {
        **CLASSIFICACAO_PADRAO,
        "tipo": "regra_do_programa",
        "alcance": alcance,
        "padrao_proibido": "Por seu advogado",
    }
    amb.api.classificacoes.append(texto(regra))
    revisao_trechos.aplicar(RODADA, amb.servicos)
    [correcao] = revisao_trechos.ler_correcoes(amb.arquivos)
    assert correcao.classificada.tipo == tipo


# A20


def _sem_variante_na_b01(amb: Ambiente, monkeypatch: pytest.MonkeyPatch) -> None:
    with monkeypatch.context() as m:
        m.setattr(variantes, "todas", lambda arquivos: {})
        amb.api.redacoes.append(_redacao_sem_variante())
        amb.rodar(["B01"])


def test_segundo_pedido_de_classificacao_sem_resposta_e_retomado(
    amb: Ambiente, monkeypatch: pytest.MonkeyPatch
) -> None:
    _sem_variante_na_b01(amb, monkeypatch)
    errada = texto({"variante": "C04-outra", "justificativa": "?"})
    amb.api.variantes += [errada] + [_cair] * 4
    assert _comando(amb, CLASSIFICAR) == 1
    assert len(_pedidos(amb, "classificar_variante")) == 2
    assert _comando(amb, CLASSIFICAR) == 0
    assert len(_pedidos(amb, "classificar_variante")) == 2  # o mesmo t2
    assert _cobertura(amb)[("C04", GERAIS, INICIAL)] == 1


def test_segundo_pedido_de_proposta_sem_resposta_e_retomado(amb: Ambiente) -> None:
    amb.rodar(["B01"])
    variantes.pedir("C11", "", RODADA, "B01", f"C11_{RODADA}_B01_4", amb.servicos)
    amb.api.propostas += [_proposta(n=1)] + [_cair] * 4
    assert _comando(amb, PROPOR) == 1
    assert _comando(amb, PROPOR) == 0
    assert len(_pedidos(amb, "propor_variantes")) == 2
    assert variantes.estados(amb.arquivos)["V0001"].situacao == "pendente"


def test_variante_que_deixou_de_existir_volta_a_sem_variante(amb: Ambiente) -> None:
    amb.rodar(["B01"])
    c11 = f"C11_{RODADA}_B01_4"
    variantes.pedir("C11", "", RODADA, "B01", c11, amb.servicos)
    amb.api.propostas.append(_proposta())
    assert _comando(amb, PROPOR) == 0
    variantes.validar("V0001", "aprovar", "", amb.servicos)
    amb.api.variantes.append(texto({"variante": "C11-simples", "justificativa": "."}))
    assert _comando(amb, CLASSIFICAR) == 0
    variantes.validar("V0001", "recusar", "", amb.servicos)
    _, lista = atualizacao.blocos_atuais(amb.arquivos, RODADA, "B01", elementos.Banco(amb.arquivos))
    assert next(b.variante for b in lista if b.trecho == c11) is None
    pagina = Pagina(amb)
    try:
        trechos = pagina.get(f"/api/peticao?rodada={RODADA}&id=B01")["trechos"]
        assert next(t["variante"] for t in trechos if t["trecho"] == c11) is None
    finally:
        pagina.fechar()
    variantes.pedir("C11", "", RODADA, "B01", c11, amb.servicos)
    assert _comando(amb, PROPOR) == 0  # C11-um e C11-dois
    variantes.validar("V0002", "aprovar", "", amb.servicos)
    assert _comando(amb, CLASSIFICAR) == 0
    assert elementos.Banco(amb.arquivos).variante_de(c11) == "C11-um"
    assert len(_pedidos(amb, "classificar_variante")) == 2  # cada lista, um pedido


# A17


def _corrigida(argumentos: dict[str, Any]) -> Any:
    certa = PETICAO_OK.replace("Lei 9.099/1995", "lei dos juizados")
    dados = resposta_redacao(certa, variante=_variante_pedida(argumentos))
    return mensagem(json.dumps(dados, ensure_ascii=False))


def test_refazer_inclui_a_peticao_de_cobertura(amb: Ambiente) -> None:
    amb.rodar(["B01"])
    assert _comando(amb, ["base", "--rodada", RODADA, "--cobrir-variantes"]) == 0
    regra = {
        **CLASSIFICACAO_PADRAO,
        "tipo": "regra_do_programa",
        "alcance": "todas",
        "padrao_proibido": r"Lei 9\.099",
    }
    amb.api.classificacoes.append(texto(regra))
    aprovar(amb, "K0001", regra["texto"])
    trecho = f"C11_{RODADA}_B01_4"
    revisao_trechos.salvar_decisao(
        amb.arquivos, RODADA, "B01", trecho, "reprovo", "Não cite a lei.", ""
    )
    revisao_trechos.aplicar(RODADA, amb.servicos)
    cobertura = "B01-C04-especiais"
    assert set(revisao_trechos.a_refazer_abertas(amb.arquivos)) == {
        (RODADA, "B01"),
        (RODADA, cobertura),
    }
    amb.api.redacoes += [_corrigida, _corrigida]
    assert _comando(amb, ["base", "--rodada", "b02", "--refazer"]) == 0
    assert revisao_trechos.a_refazer_abertas(amb.arquivos) == {}
    lidas = amb.arquivos.ler_json(f"saida/base/b02/{cobertura}_variantes.json", VariantesDoCaso)
    assert [v.variante for v in lidas.variantes_pedidas] == [ESPECIAIS]


# A23


def test_numeros_das_variantes_vem_do_config(tmp_path: Path) -> None:
    amb = Ambiente(tmp_path, trechos_na_proposta=1, minimo_na_proposta=1)
    amb.rodar(["B01", "B03"])
    trecho = f"C11_{RODADA}_B01_4"
    revisao_trechos.salvar_decisao(
        amb.arquivos, RODADA, "B01", trecho, "reprovo", "", "Texto novo."
    )
    revisao_trechos.aplicar(RODADA, amb.servicos)
    variantes.pedir("C11", "", RODADA, "B01", trecho, amb.servicos)
    amb.api.propostas.append(_proposta(n=1))
    assert _comando(amb, PROPOR) == 0
    [pedido] = _pedidos(amb, "propor_variantes")  # uma variante só já serve
    assert (_parte(pedido, "conteudo") or "").count("### C11_") == 1


# A27


def test_estimativas_das_variantes_contam_o_segundo_pedido(
    amb: Ambiente, monkeypatch: pytest.MonkeyPatch
) -> None:
    _sem_variante_na_b01(amb, monkeypatch)
    previstos: list[int] = []

    def confirmar(chamadas: int, custo: int) -> bool:
        previstos.append(chamadas)
        return True

    amb.api.variantes.append(malformada())
    enviados = len(amb.api.enviados)
    variantes.classificar_rodada(RODADA, amb.servicos, confirmar)
    assert len(amb.api.enviados) - enviados == previstos[0] == 2
    variantes.pedir("C11", "", RODADA, "B01", f"C11_{RODADA}_B01_4", amb.servicos)
    amb.api.propostas.append(malformada())
    enviados = len(amb.api.enviados)
    variantes.propor_pendentes(amb.servicos, confirmar)
    assert len(amb.api.enviados) - enviados == previstos[1] == 2


# Brief 043, parte e: `nenhuma_destas` -----------------------------------------------


NENHUMA = {"variante": "nenhuma_destas", "justificativa": "Não diz que poderes tem."}


def _cartao(amb: Ambiente) -> dict[str, Any]:
    pagina = Pagina(amb)
    try:
        trechos = pagina.get(f"/api/peticao?rodada={RODADA}&id=B01")["trechos"]
        [cartao] = [t for t in trechos if t["trecho"] == C04_B01]
        assert "t.sem_variante_porque" in pagina.get("/")
        return dict(cartao)
    finally:
        pagina.fechar()


def test_nenhuma_destas_e_resposta_valida(
    amb: Ambiente, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _sem_variante_na_b01(amb, monkeypatch)
    amb.api.variantes.append(texto(NENHUMA))
    assert _comando(amb, CLASSIFICAR) == 0
    assert "1 sem variante" in capsys.readouterr().out
    assert len(_pedidos(amb, "classificar_variante")) == 1
    [evento] = [e for e in _eventos(amb) if e.evento == "nenhuma_variante"]
    assert (evento.exemplo, evento.motivo) == (C04_B01, NENHUMA["justificativa"])
    assert evento.item == f"{ESPECIAIS}, {GERAIS}"
    assert elementos.Banco(amb.arquivos).variante_de(C04_B01) is None
    assert _cobertura(amb)[("C04", GERAIS, INICIAL)] == 0
    assert not any("nenhuma" in v for _, v, _ in _cobertura(amb))
    cartao = _cartao(amb)
    assert cartao["variante"] is None
    assert cartao["sem_variante_porque"] == NENHUMA["justificativa"]
    instrucao = (amb.raiz / "instrucoes" / "classificar_variante.md").read_text("utf-8")
    assert "nenhuma_destas" in instrucao


def test_nenhuma_destas_so_volta_com_variante_nova(
    amb: Ambiente, monkeypatch: pytest.MonkeyPatch
) -> None:
    _sem_variante_na_b01(amb, monkeypatch)
    amb.api.variantes.append(texto(NENHUMA))
    assert _comando(amb, CLASSIFICAR) == 0
    enviados = len(amb.api.enviados)
    assert _comando(amb, CLASSIFICAR) == 0
    assert len(amb.api.enviados) == enviados
    variantes.pedir("C04", "", RODADA, "B01", C04_B01, amb.servicos)
    variantes.propor_pendentes(amb.servicos)
    variantes.validar("V0001", "aprovar", "", amb.servicos)
    nova = variantes.estados(amb.arquivos)["V0001"].variantes[0].id
    amb.api.variantes.append(texto({"variante": nova, "justificativa": "Agora serve."}))
    enviados = len(amb.api.enviados)
    assert _comando(amb, CLASSIFICAR) == 0
    assert len(amb.api.enviados) == enviados + 1
    assert elementos.Banco(amb.arquivos).variante_de(C04_B01) == nova
    assert _cartao(amb)["sem_variante_porque"] == ""


def test_escolha_do_responsavel_vale_depois_de_nenhuma_destas(
    amb: Ambiente, monkeypatch: pytest.MonkeyPatch
) -> None:
    _sem_variante_na_b01(amb, monkeypatch)
    amb.api.variantes.append(texto(NENHUMA))
    assert _comando(amb, CLASSIFICAR) == 0
    variantes.trocar(RODADA, "B01", C04_B01, GERAIS, amb.servicos)
    assert elementos.Banco(amb.arquivos).variante_de(C04_B01) == GERAIS
    cartao = _cartao(amb)
    assert (cartao["variante"], cartao["sem_variante_porque"]) == (GERAIS, "")
    enviados = len(amb.api.enviados)
    assert _comando(amb, CLASSIFICAR) == 0
    assert len(amb.api.enviados) == enviados


def test_id_que_nao_existe_continua_recusado(
    amb: Ambiente, monkeypatch: pytest.MonkeyPatch
) -> None:
    _sem_variante_na_b01(amb, monkeypatch)
    amb.api.variantes += [texto({"variante": "C04-outra", "justificativa": "?"}), texto(NENHUMA)]
    assert _comando(amb, CLASSIFICAR) == 0
    assert len(_pedidos(amb, "classificar_variante")) == 2
    assert [e.evento for e in _eventos(amb) if "variante" in e.evento] == ["nenhuma_variante"]


def test_marcador_com_nenhuma_destas_e_divergencia(amb: Ambiente) -> None:
    amb.api.redacoes.append(texto(resposta_redacao(variante="nenhuma_destas")))
    amb.rodar(["B01"])
    programa = amb.arquivos.ler_json(
        f"saida/base/{RODADA}/B01_v1_programa.json", ResultadoProgramaBase
    )
    assert any("nenhuma_destas" in d.extraido for d in programa.divergencias)
