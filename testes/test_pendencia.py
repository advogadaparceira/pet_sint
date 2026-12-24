"""Teste de aceite do brief 044: o que está a revisar, pela regra de `fabrica/pendencia.py`.

Dados falsos em pasta temporária; nenhum teste lê `saida/`. Os números da página, que usa
a mesma função, são conferidos em `test_interface.py`.
"""

from __future__ import annotations

import datetime
import json
from pathlib import Path

import pytest

from fabrica import atualizacao, elementos, enderecamento, pendencia, revisao_trechos
from fabrica.comum.arquivos import ErroArquivo
from fabrica.comum.formatos import (
    AtualizacaoTrecho,
    EventoExemplo,
    ExemploElemento,
    FichaEscolha,
    GruposDeLeitura,
)
from testes.test_base import Ambiente

INICIAL = "peticao_inicial_jec"
EMBARGOS = "embargos_declaracao"
ROTULOS = {
    INICIAL: "Petição Inicial em Juizado Especial Cível",
    EMBARGOS: "Embargos de Declaração",
}
QUANDO = datetime.datetime(2026, 12, 24, tzinfo=datetime.UTC)
PENDENTE = (True, "A revisar")
FORMULA = (False, "Fórmula fixa definida pelo responsável")


class Mesa:
    """A pasta de aprovação montada à mão: cada petição é uma lista de (código, texto)."""

    def __init__(self, amb: Ambiente) -> None:
        self.amb = amb
        self.arquivos = amb.arquivos
        self.banco = elementos.Banco(amb.arquivos)

    def peticao(
        self,
        caso: str,
        *trechos: tuple[str, str],
        tipo: str = INICIAL,
        rodada: str = "b01",
        pais: dict[int, str] | None = None,
    ) -> None:
        ficha = FichaEscolha.model_validate(
            {
                "id": caso,
                "tipo": tipo,
                "rotulo": ROTULOS[tipo],
                "area": "consumidor",
                "materia": "negativacao_indevida",
                "tese": "T",
                "rito": "juizado",
                "polo": "autor",
                "situacao_de_fato": "S",
                "quando_usar": "Q",
                "quando_nao_usar": "N",
                "fatos_a_substituir": [],
                "pedidos": [],
                "versao_aprovada": 1,
                "rodada": rodada,
                "elementos": [c for c, _ in trechos],
                "versao_catalogo": "7",
            }
        )
        self.arquivos.gravar_json(f"saida/base/{rodada}/aprovadas/{caso}_ficha_escolha.json", ficha)
        blocos = []
        for n, (codigo, texto) in enumerate(trechos, start=1):
            id_ = f"{codigo}_{rodada}_{caso}_{n}"
            self.banco.gravar_exemplo(
                ExemploElemento.model_validate(
                    {
                        "id": id_,
                        "codigo": codigo,
                        "tipo": tipo,
                        "materia": "M",
                        "tese": "T",
                        "polo": "autor",
                        "bloco_titulo": "Bloco",
                        "texto": texto,
                        "rodada": rodada,
                        "caso": caso,
                        "versao_aprovada": 1,
                        "pai": (pais or {}).get(n),
                        "versao_catalogo": "7",
                        "criado_em": QUANDO,
                        "origem": "ia_forte",
                    }
                )
            )
            blocos.append(revisao_trechos.Bloco(n, len(trechos), id_, codigo, texto))
        catalogo = elementos.ler_catalogo_gravado(self.arquivos)
        caminho = self.formulario(caso, rodada)
        caminho.parent.mkdir(parents=True, exist_ok=True)
        caminho.write_text(revisao_trechos.formulario(ficha, blocos, catalogo), "utf-8")

    def formula(self, tipo: str) -> str:
        """O endereçamento fixo do tipo, de `dados/base/enderecamentos.json`."""
        return enderecamento.formula_do_tipo(tipo, enderecamento.ler(self.arquivos))

    def formulario(self, caso: str, rodada: str = "b01") -> Path:
        pasta = revisao_trechos.pasta_de_aprovacao(self.arquivos, rodada)
        return pasta / revisao_trechos.nome_do_formulario(caso)

    def decidir(self, trecho: str, decisao: str) -> None:
        """Como a página: só escreve no formulário, sem aplicar."""
        _, rodada, caso, _ = trecho.rsplit("_", 3)
        motivo = "Está errado." if decisao == "reprovo" else ""
        revisao_trechos.salvar_decisao(self.arquivos, rodada, caso, trecho, decisao, motivo, "")

    def evento(self, trecho: str, evento: str, caso: str | None = None) -> None:
        """Como a revisão aplicada: a decisão fica no banco."""
        _, rodada, de_origem, _ = trecho.rsplit("_", 3)
        self.banco.registrar(
            EventoExemplo.model_validate(
                {
                    "exemplo": trecho,
                    "evento": evento,
                    "rodada": rodada,
                    "caso": caso or de_origem,
                    "versao": None,
                    "motivo": "",
                    "novo_exemplo": None,
                    "item": None,
                    "quando": QUANDO,
                }
            )
        )

    def situacao(self, caso: str, numero: int = 1, rodada: str = "b01") -> tuple[bool, str]:
        s = pendencia.situacoes(self.arquivos)[(rodada, caso, numero)]
        return s.pendente, s.rotulo

    def pendentes(self) -> list[tuple[str, str, int]]:
        return sorted(k for k, s in pendencia.situacoes(self.arquivos).items() if s.pendente)


