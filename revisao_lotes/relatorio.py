"""O relatório e as três listas, refeitos a cada onda recolhida."""

from __future__ import annotations

import csv
import datetime
import io
from collections import Counter
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass, field

from revisao_lotes.formatos import Gasto, PedidoDaOnda, Problema, RespostaDaConfirmacao

COLUNAS = (
    "id",
    "lote",
    "tipo",
    "item",
    "gravidade",
    "onde",
    "trecho",
    "problema",
    "correcao",
    "porque",
    "precisa_de_norma_nova",
)
ORDEM_DA_GRAVIDADE = {"grave": 0, "media": 1, "leve": 2}
NOME_DA_GRAVIDADE = {"grave": "graves", "media": "médios", "leve": "leves"}
TIPOS_NO_RELATORIO = 20
SEM_SEGUNDA_LEITURA = "sem segunda leitura"
ULTIMO_LOTE_ANTIGO = 19  # os lidos em 25/12/2026, com que os novos se comparam (brief 066)

Linha = dict[str, str]


@dataclass(frozen=True)
class Ficha:
    """Uma petição no relatório. Sem `pedido`, não foi lida, e `motivo` diz por quê."""

    id: str
    motivo: str = ""
    pedido: PedidoDaOnda | None = None
    problemas: list[Problema] = field(default_factory=list)
    achados: list[bool] = field(default_factory=list)  # o trecho existe na petição ou na ficha
    numeros: list[int] = field(default_factory=list)  # os que foram à confirmação
    respostas: list[RespostaDaConfirmacao] = field(default_factory=list)
    mudou: bool = False


@dataclass
class Listas:
    confirmados: list[Linha] = field(default_factory=list)
    na_fonte: list[Linha] = field(default_factory=list)
    sem_confirmacao: list[Linha] = field(default_factory=list)
    descartados: int = 0


@dataclass(frozen=True)
class DoLote:
    """Uma linha da tabela por lote; sem `lote`, é a soma dos antigos."""

    lote: str | None
    lidas: int
    com_problema: int  # petições, e não problemas
    graves: int
    gasto: int

    @property
    def parte(self) -> str:
        if not self.lidas:
            return "—"
        return f"{100 * self.com_problema / self.lidas:.1f}%".replace(".", ",")

    @property
    def na_tela(self) -> str:
        nome = f"Lote {self.lote}" if self.lote else f"Lotes 1 a {ULTIMO_LOTE_ANTIGO}, somados"
        return (
            f"{nome}: {self.lidas} lidas, {self.com_problema} com problema confirmado "
            f"({self.parte}), {self.graves} graves, {dolares(self.gasto)}"
        )


def dolares(milionesimos: int) -> str:
    centavos = round(milionesimos / 10_000)
    return f"US$ {centavos // 100},{centavos % 100:02d}"


def _linha(
    pedido: PedidoDaOnda, problema: Problema, resposta: RespostaDaConfirmacao | None
) -> Linha:
    gravidade: str = problema.gravidade
    correcao, porque = problema.correcao, ""
    if resposta:
        gravidade = resposta.gravidade or gravidade
        correcao, porque = resposta.correcao.strip() or correcao, resposta.porque
    return {
        "id": pedido.id,
        "lote": pedido.lote,
        "tipo": pedido.tipo,
        "item": problema.item,
        "gravidade": gravidade,
        "onde": problema.onde,
        "trecho": problema.trecho,
        "problema": problema.problema,
        "correcao": correcao,
        "porque": porque,
        "precisa_de_norma_nova": "sim" if problema.precisa_de_norma_nova else "nao",
    }


