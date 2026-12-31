"""O `relatorio.md`, o arquivo do teste e o `esperam_norma.csv` (brief 062, seções 5 e 6)."""

from __future__ import annotations

import csv
import datetime
import io
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from campos.api import dolares
from conserto.aplicar import Cadeia
from conserto.formatos import Gasto, Problema, Resultado
from conserto.montar import Caso

TAREFAS = {"escrever": "Consertar", "conferir": "Conferir o conserto"}
ESTADOS = {
    "consertado": "consertado",
    "ja_resolvido": "já não existia no texto",
    "nao_procede": "não procede",
    "precisa_de_norma": "espera norma",
    "recusado": "não consertado",
}
CABECALHO = ("peticao", "problema", "trecho", "correcao_proposta", "norma_que_falta")


@dataclass(frozen=True)
class Decidido:
    """O último estado de um problema."""

    problema: Problema
    resultado: Resultado

    @property
    def estado(self) -> str:
        return self.resultado.problemas[self.problema.chave]

    @property
    def porque(self) -> str:
        return self.resultado.porques[self.problema.chave]


@dataclass(frozen=True)
class Situacao:
    peticoes: int  # com problema confirmado, sem os alarmes falsos
    problemas: int
    decididos: Sequence[Decidido]
    gastos: Sequence[Gasto]
    limite: float

    def dos(self, *estados: str) -> list[Decidido]:
        return [d for d in self.decididos if d.estado in estados]

    @staticmethod
    def _conta(decididos: Sequence[Decidido]) -> str:
        return f"{len(decididos)}, em {len({d.problema.peticao for d in decididos})} petições"

    def linhas(self) -> list[str]:
        faltam = self.problemas - len(self.decididos)
        return [
            f"Problemas confirmados: {self.problemas}, em {self.peticoes} petições.",
            f"Consertados: {self._conta(self.dos('consertado'))}.",
            f"Sem mudança, porque não existem ou já estavam resolvidos: "
            f"{self._conta(self.dos('ja_resolvido', 'nao_procede'))}.",
            f"Não consertados: {self._conta(self.dos('recusado'))}.",
            f"Esperam norma: {self._conta(self.dos('precisa_de_norma'))}.",
            f"Ainda não vistos: {faltam}.",
            f"Gasto até agora: {dolares(sum(g.custo_milionesimos for g in self.gastos))}, do "
            f"limite de {dolares(self.limite)}.",
        ]


def _celula(texto: str) -> str:
    return texto.replace("|", "\\|").replace("\n", "<br>")


def _linha(celulas: Sequence[str]) -> str:
    return "| " + " | ".join(_celula(c) for c in celulas) + " |"


def _tabela(cabecalho: Sequence[str], linhas: Sequence[Sequence[str]]) -> list[str]:
    if not linhas:
        return ["Nenhum.", ""]
    return [_linha(cabecalho), "|" + "---|" * len(cabecalho), *map(_linha, linhas), ""]


def _em(agora: datetime.datetime) -> str:
    return f"Em {agora.astimezone().strftime('%d/%m/%Y, %H:%M')}."


def _custos(gastos: Sequence[Gasto]) -> list[str]:
    linhas = []
    for tarefa, titulo in TAREFAS.items():
        for modelo in sorted({g.modelo for g in gastos if g.tarefa == tarefa}):
            dele = [g for g in gastos if (g.tarefa, g.modelo) == (tarefa, modelo)]
            custo = dolares(sum(g.custo_milionesimos for g in dele))
            linhas.append((titulo, modelo, str(len(dele)), custo))
    return _tabela(("O quê", "Modelo", "Pedidos", "Custo"), linhas)


def relatorio(s: Situacao, avisos: Sequence[str], agora: datetime.datetime) -> str:
    def lista(titulo: str, porque: str, *estados: str) -> list[str]:
        linhas = [
            (d.problema.peticao, d.problema.problema, ESTADOS[d.estado], d.porque)
            for d in sorted(s.dos(*estados), key=lambda d: d.problema.peticao)
        ]
        colunas = ("Petição", "Problema", "Situação", "Por quê")
        return [f"## {titulo}", "", porque, "", *_tabela(colunas, linhas)]

    partes = [
        "# Conserto dos erros confirmados nos lotes",
        "",
        _em(agora),
        "",
        *(f"- {linha}" for linha in [*s.linhas(), *avisos]),
        "",
        "## Custo",
        "",
        *_custos(s.gastos),
        *lista(
            "Não consertados",
            "A resposta voltou e de novo não passou: nada foi aplicado na petição.",
            "recusado",
        ),
        *lista(
            "Esperam norma",
            "Vão de novo quando a norma entrar em `normas_conferidas.csv`.",
            "precisa_de_norma",
        ),
        *lista("Sem mudança", "A outra IA conferiu e concordou.", "ja_resolvido", "nao_procede"),
        *lista(
            "Consertados",
            "O antes e o depois estão na página, em “Banco inteiro”, com “Desfazer nesta”.",
            "consertado",
        ),
    ]
    return "\n".join(partes).rstrip() + "\n"


