"""Versões da petição e atualização das petições parecidas, por trecho (brief 036).

- Versões: nada em `saida/` é sobrescrito. A petição aprovada pela conferência
  (`saida/base/<rodada>/aprovadas/`) é a `r1`; cada mudança grava
  `saida/base/<rodada>/versoes/<id>_r<n>.md`, `<id>_r<n>_marcada.md` e `<id>_r<n>.json`
  (a origem da troca). O trecho trocado recebe um exemplo novo no banco, com o id
  `<código>_<rodada>r<n>_<caso>_<parte>` e `pai` = o trecho antigo; o marcador da parte
  passa a apontar para ele (`base:`).
- Versão correta do responsável: entra literalmente, numa versão nova; o que o
  programa achar vira aviso, e não impede a troca.
- Atualização: cada correção do revisor e cada versão correta é uma "origem". Para
  cada origem, o agente (tarefa `atualizar_trecho`) olha os trechos parecidos das
  outras petições aprovadas e decide manter ou atualizar. A troca passa pelas regras
  do programa e pela conferência completa (`base_conferencia`) antes de valer. Cada
  trecho olhado vira uma linha de `saida/correcoes/atualizacoes.jsonl`; a origem com
  todos os trechos olhados vai para `origens_concluidas.jsonl`, e a retomada não pede
  nada de novo.
- Interrupção (brief 043): o `.json` é gravado por último e vale como a marca de que a
  versão existe. Sem ele, os arquivos `.md` já gravados são aceitos se forem iguais; se
  não, a versão nova usa o número seguinte. Com ele, `completar` grava o exemplo, os
  eventos e a linha que faltarem, a partir da própria versão.
"""

from __future__ import annotations

import itertools
import json
import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from pathlib import PurePosixPath

from pydantic import BaseModel, ValidationError

from fabrica import base, elementos, revisao_fabrica, revisao_trechos
from fabrica.comum.api_claude import RESPOSTAS, ApiClaude
from fabrica.comum.arquivos import Arquivos
from fabrica.comum.formatos import (
    AtualizacaoTrecho,
    CasoBase,
    Correcao,
    CorrecaoClassificada,
    EventoBanco,
    EventoExemplo,
    ExemploElemento,
    FichaEscolha,
    OrigemConcluida,
    OrigemExemplo,
    OrigemVersao,
    Resposta,
    RespostaAtualizacao,
    RespostaBase,
    ResultadoProgramaBase,
    esquema_resposta,
)
from fabrica.conferencia import citacoes
from fabrica.conferencia.regras import MARCA
from fabrica.estado import Servicos

__all__ = [
    "ATUALIZACOES",
    "Alvo",
    "Origem",
    "Versao",
    "alvos",
    "aplicar_formula",
    "aplicar_versao",
    "atualizar_parecidos",
    "completar",
    "ler_origem",
    "origens_da_peticao",
    "pendentes",
    "peticoes",
    "reprovada_inteira",
    "todas_as_origens",
    "trocados",
    "versao_atual",
]

# Os mesmos caminhos de revisao_trechos.py, escritos aqui: os dois módulos se importam.
PASTA_BASE = "saida/base"
ATUALIZACOES = "saida/correcoes/atualizacoes.jsonl"
CONCLUIDAS = "saida/correcoes/origens_concluidas.jsonl"
INSTRUCAO = "instrucoes/atualizar_trecho.md"
TAREFA = "atualizar_trecho"
VERSAO_CORRETA = "versão correta do responsável"
TENTATIVAS = 2  # t1 e, fora do formato, o t2 igual (ARQUITETURA 5.12.8), em toda tarefa
PEDIDOS_AO_AGENTE = 2  # brief 036, seção 3: o segundo leva o motivo da recusa do programa
ENVIOS_POR_TRECHO = PEDIDOS_AO_AGENTE * TENTATIVAS + TENTATIVAS  # e a conferência


# ---------------------------------------------------------------------------
# Versões da petição
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Versao:
    numero: int  # 1 é a aprovada pela conferência
    marcada: str  # o texto marcado, sem a marca da primeira linha


def pasta_de_versoes(rodada: str) -> str:
    return f"{PASTA_BASE}/{rodada}/versoes"


def _numero(caminho: str, caso: str) -> int | None:
    nome = PurePosixPath(caminho).name
    meio = nome.removeprefix(f"{caso}_r").removesuffix(".json")
    return int(meio) if meio.isdigit() else None


def origens_da_peticao(arquivos: Arquivos, rodada: str, caso: str) -> list[OrigemVersao]:
    """As origens das versões `r2` em diante, em ordem."""
    lidas = [
        arquivos.ler_json(c, OrigemVersao)
        for c in arquivos.listar(pasta_de_versoes(rodada), f"{caso}_r*.json")
        if _numero(c, caso) is not None
    ]
    return sorted(lidas, key=lambda o: o.numero)


def ler_origem(arquivos: Arquivos, rodada: str, caso: str, numero: int) -> OrigemVersao:
    return arquivos.ler_json(f"{pasta_de_versoes(rodada)}/{caso}_r{numero}.json", OrigemVersao)


def versao_atual(arquivos: Arquivos, rodada: str, caso: str) -> Versao:
    origens = origens_da_peticao(arquivos, rodada, caso)
    if origens:
        numero = origens[-1].numero
        texto = arquivos.ler_texto(f"{pasta_de_versoes(rodada)}/{caso}_r{numero}_marcada.md")
    else:
        numero = 1
        texto = arquivos.ler_texto(f"{PASTA_BASE}/{rodada}/aprovadas/{caso}_marcada.md")
    return Versao(numero=numero, marcada=revisao_trechos._sem_marca(texto))


def trocados(arquivos: Arquivos, rodada: str, caso: str) -> dict[int, str]:
    """Parte da petição → o exemplo que a guarda desde a última troca."""
    return {o.parte: o.trecho_novo for o in origens_da_peticao(arquivos, rodada, caso)}


def blocos_atuais(
    arquivos: Arquivos, rodada: str, caso: str, banco: elementos.Banco
) -> tuple[Versao, list[revisao_trechos.Bloco]]:
    versao = versao_atual(arquivos, rodada, caso)
    lista = revisao_trechos.blocos(
        versao.marcada, rodada, caso, banco, trocados(arquivos, rodada, caso)
    )
    return versao, lista


