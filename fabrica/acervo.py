"""O banco inteiro: tudo o que uma correção do responsável alcança (brief 054).

| Parte               | Onde está                                       |
|---------------------|-------------------------------------------------|
| petições-modelo     | `saida/base/` (`b01_B03`), pelas versões dela   |
| lotes               | `pasta_dos_lotes`, linhas `conferida` do índice |
| rodadas aprovadas   | `saida/aprovadas/` (`rNN`), depois de publicadas |

Os ensaios (`eNN`) ficam de fora: eles medem o que a fábrica escreveu.

O original dos lotes e das rodadas nunca muda. A versão corrigida é gravada em
`saida/acervo/versoes/<id>_r<n>.md`, e o `<id>_r<n>.json`, por último: sem ele a versão não
existe, e o `.md` de uma interrupção é aceito se for igual. O `.json` guarda o SHA-256 do
original; se o original mudar depois, a petição sai do alcance, com o motivo.

Brief 062: a ficha corrigida de uma petição dos lotes está em `saida/acervo/fichas/<id>_f<n>.json`.
As versões de um conserto são gravadas juntas (`Conjunto`): faltando uma, nenhuma vale.

`versao_atual` devolve o texto mais novo de uma petição: é por ela que se lê o banco.
"""

from __future__ import annotations

import csv
import functools
import hashlib
import io
import itertools
import json
import re
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, field, replace
from pathlib import PurePosixPath
from urllib.parse import urlsplit

from fabrica import atualizacao, elementos, revisao_fabrica, revisao_trechos
from fabrica.comum.arquivos import Arquivos, ErroArquivo, PastaDeLeitura
from fabrica.comum.formatos import (
    CamadaDaTroca,
    CamposDaFicha,
    Conjunto,
    Diploma,
    TabelaNormas,
    VersaoAcervo,
    VersaoFicha,
)
from fabrica.conferencia import citacoes
from fabrica.estado import RefPeca, Servicos

__all__ = [
    "Acervo",
    "ErroAcervo",
    "NormasDosLotes",
    "Peticao",
    "Trecho",
    "ler",
    "versao_atual",
]

VERSOES = "saida/acervo/versoes"
FICHAS = "saida/acervo/fichas"  # brief 062
APROVADAS = "saida/aprovadas"
INDICE = "indice.csv"
NORMAS = "normas_conferidas.csv"
CONFERIDA = "conferida"
BASE, LOTES, RODADAS = "base", "lotes", "rodadas"
MUDOU = "o original mudou depois da correção"
_NOME_SEGURO = re.compile(r"[A-Za-z0-9_-]{1,80}")
_DA_BASE = re.compile(r"^(b\d{2})_(B\d{2}.*)$")
_DA_RODADA = re.compile(r"^(r\d{2})_([a-z_]+)_(\d{3})_v(\d)$")


class ErroAcervo(Exception):
    """Petição que não está no banco, ou original que mudou depois da correção."""


@dataclass(frozen=True)
class Trecho:
    parte: int
    codigo: str
    variante: str | None
    texto: str  # sem as linhas em branco das pontas
    inicio: int = 0  # as linhas do texto dentro da petição, só fora da base
    fim: int = 0
    exemplo: str = ""  # na base, o id do trecho no banco de exemplos
    aprovado: bool = False  # na base, aprovado pelo responsável


@dataclass(frozen=True)
class Peticao:
    id: str
    origem: str  # base, lotes ou rodadas
    tipo: str  # o nome completo do tipo de peça
    area: str
    rito: str
    texto: str  # com os marcadores, quando a petição os tem
    numero: int  # 1 é o original
    trechos: tuple[Trecho, ...]
    sha256: str = ""
    ficha: str = ""  # o que o pedido de reescrita leva do caso
    normas: tuple[str, ...] = ()  # brief 056: as da ficha da petição, nos lotes
    # Brief 062, só nos lotes: a ficha inteira, na versão mais nova.
    ficha_inteira: str = ""
    numero_da_ficha: int = 1
    sha256_da_ficha: str = ""

    @property
    def contexto(self) -> str:
        return f"tipo: {self.tipo}; área: {self.area or 'não informada'}; rito: {self.rito}"

    def trecho(self, parte: int) -> Trecho | None:
        return next((t for t in self.trechos if t.parte == parte), None)


# ---------------------------------------------------------------------------
# As partes de uma petição de fora da base
# ---------------------------------------------------------------------------


def _miolo(linhas: Sequence[str], inicio: int, fim: int) -> tuple[int, int]:
    """As linhas do texto, sem as em branco das pontas."""
    while inicio < fim and not linhas[inicio].strip():
        inicio += 1
    while fim > inicio and not linhas[fim - 1].strip():
        fim -= 1
    return inicio, fim


