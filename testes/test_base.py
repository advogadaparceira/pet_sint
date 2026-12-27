"""Teste de aceite do brief 032: o comando `base` (`fabrica/base.py`).

Tudo com cliente falso da API e pasta temporária; nenhum teste fala com a API.
"""

from __future__ import annotations

import datetime
import json
import random
import re
import shutil
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

import anthropic
import pytest

from fabrica import __main__ as principal
from fabrica import base, elementos, guardrails, revisao_trechos, sugestao_elemento, variantes
from fabrica.comum import config
from fabrica.comum.api_claude import ApiClaude
from fabrica.comum.arquivos import Arquivos
from fabrica.comum.formatos import (
    ROTULO_POR_NOME,
    CasoBase,
    CasosBase,
    CatalogoTipos,
    ConfigBanco,
    FichaEscolha,
    OferecidosBase,
    Pedido,
)
from fabrica.comum.gasto import ControleGasto
from fabrica.comum.modelo_local import ModeloLocal
from fabrica.comum.registro import Registro
from fabrica.estado import Servicos
from testes import apoio_config
from testes.apoio_api import ComFluxo, textos_do_envio
from testes.apoio_local import LocalDeTeste
from testes.test_api_claude import erro_rede, mensagem
from testes.test_modelo_local import Porteiro, tags_do_config

RAIZ = Path(__file__).resolve().parent.parent
INICIO = datetime.datetime(2026, 12, 1, 10, 0, tzinfo=datetime.UTC)
RODADA = "b01"
MARCA = "DOCUMENTO SINTÉTICO — FICTÍCIO"

# Brief 033: as petições falsas trazem os marcadores dos elementos obrigatórios do tipo.
FATOS = (
    "[NOME DA PARTE AUTORA] descobriu em [DATA DA CONSULTA] a inscrição de R$ 1.380,00, "
    "com rito da Lei 9.099/1995."
)
PETICAO_OK = (
    "## Endereçamento\n\n<!-- elemento: C01 -->\n"
    "AO JUÍZO DO [Nº] JUIZADO ESPECIAL CÍVEL DA COMARCA DE [CIDADE/UF]\n\n"
    "## Qualificação das Partes\n\n<!-- elemento: C03 -->\n"
    "[NOME DA PARTE AUTORA], [QUALIFICAÇÃO DA PARTE AUTORA], contra [NOME DA PARTE RÉ].\n\n"
    "<!-- elemento: C04 -->\nPor seu advogado, procuração anexa.\n\n"
    f"## Dos Fatos\n\n<!-- elemento: C11 -->\n{FATOS}\n\n"
    "## Do Direito\n\n<!-- elemento: C12 -->\nA cobrança de dívida inexistente é indevida.\n\n"
    "## Dos Pedidos\n\n<!-- elemento: C13 -->\nPede a declaração de inexistência.\n\n"
    "## Das Provas\n\n<!-- elemento: C15 -->\nProtesta por todas as provas.\n\n"
    "## Do Valor da Causa\n\n<!-- elemento: C14 -->\nDá à causa o valor de R$ 1.380,00.\n\n"
    "## Encerramento\n\n<!-- elemento: C08 -->\n[LOCAL], [DATA]\n\n"
    "[NOME DO ADVOGADO] — [OAB/UF Nº]\n"
)
PETICAO_EMBARGOS = (
    "## Endereçamento\n\n<!-- elemento: C01 -->\n"
    "AO JUÍZO DA [Nº] VARA CÍVEL DA COMARCA DE [CIDADE/UF]\n\n"
    "## Identificação do Processo e das Partes\n\n<!-- elemento: C02 -->\n"
    "Processo [NÚMERO DO PROCESSO].\n\n<!-- elemento: C03 -->\n"
    "[NOME DA PARTE AUTORA], já qualificada.\n\n<!-- elemento: C04 -->\n"
    "Por seu advogado.\n\n"
    "## Da Tempestividade\n\n<!-- elemento: H02 -->\nOs embargos são tempestivos.\n\n"
    "## Do Cabimento\n\n<!-- elemento: H01 -->\nCabem embargos contra a sentença.\n\n"
    "<!-- elemento: H03 -->\nHá omissão a suprir.\n\n"
    "## Do Vício da Decisão\n\n<!-- elemento: H12 -->\nA sentença não tratou do dano moral.\n\n"
    "## Dos Pedidos\n\n<!-- elemento: H08 -->\nPede que a omissão seja suprida.\n\n"
    "## Encerramento\n\n<!-- elemento: C08 -->\n[LOCAL], [DATA]\n"
)
PETICAO_AR = (
    "## Endereçamento\n\n<!-- elemento: C01 -->\n"
    "AO JUÍZO DO [Nº] JUIZADO ESPECIAL CÍVEL DA COMARCA DE [CIDADE/UF]\n\n"
    "## Identificação do Processo e das Partes\n\n<!-- elemento: C02 -->\n"
    "Processo [NÚMERO DO PROCESSO].\n\n<!-- elemento: C03 -->\n"
    "[NOME DA PARTE AUTORA], já qualificada.\n\n<!-- elemento: C04 -->\n"
    "Por seu advogado.\n\n"
    "## Do Aviso de Recebimento Negativo\n\n<!-- elemento: K27 -->\n"
    "O aviso voltou sem entrega.\n\n"
    "## Do Novo Endereço\n\n<!-- elemento: sem_codigo -->\n[NOVO ENDEREÇO DA PARTE RÉ]\n\n"
    "## Encerramento\n\n<!-- elemento: C08 -->\n[LOCAL], [DATA]\n"
)
PETICOES = {
    "peticao_inicial_jec": PETICAO_OK,
    "embargos_declaracao": PETICAO_EMBARGOS,
    "manifestacao_ar_negativo": PETICAO_AR,
}


def sem_marcas(peticao: str) -> str:
    return "".join(
        linha for linha in peticao.splitlines(keepends=True) if not linha.startswith("<!-- ")
    )


# Brief 038: a C04 tem variantes; a redação falsa marca a variante (por padrão, a geral).
C04_SEM_VARIANTE = "<!-- elemento: C04 -->"


def com_variante(peticao: str, variante: str | None) -> str:
    if variante is None:
        return peticao
    return peticao.replace(C04_SEM_VARIANTE, f"<!-- elemento: C04 | variante: {variante} -->")


