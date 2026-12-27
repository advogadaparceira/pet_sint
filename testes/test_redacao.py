"""Teste de aceite do brief 016: `fabrica/redacao.py`.

Cliente da API falso, pasta temporária com repositório git próprio (o ambiente do
`test_fichas.py`), a estrutura montada gravada por `preparar` e uma ficha pronta.
"""

from __future__ import annotations

import datetime
import json
import re
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from fabrica import elementos, estado, estruturas, fichas, guardrails, redacao, revisao_trechos
from fabrica.comum.formatos import (
    Conferencia,
    Correcao,
    DecisaoGuardrail,
    EventoExemplo,
    ExemploElemento,
    Ficha,
    Pedido,
    Rascunho,
    ResultadoProgramas,
    ValidacoesRodada,
)
from fabrica.conferencia import regras
from fabrica.estado import RefPeca, Servicos
from testes import test_ancora
from testes.test_fichas import RAIZ, Ambiente, preparar, resposta_inicial, texto

INICIAL = "peticao_inicial_jec"
PECA = f"e01_{INICIAL}_001"
REF = RefPeca("e01", INICIAL, 1)
FORMULAS = regras.FORMULAS_DO_RITO
RESPOSTA = "## Endereçamento\n\nTexto da peça como chegou.\n"


def conferencia(peca: RefPeca, veredito: str) -> Conferencia:
    return Conferencia.model_validate_json(
        json.dumps(
            {
                "peca": peca.id,
                "versao": peca.versao,
                "extracao": {
                    "nomes": [],
                    "documentos": [],
                    "valores": [],
                    "datas": [],
                    "comarca": None,
                    "juizo": None,
                    "pedidos": [],
                    "pecas_anteriores": [],
                    "data_peca": None,
                },
                "itens": [],
                "caminho": [],
                "notas_estilo": None,
                "alertas": [],
                "veredito": veredito,
                "categoria_motivo": None if veredito == "aprovada" else "conteudo",
                "motivo": "" if veredito == "aprovada" else f"motivo da {peca.nome_versao}",
                "semelhanca": None,
                "conferencia_local": None,
                "modo_teste": False,
            }
        )
    )


class DecisaoFalsa:
    """Grava sempre 'refazer' (a decisão de verdade é do brief 018)."""

    nome = "decisao"

    def aplica(self, peca: RefPeca, servicos: Servicos) -> bool:
        return True

    def arquivo_resultado(self, peca: RefPeca) -> str:
        return f"saida/conferencias/{peca.nome_versao}.json"

    def pedir(self, peca: RefPeca, servicos: Servicos) -> str | None:
        servicos.arquivos.gravar_json(self.arquivo_resultado(peca), conferencia(peca, "refazer"))
        return None

    def receber(self, peca: RefPeca, resposta: Any, servicos: Servicos) -> str | None:
        return None


def montar(tmp_path: Path, antes: Callable[[Ambiente], None] = lambda amb: None) -> Ambiente:
    """O ensaio e01 aberto; `antes` prepara o que já existe quando ele abre (brief 046)."""
    raiz = preparar(tmp_path)
    (raiz / "testes/dados").mkdir(parents=True)
    shutil.copy(RAIZ / estruturas.RESERVADOS, raiz / estruturas.RESERVADOS)
    ambiente = Ambiente(raiz)
    assert estruturas.preparar(ambiente.arquivos, ambiente.servicos.config).passou
    antes(ambiente)
    assert ambiente.executar("ensaio", "--semente", "5") == 0
    for tipo in (INICIAL, "embargos_declaracao", "manifestacao_ar_negativo"):
        # Uma ficha pronta para cada peça do ensaio (o redator recebe o texto da ficha).
        base = ambiente.base(PECA)
        ficha, falhas = fichas.conferir(base, texto(resposta_inicial(base)), ambiente.ctx)
        assert ficha is not None and falhas == []
        ambiente.arquivos.gravar_json(f"saida/fichas/e01_{tipo}_001.json", Ficha(ficha))
    return ambiente


