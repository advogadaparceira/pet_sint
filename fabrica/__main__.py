"""Ponto de entrada único: `python -m fabrica <comando>` (ARQUITETURA §8).

Não tem lógica de etapa. `montar_servicos(raiz)` monta os serviços de verdade
(registro de decisão 002, item 2); `executar(argumentos, servicos, ler_linha)`
roda um comando com os serviços recebidos; `main()` só chama as duas.
Cada brief que cria um comando acrescenta a sua linha em `COMANDOS`, e cada
brief que constrói uma etapa a acrescenta em `ETAPAS`, na ordem do fluxo.
"""

from __future__ import annotations

import datetime
import os
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

import anthropic

from fabrica import (
    base,
    elementos,
    enderecamento,
    erros_plantados,
    estado,
    estruturas,
    fichas,
    guardrails,
    publicacao,
    redacao,
    relatorios,
    revisao,
    revisao_fabrica,
    revisao_trechos,
    sugestao_elemento,
    teste_conferentes,
    variantes,
)
from fabrica.comum import config
from fabrica.comum.api_claude import ApiClaude, ErroApi
from fabrica.comum.arquivos import Arquivos, ComandoRodando, PastaDeLeitura
from fabrica.comum.congelamento import ErroCongelamento
from fabrica.comum.gasto import ControleGasto
from fabrica.comum.modelo_local import ModeloLocal
from fabrica.comum.registro import Registro
from fabrica.conferencia import checklist, decisao, desempate, extracao, local, regras, semelhanca
from fabrica.estado import Servicos
from fabrica.interface import servidor

RAIZ = Path(__file__).resolve().parent.parent
VARIAVEL_DA_CHAVE = "ANTHROPIC_API_KEY"

LerLinha = Callable[[str], str]
Comando = Callable[[Sequence[str], Servicos, LerLinha], int]

# A ordem das etapas do fluxo das peças (registro de decisão 002, item 5). A parte da
# conferência (de extração a decisão) é a única ordem da conferência (brief 018).
ETAPAS: list[Any] = [
    fichas.EtapaFicha(),
    fichas.EtapaRetorno(),
    redacao.EtapaRedacao(),
    extracao.EtapaExtracao(),
    regras.EtapaProgramas(),
    checklist.EtapaChecklist(),
    local.EtapaLocal(),
    desempate.EtapaDesempate(),
    semelhanca.EtapaSemelhanca(),
    decisao.EtapaDecisao(),
]


def _agora() -> datetime.datetime:
    return datetime.datetime.now(datetime.UTC)


def montar_servicos(raiz: Path) -> Servicos:
    """Monta os três clientes e os demais serviços. A chave só passa pela memória."""
    arquivos = Arquivos(raiz, relogio=_agora)
    lida = config.carregar(arquivos)
    registro = Registro(arquivos)
    gasto = ControleGasto(lida, registro, relogio=_agora)
    chave = os.environ.get(VARIAVEL_DA_CHAVE)
    api: ApiClaude | None = None
    if chave:
        # As novas tentativas são só as de api_claude.py (30, 120 e 480 segundos).
        cliente = anthropic.Anthropic(api_key=chave, max_retries=0)
        api = ApiClaude(cliente, lida, arquivos, registro, gasto, relogio=_agora)
    return Servicos(
        api_claude=api,
        modelo_local=ModeloLocal(lida, arquivos, registro, relogio=_agora),
        arquivos=arquivos,
        config=lida,
        registro=registro,
        gasto=gasto,
        relogio=_agora,
        modo_teste=False,
        lotes=PastaDeLeitura(Path(lida.geral.acervo.pasta_dos_lotes)),  # brief 054
    )


def avisar(linha: str) -> None:
    """Uma linha por passo, escrita na hora, mesmo com a saída num cano (brief 030)."""
    print(linha, flush=True)


