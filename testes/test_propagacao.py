"""Teste de aceite do brief 054: a correção do responsável no banco inteiro.

Tudo com dados falsos, cliente falso da API e pasta temporária.
"""

from __future__ import annotations

import json
import shutil
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from fabrica import acervo, atualizacao, propagacao, revisao_trechos
from fabrica.comum.arquivos import RODADAS, Arquivos
from fabrica.comum.congelamento import Congelamento
from fabrica.comum.formatos import Rodada, Rodadas, TrocaDeTexto, VersaoAcervo
from testes.apoio_acervo import (
    CRIMINAL,
    DA_RODADA,
    Lotes,
    aprovar_rodada,
    classificada,
    com_lotes,
    impressoes,
    ligar,
    situacoes,
    texto_atual,
)
from testes.apoio_api import textos_do_envio
from testes.test_atualizacao import (
    Interrompido,
    _aplicar,
    _decidir,
    _enviados,
    _interromper,
    _Sempre,
)
from testes.test_base import RODADA, Ambiente, malformada, texto, triagem
from testes.test_interface import Pagina, _decisao, _numeros

FATOS = (
    "[NOME DA PARTE AUTORA] descobriu em [DATA DA CONSULTA] a inscrição de R$ 1.380,00, "
    "com rito da Lei 9.099/1995."
)
CERTO = FATOS.replace("a inscrição de", "a inscrição indevida de")
TROCA = {"de": "a inscrição de", "para": "a inscrição indevida de"}
PARECIDO = "[NOME DO IMPETRANTE] soube em [DATA] que a inscrição de seu nome continuava."
OUTRO = "[NOME DO IMPETRANTE] pediu a certidão em [DATA] e não teve resposta."
NOVO = "[NOME DO IMPETRANTE] soube em [DATA] que a inscrição indevida continuava."


@pytest.fixture
def amb(tmp_path: Path) -> Ambiente:
    return Ambiente(tmp_path)


@pytest.fixture
def lotes(amb: Ambiente) -> Lotes:
    return com_lotes(amb)


def _classificar(amb: Ambiente, **mudar: Any) -> None:
    amb.api.classificacoes.append(texto(classificada(**mudar)))


def _reprovar(amb: Ambiente, motivo: str = "", versao: str = "", trecho: int = 4) -> None:
    _decidir(amb, "B01", {trecho: ("reprovo", motivo, versao)})


def _confirma(resposta: str = "serve") -> Any:
    return texto({"confirmacao": resposta, "porque": "O rito desta petição é outro."})


def _atualiza(novo: str = NOVO) -> Any:
    return texto({"decisao": "atualiza", "trecho_novo": novo, "justificativa": "Pela regra."})


def _reescritas(amb: Ambiente) -> int:
    return len(_enviados(amb, "trecho_novo"))


def _causa(amb: Ambiente) -> propagacao.Causa:
    [causa] = [c for c in propagacao.causas(amb.servicos) if c.id != "F0001"]
    return causa


# 1 ------------------------------------------------------------------------


def test_troca_de_forma_chega_a_base_aos_lotes_e_a_rodada(amb: Ambiente, lotes: Lotes) -> None:
    amb.rodar(["B01", "B03"])
    lotes.por("L01_01", ("C11", FATOS))  # texto igual
    lotes.por("L01_02", ("C11", f"Consta a inscrição de {PARECIDO}"))  # só a forma
    lotes.por("L01_03", ("C12", FATOS))  # outro elemento: fora do alcance
    aprovar_rodada(amb, C11=FATOS)
    _classificar(amb, trocas=[TROCA], depende_do_caso=False)
    _reprovar(amb, "Diga que a inscrição foi indevida.", CERTO)
    enviados = len(amb.api.enviados)
    assert _aplicar(amb) == 0
    assert len(amb.api.enviados) == enviados + 1  # só a classificação
    assert CERTO in atualizacao.versao_atual(amb.arquivos, RODADA, "B01").marcada
    assert CERTO in texto_atual(amb, "b01_B03")
    assert CERTO in texto_atual(amb, "L01_01") and CERTO in texto_atual(amb, DA_RODADA)
    assert "Consta a inscrição indevida de" in texto_atual(amb, "L01_02")
    assert FATOS in texto_atual(amb, "L01_03")
    feitas = situacoes(amb, "K0001")
    assert feitas["L01_01"] == feitas["b01_B03"] == [("mudou", "texto_igual")]
    assert feitas["L01_02"] == [("mudou", "troca_de_forma")]
    resultado = (amb.raiz / "peticoes_para_aprovar" / RODADA / "resultado_da_revisao.md").read_text(
        "utf-8"
    )
    assert "## Banco inteiro: petições por correção" in resultado