def trocar_parte(
    marcada: str, parte: int, codigo: str, novo_id: str, texto: str, variante: str | None = None
) -> str:
    """A petição com o texto da parte `parte` (posição em `ler_marcadores`) trocado.

    Brief 038: o marcador leva a variante da parte (a que vale no banco, pela
    classificação ou pela troca do responsável; senão a do marcador antigo); a versão
    correta de uma variante não converte o trecho em outra.
    """
    partes = elementos.ler_marcadores(marcada)
    deslocamento = 1 if partes and partes[0].codigo is None else 0
    inicio, fim = elementos.faixas(marcada)[parte - 1 - deslocamento]
    linhas = marcada.split("\n")
    corpo = linhas[inicio + 1 : fim]
    antes = next((i for i, li in enumerate(corpo) if li.strip()), len(corpo))
    depois = next((i for i, li in enumerate(reversed(corpo)) if li.strip()), 0)
    # O marcador mantém o código da parte (brief 037: o código validado de um trecho
    # sem elemento vale pelo banco, e a estrutura da petição não muda).
    marcador = partes[parte - 1].codigo or codigo
    variante = variante or partes[parte - 1].variante
    meio = f" | variante: {variante}" if variante else ""
    novo = [f"<!-- elemento: {marcador}{meio} | base: {novo_id} -->"]
    novo += [""] * antes + texto.strip("\n").split("\n") + [""] * depois
    return "\n".join(linhas[:inicio] + novo + linhas[fim:])


def _mesma_estrutura(antiga: str, nova: str) -> bool:
    return [p.codigo for p in elementos.ler_marcadores(antiga)] == [
        p.codigo for p in elementos.ler_marcadores(nova)
    ]


def _arquivos_da_versao(rodada: str, caso: str, numero: int, marcada: str) -> dict[str, str]:
    """Os dois textos de uma versão: caminho → conteúdo."""
    nome = f"{pasta_de_versoes(rodada)}/{caso}_r{numero}"
    return {
        f"{nome}.md": f"{MARCA}\n\n{elementos.sem_marcadores(marcada)}",
        f"{nome}_marcada.md": f"{MARCA}\n\n{marcada}",
    }


def _textos_servem(arquivos: Arquivos, rodada: str, caso: str, numero: int, marcada: str) -> bool:
    textos = _arquivos_da_versao(rodada, caso, numero, marcada)
    return all(not arquivos.existe(c) or arquivos.ler_texto(c) == t for c, t in textos.items())


def _numero_serve(
    arquivos: Arquivos, banco: elementos.Banco, exemplo: ExemploElemento, marcada: str
) -> bool:
    """Brief 043: nada no disco com este número, ou só o mesmo conteúdo (retomada)."""
    if not _textos_servem(arquivos, exemplo.rodada, exemplo.caso, exemplo.versao_aprovada, marcada):
        return False
    gravado = banco.exemplo(exemplo.id)
    return gravado is None or (gravado.texto, gravado.pai) == (exemplo.texto, exemplo.pai)


def _gravar_versao(arquivos: Arquivos, origem: OrigemVersao, marcada: str) -> None:
    """O `.json` por último: é ele que diz que a versão existe."""
    textos = _arquivos_da_versao(origem.rodada, origem.caso, origem.numero, marcada)
    for caminho, texto in textos.items():
        if not arquivos.existe(caminho):
            arquivos.gravar_texto(caminho, texto)
    nome = f"{origem.caso}_r{origem.numero}"
    arquivos.gravar_json(f"{pasta_de_versoes(origem.rodada)}/{nome}.json", origem)


def _ficha(arquivos: Arquivos, rodada: str, caso: str) -> FichaEscolha:
    if revisao_fabrica.da_fabrica(rodada):  # brief 046
        return revisao_fabrica.ficha_escolha(caso, arquivos)
    return arquivos.ler_json(
        f"{PASTA_BASE}/{rodada}/aprovadas/{caso}_ficha_escolha.json", FichaEscolha
    )


def _evento(
    banco: elementos.Banco,
    exemplo: str,
    evento: EventoBanco,
    rodada: str,
    caso: str,
    versao: int,
    servicos: Servicos,
    motivo: str = "",
    novo_exemplo: str | None = None,
    item: str | None = None,
) -> None:
    banco.registrar(
        EventoExemplo(
            exemplo=exemplo,
            evento=evento,
            rodada=rodada,
            caso=caso,
            versao=versao,
            motivo=motivo,
            novo_exemplo=novo_exemplo,
            item=item,
            quando=servicos.relogio(),
        )
    )


def _exemplo_novo(
    servicos: Servicos,
    ficha: FichaEscolha,
    rodada: str,
    numero: int,
    codigo: str,
    novo_id: str,
    pai: str,
    parte: elementos.Parte,
    origem: OrigemExemplo,
) -> ExemploElemento:
    return ExemploElemento(
        id=novo_id,
        codigo=codigo,
        tipo=ficha.tipo,
        materia=ficha.materia,
        tese=ficha.tese,
        polo=ficha.polo,
        bloco_titulo=parte.bloco_titulo,
        texto=parte.texto,
        rodada=rodada,
        caso=ficha.id,
        versao_aprovada=numero,
        pai=pai,
        versao_catalogo=elementos.ler_catalogo_gravado(servicos.arquivos).versao,
        criado_em=servicos.relogio(),
        variante=parte.variante,  # brief 038
        origem=origem,  # brief 043
    )


