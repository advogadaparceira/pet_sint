"""Teste de aceite do brief 035: revisão por trechos e pasta de aprovação.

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
from fabrica import base, elementos, revisao_trechos
from fabrica.comum.formatos import (
    Correcao,
    CorrecaoClassificada,
    EventoExemplo,
    PeticaoARefazer,
    ResultadoProgramaBase,
)
from testes.test_base import (
    CLASSIFICACAO_PADRAO,
    MARCA,
    PETICAO_AR,
    PETICAO_EMBARGOS,
    PETICAO_OK,
    RODADA,
    Ambiente,
    _caso_do_pedido,
    _parte,
    malformada,
    mensagem,
    recusa,
    resposta_conferencia,
    resposta_redacao,
    sem_marcas,
    texto,
)
from testes.test_elementos import _catalogo, _evento, _exemplo, _mapa

INICIAL = "peticao_inicial_jec"
NOME_B01 = "B01_peticao_inicial_jec_negativacao_indevida.md"
C11_B01 = f"C11_{RODADA}_B01_4"  # a quarta parte de PETICAO_OK é a dos fatos
C14_B01 = f"C14_{RODADA}_B01_8"  # a oitava é a do valor da causa
LEI = r"Lei 9\.099"


@pytest.fixture
def amb(tmp_path: Path) -> Ambiente:
    return Ambiente(tmp_path)


def _pasta(amb: Ambiente, rodada: str = RODADA) -> Path:
    return amb.raiz / "peticoes_para_aprovar" / rodada


def _decidir(amb: Ambiente, caso: str, decisoes: dict[int, tuple[str, str]]) -> None:
    """Escreve no formulário a decisão e o motivo de cada trecho pedido."""
    caminho = _pasta(amb) / f"{caso}_revisao.md"
    linhas = caminho.read_text("utf-8").split("\n")
    numero = 0
    for i, linha in enumerate(linhas):
        achado = re.match(r"^### Trecho (\d+) de", linha)
        if achado:
            numero = int(achado.group(1))
        elif numero in decisoes and linha.startswith("Decisão:"):
            linhas[i] = f"Decisão: {decisoes[numero][0]}"
        elif numero in decisoes and linha.startswith("Motivo:"):
            linhas[i] = f"Motivo: {decisoes[numero][1]}"
    caminho.write_text("\n".join(linhas), "utf-8")


def _classificacao(**campos: str) -> dict[str, str]:
    return {**CLASSIFICACAO_PADRAO, **campos}


def _regra(padrao: str = LEI, alcance: str = "elemento") -> dict[str, str]:
    return _classificacao(
        tipo="regra_do_programa",
        alcance=alcance,
        texto="Não cite a Lei 9.099/1995 nos fatos.",
        padrao_proibido=padrao,
    )


def _aplicar(amb: Ambiente) -> int:
    # Brief 036: o Terminal mostra a estimativa e pede confirmação antes de gastar.
    argumentos = ["revisao", "--aplicar", "--rodada", RODADA]
    return principal.executar(argumentos, amb.servicos, lambda pergunta: "s")


def _correcoes(amb: Ambiente) -> list[Correcao]:
    return revisao_trechos.ler_correcoes(amb.arquivos)


def _eventos(amb: Ambiente) -> list[EventoExemplo]:
    return elementos.Banco(amb.arquivos).eventos()


def _classificacoes_enviadas(amb: Ambiente) -> int:
    return sum(
        "padrao_proibido" in a["output_config"]["format"]["schema"]["properties"]
        for a in amb.api.enviados
    )


def _reprovar_c11(amb: Ambiente, classificacao: dict[str, str]) -> None:
    """B01 aprovada, trecho 4 (C11) reprovado, classificado como pedido, revisão aplicada."""
    amb.rodar(["B01"])
    amb.api.classificacoes.append(texto(classificacao))
    _decidir(amb, "B01", {4: ("reprovo", "Os fatos não podem citar a lei.")})
    assert _aplicar(amb) == 0


# 1 ------------------------------------------------------------------------


def test_pasta_de_aprovacao_gravada(amb: Ambiente) -> None:
    amb.rodar(["B01"])
    pasta = _pasta(amb)
    assert (pasta / NOME_B01).read_text("utf-8") == f"{MARCA}\n\n{sem_marcas(PETICAO_OK)}"
    assert (pasta / "B01_revisao.md").is_file()
    leia_me = (pasta / "LEIA-ME.md").read_text("utf-8")
    caso = base.ler_casos(amb.arquivos)[0]
    assert f"`{NOME_B01}`" in leia_me
    assert caso.tese in leia_me and caso.materia in leia_me
    assert "trechos revisados: 0 de 9" in leia_me
    assert "uv run python -m fabrica revisao --aplicar --rodada b01" in leia_me
    assert "uv run python -m fabrica base --rodada b02 --refazer" in leia_me


# 2 ------------------------------------------------------------------------


def test_preparar_rodada_existente_sem_sobrescrever_formulario(amb: Ambiente) -> None:
    amb.rodar(["B01"])
    pasta = _pasta(amb)
    _decidir(amb, "B01", {1: ("aprovo", "")})
    preenchido = (pasta / "B01_revisao.md").read_text("utf-8")
    (pasta / NOME_B01).unlink()
    (pasta / "LEIA-ME.md").unlink()
    enviados = len(amb.api.enviados)
    argumentos = ["revisao", "--preparar", "--rodada", RODADA]
    assert principal.executar(argumentos, amb.servicos) == 0
    assert len(amb.api.enviados) == enviados  # sem API
    assert (pasta / "B01_revisao.md").read_text("utf-8") == preenchido
    assert (pasta / NOME_B01).is_file()
    assert "trechos revisados: 1 de 9" in (pasta / "LEIA-ME.md").read_text("utf-8")
    assert principal.executar(["revisao", "--preparar", "--rodada", "b09"], amb.servicos) == 2


# 3 ------------------------------------------------------------------------


def test_formulario_tem_um_bloco_por_trecho(amb: Ambiente) -> None:
    amb.rodar(["B01", "B17"])
    nomes = {e.codigo: e.nome for e in _catalogo().elementos}
    formulario = (_pasta(amb) / "B01_revisao.md").read_text("utf-8")
    titulos = [li for li in formulario.splitlines() if li.startswith("### ")]
    assert len(titulos) == 9
    assert titulos[3] == (f"### Trecho 4 de 9 — {nomes['C11']} (C11) <!-- trecho: {C11_B01} -->")
    partes = [p for p in elementos.ler_marcadores(PETICAO_OK) if p.codigo]
    lidas, erros = revisao_trechos.ler_formulario(formulario, "B01_revisao.md")
    assert erros == [] and [d.decisao for d in lidas] == [None] * 9
    for parte in partes:
        assert f"\n{parte.texto}\n\nDecisão: \nMotivo: \n" in formulario
    ar = (_pasta(amb) / "B17_revisao.md").read_text("utf-8")
    titulos = [li for li in ar.splitlines() if li.startswith("### ")]
    assert len(titulos) == len([li for li in PETICAO_AR.splitlines() if li.startswith("<!--")])
    assert titulos[5] == (
        f"### Trecho 6 de 7 — Trecho sem elemento do catálogo "
        f"<!-- trecho: sem_codigo_{RODADA}_B17_6 -->"
    )


# 4 ------------------------------------------------------------------------


def _bloco(n: int, decisao: str, motivo: str = "") -> str:
    return (
        f"### Trecho {n} de 9 — X (C11) <!-- trecho: C11_b01_B01_{n} -->\n\n"
        f"texto do trecho\n\nDecisão: {decisao}\nMotivo: {motivo}\n"
    )


def test_leitura_das_decisoes() -> None:
    aceitas = ["aprovo", "Aprovo", "a", "OK", "sim", "reprovo", "R", "não", "NAO", ""]
    texto_ = "# Revisão\n\n" + "".join(
        _bloco(n, d, "motivo" if d.lower() in ("reprovo", "r", "não", "nao") else "")
        for n, d in enumerate(aceitas, start=1)
    )
    lidas, erros = revisao_trechos.ler_formulario(texto_, "B01_revisao.md")
    assert erros == []
    assert [d.decisao for d in lidas] == ["aprovo"] * 5 + ["reprovo"] * 4 + [None]
    varias = _bloco(1, "reprovo", "primeira linha") + "segunda linha\n\n"
    lidas, _ = revisao_trechos.ler_formulario(varias, "B01_revisao.md")
    assert lidas[0].motivo == "primeira linha\nsegunda linha"
    lidas, erros = revisao_trechos.ler_formulario(
        _bloco(1, "aprovo") + _bloco(2, "reprovo") + _bloco(3, "talvez"), "B01_revisao.md"
    )
    assert [d.numero for d in lidas] == [1]
    assert erros == [
        "B01_revisao.md, trecho 2: reprovo sem motivo e sem versão correta",
        "B01_revisao.md, trecho 3: decisão 'talvez' não é aprovo nem reprovo",
    ]


def test_formulario_com_erro_nao_aplica_nada(amb: Ambiente) -> None:
    amb.rodar(["B01"])
    _decidir(amb, "B01", {1: ("aprovo", ""), 2: ("reprovo", "")})
    eventos = len(_eventos(amb))
    assert _aplicar(amb) == 2
    assert len(_eventos(amb)) == eventos


# 5 ------------------------------------------------------------------------


def test_aprovado_vem_primeiro_na_escolha(amb: Ambiente) -> None:
    banco = elementos.Banco(amb.arquivos)
    for exemplo in (
        _exemplo("C11_b01_B01_1", "M"),
        _exemplo("C11_b01_B02_1", "M"),
        _exemplo("C11_b01_B03_1", "outra"),
    ):
        banco.gravar_exemplo(exemplo)
    _evento(banco, "C11_b01_B01_1", "usado", 5)
    _evento(banco, "C11_b01_B03_1", "erro_apontado", 3)
    _evento(banco, "C11_b01_B03_1", "aprovado_pelo_responsavel")
    escolhidos = banco.escolher(INICIAL, "M", _mapa(INICIAL))
    assert [e.id for e in escolhidos["C11"]] == ["C11_b01_B03_1", "C11_b01_B01_1"]


# 6 ------------------------------------------------------------------------


def test_pedido_marca_modelo_aprovado(amb: Ambiente) -> None:
    amb.rodar(["B01"])
    _decidir(amb, "B01", {4: ("aprovo", "")})
    assert _aplicar(amb) == 0
    assert _classificacoes_enviadas(amb) == 0
    amb.rodar(["B02"])
    pedido = amb.pedido(f"{RODADA}_B02_v1_base_redacao_t1")
    conteudo = _parte(pedido, "conteudo") or ""
    assert f"#### {C11_B01} — modelo aprovado pelo responsável" in conteudo
    assert f"#### C12_{RODADA}_B01_5 — " not in conteudo
    assert "Use o modelo aprovado pelo responsável como base do trecho" in (
        _parte(pedido, "instrucoes") or ""
    )
    resultado = (_pasta(amb) / "resultado_da_revisao.md").read_text("utf-8")
    assert f"- B01, trecho 4 (`{C11_B01}`): vira modelo" in resultado


# 7 ------------------------------------------------------------------------


def test_reprovado_sai_do_banco_e_pede_classificacao(amb: Ambiente) -> None:
    _reprovar_c11(amb, CLASSIFICACAO_PADRAO)
    assert _classificacoes_enviadas(amb) == 1
    pedido = amb.pedido(f"{RODADA}_B01_{C11_B01}_classificar_correcao_t1")
    assert pedido.tarefa == "classificar_correcao" and pedido.formato == "CorrecaoClassificada"
    assert pedido.esforco == "medium" and pedido.teto_saida == 8000
    assert [p.nome for p in pedido.partes] == ["instrucoes", "estrutura", "ficha", "conteudo"]
    assert (_parte(pedido, "instrucoes") or "").startswith("# Classificação de correção do revisor")
    assert (_parte(pedido, "estrutura") or "").startswith("### C11 — ")
    assert "matéria: negativacao_indevida" in (_parte(pedido, "ficha") or "")
    conteudo = _parte(pedido, "conteudo") or ""
    assert "Os fatos não podem citar a lei." in conteudo
    assert "[NOME DA PARTE AUTORA] descobriu" in conteudo
    reprovados = [e for e in _eventos(amb) if e.evento == "reprovado_pelo_responsavel"]
    assert [(e.exemplo, e.item) for e in reprovados] == [(C11_B01, "K0001")]
    [correcao] = _correcoes(amb)
    assert (correcao.id, correcao.trecho, correcao.codigo) == ("K0001", C11_B01, "C11")
    assert correcao.motivo == "Os fatos não podem citar a lei."
    assert correcao.classificada == CorrecaoClassificada(**CLASSIFICACAO_PADRAO)  # type: ignore[arg-type]
    escolhidos = elementos.Banco(amb.arquivos).escolher(INICIAL, "x", _mapa(INICIAL))
    assert C11_B01 not in [e.id for e in escolhidos.get("C11", [])]


# 8 ------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("padrao", "aprovar_c14", "porque"),
    [
        ("([", False, "o padrão não compila"),
        ("palavra que não existe", False, "o padrão não acha o erro no trecho reprovado"),
        (r"R\$", True, f"o padrão acha texto no trecho aprovado {C14_B01}"),
    ],
)
def test_regra_insegura_vira_orientacao(
    amb: Ambiente, padrao: str, aprovar_c14: bool, porque: str
) -> None:
    amb.rodar(["B01"])
    amb.api.classificacoes.append(texto(_regra(padrao)))
    decisoes = {4: ("reprovo", "Os fatos não podem citar o valor assim.")}
    if aprovar_c14:
        decisoes[8] = ("aprovo", "")
    _decidir(amb, "B01", decisoes)
    assert _aplicar(amb) == 0
    [correcao] = _correcoes(amb)
    assert correcao.classificada.tipo == "orientacao_ao_redator"
    assert correcao.classificada.padrao_proibido == ""
    assert correcao.rebaixada.startswith(f"regra do programa insegura: {porque}")
    assert not amb.arquivos.existe(revisao_trechos.LISTA_A_REFAZER)
    resultado = (_pasta(amb) / "resultado_da_revisao.md").read_text("utf-8")
    assert "virou orientação ao redator: regra do programa insegura" in resultado


# 9 ------------------------------------------------------------------------


def test_regra_do_programa_reprova_nova_peticao(amb: Ambiente) -> None:
    _reprovar_c11(amb, _regra(alcance="todas"))
    [correcao] = _correcoes(amb)
    assert correcao.classificada.tipo == "regra_do_programa" and correcao.rebaixada == ""
    amb.rodar(["B02"])
    programa = amb.arquivos.ler_json(
        f"saida/base/{RODADA}/B02_v1_programa.json", ResultadoProgramaBase
    )
    [divergencia] = [d for d in programa.divergencias if d.regra.startswith("correção")]
    assert divergencia.regra == "correção K0001" and divergencia.extraido == "Lei 9.099"
    assert divergencia.ficha == "Não cite a Lei 9.099/1995 nos fatos."
    motivo = _parte(amb.pedido(f"{RODADA}_B02_v2_base_redacao_t1"), "motivo") or ""
    assert "correção K0001: Lei 9.099 (Não cite a Lei 9.099/1995 nos fatos.)" in motivo
    assert amb.desfecho("B02").situacao == "descartada"


# 10 -----------------------------------------------------------------------


def _correcao(regra: dict[str, str], codigo: str = "C08", tipo: str = INICIAL) -> Correcao:
    return Correcao.model_validate(
        {
            "id": "K0001",
            "data": datetime.date(2026, 12, 3),
            "rodada": RODADA,
            "trecho": f"{codigo}_{RODADA}_B01_9",
            "caso": "B01",
            "tipo_peca": tipo,
            "codigo": codigo,
            "motivo": "m",
            "classificada": regra,
            "rebaixada": "",
        }
    )


def test_formula_obrigatoria_por_elemento() -> None:
    regra = _classificacao(
        tipo="regra_do_programa", alcance="elemento", formula_obrigatoria="Termos em que"
    )
    correcao = _correcao(regra)
    achadas = revisao_trechos.violacoes(PETICAO_OK, INICIAL, _mapa(INICIAL), [correcao])
    assert [(c.id, a) for c, a in achadas] == [("K0001", "[LOCAL], [DATA]")]
    certa = PETICAO_OK.replace(
        "<!-- elemento: C08 -->\n[LOCAL], [DATA]",
        "<!-- elemento: C08 -->\nTermos em que pede deferimento.\n[LOCAL], [DATA]",
    )
    assert revisao_trechos.violacoes(certa, INICIAL, _mapa(INICIAL), [correcao]) == []
    fora_da_primeira = PETICAO_OK.replace("[LOCAL], [DATA]", "[LOCAL], [DATA]\nTermos em que")
    assert revisao_trechos.violacoes(fora_da_primeira, INICIAL, _mapa(INICIAL), [correcao])
    # Alcance elemento: vale em todo tipo que tem o elemento, e só nas partes dele.
    embargos = "embargos_declaracao"
    assert revisao_trechos.violacoes(PETICAO_EMBARGOS, embargos, _mapa(embargos), [correcao])
    so_c11 = _correcao(regra, codigo="C11")
    assert revisao_trechos.violacoes(PETICAO_EMBARGOS, embargos, _mapa(embargos), [so_c11]) == []


# 11 -----------------------------------------------------------------------


def test_orientacao_vai_no_pedido_de_redacao(amb: Ambiente) -> None:
    orientacao = _classificacao(alcance="tipo_de_peca", texto="Diga a data da consulta.")
    _reprovar_c11(amb, orientacao)
    amb.rodar(["B02", "B11"])
    estrutura = _parte(amb.pedido(f"{RODADA}_B02_v1_base_redacao_t1"), "estrutura") or ""
    assert estrutura.endswith("## Correções do revisor\n\n- K0001: Diga a data da consulta.\n")
    outra = _parte(amb.pedido(f"{RODADA}_B11_v1_base_redacao_t1"), "estrutura") or ""
    assert "Correções do revisor" not in outra
    antes = _parte(amb.pedido(f"{RODADA}_B01_v1_base_redacao_t1"), "estrutura") or ""
    assert "Correções do revisor" not in antes


# 12 -----------------------------------------------------------------------


def _conferencia_com(itens: dict[str, str]) -> Any:
    def responder(argumentos: dict[str, Any]) -> Any:
        dados = resposta_conferencia(_caso_do_pedido(argumentos))
        dados["itens"] += [
            {"item": item, "resposta": resposta, "trecho": "trecho"}
            for item, resposta in itens.items()
        ]
        return mensagem(json.dumps(dados))

    return responder


def test_pergunta_vira_item_da_conferencia(amb: Ambiente) -> None:
    pergunta = _classificacao(
        tipo="pergunta_ao_conferente", alcance="todas", texto="Os fatos citam a lei?"
    )
    _reprovar_c11(amb, pergunta)
    amb.api.conferencias += [
        _conferencia_com({"correcao_K0001": "nao_passa"}),
        _conferencia_com({"correcao_K0001": "passa"}),
    ]
    amb.rodar(["B02"])
    estrutura = _parte(amb.pedido(f"{RODADA}_B02_v1_base_conferencia_t1"), "estrutura") or ""
    assert "- correcao_K0001: Os fatos citam a lei?" in estrutura
    motivo = _parte(amb.pedido(f"{RODADA}_B02_v2_base_redacao_t1"), "motivo") or ""
    assert "conferência, item correcao_K0001: trecho" in motivo
    assert amb.desfecho("B02").situacao == "aprovada" and amb.desfecho("B02").versao == 2
    # Sem o item da pergunta, a resposta está incompleta: fora do formato.
    amb.rodar(["B03"])
    assert amb.desfecho("B03").situacao == "descartada"
    assert amb.desfecho("B03").causa == "formato"


# 13 -----------------------------------------------------------------------


def test_reconferencia_marca_a_refazer_e_retira_exemplos(amb: Ambiente) -> None:
    amb.rodar(["B01", "B03", "B11"])
    amb.api.classificacoes.append(texto(_regra()))
    _decidir(amb, "B01", {4: ("reprovo", "Os fatos não podem citar a lei.")})
    enviados = len(amb.api.enviados)
    assert _aplicar(amb) == 0
    # A classificação e, brief 036, o agente olhando o trecho violado de B03 (mantém).
    assert len(amb.api.enviados) == enviados + 2
    lista = amb.arquivos.ler_linhas(revisao_trechos.LISTA_A_REFAZER, PeticaoARefazer)
    assert [(p.rodada, p.caso, p.correcoes) for p in lista] == [
        (RODADA, "B01", ["K0001"]),
        (RODADA, "B03", ["K0001"]),
    ]
    pasta = _pasta(amb)
    nome_b03 = "B03_peticao_inicial_jec_voo_atrasado_cancelado.md"
    assert (pasta / "a_refazer" / nome_b03).is_file() and not (pasta / nome_b03).exists()
    assert (pasta / "a_refazer" / NOME_B01).is_file()
    assert (pasta / "B11_embargos_declaracao_negativacao_indevida.md").is_file()
    retirados = [e for e in _eventos(amb) if e.evento == "erro_apontado" and e.item == "K0001"]
    assert [e.exemplo for e in retirados] == [f"C11_{RODADA}_B03_4"]
    escolhidos = elementos.Banco(amb.arquivos).escolher(INICIAL, "x", _mapa(INICIAL))
    assert "C11" not in escolhidos
    resultado = (pasta / "resultado_da_revisao.md").read_text("utf-8")
    assert "- rodada b01, B03: viola K0001" in resultado
    assert "## A refazer" in (pasta / "LEIA-ME.md").read_text("utf-8")
    assert f"`a_refazer/{nome_b03}`: viola K0001" in (pasta / "LEIA-ME.md").read_text("utf-8")
    # Preparar de novo não devolve a petição a refazer para a pasta principal.
    assert principal.executar(["revisao", "--preparar", "--rodada", RODADA], amb.servicos) == 0
    assert not (pasta / nome_b03).exists()


# 14 -----------------------------------------------------------------------


def test_refazer_em_lote_leva_as_correcoes_no_motivo(amb: Ambiente) -> None:
    _reprovar_c11(amb, _regra())
    assert principal.executar(["base", "--rodada", RODADA, "--refazer"], amb.servicos) == 2
    corrigida = PETICAO_OK.replace("Lei 9.099/1995", "lei dos juizados")
    amb.api.redacoes.append(texto(resposta_redacao(corrigida)))
    assert principal.executar(["base", "--rodada", "b02", "--refazer"], amb.servicos) == 0
    motivo = _parte(amb.pedido("b02_B01_v1_base_redacao_t1"), "motivo") or ""
    assert "K0001 (regra do programa): Não cite a Lei 9.099/1995 nos fatos." in motivo
    assert amb.arquivos.existe("saida/base/b02/aprovadas/B01.md")
    assert revisao_trechos.a_refazer_abertas(amb.arquivos) == {}
    assert (_pasta(amb, "b02") / NOME_B01).is_file()
    assert (_pasta(amb, "b02") / "B01_revisao.md").is_file()
    # Lista vazia: nada a refazer, nada pedido.
    enviados = len(amb.api.enviados)
    assert principal.executar(["base", "--rodada", "b03", "--refazer"], amb.servicos) == 0
    assert len(amb.api.enviados) == enviados


def test_refazer_reprovada_de_novo_continua_na_lista(amb: Ambiente) -> None:
    _reprovar_c11(amb, _regra())
    assert principal.executar(["base", "--rodada", "b02", "--refazer"], amb.servicos) == 0
    assert (
        base.DesfechoBase.model_validate_json(
            (amb.raiz / "saida/base/b02/B01_desfecho.json").read_text("utf-8")
        ).situacao
        == "descartada"
    )
    assert revisao_trechos.a_refazer_abertas(amb.arquivos) == {(RODADA, "B01"): ["K0001"]}


# 15 -----------------------------------------------------------------------


def test_decisao_aplicada_nao_repete(amb: Ambiente) -> None:
    amb.rodar(["B01"])
    _decidir(amb, "B01", {1: ("aprovo", ""), 4: ("reprovo", "Os fatos estão vagos.")})
    assert _aplicar(amb) == 0
    eventos = _eventos(amb)
    enviados = len(amb.api.enviados)
    assert _aplicar(amb) == 0
    assert _eventos(amb) == eventos
    assert len(amb.api.enviados) == enviados
    assert len(_correcoes(amb)) == 1
    resultado = (_pasta(amb) / "resultado_da_revisao.md").read_text("utf-8")
    assert "## Trechos aprovados\n\n- nenhum novo" in resultado


# 16 -----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("respostas", "porque"),
    [
        ([recusa()], "a IA recusou a classificação"),
        ([malformada(), malformada()], "a resposta da IA veio fora do formato duas vezes"),
    ],
)
def test_recusa_na_classificacao_vira_orientacao(
    amb: Ambiente, respostas: list[Any], porque: str
) -> None:
    amb.rodar(["B01"])
    amb.api.classificacoes += respostas
    _decidir(amb, "B01", {4: ("reprovo", "Os fatos estão vagos.")})
    assert _aplicar(amb) == 0
    [correcao] = _correcoes(amb)
    assert correcao.classificada.tipo == "orientacao_ao_redator"
    assert correcao.classificada.texto == "Os fatos estão vagos."
    assert correcao.rebaixada == porque
    resultado = (_pasta(amb) / "resultado_da_revisao.md").read_text("utf-8")
    assert f"virou orientação ao redator: {porque}" in resultado


# Brief 041 ----------------------------------------------------------------


def _bloco_do_trecho(amb: Ambiente, caso: str, trecho: str, rodada: str = RODADA) -> str:
    """O bloco do trecho no formulário, do título ao título seguinte."""
    formulario = (_pasta(amb, rodada) / f"{caso}_revisao.md").read_text("utf-8")
    [bloco] = [b for b in formulario.split("### Trecho ") if f"<!-- trecho: {trecho} -->" in b]
    return bloco


def _escrever(
    amb: Ambiente,
    caso: str,
    trecho: str,
    decisao: str,
    motivo: str = "",
    versao: str = "",
    rodada: str = RODADA,
) -> None:
    """Escreve no formulário à mão, sem as conferências da página."""
    caminho = _pasta(amb, rodada) / f"{caso}_revisao.md"
    antigo = _bloco_do_trecho(amb, caso, trecho, rodada)
    cabeca, _, _ = antigo.rpartition("Decisão:")
    novo = f"{cabeca}Decisão: {decisao}\nMotivo: {motivo}\nVersão correta: {versao}\n\n"
    caminho.write_text(caminho.read_text("utf-8").replace(antigo, novo), "utf-8")


def _salvar(amb: Ambiente, decisao: str, motivo: str = "", versao: str = "") -> None:
    revisao_trechos.salvar_decisao(amb.arquivos, RODADA, "B01", C11_B01, decisao, motivo, versao)


def _oferecidos_c11(amb: Ambiente) -> list[str]:
    escolhidos = elementos.Banco(amb.arquivos).escolher(INICIAL, "outra", _mapa(INICIAL))
    return [e.id for e in escolhidos.get("C11", [])]


# A1


def test_bloco_com_erro_continua_no_formulario_regravado(amb: Ambiente) -> None:
    amb.rodar(["B01"])
    base.rodar("b02", ["B03"], amb.servicos)
    c12 = "C12_b02_B03_5"
    _escrever(amb, "B03", c12, "reprovado", "O fundamento\nestá raso.", "Outro texto.", "b02")
    amb.api.atualizacoes.append(
        texto({"decisao": "atualiza", "trecho_novo": "Fatos novos.", "justificativa": "j"})
    )
    _decidir(amb, "B01", {4: ("reprovo", "Os fatos estão vagos.")})
    assert _aplicar(amb) == 0
    formulario = (_pasta(amb, "b02") / "B03_revisao.md").read_text("utf-8")
    assert "Fatos novos." in formulario  # o formulário foi regravado
    assert (
        "Decisão: reprovado\nMotivo: O fundamento\nestá raso.\nVersão correta: Outro texto.\n"
        in _bloco_do_trecho(amb, "B03", c12, "b02")
    )
    # O erro continua sendo acusado ao aplicar, e nada é aplicado.
    argumentos = ["revisao", "--aplicar", "--rodada", "b02"]
    assert principal.executar(argumentos, amb.servicos, lambda pergunta: "s") == 2


def test_clique_sobre_bloco_com_erro_mantem_o_texto(amb: Ambiente) -> None:
    amb.rodar(["B01"])
    _escrever(amb, "B01", C11_B01, "reprovado", "Os fatos estão vagos.", "Texto certo.")
    _salvar(amb, "aprovo")
    bloco = _bloco_do_trecho(amb, "B01", C11_B01)
    assert "Decisão: aprovo\nMotivo: Os fatos estão vagos.\nVersão correta: Texto certo." in bloco


def test_bloco_sem_a_linha_decisao_nao_perde_o_texto(amb: Ambiente) -> None:
    amb.rodar(["B01"])
    caminho = _pasta(amb) / "B01_revisao.md"
    antigo = _bloco_do_trecho(amb, "B01", C11_B01)
    novo = antigo.replace("Decisão: \nMotivo: ", "Motivo: Os fatos estão vagos.")
    caminho.write_text(caminho.read_text("utf-8").replace(antigo, novo), "utf-8")
    revisao_trechos.atualizar_pasta(RODADA, "B01", amb.servicos)
    bloco = _bloco_do_trecho(amb, "B01", C11_B01)
    assert bloco.count("descobriu em [DATA DA CONSULTA]") == 1
    assert "Motivo: Os fatos estão vagos." in bloco


# A3


def test_reprovar_depois_de_aprovado_e_aplicado(amb: Ambiente) -> None:
    amb.rodar(["B01"])
    _salvar(amb, "aprovo")
    assert _aplicar(amb) == 0
    amb.api.classificacoes.append(texto(_regra()))
    _salvar(amb, "reprovo", "Os fatos não podem citar a lei.")
    assert _aplicar(amb) == 0
    [correcao] = _correcoes(amb)
    # O próprio trecho, aprovado antes, não conta como aprovado contra a regra nova.
    assert correcao.classificada.tipo == "regra_do_programa" and correcao.rebaixada == ""
    [pedido] = amb.pedidos("*_classificar_correcao_t1.json")
    conteudo = _parte(amb.pedido(Path(pedido).stem), "conteudo") or ""
    assert conteudo.endswith("aprovados pelo revisor\n\n(nenhum)\n")
    assert not elementos.Banco(amb.arquivos).historico(C11_B01).oferecido
    assert C11_B01 not in _oferecidos_c11(amb)


def test_desfazer_aprovacao_aplicada(amb: Ambiente) -> None:
    amb.rodar(["B01"])
    _salvar(amb, "aprovo")
    assert _aplicar(amb) == 0
    assert elementos.Banco(amb.arquivos).historico(C11_B01).aprovado
    _salvar(amb, "")
    assert _aplicar(amb) == 0
    assert _eventos(amb)[-1].evento == "decisao_desfeita"
    historico = elementos.Banco(amb.arquivos).historico(C11_B01)
    assert not historico.aprovado and not historico.reprovado and historico.oferecido
    resultado = (_pasta(amb) / "resultado_da_revisao.md").read_text("utf-8")
    assert f"- B01, trecho 4 (`{C11_B01}`): a aprovação foi desfeita" in resultado
    base.rodar("b02", ["B03"], amb.servicos)
    conteudo = _parte(amb.pedido("b02_B03_v1_base_redacao_t1"), "conteudo") or ""
    assert C11_B01 in conteudo and elementos.MODELO_APROVADO not in conteudo


def test_ultima_decisao_vale_na_ida_e_na_volta(amb: Ambiente) -> None:
    amb.rodar(["B01"])
    _salvar(amb, "reprovo", "Os fatos estão vagos.")
    assert _aplicar(amb) == 0
    assert C11_B01 not in _oferecidos_c11(amb)
    _salvar(amb, "aprovo")
    assert _aplicar(amb) == 0
    assert C11_B01 in _oferecidos_c11(amb)
    # A correção criada pela reprovação continua valendo, e o resultado diz isso.
    resultado = (_pasta(amb) / "resultado_da_revisao.md").read_text("utf-8")
    assert "K0001 continua valendo" in resultado
    _salvar(amb, "reprovo")  # o motivo é o mesmo, que ficou no formulário
    classificadas = _classificacoes_enviadas(amb)
    assert _aplicar(amb) == 0
    assert C11_B01 not in _oferecidos_c11(amb)
    assert len(_correcoes(amb)) == 1 and _classificacoes_enviadas(amb) == classificadas


def test_reprovar_de_novo_com_outro_motivo_cria_outra_correcao(amb: Ambiente) -> None:
    amb.rodar(["B01"])
    _salvar(amb, "reprovo", "Os fatos estão vagos.")
    assert _aplicar(amb) == 0
    _salvar(amb, "aprovo")
    assert _aplicar(amb) == 0
    _salvar(amb, "reprovo", "Falta a data da consulta.")
    assert _aplicar(amb) == 0
    assert [c.motivo for c in _correcoes(amb)] == [
        "Os fatos estão vagos.",
        "Falta a data da consulta.",
    ]
    enviado = json.dumps(
        [
            a
            for a in amb.api.enviados
            if "padrao_proibido" in a["output_config"]["format"]["schema"]["properties"]
        ][-1],
        ensure_ascii=False,
    )
    assert "Falta a data da consulta." in enviado


def test_peticao_reprovada_inteira_nao_volta_pelo_formulario(amb: Ambiente) -> None:
    amb.rodar(["B01"])
    _salvar(amb, "aprovo")
    assert _aplicar(amb) == 0
    argumentos = ["base", "--rodada", RODADA, "--reprovar", "B01", "--motivo", "tese errada"]
    assert principal.executar(argumentos, amb.servicos, lambda pergunta: "s") == 0
    eventos = _eventos(amb)
    assert _aplicar(amb) == 0
    assert _eventos(amb) == eventos
    assert not elementos.Banco(amb.arquivos).historico(C11_B01).oferecido


def test_motivo_mudado_depois_de_aplicado_avisa(
    amb: Ambiente, capsys: pytest.CaptureFixture[str]
) -> None:
    amb.rodar(["B01"])
    _salvar(amb, "reprovo", "Os fatos estão vagos.")
    assert _aplicar(amb) == 0
    capsys.readouterr()
    assert _aplicar(amb) == 0
    assert "não foi aplicado" not in capsys.readouterr().out  # nada mudou: nenhum aviso
    _salvar(amb, "reprovo", "Falta a data da consulta.", "Outro texto.")
    enviados, eventos = len(amb.api.enviados), _eventos(amb)
    estimativa = revisao_trechos.estimar(RODADA, amb.servicos)
    assert estimativa.decisoes == 0
    [aviso] = estimativa.avisos
    assert "B01, trecho 4" in aviso and "não foi aplicado" in aviso
    assert _aplicar(amb) == 0
    assert aviso in capsys.readouterr().out
    assert len(amb.api.enviados) == enviados and _eventos(amb) == eventos
    assert "Falta a data da consulta." in _bloco_do_trecho(amb, "B01", C11_B01)


def test_formulario_refeito_do_zero_nao_desfaz_o_que_foi_aplicado(amb: Ambiente) -> None:
    amb.rodar(["B01"])
    _salvar(amb, "aprovo")
    assert _aplicar(amb) == 0
    (_pasta(amb) / "B01_revisao.md").unlink()
    revisao_trechos.preparar(RODADA, amb.servicos)
    eventos = _eventos(amb)
    assert _aplicar(amb) == 0
    assert _eventos(amb) == eventos
    assert "Decisão: aprovo" in _bloco_do_trecho(amb, "B01", C11_B01)
