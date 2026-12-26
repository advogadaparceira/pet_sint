#!/usr/bin/env python3
"""Compara a LLM local com a API na leitura dos trechos (brief 057, seção 6).

Quem roda é só o responsável:

    uv run python scripts/comparar_triagem_local.py --correcao K0001

Lê as decisões que a API já deixou em `saida/acervo/triagens.jsonl` para uma correção, faz à
LLM local as mesmas perguntas da propagação e grava a comparação em `saida/medicoes/`. Não
muda nenhuma petição e não chama a API. O que a LLM local já respondeu não é pedido de novo.
"""

from __future__ import annotations

import argparse
import dataclasses
import re
import sys
import time
from collections.abc import Callable, Sequence
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from fabrica import acervo, elementos, propagacao, revisao_trechos  # noqa: E402
from fabrica.comum.formatos import ComparacaoLocal, ItemComparado, Triagem  # noqa: E402
from fabrica.estado import Servicos  # noqa: E402

SEM_DECISOES = (
    "A API ainda não decidiu nenhum trecho desta correção sem a LLM local ter lido antes. "
    "Não há o que comparar."
)
NENHUMA = "A API ainda não decidiu nenhum trecho de nenhuma correção. Não há o que comparar."
PARADAS = {
    "local_ocupada": "A LLM local está ocupada com outro projeto.",
    "local_falhou": "A LLM local não respondeu.",
}
DE_NOVO = "Rode de novo mais tarde: o que ela já respondeu não é pedido de novo."
COMBINAM = {("muda", "muda"), ("mantem", "mantem"), ("precisa_da_peticao", "dificil")}


def decisoes_da_api(servicos: Servicos) -> dict[str, dict[str, Triagem]]:
    """Correção → texto (a impressão dele) → a decisão da API."""
    lidas: dict[str, dict[str, Triagem]] = {}
    for x in servicos.arquivos.ler_linhas(propagacao.TRIAGENS, Triagem):
        if x.quem == "api" and x.resposta in ("muda", "mantem", "precisa_da_peticao"):
            lidas.setdefault(x.causa, {})[x.grupo] = x
    return lidas


def _ja_lidos_pela_local(servicos: Servicos, causa: str) -> set[str]:
    """Só chega à API pelo botão o que a LLM local já separou: não mede nada."""
    triagens = servicos.arquivos.ler_linhas(propagacao.TRIAGENS, Triagem)
    return {x.grupo for x in triagens if x.causa == causa and x.quem == "local"}


def textos(servicos: Servicos) -> dict[str, acervo.Trecho]:
    """Impressão → o trecho, no texto de agora e no das versões antigas."""
    banco = acervo.ler(servicos)
    historico = propagacao.Historico(servicos.arquivos)
    lidos: dict[str, acervo.Trecho] = {}

    def por(t: acervo.Trecho) -> None:
        lidos.setdefault(propagacao._chave(t), t)

    for p in banco.peticoes.values():
        for t in p.trechos:
            por(t)
            for feita in historico.feitas.get((p.id, t.parte), []):
                por(dataclasses.replace(t, texto=feita.antigo))
                por(dataclasses.replace(t, texto=feita.novo))
    for e in elementos.Banco(servicos.arquivos).exemplos():
        por(acervo.Trecho(0, e.codigo, e.variante, e.texto))
    return lidos


def comparar(
    causa_id: str, servicos: Servicos, avisar: Callable[[str], None] = lambda linha: None
) -> ComparacaoLocal | None:
    """None se não há o que comparar. Só lê petições e só grava pedidos e respostas."""
    causa = next((c for c in propagacao.causas(servicos) if causa_id in c.ids), None)
    if causa is None:
        raise revisao_trechos.ErroRevisao(f"não há correção {causa_id}")
    todas = {g: x for i in causa.ids for g, x in decisoes_da_api(servicos).get(i, {}).items()}
    ja = {g for i in causa.ids for g in _ja_lidos_pela_local(servicos, i)}
    decididas = {g: x for g, x in todas.items() if g not in ja}
    if not decididas:
        return None
    achados = textos(servicos)
    com_texto = [(x, achados[g]) for g, x in decididas.items() if g in achados]
    itens: dict[str, ItemComparado] = {}
    local = propagacao.LLMLocal(servicos)

    def ler() -> None:
        for x, t in com_texto:
            if x.grupo in itens:
                continue
            inicio = time.monotonic()
            resposta, porque = propagacao.perguntar(local, causa, t, x.contextos, servicos.arquivos)
            itens[x.grupo] = ItemComparado.model_validate(
                {
                    "grupo": x.grupo,
                    "texto": t.texto,
                    "api": x.resposta,
                    "local": resposta,
                    "porque": porque,
                    "segundos": round(time.monotonic() - inicio, 1),
                }
            )
            avisar(f"{len(itens)} de {len(com_texto)} trechos")

    if com_texto:
        local.com_a_vez(ler, lambda: None)
    mudados = [i for i in itens.values() if i.api == "muda"]
    acerto = sum(i.local != "mantem" for i in mudados) / len(mudados) if mudados else None
    minimo = servicos.config.geral.acervo.fracao_minima_de_acerto
    return ComparacaoLocal(
        causa=causa.id,
        modelo=servicos.modelo_local.etiqueta or "",
        quando=servicos.relogio(),
        itens=list(itens.values()),
        sem_texto=len(decididas) - len(com_texto),
        ja_separados=len(todas) - len(decididas),
        acerto=acerto,
        minimo=minimo,
        serve=None if acerto is None else acerto >= minimo,
    )