def _trocar(
    servicos: Servicos,
    banco: elementos.Banco,
    ficha: FichaEscolha,
    rodada: str,
    versao: Versao,
    bloco: revisao_trechos.Bloco,
    texto: str,
    origem: OrigemExemplo,
) -> tuple[str, ExemploElemento]:
    """A petição nova (em memória) e o exemplo novo (ainda não gravado); o número da
    versão nova é o `versao_aprovada` do exemplo. O código do exemplo é o do marcador; o
    elemento validado do trecho antigo passa a ele em `_completar` (brief 043)."""
    codigo = elementos.ler_marcadores(versao.marcada)[bloco.parte - 1].codigo or bloco.codigo
    for numero in itertools.count(versao.numero + 1):
        novo_id = f"{codigo}_{rodada}r{numero}_{ficha.id}_{bloco.parte}"
        nova = trocar_parte(versao.marcada, bloco.parte, codigo, novo_id, texto, bloco.variante)
        parte = elementos.ler_marcadores(nova)[bloco.parte - 1]
        exemplo = _exemplo_novo(
            servicos, ficha, rodada, numero, codigo, novo_id, bloco.trecho, parte, origem
        )
        if _numero_serve(servicos.arquivos, banco, exemplo, nova):
            return nova, exemplo
    raise AssertionError("inalcançável")


def _divergencias_novas(antes: ResultadoProgramaBase, depois: ResultadoProgramaBase) -> list[str]:
    vistas = {(d.regra, d.extraido) for d in antes.divergencias}
    return [
        f"{d.regra}: {d.extraido} ({d.ficha})"
        for d in depois.divergencias
        if (d.regra, d.extraido) not in vistas
    ]


def aplicar_versao(
    rodada: str,
    caso: str,
    trecho: str,
    texto: str,
    servicos: Servicos,
    motivo: str = VERSAO_CORRETA,
    item: str | None = None,
) -> OrigemVersao:
    """A versão correta do responsável, literal, numa versão nova da petição (seção 2).

    O exemplo novo e os eventos são gravados por `_completar`, a partir da versão: o
    trecho antigo sai do banco aqui mesmo (`reprovado_pelo_responsavel`, com o `motivo` e
    o `item` que `aplicar` também grava), porque na retomada a decisão já não está no
    formulário regravado.
    """
    arquivos = servicos.arquivos
    ja = next(
        (
            o
            for o in origens_da_peticao(arquivos, rodada, caso)
            if o.origem == "versao_correta" and o.trecho_antigo == trecho
        ),
        None,
    )
    if ja is not None:  # retomada: a versão foi gravada antes da interrupção
        return ja
    banco = elementos.Banco(arquivos)
    fora = banco.normas.bloqueadas(texto)
    if fora:  # brief 047: antes de gravar qualquer coisa
        raise revisao_trechos.ErroRevisao(f"{caso}: {elementos.nao_gravei(fora[0])}")
    ficha = _ficha(arquivos, rodada, caso)
    versao, lista = blocos_atuais(arquivos, rodada, caso, banco)
    bloco = next((b for b in lista if b.trecho == trecho), None)
    if bloco is None:
        raise revisao_trechos.ErroRevisao(f"{caso}: o trecho {trecho} não está na petição")
    nova, exemplo = _trocar(servicos, banco, ficha, rodada, versao, bloco, texto, "pessoa")
    if not _mesma_estrutura(versao.marcada, nova):
        raise revisao_trechos.ErroRevisao(
            f"{caso}, trecho {bloco.numero}: a versão correta mudaria as partes da petição"
        )
    valem = {b.parte: b for b in lista}
    avisos = _divergencias_novas(
        base.regras_do_programa(versao.marcada, ficha.tipo, servicos, valem),
        base.regras_do_programa(nova, ficha.tipo, servicos, valem),
    )
    origem = OrigemVersao(
        caso=caso,
        rodada=rodada,
        numero=exemplo.versao_aprovada,
        origem="versao_correta",
        causa=exemplo.id,
        parte=bloco.parte,
        trecho_antigo=bloco.trecho,
        trecho_novo=exemplo.id,
        texto_antigo=bloco.texto,
        texto_novo=exemplo.texto,
        justificativa=VERSAO_CORRETA,
        avisos=avisos,
        data=servicos.relogio(),
        motivo=motivo,
        correcao=item,
    )
    _gravar_versao(arquivos, origem, nova)
    _completar(origem, servicos, banco)
    revisao_trechos.atualizar_pasta(rodada, caso, servicos)
    return origem


def aplicar_formula(
    rodada: str,
    caso: str,
    trecho: str,
    formula: str,
    existente: str | None,
    justificativa: str,
    servicos: Servicos,
) -> tuple[OrigemVersao, list[str]]:
    """Brief 043: a fórmula do endereçamento numa versão nova da petição, sem IA. O
    exemplo do banco que já a traz (`existente`) é usado de novo; sem ele, um novo é
    criado. Devolve a origem e os avisos do formulário."""
    arquivos = servicos.arquivos
    banco = elementos.Banco(arquivos)
    ficha = _ficha(arquivos, rodada, caso)
    versao, lista = blocos_atuais(arquivos, rodada, caso, banco)
    bloco = next(b for b in lista if b.trecho == trecho)
    if existente is None:
        nova, exemplo = _trocar(servicos, banco, ficha, rodada, versao, bloco, formula, "pessoa")
        numero, novo_id = exemplo.versao_aprovada, exemplo.id
    else:
        novo_id = existente
        nova = trocar_parte(
            versao.marcada, bloco.parte, bloco.codigo, novo_id, formula, bloco.variante
        )
        numero = next(
            n
            for n in itertools.count(versao.numero + 1)
            if _textos_servem(arquivos, rodada, caso, n, nova)
        )
    origem = OrigemVersao(
        caso=caso,
        rodada=rodada,
        numero=numero,
        origem="enderecamento",
        causa=novo_id,
        parte=bloco.parte,
        trecho_antigo=bloco.trecho,
        trecho_novo=novo_id,
        texto_antigo=bloco.texto,
        texto_novo=formula,
        justificativa=justificativa,
        avisos=[],
        data=servicos.relogio(),
    )
    _gravar_versao(arquivos, origem, nova)
    _completar(origem, servicos, banco)
    return origem, revisao_trechos.atualizar_pasta(rodada, caso, servicos)


