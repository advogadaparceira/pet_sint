"""O que o programa confere antes da outra IA, e o que ele aceita dela (brief 062, seções 2 e 3)."""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, field

from conserto.formatos import (
    Config,
    Estado,
    RespostaDaConferencia,
    RespostaDoConserto,
    Troca,
    TrocaDaFicha,
)
from conserto.montar import (
    Caso,
    Mudanca,
    Normas,
    com_o_conserto,
    mudanca_da_ficha,
    texto_para_conferir,
)
from fabrica import acervo, base, propagacao
from fabrica.comum.formatos import CamposDaFicha
from fabrica.conferencia import citacoes
from fabrica.estado import Servicos

__all__ = ["Conferidor", "Proposta", "Recusada", "motivos_da_conferencia"]

_CAMPO = re.compile(r"\[[A-ZÀ-ÖØ-Þ0-9ªº°/.,:;()§%$ –-]+\]")
_LISTAS = ("fatos_a_substituir", "pedidos", "normas")


class Recusada(Exception):
    """A resposta de quem escreve não serve; `motivos` vai no reenvio."""

    def __init__(self, motivos: Sequence[str]) -> None:
        self.motivos = list(dict.fromkeys(motivos))
        super().__init__("; ".join(self.motivos))


@dataclass
class Proposta:
    """O conserto que passou pelo programa."""

    estados: tuple[Estado, ...]  # na ordem dos problemas
    porques: tuple[str, ...]
    normas_que_faltam: tuple[str, ...]
    novos: dict[int, str] = field(default_factory=dict)  # parte → texto novo
    ficha: CamposDaFicha | None = None
    consertada: acervo.Peticao | None = None
    mudancas: list[Mudanca] = field(default_factory=list)
    numeros_por_parte: dict[int, set[int]] = field(default_factory=dict)  # 0 é a ficha
    acrescentadas: list[str] = field(default_factory=list)  # as normas a julgar, numeradas
    quantas_normas: int = 0

    @property
    def muda(self) -> bool:
        return bool(self.novos) or self.ficha is not None

    @property
    def a_conferir(self) -> bool:
        """Há o que perguntar à outra IA: algum problema que não ficou à espera de norma."""
        return any(e != "precisa_de_norma" for e in self.estados)

    def texto_para_conferir(self, caso: Caso) -> str:
        assert self.consertada is not None
        return texto_para_conferir(
            caso, self.consertada, self.estados, self.mudancas, self.acrescentadas
        )


def _numeros(motivo: str, numeros: Sequence[int]) -> Iterator[str]:
    if numeros:
        yield f"{motivo}: {', '.join(map(str, sorted(numeros)))}"


