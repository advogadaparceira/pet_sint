"""O papel dos nomes de campo que já estão no banco (brief 060, seção 4)."""

from __future__ import annotations

import datetime
from collections.abc import Collection, Sequence

from campos.formatos import (
    DEPENDE,
    Desfecho,
    Equivalencia,
    ItemDoPedido,
    NomeDoModelo,
    RespostaDosNomes,
)
from campos.mapa import papel_vale
from fabrica.comum import cerca
from fabrica.comum.formatos import ParteDoPedido


def texto_do_pedido(itens: Sequence[ItemDoPedido]) -> str:
    nomes = "\n".join(f"{n} = {item.id}" for n, item in enumerate(itens, start=1))
    return f"Nomes de campo:\n{cerca.texto_da_parte(ParteDoPedido(nome='trecho', texto=nomes))}"


def conferir(
    itens: Sequence[ItemDoPedido],
    resposta: RespostaDosNomes,
    modelo: NomeDoModelo,
    momento: datetime.datetime,
) -> tuple[list[Equivalencia], dict[str, Desfecho]]:
    """As equivalências que servem e, de cada nome, o motivo quando não serve."""
    prontas: list[Equivalencia] = []
    desfechos: dict[str, Desfecho] = {}
    for n, item in enumerate(itens, start=1):
        ditas = [c for c in resposta.campos if c.numero == n]
        if len(ditas) != 1:
            motivo = "não veio na resposta" if not ditas else "veio mais de uma vez na resposta"
        elif not papel_vale(ditas[0].papel, ditas[0].ordem):
            motivo = f"papel que não serve: {ditas[0].papel}, ordem {ditas[0].ordem}"
        else:
            motivo = ""
            prontas.append(
                Equivalencia(
                    campo=item.id,
                    dado=ditas[0].dado,
                    papel=ditas[0].papel,
                    ordem=ditas[0].ordem,
                    modelo=modelo,
                    data=momento,
                )
            )
        desfechos[item.id] = Desfecho(motivo=motivo)
    return prontas, desfechos


def que_dependem(nomes: Collection[str], conhecidas: Collection[Equivalencia]) -> list[str]:
    dependem = {e.campo for e in conhecidas if e.papel == DEPENDE}
    return [n for n in nomes if n in dependem]