def _dos_marcadores(texto: str) -> tuple[Trecho, ...]:
    linhas = texto.split("\n")
    partes = [p for p in elementos.ler_marcadores(texto) if p.codigo is not None]
    trechos = []
    for n, (parte, faixa) in enumerate(zip(partes, elementos.faixas(texto), strict=True), start=1):
        inicio, fim = _miolo(linhas, faixa[0] + 1, faixa[1])
        do_trecho = "\n".join(linhas[inicio:fim])
        trechos.append(Trecho(n, parte.codigo or "", parte.variante, do_trecho, inicio, fim))
    return tuple(trechos)


def _dos_titulos(texto: str, tipo: str, arquivos: Arquivos) -> tuple[Trecho, ...]:
    """A petição da fábrica não tem marcador: o elemento é o do bloco, pelo título."""
    linhas = texto.split("\n")
    titulos = revisao_fabrica.linhas_dos_titulos(texto)
    codigos = revisao_fabrica.codigos_dos_titulos([t for _, t in titulos], tipo, arquivos)
    trechos = []
    limites = [i for i, _ in titulos[1:]] + [len(linhas)]
    for n, ((onde, _), limite, codigo) in enumerate(
        zip(titulos, limites, codigos, strict=True), start=1
    ):
        inicio, fim = _miolo(linhas, onde + 1, limite)
        trechos.append(Trecho(n, codigo, None, "\n".join(linhas[inicio:fim]), inicio, fim))
    return tuple(trechos)


def estrutura(texto: str) -> list[str]:
    """As linhas de marcador e de título: nenhuma troca pode mudá-las."""
    return [li for li in texto.split("\n") if li.startswith(("<!--", "#"))]


def secao(p: Peticao, t: Trecho) -> str:
    """Brief 056: o que está sob o mesmo título `##` do trecho; na base, sob o mesmo `###`."""
    linhas = p.texto.split("\n")
    titulos = ("## ", "### ") if p.origem == BASE else ("## ",)
    inicio, fim = t.inicio, t.fim
    if p.origem == BASE:  # o trecho da base não guarda as linhas; as partes são as marcadas
        com_marca = [
            n for n, parte in enumerate(elementos.ler_marcadores(p.texto), 1) if parte.codigo
        ]
        do_marcador, limite = elementos.faixas(p.texto)[com_marca.index(t.parte)]
        inicio, fim = _miolo(linhas, do_marcador + 1, limite)
    onde = [i for i, linha in enumerate(linhas) if linha.startswith(titulos)]
    de = max((i for i in onde if i <= inicio), default=0)
    ate = min((i for i in onde if i >= max(fim, inicio + 1)), default=len(linhas))
    return "\n".join(linhas[de:ate])


def _trocar_linhas(texto: str, trecho: Trecho, novo: str) -> str:
    """Só as linhas do trecho mudam; o resto da petição fica igual, byte a byte."""
    linhas = texto.split("\n")
    return "\n".join([*linhas[: trecho.inicio], *novo.split("\n"), *linhas[trecho.fim :]])


# ---------------------------------------------------------------------------
# Leitura do banco
# ---------------------------------------------------------------------------


def _impressao(conteudo: bytes) -> str:
    return hashlib.sha256(conteudo).hexdigest()


def _csv(conteudo: bytes) -> list[dict[str, str]]:
    texto = conteudo.decode("utf-8-sig")
    return list(csv.DictReader(io.StringIO(texto, newline=""), delimiter=";"))


@dataclass
class Gravadas:
    """O que está no disco e vale: as versões do texto e as da ficha, por petição."""

    textos: dict[str, list[VersaoAcervo]] = field(default_factory=dict)
    fichas: dict[str, list[VersaoFicha]] = field(default_factory=dict)


def gravadas(arquivos: Arquivos, id_: str = "*") -> Gravadas:
    """De todas as petições ou de uma. Brief 062: o conjunto que uma queda deixou incompleto
    não vale."""
    textos: dict[str, dict[int, VersaoAcervo]] = {}
    fichas: dict[str, dict[int, VersaoFicha]] = {}
    for caminho in arquivos.listar(VERSOES, f"{id_}_r*.json"):
        v = arquivos.ler_json(caminho, VersaoAcervo)
        textos.setdefault(v.peticao, {})[v.numero] = v
    for caminho in arquivos.listar(FICHAS, f"{id_}_f*.json"):
        f = arquivos.ler_json(caminho, VersaoFicha)
        fichas.setdefault(f.peticao, {})[f.numero] = f

    def inteiro(x: VersaoAcervo | VersaoFicha) -> bool:
        junto = x.junto
        if junto is None:
            return True
        dela, da_ficha = textos.get(x.peticao, {}), fichas.get(x.peticao, {})
        partes = [dela.get(n) for n in junto.versoes]
        return all(y is not None and y.junto == junto for y in partes) and (
            junto.ficha is None
            or ((z := da_ficha.get(junto.ficha)) is not None and z.junto == junto)
        )

    dos_textos = {k: [d[n] for n in sorted(d) if inteiro(d[n])] for k, d in textos.items()}
    das_fichas = {k: [d[n] for n in sorted(d) if inteiro(d[n])] for k, d in fichas.items()}
    return Gravadas(
        {k: lista for k, lista in dos_textos.items() if lista},
        {k: lista for k, lista in das_fichas.items() if lista},
    )