@pytest.fixture
def mesa(tmp_path: Path) -> Mesa:
    return Mesa(Ambiente(tmp_path))


# 3 ------------------------------------------------------------------------


def test_formula_nao_conta_e_proprio_conta(mesa: Mesa) -> None:
    mesa.peticao(
        "B01",
        ("C01", mesa.formula(INICIAL)),
        ("C11", "Os fatos."),
        ("sem_codigo", "Trecho sem elemento."),
        ("D01", "Código fora da lista."),
    )
    assert mesa.situacao("B01", 1) == FORMULA
    assert [mesa.situacao("B01", n) for n in (2, 3, 4)] == [PENDENTE] * 3
    assert pendencia.a_revisar(pendencia.situacoes(mesa.arquivos), "b01", "B01") == 3


def test_sem_elemento_igual_a_um_aprovado_ainda_conta(mesa: Mesa) -> None:
    """Sem elemento não há "mesmo elemento": na dúvida, o responsável lê."""
    mesa.peticao("B01", ("sem_codigo", "Trecho igual."))
    mesa.peticao("B02", ("sem_codigo", "Trecho igual."))
    mesa.decidir("sem_codigo_b01_B01_1", "aprovo")
    assert mesa.situacao("B02") == PENDENTE


def test_vale_o_elemento_do_banco(mesa: Mesa) -> None:
    """O trecho sem elemento ligado depois a um elemento formal passa às regras do formal."""
    mesa.peticao("B01", ("sem_codigo", "Trecho."))
    mesa.peticao("B02", ("C09", "Assinatura."))
    mesa.decidir("C09_b01_B02_1", "aprovo")
    assert mesa.situacao("B01") == PENDENTE
    mesa.banco.registrar(
        EventoExemplo(
            exemplo="sem_codigo_b01_B01_1",
            evento="elemento_atribuido",
            rodada="b01",
            caso="B01",
            versao=None,
            motivo="",
            novo_exemplo=None,
            item="C09",
            quando=QUANDO,
        )
    )
    assert mesa.situacao("B01") == (False, "Formal: modelo já aprovado na B02")


# Brief 045, parte h, item 4 --------------------------------------------------


def test_enderecamento_igual_a_formula_do_tipo(mesa: Mesa) -> None:
    """A fórmula é a do tipo da petição; a de outro tipo é um texto a ler."""
    jec, vara = mesa.formula(INICIAL), mesa.formula(EMBARGOS)
    assert jec != vara
    mesa.peticao("B01", ("C01", jec))
    mesa.peticao("B02", ("C01", vara))
    mesa.peticao("B11", ("C01", vara), tipo=EMBARGOS)
    mesa.peticao("B12", ("C02", vara), tipo=EMBARGOS)  # a fórmula só vale no endereçamento
    assert mesa.situacao("B01") == mesa.situacao("B11") == FORMULA
    assert mesa.pendentes() == [("b01", "B02", 1), ("b01", "B12", 1)]
    # Com um modelo aprovado no tipo, a fórmula continua com o rótulo dela.
    mesa.decidir("C01_b01_B02_1", "aprovo")
    assert mesa.situacao("B01") == FORMULA
    # Decisão e texto igual a um aprovado vêm antes.
    assert mesa.situacao("B11") == (False, "Já validado na B02")
    mesa.decidir("C01_b01_B01_1", "reprovo")
    assert mesa.situacao("B01") == (False, "Reprovado")