# 2 ------------------------------------------------------------------------


def test_texto_igual_que_depende_do_caso_so_muda_depois_de_lido(
    amb: Ambiente, lotes: Lotes
) -> None:
    amb.rodar(["B01"])
    lotes.por("L01_01", ("C11", FATOS))
    lotes.por("L01_02", ("C11", FATOS), tipo="Reclamação Trabalhista", rito="Ordinário")
    _classificar(amb, depende_do_caso=True, busca_completa=True)
    _reprovar(amb, "", CERTO)
    amb.api.triagens.append(triagem("mantem"))
    assert _aplicar(amb) == 0
    [pedido] = _enviados(amb, "triagem")  # o texto igual vai uma vez só
    enviado = json.dumps(pedido["messages"], ensure_ascii=False)
    assert enviado.count(FATOS) == 2  # o reprovado e o trecho
    assert "Reclamação Trabalhista" in enviado and "Situação inventada" not in enviado
    assert _reescritas(amb) == 0
    assert FATOS in texto_atual(amb, "L01_01") and FATOS in texto_atual(amb, "L01_02")
    assert situacoes(amb, _causa(amb).id)["L01_01"] == [("mantida", "conteudo")]


def test_camada_tres_reescreve_com_a_peticao_inteira_e_confirma(
    amb: Ambiente, lotes: Lotes
) -> None:
    amb.rodar(["B01"])
    lotes.por("L01_01", ("C11", PARECIDO), ("C12", "Provas do lote um."))
    lotes.por("L01_02", ("C11", OUTRO))
    lotes.por("L01_03", ("C11", f"{PARECIDO} Recusado."))
    _classificar(amb, termos_de_busca=["A INSCRIÇÃO"])
    _reprovar(amb, "Diga que a inscrição foi indevida.")
    amb.api.atualizacoes += [_atualiza(), _atualiza()]
    amb.api.confirmacoes += [_confirma(), _confirma("nao_serve")]
    assert _aplicar(amb) == 0
    enviado = json.dumps(_enviados(amb, "trecho_novo")[0]["messages"], ensure_ascii=False)
    assert "Provas do lote um." in enviado
    assert NOVO in texto_atual(amb, "L01_01") and "Provas do lote um." in texto_atual(amb, "L01_01")
    assert OUTRO in texto_atual(amb, "L01_02")  # sem o termo: nem é lido
    assert not list((amb.raiz / "saida" / "acervo" / "versoes").glob("L01_03*"))
    [duvida] = propagacao.duvidas(amb.servicos)
    assert duvida.onde == [("L01_03", 1)] and duvida.proposta == NOVO
    assert "O rito desta petição é outro." in duvida.motivo


# 3 ------------------------------------------------------------------------


@pytest.mark.parametrize("defeito", ["nao_reproduz", "nao_existe", "atinge_aprovado"])
def test_troca_que_nao_presta_e_descartada_e_vai_a_leitura(
    amb: Ambiente, lotes: Lotes, defeito: str
) -> None:
    amb.rodar(["B01", "B03"])
    lotes.por("L01_01", ("C11", PARECIDO))
    trocas = {
        "nao_reproduz": [{"de": "a inscrição de", "para": "o registro de"}],
        "nao_existe": [{"de": "este texto não está lá", "para": "x"}],
        "atinge_aprovado": [TROCA],
    }[defeito]
    if defeito == "atinge_aprovado":  # o mesmo elemento, aprovado na B03, tem o "de"
        assert FATOS in texto_atual(amb, "b01_B03")
        _decidir(amb, "B03", {4: ("aprovo", "", "")})
        assert _aplicar(amb) == 0
    _classificar(amb, trocas=trocas, termos_de_busca=["a inscrição"])
    _reprovar(amb, "Diga que a inscrição foi indevida.", CERTO)
    amb.api.atualizacoes = _Sempre([_atualiza()])
    assert _aplicar(amb) == 0
    assert not _causa(amb).trocas and _causa(amb).descarte
    assert len(_enviados(amb, "triagem")) == 1
    assert NOVO in texto_atual(amb, "L01_01")