def resposta_redacao(
    peticao: str = PETICAO_OK,
    recusas: list[dict[str, str]] | None = None,
    variante: str | None = "C04-gerais",
) -> dict[str, Any]:
    return {
        "peticao": com_variante(peticao, variante),
        "quando_usar": "Inscrição por dívida que o autor nunca contraiu.",
        "quando_nao_usar": "Dívida reconhecida pelo autor.",
        "fatos_a_substituir": ["valor da inscrição", "data da consulta"],
        "pedidos": ["declaração de inexistência", "dano moral"],
        "recusas": recusas or [],
    }


def _ficha_do_pedido(argumentos: dict[str, Any]) -> dict[str, Any]:
    for texto_da_parte in textos_do_envio(argumentos):
        try:
            lido = json.loads(texto_da_parte)
        except ValueError:
            continue
        if isinstance(lido, dict) and "situacao_de_fato" in lido:
            return lido
    raise AssertionError("pedido sem a ficha do caso")


def _caso_do_pedido(argumentos: dict[str, Any]) -> CasoBase:
    lido = dict(_ficha_do_pedido(argumentos))
    lido.pop("variantes_pedidas", None)  # brief 038: só no pedido de redação
    return CasoBase.model_validate_json(json.dumps(lido, ensure_ascii=False))


def _variante_pedida(argumentos: dict[str, Any]) -> str | None:
    pedidas = _ficha_do_pedido(argumentos).get("variantes_pedidas") or []
    return next((v["variante"] for v in pedidas if v["codigo"] == "C04"), None)


def resposta_conferencia(
    caso: CasoBase, reprovar: dict[str, str] | None = None, tirar: str | None = None
) -> dict[str, Any]:
    reprovar = reprovar or {}
    return {
        "itens": [
            {
                "item": item,
                "resposta": "nao_passa" if item in reprovar else "passa",
                "trecho": reprovar.get(item, f"trecho de {item}"),
            }
            for item in base.itens_da_conferencia(caso)
            if item != tirar
        ],
        "citacoes": [],
    }


Resposta = Callable[[dict[str, Any]], Any]

# Brief 035: a classificação de correção que o cliente falso dá sem fila.
CLASSIFICACAO_PADRAO: dict[str, str] = {
    "tipo": "orientacao_ao_redator",
    "alcance": "elemento",
    "texto": "Descreva os fatos com a data e o valor.",
    "padrao_proibido": "",
    "formula_obrigatoria": "",
    "justificativa": "erro de conteúdo",
}

# Brief 036: a resposta da atualização de trecho que o cliente falso dá sem fila.
ATUALIZACAO_PADRAO: dict[str, str] = {
    "decisao": "mantem",
    "trecho_novo": "",
    "justificativa": "O trecho já está certo.",
}


# Brief 037: a ficha de elemento novo que o cliente falso sugere sem fila.
FICHA_SUGERIDA: dict[str, Any] = {
    "familia": "K",
    "nome": "Indicação do novo endereço da parte ré",
    "nivel": 4,
    "presenca": "Obrigatório",
    "peso": "ALTO",
    "funcao": "Dar ao juízo o endereço em que a parte ré pode ser citada.",
    "onde_aparece": "Manifestação sobre aviso de recebimento negativo",
    "fundamento": "CPC, art. 319, II",
    "subelementos": "Endereço completo; origem da informação",
    "consequencia": "Sem o endereço, a citação não se faz.",
    "erros_comuns": "Repetir o endereço em que o aviso voltou.",
    "ordem_tipica": "Depois da exposição do aviso negativo",
}


def trechos_do_pedido(argumentos: dict[str, Any]) -> list[str]:
    """Os ids dos trechos sem elemento que o pedido de sugestão traz (brief 037)."""
    textos = " ".join(textos_do_envio(argumentos))
    return list(dict.fromkeys(re.findall(r"<!-- trecho: (\S+) -->", textos)))


def sugestao_padrao(**campos: Any) -> Resposta:
    """Criar elemento novo para cada trecho do pedido, no bloco que aceita sem_codigo."""

    def responder(argumentos: dict[str, Any]) -> Any:
        textos = " ".join(textos_do_envio(argumentos))
        bloco = "novo_endereco" if "manifestacao_ar_negativo" in textos else "audiencia_conciliacao"
        itens = [
            {
                "trecho": trecho,
                "acao": "criar_novo",
                "codigo": "",
                "sugestao": "",
                "ficha": FICHA_SUGERIDA,
                "bloco": bloco,
                "justificativa": "Nenhum elemento do catálogo cumpre a função.",
                **campos,
            }
            for trecho in trechos_do_pedido(argumentos)
        ]
        return mensagem(json.dumps({"sugestoes_de_elemento": itens}, ensure_ascii=False))

    return responder


def texto(dados: dict[str, Any], parada: str = "end_turn") -> Resposta:
    return lambda argumentos: mensagem(json.dumps(dados, ensure_ascii=False), parada=parada)


def redacao_do_tipo() -> Resposta:
    """A petição marcada do tipo do caso pedido, com a variante pedida (brief 038)."""
    return lambda argumentos: mensagem(
        json.dumps(
            resposta_redacao(
                PETICOES[_caso_do_pedido(argumentos).tipo], variante=_variante_pedida(argumentos)
            ),
            ensure_ascii=False,
        )
    )


def classificacao_de_variante_padrao() -> Resposta:
    """Brief 038: a primeira variante listada no pedido de classificação."""

    def responder(argumentos: dict[str, Any]) -> Any:
        textos = " ".join(textos_do_envio(argumentos))
        primeira = re.search(r"`([CDEGHIJK]\d{2}-[a-z0-9]+)`", textos)
        variante = primeira.group(1) if primeira else ""
        return mensagem(json.dumps({"variante": variante, "justificativa": "Pelo texto."}))

    return responder


def proposta_de_variantes_padrao() -> Resposta:
    """Brief 038: duas variantes do elemento do pedido."""

    def responder(argumentos: dict[str, Any]) -> Any:
        textos = " ".join(textos_do_envio(argumentos))
        achado = re.search(r"### ([CDEGHIJK]\d{2}) — ", textos)
        codigo = achado.group(1) if achado else "C11"
        variantes = [
            {
                "id": f"{codigo}-{nome}",
                "nome": nome,
                "descricao": f"Variante {nome}.",
                "quando_usar": f"Quando for {nome}.",
            }
            for nome in ("um", "dois")
        ]
        return mensagem(json.dumps({"variantes": variantes}, ensure_ascii=False))

    return responder


