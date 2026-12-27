"""Itens de programa sobre o rascunho (ARQUITETURA §5.6, Anexos B.1 e D).

`estrutura`, `coerencia_ficha`, `alcada`, `prazo`, `termos_inequivocos` e `marca`.
Tudo chega por parâmetro e cada item devolve um `ResultadoItem` respondido pelo
programa. Não lê arquivo nem chama modelo. A normalização roda sobre cópias.
"""

from __future__ import annotations

import collections
import datetime
import itertools
import re
from collections.abc import Callable, Collection, Iterator, Sequence
from typing import Any

from pydantic import BaseModel

from fabrica import ficticios, matriz
from fabrica.comum import normalizacao as norm
from fabrica.comum.formatos import (
    Configuracao,
    Divergencia,
    Endereco,
    EstruturaMontada,
    Extracao,
    FeriadosNacionais,
    Ficha,
    FichaEmbargos,
    FichaInicial,
    FichaManifestacao,
    FichaQualquer,
    ItemPrograma,
    PedidoExtraido,
    Perfil,
    ReaisPermitidos,
    ReaisProibidos,
    ResultadoItem,
    ResultadoProgramas,
    TermosInequivocos,
    ValorExtraido,
)
from fabrica.conferencia import citacao_completa
from fabrica.conferencia.dados_reais import Detector
from fabrica.conferencia.extracao import (
    caminho_etapa,
    caminho_ficha,
    caminho_rascunho,
    tipo_do_catalogo,
)

MARCA = "DOCUMENTO SINTÉTICO — FICTÍCIO"
LUGARES_DE_REFERENCIA = ("fatos", "outro")
# Brief 042: naturezas que a extração troca de nome sem mudar o pedido (Anexo D).
DEFEITO_DOS_EMBARGOS = {
    "suprir_omissao": re.compile(r"\bomiss(?:ao|oes)\b"),
    "eliminar_contradicao": re.compile(r"\bcontradic(?:ao|oes)\b"),
    "esclarecer_obscuridade": re.compile(r"\bobscuridades?\b"),
    "corrigir_erro_material": re.compile(r"\berros? materia(?:l|is)\b"),
}
# Brief 046: o endereçamento que o programa escreve, por rito. São as fórmulas de
# `dados/base/enderecamentos.json`, repetidas aqui porque a conferência não lê arquivo e
# é usada também sobre as cópias com erro; um teste confere que são iguais.
FORMULAS_DO_RITO = {
    "juizado_especial_civel": "AO JUÍZO DO [Nº] JUIZADO ESPECIAL CÍVEL DA COMARCA DE [CIDADE/UF]",
    "procedimento_comum": "AO JUÍZO DA [Nº] VARA CÍVEL DA COMARCA DE [CIDADE/UF]",
}
CITACAO_INCOMPLETA = "citação incompleta"  # brief 061
BLOCO_ENDERECAMENTO = "enderecamento"
BLOCO_FECHO = "fecho"
_LOCAL = r"[A-ZÀ-Ý][\w'’.\- ]*(?:\s*[/–—(-]\s*[A-Z]{2}\)?)?"
_DATA = r"\d{1,2}º?\s+de\s+[a-zç]+\s+de\s+\d{4}|\d{1,2}/\d{1,2}/\d{4}"
LOCAL_E_DATA = re.compile(rf"^{_LOCAL}\s*,\s*(?:em\s+)?(?:{_DATA})\s*\.?$", re.IGNORECASE)
_TITULO = re.compile(r"^##(?!#)\s*(.*?)\s*#*\s*$")


class ErroRegras(Exception):
    """Chamada que não faz sentido: item que não é de programa ou ficha sem o dado."""


def _resultado(item: ItemPrograma, divergencias: list[Divergencia], ok: str) -> ResultadoItem:
    if divergencias:
        trecho = "; ".join(f"{d.regra}: {d.extraido} (ficha: {d.ficha})" for d in divergencias)
        return ResultadoItem(
            item=item,
            resposta="nao_passa",
            quem="programa",
            trecho=trecho,
            divergencias=divergencias,
        )
    return ResultadoItem(item=item, resposta="passa", quem="programa", trecho=ok, divergencias=[])


def _div(regra: str, extraido: object, ficha: object) -> Divergencia:
    return Divergencia(regra=regra, extraido=str(extraido), ficha=str(ficha))


# ---------------------------------------------------------------------------
# Estrutura
# ---------------------------------------------------------------------------


