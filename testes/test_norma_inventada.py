"""Teste de aceite do brief 047: norma que não se confirma na tabela conferida não entra na
fábrica, por porta nenhuma. A tabela é a de verdade; a API é a falsa."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from fabrica import elementos, revisao_trechos
from fabrica.comum.arquivos import Arquivos
from fabrica.comum.formatos import MapaTipo, TabelaNormas
from fabrica.conferencia import citacoes
from testes import test_revisao_fabrica as da_fabrica
from testes import test_revisao_trechos as da_base
from testes.test_base import PETICAO_OK, RODADA, Ambiente, resposta_redacao, texto
from testes.test_integracao import INICIAL, MAN, Integracao
from testes.test_interface import C11_B01, Pagina, _decisao
from testes.test_publicacao import publicar, responder
from testes.test_revisao import base_da_rodada, gravar_amostras, peca, rodada

__all__ = ["base_da_rodada", "rodada"]

RAIZ = Path(__file__).resolve().parent.parent
NORMAS = citacoes.normas(Arquivos(RAIZ))
INVENTADA = "Aplica-se a Súmula 9.999 do STJ."
RECUSA = "Não gravei: a norma Súmula 9.999 não está na lista conferida."


@pytest.fixture
def amb(tmp_path: Path) -> Ambiente:
    return Ambiente(tmp_path)


def regras_de(texto_: str) -> set[str]:
    return {d.regra for d in NORMAS.conferir(texto_).item.divergencias}


def resposta(texto_: str) -> str:
    return NORMAS.conferir(texto_).item.resposta


# 1 a 4: o leitor ------------------------------------------------------------


@pytest.mark.parametrize(
    ("texto_", "regra"),
    [
        ("Aplica-se a Súmula 9.999 do STJ e o Tema 1.043 do STF.", citacoes.FORA_DA_TABELA),
        ("Incide a Súmula Vinculante 11.", citacoes.FORA_DA_TABELA),
        ("Conforme a OJ 1 da SDI-1 do TST.", citacoes.FORA_DA_TABELA),
        ("Aplica-se o REsp 1.340.553 e a ADI 4.296.", citacoes.FORA_DA_TABELA),
        ("Aplica-se a Lei 99.999/2030.", citacoes.FORA_DA_TABELA),
        ("A Medida Provisória 9.999/2026 determina.", citacoes.FORA_DA_TABELA),
        ("A Resolução 999 do Banco Central obriga.", citacoes.FORA_DA_TABELA),
        ("O Enunciado 999 do FONAJE dispõe.", citacoes.FORA_DA_TABELA),
        (
            "Conforme jurisprudência pacífica do STJ, o banco responde.",
            citacoes.FORA_DA_TABELA,
        ),
        ("O art. 300, inciso XV, do CPC autoriza.", citacoes.SEM_INCISO),
        ("O art. 6º, XXX, do CDC garante.", citacoes.SEM_INCISO),
        ("Aplica-se o art. 5º da Lei 99.999/2030.", citacoes.FORA_DA_TABELA),
        ("Nos termos do art. 12 do Decreto 77.777/2031.", citacoes.FORA_DA_TABELA),
        ("O art. 400 da CLT prevê.", citacoes.FORA_DA_TABELA),
        ("Conforme o art. 999.", citacoes.SEM_LEI),
        ("arts. 855-B a 855-E da CLT", citacoes.FORA_DA_TABELA),
        ("arts. 5º a 2º do CPC", citacoes.SEM_LEI),
        ("A Lei 8.078/1991 rege o caso.", citacoes.FORA_DA_TABELA),
    ],
)
def test_norma_que_nao_se_confirma_reprova(texto_: str, regra: str) -> None:
    assert resposta(texto_) == "nao_passa"
    assert regra in regras_de(texto_)


def test_paragrafo_fora_da_tabela_continua_reprovando() -> None:
    assert resposta("O art. 300, § 9º, do CPC autoriza.") == "nao_passa"


@pytest.mark.parametrize(
    "texto_",
    [
        "O art. 300 do CPC autoriza.",
        "A Lei 9.099/1995 rege o caso.",
        "A Lei nº 8.078, de 11 de setembro de 1990, rege o caso.",
        "o tema da causa",
        "o enunciado da questão",
        "a jurisprudência não foi citada",
        "<!-- elemento: C12 -->\nO autor pede [Súmula 9.999 do STJ].",
    ],
)
def test_o_que_esta_na_tabela_e_palavra_comum_passam(texto_: str) -> None:
    assert resposta(texto_) == "passa", regras_de(texto_)


def test_mencao_tem_o_trecho_e_a_posicao() -> None:
    texto_ = f"O autor pede. {INVENTADA}"
    [mencao] = citacoes.fora_da_lista(texto_, NORMAS.tabela, NORMAS.formas)
    assert mencao.trecho == "Súmula 9.999"
    assert texto_[mencao.posicao :].startswith(mencao.trecho)


def test_intervalo_com_letra_vira_cada_artigo() -> None:
    [clt] = [d for d in _diplomas_com_clt() if d.id == "clt"]
    lidas = citacoes.ler("arts. 855-B a 855-E da CLT", [clt]).resolvidas
    assert [c.artigo for c in lidas] == ["855-B", "855-C", "855-D", "855-E"]
    for ruim in ("arts. 855-B a 856-E da CLT", "arts. 855-E a 855-B da CLT"):
        leitura = citacoes.ler(ruim, [clt])
        assert leitura.resolvidas == () and len(leitura.nao_resolvidas) == 1, ruim


def _diplomas_com_clt() -> list[Any]:
    modelo = NORMAS.tabela.diplomas[0]
    return [modelo.model_copy(update={"id": "clt", "nome": "CLT", "formas": ["CLT"]})]


# 5: a correção na página -----------------------------------------------------


def _versao_no_formulario(amb: Ambiente, caso: str = "B01") -> str:
    caminho = amb.raiz / "peticoes_para_aprovar" / RODADA / f"{caso}_revisao.md"
    return caminho.read_text("utf-8")


def test_correcao_com_norma_inventada_nao_e_gravada_e_as_outras_sao(amb: Ambiente) -> None:
    amb.rodar(["B01"])
    pagina = Pagina(amb)
    antes = _versao_no_formulario(amb)
    status, dados = pagina.post("/api/decisao", _decisao(versao=INVENTADA))
    assert (status, dados["erro"]) == (400, RECUSA)
    assert _versao_no_formulario(amb) == antes
    certa = _decisao(trecho=f"C12_{RODADA}_B01_5", versao="A cobrança é indevida.")
    assert pagina.post("/api/decisao", certa)[0] == 200
    gravado = _versao_no_formulario(amb)
    assert "A cobrança é indevida." in gravado and "9.999" not in gravado
    pagina.fechar()


def test_artigo_sem_o_nome_da_lei_nao_impede_a_correcao(amb: Ambiente) -> None:
    amb.rodar(["B01"])
    pagina = Pagina(amb)
    versao = "Os fatos seguem o art. 319."
    assert pagina.post("/api/decisao", _decisao(versao=versao))[0] == 200
    assert versao in _versao_no_formulario(amb)
    pagina.fechar()


def test_correcao_escrita_direto_no_formulario_tambem_nao_vale(amb: Ambiente) -> None:
    amb.rodar(["B01"])
    revisao_trechos.salvar_decisao(
        amb.arquivos, RODADA, "B01", C11_B01, "reprovo", "", "Os fatos, com clareza."
    )
    outro = f"C12_{RODADA}_B01_5"
    revisao_trechos.salvar_decisao(
        amb.arquivos, RODADA, "B01", outro, "reprovo", "", "A cobrança é indevida."
    )
    caminho = amb.raiz / "peticoes_para_aprovar" / RODADA / "B01_revisao.md"
    escrito = caminho.read_text("utf-8").replace("Os fatos, com clareza.", INVENTADA)
    caminho.write_text(escrito, "utf-8")
    assert da_base._aplicar(amb) == 0
    corrigidos = {e.texto for e in elementos.Banco(amb.arquivos).exemplos() if e.origem == "pessoa"}
    assert corrigidos == {"A cobrança é indevida."}


def test_correcao_na_peticao_do_ensaio(base_da_rodada: Path, tmp_path: Path) -> None:  # noqa: F811
    amb = da_fabrica._copiar(base_da_rodada, tmp_path / "fabrica")
    alvo = da_fabrica.peca(MAN)
    pagina = Pagina(amb, "e01")
    exposicao = next(t for t in da_fabrica.trechos(pagina, "e01", alvo) if t["codigo"] == "K27")
    pedido = _decisao(rodada="e01", id=alvo, trecho=exposicao["trecho"], versao=INVENTADA)
    antes = da_fabrica.formulario(amb, alvo).read_text("utf-8")
    status, dados = pagina.post("/api/decisao", pedido)
    assert (status, dados["erro"]) == (400, RECUSA)
    assert da_fabrica.formulario(amb, alvo).read_text("utf-8") == antes
    assert pagina.post("/api/decisao", {**pedido, "versao": da_fabrica.VERSAO})[0] == 200
    pagina.fechar()


# 6: o banco de exemplos --------------------------------------------------------


def _mapa(amb: Ambiente, tipo: str = INICIAL) -> MapaTipo:
    return elementos.mapa_do_tipo(elementos.ler_mapa(amb.arquivos), tipo)


def test_exemplo_com_norma_inventada_nao_entra_no_banco(amb: Ambiente) -> None:
    amb.rodar(["B01"])
    banco = elementos.Banco(amb.arquivos)
    modelo = banco.exemplo(C11_B01)
    assert modelo is not None
    for origem in ("ia_forte", "pessoa"):
        novo = modelo.model_copy(
            update={"id": f"C11_{RODADA}_B09_4", "texto": INVENTADA, "origem": origem}
        )
        with pytest.raises(elementos.NormaForaDaLista, match="Súmula 9.999"):
            banco.gravar_exemplo(novo)
        assert banco.exemplo(novo.id) is None
    sem_lei = novo.model_copy(update={"texto": "Conforme o art. 319."})
    assert banco.gravar_exemplo(sem_lei)  # só reprova petição nova


def test_exemplo_antigo_com_norma_inventada_fica_fora_do_pedido(amb: Ambiente) -> None:
    amb.rodar(["B01"])
    caminho = amb.raiz / elementos.Banco.caminho(C11_B01)
    exemplo = elementos.Banco(amb.arquivos).exemplo(C11_B01)
    assert exemplo is not None
    escolhidos = elementos.Banco(amb.arquivos).escolher(INICIAL, "x", _mapa(amb), amb.numeros)
    assert C11_B01 in {e.id for e in escolhidos["C11"]}
    caminho.write_text(
        exemplo.model_copy(update={"texto": INVENTADA}).model_dump_json(indent=2), "utf-8"
    )
    escolhidos = elementos.Banco(amb.arquivos).escolher(INICIAL, "x", _mapa(amb), amb.numeros)
    assert C11_B01 not in {e.id for e in escolhidos.get("C11", [])}
    amb.rodar(["B02"])
    pedidos = [amb.arquivos.ler_texto(c) for c in amb.pedidos(f"{RODADA}_B02_*")]
    assert pedidos and not any("9.999" in p for p in pedidos)


def test_peticao_nova_com_norma_inventada_e_refeita(amb: Ambiente) -> None:
    ruim = PETICAO_OK.replace("A cobrança de dívida", f"{INVENTADA} A cobrança de dívida")
    amb.api.redacoes.append(texto(resposta_redacao(ruim)))
    amb.rodar(["B01"])
    assert amb.desfecho("B01").versao == 2
    assert not any("9.999" in e.texto for e in elementos.Banco(amb.arquivos).exemplos())
    for aprovada in (amb.raiz / "peticoes_para_aprovar").rglob("B01*"):
        assert "9.999" not in aprovada.read_text("utf-8")


# 7: a publicação ------------------------------------------------------------------


@pytest.mark.parametrize("problema", [INVENTADA, "Conforme o art. 999."])
def test_publicacao_le_o_texto_final_de_novo(
    rodada: Integracao,  # noqa: F811
    capsys: pytest.CaptureFixture[str],
    problema: str,
) -> None:
    responder(rodada)
    rascunho = rodada.raiz / f"saida/rascunhos/{peca(6)}_v1.md"
    rascunho.write_text(rascunho.read_text("utf-8") + f"\n{problema}\n", "utf-8")
    conferencia = rodada.arquivos.ler_texto(f"saida/conferencias/{peca(6)}_v1.json")
    assert '"aprovada"' in conferencia
    assert publicar(rodada) == 1
    aviso = capsys.readouterr().err
    assert f"{peca(6)}_v1 não foi publicada" in aviso
    assert ("Súmula 9.999" if problema == INVENTADA else "art. 999") in aviso
    pasta = f"saida/pacotes/{MAN}"
    assert not rodada.existe(f"{pasta}/{peca(6)}_v1.md")
    assert rodada.existe(f"{pasta}/{peca(5)}_v1.md")  # as outras saem
    assert peca(6) not in rodada.arquivos.ler_texto(f"{pasta}/indice_r01.md")


# 8: a cópia com erro plantado ---------------------------------------------------------


def test_copia_com_erro_nao_chega_a_banco_aprovacao_nem_publicacao(
    rodada: Integracao,  # noqa: F811
) -> None:
    responder(rodada)
    copias = gravar_amostras(rodada)
    for nome in copias:
        caminho = rodada.raiz / f"saida/erros/{nome}.md"
        caminho.write_text(caminho.read_text("utf-8") + f"\n{INVENTADA}\n", "utf-8")
    assert publicar(rodada) == 0
    for pasta in ("saida/pacotes", "saida/banco_exemplos", "peticoes_para_aprovar"):
        for arquivo in (rodada.raiz / pasta).rglob("*"):
            if arquivo.is_file():
                assert not any(nome in arquivo.name for nome in copias), arquivo
                assert b"9.999" not in arquivo.read_bytes(), arquivo


# 9: o que a IA recebe ------------------------------------------------------------------


def test_pedido_sem_fundamento_e_pagina_com_a_ficha_inteira(amb: Ambiente) -> None:
    amb.rodar(["B01"])
    for nome in amb.pedidos():
        assert "- Fundamento:" not in amb.arquivos.ler_texto(nome), nome
    catalogo = elementos.ler_catalogo_gravado(amb.arquivos)
    c11 = next(e for e in catalogo.elementos if e.codigo == "C11")
    assert c11.fundamento  # o catálogo, que a página lê, continua completo
    html = Pagina(amb).get("/")
    assert '["fundamento", "Fundamento"]' in html


def test_frase_com_norma_de_fora_sai_da_ficha_e_as_outras_ficam() -> None:
    catalogo = elementos.ler_catalogo_gravado(Arquivos(RAIZ))
    modelo = next(e for e in catalogo.elementos if e.codigo == "C11")
    trocado = modelo.model_copy(
        update={
            "consequencia": "Aplica-se a Súmula 9.999 do STJ.",
            "erros_comuns": "Contar fora de ordem. Citar a Lei 99.999/2030. Omitir a data.",
        }
    )
    outros = [trocado if e.codigo == "C11" else e for e in catalogo.elementos]
    ficha = elementos.ficha_do_elemento(
        "C11", catalogo.model_copy(update={"elementos": outros}), NORMAS
    )
    assert "Consequência da falta" not in ficha and "99.999" not in ficha
    assert "Contar fora de ordem." in ficha and "Omitir a data." in ficha


def test_fichas_de_todos_os_elementos_sem_norma_nessas_linhas() -> None:
    catalogo = elementos.ler_catalogo_gravado(Arquivos(RAIZ))
    for e in catalogo.elementos:
        for linha in elementos.ficha_do_elemento(e.codigo, catalogo, NORMAS).split("\n"):
            if linha.startswith(("- Consequência", "- Erros comuns")):
                assert resposta(linha) == "passa", (e.codigo, linha)


# As instruções e a I08 -----------------------------------------------------------------


def test_instrucoes_proibem_inventar_norma() -> None:
    for nome in ("base_redacao", "redacao", "atualizar_trecho"):
        lida = (RAIZ / f"instrucoes/{nome}.md").read_text("utf-8")
        assert "É proibido inventar norma." in lida, nome
    i08 = next(
        e for e in elementos.ler_catalogo_gravado(Arquivos(RAIZ)).elementos if e.codigo == "I08"
    )
    assert "212" not in i08.fundamento + i08.erros_comuns


def test_tabela_de_verdade_se_confirma_a_si_mesma() -> None:
    """Cada dispositivo da tabela, citado pelo nome da lei, passa."""
    tabela = Arquivos(RAIZ).ler_json(citacoes.TABELA, TabelaNormas)
    nomes = {d.id: d.nome for d in tabela.diplomas}
    for d in tabela.dispositivos:
        parte = "" if d.paragrafo == "caput" else f", {d.paragrafo}"
        citado = f"Conforme o art. {d.artigo}{parte}, do {nomes[d.diploma]}."
        assert resposta(citado) == "passa", citado
