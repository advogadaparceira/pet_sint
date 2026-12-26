"""Teste de aceite do brief 036: correção em dois campos e atualização por trecho.

Tudo com cliente falso da API e pasta temporária; nenhum teste fala com a API.
"""

from __future__ import annotations

import json
import re
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from fabrica import __main__ as principal
from fabrica import atualizacao, base, elementos, revisao_trechos
from fabrica.comum.arquivos import Arquivos
from fabrica.comum.formatos import AtualizacaoTrecho, EventoExemplo, ExemploElemento, Pedido
from testes.apoio_api import textos_do_envio
from testes.test_api_claude import erro_rede
from testes.test_base import (
    ATUALIZACAO_PADRAO,
    CLASSIFICACAO_PADRAO,
    MARCA,
    PETICAO_OK,
    RODADA,
    Ambiente,
    _parte,
    conferencia,
    resposta_redacao,
    texto,
)
from testes.test_elementos import _com_base, _evento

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
    assert not elementos.Banco(amb.arquivos).historico(C11_B03).oferecido(2)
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
    # Brief 054: também a reprovação sem motivo é classificada; ela não vira correção.
    [classificacao] = _pedidos(amb, "classificar_correcao")
    assert "não escreveu motivo" in (_parte(classificacao, "conteudo") or "")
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
        INICIAL,
        "outra",
        elementos.mapa_do_tipo(elementos.ler_mapa(amb.arquivos), INICIAL),
        amb.numeros,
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
        "Se o revisor também escreveu a versão correta, use-a para entender o motivo; "
        "ela será aplicada à parte."
    ) in instrucao.partition("## Material recebido")[0]
    [correcao] = revisao_trechos.ler_correcoes(amb.arquivos)
    assert correcao.motivo == "Falta a data da inscrição."
    assert VERSAO in (_versoes(amb) / "B01_r2.md").read_text("utf-8")
    # Brief 054: a correção e a versão são uma causa só, e a B03 é olhada uma vez.
    assert [linha.origem for linha in _log(amb)] == ["K0001"]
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


# Brief 043 ----------------------------------------------------------------


# A12: interrupção depois de cada gravação


class Interrompido(BaseException):
    """O computador desligou: nada trata esta exceção."""


OUTRA = "[NOME DA PARTE AUTORA] soube da inscrição por carta."


def _interromper(monkeypatch: pytest.MonkeyPatch, depois_de: int) -> None:
    """Derruba o programa logo depois da gravação de número `depois_de`."""
    feitas = {"n": 0}

    def contar(original: Callable[..., Any]) -> Callable[..., Any]:
        def gravar(*argumentos: Any, **opcoes: Any) -> Any:
            devolvido = original(*argumentos, **opcoes)
            feitas["n"] += 1
            if feitas["n"] == depois_de:
                raise Interrompido
            return devolvido

        return gravar

    monkeypatch.setattr(Arquivos, "_gravar", contar(Arquivos._gravar))
    monkeypatch.setattr(Arquivos, "acrescentar_linha", contar(Arquivos.acrescentar_linha))
    monkeypatch.setattr(revisao_trechos, "_gravar", contar(revisao_trechos._gravar))


class _Sempre(list[Any]):
    """Fila que responde sempre igual: a resposta perdida na queda é pedida de novo."""

    def pop(self, indice: Any = 0) -> Any:
        return self[0]


def _responder_atualizacao(argumentos: dict[str, Any]) -> Any:
    pela_correcao = any("### Motivo do revisor" in t for t in textos_do_envio(argumentos))
    resposta = _atualiza() if pela_correcao else texto(ATUALIZACAO_PADRAO)
    return resposta(argumentos)


def _preparada(amb: Ambiente) -> None:
    """B01 com um trecho reprovado (motivo e versão correta); B03 com um aprovado. O
    agente troca o trecho de B03 pela correção e o mantém pela versão correta."""
    amb.rodar(["B01", "B03"])
    _decidir(amb, "B01", {4: ("reprovo", "Falta a data.", VERSAO)})
    _decidir(amb, "B03", {1: ("aprovo", "", "")})