def _versoes(arquivos: Arquivos) -> dict[str, list[VersaoAcervo]]:
    return gravadas(arquivos).textos


def campos_da_ficha(ficha: str) -> CamposDaFicha:
    """O que uma correção pode mudar, da ficha inteira de uma petição dos lotes."""
    lida = json.loads(ficha)
    return CamposDaFicha.model_validate(
        {k: lida[k] for k in CamposDaFicha.model_fields if k in lida}
    )


def _com_a_ficha(ficha: str, nova: CamposDaFicha) -> str:
    """A ficha inteira com os campos corrigidos; a ordem e os outros campos ficam."""
    lida = json.loads(ficha)
    for campo, valor in nova.model_dump().items():
        if campo in lida or valor:
            lida[campo] = valor
    return json.dumps(lida, ensure_ascii=False, indent=2)


@dataclass
class Acervo:
    """O banco inteiro na memória, na versão mais nova de cada petição."""

    servicos: Servicos
    peticoes: dict[str, Peticao] = field(default_factory=dict)
    versoes: dict[str, list[VersaoAcervo]] = field(default_factory=dict)
    fichas: dict[str, list[VersaoFicha]] = field(default_factory=dict)  # brief 062
    fora: list[tuple[str, str]] = field(default_factory=list)  # petição e motivo
    avisos: list[str] = field(default_factory=list)
    _indice_lido: tuple[bytes, list[dict[str, str]]] | None = None

    # --- cada parte do banco --------------------------------------------------

    def _ler_base(self) -> None:
        arquivos = self.servicos.arquivos
        banco = elementos.Banco(arquivos)
        aprovados = {e.id for e in revisao_trechos._aprovados_pelo_responsavel(banco)}
        for rodada, ficha in atualizacao.peticoes(arquivos):
            self._por_da_base(rodada, ficha.id, banco, aprovados)

    def reler_da_base(self, id_: str) -> None:
        """A petição-modelo depois de uma versão nova."""
        banco = elementos.Banco(self.servicos.arquivos)
        aprovados = {e.id for e in revisao_trechos._aprovados_pelo_responsavel(banco)}
        self._por_da_base(*da_base(id_), banco, aprovados)

    def _por_da_base(
        self, rodada: str, caso: str, banco: elementos.Banco, aprovados: Collection[str]
    ) -> None:
        arquivos = self.servicos.arquivos
        ficha = atualizacao._ficha(arquivos, rodada, caso)
        versao, lista = atualizacao.blocos_atuais(arquivos, rodada, caso, banco)
        id_ = f"{rodada}_{caso}"
        self.peticoes[id_] = Peticao(
            id=id_,
            origem=BASE,
            tipo=ficha.rotulo,
            area=ficha.area,
            rito=ficha.rito,
            texto=versao.marcada,
            numero=versao.numero,
            trechos=tuple(
                Trecho(
                    b.parte,
                    b.codigo,
                    b.variante,
                    b.texto,
                    exemplo=b.trecho,
                    aprovado=b.trecho in aprovados,
                )
                for b in lista
            ),
        )

    def _ler_lotes(self) -> None:
        pasta = self.servicos.lotes
        if pasta is None:  # programa montado sem os lotes
            return
        if not pasta.existe():
            onde = self.servicos.config.geral.acervo.pasta_dos_lotes
            self.avisos.append(f"A pasta dos lotes ({onde}) não existe: eles ficaram de fora.")
            return
        for linha in self._indice(pasta):
            if linha["situacao"] == CONFERIDA:
                self._por_do_lote(pasta, linha)

    def _por_do_lote(self, pasta: PastaDeLeitura, linha: dict[str, str]) -> None:
        id_, lote = linha["id"], linha["lote"]
        if not (_NOME_SEGURO.fullmatch(id_) and _NOME_SEGURO.fullmatch(lote)):
            self.fora.append((id_, "id ou lote que não serve para nome de arquivo"))
            return
        try:
            original = pasta.ler_bytes(f"lote_{lote}/{id_}.md")
            da_ficha = pasta.ler_bytes(f"lote_{lote}/{id_}.json")
            inteira = da_ficha.decode("utf-8")
            sha256 = _impressao(da_ficha)
            corrigidas = self.fichas.get(id_, [])
            if any(f.sha256_original != sha256 for f in corrigidas):
                self.fora.append((id_, MUDOU))
                return
            if corrigidas:  # brief 062
                inteira = _com_a_ficha(inteira, corrigidas[-1].nova)
            ficha = json.loads(inteira)
            rito = str(ficha["rito"])
            normas = tuple(str(n) for n in ficha.get("normas", []))
        except (ErroArquivo, ValueError, KeyError, TypeError) as erro:
            self.fora.append((id_, f"não consegui ler: {erro}"))
            return
        campos = ("id", "tipo", "area", "materia", "tese", "rito", "polo", "situacao_de_fato")
        do_caso = {c: ficha.get(c, "") for c in campos}
        self._por(
            Peticao(
                id=id_,
                origem=LOTES,
                tipo=linha["tipo"],
                area=linha["area"],
                rito=rito,
                texto=original.decode("utf-8"),
                numero=1,
                trechos=(),
                sha256=_impressao(original),
                ficha=json.dumps(do_caso, ensure_ascii=False, indent=2),
                normas=normas,
                ficha_inteira=inteira,
                numero_da_ficha=corrigidas[-1].numero if corrigidas else 1,
                sha256_da_ficha=sha256,
            )
        )

    def reler_do_lote(self, id_: str) -> Peticao | None:
        """Brief 062: a petição como está agora no disco, sem ler o banco inteiro; None se saiu
        do alcance."""
        agora = gravadas(self.servicos.arquivos, id_)
        self.versoes[id_] = agora.textos.get(id_, [])
        self.fichas[id_] = agora.fichas.get(id_, [])
        self.peticoes.pop(id_, None)
        pasta = self.servicos.lotes
        if pasta is not None and pasta.existe():
            for linha in self._indice(pasta):
                if linha["id"] == id_ and linha["situacao"] == CONFERIDA:
                    self._por_do_lote(pasta, linha)
        return self.peticoes.get(id_)

    def _indice(self, pasta: PastaDeLeitura) -> list[dict[str, str]]:
        conteudo = pasta.ler_bytes(INDICE)
        if self._indice_lido is None or self._indice_lido[0] != conteudo:
            self._indice_lido = conteudo, _csv(conteudo)
        return self._indice_lido[1]

    def _ler_rodadas(self) -> None:
        arquivos = self.servicos.arquivos
        for caminho in arquivos.listar(APROVADAS, "r[0-9][0-9]_*_v?.md"):
            id_ = PurePosixPath(caminho).stem
            achado = _DA_RODADA.match(id_)
            if achado is None or not arquivos.existe(f"saida/pacotes/{achado[2]}/{id_}.md"):
                continue  # só depois de publicada
            ref = RefPeca(achado[1], achado[2], int(achado[3]), int(achado[4]))
            ficha = revisao_fabrica._ficha(ref, arquivos)
            original = arquivos.ler_bytes(caminho)
            do_caso = {
                "id": id_,
                "tipo": ficha.tipo,
                "materia": ficha.casa_matriz.materia,
                "tese": ficha.casa_matriz.tese,
                "rito": ficha.processo.rito,
                "polo": ficha.casa_matriz.polo,
                "situacao_de_fato": "; ".join(f.descricao for f in ficha.fatos),
            }
            self._por(
                Peticao(
                    id=id_,
                    origem=RODADAS,
                    tipo=ficha.tipo,
                    area="",
                    rito=ficha.processo.rito,
                    texto=original.decode("utf-8"),
                    numero=1,
                    trechos=(),
                    sha256=_impressao(original),
                    ficha=json.dumps(do_caso, ensure_ascii=False, indent=2),
                )
            )

    def _por(self, p: Peticao) -> None:
        """Fora da base: o original, ou a versão corrigida mais nova dele."""
        feitas = self.versoes.get(p.id, [])
        if any(v.sha256_original != p.sha256 for v in feitas):
            self.fora.append((p.id, MUDOU))
            return
        if feitas:
            numero = feitas[-1].numero
            texto = self.servicos.arquivos.ler_bytes(_caminho(p.id, numero)).decode("utf-8")
            p = replace(p, texto=texto, numero=numero)
        try:
            self.peticoes[p.id] = self._com_trechos(p)
        except ValueError as erro:  # marcador fora do lugar
            self.fora.append((p.id, f"não consegui separar os trechos: {erro}"))

    def _com_trechos(self, p: Peticao) -> Peticao:
        if p.origem == LOTES:
            return replace(p, trechos=_dos_marcadores(p.texto))
        achado = _DA_RODADA.match(p.id)
        assert achado is not None
        return replace(p, trechos=_dos_titulos(p.texto, achado[2], self.servicos.arquivos))

    # --- a troca de um trecho -------------------------------------------------

    def previa(self, p: Peticao, trecho: Trecho, novo: str) -> str:
        """A petição de fora da base com o trecho trocado, sem gravar."""
        return _trocar_linhas(p.texto, trecho, novo)

    def trocar(
        self,
        p: Peticao,
        trecho: Trecho,
        novo: str,
        causa: str,
        camada: CamadaDaTroca,
        acao: str = "trocar",
        ocorrencias: int = 1,
        justificativa: str = "",
        restaura: str | None = None,
        exemplo: str | None = None,
    ) -> None:
        """Grava a versão nova da petição e passa a usá-la. `restaura`: na base, o trecho
        que volta no desfazer e no refazer. `exemplo`: na base, o do banco que já tem o
        texto novo."""
        servicos = self.servicos
        if p.origem == BASE:
            rodada, caso = da_base(p.id)
            atualizacao.trocar_sem_ia(
                rodada,
                caso,
                trecho.exemplo,
                novo,
                servicos,
                origem=camada if acao == "trocar" else acao,
                causa=causa,
                justificativa=justificativa,
                existente=exemplo,
                restaura=restaura,
                ocorrencias=ocorrencias,
            )
            self.reler_da_base(p.id)
            return
        texto = _trocar_linhas(p.texto, trecho, novo)
        numero = self._gravar_texto(p, texto)
        versao = VersaoAcervo.model_validate(
            {
                "peticao": p.id,
                "numero": numero,
                "causa": causa,
                "camada": camada,
                "acao": acao,
                "parte": trecho.parte,
                "codigo": trecho.codigo,
                "variante": trecho.variante,
                "texto_antigo": trecho.texto,
                "texto_novo": novo,
                "ocorrencias": ocorrencias,
                "justificativa": justificativa,
                "sha256_original": p.sha256,
                "data": servicos.relogio(),
            }
        )
        servicos.arquivos.gravar_json(f"{VERSOES}/{p.id}_r{numero}.json", versao)
        self.versoes.setdefault(p.id, []).append(versao)
        self.peticoes[p.id] = self._com_trechos(replace(p, texto=texto, numero=numero))

    def trocar_juntas(
        self,
        p: Peticao,
        novos: Mapping[int, str],
        ficha: CamposDaFicha | None,
        causa: str,
        origem: str,
        acao: str = "trocar",
        justificativas: Mapping[int, str] | None = None,
        ja_lidas: Mapping[int, list[str]] | None = None,
    ) -> Peticao:
        """Brief 062: vários trechos (parte → texto novo) e a ficha de uma petição dos lotes, um
        conjunto só. Uma versão por trecho. Os textos vão antes; as que dizem que a versão existe,
        depois; e nenhuma vale até a última ser gravada."""
        assert p.origem == LOTES
        arquivos, atual = self.servicos.arquivos, p
        justificativas, ja_lidas = justificativas or {}, ja_lidas or {}
        passos: list[tuple[int, Trecho, str]] = []
        for parte in sorted(novos):
            trecho = atual.trecho(parte)
            assert trecho is not None
            texto = _trocar_linhas(atual.texto, trecho, novos[parte])
            numero = self._gravar_texto(atual, texto)
            passos.append((numero, trecho, novos[parte]))
            atual = self._com_trechos(replace(atual, texto=texto, numero=numero))
        da_ficha = p.numero_da_ficha
        while ficha is not None:
            da_ficha += 1
            if not arquivos.existe(f"{FICHAS}/{p.id}_f{da_ficha}.json"):
                break
        junto = Conjunto(
            origem=origem,
            versoes=[n for n, _, _ in passos],
            ficha=da_ficha if ficha is not None else None,
        )
        comum = {"peticao": p.id, "causa": causa, "acao": acao, "junto": junto}
        agora = self.servicos.relogio()
        for numero, trecho, novo in passos:
            versao = VersaoAcervo.model_validate(
                comum
                | {
                    "numero": numero,
                    "camada": "conteudo",
                    "parte": trecho.parte,
                    "codigo": trecho.codigo,
                    "variante": trecho.variante,
                    "texto_antigo": trecho.texto,
                    "texto_novo": novo,
                    "ocorrencias": 1,
                    "justificativa": justificativas.get(trecho.parte, ""),
                    "sha256_original": p.sha256,
                    "data": agora,
                    "ja_lidas": ja_lidas.get(trecho.parte, []),
                }
            )
            arquivos.gravar_json(f"{VERSOES}/{p.id}_r{numero}.json", versao)
        if ficha is not None:
            versao_da_ficha = VersaoFicha.model_validate(
                comum
                | {
                    "numero": da_ficha,
                    "antiga": campos_da_ficha(p.ficha_inteira),
                    "nova": ficha,
                    "justificativa": justificativas.get(0, ""),
                    "sha256_original": p.sha256_da_ficha,
                    "data": agora,
                }
            )
            arquivos.gravar_json(f"{FICHAS}/{p.id}_f{da_ficha}.json", versao_da_ficha)
        nova = self.reler_do_lote(p.id)
        assert nova is not None
        return nova

    def _gravar_texto(self, p: Peticao, texto: str) -> int:
        """O `.md` da versão nova; o de uma interrupção serve se for igual. Brief 062: o número de
        um conjunto que ficou incompleto não é usado de novo."""
        arquivos = self.servicos.arquivos
        for numero in itertools.count(p.numero + 1):
            caminho = _caminho(p.id, numero)
            if arquivos.existe(f"{VERSOES}/{p.id}_r{numero}.json"):
                continue
            if not arquivos.existe(caminho):
                arquivos.gravar_texto(caminho, texto)
                return numero
            if arquivos.ler_bytes(caminho) == texto.encode("utf-8"):
                return numero
        raise AssertionError("inalcançável")


