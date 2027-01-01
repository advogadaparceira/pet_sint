"""As petições no formato que o pandora_96 recebe (brief 052).

`python -m exportacao exportar` lê o banco, o mapa dos campos, a classificação dos parágrafos, a
lista de componentes e o relatório das normas, e grava uma pasta nova em `saida/exportacoes/`. Não
usa a API, o modelo local nem a internet, e não escreve no pandora_96. O texto da petição não muda.

Uma petição sai inteira ou não sai: cada motivo de recusa está em `MOTIVOS`, com o comando que o
resolve, quando há um. O formato está em `docs/contrato_exportacao_pandora_96_v2.md`.
"""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from collections import defaultdict
from collections.abc import Callable, Collection, Iterable, Iterator, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

from campos import Consulta
from campos.formatos import DEPENDE, Campo, Mapa, TipoDoNumero
from campos.mapa import NOME_DE_CAMPO
from conserto.api import Registro as RegistroDoConserto
from exportacao import classificacao, componentes, lista, normas
from exportacao.componentes import GRUPO_DA_MARCA, Componente, Dividida
from exportacao.modelos import DADOS, ModeloFormal, ler_modelos, modelo_do_componente
from exportacao.paragrafos import VERSAO_DA_REGRA
from fabrica import acervo, atualizacao, pendencia
from fabrica.acervo import BASE, LOTES, Peticao
from fabrica.comum.arquivos import Arquivos, ErroArquivo
from fabrica.comum.formatos import DesfechoBase, Modelo
from fabrica.estado import Servicos

RAMOS = "ramo_por_area.json"
FORA = "fora_da_exportacao.json"
EXEMPLOS = "exemplos_de_corte_v1.json"
NA_FONTE = "revisao_api/conferir_na_fonte.csv"
LISTA = "peticao"
AVISO_FONTES = "Ao gerar documento com este texto, mostre a fonte oficial de cada norma citada."
MOTIVOS = {
    1: "Está na lista das que ficam fora da exportação",
    2: "Tem erro confirmado que o conserto não resolveu",
    3: "Cita norma que a página oficial mostra que não existe",
    4: "Cita norma que não está no relatório das petições",
    5: "Não tem mapa de campos da versão atual",
    6: "Tem parágrafo sem classificação",
    7: "Tem trecho sem código",
    8: "Foi reprovada pelo responsável ou pela conferência da fábrica",
    9: "O arquivo não passou na conferência",
    10: "Espera a leitura do responsável ou a conferência na fonte",
}
COMANDOS = {
    4: "uv run python scripts/conferir_normas.py --peticoes --precedentes <arquivo.jsonl>",
    5: "uv run python -m campos tudo",
    6: "uv run python -m exportacao classificar --de {de}",
    10: "só saem com --lote-de-teste",
}
# O que falta ao número do mapa para ter a mesma palavra dos nomes de campo (`equivalencias`).
_DADO: dict[TipoDoNumero, str] = {
    "reais": "valor",
    "percentual": "numero",
    "data": "data",
    "ano": "data",
    "quantidade": "numero",
}


class ErroDaExportacao(Exception):
    """A exportação não pode começar; o texto diz por quê."""


# ---------------------------------------------------------------------------
# Os dados do brief
# ---------------------------------------------------------------------------


class RamoPorArea(Modelo):
    origem: str
    data: str
    areas: dict[str, Literal["privado", "publico"]]


class DeFora(Modelo):
    id: str
    motivo: str


class ForaDaExportacao(Modelo):
    origem: str
    data: str
    peticoes: list[DeFora]


def ler_ramos(pasta: Path = DADOS) -> dict[str, str]:
    return {**RamoPorArea.model_validate_json((pasta / RAMOS).read_text("utf-8")).areas}


def ler_fora(pasta: Path = DADOS) -> dict[str, str]:
    lidas = ForaDaExportacao.model_validate_json((pasta / FORA).read_text("utf-8"))
    return {x.id: x.motivo for x in lidas.peticoes}


@dataclass(frozen=True)
class ListaGravada:
    """A última lista de componentes gerada: o que sai junto com as petições."""

    caminho: str
    conteudo: bytes
    versao: str
    elementos: Mapping[str, Mapping[str, Any]]  # por código
    obrigatorios: Mapping[str, Collection[str]]  # por rótulo do tipo
    modelos: Collection[str]  # os ids