class Conferidor:
    def __init__(
        self, servicos: Servicos, config: Config, normas: Normas, banco: acervo.Acervo
    ) -> None:
        self._servicos = servicos
        self._config = config
        self._normas = normas
        self._banco = banco
        self._programa = propagacao.Conferente(servicos)

    # --- a resposta de quem escreve -------------------------------------------------------

    def conferir(self, caso: Caso, resposta: RespostaDoConserto) -> Proposta:
        if motivos := list(self._das_respostas(caso, resposta)):
            raise Recusada(motivos)
        por_numero = {x.numero: x for x in resposta.problemas}
        em_ordem = [por_numero[n] for n in range(1, len(caso.problemas) + 1)]
        proposta = Proposta(
            tuple(x.resposta for x in em_ordem),
            tuple(x.porque for x in em_ordem),
            tuple(x.norma_que_falta.strip() for x in em_ordem),
        )
        motivos = [
            *self._trocar_no_texto(caso, resposta.trocas, proposta),
            *self._trocar_na_ficha(caso, resposta.trocas_da_ficha, proposta),
        ]
        if motivos:
            raise Recusada(motivos)
        p = caso.peticao
        ficha = p.ficha_inteira
        if proposta.ficha is not None:
            ficha = acervo._com_a_ficha(ficha, proposta.ficha)
        proposta.consertada = com_o_conserto(p, self._banco, proposta.novos, ficha)
        self._numerar_normas(p, proposta)
        return proposta

    @staticmethod
    def _das_respostas(caso: Caso, resposta: RespostaDoConserto) -> Iterator[str]:
        """Seção 2, item 1."""
        existem = set(range(1, len(caso.problemas) + 1))
        ditos = Counter(x.numero for x in resposta.problemas)
        yield from _numeros("faltou responder aos problemas", [*(existem - set(ditos))])
        yield from _numeros("estes problemas não existem", [*(set(ditos) - existem)])
        yield from _numeros("mais de uma resposta", [n for n, v in ditos.items() if v > 1])
        consertados = {x.numero for x in resposta.problemas if x.resposta == "consertado"}
        trocas: list[Troca | TrocaDaFicha] = [*resposta.trocas, *resposta.trocas_da_ficha]
        citados = {n for t in trocas for n in t.problemas}
        yield from _numeros(
            "a resposta é “consertado”, e nenhuma troca cita o problema", [*(consertados - citados)]
        )
        yield from _numeros(
            "a troca cita um problema que não está como “consertado”", [*(citados - consertados)]
        )
        for t in trocas:
            if not t.problemas:
                yield f"a troca não diz de que problema é: “{_curto(t.sai or t.entra)}”"
            if t.sai == t.entra:
                yield f"a troca não muda nada: “{_curto(t.sai)}”"

    # --- o texto --------------------------------------------------------------------------

    def _trocar_no_texto(
        self, caso: Caso, trocas: Sequence[Troca], proposta: Proposta
    ) -> Iterator[str]:
        p = caso.peticao
        por_parte: dict[int, list[tuple[int, int, Troca]]] = {}
        for t in trocas:
            onde = _onde(p, t.sai)
            if isinstance(onde, str):
                yield f"{onde}: “{_curto(t.sai)}”"
                continue
            parte, inicio = onde
            por_parte.setdefault(parte, []).append((inicio, inicio + len(t.sai), t))
        for parte, dela in sorted(por_parte.items()):
            trecho = p.trecho(parte)
            assert trecho is not None
            dela.sort(key=lambda x: x[0])
            if any(a[1] > b[0] for a, b in zip(dela, dela[1:], strict=False)):
                yield f"duas trocas mudam o mesmo texto, no trecho {parte}: junte-as numa só"
                continue
            novo = trecho.texto
            for inicio, fim, t in reversed(dela):
                novo = novo[:inicio] + t.entra + novo[fim:]
            novo = self._completo(p, novo.strip("\n"))
            yield from (f"trecho {parte}: {m}" for m in self._do_trecho(caso, trecho, novo))
            proposta.novos[parte] = novo
            proposta.numeros_por_parte[parte] = {n for _, _, t in dela for n in t.problemas}
            proposta.mudancas += [
                Mudanca(
                    f"trecho {parte}", t.sai, self._completo(p, t.entra), tuple(sorted(t.problemas))
                )
                for _, _, t in dela
            ]

    def _completo(self, p: acervo.Peticao, texto: str) -> str:
        """Item 5: o programa põe a lei e o número."""
        completador = self._programa.completador
        resolvido = completador.resolver(p.id, texto).texto
        return completador.completar(resolvido, p.normas, p.texto).texto

    def _do_trecho(self, caso: Caso, t: acervo.Trecho, novo: str) -> Iterator[str]:
        p = caso.peticao
        if quebra := self._programa.quebra(t, novo):  # item 3
            yield quebra
            return
        for achado in self._programa.do_conteudo(propagacao.CONSERTO, p, t, novo):
            campo = achado.removeprefix("campo fora do padrão: ")
            if campo == achado or not _CAMPO.fullmatch(campo):
                yield achado
        yield from self._normas_de_fora(caso, p.texto, novo)
        yield from self._programa.incompletas(t.texto, novo)
        yield from self._recados(p.texto, novo)

    def _normas_de_fora(self, caso: Caso, antigo: str, novo: str) -> Iterator[str]:
        """Item 4: a norma que a petição não citava só pode vir da lista recebida."""
        for n in self._normas.do_pedido.acrescentadas(antigo, novo):
            if not any(_cobre(x, n) for x in caso.permitidas.lidas):
                yield f"norma que não está na lista de normas permitidas: {n.trecho}"

    def _recados(self, antigo: str, novo: str) -> Iterator[str]:
        """Item 6."""
        antes, depois = _liso(antigo), _liso(novo)
        for recado in self._config.recados:
            if recado in depois and recado not in antes:
                yield f"ficou no texto um recado a quem escreve: “{recado}”"

    # --- a ficha --------------------------------------------------------------------------

    def _trocar_na_ficha(
        self, caso: Caso, trocas: Sequence[TrocaDaFicha], proposta: Proposta
    ) -> Iterator[str]:
        if not trocas:
            return
        p = caso.peticao
        antiga = acervo.campos_da_ficha(p.ficha_inteira)
        campos: dict[str, str | list[str]] = antiga.model_dump()
        for t in trocas:
            valor = campos[t.campo]
            if isinstance(valor, list):
                if t.sai and valor.count(t.sai) != 1:
                    yield f"ficha, {t.campo}: “{_curto(t.sai)}” não é uma das linhas da lista"
                    continue
                onde = valor.index(t.sai) if t.sai else len(valor)
                novo = [t.entra] if t.entra else []
                campos[t.campo] = [*valor[:onde], *novo, *valor[onde + bool(t.sai) :]]
            elif not t.sai:
                campos[t.campo] = f"{valor} {t.entra}".strip()
            elif valor.count(t.sai) != 1:
                yield f"ficha, {t.campo}: o que sai tem de aparecer uma vez: “{_curto(t.sai)}”"
            else:
                campos[t.campo] = valor.replace(t.sai, t.entra).strip()
        nova = CamposDaFicha.model_validate(campos)
        if nova == antiga:
            yield "as trocas da ficha não mudam nada"
            return
        yield from (f"ficha: {m}" for m in self._da_ficha(caso, antiga, nova))
        proposta.ficha = nova
        proposta.numeros_por_parte[propagacao.FICHA] = {n for t in trocas for n in t.problemas}
        proposta.mudancas += [mudanca_da_ficha(t) for t in trocas]

    def _da_ficha(self, caso: Caso, antiga: CamposDaFicha, nova: CamposDaFicha) -> Iterator[str]:
        for norma in nova.normas:
            if norma not in antiga.normas and norma not in caso.permitidas.na_ficha:
                yield (
                    "a norma tem de ser escrita como está na lista de normas permitidas: "
                    f"“{_curto(norma)}”"
                )
        antes, depois = _corrido(antiga), _corrido(nova)
        for campo in CamposDaFicha.model_fields:
            if getattr(antiga, campo) and not getattr(nova, campo):
                yield f"o campo {campo} ficaria vazio"
        yield from self._normas_de_fora(caso, f"{caso.peticao.texto}\n{antes}", depois)
        yield from self._recados(antes, depois)
        ja = {d.extraido for d in base.campos_fora(antes)}
        for d in base.campos_fora(depois):
            if d.extraido not in ja:
                yield f"dado que parece real ({d.regra}): {d.extraido}"

    # --- as normas a julgar ---------------------------------------------------------------

    def _numerar_normas(self, p: acervo.Peticao, proposta: Proposta) -> None:
        """Seção 3: por trecho, a norma que ele não citava, com o que a lista diz dela e das
        outras partes do mesmo artigo."""
        do_pedido = self._normas.do_pedido
        for parte, novo in sorted(proposta.novos.items()):
            trecho = p.trecho(parte)
            assert trecho is not None
            for n in do_pedido.acrescentadas(trecho.texto, novo):
                proposta.quantas_normas += 1
                dita = self._normas.lotes.em_linha(n)
                proposta.acrescentadas += [
                    f"{proposta.quantas_normas}. no trecho {parte}, {dita}",
                    *(f"   - no mesmo artigo, {x}" for x in do_pedido._do_mesmo_artigo(n)),
                ]