def separar(fichas: Sequence[Ficha]) -> Listas:
    listas = Listas()
    for ficha in fichas:
        if ficha.pedido is None:
            continue
        por_numero = {r.numero: r for r in ficha.respostas}
        respostas = {n: por_numero[i] for i, n in enumerate(ficha.numeros, 1) if i in por_numero}
        for posicao, problema in enumerate(ficha.problemas):
            resposta = respostas.get(posicao)
            linha = _linha(ficha.pedido, problema, resposta)
            if not ficha.achados[posicao]:
                listas.sem_confirmacao.append(linha | {"motivo": "trecho_nao_achado"})
            elif resposta and resposta.resultado == "nao_procede":
                listas.descartados += 1
            elif problema.base == "lembranca" or (
                resposta and resposta.resultado == "conferir_na_fonte"
            ):
                listas.na_fonte.append(linha)
            elif resposta:
                listas.confirmados.append(linha)
            else:
                motivo = "leve" if problema.gravidade == "leve" else SEM_SEGUNDA_LEITURA
                listas.sem_confirmacao.append(linha | {"motivo": motivo})
    for lista in (listas.confirmados, listas.na_fonte, listas.sem_confirmacao):
        lista.sort(key=lambda x: (ORDEM_DA_GRAVIDADE[x["gravidade"]], x["id"]))
    return listas


def por_lote(
    fichas: Sequence[Ficha], listas: Listas, gasto: Mapping[str, int], pedidos: Collection[str]
) -> list[DoLote]:
    """Cada lote lido ou pedido e, no fim, a soma dos antigos, se houver algum."""
    lidas = Counter(f.pedido.lote for f in fichas if f.pedido)
    com_problema = Counter(lote for lote, _ in {(x["lote"], x["id"]) for x in listas.confirmados})
    graves = Counter(x["lote"] for x in listas.confirmados if x["gravidade"] == "grave")
    linhas = [
        DoLote(lote, lidas[lote], com_problema[lote], graves[lote], gasto.get(lote, 0))
        for lote in sorted({*lidas, *gasto, *pedidos})
    ]
    antigos = [
        x for x in linhas if x.lote and x.lote.isdigit() and int(x.lote) <= ULTIMO_LOTE_ANTIGO
    ]
    if antigos:
        linhas.append(
            DoLote(
                None,
                sum(x.lidas for x in antigos),
                sum(x.com_problema for x in antigos),
                sum(x.graves for x in antigos),
                sum(x.gasto for x in antigos),
            )
        )
    return linhas


def _csv(linhas: Sequence[Linha], colunas: Sequence[str]) -> str:
    saida = io.StringIO()
    escritor = csv.DictWriter(saida, colunas, delimiter=";", lineterminator="\n")
    escritor.writeheader()
    escritor.writerows(linhas)
    return saida.getvalue()


def _tabela(titulos: Sequence[str], linhas: Sequence[Sequence[object]]) -> list[str]:
    if not linhas:
        return ["Nenhum.", ""]
    return [
        f"| {' | '.join(titulos)} |",
        f"|{'---|' * len(titulos)}",
        *(f"| {' | '.join(str(c) for c in linha)} |" for linha in linhas),
        "",
    ]


def _anexo(fichas: Sequence[Ficha], listas: Listas) -> list[str]:
    confirmados = Counter(linha["id"] for linha in listas.confirmados)
    linhas: list[tuple[object, ...]] = []
    for ficha in sorted(fichas, key=lambda f: f.id):
        if ficha.pedido is None:
            continue
        versao = "versão antiga: a petição mudou depois" if ficha.mudou else "atual"
        linhas.append((ficha.id, confirmados[ficha.id], ficha.pedido.sha256, versao))
    return _tabela(("Petição", "Problemas confirmados", "SHA-256 do texto lido", "Versão"), linhas)