def ler_lista(arquivos: Arquivos) -> ListaGravada:
    gravadas = arquivos.listar(lista.EXPORTACOES, f"lista_*/{lista.ARQUIVO}")
    if not gravadas:
        raise ErroDaExportacao(
            "a lista de componentes ainda não foi gerada. Rode antes: "
            "uv run python -m exportacao lista"
        )
    conteudo = arquivos.ler_bytes(gravadas[-1])
    lida = json.loads(conteudo)
    return ListaGravada(
        gravadas[-1],
        conteudo,
        lida["versao"],
        {e["codigo"]: e for e in lida["elementos"]},
        {t["tipo"]: t["obrigatorios"] for t in lida["tipos_de_peca"]},
        {m["id"] for m in lida["modelos"]},
    )


# ---------------------------------------------------------------------------
# O arquivo de uma petição
# ---------------------------------------------------------------------------


def codigo_do_rito(rito: str) -> str | None:
    if rito.startswith("Juizado Especial Cível"):
        return "juizado_especial_civel"
    return "procedimento_comum" if re.match(r"Procedimento comum(?:\s*[,;]|\s*$)", rito) else None


def _subtitulo(texto: str) -> str | None:
    m = re.match(r"#{2,}\s+(.+)", texto)
    return m[1].strip() if m is not None else None


def escrever(dados: Mapping[str, Any], texto: str) -> str:
    """Cada valor é um JSON numa linha, que também é YAML."""
    linhas = [f"{nome}: {json.dumps(valor, ensure_ascii=False)}" for nome, valor in dados.items()]
    return "\n".join(["---", *linhas, "---", "", texto]) + "\n"


def ler_de_volta(conteudo: str) -> tuple[dict[str, Any], str]:
    linhas = conteudo.split("\n")
    fim = linhas.index("---", 1)
    campos = (linha.split(": ", 1) for linha in linhas[1:fim])
    return {n: json.loads(v) for n, v in campos}, "\n".join(linhas[fim + 1 :]).strip()


def _impressao(texto: str) -> str:
    return f"sha256:{hashlib.sha256(texto.encode('utf-8')).hexdigest()}"


class _Mapeado:
    """O mapa de uma petição, nas posições do texto exportado."""

    def __init__(self, consulta: Consulta, id_: str, mapa: Mapa, d: Dividida) -> None:
        do_mapa = consulta.peticoes[id_].texto
        # O texto do mapa não tem a marca que `dividir` põe na base.
        comeco = len(do_mapa) - len(do_mapa.lstrip())
        desvio = d.texto.find(do_mapa.strip()) - comeco
        self._texto = d.texto
        self._equivalencias = consulta.equivalencias
        self._papeis = {p.campo: p for p in mapa.papeis}
        self._ocorrencias: list[tuple[int, int, Campo]] = []
        for c in mapa.campos:
            for o in c.ocorrencias:
                inicio, fim = o.inicio + desvio, o.fim + desvio
                if inicio < 0 or d.texto[inicio:fim] != o.texto:
                    raise ErroDaExportacao(f"o mapa diz {o.texto!r} em {inicio}, e o texto não")
                if not any(x.inicio <= inicio and fim <= x.fim for x in d.componentes):
                    raise ErroDaExportacao(f"o campo {c.nome} não cabe num só componente")
                self._ocorrencias.append((inicio, fim, c))
        self._ocorrencias.sort(key=lambda x: x[0])

    def do_componente(self, c: Componente) -> tuple[list[dict[str, Any]], str]:
        """`trocar`, na ordem do texto, e o texto com os campos no lugar dos dados."""
        texto = self._texto[c.inicio : c.fim]
        achados: list[tuple[int, int, Campo | str]] = [
            (inicio - c.inicio, fim - c.inicio, campo)
            for inicio, fim, campo in self._ocorrencias
            if c.inicio <= inicio and fim <= c.fim
        ]
        partes, onde = [], 0
        for inicio, fim, campo in achados:
            assert isinstance(campo, Campo)
            partes += [texto[onde:inicio], campo.nome]
            onde = fim
        do_agente = "".join([*partes, texto[onde:]])
        achados += [(m.start(), m.end(), m[0]) for m in NOME_DE_CAMPO.finditer(texto)]
        trocar: dict[str, dict[str, Any]] = {}
        for inicio, fim, campo in sorted(achados, key=lambda x: x[0]):
            nome = campo.nome if isinstance(campo, Campo) else campo
            item = trocar.setdefault(nome, self._campo(campo))
            item["ocorrencias"].append({"inicio": inicio, "fim": fim, "texto": texto[inicio:fim]})
        return list(trocar.values()), do_agente

    def _campo(self, campo: Campo | str) -> dict[str, Any]:
        if isinstance(campo, Campo):
            return {
                "campo": campo.nome,
                "exemplo": campo.exemplo,
                "ocorrencias": [],
                "conta": campo.conta,
                "dado": _DADO[campo.tipo],
                "papel": None,
                "ordem": None,
            }
        e = self._equivalencias.get(campo)
        papel, ordem = (e.papel, e.ordem) if e is not None else (None, None)
        if papel == DEPENDE:
            dela = self._papeis.get(campo)
            papel, ordem = (dela.papel, dela.ordem) if dela is not None else (None, None)
        return {
            "campo": campo,
            "exemplo": "",
            "ocorrencias": [],
            "conta": None,
            "dado": e.dado if e is not None else None,
            "papel": papel,
            "ordem": ordem,
        }