def _corrido(ficha: CamposDaFicha) -> str:
    """Os textos da ficha, sem a lista de normas, que tem a conferência dela."""
    valores: Mapping[str, str | list[str]] = ficha.model_dump(exclude={"normas"})
    return "\n".join(x if isinstance(x, str) else "\n".join(x) for x in valores.values())


def _curto(texto: str, tamanho: int = 160) -> str:
    corrido = " ".join(texto.split())
    return corrido if len(corrido) <= tamanho else f"{corrido[:tamanho]}…"


def _liso(texto: str) -> str:
    return " ".join(texto.lower().split())


def _onde(p: acervo.Peticao, sai: str) -> tuple[int, int] | str:
    """Item 2: o trecho e a posição do texto que sai, ou por que ele não serve."""
    if not sai.strip():
        return "o texto que sai está vazio"
    vezes = p.texto.count(sai)
    if vezes > 1:
        return "o texto que sai aparece mais de uma vez na petição; copie um pedaço maior"
    if not vezes:
        return "o texto que sai não está na petição, letra por letra"
    if any(li.startswith(("#", "<!--")) for li in sai.split("\n")):
        return "o texto que sai pega um título ou um marcador"
    for t in p.trechos:
        if (inicio := t.texto.find(sai)) >= 0:
            linha = t.texto.rfind("\n", 0, inicio) + 1
            if t.texto.startswith("#", linha):
                return "o texto que sai está num título"
            return t.parte, inicio
    return "o texto que sai está num título ou passa de um trecho para outro"


