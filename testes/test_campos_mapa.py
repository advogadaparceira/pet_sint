"""Teste de aceite dos briefs 060 e 061: a resposta da IA conferida, a conta, o texto para o
agente e o resumo. A B07 é a petição-modelo inteira, como estava em 27/12/2026."""

from __future__ import annotations

import datetime
import json
from typing import Any

import pytest

from campos import contas, mapa
from campos.candidatos import Buscador
from campos.formatos import ItemDoPedido, Mapa, MapaRespondido, ler_config
from fabrica.comum.arquivos import Arquivos
from fabrica.conferencia import citacao_completa, citacoes
from testes.test_campos_candidatos import RAIZ

AGORA = datetime.datetime(2026, 12, 27, 12, 0, tzinfo=datetime.UTC)
B07 = """DOCUMENTO SINTÉTICO — FICTÍCIO

## Endereçamento

AO JUÍZO DO [Nº] JUIZADO ESPECIAL CÍVEL DA COMARCA DE [CIDADE/UF]

## Qualificação das Partes

**[NOME DA PARTE AUTORA]**, [QUALIFICAÇÃO DA PARTE AUTORA], inscrito(a) no CPF sob o nº [CPF/CNPJ DA PARTE AUTORA], residente e domiciliado(a) em [ENDEREÇO DA PARTE AUTORA],
por seu advogado, conforme procuração anexa (doc. 1), outorgada com os poderes gerais do foro e com poderes especiais para transigir, desistir, renunciar, receber e dar quitação, inclusive para celebrar acordo na audiência de conciliação e levantar os valores que a ré vier a depositar,
vem, com fundamento no art. 14 da Lei 9.099/1995 e no art. 319 do Código de Processo Civil, propor **AÇÃO DE OBRIGAÇÃO DE FAZER CUMULADA COM REPETIÇÃO DE INDÉBITO EM DOBRO E INDENIZAÇÃO POR DANO MORAL**
em face de **[NOME DA PARTE RÉ]**, [QUALIFICAÇÃO DA PARTE RÉ], inscrita no CNPJ sob o nº [CNPJ DA PARTE RÉ], com sede em [ENDEREÇO DA PARTE RÉ], pelos fatos e fundamentos a seguir expostos.

Requer que todas as intimações e publicações relativas a este processo sejam feitas exclusivamente em nome de [NOME DO ADVOGADO], [OAB/UF Nº], sob pena de nulidade.

## Dos Fatos

1. Desde [DATA DE CONTRATAÇÃO DO PLANO], o autor é titular de uma linha móvel pós-paga da ré, no plano de R$ 69,90 mensais, com franquia de internet, ligações e mensagens, pago por débito automático em sua conta-corrente (doc. 4). Foi esse o único serviço que contratou.

2. A partir da fatura com vencimento em [DATA DE VENCIMENTO DA PRIMEIRA FATURA COM O PACOTE], passou a constar, ao lado da mensalidade do plano, a rubrica “pacote adicional”, no valor de R$ 49,90 por mês. O valor mensal da fatura subiu de R$ 69,90 para R$ 119,80. Como o pagamento era debitado automaticamente, a cobrança foi quitada sem que o autor tivesse oportunidade de recusá-la.

3. O pacote foi cobrado e pago em 8 faturas consecutivas, da que venceu em [DATA DE VENCIMENTO DA PRIMEIRA FATURA COM O PACOTE] à que venceu em [DATA DE VENCIMENTO DA OITAVA FATURA COM O PACOTE], no total de R$ 399,20 (8 × R$ 49,90), conforme as faturas detalhadas e os extratos bancários (docs. 5 e 6).

4. Em [DATA DE CONSTATAÇÃO DA COBRANÇA], ao conferir o extrato bancário, o autor notou que o débito da operadora era bem superior ao preço do plano. Consultou as faturas detalhadas no aplicativo da ré e encontrou a rubrica do pacote em todos os oito meses.

5. O autor nunca contratou esse pacote. Não aceitou oferta por telefone, mensagem de texto, aplicativo ou loja; não assinou termo de adesão; não recebeu confirmação de contratação, contrato ou gravação de aceite; e não fez uso de nenhum serviço que não estivesse incluído no plano original.

6. Na data do ajuizamento, o pacote continua ativo na linha e aparece na fatura do mês corrente (doc. 7). Sem ordem judicial, a cobrança de R$ 49,90 seguirá sendo debitada todo mês.

7. Em síntese: a ré incluiu na conta do autor um serviço que ele não pediu, cobrou-o durante 8 meses e recebeu R$ 399,20 por débito automático, sem qualquer contrapartida contratada. Esses fatos fundamentam os pedidos de cancelamento do pacote, de restituição em dobro do que foi pago e de reparação do dano moral.

## Do Direito

### Da relação de consumo

O autor utiliza o serviço de telefonia móvel como destinatário final e é consumidor (art. 2º do CDC). A ré presta, mediante remuneração, serviço de telecomunicações no mercado de consumo e é fornecedora (art. 3º do CDC). A demanda é regida pelo Código de Defesa do Consumidor, e a ré responde, independentemente de culpa, pelos danos causados por defeitos na prestação do serviço e por informações insuficientes ou inadequadas sobre sua fruição (art. 14 do CDC). Faturar um serviço que o consumidor não contratou é defeito na prestação do serviço de cobrança, que deve refletir apenas o que foi ajustado.

### Da cobrança por serviço não contratado

Sem manifestação de vontade do autor há expressa violação do inc. III do art. 39 do CDC (Lei 8.078/90); não há contratação do pacote, e sem contratação não há obrigação de pagar. O autor não tem como provar que não aceitou uma oferta que nunca recebeu, e a prova desse fato negativo não pode ser exigida dele. Quem lançou a cobrança é a ré, e só ela detém os registros de adesão, as gravações das centrais de atendimento, os logs do aplicativo e os sistemas de ativação de serviços da linha. Se não exibir prova idônea de que o próprio autor solicitou o pacote, deve ser reconhecida a inexigibilidade das 8 cobranças de R$ 49,90 e determinado o cancelamento do serviço. Nem mesmo eventual uso de algum recurso vinculado ao pacote supriria o consentimento: o autor jamais o usou, e o fornecedor não pode criar obrigação ativando unilateralmente um serviço e esperando que o consumidor o descubra na fatura.

### Da alegação previsível de contratação por canal remoto ou por parceiro: excludente que não se aplica

É previsível que a ré sustente que o pacote foi aceito por mensagem de texto, por clique no aplicativo ou por intermédio de empresa parceira que oferece conteúdo na linha. Nenhuma dessas alegações afasta sua responsabilidade. O art. 14, § 3º, do CDC só a exclui se o fornecedor provar que o defeito inexiste (inciso I) ou que a culpa é exclusiva do consumidor ou de terceiro (inciso II). Quanto ao inciso I, a ré teria de exibir registro inequívoco do aceite do autor, e não uma tela genérica de sistema produzida por ela mesma. Quanto ao inciso II, a cobrança só chegou ao autor porque a ré a incluiu na própria fatura e a debitou de sua conta: ainda que o serviço fosse de um parceiro, foi a ré quem ativou, faturou e recebeu. Sua conduta foi indispensável ao dano, e o risco de ativações indevidas é inerente à atividade de quem vende serviços adicionais em massa e lucra com eles.

### Da restituição em dobro

O consumidor cobrado em quantia indevida tem direito à repetição do indébito por valor igual ao dobro do que pagou em excesso, com correção monetária e juros legais, salvo engano justificável (art. 42, parágrafo único, do CDC). Os três pressupostos estão presentes: houve cobrança, ela era indevida, porque o serviço não foi contratado, e o autor efetivamente pagou R$ 399,20, debitados de sua conta. Não há engano justificável. Engano é erro pontual e explicável, como uma falha isolada de digitação. Aqui, a ré incluiu por iniciativa própria um serviço que não foi pedido e o manteve na fatura por 8 meses seguidos, recebendo todo mês. A reiteração mostra que a cobrança decorreu da forma como a ré opera, não de um acidente. A restituição deve ser, portanto, de R$ 798,40, com correção desde cada pagamento. Pela mesma razão, os valores do pacote que vierem a ser debitados depois do ajuizamento, até o efetivo cancelamento, devem ser restituídos também em dobro.

### Do dano moral

É direito básico do consumidor a efetiva reparação dos danos patrimoniais e morais (art. 6º, VI, do CDC). Quem, por ação ou omissão, viola direito e causa dano a outrem, ainda que exclusivamente moral, comete ato ilícito (art. 186 do Código Civil), assim como quem exerce um direito excedendo os limites da boa-fé (art. 187), e fica obrigado a repará-lo (art. 927). A ré tem o direito de cobrar pelo serviço contratado, mas o exerceu além desse limite ao embutir na conta do autor um acréscimo de mais de 70% sobre a mensalidade, retirado diretamente de sua conta bancária por 8 meses, sem autorização. O dano não decorre de um aborrecimento isolado: o autor teve seu patrimônio desfalcado mês a mês por quem tinha acesso autorizado à sua conta apenas para pagar o plano, perdeu a confiança no débito automático, foi obrigado a revisar faturas e extratos de oito meses para reconstituir a cobrança e precisa recorrer ao Judiciário para fazer cessar uma cobrança que continua ativa. A indenização mede-se pela extensão do dano (art. 944 do Código Civil). O valor de R$ 3.000,00 é proporcional à duração da cobrança, à sua repetição e à necessidade de desestimular a prática, sem gerar enriquecimento indevido.

### Da inversão do ônus da prova

O art. 6º, VIII, do CDC autoriza o juiz a inverter o ônus da prova em favor do consumidor quando a alegação for verossímil ou ele for hipossuficiente. Os dois requisitos estão presentes. A alegação é verossímil: as faturas detalhadas mostram a rubrica de R$ 49,90 em oito meses seguidos, os extratos comprovam os pagamentos e a fatura atual mostra o pacote ainda ativo. O autor é hipossuficiente quanto à prova: não tem acesso aos registros de ativação de serviços da linha, às gravações das centrais de atendimento, aos logs do aplicativo nem a eventuais contratos com parceiros da ré. Requer expressamente a inversão, decretada antes da instrução, para que a ré saiba que lhe cabe exibir a prova de que o autor contratou o pacote.

## Dos Pedidos

Diante do exposto, o autor requer:

a) a citação da ré, por via postal com aviso de recebimento, para comparecer à audiência de conciliação e, querendo, apresentar defesa, sob pena de revelia;

b) a inversão do ônus da prova, com fundamento no art. 6º, VIII, do CDC, decretada antes da instrução, cabendo à ré exibir a prova de contratação do pacote adicional pelo autor, com os registros de ativação, gravações e logs correspondentes;

c) a declaração de inexigibilidade das cobranças do pacote adicional de R$ 49,90 lançadas na linha do autor;

d) a condenação da ré na obrigação de cancelar o pacote adicional no prazo de 5 (cinco) dias contados da intimação e de abster-se de voltar a cobrá-lo, sob pena de multa de R$ 100,00 por cobrança indevida lançada após o prazo, limitada a R$ 2.000,00;

e) a condenação da ré a restituir em dobro o valor pago, no total de R$ 798,40 (2 × R$ 399,20), com correção monetária desde cada pagamento e juros de mora desde a citação;

f) a condenação da ré a restituir em dobro os valores do pacote que forem debitados após o ajuizamento, até o efetivo cancelamento, com correção monetária desde cada pagamento e juros de mora desde a citação;

g) a condenação da ré ao pagamento de indenização por dano moral de R$ 3.000,00, com correção monetária desde o arbitramento e juros de mora desde a citação;

h) a produção das provas indicadas abaixo;

i) a condenação da ré em custas e honorários advocatícios caso recorra e seja vencida, nos termos do art. 55 da Lei 9.099/1995.

## Das Provas

O autor pretende provar os fatos por:

a) prova documental, com os documentos relacionados abaixo;

b) exibição, pela ré, dos registros de ativação do pacote adicional na linha do autor, com data, hora e canal, das gravações de atendimento e de eventual aceite, dos logs do aplicativo e do contrato com o parceiro responsável pelo serviço, se houver;

c) depoimento pessoal do preposto da ré.

Documentos que acompanham esta inicial:

1. Procuração com poderes gerais do foro e poderes especiais;
2. Documento de identidade e CPF do autor;
3. Comprovante de residência;
4. Comprovante de contratação do plano móvel de R$ 69,90 mensais em [DATA DE CONTRATAÇÃO DO PLANO], com a autorização de débito automático;
5. Faturas detalhadas das 8 cobranças, de [DATA DE VENCIMENTO DA PRIMEIRA FATURA COM O PACOTE] a [DATA DE VENCIMENTO DA OITAVA FATURA COM O PACOTE], com a rubrica “pacote adicional” de R$ 49,90;
6. Extratos bancários com os débitos automáticos das 8 faturas, no valor de R$ 119,80 cada;
7. Fatura do mês corrente, com o pacote ainda ativo.

## Da Audiência de Conciliação

Nos termos do art. 319, VII, do Código de Processo Civil, o autor manifesta interesse na audiência de conciliação, na qual poderá celebrar acordo por meio de seu advogado, que tem poderes especiais para transigir.

## Do Valor da Causa

Atribui-se à causa o valor de **R$ 3.798,40**, que corresponde à soma dos pedidos cumulados (arts. 291 e 292, VI, do Código de Processo Civil): R$ 798,40, restituição em dobro dos valores pagos, e R$ 3.000,00, valor pretendido a título de dano moral (art. 292, V). O valor está dentro do limite de quarenta salários mínimos do art. 3º, I, da Lei 9.099/1995.

## Encerramento

Termos em que pede a procedência dos pedidos.

[LOCAL], [DATA].

[NOME DO ADVOGADO]
[OAB/UF Nº]"""  # noqa: E501