def test_trocas_conferidas_contra_a_versao() -> None:
    troca = [TrocaDeTexto(de="a inscrição de", para="a inscrição indevida de")]
    assert propagacao.trocar(FATOS, troca) == (CERTO, 1)


# 5 ------------------------------------------------------------------------


def _faltando(argumentos: dict[str, Any]) -> Any:
    item = {"numero": 1, "resposta": "mantem", "porque": "não tem"}
    return texto({"triagem": [item]})(argumentos)


def _repetida(argumentos: dict[str, Any]) -> Any:
    item = {"numero": 1, "resposta": "mantem", "porque": "não tem"}
    return texto({"triagem": [item, item]})(argumentos)


@pytest.mark.parametrize("ruim", [_faltando, _repetida, malformada()])
def test_triagem_com_defeito_tem_um_reenvio_e_depois_vira_duvida(
    amb: Ambiente, lotes: Lotes, ruim: Any
) -> None:
    amb.rodar(["B01"])
    lotes.por("L01_01", ("C11", PARECIDO))
    lotes.por("L01_02", ("C11", OUTRO))
    _classificar(amb, busca_completa=True)
    _reprovar(amb, "Diga que a inscrição foi indevida.")
    amb.api.triagens += [ruim, ruim]
    assert _aplicar(amb) == 0
    assert len(_enviados(amb, "triagem")) == 2 and _reescritas(amb) == 0
    onde = {o for d in propagacao.duvidas(amb.servicos) for o in d.onde}
    if ruim is _faltando:  # a resposta que veio nas duas vezes vale; a que faltou é dúvida
        assert situacoes(amb, "K0001")["L01_01"] == [("mantida", "conteudo")]
        assert onde == {("L01_02", 1)}
    else:
        assert onde == {("L01_01", 1), ("L01_02", 1)}
    assert _aplicar(amb) == 0  # não pergunta de novo
    assert len(_enviados(amb, "triagem")) == 2


def test_triagem_boa_no_reenvio_vale(amb: Ambiente, lotes: Lotes) -> None:
    amb.rodar(["B01"])
    lotes.por("L01_01", ("C11", PARECIDO))
    lotes.por("L01_02", ("C11", OUTRO))
    _classificar(amb, busca_completa=True)
    _reprovar(amb, "Diga que a inscrição foi indevida.")
    amb.api.triagens += [_faltando, triagem("mantem", "mantem")]
    assert _aplicar(amb) == 0
    assert propagacao.duvidas(amb.servicos) == []
    assert set(situacoes(amb, "K0001")) == {"L01_01", "L01_02"}


# 6 ------------------------------------------------------------------------


@pytest.mark.parametrize("camada", ["texto_igual", "troca_de_forma", "conteudo"])
def test_norma_fora_das_listas_nao_entra_em_nenhuma_camada(
    amb: Ambiente, lotes: Lotes, camada: str
) -> None:
    amb.rodar(["B01"])
    norma = "a inscrição, contra a Lei 12.345/2099, de"
    igual = camada == "texto_igual"
    alvo = FATOS if igual else PARECIDO
    lotes.por("L01_01", ("C11", alvo))
    if camada == "conteudo":
        _classificar(amb, termos_de_busca=["a inscrição"])
        _reprovar(amb, "Cite a lei.")
        amb.api.atualizacoes += [_atualiza(PARECIDO.replace("a inscrição de", norma))] * 2
    else:
        trocas = [] if igual else [{"de": "a inscrição de", "para": norma}]
        _classificar(amb, trocas=trocas, depende_do_caso=False)
        versao = FATOS.replace("a inscrição de", norma) if igual else ""
        _reprovar(amb, "Cite a lei.", versao)
    assert _aplicar(amb) == 0
    assert alvo in texto_atual(amb, "L01_01")
    if igual:  # a versão correta com a norma nem chega a ser gravada, como antes
        assert propagacao.causas(amb.servicos)[1:] == []
        return
    [duvida] = propagacao.duvidas(amb.servicos)
    assert duvida.onde == [("L01_01", 1)] and "12.345/2099" in duvida.motivo


# 7 ------------------------------------------------------------------------


