"""O envio à API, no desenho de `campos/api.py`: reserva o pior caso, recolhe depois de uma queda
e não paga duas vezes (brief 062, seção 6). Cada pedido leva uma petição.

É o único arquivo desta pasta que fala com a API da Claude, pelo cliente de
`revisao_lotes/api.py`, e o único que grava em `saida/conserto/`.
"""

from __future__ import annotations

import datetime
import json
import math
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
from typing import Any

import anthropic
from pydantic import BaseModel

from campos.api import FOLGA_DO_RELOGIO, MILHAO, ApiDosCampos, JaRodando, dolares, ler_resposta
from campos.api import Registro as RegistroDosCampos
from conserto.formatos import (
    Config,
    Desfecho,
    Gasto,
    ItemDoPedido,
    Onda,
    Passo,
    PedidoGuardado,
    RespostaDaConferencia,
    RespostaDoConserto,
    Resultado,
    Tarefa,
)
from conserto.montar import impressao
from fabrica.comum.formatos import ConfigModelos
from revisao_lotes.api import Parada, Passageiro, Recebido, montar_cliente

__all__ = [
    "MILHAO",
    "ApiDoConserto",
    "Envio",
    "JaRodando",
    "Montador",
    "Registro",
    "dolares",
    "ler_resposta",
    "montar_cliente",
]

PASTA = "saida/conserto"
INSTRUCOES = Path(__file__).with_name("instrucoes")
ARQUIVOS: dict[Tarefa, str] = {"escrever": "consertar.md", "conferir": "conferir_conserto.md"}
FORMATOS: dict[Tarefa, type[BaseModel]] = {
    "escrever": RespostaDoConserto,
    "conferir": RespostaDaConferencia,
}


class ApiDoConserto(ApiDosCampos):
    """O mesmo cliente dos campos: só lotes de pedidos, sem as novas tentativas do SDK."""


# --- o pedido e o preço -----------------------------------------------------------------------


class Montador:
    def __init__(self, config: Config, modelos: ConfigModelos) -> None:
        self._config = config
        self._modelos = {
            "opus": modelos.opus,
            "sonnet": modelos.sonnet,
        }
        self._fixos: dict[Tarefa, tuple[str, dict[str, Any]]] = {
            tarefa: (
                (INSTRUCOES / arquivo).read_text("utf-8"),
                anthropic.transform_schema(FORMATOS[tarefa]),
            )
            for tarefa, arquivo in ARQUIVOS.items()
        }

    def custo(self, tarefa: Tarefa, entrada: int, saida: int) -> int:
        """Em milionésimos de dólar, no preço do envio em lote."""
        m = self._modelos[self._config.da_tarefa(tarefa).modelo]
        cheio = Fraction(
            entrada * m.preco_entrada_centavos_por_milhao
            + saida * m.preco_saida_centavos_por_milhao,
            100,
        )
        return math.ceil(cheio * Fraction(str(self._config.fracao_do_preco_em_lote)))

    @property
    def receita(self) -> str:
        """Muda quando muda o que se pede ou o que se aceita: aí a petição que não foi consertada
        pode ir de novo."""
        c = self._config
        fixo: list[Any] = [c.recados]
        for tarefa, (instrucao, esquema) in self._fixos.items():
            dela = c.da_tarefa(tarefa)
            fixo += [instrucao, esquema, self._modelos[dela.modelo].id, dela.esforco]
        return impressao(json.dumps(fixo, ensure_ascii=False, sort_keys=True))

    def _caracteres(self, tarefa: Tarefa, texto: str) -> int:
        instrucao, esquema = self._fixos[tarefa]
        return len(instrucao) + len(json.dumps(esquema, ensure_ascii=False)) + len(texto)

    def pior_caso(self, tarefa: Tarefa, texto: str, mais_entrada: int = 0) -> int:
        entrada = math.ceil(
            self._caracteres(tarefa, texto) / self._config.caracteres_por_token_minimo
        )
        teto = self._config.da_tarefa(tarefa).teto_de_saida
        return self.custo(tarefa, entrada + mais_entrada, teto)

    def provavel(self, tarefa: Tarefa, texto: str) -> int:
        entrada = self._caracteres(tarefa, texto) / self._config.caracteres_por_token_provavel
        return self.custo(tarefa, math.ceil(entrada), self._config.da_tarefa(tarefa).saida_provavel)

    def pedido(self, tarefa: Tarefa, item: ItemDoPedido, texto: str) -> PedidoGuardado:
        instrucao, esquema = self._fixos[tarefa]
        dela = self._config.da_tarefa(tarefa)
        parametros = {
            "model": self._modelos[dela.modelo].id,
            "max_tokens": dela.teto_de_saida,
            "messages": [
                {
                    "role": "user",
                    "content": [{"type": "text", "text": t} for t in (instrucao, texto)],
                }
            ],
            "output_config": {
                "effort": dela.esforco,
                "format": {"type": "json_schema", "schema": esquema},
            },
        }
        return PedidoGuardado(
            custom_id="",
            tarefa=tarefa,
            modelo=dela.modelo,
            receita=self.receita,
            item=item,
            parametros=parametros,
            pior_caso=self.pior_caso(tarefa, texto),
        )