def montar(
    fichas: Sequence[Ficha],
    listas: Listas,
    lotes: Sequence[DoLote],
    pedidos: Collection[str],
    conferidas: int,
    nao_lidas: Sequence[tuple[str, str]],
    gastos: Sequence[Gasto],
    limite: int,
    reservado: int,
    avisos: Sequence[str],
    abertas: int,
    agora: datetime.datetime,
) -> str:
    lidas = [f for f in fichas if f.pedido]
    por_gravidade = Counter(linha["gravidade"] for linha in listas.confirmados)
    graves = Counter(x["tipo"] for x in listas.confirmados if x["gravidade"] == "grave")
    repetidos = Counter(x["item"] for x in listas.confirmados)
    por_leitura = Counter[int]()
    for gasto in gastos:
        por_leitura[gasto.leitura] += gasto.custo_milionesimos
    faltam = [(f.id, f.motivo) for f in fichas if not f.pedido] + list(nao_lidas)
    partes = [
        "# Revisão das petições dos lotes pela API",
        "",
        f"Atualizado em {agora.astimezone().strftime('%d/%m/%Y, às %H:%M')}. "
        "A revisão só aponta problemas: nenhuma petição foi mudada.",
        "",
        *(f"- {aviso}" for aviso in avisos),
        *([f"- Há {abertas} onda(s) na API ainda sem resposta."] if abertas else []),
        "",
        "## Resumo",
        "",
        *_tabela(
            ("O quê", "Quantos"),
            [
                ("Petições conferidas no índice, nos lotes deste relatório", conferidas),
                ("Lidas na primeira leitura", len(lidas)),
                ("Lidas, sem nenhum problema apontado", sum(not f.problemas for f in lidas)),
                *(
                    (f"Problemas confirmados, {nome}", por_gravidade[gravidade])
                    for gravidade, nome in NOME_DA_GRAVIDADE.items()
                ),
                ("Problemas a conferir na fonte oficial", len(listas.na_fonte)),
                ("Problemas sem confirmação", len(listas.sem_confirmacao)),
                ("Problemas descartados na segunda leitura", listas.descartados),
                ("Não lidas", len(faltam)),
            ],
        ),
        "## Por lote",
        "",
        *_tabela(
            (
                "Lote",
                "Lidas",
                "Com problema confirmado",
                "Parte das lidas",
                "Problemas graves",
                "Gasto",
            ),
            [
                (
                    x.lote or f"1 a {ULTIMO_LOTE_ANTIGO}, somados",
                    x.lidas,
                    x.com_problema,
                    x.parte,
                    x.graves,
                    dolares(x.gasto),
                )
                for x in lotes
            ],
        ),
        "## Gasto",
        "",
        *_tabela(
            ("Leitura", "Gasto"),
            [
                ("Primeira leitura", dolares(por_leitura[1])),
                ("Confirmação", dolares(por_leitura[2])),
                ("Total", dolares(por_leitura.total())),
                (
                    f"Lotes pedidos ({', '.join(sorted(pedidos))})",
                    f"{dolares(sum(x.gasto for x in lotes if x.lote in pedidos))} "
                    f"de {dolares(limite)}",
                ),
            ],
        ),
    ]
    if reservado:
        partes += [
            f"Um pedido do teste do formato ficou sem resposta e pode ter sido cobrado: até "
            f"{dolares(reservado)}, fora da soma acima e contado no limite do lote dele.",
            "",
        ]
    partes += [
        f"## Os {TIPOS_NO_RELATORIO} tipos com mais problemas graves",
        "",
        *_tabela(("Tipo", "Graves confirmados"), graves.most_common(TIPOS_NO_RELATORIO)),
        "## Os erros que mais se repetem",
        "",
        *_tabela(("Item", "Confirmados"), repetidos.most_common()),
        "## O que não foi lido",
        "",
        *_tabela(("Petição", "Motivo"), sorted(faltam)),
        "## Petições lidas e a versão do texto",
        "",
        *_anexo(fichas, listas),
    ]
    return "\n".join(partes).rstrip("\n") + "\n"


def escrever(
    gravar: Callable[[str, str], None],
    *,
    fichas: Sequence[Ficha],
    pedidos: Collection[str],
    conferidas: int,
    nao_lidas: Sequence[tuple[str, str]],
    gastos: Sequence[Gasto],
    gasto_por_lote: Mapping[str, int],
    limite: int,
    reservado: int,
    avisos: Sequence[str],
    abertas: int,
    agora: datetime.datetime,
) -> list[DoLote]:
    """Grava o relatório e as listas e devolve a tabela por lote."""
    listas = separar(fichas)
    lotes = por_lote(fichas, listas, gasto_por_lote, pedidos)
    gravar("problemas_confirmados.csv", _csv(listas.confirmados, COLUNAS))
    gravar("conferir_na_fonte.csv", _csv(listas.na_fonte, COLUNAS))
    gravar("sem_confirmacao.csv", _csv(listas.sem_confirmacao, (*COLUNAS, "motivo")))
    texto = montar(
        fichas,
        listas,
        lotes,
        pedidos,
        conferidas,
        nao_lidas,
        gastos,
        limite,
        reservado,
        avisos,
        abertas,
        agora,
    )
    gravar("relatorio.md", texto)
    return lotes