RESUMO = {
    "problema": "Consumidor de telefonia pagou por serviço que não contratou e quer cancelar.",
    "resumo": "Consumidor de telefonia pagou por meses, em débito automático, um serviço que não "
    "contratou. Quer cancelar o serviço, receber em dobro o que pagou e ser indenizado por dano "
    "moral.",
    "momento": "ainda não há processo",
    "provas": ["faturas detalhadas", "extratos bancários"],
}
PACOTE, TOTAL = "[VALOR MENSAL DO PACOTE]", "[TOTAL PAGO]"
FATURAS, DOBRO = "[QUANTIDADE DE FATURAS]", "[VALOR A RESTITUIR EM DOBRO]"


@pytest.fixture(scope="module")
def buscador() -> Buscador:
    normas = citacoes.normas(Arquivos(RAIZ), do_responsavel=())
    return Buscador(ler_config().unidades, normas)


def _item(buscador: Buscador, texto: str, dependem: tuple[str, ...] = ()) -> ItemDoPedido:
    return mapa.montar_item("b01_B07", 5, texto, buscador.achar(texto), dependem)


def _resposta(
    campos: list[tuple[str, list[int], str]],
    ficam: list[tuple[list[int], str]] | None = None,
    **mudar: Any,
) -> MapaRespondido:
    return MapaRespondido.model_validate(
        {
            "id": "b01_B07",
            "campos": [{"nome": n, "ocorrencias": o, "conta": c} for n, o, c in campos],
            "ficam": [{"ocorrencias": o, "motivo": m} for o, m in ficam or []],
            "papeis": [],
            **RESUMO,
            **mudar,
        }
    )