def test_limite_por_aplicacao_para_e_a_seguinte_termina(amb: Ambiente, lotes: Lotes) -> None:
    amb.rodar(["B01"])
    for n in range(1, 5):
        lotes.por(f"L01_0{n}", ("C11", f"{PARECIDO} Caso {n}."))
    _classificar(amb, termos_de_busca=["a inscrição"])
    _reprovar(amb, "Diga que a inscrição foi indevida.")
    amb.api.atualizacoes = _Sempre([_atualiza()])
    revisao_trechos.classificar_rodada(RODADA, amb.servicos)
    config = amb.servicos.config
    geral = config.geral
    baixo = geral.acervo.model_copy(update={"limite_por_aplicacao_centavos": 1})
    cheio = amb.servicos
    amb.servicos = _com_config(amb, geral.model_copy(update={"acervo": baixo}))
    paradas = 0
    while paradas < 60:
        try:
            revisao_trechos.aplicar(RODADA, amb.servicos)
            break
        except revisao_trechos.Parada as parada:
            assert parada.situacao == "limite"
            paradas += 1
            if paradas == 1:  # com um centavo nada cabe: sobe até caber um pouco
                assert _reescritas(amb) == 0
                assert propagacao.Levantamento(amb.servicos).falta(_causa(amb)).ha
            atual = amb.servicos.config.geral.acervo.limite_por_aplicacao_centavos
            maior = geral.acervo.model_copy(update={"limite_por_aplicacao_centavos": atual + 12})
            amb.servicos = _com_config(amb, geral.model_copy(update={"acervo": maior}))
    assert paradas >= 1
    assert cheio.config.geral.acervo.limite_por_aplicacao_centavos == 1000
    assert _reescritas(amb) == 4  # um por petição: nenhum pedido repetido
    assert len(_enviados(amb, "triagem")) == 1
    assert all(NOVO in texto_atual(amb, f"L01_0{n}") for n in range(1, 5))


def _com_config(amb: Ambiente, geral: Any) -> Any:
    return replace(amb.servicos, config=replace(amb.servicos.config, geral=geral))


# 8 ------------------------------------------------------------------------


def _preparada(amb: Ambiente, lotes: Lotes) -> None:
    amb.rodar(["B01"])
    lotes.por("L01_01", ("C01", CRIMINAL), ("C11", FATOS))
    lotes.por("L01_02", ("C11", PARECIDO))
    lotes.por("L01_03", ("C11", OUTRO))
    _reprovar(amb, "Diga que a inscrição foi indevida.", CERTO)


def _copia(amb: Ambiente, lotes: Lotes, destino: Path) -> Ambiente:
    nova = Ambiente(destino)
    for pasta in ("saida", "peticoes_para_aprovar"):
        shutil.copytree(amb.raiz / pasta, nova.raiz / pasta)
    ligar(nova, lotes.raiz)
    resposta = classificada(depende_do_caso=False, busca_completa=True)
    nova.api.classificacoes = _Sempre([texto(resposta)])
    nova.api.triagens = _Sempre([_triar_pelo_texto])
    nova.api.atualizacoes = _Sempre([_atualiza()])
    return nova


def _triar_pelo_texto(argumentos: dict[str, Any]) -> Any:
    [enviado] = [t for t in textos_do_envio(argumentos) if "\n## Trechos\n" in t]
    blocos = enviado.split("\n### Trecho ")[2:]
    return triagem(*["muda" if PARECIDO in b else "mantem" for b in blocos])(argumentos)


def _foto(amb: Ambiente) -> dict[str, Any]:
    pasta = amb.raiz / "saida" / "acervo" / "versoes"
    versoes = {}
    for c in sorted(pasta.glob("*.json")):
        versao = VersaoAcervo.model_validate_json(c.read_text("utf-8"))
        versoes[c.name] = versao.model_dump(mode="json", exclude={"data"})
    linhas = propagacao.Historico(amb.arquivos).linhas
    return {
        "versoes": versoes,
        "textos": {c.name: c.read_text("utf-8") for c in sorted(pasta.glob("*.md"))},
        "linhas": sorted((k, x.situacao) for k, x in linhas.items()),
    }