def comando_avancar(argumentos: Sequence[str], servicos: Servicos, ler_linha: LerLinha) -> int:
    """Leva cada peça à próxima etapa possível (ARQUITETURA §8)."""
    # A recusa da vez pelo porteiro e o digest valem por avancar (briefs 030 e 045).
    servicos.modelo_local.nova_consulta()
    try:
        fichas.repor_falhas_de_formato(servicos)
        resumo = estado.avancar(ETAPAS, servicos, avisar=avisar)
        # Brief 027: só o corte impede o banco e o teste; a rodada parada pelo
        # congelamento é pulada dentro de cada parte, e as outras seguem.
        for parte in ("banco", "teste"):
            if resumo.parada == "corte":
                break
            if parte == "banco":
                # Brief 021: as cópias do banco cujo pedido ao Opus `erros` gravou.
                outro = erros_plantados.coletar_banco(servicos, avisar=avisar)
            else:
                # Brief 022: as peças do teste dos conferentes, em modo de teste.
                outro = teste_conferentes.coletar(ETAPAS, servicos, avisar=avisar)
            resumo.passos += outro.passos
            if outro.parada == "corte" or resumo.parada is None:
                resumo.parada = outro.parada
            resumo.esperando += outro.esperando
            resumo.rodadas_paradas += [
                r for r in outro.rodadas_paradas if r not in resumo.rodadas_paradas
            ]
            resumo.alerta_de_gasto = resumo.alerta_de_gasto or outro.alerta_de_gasto
    except estado.ErroServicos as erro:
        print(f"avancar parou: {erro}", file=sys.stderr)
        return 2
    except ErroApi as erro:
        print(f"avancar parou: {erro}", file=sys.stderr)
        return 2
    print(f"avancar: {resumo.passos} passo(s).")
    if resumo.alerta_de_gasto:
        print("aviso: o gasto passou do alerta do gasto.toml (a rodada continua).")
    if resumo.esperando:
        print(f"esperando: {', '.join(resumo.esperando)}")
    local = servicos.modelo_local
    if local.recusa is not None:
        print(estado.aviso_sem_vez(local.recusa, local.recusadas), file=sys.stderr)
    for rodada in resumo.rodadas_paradas:
        print(
            f"parado: um arquivo congelado mudou desde a abertura da rodada {rodada} "
            "(ver ocorrencias.jsonl); as outras rodadas seguem.",
            file=sys.stderr,
        )
    if resumo.parada == "corte":
        print("parado: o próximo pedido passaria do corte de gasto.", file=sys.stderr)
        return 1
    if resumo.rodadas_paradas:
        return 1
    return 0


def comando_preparar(argumentos: Sequence[str], servicos: Servicos, ler_linha: LerLinha) -> int:
    """Valida `dados/` e grava a preparação, sem gastar API (brief 011)."""
    semente = estruturas.SEMENTE_DE_PROVA
    if argumentos:
        if len(argumentos) != 2 or argumentos[0] != "--semente" or not argumentos[1].isdigit():
            print("uso: python -m fabrica preparar [--semente N]", file=sys.stderr)
            return 2
        semente = int(argumentos[1])
    prep = estruturas.preparar(servicos.arquivos, servicos.config, semente)
    for linha in prep.linhas:
        if linha.startswith("- "):
            print(linha[2:])
    for problema in prep.problemas:
        print(f"falhou: {problema}", file=sys.stderr)
    if not prep.passou:
        # Brief 030: com falha, nada é gravado e a preparação anterior fica intacta.
        print(f"nada gravado: {estruturas.PASTA}/ ficou como estava", file=sys.stderr)
        return 1
    print(f"resumo em {estruturas.PASTA}/resumo.md")
    return 0


def _opcoes(argumentos: Sequence[str], aceitas: Sequence[str]) -> dict[str, str] | None:
    """Pares `--nome valor`; None se algo não estiver nesse formato."""
    if len(argumentos) % 2:
        return None
    lidas = dict(zip(argumentos[::2], argumentos[1::2], strict=True))
    if any(nome not in aceitas for nome in lidas) or len(lidas) * 2 != len(argumentos):
        return None
    return lidas


def _semente(opcoes: dict[str, str]) -> int | None | bool:
    texto = opcoes.get("--semente")
    if texto is None:
        return None
    return int(texto) if texto.isdigit() else False


def comando_ensaio(argumentos: Sequence[str], servicos: Servicos, ler_linha: LerLinha) -> int:
    """Abre a rodada de ensaio seguinte e grava uma ficha por tipo (brief 015);
    `ensaio --fechar <rodada>` confere e aprova o ensaio (brief 023)."""
    if argumentos[:1] == ["--fechar"]:
        return _fechar_ensaio(argumentos[1:], servicos)
    novo = "--novo" in argumentos
    resto = [a for a in argumentos if a != "--novo"]
    opcoes = _opcoes(resto, ["--semente"])
    semente = _semente(opcoes) if opcoes is not None else False
    if opcoes is None or semente is False or argumentos.count("--novo") > 1:
        print("uso: python -m fabrica ensaio [--novo] [--semente N]", file=sys.stderr)
        return 2
    try:
        rodada, pecas = fichas.abrir_ensaio(servicos, semente, novo=novo)
    except (fichas.ErroFichas, ErroCongelamento) as erro:
        print(f"ensaio não abriu: {erro}", file=sys.stderr)
        return 1
    print(f"ensaio {rodada}: {len(pecas)} pedido(s) de ficha gravado(s): {', '.join(pecas)}")
    _avisar_dos_guardrails(servicos)
    return 0


