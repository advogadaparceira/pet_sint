"""Teste de aceite do brief 062, seção 4: o conserto no banco, a ficha nova e o desfazer."""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

import pytest

from campos.mapa import ler_banco
from fabrica import acervo, propagacao
from fabrica.comum.arquivos import Arquivos
from fabrica.comum.formatos import Propagacao
from testes.apoio_acervo import classificada, impressoes, situacoes, texto_atual
from testes.test_atualizacao import _aplicar, _decidir, _Sempre
from testes.test_base import texto, triagem
from testes.test_citacao_completa import _levar
from testes.test_conserto_montar import (
    CONSERTO,
    FATOS,
    Oficina,
    amb,
    com_problemas,
    da_ficha,
    do_caixa,
    escrita,
    oficina,
    por,
    problema,
    troca,
)
from testes.test_interface import Pagina, _numeros
from testes.test_revisao_lotes import Queda

__all__ = ["amb", "oficina"]
ID = "L06_034"
VERSOES, FICHAS = "saida/acervo/versoes", "saida/acervo/fichas"


def _peticao(oficina: Oficina, id_: str = ID) -> acervo.Peticao:
    return acervo.ler(oficina.amb.servicos).peticoes[id_]


def _preparar(oficina: Oficina, resposta: dict[str, Any] = CONSERTO) -> acervo.Peticao:
    do_caixa(oficina.lotes)
    com_problemas(oficina.lotes, problema(ID))
    oficina.ia.escritas[ID] = [resposta]
    return _peticao(oficina)


# o que é gravado ----------------------------------------------------------------------------


def test_uma_versao_por_trecho_e_a_ficha_numerada(oficina: Oficina) -> None:
    _preparar(oficina)
    antes = impressoes(oficina.lotes.raiz)
    assert oficina.rodar("graves") == 0
    raiz = oficina.amb.raiz
    assert sorted(c.name for c in (raiz / VERSOES).glob("*.json")) == [
        f"{ID}_r2.json",
        f"{ID}_r3.json",
    ]
    ficha = json.loads((raiz / FICHAS / f"{ID}_f2.json").read_text("utf-8"))
    assert (ficha["causa"], ficha["numero"]) == ("P0001", 2) and ficha["data"]
    assert ficha["antiga"]["pedidos"][0] == "Devolução de R$ 3.150,00"
    assert ficha["nova"]["pedidos"][0] == "Devolução de R$ 6.510,00"
    p = _peticao(oficina)
    assert (p.numero, p.numero_da_ficha) == (3, 2)
    assert impressoes(oficina.lotes.raiz) == antes
    [(causa, itens)] = propagacao.resultado(oficina.amb.servicos)
    assert (causa.id, causa.nome) == ("P0001", "Erros confirmados na revisão dos lotes")
    assert [(i.peticao, i.parte, i.situacao) for i in itens] == [
        (ID, 0, "mudou"),
        (ID, 3, "mudou"),
        (ID, 5, "mudou"),
    ]
    assert itens[0].antes == "pedidos:\n- Devolução de R$ 3.150,00"
    assert itens[0].depois == "pedidos:\n- Devolução de R$ 6.510,00"


def test_quem_le_o_banco_recebe_a_ficha_corrigida(oficina: Oficina) -> None:
    com_norma = escrita(
        ficha=[
            da_ficha("normas", "", "CPC, art. 300"),
            da_ficha("situacao_de_fato", "Operadora", "Operador"),
        ]
    )
    do_caixa(oficina.lotes)
    com_problemas(oficina.lotes, problema(ID, correcao="Citar o art. 300 do CPC."))
    oficina.ia.escritas[ID] = [com_norma]
    assert oficina.rodar("graves") == 0
    p = _peticao(oficina)
    assert p.normas[-1] == "CPC, art. 300" and p.numero == 1
    assert "Operador de caixa" in p.ficha and "Operador de caixa" in p.ficha_inteira
    dos_campos = ler_banco(oficina.amb.servicos)[0][ID]
    assert "Operador de caixa" in str(dos_campos.ficha)


