"""`python -m campos amostra | tudo --modelo haiku --reserva sonnet | situacao` (brief 060,
seção 7, e brief 064, seção 5).

Só grava em `saida/campos/`. O que falta sai sempre da leitura dos arquivos: rodar de novo
continua de onde parou, sem pagar duas vezes.
"""

from __future__ import annotations

import argparse
import datetime
import os
import re
import sys
import time
from collections import Counter
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass
from functools import partial
from itertools import islice
from typing import Any

from campos import RAIZ, Consulta, equivalencias, relatorio
from campos.api import (
    MILHAO,
    ApiDosCampos,
    Envio,
    JaRodando,
    Montador,
    Tentativa,
    dolares,
    ler_resposta,
    montar_cliente,
)
from campos.formatos import (
    MODELOS,
    Config,
    Desfecho,
    ItemDoPedido,
    Mapa,
    NomeDoModelo,
    PedidoGuardado,
    RespostaDosMapas,
    RespostaDosNomes,
    Tarefa,
    ler_config,
)
from campos.mapa import Peticao, Recusada, conferir, montar_item, texto_do_pedido
from fabrica.__main__ import VARIAVEL_DA_CHAVE, montar_servicos
from fabrica.estado import Servicos
from revisao_lotes.api import Parada

CONTINUAR = "Para continuar, rode o mesmo comando."
VOLTAS = 2  # a resposta que não serve volta uma vez; depois, a petição fica pendente
_DA_BASE = re.compile(r"b\d{2}_B")


@dataclass(frozen=True)
class Escolhivel:
    id: str
    lote: str
    area: str
    quantos: int  # números no texto


def escolher(lidas: Sequence[Escolhivel], da_base: int, dos_lotes: int) -> list[str]:
    """As da base; de cada lote, a de mais números; e, para completar, a de mais números da
    área com mais petições entre as áreas que ficaram de fora."""
    base = sorted(x.id for x in lidas if _DA_BASE.match(x.id))[:da_base]
    restam = sorted((x for x in lidas if x.lote), key=lambda x: (-x.quantos, x.id))
    escolhidas: list[Escolhivel] = []
    for lote in sorted({x.lote for x in restam})[:dos_lotes]:
        escolhidas.append(next(x for x in restam if x.lote == lote))
    while len(escolhidas) < dos_lotes:
        restam = [x for x in restam if x not in escolhidas]
        if not restam:
            break
        com_area = {x.area for x in escolhidas}
        de_fora = [x for x in restam if x.area not in com_area] or restam
        [(area, _)] = Counter(sorted(x.area for x in de_fora)).most_common(1)
        escolhidas.append(next(x for x in de_fora if x.area == area))
    return [*base, *(x.id for x in escolhidas)]


