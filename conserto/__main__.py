"""`python -m conserto teste | graves | tudo | situacao` (brief 062, seção 6).

O que falta sai sempre da leitura dos arquivos: rodar de novo continua de onde parou, sem pagar
duas vezes. O banco só muda em `graves` e `tudo`, uma petição inteira de cada vez.
"""

from __future__ import annotations

import argparse
import datetime
import os
import sys
import time
from collections.abc import Callable, Iterator, Sequence
from pathlib import Path

from conserto import relatorio
from conserto.api import (
    MILHAO,
    ApiDoConserto,
    Envio,
    JaRodando,
    Montador,
    Registro,
    Tentativa,
    dolares,
    ler_resposta,
    montar_cliente,
)
from conserto.aplicar import MUDOU, Aplicador, Cadeia, resultado, seguir
from conserto.conferir import Conferidor
from conserto.formatos import (
    Config,
    ItemDoPedido,
    NormasVistas,
    PedidoGuardado,
    Problema,
    RespostaDoConserto,
    Resultado,
    ler_config,
)
from conserto.montar import (
    Caso,
    Normas,
    impressao,
    ler_problemas,
    montar,
    texto_para_conferir,
    texto_para_escrever,
)
from fabrica import propagacao
from fabrica.__main__ import VARIAVEL_DA_CHAVE, montar_servicos
from fabrica.estado import Servicos
from revisao_lotes.api import Parada

RAIZ = Path(__file__).resolve().parents[1]
CONTINUAR = "Para continuar, rode o mesmo comando."
CONTA, PEDIDO = "contas_e_datas", "pedidos"


def escolher(problemas: dict[str, list[Problema]], config: Config) -> dict[str, str]:
    """As do teste e o porquê de cada uma: petições com problema grave, de tipos diferentes
    enquanto houver tipo novo, primeiro as de conta e as de pedido."""
    graves = {id_: [x for x in dela if x.grave] for id_, dela in sorted(problemas.items())}
    graves = {id_: dela for id_, dela in graves.items() if dela}
    escolhidas: dict[str, str] = {}
    tipos: set[str] = set()

    def por(quantas: int, item: str | None, porque: str) -> None:
        servem = [i for i, g in graves.items() if item is None or item in {x.item for x in g}]
        for so_tipo_novo in (True, False):
            for id_ in servem:
                if quantas == 0:
                    return
                tipo = graves[id_][0].tipo
                if id_ in escolhidas or (so_tipo_novo and tipo in tipos):
                    continue
                escolhidas[id_] = f"{porque}; tipo: {tipo}"
                tipos.add(tipo)
                quantas -= 1

    por(config.de_conta_no_teste, CONTA, "tem problema grave de conta")
    por(config.de_pedido_no_teste, PEDIDO, "tem problema grave de pedido")
    por(config.peticoes_do_teste - len(escolhidas), None, "tem problema grave")
    return escolhidas


class Consulta:
    """O que se sabe, tudo lido dos arquivos."""

    def __init__(self, servicos: Servicos, config: Config) -> None:
        self.servicos = servicos
        self.config = config
        self.registro = Registro(servicos.arquivos.raiz)
        self.montador = Montador(config, servicos.config.geral.modelos)
        self.problemas = ler_problemas(servicos, config)
        self.resultados: dict[str, list[Resultado]] = {}
        for r in self.registro.resultados():
            self.resultados.setdefault(r.peticao, []).append(r)

    def do_problema(self, x: Problema) -> Resultado | None:
        """O último resultado em que o problema aparece."""
        dela = self.resultados.get(x.peticao, [])
        return next((r for r in reversed(dela) if x.chave in r.problemas), None)

    def situacao(self) -> relatorio.Situacao:
        todos = [x for dela in self.problemas.values() for x in dela]
        decididos = [
            relatorio.Decidido(x, r) for x in todos if (r := self.do_problema(x)) is not None
        ]
        return relatorio.Situacao(
            peticoes=len(self.problemas),
            problemas=len(todos),
            decididos=decididos,
            gastos=self.registro.pagos(),
            limite=self.config.limite_total_dolares * MILHAO,
        )


