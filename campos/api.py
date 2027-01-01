"""O envio à API, no desenho do brief 053: reserva o pior caso, recolhe depois de uma queda e
não paga duas vezes (brief 060, seção 7).

É o único arquivo desta pasta que fala com a API da Claude, pelo cliente de
`revisao_lotes/api.py`, e o único que grava, só dentro de `saida/campos/`.
"""

from __future__ import annotations

import contextlib
import datetime
import fcntl
import json
import math
import os
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
from typing import Any

import anthropic
from pydantic import BaseModel, ValidationError

from campos.candidatos import Buscador
from campos.formatos import (
    Config,
    Desfecho,
    Equivalencia,
    Gasto,
    ItemDoPedido,
    Mapa,
    NomeDoModelo,
    Onda,
    Passo,
    PedidoGuardado,
    RespostaDosMapas,
    RespostaDosNomes,
    Tarefa,
)
from campos.mapa import impressao
from fabrica.comum import cerca
from fabrica.comum.formatos import ConfigModelos, PrecoModeloComFaixa
from revisao_lotes.api import Api, Parada, Passageiro, Recebido, montar_cliente

__all__ = ["ApiDosCampos", "Envio", "Montador", "Registro", "montar_cliente"]

PASTA = "saida/campos"
MILHAO = 1_000_000
# O relógio do Mac pode estar adiantado em relação ao da API.
FOLGA_DO_RELOGIO = datetime.timedelta(minutes=2)
INSTRUCOES = Path(__file__).with_name("instrucoes")
FORMATOS: dict[bool, type[BaseModel]] = {True: RespostaDosNomes, False: RespostaDosMapas}


class ApiDosCampos(Api):
    """O cliente do brief 053, só com o que serve a qualquer lote de pedidos."""

    def __init__(self, cliente: Any) -> None:
        self._cliente = cliente
        self._sem_repetir = cliente.with_options(max_retries=0)


# --- o pedido e o preço -----------------------------------------------------------------------


