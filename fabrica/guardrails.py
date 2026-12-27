"""Os guardrails: as regras que valem para as próximas petições (brief 059).

| Arquivo                                         | O que guarda                             |
|-------------------------------------------------|------------------------------------------|
| `saida/correcoes/correcoes.jsonl`               | a regra como a IA a escreveu (`K0001`)   |
| `saida/correcoes/propostas_de_guardrail.jsonl`  | a tirada dos lotes (`G0001`)             |
| `saida/correcoes/guardrails.jsonl`              | o que o responsável decidiu de cada uma  |

Um guardrail só entra numa petição depois de aprovado. `guardrails_vigentes` é a única porta:
quem escreve e quem confere petição nova lê dali. Aprovar, corrigir e desligar não chama IA,
não muda petição e não propaga nada; a propagação de uma correção não espera a aprovação.
"""

from __future__ import annotations

import hashlib
import math
import re
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from typing import Literal

from fabrica import acervo, atualizacao, elementos, propagacao, revisao_trechos, variantes
from fabrica.comum.api_claude import ErroApi
from fabrica.comum.arquivos import Arquivos, ErroArquivo
from fabrica.comum.formatos import (
    ROTULO_POR_NOME,
    Correcao,
    CorrecaoClassificada,
    DecisaoGuardrail,
    ItemProposta,
    LeituraDosProblemas,
    ProblemaDeOrigem,
    PropostaDeGuardrail,
    PropostaDescartada,
    RespostaPropostas,
    TabelaNormas,
    TextosSugeridos,
)
from fabrica.conferencia import citacoes
from fabrica.estado import Servicos

__all__ = [
    "Cartao",
    "ErroGuardrails",
    "aviso_de_espera",
    "cartoes",
    "decidir",
    "esperam",
    "estimar",
    "guardrails_vigentes",
    "procurar",
]

DECISOES = "saida/correcoes/guardrails.jsonl"
PROPOSTAS = "saida/correcoes/propostas_de_guardrail.jsonl"
SUGERIDOS = "dados/guardrails/textos_sugeridos.json"
PROBLEMAS = "revisao_api/problemas_confirmados.csv"  # na pasta dos lotes
CABECALHO = ("id", "tipo", "item", "onde", "trecho", "problema")
DA_PETICAO = "peticao"
INSTRUCAO = "instrucoes/propor_guardrails.md"
TAREFA = "propor_guardrails"
RODADA = "guardrails"
VALE = "Vale para as próximas petições. As que já existem não mudam."
NAO_VALE = "Não vale mais para as próximas petições. As que já existem não mudam."
CONFIRA = "A IA citou esta norma. Confira antes de aprovar"
FORA_DA_LISTA = "Esta norma não está na lista conferida"

Acao = Literal["aprovar", "corrigir", "desligar", "ligar"]
Situacao = Literal["a_aprovar", "aprovado", "desligado"]


class ErroGuardrails(Exception):
    """Pedido que não faz sentido, ou leitura dos problemas que não serviu."""


# ---------------------------------------------------------------------------
# O que vale
# ---------------------------------------------------------------------------


def decisoes(arquivos: Arquivos) -> list[DecisaoGuardrail]:
    return arquivos.ler_linhas(DECISOES, DecisaoGuardrail)


def _ultimas(arquivos: Arquivos) -> dict[str, DecisaoGuardrail]:
    return {d.id: d for d in decisoes(arquivos)}


def leituras(arquivos: Arquivos) -> list[LeituraDosProblemas]:
    return arquivos.ler_linhas(PROPOSTAS, LeituraDosProblemas)


def propostas(arquivos: Arquivos) -> list[PropostaDeGuardrail]:
    return [p for lida in leituras(arquivos) for p in lida.propostas]


def _das_propostas(arquivos: Arquivos) -> list[Correcao]:
    """A proposta na forma de correção, para as portas que já leem correções. Os campos do
    trecho de origem não se aplicam: quem os pediria é a propagação, e a proposta não muda
    petição existente."""
    return [
        Correcao(
            id=p.id,
            data=lida.quando.date(),
            rodada=RODADA,
            trecho="",
            caso="B00",
            tipo_peca=p.tipo_peca or "peticao_inicial_jec",
            codigo=p.codigo or elementos.SEM_CODIGO,
            motivo="",
            classificada=CorrecaoClassificada(
                tipo=p.tipo,
                alcance=p.alcance,
                texto=p.texto,
                padrao_proibido="",
                formula_obrigatoria="",
                justificativa="",
            ),
            rebaixada="",
        )
        for lida in leituras(arquivos)
        for p in lida.propostas
    ]


