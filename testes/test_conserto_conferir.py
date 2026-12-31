"""Teste de aceite do brief 062, seções 2, 3 e 5: o que o programa e a outra IA barram."""

from __future__ import annotations

from typing import Any

import pytest

from conserto.conferir import Proposta, Recusada
from conserto.formatos import RespostaDoConserto
from testes.apoio_acervo import texto_atual
from testes.test_conserto_montar import (
    CONSERTO,
    DIREITO,
    FATOS,
    LINHA_B,
    TABELA,
    IaFalsa,
    Oficina,
    Resposta,
    amb,
    bloco,
    com_problemas,
    da_ficha,
    do_caixa,
    escrita,
    oficina,
    por,
    problema,
    troca,
)

__all__ = ["amb", "oficina"]
ID = "L06_034"


def _conferir(oficina: Oficina, resposta: Resposta, *linhas: dict[str, str]) -> Proposta:
    com_problemas(oficina.lotes, *(linhas or (problema(ID),)))
    mesa = oficina.mesa()
    caso = mesa.caso(ID)
    assert caso is not None
    return mesa.conferidor.conferir(caso, RespostaDoConserto.model_validate(resposta))


def _motivos(oficina: Oficina, resposta: Resposta, *linhas: dict[str, str]) -> str:
    with pytest.raises(Recusada) as recusada:
        _conferir(oficina, resposta, *linhas)
    return "\n".join(recusada.value.motivos)


# o que serve --------------------------------------------------------------------------------


def test_o_conserto_inteiro_passa_e_sai_com_a_citacao_completa(oficina: Oficina) -> None:
    do_caixa(oficina.lotes)
    proposta = _conferir(oficina, CONSERTO)
    assert sorted(proposta.novos) == [3, 5]
    assert "| c.1) doze parcelas de R$ 280,00 | R$ 3.360,00 |" in proposta.novos[3]
    assert "**R$ 6.510,00**" in proposta.novos[3]
    assert "CLT – Decreto-Lei 5.452/43" in proposta.novos[5]
    assert proposta.ficha is not None and "Devolução de R$ 6.510,00" in proposta.ficha.pedidos
    assert proposta.consertada is not None and "R$ 6.510,00" in proposta.consertada.texto
    assert proposta.quantas_normas == 0  # o número da lei não é norma nova


def test_campo_novo_em_maiusculas_pode(oficina: Oficina) -> None:
    do_caixa(oficina.lotes)
    novo = FATOS + " A demissão foi em [DATA DA DISPENSA]."
    assert _conferir(oficina, escrita(troca(FATOS, novo))).novos[1] == novo


# seção 2, item 1 ------------------------------------------------------------------------------


def test_todo_problema_tem_resposta_e_todo_consertado_tem_troca(oficina: Oficina) -> None:
    do_caixa(oficina.lotes)
    dois = problema(ID), problema(ID, FATOS, problema="Outro.")
    assert "faltou responder aos problemas: 2" in _motivos(oficina, CONSERTO, *dois)
    sem_troca = escrita(troca(FATOS, FATOS + " Sim."), respostas=["consertado", "consertado"])
    assert "nenhuma troca cita o problema: 2" in _motivos(oficina, sem_troca, *dois)
    demais = escrita(troca(FATOS, FATOS + " Sim.", 1, 2), respostas=["consertado", "nao_procede"])
    assert "não está como “consertado”: 2" in _motivos(oficina, demais, *dois)


# 2 ------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("sai", "motivo"),
    [
        ("R$ 3.150,00", "aparece mais de uma vez"),
        (f"{FATOS}\n\n## Bloco 2\n\n<!-- elemento: C12 -->\n{DIREITO}", "título ou um marcador"),
        ("Bloco 2", "num título"),
        ("Este texto não existe.", "letra por letra"),
        ("", "vazio"),
    ],
)
def test_texto_que_sai_fora_do_lugar(oficina: Oficina, sai: str, motivo: str) -> None:
    do_caixa(oficina.lotes)
    assert motivo in _motivos(oficina, escrita(troca(sai, "Outro texto.")))


def test_dois_trechos_da_mesma_secao_nao_se_cruzam(oficina: Oficina) -> None:
    por(oficina.lotes, ID, ("C11", "Primeiro.\n\n<!-- elemento: C12 -->\nSegundo."))
    assert _motivos(oficina, escrita(troca("Primeiro.\n\n<!--", "Outro.\n\n<!--")))