class Montador:
    def __init__(self, config: Config, modelos: ConfigModelos) -> None:
        self._config = config
        self._modelos = {"haiku": modelos.haiku, "sonnet": modelos.sonnet}
        self._cabe_no_preco = modelos.haiku.limite_entrada_tokens_do_preco
        self._fixos: dict[bool, tuple[str, dict[str, Any]]] = {
            nomes: (
                (INSTRUCOES / arquivo).read_text("utf-8"),
                anthropic.transform_schema(FORMATOS[nomes]),
            )
            for nomes, arquivo in ((True, "equivaler.md"), (False, "mapear.md"))
        }

    def custo(self, modelo: NomeDoModelo, entrada: int, saida: int) -> int:
        """Em milionésimos de dólar, no preço do envio em lote."""
        m = self._modelos[modelo]
        precos = m.preco_entrada_centavos_por_milhao, m.preco_saida_centavos_por_milhao
        if isinstance(m, PrecoModeloComFaixa) and entrada > m.limite_entrada_tokens_do_preco:
            precos = (
                m.preco_entrada_acima_do_limite_centavos_por_milhao,
                m.preco_saida_acima_do_limite_centavos_por_milhao,
            )
        cheio = Fraction(entrada * precos[0] + saida * precos[1], 100)
        return math.ceil(cheio * Fraction(str(self._config.fracao_do_preco_em_lote)))

    def receita(self, tarefa: Tarefa, modelo: NomeDoModelo) -> str:
        """Muda quando muda o que se pede: aí o que ficou pendente pode ir de novo."""
        instrucao, esquema = self._fixos[tarefa == "equivalencias"]
        fixo = [instrucao, esquema, self._modelos[modelo].id]
        fixo.append(self._config.modelos[modelo].esforco)
        if tarefa != "equivalencias":
            fixo.append(str(Buscador.regra))  # brief 061
        return impressao(json.dumps(fixo, ensure_ascii=False, sort_keys=True))[:16]

    def _teto(self, tarefa: Tarefa, modelo: NomeDoModelo, itens: Sequence[ItemDoPedido]) -> int:
        c = self._config.modelos[modelo]
        if tarefa == "equivalencias":
            teto = c.teto_fixo + self._config.teto_por_nome * len(itens)
        else:
            candidatos = sum(len(i.candidatos) for i in itens)
            teto = c.teto_fixo + c.teto_por_peticao * len(itens) + c.teto_por_candidato * candidatos
        return min(teto, c.teto_de_saida_maximo)

    def _caracteres(self, tarefa: Tarefa, textos: Sequence[str]) -> int:
        instrucao, esquema = self._fixos[tarefa == "equivalencias"]
        fixo = len(instrucao) + len(json.dumps(esquema, ensure_ascii=False))
        return fixo + sum(map(len, textos))

    def pior_caso(
        self,
        tarefa: Tarefa,
        modelo: NomeDoModelo,
        itens: Sequence[ItemDoPedido],
        textos: Sequence[str],
    ) -> int:
        entrada = self.entrada_maxima(tarefa, textos)
        return self.custo(modelo, entrada, self._teto(tarefa, modelo, itens))

    def cabe(self, tarefa: Tarefa, textos: Sequence[str]) -> bool:
        """Acima de um tamanho, o Haiku cobra mais por tudo o que está no pedido."""
        return self.entrada_maxima(tarefa, textos) <= self._cabe_no_preco

    def entrada_maxima(self, tarefa: Tarefa, textos: Sequence[str]) -> int:
        return math.ceil(
            self._caracteres(tarefa, textos) / self._config.caracteres_por_token_minimo
        )

    def provavel(
        self,
        tarefa: Tarefa,
        modelo: NomeDoModelo,
        itens: Sequence[ItemDoPedido],
        textos: Sequence[str],
    ) -> int:
        c = self._config.modelos[modelo]
        entrada = self._caracteres(tarefa, textos) / self._config.caracteres_por_token_provavel
        if tarefa == "equivalencias":
            saida = c.saida_provavel_fixa + self._config.saida_provavel_por_nome * len(itens)
        else:
            candidatos = sum(len(i.candidatos) for i in itens)
            saida = (
                c.saida_provavel_fixa
                + c.saida_provavel_por_peticao * len(itens)
                + c.saida_provavel_por_candidato * candidatos
            )
        return self.custo(modelo, math.ceil(entrada), saida)

    def pedido(
        self,
        tarefa: Tarefa,
        modelo: NomeDoModelo,
        itens: Sequence[ItemDoPedido],
        textos: Sequence[str],
    ) -> PedidoGuardado:
        instrucao, esquema = self._fixos[tarefa == "equivalencias"]
        parametros = {
            "model": self._modelos[modelo].id,
            "max_tokens": self._teto(tarefa, modelo, itens),
            "messages": [
                {
                    "role": "user",
                    "content": [{"type": "text", "text": t} for t in (instrucao, *textos)],
                }
            ],
            "output_config": {
                "effort": self._config.modelos[modelo].esforco,
                "format": {"type": "json_schema", "schema": esquema},
            },
        }
        return PedidoGuardado(
            custom_id="",
            tarefa=tarefa,
            modelo=modelo,
            receita=self.receita(tarefa, modelo),
            itens=list(itens),
            parametros=parametros,
            pior_caso=self.pior_caso(tarefa, modelo, itens, textos),
        )


def ler_resposta[M: BaseModel](mensagem: dict[str, Any], formato: type[M]) -> M | str:
    """A resposta no formato ou, em palavras, por que ela não serve."""
    parada = mensagem["stop_reason"]
    if parada == "refusal":
        return "o modelo recusou o pedido"
    if parada in ("max_tokens", "model_context_window_exceeded"):
        return "a resposta veio cortada"
    texto = "".join(b["text"] for b in mensagem["content"] if b["type"] == "text")
    if parada != "end_turn" or cerca.tem_marca(texto):
        return "a resposta veio fora do formato"
    try:
        return formato.model_validate_json(texto)
    except ValidationError:
        return "a resposta veio fora do formato"


# --- os arquivos ------------------------------------------------------------------------------


class JaRodando(Exception):
    """Outro terminal está com o programa aberto."""