# ---------------------------------------------------------------------------
# A conferência do próprio arquivo: as causas de recusa do pandora_96
# ---------------------------------------------------------------------------

_CONTROLE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
# O que o pandora_96 conta como citação: com o número, pela sigla ou pelo nome da lei.
_CITACAO = re.compile(
    r"(?i:\b(?:Lei|Decreto(?:-Lei)?)\s+n?[º°.]?\s*[\d.]+/\d{4}"
    r"|\bEmenda\s+Constitucional\s+n?[º°.]?\s*[\d.]+|\bEC\s+n?[º°.]?\s*[\d.]+/\d{4}"
    r"|\bTema\s+n?[º°.]?\s*[\d.]+|Súmula(?:\s+Vinculante)?\s+n?[º°.]?\s*[\d.]+"
    r"|\bC[óo]digo\s+(?:de\s+Processo\s+(?:Civil|Penal)|de\s+Defesa\s+do\s+Consumidor|Civil|Penal"
    r"|Tribut[áa]rio\s+Nacional|de\s+Tr[âa]nsito\s+Brasileiro)\b"
    r"|\bConstitui[çc][ãa]o\s+(?:Federal|da\s+Rep[úu]blica)\b"
    r"|\bConsolida[çc][ãa]o\s+das\s+Leis\s+do\s+Trabalho\b"
    r"|\bEstatuto\s+da\s+Crian[çc]a\s+e\s+do\s+Adolescente\b"
    r"|\bLei\s+Geral\s+de\s+Prote[çc][ãa]o\s+de\s+Dados\b)"
    r"|(?<!\w)(?:CPC|CDC|CLT|CPP|CTN|ECA|CTB|LINDB|LGPD)(?!\w)"
)


def _sem_cobertura(texto: str, trechos: Iterable[tuple[int, int]]) -> int | None:
    """A primeira posição com letra fora dos trechos, que já estão em ordem."""
    coberto = 0
    for inicio, fim in [*trechos, (len(texto), len(texto))]:
        fora = texto[coberto:inicio]
        if fora.strip():
            return coberto + len(fora) - len(fora.lstrip())
        coberto = fim
    return None


def _defeitos(dados: Mapping[str, Any], texto: str, areas: Collection[str]) -> Iterator[str]:
    normal = unicodedata.normalize("NFC", texto.lstrip("\ufeff"))
    normal = _CONTROLE.sub("", normal.replace("\r\n", "\n").replace("\r", "\n")).strip()
    if normal != texto:
        yield "o texto muda quando o pandora_96 o normaliza"
    if dados["source_metadata"]["texto_sha256"] != _impressao(texto):
        yield "o texto_sha256 não é o do texto"
    itens = dados["document_components"]["itens"]
    antes, ate = 0, 0
    for x in itens:
        onde = f"componente ({x['inicio']} a {x['fim']})"
        if not 0 <= x["inicio"] < x["fim"] <= len(texto):
            yield f"{onde}: posição fora do texto"
            return
        if x["inicio"] < antes:
            yield f"{onde}: fora de ordem"
        elif x["inicio"] < ate:
            yield f"{onde}: se sobrepõe ao anterior"
        antes, ate = x["inicio"], x["fim"]
        if x["grupo"] != GRUPO_DA_MARCA:
            for campo, artigo in (("codigo", "o"), ("nome", "o"), ("funcao", "a")):
                if not x[campo]:
                    yield f"{onde}: falta {artigo} {campo}"
        citacao = _CITACAO.search(texto, x["inicio"], x["fim"])
        if citacao is not None and not x["normas"]:
            yield f"{onde}: cita {citacao.group()!r} sem trazer a fonte"
    livre = _sem_cobertura(texto, [(x["inicio"], x["fim"]) for x in itens])
    if livre is not None:
        yield f"texto sem componente na posição {livre}"
    yield from _defeitos_dos_paragrafos(dados, texto, areas)