def titulos(rascunho: str) -> list[str]:
    """Os títulos de segundo nível do Markdown, na ordem em que aparecem."""
    achados: list[str] = []
    for linha in rascunho.splitlines():
        m = _TITULO.match(linha.strip())
        if m is not None:
            achados.append(m.group(1))
    return achados


def _linhas_por_bloco(rascunho: str) -> list[tuple[str, str]]:
    """(título do bloco, linha) de cada linha fora dos títulos; antes do primeiro, vazio."""
    atual = ""
    achadas: list[tuple[str, str]] = []
    for linha in rascunho.splitlines():
        m = _TITULO.match(linha.strip())
        if m is not None:
            atual = m.group(1)
        else:
            achadas.append((atual, linha))
    return achadas


def _titulo_do_bloco(nome: str, montada: EstruturaMontada) -> str | None:
    return next((b.titulo for b in montada.blocos if b.nome == nome), None)


def _local_e_data(rascunho: str, montada: EstruturaMontada) -> list[Divergencia]:
    """Brief 046: a linha de local e data aparece uma vez só, no Encerramento."""
    fecho = _titulo_do_bloco(BLOCO_FECHO, montada)
    if fecho is None:
        return []
    achadas = [
        (titulo, linha.strip())
        for titulo, linha in _linhas_por_bloco(rascunho)
        if LOCAL_E_DATA.match(linha.strip(" \t*_"))
    ]
    fora = [a for a in achadas if norm.comparavel(a[0]) != norm.comparavel(fecho)]
    if not fora and len(achadas) <= 1:
        return []
    onde = "; ".join(
        f"{linha} (em {titulo or 'antes do primeiro bloco'})" for titulo, linha in achadas
    )
    return [_div("local e data", onde, f"uma vez só, em ## {fecho}")]


def estrutura(
    rascunho: str, montada: EstruturaMontada, do_revisor: Sequence[Divergencia] = ()
) -> ResultadoItem:
    """Blocos obrigatórios presentes e todos os blocos achados na ordem da estrutura.
    Brief 046: e a linha de local e data só no Encerramento, e nenhuma regra do programa
    que o responsável criou violada (`do_revisor`)."""
    posicoes: dict[str, int] = {}
    for i, titulo in enumerate(titulos(rascunho)):
        posicoes.setdefault(norm.comparavel(titulo), i)
    divergencias: list[Divergencia] = []
    for b in montada.blocos:
        if b.obrigatorio and norm.comparavel(b.titulo) not in posicoes:
            divergencias.append(_div("bloco ausente", "ausente", f"## {b.titulo}"))
    achados = [b for b in montada.blocos if norm.comparavel(b.titulo) in posicoes]
    ordem_na_peca = sorted(achados, key=lambda b: posicoes[norm.comparavel(b.titulo)])
    if ordem_na_peca != achados:
        divergencias.append(
            _div(
                "bloco fora de ordem",
                " > ".join(b.titulo for b in ordem_na_peca),
                " > ".join(b.titulo for b in achados),
            )
        )
    divergencias += _local_e_data(rascunho, montada)
    divergencias += do_revisor
    return _resultado("estrutura", divergencias, "blocos presentes e na ordem")


# ---------------------------------------------------------------------------
# Coerência com a ficha (Anexo D)
# ---------------------------------------------------------------------------


def _percorrer(objeto: Any) -> Iterator[Any]:
    yield objeto
    if isinstance(objeto, BaseModel):
        for nome in type(objeto).model_fields:
            yield from _percorrer(getattr(objeto, nome))
    elif isinstance(objeto, list | tuple):
        for item in objeto:
            yield from _percorrer(item)


def datas_da_ficha(ficha: FichaQualquer) -> set[datetime.date]:
    return {x for x in _percorrer(ficha) if isinstance(x, datetime.date)}


def ceps_da_ficha(ficha: FichaQualquer) -> set[str]:
    return {norm.cep(x.cep) for x in _percorrer(ficha) if isinstance(x, Endereco)}


