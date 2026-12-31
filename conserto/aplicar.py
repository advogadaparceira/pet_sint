"""Em que pé está cada petição e a ida dela ao banco (brief 062, seções 2 a 5).

O pé em que ela está sai sempre das respostas guardadas: rodar de novo continua de onde parou.
"""

from __future__ import annotations

import datetime
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Literal

from conserto.api import Tentativa, ler_resposta
from conserto.conferir import Conferidor, Proposta, Recusada, motivos_da_conferencia
from conserto.formatos import (
    Estado,
    Problema,
    ProblemaRespondido,
    RespostaDaConferencia,
    RespostaDoConserto,
    Resultado,
)
from conserto.montar import Caso
from fabrica import propagacao
from fabrica.comum.formatos import VersaoAcervo, VersaoFicha
from fabrica.estado import Servicos

Situacao = Literal["consertada", "sem_mudanca", "espera_norma", "nao_consertada"]
REENVIOS = 1  # seção 2: a que não passa pelo programa volta uma vez
RETORNOS = 1  # seção 3: a que a outra IA recusa volta uma vez
MUDOU = "a petição mudou depois da montagem do pedido; volta para a fila"


@dataclass(frozen=True)
class Passagem:
    """Uma resposta e o que ela não cumpriu, para o relatório do teste."""

    tarefa: str
    custom_id: str
    motivos: tuple[str, ...]


@dataclass
class Cadeia:
    """O que já se respondeu sobre uma petição e o que falta."""

    proximo: Literal["escrever", "conferir", "pronta", "espera", "recusada"] = "escrever"
    escrita: str = ""  # o pedido da última escrita
    anterior: str = ""  # a última resposta de quem escreve, como chegou
    motivos: list[str] = field(default_factory=list)
    resposta: RespostaDoConserto | None = None
    proposta: Proposta | None = None
    conferencia: RespostaDaConferencia | None = None
    passagens: list[Passagem] = field(default_factory=list)

    @property
    def acabou(self) -> bool:
        return self.proximo in ("pronta", "espera", "recusada")


def _texto(mensagem: Mapping[str, Any]) -> str:
    return "".join(b["text"] for b in mensagem["content"] if b["type"] == "text")


def seguir(
    caso: Caso,
    tentativas: Sequence[Tentativa],
    ler: Callable[[str], dict[str, Any]],
    conferidor: Conferidor,
) -> Cadeia:
    """As respostas na ordem. O que o programa confere é conferido de novo, aqui."""
    c = Cadeia()
    do_programa = da_conferencia = sem_formato = 0
    for t in tentativas:
        nome = t.pedido.custom_id
        motivos = [t.desfecho.motivo] if t.desfecho.motivo else []
        if t.pedido.tarefa == "escrever":
            c.escrita, c.anterior, c.proposta, c.conferencia = nome, "", None, None
            if not motivos:
                mensagem = ler(nome)
                lida = ler_resposta(mensagem, RespostaDoConserto)
                if isinstance(lida, str):
                    motivos = [lida]
                else:
                    c.resposta, c.anterior = lida, _texto(mensagem)
                    try:
                        c.proposta = conferidor.conferir(caso, lida)
                    except Recusada as recusada:
                        motivos = recusada.motivos
            if motivos:
                do_programa += 1
                c.proximo = "recusada" if do_programa > REENVIOS else "escrever"
            else:
                assert c.proposta is not None
                c.proximo = "conferir" if c.proposta.a_conferir else "espera"
        elif t.pedido.item.escrita != c.escrita or c.proposta is None:
            continue
        else:
            if not motivos:
                conferida = ler_resposta(ler(nome), RespostaDaConferencia)
                if isinstance(conferida, str):
                    motivos = [conferida]
                else:
                    c.conferencia = conferida
            if c.conferencia is None:
                sem_formato += 1
                c.proximo = "recusada" if sem_formato > REENVIOS else "conferir"
            elif motivos := motivos_da_conferencia(c.proposta, c.conferencia):
                da_conferencia += 1
                c.proximo = "recusada" if da_conferencia > RETORNOS else "escrever"
            else:
                c.proximo = "pronta"
        c.motivos = motivos
        c.passagens.append(Passagem(t.pedido.tarefa, nome, tuple(motivos)))
    return c