class Bancada(Consulta):
    """A consulta com o banco aberto: o pedido de cada petição e o conserto dela."""

    def __init__(self, servicos: Servicos, config: Config) -> None:
        super().__init__(servicos, config)
        self.levantamento = propagacao.Levantamento(servicos)
        self.banco = self.levantamento.banco
        self.normas = Normas(servicos)
        self.conferidor = Conferidor(servicos, config, self.normas, self.banco)
        self.aplicador = Aplicador(servicos, self.levantamento)
        self.receita = self.montador.receita
        self.avisos = [
            f"{id_}: tem problema confirmado e está fora do banco."
            for id_ in self.problemas
            if id_ not in self.banco.peticoes
        ]
        self._vistas: dict[str, set[str]] = {}
        self._casos: dict[str, Caso | None] = {}
        self._cadeias: dict[tuple[str, str, int], Cadeia] = {}

    # --- o que falta ----------------------------------------------------------------------

    def _novas_desde(self, r: Resultado) -> list[str]:
        """As normas que entraram na lista depois do resultado."""
        if r.normas_vistas not in self._vistas:
            caminho = self.registro.pasta / "normas_vistas" / f"{r.normas_vistas}.json"
            lidas = NormasVistas.model_validate_json(caminho.read_bytes())
            self._vistas[r.normas_vistas] = set(lidas.nomes)
        return [n for n in self.normas.nomes if n not in self._vistas[r.normas_vistas]]

    def caso(self, id_: str) -> Caso | None:
        """O pedido da petição, com os problemas que ainda não têm resposta."""
        if id_ not in self._casos:
            self._casos[id_] = self._montar(id_)
        return self._casos[id_]

    def _montar(self, id_: str) -> Caso | None:
        p = self.banco.peticoes.get(id_)
        if p is None:
            return None
        faltam, tambem = [], []
        for x in self.problemas[id_]:
            r = self.do_problema(x)
            if r is None:
                faltam.append(x)
            elif r.problemas[x.chave] == "recusado" and r.receita != self.receita:
                faltam.append(x)
            elif r.problemas[x.chave] == "precisa_de_norma":
                novas = self._novas_desde(r)
                falta = r.normas_que_faltam.get(x.chave, "")
                if novas and (servem := self.normas.novas_que_servem(falta, novas)):
                    faltam.append(x)
                    tambem += servem
        if not faltam:
            return None
        return montar(p, faltam, self.normas, self.servicos, tambem)

    def esquecer(self, id_: str) -> None:
        self._casos.pop(id_, None)

    def cadeia(self, caso: Caso, tentativas: dict[tuple[str, str, str], list[Tentativa]]) -> Cadeia:
        id_, chave = caso.peticao.id, caso.chave
        dela = tentativas.get((self.receita, id_, chave), [])
        qual = id_, chave, len(dela)
        if qual not in self._cadeias:
            self._cadeias[qual] = seguir(caso, dela, self.registro.resposta, self.conferidor)
        return self._cadeias[qual]

    # --- o que fica decidido --------------------------------------------------------------

    def _guardar_normas_vistas(self) -> str:
        vistas = NormasVistas(nomes=self.normas.nomes)
        nome = impressao(*vistas.nomes)
        self.registro.gravar_novo(f"normas_vistas/{nome}.json", vistas.model_dump_json())
        return nome

    def anotar(
        self,
        id_: str,
        chaves: Sequence[str],
        resposta: RespostaDoConserto | None,
        motivos: Sequence[str],
        escrita: str,
    ) -> None:
        r = resultado(
            id_,
            chaves,
            resposta,
            motivos,
            self.receita,
            self._guardar_normas_vistas(),
            escrita,
            self.servicos.relogio(),
        )
        self.registro.acrescentar("resultados.jsonl", [r])
        self.resultados.setdefault(id_, []).append(r)
        self.esquecer(id_)