def _defeitos_dos_paragrafos(
    dados: Mapping[str, Any], texto: str, areas: Collection[str]
) -> Iterator[str]:
    itens = dados["document_components"]["itens"]
    anterior = (-1, -1)
    for p in dados["ready_paragraphs"]:
        inicio, fim = p["inicio"], p["fim"]
        onde = f"parágrafo ({inicio} a {fim})"
        if not 0 <= inicio < fim <= len(texto):
            yield f"{onde}: posição fora do texto"
            return
        if inicio < anterior[0] or fim < anterior[1] or (inicio, fim) == anterior:
            yield f"{onde}: fora de ordem"
        if texto[inicio:fim] != texto[inicio:fim].strip():
            yield f"{onde}: começa ou termina com espaço"
        if not any(x["inicio"] <= inicio and fim <= x["fim"] for x in itens):
            yield f"{onde}: não cabe num só componente"
        area = p["etiqueta"]["teorico"]["legal_category_2"]
        if area not in areas:
            yield f"{onde}: a área {area!r} não está na lista do pandora_96"
        anterior = (inicio, fim)
    livre = _sem_cobertura(texto, [(p["inicio"], p["fim"]) for p in dados["ready_paragraphs"]])
    if livre is not None:
        yield f"texto sem parágrafo na posição {livre}"


def conferir(dados: Mapping[str, Any], texto: str, areas: Collection[str]) -> str:
    """O primeiro defeito que faria o pandora_96 recusar o arquivo; vazio, se não há."""
    return next(_defeitos(dados, texto, areas), "")


# ---------------------------------------------------------------------------
# As petições
# ---------------------------------------------------------------------------


@dataclass
class Avaliada:
    """Uma petição e o que se decidiu dela. `motivos` vazio: ela sai, com este conteúdo."""

    id: str
    motivos: dict[int, str] = field(default_factory=dict)
    conteudo: str = ""
    version: int = 0
    texto_sha256: str = ""
    avisos: list[str] = field(default_factory=list)
    nao_provadas: dict[str, str] = field(default_factory=dict)  # norma → por quê
    revogadas: list[str] = field(default_factory=list)
    nao_identificadas: list[str] = field(default_factory=list)