def test_formal_com_aprovado_no_tipo(mesa: Mesa) -> None:
    mesa.peticao("B01", ("C03", "Qualificação um."))
    mesa.peticao("B02", ("C03", "Qualificação dois."))
    mesa.peticao("B11", ("C03", "Qualificação três."), tipo=EMBARGOS)
    mesa.peticao("B01", ("C03", "Qualificação quatro."), rodada="b02")
    mesa.decidir("C03_b01_B01_1", "aprovo")
    assert mesa.situacao("B02") == (False, "Formal: modelo já aprovado na B01")
    assert mesa.situacao("B01", 1, "b02") == (False, "Formal: modelo já aprovado na B01 (b01)")
    assert mesa.situacao("B11") == PENDENTE  # ninguém aprovou o dos embargos


def _formais(mesa: Mesa) -> None:
    """O elemento aparece duas vezes na B11, uma na B12 e uma na B13."""
    mesa.peticao("B11", ("C10", "Fecho um."), ("C10", "Fecho dois."), tipo=EMBARGOS)
    mesa.peticao("B12", ("C10", "Fecho três."), tipo=EMBARGOS)
    mesa.peticao("B13", ("C10", "Fecho quatro."), tipo=EMBARGOS)


def test_formal_sem_aprovado_conta_todos_os_da_primeira_peticao(mesa: Mesa) -> None:
    _formais(mesa)
    assert mesa.pendentes() == [("b01", "B11", 1), ("b01", "B11", 2)]
    basta = (False, "Formal: basta revisar o da B11")
    assert mesa.situacao("B12") == mesa.situacao("B13") == basta
    mesa.decidir("C10_b01_B11_1", "reprovo")
    assert mesa.pendentes() == [("b01", "B11", 2)]
    assert mesa.situacao("B12") == basta
    mesa.decidir("C10_b01_B11_2", "reprovo")
    assert mesa.pendentes() == [("b01", "B12", 1)]
    assert mesa.situacao("B13") == (False, "Formal: basta revisar o da B12")


def test_formal_aprovado_um_os_outros_saem_da_conta(mesa: Mesa) -> None:
    _formais(mesa)
    mesa.decidir("C10_b01_B11_1", "aprovo")
    assert mesa.pendentes() == []
    modelo = (False, "Formal: modelo já aprovado na B11")
    assert mesa.situacao("B11", 2) == mesa.situacao("B12") == modelo


def test_formal_dispensado_nao_esconde_o_que_falta_ler(mesa: Mesa) -> None:
    """A petição em que o formal já saiu da conta não é a indicada para ler: a que segue a
    fórmula, a que repete um aprovado de outro tipo e a reprovada inteira."""
    mesa.peticao("B01", ("C01", mesa.formula(INICIAL)), ("C02", "Título da inicial."))
    mesa.peticao("B02", ("C01", "Ao juízo."))
    mesa.peticao("B03", ("C01", "Ao tribunal."))
    mesa.peticao("B11", ("C02", "Título da inicial."), tipo=EMBARGOS)
    mesa.peticao("B12", ("C02", "Título dois."), tipo=EMBARGOS)
    mesa.peticao("B13", ("C02", "Título três."), tipo=EMBARGOS)
    mesa.peticao("B14", ("C02", "Título quatro."), tipo=EMBARGOS)
    mesa.decidir("C02_b01_B01_2", "aprovo")
    mesa.arquivos.gravar_texto(
        "saida/base/b01/aprovadas/B12_reprovada_pelo_responsavel.md", "Reprovada.\n"
    )
    assert mesa.pendentes() == [("b01", "B02", 1), ("b01", "B13", 1)]
    assert mesa.situacao("B03") == (False, "Formal: basta revisar o da B02")
    assert mesa.situacao("B11") == (False, "Já validado na B01")
    assert mesa.situacao("B14") == (False, "Formal: basta revisar o da B13")