def _conferir(buscador: Buscador, item: ItemDoPedido, resposta: MapaRespondido) -> Mapa:
    return mapa.conferir(item, resposta, ler_config(), "haiku", AGORA)


def _motivos(buscador: Buscador, texto: str, resposta: MapaRespondido) -> str:
    with pytest.raises(mapa.Recusada) as erro:
        _conferir(buscador, _item(buscador, texto), resposta)
    return str(erro.value)


# 2, a B07 inteira ---------------------------------------------------------------------------


def _da_b07(item: ItemDoPedido) -> MapaRespondido:
    nomes = {
        "R$ 69,90": ("[VALOR MENSAL DO PLANO]", ""),
        "R$ 49,90": (PACOTE, ""),
        "R$ 119,80": ("[VALOR MENSAL DA FATURA]", f"[VALOR MENSAL DO PLANO] + {PACOTE}"),
        "R$ 399,20": (TOTAL, f"{FATURAS} × {PACOTE}"),
        "R$ 798,40": (DOBRO, f"2 × {TOTAL}"),
        "R$ 3.000,00": ("[VALOR DO DANO MORAL]", ""),
        "R$ 3.798,40": ("[VALOR DA CAUSA]", f"{DOBRO} + [VALOR DO DANO MORAL]"),
        "R$ 100,00": ("[MULTA POR COBRANÇA]", ""),
        "R$ 2.000,00": ("[LIMITE DA MULTA]", ""),
        "70": ("[AUMENTO DA FATURA]", ""),
        "8": (FATURAS, ""),
        "oito": ("[QUANTIDADE DE FATURAS POR EXTENSO]", ""),
        "5": ("[PRAZO PARA CANCELAR]", ""),
        "cinco": ("[PRAZO PARA CANCELAR POR EXTENSO]", ""),
    }
    juntos: dict[str, list[int]] = {}
    ficam = []
    for c in item.candidatos:
        if c.texto in ("quarenta", "2", "três", "dois"):
            ficam.append(c.numero)
        else:
            juntos.setdefault(c.texto, []).append(c.numero)
    return _resposta([(nomes[t][0], o, nomes[t][1]) for t, o in juntos.items()], [(ficam, "lei")])