def _caminho(id_: str, numero: int) -> str:
    return f"{VERSOES}/{id_}_r{numero}.md"


def da_base(id_: str) -> tuple[str, str]:
    """`b01_B03` → rodada e petição."""
    achado = _DA_BASE.match(id_)
    if achado is None:
        raise ErroAcervo(f"{id_}: não é petição-modelo")
    return achado[1], achado[2]


def ler(servicos: Servicos) -> Acervo:
    no_disco = gravadas(servicos.arquivos)
    acervo = Acervo(servicos, versoes=no_disco.textos, fichas=no_disco.fichas)
    acervo._ler_base()
    acervo._ler_lotes()
    acervo._ler_rodadas()
    return acervo


def versao_atual(id_: str, servicos: Servicos) -> str:
    """O texto mais novo da petição, como está gravado: a versão corrigida ou, sem ela, o
    original. Original que mudou depois da correção levanta `ErroAcervo`."""
    if _DA_BASE.match(id_):
        rodada, caso = da_base(id_)
        return atualizacao.versao_atual(servicos.arquivos, rodada, caso).marcada
    no_disco = gravadas(servicos.arquivos)
    acervo = Acervo(servicos, versoes=no_disco.textos, fichas=no_disco.fichas)
    if _DA_RODADA.match(id_):
        acervo._ler_rodadas()
    else:
        acervo._ler_lotes()
    peticao = acervo.peticoes.get(id_)
    if peticao is None:
        motivo = dict(acervo.fora).get(id_, "não está no banco")
        raise ErroAcervo(f"{id_}: {motivo}")
    return peticao.texto


