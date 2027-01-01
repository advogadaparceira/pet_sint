"""A classificação de cada parágrafo pelo modelo local, com os pedidos do pandora_96 (brief 051).

Duas perguntas por texto diferente: a área com a subárea, e o assunto. A resposta fica em
`saida/exportacoes/classificacao/paragrafos.jsonl`, uma linha por parágrafo, só com acréscimo;
para o mesmo parágrafo vale a última. A chave junta tudo o que muda a resposta: o texto, os dois
pedidos, a lista de áreas, o digest e as opções.

O modelo só é chamado com a vez do porteiro na mão. Este cliente é separado do `ModeloLocal` da
fábrica, que lê outro modelo em `config/config.toml` e grava um arquivo por pedido.
"""

from __future__ import annotations

import contextlib
import datetime
import functools
import hashlib
import http.client
import json
import re
import sys
import time
import tomllib
import unicodedata
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import Field, StringConstraints, ValidationError

from exportacao import componentes, paragrafos
from exportacao.lista import EXPORTACOES
from exportacao.modelos import DADOS
from fabrica.acervo import Acervo, Peticao
from fabrica.comum import modelo_local
from fabrica.comum.arquivos import Arquivos, ErroArquivo
from fabrica.comum.formatos import NOME_POR_ROTULO, ROTULO_POR_NOME, Modelo
from fabrica.comum.porteiro_cliente import SemVez, Vez, vez_do_modelo
from fabrica.elementos import SEM_CODIGO

PASTA = Path(__file__).resolve().parent
CONFIG = PASTA / "config.toml"
INSTRUCOES = PASTA / "instrucoes"
AREAS = "areas_do_pandora_96.json"
A_MAO = "classificacao_a_mao.json"
CLASSIFICACAO = f"{EXPORTACOES}/classificacao"
RESPOSTAS = f"{CLASSIFICACAO}/paragrafos.jsonl"
FALTA_PERGUNTAR = "ainda não foi classificado"
_MARCADOR = re.compile(r"\{(allowed_domains|paragraph_text)\}")

_Texto = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
_Confianca = Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)]


class Parada(Exception):
    """O comando não pode seguir; o que já foi respondido está gravado."""


# ---------------------------------------------------------------------------
# Os formatos
# ---------------------------------------------------------------------------


class ConfigDoModelo(Modelo):
    nome: str
    digest: str
    porta: int
    espera_pela_vez_minutos: int


class Opcoes(Modelo):
    num_ctx: int
    temperature: float
    seed: int
    num_predict: int
    think: bool


class ConfigDasPerguntas(Modelo):
    pedido_de_area: str
    pedido_de_assunto: str
    tentativas: Annotated[int, Field(ge=1)]
    fracao_maxima_da_janela: float


class Config(Modelo):
    modelo: ConfigDoModelo
    opcoes: Opcoes
    perguntas: ConfigDasPerguntas


class Areas(Modelo):
    origem: str
    commit: str
    data: datetime.date
    areas: list[str]


class RespostaDeArea(Modelo):
    legal_category_2: _Texto
    legal_category_3: _Texto
    confidence: _Confianca


class RespostaDeAssunto(Modelo):
    descriptor: _Texto
    confidence: _Confianca


class Linha(Modelo):
    """Um parágrafo em `paragrafos.jsonl`: com as duas respostas, ou `falhou`, com o motivo."""

    chave: str
    situacao: Literal["ok", "falhou"]
    area: RespostaDeArea | None
    assunto: RespostaDeAssunto | None
    motivo: str
    ultima_semente: int  # quem tentar de novo começa na seguinte
    segundos: float
    data: datetime.datetime


class Estrutural(Modelo):
    document_subtype: str


class Teorico(Modelo):
    legal_category_2: str
    legal_category_3: str


class Factual(Modelo):
    descriptor: str


class Etiqueta(Modelo):
    estrutural: Estrutural
    teorico: Teorico
    factual: Factual


class Confianca(Modelo):
    area: float
    assunto: float


class ParagrafoPronto(Modelo):
    """Como o pandora_96 recebe cada item de `ready_paragraphs`."""

    inicio: int
    fim: int
    etiqueta: Etiqueta
    confianca: Confianca
    # Brief 052: só na que não veio do modelo local.
    origem: str | None = Field(default=None, exclude_if=lambda x: x is None)


class ParagrafoAMao(Modelo):
    chave: str  # os 16 primeiros caracteres do SHA-256 do texto do parágrafo
    legal_category_2: str
    legal_category_3: str
    descriptor: str


