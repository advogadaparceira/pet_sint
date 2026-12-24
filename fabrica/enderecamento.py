"""O endereçamento fixo por tipo de peça (brief 043): `dados/base/enderecamentos.json`.

A fórmula vai nos pedidos de redação e de conferência da base, e o programa reprova o
endereçamento diferente dela (`base.py`). `trocar` é o comando `base
--trocar-enderecamento`: sem API, põe a fórmula nas petições já aprovadas de todas as
rodadas, numa versão nova, e tira do banco os exemplos de endereçamento fora dela. Nada
em `saida/` é reescrito; rodado de novo, só faz o que falta.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field

from fabrica import atualizacao, elementos, revisao_trechos
from fabrica.comum.arquivos import Arquivos
from fabrica.comum.formatos import Enderecamentos, EventoExemplo
from fabrica.estado import Servicos

__all__ = [
    "ARQUIVO",
    "Troca",
    "em_markdown",
    "formula_do_rito",
    "formula_do_tipo",
    "fora_da_formula",
    "ler",
    "trocar",
]

ARQUIVO = "dados/base/enderecamentos.json"
JUSTIFICATIVA = "endereçamento fixo do tipo de peça"


def ler(arquivos: Arquivos) -> Enderecamentos:
    return arquivos.ler_json(ARQUIVO, Enderecamentos)


def formula_do_tipo(tipo: str, enderecamentos: Enderecamentos) -> str:
    return next(formula for t, formula in enderecamentos.formulas.items() if t == tipo)


# Brief 046: o rito da ficha → o tipo de petição-modelo que tem a fórmula dele.
TIPO_DO_RITO = {
    "juizado_especial_civel": "peticao_inicial_jec",
    "procedimento_comum": "embargos_declaracao",
}


def formula_do_rito(rito: str, enderecamentos: Enderecamentos) -> str:
    """A fórmula das petições da fábrica: a dos embargos muda com o rito do processo."""
    return formula_do_tipo(TIPO_DO_RITO[rito], enderecamentos)


def em_markdown(tipo: str, enderecamentos: Enderecamentos) -> str:
    """A fórmula do tipo, para a parte `estrutura` dos pedidos."""
    formula = formula_do_tipo(tipo, enderecamentos)
    return f"# Fórmula fixa do endereçamento ({enderecamentos.codigo})\n\n{formula}\n"


def _igual(texto: str, formula: str) -> bool:
    """Só espaços repetidos não contam."""
    return elementos.normalizar(texto) == elementos.normalizar(formula)


def fora_da_formula(
    marcada: str,
    tipo: str,
    enderecamentos: Enderecamentos,
    valem: Mapping[int, revisao_trechos.Bloco] | None = None,
) -> list[str]:
    """O texto de cada parte de endereçamento diferente da fórmula do tipo. `valem`: parte
    → o bloco com o elemento que vale pelo banco."""
    formula = formula_do_tipo(tipo, enderecamentos)
    achados: list[str] = []
    for n, parte in enumerate(elementos.ler_marcadores(marcada), start=1):
        codigo = valem[n].codigo if valem and n in valem else parte.codigo
        if codigo == enderecamentos.codigo and not _igual(parte.texto, formula):
            achados.append(parte.texto)
    return achados


@dataclass
class Troca:
    peticoes: list[str] = field(default_factory=list)  # "b01/B01_r2"
    retirados: list[str] = field(default_factory=list)  # os exemplos que saíram do banco
    avisos: list[str] = field(default_factory=list)


def trocar(servicos: Servicos, avisar: Callable[[str], None] = lambda linha: None) -> Troca:
    arquivos = servicos.arquivos
    enderecamentos = ler(arquivos)
    troca = Troca()
    # O que uma interrupção deixou pela metade, deste comando ou da revisão.
    atualizacao.completar(servicos)
    troca.avisos += revisao_trechos.acertar_pastas(servicos)
    banco = elementos.Banco(arquivos)
    for rodada, ficha in atualizacao.peticoes(arquivos):
        formula = enderecamentos.formulas[ficha.tipo]
        _, lista = atualizacao.blocos_atuais(arquivos, rodada, ficha.id, banco)
        for bloco in lista:
            if bloco.codigo != enderecamentos.codigo or _igual(bloco.texto, formula):
                continue
            origem, avisos = atualizacao.aplicar_formula(
                rodada,
                ficha.id,
                bloco.trecho,
                formula,
                _no_banco(banco, enderecamentos, ficha.tipo),
                JUSTIFICATIVA,
                servicos,
            )
            troca.avisos += avisos
            troca.peticoes.append(f"{rodada}/{ficha.id}_r{origem.numero}")
            avisar(f"{rodada}, {ficha.id}: endereçamento trocado (versão r{origem.numero})")
    troca.retirados = _retirar(banco, enderecamentos, servicos)
    return troca


def _no_banco(banco: elementos.Banco, enderecamentos: Enderecamentos, tipo: str) -> str | None:
    """O exemplo do tipo que já traz a fórmula; o aprovado pelo responsável, primeiro."""
    historicos = banco.historicos()
    vazio = elementos.Historico(0, 0, 0, False)
    atribuidos = banco.atribuicoes()
    achados = [
        (not historicos.get(e.id, vazio).aprovado, e.id)
        for e in banco.exemplos()
        if e.tipo == tipo
        and atribuidos.get(e.id, e.codigo) == enderecamentos.codigo
        and _igual(e.texto, enderecamentos.formulas[tipo])
        and not historicos.get(e.id, vazio).retirado
    ]
    return min(achados)[1] if achados else None


def _retirar(
    banco: elementos.Banco, enderecamentos: Enderecamentos, servicos: Servicos
) -> list[str]:
    """Um evento `fora_da_formula` por exemplo de endereçamento diferente da fórmula do
    tipo dele, também o aprovado pelo responsável e o ainda em uso."""
    ja = {e.exemplo for e in banco.eventos() if e.evento == "fora_da_formula"}
    atribuidos = banco.atribuicoes()
    retirados: list[str] = []
    for e in banco.exemplos():
        formula = enderecamentos.formulas[e.tipo]
        do_endereco = atribuidos.get(e.id, e.codigo) == enderecamentos.codigo
        if e.id in ja or not do_endereco or _igual(e.texto, formula):
            continue
        banco.registrar(
            EventoExemplo(
                exemplo=e.id,
                evento="fora_da_formula",
                rodada=e.rodada,
                caso=e.caso,
                versao=e.versao_aprovada,
                motivo=f"fora da fórmula do endereçamento: {formula}",
                novo_exemplo=None,
                item=None,
                quando=servicos.relogio(),
            )
        )
        retirados.append(e.id)
    return retirados