def test_a_recusada_volta_uma_vez_com_o_motivo(oficina: Oficina) -> None:
    do_caixa(oficina.lotes)
    com_problemas(oficina.lotes, problema(ID))
    ruim = escrita(troca("R$ 3.150,00", "R$ 6.510,00"))
    oficina.ia.escritas[ID] = [ruim, CONSERTO]
    assert oficina.rodar("graves") == 0
    primeiro, segundo = oficina.ia.de("escrever")
    assert "Por que voltou:" not in primeiro
    assert "aparece mais de uma vez" in bloco(segundo, "Por que voltou")
    assert '"sai": "R$ 3.150,00"' in bloco(segundo, "Sua resposta anterior")
    assert "R$ 6.510,00" in texto_atual(oficina.amb, ID)


def test_recusada_duas_vezes_pelo_programa_nada_muda(oficina: Oficina) -> None:
    do_caixa(oficina.lotes)
    com_problemas(oficina.lotes, problema(ID))
    oficina.ia.escritas[ID] = [escrita(troca("R$ 3.150,00", "R$ 6.510,00"))]
    antes = texto_atual(oficina.amb, ID)
    assert oficina.rodar("graves") == 0
    assert len(oficina.ia.de("escrever")) == 2 and oficina.ia.de("conferir") == []
    assert texto_atual(oficina.amb, ID) == antes
    assert oficina.resultados()[ID].situacao == "nao_consertada"
    assert "mais de uma vez" in (oficina.saida / "relatorio.md").read_text("utf-8")
    assert oficina.rodar("tudo") == 0  # não se paga de novo pela mesma receita
    assert len(oficina.ia.de("escrever")) == 2


def test_resposta_fora_do_formato_volta_uma_vez(oficina: Oficina) -> None:
    do_caixa(oficina.lotes)
    com_problemas(oficina.lotes, problema(ID))
    oficina.ia.escritas[ID] = ["não é o formato", CONSERTO]
    oficina.ia.conferencias[ID] = [{"nada": 1}, {"nada": 1}]
    assert oficina.rodar("graves") == 0
    assert (len(oficina.ia.de("escrever")), len(oficina.ia.de("conferir"))) == (2, 2)
    assert oficina.resultados()[ID].situacao == "nao_consertada"


# item 3 -------------------------------------------------------------------------------------


@pytest.mark.parametrize("novo", ["## Outro título\n\nTexto.", "<!-- elemento: C13 -->\nTexto."])
def test_titulo_ou_marcador_novo_reprova(oficina: Oficina, novo: str) -> None:
    do_caixa(oficina.lotes)
    assert _motivos(oficina, escrita(troca(FATOS, novo)))


# 3 ------------------------------------------------------------------------------------------


def test_norma_fora_da_lista_e_barrada(oficina: Oficina) -> None:
    do_caixa(oficina.lotes)
    ruim = escrita(troca(FATOS, FATOS + " Cabe a tutela (art. 300 do CPC)."))
    assert "não está na lista de normas permitidas" in _motivos(oficina, ruim)
    # A mesma norma, citada na correção proposta e conferida, pode.
    com_ela = problema(ID, correcao="Citar o art. 300 do CPC.")
    proposta = _conferir(oficina, ruim, com_ela)
    assert "art. 300 do CPC – Lei 13.105/2015" in proposta.novos[1]
    assert proposta.quantas_normas == 1
    assert "tutela de urgência" in proposta.acrescentadas[0]


def test_norma_de_fora_na_ficha_e_barrada(oficina: Oficina) -> None:
    do_caixa(oficina.lotes)
    na_lista = escrita(ficha=[da_ficha("normas", "", "CPC, art. 301")])
    assert "CPC, art. 301" in _motivos(oficina, na_lista)
    no_texto = escrita(ficha=[da_ficha("quando_usar", "", "Veja o art. 301 do CPC.")])
    assert "não está na lista de normas permitidas" in _motivos(oficina, no_texto)


def test_citacao_incompleta_reprova(oficina: Oficina) -> None:
    do_caixa(oficina.lotes)
    ruim = escrita(troca(FATOS, FATOS + " Veja o art. 9999."))
    assert "9999" in _motivos(oficina, ruim)