class Programa:
    def __init__(
        self,
        servicos: Servicos,
        config: Config,
        api: ApiDosCampos | None,
        relogio: Callable[[], datetime.datetime],
        dormir: Callable[[float], None],
        mostrar: Callable[[str], None],
        perguntar: Callable[[str], str],
    ) -> None:
        self._servicos = servicos
        self._config = config
        self._api = api
        self._relogio = relogio
        self._dormir = dormir
        self._mostrar = mostrar
        self._perguntar = perguntar
        self._montador = Montador(config, servicos.config.geral.modelos)

    # --- os comandos ----------------------------------------------------------------------

    def situacao(self) -> int:
        self._consulta = Consulta(self._servicos)
        for linha in [*self._situacao().linhas(), *self._consulta.avisos]:
            self._mostrar(linha)
        return 0

    def amostra(self, modelos: Sequence[NomeDoModelo] = MODELOS) -> int:
        return self._com_a_api(lambda: self._amostra(modelos))

    def tudo(self, modelo: NomeDoModelo, reserva: NomeDoModelo | None = None) -> int:
        return self._com_a_api(lambda: self._tudo(modelo, reserva))

    def _com_a_api(self, rodar: Callable[[], None]) -> int:
        """0: terminou, ou parou pelo limite de gasto; 1: parou por problema."""
        if self._api is None:
            self._mostrar(
                f"Falta a chave da API na variável {VARIAVEL_DA_CHAVE}. Nada foi enviado."
            )
            return 2
        self._consulta = Consulta(self._servicos)
        try:
            with self._consulta.registro.trava():
                self._consulta = Consulta(self._servicos)  # o que outro terminal acabou de gravar
                self._envio = Envio(
                    registro=self._consulta.registro,
                    api=self._api,
                    montador=self._montador,
                    config=self._config,
                    relogio=self._relogio,
                    dormir=self._dormir,
                    mostrar=self._mostrar,
                    receber=self._receber,
                )
                if self._envio.andamento.abertas():
                    self._mostrar("Há pedidos enviados antes. Recolho primeiro, sem gasto novo.")
                    self._envio.ate_o_fim(lambda: [])
                rodar()
        except JaRodando:
            self._mostrar("O programa já está rodando em outro terminal. Nada foi enviado.")
            return 1
        except Parada as parada:
            self._mostrar(f"Parou antes do fim. {parada}")
            self._mostrar(CONTINUAR)
            return 1
        except KeyboardInterrupt:
            self._mostrar("Parado. O que já foi enviado continua na API e será recolhido depois.")
            self._mostrar(CONTINUAR)
            return 130
        return 0

    def _confirmar(self, o_que: str, provavel: int, maximo: int, mais: str = "") -> bool:
        resta = max(self._envio.folga(), 0)
        gasto = self._envio.andamento.gasto()
        limite = dolares(self._config.limite_total_dolares * MILHAO)
        self._mostrar(o_que)
        self._mostrar(
            f"Custo provável: {dolares(provavel)}. Custo máximo: {dolares(min(maximo, resta))}. "
            f"Já gasto: {dolares(gasto)}, do limite de {limite}."
        )
        if mais:
            self._mostrar(mais)
        if provavel > resta:
            self._mostrar("O limite deve chegar antes do fim. O que faltar será dito.")
        return self._perguntar("Seguir? (s/n) ").strip().lower() in ("s", "sim")

    # --- tudo -----------------------------------------------------------------------------

    def _tudo(self, modelo: NomeDoModelo, reserva: NomeDoModelo | None) -> None:
        self._refazer_posicoes()
        nomes, faltam = self._nomes_que_faltam(modelo), self._que_faltam(modelo)
        provavel, maximo = self._custo_de_tudo(modelo, nomes, faltam)
        o_que = (
            f"Faltam {len(faltam)} petições sem mapa e {len(nomes)} nomes de campo sem "
            f"papel. Modelo: {modelo}."
        )
        da_reserva = ""
        ha_o_que_enviar = bool(nomes or faltam)
        if reserva is not None:
            # O que já espera a reserva, de uma execução que parou no meio, entra na conta.
            dela = self._nomes_que_faltam(reserva, modelo), self._que_faltam(reserva, modelo)
            if any(dela):
                ha_o_que_enviar = True
                mais = self._custo_de_tudo(reserva, *dela)
                provavel, maximo = provavel + mais[0], maximo + mais[1]
                o_que += f" Já esperam o {reserva}: {len(dela[1])} petições e {len(dela[0])} nomes."
            da_reserva = self._dito_da_reserva(modelo, reserva, [*faltam, *dela[1]])
        if not ha_o_que_enviar:
            self._mostrar("Nada a enviar.")
        elif not self._confirmar(o_que, provavel, maximo, da_reserva):
            self._mostrar("Nada foi enviado.")
            return
        try:
            if ha_o_que_enviar:
                self._enviar_tudo(modelo, reserva)
        finally:
            self._relatar(modelo, reserva)

    def _dito_da_reserva(
        self, modelo: NomeDoModelo, reserva: NomeDoModelo, peticoes: Sequence[Peticao]
    ) -> str:
        dito = f"O que o {modelo} não resolver vai ao {reserva}, com o que sobrar do limite"
        if not peticoes:
            return f"{dito}."
        cada = self._custo("mapas", reserva, peticoes)[0] / len(peticoes)
        return f"{dito}. Custo provável: {dolares(cada, casas=3)} por petição no {reserva}."

    def _enviar_tudo(self, modelo: NomeDoModelo, reserva: NomeDoModelo | None) -> None:
        """Primeiro os nomes de campo, nos dois modelos: o pedido de uma petição precisa saber
        quais dependem dela. A reserva só começa quando o outro modelo acabou."""

        def nomes(m: NomeDoModelo, depois_de: NomeDoModelo | None) -> list[PedidoGuardado]:
            if self._envio.andamento.em_aberto():
                return []
            grupos = self._dos_nomes(self._nomes_que_faltam(m, depois_de))
            return [self._montador.pedido("equivalencias", m, i, t) for i, t in grupos]

        def peticoes(m: NomeDoModelo, depois_de: NomeDoModelo | None) -> list[PedidoGuardado]:
            return self._fila_das_peticoes("mapas", m, self._que_faltam(m, depois_de))

        vezes: list[tuple[NomeDoModelo, NomeDoModelo | None]] = [(modelo, None)]
        if reserva is not None:
            vezes.append((reserva, modelo))
        for fila, que_faltam, o_que in (
            (nomes, self._nomes_que_faltam, "nomes de campo"),
            (peticoes, self._que_faltam, "petições"),
        ):
            for m, depois_de in vezes:
                if depois_de is not None and (quantos := len(que_faltam(m, depois_de))):
                    self._mostrar(
                        f"Não resolvidos pelo {depois_de}: {quantos} {o_que}. Vão ao {m}."
                    )
                self._envio.ate_o_fim(partial(fila, m, depois_de))
                if self._envio.passou_do_limite:
                    return

    def _relatar(self, modelo: NomeDoModelo, reserva: NomeDoModelo | None) -> None:
        avisos = list(self._consulta.avisos)
        if self._envio.passou_do_limite:
            peticoes, nomes = self._que_faltam(modelo), self._nomes_que_faltam(modelo)
            if reserva is not None:
                peticoes += self._que_faltam(reserva, modelo)
                nomes += self._nomes_que_faltam(reserva, modelo)
            avisos.append(
                f"Parou no limite de gasto: faltam {len(peticoes)} petições e "
                f"{len(nomes)} nomes de campo."
            )
        situacao = self._situacao()
        caminho = self._consulta.registro.regravar_relatorio(
            relatorio.relatorio(situacao, avisos, self._relogio())
        )
        for linha in [*situacao.linhas(), *avisos, f"Relatório: {caminho}"]:
            self._mostrar(linha)

    def _refazer_posicoes(self) -> None:
        """A petição corrigida sem mexer nos números: só as posições mudam, sem IA."""
        consulta, novos = self._consulta, []
        for p in consulta.peticoes.values():
            mapa = consulta.da_versao(p) if p.id in consulta.mapas else None
            if mapa is not None and mapa not in consulta.mapas[p.id]:
                novos.append(mapa.model_copy(update={"data": self._relogio()}))
        self._guardar_mapas(novos)
        if novos:
            self._mostrar(f"{len(novos)} petições corrigidas: refiz só as posições, sem gasto.")

    def _guardar_mapas(self, mapas: Sequence[Mapa]) -> None:
        """Cada versão de petição entra uma vez, mesmo recolhida de novo depois de uma queda."""
        ja = self._consulta.mapas
        novos = [
            m
            for m in mapas
            if all((x.sha256, x.regra) != (m.sha256, m.regra) for x in ja.get(m.id, []))
        ]
        self._consulta.registro.acrescentar("mapas.jsonl", novos)
        for m in novos:
            ja.setdefault(m.id, []).append(m)

    def _situacao(self) -> relatorio.Situacao:
        consulta = self._consulta
        pendencias = consulta.pendencias()
        mapas, pendentes = [], {}
        for p in consulta.peticoes.values():
            if (mapa := consulta.da_versao(p)) is not None:
                mapas.append(mapa)
            elif motivo := pendencias.get((p.id, p.sha256)):
                pendentes[p.id] = motivo
        nomes = self._nomes()
        sem_papel = [n for n in nomes if n not in consulta.equivalencias]
        return relatorio.Situacao(
            total=len(consulta.peticoes),
            mapas=mapas,
            pendentes=pendentes,
            nomes=len(nomes),
            nomes_com_papel=len(nomes) - len(sem_papel),
            nomes_por_modelo=[
                consulta.equivalencias[n].modelo for n in nomes if n in consulta.equivalencias
            ],
            nomes_pendentes={n: pendencias[(n, "")] for n in sem_papel if (n, "") in pendencias},
            gastos=consulta.registro.gastos(),
            limite=self._config.limite_total_dolares * MILHAO,
        )

    # --- o que falta ----------------------------------------------------------------------

    def _nomes(self) -> list[str]:
        return sorted({n for p in self._consulta.peticoes.values() for n in p.nomes})

    def _tentativas(self, tarefa: Tarefa, modelo: NomeDoModelo) -> dict[Any, list[Tentativa]]:
        receita = f"{tarefa}:{self._montador.receita(tarefa, modelo)}"
        feitas = self._envio.andamento.tentativas()
        return {(id_, sha): x for (r, id_, sha), x in feitas.items() if r == receita}

    def _nomes_que_faltam(
        self, modelo: NomeDoModelo, depois_de: NomeDoModelo | None = None
    ) -> list[str]:
        """Os nomes que ainda vão a este modelo; `depois_de`: só os que aquele não resolveu."""
        vai = self._ainda_vai("equivalencias", modelo, depois_de)
        return [n for n in self._nomes() if n not in self._consulta.equivalencias and vai((n, ""))]

    def _que_faltam(
        self, modelo: NomeDoModelo, depois_de: NomeDoModelo | None = None
    ) -> list[Peticao]:
        vai = self._ainda_vai("mapas", modelo, depois_de)
        return [
            p
            for p in self._consulta.peticoes.values()
            if vai((p.id, p.sha256)) and self._consulta.da_versao(p) is None
        ]

    def _ainda_vai(
        self, tarefa: Tarefa, modelo: NomeDoModelo, depois_de: NomeDoModelo | None
    ) -> Callable[[tuple[str, str]], bool]:
        feitas = self._tentativas(tarefa, modelo)
        do_outro = self._tentativas(tarefa, depois_de) if depois_de is not None else None

        def vai(chave: tuple[str, str]) -> bool:
            if do_outro is not None and len(do_outro.get(chave, [])) < VOLTAS:
                return False
            return len(feitas.get(chave, [])) < VOLTAS

        return vai

    # --- os pedidos -----------------------------------------------------------------------

    def _item(self, p: Peticao) -> ItemDoPedido:
        consulta = self._consulta
        return montar_item(p.id, p.versao, p.texto, consulta.candidatos(p), consulta.dependem(p))

    def _em_grupos(
        self, tarefa: Tarefa, modelo: NomeDoModelo, peticoes: Sequence[Peticao]
    ) -> Iterator[tuple[list[ItemDoPedido], list[str]]]:
        itens: list[ItemDoPedido] = []
        textos: list[str] = []
        for p in peticoes:
            item = self._item(p)
            texto = texto_do_pedido(item, p.ficha)
            cheio = len(itens) == self._config.modelos[modelo].peticoes_por_pedido
            if itens and (cheio or not self._montador.cabe(tarefa, [*textos, texto])):
                yield itens, textos
                itens, textos = [], []
            itens.append(item)
            textos.append(texto)
        if itens:
            yield itens, textos

    def _custo(
        self, tarefa: Tarefa, modelo: NomeDoModelo, peticoes: Sequence[Peticao]
    ) -> tuple[int, int]:
        """O provável, de uma resposta boa para cada petição, e o máximo, com o teto de saída
        inteiro e o reenvio de todas."""
        provavel = maximo = 0
        for itens, textos in self._em_grupos(tarefa, modelo, peticoes):
            provavel += self._montador.provavel(tarefa, modelo, itens, textos)
            maximo += self._montador.pior_caso(tarefa, modelo, itens, textos)
            for item, texto in zip(itens, textos, strict=True):
                maximo += self._montador.pior_caso(tarefa, modelo, [item], [texto])
        return provavel, maximo

    def _dos_nomes(self, nomes: Sequence[str]) -> Iterator[tuple[list[ItemDoPedido], list[str]]]:
        for n in range(0, len(nomes), self._config.nomes_por_pedido):
            itens = [ItemDoPedido(id=x) for x in nomes[n : n + self._config.nomes_por_pedido]]
            yield itens, [equivalencias.texto_do_pedido(itens)]

    def _custo_dos_nomes(self, modelo: NomeDoModelo, nomes: Sequence[str]) -> tuple[int, int]:
        grupos = list(self._dos_nomes(nomes))
        m = self._montador
        return (
            sum(m.provavel("equivalencias", modelo, i, t) for i, t in grupos),
            2 * sum(m.pior_caso("equivalencias", modelo, i, t) for i, t in grupos),
        )

    def _custo_de_tudo(
        self, modelo: NomeDoModelo, nomes: Sequence[str], peticoes: Sequence[Peticao]
    ) -> tuple[int, int]:
        das_peticoes = self._custo("mapas", modelo, peticoes)
        dos_nomes = self._custo_dos_nomes(modelo, nomes)
        return das_peticoes[0] + dos_nomes[0], das_peticoes[1] + dos_nomes[1]

    def _fila_das_peticoes(
        self, tarefa: Tarefa, modelo: NomeDoModelo, peticoes: Sequence[Peticao]
    ) -> list[PedidoGuardado]:
        """Os reenvios vão na frente, um por petição, com o motivo; depois, os novos."""
        abertos = self._envio.andamento.em_aberto()
        feitas = self._tentativas(tarefa, modelo)
        novas, reenvios = [], []
        for p in peticoes:
            if (tarefa, modelo, p.id) in abertos:
                continue
            anteriores = feitas.get((p.id, p.sha256), [])
            if not anteriores:
                novas.append(p)
                continue
            item, motivo = self._item(p), anteriores[-1].desfecho.motivo
            texto = texto_do_pedido(item, p.ficha, motivo)
            reenvios.append(self._montador.pedido(tarefa, modelo, [item], [texto]))
        dos_novos = (
            self._montador.pedido(tarefa, modelo, itens, textos)
            for itens, textos in self._em_grupos(tarefa, modelo, novas)
        )
        return [*reenvios, *islice(dos_novos, self._config.pedidos_por_onda)]

    # --- as respostas ---------------------------------------------------------------------

    def _receber(self, pedido: PedidoGuardado, mensagem: dict[str, Any]) -> dict[str, Desfecho]:
        if pedido.tarefa == "equivalencias":
            lida = ler_resposta(mensagem, RespostaDosNomes)
            if isinstance(lida, str):
                return {i.id: Desfecho(motivo=lida) for i in pedido.itens}
            prontas, desfechos = equivalencias.conferir(
                pedido.itens, lida, pedido.modelo, self._relogio()
            )
            ja = self._consulta.equivalencias
            novas = [e for e in prontas if e.campo not in ja]
            self._consulta.registro.acrescentar("equivalencias.jsonl", novas)
            ja.update({e.campo: e for e in novas})
            return desfechos
        lidos = self._ler_mapas(pedido, mensagem)
        if pedido.tarefa == "mapas":
            self._guardar_mapas([m for m in lidos.values() if isinstance(m, Mapa)])
        return {id_: Desfecho(motivo="" if isinstance(m, Mapa) else m) for id_, m in lidos.items()}

    def _ler_mapas(self, pedido: PedidoGuardado, mensagem: dict[str, Any]) -> dict[str, Mapa | str]:
        """De cada petição do pedido, o mapa ou por que a resposta não serve."""
        lida = ler_resposta(mensagem, RespostaDosMapas)
        if isinstance(lida, str):
            return {i.id: lida for i in pedido.itens}
        prontos: dict[str, Mapa | str] = {}
        for item in pedido.itens:
            dela = [r for r in lida.peticoes if r.id == item.id]
            if len(dela) != 1:
                vezes = "mais de uma vez" if dela else "nenhuma vez"
                prontos[item.id] = f"a petição veio {vezes} na resposta"
                continue
            try:
                prontos[item.id] = conferir(
                    item,
                    dela[0],
                    self._config,
                    pedido.modelo,
                    self._relogio(),
                )
            except Recusada as recusada:
                prontos[item.id] = str(recusada)
        return prontos

    # --- a amostra ------------------------------------------------------------------------

    def _amostra(self, modelos: Sequence[NomeDoModelo]) -> None:
        consulta = self._consulta
        ids = escolher(
            [
                Escolhivel(p.id, p.lote, p.area, len(consulta.candidatos(p)))
                for p in consulta.peticoes.values()
            ],
            self._config.amostra_da_base,
            self._config.amostra_dos_lotes,
        )
        escolhidas = [consulta.peticoes[i] for i in ids]
        faltam = {m: self._que_faltam_na_amostra(m, escolhidas) for m in modelos}
        if any(faltam.values()):
            custos = [self._custo("amostra", m, faltam[m]) for m in modelos]
            o_que = (
                f"Amostra de {len(ids)} petições. A enviar: "
                + ", ".join(f"{len(faltam[m])} com o {m}" for m in modelos)
                + "."
            )
            if not self._confirmar(o_que, sum(c[0] for c in custos), sum(c[1] for c in custos)):
                self._mostrar("Nada foi enviado.")
                return
            self._envio.ate_o_fim(
                lambda: [
                    pedido
                    for m in modelos
                    for pedido in self._fila_das_peticoes(
                        "amostra", m, self._que_faltam_na_amostra(m, escolhidas)
                    )
                ]
            )
        if self._envio.passou_do_limite:
            self._mostrar("Parou no limite de gasto: faltam petições da amostra.")
        self._gravar_amostra(escolhidas, modelos)

    def _que_faltam_na_amostra(
        self, modelo: NomeDoModelo, escolhidas: Sequence[Peticao]
    ) -> list[Peticao]:
        feitas = self._tentativas("amostra", modelo)

        def falta(tentativas: Sequence[Tentativa]) -> bool:
            return len(tentativas) < VOLTAS and all(t.desfecho.motivo for t in tentativas)

        return [p for p in escolhidas if falta(feitas.get((p.id, p.sha256), []))]

    def _gravar_amostra(
        self, escolhidas: Sequence[Peticao], modelos: Sequence[NomeDoModelo]
    ) -> None:
        feitos: dict[tuple[NomeDoModelo, str], relatorio.DaAmostra] = {}
        custos: dict[NomeDoModelo, int] = {}
        for modelo in modelos:
            feitas = self._tentativas("amostra", modelo)
            pedidos = set()
            for p in escolhidas:
                tentativas = feitas.get((p.id, p.sha256), [])
                pedidos |= {t.pedido.custom_id for t in tentativas}
                feitos[(modelo, p.id)] = self._da_amostra(p, tentativas)
            custos[modelo] = sum(
                g.custo_milionesimos for g in self._envio.andamento.gastos if g.custom_id in pedidos
            )
        agora = self._relogio()
        texto = relatorio.amostra(
            escolhidas,
            {p.id: [c.texto for c in self._consulta.candidatos(p)] for p in escolhidas},
            feitos,
            modelos,
            custos,
            agora,
        )
        nome = f"amostra_{agora.astimezone().strftime('%Y-%m-%d_%Hh%Mm%S')}.md"
        self._mostrar(f"Amostra: {self._consulta.registro.gravar_novo(nome, texto)}")

    def _da_amostra(self, p: Peticao, tentativas: Sequence[Tentativa]) -> relatorio.DaAmostra:
        if not tentativas:
            return relatorio.DaAmostra(None, 0, "não foi enviada")
        ultima = tentativas[-1]
        voltas = sum(bool(t.desfecho.motivo) for t in tentativas)
        if ultima.desfecho.motivo:
            return relatorio.DaAmostra(None, voltas, ultima.desfecho.motivo)
        mensagem = self._consulta.registro.resposta(ultima.pedido.custom_id)
        lido = self._ler_mapas(ultima.pedido, mensagem)[p.id]
        if isinstance(lido, str):
            return relatorio.DaAmostra(None, voltas, lido)
        return relatorio.DaAmostra(lido, voltas)