def test_a_ficha_do_lote_que_muda_depois_tira_a_peticao_do_alcance(oficina: Oficina) -> None:
    _preparar(oficina)
    oficina.rodar("graves")
    caminho = oficina.lotes.raiz / "lote_01" / f"{ID}.json"
    caminho.write_text(caminho.read_text("utf-8").replace("Operadora", "Caixa"), "utf-8")
    banco = acervo.ler(oficina.amb.servicos)
    assert ID not in banco.peticoes and dict(banco.fora)[ID] == acervo.MUDOU


# 7 ------------------------------------------------------------------------------------------


def _cair_na(monkeypatch: pytest.MonkeyPatch, qual: int, depois: bool) -> Callable[[], None]:
    """Uma queda na gravação de número `qual` das versões e da ficha."""
    normal, feitas = Arquivos.gravar_json, []

    def gravar(self: Arquivos, relativo: str, modelo: Any) -> Any:
        if not relativo.startswith((VERSOES, FICHAS)):
            return normal(self, relativo, modelo)
        feitas.append(relativo)
        if len(feitas) == qual and not depois:
            raise Queda
        feito = normal(self, relativo, modelo)
        if len(feitas) == qual:
            raise Queda
        return feito

    monkeypatch.setattr(Arquivos, "gravar_json", gravar)
    return lambda: monkeypatch.setattr(Arquivos, "gravar_json", normal)


@pytest.mark.parametrize("qual", [1, 2, 3])
def test_queda_no_meio_nao_deixa_conserto_pela_metade(
    oficina: Oficina, monkeypatch: pytest.MonkeyPatch, qual: int
) -> None:
    antes = _preparar(oficina)
    levantar = _cair_na(monkeypatch, qual, depois=False)
    with pytest.raises(Queda):
        oficina.rodar("graves")
    levantar()
    no_meio = _peticao(oficina)
    assert (no_meio.texto, no_meio.ficha_inteira) == (antes.texto, antes.ficha_inteira)
    pagos = len(oficina.ia.pedidos)
    assert oficina.rodar("graves") == 0
    assert len(oficina.ia.pedidos) == pagos
    depois = _peticao(oficina)
    assert "**R$ 6.510,00**" in depois.texto and "causa é de R$ 6.510,00" in depois.texto
    assert "Devolução de R$ 6.510,00" in depois.ficha_inteira
    propagacao.desfazer("P0001", oficina.amb.servicos, ID)
    assert _peticao(oficina).texto == antes.texto


def test_queda_depois_da_ultima_versao_nao_paga_de_novo(
    oficina: Oficina, monkeypatch: pytest.MonkeyPatch
) -> None:
    _preparar(oficina)
    levantar = _cair_na(monkeypatch, 3, depois=True)
    with pytest.raises(Queda):
        oficina.rodar("graves")
    levantar()
    pagos, texto_novo = len(oficina.ia.pedidos), texto_atual(oficina.amb, ID)
    assert "R$ 6.510,00" in texto_novo and oficina.resultados() == {}
    assert oficina.rodar("tudo") == 0
    assert len(oficina.ia.pedidos) == pagos
    assert oficina.resultados()[ID].situacao == "consertada"
    assert texto_atual(oficina.amb, ID) == texto_novo


# 8 ------------------------------------------------------------------------------------------


def test_desfazer_nesta_devolve_a_peticao_inteira_letra_por_letra(oficina: Oficina) -> None:
    antes = _preparar(oficina)
    por(oficina.lotes, "L06_035", ("C11", FATOS))
    outro = escrita(troca("por dez meses", "por onze meses"))
    com_problemas(oficina.lotes, problema(ID), problema("L06_035", FATOS))
    oficina.ia.escritas["L06_035"] = [outro]
    assert oficina.rodar("graves") == 0
    depois = _peticao(oficina)
    pagina = Pagina(oficina.amb)
    try:
        [causa] = pagina.get("/api/propagacao")["causas"]
        assert causa["causa"] == "P0001" and causa["inteira"] is True
        assert causa["contas"] == {"conteudo": 2}
        alvo = {"causa": "P0001", "peticao": ID, "parte": 5}
        assert pagina.post("/api/desfazer", alvo)[0] == 200
        assert pagina.esperar()["erro"] is None
        volta = _peticao(oficina)
        assert volta.texto == antes.texto
        assert json.loads(volta.ficha_inteira) == json.loads(antes.ficha_inteira)
        assert volta.normas == antes.normas
        assert "onze meses" in texto_atual(oficina.amb, "L06_035")
        pagos = len(oficina.ia.pedidos)
        assert oficina.rodar("tudo") == 0  # desfeita pelo responsável: não volta sozinha
        assert len(oficina.ia.pedidos) == pagos and _peticao(oficina).texto == antes.texto
        assert pagina.post("/api/refazer", alvo)[0] == 200
        assert pagina.esperar()["erro"] is None
    finally:
        pagina.fechar()
    de_novo = _peticao(oficina)
    assert (de_novo.texto, json.loads(de_novo.ficha_inteira)) == (
        depois.texto,
        json.loads(depois.ficha_inteira),
    )