def test_a_b07_inteira(buscador: Buscador) -> None:
    item = _item(buscador, B07)
    lido = _conferir(buscador, item, _da_b07(item))
    novo = mapa.texto_com_campos(B07, lido)
    assert (
        f"em {FATURAS} faturas consecutivas, da que venceu em "
        "[DATA DE VENCIMENTO DA PRIMEIRA FATURA COM O PACOTE]" in novo
    )
    assert f"no total de {TOTAL} ({FATURAS} × {PACOTE}), conforme" in novo
    assert "R$" not in novo
    pacote = next(c for c in lido.campos if c.nome == PACOTE)
    assert pacote.exemplo == "R$ 49,90" and len(pacote.ocorrencias) == B07.count("R$ 49,90")
    dobro = next(c for c in lido.campos if c.nome == DOBRO)
    assert (dobro.exemplo, dobro.conta) == ("R$ 798,40", f"2 × {TOTAL}")
    assert lido.contas_fora == []
    # O número da lei fica como está, e o texto volta letra por letra.
    assert "limite de quarenta salários mínimos do art. 3º, I, da Lei 9.099/1995" in novo
    assert f"(2 × {TOTAL})" in novo
    assert mapa.com_os_exemplos(novo, lido) == B07


def test_a_b07_com_as_citacoes_completas_volta_identica(buscador: Buscador) -> None:
    """Brief 061: o número da lei acrescentado é citação, e não vira candidato."""
    completa = citacao_completa.ler(Arquivos(RAIZ)).completar(B07, peticao=B07).texto
    assert "(art. 2º do CDC – Lei 8.078/90)" in completa
    item = _item(buscador, completa)
    assert [c.texto for c in item.candidatos] == [c.texto for c in buscador.achar(B07)]
    lido = _conferir(buscador, item, _da_b07(item))
    novo = mapa.texto_com_campos(completa, lido)
    assert "(art. 2º do CDC – Lei 8.078/90)" in novo
    assert mapa.com_os_exemplos(novo, lido) == completa


# Brief 061, a tabela e a versão da regra -----------------------------------------------------


def test_a_ia_recebe_a_linha_e_o_titulo_da_coluna(buscador: Buscador) -> None:
    texto = (
        "Foram 3 cargos.\n\n| Cargo | Vagas | Salário |\n|---|---|---|\n"
        "| Professora | 20 | R$ 10,00 |"
    )
    pedido = mapa.texto_do_pedido(_item(buscador, texto), "{}")
    assert "1 = 3 (quantidade)\n" in pedido
    linha = "linha: | Professora | 20 | R$ 10,00 |"
    assert f"2 = 20 (quantidade; coluna: Vagas; {linha})" in pedido
    assert f"3 = R$ 10,00 (valor em reais; coluna: Salário; {linha})" in pedido


