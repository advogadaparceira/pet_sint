"""As ondas: o que enviar, quanto cabe no dinheiro, e a volta depois de uma queda.

O estado está todo em `revisao_api/`: cada onda é gravada como `preparada` antes do envio, e o
que falta fazer sai sempre da leitura desses arquivos.
"""

from __future__ import annotations

import contextlib
import datetime
import fcntl
import json
import os
from collections import Counter
from collections.abc import Callable, Collection, Iterator, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

from pydantic import ValidationError

from revisao_lotes import leitura, relatorio
from revisao_lotes.api import FORMATOS, Api, Parada, Passageiro, Recebido, blocos
from revisao_lotes.formatos import (
    RUINS,
    Config,
    Confirmacao,
    Desfecho,
    Gasto,
    Material,
    Onda,
    PedidoDaOnda,
    PrimeiraLeitura,
    Problema,
)

PASTA_DE_SAIDA = "revisao_api"
MILHAO = 1_000_000
# O relógio do Mac pode estar adiantado em relação ao da API.
FOLGA_DO_RELOGIO = datetime.timedelta(minutes=2)
ABERTAS = frozenset({"preparada", "enviada"})
NOME_DA_LEITURA = {1: "primeira leitura", 2: "confirmação"}
INSTRUCOES = {1: "leitura.md", 2: "confirmacao.md"}
CONTINUAR = "Para continuar, rode o mesmo comando."


class JaRodando(Exception):
    """Outro terminal está com o programa aberto."""