class Exportador:
    """Tudo o que a exportação lê, uma vez só. Não grava nada."""

    def __init__(self, servicos: Servicos, lote_de_teste: bool, pasta: Path = DADOS) -> None:
        arquivos = servicos.arquivos
        self._servicos, self._lote_de_teste = servicos, lote_de_teste
        self.lista = ler_lista(arquivos)
        self._banco = acervo.ler(servicos)
        self.avisos = [
            *self._banco.avisos,
            *(f"{id_} ficou de fora do banco: {m}" for id_, m in self._banco.fora),
        ]
        self._consulta = Consulta(servicos)
        self._pendencias = self._consulta.pendencias()
        self._grupos = componentes.ler_grupos(arquivos)
        self._codigos = componentes.ler_codigos(pasta)
        self._perguntas = classificacao.ler_perguntas(dados=pasta)
        self._respostas = classificacao.Respostas(arquivos)
        self._a_mao = classificacao.ler_a_mao(pasta)
        self._modelos: list[ModeloFormal] = ler_modelos(pasta)
        self._ramos, self._fora = ler_ramos(pasta), ler_fora(pasta)
        self._leitor = normas.LeitorDasPeticoes(arquivos)
        self._montador = normas.Montador(servicos, self._leitor, pasta)
        achado = lista.ultimo_relatorio(arquivos, normas.DAS_PETICOES)
        self.relatorio = achado[0] if achado is not None else None
        self._conferidas = normas.por_chave(achado[1]) if achado is not None else {}
        if achado is None:
            self.avisos.append("Nenhum relatório das normas das petições foi achado.")
        self._sem_conserto = self._erros_sem_conserto()
        self._situacoes = pendencia.situacoes(arquivos)
        self._na_fonte = self._a_conferir_na_fonte()
        self._reprovadas = dict(self._as_reprovadas())
        self.commit = self._versao_do_programa()

    # --- o que impede ---------------------------------------------------------------------

    def _erros_sem_conserto(self) -> dict[str, list[str]]:
        ultimos: dict[tuple[str, str], str] = {}
        for r in RegistroDoConserto(self._servicos.arquivos.raiz).resultados():
            ultimos |= {(r.peticao, chave): estado for chave, estado in r.problemas.items()}
        achados: dict[str, list[str]] = defaultdict(list)
        for (id_, _), estado in ultimos.items():
            if estado in ("recusado", "precisa_de_norma"):
                achados[id_].append(estado)
        return achados

    def _a_conferir_na_fonte(self) -> set[str]:
        pasta = self._servicos.lotes
        try:
            linhas = acervo._csv(pasta.ler_bytes(NA_FONTE)) if pasta is not None else []
        except ErroArquivo:
            return set()
        return {x["id"] for x in linhas}

    def _as_reprovadas(self) -> Iterator[tuple[str, str]]:
        """As da base que o acervo não traz: ele só lê as aprovadas."""
        arquivos = self._servicos.arquivos
        for caminho in arquivos.listar(atualizacao.PASTA_BASE, "*/*_desfecho.json"):
            desfecho = arquivos.ler_json(caminho, DesfechoBase)
            rodada = caminho.split("/")[-2]
            id_ = f"{rodada}_{desfecho.id}"
            if atualizacao.reprovada_inteira(arquivos, rodada, desfecho.id):
                yield id_, "reprovada pelo responsável"
            elif desfecho.situacao == "descartada" and id_ not in self._banco.peticoes:
                yield id_, "descartada na conferência da fábrica"

    def _versao_do_programa(self) -> str | None:
        try:
            return self._servicos.arquivos._git("rev-parse", "HEAD").strip()
        except ErroArquivo:  # a pasta não é um repositório
            return None

    # --- a escolha e a avaliação ----------------------------------------------------------

    def escolher(self, de: str, ids: Collection[str]) -> list[str]:
        """As petições pedidas, na ordem do banco. `de`: base, lotes ou as duas."""
        das_origens = [p.id for p in self._banco.peticoes.values() if p.origem in (BASE, LOTES)] + [
            x for x in self._reprovadas if x not in self._banco.peticoes
        ]
        if desconhecidas := sorted(set(ids) - set(das_origens)):
            raise ErroDaExportacao(f"não estão no banco: {', '.join(desconhecidas)}")
        if ids:
            return [x for x in das_origens if x in ids]
        da_base = {x for x in das_origens if x in self._reprovadas or self._origem(x) == BASE}
        return [x for x in das_origens if de not in (BASE, LOTES) or (x in da_base) == (de == BASE)]

    def _origem(self, id_: str) -> str:
        return self._banco.peticoes[id_].origem

    def avaliar(self, id_: str) -> Avaliada:
        feita = Avaliada(id_)
        if id_ in self._fora:
            feita.motivos[1] = self._fora[id_]
            return feita
        if id_ in self._reprovadas:
            feita.motivos[8] = self._reprovadas[id_]
            return feita
        p = self._banco.peticoes[id_]
        if estados := self._sem_conserto.get(id_):
            quantos = [
                (estados.count("recusado"), "não consertado"),
                (estados.count("precisa_de_norma"), "à espera de norma"),
            ]
            feita.motivos[2] = ", ".join(f"{n} {nome}" for n, nome in quantos if n)
        d = componentes.dividir(p, self._grupos, self._codigos.get(id_))
        citadas = self._leitor.da_peticao(p, d)
        self._olhar_normas(feita, citadas)
        mapa = self._consulta.da_versao(self._consulta.peticoes[id_])
        if mapa is None:
            atual = self._consulta.peticoes[id_]
            pendente = self._pendencias.get((id_, atual.sha256))
            feita.motivos[5] = f"pendente: {pendente}" if pendente else "ainda não foi feito"
        classificada = classificacao.da_peticao(
            p, self._grupos, self._perguntas, self._respostas, self._a_mao
        )
        if classificada.faltam:
            porque = "; ".join(dict.fromkeys(x.motivo for x in classificada.faltam))
            feita.motivos[6] = f"{len(classificada.faltam)} parágrafos: {porque}"
        sem_codigo = [c for c in d.componentes if c.grupo != GRUPO_DA_MARCA and c.codigo is None]
        if sem_codigo:
            comecos = [" ".join(d.texto[c.inicio : c.fim].split())[:60] for c in sem_codigo]
            feita.motivos[7] = "; ".join(comecos)
        espera = self._espera_leitura(p)
        na_fonte = id_ in self._na_fonte
        if not self._lote_de_teste and (espera or na_fonte):
            porques = ["espera a leitura do responsável"] if espera else []
            feita.motivos[10] = "; ".join([*porques, *(["conferir na fonte"] if na_fonte else [])])
        if feita.motivos or mapa is None:
            return feita
        try:
            dados = self._dados(p, d, mapa, citadas, classificada, feita)
        except ErroDaExportacao as erro:
            feita.motivos[9] = str(erro)
            return feita
        meta = dados["source_metadata"]
        meta["leitura_humana"] = "pendente" if espera else "feita"
        if na_fonte:
            meta["conferir_na_fonte"] = True
        feita.conteudo = escrever(dados, d.texto)
        feita.version, feita.texto_sha256 = p.numero, meta["texto_sha256"]
        # Confere o que vai para o disco, e não o que se quis escrever.
        if defeito := conferir(*ler_de_volta(feita.conteudo), self._perguntas.areas):
            feita.motivos[9], feita.conteudo = defeito, ""
        return feita

    def _espera_leitura(self, p: Peticao) -> bool:
        if p.origem != BASE:
            return True
        return pendencia.a_revisar(self._situacoes, *acervo.da_base(p.id)) > 0

    def _olhar_normas(self, feita: Avaliada, citadas: Iterable[Iterable[normas.Citada]]) -> None:
        nao_existem: dict[str, None] = {}
        sem_relatorio: dict[str, None] = {}
        for c in (c for do_componente in citadas for c in do_componente):
            n = c.norma
            if not n.chave:
                feita.nao_identificadas += c.literais
                continue
            if n.chave not in self._conferidas:
                sem_relatorio[n.norma] = None
                continue
            situacao, linha = self._conferidas[n.chave]
            if situacao == normas.NAO_EXISTE:
                nao_existem[n.norma] = None
            elif situacao == normas.REVOGADA:
                feita.revogadas.append(linha.norma)
            elif situacao != normas.CONFIRMADA:
                feita.nao_provadas[linha.norma] = linha.motivo
        for motivo, quais in ((3, nao_existem), (4, sem_relatorio)):
            if quais:
                feita.motivos[motivo] = "; ".join(quais)

    # --- o arquivo ------------------------------------------------------------------------

    def _ficha(self, p: Peticao) -> dict[str, Any]:
        if p.origem == BASE:
            ficha = atualizacao._ficha(self._servicos.arquivos, *acervo.da_base(p.id))
            return ficha.model_dump(mode="json")
        lida: dict[str, Any] = json.loads(p.ficha_inteira)
        return lida

    def _dados(
        self,
        p: Peticao,
        d: Dividida,
        mapa: Mapa,
        citadas: list[list[normas.Citada]],
        classificada: classificacao.DaPeticao,
        feita: Avaliada,
    ) -> dict[str, Any]:
        ficha = self._ficha(p)
        tese, area, rito = (str(ficha.get(c) or "") for c in ("tese", "area", "rito"))
        if area not in self._ramos:
            feita.avisos.append(
                f"Área sem ramo: {area or '(vazia)'}. Acrescente-a em exportacao/dados/{RAMOS}."
            )
        modelo = self._perguntas.config.modelo
        campos: dict[str, Any] = {
            "document_title": f"{p.tipo}: {tese}" if tese else p.tipo,
            "petition_type": p.tipo,
            "legal_category_1": self._ramos.get(area),
            "legal_category_2": [area] if area else [],
            "legal_category_3": ficha.get("materia"),
            "language": "pt",
            "natureza_origem": "sintetico",
            "external_source": "pet_sint",
            "external_id": f"pet_sint:peca:{p.id}",
            "version": p.numero,
            "rito": rito,
            "rito_codigo": codigo_do_rito(rito),
            "polo": ficha.get("polo"),
            "tese": tese,
            **{
                c: ficha.get(c)
                for c in ("situacao_de_fato", "pedidos", "quando_usar", "quando_nao_usar")
            },
            "fatos_a_substituir": ficha.get("fatos_a_substituir"),
            "plain_language_summary": mapa.resumo.resumo,
            "problema": mapa.resumo.problema,
            "momento": mapa.resumo.momento,
            "provas": mapa.resumo.provas,
            "document_components": {
                "lista": LISTA,
                "versao": self.lista.versao,
                "itens": self._itens(p, d, mapa, citadas, feita),
            },
            "ready_paragraphs": [x.model_dump(mode="json") for x in classificada.prontos],
        }
        meta = {
            "texto_sha256": _impressao(d.texto),
            "origem": p.origem,
            "leitura_humana": "",  # quem chama preenche
            "versao_catalogo": ficha.get("versao_catalogo"),
            "versao_da_lista": self.lista.versao,
            "versao_da_regra_de_corte": VERSAO_DA_REGRA,
            "relatorio_das_normas": self.relatorio,
            "modelo_da_classificacao": modelo.nome,
            "digest_da_classificacao": modelo.digest,
            "modelo_do_mapa": mapa.modelo,
            "commit": self.commit,
            "aviso_fontes": AVISO_FONTES,
            **({"lote_de_teste": True} if self._lote_de_teste else {}),
        }
        com_dado = {nome: v for nome, v in campos.items() if v not in (None, "", [])}
        return com_dado | {"source_metadata": {k: v for k, v in meta.items() if v is not None}}

    def _itens(
        self,
        p: Peticao,
        d: Dividida,
        mapa: Mapa,
        citadas: list[list[normas.Citada]],
        feita: Avaliada,
    ) -> list[dict[str, Any]]:
        mapeado = _Mapeado(self._consulta, p.id, mapa, d)
        obrigatorios = self.lista.obrigatorios.get(p.tipo, ())
        itens = []
        for c, do_componente in zip(d.componentes, citadas, strict=True):
            texto = d.texto[c.inicio : c.fim]
            trocar, do_agente = mapeado.do_componente(c)
            da_lista = self.lista.elementos.get(c.codigo or "", {})
            itens.append(
                {
                    "codigo": c.codigo,
                    "variante": c.variante,
                    "inicio": c.inicio,
                    "fim": c.fim,
                    "grupo": c.grupo,
                    "subtitulo": _subtitulo(texto),
                    "nome": c.nome or da_lista.get("nome"),
                    "funcao": c.funcao or da_lista.get("funcao"),
                    "obrigatorio": c.codigo in obrigatorios,
                    "modelo": self._modelo(p, c, texto, feita),
                    "trocar": trocar,
                    "texto_para_o_agente": do_agente,
                    "normas": [
                        self._montador.item(x, self._conferidas.get(x.norma.chave))
                        for x in do_componente
                    ],
                }
            )
        return itens

    def _modelo(self, p: Peticao, c: Componente, texto: str, feita: Avaliada) -> str | None:
        if c.grupo != componentes.FORMAL or c.codigo is None:
            return None
        achado = modelo_do_componente(
            c.codigo,
            tipo=p.tipo,
            modelos=self._modelos,
            rito=p.rito,
            variante=c.variante,
            texto=texto,
        )
        if not isinstance(achado, ModeloFormal):
            return None
        if achado.id not in self.lista.modelos:
            feita.avisos.append(
                f"O modelo {achado.id} não está na lista {self.lista.versao}: gere a lista de novo."
            )
            return None
        return achado.id