# ---------------------------------------------------------------------------
# As normas conferidas nos lotes
# ---------------------------------------------------------------------------

_OFICIAIS = (".gov.br", ".jus.br", ".leg.br", ".mp.br")
_TRIBUNAIS = {
    "STJ": "Superior Tribunal de Justiça",
    "STF": "Supremo Tribunal Federal",
    "TST": "Tribunal Superior do Trabalho",
    "TNU": "Turma Nacional de Uniformização",
    "TSE": "Tribunal Superior Eleitoral",
    "TCU": "Tribunal de Contas da União",
}
_NOMES = "|".join([*_TRIBUNAIS, *_TRIBUNAIS.values()])
_ENUNCIADO = re.compile(
    r"\b(?P<especie>(?i:s[úu]mula\s+vinculante|s[úu]mula|tema))"
    rf"(?:\s+(?:d[oa]\s+)?(?P<antes>{_NOMES}))?\s+(?:n[.º°]*\s*)?(?P<numero>\d+(?:\.\d{{3}})*)"
    rf"(?:\s+(?:da\s+repercuss[ãa]o\s+geral\s+)?d[oa]\s+(?P<depois>{_NOMES}))?"
)
_ATO = re.compile(r"(\d[\d.]*)(?:-[A-Z])?/\d{4}")