@pytest.fixture
def amb(tmp_path: Path) -> Ambiente:
    return montar(tmp_path)


def pedido(amb: Ambiente, ref: RefPeca) -> Pedido:
    caminho = redacao.EtapaRedacao().pedir(ref, amb.servicos)
    assert caminho is not None
    return amb.arquivos.ler_json(caminho, Pedido)


def test_pedido_vai_ao_redator_da_classe_com_as_partes_na_ordem(amb: Ambiente) -> None:
    gasto = amb.servicos.gasto
    feitos: dict[str, Pedido] = {}
    for tipo, tarefa, apelido in (
        (INICIAL, "redacao_risco_medio", "sonnet"),
        ("embargos_declaracao", "redacao_risco_alto", "sonnet"),
        ("manifestacao_ar_negativo", "redacao_risco_baixo", "haiku"),
    ):
        p = feitos[tipo] = pedido(amb, RefPeca("e01", tipo, 1))
        configuracao = gasto.tarefa(tarefa)
        assert (p.tarefa, p.versao, p.tentativa) == (tarefa, 1, 1)
        assert configuracao.modelo == apelido
        assert p.modelo == gasto.modelo_da_tarefa(tarefa)
        assert (p.esforco, p.teto_saida) == (configuracao.esforco, configuracao.teto_saida_tokens)
        assert [parte.nome for parte in p.partes] == ["instrucoes", "estrutura", "trecho", "ficha"]
        # Sem formato de saída estruturada.
        assert p.formato is None and p.esquema is None
    p = feitos[INICIAL]
    instrucao = (amb.raiz / "instrucoes/redacao.md").read_text("utf-8")
    assert p.partes[0].texto == instrucao
    montada = amb.arquivos.ler_texto(f"saida/preparacao/{INICIAL}_estrutura.json")
    assert p.partes[1].texto == montada
    trecho = fichas.carregar_contexto(amb.arquivos, amb.servicos.config).trechos[INICIAL].texto
    assert p.partes[2].texto == trecho
    assert p.partes[3].texto == amb.arquivos.ler_texto(f"saida/fichas/{PECA}.json")


def test_rascunho_com_a_marca_e_os_metadados(amb: Ambiente) -> None:
    amb.cliente.fila = [RESPOSTA]
    estado.avancar([redacao.EtapaRedacao()], amb.servicos, [REF])
    md = amb.arquivos.ler_texto(f"saida/rascunhos/{PECA}_v1.md")
    assert md.splitlines()[0] == "DOCUMENTO SINTÉTICO — FICTÍCIO"
    # Brief 046: o conteúdo do bloco Endereçamento é o do programa.
    assert md.endswith(f"## Endereçamento\n\n{FORMULAS['juizado_especial_civel']}\n")
    meta = amb.arquivos.ler_json(f"saida/rascunhos/{PECA}_v1.json", Rascunho)
    assert (meta.peca, meta.versao, meta.tarefa) == (PECA, 1, "redacao_risco_medio")
    assert meta.ficha == f"saida/fichas/{PECA}.json"
    assert meta.estrutura == f"saida/preparacao/{INICIAL}_estrutura.json"
    assert meta.versao_instrucoes == amb.arquivos.impressao("instrucoes/redacao.md")
    assert meta.modelo == "claude-haiku-5-5"  # o modelo que respondeu
    assert meta.motivo_refacao is None
    # A resposta crua continua em saida/respostas/ como chegou.
    nome = f"{PECA}_v1_redacao_risco_medio_t1"
    crua = json.loads(amb.arquivos.ler_texto(f"saida/respostas/{nome}.json"))
    assert crua["conteudo"] == RESPOSTA and meta.resposta == f"saida/respostas/{nome}.json"