# 4 e 5 ----------------------------------------------------------------------


def _tres_embargos(mesa: Mesa) -> None:
    for caso, texto in (("B11", "Prazo um."), ("B12", "Prazo dois."), ("B13", "Prazo três.")):
        mesa.peticao(caso, ("H02", texto), tipo=EMBARGOS)


def test_repetido_conta_so_o_primeiro(mesa: Mesa) -> None:
    _tres_embargos(mesa)
    assert mesa.pendentes() == [("b01", "B11", 1)]
    assert mesa.situacao("B11") == PENDENTE
    assert mesa.situacao("B12") == (False, "Repetido: basta revisar o da B11")
    mesa.decidir("H02_b01_B11_1", "aprovo")
    assert mesa.pendentes() == []
    assert mesa.situacao("B11") == (False, "Aprovado")
    assert mesa.situacao("B13") == (False, "Repetido: modelo já aprovado na B11")


def test_repetido_reprovado_passa_ao_seguinte(mesa: Mesa) -> None:
    _tres_embargos(mesa)
    mesa.decidir("H02_b01_B11_1", "reprovo")
    assert mesa.situacao("B11") == (False, "Reprovado")
    assert mesa.pendentes() == [("b01", "B12", 1)]
    assert mesa.situacao("B13") == (False, "Repetido: basta revisar o da B12")


def test_repetido_igual_a_aprovado_de_outro_tipo_nao_esconde_os_seguintes(mesa: Mesa) -> None:
    """O da B11 sai da conta por ser igual ao da inicial; o da B12, diferente, precisa ser
    lido: ninguém aprovou modelo nos embargos."""
    mesa.peticao("B01", ("C15", "Provas da inicial."))
    mesa.peticao("B11", ("C15", "Provas da inicial."), tipo=EMBARGOS)
    mesa.peticao("B12", ("C15", "Outras provas."), tipo=EMBARGOS)
    mesa.peticao("B13", ("C15", "Mais provas."), tipo=EMBARGOS)
    mesa.decidir("C15_b01_B01_1", "aprovo")
    assert mesa.situacao("B11") == (False, "Já validado na B01")
    assert mesa.pendentes() == [("b01", "B12", 1)]
    assert mesa.situacao("B13") == (False, "Repetido: basta revisar o da B12")


def test_repetido_aprovado_na_inicial_nao_vale_nos_embargos(mesa: Mesa) -> None:
    mesa.peticao("B01", ("C15", "Provas da inicial."))
    mesa.peticao("B02", ("C15", "Provas da outra inicial."))
    mesa.peticao("B11", ("C15", "Provas dos embargos."), tipo=EMBARGOS)
    mesa.decidir("C15_b01_B01_1", "aprovo")
    assert mesa.situacao("B02") == (False, "Repetido: modelo já aprovado na B01")
    assert mesa.situacao("B11") == PENDENTE


def test_repetido_feito_a_partir_do_aprovado(mesa: Mesa) -> None:
    """O campo `pai` do banco, por quantos passos forem."""
    mesa.peticao("B01", ("C14", "Valor um."))
    mesa.peticao("B02", ("C14", "Valor dois."), pais={1: "C14_b01_B01_1"})
    mesa.peticao("B03", ("C14", "Valor três."), pais={1: "C14_b01_B02_1"})
    mesa.peticao("B04", ("C14", "Valor quatro."))
    mesa.decidir("C14_b01_B01_1", "aprovo")
    # Brief 045, parte h: o responsável não leu este texto, só o modelo dele.
    assert mesa.situacao("B02") == (False, "Adaptado do modelo aprovado na B01")
    assert mesa.situacao("B03") == (False, "Adaptado do modelo aprovado na B01")
    assert mesa.situacao("B04") == (False, "Repetido: modelo já aprovado na B01")


# 6 ------------------------------------------------------------------------