def _completar(origem: OrigemVersao, servicos: Servicos, banco: elementos.Banco) -> None:
    """Brief 043: grava o que falta de uma versão que existe: o exemplo, tirado da própria
    petição, os eventos e a linha do trecho olhado. O que já está gravado fica como está,
    também a decisão que o responsável mudou depois."""
    arquivos = servicos.arquivos
    rodada, caso, numero = origem.rodada, origem.caso, origem.numero
    if banco.exemplo(origem.trecho_novo) is None:
        texto = arquivos.ler_texto(f"{pasta_de_versoes(rodada)}/{caso}_r{numero}_marcada.md")
        parte = elementos.ler_marcadores(revisao_trechos._sem_marca(texto))[origem.parte - 1]
        codigo = elementos.codigo_do_exemplo(origem.trecho_novo)
        ficha = _ficha(arquivos, rodada, caso)
        novo, pai = origem.trecho_novo, origem.trecho_antigo
        if banco.normas.bloqueadas(parte.texto):
            return  # brief 047: versão antiga com norma fora da lista não vira exemplo
        quem: OrigemExemplo = "ia_forte" if origem.origem == "correcao" else "pessoa"
        banco.gravar_exemplo(
            _exemplo_novo(servicos, ficha, rodada, numero, codigo, novo, pai, parte, quem)
        )
    gravados = {
        (e.exemplo, e.evento) for e in banco.eventos() if (e.rodada, e.caso) == (rodada, caso)
    }

    def falta(exemplo: str, evento: EventoBanco) -> bool:
        return (exemplo, evento) not in gravados

    novo_id, antigo = origem.trecho_novo, origem.trecho_antigo
    # Brief 043: o exemplo com a fórmula do endereçamento pode ser o de outra versão, usado
    # de novo; ele não recebe outro `criado` nem o elemento do trecho antigo.
    if _usado_de_novo(origem, banco):
        _manter_aprovacao(origem, servicos, banco, falta)
        return
    if falta(novo_id, "criado"):
        _evento(banco, novo_id, "criado", rodada, caso, numero, servicos)
    herdado = banco.atribuicao(antigo)
    if herdado is not None and banco.atribuicao(novo_id) is None:
        banco.registrar(
            herdado.model_copy(
                update={"exemplo": novo_id, "versao": numero, "quando": servicos.relogio()}
            )
        )
    if origem.origem == "enderecamento":
        _manter_aprovacao(origem, servicos, banco, falta)
        return
    if origem.origem == "versao_correta":
        if falta(novo_id, "aprovado_pelo_responsavel"):
            _evento(banco, novo_id, "aprovado_pelo_responsavel", rodada, caso, numero, servicos)
        ultima = banco.ultimas_decisoes().get((antigo, rodada, caso))
        if ultima is None or ultima.evento != "reprovado_pelo_responsavel":
            revisao_trechos._evento(
                banco,
                antigo,
                "reprovado_pelo_responsavel",
                rodada,
                caso,
                servicos,
                motivo=origem.motivo or VERSAO_CORRETA,
                item=origem.correcao,
            )
        return
    if falta(antigo, "atualizado_por_correcao"):
        _evento(
            banco,
            antigo,
            "atualizado_por_correcao",
            rodada,
            caso,
            numero,
            servicos,
            motivo=origem.justificativa,
            novo_exemplo=novo_id,
            item=origem.causa,
        )


def _usado_de_novo(origem: OrigemVersao, banco: elementos.Banco) -> bool:
    exemplo = banco.exemplo(origem.trecho_novo)
    return exemplo is not None and (exemplo.rodada, exemplo.caso, exemplo.versao_aprovada) != (
        origem.rodada,
        origem.caso,
        origem.numero,
    )


def _manter_aprovacao(
    origem: OrigemVersao,
    servicos: Servicos,
    banco: elementos.Banco,
    falta: Callable[[str, EventoBanco], bool],
) -> None:
    """Brief 043: a aprovação já aplicada ao endereçamento antigo passa para a fórmula."""
    rodada, caso, novo_id = origem.rodada, origem.caso, origem.trecho_novo
    ultima = banco.ultimas_decisoes().get((origem.trecho_antigo, rodada, caso))
    aprovado = ultima is not None and ultima.evento == "aprovado_pelo_responsavel"
    if aprovado and falta(novo_id, "aprovado_pelo_responsavel"):
        numero = origem.numero
        _evento(banco, novo_id, "aprovado_pelo_responsavel", rodada, caso, numero, servicos)


def completar(servicos: Servicos) -> None:
    """As versões que uma interrupção deixou pela metade, em todas as rodadas."""
    arquivos = servicos.arquivos
    banco = elementos.Banco(arquivos)
    linhas = arquivos.ler_linhas(ATUALIZACOES, AtualizacaoTrecho)
    olhados = {(a.origem, a.rodada, a.caso, a.trecho) for a in linhas}
    for o in sorted(todas_as_origens(arquivos), key=lambda o: (o.rodada, o.caso, o.numero)):
        _completar(o, servicos, banco)
        if o.origem == "correcao" and (o.causa, o.rodada, o.caso, o.trecho_antigo) not in olhados:
            arquivos.acrescentar_linha(ATUALIZACOES, _linha_da_troca(o, servicos))


def _linha_da_troca(origem: OrigemVersao, servicos: Servicos) -> AtualizacaoTrecho:
    return AtualizacaoTrecho(
        origem=origem.causa,
        rodada=origem.rodada,
        caso=origem.caso,
        trecho=origem.trecho_antigo,
        situacao="atualizado",
        justificativa=origem.justificativa,
        motivo="",
        versao=origem.numero,
        quando=servicos.relogio(),
    )


# ---------------------------------------------------------------------------
# Quais trechos o agente olha
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Origem:
    """Uma correção do revisor (K0001) ou uma versão correta (id do exemplo novo)."""

    id: str
    rodada: str
    caso: str
    codigo: str
    tipo_peca: str
    correcao: Correcao | None
    versao: OrigemVersao | None
    # Brief 038: só os trechos desta variante (versão correta, ou correção de alcance
    # `variante`); None: todas as variantes.
    variante: str | None = None


@dataclass(frozen=True)
class Alvo:
    rodada: str
    ficha: FichaEscolha
    bloco: revisao_trechos.Bloco


def _concluidas(arquivos: Arquivos) -> set[str]:
    return {o.origem for o in arquivos.ler_linhas(CONCLUIDAS, OrigemConcluida)}