def todos(arquivos: Arquivos) -> list[Correcao]:
    """Aprovados ou não, com o texto original."""
    return [*revisao_trechos.ler_correcoes(arquivos), *_das_propostas(arquivos)]


def com_o_texto(c: Correcao, texto: str) -> Correcao:
    return c.model_copy(update={"classificada": c.classificada.model_copy(update={"texto": texto})})


def guardrails_vigentes(arquivos: Arquivos) -> list[Correcao]:
    """Só os aprovados pelo responsável, com o texto aprovado."""
    ultimas = _ultimas(arquivos)
    return [
        com_o_texto(c, d.texto)
        for c in todos(arquivos)
        if (d := ultimas.get(c.id)) is not None and d.situacao == "aprovado"
    ]


def textos_aprovados(arquivos: Arquivos) -> dict[str, str]:
    """Id → o texto aprovado. A escrita e a conferência do caso difícil que resta o usam."""
    return {d.id: d.texto for d in _ultimas(arquivos).values() if d.situacao == "aprovado"}


def esperam(arquivos: Arquivos) -> int:
    decididos = _ultimas(arquivos)
    return sum(c.id not in decididos for c in todos(arquivos))


def aviso_de_espera(arquivos: Arquivos) -> str:
    """Vazio se nenhum espera. Ao abrir o ensaio ou a rodada; não bloqueia."""
    quantos = esperam(arquivos)
    if not quantos:
        return ""
    if quantos == 1:
        dito = "1 guardrail espera a sua aprovação e não vale nesta rodada"
    else:
        dito = f"{quantos} guardrails esperam a sua aprovação e não valem nesta rodada"
    return f"{dito}. Para aprovar, abra a aba Guardrails da página de revisão."


def normas_do_responsavel(servicos: Servicos) -> dict[str, list[str]]:
    """Id → as normas que o responsável escreveu no texto aprovado (brief 056). A que já
    estava no texto da IA não conta: aprovar o que ela escreveu não a põe na fábrica."""
    arquivos = servicos.arquivos
    aprovados = textos_aprovados(arquivos)
    mudados = [c for c in todos(arquivos) if aprovados.get(c.id, c.classificada.texto) != _texto(c)]
    if not mudados:
        return {}
    lotes, tabela = acervo.NormasDosLotes(servicos), citacoes.normas(arquivos).tabela
    achadas = {}
    for c in mudados:
        da_ia = {citacoes.chave_da_norma(n) for n in lotes.lidas(_texto(c))}
        achadas[c.id] = [
            citacoes.rotulo(n, tabela)
            for n in lotes.lidas(aprovados[c.id])
            if citacoes.chave_da_norma(n) not in da_ia
        ]
    return achadas


def _texto(c: Correcao) -> str:
    return c.classificada.texto


# ---------------------------------------------------------------------------
# O que o responsável decide
# ---------------------------------------------------------------------------


def decidir(id_: str, acao: str, texto: str, servicos: Servicos) -> list[str]:
    """Grava a decisão e devolve as normas novas que ela trouxe à fábrica. Repetir o que já
    está valendo não grava nada."""
    arquivos = servicos.arquivos
    c = next((x for x in todos(arquivos) if x.id == id_), None)
    if c is None:
        raise ErroGuardrails(f"{id_!r}: esse guardrail não existe")
    ultima = _ultimas(arquivos).get(id_)
    situacao: Situacao = ultima.situacao if ultima is not None else "a_aprovar"
    atual = ultima.texto if ultima is not None else _texto(c)
    pode: dict[str, tuple[Situacao, ...]] = {
        "aprovar": ("a_aprovar", "aprovado"),
        "corrigir": ("a_aprovar", "aprovado"),
        "desligar": ("a_aprovar", "aprovado", "desligado"),
        "ligar": ("desligado", "aprovado"),
    }
    if acao not in pode:
        raise ErroGuardrails(f"ação {acao!r}: aprovar, corrigir, desligar ou ligar")
    if situacao not in pode[acao]:
        raise ErroGuardrails(f"{id_}: não dá para {acao} o que está {situacao.replace('_', ' ')}")
    # A regra vai numa linha só no pedido: uma quebra poderia virar título ou outro item.
    novo = " ".join(texto.split()) if acao == "corrigir" else atual
    if not novo:
        raise ErroGuardrails("escreva o texto da regra")
    depois: Literal["aprovado", "desligado"] = "desligado" if acao == "desligar" else "aprovado"
    if (situacao, atual) == (depois, novo):
        return []
    arquivos.acrescentar_linha(
        DECISOES,
        DecisaoGuardrail(
            id=id_, situacao=depois, texto=novo, texto_anterior=atual, quando=servicos.relogio()
        ),
    )
    avisos: list[str] = []
    propagacao.acertar_normas(servicos, avisos.append)
    return avisos