def _avisar_dos_guardrails(servicos: Servicos) -> None:
    """Brief 059: quantos ainda não valem. Não bloqueia."""
    if aviso := guardrails.aviso_de_espera(servicos.arquivos):
        print(f"aviso: {aviso}")


def _fechar_ensaio(argumentos: Sequence[str], servicos: Servicos) -> int:
    if len(argumentos) != 1:
        print("uso: python -m fabrica ensaio --fechar <rodada>", file=sys.stderr)
        return 2
    rodada = argumentos[0]
    fechamento = relatorios.fechar_ensaio(rodada, ETAPAS, servicos)
    for aviso in fechamento.avisos:
        print(f"aviso: {aviso}")
    if not fechamento.aprovado:
        for motivo in fechamento.motivos:
            print(f"ensaio reprovado: {motivo}", file=sys.stderr)
        return 1
    print(f"ensaio {rodada} aprovado; `fichas` já pode abrir a rodada do MVP.")
    return 0


def comando_relatorio(argumentos: Sequence[str], servicos: Servicos, ler_linha: LerLinha) -> int:
    """Grava o relatório da rodada; não regrava o que já existe (brief 023)."""
    opcoes = _opcoes(argumentos, ["--rodada"])
    if opcoes is None or "--rodada" not in opcoes:
        print("uso: python -m fabrica relatorio --rodada <rodada>", file=sys.stderr)
        return 2
    try:
        destino, agora = relatorios.gerar(opcoes["--rodada"], servicos)
    except relatorios.ErroRelatorio as erro:
        print(f"relatorio recusado: {erro}", file=sys.stderr)
        return 1
    if agora:
        print(f"relatório gravado em {destino}.")
    else:
        print(f"o relatório já existe em {destino}; ele não é regravado.")
    return 0


def comando_fichas(argumentos: Sequence[str], servicos: Servicos, ler_linha: LerLinha) -> int:
    """Sorteia as combinações e grava os pedidos de ficha do tipo (brief 015)."""
    opcoes = _opcoes(argumentos, ["--tipo", "--semente"])
    semente = _semente(opcoes) if opcoes is not None else False
    if opcoes is None or semente is False or "--tipo" not in opcoes:
        print("uso: python -m fabrica fichas --tipo <tipo> [--semente N]", file=sys.stderr)
        return 2
    try:
        rodada, pecas = fichas.abrir_fichas(servicos, opcoes["--tipo"], semente)
    except (fichas.ErroFichas, ErroCongelamento) as erro:
        print(f"fichas recusado: {erro}", file=sys.stderr)
        return 1
    print(f"rodada {rodada}: {len(pecas)} pedido(s) de ficha gravado(s).")
    _avisar_dos_guardrails(servicos)
    return 0


def comando_erros(argumentos: Sequence[str], servicos: Servicos, ler_linha: LerLinha) -> int:
    """Grava as cópias com erro das peças boas que ainda não as têm (brief 019)."""
    opcoes = _opcoes(argumentos, ["--rodada"])
    if opcoes is None or "--rodada" not in opcoes:
        print("uso: python -m fabrica erros --rodada <rodada>", file=sys.stderr)
        return 2
    try:
        gravadas = erros_plantados.gravar_copias(opcoes["--rodada"], servicos)
        banco = erros_plantados.gravar_banco(opcoes["--rodada"], servicos)
    except (erros_plantados.ErroErros, ErroCongelamento) as erro:
        print(f"erros recusado: {erro}", file=sys.stderr)
        return 1
    except estado.ErroServicos as erro:
        print(f"erros parou: {erro}", file=sys.stderr)
        return 2
    print(f"erros: {len(gravadas)} cópia(s) por programa gravada(s).")
    # Brief 021: as vagas do Opus; a coleta das respostas é do `avancar`.
    print(
        f"erros: plano {banco.situacao} ({banco.pecas_boas} peça(s) base), {banco.vagas} vaga(s) "
        f"do Opus: {banco.aceitas} aceita(s), {banco.pendentes} pendente(s), "
        f"{banco.perdidas} perdida(s), {banco.trocaram_de_tipo} trocou(aram) de tipo, "
        f"{banco.descartadas} descartada(s); {banco.pedidos_gravados} pedido(s) gravado(s)."
    )
    if banco.situacao == "inconclusivo":
        print("erros: menos peças boas que o mínimo do plano B: critério central inconclusivo.")
    if banco.pendentes and banco.pedidos_gravados:
        print("erros: rode `avancar` para coletar as respostas e depois `erros` de novo.")
    if banco.amostras is not None:
        print(f"erros: amostras sorteadas em {banco.amostras}.")
    if banco.parada == "congelamento":
        print("parado: um arquivo congelado mudou (ver ocorrencias.jsonl).", file=sys.stderr)
        return 1
    return 0