def _versoes_corretas(arquivos: Arquivos) -> list[OrigemVersao]:
    """Brief 043: a que o responsável já trocou por outra, ou pela fórmula do
    endereçamento, não é modelo para ninguém."""
    todas = todas_as_origens(arquivos)
    lidas = [o for o in todas if o.origem == "versao_correta"]
    trocadas = {(o.rodada, o.caso, o.trecho_antigo) for o in todas if o.origem != "correcao"}
    da_base = [o for o in lidas if (o.rodada, o.caso, o.trecho_novo) not in trocadas]
    return sorted(
        # Brief 046: e as escritas nas petições da fábrica, que não têm versão nova.
        [*da_base, *revisao_fabrica.versoes_corretas(arquivos)],
        key=lambda o: (o.data, o.causa),
    )


def pendentes(arquivos: Arquivos) -> list[Origem]:
    """As origens com trechos ainda não olhados, na ordem de criação."""
    feitas = _concluidas(arquivos)
    lista = [
        Origem(
            c.id,
            c.rodada,
            c.caso,
            c.codigo,
            c.tipo_peca,
            c,
            None,
            c.variante if c.classificada.alcance == "variante" else None,
        )
        for c in revisao_trechos.ler_correcoes(arquivos)
        if c.id not in feitas
    ]
    banco = elementos.Banco(arquivos)
    for v in _versoes_corretas(arquivos):
        # Brief 047: a versão antiga com norma fora da lista não é modelo para ninguém.
        if v.causa not in feitas and not banco.normas.bloqueadas(v.texto_novo):
            tipo = _ficha(arquivos, v.rodada, v.caso).tipo
            codigo = banco.codigo_de(v.trecho_novo)  # brief 043: também o validado
            variante = banco.variante_de(v.trecho_novo)  # brief 038: modelo daquela variante
            lista.append(Origem(v.causa, v.rodada, v.caso, codigo, tipo, None, v, variante))
    return lista


def reprovada_inteira(arquivos: Arquivos, rodada: str, caso: str) -> bool:
    """O responsável reprovou a petição inteira (`base --reprovar`)."""
    return arquivos.existe(f"{PASTA_BASE}/{rodada}/aprovadas/{caso}_reprovada_pelo_responsavel.md")


def peticoes(arquivos: Arquivos) -> list[tuple[str, FichaEscolha]]:
    """As petições aprovadas pela conferência, de todas as rodadas, menos as reprovadas
    pelo responsável (`base --reprovar`)."""
    achadas: list[tuple[str, FichaEscolha]] = []
    for caminho in arquivos.listar(PASTA_BASE, "*/aprovadas/*_ficha_escolha.json"):
        ficha = arquivos.ler_json(caminho, FichaEscolha)
        rodada = PurePosixPath(caminho).parts[2]
        if not reprovada_inteira(arquivos, rodada, ficha.id):
            achadas.append((rodada, ficha))
    return sorted(achadas, key=lambda par: (par[0], par[1].id))


def em_uso(arquivos: Arquivos, banco: elementos.Banco) -> set[str]:
    """Brief 043: os trechos da versão mais nova de cada petição aprovada, de qualquer
    rodada; a reprovada inteira pelo responsável não conta."""
    return {alvo.bloco.trecho for alvo in todos_os_trechos(arquivos, banco)}


def _do_mesmo_elemento(codigo: str, tipo_peca: str, alvo: Alvo) -> bool:
    if alvo.bloco.codigo != codigo:
        return False
    return codigo != elementos.SEM_CODIGO or alvo.ficha.tipo == tipo_peca


def _violado(correcao: Correcao, alvo: Alvo) -> bool:
    """A regra do programa acha a violação neste trecho (sem custo de IA)."""
    regra = correcao.classificada
    if regra.alcance in ("elemento", "variante") and not _do_mesmo_elemento(
        correcao.codigo, correcao.tipo_peca, alvo
    ):
        return False
    if regra.alcance == "tipo_de_peca" and alvo.ficha.tipo != correcao.tipo_peca:
        return False
    if regra.padrao_proibido:
        return revisao_trechos._procurar(regra.padrao_proibido, alvo.bloco.texto) is not None
    if regra.formula_obrigatoria and regra.alcance in ("elemento", "variante"):
        linha = revisao_trechos._primeira_linha(alvo.bloco.texto)
        return not revisao_trechos._contem(linha, regra.formula_obrigatoria)
    return False  # fórmula da petição inteira: não se acha num trecho


def _no_alcance(origem: Origem, alvo: Alvo) -> bool:
    if origem.variante is not None and alvo.bloco.variante != origem.variante:
        return False  # brief 038: só a mesma variante
    c = origem.correcao
    if c is None:  # versão correta: o mesmo elemento, em todos os tipos de peça
        return _do_mesmo_elemento(origem.codigo, origem.tipo_peca, alvo)
    if c.classificada.tipo == "regra_do_programa":
        return _violado(c, alvo)
    if c.classificada.alcance == "tipo_de_peca" and alvo.ficha.tipo != c.tipo_peca:
        return False
    return _do_mesmo_elemento(c.codigo, c.tipo_peca, alvo)


def todos_os_trechos(arquivos: Arquivos, banco: elementos.Banco) -> list[Alvo]:
    todos: list[Alvo] = []
    for rodada, ficha in peticoes(arquivos):
        _, lista = blocos_atuais(arquivos, rodada, ficha.id, banco)
        todos += [Alvo(rodada, ficha, b) for b in lista]
    return todos


def alvos(
    origem: Origem,
    arquivos: Arquivos,
    banco: elementos.Banco,
    todos: Sequence[Alvo] | None = None,
) -> list[Alvo]:
    """Os trechos que o agente ainda vai olhar para esta origem."""
    olhados = {
        (a.rodada, a.caso, a.trecho)
        for a in arquivos.ler_linhas(ATUALIZACOES, AtualizacaoTrecho)
        if a.origem == origem.id
    }
    criados = {
        o.trecho_novo
        for o in todas_as_origens(arquivos)
        if o.origem == "correcao" and o.causa == origem.id
    }
    lista = todos if todos is not None else todos_os_trechos(arquivos, banco)
    return [
        a
        for a in lista
        if (a.rodada, a.ficha.id) != (origem.rodada, origem.caso)
        and (a.rodada, a.ficha.id, a.bloco.trecho) not in olhados
        and a.bloco.trecho not in criados
        and _no_alcance(origem, a)
    ]