def _copia(amb: Ambiente, destino: Path) -> Ambiente:
    nova = Ambiente(destino)
    for pasta in ("saida", "peticoes_para_aprovar"):
        shutil.copytree(amb.raiz / pasta, nova.raiz / pasta)
    nova.api.atualizacoes = _Sempre([_responder_atualizacao])
    return nova


def _sem_datas(linha: Any) -> str:
    dados = linha.model_dump(mode="json")
    for campo in ("quando", "data", "criado_em"):
        dados.pop(campo, None)
    return json.dumps(dados, ensure_ascii=False, sort_keys=True)


def _fotografia(amb: Ambiente) -> dict[str, Any]:
    """O que fica no disco no fim, sem as datas e as cópias do histórico."""
    pasta = _pasta(amb)
    return {
        "formularios": {
            str(c.relative_to(pasta)): c.read_text("utf-8")
            for c in sorted(pasta.rglob("*.md"))
            if ".historico" not in c.parts
        },
        "versoes": {c.name: c.read_text("utf-8") for c in sorted(_versoes(amb).glob("*.md"))},
        "origens": [_sem_datas(o) for o in atualizacao.todas_as_origens(amb.arquivos)],
        "eventos": sorted(_sem_datas(e) for e in _eventos(amb)),
        "exemplos": [_sem_datas(e) for e in elementos.Banco(amb.arquivos).exemplos()],
        "olhados": sorted(_sem_datas(a) for a in _log(amb)),
        "correcoes": [_sem_datas(c) for c in revisao_trechos.ler_correcoes(amb.arquivos)],
    }


def _textos_iguais_aos_da_peticao(amb: Ambiente) -> None:
    banco = elementos.Banco(amb.arquivos)
    for o in atualizacao.todas_as_origens(amb.arquivos):
        marcada = (_versoes(amb) / f"{o.caso}_r{o.numero}_marcada.md").read_text("utf-8")
        parte = elementos.ler_marcadores(revisao_trechos._sem_marca(marcada))[o.parte - 1]
        exemplo = banco.exemplo(o.trecho_novo)
        assert exemplo is not None and exemplo.texto == parte.texto == o.texto_novo


def _oferecidos(amb: Ambiente) -> list[ExemploElemento]:
    banco = elementos.Banco(amb.arquivos)
    return [e for e in banco.exemplos() if banco.historico(e.id).oferecido(2)]


def _contar_gravacoes(amb: Ambiente) -> int:
    contadas = {"n": 0}
    with pytest.MonkeyPatch.context() as m:
        for onde, nome in (
            (Arquivos, "_gravar"),
            (Arquivos, "acrescentar_linha"),
            (revisao_trechos, "_gravar"),
        ):
            original = getattr(onde, nome)

            def contar(*a: Any, _original: Any = original, **k: Any) -> Any:
                contadas["n"] += 1
                return _original(*a, **k)

            m.setattr(onde, nome, contar)
        revisao_trechos.aplicar(RODADA, amb.servicos)
    return contadas["n"]


def test_interrupcao_em_cada_gravacao_e_retomada(amb: Ambiente, tmp_path: Path) -> None:
    _preparada(amb)
    inteira = _copia(amb, tmp_path / "inteira")
    total = _contar_gravacoes(inteira)
    esperada = _fotografia(inteira)
    assert (_versoes(inteira) / "B01_r2.md").is_file() and total > 20
    assert NOVO in (_versoes(inteira) / "B03_r2.md").read_text("utf-8")
    for n in range(1, total + 1):
        outra = _copia(amb, tmp_path / f"queda{n}")
        with pytest.MonkeyPatch.context() as m:
            _interromper(m, n)
            with pytest.raises(Interrompido):
                revisao_trechos.aplicar(RODADA, outra.servicos)
        revisao_trechos.aplicar(RODADA, outra.servicos)
        assert _fotografia(outra) == esperada, f"queda depois da gravação {n} de {total}"
        _textos_iguais_aos_da_peticao(outra)