class Registro:
    """O único lugar que grava, e só dentro de `revisao_api/`."""

    def __init__(self, pasta: Path) -> None:
        self.pasta = pasta.resolve()

    @contextlib.contextmanager
    def trava(self) -> Iterator[None]:
        self.pasta.mkdir(exist_ok=True)
        with (self.pasta / ".trava").open("w") as arquivo:
            try:
                fcntl.flock(arquivo, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                raise JaRodando from None
            yield

    def _caminho(self, relativo: str) -> Path:
        caminho = (self.pasta / relativo).resolve()
        if self.pasta not in caminho.parents:
            raise ValueError(f"{relativo}: gravação fora de {PASTA_DE_SAIDA}/")
        caminho.parent.mkdir(parents=True, exist_ok=True)
        return caminho

    def gravar(self, relativo: str, texto: str) -> None:
        caminho = self._caminho(relativo)
        temporario = caminho.with_name(f".{caminho.name}.tmp")
        with temporario.open("w", encoding="utf-8", newline="") as arquivo:
            arquivo.write(texto)
            arquivo.flush()
            os.fsync(arquivo.fileno())
        os.replace(temporario, caminho)

    def gravar_onda(self, onda: Onda) -> None:
        self.gravar(f"ondas/onda_{onda.numero:04d}.json", onda.model_dump_json(indent=1))

    def ondas(self) -> list[Onda]:
        arquivos = sorted((self.pasta / "ondas").glob("onda_*.json"))
        return [Onda.model_validate_json(a.read_text("utf-8")) for a in arquivos]

    def gravar_resposta(self, custom_id: str, mensagem: dict[str, Any]) -> None:
        texto = json.dumps(mensagem, ensure_ascii=False, indent=1)
        self.gravar(f"respostas/{custom_id}.json", texto)

    def resposta(self, custom_id: str) -> dict[str, Any]:
        caminho = self.pasta / "respostas" / f"{custom_id}.json"
        lida: dict[str, Any] = json.loads(caminho.read_text("utf-8"))
        return lida

    def gastos(self) -> list[Gasto]:
        caminho = self.pasta / "gasto.jsonl"
        if not caminho.exists():
            return []
        lidos: list[Gasto] = []
        for linha in caminho.read_text("utf-8").splitlines():
            # Uma queda pode deixar uma linha pela metade; a onda é recolhida e anotada de novo.
            with contextlib.suppress(ValidationError):
                lidos.append(Gasto.model_validate_json(linha))
        return lidos

    def anotar_gasto(self, gasto: Gasto) -> None:
        caminho = self._caminho("gasto.jsonl")
        with caminho.open("ab+") as arquivo:
            if arquivo.tell():
                arquivo.seek(-1, os.SEEK_END)
                if arquivo.read(1) != b"\n":
                    arquivo.write(b"\n")
            arquivo.write(gasto.model_dump_json().encode("utf-8") + b"\n")
            arquivo.flush()
            os.fsync(arquivo.fileno())


# --- a resposta -------------------------------------------------------------------------------


def _texto(mensagem: dict[str, Any]) -> str:
    return "".join(b["text"] for b in mensagem["content"] if b["type"] == "text")


def _desfecho(mensagem: dict[str, Any], pedido: PedidoDaOnda) -> Desfecho:
    parada = mensagem["stop_reason"]
    if parada == "refusal":
        return "recusa"
    if parada in ("max_tokens", "model_context_window_exceeded"):
        return "cortada"
    if parada != "end_turn":
        return "fora_do_formato"
    try:
        lida = FORMATOS[pedido.leitura].model_validate_json(_texto(mensagem))
    except ValidationError:
        return "fora_do_formato"
    if isinstance(lida, Confirmacao):
        numeros = sorted(r.numero for r in lida.respostas)
        if numeros != list(range(1, len(pedido.numeros) + 1)):
            return "fora_do_formato"
    return "ok"


def _sem_espaco(texto: str) -> str:
    return "".join(texto.split())


def _textos(valor: Any) -> Iterator[str]:
    if isinstance(valor, str):
        yield valor
    elif isinstance(valor, dict):
        for item in valor.values():
            yield from _textos(item)
    elif isinstance(valor, list):
        for item in valor:
            yield from _textos(item)


def trecho_existe(trecho: str, material: Material) -> bool:
    procurado = _sem_espaco(trecho)
    ficha_sem_aspas_marcadas = "\n".join(_textos(json.loads(material.ficha)))
    fontes = (material.peticao, material.ficha, ficha_sem_aspas_marcadas)
    return bool(procurado) and any(procurado in _sem_espaco(fonte) for fonte in fontes)


# --- o andamento --------------------------------------------------------------------------------


@dataclass
class Situacao:
    """Uma petição numa das duas leituras."""

    feito: PedidoDaOnda | None = None
    ruins: int = 0
    aberto: bool = False


@dataclass
class Andamento:
    ondas: list[Onda]
    situacoes: dict[tuple[int, str], Situacao] = field(default_factory=dict)

    def __post_init__(self) -> None:
        for onda in self.ondas:
            for pedido in onda.pedidos:
                situacao = self.de(pedido.leitura, pedido.id)
                if onda.estado in ABERTAS:
                    situacao.aberto = True
                desfecho = onda.resultados.get(pedido.custom_id)
                if desfecho == "ok":
                    situacao.feito = pedido
                elif desfecho in RUINS:
                    situacao.ruins += 1

    def de(self, numero: int, ident: str) -> Situacao:
        return self.situacoes.setdefault((numero, ident), Situacao())

    def lidas(self, numero: int) -> list[PedidoDaOnda]:
        return [s.feito for (n, _), s in self.situacoes.items() if n == numero and s.feito]

    def falta(self, numero: int, ident: str) -> bool:
        situacao = self.de(numero, ident)
        return situacao.feito is None and situacao.ruins < 2


class Programa:
    def __init__(
        self,
        pasta: Path,
        lotes: Collection[str],
        limite_dolares: int,
        config: Config,
        api: Api,
        relogio: Callable[[], datetime.datetime],
        dormir: Callable[[float], None],
        mostrar: Callable[[str], None],
    ) -> None:
        self._pasta = pasta
        self._lotes = frozenset(lotes)
        self._limite = limite_dolares * MILHAO  # das duas leituras, só nos lotes pedidos
        self._config = config
        self._api = api
        self._relogio = relogio
        self._dormir = dormir
        self._mostrar = mostrar
        self._registro = Registro(pasta / PASTA_DE_SAIDA)
        instrucoes = Path(__file__).with_name("instrucoes")
        self._instrucoes = {
            numero: (instrucoes / nome).read_text("utf-8") for numero, nome in INSTRUCOES.items()
        }
        self._ondas: list[Onda] = []
        self._gastos: list[Gasto] = []
        self._problemas: dict[str, list[Problema]] = {}
        self._avisos: list[str] = []
        self._encerradas: set[int] = set()
        self._parada: str | None = None

    # --- o comando ------------------------------------------------------------------------

    def rodar(self) -> int:
        """0: terminou, ou parou pela regra do dinheiro; 1: parou por problema."""
        try:
            with self._registro.trava():
                return self._rodar()
        except JaRodando:
            self._mostrar("O programa já está rodando em outro terminal. Nada foi enviado.")
            return 1

    def _rodar(self) -> int:
        self._ondas = self._registro.ondas()
        self._gastos = self._registro.gastos()
        # O relatório traz todos os lotes já lidos; a fila, só os pedidos.
        ja_enviados = {p.lote for onda in self._ondas for p in onda.pedidos}
        self._lidos = leitura.ler_lotes(self._pasta, self._lotes | ja_enviados)
        self._pedidas = leitura.ordenar(p for p in self._lidos.peticoes if p.lote in self._lotes)
        self._mostrar(
            f"Lotes pedidos: {', '.join(sorted(self._lotes))}, com {len(self._pedidas)} petições "
            f"conferidas. Limite: {relatorio.dolares(self._limite)}."
        )
        codigo = 0
        try:
            self._ciclos()
        except Parada as parada:
            self._parada = str(parada)
        except KeyboardInterrupt:
            self._mostrar("Parado. O que já foi enviado continua na API e será recolhido depois.")
            codigo = 130
        if self._parada:
            self._avisar(f"Parou antes do fim. {self._parada}")
            codigo = 1
        lotes = self._relatar()
        self._linha("Situação")
        for linha in lotes:
            if linha.lote is None or linha.lote in self._lotes:
                self._mostrar(linha.na_tela)
        self._mostrar(f"Relatório: {self._registro.pasta / 'relatorio.md'}")
        if codigo:
            self._mostrar(CONTINUAR)
        return codigo

    def _ciclos(self) -> None:
        for onda in self._ondas:
            if onda.modo == "comum" and onda.estado == "preparada":
                self._interromper(onda)
        while True:
            # Com uma onda sem resposta da API, não se sabe o que foi enviado: nada novo sai.
            if self._acertar_preparada():
                self._recolher()
                if not self._parada:
                    self._testar_o_formato()
                    self._abrir_ondas()
            else:
                self._recolher()
            if not self._abertas():
                return
            self._dormir(self._config.consulta_segundos)

    def _abertas(self) -> list[Onda]:
        return [onda for onda in self._ondas if onda.estado in ABERTAS]

    # --- tela e relatório -----------------------------------------------------------------

    def _avisar(self, texto: str) -> None:
        if texto not in self._avisos:
            self._avisos.append(texto)
            self._mostrar(texto)

    def _linha(self, titulo: str) -> None:
        andamento = Andamento(self._ondas)
        lidas = sum(p.lote in self._lotes for p in andamento.lidas(1))
        faltam = sum(andamento.falta(1, p.id) for p in self._pedidas)
        partes = [f"lidas {lidas}", f"faltam {faltam}"]
        if confirmadas := sum(p.lote in self._lotes for p in andamento.lidas(2)):
            partes.append(f"confirmação de {confirmadas}")
        gasto = relatorio.dolares(self._gasto_dos_pedidos((1, 2)))
        limite = relatorio.dolares(self._limite)
        hora = self._relogio().astimezone().strftime("%H:%M")
        self._mostrar(f"{hora} | {titulo}: {', '.join(partes)}, gasto {gasto} de {limite}")

    def _relatar(self) -> list[relatorio.DoLote]:
        andamento = Andamento(self._ondas)
        fichas: list[relatorio.Ficha] = []
        ids = [p.id for p in self._lidos.peticoes]
        ids += [p.id for p in andamento.lidas(1) if p.id not in set(ids)]
        por_id = {p.id: p for p in self._lidos.peticoes}
        for ident in ids:
            primeira, segunda = andamento.de(1, ident), andamento.de(2, ident)
            pedido, atual = primeira.feito, por_id.get(ident)
            if pedido is None:
                motivo = "sem_leitura (duas respostas sem proveito)" if primeira.ruins > 1 else ""
                fichas.append(relatorio.Ficha(ident, motivo=motivo or "não enviada ou sem volta"))
                continue
            confirmacao = None
            if segunda.feito:
                bruta = self._registro.resposta(segunda.feito.custom_id)
                confirmacao = Confirmacao.model_validate_json(_texto(bruta))
            problemas = self._problemas_de(pedido)
            fichas.append(
                relatorio.Ficha(
                    ident,
                    pedido=pedido,
                    problemas=problemas,
                    achados=[trecho_existe(p.trecho, pedido.material) for p in problemas],
                    numeros=segunda.feito.numeros if segunda.feito else [],
                    respostas=confirmacao.respostas if confirmacao else [],
                    mudou=self._mudou(pedido, atual),
                )
            )
        reservado = sum(
            p.pior_caso for o in self._ondas if o.estado == "interrompida" for p in o.pedidos
        )
        gasto_por_lote = Counter[str]()
        for (lote, _), valor in self._gasto_por_lote().items():
            gasto_por_lote[lote] += valor
        return relatorio.escrever(
            self._registro.gravar,
            fichas=fichas,
            pedidos=self._lotes,
            conferidas=self._lidos.conferidas,
            nao_lidas=self._lidos.nao_lidas,
            gastos=self._gastos,
            gasto_por_lote=gasto_por_lote,
            limite=self._limite,
            reservado=reservado,
            avisos=self._avisos,
            abertas=len(self._abertas()),
            agora=self._relogio(),
        )

    def _mudou(self, pedido: PedidoDaOnda, atual: leitura.Peticao | None) -> bool:
        if atual is not None:
            return atual.sha256 != pedido.sha256
        caminho = leitura.caminho_da_peticao(self._pasta, pedido.lote, pedido.id)
        try:
            return leitura.impressao(leitura.ler_texto(caminho)) != pedido.sha256
        except OSError:
            return True

    def _problemas_de(self, pedido: PedidoDaOnda) -> list[Problema]:
        if pedido.id not in self._problemas:
            bruta = self._registro.resposta(pedido.custom_id)
            lida = PrimeiraLeitura.model_validate_json(_texto(bruta))
            self._problemas[pedido.id] = lida.problemas
        return self._problemas[pedido.id]

    # --- dinheiro -------------------------------------------------------------------------

    def _precos(self, modo: str) -> tuple[int, int]:
        c = self._config
        if modo == "lote":
            return c.preco_entrada_lote, c.preco_saida_lote
        return c.preco_entrada_comum, c.preco_saida_comum

    def _pior_caso(self, pedido: PedidoDaOnda, modo: str) -> int:
        """Entrada estimada pelos caracteres, com o esquema, e o teto de saída inteiro."""
        parametros = self._parametros(pedido)
        esquema = json.dumps(parametros["output_config"], ensure_ascii=False)
        textos = blocos(pedido, self._instrucao(pedido))
        caracteres = sum(len(texto) for texto in textos) + len(esquema)
        entrada = int(caracteres / self._config.caracteres_por_token) + 1
        preco_entrada, preco_saida = self._precos(modo)
        return entrada * preco_entrada + int(parametros["max_tokens"]) * preco_saida

    def _gasto_por_lote(self) -> Counter[tuple[str, int]]:
        """Por lote e leitura. O lote de cada gasto está na onda dele."""
        lote = {(o.numero, p.custom_id): p.lote for o in self._ondas for p in o.pedidos}
        soma = Counter[tuple[str, int]]()
        for gasto in self._gastos:
            soma[lote[gasto.onda, gasto.custom_id], gasto.leitura] += gasto.custo_milionesimos
        return soma

    def _gasto_dos_pedidos(self, leituras: Sequence[int]) -> int:
        return sum(
            valor
            for (lote, numero), valor in self._gasto_por_lote().items()
            if lote in self._lotes and numero in leituras
        )

    def _folga(self, numero: int) -> int:
        """Quanto ainda pode ser posto em risco: limite, menos o gasto, menos o pior caso.

        Só contam os lotes pedidos, também nas ondas abertas.
        """

        def usado(leituras: Sequence[int]) -> int:
            risco = sum(
                pedido.pior_caso
                for onda in self._ondas
                if onda.estado in ABERTAS or onda.estado == "interrompida"
                for pedido in onda.pedidos
                if pedido.leitura in leituras and pedido.lote in self._lotes
            )
            return self._gasto_dos_pedidos(leituras) + risco

        folga = self._limite - usado((1, 2))
        if numero == 1:
            limite = round(self._limite * self._config.fracao_da_primeira_leitura)
            folga = min(folga, limite - usado((1,)))
        return folga

    def _que_cabem(self, fila: list[PedidoDaOnda], numero: int) -> list[PedidoDaOnda]:
        folga = self._folga(numero)
        cabem: list[PedidoDaOnda] = []
        for pedido in fila:
            folga -= pedido.pior_caso
            if folga < 0:
                break
            cabem.append(pedido)
        return cabem

    # --- filas ----------------------------------------------------------------------------

    def _fila(self, numero: Literal[1, 2], modo: str = "lote") -> list[PedidoDaOnda]:
        """O que falta enviar numa leitura; os reenvios vão na frente."""
        andamento = Andamento(self._ondas)
        novos: list[PedidoDaOnda] = []
        reenvios: list[PedidoDaOnda] = []
        candidatos = self._para_ler() if numero == 1 else self._para_confirmar(andamento)
        limite = self._config.peticoes_por_onda
        for pedido in candidatos:
            situacao = andamento.de(numero, pedido.id)
            if situacao.aberto or not andamento.falta(numero, pedido.id):
                continue
            nome = f"{'r_' if situacao.ruins else ''}p{numero}_{pedido.id}"
            lista = reenvios if situacao.ruins else novos
            if len(lista) < limite:
                pronto = pedido.model_copy(update={"custom_id": nome})
                pior_caso = self._pior_caso(pronto, modo)
                lista.append(pronto.model_copy(update={"pior_caso": pior_caso}))
        return (reenvios + novos)[:limite]

    def _para_ler(self) -> Iterator[PedidoDaOnda]:
        for peticao in self._pedidas:
            yield PedidoDaOnda(
                custom_id="",
                id=peticao.id,
                lote=peticao.lote,
                tipo=peticao.tipo,
                leitura=1,
                sha256=peticao.sha256,
                material=Material(
                    peticao=peticao.texto, ficha=peticao.ficha, normas=peticao.normas
                ),
                problemas=None,
                numeros=[],
                pior_caso=0,
            )

    def _para_confirmar(self, andamento: Andamento) -> Iterator[PedidoDaOnda]:
        posicao = {p.id: n for n, p in enumerate(self._pedidas)}
        dos_pedidos = [p for p in andamento.lidas(1) if p.lote in self._lotes]
        lidas = sorted(dos_pedidos, key=lambda p: (posicao.get(p.id, len(posicao)), p.id))
        for lida in lidas:
            problemas = self._problemas_de(lida)
            numeros = [
                n
                for n, p in enumerate(problemas)
                if p.gravidade != "leve" and trecho_existe(p.trecho, lida.material)
            ]
            if numeros:
                texto = "\n\n".join(
                    f"{n}. Item: {p.item}. Onde: {p.onde}.\nTrecho: {p.trecho}\n"
                    f"Problema: {p.problema}\nCorreção proposta: {p.correcao}"
                    for n, p in enumerate((problemas[n] for n in numeros), start=1)
                )
                yield lida.model_copy(update={"leitura": 2, "problemas": texto, "numeros": numeros})

    # --- envio ----------------------------------------------------------------------------

    def _preparar(self, modo: Literal["comum", "lote"], pedidos: list[PedidoDaOnda]) -> Onda:
        onda = Onda(
            numero=max((o.numero for o in self._ondas), default=0) + 1,
            modo=modo,
            leitura=pedidos[0].leitura,
            estado="preparada",
            preparada_em=self._relogio(),
            lote_id=None,
            pedidos=pedidos,
            resultados={},
        )
        self._registro.gravar_onda(onda)
        self._ondas.append(onda)
        return onda

    def _mudar(self, onda: Onda, **mudancas: Any) -> Onda:
        nova = onda.model_copy(update=mudancas)
        self._registro.gravar_onda(nova)
        self._ondas[self._ondas.index(onda)] = nova
        return nova

    def _instrucao(self, pedido: PedidoDaOnda) -> str:
        hoje = self._relogio().astimezone().strftime("%d/%m/%Y")
        return self._instrucoes[pedido.leitura].replace("{hoje}", hoje)

    def _parametros(self, pedido: PedidoDaOnda) -> dict[str, Any]:
        return self._api.parametros(pedido, self._instrucao(pedido))

    def _testar_o_formato(self) -> None:
        """Três petições de grupos diferentes, uma a uma, antes da primeira onda."""
        quantas = self._config.peticoes_do_teste
        while True:
            boas = sum(o.modo == "comum" and "ok" in o.resultados.values() for o in self._ondas)
            houve_onda = any(o.modo == "lote" and o.lote_id for o in self._ondas)
            if houve_onda or boas >= quantas or not (fila := self._fila(1, "comum")):
                return
            area = {p.id: p.area for p in self._pedidas}
            testados = {
                leitura.grupo(p.tipo, area.get(p.id, ""))
                for o in self._ondas
                if o.modo == "comum" and "ok" in o.resultados.values()
                for p in o.pedidos
            }
            escolhido = self._de_outro_grupo(testados) or fila[0]
            if not self._que_cabem([escolhido], 1):
                self._parada = "Nem o teste do formato cabe no limite de gasto."
                return
            self._testar_um(escolhido)
            if self._parada:
                return

    def _de_outro_grupo(self, testados: set[int]) -> PedidoDaOnda | None:
        andamento = Andamento(self._ondas)
        for pedido, peticao in zip(self._para_ler(), self._pedidas, strict=True):
            if leitura.grupo(peticao.tipo, peticao.area) in testados:
                continue
            situacao = andamento.de(1, peticao.id)
            if andamento.falta(1, peticao.id) and not situacao.aberto:
                nome = f"{'r_' if situacao.ruins else ''}p1_{peticao.id}"
                pronto = pedido.model_copy(update={"custom_id": nome})
                return pronto.model_copy(update={"pior_caso": self._pior_caso(pronto, "comum")})
        return None

    def _testar_um(self, pedido: PedidoDaOnda) -> None:
        onda = self._preparar("comum", [pedido])
        try:
            mensagem = self._api.enviar_comum(self._parametros(pedido))
        except Parada as parada:
            self._mudar(onda, estado="nao_enviada")
            self._parada = f"Falhou o teste do formato. {parada}"
            return
        except Passageiro as erro:
            self._interromper(onda)
            self._parada = f"Falhou o teste do formato: a API ou a rede não respondeu ({erro})."
            return
        desfecho = self._guardar(
            onda, Recebido(pedido.custom_id, "succeeded", mensagem, None, None)
        )
        self._mudar(onda, estado="recolhida", resultados={pedido.custom_id: desfecho})
        self._relatar()
        self._linha(f"teste do formato, {pedido.id}")
        if desfecho != "ok":
            self._parada = (
                f"Falhou o teste do formato: a resposta da petição {pedido.id} veio "
                f"{desfecho.replace('_', ' ')}. Nenhuma onda foi enviada."
            )

    def _interromper(self, onda: Onda) -> None:
        """Pedido comum sem resposta: não há como recolher, e o pior caso fica reservado."""
        self._mudar(onda, estado="interrompida")

    def _abrir_ondas(self) -> None:
        while not self._parada and len(self._abertas()) < self._config.ondas_abertas:
            numero: Literal[1, 2] = 1
            fila = [] if 1 in self._encerradas else self._fila(1)
            if not fila:
                if any(onda.leitura == 1 for onda in self._abertas()) or 2 in self._encerradas:
                    return
                numero, fila = 2, self._fila(2)
                if not fila:
                    return
            cabem = self._que_cabem(fila, numero)
            if cabem:
                onda = self._preparar("lote", cabem)
                if not self._enviar(onda):
                    return
            elif self._abertas():
                return  # o que está aberto pode custar menos que o pior caso
            else:
                self._encerradas.add(numero)
                self._avisar(
                    f"A {NOME_DA_LEITURA[numero]} parou antes do fim: "
                    "o que falta não cabe no limite de gasto."
                )

    def _enviar(self, onda: Onda) -> bool:
        """Falso quando não há certeza de que a onda chegou."""
        pedidos = [(p.custom_id, self._parametros(p)) for p in onda.pedidos]
        try:
            lote_id = self._api.criar_lote(pedidos)
        except Parada as parada:
            self._mudar(onda, estado="nao_enviada")
            self._parada = str(parada)
            return False
        except Passageiro:
            self._mostrar("A API ou a rede não respondeu ao envio. Confiro no próximo minuto.")
            return False
        self._mudar(onda, estado="enviada", lote_id=lote_id)
        self._linha(
            f"onda {onda.numero} enviada ({NOME_DA_LEITURA[onda.leitura]}, "
            f"{len(onda.pedidos)} petições)"
        )
        return True

    def _acertar_preparada(self) -> bool:
        """A onda gravada e sem identificador: já está na API ou ainda não foi?"""
        onda = next((o for o in self._ondas if o.estado == "preparada"), None)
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
        conhecidos = {o.lote_id for o in self._ondas}
        achados = [
            lote
            for lote in lotes
            if lote.id not in conhecidos
            and not lote.cancelado
            and lote.pedidos == len(onda.pedidos)
        ]
        if len(achados) > 1:
            raise Parada(
                f"A onda {onda.numero} pode ter sido enviada, e a API tem mais de um lote que "
                f"serve ({', '.join(lote.id for lote in achados)}). Cancele no site da API os "
                "que sobram e rode o mesmo comando."
            )
        if achados:
            self._mudar(onda, estado="enviada", lote_id=achados[0].id)
            self._mostrar(f"A onda {onda.numero} já estava na API. Continuo dela.")
            return True
        # A onda pode ser de outro comando, com outros lotes e outro limite.
        dos_pedidos = all(p.lote in self._lotes for p in onda.pedidos)
        if self._parada or not dos_pedidos or self._folga(onda.leitura) < 0:
            self._mudar(onda, estado="nao_enviada")
            return True
        return self._enviar(onda)

    # --- recolhimento ---------------------------------------------------------------------

    def _recolher(self) -> None:
        for onda in [o for o in self._ondas if o.estado == "enviada"]:
            assert onda.lote_id is not None
            try:
                if not self._api.consultar(onda.lote_id).terminado:
                    continue
                resultados = self._receber(onda, onda.lote_id)
            except Passageiro:
                continue
            self._mudar(onda, estado="recolhida", resultados=resultados)
            self._relatar()
            self._linha(f"onda {onda.numero} recolhida ({NOME_DA_LEITURA[onda.leitura]})")

    def _receber(self, onda: Onda, lote_id: str) -> dict[str, Desfecho]:
        nomes = {p.custom_id for p in onda.pedidos}
        resultados: dict[str, Desfecho] = {}
        for recebido in self._api.resultados(lote_id):
            if recebido.custom_id not in nomes:
                raise Parada(f"O lote {lote_id} da API não é o da onda {onda.numero}.")
            resultados[recebido.custom_id] = self._guardar(onda, recebido)
        for nome in nomes - set(resultados):
            resultados[nome] = "erro"
        return resultados

    def _guardar(self, onda: Onda, recebido: Recebido) -> Desfecho:
        """Guarda a resposta como chegou e anota o gasto uma vez só."""
        if recebido.tipo == "expired":
            return "expirada"
        if recebido.tipo == "canceled":
            return "cancelada"
        if recebido.mensagem is None:
            if recebido.parada:
                self._parada = recebido.parada
                return "devolvida"
            self._mostrar(f"{recebido.custom_id}: a API devolveu erro ({recebido.erro}).")
            return "erro"
        mensagem = recebido.mensagem
        self._registro.gravar_resposta(recebido.custom_id, mensagem)
        ja_anotado = any(
            g.custom_id == recebido.custom_id and g.onda == onda.numero for g in self._gastos
        )
        if not ja_anotado:
            uso = mensagem["usage"]
            entrada = (
                uso["input_tokens"]
                + (uso.get("cache_creation_input_tokens") or 0)
                + (uso.get("cache_read_input_tokens") or 0)
            )
            preco_entrada, preco_saida = self._precos(onda.modo)
            gasto = Gasto(
                custom_id=recebido.custom_id,
                onda=onda.numero,
                modo=onda.modo,
                leitura=onda.leitura,
                entrada=entrada,
                saida=uso["output_tokens"],
                custo_milionesimos=entrada * preco_entrada + uso["output_tokens"] * preco_saida,
                momento=self._relogio(),
            )
            self._registro.anotar_gasto(gasto)
            self._gastos.append(gasto)
        pedido = next(p for p in onda.pedidos if p.custom_id == recebido.custom_id)
        return _desfecho(mensagem, pedido)