def conferencia(**opcoes: Any) -> Resposta:
    return lambda argumentos: mensagem(
        json.dumps(resposta_conferencia(_caso_do_pedido(argumentos), **opcoes))
    )


def recusa() -> Resposta:
    return lambda argumentos: mensagem("", parada="refusal")


def malformada() -> Resposta:
    return lambda argumentos: mensagem("isto não é JSON")


def triagem(*respostas: str, sempre: str = "muda") -> Resposta:
    """Brief 054: uma resposta por trecho enviado, na ordem; sem mais nenhuma, `sempre`."""

    def responder(argumentos: dict[str, Any]) -> anthropic.types.Message:
        [enviado] = [t for t in textos_do_envio(argumentos) if "\n## Trechos\n" in t]
        quantos = len(re.findall(r"^### Trecho \d+$", enviado, re.MULTILINE))
        lista = [*respostas, *[sempre] * quantos][:quantos]
        itens = [
            {"numero": n, "resposta": r, "porque": "por causa da correção"}
            for n, r in enumerate(lista, start=1)
        ]
        return texto({"triagem": itens})(argumentos)

    return responder


def trocas_conferidas(
    *respostas: str,
    visto: str = "",
    nao_sustentam: Sequence[int] = (),
    nao_julgadas: Sequence[int] = (),
) -> Resposta:
    """Brief 058: uma resposta por troca enviada, na ordem; sem mais nenhuma, `serve`. Brief
    059: toda norma acrescentada sustenta a frase, menos as de número em `nao_sustentam`."""

    def normas(troca: str) -> list[dict[str, Any]]:
        _, _, secao = troca.partition("### Normas acrescentadas pelo texto novo")
        return [
            {
                "norma": n,
                "frase": f"Frase da norma {n}.",
                "porque": "A lista diz outra coisa." if n in nao_sustentam else "A lista diz isso.",
                "sustenta": "nao" if n in nao_sustentam else "sim",
            }
            for n in map(int, re.findall(r"^(\d+)\. ", secao, flags=re.MULTILINE))
            if n not in nao_julgadas
        ]

    def responder(argumentos: dict[str, Any]) -> anthropic.types.Message:
        enviadas = trocas_do_pedido(argumentos)
        quantas = len(enviadas)
        lista = [*respostas, *["serve"] * quantas][:quantas]
        itens = [
            {
                "numero": n,
                "normas_acrescentadas": normas(enviadas[n - 1]),
                "porque": "O rito desta petição é outro.",
                "resposta": r,
                "visto_em_outro_trecho": visto,
            }
            for n, r in enumerate(lista, start=1)
        ]
        return texto({"trocas_conferidas": itens})(argumentos)

    return responder


def trocas_do_pedido(argumentos: dict[str, Any]) -> list[str]:
    """O que o pedido de conferência leva de cada troca (brief 058)."""
    [enviado] = [t for t in textos_do_envio(argumentos) if "\n## Troca 1\n" in t]
    return re.split(r"^## Troca \d+$", enviado, flags=re.MULTILINE)[1:]


class ApiDeTeste(ComFluxo):
    """No lugar do pacote anthropic: uma fila de respostas por tarefa; vazia, responde bem."""

    def __init__(self) -> None:
        self.redacoes: list[Resposta] = []
        self.conferencias: list[Resposta] = []
        self.classificacoes: list[Resposta] = []  # brief 035
        self.atualizacoes: list[Resposta] = []  # brief 036
        self.sugestoes: list[Resposta] = []  # brief 037
        self.variantes: list[Resposta] = []  # brief 038: classificação de variante
        self.propostas: list[Resposta] = []  # brief 038: proposta de variantes
        self.triagens: list[Resposta] = []  # brief 054
        self.sempre = "mantem"  # brief 058: o que ela lê, sem triagem na fila
        self.trocas: list[Resposta] = []  # brief 058: a conferência em grupo
        self.guardrails: list[Resposta] = []  # brief 059
        self.enviados: list[dict[str, Any]] = []
        self.messages = self

    def create(self, **argumentos: Any) -> anthropic.types.Message:
        self.enviados.append(argumentos)
        propriedades = argumentos["output_config"]["format"]["schema"]["properties"]
        if "peticao" in propriedades:
            fila, padrao = self.redacoes, redacao_do_tipo()
        elif "padrao_proibido" in propriedades:
            fila, padrao = self.classificacoes, texto(CLASSIFICACAO_PADRAO)
        elif "trecho_novo" in propriedades:
            fila, padrao = self.atualizacoes, texto(ATUALIZACAO_PADRAO)
        elif "sugestoes_de_elemento" in propriedades:
            fila, padrao = self.sugestoes, sugestao_padrao()
        elif "triagem" in propriedades:
            fila, padrao = self.triagens, triagem(sempre=self.sempre)
        elif "trocas_conferidas" in propriedades:
            fila, padrao = self.trocas, trocas_conferidas()
        elif "propostas_de_guardrail" in propriedades:
            fila, padrao = self.guardrails, texto({"propostas_de_guardrail": []})
        elif "variantes" in propriedades:
            fila, padrao = self.propostas, proposta_de_variantes_padrao()
        elif "variante" in propriedades:
            fila, padrao = self.variantes, classificacao_de_variante_padrao()
        else:
            fila, padrao = self.conferencias, conferencia()
        responder = fila.pop(0) if fila else padrao
        resultado: anthropic.types.Message = responder(argumentos)
        return resultado

    def count_tokens(self, **argumentos: Any) -> anthropic.types.MessageTokensCount:
        return anthropic.types.MessageTokensCount(input_tokens=1_000)


class Relogio:
    def __init__(self) -> None:
        self.agora = INICIO

    def __call__(self) -> datetime.datetime:
        self.agora += datetime.timedelta(seconds=1)
        return self.agora