def test_outra_correcao_por_cima_num_trecho_segura_a_peticao_inteira(oficina: Oficina) -> None:
    _preparar(oficina)
    oficina.rodar("graves")
    banco = acervo.ler(oficina.amb.servicos)
    p = banco.peticoes[ID]
    trecho = p.trecho(5)
    assert trecho is not None
    banco.trocar(p, trecho, trecho.texto + " Outra.", "K0009", "resposta")
    antes = _peticao(oficina)
    volta = propagacao.desfazer("P0001", oficina.amb.servicos)
    assert volta.mudadas == [] and [x for x, _ in volta.nao_mudadas] == [ID]
    assert _peticao(oficina).texto == antes.texto
    assert _peticao(oficina).numero_da_ficha == 2


def test_a_regra_das_citacoes_antes_e_depois_do_conserto(oficina: Oficina) -> None:
    """Com a `F0002` aplicada antes, o desfazer devolve o texto já completo; aplicada depois, o
    desfazer do conserto não tira o número da lei."""
    antes = _preparar(oficina)
    assert "(art. 852-B, I, da CLT)." in antes.texto
    oficina.rodar("graves")
    _levar(oficina.amb)
    assert "art. 462 da CLT – Decreto-Lei 5.452/43" in texto_atual(oficina.amb, ID)
    propagacao.desfazer("P0001", oficina.amb.servicos, ID)
    volta = _peticao(oficina)
    assert "R$ 6.510,00" not in volta.texto + volta.ficha_inteira
    assert "art. 462 da CLT – Decreto-Lei 5.452/43" in volta.texto


def test_o_conserto_por_cima_da_regra_volta_ao_texto_ja_completo(oficina: Oficina) -> None:
    _preparar(oficina)
    _levar(oficina.amb)
    antes = texto_atual(oficina.amb, ID)
    completa = "(art. 852-B, I, da CLT – Decreto-Lei 5.452/43)"
    assert completa in antes
    assert oficina.rodar("graves") == 0
    assert f"R$ 6.510,00 {completa}" in texto_atual(oficina.amb, ID)
    propagacao.desfazer("P0001", oficina.amb.servicos)
    assert texto_atual(oficina.amb, ID) == antes


# 9 ------------------------------------------------------------------------------------------


def _com_k0001(oficina: Oficina, leitura: str) -> None:
    """Uma correção do responsável lida pela API, que não mudou nada nos lotes."""
    amb = oficina.amb
    amb.rodar(["B01"])
    amb.api.classificacoes.append(texto(classificada(termos_de_busca=["por mês"])))
    amb.api.triagens = _Sempre([triagem(leitura)])
    _decidir(amb, "B01", {4: ("reprovo", "Diga de quantos meses.", "")})
    assert _aplicar(amb) == 0


def _a_ler(oficina: Oficina) -> dict[str, int]:
    lev = propagacao.Levantamento(oficina.amb.servicos)
    return {
        c.id: lev.alcance(c).ler + lev.alcance(c).reescrever
        for c in propagacao.causas(oficina.amb.servicos)
        if c.regra is None
    }