class ClassificacaoAMao(Modelo):
    """Brief 052, seção 2.2: os parágrafos que o modelo local não conseguiu."""

    origem: str
    confianca: float
    paragrafos: list[ParagrafoAMao]

    @functools.cached_property
    def por_chave(self) -> dict[str, ParagrafoAMao]:
        return {x.chave: x for x in self.paragrafos}

    def do_texto(self, texto: str) -> tuple[Teorico, Factual, Confianca] | None:
        achado = self.por_chave.get(hashlib.sha256(texto.encode("utf-8")).hexdigest()[:16])
        if achado is None:
            return None
        return (
            Teorico(
                legal_category_2=achado.legal_category_2, legal_category_3=achado.legal_category_3
            ),
            Factual(descriptor=achado.descriptor),
            Confianca(area=self.confianca, assunto=self.confianca),
        )


def ler_a_mao(pasta: Path = DADOS) -> ClassificacaoAMao:
    return ClassificacaoAMao.model_validate_json((pasta / A_MAO).read_text("utf-8"))


# ---------------------------------------------------------------------------
# As perguntas e as respostas gravadas
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Perguntas:
    """Tudo o que muda uma resposta, menos o parágrafo."""

    config: Config
    pedido_de_area: str
    pedido_de_assunto: str
    areas: tuple[str, ...]

    def chave(self, texto: str) -> str:
        partes = [
            *(texto, self.pedido_de_area, self.pedido_de_assunto, list(self.areas)),
            *(self.config.modelo.digest, self.config.opcoes.model_dump()),
        ]
        return hashlib.sha256(json.dumps(partes, sort_keys=True).encode()).hexdigest()

    def de_area(self, texto: str) -> str:
        # Em ordem alfabética, separadas por vírgula, como o pandora_96 as escreve no pedido.
        return _preencher(self.pedido_de_area, texto, ", ".join(sorted(self.areas)))

    def de_assunto(self, texto: str) -> str:
        return _preencher(self.pedido_de_assunto, texto, "")

    def ler_area(self, conteudo: str) -> RespostaDeArea:
        lida = RespostaDeArea.model_validate_json(conteudo)
        area = {a.strip().lower(): a for a in self.areas}.get(lida.legal_category_2.lower())
        if area is None:
            raise ValueError(f"área fora da lista: {lida.legal_category_2[:80]!r}")
        return lida.model_copy(update={"legal_category_2": area})


def _preencher(pedido: str, texto: str, areas: str) -> str:
    """Numa passada só: chaves escritas no parágrafo não são trocadas."""
    valores = {"paragraph_text": texto, "allowed_domains": areas}
    return _MARCADOR.sub(lambda m: valores[m[1]], pedido)


def ler_perguntas(
    config: Path = CONFIG, instrucoes: Path = INSTRUCOES, dados: Path = DADOS
) -> Perguntas:
    lida = Config.model_validate(tomllib.loads(config.read_text("utf-8")))

    def pedido(nome: str) -> str:
        return (instrucoes / nome).read_bytes().decode("utf-8")

    return Perguntas(
        lida,
        pedido(lida.perguntas.pedido_de_area),
        pedido(lida.perguntas.pedido_de_assunto),
        tuple(Areas.model_validate_json((dados / AREAS).read_text("utf-8")).areas),
    )


class Respostas:
    """O que já foi respondido, por chave."""

    def __init__(self, arquivos: Arquivos) -> None:
        self._arquivos = arquivos
        self._linhas: dict[str, Linha] = {}
        if not arquivos.existe(RESPOSTAS):
            return
        # Em bytes: uma queda pode cortar a última linha no meio de uma letra acentuada.
        completas = arquivos.ler_bytes(RESPOSTAS).rpartition(b"\n")[0]
        for n, linha in enumerate(completas.split(b"\n"), 1):
            if not linha.strip():
                continue
            try:
                lida = Linha.model_validate_json(linha)
            except ValidationError as erro:
                raise ErroArquivo(f"{RESPOSTAS}, linha {n}: fora do formato: {erro}") from erro
            self._linhas[lida.chave] = lida

    def da(self, chave: str) -> Linha | None:
        return self._linhas.get(chave)

    def gravar(self, linha: Linha) -> None:
        self._arquivos.acrescentar_linha(RESPOSTAS, linha)
        self._linhas[linha.chave] = linha

    def segundos_por_paragrafo(self, chaves: Iterable[str] | None = None) -> float | None:
        """O tempo médio medido; None, sem medida nenhuma."""
        linhas = (
            list(self._linhas.values())
            if chaves is None
            else [x for c in chaves if (x := self.da(c)) is not None]
        )
        return sum(x.segundos for x in linhas) / len(linhas) if linhas else None


