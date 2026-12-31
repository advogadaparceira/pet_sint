"""O que vai a quem escreve e a quem confere (brief 062, seções 1 e 3)."""

from __future__ import annotations

import functools
import hashlib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace

from conserto.formatos import Config, Problema, TrocaDaFicha
from fabrica import acervo, elementos, guardrails, propagacao
from fabrica.comum import cerca
from fabrica.comum.formatos import ROTULO_POR_NOME, Correcao, ParteDoPedido
from fabrica.conferencia import citacoes
from fabrica.estado import Servicos

PROBLEMAS = "revisao_api/problemas_confirmados.csv"  # na pasta dos lotes


def impressao(*textos: str) -> str:
    return hashlib.sha256("\x1f".join(textos).encode("utf-8")).hexdigest()[:16]


def ler_problemas(servicos: Servicos, config: Config) -> dict[str, list[Problema]]:
    """Os problemas confirmados, por petição, sem os alarmes falsos."""
    if servicos.lotes is None or not servicos.lotes.existe():
        return {}
    por_peticao: dict[str, dict[str, Problema]] = {}
    for x in acervo._csv(servicos.lotes.ler_bytes(PROBLEMAS)):
        if x["id"] in config.alarmes_falsos:
            continue
        chave = impressao(x["id"], x["onde"], x["trecho"], x["problema"], x["correcao"])
        por_peticao.setdefault(x["id"], {})[chave] = Problema(
            chave=chave,
            peticao=x["id"],
            tipo=x["tipo"],
            item=x["item"],
            grave=x["gravidade"] == "grave",
            onde=x["onde"],
            trecho=x["trecho"],
            problema=x["problema"],
            correcao=x["correcao"],
            porque=x["porque"],
            precisa_de_norma=x["precisa_de_norma_nova"] == "sim",
        )
    return {id_: list(dela.values()) for id_, dela in por_peticao.items()}


# --- as normas que o conserto pode citar ------------------------------------------------------


@dataclass(frozen=True)
class Permitidas:
    linhas: tuple[str, ...]  # como vão no pedido, com o que cada uma diz
    lidas: tuple[citacoes.NormaLida, ...]
    na_ficha: frozenset[str]  # como a lista `normas` da ficha as escreve


def _nome(linha: Mapping[str, str]) -> str:
    return f"{linha['diploma']}, {linha['dispositivo']}"


class Normas:
    """A lista conferida dos lotes, para um pedido."""

    def __init__(self, servicos: Servicos) -> None:
        self.lotes = acervo.NormasDosLotes(servicos)
        self.do_pedido = propagacao.NormasDoPedido(servicos)

    @functools.cached_property
    def nomes(self) -> list[str]:
        return sorted({_nome(x) for x in self.lotes._linhas})

    def _da_lista(self, texto: str) -> list[str]:
        """As normas citadas no texto que têm linha em `normas_conferidas.csv`."""
        linhas = [self.lotes._linha_de(n) for n in self.lotes.lidas(texto)]
        return [_nome(x) for x in linhas if x is not None]

    def permitidas(
        self, p: acervo.Peticao, problemas: Sequence[Problema], tambem: Sequence[str] = ()
    ) -> Permitidas:
        """As da ficha, as que a correção proposta cita e as de `tambem`, que entraram na lista
        depois; destas duas, só as conferidas."""
        citadas = [n for x in problemas for n in self._da_lista(x.correcao)]
        nomes = list(dict.fromkeys([*p.normas, *citadas, *tambem]))
        return Permitidas(
            tuple(self.lotes.da_ficha(n) for n in nomes),
            tuple(n for nome in nomes for n in self.lotes.lidas(nome)),
            frozenset(nomes),
        )

    def novas_que_servem(self, falta: str, novas: Sequence[str]) -> list[str]:
        """Das normas que entraram na lista, as que podem ser a que faltava. Sem saber qual
        era, todas."""
        if not self.lotes.lidas(falta):
            return list(novas)
        return [n for n in self._da_lista(falta) if n in novas]


# --- os guardrails ----------------------------------------------------------------------------


def _vale(c: Correcao, p: acervo.Peticao) -> bool:
    alcance = c.classificada.alcance
    if alcance == "todas":
        return True
    if alcance == "tipo_de_peca" or c.codigo == elementos.SEM_CODIGO:
        return p.tipo == ROTULO_POR_NOME.get(c.tipo_peca, c.tipo_peca)
    return any(
        t.codigo == c.codigo and (alcance != "variante" or t.variante == c.variante)
        for t in p.trechos
    )


def regras(p: acervo.Peticao, servicos: Servicos) -> list[str]:
    """Os guardrails aprovados pelo responsável que valem para a petição."""
    return [
        c.classificada.texto
        for c in guardrails.guardrails_vigentes(servicos.arquivos)
        if _vale(c, p)
    ]


# --- os textos --------------------------------------------------------------------------------