def test_o_ano_vai_com_o_nome_dele_e_entra_em_conta(buscador: Buscador) -> None:
    texto = "Entrou em 2019 e saiu em 2024, depois de 5 anos."
    item = _item(buscador, texto)
    assert "1 = 2019 (ano)" in mapa.texto_do_pedido(item, "{}")
    entrada, saida = "[ANO DA ADMISSÃO]", "[ANO DA DEMISSÃO]"
    campos = [(entrada, [1], ""), (saida, [2], ""), ("[ANOS]", [3], f"{saida} − {entrada}")]
    lido = _conferir(buscador, item, _resposta(campos))
    assert lido.contas_fora == [] and lido.campos[0].tipo == "ano"


def test_o_mapa_guarda_a_versao_da_regra(buscador: Buscador) -> None:
    lido = _conferir(buscador, _item(buscador, "Sem número."), _resposta([]))
    assert lido.regra == Buscador.regra
    # O mapa gravado antes do brief 061 não diz a regra: é a primeira.
    antigo = json.loads(lido.model_dump_json())
    del antigo["regra"]
    assert Mapa.model_validate_json(json.dumps(antigo)).regra == 1 < Buscador.regra


# 3 e 4 --------------------------------------------------------------------------------------


def test_mesmo_numero_com_dois_papeis_vira_dois_campos(buscador: Buscador) -> None:
    texto = "Deve R$ 500,00 de aluguel e R$ 500,00 de multa."
    lido = _conferir(
        buscador,
        _item(buscador, texto),
        _resposta([("[VALOR DO ALUGUEL]", [1], ""), ("[VALOR DA MULTA]", [2], "")]),
    )
    assert mapa.texto_com_campos(texto, lido) == (
        "Deve [VALOR DO ALUGUEL] de aluguel e [VALOR DA MULTA] de multa."
    )


def test_o_exemplo_volta_na_forma_de_cada_ocorrencia(buscador: Buscador) -> None:
    texto = "Pagou R$ 3.000,00. Repito: R$ 3 mil, ou 3.000 reais. Já [VALOR JÁ PAGO] não conta."
    lido = _conferir(buscador, _item(buscador, texto), _resposta([("[VALOR PAGO]", [1, 2, 3], "")]))
    novo = mapa.texto_com_campos(texto, lido)
    assert novo.count("[VALOR PAGO]") == 3
    assert mapa.com_os_exemplos(novo, lido) == texto


# 5 ------------------------------------------------------------------------------------------

TRES = "Deve R$ 500,00, em 5 (cinco) parcelas, no [PRAZO]."


@pytest.mark.parametrize(
    ("campos", "ficam", "diz"),
    [
        ([("[VALOR]", [1], ""), ("[PARCELAS]", [2], "")], [], "3"),
        ([("[VALOR]", [1], ""), ("[PARCELAS]", [1, 2], "")], [([3], "outro")], "1"),
        ([("[VALOR]", [1, 2], "")], [([3], "outro")], "[VALOR]"),
        ([("[VALOR]", [1], ""), ("[PARCELAS]", [2, 9], "")], [([3], "outro")], "9"),
        ([("[VALOR]", [1], ""), ("[VALOR]", [2], "")], [([3], "outro")], "[VALOR]"),
        ([("[PRAZO]", [1], "")], [([2, 3], "outro")], "[PRAZO]"),
        ([("valor", [1], "")], [([2, 3], "outro")], "[valor]"),
        ([("MULTA DE 10%", [1], "")], [([2, 3], "outro")], "[MULTA DE 10%]"),
        ([("", [1], "")], [([2, 3], "outro")], "[]"),
        ([("VALOR", [1], ""), ("[VALOR]", [2], "")], [([3], "outro")], "mais de um campo"),
        ([("[valor]", [1], "")], [([2, 3], "outro")], "[valor]"),
        ([("[MULTA DE 10%]", [1], "")], [([2, 3], "outro")], "[MULTA DE 10%]"),
        ([("[VALOR]", [1], ""), ("[PARCELAS]", [2, 3], "")], [], "POR EXTENSO"),
        ([("[VALOR POR EXTENSO]", [1], "")], [([2, 3], "outro")], "POR EXTENSO"),
        ([("[VALOR]", [1], ""), ("[PARCELAS]", [], "")], [([2, 3], "outro")], "[PARCELAS]"),
    ],
)
def test_resposta_errada_e_recusada_com_o_motivo(
    buscador: Buscador,
    campos: list[tuple[str, list[int], str]],
    ficam: list[tuple[list[int], str]],
    diz: str,
) -> None:
    assert diz in _motivos(buscador, TRES, _resposta(campos, ficam))


def test_por_extenso_tem_o_valor_do_algarismo(buscador: Buscador) -> None:
    certa = [("[PARCELAS]", [1], ""), ("[PARCELAS POR EXTENSO]", [2], "")]
    lido = _conferir(buscador, _item(buscador, "em 5 (cinco) parcelas"), _resposta(certa))
    assert mapa.texto_com_campos("em 5 (cinco) parcelas", lido) == (
        "em [PARCELAS] ([PARCELAS POR EXTENSO]) parcelas"
    )
    assert "valor" in _motivos(buscador, "em 5 (seis) parcelas", _resposta(certa))