# ---------------------------------------------------------------------------
# O resultado
# ---------------------------------------------------------------------------

Linha = tuple[str, str]  # o que é, e de quem é ou por quê


@dataclass
class Resultado:
    """O que a tela, o `manifesto.json` e o relatório de `--so-conferir` mostram."""

    de: str
    avaliadas: list[Avaliada]
    avisos: list[str]

    @property
    def saem(self) -> list[Avaliada]:
        return [x for x in self.avaliadas if not x.motivos]

    def por_motivo(self) -> dict[int, list[Linha]]:
        return {
            n: achadas
            for n in MOTIVOS
            if (achadas := [(x.id, x.motivos[n]) for x in self.avaliadas if n in x.motivos])
        }

    def _das_que_saem(self, quais: Callable[[Avaliada], Iterable[str]]) -> dict[str, list[str]]:
        peticoes: dict[str, list[str]] = defaultdict(list)
        for x in self.saem:
            for norma in dict.fromkeys(quais(x)):
                peticoes[norma].append(x.id)
        return dict(sorted(peticoes.items()))

    @property
    def nao_provadas(self) -> dict[str, list[str]]:
        return self._das_que_saem(lambda x: x.nao_provadas)

    @property
    def nao_identificadas(self) -> dict[str, list[str]]:
        return self._das_que_saem(lambda x: x.nao_identificadas)

    @property
    def revogadas(self) -> dict[str, list[str]]:
        return self._das_que_saem(lambda x: x.revogadas)

    def todos_os_avisos(self) -> list[str]:
        vezes: dict[str, list[str]] = defaultdict(list)
        for x in self.avaliadas:
            for aviso in x.avisos:
                vezes[aviso].append(x.id)
        das_peticoes = [f"{a} Petições: {', '.join(dict.fromkeys(q))}." for a, q in vezes.items()]
        return [*self.avisos, *das_peticoes]

    def comando(self, motivo: int) -> str:
        return COMANDOS.get(motivo, "").format(de=self.de)