# ---------------------------------------------------------------------------
# A aba
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class NormaCitada:
    norma: str
    diz: str
    fonte: str
    aviso: str  # vazio: a norma está na lista conferida


@dataclass(frozen=True)
class Cartao:
    id: str
    situacao: Situacao
    texto: str
    original: str  # o que a IA escreveu, quando o texto já foi corrigido
    sugerido: str
    onde_vale: str
    de_onde: str
    motivo: str
    uso: str
    normas: list[NormaCitada]
    problemas: list[ProblemaDeOrigem] = field(default_factory=list)


def _sugeridos(arquivos: Arquivos) -> dict[str, str]:
    if not arquivos.existe(SUGERIDOS):
        return {}
    return {s.id: s.texto for s in arquivos.ler_json(SUGERIDOS, TextosSugeridos).sugestoes}


def onde_vale(c: Correcao, arquivos: Arquivos) -> str:
    """Em português, sem o código do elemento."""
    alcance = c.classificada.alcance
    if alcance == "todas":
        return "em todas as petições"
    if alcance == "tipo_de_peca" or c.codigo == elementos.SEM_CODIGO:
        return f"nas petições do tipo {ROTULO_POR_NOME.get(c.tipo_peca, c.tipo_peca)}"
    nomes = {e.codigo: e.nome for e in elementos.ler_catalogo_gravado(arquivos).elementos}
    dito = _em_todos(nomes.get(c.codigo, ""))
    if alcance == "variante" and c.variante is not None:
        dito += f" do tipo “{variantes.nome_da_variante(arquivos, c.variante)}”"
    return dito


def _em_todos(nome: str) -> str:
    """ "Fundamentos jurídicos do pedido" → "em todos os fundamentos jurídicos"."""
    curto = nome.removesuffix(" do pedido")
    primeira = curto.split(" ")[0].lower()
    artigo = {"os": "todos os", "as": "todas as"}
    dito = next((a for fim, a in artigo.items() if primeira.endswith(fim)), "")
    if dito and not re.search(r" (?:[ea]|d[aeo]s?|à) ", curto):
        return f"em {dito} {curto[0].lower()}{curto[1:]}"
    return f"em todos os trechos de “{nome}”"


def _uso(c: Correcao) -> str:
    regra = c.classificada
    if regra.tipo == "orientacao_ao_redator":
        return "vai no pedido a quem escreve"
    if regra.tipo == "pergunta_ao_conferente":
        return "é perguntado a quem confere"
    if regra.padrao_proibido:
        return f"o programa procura por: {regra.padrao_proibido}"
    return f"o programa exige este texto: {regra.formula_obrigatoria}"


def _normas_do_texto(
    texto: str, original: str, lotes: acervo.NormasDosLotes, tabela: TabelaNormas
) -> list[NormaCitada]:
    da_ia = {citacoes.chave_da_norma(n) for n in lotes.lidas(original)}
    lista = {}
    for n in lotes.lidas(texto):
        fonte, diz = lotes.prova(n)
        dispositivo = citacoes.na_tabela(n, tabela)
        if dispositivo is not None:
            fonte, diz = dispositivo.fonte, dispositivo.assunto
        chave = citacoes.chave_da_norma(n)
        conferida = dispositivo is not None or lotes._linha_de(n) is not None
        aviso = "" if conferida else CONFIRA if chave in da_ia else FORA_DA_LISTA
        lista[chave] = NormaCitada(citacoes.rotulo(n, tabela), diz, fonte, aviso)
    return list(lista.values())