@pytest.mark.parametrize("com_o_termo_antes", [True, False])
def test_o_conserto_nao_cria_leitura_paga(oficina: Oficina, com_o_termo_antes: bool) -> None:
    """O trecho que a correção leu e manteve, e o que ela não alcançava e passou a alcançar."""
    fatos = FATOS if com_o_termo_antes else FATOS.replace("por mês", "todo mês")
    por(oficina.lotes, ID, ("C11", fatos))
    com_problemas(oficina.lotes, problema(ID, fatos))
    _com_k0001(oficina, "mantem")
    antes = _a_ler(oficina)
    assert set(antes.values()) == {0}
    novo = "A empresa descontou R$ 300,00 por mês"
    velho = fatos[: fatos.index(",00") + 3] + (" por mês" if com_o_termo_antes else " todo mês")
    oficina.ia.escritas[ID] = [escrita(troca(velho, novo))]
    assert oficina.rodar("graves") == 0
    assert novo in texto_atual(oficina.amb, ID)
    assert _a_ler(oficina) == antes
    propagacao.desfazer("P0001", oficina.amb.servicos)
    assert _a_ler(oficina) == antes


def test_a_leitura_que_ja_faltava_continua_faltando(oficina: Oficina) -> None:
    por(oficina.lotes, ID, ("C11", "Nada sobre o tema."))
    _com_k0001(oficina, "mantem")
    por(oficina.lotes, "L06_035", ("C11", FATOS))  # entrou no banco depois da correção
    com_problemas(oficina.lotes, problema("L06_035", FATOS))
    assert list(_a_ler(oficina).values()) == [2]  # uma leitura e uma escrita
    oficina.ia.escritas["L06_035"] = [escrita(troca("dez meses", "onze meses"))]
    assert oficina.rodar("graves") == 0
    assert list(_a_ler(oficina).values()) == [2]


def test_o_caso_dificil_segue_com_o_texto_novo_e_sem_a_proposta_velha(oficina: Oficina) -> None:
    por(oficina.lotes, ID, ("C11", FATOS))
    com_problemas(oficina.lotes, problema(ID, FATOS))
    oficina.amb.local.sempre_muda(f"{FATOS} Aplica-se a Lei 12.345/2099.")  # o programa barra
    _com_k0001(oficina, "muda")
    [antes] = propagacao.duvidas(oficina.amb.servicos)
    assert antes.texto == FATOS
    oficina.ia.escritas[ID] = [escrita(troca("dez meses", "onze meses"))]
    assert oficina.rodar("graves") == 0
    [depois] = propagacao.duvidas(oficina.amb.servicos)
    assert depois.texto == FATOS.replace("dez meses", "onze meses") and depois.proposta == ""
    propagacao.desfazer("P0001", oficina.amb.servicos)
    [volta] = propagacao.duvidas(oficina.amb.servicos)
    assert (volta.texto, volta.proposta) == (antes.texto, antes.proposta)
    linhas = oficina.amb.arquivos.ler_linhas(propagacao.PROPAGACAO, Propagacao)
    assert {x.situacao for x in linhas if x.peticao == ID} == {"duvida"}


# 10 -----------------------------------------------------------------------------------------


def test_a_corrigida_pelo_responsavel_no_meio_nao_e_sobrescrita(oficina: Oficina) -> None:
    _preparar(oficina)
    amb = oficina.amb
    dele = f"{FATOS} O responsável acrescentou isto."
    feito = []

    def corrigir(tarefa: str, id_: str) -> None:
        if tarefa == "conferir" and not feito:
            feito.append(id_)
            banco = acervo.ler(amb.servicos)
            p = banco.peticoes[ID]
            banco.trocar(p, p.trechos[0], dele, "K0001", "resposta")

    oficina.ia.ao_receber = corrigir
    assert oficina.rodar("graves") == 0
    atual = texto_atual(amb, ID)
    assert dele in atual and "R$ 6.510,00" in atual
    # Voltou para a fila: o segundo pedido já traz o texto do responsável.
    primeiro, segundo = oficina.ia.de("escrever")
    assert dele not in primeiro and dele in segundo
    assert any("mudou depois da montagem" in linha for linha in oficina.tela)


# nenhum total muda --------------------------------------------------------------------------


def test_nenhum_total_a_revisar_muda(oficina: Oficina) -> None:
    oficina.amb.rodar(["B01"])
    _preparar(oficina)
    pagina = Pagina(oficina.amb)
    try:
        antes = _numeros(pagina)
        assert oficina.rodar("graves") == 0
        assert _numeros(pagina) == antes
        assert propagacao.duvidas(oficina.amb.servicos) == []
        assert situacoes(oficina.amb, "P0001")[ID] == [("mudou", "conteudo")] * 3
    finally:
        pagina.fechar()
