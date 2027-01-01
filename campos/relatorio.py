"""O `relatorio.md` e o arquivo da amostra, lado a lado (brief 060, seções 6 e 7)."""

from __future__ import annotations

import datetime
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from itertools import zip_longest

from campos.api import dolares
from campos.formatos import MODELOS, Gasto, Mapa, NomeDoModelo
from campos.mapa import Peticao, texto_com_campos

TAREFAS = {
    "amostra": "Amostra",
    "mapas": "Mapas e resumos",
    "equivalencias": "Papel dos nomes de campo",
}


@dataclass(frozen=True)
class Situacao:
    """O que está feito e o que falta."""

    total: int
    mapas: Sequence[Mapa]  # os da versão atual de cada petição
    pendentes: Mapping[str, str]  # petição → por quê
    nomes: int
    nomes_com_papel: int
    nomes_por_modelo: Sequence[NomeDoModelo]  # de cada nome com papel, quem o deu
    nomes_pendentes: Mapping[str, str]
    gastos: Sequence[Gasto]
    limite: float

    @property
    def faltam(self) -> int:
        return self.total - len(self.mapas)

    def linhas(self) -> list[str]:
        gasto = dolares(sum(g.custo_milionesimos for g in self.gastos))
        do_modelo = []
        for modelo in MODELOS:
            pagos = [g for g in self.gastos if g.modelo == modelo and g.tarefa != "amostra"]
            resolvidas = sum(m.modelo == modelo for m in self.mapas)
            nomes = sum(m == modelo for m in self.nomes_por_modelo)
            if pagos or resolvidas or nomes:
                custo = dolares(sum(g.custo_milionesimos for g in pagos))
                do_modelo.append(
                    f"Pelo {modelo}: {resolvidas} petições e {nomes} nomes de campo resolvidos, "
                    f"por {custo}, sem contar a amostra."
                )
        return [
            f"Petições com mapa: {len(self.mapas)} de {self.total}; faltam {self.faltam}, "
            f"das quais {len(self.pendentes)} pendentes.",
            f"Nomes de campo com papel: {self.nomes_com_papel} de {self.nomes}; "
            f"{len(self.nomes_pendentes)} pendentes.",
            *do_modelo,
            f"Gasto até agora: {gasto}, do limite de {dolares(self.limite)}.",
        ]


def _celula(texto: str) -> str:
    return texto.replace("|", "\\|").replace("\n", "<br>")


def _linha(*celulas: str) -> str:
    return "| " + " | ".join(_celula(c) for c in celulas) + " |"


def _tabela(cabecalho: Sequence[str], linhas: Sequence[Sequence[str]]) -> list[str]:
    return [_linha(*cabecalho), "|" + "---|" * len(cabecalho), *(_linha(*x) for x in linhas), ""]


def relatorio(situacao: Situacao, avisos: Sequence[str], agora: datetime.datetime) -> str:
    s = situacao
    custos = []
    for tarefa, titulo in TAREFAS.items():
        for modelo in MODELOS:
            da_vez = [g for g in s.gastos if (g.tarefa, g.modelo) == (tarefa, modelo)]
            if da_vez:
                custo = dolares(sum(g.custo_milionesimos for g in da_vez))
                custos.append((titulo, modelo, str(len(da_vez)), custo))
    pendentes = [*s.pendentes.items(), *s.nomes_pendentes.items()]
    contas = [
        (m.id, c.campo, c.conta, c.porque)
        for m in sorted(s.mapas, key=lambda m: m.id)
        for c in m.contas_fora
    ]
    partes = [
        "# Campos com nome e resumo para busca",
        "",
        f"Em {agora.astimezone().strftime('%d/%m/%Y, %H:%M')}.",
        "",
        *(f"- {linha}" for linha in [*s.linhas(), *avisos]),
        "",
        "## Custo",
        "",
        *(_tabela(("O quê", "Modelo", "Pedidos", "Custo"), custos) if custos else ["Nada.", ""]),
        "## Pendentes",
        "",
        "A resposta voltou duas vezes sem passar na conferência.",
        "",
        *(_tabela(("Petição ou nome", "Por quê"), pendentes) if pendentes else ["Nenhum.", ""]),
        "## Contas que não fecham",
        "",
        "O campo ficou, e a conta saiu. Pode ser engano da IA ou erro da petição.",
        "",
        *(_tabela(("Petição", "Campo", "Conta", "Por quê"), contas) if contas else ["Nenhuma."]),
    ]
    return "\n".join(partes).rstrip() + "\n"