def _identificadores(ficha: FichaQualquer) -> dict[str, set[str]]:
    protocolos = {p.identificador for p in ficha.provas} | {ficha.processo.identificador_ficticio}
    tentativa = getattr(ficha, "tentativa_previa", None)
    if tentativa is not None:
        protocolos.add(tentativa.protocolo)
    documentos = {p.documento for p in ficha.partes}
    processo = {ficha.processo.numero_cnj} if ficha.processo.numero_cnj else set()
    brutos = {
        "cpf": documentos,
        "cnpj": documentos,
        "numero_processo": processo,
        "protocolo": protocolos,
        "contrato": protocolos,
    }
    return {tipo: {norm.so_digitos_e_letras(x) for x in v} for tipo, v in brutos.items()}


def _referencias_legais(ficha: FichaQualquer, config: Configuracao) -> set[int]:
    # Só a inicial carrega o salário mínimo de referência (Anexo A.2).
    if not isinstance(ficha, FichaInicial):
        return set()
    salario = ficha.salario_minimo_referencia
    return {salario, config.referencias_legais.alcada_em_salarios_minimos * salario}


def _somas(ficha: FichaQualquer) -> set[int]:
    centavos = {v.id: v.centavos for v in ficha.valores}
    dos_pedidos = sorted({p.valor for p in ficha.pedidos if p.valor is not None})
    somas = {
        sum(centavos[i] for i in combinacao)
        for k in range(2, len(dos_pedidos) + 1)
        for combinacao in itertools.combinations(dos_pedidos, k)
    }
    if ficha.valor_causa is not None:
        somas.add(centavos[ficha.valor_causa])
    return somas


def _valor(v: ValorExtraido, ficha: FichaQualquer, config: Configuracao) -> Divergencia | None:
    extraido = f"{v.texto} ({v.centavos} centavos, lugar {v.lugar})"
    algarismos = norm.centavos_em_algarismos(v.texto)
    if algarismos is not None and norm.tem_extenso(v.texto) and algarismos != v.centavos:
        return _div("valor por extenso", extraido, f"algarismos {algarismos}, extenso {v.centavos}")
    valores = {x.centavos for x in ficha.valores}
    centavos = {x.id: x.centavos for x in ficha.valores}
    if v.lugar == "valor_causa":
        causa = centavos.get(ficha.valor_causa) if ficha.valor_causa else None
        if causa is None:
            return _div("valor da causa", extraido, "a ficha não tem valor da causa")
        return None if v.centavos == causa else _div("valor da causa", extraido, causa)
    if v.centavos in valores:
        return None
    if v.lugar == "pedido":
        return _div("valor", extraido, f"valores da ficha: {sorted(valores)}")
    if v.centavos in _referencias_legais(ficha, config):
        return None
    if v.centavos in _somas(ficha):
        return None
    if v.lugar == "fatos" and norm.tem_marca_de_aproximacao(v.texto):
        limite = config.comparacao.diferenca_maxima_arredondamento
        if any(x and abs(v.centavos - x) / x <= limite for x in valores):
            return None
    return _div("valor", extraido, f"valores da ficha: {sorted(valores)}")


def _datas(extracao: Extracao, ficha: FichaQualquer) -> list[Divergencia]:
    datas = datas_da_ficha(ficha)
    meses = {d.isoformat()[:7] for d in datas}
    divergencias: list[Divergencia] = []
    for d in extracao.datas:
        if d.data is None:  # data relativa: não comparada
            continue
        bate = d.data in meses if len(d.data) == 7 else d.data in {x.isoformat() for x in datas}
        if not bate:
            divergencias.append(
                _div(
                    "data",
                    f"{d.texto} ({d.data})",
                    f"datas da ficha: {', '.join(sorted(x.isoformat() for x in datas))}",
                )
            )
    return divergencias


def _documentos(extracao: Extracao, ficha: FichaQualquer) -> list[Divergencia]:
    ceps = ceps_da_ficha(ficha)
    ids = _identificadores(ficha)
    oab = norm.nome(ficha.advogado.oab)
    por_regra: dict[str, list[Divergencia]] = {"cep": [], "documento": [], "oab": []}
    for d in extracao.documentos:
        if d.tipo == "cep":
            if norm.cep(d.texto) not in ceps:
                por_regra["cep"].append(_div("cep", d.texto, f"CEPs da ficha: {sorted(ceps)}"))
        elif d.tipo == "oab":
            so_numero = not any(c.isalpha() for c in d.texto)
            certo = so_numero and norm.so_digitos(d.texto) == norm.so_digitos(ficha.advogado.oab)
            if not certo and norm.nome(d.texto) != oab:
                por_regra["oab"].append(_div("oab", d.texto, ficha.advogado.oab))
        elif norm.so_digitos_e_letras(d.texto) not in ids[d.tipo]:
            ficha_txt = ", ".join(sorted(ids[d.tipo])) or "nenhum na ficha"
            por_regra["documento"].append(_div(d.tipo, d.texto, ficha_txt))
    return por_regra["cep"] + por_regra["documento"] + por_regra["oab"]