# 6 e 7, a conta -----------------------------------------------------------------------------


def test_conta_que_nao_fecha_sai_e_o_campo_fica(buscador: Buscador) -> None:
    texto = "Foram 3 parcelas de R$ 10,00, no total de R$ 40,00."
    lido = _conferir(
        buscador,
        _item(buscador, texto),
        _resposta(
            [
                ("[PARCELAS]", [1], ""),
                ("[VALOR DA PARCELA]", [2], ""),
                ("[TOTAL]", [3], "[PARCELAS] × [VALOR DA PARCELA]"),
            ]
        ),
    )
    total = next(c for c in lido.campos if c.nome == "[TOTAL]")
    assert total.conta is None and "[TOTAL]" in mapa.texto_com_campos(texto, lido)
    [fora] = lido.contas_fora
    assert (fora.campo, fora.conta) == ("[TOTAL]", "[PARCELAS] × [VALOR DA PARCELA]")
    assert "30,00" in fora.porque and "40,00" in fora.porque


VALORES = {"[A]": "10", "[B]": "4", "[C]": "3"}


@pytest.mark.parametrize(
    ("conta", "resultado"),
    [
        ("[A] + [B] × [C]", "22"),
        ("[A] − [B] − [C]", "3"),
        ("[A] × 1.000,50", "10005"),
        ("[A] = [B] × 2,5", "10"),
        ("[A] × [B] ÷ 100", "0.4"),
    ],
)
def test_conta(conta: str, resultado: str) -> None:
    assert contas.calcular(conta, "[A]", VALORES | {"[A]": "10"}) == contas.numero(resultado)


@pytest.mark.parametrize(
    "conta",
    [
        "__import__('os').system('true')",
        "[B] ** 9999999",
        "[B] × (2 + [C])",
        "[B].__class__",
        "[B] +",
        "× [B]",
        "[B] [C]",
        "[Z] × 2",
        "[B] ÷ 0",
        "[C] = [B] × 2",
        "2; [B]",
        "",
    ],
)
def test_conta_estranha_nunca_e_executada(conta: str) -> None:
    with pytest.raises(contas.ErroConta):
        contas.calcular(conta, "[A]", VALORES)


def test_conta_que_depende_dela_mesma_sai(buscador: Buscador) -> None:
    texto = "O total de R$ 30,00: R$ 10,00 de multa e R$ 20,00 de aluguel."
    lido = _conferir(
        buscador,
        _item(buscador, texto),
        _resposta(
            [
                ("[TOTAL]", [1], "[MULTA] + [ALUGUEL]"),
                ("[MULTA]", [2], "[TOTAL] − [ALUGUEL]"),
                ("[ALUGUEL]", [3], ""),
            ]
        ),
    )
    assert [c.conta for c in lido.campos] == ["[MULTA] + [ALUGUEL]", None, None]
    assert [f.campo for f in lido.contas_fora] == ["[MULTA]"]


# 8 ------------------------------------------------------------------------------------------


def test_prazo_da_lei_fica_igual(buscador: Buscador) -> None:
    texto = "Tem 15 dias para contestar e deve R$ 80,00."
    lido = _conferir(
        buscador, _item(buscador, texto), _resposta([("[DÍVIDA]", [2], "")], [([1], "lei")])
    )
    assert mapa.texto_com_campos(texto, lido) == "Tem 15 dias para contestar e deve [DÍVIDA]."
    assert [(f.texto, f.motivo) for f in lido.ficam] == [("15", "lei")]


# 9 ------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("mudar", "diz"),
    [
        ({"resumo": "Pagou R$ 49,90 por um serviço que não pediu."}, "número"),
        ({"resumo": "Foi cobrado em 2 contas."}, "número"),
        ({"resumo": "Foi cobrado em R$ sem fim."}, "número"),
        ({"resumo": "Quer de volta os % cobrados."}, "número"),
        ({"provas": ["contrato", "art. 14 do Código"]}, "artigo"),
        ({"problema": "[NOME DA PARTE AUTORA] pagou o que não devia."}, "colchetes"),
        ({"resumo": "Pede a devolução pelo art. quarto do Código."}, "artigo"),
        ({"provas": ["fatura de R$ 10,00"]}, "número"),
        ({"momento": ""}, "momento"),
        ({"provas": []}, "provas"),
        ({"resumo": "Muito longo. " * 60}, "600"),
    ],
)
def test_resumo_errado_e_recusado(buscador: Buscador, mudar: dict[str, Any], diz: str) -> None:
    assert diz in _motivos(buscador, "Sem número.", _resposta([], **mudar))


def test_resumo_com_numero_por_extenso_passa(buscador: Buscador) -> None:
    """Brief 064, seção 3."""
    mudar = {"resumo": "Tem duas contas e pagou por oito meses.", "provas": ["dois extratos"]}
    lido = _conferir(buscador, _item(buscador, "Sem número."), _resposta([], **mudar))
    assert lido.resumo.resumo == mudar["resumo"] and lido.resumo.provas == mudar["provas"]