def test_refacao_gera_v2_e_v3_com_o_motivo_e_para(amb: Ambiente) -> None:
    amb.cliente.fila = ["versão 1", "versão 2", "versão 3"]
    estado.avancar([redacao.EtapaRedacao(), DecisaoFalsa()], amb.servicos, [REF])
    for k in (1, 2, 3):
        assert amb.arquivos.ler_texto(f"saida/rascunhos/{PECA}_v{k}.md").endswith(f"versão {k}")
    assert not amb.arquivos.existe(f"saida/rascunhos/{PECA}_v4.md")
    assert estado.destino(REF.com_versao(3), amb.arquivos) == estado.DESCARTADA
    v2 = amb.arquivos.ler_json(f"saida/pedidos/{PECA}_v2_redacao_risco_medio_t1.json", Pedido)
    assert [p.nome for p in v2.partes] == ["instrucoes", "estrutura", "trecho", "ficha", "motivo"]
    assert v2.partes[4].texto == f"motivo da {PECA}_v1"
    meta = amb.arquivos.ler_json(f"saida/rascunhos/{PECA}_v3.json", Rascunho)
    assert meta.motivo_refacao == f"motivo da {PECA}_v2"
    assert len(amb.cliente.enviados) == 3


def test_nunca_sobrescreve_nem_passa_da_terceira(amb: Ambiente) -> None:
    amb.cliente.fila = [RESPOSTA]
    estado.avancar([redacao.EtapaRedacao()], amb.servicos, [REF])
    resposta = amb.arquivos.ler_texto(f"saida/respostas/{PECA}_v1_redacao_risco_medio_t1.json")
    from fabrica.comum.formatos import Resposta

    lida = Resposta.model_validate_json(resposta)
    with pytest.raises(Exception, match="já existe"):
        redacao.EtapaRedacao().receber(REF, lida, amb.servicos)
    with pytest.raises(redacao.ErroRedacao):
        redacao.EtapaRedacao().receber(REF.com_versao(4), lida, amb.servicos)


def test_redacao_so_com_ficha_pronta(amb: Ambiente) -> None:
    etapa = redacao.EtapaRedacao()
    assert etapa.aplica(REF, amb.servicos)
    assert not etapa.aplica(RefPeca("e01", INICIAL, 2), amb.servicos)


def test_frase_da_instrucao_nao_esta_no_codigo() -> None:
    instrucao = (RAIZ / "instrucoes/redacao.md").read_text("utf-8")
    frases = [f.strip() for f in instrucao.replace("\n", " ").split(".") if len(f.strip()) > 40]
    assert len(frases) >= 5
    codigo = "\n".join(p.read_text("utf-8") for p in (RAIZ / "fabrica").rglob("*.py"))
    for frase in frases:
        assert frase not in codigo, frase


# ---------------------------------------------------------------------------
# Brief 046, c: as validações do responsável no pedido e na conferência
# ---------------------------------------------------------------------------

QUANDO = datetime.datetime(2026, 12, 24, tzinfo=datetime.UTC)


def corrigir(
    amb: Ambiente, id_: str, tipo: str, codigo: str = "C11", aprovado: bool = True, **campos: str
) -> None:
    """Brief 059: por padrão, já aprovada pelo responsável; sem isso ela não vale."""
    classificada = {
        "tipo": tipo,
        "alcance": "elemento",
        "texto": f"Texto da {id_}.",
        "padrao_proibido": "",
        "formula_obrigatoria": "",
        "justificativa": "",
        **campos,
    }
    dados = {
        "id": id_,
        "data": "2026-12-20",
        "rodada": "b01",
        "trecho": f"{codigo}_b01_B01_4",
        "caso": "B01",
        "tipo_peca": INICIAL,
        "codigo": codigo,
        "motivo": "M",
        "classificada": classificada,
        "rebaixada": "",
    }
    amb.arquivos.acrescentar_linha(
        revisao_trechos.CORRECOES, Correcao.model_validate_json(json.dumps(dados))
    )
    if aprovado:
        aprovar(amb, id_, str(classificada["texto"]))


