"""O mapa de uma petição: o que cada número é, conferido pelo programa (brief 060, seções 2 a 6).

O texto do banco não muda. O mapa guarda as posições, e `texto_com_campos` monta, na hora, o
texto que o agente recebe.
"""

from __future__ import annotations

import datetime
import hashlib
import json
import re
from collections import Counter
from collections.abc import Collection, Iterator, Mapping, Sequence
from dataclasses import dataclass

from campos import contas
from campos.candidatos import Buscador
from campos.formatos import (
    DEPENDE,
    Campo,
    Candidato,
    Config,
    ContaFora,
    Fica,
    ItemDoPedido,
    Mapa,
    MapaRespondido,
    NomeDoModelo,
    Ocorrencia,
    PapelNaPeticao,
    Resumo,
)
from fabrica import acervo, atualizacao, elementos
from fabrica.comum import cerca
from fabrica.comum.formatos import ParteDoPedido
from fabrica.conferencia import citacoes
from fabrica.estado import Servicos

POR_EXTENSO = " POR EXTENSO"
NOME_DE_CAMPO = re.compile(r"\[[^\[\]\n]*[^\W\d_][^\[\]\n]*\]")
# Algarismo, só o que distingue um dado do outro: "[DATA DO 2º CONTRATO]", "[PARCELA 3]" e, no
# meio do nome, "[ALUGUEL DO GALPÃO 1 NO PERÍODO]" (brief 065).
_PALAVRA = r"(?:[A-ZÀ-Ýºª][A-ZÀ-Ýºª./-]*|\d{1,2}[ºª])"
_FORMATO = re.compile(rf"\[{_PALAVRA}(?: (?:{_PALAVRA}|\d{{1,2}}))*(?: POR EXTENSO)?\]")
# O que o programa tira do nome antes de conferir (brief 065).
_SOBRA_NO_NOME = re.compile(
    r",|R\$|\b(?:D[OA]\s+)?ART(?:\.\s*|\s+)\d+(?:\.\d{3})*[º°ª]?(?:-[A-Z]\b)?"
)
_PAPEL = re.compile(r"[a-z]+(?:_[a-z]+)*")
_ARTIGO = re.compile(r"(?i)\barts?\.|\bartigos?\b|§|\bincisos?\b")
_ENTRE_SINAIS = re.compile(r"[^\s+−×÷=](?:[^+−×÷=]*[^\s+−×÷=])?")
_O_QUE_E = {
    "reais": "valor em reais",
    "percentual": "percentual",
    "data": "data",
    "ano": "ano",
    "quantidade": "quantidade",
}
# O que a ficha traz para o controle da fábrica, e não sobre o caso.
_FORA_DA_FICHA = frozenset(
    {"id", "elementos", "versao_catalogo", "lote", "situacao", "rodada", "versao_aprovada"}
)


class Recusada(Exception):
    """A resposta não passou na conferência. O texto diz por quê, para o reenvio."""


def impressao(texto: str) -> str:
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def _chave(nome: str) -> str:
    return citacoes.igualar(nome)


def frases_com_numero(texto: str, candidatos: Sequence[Candidato]) -> str:
    """A impressão das frases que têm candidato, na ordem em que aparecem."""
    frases = [
        texto[inicio:fim].strip()
        for inicio, fim in citacoes._frases(texto)
        if any(inicio <= c.inicio < fim for c in candidatos)
    ]
    return impressao(json.dumps(frases, ensure_ascii=False))


# --- o pedido ---------------------------------------------------------------------------------


def montar_item(
    id_: str,
    versao: int,
    texto: str,
    candidatos: Sequence[Candidato],
    dependem: Collection[str],
) -> ItemDoPedido:
    return ItemDoPedido(
        id=id_,
        versao=versao,
        regra=Buscador.regra,
        sha256=impressao(texto),
        texto=texto,
        candidatos=list(candidatos),
        dependem=list(dependem),
    )


def _com_as_marcas(texto: str, candidatos: Sequence[Candidato]) -> str:
    partes, onde = [], 0
    for c in candidatos:
        partes += [texto[onde : c.fim], f"⟨{c.numero}⟩"]
        onde = c.fim
    return "".join([*partes, texto[onde:]])