def _conclusao(c: ComparacaoLocal) -> str:
    if c.acerto is None:
        return (
            "A API não mudou nenhum destes trechos: ainda não dá para dizer se a LLM local serve."
        )
    medida = (
        f"Dos trechos que a API mudou, a LLM local mudou ou separou {c.acerto:.0%}. "
        f"O mínimo é {c.minimo:.0%}."
    )
    if c.serve:
        return f"{medida} A LLM local serve para esta etapa."
    return f"{medida} A LLM local ainda não serve para esta etapa."


def relatorio(c: ComparacaoLocal) -> str:
    """Em português simples."""
    mudados = [i for i in c.itens if i.api == "muda"]
    passaram = [i for i in mudados if i.local == "mantem"]
    a_mais = [i for i in c.itens if i.api == "mantem" and i.local == "muda"]
    iguais = sum((i.api, i.local) in COMBINAM for i in c.itens)
    dificeis = sum(i.local == "dificil" for i in c.itens)
    segundos = sum(i.segundos for i in c.itens)
    linhas = [
        f"# A LLM local contra a API: correção {c.causa}",
        "",
        f"Modelo: {c.modelo}. Data: {c.quando:%d/%m/%Y %H:%M}.",
        "",
        _conclusao(c),
        "",
        f"- Trechos comparados: {len(c.itens)}.",
        f"- As duas concordaram em {iguais}.",
        f"- A API mudou {len(mudados)}; a LLM local deixou passar {len(passaram)} deles.",
        f"- A LLM local mandou {dificeis} para os casos difíceis.",
        f"- A LLM local quis mudar {len(a_mais)} que a API manteve.",
        f"- Tempo: {segundos / 60:.1f} minutos. O que ela já tinha respondido antes não conta.",
    ]
    if c.sem_texto:
        linhas.append(f"- Decisões da API sem o texto guardado, fora da conta: {c.sem_texto}.")
    if c.ja_separados:
        linhas.append(
            f"- Trechos que a API só leu depois da LLM local, fora da conta: {c.ja_separados}."
        )
    for titulo, lista in (
        ("O que a API mudou e a LLM local deixou passar", passaram),
        ("O que a LLM local quis mudar e a API manteve", a_mais),
    ):
        if lista:
            linhas += ["", f"## {titulo}"]
            for i in lista:
                linhas += ["", i.texto, "", f"A LLM local disse: {i.porque}"]
    return "\n".join([*linhas, ""])


def gravar(c: ComparacaoLocal, servicos: Servicos) -> str:
    """O `.json`, que a página lê, e o `.md`, para o responsável; devolve o caminho do `.md`."""
    causa = re.sub(r"\W+", "_", c.causa)
    nome = f"{propagacao.MEDICOES}/{c.quando:%Y-%m-%d_%H%M%S}_triagem_local_{causa}"
    servicos.arquivos.gravar_texto(f"{nome}.md", relatorio(c))
    servicos.arquivos.gravar_json(f"{nome}.json", c)
    return f"{nome}.md"


def rodar(causa: str | None, servicos: Servicos, avisar: Callable[[str], None]) -> int:
    decididas = decisoes_da_api(servicos)
    if causa is None:
        if not decididas:
            avisar(NENHUMA)
            return 0
        if len(decididas) > 1:
            avisar("Diga a correção, com --correcao. As que a API já leu:")
            for id_, lidas in decididas.items():
                avisar(f"  {id_}: {len(lidas)} trechos")
            return 1
        [causa] = decididas
    try:
        feita = comparar(causa, servicos, avisar)
    except revisao_trechos.Parada as parada:
        avisar(f"{PARADAS.get(parada.situacao, parada.situacao)} {DE_NOVO}")
        return 1
    except revisao_trechos.ErroRevisao as erro:
        avisar(str(erro))
        return 1
    if feita is None:
        avisar(SEM_DECISOES)
        return 0
    if not feita.itens:
        avisar("O texto dos trechos que a API decidiu não está mais guardado. Nada a comparar.")
        return 0
    caminho = gravar(feita, servicos)
    avisar(relatorio(feita))
    avisar(f"Gravado em {caminho}")
    return 0


def main(argumentos: Sequence[str] | None = None) -> int:
    analisador = argparse.ArgumentParser(description="Compara a LLM local com a API.")
    analisador.add_argument("--correcao", help="a correção, como K0001")
    lidos = analisador.parse_args(argumentos)
    from fabrica.__main__ import avisar, montar_servicos

    servicos = dataclasses.replace(montar_servicos(RAIZ), api_claude=None)
    return rodar(lidos.correcao, servicos, avisar)


if __name__ == "__main__":
    sys.exit(main())