Chave = tuple[str, ...]


@dataclass(frozen=True)
class _Lidas:
    """O que um texto cita: as chaves, e o começo do que ficou sem lei."""

    artigos: frozenset[Chave]
    enunciados: frozenset[Chave]
    sem_lei: frozenset[str]


def _oficial(fonte: str) -> bool:
    endereco = urlsplit(fonte.strip())
    return endereco.scheme in ("http", "https") and (endereco.hostname or "").endswith(_OFICIAIS)


def _dobrado(texto: str) -> str:
    return " ".join(citacoes.dobrar(texto).lower().split())


def _enunciados(texto: str) -> list[tuple[str, Chave]]:
    lidos: list[tuple[str, Chave]] = []
    for m in _ENUNCIADO.finditer(texto):
        dito = m["antes"] or m["depois"] or ""
        tribunal = next((s for s, nome in _TRIBUNAIS.items() if dito in (s, nome)), "")
        especie = _dobrado(m["especie"])
        if "vinculante" in especie:
            tribunal = "STF"
        numero = str(int(m["numero"].replace(".", "")))
        lidos.append((m.group(), (especie, numero, tribunal)))
    return lidos


def _com_o_que_diz(norma: str, diz: str) -> str:
    return f"{norma}: {diz}" if diz else norma