def test_proprio_igual_nao_conta_e_adaptado_conta(mesa: Mesa) -> None:
    mesa.peticao("B01", ("C12", "A cobrança é indevida."))
    mesa.peticao("B02", ("C12", "**A  COBRANÇA** e\nindevida."))
    mesa.peticao("B03", ("C12", "A cobrança é indevida."), tipo=EMBARGOS)
    mesa.peticao("B04", ("C12", "A cobrança é abusiva."), pais={1: "C12_b01_B01_1"})
    mesa.peticao("B05", ("C13", "A cobrança é indevida."))  # outro elemento
    mesa.decidir("C12_b01_B01_1", "aprovo")
    assert mesa.situacao("B02") == mesa.situacao("B03") == (False, "Já validado na B01")
    assert mesa.situacao("B04") == PENDENTE
    assert mesa.situacao("B05") == PENDENTE


def test_o_que_a_comparacao_ignora() -> None:
    igual = pendencia.igualar("Citação da parte ré em 10 dias.")
    for outro in (
        "CITAÇÃO DA PARTE RÉ EM 10 DIAS.",
        "Citacao da parte re em 10 dias.",
        "  Citação  da parte\n\nré em 10 dias. ",
        "**Citação** da _parte ré_ em `10 dias`.",
        "> - Citação da parte ré em 10 dias.",
        "### Citação da parte ré em 10 dias.",
    ):
        assert pendencia.igualar(outro) == igual, outro
    for diferente in (
        "Citação da parte ré em 15 dias.",
        "Citação da parte ré em 10 dias",
        "Citação da parte ré em ___ dias.",
    ):
        assert pendencia.igualar(diferente) != igual, diferente
    # A lacuna a preencher é texto, não marca de itálico.
    assert pendencia.igualar("DO ___ JUIZADO") != pendencia.igualar("DO JUIZADO")
    assert pendencia.igualar("DO ___ E DA ___ VARA") != pendencia.igualar("DO E DA VARA")


# 7 ------------------------------------------------------------------------


def test_aprovacao_so_no_formulario_ja_vale(mesa: Mesa) -> None:
    mesa.peticao("B01", ("C12", "Tese."))
    mesa.peticao("B02", ("C12", "Tese."))
    mesa.decidir("C12_b01_B01_1", "aprovo")
    assert mesa.banco.eventos() == []
    assert mesa.situacao("B02") == (False, "Já validado na B01")


def test_aprovacao_de_uma_rodada_vale_na_outra(mesa: Mesa) -> None:
    mesa.peticao("B01", ("C12", "Tese."), ("C14", "Valor um."))
    mesa.peticao("B01", ("C12", "Tese."), ("C14", "Valor dois."), rodada="b02")
    mesa.decidir("C12_b01_B01_1", "aprovo")
    mesa.decidir("C14_b01_B01_2", "aprovo")
    # De outra rodada, o rótulo diz a rodada: sem ela, a B01 apontaria para si mesma.
    assert mesa.situacao("B01", 1, "b02") == (False, "Já validado na B01 (b01)")
    assert mesa.situacao("B01", 2, "b02") == (False, "Repetido: modelo já aprovado na B01 (b01)")


def test_aprovacao_que_so_esta_no_banco(mesa: Mesa) -> None:
    """O trecho saiu do formulário; a aprovação vale enquanto o banco a mantiver."""
    mesa.peticao("B01", ("C12", "Tese."))
    mesa.peticao("B02", ("C12", "Tese."))
    mesa.evento("C12_b01_B01_1", "aprovado_pelo_responsavel")
    mesa.formulario("B01").unlink()
    assert mesa.situacao("B02") == (False, "Já validado na B01")
    mesa.evento("C12_b01_B01_1", "fora_da_formula")
    assert mesa.situacao("B02") == PENDENTE


def test_desfeita_no_formulario_vale_antes_de_aplicar(mesa: Mesa) -> None:
    mesa.peticao("B01", ("C12", "Tese."))
    mesa.peticao("B02", ("C12", "Tese."))
    mesa.decidir("C12_b01_B01_1", "aprovo")
    mesa.evento("C12_b01_B01_1", "aprovado_pelo_responsavel")
    assert mesa.pendentes() == []
    mesa.decidir("C12_b01_B01_1", "")  # o banco ainda diz aprovado
    assert mesa.pendentes() == [("b01", "B01", 1), ("b01", "B02", 1)]