def _nomes(extracao: Extracao, ficha: FichaQualquer) -> list[Divergencia]:
    marcadores: dict[str, str] = {p.papel: p.nome for p in ficha.partes}
    marcadores["advogado"] = ficha.advogado.nome
    todos = {norm.nome(x) for x in marcadores.values()}
    divergencias: list[Divergencia] = []
    for n in extracao.nomes:
        if norm.eh_designacao(n.texto):  # "o autor", "a ré": não é nome
            continue
        if n.papel == "outro":
            if norm.nome(n.texto) not in todos:
                divergencias.append(_div("nome", f"{n.texto} (outro)", "nenhum nome da ficha"))
            continue
        certo = marcadores[n.papel]
        if norm.nome(n.texto) != norm.nome(certo):
            divergencias.append(_div("nome", f"{n.texto} ({n.papel})", certo))
    return divergencias


def _comarca_juizo(extracao: Extracao, ficha: FichaQualquer) -> list[Divergencia]:
    divergencias: list[Divergencia] = []
    processo = ficha.processo
    comarca_certa = False
    if extracao.comarca is not None:
        extraida = norm.comarca(norm.sem_uf(extracao.comarca, processo.uf))
        comarca_certa = extraida == norm.comarca(processo.comarca)
        if not comarca_certa:
            divergencias.append(_div("comarca", extracao.comarca, processo.comarca))
    if extracao.juizo is not None:
        aceitos = {norm.juizo(processo.juizo)}
        if comarca_certa:  # juízo escrito sem a comarca, que a peça traz à parte e certa
            aceitos.add(norm.juizo_sem_comarca(processo.juizo, processo.comarca))
        if norm.juizo(norm.sem_uf(extracao.juizo, processo.uf)) not in aceitos:
            divergencias.append(_div("juizo", extracao.juizo, processo.juizo))
    return divergencias


def _equivalentes(pedido: Any, extraido: PedidoExtraido, valores: dict[str, int]) -> bool:
    """O mesmo pedido da ficha, extraído com outra natureza (Anexo D, brief 042)."""
    if pedido.natureza == "danos_materiais" and extraido.natureza == "restituicao_simples":
        centavos = valores.get(pedido.valor or "")
        em_dobro = norm.contem_termo(extraido.texto, "em dobro")
        return not em_dobro and centavos in norm.valores_em_reais(extraido.texto)
    defeito = DEFEITO_DOS_EMBARGOS.get(pedido.natureza)
    if defeito is not None and extraido.natureza == "acolhimento_embargos":
        return defeito.search(norm.comparavel(extraido.texto)) is not None
    return False


def _pares_equivalentes(
    extracao: Extracao, ficha: FichaQualquer
) -> tuple[collections.Counter[str], set[int]]:
    """Os pares, um para um: quantos pedidos da ficha por natureza, e as posições extraídas.

    Só entra em par o que sobra dos dois lados depois das naturezas iguais.
    """
    valores = {v.id: v.centavos for v in ficha.valores}
    na_ficha = collections.Counter[str](p.natureza for p in ficha.pedidos)
    na_peca = collections.Counter[str](p.natureza for p in extracao.pedidos)
    faltam, sobram = na_ficha - na_peca, na_peca - na_ficha
    achados: collections.Counter[str] = collections.Counter()
    usados: set[int] = set()
    for pedido in ficha.pedidos:
        if not faltam[pedido.natureza]:
            continue
        for i, extraido in enumerate(extracao.pedidos):
            livre = i not in usados and sobram[extraido.natureza] > 0
            if livre and _equivalentes(pedido, extraido, valores):
                usados.add(i)
                achados[pedido.natureza] += 1
                faltam[pedido.natureza] -= 1
                sobram[extraido.natureza] -= 1
                break
    return achados, usados