def esperam_norma(s: Situacao) -> str:
    saida = io.StringIO()
    escritor = csv.writer(saida, delimiter=";", lineterminator="\n")
    escritor.writerow(CABECALHO)
    for d in sorted(s.dos("precisa_de_norma"), key=lambda d: d.problema.peticao):
        x = d.problema
        falta = d.resultado.normas_que_faltam.get(x.chave, "")
        escritor.writerow((x.peticao, x.problema, x.trecho, x.correcao, falta))
    return "\ufeff" + saida.getvalue()


# --- o teste ----------------------------------------------------------------------------------


@dataclass(frozen=True)
class DoTeste:
    caso: Caso
    escolha: str  # por que esta petição está no teste
    cadeia: Cadeia


FIM = {
    "pronta": "aceita pelas duas conferências; o comando `graves` a aplica sem pagar de novo",
    "espera": "espera norma",
    "recusada": "recusada; nada será aplicado",
    "escrever": "não terminou",
    "conferir": "não terminou",
}


def _citado(texto: str) -> list[str]:
    return [f"> {linha}".rstrip() for linha in (texto or "(nada)").split("\n")]


def _uma(d: DoTeste) -> list[str]:
    p, c = d.caso.peticao, d.cadeia
    partes = [
        f"## {p.id}: {p.tipo}",
        "",
        f"No teste porque {d.escolha}. Resultado: {FIM[c.proximo]}.",
        "",
    ]
    ditos = {x.numero: x for x in c.resposta.problemas} if c.resposta else {}
    vistos = {x.numero: x for x in c.conferencia.problemas} if c.conferencia else {}
    for n, x in enumerate(d.caso.problemas, 1):
        partes += [
            f"### Problema {n} ({'grave, ' if x.grave else ''}{x.item.replace('_', ' ')})",
            "",
            x.problema,
            "",
        ]
        if n in ditos:
            partes += [f"- Quem consertou: {ESTADOS[ditos[n].resposta]}. {ditos[n].porque}"]
        if n in vistos:
            dito = "resolvido" if vistos[n].resolvido else "não resolvido"
            partes += [f"- Quem conferiu: {dito}. {vistos[n].porque}"]
        partes.append("")
    for n, m in enumerate(c.proposta.mudancas if c.proposta else [], 1):
        quais = ", ".join(map(str, m.problemas))
        partes += [f"### Troca {n} ({m.onde}; problemas {quais})", "", "Antes:", ""]
        partes += [*_citado(m.sai), "", "Depois:", "", *_citado(m.entra), ""]
    if c.conferencia is not None:
        for nome, fecho in (("Contas", c.conferencia.contas), ("Datas", c.conferencia.datas)):
            partes.append(f"- {nome}: {'fecham' if fecho.fecham else 'não fecham'}. {fecho.porque}")
        partes += [f"- Defeito novo: {x.porque}" for x in c.conferencia.defeitos_novos]
        partes.append("")
    voltas = [(TAREFAS[x.tarefa], m) for x in c.passagens for m in x.motivos]
    if voltas:
        partes += ["Por que voltou:", "", *(f"- {quem}: {m}" for quem, m in voltas), ""]
    return partes


def teste(feitas: Sequence[DoTeste], custos: Mapping[str, int], agora: datetime.datetime) -> str:
    prontas = sum(d.cadeia.proximo == "pronta" for d in feitas)
    partes = [
        "# Teste do conserto",
        "",
        f"{_em(agora)} Nada foi aplicado no banco.",
        "",
        f"- Petições: {len(feitas)}. Aceitas: {prontas}.",
        f"- Custo destas petições: {dolares(sum(custos.values()))}.",
        "",
    ]
    for d in feitas:
        partes += _uma(d)
    return "\n".join(partes).rstrip() + "\n"