def test_queda_em_qualquer_ponto(amb: Ambiente, lotes: Lotes, tmp_path: Path) -> None:
    _preparada(amb, lotes)
    inteira = _copia(amb, lotes, tmp_path / "inteira")
    revisao_trechos.aplicar(RODADA, inteira.servicos)
    esperada = _foto(inteira)
    assert sorted(esperada["versoes"]) == ["L01_01_r2.json", "L01_01_r3.json", "L01_02_r2.json"]
    quedas = 0
    for n in range(1, 400):
        outra = _copia(amb, lotes, tmp_path / f"queda{n}")
        with pytest.MonkeyPatch.context() as m:
            _interromper(m, n)
            try:
                revisao_trechos.aplicar(RODADA, outra.servicos)
            except Interrompido:
                quedas += 1
            else:
                break
        for json_ in (outra.raiz / "saida" / "acervo" / "versoes").glob("*.json"):
            assert json_.with_suffix(".md").is_file()  # o .json é o último
        revisao_trechos.aplicar(RODADA, outra.servicos)
        assert _foto(outra) == esperada, f"queda depois da gravação {n}"
        shutil.rmtree(outra.raiz)
    assert quedas > 20


# 9 ------------------------------------------------------------------------


def test_desfazer_em_todas_e_aplicar_de_novo(amb: Ambiente, lotes: Lotes) -> None:
    amb.rodar(["B01", "B03"])
    lotes.por("L01_01", ("C11", FATOS), ("C12", "Provas."))
    aprovar_rodada(amb, C11=FATOS)
    ids = ("b01_B03", "L01_01", DA_RODADA)
    antes = {i: texto_atual(amb, i) for i in ids}
    _classificar(amb, trocas=[TROCA], depende_do_caso=False)
    _reprovar(amb, "Diga que a inscrição foi indevida.", CERTO)
    assert _aplicar(amb) == 0
    depois = {i: texto_atual(amb, i) for i in ids}
    assert all(CERTO in t for t in depois.values())
    enviados = len(amb.api.enviados)
    volta = propagacao.desfazer("K0001", amb.servicos)
    assert set(ids) <= set(volta.mudadas) and volta.nao_mudadas == []
    assert _sem_ids({i: texto_atual(amb, i) for i in ids}) == _sem_ids(antes)
    assert texto_atual(amb, "L01_01").encode() == antes["L01_01"].encode()
    assert texto_atual(amb, DA_RODADA).encode() == antes[DA_RODADA].encode()
    # Aplicar revisão não refaz o que foi desfeito; "Aplicar de novo" refaz, sem a IA.
    propagacao.propagar(amb.servicos, lambda linha: None)
    assert FATOS in texto_atual(amb, "L01_01")
    propagacao.refazer("K0001", amb.servicos)
    assert _sem_ids({i: texto_atual(amb, i) for i in ids}) == _sem_ids(depois)
    propagacao.desfazer("K0001", amb.servicos)
    assert texto_atual(amb, "L01_01") == antes["L01_01"]
    assert len(amb.api.enviados) == enviados
    numeros = sorted(c.name for c in (amb.raiz / "saida/acervo/versoes").glob("L01_01*.md"))
    assert numeros == [f"L01_01_r{n}.md" for n in (2, 3, 4, 5)]  # nada é apagado


def _sem_ids(textos: dict[str, str]) -> dict[str, str]:
    """Os marcadores da base dizem de que exemplo o trecho veio; o texto é o que conta."""
    return {
        i: "\n".join(li for li in t.split("\n") if not li.startswith("<!-- elemento:"))
        for i, t in textos.items()
    }


def test_desfazer_so_nesta(amb: Ambiente, lotes: Lotes) -> None:
    amb.rodar(["B01"])
    lotes.por("L01_01", ("C11", FATOS))
    lotes.por("L01_02", ("C11", FATOS))
    _classificar(amb, depende_do_caso=False)
    _reprovar(amb, "Diga que a inscrição foi indevida.", CERTO)
    assert _aplicar(amb) == 0
    assert propagacao.desfazer("K0001", amb.servicos, "L01_01", 1).mudadas == ["L01_01"]
    assert FATOS in texto_atual(amb, "L01_01") and CERTO in texto_atual(amb, "L01_02")
    assert situacoes(amb, "K0001")["L01_01"] == [("desfeita", "texto_igual")]


def test_trecho_mexido_por_outra_correcao_nao_e_desfeito(amb: Ambiente, lotes: Lotes) -> None:
    amb.rodar(["B01"])
    com_vara = f"{FATOS} O processo corre na ___ Vara."
    lotes.por("L01_01", ("C11", com_vara))
    lotes.por("L01_02", ("C11", FATOS))
    _classificar(amb, trocas=[TROCA])
    _reprovar(amb, "Diga que a inscrição foi indevida.", CERTO)
    assert _aplicar(amb) == 0
    final = texto_atual(amb, "L01_01")
    assert CERTO in final and "[Nº] Vara" in final
    causas = [
        VersaoAcervo.model_validate_json(c.read_text("utf-8")).causa
        for c in sorted((amb.raiz / "saida/acervo/versoes").glob("L01_01*.json"))
    ]
    volta = propagacao.desfazer(causas[0], amb.servicos)
    assert [p for p, _ in volta.nao_mudadas] == ["L01_01"]
    assert "outra correção" in volta.nao_mudadas[0][1]
    assert texto_atual(amb, "L01_01") == final