def test_versao_correta_mudada_antes_da_retomada(amb: Ambiente, tmp_path: Path) -> None:
    amb.rodar(["B01", "B03"])
    _decidir(amb, "B01", {4: ("reprovo", "", VERSAO)})
    total = _contar_gravacoes(_copia(amb, tmp_path / "inteira"))
    for n in range(1, total + 1):
        outra = _copia(amb, tmp_path / f"queda{n}")
        with pytest.MonkeyPatch.context() as m:
            _interromper(m, n)
            with pytest.raises(Interrompido):
                revisao_trechos.aplicar(RODADA, outra.servicos)
        _decidir(outra, "B01", {4: ("reprovo", "", OUTRA)})
        revisao_trechos.aplicar(RODADA, outra.servicos)
        marcada = atualizacao.versao_atual(outra.arquivos, RODADA, "B01").marcada
        assert OUTRA in marcada and VERSAO not in marcada, f"queda depois da gravação {n}"
        _textos_iguais_aos_da_peticao(outra)
        textos = [e.texto for e in _oferecidos(outra)]
        assert OUTRA in textos and VERSAO not in textos
        assert OUTRA in _formulario(outra, "B01") and VERSAO not in _formulario(outra, "B01")


def test_versao_pela_metade_com_outro_conteudo_usa_o_numero_seguinte(amb: Ambiente) -> None:
    amb.rodar(["B01"])
    amb.arquivos.gravar_texto(f"saida/base/{RODADA}/versoes/B01_r2.md", "outro conteúdo\n")
    _decidir(amb, "B01", {4: ("reprovo", "", VERSAO)})
    assert _aplicar(amb) == 0
    assert (_versoes(amb) / "B01_r2.md").read_text("utf-8") == "outro conteúdo\n"
    assert atualizacao.versao_atual(amb.arquivos, RODADA, "B01").numero == 3
    assert VERSAO in _formulario(amb, "B01")


def test_pasta_atrasada_e_acertada_no_comeco(amb: Ambiente) -> None:
    amb.rodar(["B01", "B03"])
    velho = _formulario(amb, "B01")
    _decidir(amb, "B01", {4: ("reprovo", "", VERSAO)})
    assert _aplicar(amb) == 0
    (_pasta(amb) / "B01_revisao.md").write_text(velho, "utf-8")
    assert _aplicar(amb) == 0
    lidas, _ = revisao_trechos.ler_formulario(_formulario(amb, "B01"), "B01_revisao.md")
    assert C11_B01_R2 in [d.trecho for d in lidas]


# A21


def test_trecho_que_o_agente_nao_atualizou_volta_a_revisar(amb: Ambiente) -> None:
    amb.rodar(["B01", "B03"])
    _decidir(amb, "B03", {4: ("aprovo", "Conferi a data.", "")})
    assert _aplicar(amb) == 0
    amb.api.atualizacoes.append(_atualiza())
    amb.api.conferencias.append(conferencia(reprovar={"coerencia": "fatos sem a data"}))
    _decidir(amb, "B01", {4: ("reprovo", "Os fatos estão vagos.", "")})
    assert _aplicar(amb) == 0
    lidas, erros = revisao_trechos.ler_formulario(_formulario(amb, "B03"), "B03_revisao.md")
    assert erros == []
    quarto = lidas[3]
    assert (quarto.trecho, quarto.decisao, quarto.motivo) == (C11_B03, None, "Conferi a data.")
    nota = next(li for li in _formulario(amb, "B03").split("\n") if "K0001" in li)
    assert "não conseguiu atualizar" in nota and "coerencia: fatos sem a data" in nota
    assert not elementos.Banco(amb.arquivos).historico(C11_B03).aprovado
    # Nada fica por aplicar, e a aprovação seguinte do responsável vale.
    assert revisao_trechos.novidades_da_rodada(RODADA, amb.arquivos).decisoes == []
    _decidir(amb, "B03", {4: ("aprovo", "Conferi a data.", "")})
    assert _aplicar(amb) == 0
    assert elementos.Banco(amb.arquivos).historico(C11_B03).aprovado
    assert _aplicar(amb) == 0
    lidas, _ = revisao_trechos.ler_formulario(_formulario(amb, "B03"), "B03_revisao.md")
    assert lidas[3].decisao == "aprovo"


