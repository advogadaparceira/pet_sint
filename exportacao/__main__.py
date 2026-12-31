"""`python -m exportacao lista [--nova-versao]` (brief 050). Não usa a API, o modelo local nem a
internet."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Callable, Sequence
from pathlib import Path

from exportacao import lista
from exportacao.modelos import DADOS
from fabrica.__main__ import RAIZ, montar_servicos
from fabrica.comum.arquivos import Arquivos, ErroArquivo


def executar(
    argumentos: Sequence[str],
    arquivos: Arquivos,
    mostrar: Callable[[str], None],
    pasta_dos_dados: Path = DADOS,
) -> int:
    leitor = argparse.ArgumentParser(
        prog="python -m exportacao", description="O que sai do pet_sint para outro programa."
    )
    comandos = leitor.add_subparsers(dest="comando", required=True)
    da_lista = comandos.add_parser("lista", help="a lista de componentes, para o pandora_96")
    da_lista.add_argument(
        "--nova-versao", action="store_true", help="grava o conteúdo que mudou, com o número novo"
    )
    lidos = leitor.parse_args(argumentos)
    try:
        gravada = lista.gravar(arquivos, lidos.nova_versao, pasta_dos_dados)
    except (lista.ErroDaLista, ErroArquivo) as erro:
        mostrar(f"A lista não saiu: {erro}")
        return 1
    for linha in lista.resumo(gravada):
        mostrar(linha)
    mostrar(f"Arquivo: {arquivos.raiz / gravada.pasta / lista.ARQUIVO}")
    return 0


def main(argumentos: Sequence[str]) -> int:
    return executar(argumentos, montar_servicos(RAIZ).arquivos, lambda x: print(x, flush=True))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