def todas_as_origens(arquivos: Arquivos) -> list[OrigemVersao]:
    return [
        arquivos.ler_json(c, OrigemVersao)
        for c in arquivos.listar(PASTA_BASE, "*/versoes/*_r*.json")
    ]


def por_estimar(
    rodada: str,
    caso: str,
    reprovado: ExemploElemento,
    motivo: str,
    versao: str,
    servicos: Servicos,
) -> Origem:
    """Para a estimativa (brief 043): a origem que a decisão ainda vai criar. Não é gravada."""
    agora = servicos.relogio()
    correcao = Correcao(
        id="K0000",
        data=agora.date(),
        rodada=rodada,
        trecho=reprovado.id,
        caso=caso,
        tipo_peca=reprovado.tipo,
        codigo=reprovado.codigo,
        motivo=motivo,
        classificada=CorrecaoClassificada(
            tipo="regra_do_programa",
            alcance="todas",
            texto=motivo,
            padrao_proibido="",
            formula_obrigatoria="",
            justificativa="",
        ),
        rebaixada="",
    )
    nova = OrigemVersao(
        caso=caso,
        rodada=rodada,
        numero=2,
        origem="versao_correta",
        causa=reprovado.id,
        parte=1,
        trecho_antigo=reprovado.id,
        trecho_novo=reprovado.id,
        texto_antigo=reprovado.texto,
        texto_novo=versao,
        justificativa=VERSAO_CORRETA,
        avisos=[],
        data=agora,
    )
    return Origem(
        "estimativa",
        rodada,
        caso,
        reprovado.codigo,
        reprovado.tipo,
        correcao if motivo else None,
        nova if versao else None,
    )


def das_outras_peticoes(origem: Origem, todos: Sequence[Alvo]) -> list[Alvo]:
    """Para a estimativa de uma correção ainda não classificada (brief 043): o maior
    alcance possível, uma regra que valha para todos os trechos das outras petições."""
    return [a for a in todos if (a.rodada, a.ficha.id) != (origem.rodada, origem.caso)]


def do_mesmo_elemento(origem: Origem, todos: Sequence[Alvo]) -> list[Alvo]:
    """Para a estimativa de uma versão correta ainda não aplicada."""
    return [
        a
        for a in das_outras_peticoes(origem, todos)
        if _do_mesmo_elemento(origem.codigo, origem.tipo_peca, a)
    ]


# ---------------------------------------------------------------------------
# O pedido ao agente
# ---------------------------------------------------------------------------


def _estrutura(
    origem: Origem,
    ficha: FichaEscolha,
    servicos: Servicos,
    da_peticao: revisao_trechos.VariantesDaPeticao,
) -> str:
    arquivos = servicos.arquivos
    catalogo = elementos.ler_catalogo_gravado(arquivos)
    mapa_tipo = elementos.mapa_do_tipo(elementos.ler_mapa(arquivos), ficha.tipo)
    linhas = [
        elementos.ficha_do_elemento(origem.codigo, catalogo, citacoes.normas(arquivos)).rstrip(
            "\n"
        ),
        "",
    ]
    linhas += ["## Regras fixas em vigor (correções do revisor)", ""]
    vigentes: list[Correcao] = []
    for tipo in revisao_trechos.NOMES_DOS_TIPOS:
        vigentes += revisao_trechos.do_alcance(
            revisao_trechos.ler_correcoes(arquivos), ficha.tipo, mapa_tipo, tipo, da_peticao
        )
    linhas += [
        f"- {c.id} ({revisao_trechos.NOMES_DOS_TIPOS[c.classificada.tipo]}): {c.classificada.texto}"
        for c in sorted(vigentes, key=lambda c: c.id)
    ] or ["(nenhuma)"]
    return "\n".join(linhas) + "\n"


def _caso(arquivos: Arquivos, caso: str) -> CasoBase:
    return base.caso_por_id(arquivos, caso)


def _conteudo(origem: Origem, alvo: Alvo, marcada: str, servicos: Servicos) -> str:
    linhas = [
        *_cabeca(origem, servicos.arquivos),
        "## Trecho atual",
        "",
        alvo.bloco.texto,
        "",
        "## Petição inteira",
        "",
        elementos.sem_marcadores(marcada).strip(),
        "",
    ]
    return "\n".join(linhas)


def _cabeca(origem: Origem, arquivos: Arquivos) -> list[str]:
    """A correção e a versão correta: a parte do pedido igual para todos os trechos."""
    linhas = [
        "## Correção",
        "",
        f"Corrigida pelo revisor na petição {origem.caso} da rodada {origem.rodada}.",
        "",
    ]
    c = origem.correcao
    if c is not None:
        linhas += ["### Motivo do revisor", "", c.motivo, "", "### Regra", "", c.classificada.texto]
        if c.classificada.padrao_proibido:
            linhas.append(f"Padrão proibido: {c.classificada.padrao_proibido}")
        if c.classificada.formula_obrigatoria:
            linhas.append(f"Fórmula obrigatória: {c.classificada.formula_obrigatoria}")
        linhas.append("")
    v = origem.versao
    if v is not None:
        de_onde = _ficha(arquivos, v.rodada, v.caso)
        peticao = (
            revisao_fabrica.texto_da_peticao(v.caso, arquivos)
            if revisao_fabrica.da_fabrica(v.rodada)
            else versao_atual(arquivos, v.rodada, v.caso).marcada
        )
        linhas += [
            "### Versão correta (exemplo)",
            "",
            v.texto_novo,
            "",
            "### Caso de onde veio",
            "",
            f"tipo: {de_onde.rotulo}; matéria: {de_onde.materia}; tese: {de_onde.tese}",
            f"situação de fato: {de_onde.situacao_de_fato}",
            "",
            "### Petição de onde veio",
            "",
            elementos.sem_marcadores(peticao).strip(),
            "",
        ]
    return linhas


def custo_previsto(
    servicos: Servicos, tarefa: str, partes: Mapping[str, str], resposta: type[BaseModel]
) -> int:
    """Custo pessimista de um envio, pelos caracteres do pedido (sem chamar a API).
    Brief 043: com o esquema da resposta, que a API também conta."""
    return _custo_de(servicos, tarefa, sum(len(t) for t in partes.values()), resposta)