# ---------------------------------------------------------------------------
# O modelo local
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Maquina:
    """O que é de fora; os testes trocam por falsos."""

    abrir_vez: Callable[..., Vez] = vez_do_modelo
    enviar: modelo_local.Enviar = modelo_local._enviar_http
    tags: modelo_local.Tags = modelo_local._consultar_tags
    cronometro: Callable[[], float] = time.monotonic


class Classificador:
    def __init__(
        self,
        perguntas: Perguntas,
        respostas: Respostas,
        relogio: Callable[[], datetime.datetime],
        maquina: Maquina,
    ) -> None:
        self._perguntas = perguntas
        self._respostas = respostas
        self._relogio = relogio
        self._maquina = maquina
        self._modelo = perguntas.config.modelo

    def rodar(self, textos: Sequence[str], feito: Callable[[int], None]) -> None:
        """Pergunta por cada texto, na ordem, e grava. `feito` recebe quantos já foram.
        `Parada` se a vez não vem, se o modelo é outro ou se o Ollama não responde."""
        prontos = 0
        while prontos < len(textos):
            with self._vez(de_novo=prontos > 0) as vez:
                if prontos == 0:
                    self._conferir_o_digest()
                for texto in textos[prontos:]:
                    self._respostas.gravar(self._classificar(texto))
                    prontos += 1
                    feito(prontos)
                    if vez.deve_devolver():
                        break

    @contextlib.contextmanager
    def _vez(self, de_novo: bool) -> Iterator[Vez]:
        minutos = self._modelo.espera_pela_vez_minutos
        vez = self._maquina.abrir_vez(
            self._modelo.nome,
            porta=self._modelo.porta,
            projeto=modelo_local.PROJETO,
            esperar_s=minutos * 60,
        )
        try:
            vez.__enter__()
        except SemVez as erro:
            oque = (
                f"a vez não voltou em {minutos} minutos" if de_novo else "o porteiro não deu a vez"
            )
            raise Parada(f"{oque}: {erro}") from erro
        if not vez.na_fila:
            # Sem `__exit__`: não há vez a devolver, e ele mandaria um pedido ao Ollama.
            raise Parada(f"{modelo_local.SEM_FILA}; sem a fila, o modelo não é usado")
        try:
            yield vez
        finally:  # também com erro e com Ctrl+C
            vez.__exit__(*sys.exc_info())

    def _conferir_o_digest(self) -> None:
        url = f"http://{modelo_local.ENDERECO_TAGS}:{self._modelo.porta}{modelo_local.CAMINHO_TAGS}"
        try:
            modelos = self._maquina.tags(url).get("models") or []
        except (OSError, ValueError, http.client.HTTPException) as erro:
            raise Parada(f"o Ollama não respondeu ({type(erro).__name__})") from erro
        achado = next((m for m in modelos if m.get("name") == self._modelo.nome), None)
        if achado is None:
            raise Parada(f"o Ollama não tem o modelo {self._modelo.nome}")
        if modelo_local._sem_prefixo(str(achado.get("digest") or "")) != self._modelo.digest:
            raise Parada(
                f"o {self._modelo.nome} do Ollama não é o do exportacao/config.toml: "
                f"digest {achado.get('digest')}"
            )

    def _classificar(self, texto: str) -> Linha:
        inicio = self._maquina.cronometro()
        chave = self._perguntas.chave(texto)
        antes = self._respostas.da(chave)
        # A resposta de uma semente que já falhou seria a mesma.
        semente = antes.ultima_semente + 1 if antes else self._perguntas.config.opcoes.seed
        area, ultima, motivo = self._perguntar(
            self._perguntas.de_area(texto), semente, self._perguntas.ler_area
        )
        assunto: RespostaDeAssunto | None = None
        if area is None:
            motivo = f"área: {motivo}"
        else:
            assunto, do_assunto, motivo = self._perguntar(
                self._perguntas.de_assunto(texto), semente, RespostaDeAssunto.model_validate_json
            )
            ultima = max(ultima, do_assunto)
            motivo = "" if assunto is not None else f"assunto: {motivo}"
        return Linha(
            chave=chave,
            situacao="falhou" if motivo else "ok",
            area=area,
            assunto=assunto,
            motivo=motivo,
            ultima_semente=ultima,
            segundos=round(self._maquina.cronometro() - inicio, 3),
            data=self._relogio(),
        )

    def _perguntar[T](
        self, pedido: str, semente: int, ler: Callable[[str], T]
    ) -> tuple[T | None, int, str]:
        """A resposta lida e a semente dela; sem nenhuma, por que a última não serviu."""
        motivo = ""
        tentativas = self._perguntas.config.perguntas.tentativas
        for atual in range(semente, semente + tentativas):
            conteudo, motivo = self._conteudo(self._enviar(pedido, atual))
            if motivo:
                continue
            try:
                return ler(conteudo), atual, ""
            except ValidationError as erro:
                primeiro = erro.errors(include_url=False)[0]
                campo = ".".join(str(x) for x in primeiro["loc"])
                motivo = f"resposta fora do formato: {campo or 'JSON'}: {primeiro['msg']}"
            except ValueError as erro:
                motivo = str(erro)
        return None, semente + tentativas - 1, motivo

    def _enviar(self, pedido: str, semente: int) -> dict[str, Any]:
        opcoes = self._perguntas.config.opcoes
        corpo = {
            "model": self._modelo.nome,
            "messages": [{"role": "user", "content": pedido}],
            "stream": False,
            "think": opcoes.think,
            "options": opcoes.model_dump(exclude={"think"}) | {"seed": semente},
        }
        url = f"http://{modelo_local.ENDERECO}:{self._modelo.porta}{modelo_local.CAMINHO_CONVERSA}"
        # O Ollama que falha não é resposta ruim: o parágrafo não fica como `falhou`.
        for resta in reversed(range(self._perguntas.config.perguntas.tentativas)):
            try:
                return self._maquina.enviar(url, corpo)
            except (OSError, ValueError, http.client.HTTPException) as erro:
                if not resta:
                    raise Parada(f"o Ollama não respondeu ({type(erro).__name__})") from erro
        raise AssertionError("inalcançável")

    def _conteudo(self, bruto: Mapping[str, Any]) -> tuple[str, str]:
        """O texto da resposta, ou por que ela não serve."""
        config = self._perguntas.config
        limite = config.perguntas.fracao_maxima_da_janela * config.opcoes.num_ctx
        if int(bruto.get("prompt_eval_count") or 0) >= limite:
            return "", "o parágrafo não coube na janela do modelo"
        if bruto.get("done_reason") == modelo_local.MOTIVO_TAMANHO:
            return "", "a resposta foi cortada"
        conteudo = str((bruto.get("message") or {}).get("content") or "").strip()
        return conteudo, "" if conteudo else "a resposta veio vazia"


