"""Versões da petição e atualização das petições parecidas, por trecho (brief 036).

- Versões: nada em `saida/` é sobrescrito. A petição aprovada pela conferência
  (`saida/base/<rodada>/aprovadas/`) é a `r1`; cada mudança grava
  `saida/base/<rodada>/versoes/<id>_r<n>.md`, `<id>_r<n>_marcada.md` e `<id>_r<n>.json`
  (a origem da troca). O trecho trocado recebe um exemplo novo no banco, com o id
  `<código>_<rodada>r<n>_<caso>_<parte>` e `pai` = o trecho antigo; o marcador da parte
  passa a apontar para ele (`base:`).
- Versão correta do responsável: entra literalmente, numa versão nova; o que o
  programa achar vira aviso, e não impede a troca.
- Atualização: quais trechos olhar, no banco inteiro, e quem os lê são de `propagacao.py`
  (briefs 054 e 058). A troca que uma IA escreveu para uma petição-modelo passa pelas regras
  do programa (`trocar_no_modelo`) e pela conferência das trocas (`conferir_trocas`) antes de
  valer. Cada trecho olhado vira uma linha de `saida/correcoes/atualizacoes.jsonl`; o que não
  foi aceito é caso difícil.
- Subtítulo (brief 058): `repor_subtitulo` devolve o que a versão correta perdeu.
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

from fabrica import base, elementos, guardrails, revisao_fabrica, revisao_trechos
from fabrica.comum.api_claude import RESPOSTAS, ApiClaude
from fabrica.comum.arquivos import Arquivos
from fabrica.comum.formatos import (
    AtualizacaoTrecho,
    CasoBase,
    Correcao,
    EventoBanco,
    EventoExemplo,
    ExemploElemento,
    FichaEscolha,
    OrigemExemplo,
    OrigemVersao,
    QuemRespondeu,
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
    "aplicar_formula",
    "aplicar_versao",
    "completar",
    "ler_origem",
    "origens_da_peticao",
    "peticoes",
    "reprovada_inteira",
    "todas_as_origens",
    "trocados",
    "versao_atual",
]

# Os mesmos caminhos de revisao_trechos.py, escritos aqui: os dois módulos se importam.
PASTA_BASE = "saida/base"
ATUALIZACOES = "saida/correcoes/atualizacoes.jsonl"
INSTRUCAO = "instrucoes/atualizar_trecho.md"
TAREFA = "atualizar_trecho"
VERSAO_CORRETA = "versão correta do responsável"
# Brief 054: as trocas da propagação que não passam pela IA. A decisão do trecho antigo
# passa para o novo, como na fórmula do endereçamento.
SEM_IA = frozenset(
    {
        "enderecamento",
        "texto_igual",
        "troca_de_forma",
        "resposta",
        "desfazer",
        "refazer",
        "subtitulo",  # brief 058
    }
)
TENTATIVAS = 2  # t1 e, fora do formato, o t2 igual (ARQUITETURA 5.12.8), em toda tarefa
PEDIDOS_AO_AGENTE = 2  # brief 036, seção 3: o segundo leva o motivo da recusa do programa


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
    so_esta: bool = False,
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
            so_esta_peticao=so_esta,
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
    so_esta: bool = False,
) -> OrigemVersao:
    """A versão correta do responsável, literal, numa versão nova da petição (seção 2).
    Brief 059: a marcada com `so_esta` não é causa de mudança em nenhuma outra.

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
    ficha = _ficha(arquivos, rodada, caso)
    versao, lista = blocos_atuais(arquivos, rodada, caso, banco)
    bloco = next((b for b in lista if b.trecho == trecho), None)
    if bloco is None:
        raise revisao_trechos.ErroRevisao(f"{caso}: o trecho {trecho} não está na petição")
    nova, exemplo = _trocar(servicos, banco, ficha, rodada, versao, bloco, texto, "pessoa")
    if not _mesma_estrutura(versao.marcada, nova):
        raise revisao_trechos.ErroRevisao(
            f"{caso}, trecho {bloco.numero}: a versão correta mudaria as partes da petição. Tire "
            "dela as linhas que começam com “## ” ou “<!--”, salve de novo e aplique"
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
        so_esta_peticao=so_esta,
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


def trocar_sem_ia(
    rodada: str,
    caso: str,
    trecho: str,
    texto: str,
    servicos: Servicos,
    origem: str,
    causa: str,
    justificativa: str,
    existente: str | None = None,
    restaura: str | None = None,
    ocorrencias: int = 1,
) -> OrigemVersao:
    """Brief 054: o trecho trocado sem IA numa versão nova da petição-modelo, por uma
    correção que se propaga (`causa`), pelo desfazer ou pelo refazer dela. `existente`: o
    exemplo do banco que já tem o texto. `restaura`: o trecho que volta."""
    arquivos = servicos.arquivos
    banco = elementos.Banco(arquivos)
    ficha = _ficha(arquivos, rodada, caso)
    versao, lista = blocos_atuais(arquivos, rodada, caso, banco)
    bloco = next(b for b in lista if b.trecho == trecho)
    if existente is None:
        quem = _quem_escreveu(banco, restaura)
        nova, exemplo = _trocar(servicos, banco, ficha, rodada, versao, bloco, texto, quem)
        numero, novo_id = exemplo.versao_aprovada, exemplo.id
    else:
        novo_id = existente
        nova = trocar_parte(
            versao.marcada, bloco.parte, bloco.codigo, novo_id, texto, bloco.variante
        )
        numero = next(
            n
            for n in itertools.count(versao.numero + 1)
            if _textos_servem(arquivos, rodada, caso, n, nova)
        )
    feita = OrigemVersao.model_validate(
        {
            "caso": caso,
            "rodada": rodada,
            "numero": numero,
            "origem": origem,
            "causa": causa,
            "parte": bloco.parte,
            "trecho_antigo": bloco.trecho,
            "trecho_novo": novo_id,
            "texto_antigo": bloco.texto,
            "texto_novo": texto,
            "justificativa": justificativa,
            "avisos": [],
            "data": servicos.relogio(),
            "restaura": restaura,
            "ocorrencias": ocorrencias,
        }
    )
    _gravar_versao(arquivos, feita, nova)
    _completar(feita, servicos, banco)
    revisao_trechos.atualizar_pasta(rodada, caso, servicos)
    return feita


def _subtitulo(texto: str) -> str:
    """A linha "### …" com que o trecho começa, ou vazio."""
    primeira = next((li.strip() for li in texto.split("\n") if li.strip()), "")
    return primeira if primeira.startswith("### ") else ""


def _que_perdeu(arquivos: Arquivos, rodada: str, caso: str, trecho: str) -> OrigemVersao | None:
    """A versão correta de onde o trecho atual veio, pela cadeia das trocas."""
    for o in reversed(origens_da_peticao(arquivos, rodada, caso)):
        if o.trecho_novo == trecho:
            if o.origem == "versao_correta":
                return o
            trecho = o.trecho_antigo
    return None


def subtitulo_a_repor(arquivos: Arquivos, rodada: str, caso: str, trecho: str, texto: str) -> str:
    """Brief 058, seção 6: o subtítulo que o texto antigo tinha e a versão correta perdeu;
    vazio se não falta. `texto`: o do trecho atual."""
    origem = _que_perdeu(arquivos, rodada, caso, trecho)
    antigo = _subtitulo(origem.texto_antigo) if origem is not None else ""
    ja = any(li.strip().startswith("###") for li in texto.split("\n"))
    return "" if ja else antigo


def repor_subtitulo(rodada: str, caso: str, trecho: str, servicos: Servicos) -> OrigemVersao:
    """Uma versão nova da mesma correção, com o subtítulo; sem IA e sem propagar."""
    arquivos = servicos.arquivos
    _, lista = blocos_atuais(arquivos, rodada, caso, elementos.Banco(arquivos))
    bloco = next((b for b in lista if b.trecho == trecho), None)
    falta = subtitulo_a_repor(arquivos, rodada, caso, trecho, bloco.texto) if bloco else ""
    origem = _que_perdeu(arquivos, rodada, caso, trecho)
    if bloco is None or origem is None or not falta:
        raise revisao_trechos.ErroRevisao("o subtítulo deste trecho já foi reposto; abra de novo")
    texto = f"{falta}\n\n{bloco.texto.strip(chr(10))}"
    justificativa = "o subtítulo que a versão correta tinha perdido, a pedido do responsável"
    return trocar_sem_ia(
        rodada, caso, trecho, texto, servicos, "subtitulo", origem.causa, justificativa
    )


def subtitulos_repostos(arquivos: Arquivos) -> dict[str, str]:
    """O id da versão correta → o texto dela com o subtítulo reposto."""
    por_id = {o.trecho_novo: o for o in todas_as_origens(arquivos) if o.origem == "versao_correta"}
    return {
        o.causa: f"{_subtitulo(o.texto_novo)}\n\n{por_id[o.causa].texto_novo}"
        for o in todas_as_origens(arquivos)
        if o.origem == "subtitulo" and o.causa in por_id
    }


def _quem_escreveu(banco: elementos.Banco, trecho: str | None) -> OrigemExemplo:
    """O texto que volta continua sendo de quem o escreveu; o da troca, do responsável."""
    exemplo = banco.exemplo(trecho) if trecho is not None else None
    if exemplo is None:
        return "pessoa"
    return exemplo.origem or "ia_forte"  # os gravados antes do brief 043 são da conferência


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
        quem: OrigemExemplo = _quem_escreveu(banco, origem.restaura)
        if origem.origem == "correcao":
            quem = "ia_local" if origem.quem == "local" else "ia_forte"
        if quem != "pessoa" and banco.normas.bloqueadas(parte.texto):
            return  # brief 047: versão antiga da IA com norma fora da lista não vira exemplo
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
    if not _usado_de_novo(origem, banco):
        if falta(novo_id, "criado"):
            _evento(banco, novo_id, "criado", rodada, caso, numero, servicos)
        herdado = banco.atribuicao(antigo)
        if herdado is not None and banco.atribuicao(novo_id) is None:
            banco.registrar(
                herdado.model_copy(
                    update={"exemplo": novo_id, "versao": numero, "quando": servicos.relogio()}
                )
            )
    if origem.origem in SEM_IA:
        _manter_aprovacao(origem, servicos, banco, falta)
        if origem.origem == "enderecamento":
            return
    if origem.origem == "versao_correta":
        if falta(novo_id, "aprovado_pelo_responsavel"):
            _evento(
                banco,
                novo_id,
                "aprovado_pelo_responsavel",
                rodada,
                caso,
                numero,
                servicos,
                so_esta=origem.so_esta_peticao,
            )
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
                so_esta=origem.so_esta_peticao,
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
    """Brief 043: a aprovação já aplicada ao endereçamento antigo passa para a fórmula.
    Brief 054: no desfazer e no refazer, passa a do trecho que volta."""
    rodada, caso, novo_id = origem.rodada, origem.caso, origem.trecho_novo
    antes = origem.restaura or origem.trecho_antigo
    ultima = banco.ultimas_decisoes().get((antes, rodada, caso))
    aprovado = ultima is not None and ultima.evento == "aprovado_pelo_responsavel"
    if ultima is not None and aprovado and falta(novo_id, "aprovado_pelo_responsavel"):
        numero, so = origem.numero, ultima.so_esta_peticao
        _evento(
            banco,
            novo_id,
            "aprovado_pelo_responsavel",
            rodada,
            caso,
            numero,
            servicos,
            so_esta=so,
        )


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


def _versoes_corretas(arquivos: Arquivos) -> list[OrigemVersao]:
    """Brief 043: a que o responsável já trocou por outra, ou pela fórmula do
    endereçamento, não é modelo para ninguém. Brief 059: nem a que ele escreveu só para a
    petição dela, que ainda tira de modelo a que ela trocou."""
    todas = todas_as_origens(arquivos)
    lidas = [o for o in todas if o.origem == "versao_correta"]
    # Brief 054: a troca de forma por cima dela não a tira de modelo.
    trocadas = {
        (o.rodada, o.caso, o.trecho_antigo)
        for o in todas
        if o.origem in ("versao_correta", "enderecamento")
    }
    da_base = [
        o
        for o in lidas
        if (o.rodada, o.caso, o.trecho_novo) not in trocadas and not o.so_esta_peticao
    ]
    return sorted(
        # Brief 046: e as escritas nas petições da fábrica, que não têm versão nova.
        [*da_base, *revisao_fabrica.versoes_corretas(arquivos)],
        key=lambda o: (o.data, o.causa),
    )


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


def todos_os_trechos(arquivos: Arquivos, banco: elementos.Banco) -> list[Alvo]:
    todos: list[Alvo] = []
    for rodada, ficha in peticoes(arquivos):
        _, lista = blocos_atuais(arquivos, rodada, ficha.id, banco)
        todos += [Alvo(rodada, ficha, b) for b in lista]
    return todos


def todas_as_origens(arquivos: Arquivos) -> list[OrigemVersao]:
    return [
        arquivos.ler_json(c, OrigemVersao)
        for c in arquivos.listar(PASTA_BASE, "*/versoes/*_r*.json")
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
            guardrails.guardrails_vigentes(arquivos), ficha.tipo, mapa_tipo, tipo, da_peticao
        )
    linhas += [
        f"- {c.id} ({revisao_trechos.NOMES_DOS_TIPOS[c.classificada.tipo]}): {c.classificada.texto}"
        for c in sorted(vigentes, key=lambda c: c.id)
    ] or ["(nenhuma)"]
    return "\n".join(linhas) + "\n"


def _caso(arquivos: Arquivos, caso: str) -> CasoBase:
    return base.caso_por_id(arquivos, caso)


def _conteudo(
    origem: Origem, alvo: Alvo, marcada: str, servicos: Servicos, normas: Sequence[str]
) -> str:
    linhas = [
        *_cabeca(origem, servicos.arquivos),
        *normas,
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


def partes_do_pedido(
    origem: Origem, alvo: Alvo, servicos: Servicos, normas: Sequence[str]
) -> dict[str, str]:
    """O pedido de reescrita de um trecho da petição-modelo. `normas` (brief 056): a seção
    com as que o trecho novo pode citar."""
    arquivos = servicos.arquivos
    rodada, ficha = alvo.rodada, alvo.ficha
    versao, lista = blocos_atuais(arquivos, rodada, ficha.id, elementos.Banco(arquivos))
    da_peticao = revisao_trechos.variantes_da_peticao(lista)
    return {
        "instrucoes": arquivos.ler_texto(INSTRUCAO),
        "estrutura": _estrutura(origem, ficha, servicos, da_peticao),
        "ficha": _caso(arquivos, ficha.id).model_dump_json(indent=2),
        "conteudo": _conteudo(origem, alvo, versao.marcada, servicos, normas),
    }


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
        self._peticoes: dict[tuple[str, str], int] = {}

    def _da_peticao(self, alvo: Alvo) -> int:
        """Os caracteres da petição e da ficha."""
        chave = (alvo.rodada, alvo.ficha.id)
        if chave not in self._peticoes:
            arquivos = self.servicos.arquivos
            marcada = versao_atual(arquivos, *chave).marcada
            caso = _caso(arquivos, alvo.ficha.id)
            self._peticoes[chave] = len(marcada) + len(caso.model_dump_json(indent=2))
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

    def custo(self, origem: Origem, alvos: Sequence[Alvo], normas: Sequence[str] = ()) -> int:
        cabeca = len("\n".join(_cabeca(origem, self.servicos.arquivos))) if alvos else 0
        cabeca += len("\n".join(normas))
        total = 0
        for alvo in alvos:
            caracteres = (
                self._instrucao
                + cabeca
                + self._estrutura(origem, alvo)
                + self._da_peticao(alvo)
                + 3 * len(alvo.bloco.texto)  # com o texto recusado, no segundo pedido
            )
            olhar = _custo_de(self.servicos, TAREFA, caracteres, RespostaAtualizacao)
            total += PEDIDOS_AO_AGENTE * TENTATIVAS * olhar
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
    fora: list[str] = field(default_factory=list)  # brief 054: o que não está no alcance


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


def registrar_olhado(
    causa: str,
    alvo: Alvo,
    situacao: str,
    justificativa: str,
    motivo: str,
    versao: int | None,
    servicos: Servicos,
    andamento: Andamento,
) -> AtualizacaoTrecho:
    """A linha do trecho olhado numa petição-modelo."""
    feita = _registrar(
        servicos.arquivos,
        andamento,
        AtualizacaoTrecho.model_validate(
            {
                "origem": causa,
                "rodada": alvo.rodada,
                "caso": alvo.ficha.id,
                "trecho": alvo.bloco.trecho,
                "situacao": situacao,
                "justificativa": justificativa,
                "motivo": motivo,
                "versao": versao,
                "quando": servicos.relogio(),
            }
        ),
    )
    return feita


@dataclass(frozen=True)
class TrocaNoModelo:
    """O trecho novo já posto na petição-modelo, com o que o programa achou; nada gravado."""

    nova: str  # a petição inteira, com os marcadores
    exemplo: ExemploElemento
    programa: ResultadoProgramaBase | None  # None: a estrutura mudou, e nada foi conferido
    achados: list[str]


def trocar_no_modelo(
    origem: Origem, alvo: Alvo, texto: str, servicos: Servicos, quem: QuemRespondeu = "api"
) -> TrocaNoModelo:
    """O que o programa exige do trecho que uma IA, a da API ou a local, escreveu."""
    banco = elementos.Banco(servicos.arquivos)
    rodada, ficha = alvo.rodada, alvo.ficha
    versao, lista = blocos_atuais(servicos.arquivos, rodada, ficha.id, banco)
    valem = {b.parte: b for b in lista}  # a troca não muda o elemento nem a variante
    escreveu: OrigemExemplo = "ia_local" if quem == "local" else "ia_forte"
    nova, exemplo = _trocar(servicos, banco, ficha, rodada, versao, alvo.bloco, texto, escreveu)
    if not _mesma_estrutura(versao.marcada, nova):
        achado = "o trecho novo mudou as partes da petição (título ## ou marcador)"
        return TrocaNoModelo(nova, exemplo, None, [achado])
    antes = base.regras_do_programa(versao.marcada, ficha.tipo, servicos, valem)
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
    return TrocaNoModelo(nova, exemplo, depois, novas)


def gravar_no_modelo(
    origem: Origem,
    alvo: Alvo,
    trocada: TrocaNoModelo,
    justificativa: str,
    servicos: Servicos,
    andamento: Andamento,
) -> AtualizacaoTrecho:
    """A versão nova da petição-modelo, que aparece em "Atualizados pelo agente"."""
    rodada, ficha, exemplo = alvo.rodada, alvo.ficha, trocada.exemplo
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
        justificativa=justificativa,
        avisos=[],
        data=servicos.relogio(),
        quem="local" if exemplo.origem == "ia_local" else "api",
    )
    _gravar_versao(servicos.arquivos, origem_versao, trocada.nova)
    _completar(origem_versao, servicos, elementos.Banco(servicos.arquivos))
    andamento.trocas.append(origem_versao)
    andamento.avisos += revisao_trechos.atualizar_pasta(rodada, ficha.id, servicos)
    numero = origem_versao.numero
    return registrar_olhado(
        origem.id, alvo, "atualizado", justificativa, "", numero, servicos, andamento
    )