def _na_tabela(texto: str, c: Candidato) -> str:
    """Brief 061: o número em célula de tabela vai com o título da coluna e a linha."""
    comeco = texto.rfind("\n", 0, c.inicio) + 1
    linha = texto[comeco:].partition("\n")[0]
    if not linha.lstrip().startswith("|"):
        return ""
    titulos = linha
    for anterior in reversed(texto[:comeco].splitlines()):
        if not anterior.lstrip().startswith("|"):
            break
        titulos = anterior
    colunas = titulos.split("|")
    qual = texto[comeco : c.inicio].count("|")
    titulo = colunas[qual].strip() if qual < len(colunas) else ""
    return f"; coluna: {titulo or 'sem título'}; linha: {linha.strip()}"


def _em_linha(texto: str, c: Candidato) -> str:
    por_extenso = ", por extenso" if c.extenso else ""
    return f"{c.numero} = {c.texto} ({_O_QUE_E[c.tipo]}{por_extenso}{_na_tabela(texto, c)})"


def texto_do_pedido(item: ItemDoPedido, ficha: str, motivo: str = "") -> str:
    """Uma petição, com o que é material entre as marcas da fábrica."""

    def parte(titulo: str, nome: str, texto: str) -> str:
        cercada = ParteDoPedido.model_validate({"nome": nome, "texto": texto})
        return f"{titulo}:\n{cerca.texto_da_parte(cercada)}"

    numeros = "\n".join(_em_linha(item.texto, c) for c in item.candidatos) or "(nenhum)"
    partes = [
        f"# Petição {item.id}",
        parte("Ficha", "ficha", ficha),
        parte("Texto", "conteudo", _com_as_marcas(item.texto, item.candidatos)),
        parte("Números", "trecho", numeros),
    ]
    if item.dependem:
        partes.append(parte("Campos que dependem", "trecho", "\n".join(item.dependem)))
    if motivo:
        partes.append(parte("Por que voltou", "motivo", motivo))
    return "\n\n".join(partes)


# --- a conferência da resposta ----------------------------------------------------------------


def _entre_colchetes(nome: str) -> str:
    limpo = nome.strip()
    return ("" if limpo.startswith("[") else "[") + limpo + ("" if limpo.endswith("]") else "]")


def _arrumado(nome: str) -> str:
    """Entre colchetes, sem vírgula, sem "R$", sem o artigo da lei e com um espaço só."""
    com = _entre_colchetes(nome)
    return f"[{' '.join(_SOBRA_NO_NOME.sub(' ', com[1:-1]).split())}]"


def com_os_nomes_arrumados(
    resposta: MapaRespondido, dependem: Collection[str] = ()
) -> MapaRespondido:
    """Briefs 064, seção 1, e 065, seção 4: o nome sem colchetes os recebe, e sai dele o que a
    conferência recusaria só pela forma. Na conta, só o que está inteiro entre dois sinais e é
    nome de um campo desta resposta: assim, um nome nunca é trocado dentro de outro mais longo.
    O nome de `dependem` já está no texto da petição, e fica como ela o escreve."""
    nomes = {_arrumado(c.nome) for c in resposta.campos}

    def na_conta(m: re.Match[str]) -> str:
        nome = _arrumado(m[0])
        return nome if nome in nomes else m[0]

    def no_papel(campo: str) -> str:
        escrito = _entre_colchetes(campo)
        return escrito if escrito in dependem else _arrumado(campo)

    return resposta.model_copy(
        update={
            "campos": [
                c.model_copy(
                    update={
                        "nome": _arrumado(c.nome),
                        "conta": _ENTRE_SINAIS.sub(na_conta, c.conta),
                    }
                )
                for c in resposta.campos
            ],
            "papeis": [p.model_copy(update={"campo": no_papel(p.campo)}) for p in resposta.papeis],
        }
    )


def _ocorrencia(c: Candidato) -> Ocorrencia:
    return Ocorrencia(numero=c.numero, inicio=c.inicio, fim=c.fim, texto=c.texto)