# --- a linha de comando -----------------------------------------------------------------------


def executar(
    argumentos: Sequence[str],
    servicos: Servicos,
    config: Config,
    api: ApiDosCampos | None,
    relogio: Callable[[], datetime.datetime],
    dormir: Callable[[float], None],
    mostrar: Callable[[str], None],
    perguntar: Callable[[str], str],
) -> int:
    analisador = argparse.ArgumentParser(
        prog="python -m campos",
        description="Campos com nome no lugar dos dados do caso, e o resumo para busca.",
    )
    analisador.add_argument("comando", choices=("amostra", "tudo", "situacao"))
    analisador.add_argument(
        "--modelo", choices=MODELOS, help="em tudo, obrigatório; na amostra, um só"
    )
    analisador.add_argument(
        "--reserva", choices=MODELOS, help="só para tudo: recebe o que o outro não resolver"
    )
    lidos = analisador.parse_args(argumentos)
    programa = Programa(servicos, config, api, relogio, dormir, mostrar, perguntar)
    if lidos.reserva is not None and lidos.comando != "tudo":
        mostrar("--reserva só vale para tudo. Nada foi enviado.")
        return 2
    if lidos.comando == "situacao":
        return programa.situacao()
    if lidos.comando == "amostra":
        return programa.amostra([lidos.modelo] if lidos.modelo else MODELOS)
    if lidos.modelo is None:
        mostrar(
            "Falta escolher o modelo, depois de ler a amostra: --modelo haiku ou "
            "--modelo sonnet. Nada foi enviado."
        )
        return 2
    if lidos.reserva == lidos.modelo:
        mostrar("A reserva tem de ser outro modelo. Nada foi enviado.")
        return 2
    return programa.tudo(lidos.modelo, lidos.reserva)


def _agora() -> datetime.datetime:
    return datetime.datetime.now(datetime.UTC)


def _mostrar(texto: str) -> None:
    print(texto, flush=True)


def _perguntar(texto: str) -> str:
    try:
        return input(texto)
    except EOFError:
        return "n"


def main(argumentos: Sequence[str]) -> int:
    chave = os.environ.get(VARIAVEL_DA_CHAVE)
    return executar(
        argumentos,
        servicos=montar_servicos(RAIZ),
        config=ler_config(),
        api=ApiDosCampos(montar_cliente(chave)) if chave else None,
        relogio=_agora,
        dormir=time.sleep,
        mostrar=_mostrar,
        perguntar=_perguntar,
    )


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