class Programa:
    def __init__(
        self,
        servicos: Servicos,
        config: Config,
        api: ApiDoConserto | None,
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

    # --- os comandos ----------------------------------------------------------------------

    def situacao(self) -> int:
        for linha in Consulta(self._servicos, self._config).situacao().linhas():
            self._mostrar(linha)
        return 0

    def teste(self) -> int:
        return self._com_a_api(self._teste)

    def graves(self) -> int:
        return self._com_a_api(
            lambda: self._consertar(
                [i for i, dela in self._mesa.problemas.items() if any(x.grave for x in dela)]
            )
        )

    def tudo(self) -> int:
        return self._com_a_api(lambda: self._consertar(list(self._mesa.problemas)))

    def _com_a_api(self, rodar: Callable[[], None]) -> int:
        """0: terminou, ou parou pelo limite de gasto; 1: parou por problema."""
        if self._api is None:
            self._mostrar(
                f"Falta a chave da API na variável {VARIAVEL_DA_CHAVE}. Nada foi enviado."
            )
            return 2
        registro = Registro(self._servicos.arquivos.raiz)
        try:
            with registro.trava():
                self._mesa = Bancada(self._servicos, self._config)
                self._envio = Envio(
                    registro=self._mesa.registro,
                    api=self._api,
                    montador=self._mesa.montador,
                    config=self._config,
                    relogio=self._relogio,
                    dormir=self._dormir,
                    mostrar=self._mostrar,
                )
                if self._envio.andamento.abertas():
                    self._mostrar("Há pedidos enviados antes. Recolho primeiro, sem gasto novo.")
                    self._envio.ate_o_fim(lambda: [])
                self._recuperar()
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

    def _recuperar(self) -> None:
        """O conserto que entrou inteiro no banco logo antes de uma queda ganha o resultado que
        faltou anotar: sem isso, a petição seria paga de novo."""
        for id_ in self._mesa.problemas:
            anotadas = {r.escrita for r in self._mesa.resultados.get(id_, [])}
            for escrita in self._mesa.aplicador.ja_aplicados(id_):
                pedido = self._envio.andamento.pedido(escrita)
                if escrita in anotadas or pedido is None:
                    continue
                lida = ler_resposta(self._mesa.registro.resposta(escrita), RespostaDoConserto)
                assert not isinstance(lida, str)
                self._mesa.anotar(id_, pedido.item.problemas, lida, [], escrita)

    def _confirmar(self, o_que: str, custos: tuple[int, int]) -> bool:
        provavel, maximo = custos
        resta = max(self._envio.folga(), 0)
        gasto = self._envio.andamento.gasto()
        limite = dolares(self._config.limite_total_dolares * MILHAO)
        self._mostrar(o_que)
        self._mostrar(
            f"Custo provável: {dolares(provavel)}. Custo máximo: {dolares(min(maximo, resta))}. "
            f"Já gasto: {dolares(gasto)}, do limite de {limite}."
        )
        if provavel > resta:
            self._mostrar("O limite deve chegar antes do fim. O que faltar será dito.")
        return self._perguntar("Seguir? (s/n) ").strip().lower() in ("s", "sim")

    # --- os pedidos -----------------------------------------------------------------------

    def _abertas(self, ids: Sequence[str]) -> list[tuple[Caso, Cadeia]]:
        """As petições que ainda pedem alguma coisa à API."""
        tentativas = self._envio.andamento.tentativas()
        pares = []
        for id_ in ids:
            caso = self._mesa.caso(id_)
            if caso is None:
                continue
            cadeia = self._mesa.cadeia(caso, tentativas)
            if not cadeia.acabou:
                pares.append((caso, cadeia))
        return pares

    def _pedidos(self, ids: Sequence[str]) -> Iterator[PedidoGuardado]:
        """As que já têm resposta vão na frente."""
        na_api = self._envio.andamento.em_aberto()
        pares = [x for x in self._abertas(ids) if x[0].peticao.id not in na_api]
        for caso, cadeia in sorted(pares, key=lambda x: not x[1].passagens):
            problemas = [x.chave for x in caso.problemas]
            item = ItemDoPedido(id=caso.peticao.id, chave=caso.chave, problemas=problemas)
            if cadeia.proximo == "escrever":
                texto = texto_para_escrever(caso, cadeia.anterior, cadeia.motivos)
                yield self._mesa.montador.pedido("escrever", item, texto)
            else:
                assert cadeia.proposta is not None
                item = item.model_copy(update={"escrita": cadeia.escrita})
                texto = cadeia.proposta.texto_para_conferir(caso)
                yield self._mesa.montador.pedido("conferir", item, texto)

    def _custo(self, pares: Sequence[tuple[Caso, Cadeia]]) -> tuple[int, int]:
        """O provável, com uma parte das petições voltando uma vez, e o máximo, com todas as
        voltas e o teto de saída inteiro."""
        return custo(pares, self._mesa.montador, self._config)

    # --- graves e tudo --------------------------------------------------------------------

    def _consertar(self, ids: Sequence[str]) -> None:
        self._concluir(ids)  # o que o teste já pagou
        pares = self._abertas(ids)
        if not pares:
            self._mostrar("Nada a enviar.")
            self._relatar()
            return
        problemas = sum(len(c.problemas) for c, _ in pares)
        o_que = f"{len(pares)} petições a consertar, com {problemas} problemas."
        if not self._confirmar(o_que, self._custo(pares)):
            self._mostrar("Nada foi enviado.")
            self._relatar()
            return

        def fila() -> Iterator[PedidoGuardado]:
            self._concluir(ids)
            return self._pedidos(ids)

        try:
            self._envio.ate_o_fim(fila)
        except (Parada, KeyboardInterrupt):  # o que já passou por tudo não espera o próximo comando
            self._concluir(ids)
            self._relatar(ids)
            raise
        self._concluir(ids)
        self._relatar(ids)

    def _concluir(self, ids: Sequence[str]) -> None:
        """Leva ao banco o que passou por tudo e anota o que se decidiu."""
        mesa, tentativas = self._mesa, self._envio.andamento.tentativas()
        for id_ in ids:
            caso = mesa.caso(id_)
            if caso is None:
                continue
            cadeia = mesa.cadeia(caso, tentativas)
            if not cadeia.acabou:
                continue
            if cadeia.proximo == "pronta":
                assert cadeia.proposta is not None
                if not mesa.aplicador.aplicar(caso, cadeia.proposta, cadeia.escrita):
                    self._mostrar(f"{id_}: {MUDOU}.")
                    mesa.esquecer(id_)
                    continue
            motivos = cadeia.motivos if cadeia.proximo == "recusada" else []
            chaves = [x.chave for x in caso.problemas]
            mesa.anotar(id_, chaves, cadeia.resposta, motivos, cadeia.escrita)

    def _relatar(self, ids: Sequence[str] = ()) -> None:
        avisos = list(self._mesa.avisos)
        if self._envio.passou_do_limite:
            faltam = len(self._abertas(ids))
            avisos.append(f"Parou no limite de gasto: faltam {faltam} petições.")
        situacao, registro = self._mesa.situacao(), self._mesa.registro
        registro.regravar("esperam_norma.csv", relatorio.esperam_norma(situacao))
        caminho = registro.regravar_relatorio(
            relatorio.relatorio(situacao, avisos, self._relogio())
        )
        for linha in [*situacao.linhas(), *avisos, f"Relatório: {caminho}"]:
            self._mostrar(linha)

    # --- o teste --------------------------------------------------------------------------

    def _teste(self) -> None:
        mesa = self._mesa
        com_caso = {i: d for i, d in mesa.problemas.items() if mesa.caso(i) is not None}
        escolhidas = escolher(com_caso, self._config)
        if not escolhidas:
            self._mostrar("Não há petição com problema grave à espera. Nada foi enviado.")
            return
        casos = {i: c for i in escolhidas if (c := mesa.caso(i)) is not None}
        if pares := self._abertas(list(casos)):
            o_que = f"Teste com {len(casos)} petições; a enviar, {len(pares)}. O banco não muda."
            if not self._confirmar(o_que, self._custo(pares)):
                self._mostrar("Nada foi enviado.")
                return
            self._envio.ate_o_fim(lambda: self._pedidos(list(casos)))
        if self._envio.passou_do_limite:
            self._mostrar("Parou no limite de gasto: faltam petições do teste.")
        tentativas = self._envio.andamento.tentativas()
        feitas = [
            relatorio.DoTeste(c, escolhidas[i], mesa.cadeia(c, tentativas))
            for i, c in casos.items()
        ]
        dos_pedidos = {x.custom_id for d in feitas for x in d.cadeia.passagens}
        custos = {
            g.custom_id: g.custo_milionesimos
            for g in self._envio.andamento.gastos
            if g.custom_id in dos_pedidos
        }
        agora = self._relogio()
        nome = f"teste_{agora.astimezone().strftime('%Y-%m-%d_%Hh%Mm%S')}.md"
        caminho = mesa.registro.gravar_novo(nome, relatorio.teste(feitas, custos, agora))
        self._mostrar(f"Teste: {caminho}")
        self._relatar()


def custo(
    pares: Sequence[tuple[Caso, Cadeia]], montador: Montador, config: Config
) -> tuple[int, int]:
    provavel = maximo = 0
    for caso, cadeia in pares:
        # O conserto ainda não existe: conta-se a petição como está e as correções propostas.
        escrever = texto_para_escrever(caso)
        como_esta = ["consertado"] * len(caso.problemas)
        conferir = texto_para_conferir(caso, caso.peticao, como_esta, [], [])
        conferir += "".join(x.trecho + x.correcao for x in caso.problemas)
        uma = montador.provavel("escrever", escrever), montador.provavel("conferir", conferir)
        feitas = [x.tarefa for x in cadeia.passagens]
        if cadeia.proximo == "escrever":
            provavel += uma[0]
        provavel += uma[1]
        if not feitas:
            provavel += int(sum(uma) * config.fracao_provavel_de_voltas)
        # Três escritas, com a resposta anterior no pedido das duas últimas, e três conferências,
        # com as trocas.
        teto = config.escrever.teto_de_saida
        maximo += max(3 - feitas.count("escrever"), 0) * montador.pior_caso(
            "escrever", escrever, teto
        )
        maximo += max(3 - feitas.count("conferir"), 0) * montador.pior_caso(
            "conferir", conferir, teto
        )
    return provavel, maximo


# --- a linha de comando -----------------------------------------------------------------------


def executar(
    argumentos: Sequence[str],
    servicos: Servicos,
    config: Config,
    api: ApiDoConserto | None,
    relogio: Callable[[], datetime.datetime],
    dormir: Callable[[float], None],
    mostrar: Callable[[str], None],
    perguntar: Callable[[str], str],
) -> int:
    analisador = argparse.ArgumentParser(
        prog="python -m conserto",
        description="Conserta os erros confirmados na revisão das petições dos lotes.",
    )
    analisador.add_argument("comando", choices=("teste", "graves", "tudo", "situacao"))
    lidos = analisador.parse_args(argumentos)
    programa = Programa(servicos, config, api, relogio, dormir, mostrar, perguntar)
    comandos: dict[str, Callable[[], int]] = {
        "teste": programa.teste,
        "graves": programa.graves,
        "tudo": programa.tudo,
        "situacao": programa.situacao,
    }
    return comandos[lidos.comando]()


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
        api=ApiDoConserto(montar_cliente(chave)) if chave else None,
        relogio=_agora,
        dormir=time.sleep,
        mostrar=_mostrar,
        perguntar=_perguntar,
    )


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