class Ambiente:
    def __init__(self, tmp_path: Path, **numeros: int) -> None:
        """`numeros` (brief 043): chave do config de teste → o valor posto no lugar."""
        self.raiz = tmp_path / "repo"
        for pasta in ("dados", "instrucoes", "config"):
            shutil.copytree(RAIZ / pasta, self.raiz / pasta)
        for chave, valor in numeros.items():
            apoio_config.trocar_numero(self.raiz / "config", chave, valor)
        self.api = ApiDeTeste()
        self.local, self.porteiro = LocalDeTeste(), Porteiro()  # brief 057
        self.local.api = self.api
        relogio = Relogio()
        arquivos = Arquivos(self.raiz, relogio=relogio)
        lida = config.carregar(arquivos)
        registro = Registro(arquivos)
        gasto = ControleGasto(lida, registro, relogio=relogio)
        self.servicos = Servicos(
            api_claude=ApiClaude(
                self.api, lida, arquivos, registro, gasto, relogio=relogio, dormir=lambda s: None
            ),
            modelo_local=ModeloLocal(
                lida,
                arquivos,
                registro,
                abrir_vez=self.porteiro,
                enviar=self.local,
                relogio=relogio,
                tags=tags_do_config(lida),
            ),
            arquivos=arquivos,
            config=lida,
            registro=registro,
            gasto=gasto,
            relogio=relogio,
            modo_teste=False,
        )

    @property
    def arquivos(self) -> Arquivos:
        return self.servicos.arquivos

    @property
    def numeros(self) -> ConfigBanco:
        return self.servicos.config.geral.banco

    def rodar(self, casos: list[str] | None = None) -> base.Execucao:
        return base.rodar(RODADA, casos, self.servicos)

    def pasta(self) -> Path:
        return self.raiz / "saida" / "base" / RODADA

    def pedidos(self, padrao: str = "*.json") -> list[str]:
        return self.arquivos.listar("saida/pedidos", padrao)

    def pedido(self, nome: str) -> Pedido:
        return self.arquivos.ler_json(f"saida/pedidos/{nome}.json", Pedido)

    def desfecho(self, caso: str) -> base.DesfechoBase:
        return self.arquivos.ler_json(
            f"saida/base/{RODADA}/{caso}_desfecho.json", base.DesfechoBase
        )


@pytest.fixture
def amb(tmp_path: Path) -> Ambiente:
    return Ambiente(tmp_path)


def _parte(pedido: Pedido, nome: str) -> str | None:
    return next((p.texto for p in pedido.partes if p.nome == nome), None)


# 1 ------------------------------------------------------------------------


ACHADOS = [
    "123.456.789-09",
    "12345678909",
    "12.345.678/0001-90",
    "12345678000190",
    "0001234-56.2026.8.26.0100",
    "01310-100",
    "(11) 98765-4321",
    "parte@ficticio.example",
    "OAB/SP 123.456",
    "10/03/2026",
    "10 de março de 2026",
]


@pytest.mark.parametrize("achado", ACHADOS)
def test_campos_padrao_acha_dado_fora_de_colchete(achado: str) -> None:
    assert base.campos_fora(f"A parte informou {achado} na inicial.")
    assert not base.campos_fora(f"A parte informou [{achado}] na inicial.")


def test_campos_padrao_nao_acha_lei_nem_valor() -> None:
    texto = (
        "Nos termos da Lei 9.099/1995, o autor pede R$ 1.380,00 e R$ 64.840,00, "
        "em [DATA DE CONTRATAÇÃO], [CPF/CNPJ DA PARTE AUTORA], [OAB/UF Nº]."
    )
    assert base.campos_fora(texto) == []


# 2 ------------------------------------------------------------------------


def test_caso_aprovado_na_primeira_versao(amb: Ambiente) -> None:
    execucao = amb.rodar(["B01"])
    assert execucao.parada is None
    pasta = amb.pasta()
    gravada = (pasta / "aprovadas" / "B01.md").read_text("utf-8")
    assert gravada == f"{MARCA}\n\n{sem_marcas(PETICAO_OK)}"
    assert gravada.splitlines()[0] == MARCA
    marcada = (pasta / "aprovadas" / "B01_marcada.md").read_text("utf-8")
    # Brief 038: a redação marca a variante pedida do elemento com variantes.
    assert marcada == f"{MARCA}\n\n{com_variante(PETICAO_OK, 'C04-gerais')}"
    ficha = FichaEscolha.model_validate_json(
        (pasta / "aprovadas" / "B01_ficha_escolha.json").read_text("utf-8")
    )
    caso = base.ler_casos(amb.arquivos)[0]
    resposta = resposta_redacao()
    assert ficha.id == "B01" and ficha.tipo == caso.tipo and ficha.rotulo == caso.rotulo
    assert (ficha.area, ficha.materia, ficha.tese) == (caso.area, caso.materia, caso.tese)
    assert (ficha.rito, ficha.polo) == (caso.rito, caso.polo)
    assert ficha.situacao_de_fato == caso.situacao_de_fato
    assert ficha.quando_usar == resposta["quando_usar"]
    assert ficha.quando_nao_usar == resposta["quando_nao_usar"]
    assert ficha.fatos_a_substituir == resposta["fatos_a_substituir"]
    assert ficha.pedidos == resposta["pedidos"]
    assert ficha.versao_aprovada == 1 and ficha.rodada == RODADA
    assert ficha.elementos == ["C01", "C03", "C04", "C11", "C12", "C13", "C15", "C14", "C08"]
    assert ficha.versao_catalogo == "7"
    desfecho = amb.desfecho("B01")
    assert desfecho.situacao == "aprovada" and desfecho.versao == 1
    assert (pasta / "B01_v1_programa.json").is_file()
    assert not amb.pedidos("*_v2_*")


def test_pedido_de_redacao_traz_as_partes(amb: Ambiente) -> None:
    amb.rodar(["B01"])
    pedido = amb.pedido(f"{RODADA}_B01_v1_base_redacao_t1")
    assert pedido.tarefa == "base_redacao" and pedido.formato == "RespostaBase"
    assert [p.nome for p in pedido.partes] == [
        "instrucoes",
        "estrutura",
        "trecho",
        "ficha",
        "conteudo",
    ]
    assert _parte(pedido, "instrucoes") == (RAIZ / "instrucoes/base_redacao.md").read_text("utf-8")
    estrutura = _parte(pedido, "estrutura") or ""
    assert "# Estrutura montada" in estrutura and "[NOME DA PARTE AUTORA]" in estrutura
    assert "[DATA DE " in estrutura
    assert "## Elementos do catálogo (versão 7)" in estrutura
    assert (_parte(pedido, "conteudo") or "").startswith("## Exemplos do banco")
    assert json.loads(_parte(pedido, "ficha") or "")["id"] == "B01"
    conferencia_ = amb.pedido(f"{RODADA}_B01_v1_base_conferencia_t1")
    assert conferencia_.tarefa == "base_conferencia"
    assert conferencia_.formato == "RespostaConferenciaBase"
    assert [p.nome for p in conferencia_.partes] == [
        "instrucoes",
        "estrutura",
        "trecho",
        "ficha",
        "conteudo",
    ]
    peticao = json.loads(_parte(conferencia_, "conteudo") or "")["peticao"]
    assert peticao == com_variante(PETICAO_OK, "C04-gerais")  # brief 038