def cartoes(servicos: Servicos) -> list[Cartao]:
    """Primeiro os que esperam; depois os aprovados e, por fim, os desligados."""
    arquivos = servicos.arquivos
    ultimas, sugeridos = _ultimas(arquivos), _sugeridos(arquivos)
    das_propostas = {p.id: p for p in propostas(arquivos)}
    lotes, tabela = acervo.NormasDosLotes(servicos), citacoes.normas(arquivos).tabela
    lista = []
    for c in todos(arquivos):
        ultima, p = ultimas.get(c.id), das_propostas.get(c.id)
        texto = ultima.texto if ultima is not None else _texto(c)
        sugerido = sugeridos.get(c.id, "")
        if p is not None:
            quantas = len({x.peticao for x in p.problemas})
            de_onde = f"erro repetido em {quantas} petições dos lotes"
        else:
            de_onde = f"da sua correção na petição {c.caso} da rodada {c.rodada}"
        lista.append(
            Cartao(
                id=c.id,
                situacao=ultima.situacao if ultima is not None else "a_aprovar",
                texto=texto,
                original=_texto(c) if texto != _texto(c) else "",
                sugerido=sugerido if sugerido != texto else "",
                onde_vale=onde_vale(c, arquivos),
                de_onde=de_onde,
                motivo=c.motivo,
                uso=_uso(c),
                normas=_normas_do_texto(texto, _texto(c), lotes, tabela),
                problemas=p.problemas if p is not None else [],
            )
        )
    ordem = {"a_aprovar": 0, "aprovado": 1, "desligado": 2}
    return sorted(lista, key=lambda x: ordem[x.situacao])


# ---------------------------------------------------------------------------
# As regras tiradas dos erros repetidos nos lotes
# ---------------------------------------------------------------------------


def ler_problemas(servicos: Servicos) -> tuple[str, list[ProblemaDeOrigem]]:
    """O SHA-256 do arquivo e os problemas que vão à API: os das petições, sem os alarmes
    falsos. O número de cada um é o da ordem dele na petição."""
    if servicos.lotes is None or not servicos.lotes.existe():
        raise ErroGuardrails("a pasta dos lotes não existe")
    try:
        conteudo = servicos.lotes.ler_bytes(PROBLEMAS)
    except ErroArquivo as erro:
        raise ErroGuardrails(str(erro)) from None
    linhas = acervo._csv(conteudo)
    faltam = [x for x in CABECALHO if linhas and x not in linhas[0]]
    if faltam or not linhas:
        raise ErroGuardrails(f"{PROBLEMAS}: falta a coluna {', '.join(faltam) or 'de dados'}")
    fora = set(servicos.config.geral.guardrails.alarmes_falsos)
    contas: dict[str, int] = {}
    problemas = []
    for x in linhas:
        id_ = x["id"].strip()
        if x["onde"].strip() != DA_PETICAO or id_ in fora:
            continue
        contas[id_] = contas.get(id_, 0) + 1
        problemas.append(
            ProblemaDeOrigem(
                id=f"{id_}.{contas[id_]}",
                peticao=id_,
                tipo=x["tipo"].strip(),
                item=x["item"].strip(),
                trecho=x["trecho"].strip(),
                problema=x["problema"].strip(),
            )
        )
    return hashlib.sha256(conteudo).hexdigest(), problemas


def _elementos_do_mapa(arquivos: Arquivos) -> dict[str, str]:
    """Os que uma regra pode alcançar: código → nome, na ordem do mapa."""
    nomes = {e.codigo: e.nome for e in elementos.ler_catalogo_gravado(arquivos).elementos}
    codigos = dict.fromkeys(
        codigo
        for tipo in elementos.ler_mapa(arquivos).tipos
        for codigo in elementos.codigos_dos_blocos(tipo)
        if codigo != elementos.SEM_CODIGO
    )
    return {codigo: nomes.get(codigo, codigo) for codigo in codigos}


