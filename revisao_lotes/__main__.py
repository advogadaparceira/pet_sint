"""`python -m revisao_lotes`: um comando só, que continua de onde parou."""

from __future__ import annotations

import argparse
import datetime
import os
import sys
import time
from collections.abc import Sequence
from pathlib import Path

from revisao_lotes.api import Api, montar_cliente
from revisao_lotes.formatos import ler_config
from revisao_lotes.leitura import INDICE
from revisao_lotes.ondas import Programa

VARIAVEL_DA_CHAVE = "ANTHROPIC_API_KEY"


def _agora() -> datetime.datetime:
    return datetime.datetime.now(datetime.UTC)


_dormir = time.sleep


def _mostrar(texto: str) -> None:
    print(texto, flush=True)


def main(argumentos: Sequence[str]) -> int:
    config = ler_config()
    analisador = argparse.ArgumentParser(
        prog="python -m revisao_lotes",
        description="Revisa as petições dos lotes pela API. Só aponta problemas.",
    )
    analisador.add_argument("--pasta", default=config.pasta_dos_lotes, help="pasta dos lotes")
    pasta = Path(analisador.parse_args(argumentos).pasta).expanduser()
    if not (pasta / INDICE).is_file():
        _mostrar(f"Não achei {INDICE} em {pasta}. Nada foi enviado.")
        return 2
    chave = os.environ.get(VARIAVEL_DA_CHAVE)
    if not chave:
        _mostrar(f"Falta a chave da API na variável {VARIAVEL_DA_CHAVE}. Nada foi enviado.")
        return 2
    return Programa(
        pasta=pasta,
        config=config,
        api=Api(montar_cliente(chave), config),
        relogio=_agora,
        dormir=_dormir,
        mostrar=_mostrar,
    ).rodar()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