# 3 ------------------------------------------------------------------------


def test_reprovado_refaz_com_motivo(amb: Ambiente) -> None:
    amb.api.conferencias.append(conferencia(reprovar={"fundamento": "o art. citado não sustenta"}))
    amb.rodar(["B01"])
    pedido = amb.pedido(f"{RODADA}_B01_v2_base_redacao_t1")
    motivo = _parte(pedido, "motivo") or ""
    assert "fundamento" in motivo and "o art. citado não sustenta" in motivo
    assert [p.nome for p in pedido.partes] == [
        "instrucoes",
        "estrutura",
        "trecho",
        "ficha",
        "motivo",
        "conteudo",
    ]
    assert amb.desfecho("B01").versao == 2


# 4 ------------------------------------------------------------------------


def test_programa_reprova_e_conferencia_ainda_roda(amb: Ambiente) -> None:
    com_cpf = PETICAO_OK.replace("[QUALIFICAÇÃO DA PARTE AUTORA]", "CPF 123.456.789-09")
    amb.api.redacoes.append(texto(resposta_redacao(com_cpf)))
    amb.api.conferencias.append(conferencia(reprovar={"coerencia": "fatos contraditórios"}))
    amb.rodar(["B01"])
    assert amb.pedidos(f"{RODADA}_B01_v1_base_conferencia_t1.json")
    programa = json.loads((amb.pasta() / "B01_v1_programa.json").read_text("utf-8"))
    assert programa["divergencias"]
    motivo = _parte(amb.pedido(f"{RODADA}_B01_v2_base_redacao_t1"), "motivo") or ""
    assert "123.456.789-09" in motivo
    assert "coerencia" in motivo and "fatos contraditórios" in motivo


# 5 ------------------------------------------------------------------------


def test_segunda_reprovacao_descarta(amb: Ambiente) -> None:
    amb.api.conferencias += [
        conferencia(reprovar={"pedidos": "pedido incompatível"}),
        conferencia(reprovar={"pedidos": "ainda incompatível"}),
    ]
    amb.rodar(["B01"])
    desfecho = amb.desfecho("B01")
    assert desfecho.situacao == "descartada" and desfecho.causa == "conteúdo"
    assert "ainda incompatível" in (desfecho.motivo or "")
    assert not amb.pedidos("*_v3_*")
    assert not (amb.pasta() / "aprovadas" / "B01.md").exists()


# 6 ------------------------------------------------------------------------


def test_fora_do_formato_uma_t2(amb: Ambiente) -> None:
    amb.api.redacoes += [malformada(), malformada()]
    amb.rodar(["B01"])
    assert amb.pedidos(f"{RODADA}_B01_v1_base_redacao_t*.json") == [
        f"saida/pedidos/{RODADA}_B01_v1_base_redacao_t1.json",
        f"saida/pedidos/{RODADA}_B01_v1_base_redacao_t2.json",
    ]
    desfecho = amb.desfecho("B01")
    assert desfecho.situacao == "descartada" and desfecho.causa == "formato"
    assert not amb.pedidos("*_base_conferencia_*")


def test_fora_do_formato_e_t2_boa_segue(amb: Ambiente) -> None:
    amb.api.redacoes.append(malformada())
    amb.rodar(["B01"])
    assert amb.desfecho("B01").situacao == "aprovada"


# 7 ------------------------------------------------------------------------


def test_recusa_descarta_sem_segundo_pedido(amb: Ambiente) -> None:
    amb.api.redacoes.append(recusa())
    amb.rodar(["B01"])
    desfecho = amb.desfecho("B01")
    assert desfecho.situacao == "descartada" and desfecho.causa == "recusa"
    assert amb.pedidos("*_t2.json") == []
    assert len(amb.api.enviados) == 1


# 8 ------------------------------------------------------------------------


def test_conferencia_sem_item_pedido_e_fora_do_formato(amb: Ambiente) -> None:
    amb.api.conferencias += [conferencia(tirar="cabimento"), conferencia(tirar="cabimento")]
    amb.rodar(["B01"])
    assert amb.pedidos(f"{RODADA}_B01_v1_base_conferencia_t2.json")
    desfecho = amb.desfecho("B01")
    assert desfecho.situacao == "descartada" and desfecho.causa == "formato"
    assert not amb.pedidos("*_v2_*")


def test_conferencia_com_citacao_a_mais_e_fora_do_formato(amb: Ambiente) -> None:
    def com_citacao(argumentos: dict[str, Any]) -> anthropic.types.Message:
        dados = resposta_conferencia(_caso_do_pedido(argumentos))
        dados["citacoes"] = [{"pergunta": "inventada", "resposta": "passa", "trecho": "x"}]
        return mensagem(json.dumps(dados))

    amb.api.conferencias += [com_citacao, com_citacao]
    amb.rodar(["B01"])
    assert amb.desfecho("B01").causa == "formato"


# 9 ------------------------------------------------------------------------


def test_pecas_anteriores_so_com_peca_anterior(amb: Ambiente) -> None:
    casos = {c.id: c for c in base.ler_casos(amb.arquivos)}
    assert "pecas_anteriores" not in base.itens_da_conferencia(casos["B01"])
    assert "pecas_anteriores" in base.itens_da_conferencia(casos["B11"])
    amb.rodar(["B01", "B11"])
    inicial = _parte(amb.pedido(f"{RODADA}_B01_v1_base_conferencia_t1"), "estrutura") or ""
    embargos = _parte(amb.pedido(f"{RODADA}_B11_v1_base_conferencia_t1"), "estrutura") or ""
    assert "pecas_anteriores" not in inicial and "cabimento" in inicial
    assert "- elementos" in inicial and "- elementos" in embargos
    assert "pecas_anteriores" in embargos
    assert amb.desfecho("B01").situacao == amb.desfecho("B11").situacao == "aprovada"


# 10 -----------------------------------------------------------------------


def test_retomada_nao_repete_pedido(amb: Ambiente) -> None:
    amb.api.conferencias.append(conferencia(reprovar={"pedidos": "falta pedido"}))
    amb.rodar(["B01", "B02"])
    pedidos = amb.pedidos()
    enviados = len(amb.api.enviados)
    amb.rodar(["B01", "B02"])
    assert amb.pedidos() == pedidos
    assert len(amb.api.enviados) == enviados