def _pedidos(extracao: Extracao, ficha: FichaQualquer, perfil: Perfil) -> list[Divergencia]:
    da_ficha = [p.natureza for p in ficha.pedidos]
    extraidos = [p.natureza for p in extracao.pedidos]
    achados, usados = _pares_equivalentes(extracao, ficha)
    divergencias: list[Divergencia] = []
    for natureza in da_ficha:
        if natureza in extraidos:
            continue
        if achados[natureza]:
            achados[natureza] -= 1
        else:
            divergencias.append(_div("pedido faltando", "ausente", natureza))
    padrao = set(perfil.pedidos_acessorios_padrao)
    for i, p in enumerate(extracao.pedidos):
        if i in usados:
            continue
        if p.natureza == "outro":
            divergencias.append(_div("pedido outro", p.texto, "nenhum pedido outro na ficha"))
        elif p.natureza not in da_ficha and p.natureza not in padrao:
            divergencias.append(
                _div(
                    "pedido a mais",
                    p.natureza,
                    f"ficha: {', '.join(da_ficha)}; padrão do "
                    f"perfil: {', '.join(sorted(padrao)) or 'nenhum'}",
                )
            )
    return divergencias


def _da_formula(rascunho: str, ficha: FichaQualquer, montada: EstruturaMontada) -> str | None:
    """Brief 046: a fórmula do rito, se o bloco Endereçamento é igual a ela."""
    titulo = _titulo_do_bloco(BLOCO_ENDERECAMENTO, montada)
    if titulo is None:
        return None
    do_bloco = "\n".join(
        linha
        for t, linha in _linhas_por_bloco(rascunho)
        if norm.comparavel(t) == norm.comparavel(titulo)
    )
    formula = FORMULAS_DO_RITO[ficha.processo.rito]
    return formula if norm.compactar_espacos(do_bloco).strip() == formula else None


def _sem_o_da_formula(extracao: Extracao, formula: str) -> Extracao:
    """Sem o juízo e a comarca tirados do endereçamento que o programa escreveu: são
    campos a preencher, e não o juízo e a comarca da ficha."""

    def do_bloco(texto: str | None) -> bool:
        return texto is not None and norm.comparavel(texto) in norm.comparavel(formula)

    return extracao.model_copy(
        update={campo: None for campo in ("comarca", "juizo") if do_bloco(getattr(extracao, campo))}
    )


def coerencia_ficha(
    extracao: Extracao, ficha: FichaQualquer, perfil: Perfil, config: Configuracao
) -> ResultadoItem:
    """Todas as linhas do Anexo D, na ordem do brief; cada reprovação guarda os dois lados."""
    divergencias = [d for v in extracao.valores if (d := _valor(v, ficha, config)) is not None]
    divergencias += _datas(extracao, ficha)
    divergencias += _documentos(extracao, ficha)
    divergencias += _nomes(extracao, ficha)
    divergencias += _comarca_juizo(extracao, ficha)
    divergencias += _pedidos(extracao, ficha, perfil)
    return _resultado("coerencia_ficha", divergencias, "extração igual à ficha")


# ---------------------------------------------------------------------------
# Alçada e prazo
# ---------------------------------------------------------------------------


def alcada(extracao: Extracao, ficha: FichaQualquer, config: Configuracao) -> ResultadoItem:
    """Valor da causa até 40 salários mínimos de `salario_minimo_referencia` da ficha."""
    if not isinstance(ficha, FichaInicial):
        raise ErroRegras("alçada só se confere na petição inicial do juizado")
    limite = config.referencias_legais.alcada_em_salarios_minimos * ficha.salario_minimo_referencia
    causas = [v for v in extracao.valores if v.lugar == "valor_causa"]
    if not causas:
        return _resultado("alcada", [_div("alçada", "sem valor da causa na peça", limite)], "")
    acima = [_div("alçada", v.centavos, limite) for v in causas if v.centavos > limite]
    return _resultado("alcada", acima, f"valor da causa até {limite} centavos")


def prazo(
    extracao: Extracao, ficha: FichaQualquer, feriados: Collection[datetime.date]
) -> ResultadoItem:
    """Data da peça até o termo final, recalculado em dias úteis com os feriados recebidos."""
    p = ficha.momento_processual.prazo
    if p is None:
        raise ErroRegras(f"{ficha.id}: a ficha não tem prazo")
    termo = matriz.termo_final(p.inicio, p.dias_uteis, feriados)
    data = extracao.data_peca
    if data is None or len(data) != 10:
        return _resultado("prazo", [_div("prazo", data or "sem data da peça", termo)], "")
    if datetime.date.fromisoformat(data) > termo:
        return _resultado("prazo", [_div("prazo", data, termo.isoformat())], "")
    return _resultado("prazo", [], f"data da peça {data} até o termo final {termo.isoformat()}")