# Brief 064, seção 1: os colchetes ------------------------------------------------------------


@pytest.mark.parametrize(
    "nome",
    [
        "VALOR DA CAUSA",
        "[VALOR DA CAUSA",
        "VALOR DA CAUSA]",
        " [VALOR DA CAUSA] ",
        " VALOR DA CAUSA",
    ],
)
def test_o_programa_completa_os_colchetes(buscador: Buscador, nome: str) -> None:
    lido = _conferir(buscador, _item(buscador, "Dá R$ 5,00."), _resposta([(nome, [1], "")]))
    assert [c.nome for c in lido.campos] == ["[VALOR DA CAUSA]"]


def test_a_conta_com_nomes_sem_colchetes_fecha(buscador: Buscador) -> None:
    texto = "Deve R$ 10,00 e R$ 4,00, em 2 vezes, no total de R$ 18,00."
    curto, longo = "VALOR DA PARCELA", "VALOR DA PARCELA 2"
    contas_escritas = [
        f"{longo} × VEZES + {curto}",
        f"[{longo}] × VEZES + [{curto}]",
        f"[{longo} × VEZES] + {curto}",
        f"TOTAL = {longo} × [VEZES] + {curto}",
    ]
    for conta in contas_escritas:
        campos = [(curto, [1], ""), (longo, [2], ""), ("VEZES", [3], ""), ("TOTAL", [4], conta)]
        lido = _conferir(buscador, _item(buscador, texto), _resposta(campos))
        assert lido.contas_fora == []
        total = next(c for c in lido.campos if c.nome == "[TOTAL]")
        assert total.conta is not None
        assert total.conta.endswith(f"[{longo}] × [VEZES] + [{curto}]")


def test_nome_que_a_resposta_nao_deu_nao_ganha_colchetes(buscador: Buscador) -> None:
    texto = "Deve R$ 10,00, no total de R$ 20,00."
    conta = "VALOR DA PARCELA ANTIGA + [VALOR DA PARCELA]"
    campos = [("VALOR DA PARCELA", [1], ""), ("TOTAL", [2], conta)]
    lido = _conferir(buscador, _item(buscador, texto), _resposta(campos))
    assert [(f.campo, f.conta) for f in lido.contas_fora] == [("[TOTAL]", conta)]


# Brief 065, seção 4: o nome arrumado ---------------------------------------------------------


@pytest.mark.parametrize(
    ("escrito", "certo"),
    [
        ("[DESPESA COM ROUPAS, TRANSPORTE E LAZER]", "[DESPESA COM ROUPAS TRANSPORTE E LAZER]"),
        ("VALOR DAS CONTAS DE ÁGUA, LUZ E GÁS", "[VALOR DAS CONTAS DE ÁGUA LUZ E GÁS]"),
        ("[VALOR DO TRIBUTO NA DENÚNCIA SEM R$]", "[VALOR DO TRIBUTO NA DENÚNCIA SEM]"),
        ("[PERCENTUAL DO ACRÉSCIMO DO ART. 467]", "[PERCENTUAL DO ACRÉSCIMO]"),
        ("[MULTA DA ART 523-A PEDIDA]", "[MULTA PEDIDA]"),
        ("[MULTA ART. 1.022-B]", "[MULTA]"),
        ("[VALOR  DA   CAUSA]", "[VALOR DA CAUSA]"),
        ("[TOTAL DO ALUGUEL DO GALPÃO 1 NO PERÍODO]", "[TOTAL DO ALUGUEL DO GALPÃO 1 NO PERÍODO]"),
        ("[PERDAS DA LINHA 12 NO ANO ANTERIOR]", "[PERDAS DA LINHA 12 NO ANO ANTERIOR]"),
        ("[VALOR DA PARTE]", "[VALOR DA PARTE]"),
    ],
)
def test_o_programa_arruma_o_nome(buscador: Buscador, escrito: str, certo: str) -> None:
    lido = _conferir(buscador, _item(buscador, "Dá R$ 5,00."), _resposta([(escrito, [1], "")]))
    assert [c.nome for c in lido.campos] == [certo]


@pytest.mark.parametrize("nome", ["[TOTAL DE 100 DIAS]", "[1 GALPÃO]", "[12]", "[VALOR: TOTAL]"])
def test_nome_que_continua_fora_do_formato(buscador: Buscador, nome: str) -> None:
    assert "não segue o formato" in _motivos(buscador, "Dá R$ 5,00.", _resposta([(nome, [1], "")]))


def test_a_conta_segue_o_nome_arrumado(buscador: Buscador) -> None:
    texto = "Deve R$ 10,00 e R$ 4,00, no total de R$ 14,00."
    agua, multa = "[ÁGUA, LUZ E GÁS]", "MULTA DO ART. 467"
    campos = [(agua, [1], ""), (multa, [2], ""), ("TOTAL", [3], f"{agua} + {multa}")]
    lido = _conferir(buscador, _item(buscador, texto), _resposta(campos))
    assert lido.contas_fora == []
    assert lido.campos[2].conta == "[ÁGUA LUZ E GÁS] + [MULTA]"