def test_retomada_depois_de_pausa_continua_de_onde_parou(amb: Ambiente) -> None:
    def cai(argumentos: dict[str, Any]) -> anthropic.types.Message:
        raise erro_rede()

    amb.api.conferencias += [cai] * 4
    execucao = amb.rodar(["B01"])
    assert execucao.parada == "pausa"
    assert not (amb.pasta() / "B01_desfecho.json").exists()
    enviados = len(amb.api.enviados)
    execucao = amb.rodar(["B01"])
    assert execucao.parada is None
    assert amb.desfecho("B01").situacao == "aprovada"
    # A redação não foi pedida de novo: só a conferência.
    assert len(amb.api.enviados) == enviados + 1


# 11 -----------------------------------------------------------------------


def test_opcao_casos_limita(amb: Ambiente) -> None:
    amb.rodar(["B01", "B11"])
    feitos = sorted(p.name for p in amb.pasta().glob("*_desfecho.json"))
    assert feitos == ["B01_desfecho.json", "B11_desfecho.json"]


def test_comando_base_com_casos(amb: Ambiente) -> None:
    assert principal.executar(["base", "--rodada", RODADA, "--casos", "B01,B11"], amb.servicos) == 0
    feitos = sorted(p.name for p in amb.pasta().glob("*_desfecho.json"))
    assert feitos == ["B01_desfecho.json", "B11_desfecho.json"]


def test_caso_desconhecido_recusado(amb: Ambiente) -> None:
    assert principal.executar(["base", "--rodada", RODADA, "--casos", "B99"], amb.servicos) == 2
    assert not amb.api.enviados


# 12 -----------------------------------------------------------------------


@pytest.mark.parametrize(
    "argumentos",
    [
        ["base"],
        ["base", "--rodada", "r01"],
        ["base", "--rodada", "e01"],
        ["base", "--rodada", "b1"],
        ["base", "--rodada", "b001"],
        ["base", "--rodada", "B01"],
        ["base", "--casos", "B01"],
    ],
)
def test_rodada_precisa_comecar_com_b(amb: Ambiente, argumentos: list[str]) -> None:
    assert principal.executar(argumentos, amb.servicos) == 2
    assert not amb.api.enviados
    assert not (amb.raiz / "saida" / "base").exists()


def test_rodada_invalida_recusada_no_modulo(amb: Ambiente) -> None:
    with pytest.raises(base.ErroBase):
        base.rodar("r01", None, amb.servicos)


# 13 -----------------------------------------------------------------------


def _centavos(texto: str) -> list[int]:
    return [
        int(v.replace(".", "").replace(",", "")) for v in re.findall(r"R\$\s*([\d.]+,\d{2})", texto)
    ]


def test_casos_base_validos() -> None:
    lidos = CasosBase.model_validate_json((RAIZ / "dados/base/casos_base.json").read_text("utf-8"))
    assert lidos.versao == "2026-12-01"
    assert [c.id for c in lidos.casos] == [f"B{n:02d}" for n in range(1, 21)]
    # Os rótulos exatos da lista consolidada, pelo catálogo de tipos, que está no git.
    tipos = CatalogoTipos.model_validate_json(
        (RAIZ / "dados/catalogo/tipos.json").read_text("utf-8")
    )
    rotulos = {t.rotulo for t in tipos.tipos}
    lida = config.carregar(Arquivos(RAIZ))
    referencias = lida.geral.referencias_legais
    alcada = referencias.salario_minimo_centavos * referencias.alcada_em_salarios_minimos
    assert alcada == 6_484_000
    for caso in lidos.casos:
        assert caso.rotulo in rotulos, caso.id
        assert ROTULO_POR_NOME[caso.tipo] == caso.rotulo, caso.id
        assert caso.area == "Consumidor"
        if caso.tipo == "peticao_inicial_jec":
            soma = sum(sum(_centavos(p)) for p in caso.pedidos_esperados)
            assert soma <= alcada, caso.id
            assert caso.peca_anterior is None
        else:
            assert caso.peca_anterior, caso.id
    contagem = [c.tipo for c in lidos.casos]
    assert contagem.count("peticao_inicial_jec") == 10
    assert contagem.count("embargos_declaracao") == 6
    assert contagem.count("manifestacao_ar_negativo") == 4


def test_campos_padrao_validos() -> None:
    lidos = base.ler_campos(Arquivos(RAIZ))
    assert "[NOME DA PARTE AUTORA]" in lidos.campos and len(lidos.campos) == 17
    assert "[Nº]" in lidos.campos  # brief 049
    assert lidos.prefixo_livre == ["[DATA DE ", "[NOVO ENDEREÇO DA PARTE RÉ]"]


# 14 -----------------------------------------------------------------------


def test_instrucoes_sem_treino_de_modelos() -> None:
    for nome in ("base_redacao.md", "base_conferencia.md"):
        texto_ = (RAIZ / "instrucoes" / nome).read_text("utf-8")
        assert "treino de modelos" not in texto_, nome
        assert "DOCUMENTO SINTÉTICO" not in texto_, nome


# 15 -----------------------------------------------------------------------


def test_relatorio_sorteia_cinco_com_semente_32(amb: Ambiente) -> None:
    amb.api.redacoes.append(recusa())  # B01 descartada
    execucao = amb.rodar()
    assert execucao.parada is None
    relatorio = (amb.pasta() / "relatorio.md").read_text("utf-8")
    aprovados = sorted(f"B{n:02d}" for n in range(2, 21))
    esperados = sorted(random.Random(32).sample(aprovados, 5))
    secao = relatorio.split("## Leitura opcional", 1)[1]
    sorteados = re.findall(r"^- (B\d{2})", secao, re.MULTILINE)
    assert sorteados == esperados
    assert "B01: descartada (recusa)" in relatorio
    assert "B02: aprovada na versão 1" in relatorio
    assert "US$" in relatorio


def test_relatorio_novo_nao_sobrescreve(amb: Ambiente) -> None:
    amb.rodar(["B01"])
    amb.rodar(["B02"])
    assert (amb.pasta() / "relatorio.md").is_file()
    segundo = (amb.pasta() / "relatorio_2.md").read_text("utf-8")
    assert "B01: aprovada" in segundo and "B02: aprovada" in segundo