def test_reprovacao_do_responsavel_continua_quando_o_agente_falha(amb: Ambiente) -> None:
    amb.rodar(["B01", "B03"])
    _decidir(amb, "B03", {4: ("reprovo", "Falta a data.", "")})
    amb.api.atualizacoes.append(texto(ATUALIZACAO_PADRAO))
    assert _aplicar(amb) == 0
    amb.api.atualizacoes.append(_atualiza())
    amb.api.conferencias.append(conferencia(reprovar={"coerencia": "fatos sem a data"}))
    _decidir(amb, "B01", {4: ("reprovo", "Os fatos estão vagos.", "")})
    assert _aplicar(amb) == 0
    lidas, _ = revisao_trechos.ler_formulario(_formulario(amb, "B03"), "B03_revisao.md")
    assert lidas[3].decisao == "reprovo"
    assert elementos.Banco(amb.arquivos).historico(C11_B03).reprovado


# A26


def _regra_da_lei() -> dict[str, str]:
    return {
        **CLASSIFICACAO_PADRAO,
        "tipo": "regra_do_programa",
        "alcance": "todas",
        "texto": "Não cite a Lei 9.099/1995 nos fatos.",
        "padrao_proibido": r"Lei 9\.099",
    }


@pytest.mark.parametrize("segunda_certa", [False, True])
def test_texto_novo_com_o_erro_da_propria_correcao_e_pedido_de_novo(
    amb: Ambiente, segunda_certa: bool
) -> None:
    amb.rodar(["B01", "B03"])
    ainda = "A inscrição em [DATA] contraria a Lei 9.099/1995."
    amb.api.classificacoes.append(texto(_regra_da_lei()))
    amb.api.atualizacoes += [_atualiza(ainda), _atualiza(NOVO if segunda_certa else ainda)]
    _decidir(amb, "B01", {4: ("reprovo", "Os fatos não podem citar a lei.", "")})
    assert _aplicar(amb) == 0
    pedidos = {p.versao: p for p in _pedidos(amb, "atualizar_trecho")}
    assert sorted(pedidos, key=str) == [1, 2]
    assert "K0001" in (_parte(pedidos[2], "motivo") or "")
    assert "Lei 9.099" in (_parte(pedidos[2], "motivo") or "")
    [linha] = _log(amb)
    assert linha.situacao == ("atualizado" if segunda_certa else "a_revisar")
    assert (_versoes(amb) / "B03_r2.md").exists() == segunda_certa


# Brief 043, parte b (T1): o C11 da B01 usado sem mudança pela B03 ------------------


def _compartilhado(amb: Ambiente, aprovado: bool = True) -> None:
    """B01 e B03 guardam o mesmo exemplo; o agente troca o trecho só na B03."""
    amb.rodar(["B01", "B02"])
    da_b03 = _com_base(PETICAO_OK, "C11", C11_B01)
    amb.api.redacoes.append(texto(resposta_redacao(peticao=da_b03)))
    amb.rodar(["B03"])
    blocos = atualizacao.blocos_atuais(amb.arquivos, RODADA, "B03", elementos.Banco(amb.arquivos))
    assert C11_B01 in [b.trecho for b in blocos[1]]
    if aprovado:
        _decidir(amb, "B01", {4: ("aprovo", "", "")})
        assert _aplicar(amb) == 0
    amb.api.atualizacoes += [texto(ATUALIZACAO_PADRAO), _atualiza()]  # B01 mantém, B03 troca
    _decidir(amb, "B02", {4: ("reprovo", "Os fatos estão vagos.", "")})
    assert _aplicar(amb) == 0
    assert [(a.caso, a.situacao) for a in _log(amb)] == [("B01", "mantido"), ("B03", "atualizado")]
    trocados = [e for e in _eventos(amb) if e.evento == "atualizado_por_correcao"]
    assert [(e.exemplo, e.caso) for e in trocados] == [(C11_B01, "B03")]