class Registro:
    """O único lugar que grava, e só dentro de `saida/campos/`. Tudo é só acrescentado, menos o
    `relatorio.md`, refeito a cada vez."""

    def __init__(self, raiz: Path) -> None:
        self.pasta = (raiz / PASTA).resolve()

    @contextlib.contextmanager
    def trava(self) -> Iterator[None]:
        self.pasta.mkdir(parents=True, exist_ok=True)
        with (self.pasta / ".trava").open("w") as arquivo:
            try:
                fcntl.flock(arquivo, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                raise JaRodando from None
            yield

    def _caminho(self, relativo: str) -> Path:
        caminho = (self.pasta / relativo).resolve()
        if self.pasta not in caminho.parents:
            raise ValueError(f"{relativo}: gravação fora de {PASTA}/")
        caminho.parent.mkdir(parents=True, exist_ok=True)
        return caminho

    def _gravar(self, caminho: Path, texto: str) -> None:
        temporario = caminho.with_name(f".{caminho.name}.tmp")
        with temporario.open("w", encoding="utf-8", newline="") as arquivo:
            arquivo.write(texto)
            arquivo.flush()
            os.fsync(arquivo.fileno())
        os.replace(temporario, caminho)

    def gravar_novo(self, relativo: str, texto: str) -> Path:
        """Arquivo que já existe não muda: o igual serve, o diferente é erro."""
        caminho = self._caminho(relativo)
        if not caminho.exists():
            self._gravar(caminho, texto)
        elif caminho.read_text("utf-8") != texto:
            raise ValueError(f"{relativo}: já existe, com outro conteúdo")
        return caminho

    def regravar_relatorio(self, texto: str) -> Path:
        caminho = self._caminho("relatorio.md")
        self._gravar(caminho, texto)
        return caminho

    def acrescentar(self, relativo: str, linhas: Sequence[BaseModel]) -> None:
        if not linhas:
            return
        with self._caminho(relativo).open("ab+") as arquivo:
            if arquivo.tell():
                arquivo.seek(-1, os.SEEK_END)
                if arquivo.read(1) != b"\n":  # uma queda deixou a linha pela metade
                    arquivo.write(b"\n")
            for linha in linhas:
                arquivo.write(linha.model_dump_json().encode("utf-8") + b"\n")
            arquivo.flush()
            os.fsync(arquivo.fileno())

    def _linhas[M: BaseModel](self, relativo: str, formato: type[M]) -> list[M]:
        caminho = self.pasta / relativo
        if not caminho.exists():
            return []
        lidas: list[M] = []
        for linha in caminho.read_bytes().splitlines():
            # A linha pela metade é a de uma queda: a onda é recolhida e anotada de novo.
            with contextlib.suppress(ValidationError):
                lidas.append(formato.model_validate_json(linha))
        return lidas

    def ondas(self) -> list[Onda]:
        arquivos = sorted((self.pasta / "pedidos").glob("onda_*.json"))
        return [Onda.model_validate_json(a.read_bytes()) for a in arquivos]

    def passos(self) -> list[Passo]:
        return self._linhas("pedidos/andamento.jsonl", Passo)

    def gastos(self) -> list[Gasto]:
        return self._linhas("gasto.jsonl", Gasto)

    def mapas(self) -> list[Mapa]:
        return self._linhas("mapas.jsonl", Mapa)

    def equivalencias(self) -> list[Equivalencia]:
        return self._linhas("equivalencias.jsonl", Equivalencia)

    def _da_resposta(self, custom_id: str) -> Path:
        return self.pasta / "respostas" / f"{custom_id}.json"

    def tem_resposta(self, custom_id: str) -> bool:
        return self._da_resposta(custom_id).exists()

    def resposta(self, custom_id: str) -> dict[str, Any]:
        lida: dict[str, Any] = json.loads(self._da_resposta(custom_id).read_text("utf-8"))
        return lida


# --- as ondas ---------------------------------------------------------------------------------


@dataclass(frozen=True)
class Tentativa:
    pedido: PedidoGuardado
    desfecho: Desfecho


class Andamento:
    """O que já foi enviado e o que voltou, sempre a partir dos arquivos."""

    def __init__(self, registro: Registro) -> None:
        self.ondas = registro.ondas()
        self.passos: dict[int, Passo] = {p.onda: p for p in registro.passos()}
        self.gastos = registro.gastos()

    def abertas(self) -> list[Onda]:
        return [o for o in self.ondas if self.preparada(o) or self.passos[o.numero].lote_aberto]

    def preparada(self, onda: Onda) -> bool:
        return onda.numero not in self.passos

    def em_aberto(self) -> set[tuple[Tarefa, str, str]]:
        """(tarefa, modelo, petição ou nome) que estão na API agora."""
        return {
            (p.tarefa, p.modelo, i.id) for o in self.abertas() for p in o.pedidos for i in p.itens
        }

    def tentativas(self) -> dict[tuple[str, str, str], list[Tentativa]]:
        """(receita, petição ou nome, impressão do texto) → as respostas, na ordem."""
        feitas: dict[tuple[str, str, str], list[Tentativa]] = {}
        for onda in self.ondas:
            passo = self.passos.get(onda.numero)
            if passo is None or passo.estado != "recolhida":
                continue
            for pedido in onda.pedidos:
                desfechos = passo.desfechos.get(pedido.custom_id, {})
                for item in pedido.itens:
                    desfecho = desfechos.get(item.id)
                    if desfecho is not None and desfecho.respondido:
                        chave = (f"{pedido.tarefa}:{pedido.receita}", item.id, item.sha256)
                        feitas.setdefault(chave, []).append(Tentativa(pedido, desfecho))
        return feitas

    def gasto(self) -> int:
        return sum(g.custo_milionesimos for g in self.gastos)

    def em_risco(self) -> int:
        return sum(p.pior_caso for o in self.abertas() for p in o.pedidos)


Fila = Callable[[], list[PedidoGuardado]]
Receber = Callable[[PedidoGuardado, dict[str, Any]], dict[str, Desfecho]]


class Envio:
    def __init__(
        self,
        registro: Registro,
        api: ApiDosCampos,
        montador: Montador,
        config: Config,
        relogio: Callable[[], datetime.datetime],
        dormir: Callable[[float], None],
        mostrar: Callable[[str], None],
        receber: Receber,
    ) -> None:
        self._registro = registro
        self._api = api
        self._montador = montador
        self._config = config
        self._relogio = relogio
        self._dormir = dormir
        self._mostrar = mostrar
        self._receber = receber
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

    def _anotar(self, passo: Passo) -> None:
        self._registro.acrescentar("pedidos/andamento.jsonl", [passo])
        self.andamento.passos[passo.onda] = passo

    def _passo(self, onda: Onda, estado: str, **mais: Any) -> None:
        dados = {"onda": onda.numero, "estado": estado, "lote_id": None, "desfechos": {}} | mais
        self._anotar(Passo.model_validate(dados | {"momento": self._relogio()}))

    def _abrir(self, fila: Fila) -> None:
        while self._parada is None and len(self.andamento.abertas()) < self._config.ondas_abertas:
            pedidos = fila()
            if not pedidos:
                return
            folga, cabem = self.folga(), 0
            for pedido in pedidos[: self._config.pedidos_por_onda]:
                folga -= pedido.pior_caso
                if folga < 0:
                    break
                cabem += 1
            if not cabem:
                # O que está aberto pode custar menos do que o pior caso.
                self.passou_do_limite = not self.andamento.abertas()
                return
            if not self._enviar(self._preparar(pedidos[:cabem])):
                return

    def _preparar(self, pedidos: Sequence[PedidoGuardado]) -> Onda:
        numero = max((o.numero for o in self.andamento.ondas), default=0) + 1
        onda = Onda(
            numero=numero,
            preparada_em=self._relogio(),
            pedidos=[
                p.model_copy(update={"custom_id": f"campos_{numero:04d}_{n:03d}"})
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
        itens = sum(len(p.itens) for p in onda.pedidos)
        o_que = "nomes de campo" if onda.pedidos[0].tarefa == "equivalencias" else "petições"
        self._linha(f"enviei {itens} {o_que}, em {len(onda.pedidos)} pedido(s)")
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

    def _da_onda(self, onda: Onda, lote_id: str) -> dict[str, dict[str, Desfecho]]:
        por_nome = {p.custom_id: p for p in onda.pedidos}
        desfechos = {}
        for recebido in self._api.resultados(lote_id):
            pedido = por_nome.get(recebido.custom_id)
            if pedido is None:
                raise Parada(f"O lote {lote_id} da API não é o da onda {onda.numero}.")
            desfechos[pedido.custom_id] = self._do_pedido(pedido, recebido)
        return desfechos

    def _do_pedido(self, pedido: PedidoGuardado, recebido: Recebido) -> dict[str, Desfecho]:
        """Guarda a resposta como chegou, anota o gasto uma vez só e entrega a quem confere."""
        if recebido.mensagem is None:
            erro = recebido.erro or ""
            if recebido.parada:
                self._parada = recebido.parada
            elif erro.startswith("invalid_request_error"):
                self._parada = f"A API recusou o pedido ({erro})."
            # O expirado, o cancelado e o que parou o programa voltam para a fila como estavam.
            contado = recebido.tipo == "errored" and self._parada is None
            motivo = f"a API devolveu erro ({erro})"
            return {i.id: Desfecho(motivo=motivo, respondido=contado) for i in pedido.itens}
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
                    pedido.modelo, entrada, uso["output_tokens"]
                ),
                momento=self._relogio(),
            )
            self._registro.acrescentar("gasto.jsonl", [gasto])
            self.andamento.gastos.append(gasto)
        return self._receber(pedido, mensagem)


def dolares(milionesimos: float, casas: int = 2) -> str:
    return f"US$ {milionesimos / MILHAO:,.{casas}f}".translate(str.maketrans(",.", ".,"))
