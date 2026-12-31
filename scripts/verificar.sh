#!/usr/bin/env bash
# O gate (AGENTS §6; ARQUITETURA §2.1): para na primeira falha.
# Brief 030: acha cada ferramenta como o verificar.sh do porteiro_local, nesta ordem:
#   1. .venv/bin/<ferramenta> do repositório;
#   2. a ferramenta no caminho de busca do terminal;
#   3. uv run <ferramenta>.
# Se não achar por nenhum caminho, para e diz para rodar `uv sync`.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

achar() {
    local ferramenta="$1"
    if [[ -x ".venv/bin/$ferramenta" ]]; then
        echo ".venv/bin/$ferramenta"
    elif command -v "$ferramenta" >/dev/null 2>&1; then
        command -v "$ferramenta"
    elif command -v uv >/dev/null 2>&1; then
        echo "uv run $ferramenta"
    else
        echo "verificar.sh: não achei '$ferramenta' em .venv/bin, no caminho de busca nem pelo uv." >&2
        echo "verificar.sh: rode \`uv sync\` na pasta do projeto e tente de novo." >&2
        return 1
    fi
}

RUFF=$(achar ruff)
MYPY=$(achar mypy)
PYTEST=$(achar pytest)

echo "== ruff check"
$RUFF check
echo "== ruff format --check"
$RUFF format --check
echo "== mypy fabrica revisao_lotes campos conserto exportacao"
$MYPY fabrica revisao_lotes campos conserto exportacao
echo "== pytest testes"
$PYTEST testes