def aprovar(amb: Any, id_: str, texto: str) -> None:
    """Brief 059: o que o "Aprovar" da aba Guardrails grava."""
    decisao = DecisaoGuardrail(
        id=id_,
        situacao="aprovado",
        texto=texto,
        texto_anterior=texto,
        quando=amb.servicos.relogio(),
    )
    amb.arquivos.acrescentar_linha(guardrails.DECISOES, decisao)


def exemplo(amb: Ambiente, id_: str, evento: str | None, tipo: str = INICIAL) -> None:
    banco = elementos.Banco(amb.arquivos)
    codigo, rodada, caso, _ = id_.rsplit("_", 3)
    comuns = {"rodada": rodada, "caso": caso}
    banco.gravar_exemplo(
        ExemploElemento.model_validate(
            {
                "id": id_,
                "codigo": codigo,
                "tipo": tipo,
                "materia": "M",
                "tese": "T",
                "polo": "autor",
                "bloco_titulo": "Bloco",
                "texto": f"Texto do modelo {id_}.",
                "versao_aprovada": 1,
                "pai": None,
                "versao_catalogo": "7",
                "criado_em": QUANDO,
                "origem": "ia_forte",
                **comuns,
            }
        )
    )
    if evento:
        dados = {"exemplo": id_, "evento": evento, "versao": 1, "motivo": "", "item": None}
        banco.registrar(
            EventoExemplo.model_validate(
                {**dados, "novo_exemplo": None, "quando": QUANDO, **comuns}
            )
        )


APROVADO = "aprovado_pelo_responsavel"


def com_validacoes(amb: Ambiente) -> None:
    corrigir(amb, "K0001", "orientacao_ao_redator")
    corrigir(amb, "K0002", "pergunta_ao_conferente")
    corrigir(amb, "K0003", "regra_do_programa", padrao_proibido=r"Lei 9\.099")
    corrigir(amb, "K0004", "orientacao_ao_redator", codigo="H12")  # só dos embargos
    exemplo(amb, "C11_b01_B01_4", APROVADO)
    exemplo(amb, "C11_b01_B02_4", APROVADO)
    exemplo(amb, "C12_b01_B01_5", "usado")  # não aprovado pelo responsável
    exemplo(amb, "C13_b01_B01_6", "reprovado_pelo_responsavel")
    exemplo(amb, "C14_b01_B01_8", APROVADO)
    exemplo(amb, "H12_b01_B09_7", APROVADO, tipo="embargos_declaracao")


def test_pedido_leva_correcoes_e_modelos_aprovados(tmp_path: Path) -> None:
    amb = montar(tmp_path, com_validacoes)
    p = pedido(amb, REF)
    montada = amb.arquivos.ler_texto(f"saida/preparacao/{INICIAL}_estrutura.json")
    parte = next(x.texto for x in p.partes if x.nome == "estrutura")
    assert parte.startswith(montada)  # depois da estrutura
    novo = parte.removeprefix(montada)
    correcoes, modelos = novo.split("## Modelos aprovados pelo revisor")
    assert "## Correções do revisor" in correcoes
    assert "K0001: Texto da K0001." in correcoes and "K0002: Texto da K0002." in correcoes
    assert "K0003" not in novo and "K0004" not in novo
    # Um por elemento, só os aprovados pelo responsável, do tipo da peça.
    assert re.findall(r"Texto do modelo (\S+)\.", modelos) == ["C11_b01_B01_4", "C14_b01_B01_8"]
    embargos = pedido(amb, RefPeca("e01", "embargos_declaracao", 1))
    parte = next(x.texto for x in embargos.partes if x.nome == "estrutura")
    assert "K0004" in parte and "K0001" not in parte.split("## Correções do revisor")[0]
    assert re.findall(r"Texto do modelo (\S+)\.", parte) == ["H12_b01_B09_7"]