# --- o que fica decidido ----------------------------------------------------------------------


def resultado(
    peticao: str,
    chaves: Sequence[str],
    resposta: RespostaDoConserto | None,
    motivos: Sequence[str],
    receita: str,
    normas_vistas: str,
    escrita: str,
    data: datetime.datetime,
) -> Resultado:
    """`motivos` vazio: o conserto valeu. Na recusada, o que espera norma continua esperando."""
    ditos: dict[int, ProblemaRespondido] = {}
    if resposta is not None:
        ditos = {x.numero: x for x in resposta.problemas}
    estados: dict[str, Estado | Literal["recusado"]] = {}
    porques, faltam = {}, {}
    for n, chave in enumerate(chaves, 1):
        dito = ditos.get(n)
        if dito is None or (motivos and dito.resposta != "precisa_de_norma"):
            estados[chave] = "recusado"
            porques[chave] = "; ".join(motivos)
            continue
        estados[chave] = dito.resposta
        porques[chave] = dito.porque
        if dito.resposta == "precisa_de_norma":
            faltam[chave] = dito.norma_que_falta.strip()
    situacao: Situacao
    if motivos:
        situacao = "nao_consertada"
    elif "consertado" in estados.values():
        situacao = "consertada"
    elif set(estados.values()) == {"precisa_de_norma"}:
        situacao = "espera_norma"
    else:
        situacao = "sem_mudanca"
    return Resultado(
        peticao=peticao,
        situacao=situacao,
        problemas=estados,
        porques=porques,
        normas_que_faltam=faltam,
        motivos=list(motivos),
        receita=receita,
        normas_vistas=normas_vistas,
        escrita=escrita,
        data=data,
    )


class Aplicador:
    """Leva ao banco o conserto que passou pelas duas conferências."""

    def __init__(self, servicos: Servicos, levantamento: propagacao.Levantamento) -> None:
        self._levantamento = levantamento
        self._causas = propagacao.causas(servicos)

    def aplicar(self, caso: Caso, proposta: Proposta, escrita: str) -> bool:
        """Falso se a petição já não é a do pedido: nada é gravado."""
        banco, lida = self._levantamento.banco, caso.peticao
        p = banco.reler_do_lote(lida.id)
        if p is None or (p.texto, p.ficha_inteira) != (lida.texto, lida.ficha_inteira):
            return False
        if not proposta.muda:
            return True
        ja_lidas = {}
        for parte in proposta.novos:
            trecho = p.trecho(parte)
            assert trecho is not None
            ja_lidas[parte] = self._levantamento.nao_alcancam(self._causas, p, trecho)
        banco.trocar_juntas(
            p,
            proposta.novos,
            proposta.ficha,
            propagacao.CONSERTO.id,
            escrita,
            justificativas={
                parte: _justificativa(caso.problemas, proposta, numeros)
                for parte, numeros in proposta.numeros_por_parte.items()
            },
            ja_lidas=ja_lidas,
        )
        propagacao.mover_os_casos(self._levantamento.historico, p, proposta.novos)
        return True

    def ja_aplicados(self, peticao: str) -> list[str]:
        """As escritas que já estão no banco, inteiras: uma queda pode ter vindo antes de o
        resultado ser anotado."""
        banco = self._levantamento.banco
        versoes: list[VersaoAcervo | VersaoFicha] = [
            *banco.versoes.get(peticao, []),
            *banco.fichas.get(peticao, []),
        ]
        return list(
            dict.fromkeys(
                v.junto.origem
                for v in versoes
                if v.junto is not None and v.causa == propagacao.CONSERTO.id and v.acao == "trocar"
            )
        )


def _justificativa(problemas: Sequence[Problema], proposta: Proposta, numeros: set[int]) -> str:
    return "\n".join(
        f"{problemas[n - 1].problema} Conserto: {proposta.porques[n - 1]}" for n in sorted(numeros)
    )