# ---------------------------------------------------------------------------
# Os parágrafos do banco
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class DoBanco:
    """Um parágrafo e a petição de onde veio."""

    peticao: Peticao
    paragrafo: paragrafos.Paragrafo
    texto: str
    chave: str

    @property
    def formal(self) -> bool:
        """Endereçamento, assinatura e o resto que é fórmula, com a linha da marca."""
        grupo = self.paragrafo.componente.grupo
        return grupo in (componentes.FORMAL, componentes.GRUPO_DA_MARCA)


@dataclass(frozen=True)
class Levantamento:
    """As petições de uma origem, já divididas."""

    peticoes: int
    componentes: int
    sem_codigo: int  # trechos
    paragrafos: list[DoBanco]

    @property
    def diferentes(self) -> dict[str, str]:
        """Chave → texto, sem repetir, na ordem do banco."""
        return {p.chave: p.texto for p in self.paragrafos}

    def faltam(self, respostas: Respostas) -> list[str]:
        """Os textos sem resposta nenhuma; o que falhou não entra."""
        return [t for c, t in self.diferentes.items() if respostas.da(c) is None]

    def falharam(self, respostas: Respostas) -> list[str]:
        return [
            t
            for c, t in self.diferentes.items()
            if (x := respostas.da(c)) is not None and x.situacao == "falhou"
        ]


def levantar(
    banco: Acervo, origem: str, grupos: Mapping[str, str], perguntas: Perguntas
) -> Levantamento:
    peticoes = [p for p in banco.peticoes.values() if p.origem == origem]
    quantos, achados = 0, []
    for p in peticoes:
        dividida = componentes.dividir(p, grupos)
        quantos += len(dividida.componentes)
        for x in paragrafos.dos_componentes(dividida.texto, dividida.componentes):
            texto = dividida.texto[x.inicio : x.fim]
            achados.append(DoBanco(p, x, texto, perguntas.chave(texto)))
    sem_codigo = sum(t.codigo == SEM_CODIGO for p in peticoes for t in p.trechos)
    return Levantamento(len(peticoes), quantos, sem_codigo, achados)