# --- a amostra --------------------------------------------------------------------------------


@dataclass(frozen=True)
class DaAmostra:
    """O que um modelo fez com uma petição da amostra."""

    mapa: Mapa | None
    voltas: int  # respostas que não passaram
    motivo: str = ""


def _dito(x: DaAmostra, numero: int) -> str:
    if x.mapa is None:
        return ""
    for c in x.mapa.campos:
        if any(o.numero == numero for o in c.ocorrencias):
            return c.nome
    return next((f"fica ({f.motivo})" for f in x.mapa.ficam if f.numero == numero), "")


def _resumos(x: DaAmostra) -> dict[str, str]:
    if x.mapa is None:
        return {}
    r = x.mapa.resumo
    return {
        "problema": r.problema,
        "resumo": r.resumo,
        "momento": r.momento,
        "provas": "; ".join(r.provas),
    }


def _contas(x: DaAmostra) -> str:
    if x.mapa is None:
        return ""
    feitas = [f"{c.nome} = {c.conta}" for c in x.mapa.campos if c.conta]
    fora = [f"não fecha: {c.campo} = {c.conta} ({c.porque})" for c in x.mapa.contas_fora]
    return "\n".join([*feitas, *fora])


def _texto(p: Peticao, x: DaAmostra) -> list[str]:
    if x.mapa is None:
        return [f"(sem mapa: {x.motivo})"]
    return [linha for linha in texto_com_campos(p.texto, x.mapa).split("\n") if linha.strip()]


def amostra(
    peticoes: Sequence[Peticao],
    numeros: Mapping[str, Sequence[str]],
    feitos: Mapping[tuple[NomeDoModelo, str], DaAmostra],
    modelos: Sequence[NomeDoModelo],
    custos: Mapping[NomeDoModelo, int],
    agora: datetime.datetime,
) -> str:
    """`numeros`: petição → os números dela, como estão no texto."""

    def quadro(modelo: NomeDoModelo) -> list[str]:
        da_vez = [feitos[(modelo, p.id)] for p in peticoes]
        com_mapa = [x for x in da_vez if x.mapa is not None]
        return [
            str(sum(x.voltas == 0 for x in com_mapa)),
            str(sum(x.voltas > 0 for x in com_mapa)),
            str(len(da_vez) - len(com_mapa)),
            str(sum(len(x.mapa.contas_fora) for x in com_mapa if x.mapa)),
            dolares(custos[modelo]),
        ]

    titulos = (
        "Aprovadas de primeira",
        "Com reenvio",
        "Pendentes",
        "Contas que não fecham",
        "Custo",
    )
    quadros = [quadro(m) for m in modelos]
    partes = [
        "# Amostra dos campos com nome",
        "",
        f"{len(peticoes)} petições, em {agora.astimezone().strftime('%d/%m/%Y, %H:%M')}.",
        "",
        *_tabela(("", *modelos), [(t, *(q[n] for q in quadros)) for n, t in enumerate(titulos)]),
    ]
    for p in peticoes:
        lado = [feitos[(m, p.id)] for m in modelos]
        numerados = list(enumerate(numeros[p.id], start=1))
        resumos = [_resumos(x) for x in lado]
        partes += [
            f"## {p.id}",
            "",
            "### Texto para o agente",
            "",
            *_tabela(modelos, list(zip_longest(*(_texto(p, x) for x in lado), fillvalue=""))),
            "### Campos",
            "",
            *_tabela(
                ("Nº", "No texto", *modelos),
                [(str(n), dado, *(_dito(x, n) for x in lado)) for n, dado in numerados],
            ),
            *_tabela(("", *modelos), [("Contas", *(_contas(x) for x in lado))]),
            "### Resumo",
            "",
            *_tabela(
                ("", *modelos),
                [
                    (nome, *(r.get(nome, "") for r in resumos))
                    for nome in ("problema", "resumo", "momento", "provas")
                ],
            ),
        ]
    return "\n".join(partes).rstrip() + "\n"