def comando_revisar(argumentos: Sequence[str], servicos: Servicos, ler_linha: LerLinha) -> int:
    """Única entrada das respostas do responsável (brief 020). Brief 046: abre a página de
    revisão no navegador, na rodada pedida (`bNN`, `eNN` ou `rNN`) ou, sem ela, na mais
    recente com algo a revisar; `--terminal` faz as perguntas dos cartões no Terminal."""
    uso = (
        "uso: python -m fabrica revisar [--rodada bNN|eNN|rNN]\n"
        "     python -m fabrica revisar --terminal\n"
        "     python -m fabrica revisar --resumo"
    )
    if list(argumentos) == ["--resumo"]:
        revisao.resumo(servicos)
        return 0
    if list(argumentos) == ["--terminal"]:
        revisao.revisar(servicos, ler_linha)
        return 0
    opcoes = _opcoes(argumentos, ["--rodada"]) if argumentos else {}
    if opcoes is None or (argumentos and "--rodada" not in opcoes):
        print(uso, file=sys.stderr)
        return 2
    try:
        rodada = opcoes.get("--rodada") or revisao_fabrica.rodada_inicial(servicos)
        if rodada is None:
            raise revisao_trechos.ErroRevisao("não há petição para revisar em nenhuma rodada")
        servidor.rodar(servicos, rodada, avisar=avisar)
    except revisao_trechos.ErroRevisao as erro:
        print(f"revisar recusado: {erro}", file=sys.stderr)
        return 2
    return 0


def comando_publicar(argumentos: Sequence[str], servicos: Servicos, ler_linha: LerLinha) -> int:
    """Monta o pacote das peças publicáveis da rodada (brief 020)."""
    opcoes = _opcoes(argumentos, ["--rodada"])
    if opcoes is None or "--rodada" not in opcoes:
        print("uso: python -m fabrica publicar --rodada <rodada>", file=sys.stderr)
        return 2
    recusadas: list[str] = []  # brief 047
    try:
        gravadas = publicacao.publicar(opcoes["--rodada"], servicos, recusadas.append)
    except (publicacao.ErroPublicacao, ErroCongelamento) as erro:
        print(f"publicar recusado: {erro}", file=sys.stderr)
        return 1
    print(f"publicar: {len(gravadas)} peça(s) no pacote.")
    for linha in recusadas:
        print(linha, file=sys.stderr)
    return 1 if recusadas else 0


def comando_testar(argumentos: Sequence[str], servicos: Servicos, ler_linha: LerLinha) -> int:
    """Teste dos conferentes, retomável (brief 022)."""
    opcoes = _opcoes(argumentos, ["--rodada"])
    if opcoes is None or "--rodada" not in opcoes:
        print("uso: python -m fabrica testar --rodada <rodada>", file=sys.stderr)
        return 2
    rodada = opcoes["--rodada"]
    try:
        situacao = teste_conferentes.testar(rodada, ETAPAS, servicos)
    except (teste_conferentes.ErroTeste, erros_plantados.ErroErros) as erro:
        print(f"testar recusado: {erro}", file=sys.stderr)
        return 1
    if situacao.recusa:
        for falta in situacao.recusa:
            print(f"testar recusado: {falta}", file=sys.stderr)
        return 1
    if situacao.faltam:
        print(
            f"testar: banco fechado; faltam {situacao.faltam} conferência(s) do teste. "
            "Rode `avancar` e depois `testar` de novo."
        )
        return 0
    r = situacao.resultado
    assert r is not None
    central = r.criterio_central
    print(f"testar: resultado em {situacao.relatorio}.")
    print(
        f"critério central: {central.sucessos} de {central.total} "
        f"({r.decisao_criterio_central}); sem o Opus: {r.sem_opus.sucessos} de {r.sem_opus.total}."
    )
    if r.banco.nao_confiavel:
        print("banco não confiável: o critério central é calculado, mas não decide.")
    if r.banco.filtrado_pelo_verificador:
        print("banco filtrado pelo verificador: a decisão de escalar registra a ressalva.")
    if r.dependente_do_opus:
        print("dependente do Opus: a taxa sem o Opus fica mais de 15 pontos abaixo.")
    return 0