@dataclass(frozen=True)
class Caso:
    """Uma petição e o que se pede dela."""

    peticao: acervo.Peticao
    problemas: tuple[Problema, ...]
    permitidas: Permitidas
    regras: tuple[str, ...]

    @property
    def chave(self) -> str:
        p = self.peticao
        problemas = sorted(x.chave for x in self.problemas)
        return impressao(p.texto, p.ficha_inteira, *problemas, "", *self.permitidas.linhas)


@dataclass(frozen=True)
class Mudanca:
    """Um lugar da petição ou da ficha antes e depois do conserto."""

    onde: str
    sai: str
    entra: str
    problemas: tuple[int, ...]


def _parte(titulo: str, nome: str, texto: str) -> str:
    cercada = ParteDoPedido.model_validate({"nome": nome, "texto": texto or "(nada)"})
    return f"{titulo}:\n{cerca.texto_da_parte(cercada)}"


def _lista(linhas: Sequence[str]) -> str:
    return "\n".join(f"- {x}" for x in linhas) or "(nenhuma)"


def _o_problema(n: int, x: Problema) -> str:
    onde = "na ficha" if x.onde == "ficha" else "na petição"
    return "\n".join(
        [
            f"### Problema {n} ({onde})",
            f"Trecho apontado: {x.trecho}",
            f"Problema: {x.problema}",
            f"Correção proposta: {x.correcao}",
            f"Por quê: {x.porque}",
        ]
    )


def _os_problemas(problemas: Sequence[Problema]) -> str:
    return "\n\n".join(_o_problema(n, x) for n, x in enumerate(problemas, 1))


def texto_para_escrever(caso: Caso, anterior: str = "", motivos: Sequence[str] = ()) -> str:
    """`anterior` e `motivos`: a resposta que não serviu, como chegou, e por quê."""
    p = caso.peticao
    partes = [
        f"# Petição {p.id}",
        _parte("Ficha", "ficha", p.ficha_inteira),
        _parte("Texto", "conteudo", p.texto),
        _parte("Problemas", "trecho", _os_problemas(caso.problemas)),
        _parte("Normas permitidas", "trecho", _lista(caso.permitidas.linhas)),
        _parte("Regras do escritório", "trecho", _lista(caso.regras)),
    ]
    if motivos:
        partes += [
            _parte("Sua resposta anterior", "trecho", anterior),
            _parte("Por que voltou", "motivo", _lista(motivos)),
        ]
    return "\n\n".join(partes)


DITO = {
    "consertado": "foi consertado, dizem",
    "ja_resolvido": "nada foi mudado: dizem que o texto já não tinha este problema",
    "nao_procede": "nada foi mudado: dizem que o problema não existe",
    "precisa_de_norma": "ficou de fora, à espera de uma norma: não o julgue",
}


def texto_para_conferir(
    caso: Caso,
    consertada: acervo.Peticao,
    estados: Sequence[str],
    mudancas: Sequence[Mudanca],
    normas: Sequence[str],
) -> str:
    """A petição e a ficha já consertadas. A justificativa de quem escreveu não vai."""
    problemas = "\n\n".join(
        f"{_o_problema(n, x)}\nSituação: {DITO[estado]}"
        for n, (x, estado) in enumerate(zip(caso.problemas, estados, strict=True), 1)
    )
    trocas = "\n\n".join(
        f"### Troca {n} ({m.onde}; problemas {', '.join(map(str, m.problemas))})\n"
        f"Saiu: {m.sai or '(nada)'}\nEntrou: {m.entra or '(nada)'}"
        for n, m in enumerate(mudancas, 1)
    )
    return "\n\n".join(
        [
            f"# Petição {consertada.id}",
            _parte("Ficha consertada", "ficha", consertada.ficha_inteira),
            _parte("Texto consertado", "conteudo", consertada.texto),
            _parte("Problemas", "trecho", problemas),
            _parte("Trocas feitas", "trecho", trocas or "(nenhuma)"),
            _parte("Normas acrescentadas", "trecho", "\n".join(normas) or "(nenhuma)"),
            _parte("Lista de normas", "trecho", _lista(caso.permitidas.linhas)),
        ]
    )


def montar(
    p: acervo.Peticao,
    problemas: Sequence[Problema],
    normas: Normas,
    servicos: Servicos,
    tambem: Sequence[str] = (),
) -> Caso:
    return Caso(
        p,
        tuple(problemas),
        normas.permitidas(p, problemas, tambem),
        tuple(regras(p, servicos)),
    )


def com_o_conserto(
    p: acervo.Peticao, banco: acervo.Acervo, novos: Mapping[int, str], ficha: str
) -> acervo.Peticao:
    """A petição como ficaria, sem gravar."""
    for parte in sorted(novos):
        trecho = p.trecho(parte)
        assert trecho is not None
        p = banco._com_trechos(replace(p, texto=banco.previa(p, trecho, novos[parte])))
    return replace(p, ficha_inteira=ficha)


def mudanca_da_ficha(t: TrocaDaFicha) -> Mudanca:
    return Mudanca(f"ficha, {t.campo}", t.sai, t.entra, tuple(t.problemas))