def test_precisa_de_norma_vai_para_a_lista_e_nao_impede_os_outros(oficina: Oficina) -> None:
    do_caixa(oficina.lotes)
    linhas = (
        problema(ID),
        problema(ID, DIREITO, problema="Falta a norma.", correcao="Citar a norma da multa."),
    )
    com_problemas(oficina.lotes, *linhas)
    oficina.ia.escritas[ID] = [
        {**CONSERTO, "problemas": escrita(
            respostas=["consertado", "precisa_de_norma"], falta="CPC, art. 537"
        )["problemas"]}
    ]  # fmt: skip
    assert oficina.rodar("graves") == 0
    assert "R$ 6.510,00" in texto_atual(oficina.amb, ID)
    [conferido] = oficina.ia.de("conferir")
    assert "à espera de uma norma" in conferido
    espera = (oficina.saida / "esperam_norma.csv").read_text("utf-8-sig").splitlines()
    assert espera[0] == "peticao;problema;trecho;correcao_proposta;norma_que_falta"
    assert espera[1:] == [f"{ID};Falta a norma.;{DIREITO};Citar a norma da multa.;CPC, art. 537"]
    # Outra norma que entre na lista não serve; a que faltava leva só este problema de novo.
    lista = oficina.lotes.raiz / "normas_conferidas.csv"
    fonte = "https://www.planalto.gov.br/x;31/12/2026"
    lista.write_text(lista.read_text("utf-8-sig") + f"CPC;art. 98;{fonte};gratuidade\n", "utf-8")
    assert oficina.rodar("tudo") == 0 and len(oficina.ia.de("escrever")) == 1
    lista.write_text(lista.read_text("utf-8-sig") + f"CPC;art. 537;{fonte};multa\n", "utf-8")
    atual = "A empresa só desconta o que a lei permite"
    com_multa = f"Cabe multa (art. 537 do CPC). {atual}"
    oficina.ia.escritas[ID] = [escrita(troca(atual, com_multa))]
    assert oficina.rodar("tudo") == 0
    pedido = oficina.ia.de("escrever")[1]
    assert "Falta a norma." in pedido and "ficaram sem valor" not in pedido
    assert "- CPC, art. 537: multa" in bloco(pedido, "Normas permitidas")
    assert "art. 537 do CPC – Lei 13.105/2015" in texto_atual(oficina.amb, ID)
    espera = (oficina.saida / "esperam_norma.csv").read_text("utf-8-sig").splitlines()
    assert len(espera) == 1


def test_so_precisa_de_norma_nao_paga_conferencia(oficina: Oficina) -> None:
    do_caixa(oficina.lotes)
    com_problemas(oficina.lotes, problema(ID))
    oficina.ia.escritas[ID] = [escrita(respostas=["precisa_de_norma"])]
    assert oficina.rodar("graves") == 0
    assert oficina.ia.de("conferir") == []
    assert oficina.resultados()[ID].situacao == "espera_norma"


# 4 ------------------------------------------------------------------------------------------

RECADOS = [
    # L10_055
    "A empresa sabe que deixar de atender às solicitações poderá ser considerado desistência da "
    "proposta [indicar o dispositivo do Decreto 11.129/2022 que trata da desistência, após "
    "conferir na fonte oficial].",
    "Se quiser manter o art. 38, use-o só para o momento da proposta.",
    # L14_057
    "Inserir após o parágrafo da violação da lei: “Do fundamento de norma de saúde”.",
    "A causa tem transcendência política, porque o acórdão desrespeita a [SÚMULA DO TST OU DO "
    "STF] sobre a validade das normas coletivas.",
    "Se não houver súmula aplicável, retirar a transcendência política.",
]


@pytest.mark.parametrize("recado", RECADOS)
def test_recado_no_texto_ou_na_ficha_e_barrado(oficina: Oficina, recado: str) -> None:
    do_caixa(oficina.lotes)
    assert "recado a quem escreve" in _motivos(oficina, escrita(troca(FATOS, recado)))
    na_ficha = escrita(ficha=[da_ficha("quando_usar", "", recado)])
    assert "recado a quem escreve" in _motivos(oficina, na_ficha)


# a ficha ------------------------------------------------------------------------------------


def test_as_trocas_da_ficha(oficina: Oficina) -> None:
    do_caixa(oficina.lotes)
    boa = escrita(
        ficha=[
            da_ficha("situacao_de_fato", "R$ 280,00 por mês", "R$ 300,00 por mês"),
            da_ficha("quando_usar", "", "Também no contrato encerrado."),
            da_ficha("fatos_a_substituir", "Salário", ""),
            da_ficha("pedidos", "", "Multa por desconto"),
        ]
    )
    ficha = _conferir(oficina, boa).ficha
    assert ficha is not None
    assert ficha.situacao_de_fato.endswith("R$ 300,00 por mês.")
    assert ficha.quando_usar.endswith("autorização. Também no contrato encerrado.")
    assert ficha.fatos_a_substituir == ["Valor e meses do desconto"]
    assert ficha.pedidos[-1] == "Multa por desconto"
    parte = escrita(ficha=[da_ficha("pedidos", "R$ 3.150,00", "R$ 6.510,00")])
    assert "não é uma das linhas" in _motivos(oficina, parte)
    ausente = escrita(ficha=[da_ficha("quando_usar", "não está lá", "x")])
    assert "tem de aparecer uma vez" in _motivos(oficina, ausente)


# 5 e 6 --------------------------------------------------------------------------------------


UM = "Problemas:\n<<<MATERIAL x\n### Problema 1 (x)\nSituação: y\n<<<FIM"


