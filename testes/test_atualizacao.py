"""Teste de aceite do brief 036: correção em dois campos e atualização por trecho.

Tudo com cliente falso da API e pasta temporária; nenhum teste fala com a API.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest

from fabrica import __main__ as principal
from fabrica import atualizacao, base, elementos, revisao_trechos
from fabrica.comum.formatos import AtualizacaoTrecho, EventoExemplo, Pedido
from testes.test_api_claude import erro_rede
from testes.test_base import (
    CLASSIFICACAO_PADRAO,
    MARCA,
    PETICAO_OK,
    RODADA,
    Ambiente,
    _parte,
    conferencia,
    texto,
)

INICIAL = "peticao_inicial_jec"
NOME_B03 = "B03_peticao_inicial_jec_voo_atrasado_cancelado.md"
C11_B01 = f"C11_{RODADA}_B01_4"
C11_B03 = f"C11_{RODADA}_B03_4"
C11_B01_R2 = f"C11_{RODADA}r2_B01_4"
C11_B03_R2 = f"C11_{RODADA}r2_B03_4"
VERSAO = "[NOME DA PARTE AUTORA] teve o nome inscrito em [DATA DA INSCRIÇÃO]."
NOVO = "[NOME DA PARTE AUTORA] descobriu a inscrição em [DATA DA CONSULTA]."


@pytest.fixture
def amb(tmp_path: Path) -> Ambiente:
    return Ambiente(tmp_path)


def _pasta(amb: Ambiente) -> Path:
    return amb.raiz / "peticoes_para_aprovar" / RODADA


def _decidir(amb: Ambiente, caso: str, decisoes: dict[int, tuple[str, str, str]]) -> None:
    """Escreve no formulário, como no Terminal, a decisão, o motivo e a versão correta."""
    caminho = _pasta(amb) / f"{caso}_revisao.md"
    saida: list[str] = []
    numero = 0
    for linha in caminho.read_text("utf-8").split("\n"):
        achado = re.match(r"^### Trecho (\d+) de", linha)
        if achado:
            numero = int(achado.group(1))
        if numero in decisoes and linha.startswith("Decisão:"):
            linha = f"Decisão: {decisoes[numero][0]}"
        elif numero in decisoes and linha.startswith("Motivo:"):
            linha = f"Motivo: {decisoes[numero][1]}"
        elif numero in decisoes and linha.startswith("Versão correta:"):
            linha = f"Versão correta: {decisoes[numero][2]}"
        saida.append(linha)
    caminho.write_text("\n".join(saida), "utf-8")


def _aplicar(amb: Ambiente) -> int:
    argumentos = ["revisao", "--aplicar", "--rodada", RODADA]
    return principal.executar(argumentos, amb.servicos, lambda pergunta: "s")


def _enviados(amb: Ambiente, propriedade: str) -> list[dict[str, Any]]:
    return [
        a
        for a in amb.api.enviados
        if propriedade in a["output_config"]["format"]["schema"]["properties"]
    ]


def _pedidos(amb: Ambiente, tarefa: str) -> list[Pedido]:
    return [amb.pedido(Path(c).stem) for c in amb.pedidos(f"*_{tarefa}_t*.json")]


def _eventos(amb: Ambiente) -> list[EventoExemplo]:
    return elementos.Banco(amb.arquivos).eventos()


def _log(amb: Ambiente) -> list[AtualizacaoTrecho]:
    return amb.arquivos.ler_linhas(atualizacao.ATUALIZACOES, AtualizacaoTrecho)


def _versoes(amb: Ambiente) -> Path:
    return amb.pasta() / "versoes"


def _atualiza(trecho_novo: str = NOVO) -> Any:
    return texto(
        {"decisao": "atualiza", "trecho_novo": trecho_novo, "justificativa": "A data faltava."}
    )


def _formulario(amb: Ambiente, caso: str) -> str:
    return (_pasta(amb) / f"{caso}_revisao.md").read_text("utf-8")


# 8 ------------------------------------------------------------------------


def test_so_motivo_cria_regra_e_atualiza_parecidos(amb: Ambiente) -> None:
    amb.rodar(["B01", "B03", "B11"])
    amb.api.atualizacoes.append(_atualiza())
    _decidir(amb, "B01", {4: ("reprovo", "Os fatos precisam da data da consulta.", "")})
    assert _aplicar(amb) == 0
    [correcao] = revisao_trechos.ler_correcoes(amb.arquivos)
    assert correcao.id == "K0001" and correcao.classificada.tipo == "orientacao_ao_redator"
    # Orientação de alcance elemento: todos os trechos C11, menos o da própria petição.
    [pedido] = _pedidos(amb, "atualizar_trecho")
    assert pedido.tarefa == "atualizar_trecho" and pedido.formato == "RespostaAtualizacao"
    assert pedido.esforco == "medium" and pedido.teto_saida == 8000
    assert [p.nome for p in pedido.partes] == ["instrucoes", "estrutura", "ficha", "conteudo"]
    instrucao = (amb.raiz / "instrucoes" / "atualizar_trecho.md").read_text("utf-8")
    assert _parte(pedido, "instrucoes") == instrucao
    assert instrucao.startswith("# Atualização de trecho por correção do revisor")
    assert (_parte(pedido, "estrutura") or "").startswith("### C11 — ")
    assert '"id": "B03"' in (_parte(pedido, "ficha") or "")
    conteudo = _parte(pedido, "conteudo") or ""
    assert "Os fatos precisam da data da consulta." in conteudo
    assert "Descreva os fatos com a data e o valor." in conteudo  # a correção classificada
    assert "## Trecho atual" in conteudo and "## Petição inteira" in conteudo
    # A petição B03 recebeu o trecho novo numa versão nova; a aprovada não mudou.
    marcada = (_versoes(amb) / "B03_r2_marcada.md").read_text("utf-8")
    assert marcada.startswith(f"{MARCA}\n\n") and NOVO in marcada
    assert f"<!-- elemento: C11 | base: {C11_B03_R2} -->" in marcada
    assert (_pasta(amb) / NOME_B03).read_text("utf-8") == (_versoes(amb) / "B03_r2.md").read_text(
        "utf-8"
    )
    assert "descobriu em [DATA DA CONSULTA]" in (amb.pasta() / "aprovadas" / "B03.md").read_text(
        "utf-8"
    )
    novo = elementos.Banco(amb.arquivos).exemplo(C11_B03_R2)
    assert novo is not None and novo.pai == C11_B03 and novo.texto == NOVO
    [trocado] = [e for e in _eventos(amb) if e.evento == "atualizado_por_correcao"]
    assert (trocado.exemplo, trocado.item, trocado.novo_exemplo) == (C11_B03, "K0001", C11_B03_R2)
    assert not elementos.Banco(amb.arquivos).historico(C11_B03).oferecido
    [linha] = _log(amb)
    assert (linha.origem, linha.caso, linha.trecho, linha.situacao) == (
        "K0001",
        "B03",
        C11_B03,
        "atualizado",
    )
    resultado = (_pasta(amb) / "resultado_da_revisao.md").read_text("utf-8")
    assert "- Trechos olhados: 1; atualizados: 1; mantidos: 0; a revisar pelo senhor: 0" in (
        resultado
    )


# 9 ------------------------------------------------------------------------


def test_so_versao_troca_literal_e_vira_exemplo(amb: Ambiente) -> None:
    amb.rodar(["B01", "B03"])
    _decidir(amb, "B01", {4: ("reprovo", "", VERSAO)})
    conferencias = len(_enviados(amb, "itens"))
    assert _aplicar(amb) == 0
    assert _enviados(amb, "padrao_proibido") == []  # sem motivo, sem classificação
    assert revisao_trechos.ler_correcoes(amb.arquivos) == []
    assert len(_enviados(amb, "itens")) == conferencias  # a versão não passa por conferência
    marcada = (_versoes(amb) / "B01_r2_marcada.md").read_text("utf-8")
    partes = elementos.ler_marcadores(revisao_trechos._sem_marca(marcada))
    assert partes[3].texto == VERSAO and partes[3].base == C11_B01_R2
    assert [p.texto for i, p in enumerate(partes) if i != 3] == [
        p.texto for i, p in enumerate(elementos.ler_marcadores(PETICAO_OK)) if i != 3
    ]
    banco = elementos.Banco(amb.arquivos)
    novo = banco.exemplo(C11_B01_R2)
    assert novo is not None and novo.texto == VERSAO and novo.pai == C11_B01
    assert banco.historico(C11_B01_R2).aprovado
    assert banco.historico(C11_B01).reprovado
    escolhidos = banco.escolher(
        INICIAL, "outra", elementos.mapa_do_tipo(elementos.ler_mapa(amb.arquivos), INICIAL)
    )
    assert escolhidos["C11"][0].id == C11_B01_R2
    # O agente confere a versão em B03 (o cliente falso mantém).
    [pedido] = _pedidos(amb, "atualizar_trecho")
    conteudo = _parte(pedido, "conteudo") or ""
    assert VERSAO in conteudo and "B01" in conteudo
    [linha] = _log(amb)
    assert (linha.origem, linha.caso, linha.situacao) == (C11_B01_R2, "B03", "mantido")
    assert not (_versoes(amb) / "B03_r2.md").exists()
    # No formulário, o trecho do responsável fica aprovado.
    lidas, erros = revisao_trechos.ler_formulario(_formulario(amb, "B01"), "B01_revisao.md")
    assert erros == []
    assert [(d.trecho, d.decisao) for d in lidas if d.numero == 4] == [(C11_B01_R2, "aprovo")]


# 10 -----------------------------------------------------------------------


def test_versao_com_aviso_do_programa_ainda_e_aplicada(amb: Ambiente) -> None:
    amb.rodar(["B01"])
    com_cpf = "O autor, CPF 123.456.789-09, teve o nome inscrito."
    _decidir(amb, "B01", {4: ("reprovo", "", com_cpf)})
    assert _aplicar(amb) == 0
    assert com_cpf in (_versoes(amb) / "B01_r2.md").read_text("utf-8")
    origem = atualizacao.ler_origem(amb.arquivos, RODADA, "B01", 2)
    assert origem.origem == "versao_correta"
    assert any("campo padrão: CPF" in a for a in origem.avisos)
    resultado = (_pasta(amb) / "resultado_da_revisao.md").read_text("utf-8")
    assert "aviso do programa: campo padrão: CPF" in resultado


# 11 -----------------------------------------------------------------------


def test_os_dois_campos_fazem_as_duas_acoes(amb: Ambiente) -> None:
    amb.rodar(["B01", "B03"])
    _decidir(amb, "B01", {4: ("reprovo", "Falta a data da inscrição.", VERSAO)})
    assert _aplicar(amb) == 0
    [classificacao] = _pedidos(amb, "classificar_correcao")
    conteudo = _parte(classificacao, "conteudo") or ""
    assert "## Versão correta do revisor" in conteudo and VERSAO in conteudo
    instrucao = _parte(classificacao, "instrucoes") or ""
    assert (
        instrucao.partition("## Material recebido")[0]
        .rstrip()
        .endswith(
            "Se o revisor também escreveu a versão correta, use-a para entender o motivo; "
            "ela será aplicada à parte."
        )
    )
    [correcao] = revisao_trechos.ler_correcoes(amb.arquivos)
    assert correcao.motivo == "Falta a data da inscrição."
    assert VERSAO in (_versoes(amb) / "B01_r2.md").read_text("utf-8")
    # B03 olhado duas vezes: pela correção e pela versão.
    assert sorted(linha.origem for linha in _log(amb)) == [C11_B01_R2, "K0001"]
    reprovado = [e for e in _eventos(amb) if e.evento == "reprovado_pelo_responsavel"]
    assert [(e.exemplo, e.item) for e in reprovado] == [(C11_B01, "K0001")]


# 12 -----------------------------------------------------------------------


def test_regra_do_programa_so_olha_trechos_violados(amb: Ambiente) -> None:
    amb.rodar(["B01", "B03", "B11"])
    amb.api.classificacoes.append(
        texto(
            {
                **CLASSIFICACAO_PADRAO,
                "tipo": "regra_do_programa",
                "alcance": "todas",
                "texto": "Não cite a Lei 9.099/1995 nos fatos.",
                "padrao_proibido": r"Lei 9\.099",
            }
        )
    )
    amb.api.atualizacoes.append(_atualiza(NOVO))
    _decidir(amb, "B01", {4: ("reprovo", "Os fatos não podem citar a lei.", "")})
    assert _aplicar(amb) == 0
    [pedido] = _pedidos(amb, "atualizar_trecho")
    assert pedido.peca.startswith(f"{RODADA}_B03_K0001")
    assert "Lei 9" not in (_versoes(amb) / "B03_r2.md").read_text("utf-8")
    # B03 consertada por trecho; só a própria B01 continua a refazer.
    assert revisao_trechos.a_refazer_abertas(amb.arquivos) == {(RODADA, "B01"): ["K0001"]}
    assert (_pasta(amb) / NOME_B03).is_file()


# 13 -----------------------------------------------------------------------


def test_mantem_nao_muda_nada(amb: Ambiente) -> None:
    amb.rodar(["B01", "B03"])
    _decidir(amb, "B01", {4: ("reprovo", "Os fatos estão vagos.", "")})
    formulario = _formulario(amb, "B03")
    exemplos = len(elementos.Banco(amb.arquivos).exemplos())
    assert _aplicar(amb) == 0
    assert len(_pedidos(amb, "atualizar_trecho")) == 1
    assert not _versoes(amb).exists()
    assert _formulario(amb, "B03") == formulario
    assert len(elementos.Banco(amb.arquivos).exemplos()) == exemplos
    [linha] = _log(amb)
    assert linha.situacao == "mantido" and linha.justificativa == "O trecho já está certo."
    resultado = (_pasta(amb) / "resultado_da_revisao.md").read_text("utf-8")
    assert "- Trechos olhados: 1; atualizados: 0; mantidos: 1; a revisar pelo senhor: 0" in (
        resultado
    )


# 14 -----------------------------------------------------------------------


def test_atualizacao_reprovada_na_conferencia_e_desfeita(amb: Ambiente) -> None:
    amb.rodar(["B01", "B03"])
    amb.api.atualizacoes.append(_atualiza())
    amb.api.conferencias.append(conferencia(reprovar={"coerencia": "fatos sem a data"}))
    _decidir(amb, "B01", {4: ("reprovo", "Os fatos estão vagos.", "")})
    assert _aplicar(amb) == 0
    assert not _versoes(amb).exists()
    assert elementos.Banco(amb.arquivos).exemplo(C11_B03_R2) is None
    [linha] = _log(amb)
    assert linha.situacao == "a_revisar"
    assert "coerencia: fatos sem a data" in linha.motivo
    resultado = (_pasta(amb) / "resultado_da_revisao.md").read_text("utf-8")
    assert "a revisar pelo senhor: 1" in resultado
    assert "- rodada b01, B03, trecho C11" in resultado


def test_divergencia_do_programa_pede_de_novo(amb: Ambiente) -> None:
    amb.rodar(["B01", "B03"])
    com_cpf = "O autor, CPF 123.456.789-09, descobriu a inscrição."
    amb.api.atualizacoes += [_atualiza(com_cpf), _atualiza(com_cpf)]
    _decidir(amb, "B01", {4: ("reprovo", "Os fatos estão vagos.", "")})
    assert _aplicar(amb) == 0
    pedidos = _pedidos(amb, "atualizar_trecho")
    assert sorted(p.versao for p in pedidos) == [1, 2]
    [segundo] = [p for p in pedidos if p.versao == 2]
    assert "campo padrão: CPF" in (_parte(segundo, "motivo") or "")
    assert not _versoes(amb).exists()
    [linha] = _log(amb)
    assert linha.situacao == "a_revisar" and "campo padrão: CPF" in linha.motivo


# 15 -----------------------------------------------------------------------


def test_versoes_nunca_sobrescrevem(amb: Ambiente) -> None:
    amb.rodar(["B01", "B03"])
    aprovada = (amb.pasta() / "aprovadas" / "B03_marcada.md").read_text("utf-8")
    amb.api.atualizacoes.append(_atualiza())
    _decidir(amb, "B01", {4: ("reprovo", "Os fatos estão vagos.", "")})
    assert _aplicar(amb) == 0
    r2 = (_versoes(amb) / "B03_r2_marcada.md").read_text("utf-8")
    amb.api.atualizacoes.append(_atualiza("A inscrição sem dívida é ilícita."))
    _decidir(amb, "B01", {5: ("reprovo", "O direito está raso.", "")})
    assert _aplicar(amb) == 0
    assert (_versoes(amb) / "B03_r2_marcada.md").read_text("utf-8") == r2
    r3 = (_versoes(amb) / "B03_r3_marcada.md").read_text("utf-8")
    assert NOVO in r3 and "A inscrição sem dívida é ilícita." in r3
    assert (amb.pasta() / "aprovadas" / "B03_marcada.md").read_text("utf-8") == aprovada
    assert atualizacao.versao_atual(amb.arquivos, RODADA, "B03").numero == 3
    assert atualizacao.ler_origem(amb.arquivos, RODADA, "B03", 3).origem == "correcao"


# 16 -----------------------------------------------------------------------


def test_trecho_atualizado_volta_a_revisar(amb: Ambiente) -> None:
    amb.rodar(["B01", "B03"])
    amb.api.atualizacoes.append(_atualiza())
    _decidir(amb, "B03", {1: ("aprovo", "", ""), 4: ("aprovo", "", "")})
    _decidir(amb, "B01", {4: ("reprovo", "Os fatos estão vagos.", "")})
    assert _aplicar(amb) == 0
    formulario = _formulario(amb, "B03")
    lidas, erros = revisao_trechos.ler_formulario(formulario, "B03_revisao.md")
    assert erros == []
    por_numero = {d.numero: d for d in lidas}
    assert por_numero[1].decisao == "aprovo"
    assert por_numero[4].trecho == C11_B03_R2 and por_numero[4].decisao is None
    [titulo] = [li for li in formulario.splitlines() if C11_B03_R2 in li]
    assert "atualizado pelo agente" in titulo
    assert f"\n{NOVO}\n" in formulario


# 17 -----------------------------------------------------------------------


def test_peticao_reprovada_pelo_responsavel_fica_de_fora(amb: Ambiente) -> None:
    amb.rodar(["B01", "B03"])
    reprovar = ["base", "--rodada", RODADA, "--reprovar", "B03", "--motivo", "fora do padrão"]
    assert principal.executar(reprovar, amb.servicos) == 0
    _decidir(amb, "B01", {4: ("reprovo", "Os fatos estão vagos.", "")})
    assert _aplicar(amb) == 0
    assert _pedidos(amb, "atualizar_trecho") == []
    assert _log(amb) == []


# Brief 041 ----------------------------------------------------------------


def _formulario_de(amb: Ambiente, rodada: str, caso: str) -> str:
    pasta = amb.raiz / "peticoes_para_aprovar" / rodada
    return (pasta / f"{caso}_revisao.md").read_text("utf-8")


def _bloco(formulario: str, trecho: str) -> str:
    [bloco] = [b for b in formulario.split("### Trecho ") if f"<!-- trecho: {trecho} -->" in b]
    return bloco


# A2


@pytest.mark.parametrize("palavra", ["reprovo", "reprovado"])
def test_decisao_pendente_passa_para_o_trecho_novo(
    amb: Ambiente, capsys: pytest.CaptureFixture[str], palavra: str
) -> None:
    amb.rodar(["B01"])
    base.rodar("b02", ["B03"], amb.servicos)
    antigo, novo = "C11_b02_B03_4", "C11_b02r2_B03_4"
    revisao_trechos.salvar_decisao(
        amb.arquivos, "b02", "B03", antigo, "reprovo", "Motivo pendente.", "Texto pendente."
    )
    caminho = amb.raiz / "peticoes_para_aprovar" / "b02" / "B03_revisao.md"
    texto_ = caminho.read_text("utf-8").replace("Decisão: reprovo", f"Decisão: {palavra}")
    caminho.write_text(texto_, "utf-8")
    amb.api.atualizacoes.append(_atualiza())
    _decidir(amb, "B01", {4: ("reprovo", "Falta a data.", "")})
    capsys.readouterr()
    assert _aplicar(amb) == 0
    formulario = _formulario_de(amb, "b02", "B03")
    assert f"<!-- trecho: {antigo} -->" not in formulario
    bloco = _bloco(formulario, novo)
    assert "— atualizado pelo agente" in bloco and NOVO in bloco
    assert "Decisão: \nMotivo: Motivo pendente.\nVersão correta: Texto pendente.\n" in bloco
    # O andamento e o resultado dizem onde havia decisão não aplicada.
    saida = capsys.readouterr().out
    resultado = (_pasta(amb) / "resultado_da_revisao.md").read_text("utf-8")
    for dito in (saida, resultado):
        [aviso] = [li for li in dito.splitlines() if "não aplicada" in li]
        assert "rodada b02, B03, trecho 4" in aviso and novo in aviso


def test_texto_guardado_depois_de_desfazer_passa_na_mesma_rodada(amb: Ambiente) -> None:
    amb.rodar(["B01", "B03"])
    for decisao in ("reprovo", ""):
        revisao_trechos.salvar_decisao(
            amb.arquivos, RODADA, "B03", C11_B03, decisao, "Motivo guardado.", ""
        )
    amb.api.atualizacoes.append(_atualiza())
    _decidir(amb, "B01", {4: ("reprovo", "Falta a data.", "")})
    assert _aplicar(amb) == 0
    bloco = _bloco(_formulario(amb, "B03"), C11_B03_R2)
    assert "Decisão: \nMotivo: Motivo guardado.\n" in bloco


# A6


def _cair(argumentos: dict[str, Any]) -> Any:
    raise erro_rede()


def test_retomada_olha_a_versao_nova_do_responsavel(amb: Ambiente) -> None:
    amb.rodar(["B01", "B03"])
    amb.api.atualizacoes.append(_atualiza())
    amb.api.conferencias += [_cair] * 4
    _decidir(amb, "B01", {4: ("reprovo", "Falta a data.", "")})
    assert _aplicar(amb) == 1  # parou na conferência, depois da resposta do agente
    literal = "[NOME DA PARTE AUTORA] escreveu este texto."
    _decidir(amb, "B03", {4: ("reprovo", "", literal)})
    assert _aplicar(amb) == 0
    atuais = [
        (_parte(p, "conteudo") or "").split("## Trecho atual\n\n", 1)[1].split("\n\n## ", 1)[0]
        for p in _pedidos(amb, "atualizar_trecho")
        if p.peca.startswith(f"{RODADA}_B03_K0001")
    ]
    assert len(atuais) == 2 and literal in atuais
    versao = atualizacao.versao_atual(amb.arquivos, RODADA, "B03")
    assert literal in versao.marcada and NOVO not in versao.marcada


def test_retomada_sem_mudanca_nao_pede_de_novo(amb: Ambiente) -> None:
    amb.rodar(["B01", "B03"])
    amb.api.atualizacoes.append(_atualiza())
    amb.api.conferencias += [_cair] * 4
    _decidir(amb, "B01", {4: ("reprovo", "Falta a data.", "")})
    assert _aplicar(amb) == 1
    assert _aplicar(amb) == 0
    assert len(_enviados(amb, "trecho_novo")) == 1
    assert NOVO in atualizacao.versao_atual(amb.arquivos, RODADA, "B03").marcada