def test_correcao_criada_depois_de_abrir_nao_entra(tmp_path: Path) -> None:
    amb = montar(tmp_path, com_validacoes)
    antes = pedido(amb, REF)
    corrigir(amb, "K0005", "orientacao_ao_redator")
    corrigir(amb, "K0006", "regra_do_programa", padrao_proibido="descobriu")
    exemplo(amb, "C12_b01_B02_5", APROVADO)
    assert redacao.partes_do_pedido(REF, amb.servicos) == {p.nome: p.texto for p in antes.partes}
    assert [d.regra for d in divergencias(amb, "A autora descobriu a cobrança.")] == []


def test_rodada_sem_a_lista_produz_o_pedido_de_antes(tmp_path: Path) -> None:
    amb = montar(tmp_path, com_validacoes)
    (amb.raiz / "saida/preparacao/e01_validacoes.json").unlink()  # rodada antiga
    p = pedido(amb, REF)
    montada = amb.arquivos.ler_texto(f"saida/preparacao/{INICIAL}_estrutura.json")
    assert [x.nome for x in p.partes] == ["instrucoes", "estrutura", "trecho", "ficha"]
    assert next(x.texto for x in p.partes if x.nome == "estrutura") == montada
    assert divergencias(amb, "Nos termos da Lei 9.099/1995.") == []


def test_lista_de_validacoes_do_ensaio(tmp_path: Path) -> None:
    amb = montar(tmp_path, com_validacoes)
    lida = amb.arquivos.ler_json("saida/preparacao/e01_validacoes.json", ValidacoesRodada)
    por_tipo = {t.tipo: t for t in lida.tipos}
    assert por_tipo[INICIAL].correcoes == ["K0001", "K0002", "K0003"]
    assert por_tipo[INICIAL].modelos["C11"] == ["C11_b01_B01_4", "C11_b01_B02_4"]
    assert "C12" not in por_tipo[INICIAL].modelos and "C13" not in por_tipo[INICIAL].modelos
    assert por_tipo["embargos_declaracao"].correcoes == ["K0004"]


def divergencias(amb: Ambiente, fatos: str, direito: str = "Texto.") -> list[Any]:
    """O item `estrutura` da conferência por programa sobre um rascunho gravado à mão."""
    montada = json.loads(amb.arquivos.ler_texto(f"saida/preparacao/{INICIAL}_estrutura.json"))
    blocos = []
    for b in montada["blocos"]:
        texto_ = {"fatos": fatos, "fundamentos": direito}.get(b["nome"], "Texto do bloco.")
        blocos.append(f"## {b['titulo']}\n\n{texto_}\n")
    caminho = amb.raiz / f"saida/rascunhos/{PECA}_v1.md"
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(f"{regras.MARCA}\n\n" + "\n".join(blocos), "utf-8")
    for sobra in (amb.raiz / "saida/conferencias").glob(f"{PECA}_v1_*"):
        sobra.unlink()
    vazia = conferencia(REF, "aprovada").extracao
    amb.arquivos.gravar_json(f"saida/conferencias/{PECA}_v1_extracao.json", vazia)
    regras.EtapaProgramas().pedir(REF, amb.servicos)
    lido = amb.arquivos.ler_json(f"saida/conferencias/{PECA}_v1_programas.json", ResultadoProgramas)
    return next(i for i in lido.itens if i.item == "estrutura").divergencias


def test_regra_do_programa_violada_reprova_com_o_id(tmp_path: Path) -> None:
    amb = montar(tmp_path, com_validacoes)
    [d] = divergencias(amb, "A cobrança segue a Lei 9.099/1995.")
    assert d.regra == "correção do revisor K0003" and "Lei 9.099" in d.extraido
    assert "Texto da K0003." in d.ficha
    # A regra é do elemento dos fatos: no bloco do direito, a lei pode ser citada.
    assert divergencias(amb, "A cobrança é indevida.", "A Lei 9.099/1995 rege.") == []