def _erros_das_ocorrencias(item: ItemDoPedido, resposta: MapaRespondido) -> Iterator[str]:
    ditas = Counter(n for c in resposta.campos for n in c.ocorrencias)
    ditas.update(n for f in resposta.ficam for n in f.ocorrencias)
    existem = {c.numero for c in item.candidatos}
    if faltam := sorted(existem - set(ditas)):
        yield f"faltou dizer o que são os números {_lista(faltam)}"
    if repetidos := sorted(n for n, vezes in ditas.items() if vezes > 1 and n in existem):
        yield f"os números {_lista(repetidos)} aparecem mais de uma vez na resposta"
    if sobram := sorted(set(ditas) - existem):
        yield f"os números {_lista(sobram)} não existem nesta petição"


def _lista(numeros: Sequence[int]) -> str:
    return ", ".join(map(str, numeros))


def _erros_dos_campos(item: ItemDoPedido, resposta: MapaRespondido) -> Iterator[str]:
    por_numero = {c.numero: c for c in item.candidatos}
    no_texto = {_chave(n) for n in NOME_DE_CAMPO.findall(item.texto)}
    vezes = Counter(_chave(c.nome) for c in resposta.campos)
    valores: dict[str, tuple[str, str]] = {}
    for campo in resposta.campos:
        nome = campo.nome
        lidas = [por_numero[n] for n in campo.ocorrencias if n in por_numero]
        if not _FORMATO.fullmatch(nome):
            yield f"o nome {nome} não segue o formato: maiúsculas, entre colchetes, sem valor"
        if vezes[_chave(nome)] > 1:
            yield f"o nome {nome} foi dado a mais de um campo"
        if _chave(nome) in no_texto:
            yield f"o nome {nome} já está no texto da petição, para outro dado"
        if not lidas:
            yield f"o campo {nome} não tem número nenhum"
            continue
        distintos = {(c.tipo, c.valor) for c in lidas}
        if len(distintos) > 1:
            escritos = ", ".join(dict.fromkeys(c.texto for c in lidas))
            yield f"o campo {nome} junta valores diferentes: {escritos}"
        por_extenso = nome.endswith(f"{POR_EXTENSO}]")
        if any(c.extenso != por_extenso for c in lidas):
            yield (
                f"em {nome}, o número por extenso e o algarismo têm de ser dois campos: o de "
                "extenso leva o nome do outro mais POR EXTENSO"
            )
        valores[nome] = next(iter(distintos))
    for nome, valor in valores.items():
        base = nome.replace(f"{POR_EXTENSO}]", "]")
        if base != nome and valores.get(base, valor) != valor:
            yield f"o valor de {nome} não é o mesmo de {base}"


def _erros_do_resumo(resposta: MapaRespondido, config: Config) -> Iterator[str]:
    escritos = {
        "problema": [resposta.problema],
        "resumo": [resposta.resumo],
        "momento": [resposta.momento],
        "provas": resposta.provas,
    }
    for nome, textos in escritos.items():
        if not textos or not all(t.strip() for t in textos):
            yield f"{nome} está vazio"
            continue
        junto = "\n".join(textos)
        # Por extenso, passa: não identifica ninguém nem atrapalha a busca (brief 064).
        if re.search(r"\d|R\$|%", junto):
            yield f"{nome} traz número do caso"
        if re.search(r"[\[\]]", junto):
            yield f"{nome} traz campo entre colchetes"
        if _ARTIGO.search(junto):
            yield f"{nome} cita artigo de lei"
    if len(resposta.resumo) > config.tamanho_do_resumo:
        yield f"resumo passa de {config.tamanho_do_resumo} caracteres"


def papel_vale(papel: str, ordem: int) -> bool:
    return bool(_PAPEL.fullmatch(papel)) and ordem >= 1


def _erros_dos_papeis(item: ItemDoPedido, papeis: Sequence[PapelNaPeticao]) -> Iterator[str]:
    if sorted(p.campo for p in papeis) != sorted(item.dependem):
        yield "papeis tem de trazer, uma vez cada, os campos da lista Campos que dependem"
    for p in papeis:
        if not papel_vale(p.papel, p.ordem) or p.papel == DEPENDE:
            yield f"o papel de {p.campo} não serve: {p.papel}, ordem {p.ordem}"