def _custo_de(servicos: Servicos, tarefa: str, caracteres: int, resposta: type[BaseModel]) -> int:
    esquema = json.dumps(esquema_resposta(resposta), ensure_ascii=False)
    divisor = servicos.config.geral.api.divisor_caracteres_por_token
    tokens = math.ceil((caracteres + len(esquema)) / divisor)
    gasto = servicos.gasto
    return gasto.custo_previsto(gasto.previsto(tarefa, tokens))


class Estimador:
    """Brief 043: o custo de olhar trechos, com todos os envios que podem acontecer. O que
    se repete (a petição, a conferência dela) é montado uma vez só."""

    def __init__(self, servicos: Servicos) -> None:
        self.servicos = servicos
        self._instrucao = len(servicos.arquivos.ler_texto(INSTRUCAO))
        self._estruturas: dict[tuple[str, str, str], int] = {}
        # petição → (caracteres da petição e da ficha, custo de uma conferência dela)
        self._peticoes: dict[tuple[str, str], tuple[int, int]] = {}

    def _da_peticao(self, alvo: Alvo) -> tuple[int, int]:
        chave = (alvo.rodada, alvo.ficha.id)
        if chave not in self._peticoes:
            arquivos = self.servicos.arquivos
            marcada = versao_atual(arquivos, *chave).marcada
            caso = _caso(arquivos, alvo.ficha.id)
            caracteres = len(marcada) + len(caso.model_dump_json(indent=2))
            conferir = base.custo_de_conferir(
                caso, para_conferir(marcada, alvo.ficha), self.servicos
            )
            self._peticoes[chave] = (caracteres, conferir)
        return self._peticoes[chave]

    def _estrutura(self, origem: Origem, alvo: Alvo) -> int:
        chave = (origem.codigo, alvo.rodada, alvo.ficha.id)
        if chave not in self._estruturas:
            _, lista = blocos_atuais(
                self.servicos.arquivos,
                alvo.rodada,
                alvo.ficha.id,
                elementos.Banco(self.servicos.arquivos),
            )
            da_peticao = revisao_trechos.variantes_da_peticao(lista)
            self._estruturas[chave] = len(_estrutura(origem, alvo.ficha, self.servicos, da_peticao))
        return self._estruturas[chave]

    def custo(self, origem: Origem, alvos: Sequence[Alvo]) -> int:
        cabeca = len("\n".join(_cabeca(origem, self.servicos.arquivos))) if alvos else 0
        total = 0
        for alvo in alvos:
            peticao, conferir = self._da_peticao(alvo)
            caracteres = (
                self._instrucao
                + cabeca
                + self._estrutura(origem, alvo)
                + peticao
                + len(alvo.bloco.texto)
            )
            olhar = _custo_de(self.servicos, TAREFA, caracteres, RespostaAtualizacao)
            total += PEDIDOS_AO_AGENTE * TENTATIVAS * olhar + TENTATIVAS * conferir
        return total


def _pedir(
    api: ApiClaude, arquivos: Arquivos, caminho: str
) -> tuple[RespostaAtualizacao | None, str]:
    """t1 e, fora do formato, um t2 igual; None e o porquê se não houve resposta."""
    for tentativa in (1, 2):
        situacao = api.coletar(caminho)
        if situacao in ("pausa", "corte"):
            raise revisao_trechos.Parada(situacao)
        if situacao == "recusa":
            return None, "a IA recusou a atualização"
        if situacao == "ok":
            nome = PurePosixPath(caminho).stem
            conteudo = arquivos.ler_json(f"{RESPOSTAS}/{nome}.json", Resposta).conteudo
            try:
                lida = RespostaAtualizacao.model_validate_json(conteudo)
            except ValidationError:
                lida = None
            if lida is not None and (lida.decisao == "mantem" or lida.trecho_novo.strip()):
                return lida, ""
        if tentativa == 1:
            caminho = api.gravar_pedido_igual(caminho)
    return None, "a resposta da IA veio fora do formato duas vezes"


# ---------------------------------------------------------------------------
# A atualização
# ---------------------------------------------------------------------------


@dataclass
class Andamento:
    """O que a atualização fez nesta aplicação (para o resultado e a página)."""

    linhas: list[AtualizacaoTrecho] = field(default_factory=list)
    trocas: list[OrigemVersao] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)  # brief 041: decisão não aplicada


def para_conferir(marcada: str, ficha: FichaEscolha) -> RespostaBase:
    return RespostaBase(
        peticao=marcada,
        quando_usar=ficha.quando_usar,
        quando_nao_usar=ficha.quando_nao_usar,
        fatos_a_substituir=list(ficha.fatos_a_substituir),
        pedidos=list(ficha.pedidos),
        recusas=[],
    )


def _registrar(
    arquivos: Arquivos, andamento: Andamento, linha: AtualizacaoTrecho
) -> AtualizacaoTrecho:
    arquivos.acrescentar_linha(ATUALIZACOES, linha)
    andamento.linhas.append(linha)
    return linha