def _nao(**mudar: Any) -> Resposta:
    """A conferência de um problema só, aceita, menos no que `mudar` diz."""
    return IaFalsa.aceita(UM, **mudar)


def test_quem_confere_recebe_a_peticao_consertada_sem_a_justificativa(oficina: Oficina) -> None:
    do_caixa(oficina.lotes)
    com_problemas(oficina.lotes, problema(ID))
    oficina.ia.escritas[ID] = [CONSERTO]
    oficina.rodar("graves")
    [pedido] = oficina.ia.de("conferir")
    assert "SEGREDO DE QUEM ESCREVEU" not in pedido
    assert "O valor da causa é de R$ 6.510,00" in bloco(pedido, "Texto consertado")
    assert "Devolução de R$ 6.510,00" in bloco(pedido, "Ficha consertada")
    assert f"Saiu: {LINHA_B}" in bloco(pedido, "Trocas feitas")
    assert "ficaram sem valor" in bloco(pedido, "Problemas")


def test_se_faltar_a_tabela_a_conferencia_recusa(oficina: Oficina) -> None:
    do_caixa(oficina.lotes)
    com_problemas(oficina.lotes, problema(ID))
    sem_tabela = escrita(
        troca("O valor da causa é de R$ 3.150,00", "O valor da causa é de R$ 6.510,00")
    )
    oficina.ia.escritas[ID] = [sem_tabela, CONSERTO]
    nao = {"fecham": False, "porque": "A tabela soma R$ 3.150,00."}
    oficina.ia.conferencias[ID] = [
        _nao(contas=nao),
        _nao(),
    ]
    assert oficina.rodar("graves") == 0
    segundo = oficina.ia.de("escrever")[1]
    assert "as contas não fecham: A tabela soma R$ 3.150,00." in bloco(segundo, "Por que voltou")
    atual = texto_atual(oficina.amb, ID)
    assert "**R$ 6.510,00**" in atual and "valor da causa é de R$ 6.510,00" in atual


@pytest.mark.parametrize(
    "conferencia",
    [
        {"problemas": [{"numero": 1, "resolvido": False, "porque": "Continua."}]},
        {"problemas": []},
        {"datas": {"fecham": False, "porque": "O prazo não bate."}},
        {"defeitos_novos": [{"especie": "confissao", "trecho": "x", "porque": "Admite."}]},
    ],
)
def test_um_nao_volta_uma_vez_e_depois_nada_e_aplicado(
    oficina: Oficina, conferencia: dict[str, Any]
) -> None:
    do_caixa(oficina.lotes)
    com_problemas(oficina.lotes, problema(ID))
    oficina.ia.escritas[ID] = [CONSERTO]
    oficina.ia.conferencias[ID] = [_nao(**conferencia)]
    antes = texto_atual(oficina.amb, ID)
    assert oficina.rodar("graves") == 0
    assert (len(oficina.ia.de("escrever")), len(oficina.ia.de("conferir"))) == (2, 2)
    assert texto_atual(oficina.amb, ID) == antes
    assert not (oficina.amb.raiz / "saida" / "acervo" / "fichas").exists()
    assert oficina.resultados()[ID].situacao == "nao_consertada"


def test_a_norma_que_nao_sustenta_volta(oficina: Oficina) -> None:
    do_caixa(oficina.lotes)
    com_problemas(oficina.lotes, problema(ID, correcao="Citar o art. 300 do CPC."))
    com_norma = escrita(troca(FATOS, FATOS + " Cabe a tutela (art. 300 do CPC)."))
    oficina.ia.escritas[ID] = [com_norma]
    nao = [{"numero": 1, "sustenta": False, "porque": "É outra coisa."}]
    oficina.ia.conferencias[ID] = [_nao(normas=nao)]
    oficina.rodar("graves")
    assert "a norma acrescentada 1 não sustenta" in oficina.ia.de("escrever")[1]


@pytest.mark.parametrize("resposta", ["nao_procede", "ja_resolvido"])
def test_o_que_nao_muda_tambem_e_conferido(oficina: Oficina, resposta: str) -> None:
    do_caixa(oficina.lotes)
    com_problemas(oficina.lotes, problema(ID))
    oficina.ia.escritas[ID] = [escrita(respostas=[resposta]), CONSERTO]
    discorda = [{"numero": 1, "resolvido": False, "porque": "O erro existe."}]
    oficina.ia.conferencias[ID] = [_nao(problemas=discorda), _nao()]
    assert oficina.rodar("graves") == 0
    assert "O erro existe." in bloco(oficina.ia.de("escrever")[1], "Por que voltou")
    assert "R$ 6.510,00" in texto_atual(oficina.amb, ID)
    assert TABELA not in texto_atual(oficina.amb, ID)