# 10 -----------------------------------------------------------------------


def test_peticao_nova_recebe_as_correcoes_antigas(amb: Ambiente, lotes: Lotes) -> None:
    amb.rodar(["B01"])
    lotes.por("L01_01", ("C11", FATOS))
    _classificar(amb, trocas=[TROCA], depende_do_caso=False, termos_de_busca=["inscrição"])
    _reprovar(amb, "Diga que a inscrição foi indevida.", CERTO)
    assert _aplicar(amb) == 0
    lotes.por("L01_02", ("C11", FATOS))
    lotes.por("L01_03", ("C11", "Houve inscrição sem aviso."))
    novo = "Houve inscrição indevida sem aviso."
    amb.api.atualizacoes.append(_atualiza(novo))
    enviados = len(_enviados(amb, "padrao_proibido"))
    assert _aplicar(amb) == 0
    assert CERTO in texto_atual(amb, "L01_02") and novo in texto_atual(amb, "L01_03")
    assert len(_enviados(amb, "padrao_proibido")) == enviados  # classificada uma vez só


def test_levar_ao_banco_faz_so_o_que_e_de_graca(amb: Ambiente, lotes: Lotes) -> None:
    amb.rodar(["B01"])
    _classificar(amb, trocas=[TROCA], depende_do_caso=False, termos_de_busca=["inscrição"])
    _reprovar(amb, "Diga que a inscrição foi indevida.", CERTO)
    assert _aplicar(amb) == 0
    lotes.por("L01_01", ("C01", CRIMINAL), ("C11", FATOS))
    lotes.por("L01_02", ("C11", "Houve inscrição sem aviso."))
    enviados = len(amb.api.enviados)
    estimativa = revisao_trechos.estimar_levar(amb.servicos)
    assert estimativa.custo_milionesimos == 0
    revisao_trechos.levar(amb.servicos)
    assert len(amb.api.enviados) == enviados
    atual = texto_atual(amb, "L01_01")
    assert CERTO in atual and "DA [Nº] VARA CRIMINAL" in atual
    assert "Houve inscrição sem aviso." in texto_atual(amb, "L01_02")


# 11 e 12 ------------------------------------------------------------------


def test_original_mudado_aparece_no_resultado(amb: Ambiente, lotes: Lotes) -> None:
    amb.rodar(["B01"])
    mudada = lotes.por("L01_01", ("C11", FATOS))
    _classificar(amb, depende_do_caso=False)
    _reprovar(amb, "", CERTO)
    assert _aplicar(amb) == 0
    mudada.write_text(mudada.read_text("utf-8") + "\nLinha.\n", "utf-8")
    lotes.por("L01_02", ("C11", FATOS))
    assert _aplicar(amb) == 0
    resultado = amb.raiz / "peticoes_para_aprovar" / RODADA / "resultado_da_revisao.md"
    [linha] = [li for li in resultado.read_text("utf-8").split("\n") if "L01_01" in li]
    assert "mudou" in linha


def test_originais_ficam_iguais(amb: Ambiente, lotes: Lotes) -> None:
    amb.rodar(["B01"])
    lotes.por("L01_01", ("C01", CRIMINAL), ("C11", FATOS))
    lotes.por("L01_02", ("C11", PARECIDO))
    aprovada = aprovar_rodada(amb, C11=FATOS)
    antes = impressoes(lotes.raiz, aprovada.parent)
    _classificar(amb, depende_do_caso=False, busca_completa=True)
    _reprovar(amb, "Diga que a inscrição foi indevida.", CERTO)
    amb.api.atualizacoes = _Sempre([_atualiza()])
    assert _aplicar(amb) == 0
    propagacao.desfazer("K0001", amb.servicos)
    assert impressoes(lotes.raiz, aprovada.parent) == antes


# As dúvidas ---------------------------------------------------------------