def _sorteio(p: DoBanco) -> str:
    """Uma ordem que mistura as petições e é sempre a mesma para o mesmo banco."""
    return hashlib.sha256(f"{p.peticao.id}|{p.paragrafo.inicio}".encode()).hexdigest()


def _variados(candidatos: Sequence[DoBanco], quantos: int) -> list[DoBanco]:
    """Um de cada tipo e área por volta, até completar."""
    filas: dict[tuple[str, str], list[DoBanco]] = {}
    for p in sorted(candidatos, key=_sorteio):
        filas.setdefault((p.peticao.tipo, p.peticao.area), []).append(p)
    voltas = [
        (volta, _sorteio(fila[0]), p) for fila in filas.values() for volta, p in enumerate(fila)
    ]
    return [p for _, _, p in sorted(voltas, key=lambda x: x[:2])[:quantos]]


def escolher_amostra(achados: Sequence[DoBanco], quantos: int) -> list[DoBanco]:
    """Textos diferentes, de tipos e áreas variados; no máximo um quinto é de formais."""
    diferentes: dict[str, DoBanco] = {}
    formais: set[str] = set()
    for p in achados:
        diferentes.setdefault(p.chave, p)
        if p.formal:
            formais.add(p.chave)
    da_formula = [p for c, p in diferentes.items() if c in formais]
    do_caso = [p for c, p in diferentes.items() if c not in formais]
    limite = min(quantos // 5, len(da_formula), len(do_caso) // 4)
    return [*_variados(do_caso, quantos - limite), *_variados(da_formula, limite)]


# ---------------------------------------------------------------------------
# O que a exportação lê (brief 052)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Falta:
    inicio: int
    fim: int
    motivo: str


@dataclass(frozen=True)
class DaPeticao:
    """Os parágrafos prontos, ou, faltando algum, só a lista dos que faltam."""

    prontos: list[ParagrafoPronto]
    faltam: list[Falta]


def tipo_do_paragrafo(tipo: str) -> str:
    """`document_subtype`: o nome curto dos tipos da fábrica; nos outros, sai do nome do tipo."""
    if tipo in ROTULO_POR_NOME:
        return tipo
    sem_acento = unicodedata.normalize("NFD", tipo.lower())
    sem_acento = "".join(x for x in sem_acento if not unicodedata.combining(x))
    return NOME_POR_ROTULO.get(tipo) or "_".join(sem_acento.split())


def da_peticao(
    p: Peticao,
    grupos: Mapping[str, str],
    perguntas: Perguntas,
    respostas: Respostas,
    a_mao: ClassificacaoAMao | None = None,
) -> DaPeticao:
    """Cada parágrafo da petição, com a etiqueta e as confianças, para o arquivo do pandora_96.
    `a_mao` só vale onde o modelo local não deu resposta boa."""
    dividida = componentes.dividir(p, grupos)
    tipo = Estrutural(document_subtype=tipo_do_paragrafo(p.tipo))
    prontos: list[ParagrafoPronto] = []
    faltam: list[Falta] = []
    for x in paragrafos.dos_componentes(dividida.texto, dividida.componentes):
        texto = dividida.texto[x.inicio : x.fim]
        linha = respostas.da(perguntas.chave(texto))
        origem = None
        if linha is not None and linha.area is not None and linha.assunto is not None:
            teorico = Teorico(
                legal_category_2=linha.area.legal_category_2,
                legal_category_3=linha.area.legal_category_3,
            )
            factual = Factual(descriptor=linha.assunto.descriptor)
            confianca = Confianca(area=linha.area.confidence, assunto=linha.assunto.confidence)
        elif a_mao is not None and (achada := a_mao.do_texto(texto)) is not None:
            teorico, factual, confianca = achada
            origem = a_mao.origem
        else:
            faltam.append(Falta(x.inicio, x.fim, linha.motivo if linha else FALTA_PERGUNTAR))
            continue
        prontos.append(
            ParagrafoPronto(
                inicio=x.inicio,
                fim=x.fim,
                etiqueta=Etiqueta(estrutural=tipo, teorico=teorico, factual=factual),
                confianca=confianca,
                origem=origem,
            )
        )
    return DaPeticao([] if faltam else prontos, faltam)