def comando_base(argumentos: Sequence[str], servicos: Servicos, ler_linha: LerLinha) -> int:
    """Escreve e confere a base de petições-modelo, fora da esteira (brief 032);
    `--reprovar` retira do banco os exemplos de uma peça reprovada (brief 033);
    `--refazer` refaz as petições da lista "a refazer" numa rodada nova (brief 035);
    `--cobrir-variantes` monta e roda os casos que cobrem as variantes sem exemplo
    (brief 038); `--trocar-enderecamento` põe a fórmula do endereçamento nas petições já
    aprovadas de todas as rodadas, sem API (brief 043)."""
    if list(argumentos) == ["--trocar-enderecamento"]:
        return _trocar_enderecamento(servicos)
    refazer = "--refazer" in argumentos
    cobrir = "--cobrir-variantes" in argumentos
    resto = [a for a in argumentos if a not in ("--refazer", "--cobrir-variantes")]
    opcoes = _opcoes(resto, ["--rodada", "--casos", "--reprovar", "--motivo"])
    uso = (
        "uso: python -m fabrica base --rodada bNN [--casos B01,B11]\n"
        '     python -m fabrica base --rodada bNN --reprovar B03 --motivo "texto do motivo"\n'
        "     python -m fabrica base --rodada bNN --refazer\n"
        "     python -m fabrica base --rodada bNN --cobrir-variantes\n"
        "     python -m fabrica base --trocar-enderecamento"
    )
    if opcoes is None or "--rodada" not in opcoes:
        print(uso, file=sys.stderr)
        return 2
    if (refazer or cobrir) and (len(opcoes) > 1 or (refazer and cobrir)):
        print(uso, file=sys.stderr)
        return 2
    if "--reprovar" in opcoes or "--motivo" in opcoes:
        if "--casos" in opcoes or "--reprovar" not in opcoes or "--motivo" not in opcoes:
            print(uso, file=sys.stderr)
            return 2
        return _reprovar_base(opcoes, servicos)
    casos = opcoes["--casos"].split(",") if "--casos" in opcoes else None
    try:
        if cobrir:
            coberta = base.cobrir_variantes(
                opcoes["--rodada"],
                servicos,
                _confirmar_chamadas("base", ler_linha),
                avisar,
            )
            if coberta is None:
                print("base: nada foi pedido.", file=sys.stderr)
                return 1
            if coberta.fora_da_cobertura:
                print(
                    f"base: a cobertura da rodada {opcoes['--rodada']} já foi montada e não "
                    f"inclui {', '.join(coberta.fora_da_cobertura)} (variante aprovada depois, "
                    "ou tipo que ainda não tinha petição aprovada): use uma rodada nova."
                )
                if not coberta.desfechos and coberta.parada is None:
                    return 0
            if not coberta.desfechos and coberta.parada is None:
                print("base: nenhuma variante a cobrir com caso aprovado do mesmo tipo.")
                return 0
            execucao = coberta
        elif refazer:
            execucao = base.refazer(opcoes["--rodada"], servicos, avisar=avisar)
            if not execucao.desfechos and execucao.parada is None:
                print("base: nenhuma petição a refazer.")
                return 0
        else:
            execucao = base.rodar(opcoes["--rodada"], casos, servicos, avisar=avisar)
    except base.ErroBase as erro:
        print(f"base recusado: {erro}", file=sys.stderr)
        print(uso, file=sys.stderr)
        return 2
    except ErroApi as erro:
        print(f"base parou: {erro}", file=sys.stderr)
        return 2
    if execucao.parada is not None:
        print(
            f"parado ({execucao.parada}): rode o mesmo comando de novo para retomar; "
            "o que já foi feito não é pedido de novo.",
            file=sys.stderr,
        )
        return 1
    aprovadas = sum(d.situacao == "aprovada" for d in execucao.desfechos.values())
    print(f"base: {aprovadas} aprovada(s) de {len(execucao.desfechos)} caso(s).")
    print(f"relatório em {execucao.relatorio}")
    if execucao.pasta_de_aprovacao is not None:
        print(f"petições para aprovar em {execucao.pasta_de_aprovacao}")
    return 0