def test_trecho_reprovado_em_outra_peticao_nao_e_modelo(mesa: Mesa) -> None:
    """O mesmo trecho do banco, aprovado numa petição e reprovado noutra."""
    mesa.peticao("B01", ("C12", "Tese."))
    mesa.peticao("B02", ("C12", "Tese."))
    mesa.decidir("C12_b01_B01_1", "aprovo")
    assert mesa.situacao("B02") == (False, "Já validado na B01")
    mesa.evento("C12_b01_B01_1", "reprovado_pelo_responsavel", caso="B07")
    assert mesa.situacao("B02") == PENDENTE


def test_peticao_reprovada_inteira(mesa: Mesa) -> None:
    mesa.peticao("B11", ("H02", "Prazo."), ("C12", "Tese."), ("H12", "Vício."), tipo=EMBARGOS)
    mesa.peticao("B12", ("H02", "Outro prazo."), ("C12", "Tese."), tipo=EMBARGOS)
    mesa.decidir("C12_b01_B11_2", "aprovo")
    assert mesa.pendentes() == [("b01", "B11", 1), ("b01", "B11", 3)]
    mesa.arquivos.gravar_texto(
        "saida/base/b01/aprovadas/B11_reprovada_pelo_responsavel.md", "Reprovada.\n"
    )
    assert mesa.pendentes() == [("b01", "B12", 1), ("b01", "B12", 2)]
    assert mesa.situacao("B11", 1) == (False, "Petição reprovada inteira")


# 8 ------------------------------------------------------------------------


def _nao_atualizado(mesa: Mesa, trecho: str) -> None:
    _, rodada, caso, _ = trecho.rsplit("_", 3)
    mesa.arquivos.acrescentar_linha(
        atualizacao.ATUALIZACOES,
        AtualizacaoTrecho(
            origem="K0001",
            rodada=rodada,
            caso=caso,
            trecho=trecho,
            situacao="a_revisar",
            justificativa="",
            motivo="reprovado na conferência",
            versao=None,
            quando=QUANDO,
        ),
    )


def test_o_que_o_agente_nao_atualizou_conta_tambem_no_formal(mesa: Mesa) -> None:
    mesa.peticao("B01", ("C01", "Ao juízo."), ("C12", "Tese."))
    mesa.peticao("B02", ("C01", "Ao juízo."), ("C12", "Tese."))
    mesa.decidir("C01_b01_B01_1", "aprovo")
    mesa.decidir("C12_b01_B01_2", "aprovo")
    assert mesa.pendentes() == []
    _nao_atualizado(mesa, "C01_b01_B02_1")
    _nao_atualizado(mesa, "C12_b01_B02_2")
    assert mesa.pendentes() == [("b01", "B02", 1), ("b01", "B02", 2)]
    mesa.decidir("C01_b01_B02_1", "aprovo")  # com a decisão, sai
    assert mesa.situacao("B02", 1) == (False, "Aprovado")


def test_erro_de_preenchimento_conta_tambem_no_formal(mesa: Mesa) -> None:
    mesa.peticao("B01", ("C01", "Ao juízo."))
    caminho = mesa.formulario("B01")
    caminho.write_text(caminho.read_text("utf-8").replace("Decisão: ", "Decisão: talvez"), "utf-8")
    assert mesa.situacao("B01") == PENDENTE


# 13 -----------------------------------------------------------------------


def test_codigo_em_dois_grupos_e_recusado(mesa: Mesa) -> None:
    caminho = mesa.amb.raiz / pendencia.GRUPOS
    lido = json.loads(caminho.read_text("utf-8"))
    lido["proprio"].append("C15")
    caminho.write_text(json.dumps(lido), "utf-8")
    with pytest.raises(ErroArquivo, match=r"mais de um grupo de leitura: C15 \(repetido e pro"):
        pendencia.situacoes(mesa.arquivos)


def test_grupos_do_responsavel(mesa: Mesa) -> None:
    """A lista decidida em 24/12/2026."""
    grupos = mesa.arquivos.ler_json(pendencia.GRUPOS, GruposDeLeitura)
    assert grupos.formal == [f"C{n:02d}" for n in range(1, 11)]
    assert set(grupos.repetido) == {"C14", "C15", "C19", "C24", "H01", "H02", "H03", "C37"}
    assert set(grupos.proprio) == {
        *("C11", "C12", "C13", "C22", "E01", "H08", "H12", "K27", "C38", "K30")
    }