def _partes(problemas: Sequence[ProblemaDeOrigem], servicos: Servicos) -> dict[str, str]:
    arquivos, config = servicos.arquivos, servicos.config.geral.guardrails
    tipos = [t.tipo for t in elementos.ler_mapa(arquivos).tipos]
    aprovados = textos_aprovados(arquivos)
    existentes = [f"- {c.id}: {aprovados.get(c.id, _texto(c))}" for c in todos(arquivos)]
    estrutura = [
        f"Máximo de propostas: {config.maximo_de_propostas}",
        f"Mínimo de petições diferentes por proposta: {config.minimo_de_peticoes}",
        "",
        "## Tipos de peça",
        "",
        *(f"- {t}: {ROTULO_POR_NOME[t]}" for t in tipos),
        "",
        "## Elementos",
        "",
        *(f"- {codigo}: {nome}" for codigo, nome in _elementos_do_mapa(arquivos).items()),
        "",
        "## Regras que o escritório já tem",
        "",
        *(existentes or ["(nenhuma)"]),
        "",
    ]
    linhas = ["## Problemas confirmados", ""]
    for p in problemas:
        linhas += [
            f"### {p.id}",
            "",
            f"Tipo de petição: {p.tipo}",
            f"Item: {p.item}",
            f"Trecho: {p.trecho}",
            f"Problema: {p.problema}",
            "",
        ]
    return {
        "instrucoes": arquivos.ler_texto(INSTRUCAO),
        "estrutura": "\n".join(estrutura),
        "conteudo": "\n".join(linhas),
    }


@dataclass(frozen=True)
class EstimativaDaProcura:
    problemas: int
    peticoes: int
    provavel: int  # em milionésimos de centavo
    maximo: int
    ja_lido: bool  # este arquivo já foi pago: nada é pedido de novo
    impressao: str


def estimar(servicos: Servicos) -> EstimativaDaProcura:
    """O máximo conta o reenvio e o teto de saída; o provável, um envio com a saída suposta."""
    impressao, problemas = ler_problemas(servicos)
    peticoes = len({p.peticao for p in problemas})
    if _ja_lida(impressao, servicos.arquivos) is not None:
        return EstimativaDaProcura(len(problemas), peticoes, 0, 0, True, impressao)
    envio = atualizacao.custo_previsto(
        servicos, TAREFA, _partes(problemas, servicos), RespostaPropostas
    )
    gasto = servicos.gasto
    teto = gasto.tarefa(TAREFA).teto_saida_tokens
    suposta = min(servicos.config.geral.guardrails.saida_provavel_tokens, teto)
    da_saida = gasto.custo_previsto(gasto.previsto(TAREFA, 0))
    provavel = envio - math.floor(da_saida * (teto - suposta) / teto)
    return EstimativaDaProcura(
        len(problemas), peticoes, provavel, atualizacao.TENTATIVAS * envio, False, impressao
    )


def _ja_lida(impressao: str, arquivos: Arquivos) -> LeituraDosProblemas | None:
    return next(
        (x for x in leituras(arquivos) if x.impressao == impressao and not x.falha),
        None,
    )


def procurar(
    servicos: Servicos, avisar: Callable[[str], None] = lambda linha: None
) -> LeituraDosProblemas:
    """Um pedido à API com todos os problemas. As propostas entram a aprovar; nenhuma petição
    muda. O mesmo arquivo de problemas não é pago duas vezes."""
    arquivos = servicos.arquivos
    impressao, problemas = ler_problemas(servicos)
    ja = _ja_lida(impressao, arquivos)
    if ja is not None:
        avisar("este arquivo de problemas já foi lido: nada foi pedido de novo")
        return ja
    if not problemas:
        raise ErroGuardrails("o arquivo não tem problema de petição para ler")
    api = servicos.api_claude
    if api is None:
        raise ErroGuardrails(propagacao.SEM_CHAVE)
    partes = _partes(problemas, servicos)
    vez = 1 + sum(x.impressao == impressao for x in leituras(arquivos))
    peca = f"guardrails_{propagacao._impressao(partes['estrutura'] + partes['conteudo'])}"
    avisar(f"a API está lendo {len(problemas)} problemas")
    try:
        with propagacao.com_limite(servicos):
            caminho = api.gravar_pedido(RODADA, peca, vez, TAREFA, partes, RespostaPropostas)
            resposta, porque = propagacao._pedir(
                api, arquivos, caminho, RespostaPropostas, lambda r: True
            )
    except ErroApi as erro:
        raise ErroGuardrails(f"a API não respondeu: {erro}") from None
    boas, fora = (
        _conferir(resposta.propostas_de_guardrail, problemas, servicos)
        if resposta is not None
        else ([], [])
    )
    lida = LeituraDosProblemas(
        impressao=impressao,
        pedido=caminho,
        problemas=len(problemas),
        falha="" if resposta is not None else porque,
        propostas=boas,
        descartadas=fora,
        quando=servicos.relogio(),
    )
    arquivos.acrescentar_linha(PROPOSTAS, lida)
    if resposta is None:
        raise ErroGuardrails(f"nenhuma proposta: {porque}")
    avisar(f"{len(boas)} proposta(s) esperando a sua aprovação")
    for x in fora:
        avisar(f"descartada: {x.porque} — “{x.texto}”")
    return lida