def comando_revisao(argumentos: Sequence[str], servicos: Servicos, ler_linha: LerLinha) -> int:
    """Revisão por trechos (brief 035): `--preparar` grava a pasta de aprovação de uma
    rodada já feita, sem API; `--aplicar` aplica as decisões dos formulários."""
    uso = (
        "uso: python -m fabrica revisao --preparar --rodada bNN\n"
        "     python -m fabrica revisao --aplicar --rodada bNN"
    )
    acoes = [a for a in argumentos if a in ("--preparar", "--aplicar")]
    opcoes = _opcoes([a for a in argumentos if a not in acoes], ["--rodada"])
    if len(acoes) != 1 or opcoes is None or "--rodada" not in opcoes:
        print(uso, file=sys.stderr)
        return 2
    rodada = opcoes["--rodada"]
    try:
        if acoes[0] == "--preparar":
            preparo = revisao_trechos.preparar(rodada, servicos)
            print(
                f"revisao: {preparo.peticoes} petição(ões) em {preparo.pasta}; "
                f"{preparo.formularios_novos} formulário(s) novo(s)."
            )
            return 0
        resultado = revisao_trechos.aplicar(
            rodada, servicos, avisar=avisar, confirmar=_confirmar(ler_linha)
        )
    except revisao_trechos.Cancelada:
        print("revisao: nada foi aplicado.", file=sys.stderr)
        return 1
    except revisao_trechos.ErroRevisao as erro:
        print(f"revisao recusado: {erro}", file=sys.stderr)
        return 2
    except revisao_trechos.Parada as parada:
        print(
            f"revisao parou ({parada.situacao}): rode o mesmo comando de novo para retomar.",
            file=sys.stderr,
        )
        return 1
    except ErroApi as erro:
        print(f"revisao parou: {erro}", file=sys.stderr)
        return 2
    print(
        f"revisao: {len(resultado.aprovados)} trecho(s) aprovado(s), "
        f"{len(resultado.reprovados)} reprovado(s), {len(resultado.correcoes)} correção(ões); "
        f"{len(resultado.a_refazer)} petição(ões) a refazer."
    )
    if resultado.arquivo is not None:
        print(f"resultado em {resultado.arquivo}")
    return 0


REGRA_DA_LOCAL = "Regra lida pela LLM local. Confira o texto dela antes de confirmar."


def _confirmar(ler_linha: LerLinha) -> Callable[[revisao_trechos.Estimativa], bool]:
    """Brief 036: antes de gastar, a estimativa no Terminal e a confirmação."""

    def confirmar(estimativa: revisao_trechos.Estimativa) -> bool:
        print(
            f"revisao: {estimativa.decisoes} decisão(ões) nova(s); "
            f"{estimativa.versoes} versão(ões) correta(s); "
            f"até {estimativa.chamadas} envio(s) à API; "
            f"custo estimado, no pior caso: US$ {estimativa.dolares:.2f}.",
            flush=True,
        )
        for a in estimativa.alcances:  # brief 054: o banco inteiro
            print(
                f"- {a.nome}: texto igual em {a.iguais} petição(ões) e troca de forma em "
                f"{a.formas}, de graça; a API lê {a.ler} trecho(s); "
                + (
                    "os que têm o problema esperam a sua ordem, porque a correção obriga a "
                    "escolher uma norma."
                    if a.escolhe_norma
                    else f"a LLM local escreve até {a.reescrever}, sem custo, e a API confere."
                ),
                flush=True,
            )
        for regra in estimativa.lidas_pela_local:  # brief 057
            print(f"- {REGRA_DA_LOCAL} {regra}", flush=True)
        for fora in estimativa.fora:
            print(f"- fica de fora: {fora}", flush=True)
        if estimativa.aviso:
            limite = estimativa.limite_centavos / 100
            print(f"ATENÇÃO: a estimativa passa de US$ {limite:.2f}.", flush=True)
        return ler_linha("Seguir? (s/n) ").strip().lower() in ("s", "sim")

    return confirmar


def _trocar_enderecamento(servicos: Servicos) -> int:
    try:
        troca = enderecamento.trocar(servicos, avisar)
    except revisao_trechos.ErroRevisao as erro:
        print(f"base recusado: {erro}", file=sys.stderr)
        return 2
    for aviso in troca.avisos:
        print(f"aviso: {aviso}")
    if not troca.peticoes and not troca.retirados:
        print("base: nada a trocar; os endereçamentos já estão na fórmula.")
        return 0
    print(
        f"base: endereçamento trocado em {len(troca.peticoes)} petição(ões); "
        f"{len(troca.retirados)} exemplo(s) retirado(s) do banco."
    )
    return 0


def _reprovar_base(opcoes: dict[str, str], servicos: Servicos) -> int:
    try:
        feita = base.reprovar(
            opcoes["--rodada"], opcoes["--reprovar"], opcoes["--motivo"], servicos
        )
    except base.ErroBase as erro:
        print(f"base recusado: {erro}", file=sys.stderr)
        return 2
    if not feita.nova:
        print(f"{opcoes['--reprovar']} já estava reprovada; nada foi gravado ({feita.nota}).")
        return 0
    print(
        f"{opcoes['--reprovar']} reprovada: {len(feita.exemplos)} exemplo(s) retirado(s) "
        f"do banco; nota em {feita.nota}"
    )
    return 0