def test_dois_nomes_que_ficam_iguais_sao_recusados(buscador: Buscador) -> None:
    texto = "Deve R$ 10,00 e R$ 4,00."
    campos = [("[MULTA DO ART. 467]", [1], ""), ("[MULTA DO ART. 477]", [2], "")]
    assert "mais de um campo" in _motivos(buscador, texto, _resposta(campos))


def test_o_nome_que_ja_esta_no_texto_nao_e_arrumado(buscador: Buscador) -> None:
    """O papel aponta para o nome como a petição o escreve; só o que não é dela se arruma."""
    nome = "[NOME DA RECORRENTE, IGUAL AO DO AUTO]"
    item = _item(buscador, f"{nome} recorre.", dependem=(nome,))
    papel = {"campo": nome, "papel": "polo_ativo", "ordem": 1}
    lido = _conferir(buscador, item, _resposta([], papeis=[papel]))
    assert [p.campo for p in lido.papeis] == [nome]
    item = _item(buscador, "[NOME DO REQUERIDO] recorre.", dependem=("[NOME DO REQUERIDO]",))
    lido = _conferir(
        buscador, item, _resposta([], papeis=[papel | {"campo": "NOME  DO REQUERIDO,"}])
    )
    assert [p.campo for p in lido.papeis] == ["[NOME DO REQUERIDO]"]


def test_a_instrucao_diz_como_e_o_nome() -> None:
    instrucao = (RAIZ / "campos/instrucoes/mapear.md").read_text("utf-8")
    [linha] = [x for x in instrucao.splitlines() if "sem vírgula" in x]
    assert "sem R$" in linha and "artigo de lei" in linha
    assert "GALPÃO 1" in linha and "GALPÃO 2" in linha


# 4 do brief, o papel que depende da petição -------------------------------------------------


def test_papel_que_depende_vem_no_pedido_da_peticao(buscador: Buscador) -> None:
    texto = "[NOME DO REQUERIDO] recorre."
    item = _item(buscador, texto, dependem=("[NOME DO REQUERIDO]",))
    papel = {"campo": "[NOME DO REQUERIDO]", "papel": "polo_ativo", "ordem": 1}
    lido = _conferir(buscador, item, _resposta([], papeis=[papel]))
    assert [(p.campo, p.papel) for p in lido.papeis] == [("[NOME DO REQUERIDO]", "polo_ativo")]
    sem_colchetes = papel | {"campo": "NOME DO REQUERIDO"}  # brief 064
    lido = _conferir(buscador, item, _resposta([], papeis=[sem_colchetes]))
    assert [p.campo for p in lido.papeis] == ["[NOME DO REQUERIDO]"]
    for papeis in ([], [papel, papel], [papel | {"papel": "depende"}], [papel | {"ordem": 0}]):
        with pytest.raises(mapa.Recusada):
            _conferir(buscador, item, _resposta([], papeis=papeis))


# 10, a petição corrigida depois do mapa -----------------------------------------------------


def _refeito(buscador: Buscador, lido: Mapa, texto: str) -> Mapa | None:
    return mapa.nas_posicoes_novas(lido, 6, texto, buscador.achar(texto), ())


def test_correcao_sem_mexer_nos_numeros_so_muda_as_posicoes(buscador: Buscador) -> None:
    item = _item(buscador, B07)
    lido = _conferir(buscador, item, _da_b07(item))
    novo = B07.replace("Foi esse o único serviço que contratou.", "Contratou só isso, e nada mais.")
    refeito = _refeito(buscador, lido, novo)
    assert refeito is not None and refeito.origem == "posicoes" and refeito.versao == 6
    assert refeito.sha256 != lido.sha256 and refeito.resumo == lido.resumo
    assert mapa.com_os_exemplos(mapa.texto_com_campos(novo, refeito), refeito) == novo
    assert mapa.texto_com_campos(novo, refeito).count(PACOTE) == B07.count("R$ 49,90")


@pytest.mark.parametrize(
    ("de", "para"),
    [
        ("no valor de R$ 49,90 por mês", "no valor de R$ 59,90 por mês"),
        ("durante 8 meses e recebeu", "durante todos os 8 meses e recebeu"),
        ("Foi esse o único serviço que contratou.", "Pagava em 2 parcelas."),
        ("a condenação da ré a restituir em dobro o valor pago, no total de R$ 798,40", "tudo"),
    ],
)
def test_correcao_nas_frases_com_numero_volta_para_a_fila(
    buscador: Buscador, de: str, para: str
) -> None:
    item = _item(buscador, B07)
    lido = _conferir(buscador, item, _da_b07(item))
    assert de in B07
    assert _refeito(buscador, lido, B07.replace(de, para)) is None


def test_campo_novo_que_depende_volta_para_a_fila(buscador: Buscador) -> None:
    lido = _conferir(buscador, _item(buscador, "Sem número."), _resposta([]))
    texto = "Sem número. [NOME DO REQUERIDO]"
    assert mapa.nas_posicoes_novas(lido, 6, texto, [], ("[NOME DO REQUERIDO]",)) is None