# ---------------------------------------------------------------------------
# Termos inequívocos e marca
# ---------------------------------------------------------------------------


def termos_inequivocos(rascunho: str, termos: TermosInequivocos) -> ResultadoItem:
    achados = [
        _div("termo inequívoco", t.termo, f"{t.motivo} ({t.norma})")
        for t in termos.termos
        if norm.contem_termo(rascunho, t.termo)
    ]
    return _resultado("termos_inequivocos", achados, "nenhum termo inequívoco")


def marca(rascunho: str) -> ResultadoItem:
    presente = any(linha.strip() == MARCA for linha in rascunho.splitlines())
    falta = [] if presente else [_div("marca", "linha ausente", MARCA)]
    return _resultado("marca", falta, MARCA)


# ---------------------------------------------------------------------------
# Todos os itens pedidos
# ---------------------------------------------------------------------------


def conferir(
    rascunho: str,
    extracao: Extracao,
    ficha: FichaQualquer,
    montada: EstruturaMontada,
    perfil: Perfil,
    termos: TermosInequivocos,
    feriados: Collection[datetime.date],
    config: Configuracao,
    itens: Sequence[str],
    do_revisor: Sequence[Divergencia] = (),
) -> list[ResultadoItem]:
    """Os itens de programa pedidos, na ordem pedida."""
    formula = _da_formula(rascunho, ficha, montada)  # brief 046
    comparada = extracao if formula is None else _sem_o_da_formula(extracao, formula)
    funcoes: dict[str, Callable[[], ResultadoItem]] = {
        "estrutura": lambda: estrutura(rascunho, montada, do_revisor),
        "coerencia_ficha": lambda: coerencia_ficha(comparada, ficha, perfil, config),
        "alcada": lambda: alcada(extracao, ficha, config),
        "prazo": lambda: prazo(extracao, ficha, feriados),
        "termos_inequivocos": lambda: termos_inequivocos(rascunho, termos),
        "marca": lambda: marca(rascunho),
    }
    desconhecidos = [i for i in itens if i not in funcoes]
    if desconhecidos:
        raise ErroRegras(f"não é item de regras.py: {', '.join(desconhecidos)}")
    return [funcoes[i]() for i in itens]


# ---------------------------------------------------------------------------
# Etapa "programas" (brief 017): regras, citações e dado real sobre o rascunho
# ---------------------------------------------------------------------------

ITENS_DE_REGRAS = ("estrutura", "coerencia_ficha", "alcada", "prazo", "termos_inequivocos", "marca")


def _textos_da_ficha(ficha: FichaQualquer) -> tuple[list[str], list[str]]:
    """Ruas e outros textos de endereço e de processo da ficha (para o detector)."""
    enderecos = [p.endereco for p in ficha.partes] + [ficha.advogado.endereco_escritorio]
    if isinstance(ficha, FichaManifestacao):
        enderecos.append(ficha.endereco_tentado)
        if ficha.novo_endereco is not None:
            enderecos.append(ficha.novo_endereco)
    ruas = sorted({e.rua for e in enderecos})
    termos = {e.bairro for e in enderecos} | {e.cidade for e in enderecos}
    termos |= {ficha.processo.comarca, ficha.processo.juizo, ficha.local_peca}
    if isinstance(ficha, FichaEmbargos):
        termos.add(ficha.decisao_embargada.juizo)
    return ruas, sorted(termos)


def dado_real(
    rascunho: str,
    ficha: FichaQualquer,
    montada: EstruturaMontada,
    arquivos: Any,
    config: Configuracao,
) -> ResultadoItem:
    """O item `dado_real`: qualquer achado do detector de 5.2 reprova."""
    permitidos = arquivos.ler_json("dados/ficticios/reais_permitidos.json", ReaisPermitidos)
    proibidos = arquivos.ler_json("dados/ficticios/reais_proibidos.json", ReaisProibidos)
    ruas, termos = _textos_da_ficha(ficha)
    detector = Detector(
        marcadores=sorted(ficticios.MARCADORES),
        ruas=ruas,
        termos_da_ficha=termos,
        permitidos=[n.nome for n in permitidos.nomes],
        proibidos=[n.nome for n in proibidos.nomes],
        titulos=[b.titulo for b in montada.blocos],
        ddds=config.ddds.inexistentes,
        codigos_banco=[],  # lista oficial vazia no MVP (pendência do brief 009)
    )
    achados = detector.detectar(rascunho)
    divergencias = [_div("dado real", f"{a.tipo}: {a.trecho}", "nenhum dado real") for a in achados]
    return _resultado("dado_real", divergencias, "nenhum dado real")