def _um_trecho(
    origem: Origem,
    alvo: Alvo,
    servicos: Servicos,
    contextos: dict[str, object],
    andamento: Andamento,
) -> AtualizacaoTrecho:
    arquivos = servicos.arquivos
    api = servicos.api_claude
    if api is None:
        raise revisao_trechos.ErroRevisao(
            "há trechos para o agente olhar e falta a chave da API (variável ANTHROPIC_API_KEY)"
        )
    banco = elementos.Banco(arquivos)
    rodada, ficha = alvo.rodada, alvo.ficha

    def linha(
        situacao: str, justificativa: str, motivo: str = "", versao: int | None = None
    ) -> AtualizacaoTrecho:
        feita = _registrar(
            arquivos,
            andamento,
            AtualizacaoTrecho.model_validate(
                {
                    "origem": origem.id,
                    "rodada": rodada,
                    "caso": ficha.id,
                    "trecho": alvo.bloco.trecho,
                    "situacao": situacao,
                    "justificativa": justificativa,
                    "motivo": motivo,
                    "versao": versao,
                    "quando": servicos.relogio(),
                }
            ),
        )
        if situacao == "a_revisar":  # brief 043: volta a "a revisar", com o motivo da falha
            andamento.avisos += revisao_trechos.atualizar_pasta(rodada, ficha.id, servicos)
        return feita

    versao, lista = blocos_atuais(arquivos, rodada, ficha.id, banco)
    valem = {b.parte: b for b in lista}  # a troca não muda o elemento nem a variante
    caso = _caso(arquivos, ficha.id)
    # Brief 041: o trecho entra no nome dos pedidos; se o responsável o trocar antes da
    # retomada, a resposta dada sobre o texto antigo não é usada no novo.
    peca = f"{rodada}_{ficha.id}_{origem.id}_p{alvo.bloco.parte}_{alvo.bloco.trecho}"
    partes = {
        "instrucoes": arquivos.ler_texto(INSTRUCAO),
        "estrutura": _estrutura(
            origem, ficha, servicos, revisao_trechos.variantes_da_peticao(lista)
        ),
        "ficha": caso.model_dump_json(indent=2),
        "conteudo": _conteudo(origem, alvo, versao.marcada, servicos),
    }
    antes = base.regras_do_programa(versao.marcada, ficha.tipo, servicos, valem)
    motivo = ""
    for pedido_n in range(1, PEDIDOS_AO_AGENTE + 1):
        if motivo:
            partes["motivo"] = motivo
        caminho = api.gravar_pedido(rodada, peca, pedido_n, TAREFA, partes, RespostaAtualizacao)
        resposta, porque = _pedir(api, arquivos, caminho)
        if resposta is None:
            return linha("a_revisar", "", porque)
        if resposta.decisao == "mantem":
            return linha("mantido", resposta.justificativa)
        nova, exemplo = _trocar(
            servicos, banco, ficha, rodada, versao, alvo.bloco, resposta.trecho_novo, "ia_forte"
        )
        if not _mesma_estrutura(versao.marcada, nova):
            novas = ["o trecho novo mudou as partes da petição (título ## ou marcador)"]
        else:
            depois = base.regras_do_programa(nova, ficha.tipo, servicos, valem)
            novas = _divergencias_novas(antes, depois)
            # Brief 047: o trecho novo não guarda a norma fora da lista que o antigo tinha.
            novas += [
                f"{citacoes.FORA_DA_TABELA}: {trecho}"
                for trecho in banco.normas.bloqueadas(exemplo.texto)
                if not any(trecho in n for n in novas)
            ]
            # Brief 043: o erro que a correção manda tirar não é "erro antigo".
            novo = replace(alvo, bloco=replace(alvo.bloco, texto=exemplo.texto))
            c = origem.correcao
            if c is not None and c.classificada.tipo == "regra_do_programa" and _violado(c, novo):
                achado = next(
                    (d.extraido for d in depois.divergencias if d.regra == f"correção {c.id}"), ""
                )
                frase = f"correção {c.id}: {achado} ({c.classificada.texto})"
                novas += [frase] if frase not in novas else []
        if not novas:
            break
        motivo = "O programa achou no trecho novo:\n" + "\n".join(f"- {n}" for n in novas)
        if pedido_n == PEDIDOS_AO_AGENTE:
            return linha("a_revisar", resposta.justificativa, motivo)
    else:  # pragma: no cover - o laço sempre sai por return ou break
        raise AssertionError("inalcançável")
    ctx = contextos.get(rodada)
    if ctx is None:
        ctx = base.contexto(rodada, servicos)
        contextos[rodada] = ctx
    programa = base.regras_do_programa(nova, ficha.tipo, servicos, valem)
    try:
        conferida = base.conferir_peticao(
            ctx,  # type: ignore[arg-type]
            caso,
            peca,
            pedido_n,
            para_conferir(nova, ficha),
            programa,
            revisao_trechos.variantes_da_peticao(lista),
        )
    except base.Parada as parada:
        raise revisao_trechos.Parada(parada.situacao) from None
    if not conferida.aprovada:
        return linha("a_revisar", resposta.justificativa, conferida.motivo.strip())
    origem_versao = OrigemVersao(
        caso=ficha.id,
        rodada=rodada,
        numero=exemplo.versao_aprovada,
        origem="correcao",
        causa=origem.id,
        parte=alvo.bloco.parte,
        trecho_antigo=alvo.bloco.trecho,
        trecho_novo=exemplo.id,
        texto_antigo=alvo.bloco.texto,
        texto_novo=exemplo.texto,
        justificativa=resposta.justificativa,
        avisos=[],
        data=servicos.relogio(),
    )
    _gravar_versao(arquivos, origem_versao, nova)
    _completar(origem_versao, servicos, banco)
    andamento.trocas.append(origem_versao)
    andamento.avisos += revisao_trechos.atualizar_pasta(rodada, ficha.id, servicos)
    return linha("atualizado", resposta.justificativa, versao=origem_versao.numero)


def atualizar_parecidos(
    servicos: Servicos, avisar: Callable[[str], None] = lambda linha: None
) -> Andamento:
    """Olha, para cada origem pendente, os trechos parecidos (seção 3)."""
    arquivos = servicos.arquivos
    andamento = Andamento()
    contextos: dict[str, object] = {}
    for origem in pendentes(arquivos):
        banco = elementos.Banco(arquivos)
        for alvo in alvos(origem, arquivos, banco):
            # A petição pode ter mudado por um trecho anterior: o trecho é relido.
            _, lista = blocos_atuais(arquivos, alvo.rodada, alvo.ficha.id, banco)
            atual = next((b for b in lista if b.parte == alvo.bloco.parte), None)
            if atual is None or atual.trecho != alvo.bloco.trecho:
                continue
            ditos = len(andamento.avisos)
            feita = _um_trecho(origem, alvo, servicos, contextos, andamento)
            avisar(
                f"{feita.rodada} {feita.caso}, trecho {alvo.bloco.codigo}: {feita.situacao} "
                f"({origem.id})"
            )
            for aviso in andamento.avisos[ditos:]:
                avisar(aviso)
        arquivos.acrescentar_linha(
            CONCLUIDAS, OrigemConcluida(origem=origem.id, quando=servicos.relogio())
        )
    return andamento