def _confirmar_chamadas(comando: str, ler_linha: LerLinha) -> Callable[[int, int], bool]:
    """Brief 038: quantas chamadas e o custo estimado, e a confirmação. Brief 043: conta
    todo envio que pode acontecer, também o segundo pedido."""

    def confirmar(quantos: int, custo: int) -> bool:
        dolares = custo / revisao_trechos.MILIONESIMOS_POR_DOLAR
        print(
            f"{comando}: até {quantos} chamada(s) à API; custo estimado, no pior caso: "
            f"US$ {dolares:.2f}.",
            flush=True,
        )
        return ler_linha("Seguir? (s/n) ").strip().lower() in ("s", "sim")

    return confirmar


def _variantes(argumentos: Sequence[str], servicos: Servicos, ler_linha: LerLinha) -> int:
    """Brief 038: `--classificar-variantes --rodada bNN` e `--propor-variantes`."""
    try:
        if "--propor-variantes" in argumentos:
            confirmar = _confirmar_chamadas("elementos", ler_linha)
            feitas = variantes.propor_pendentes(servicos, confirmar, avisar)
            if feitas is None:
                print("elementos: nada foi pedido.", file=sys.stderr)
                return 1
            print(f"elementos: {len(feitas)} proposta(s) de variantes a validar na página.")
            return 0
        opcoes = _opcoes([a for a in argumentos if a != "--classificar-variantes"], ["--rodada"])
        if opcoes is None or list(opcoes) != ["--rodada"]:
            print(
                "uso: python -m fabrica elementos --classificar-variantes --rodada bNN",
                file=sys.stderr,
            )
            return 2
        confirmar = _confirmar_chamadas("elementos", ler_linha)
        classificadas = variantes.classificar_rodada(
            opcoes["--rodada"], servicos, confirmar, avisar
        )
    except (variantes.ErroVariantes, revisao_trechos.ErroRevisao) as erro:
        print(f"elementos recusado: {erro}", file=sys.stderr)
        return 2
    except revisao_trechos.Parada as parada:
        print(
            f"elementos parou ({parada.situacao}): rode o mesmo comando de novo para retomar.",
            file=sys.stderr,
        )
        return 1
    except ErroApi as erro:
        print(f"elementos parou: {erro}", file=sys.stderr)
        return 2
    if classificadas is None:
        print("elementos: nada foi pedido.", file=sys.stderr)
        return 1
    print(
        f"elementos: {len(classificadas.atribuidas)} parte(s) classificada(s); "
        f"{len(classificadas.sem_variante)} sem variante (escolha na página)."
    )
    return 0


def comando_elementos(argumentos: Sequence[str], servicos: Servicos, ler_linha: LerLinha) -> int:
    """Importa o catálogo de elementos v7 para `dados/elementos/` (brief 033);
    `--consolidar` grava o catálogo com os elementos novos aprovados (brief 043);
    `--sugerir --rodada bNN` pede as sugestões de elemento da rodada (brief 037);
    `--classificar-variantes --rodada bNN` e `--propor-variantes` (brief 038)."""
    uso = (
        "uso: python -m fabrica elementos --importar <caminho do catálogo .md> "
        '--data AAAA-MM-DD --dono "nome"\n'
        "     python -m fabrica elementos --consolidar --versao N --data AAAA-MM-DD "
        '--dono "nome"\n'
        "     python -m fabrica elementos --sugerir --rodada bNN\n"
        "     python -m fabrica elementos --classificar-variantes --rodada bNN\n"
        "     python -m fabrica elementos --propor-variantes"
    )
    if "--propor-variantes" in argumentos:
        if list(argumentos) != ["--propor-variantes"]:
            print(uso, file=sys.stderr)
            return 2
        return _variantes(argumentos, servicos, ler_linha)
    if "--classificar-variantes" in argumentos:
        return _variantes(argumentos, servicos, ler_linha)
    if "--sugerir" in argumentos:
        opcoes = _opcoes([a for a in argumentos if a != "--sugerir"], ["--rodada"])
        if opcoes is None or list(opcoes) != ["--rodada"]:
            print(uso, file=sys.stderr)
            return 2
        return _sugerir_elementos(opcoes["--rodada"], servicos, ler_linha)
    consolidar = "--consolidar" in argumentos
    principal = "--versao" if consolidar else "--importar"
    opcoes = _opcoes(
        [a for a in argumentos if a != "--consolidar"], [principal, "--data", "--dono"]
    )
    data = _data(opcoes.get("--data", "")) if opcoes else None
    dono = opcoes.get("--dono", "").strip() if opcoes else ""
    if not opcoes or principal not in opcoes or data is None or not dono:
        print(uso, file=sys.stderr)
        return 2
    try:
        if consolidar:
            return _consolidar(servicos, opcoes[principal], data, dono)
        destino = servicos.arquivos.raiz / elementos.CATALOGO
        catalogo = elementos.importar(Path(opcoes[principal]), destino, data, dono)
    except (elementos.ErroCatalogo, OSError) as erro:
        print(f"elementos recusado: {erro}", file=sys.stderr)
        return 2
    print(
        f"catálogo v{catalogo.versao}: {len(catalogo.elementos)} elementos em {elementos.CATALOGO}"
    )
    return 0