def _cobre(permitida: citacoes.NormaLida, norma: citacoes.NormaLida) -> bool:
    """A mesma norma; ou a lei, ou o artigo inteiro, de um dispositivo que está na lista."""
    if propagacao._mesma_norma(norma, permitida):
        return True
    if norma.diploma is None or norma.diploma != permitida.diploma:
        return False
    inteiro = norma.paragrafo in (None, "caput") and norma.inciso is None
    return norma.artigo == permitida.artigo and inteiro and norma.alinea is None


# --- a resposta da outra IA -------------------------------------------------------------------


def motivos_da_conferencia(proposta: Proposta, resposta: RespostaDaConferencia) -> list[str]:
    """Vazio se ela aceitou tudo. O que ela não respondeu não está aceito."""
    motivos = []
    ditos = {x.numero: x for x in resposta.problemas}
    for n, estado in enumerate(proposta.estados, 1):
        if estado == "precisa_de_norma":
            continue
        dito = ditos.get(n)
        if dito is None:
            motivos.append(f"quem confere não disse se o problema {n} está resolvido")
        elif not dito.resolvido:
            motivos.append(f"o problema {n} não está resolvido: {dito.porque}")
    julgadas = {x.numero: x for x in resposta.normas}
    for n in range(1, proposta.quantas_normas + 1):
        norma = julgadas.get(n)
        if norma is None:
            motivos.append(f"quem confere não julgou a norma acrescentada {n}")
        elif not norma.sustenta:
            motivos.append(f"a norma acrescentada {n} não sustenta a frase: {norma.porque}")
    if not resposta.contas.fecham:
        motivos.append(f"as contas não fecham: {resposta.contas.porque}")
    if not resposta.datas.fecham:
        motivos.append(f"as datas não fecham: {resposta.datas.porque}")
    motivos += [
        f"defeito novo ({d.especie.replace('_', ' ')}), em “{_curto(d.trecho)}”: {d.porque}"
        for d in resposta.defeitos_novos
    ]
    return motivos