def _conferir(
    itens: Iterable[ItemProposta], problemas: Sequence[ProblemaDeOrigem], servicos: Servicos
) -> tuple[list[PropostaDeGuardrail], list[PropostaDescartada]]:
    """O que o programa confere antes de a proposta chegar ao responsável."""
    arquivos = servicos.arquivos
    config = servicos.config.geral.guardrails
    por_id = {p.id: p for p in problemas}
    lotes = acervo.NormasDosLotes(servicos)
    ja_ditas = {citacoes.igualar(_texto(c)) for c in todos(arquivos)}
    ja_ditas |= {citacoes.igualar(x) for x in textos_aprovados(arquivos).values()}
    primeiro = 1 + len(propostas(arquivos))
    boas: list[PropostaDeGuardrail] = []
    fora: list[PropostaDescartada] = []
    for item in itens:
        texto = " ".join(item.texto.split())
        ids = list(dict.fromkeys(item.problemas))
        porque = (
            _defeito(item, texto, ids, por_id, servicos, lotes)
            or ("repete uma regra que já existe" if citacoes.igualar(texto) in ja_ditas else "")
            or (
                f"passa do máximo de {config.maximo_de_propostas} propostas"
                if len(boas) == config.maximo_de_propostas
                else ""
            )
        )
        if porque:
            fora.append(PropostaDescartada(texto=texto, porque=porque))
            continue
        ja_ditas.add(citacoes.igualar(texto))
        boas.append(
            PropostaDeGuardrail.model_validate(
                {
                    "id": f"G{primeiro + len(boas):04d}",
                    "texto": texto,
                    "tipo": item.tipo,
                    "alcance": item.onde_vale,
                    "tipo_peca": item.tipo_de_peca if item.onde_vale == "tipo_de_peca" else None,
                    "codigo": item.elemento if item.onde_vale == "elemento" else "",
                    "problemas": [por_id[i] for i in ids],
                }
            )
        )
    return boas, fora


def _defeito(
    item: ItemProposta,
    texto: str,
    ids: Sequence[str],
    por_id: dict[str, ProblemaDeOrigem],
    servicos: Servicos,
    lotes: acervo.NormasDosLotes,
) -> str:
    """Vazio, ou por que a proposta não serve."""
    arquivos = servicos.arquivos
    minimo = servicos.config.geral.guardrails.minimo_de_peticoes
    if not texto:
        return "o texto da regra está vazio"
    inexistentes = [i for i in ids if i not in por_id]
    if inexistentes:
        return f"cita problema que não existe: {', '.join(inexistentes)}"
    quantas = len({por_id[i].peticao for i in ids})
    if quantas < minimo:
        return f"o erro só aparece em {quantas} petições; o mínimo é {minimo}"
    if item.onde_vale == "elemento" and item.elemento not in _elementos_do_mapa(arquivos):
        return f"o elemento {item.elemento!r} não está no mapa"
    tipos = [t.tipo for t in elementos.ler_mapa(arquivos).tipos]
    if item.onde_vale == "tipo_de_peca" and item.tipo_de_peca not in tipos:
        return f"o tipo de peça {item.tipo_de_peca!r} não está no mapa"
    origem = "\n".join(f"{por_id[i].trecho}\n{por_id[i].problema}" for i in ids)
    alheias = _normas_de_fora(texto, origem, lotes, citacoes.normas(arquivos).tabela)
    if alheias:
        return f"cita norma que não está nos problemas de origem: {'; '.join(alheias)}"
    return ""


def _normas_de_fora(
    texto: str, origem: str, lotes: acervo.NormasDosLotes, tabela: TabelaNormas
) -> list[str]:
    na_origem = lotes.lidas(origem)
    chaves = {citacoes.chave_da_norma(n) for n in na_origem}
    leis = {n.diploma for n in na_origem if n.diploma is not None}
    fora = [
        citacoes.rotulo(n, tabela)
        for n in lotes.lidas(texto)
        if citacoes.chave_da_norma(n) not in chaves
        and not (n.artigo is None and n.diploma in leis)  # só o nome da lei já citada
    ]
    sem_lei = lotes._ler(texto).sem_lei - lotes._ler(origem).sem_lei
    return list(dict.fromkeys([*fora, *sorted(sem_lei)]))