@pytest.fixture
def com_duvida(amb: Ambiente, lotes: Lotes) -> Ambiente:
    amb.rodar(["B01"])
    lotes.por("L01_01", ("C11", PARECIDO))
    lotes.por("L01_02", ("C11", PARECIDO))
    _classificar(amb, termos_de_busca=["a inscrição"])
    _reprovar(amb, "Diga que a inscrição foi indevida.")
    amb.api.atualizacoes = _Sempre([_atualiza()])
    amb.api.confirmacoes = _Sempre([_confirma("nao_serve")])
    assert _aplicar(amb) == 0
    return amb


@pytest.mark.parametrize("resposta", ["fica", "proposta", "texto"])
def test_resposta_da_duvida_vale_para_o_grupo(com_duvida: Ambiente, resposta: Any) -> None:
    amb = com_duvida
    [duvida] = propagacao.duvidas(amb.servicos)  # uma pergunta para os dois trechos iguais
    assert duvida.onde == [("L01_01", 1), ("L01_02", 1)]
    meu = "[NOME DO IMPETRANTE] escreveu outro texto."
    esperado = {"fica": PARECIDO, "proposta": NOVO, "texto": meu}[resposta]
    enviados = len(amb.api.enviados)
    propagacao.responder(duvida.id, resposta, meu if resposta == "texto" else "", amb.servicos)
    assert propagacao.duvidas(amb.servicos) == []
    assert all(esperado in texto_atual(amb, i) for i in ("L01_01", "L01_02"))
    assert _aplicar(amb) == 0
    assert len(amb.api.enviados) == enviados and propagacao.duvidas(amb.servicos) == []


def test_texto_da_resposta_passa_pela_conferencia(com_duvida: Ambiente) -> None:
    [duvida] = propagacao.duvidas(com_duvida.servicos)
    with pytest.raises(revisao_trechos.ErroRevisao, match="nada mudou"):
        propagacao.responder(duvida.id, "texto", "CPF 123.456.789-09.", com_duvida.servicos)
    assert len(propagacao.duvidas(com_duvida.servicos)) == 1


# A página -----------------------------------------------------------------


@pytest.fixture
def pagina(amb: Ambiente, lotes: Lotes) -> Iterator[Pagina]:
    amb.rodar(["B01", "B03"])
    lotes.por("L01_01", ("C01", CRIMINAL), ("C11", FATOS))
    lotes.por("L01_02", ("C11", PARECIDO))
    aberta = Pagina(amb)
    yield aberta
    aberta.fechar()


def test_pagina_mostra_o_alcance_aplica_e_desfaz(amb: Ambiente, pagina: Pagina) -> None:
    _classificar(amb, depende_do_caso=False, termos_de_busca=["a inscrição"])
    amb.api.atualizacoes.append(_atualiza())
    corpo = _decisao(motivo="Diga que foi indevida.", versao=CERTO)
    assert pagina.post("/api/decisao", corpo)[0] == 200
    pagina.classificar()
    # Cancelar aqui não perde a classificação.
    estimativa = pagina.estimar()
    regra, nova = estimativa["alcance"]
    assert (regra["causa"], regra["formas"]) == ("F0001", 1)
    assert (nova["causa"], nova["iguais"], nova["ler"]) == ("", 2, 1)  # ainda sem número
    assert estimativa["limite_por_aplicacao"] == 10.0
    assert pagina.aplicar()[0] == 200
    assert pagina.esperar()["erro"] is None
    assert len(_enviados(amb, "padrao_proibido")) == 1
    [causa] = [c for c in pagina.get("/api/propagacao")["causas"] if c["causa"] == "K0001"]
    mudadas = {i["peticao"] for i in causa["itens"] if i["situacao"] == "mudou"}
    assert mudadas == {"b01_B03", "L01_01", "L01_02"}
    parte = next(i["parte"] for i in causa["itens"] if i["peticao"] == "L01_01")
    troca = pagina.get(f"/api/propagacao/troca?causa=K0001&peticao=L01_01&parte={parte}")
    assert (troca["antes"], troca["depois"]) == (FATOS, CERTO)
    nesta = {"causa": "K0001", "peticao": "L01_01", "parte": parte}
    assert pagina.post("/api/desfazer", nesta)[0] == 200
    assert pagina.esperar()["resultado"] == {"voltaram": 1, "ficaram": []}
    assert FATOS in texto_atual(amb, "L01_01") and NOVO in texto_atual(amb, "L01_02")
    assert pagina.post("/api/desfazer", {"causa": "K0001"})[0] == 200
    assert pagina.esperar()["resultado"]["voltaram"] == 2
    assert PARECIDO in texto_atual(amb, "L01_02")
    assert pagina.post("/api/refazer", {"causa": "K0001"})[0] == 200
    pagina.esperar()
    assert CERTO in texto_atual(amb, "L01_01")