# ---------------------------------------------------------------------------
# Brief 046, d.1: o endereçamento escrito pelo programa
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("rito", ["juizado_especial_civel", "procedimento_comum"])
def test_enderecamento_trocado_pela_formula_do_rito(amb: Ambiente, rito: str) -> None:
    if rito == "procedimento_comum":  # a ficha dos embargos do `test_ancora.py`
        outra = test_ancora.ficha("omissao_total", test_ancora.no_argumento())
        assert outra.processo.rito == rito
        caminho = amb.raiz / f"saida/fichas/{PECA}.json"
        caminho.write_text(Ficha(outra).model_dump_json(), "utf-8")
    escrita = (
        "## ENDEREÇAMENTO\n\nEXCELENTÍSSIMO SENHOR DOUTOR JUIZ\n\nSINT-2026-000001\n\n"
        "## Dos Fatos\n\nOs fatos, com ## no meio.\n\n## Encerramento\n\nFim.\n"
    )
    amb.cliente.fila = [escrita]
    estado.avancar([redacao.EtapaRedacao()], amb.servicos, [REF])
    assert amb.arquivos.ler_texto(f"saida/rascunhos/{PECA}_v1.md") == (
        f"{regras.MARCA}\n\n## ENDEREÇAMENTO\n\n{FORMULAS[rito]}\n\n"
        "## Dos Fatos\n\nOs fatos, com ## no meio.\n\n## Encerramento\n\nFim.\n"
    )


def test_formula_do_enderecamento_nao_e_dado_real(amb: Ambiente) -> None:
    ficha = amb.arquivos.ler_json(f"saida/fichas/{PECA}.json", Ficha).root
    montada = redacao.estrutura_da_peca(REF, amb.servicos)
    for formula in FORMULAS.values():
        r = regras.dado_real(
            f"{regras.MARCA}\n\n## Endereçamento\n\n{formula}\n\n## Dos Fatos\n\nTexto.\n",
            ficha,
            montada,
            amb.arquivos,
            amb.servicos.config.geral,
        )
        assert r.resposta == "passa", r.trecho


# ---------------------------------------------------------------------------
# Brief 046, c.3 e d: as frases das instruções e das perguntas
# ---------------------------------------------------------------------------


def test_frases_novas_das_instrucoes_e_das_perguntas() -> None:
    instrucao = (RAIZ / "instrucoes/redacao.md").read_text("utf-8")
    for frase in (
        "Os modelos aprovados mostram a forma e a linguagem que o revisor quer. Não copie deles "
        "fatos, valores, datas, nomes nem números: esses vêm só da ficha. As correções do "
        "revisor são obrigatórias.",
        "Local, data, nome e OAB do advogado aparecem uma vez só, no bloco Encerramento.",
    ):
        assert frase in instrucao
    ficha = (RAIZ / "instrucoes/ficha.md").read_text("utf-8")
    assert (
        "Valor que soma cobranças mensais leva repeticao: o id da mensalidade, quantas foram, a "
        "data da primeira e a da última. A quantidade tem de caber entre as duas datas, uma por "
        "mês, e a última não pode ser posterior ao fato que usa o valor."
    ) in ficha
    lista = json.loads((RAIZ / "dados/conferencia/lista_conferencia.json").read_text("utf-8"))
    perguntas = {i["item"]: i["pergunta"] for i in lista["itens"]}
    assert perguntas["competencia_enderecamento"] == (
        "O juízo está certo, inclusive pela alçada? Os campos [Nº] e [CIDADE/UF] do "
        "endereçamento são campos a preencher e não são erro."
    )
    assert perguntas["coerencia"] == (
        "Fatos, fundamentos e pedidos não se contradizem? As contas e as datas fecham: um total "
        "de cobranças repetidas cabe no período narrado?"
    )