def _data(texto: str) -> datetime.date | None:
    try:
        return datetime.datetime.strptime(texto, "%Y-%m-%d").date()
    except ValueError:
        return None


def _consolidar(servicos: Servicos, versao: str, data: datetime.date, dono: str) -> int:
    """Brief 043, G8: rodado só pelo responsável, fora de rodada."""
    feito = elementos.consolidar(servicos.arquivos, versao, data, dono)
    print(
        f"catálogo v{versao}: {feito.elementos} elementos ({feito.novos} novo(s)) em "
        f"{feito.catalogo}; mapa em {feito.mapa}.\n"
        "Para passar a usá-lo, troque as duas linhas da seção [elementos] do config.toml."
    )
    return 0


def _sugerir_elementos(rodada: str, servicos: Servicos, ler_linha: LerLinha) -> int:
    confirmar = _confirmar_chamadas("elementos", ler_linha)
    try:
        feita = sugestao_elemento.sugerir_rodada(rodada, servicos, confirmar, avisar=avisar)
    except (sugestao_elemento.ErroSugestao, revisao_trechos.ErroRevisao) as erro:
        print(f"elementos recusado: {erro}", file=sys.stderr)
        return 2
    except revisao_trechos.Parada as parada:
        print(
            f"elementos parou ({parada.situacao}): rode o mesmo comando de novo para retomar.",
            file=sys.stderr,
        )
        return 1
    except ErroApi as erro:
        print(f"elementos parou: {erro}", file=sys.stderr)
        return 2
    if feita is None:
        print("elementos: nada foi pedido.", file=sys.stderr)
        return 1
    print(
        f"elementos: {len(dict.fromkeys(feita.sugestoes))} sugestão(ões) a validar na página; "
        f"{len(feita.sem_sugestao)} trecho(s) sem sugestão."
    )
    return 0


COMANDOS: dict[str, Comando] = {
    "avancar": comando_avancar,
    "base": comando_base,
    "elementos": comando_elementos,
    "erros": comando_erros,
    "ensaio": comando_ensaio,
    "fichas": comando_fichas,
    "preparar": comando_preparar,
    "publicar": comando_publicar,
    "relatorio": comando_relatorio,
    "revisao": comando_revisao,
    "revisar": comando_revisar,
    "testar": comando_testar,
}


GASTAM_FORA_DA_ESTEIRA = frozenset({"base", "revisao", "elementos"})


def executar(argumentos: Sequence[str], servicos: Servicos, ler_linha: LerLinha = input) -> int:
    """Executa o comando pedido; recusa comando ausente ou desconhecido."""
    if not argumentos:
        print("uso: python -m fabrica <comando>", file=sys.stderr)
        return 2
    comando = argumentos[0]
    funcao = COMANDOS.get(comando)
    if funcao is None:
        print(f"comando desconhecido: {comando}", file=sys.stderr)
        return 2
    if comando == "revisar" and list(argumentos[1:]) == ["--resumo"]:
        # Brief 030: o resumo só lê, e roda mesmo com outro comando na trava.
        return funcao(argumentos[1:], servicos, ler_linha)
    try:
        # Brief 027: um comando da fábrica por vez.
        with servicos.arquivos.travar_comandos():
            codigo = funcao(argumentos[1:], servicos, ler_linha)
            # Brief 043: o `avancar` já mostra o alerta no resumo dele.
            if comando in GASTAM_FORA_DA_ESTEIRA and estado.passou_do_alerta(servicos):
                print("aviso: o gasto passou do alerta do gasto.toml.")
            return codigo
    except ComandoRodando:
        # Brief 046: a página aberta ocupa a fábrica até ser fechada, e não termina sozinha.
        if revisao_trechos.pagina_aberta(servicos.arquivos):
            frase = (
                "a página de revisão está aberta: feche-a com Control+C na janela do Terminal "
                "em que ela roda, e rode de novo."
            )
        else:
            frase = "outro comando da fábrica está rodando: espere ele terminar e rode de novo."
        print(frase, file=sys.stderr)
        return 3


def main() -> int:
    return executar(sys.argv[1:], montar_servicos(RAIZ))


if __name__ == "__main__":
    sys.exit(main())
