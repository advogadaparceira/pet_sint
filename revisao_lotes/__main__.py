"""`python -m revisao_lotes`: lê os lotes pedidos e continua de onde parou."""

from __future__ import annotations

import argparse
import datetime
import os
import re
import sys
import time
from collections.abc import Sequence
from pathlib import Path

from revisao_lotes.api import Api, montar_cliente
from revisao_lotes.formatos import ler_config
from revisao_lotes.leitura import INDICE, lotes_do_indice
from revisao_lotes.ondas import Programa

VARIAVEL_DA_CHAVE = "ANTHROPIC_API_KEY"


def _agora() -> datetime.datetime:
    return datetime.datetime.now(datetime.UTC)


_dormir = time.sleep


def _mostrar(texto: str) -> None:
    print(texto, flush=True)


def _lote(texto: str) -> str:
    achado = re.fullmatch(r"(?:lote_)?(\d+)", texto)
    if achado is None:
        raise argparse.ArgumentTypeError(f"{texto} não é um lote. Exemplo: --lote 20")
    return achado[1].zfill(2)


def _dolares(texto: str) -> int:
    if not re.fullmatch(r"[1-9]\d*", texto):
        raise argparse.ArgumentTypeError(f"{texto} não serve. Use dólares inteiros: --limite 10")
    return int(texto)


def main(argumentos: Sequence[str]) -> int:
    config = ler_config()
    analisador = argparse.ArgumentParser(
        prog="python -m revisao_lotes",
        description="Revisa pela API as petições dos lotes pedidos. Só aponta problemas.",
    )
    analisador.add_argument(
        "--lote", action="append", type=_lote, help="lote a ler, como 20; pode ser repetido"
    )
    analisador.add_argument(
        "--limite",
        type=_dolares,
        help="limite de gasto dos lotes pedidos, em dólares inteiros "
        f"(sem ele, {config.limite_por_lote_dolares} por lote)",
    )
    analisador.add_argument("--pasta", default=config.pasta_dos_lotes, help="pasta dos lotes")
    opcoes = analisador.parse_args(argumentos)
    if not opcoes.lote:
        _mostrar(analisador.format_help())
        _mostrar("Falta dizer o lote. Exemplo: --lote 20. Nada foi enviado.")
        return 2
    lotes = sorted(set(opcoes.lote))
    pasta = Path(opcoes.pasta).expanduser()
    if not (pasta / INDICE).is_file():
        _mostrar(f"Não achei {INDICE} em {pasta}. Nada foi enviado.")
        return 2
    if fora := sorted(set(lotes) - lotes_do_indice(pasta)):
        _mostrar(f"Não está no {INDICE}: lote {', '.join(fora)}. Nada foi enviado.")
        return 2
    chave = os.environ.get(VARIAVEL_DA_CHAVE)
    if not chave:
        _mostrar(f"Falta a chave da API na variável {VARIAVEL_DA_CHAVE}. Nada foi enviado.")
        return 2
    return Programa(
        pasta=pasta,
        lotes=lotes,
        limite_dolares=opcoes.limite or config.limite_por_lote_dolares * len(lotes),
        config=config,
        api=Api(montar_cliente(chave), config),
        relogio=_agora,
        dormir=_dormir,
        mostrar=_mostrar,
    ).rodar()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