def em_linhas(r: Resultado, so_conferir: bool, teto: int | None = None) -> list[str]:
    """O resultado em Markdown. `teto`: quantas linhas de cada lista, na tela."""
    sim, nao = ("Podem sair", "Não saem") if so_conferir else ("Saíram", "Não saíram")
    linhas = [f"{sim}: {len(r.saem)}. {nao}: {len(r.avaliadas) - len(r.saem)}."]

    def listar(itens: Iterable[str]) -> None:
        todos = list(itens)
        mostrados = todos if teto is None else todos[:teto]
        linhas.extend(f"- {x}" for x in mostrados)
        if len(todos) > len(mostrados):
            linhas.append(f"- e mais {len(todos) - len(mostrados)}")

    for n, achadas in r.por_motivo().items():
        linhas += ["", f"{n}. {MOTIVOS[n]}: {len(achadas)}"]
        if comando := r.comando(n):
            linhas.append(f"   Para resolver: {comando}")
        linhas.append("")
        listar(f"{id_}: {porque}" for id_, porque in achadas)
    for titulo, achadas_nas in (
        ("Normas não provadas", r.nao_provadas),
        ("Citações não identificadas", r.nao_identificadas),
        ("Normas revogadas", r.revogadas),
    ):
        linhas += ["", f"{titulo}, nas que saem: {len(achadas_nas)}", ""]
        listar(f"{norma}: {', '.join(ids)}" for norma, ids in achadas_nas.items())
    avisos = r.todos_os_avisos()
    linhas += ["", f"Avisos: {len(avisos)}", ""]
    listar(avisos)
    return linhas