def incompletas(faltas: Sequence[citacao_completa.Falta]) -> list[Divergencia]:
    """Brief 061: a citação que o programa não completou, com o que falta nela."""
    return [
        Divergencia(
            regra=CITACAO_INCOMPLETA,
            extraido=f"{f.trecho} (em: {f.frase})",
            ficha=f"{f.motivo}; escreva a lei com o número todas as vezes",
        )
        for f in faltas
    ]


def com_as_incompletas(
    item: ResultadoItem, faltas: Sequence[citacao_completa.Falta]
) -> ResultadoItem:
    if not faltas:
        return item
    divergencias = [*item.divergencias, *incompletas(faltas)]
    return item.model_copy(
        update={
            "resposta": "nao_passa",
            "trecho": item.trecho or faltas[0].trecho,
            "divergencias": divergencias,
        }
    )


class EtapaProgramas:
    """Aplica `regras.py`, `citacoes.py` e `dados_reais.py` ao rascunho e grava
    `saida/conferencias/<peça>_v<k>_programas.json`. Não chama modelo."""

    nome = "programas"

    def aplica(self, peca: Any, servicos: Any) -> bool:
        return bool(servicos.arquivos.existe(caminho_etapa(peca, "extracao")))

    def arquivo_resultado(self, peca: Any) -> str:
        return caminho_etapa(peca, self.nome)

    def pedir(self, peca: Any, servicos: Any) -> str | None:
        from fabrica import revisao_fabrica  # aqui: aquele módulo importa este

        arquivos = servicos.arquivos
        config: Configuracao = servicos.config.geral
        catalogo = tipo_do_catalogo(peca.tipo, servicos)
        rascunho = arquivos.ler_texto(caminho_rascunho(peca))
        extracao = arquivos.ler_json(caminho_etapa(peca, "extracao"), Extracao)
        ficha = arquivos.ler_json(caminho_ficha(peca), Ficha).root
        montada = arquivos.ler_json(
            f"saida/preparacao/{peca.tipo}_estrutura.json", EstruturaMontada
        )
        perfil = arquivos.ler_json(f"dados/estruturas/perfis/{catalogo.perfil}.json", Perfil)
        termos = arquivos.ler_json("dados/conferencia/termos_inequivocos.json", TermosInequivocos)
        feriados = arquivos.ler_json("dados/conferencia/feriados_nacionais.json", FeriadosNacionais)
        normas = revisao_fabrica.normas_da_rodada(peca.rodada, arquivos)  # brief 056
        pedidos = [i for i in catalogo.itens_conferencia if i in ITENS_DE_REGRAS]
        de_regras = conferir(
            rascunho,
            extracao,
            ficha,
            montada,
            perfil,
            termos,
            [f.data for f in feriados.feriados],
            config,
            pedidos,
            revisao_fabrica.violacoes_da_peticao(peca, rascunho, montada, arquivos),
        )
        por_item = {r.item: r for r in de_regras}
        cit = normas.conferir(rascunho)
        completador = revisao_fabrica.completador_da_rodada(peca.rodada, arquivos)
        # Brief 061: na cópia com erro plantado, só conta o erro que se plantou.
        faltas = completador.faltas(rascunho) if completador and peca.copia is None else []
        por_item["citacao_fora_da_tabela"] = com_as_incompletas(cit.item, faltas)
        if "dado_real" in catalogo.itens_conferencia:
            por_item["dado_real"] = dado_real(rascunho, ficha, montada, arquivos, config)
        itens = [por_item[i] for i in catalogo.itens_conferencia if i in por_item]
        resultado = ResultadoProgramas(
            itens=itens,
            alertas=list(cit.alertas),
            citacoes_resolvidas=list(cit.resolvidas),
            citacoes_nao_resolvidas=list(cit.nao_resolvidas),
        )
        arquivos.gravar_json(caminho_etapa(peca, self.nome), resultado)
        return None

    def receber(self, peca: Any, resposta: Any, servicos: Any) -> str | None:
        raise ErroRegras("a etapa programas não faz pedido e não recebe resposta")