# Brief 041, A5 --------------------------------------------------------------

C11_B01 = f"C11_{RODADA}_B01_4"


def _cair(argumentos: dict[str, Any]) -> anthropic.types.Message:
    raise erro_rede()


def _reprovar_o_c11_da_b01(amb: Ambiente) -> None:
    revisao_trechos.salvar_decisao(
        amb.arquivos, RODADA, "B01", C11_B01, "reprovo", "Erro jurídico.", ""
    )
    revisao_trechos.aplicar(RODADA, amb.servicos)
    assert not elementos.Banco(amb.arquivos).historico(C11_B01).oferecido(2)


def _redacoes(amb: Ambiente, desde: int = 0) -> list[str]:
    """O texto de cada pedido de redação enviado à API, a partir de `desde`."""
    return [
        json.dumps(a, ensure_ascii=False)
        for a in amb.api.enviados[desde:]
        if "peticao" in a["output_config"]["format"]["schema"]["properties"]
    ]


def _lista(amb: Ambiente, nome: str) -> list[str]:
    caminho = f"saida/base/b02/{nome}_oferecidos.json"
    return amb.arquivos.ler_json(caminho, OferecidosBase).exemplos


def test_versao_2_nao_leva_trecho_reprovado(amb: Ambiente) -> None:
    amb.rodar(["B01"])
    amb.api.conferencias += [_cair] * 4
    assert base.rodar("b02", ["B03"], amb.servicos).parada == "pausa"
    lista_v1 = _lista(amb, "B03_v1")
    assert C11_B01 in lista_v1
    _reprovar_o_c11_da_b01(amb)
    enviados = len(amb.api.enviados)
    amb.api.conferencias.append(conferencia(reprovar={"coerencia": "x"}))
    base.rodar("b02", ["B03"], amb.servicos)
    [v2] = _redacoes(amb, enviados)  # a versão 1 já tinha resposta: não foi pedida de novo
    fatos = elementos.Banco(amb.arquivos).exemplo(C11_B01)
    assert fatos is not None
    conteudo = _parte(amb.pedido("b02_B03_v2_base_redacao_t1"), "conteudo") or ""
    assert C11_B01 not in v2 and fatos.texto not in conteudo
    assert _lista(amb, "B03_v1") == lista_v1
    assert _lista(amb, "B03_v2") == [i for i in lista_v1 if i != C11_B01]


def test_lista_gravada_sem_pedido_e_filtrada(
    amb: Ambiente, monkeypatch: pytest.MonkeyPatch
) -> None:
    amb.rodar(["B01"])

    def interrompe(*argumentos: Any) -> str:
        raise KeyboardInterrupt

    with monkeypatch.context() as m:
        m.setattr(ApiClaude, "gravar_pedido", interrompe)
        with pytest.raises(KeyboardInterrupt):
            base.rodar("b02", ["B03"], amb.servicos)
    lista = _lista(amb, "B03_v1")
    assert C11_B01 in lista
    _reprovar_o_c11_da_b01(amb)
    enviados = len(amb.api.enviados)
    assert base.rodar("b02", ["B03"], amb.servicos).desfechos["B03"].situacao == "aprovada"
    [enviado] = _redacoes(amb, enviados)
    assert C11_B01 not in enviado
    assert _lista(amb, "B03_v1") == lista  # o arquivo antigo não é sobrescrito


def test_pedido_gravado_e_nao_enviado_e_trocado(amb: Ambiente) -> None:
    amb.rodar(["B01"])
    amb.api.redacoes += [_cair] * 4
    assert base.rodar("b02", ["B03"], amb.servicos).parada == "pausa"
    antigo = amb.raiz / "saida/pedidos/b02_B03_v1_base_redacao_t1.json"
    antes = antigo.read_bytes()
    assert C11_B01.encode() in antes
    _reprovar_o_c11_da_b01(amb)
    enviados = len(amb.api.enviados)
    assert base.rodar("b02", ["B03"], amb.servicos).desfechos["B03"].situacao == "aprovada"
    [enviado] = _redacoes(amb, enviados)
    assert C11_B01 not in enviado
    assert antigo.read_bytes() == antes
    # O banco registra só o que foi de fato oferecido: nenhum evento do trecho reprovado.
    eventos = elementos.Banco(amb.arquivos).eventos()
    assert not [e for e in eventos if e.exemplo == C11_B01 and e.rodada == "b02"]
    # Retomada: nada de novo.
    enviados, pedidos = len(amb.api.enviados), amb.pedidos()
    base.rodar("b02", ["B03"], amb.servicos)
    assert len(amb.api.enviados) == enviados and amb.pedidos() == pedidos


@pytest.mark.parametrize("segunda_boa", [True, False])
def test_segundo_pedido_igual_tambem_e_trocado(amb: Ambiente, segunda_boa: bool) -> None:
    amb.rodar(["B01"])
    amb.api.redacoes += [malformada(), *[_cair] * 4]
    assert base.rodar("b02", ["B03"], amb.servicos).parada == "pausa"  # o t2 não foi
    assert amb.pedidos("b02_B03_v1_base_redacao_t2.json")
    _reprovar_o_c11_da_b01(amb)
    enviados = len(amb.api.enviados)
    if not segunda_boa:
        amb.api.redacoes.append(malformada())
    desfecho = base.rodar("b02", ["B03"], amb.servicos).desfechos["B03"]
    [enviado] = _redacoes(amb, enviados)  # é a segunda tentativa: não há terceira
    assert C11_B01 not in enviado
    assert (desfecho.situacao, desfecho.causa) == (
        ("aprovada", None) if segunda_boa else ("descartada", "formato")
    )


def test_pedido_novo_continua_valendo_se_o_trecho_volta(amb: Ambiente) -> None:
    amb.rodar(["B01"])
    amb.api.redacoes += [_cair] * 4
    base.rodar("b02", ["B03"], amb.servicos)
    _reprovar_o_c11_da_b01(amb)
    amb.api.conferencias += [_cair] * 4
    assert base.rodar("b02", ["B03"], amb.servicos).parada == "pausa"  # já redigida
    revisao_trechos.salvar_decisao(amb.arquivos, RODADA, "B01", C11_B01, "aprovo", "", "")
    revisao_trechos.aplicar(RODADA, amb.servicos)
    assert elementos.Banco(amb.arquivos).historico(C11_B01).oferecido(2)
    enviados = len(amb.api.enviados)
    assert base.rodar("b02", ["B03"], amb.servicos).desfechos["B03"].situacao == "aprovada"
    assert _redacoes(amb, enviados) == []  # o primeiro pedido não volta a valer