class NormasDosLotes:
    """`normas_conferidas.csv`, só as linhas com link oficial, e a tabela da fábrica.

    `novas_sem_prova` diz as normas que o texto novo cita, o antigo não citava e nenhuma
    das duas listas confirma. O que não dá para identificar conta como não confirmado."""

    def __init__(self, servicos: Servicos) -> None:
        self._normas = citacoes.normas(servicos.arquivos)
        pasta = servicos.lotes
        linhas: list[dict[str, str]] = []
        if pasta is not None and pasta.existe():
            try:
                linhas = _csv(pasta.ler_bytes(NORMAS))
            except ErroArquivo:
                linhas = []
        self._linhas = [x for x in linhas if _oficial(x["fonte"])]
        self._diplomas = self._ler_diplomas()
        self._ja_provados: dict[str, frozenset[Chave]] = {}

    def _ler_diplomas(self) -> list[Diploma]:
        tabela: TabelaNormas = self._normas.tabela
        da_tabela = [[d.nome, *d.formas] for d in tabela.diplomas]
        nomes = dict.fromkeys(
            x["diploma"] for x in self._linhas if x["dispositivo"].strip().lower().startswith("art")
        )
        diplomas = []
        for nome in nomes:
            formas = [nome, *citacoes.OUTRAS_FORMAS.get(nome, [])]
            formas += [f for grupo in da_tabela if nome in grupo for f in grupo]
            diplomas.append(Diploma(id=nome, nome=nome, formas=list(dict.fromkeys(formas))))
        ja_lidas = {f for d in diplomas for f in d.formas}
        diplomas += [
            Diploma(id=d.nome, nome=d.nome, formas=[d.nome, *d.formas])
            for d in self._normas.diplomas  # brief 056: e as leis que só o responsável citou
            if d.nome not in ja_lidas
        ]
        return diplomas

    def _presentes(self, texto: str) -> list[Diploma]:
        """Só os que podem estar no texto: com a lista inteira a leitura demora muito."""
        liso = _dobrado(texto)
        numeros = liso.replace(".", "")

        def esta(forma: str) -> bool:
            ato = _ATO.search(forma)
            if ato is not None:
                return ato[1].replace(".", "") in numeros
            return _dobrado(forma) in liso

        return [d for d in self._diplomas if any(esta(f) for f in d.formas)]

    def _ler(self, texto: str) -> _Lidas:
        leitura = citacoes.ler(texto, self._presentes(texto))
        return _Lidas(
            frozenset(
                (c.diploma, c.artigo, c.paragrafo, c.inciso or "", c.alinea or "")
                for c in leitura.resolvidas
            ),
            frozenset(chave for _, chave in _enunciados(texto)),
            frozenset(_dobrado(n.trecho) for n in leitura.nao_resolvidas),
        )

    @functools.cached_property
    def _artigos_por_diploma(self) -> Mapping[str, list[str]]:
        achados: dict[str, list[str]] = {}
        for x in self._linhas:
            achados.setdefault(x["diploma"], []).append(x["dispositivo"])
        return achados

    def _provados(self, diploma: str) -> frozenset[Chave]:
        """Os dispositivos da lista, lidos pelo mesmo leitor das petições."""
        if diploma in self._ja_provados:
            return self._ja_provados[diploma]
        d = next(d for d in self._diplomas if d.id == diploma)
        chaves: set[Chave] = set()
        for dispositivo in self._artigos_por_diploma.get(diploma, []):
            for c in citacoes.ler(f"{dispositivo} do {d.formas[0]}", [d]).resolvidas:
                chaves.add((c.diploma, c.artigo, c.paragrafo, c.inciso or "", c.alinea or ""))
                chaves.add((c.diploma, c.artigo, "caput", "", ""))  # o artigo existe
        self._ja_provados[diploma] = frozenset(chaves)
        return self._ja_provados[diploma]

    @functools.cached_property
    def _enunciados_provados(self) -> frozenset[Chave]:
        return frozenset(
            chave
            for x in self._linhas
            for _, chave in _enunciados(f"{x['dispositivo'].split('(')[0]} do {x['diploma']}")
        ) | frozenset(  # brief 056: os que o responsável citou
            chave for n in self._normas.do_responsavel for _, chave in _enunciados(n.trecho)
        )

    def novas_sem_prova(self, antigo: str, novo: str) -> list[str]:
        if antigo == novo:
            return []
        fora: list[str] = []
        antes, depois = self._ler(antigo), self._ler(novo)
        na_fabrica = self._na_tabela_da_fabrica(novo)
        for chave in sorted(depois.artigos - antes.artigos):
            if chave not in self._provados(chave[0]) and chave not in na_fabrica:
                partes = [f"art. {chave[1]}", *(x for x in chave[2:] if x and x != "caput")]
                fora.append(f"{', '.join(partes)} ({chave[0]})")
        for especie, numero, tribunal in sorted(depois.enunciados - antes.enunciados):
            if not tribunal or (especie, numero, tribunal) not in self._enunciados_provados:
                fora.append(f"{especie} {numero}{f' do {tribunal}' if tribunal else ''}")
        fora += [f"artigo sem o nome da lei: {x}" for x in sorted(depois.sem_lei - antes.sem_lei)]
        # O que a tabela da fábrica não conhece e nenhuma leitura acima explicou.
        ja_bloqueadas = {_dobrado(x) for x in self._normas.bloqueadas(antigo)}
        fora += [
            trecho
            for trecho in self._normas.bloqueadas(novo)
            if _dobrado(trecho) not in ja_bloqueadas
            and not _ENUNCIADO.fullmatch(trecho)  # súmula ou tema: conferido acima
            and not self._cita_a_lista(trecho)  # o artigo da lei foi conferido acima
        ]
        return list(dict.fromkeys(fora))

    # --- brief 056: as normas do responsável ------------------------------------

    def lidas(self, texto: str) -> list[citacoes.NormaLida]:
        """Toda norma citada no texto; a de fora da tabela, com o nome que a lista lhe dá."""
        return citacoes.lidas(
            texto, self._normas.tabela, self._normas.formas, self._presentes(texto)
        )

    def _da_lista(self, norma: citacoes.NormaLida) -> Diploma | None:
        """A lei da norma na lista dos lotes, também quando é da tabela da fábrica."""
        if norma.diploma is None:
            return None
        da_tabela = [d for d in self._normas.tabela.diplomas if d.id == norma.diploma]
        nomes = {norma.diploma} | {f for d in da_tabela for f in (d.nome, *d.formas)}
        return next((d for d in self._diplomas if nomes & {d.nome, *d.formas}), None)

    def _linha_de(self, norma: citacoes.NormaLida) -> dict[str, str] | None:
        """A linha da lista que traz exatamente este dispositivo ou enunciado."""
        if norma.diploma is None:
            pedidas = {chave for _, chave in _enunciados(norma.trecho) if chave[2]}
            for x in self._linhas:
                dito = f"{x['dispositivo'].split('(')[0]} do {x['diploma']}"
                if pedidas & {chave for _, chave in _enunciados(dito)}:
                    return x
            return None
        lei = self._da_lista(norma)
        if lei is None or norma.artigo is None:
            return None
        pedida = citacoes.chave_da_norma(replace(norma, diploma=lei.id))
        numero = norma.artigo.partition("-")[0]
        for x in self._linhas:
            dito = x["dispositivo"].replace(".", "")
            if x["diploma"] != lei.id or numero not in dito:
                continue
            lida = citacoes.ler(f"{x['dispositivo']} do {lei.formas[0]}", [lei])
            if any(citacoes.chave_da_citacao(c) == pedida for c in lida.resolvidas):
                return x
        return None

    def prova(self, norma: citacoes.NormaLida) -> tuple[str, str]:
        """O link oficial e o que a norma diz: os do dispositivo; sem ele na lista, o link da
        mesma lei, na tabela ou na lista; sem nenhum, vazios."""
        linha = self._linha_de(norma)
        if linha is not None:
            return linha["fonte"].strip(), linha["o_que_diz"].strip()
        da_tabela = self._normas.tabela.dispositivos
        fontes = [d.fonte for d in da_tabela if d.diploma == norma.diploma and _oficial(d.fonte)]
        lei = self._da_lista(norma)
        fontes += [x["fonte"].strip() for x in self._linhas if lei and x["diploma"] == lei.id]
        return (fontes[0] if fontes else ""), ""

    def em_linha(self, norma: citacoes.NormaLida) -> str:
        """ "art. 39, III, do CDC: venda casada, serviço não pedido", para o pedido à IA."""
        tabela = self._normas.tabela
        dispositivo = citacoes.na_tabela(norma, tabela)
        diz = dispositivo.assunto if dispositivo is not None else self.prova(norma)[1]
        return _com_o_que_diz(citacoes.rotulo(norma, tabela), diz)

    def da_ficha(self, escrita: str) -> str:
        """O mesmo, para a norma como a ficha da petição a traz ("CPC, art. 104")."""
        if escrita not in self._das_fichas:
            exata = self._por_nome.get(escrita)
            if exata is not None:
                diz = exata["o_que_diz"].strip()
            else:
                ditas = [self.em_linha(n).partition(": ")[2] for n in self.lidas(escrita)]
                diz = "; ".join(dict.fromkeys(d for d in ditas if d))
            self._das_fichas[escrita] = _com_o_que_diz(escrita, diz)
        return self._das_fichas[escrita]

    @functools.cached_property
    def _por_nome(self) -> Mapping[str, dict[str, str]]:
        return {f"{x['diploma']}, {x['dispositivo']}": x for x in self._linhas}

    @functools.cached_property
    def _das_fichas(self) -> dict[str, str]:
        return {}

    def _cita_a_lista(self, trecho: str) -> bool:
        """ "Lei nº 9.656, de 3 de junho de 1998" é o diploma "Lei 9.656/1998" da lista; e
        "art. 35-C da Lei 9.656/1998" cita um dispositivo dele."""
        presentes = self._presentes(trecho)
        if not presentes:
            return False
        lida = citacoes.ler(trecho, presentes)
        if not lida.resolvidas:
            lida = citacoes.ler(f"art. 1º da {trecho}", presentes)
        return bool(lida.resolvidas) and not lida.nao_resolvidas

    def _na_tabela_da_fabrica(self, texto: str) -> frozenset[Chave]:
        """As citações do texto que a tabela da fábrica confirma, com o nome da lista."""
        conferida = self._normas.conferir(texto)
        reprovados = {d.extraido for d in conferida.item.divergencias}
        nomes = {d.id: {d.nome, *d.formas} for d in self._normas.diplomas}
        chaves: set[Chave] = set()
        for c in conferida.resolvidas:
            if c.trecho in reprovados:
                continue
            for d in self._diplomas:
                if nomes[c.diploma] & {d.nome, *d.formas}:
                    chaves.add((d.id, c.artigo, c.paragrafo, c.inciso or "", c.alinea or ""))
        return frozenset(chaves)