def _contas(
    campos: Sequence[Campo], valores: Mapping[str, str], config: Config
) -> tuple[list[Campo], list[ContaFora]]:
    """Os campos com as contas que fecham, e as que saem, com o porquê."""
    fora: list[ContaFora] = []
    usa: dict[str, set[str]] = {}
    lidos = []
    for campo in campos:
        conta = campo.conta
        if conta is not None:
            porque = ""
            try:
                usa[campo.nome] = contas.nomes(conta, campo.nome)
                resultado = contas.calcular(conta, campo.nome, valores)
                if campo.nome not in valores:
                    porque = "o campo é uma data"
                elif contas.depende_de_si(campo.nome, usa):
                    porque = "o campo entra na própria conta"
                else:
                    dito = contas.numero(valores[campo.nome])
                    if abs(resultado - dito) > contas.numero(config.tolerancia_da_conta):
                        porque = (
                            f"a conta dá {contas.escrito(resultado)}, e o texto diz "
                            f"{contas.escrito(dito)}"
                        )
            except contas.ErroConta as erro:
                porque = str(erro)
            if porque:
                usa.pop(campo.nome, None)
                fora.append(ContaFora(campo=campo.nome, conta=conta, porque=porque))
                campo = campo.model_copy(update={"conta": None})
        lidos.append(campo)
    return lidos, fora


def conferir(
    item: ItemDoPedido,
    resposta: MapaRespondido,
    config: Config,
    modelo: NomeDoModelo,
    momento: datetime.datetime,
) -> Mapa:
    """O mapa, se a resposta passa na conferência; senão, `Recusada`, com todos os motivos."""
    resposta = com_os_nomes_arrumados(resposta, item.dependem)
    erros = [
        *_erros_das_ocorrencias(item, resposta),
        *_erros_dos_campos(item, resposta),
        *_erros_dos_papeis(item, resposta.papeis),
        *_erros_do_resumo(resposta, config),
    ]
    if erros:
        raise Recusada("; ".join(dict.fromkeys(erros)))
    por_numero = {c.numero: c for c in item.candidatos}
    valores: dict[str, str] = {}
    campos = []
    for c in resposta.campos:
        lidas = [por_numero[n] for n in sorted(c.ocorrencias)]
        if lidas[0].tipo != "data":
            valores[c.nome] = lidas[0].valor
        campos.append(
            Campo(
                nome=c.nome,
                exemplo=lidas[0].texto,
                tipo=lidas[0].tipo,
                ocorrencias=[_ocorrencia(x) for x in lidas],
                conta=c.conta.strip() or None,
            )
        )
    campos, fora = _contas(campos, valores, config)
    ficam = [
        Fica(**_ocorrencia(por_numero[n]).model_dump(), motivo=f.motivo)
        for f in resposta.ficam
        for n in f.ocorrencias
    ]
    mapa = Mapa(
        id=item.id,
        versao=item.versao,
        regra=item.regra,
        sha256=item.sha256,
        frases_sha256=frases_com_numero(item.texto, item.candidatos),
        campos=campos,
        ficam=sorted(ficam, key=lambda f: f.numero),
        contas_fora=fora,
        papeis=resposta.papeis,
        resumo=Resumo(
            problema=resposta.problema.strip(),
            resumo=resposta.resumo.strip(),
            momento=resposta.momento.strip(),
            provas=[p.strip() for p in resposta.provas],
        ),
        modelo=modelo,
        origem="api",
        data=momento,
    )
    if com_os_exemplos(texto_com_campos(item.texto, mapa), mapa) != item.texto:
        raise Recusada("com os exemplos de volta nos campos, o texto não é o da petição")
    return mapa


# --- o texto para o agente, e de volta --------------------------------------------------------


def _na_ordem(mapa: Mapa) -> list[tuple[Ocorrencia, str]]:
    todas = [(o, c.nome) for c in mapa.campos for o in c.ocorrencias]
    return sorted(todas, key=lambda x: x[0].inicio)