# --- os arquivos ------------------------------------------------------------------------------


class Registro(RegistroDosCampos):
    """O único lugar que grava em `saida/conserto/`. Tudo é só acrescentado, menos o
    `relatorio.md` e o `esperam_norma.csv`, refeitos a cada vez."""

    def __init__(self, raiz: Path) -> None:
        self.pasta = (raiz / PASTA).resolve()

    def regravar(self, relativo: str, texto: str) -> Path:
        caminho = self._caminho(relativo)
        self._gravar(caminho, texto)
        return caminho

    def enviadas(self) -> list[Onda]:
        arquivos = sorted((self.pasta / "pedidos").glob("onda_*.json"))
        return [Onda.model_validate_json(a.read_bytes()) for a in arquivos]

    def andamento(self) -> list[Passo]:
        return self._linhas("pedidos/andamento.jsonl", Passo)

    def pagos(self) -> list[Gasto]:
        return self._linhas("gasto.jsonl", Gasto)

    def resultados(self) -> list[Resultado]:
        return self._linhas("resultados.jsonl", Resultado)


# --- as ondas ---------------------------------------------------------------------------------


@dataclass(frozen=True)
class Tentativa:
    pedido: PedidoGuardado
    desfecho: Desfecho


class Andamento:
    """O que já foi enviado e o que voltou, sempre a partir dos arquivos."""

    def __init__(self, registro: Registro) -> None:
        self.ondas = registro.enviadas()
        self.passos: dict[int, Passo] = {p.onda: p for p in registro.andamento()}
        self.gastos = registro.pagos()

    def preparada(self, onda: Onda) -> bool:
        return onda.numero not in self.passos

    def abertas(self) -> list[Onda]:
        return [
            o for o in self.ondas if self.preparada(o) or self.passos[o.numero].estado == "enviada"
        ]

    def em_aberto(self) -> set[str]:
        """As petições que estão na API agora."""
        return {p.item.id for o in self.abertas() for p in o.pedidos}

    def tentativas(self) -> dict[tuple[str, str, str], list[Tentativa]]:
        """(receita, petição, chave) → as respostas, na ordem."""
        feitas: dict[tuple[str, str, str], list[Tentativa]] = {}
        for onda in self.ondas:
            passo = self.passos.get(onda.numero)
            if passo is None or passo.estado != "recolhida":
                continue
            for pedido in onda.pedidos:
                desfecho = passo.desfechos.get(pedido.custom_id)
                if desfecho is not None and desfecho.respondido:
                    qual = pedido.receita, pedido.item.id, pedido.item.chave
                    feitas.setdefault(qual, []).append(Tentativa(pedido, desfecho))
        return feitas

    def pedido(self, custom_id: str) -> PedidoGuardado | None:
        return next((p for o in self.ondas for p in o.pedidos if p.custom_id == custom_id), None)

    def gasto(self) -> int:
        return sum(g.custo_milionesimos for g in self.gastos)

    def em_risco(self) -> int:
        return sum(p.pior_caso for o in self.abertas() for p in o.pedidos)


Fila = Callable[[], Iterable[PedidoGuardado]]