# Brief 043 ----------------------------------------------------------------


# A22


def test_ordem_ao_modelo_so_nas_instrucoes(amb: Ambiente) -> None:
    amb.rodar(["B01", "B17"])
    amb.api.classificacoes.append(texto({**CLASSIFICACAO_PADRAO, "tipo": "pergunta_ao_conferente"}))
    _reprovar_o_c11_da_b01(amb)
    guardrails.decidir("K0001", "aprovar", "", amb.servicos)  # brief 059
    amb.api.conferencias.append(malformada())
    amb.rodar(["B02", "B11"])
    sugestao_elemento.validar("S0001", "recusar", "Não é elemento.", amb.servicos)
    sugestao_elemento.sugerir_rodada(RODADA, amb.servicos)
    pedidos = [amb.pedido(Path(c).stem) for c in amb.pedidos()]
    assert {p.tarefa for p in pedidos} >= {
        "base_redacao",
        "base_conferencia",
        "sugerir_elemento",
        "classificar_correcao",
    }
    for pedido in pedidos:
        for parte in pedido.partes:
            if parte.nome != "instrucoes":
                for frase in ("arque a usada", "não marcar", "não repita", "cada uma é um item"):
                    assert frase not in parte.texto, (pedido.nome, parte.nome)
            elif pedido.tarefa != "base_redacao":
                assert "arque a usada" not in parte.texto
    assert any("Perguntas do revisor" in (_parte(p, "estrutura") or "") for p in pedidos)
    redacao, conferencia_, sugerir = (
        (amb.raiz / "instrucoes" / f"{nome}.md").read_text("utf-8")
        for nome in ("base_redacao", "base_conferencia", "sugerir_elemento")
    )
    assert "marque a usada: <!-- elemento: CÓDIGO | variante: ID" in redacao
    assert "Não marque os elementos que valem para a peça inteira" in redacao
    assert "Cada pergunta do revisor é um item" in conferencia_
    assert "Não repita uma sugestão recusada" in sugerir


# A23


def test_versoes_vem_do_config(tmp_path: Path) -> None:
    amb = Ambiente(tmp_path, versoes=1)
    amb.api.conferencias.append(conferencia(reprovar={"coerencia": "x"}))
    amb.rodar(["B01"])
    assert amb.desfecho("B01").situacao == "descartada" and amb.desfecho("B01").versao == 1
    assert len(amb.pedidos("*_base_redacao_t1.json")) == 1


def test_sorteio_vem_do_config(tmp_path: Path) -> None:
    amb = Ambiente(tmp_path, lidos_no_sorteio=1, semente_do_sorteio=7)
    amb.rodar(["B01", "B02", "B03"])
    secao = (amb.pasta() / "relatorio.md").read_text("utf-8").split("## Leitura opcional", 1)[1]
    assert "semente 7" in secao
    sorteados = re.findall(r"^- (B\d{2})", secao, re.MULTILINE)
    assert sorteados == random.Random(7).sample(["B01", "B02", "B03"], 1)


# A27


def test_estimativa_da_cobertura_conta_todos_os_pedidos(amb: Ambiente) -> None:
    amb.rodar(["B01", "B17"])  # a de cobertura do B17 também pede sugestão de elemento
    previstos: list[int] = []

    def confirmar(chamadas: int, custo: int) -> bool:
        previstos.append(chamadas)
        assert custo > 0
        return True

    ruim = conferencia(reprovar={"coerencia": "x"})
    amb.api.redacoes += [malformada(), redacao_do_tipo(), malformada()]
    amb.api.conferencias += [malformada(), ruim, malformada()]
    amb.api.sugestoes += [malformada()]
    enviados = len(amb.api.enviados)
    base.cobrir_variantes(RODADA, amb.servicos, confirmar)
    assert 0 < len(amb.api.enviados) - enviados <= previstos[0]


# A33


def test_cobertura_diz_que_ha_variante_aprovada_depois(
    amb: Ambiente, capsys: pytest.CaptureFixture[str]
) -> None:
    amb.rodar(["B01"])
    argumentos = ["base", "--rodada", RODADA, "--cobrir-variantes"]
    assert principal.executar(argumentos, amb.servicos, lambda p: "s") == 0
    capsys.readouterr()
    assert principal.executar(argumentos, amb.servicos, lambda p: "s") == 0
    assert "rodada nova" not in capsys.readouterr().out
    variantes.pedir("C11", "", RODADA, "B01", C11_B01, amb.servicos)
    variantes.propor_pendentes(amb.servicos)
    variantes.validar("V0001", "aprovar", "", amb.servicos)
    enviados = len(amb.api.enviados)
    assert principal.executar(argumentos, amb.servicos, lambda p: "s") == 0
    saida = capsys.readouterr().out
    assert "aprovada depois" in saida and "rodada nova" in saida and "C11-um" in saida
    assert len(amb.api.enviados) == enviados


# A34


def test_relatorio_mostra_o_motivo_inteiro(amb: Ambiente) -> None:
    amb.rodar(["B01", "B02"])
    base.reprovar(RODADA, "B01", "Primeira linha.\nSegunda linha.\n- Terceira.", amb.servicos)
    amb.rodar(["B01"])
    relatorio = (amb.pasta() / "relatorio_2.md").read_text("utf-8")
    secao = relatorio.split("## Reprovadas pelo responsável", 1)[1].split("\n## ", 1)[0]
    assert "- B01: Primeira linha.\n  Segunda linha.\n  - Terceira." in secao
    assert "Exemplos retirados" not in secao


# A35


def test_trocas_de_variante_no_relatorio(amb: Ambiente) -> None:
    dados = resposta_redacao(variante="C04-especiais")
    dados["trocas_de_variante"] = [
        {
            "codigo": "C04",
            "pedida": "C04-gerais",
            "usada": "C04-especiais",
            "motivo": "O caso pede levantamento.",
        }
    ]
    amb.api.redacoes.append(texto(dados))
    amb.rodar(["B01"])
    relatorio = (amb.pasta() / "relatorio.md").read_text("utf-8")
    secao = relatorio.split("## Trocas de variante", 1)[1].split("\n## ", 1)[0]
    assert "- B01, C04: pedida C04-gerais, usada C04-especiais: O caso pede levantamento." in secao