def texto_com_campos(texto: str, mapa: Mapa) -> str:
    partes, onde = [], 0
    for ocorrencia, nome in _na_ordem(mapa):
        partes += [texto[onde : ocorrencia.inicio], nome]
        onde = ocorrencia.fim
    return "".join([*partes, texto[onde:]])


def com_os_exemplos(texto: str, mapa: Mapa) -> str:
    """O caminho de volta: cada campo do mapa, na ordem, com o dado daquela ocorrência."""
    exemplos = iter([o.texto for o, _ in _na_ordem(mapa)])
    nomes = {c.nome for c in mapa.campos}
    return NOME_DE_CAMPO.sub(lambda m: next(exemplos, "") if m[0] in nomes else m[0], texto)


# --- a petição corrigida depois do mapa -------------------------------------------------------


def nas_posicoes_novas(
    mapa: Mapa,
    versao: int,
    texto: str,
    candidatos: Sequence[Candidato],
    dependem: Collection[str],
) -> Mapa | None:
    """O mesmo mapa no texto novo, sem IA, se as frases com número e a sequência delas não
    mudaram; senão, None, e a petição volta para a fila."""
    antigas = sorted(
        [*(o for c in mapa.campos for o in c.ocorrencias), *mapa.ficam], key=lambda o: o.numero
    )
    ditos = {_chave(c.nome) for c in mapa.campos}
    if (
        [o.texto for o in antigas] != [c.texto for c in candidatos]
        or frases_com_numero(texto, candidatos) != mapa.frases_sha256
        or not set(dependem) <= {p.campo for p in mapa.papeis}
        or any(_chave(n) in ditos for n in NOME_DE_CAMPO.findall(texto))
    ):
        return None
    onde = {c.numero: {"inicio": c.inicio, "fim": c.fim} for c in candidatos}
    return mapa.model_copy(
        update={
            "versao": versao,
            "sha256": impressao(texto),
            "campos": [
                c.model_copy(
                    update={
                        "ocorrencias": [o.model_copy(update=onde[o.numero]) for o in c.ocorrencias]
                    }
                )
                for c in mapa.campos
            ],
            "ficam": [f.model_copy(update=onde[f.numero]) for f in mapa.ficam],
            "papeis": [p for p in mapa.papeis if p.campo in set(dependem)],
            "origem": "posicoes",
        }
    )


# --- o banco ----------------------------------------------------------------------------------


@dataclass(frozen=True)
class Peticao:
    id: str
    versao: int
    area: str
    lote: str  # vazio fora dos lotes
    texto: str  # sem os marcadores de elemento
    ficha: str

    @property
    def sha256(self) -> str:
        return impressao(self.texto)

    @property
    def nomes(self) -> list[str]:
        return list(dict.fromkeys(NOME_DE_CAMPO.findall(self.texto)))


def _ficha(lida: Mapping[str, object]) -> str:
    do_caso = {k: v for k, v in lida.items() if k not in _FORA_DA_FICHA}
    return json.dumps(do_caso, ensure_ascii=False, indent=1)


def ler_banco(servicos: Servicos) -> tuple[dict[str, Peticao], list[str]]:
    """As petições na versão atual e, à parte, os avisos do que não deu para ler."""
    lido = acervo.ler(servicos)
    lotes: dict[str, str] = {}
    if servicos.lotes is not None and servicos.lotes.existe():
        lotes = {x["id"]: x["lote"] for x in acervo._csv(servicos.lotes.ler_bytes(acervo.INDICE))}
    peticoes = {}
    for p in lido.peticoes.values():
        lote, ficha = "", p.ficha
        if p.origem == acervo.BASE:
            rodada, caso = acervo.da_base(p.id)
            ficha = atualizacao._ficha(servicos.arquivos, rodada, caso).model_dump_json()
        elif p.origem == acervo.LOTES:
            lote = lotes[p.id]
            ficha = p.ficha_inteira  # brief 062: a corrigida, quando há
        peticoes[p.id] = Peticao(
            id=p.id,
            versao=p.numero,
            area=p.area,
            lote=lote,
            texto=elementos.sem_marcadores(p.texto),
            ficha=_ficha(json.loads(ficha)),
        )
    return peticoes, [*lido.avisos, *(f"{id_}: {motivo}" for id_, motivo in lido.fora)]