def _oferecido(amb: Ambiente) -> bool:
    mapa = elementos.mapa_do_tipo(elementos.ler_mapa(amb.arquivos), INICIAL)
    escolhidos = elementos.Banco(amb.arquivos).escolher(INICIAL, "M", mapa, amb.numeros)
    return C11_B01 in [e.id for e in escolhidos.get("C11", [])]


def test_aprovado_e_trocado_so_na_outra_continua_oferecido(amb: Ambiente) -> None:
    _compartilhado(amb)
    assert _oferecido(amb)
    amb.rodar(["B04"])
    conteudo = _parte(amb.pedido(f"{RODADA}_B04_v1_base_redacao_t1"), "conteudo") or ""
    assert f"#### {C11_B01} — modelo aprovado pelo responsável" in conteudo


def test_trocado_tambem_na_de_origem_sai(amb: Ambiente) -> None:
    _compartilhado(amb)
    amb.rodar(["B04"])
    amb.api.atualizacoes += [_atualiza("Outro texto novo.")] * 3
    _decidir(amb, "B04", {4: ("reprovo", "Falta o valor.", "")})
    assert _aplicar(amb) == 0
    assert [
        e.caso
        for e in _eventos(amb)
        if (e.exemplo, e.evento) == (C11_B01, "atualizado_por_correcao")
    ] == ["B03", "B01"]
    assert elementos.Banco(amb.arquivos).historico(C11_B01).aprovado
    assert not _oferecido(amb)


def test_compartilhado_reprovado_pelo_responsavel_sai(amb: Ambiente) -> None:
    _compartilhado(amb)
    _decidir(amb, "B01", {4: ("reprovo", "Pensei melhor.", "")})
    assert _aplicar(amb) == 0
    assert not _oferecido(amb)


def test_compartilhado_com_erro_de_correcao_sai(amb: Ambiente) -> None:
    _compartilhado(amb)
    _evento(elementos.Banco(amb.arquivos), C11_B01, "erro_apontado")
    assert _oferecido(amb)  # erro da conferência: o aprovado não conta o limite
    linha = _eventos(amb)[-1].model_copy(update={"item": "K0001"})
    elementos.Banco(amb.arquivos).registrar(linha)
    assert not _oferecido(amb)


def test_compartilhado_nao_aprovado_sai_na_primeira_troca(amb: Ambiente) -> None:
    _compartilhado(amb, aprovado=False)
    assert not _oferecido(amb)


def test_compartilhado_com_a_de_origem_reprovada_inteira_sai(amb: Ambiente) -> None:
    _compartilhado(amb)
    # Só o uso conta: a petição reprovada inteira não segura o trecho no banco.
    nota = amb.pasta() / "aprovadas" / "B01_reprovada_pelo_responsavel.md"
    nota.write_text("# B01\n\n- Motivo: tese errada\n", "utf-8")
    assert not elementos.Banco(amb.arquivos).historico(C11_B01).reprovado
    assert not _oferecido(amb)
    nota.unlink()
    base.reprovar(RODADA, "B01", "A tese está errada.", amb.servicos)
    assert not _oferecido(amb)


# Brief 043, parte d (G5) -----------------------------------------------------------


def test_cada_caminho_grava_a_origem_do_exemplo(amb: Ambiente) -> None:
    amb.rodar(["B01", "B03"])
    banco = elementos.Banco(amb.arquivos)
    assert {e.origem for e in banco.exemplos()} == {"ia_forte"}  # a conferência
    amb.api.atualizacoes.append(_atualiza())
    _decidir(amb, "B01", {4: ("reprovo", "", VERSAO)})
    assert _aplicar(amb) == 0
    novos = {e.id: e.origem for e in banco.exemplos() if "r2_" in e.id}
    assert novos == {C11_B01_R2: "pessoa", C11_B03_R2: "ia_forte"}
    # A retomada, que refaz o exemplo a partir da versão, grava a mesma origem.
    for id_, origem in novos.items():
        caminho = amb.raiz / banco.caminho(id_)
        caminho.unlink()
        atualizacao.completar(amb.servicos)
        lido = banco.exemplo(id_)
        assert lido is not None and lido.origem == origem