def test_pagina_leva_ao_banco_o_que_ja_foi_decidido(amb: Ambiente, pagina: Pagina) -> None:
    enviados = len(amb.api.enviados)
    status, estimativa = pagina.post("/api/levar/estimar", {})
    assert status == 200 and estimativa["dolares"] == 0
    [alcance] = estimativa["alcance"]
    assert (alcance["causa"], alcance["formas"]) == ("F0001", 1)
    assert pagina.post("/api/levar", {"codigo": "inventado"})[0] == 400
    assert pagina.post("/api/levar", {"codigo": estimativa["codigo"]})[0] == 200
    assert pagina.esperar()["erro"] is None
    assert "DA [Nº] VARA CRIMINAL" in texto_atual(amb, "L01_01")
    assert len(amb.api.enviados) == enviados


def test_duvida_na_pagina(amb: Ambiente, pagina: Pagina) -> None:
    _classificar(amb, termos_de_busca=["a inscrição de seu"])
    amb.api.atualizacoes += [_atualiza()] * 2
    amb.api.confirmacoes.append(_confirma("nao_serve"))
    amb.api.triagens = _Sempre([_triar_pelo_texto])
    pagina.post("/api/decisao", _decisao(motivo="Diga que foi indevida."))
    assert pagina.aplicar()[0] == 200
    pagina.esperar()
    [duvida] = pagina.get("/api/duvidas")["duvidas"]
    corpo = {"id": duvida["id"], "resposta": "proposta", "texto": ""}
    assert pagina.post("/api/duvida", corpo)[0] == 200
    assert pagina.get("/api/duvidas")["duvidas"] == []
    assert NOVO in texto_atual(amb, "L01_02")
    assert pagina.post("/api/duvida", corpo)[0] == 400


# 13 -----------------------------------------------------------------------


def test_lotes_nao_aumentam_a_revisar(amb: Ambiente, pagina: Pagina) -> None:
    antes = _numeros(pagina)
    status, estimativa = pagina.post("/api/levar/estimar", {})
    assert pagina.post("/api/levar", {"codigo": estimativa["codigo"]})[0] == 200
    assert pagina.esperar()["erro"] is None
    assert _numeros(pagina) == antes


def test_ensaios_antigos_somem_do_seletor(
    amb: Ambiente, pagina: Pagina, monkeypatch: pytest.MonkeyPatch
) -> None:
    agora = {"instrucoes/escrever.md": "aa"}
    monkeypatch.setattr(Congelamento, "impressoes", lambda self: agora)
    formulario = amb.raiz / "peticoes_para_aprovar" / RODADA / "B01_revisao.md"
    gravadas = []
    antigas = {"instrucoes/escrever.md": "bb"}
    for id_, impressoes_ in (("e01", {}), ("e02", antigas), ("e03", agora)):
        pasta = formulario.parent.parent / id_
        pasta.mkdir()
        shutil.copy(formulario, pasta / f"{id_}_peticao_inicial_jec_001_revisao.md")
        gravadas.append(
            Rodada(
                id=id_,
                semente=1,
                impressoes=impressoes_,
                ensaio_aprovado_origem=None,
                estado="aberta",
                aberta_em=amb.servicos.relogio(),
                ensaio_aprovado=False,
                aprovado_em=None,
            )
        )
    amb.arquivos.gravar_json(RODADAS, Rodadas(rodadas=gravadas))
    lidas = pagina.get("/api/rodadas")
    assert [r["rodada"] for r in lidas["rodadas"]] == [RODADA, "e03"]
    assert lidas["ensaios_antigos"] == 2
    assert "ensaios antigos guardados. Eles não recebem correções." in pagina.get("/")


def test_versao_so_existe_com_o_json(amb: Ambiente, lotes: Lotes) -> None:
    lotes.por("L01_01", ("C01", CRIMINAL))
    Arquivos(amb.raiz).gravar_texto("saida/acervo/versoes/L01_01_r2.md", "pela metade")
    assert CRIMINAL in texto_atual(amb, "L01_01")
    assert acervo.ler(amb.servicos).peticoes["L01_01"].texto != "pela metade"