class Envio:
    def __init__(
        self,
        registro: Registro,
        api: ApiDoConserto,
        montador: Montador,
        config: Config,
        relogio: Callable[[], datetime.datetime],
        dormir: Callable[[float], None],
        mostrar: Callable[[str], None],
    ) -> None:
        self._registro = registro
        self._api = api
        self._montador = montador
        self._config = config
        self._relogio = relogio
        self._dormir = dormir
        self._mostrar = mostrar
        self.andamento = Andamento(registro)
        self.passou_do_limite = False
        self._parada: str | None = None

    def folga(self) -> int:
        """Quanto ainda pode ser posto em risco."""
        limite = int(self._config.limite_total_dolares * MILHAO)
        return limite - self.andamento.gasto() - self.andamento.em_risco()

    def ate_o_fim(self, fila: Fila) -> None:
        """Envia o que a fila der e recolhe tudo. Levanta `Parada` quando não adianta seguir."""
        while True:
            # Com uma onda sem resposta da API, não se sabe o que foi enviado: nada novo sai.
            certo = self._acertar_preparada()
            self._recolher()
            if certo and self._parada is None:
                self._abrir(fila)
            if not self.andamento.abertas():
                break
            self._dormir(self._config.consulta_segundos)
        if self._parada is not None:
            raise Parada(self._parada)

    # --- envio ----------------------------------------------------------------------------

    def _passo(self, onda: Onda, estado: str, **mais: Any) -> None:
        dados = {"onda": onda.numero, "estado": estado, "lote_id": None, "desfechos": {}} | mais
        passo = Passo.model_validate(dados | {"momento": self._relogio()})
        self._registro.acrescentar("pedidos/andamento.jsonl", [passo])
        self.andamento.passos[passo.onda] = passo

    def _abrir(self, fila: Fila) -> None:
        while self._parada is None and len(self.andamento.abertas()) < self._config.ondas_abertas:
            folga, cabem, sobrou = self.folga(), [], False
            for pedido in fila():
                folga -= pedido.pior_caso
                if folga < 0:
                    sobrou = True
                    break
                cabem.append(pedido)
                if len(cabem) == self._config.pedidos_por_onda:
                    break
            if not cabem:
                # O que está aberto pode custar menos do que o pior caso.
                self.passou_do_limite = sobrou and not self.andamento.abertas()
                return
            if not self._enviar(self._preparar(cabem)):
                return

    def _preparar(self, pedidos: Sequence[PedidoGuardado]) -> Onda:
        numero = max((o.numero for o in self.andamento.ondas), default=0) + 1
        onda = Onda(
            numero=numero,
            preparada_em=self._relogio(),
            pedidos=[
                p.model_copy(update={"custom_id": f"conserto_{numero:04d}_{n:03d}"})
                for n, p in enumerate(pedidos, start=1)
            ],
        )
        self._registro.gravar_novo(f"pedidos/onda_{numero:04d}.json", onda.model_dump_json())
        self.andamento.ondas.append(onda)
        return onda

    def _enviar(self, onda: Onda) -> bool:
        """Falso quando não há certeza de que a onda chegou."""
        try:
            lote_id = self._api.criar_lote([(p.custom_id, p.parametros) for p in onda.pedidos])
        except Parada as parada:
            self._passo(onda, "nao_enviada")
            self._parada = str(parada)
            return False
        except Passageiro:
            self._mostrar("A API ou a rede não respondeu ao envio. Confiro no próximo minuto.")
            return False
        self._passo(onda, "enviada", lote_id=lote_id)
        escrever = sum(p.tarefa == "escrever" for p in onda.pedidos)
        conferir = len(onda.pedidos) - escrever
        self._linha(f"enviei {escrever} petições para consertar e {conferir} para conferir")
        return True

    def _linha(self, texto: str) -> None:
        hora = self._relogio().astimezone().strftime("%H:%M")
        gasto = dolares(self.andamento.gasto())
        limite = dolares(self._config.limite_total_dolares * MILHAO)
        self._mostrar(f"{hora} | {texto}. Gasto: {gasto} de {limite}")

    def _acertar_preparada(self) -> bool:
        """A onda gravada e sem identificador: já está na API ou ainda não foi?"""
        onda = next((o for o in self.andamento.ondas if self.andamento.preparada(o)), None)
        if onda is None:
            return True
        espera = datetime.timedelta(seconds=self._config.consulta_segundos)
        falta = (onda.preparada_em + espera - self._relogio()).total_seconds()
        if falta > 0:  # o lote recém-criado pode demorar a aparecer na lista
            self._dormir(falta)
        try:
            lotes = self._api.criados_desde(onda.preparada_em - FOLGA_DO_RELOGIO)
        except Passageiro:
            return False
        conhecidos = {p.lote_id for p in self.andamento.passos.values()}
        achados = [
            x
            for x in lotes
            if x.id not in conhecidos and not x.cancelado and x.pedidos == len(onda.pedidos)
        ]
        if len(achados) > 1:
            raise Parada(
                f"A onda {onda.numero} pode ter sido enviada, e a API tem mais de um lote que "
                f"serve ({', '.join(x.id for x in achados)}). Cancele no site da API os que "
                "sobram e rode o mesmo comando."
            )
        if achados:
            self._passo(onda, "enviada", lote_id=achados[0].id)
            self._mostrar(f"A onda {onda.numero} já estava na API. Continuo dela.")
        else:
            self._passo(onda, "nao_enviada")
        return True

    # --- recolhimento ---------------------------------------------------------------------

    def _recolher(self) -> None:
        for onda in self.andamento.abertas():
            passo = self.andamento.passos.get(onda.numero)
            if passo is None or passo.lote_id is None:
                continue
            try:
                if not self._api.consultar(passo.lote_id).terminado:
                    continue
                desfechos = self._da_onda(onda, passo.lote_id)
            except Passageiro:
                continue
            self._passo(onda, "recolhida", lote_id=passo.lote_id, desfechos=desfechos)
            self._linha(f"recebi a onda {onda.numero}")

    def _da_onda(self, onda: Onda, lote_id: str) -> dict[str, Desfecho]:
        por_nome = {p.custom_id: p for p in onda.pedidos}
        desfechos = {}
        for recebido in self._api.resultados(lote_id):
            pedido = por_nome.get(recebido.custom_id)
            if pedido is None:
                raise Parada(f"O lote {lote_id} da API não é o da onda {onda.numero}.")
            desfechos[pedido.custom_id] = self._do_pedido(pedido, recebido)
        return desfechos

    def _do_pedido(self, pedido: PedidoGuardado, recebido: Recebido) -> Desfecho:
        """Guarda a resposta como chegou e anota o gasto uma vez só."""
        if recebido.mensagem is None:
            erro = recebido.erro or ""
            if recebido.parada:
                self._parada = recebido.parada
            elif erro.startswith("invalid_request_error"):
                self._parada = f"A API recusou o pedido ({erro})."
            # O expirado, o cancelado e o que parou o programa voltam para a fila como estavam.
            contado = recebido.tipo == "errored" and self._parada is None
            return Desfecho(motivo=f"a API devolveu erro ({erro})", respondido=contado)
        mensagem = recebido.mensagem
        texto = json.dumps(mensagem, ensure_ascii=False, indent=1)
        if not self._registro.tem_resposta(pedido.custom_id):  # recolhida antes de uma queda
            self._registro.gravar_novo(f"respostas/{pedido.custom_id}.json", texto)
        if all(g.custom_id != pedido.custom_id for g in self.andamento.gastos):
            uso = mensagem["usage"]
            entrada = (
                uso["input_tokens"]
                + (uso.get("cache_creation_input_tokens") or 0)
                + (uso.get("cache_read_input_tokens") or 0)
            )
            gasto = Gasto(
                custom_id=pedido.custom_id,
                tarefa=pedido.tarefa,
                modelo=pedido.modelo,
                entrada=entrada,
                saida=uso["output_tokens"],
                custo_milionesimos=self._montador.custo(
                    pedido.tarefa, entrada, uso["output_tokens"]
                ),
                momento=self._relogio(),
            )
            self._registro.acrescentar("gasto.jsonl", [gasto])
            self.andamento.gastos.append(gasto)
        lida = ler_resposta(mensagem, FORMATOS[pedido.tarefa])
        return Desfecho(motivo=lida if isinstance(lida, str) else "")
