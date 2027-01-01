"""`python -m exportacao lista [--nova-versao]` (brief 050) e
`python -m exportacao classificar [--de …] [--amostra N] [--so-contar] [--refazer-falhas]` (brief
051) e `python -m exportacao exportar [--de …] [--peticoes …] [--lote-de-teste] [--so-conferir]`
(brief 052). Nenhum usa a API nem a internet; só `classificar` usa o modelo local, com a vez do
porteiro.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Callable, Sequence
from pathlib import Path

from exportacao import classificacao, exportar, lista
from exportacao.classificacao import DoBanco, Levantamento, Maquina, Parada, Perguntas, Respostas
from exportacao.componentes import ErroDosComponentes, ler_grupos
from exportacao.modelos import DADOS
from fabrica import acervo
from fabrica.__main__ import RAIZ, montar_servicos
from fabrica.comum.arquivos import Arquivos, ErroArquivo
from fabrica.estado import Servicos

NOMES = {acervo.BASE: "Base", acervo.LOTES: "Lotes", acervo.RODADAS: "Rodadas"}
TODAS = "todas"
ANDAMENTO_A_CADA = 50


# ---------------------------------------------------------------------------
# lista
# ---------------------------------------------------------------------------


def _lista(
    opcoes: argparse.Namespace, arquivos: Arquivos, mostrar: Callable[[str], None], pasta: Path
) -> int:
    try:
        gravada = lista.gravar(arquivos, opcoes.nova_versao, pasta)
    except (lista.ErroDaLista, ErroArquivo) as erro:
        mostrar(f"A lista não saiu: {erro}")
        return 1
    for linha in lista.resumo(gravada):
        mostrar(linha)
    mostrar(f"Arquivo: {arquivos.raiz / gravada.pasta / lista.ARQUIVO}")
    return 0


# ---------------------------------------------------------------------------
# classificar
# ---------------------------------------------------------------------------


def _tempo(segundos: float) -> str:
    minutos = round(segundos / 60)
    if minutos < 1:
        return "menos de 1 minuto"
    if minutos < 60:
        return f"cerca de {minutos} min"
    return f"cerca de {minutos // 60} h {minutos % 60:02d} min"


def _decimal(valor: float, casas: int) -> str:
    return f"{valor:.{casas}f}".replace(".", ",")


class Classificar:
    """O comando `classificar`: o que falta sai sempre da leitura do banco e do que já foi
    respondido, e rodar de novo continua de onde parou."""

    def __init__(
        self,
        opcoes: argparse.Namespace,
        servicos: Servicos,
        maquina: Maquina,
        mostrar: Callable[[str], None],
        perguntar: Callable[[str], str],
    ) -> None:
        self.opcoes, self.servicos, self.maquina = opcoes, servicos, maquina
        self.mostrar, self.perguntar = mostrar, perguntar
        self.perguntas: Perguntas = classificacao.ler_perguntas()
        self.respostas = Respostas(servicos.arquivos)
        banco = acervo.ler(servicos)
        grupos = ler_grupos(servicos.arquivos)
        self.origens = {o: classificacao.levantar(banco, o, grupos, self.perguntas) for o in NOMES}
        for aviso in [*banco.avisos, *(f"{id_} ficou de fora: {m}" for id_, m in banco.fora)]:
            mostrar(aviso)

    @property
    def _pedidas(self) -> list[str]:
        return list(NOMES) if self.opcoes.de == TODAS else [self.opcoes.de]

    def _escolhido(self) -> Levantamento:
        partes = [self.origens[o] for o in self._pedidas]
        return Levantamento(
            sum(x.peticoes for x in partes),
            sum(x.componentes for x in partes),
            sum(x.sem_codigo for x in partes),
            [p for x in partes for p in x.paragrafos],
        )

    def rodar(self) -> int:
        for origem in self._pedidas:
            self._contar(NOMES[origem], self.origens[origem])
        escolhido = self._escolhido()
        if len(self._pedidas) > 1:
            self._contar("Todas", escolhido)
        if self.opcoes.so_contar:
            return 0
        amostra: list[DoBanco] = []
        if self.opcoes.amostra:
            amostra = classificacao.escolher_amostra(escolhido.paragrafos, self.opcoes.amostra)
            escolhido = Levantamento(0, 0, 0, amostra)
        refazer = self.opcoes.refazer_falhas
        textos = (escolhido.falharam if refazer else escolhido.faltam)(self.respostas)
        if textos and not self.opcoes.amostra and not self._seguir(len(textos)):
            self.mostrar("Nada foi feito.")
            return 0
        if not self._perguntar_ao_modelo(textos):
            return 1
        falharam = len(escolhido.falharam(self.respostas))
        self.mostrar(f"Classificados agora: {len(textos)}. Falharam: {falharam}.")
        if falharam:
            self.mostrar("Para tentar de novo só os que falharam, acrescente --refazer-falhas.")
        if self.opcoes.amostra:
            self._gravar_amostra(amostra)
        return 0

    def _contar(self, nome: str, x: Levantamento) -> None:
        faltam, falharam = len(x.faltam(self.respostas)), len(x.falharam(self.respostas))
        respondidos = len(x.diferentes) - faltam - falharam
        self.mostrar(
            f"{nome}: {x.peticoes} petições, {x.componentes} componentes, "
            f"{len(x.paragrafos)} parágrafos, {len(x.diferentes)} textos diferentes."
        )
        self.mostrar(
            f"  Já têm resposta: {respondidos}. Falharam: {falharam}. Faltam: {faltam}, com "
            f"{2 * faltam} perguntas. Trechos sem código: {x.sem_codigo}."
        )

    def _seguir(self, quantos: int) -> bool:
        medido = self.respostas.segundos_por_paragrafo()
        previsto = f" Tempo previsto: {_tempo(medido * quantos)}." if medido is not None else ""
        self.mostrar(f"Vou classificar {quantos} parágrafos.{previsto}")
        return self.perguntar("Seguir? (s/n) ").strip().lower() in ("s", "sim")

    def _perguntar_ao_modelo(self, textos: Sequence[str]) -> bool:
        inicio = self.maquina.cronometro()

        def feito(quantos: int) -> None:
            if quantos % ANDAMENTO_A_CADA == 0 and quantos < len(textos):
                por_um = (self.maquina.cronometro() - inicio) / quantos
                resta = _tempo(por_um * (len(textos) - quantos))
                self.mostrar(f"{quantos} de {len(textos)}. Falta {resta}.")

        classificador = classificacao.Classificador(
            self.perguntas, self.respostas, self.servicos.relogio, self.maquina
        )
        try:
            classificador.rodar(textos, feito)
        except Parada as erro:
            self.mostrar(f"Parei: {erro}.")
        except KeyboardInterrupt:
            self.mostrar("Parei a pedido.")
        else:
            return True
        self.mostrar(f"O que foi respondido está gravado. Para continuar: {self._comando()}")
        return False

    def _comando(self) -> str:
        partes = ["uv run python -m exportacao classificar --de", self.opcoes.de]
        partes += ["--amostra", str(self.opcoes.amostra)] if self.opcoes.amostra else []
        return " ".join([*partes, *(["--refazer-falhas"] if self.opcoes.refazer_falhas else [])])

    def _gravar_amostra(self, amostra: Sequence[DoBanco]) -> None:
        agora = self.servicos.arquivos.relogio().astimezone()
        caminho = f"{classificacao.CLASSIFICACAO}/amostra_{agora.strftime('%Y%m%d-%H%M%S')}.md"
        self.servicos.arquivos.gravar_texto(caminho, self._em_markdown(amostra))
        self.mostrar(f"Amostra: {self.servicos.arquivos.raiz / caminho}")

    def _em_markdown(self, amostra: Sequence[DoBanco]) -> str:
        medido = self.respostas.segundos_por_paragrafo(p.chave for p in amostra)
        linhas = ["# Amostra da classificação dos parágrafos", ""]
        linhas.append(f"{len(amostra)} parágrafos. Modelo: {self.perguntas.config.modelo.nome}.")
        if medido is not None:
            linhas += ["", f"Tempo médio: {_decimal(medido, 1)} segundos por parágrafo.", ""]
            linhas += ["| Origem | Parágrafos que faltam | Tempo previsto |", "|---|---|---|"]
            for origem, nome in NOMES.items():
                faltam = len(self.origens[origem].faltam(self.respostas))
                tempo = _tempo(medido * faltam) if faltam else "nada a fazer"
                linhas.append(f"| {nome} | {faltam} | {tempo} |")
        for n, p in enumerate(amostra, 1):
            linhas += self._um_paragrafo(n, p)
        return "\n".join(linhas) + "\n"

    def _um_paragrafo(self, n: int, p: DoBanco) -> list[str]:
        x = self.respostas.da(p.chave)
        assert x is not None
        codigo = p.paragrafo.componente.codigo or p.paragrafo.componente.nome or "sem código"
        linhas = ["", f"## {n}. {p.peticao.id}, {codigo}", ""]
        linhas.append(f"- Tipo da petição: {p.peticao.tipo}")
        linhas.append(f"- Área da ficha: {p.peticao.area or 'não informada'}")
        if x.area is not None:
            linhas.append(
                f"- Área do parágrafo: {x.area.legal_category_2}; subárea: "
                f"{x.area.legal_category_3}; confiança: {_decimal(x.area.confidence, 2)}"
            )
        if x.assunto is not None:
            linhas.append(
                f"- Assunto: {x.assunto.descriptor}; confiança: {_decimal(x.assunto.confidence, 2)}"
            )
        if x.motivo:
            linhas.append(f"- **Falhou:** {x.motivo}")
        linhas += [f"- Tempo: {_decimal(x.segundos, 1)} s", ""]
        return linhas + [f"> {linha}".rstrip() for linha in p.texto.split("\n")]


# ---------------------------------------------------------------------------
# O comando
# ---------------------------------------------------------------------------


def _quantos(texto: str) -> int:
    if not texto.isdigit() or int(texto) < 1:
        raise argparse.ArgumentTypeError("diga um número a partir de 1")
    return int(texto)


def _ids(texto: str) -> list[str]:
    return [x.strip() for x in texto.split(",") if x.strip()]


def _ler(argumentos: Sequence[str]) -> argparse.Namespace:
    leitor = argparse.ArgumentParser(
        prog="python -m exportacao", description="O que sai do pet_sint para outro programa."
    )
    comandos = leitor.add_subparsers(dest="comando", required=True)
    da_lista = comandos.add_parser("lista", help="a lista de componentes, para o pandora_96")
    da_lista.add_argument(
        "--nova-versao", action="store_true", help="grava o conteúdo que mudou, com o número novo"
    )
    classificar = comandos.add_parser(
        "classificar", help="a área e o assunto de cada parágrafo, com o modelo local"
    )
    classificar.add_argument("--de", choices=[*NOMES, TODAS], default=acervo.BASE)
    um_so = classificar.add_mutually_exclusive_group()
    um_so.add_argument("--amostra", type=_quantos, metavar="N", help="N parágrafos, para ler")
    um_so.add_argument("--so-contar", action="store_true", help="só conta; não usa o modelo")
    classificar.add_argument(
        "--refazer-falhas", action="store_true", help="pergunta de novo só pelos que falharam"
    )
    das_peticoes = comandos.add_parser(
        "exportar", help="as petições da base e dos lotes, para o pandora_96"
    )
    das_peticoes.add_argument("--de", choices=[acervo.BASE, acervo.LOTES, TODAS], default=TODAS)
    das_peticoes.add_argument(
        "--peticoes", type=_ids, default=[], metavar="ID,ID", help="só estas, como L06_081,b01_B02"
    )
    das_peticoes.add_argument(
        "--lote-de-teste", action="store_true", help="deixa sair a que espera leitura"
    )
    das_peticoes.add_argument(
        "--so-conferir", action="store_true", help="só diz o que sairia; não exporta"
    )
    return leitor.parse_args(argumentos)


def _exportar(
    opcoes: argparse.Namespace,
    servicos: Servicos,
    mostrar: Callable[[str], None],
    pasta_dos_dados: Path,
) -> int:
    try:
        return exportar.executar(
            servicos,
            opcoes.de,
            opcoes.peticoes,
            opcoes.lote_de_teste,
            opcoes.so_conferir,
            mostrar,
            pasta_dos_dados,
        )
    except (ErroArquivo, ErroDosComponentes, acervo.ErroAcervo) as erro:
        mostrar(f"Não deu para exportar: {erro}")
        return 1


def executar(
    argumentos: Sequence[str],
    arquivos: Arquivos,
    mostrar: Callable[[str], None],
    pasta_dos_dados: Path = DADOS,
    servicos: Servicos | None = None,
    maquina: Maquina | None = None,
    perguntar: Callable[[str], str] = input,
) -> int:
    opcoes = _ler(argumentos)
    if opcoes.comando == "lista":
        return _lista(opcoes, arquivos, mostrar, pasta_dos_dados)
    if opcoes.comando == "exportar":
        return _exportar(
            opcoes, servicos or montar_servicos(arquivos.raiz), mostrar, pasta_dos_dados
        )
    try:
        pronto = Classificar(
            opcoes,
            servicos or montar_servicos(arquivos.raiz),
            maquina or Maquina(),
            mostrar,
            perguntar,
        )
        return pronto.rodar()
    except (ErroArquivo, ErroDosComponentes) as erro:
        mostrar(f"Não deu para classificar: {erro}")
        return 1


def _perguntar(texto: str) -> str:
    try:
        return input(texto)
    except EOFError:
        return "n"


def main(argumentos: Sequence[str]) -> int:
    servicos = montar_servicos(RAIZ)
    return executar(
        argumentos,
        servicos.arquivos,
        lambda x: print(x, flush=True),
        servicos=servicos,
        perguntar=_perguntar,
    )


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