def manifesto(r: Resultado, e: Exportador, lote_de_teste: bool, quando: str) -> dict[str, Any]:
    def com_peticoes(achadas: Mapping[str, list[str]]) -> list[dict[str, Any]]:
        return [{"norma": norma, "peticoes": ids} for norma, ids in achadas.items()]

    porques = {n: porque for x in r.saem for n, porque in x.nao_provadas.items()}
    return {
        "data": quando,
        "de": r.de,
        "lote_de_teste": lote_de_teste,
        "versao_da_lista": e.lista.versao,
        "versao_da_regra_de_corte": VERSAO_DA_REGRA,
        "relatorio_das_normas": e.relatorio,
        "commit": e.commit,
        "sairam": len(r.saem),
        "nao_sairam_total": len(r.avaliadas) - len(r.saem),
        "peticoes": [
            {
                "id": x.id,
                "arquivo": f"petition/{x.id}.txt",
                "version": x.version,
                "texto_sha256": x.texto_sha256,
            }
            for x in r.saem
        ],
        "nao_sairam": [
            {
                "numero": n,
                "motivo": MOTIVOS[n],
                "quantas": len(achadas),
                "peticoes": [{"id": id_, "porque": porque} for id_, porque in achadas],
            }
            for n, achadas in r.por_motivo().items()
        ],
        "nao_provadas": [x | {"porque": porques[x["norma"]]} for x in com_peticoes(r.nao_provadas)],
        "nao_identificadas": com_peticoes(r.nao_identificadas),
        "revogadas": com_peticoes(r.revogadas),
        "avisos": r.todos_os_avisos(),
    }


TETO_DA_TELA = 20


def executar(
    servicos: Servicos,
    de: str,
    ids: Collection[str],
    lote_de_teste: bool,
    so_conferir: bool,
    mostrar: Callable[[str], None],
    pasta_dos_dados: Path = DADOS,
) -> int:
    """Uma petição recusada não para as outras. Sem nenhuma que saia, grava só a conferência."""
    arquivos = servicos.arquivos
    agora = arquivos.relogio().astimezone()
    momento = agora.strftime("%Y%m%d-%H%M%S")
    destino = f"{lista.EXPORTACOES}/peticoes_{momento}"
    try:
        exportador = Exportador(servicos, lote_de_teste, pasta_dos_dados)
        escolhidas = exportador.escolher(de, ids)
    except ErroDaExportacao as erro:
        mostrar(f"A exportação não começou: {erro}")
        return 1
    avaliadas = []
    for id_ in escolhidas:
        x = exportador.avaliar(id_)
        if x.conteudo and not so_conferir:
            arquivos.gravar_texto(f"{destino}/petition/{id_}.txt", x.conteudo)
        x.conteudo = ""  # mil e tantos textos não ficam na memória
        avaliadas.append(x)
    r = Resultado(de, avaliadas, exportador.avisos)
    for linha in em_linhas(r, so_conferir, TETO_DA_TELA):
        mostrar(linha)
    if so_conferir or not r.saem:
        caminho = f"{lista.EXPORTACOES}/conferencia_{momento}.md"
        titulo = ["# Conferência da exportação das petições", ""]
        texto = "\n".join([*titulo, *em_linhas(r, so_conferir)]) + "\n"
        arquivos.gravar_texto(caminho, texto)
        mostrar(f"Nenhuma petição foi exportada. Conferência: {arquivos.raiz / caminho}")
        return 0 if r.saem else 1
    arquivos.gravar_bytes(f"{destino}/{lista.ARQUIVO}", exportador.lista.conteudo)
    arquivos.gravar_bytes(f"{destino}/{EXEMPLOS}", (pasta_dos_dados / EXEMPLOS).read_bytes())
    # Por último: a pasta sem manifesto é de uma exportação que parou no meio.
    dados = manifesto(r, exportador, lote_de_teste, agora.isoformat(timespec="seconds"))
    texto = json.dumps(dados, ensure_ascii=False, indent=2) + "\n"
    arquivos.gravar_texto(f"{destino}/manifesto.json", texto)
    mostrar(f"Pasta: {arquivos.raiz / destino}")
    return 0
