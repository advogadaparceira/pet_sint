#!/usr/bin/env python3
"""Mede um modelo do Ollama no lugar do conferente local (brief 039). Não dá veredito.

Quem roda é só o responsável:

    .venv/bin/python scripts/medir_modelo_local.py --modelo gemma4:26b-mlx --num-ctx 32768

Usa o caminho de verdade da fábrica (`ModeloLocal.conferir`: porteiro, digest e validação
do formato), com a configuração trocada só em memória. Lê os pedidos do ensaio `e01` e
grava tudo numa pasta nova de `saida/medicoes/`. Não chama a API da Claude e não inicia,
para nem descarrega modelo. Os textos corrigidos ficam em `scripts/medicao_039/`.
"""

from __future__ import annotations

import argparse
import dataclasses
import datetime
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from fabrica.comum import config, modelo_local  # noqa: E402
from fabrica.comum.arquivos import Arquivos, ErroArquivo  # noqa: E402
from fabrica.comum.formatos import ParteDoPedido, Pedido  # noqa: E402
from fabrica.comum.normalizacao import comparavel  # noqa: E402
from fabrica.comum.registro import Registro  # noqa: E402

TEXTOS = Path(__file__).resolve().parent / "medicao_039"
INSTRUCAO = TEXTOS / "conferente_local_corrigida.md"
PERGUNTA = TEXTOS / "pergunta_texto_generico.txt"
ITEM_CORRIGIDO = "texto_generico"
MEDICOES = "saida/medicoes"
PEDIDOS = "saida/pedidos"
PECAS = [
    ("peticao_inicial_jec", 1),
    ("peticao_inicial_jec", 2),
    ("peticao_inicial_jec", 3),
    ("embargos_declaracao", 1),
    ("embargos_declaracao", 2),
    ("embargos_declaracao", 3),
]
# Escolhas declaradas no brief 039, antes de medir.
JANELA = 32768
JANELA_MENOR = 16384
CARACTERES_DO_LONGO = 60000  # na janela de 32.768; nas outras, em proporção
MEMORIA_MINIMA_BYTES = 2_000_000_000
PRESSAO_CRITICA = 4  # kern.memorystatus_vm_pressure_level: 1 normal, 2 aviso, 4 crítica

Grupo = Literal["e01", "repetido", "corrigido", "longo"]
SITUACOES = ("válida", "vazia", "cortada", "fora do formato", "falha")
NAO_CONCLUSIVA = "não conclusiva"


# --- memória do Mac -------------------------------------------------------------------


@dataclass(frozen=True)
class Memoria:
    disponivel: int | None  # bytes; a mesma conta do porteiro: livres, inativas e especulativas
    troca: int | None  # bytes em uso na área de troca
    pressao: int | None


def _rodar_leitura(comando: Sequence[str]) -> str:
    try:
        return subprocess.run(
            list(comando), capture_output=True, text=True, check=False, timeout=5
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def ler_memoria(rodar: Callable[[Sequence[str]], str] = _rodar_leitura) -> Memoria:
    """Três comandos do macOS, só de leitura; o que falhar fica vazio."""
    paginas = rodar(["/usr/bin/vm_stat"])
    tamanho = re.search(r"page size of (\d+) bytes", paginas)
    partes = [
        re.search(rf"^Pages {n}:\s+(\d+)", paginas, re.M)
        for n in ("free", "inactive", "speculative")
    ]
    disponivel = None
    if tamanho and all(partes):
        disponivel = int(tamanho[1]) * sum(int(p[1]) for p in partes if p)
    usada = re.search(r"used = ([\d.,]+)M", rodar(["/usr/sbin/sysctl", "-n", "vm.swapusage"]))
    troca = int(float(usada[1].replace(",", ".")) * 1024 * 1024) if usada else None
    nivel = rodar(["/usr/sbin/sysctl", "-n", "kern.memorystatus_vm_pressure_level"]).strip()
    return Memoria(disponivel, troca, int(nivel) if nivel.isdigit() else None)


def pior(leituras: Sequence[Memoria]) -> Memoria:
    """O pior valor de cada medida: menos disponível, mais troca, mais pressão."""
    disponiveis = [m.disponivel for m in leituras if m.disponivel is not None]
    trocas = [m.troca for m in leituras if m.troca is not None]
    pressoes = [m.pressao for m in leituras if m.pressao is not None]
    return Memoria(
        min(disponiveis, default=None), max(trocas, default=None), max(pressoes, default=None)
    )


def memoria_no_limite(m: Memoria) -> str | None:
    if m.disponivel is not None and m.disponivel < MEMORIA_MINIMA_BYTES:
        return f"memória disponível de {_gb(m.disponivel)}, abaixo de {_gb(MEMORIA_MINIMA_BYTES)}"
    if m.pressao is not None and m.pressao >= PRESSAO_CRITICA:
        return "pressão de memória crítica no macOS"
    return None


@dataclass(frozen=True)
class Mundo:
    """O que fala com o mundo de fora; os testes trocam por falsos."""

    executar: modelo_local.Executar
    enviar: modelo_local.Enviar
    tags: modelo_local.Tags
    memoria: Callable[[], Memoria]
    agora: Callable[[], datetime.datetime]
    escrever: Callable[[str], None]
    intervalo: float = 1.0


class Vigia:
    """Lê a memória a cada segundo enquanto a chamada roda."""

    def __init__(self, mundo: Mundo, numero: int, destino: Path) -> None:
        self._mundo, self._numero, self._destino = mundo, numero, destino
        self._fim = threading.Event()
        self._fio = threading.Thread(target=self._vigiar, daemon=True)
        self.leituras: list[Memoria] = []

    def _ler(self) -> None:
        lida = self._mundo.memoria()
        self.leituras.append(lida)
        _acrescentar(
            self._destino,
            {
                "chamada": self._numero,
                "momento": self._mundo.agora().isoformat(),
                **dataclasses.asdict(lida),
            },
        )

    def _vigiar(self) -> None:
        while not self._fim.wait(self._mundo.intervalo):
            self._ler()

    def __enter__(self) -> Vigia:
        self._ler()
        self._fio.start()
        return self

    def __exit__(self, *excecao: object) -> None:
        self._fim.set()
        self._fio.join()
        self._ler()


# --- os pedidos -------------------------------------------------------------------------


def _nome(tipo: str, versao: int) -> str:
    return f"e01_{tipo}_001_v{versao}_conferente_local_t1"


def _parte(pedido: Pedido, nome: str) -> str:
    return next(p.texto for p in pedido.partes if p.nome == nome)


def _trocar(pedido: Pedido, nome: str, **textos: str) -> Pedido:
    partes = [ParteDoPedido(nome=p.nome, texto=textos.get(p.nome, p.texto)) for p in pedido.partes]
    return pedido.model_copy(update={"nome": nome, "partes": partes})


def corrigir(pedido: Pedido) -> Pedido:
    """O mesmo pedido, com a instrução e a pergunta de `texto_generico` corrigidas."""
    estrutura = json.loads(_parte(pedido, "estrutura"))
    [item] = [i for i in estrutura["itens"] if i["item"] == ITEM_CORRIGIDO]
    item["pergunta"] = PERGUNTA.read_text("utf-8").strip()
    return _trocar(
        pedido,
        f"{pedido.nome}_corrigido",
        instrucoes=INSTRUCAO.read_text("utf-8"),
        estrutura=json.dumps(estrutura, ensure_ascii=False, indent=2),
    )


def _tamanho(pedido: Pedido) -> int:
    """Os caracteres que o modelo recebe, com as marcas do material (brief 042)."""
    return len(modelo_local.ModeloLocal.texto_enviado(pedido))


def montar_longo(embargos: Sequence[Pedido], num_ctx: int) -> Pedido:
    """As versões da peça em sequência, sempre inteiras, até o mais perto do tamanho."""
    alvo = CARACTERES_DO_LONGO * num_ctx // JANELA
    pecas = [_parte(p, "conteudo") for p in embargos]
    textos = list(pecas)

    def com(lista: list[str]) -> Pedido:
        return _trocar(embargos[0], "medicao_pedido_longo", conteudo="\n\n".join(lista))

    while True:
        proxima = [*textos, pecas[len(textos) % len(pecas)]]
        if abs(_tamanho(com(proxima)) - alvo) >= abs(_tamanho(com(textos)) - alvo):
            return com(textos)
        textos = proxima


def montar_pedidos(raiz: Path, num_ctx: int) -> list[tuple[Grupo, Pedido]]:
    arquivos = Arquivos(raiz)
    seis = [arquivos.ler_json(f"{PEDIDOS}/{_nome(t, v)}.json", Pedido) for t, v in PECAS]
    embargos = [p for p, (tipo, _) in zip(seis, PECAS, strict=True) if tipo.startswith("embargos")]
    repetido = seis[0].model_copy(update={"nome": f"{seis[0].nome}_repetido"})
    return [
        ("e01", seis[0]),
        ("repetido", repetido),
        *(("e01", p) for p in seis[1:]),
        *(("corrigido", corrigir(p)) for p in seis),
        ("longo", montar_longo(embargos, num_ctx)),
    ]


# --- as medidas ---------------------------------------------------------------------------


@dataclass
class Medida:
    """Uma linha de `chamadas.jsonl`."""

    numero: int
    grupo: Grupo
    pedido: str
    caracteres: int
    tokens_lidos: int | None = None  # prompt_eval_count
    caracteres_por_token: float | None = None  # caracteres ÷ tokens_lidos
    tokens_reaproveitados: int | None = None  # prompt_eval_cached_count
    caracteres_por_token_com_reaproveitados: float | None = None
    caracteres_do_esquema: int = 0
    tokens_de_resposta: int | None = None
    situacao: str = "falha"
    motivo_da_parada: str | None = None
    raciocinou: bool = False
    erro: str | None = None
    itens: list[dict[str, Any]] = dataclasses.field(default_factory=list)
    segundos_total: float | None = None
    segundos_carga: float | None = None
    segundos_leitura: float | None = None
    segundos_resposta: float | None = None
    memoria_antes: int | None = None
    memoria_pior: int | None = None
    memoria_depois: int | None = None
    troca_antes: int | None = None
    troca_pior: int | None = None
    pressao_pior: int | None = None


def como_somar(primeira: Medida, repetida: Medida) -> str:
    """O pedido repetido diz se `prompt_eval_count` já inclui o que foi reaproveitado."""
    a, b = primeira.tokens_lidos, repetida.tokens_lidos
    if not a or b is None:
        return NAO_CONCLUSIVA
    if a == b:
        return "total"
    if repetida.tokens_reaproveitados is None or b > a:
        return NAO_CONCLUSIVA
    soma = b + repetida.tokens_reaproveitados
    return "soma" if soma == a + (primeira.tokens_reaproveitados or 0) else NAO_CONCLUSIVA


def tokens_da_conta(m: Medida, modo: str) -> int | None:
    """Os tokens lidos que valem para o cálculo; vazio se a chamada não serve."""
    if not m.tokens_lidos:
        return None
    if modo == "soma":
        return m.tokens_lidos + (m.tokens_reaproveitados or 0)
    if modo == NAO_CONCLUSIVA and m.tokens_reaproveitados != 0 and m.numero != 1:
        return None
    return m.tokens_lidos


@dataclass(frozen=True)
class Conta:
    menor: float
    meio: float
    maior: float
    divisor: float
    usadas: int


def calcular_divisor(medidas: Sequence[Medida], modo: str) -> Conta | None:
    """O menor valor, menos 5%, cortado na primeira casa. Só os seis do e01 e o longo."""
    pares = [
        (m.caracteres, t)
        for m in medidas
        if m.grupo in ("e01", "longo") and (t := tokens_da_conta(m, modo))
    ]
    if not pares:
        return None
    pares.sort(key=lambda p: p[0] / p[1])
    valores = [c / t for c, t in pares]
    metade = len(valores) // 2
    meio = valores[metade] if len(valores) % 2 else (valores[metade - 1] + valores[metade]) / 2
    caracteres, tokens = pares[0]
    # Em inteiros, para o corte não depender do arredondamento do computador.
    divisor = (caracteres * 95 * 10) // (tokens * 100) / 10
    return Conta(valores[0], meio, valores[-1], divisor, len(pares))


def _para_busca(texto: str) -> str:
    """Anexo D: minúsculas, sem acento, espaços juntados e sem as marcas do Markdown."""
    return comparavel(re.sub(r"[*_#>`]", " ", texto))


def trecho_na_peca(trecho: str, peca: str) -> bool:
    procurado = _para_busca(trecho)
    return bool(procurado) and procurado in _para_busca(peca)


def _segundos(bruto: dict[str, Any], chave: str) -> float | None:
    valor = bruto.get(chave)
    return round(valor / 1e9, 2) if isinstance(valor, int | float) else None


def _inteiro(bruto: dict[str, Any], chave: str) -> int | None:
    valor = bruto.get(chave)
    return valor if type(valor) is int else None


class Envio:
    """A função de envio da fábrica, com o raciocínio desligado, que guarda a resposta crua."""

    def __init__(self, enviar: modelo_local.Enviar) -> None:
        self._enviar = enviar
        self.limpar()

    def limpar(self) -> None:
        self.caracteres: int | None = None
        self.bruto: dict[str, Any] = {}
        self.erro: str | None = None

    def __call__(self, url: str, corpo: dict[str, Any]) -> dict[str, Any]:
        corpo = {**corpo, "think": False}
        self.caracteres = len(corpo["messages"][0]["content"])
        try:
            self.bruto = self._enviar(url, corpo)
        except Exception as erro:
            self.erro = f"{type(erro).__name__}: {erro}"
            raise
        return self.bruto


def _medir_uma(
    numero: int,
    grupo: Grupo,
    pedido: Pedido,
    modelo: modelo_local.ModeloLocal,
    envio: Envio,
    mundo: Mundo,
    pasta: Path,
) -> Medida:
    envio.limpar()
    with Vigia(mundo, numero, pasta / "memoria.jsonl") as vigia:
        resultado = modelo.conferir(pedido)
    m = Medida(numero, grupo, pedido.nome, envio.caracteres or _tamanho(pedido))
    m.caracteres_do_esquema = len(json.dumps(pedido.esquema, ensure_ascii=False))
    antes, piora, depois = vigia.leituras[0], pior(vigia.leituras), vigia.leituras[-1]
    m.memoria_antes, m.memoria_pior = antes.disponivel, piora.disponivel
    m.memoria_depois = depois.disponivel
    m.troca_antes, m.troca_pior = antes.troca, piora.troca
    m.pressao_pior = piora.pressao
    bruto = envio.bruto
    m.tokens_lidos = _inteiro(bruto, "prompt_eval_count")
    m.tokens_reaproveitados = _inteiro(bruto, "prompt_eval_cached_count")
    if m.tokens_lidos:
        m.caracteres_por_token = round(m.caracteres / m.tokens_lidos, 4)
        soma = m.tokens_lidos + (m.tokens_reaproveitados or 0)
        m.caracteres_por_token_com_reaproveitados = round(m.caracteres / soma, 4)
    m.tokens_de_resposta = _inteiro(bruto, "eval_count")
    m.motivo_da_parada = bruto.get("done_reason")
    m.segundos_total = _segundos(bruto, "total_duration")
    m.segundos_carga = _segundos(bruto, "load_duration")
    m.segundos_leitura = _segundos(bruto, "prompt_eval_duration")
    m.segundos_resposta = _segundos(bruto, "eval_duration")
    mensagem = bruto.get("message") or {}
    m.raciocinou = bool(mensagem.get("thinking"))
    if resultado.resultado == "indisponivel":
        m.erro = envio.erro or f"modelo local indisponível: {resultado.causa}"
    elif not str(mensagem.get("content") or "").strip():
        m.situacao = "vazia"
    elif m.motivo_da_parada == modelo_local.MOTIVO_TAMANHO:
        m.situacao = "cortada"
    elif resultado.situacao == "ok" and resultado.respostas is not None:
        m.situacao = "válida"
        peca = _parte(pedido, "conteudo")
        m.itens = [
            {**i.model_dump(), "trecho_na_peca": trecho_na_peca(i.trecho, peca)}
            for i in resultado.respostas.itens
        ]
    else:
        m.situacao = "fora do formato"
    return m


# --- resumo ---------------------------------------------------------------------------------


def _gb(valor: int | None) -> str:
    return "—" if valor is None else f"{valor / 1e9:.1f} GB".replace(".", ",")


def _num(valor: float | None, casas: int = 2) -> str:
    return "—" if valor is None else f"{valor:.{casas}f}".replace(".", ",")


def _mil(valor: int | None) -> str:
    return "—" if valor is None else f"{valor:,}".replace(",", ".")


def _celula(texto: str) -> str:
    return " ".join(str(texto).split()).replace("|", "\\|")


def _do_e01(raiz: Path, peca: str, sufixo: str, texto: str) -> dict[str, tuple[str, str]]:
    """item → (resposta, trecho) do que o ensaio guarda daquele conferente."""
    caminho = raiz / f"saida/conferencias/{peca}_{sufixo}.json"
    if not caminho.exists():
        return {}
    dados = json.loads(caminho.read_text("utf-8"))
    itens = (dados.get("respostas") or dados).get("itens") or []
    return {i["item"]: (i["resposta"], str(i.get(texto) or "")) for i in itens}


def _quadro(raiz: Path, medidas: Sequence[Medida]) -> list[str]:
    linhas: list[str] = []
    for tipo, versao in PECAS:
        nome, peca = _nome(tipo, versao), f"e01_{tipo}_001_v{versao}"
        colunas: list[tuple[str, dict[str, tuple[str, str]]]] = []
        for titulo, pedido in (("antes", nome), ("depois", f"{nome}_corrigido")):
            itens = next((m.itens for m in medidas if m.pedido == pedido), [])
            respostas = {}
            for i in itens:
                marca = "" if i["trecho_na_peca"] else " (trecho não está na peça)"
                respostas[i["item"]] = (i["resposta"], i["trecho"] + marca)
            colunas.append((f"medido, {titulo}", respostas))
        colunas += [
            ("gemma3 no e01", _do_e01(raiz, peca, "local", "trecho")),
            ("Haiku no e01", _do_e01(raiz, peca, "checklist", "trecho")),
            ("Opus no e01", _do_e01(raiz, peca, "desempate", "justificativa")),
        ]
        pedidos = [i for _, r in colunas[:3] for i in r]
        itens_da_peca = list(dict.fromkeys(pedidos)) or [ITEM_CORRIGIDO]
        linhas += [
            f"### {peca}",
            "",
            "| Item | " + " | ".join(t for t, _ in colunas) + " |",
            "|---" * (len(colunas) + 1) + "|",
        ]
        for item in itens_da_peca:
            linhas.append(
                f"| {item} | " + " | ".join(r.get(item, ("—", ""))[0] for _, r in colunas) + " |"
            )
        linhas.append("")
        for item in itens_da_peca:
            for titulo, r in colunas:
                if item in r:
                    linhas.append(f"- `{item}`, {titulo}: {_celula(r[item][1]) or '(vazio)'}")
        linhas.append("")
    return linhas


def _reprovacoes(medidas: Sequence[Medida], grupo: Grupo) -> tuple[int, int, int, int]:
    """nao_passa; os sem trecho na peça; `texto_generico` reprovado; `texto_generico` lido."""
    itens = [i for m in medidas if m.grupo == grupo for i in m.itens]
    ruins = [i for i in itens if i["resposta"] == "nao_passa"]
    genericos = [i for i in itens if i["item"] == ITEM_CORRIGIDO]
    return (
        len(ruins),
        sum(not i["trecho_na_peca"] for i in ruins),
        sum(i["resposta"] == "nao_passa" for i in genericos),
        len(genericos),
    )


EXPLICACAO = {
    "total": "o pedido repetido leu o mesmo número de tokens: `prompt_eval_count` já é o total.",
    "soma": "o total é `prompt_eval_count` mais `prompt_eval_cached_count`.",
    NAO_CONCLUSIVA: "contagem não conclusiva: a conta usa só as chamadas sem reaproveitamento.",
}


def montar_resumo(
    raiz: Path, cabecalho: dict[str, str], medidas: Sequence[Medida], fim: str, total: int
) -> str:
    por_grupo = {g: [m for m in medidas if m.grupo == g] for g in ("e01", "corrigido", "longo")}
    primeira = next((m for m in medidas if m.numero == 1), None)
    repetida = next((m for m in medidas if m.grupo == "repetido"), None)
    modo = como_somar(primeira, repetida) if primeira and repetida else NAO_CONCLUSIVA
    conta = calcular_divisor(medidas, modo)
    linhas = ["# Medição do modelo local", "", "Este resumo não traz veredito.", ""]
    linhas += [f"- {chave}: {valor}" for chave, valor in cabecalho.items()]
    linhas += [f"- Chamadas feitas: {len(medidas)} de {total}", f"- Fim: {fim}", ""]

    linhas += [
        "## Caracteres e tokens",
        "",
        "| Nº | Grupo | Pedido | Caracteres | Tokens lidos | Caracteres por token "
        "| Reaproveitados | Esquema | Resposta |",
        "|---" * 9 + "|",
    ]
    for m in medidas:
        lidos = tokens_da_conta(m, modo)
        linhas.append(
            f"| {m.numero} | {m.grupo} | {m.pedido} | {_mil(m.caracteres)} "
            f"| {_mil(lidos if lidos is not None else m.tokens_lidos)} "
            f"| {_num(m.caracteres / lidos if lidos else None)} "
            f"| {_mil(m.tokens_reaproveitados)} | {_mil(m.caracteres_do_esquema)} "
            f"| {m.situacao} |"
        )
    linhas += ["", "## Divisor", ""]
    if conta is None:
        linhas.append("Nenhuma chamada serviu para a conta.")
    else:
        linhas += [
            f"- Caracteres por token: menor {_num(conta.menor)}, do meio {_num(conta.meio)}, "
            f"maior {_num(conta.maior)}.",
            f"- **Divisor proposto: {_num(conta.divisor, 1)}** "
            "(o menor valor, menos 5%, cortado na primeira casa).",
            f"- Chamadas na conta: {conta.usadas} (os seis pedidos do e01 e o longo).",
        ]
    linhas.append(f"- Como os tokens foram somados: {EXPLICACAO[modo]}")
    longo = next((m for m in por_grupo["longo"] if tokens_da_conta(m, modo)), None)
    do_e01 = [m.caracteres / t for m in por_grupo["e01"] if (t := tokens_da_conta(m, modo))]
    if longo and do_e01:
        lidos = tokens_da_conta(longo, modo) or 1
        linhas.append(
            f"- Pedido longo: {_num(longo.caracteres / lidos)} caracteres por token, contra "
            f"{_num(min(do_e01))} a {_num(max(do_e01))} nos do e01. Um número bem maior no longo "
            "indicaria texto não lido inteiro."
        )

    nomes: list[tuple[str, Grupo]] = [
        ("Antes da correção", "e01"),
        ("Depois da correção", "corrigido"),
    ]
    linhas += [
        "",
        "## Respostas",
        "",
        "| | Chamadas | Válidas | Vazias | Cortadas | Fora do formato | Falhas |",
        "|---" * 7 + "|",
    ]
    for titulo, grupo in nomes:
        feitas = por_grupo[grupo]
        contagem = " | ".join(str(sum(m.situacao == s for m in feitas)) for s in SITUACOES)
        linhas.append(f"| {titulo} | {len(feitas)} | {contagem} |")
    outras = [m for m in medidas if m.grupo in ("repetido", "longo")]
    linhas += ["", *(f"- Pedido {m.grupo}: {m.situacao}." for m in outras)]
    linhas += [f"- Chamada {m.numero}, falha: {_celula(m.erro)}" for m in medidas if m.erro]
    com_raciocinio = [str(m.numero) for m in medidas if m.raciocinou]
    if com_raciocinio:
        linhas.append(f"- Raciocinou mesmo desligado nas chamadas {', '.join(com_raciocinio)}.")
    linhas += [
        "",
        "Respostas `nao_passa` com trecho que não está na peça. O brief 042 passa a recusá-las:",
        "",
        "| | Respostas `nao_passa` | Com trecho fora da peça |",
        "|---|---|---|",
    ]
    for titulo, grupo in nomes:
        ruins, sem_trecho, _, _ = _reprovacoes(medidas, grupo)
        linhas.append(f"| {titulo} | {ruins} | {sem_trecho} |")
    antes, depois = _reprovacoes(medidas, "e01"), _reprovacoes(medidas, "corrigido")
    linhas += [
        "",
        f"`{ITEM_CORRIGIDO}` com `nao_passa`: {antes[2]} de {antes[3]} antes, "
        f"{depois[2]} de {depois[3]} depois.",
        "",
        "## Tempo, em segundos",
        "",
        "| Nº | Total | Carga | Leitura | Resposta | Tokens de resposta |",
        "|---" * 6 + "|",
    ]
    for m in medidas:
        linhas.append(
            f"| {m.numero} | {_num(m.segundos_total, 1)} | {_num(m.segundos_carga, 1)} "
            f"| {_num(m.segundos_leitura, 1)} | {_num(m.segundos_resposta, 1)} "
            f"| {_mil(m.tokens_de_resposta)} |"
        )
    linhas += [
        "",
        "## Memória do Mac",
        "",
        "Pressão: 1 normal, 2 aviso, 4 crítica.",
        "",
        "| Nº | Disponível antes | Pior durante | Depois | Troca antes | Troca, pior | Pressão |",
        "|---" * 7 + "|",
    ]
    for m in medidas:
        linhas.append(
            f"| {m.numero} | {_gb(m.memoria_antes)} | {_gb(m.memoria_pior)} "
            f"| {_gb(m.memoria_depois)} | {_gb(m.troca_antes)} | {_gb(m.troca_pior)} "
            f"| {m.pressao_pior if m.pressao_pior is not None else '—'} |"
        )
    linhas += [
        "",
        "## Quadro das respostas",
        "",
        "Concordar não é acertar: o quadro só mostra diferenças.",
        "",
        *_quadro(raiz, medidas),
    ]
    return "\n".join(linhas).rstrip() + "\n"


# --- a medição --------------------------------------------------------------------------------


def _acrescentar(caminho: Path, dados: dict[str, Any]) -> None:
    with caminho.open("a", encoding="utf-8") as saida:
        saida.write(json.dumps(dados, ensure_ascii=False) + "\n")
        saida.flush()
        os.fsync(saida.fileno())


def _pasta_nova(raiz: Path, modelo: str, agora: datetime.datetime) -> Path:
    base = f"{agora:%Y-%m-%d_%H%M}_{re.sub(r'[^A-Za-z0-9.-]+', '-', modelo)}"
    numero = 1
    while True:
        pasta = raiz / MEDICOES / (base if numero == 1 else f"{base}_{numero}")
        try:
            pasta.mkdir(parents=True)
            return pasta
        except FileExistsError:
            numero += 1


def _config_em_memoria(
    lida: config.Config, modelo: str, digest: str | None, num_ctx: int
) -> config.Config:
    """O config.toml com o modelo medido; o arquivo não muda."""
    local = lida.geral.modelo_local.model_copy(
        update={
            "nome": modelo,
            "etiqueta_completa": modelo,
            "digest": digest,
            "num_ctx": num_ctx,
            "porteiro_espera_maxima_minutos": 0,
        }
    )
    return dataclasses.replace(lida, geral=lida.geral.model_copy(update={"modelo_local": local}))


def _porteiro_libera(lida: config.Config, saida: str, mundo: Mundo) -> bool:
    """Lê a resposta do porteiro pela própria fábrica, sem gravar nada em `saida/`."""
    with tempfile.TemporaryDirectory() as provisoria:
        arquivos = Arquivos(Path(provisoria))
        consulta = modelo_local.ModeloLocal(
            lida, arquivos, Registro(arquivos), executar=lambda comando: saida
        )
        resposta = consulta.consultar_porteiro(lida.geral.modelo_local.nome)
    if resposta.resultado != "indisponivel":
        return True
    try:
        dados = json.loads(saida)
    except ValueError:
        dados = {}
    dados = dados if isinstance(dados, dict) else {}
    mundo.escrever(
        f"O porteiro não liberou o modelo (código {dados.get('codigo_de_saida', 'ausente')}): "
        f"{dados.get('razao') or saida.strip() or 'sem resposta'}."
    )
    if dados.get("mac_aviso"):
        mundo.escrever(f"Aviso do Mac: {dados['mac_aviso']}")
    mundo.escrever("Nada foi enviado ao Ollama.")
    return False


def medir(raiz: Path, modelo: str, num_ctx: int, mundo: Mundo) -> int:
    """0: completa; 1: nem começou; 2: parou por memória; 130: interrompida."""
    try:
        pedidos = montar_pedidos(raiz, num_ctx)
    except ErroArquivo as erro:
        mundo.escrever(f"Falta um pedido do ensaio e01: {erro}")
        return 1
    lida = _config_em_memoria(config.carregar(Arquivos(raiz)), modelo, None, num_ctx)
    local = lida.geral.modelo_local
    comando = [local.porteiro_python, local.porteiro_caminho, "cabe", modelo]
    comando += ["--porta", str(local.porta), "--json"]
    try:
        saida = mundo.executar(comando)
    except (OSError, subprocess.SubprocessError) as erro:
        saida = f"o porteiro não respondeu ({type(erro).__name__})"
    if not _porteiro_libera(lida, saida, mundo):
        return 1

    endereco = f"http://{modelo_local.ENDERECO_TAGS}:{local.porta}"
    try:
        tags = mundo.tags(f"{endereco}{modelo_local.CAMINHO_TAGS}")
        versao = str(mundo.tags(f"{endereco}/api/version").get("version"))
    except (OSError, ValueError) as erro:
        mundo.escrever(f"O Ollama da porta {local.porta} não respondeu: {erro}")
        return 1
    digest = next((m["digest"] for m in tags.get("models") or [] if m.get("name") == modelo), None)
    if digest is None:
        mundo.escrever(f"O Ollama da porta {local.porta} não tem o modelo {modelo}.")
        return 1
    lida = _config_em_memoria(lida, modelo, digest, num_ctx)

    pasta = _pasta_nova(raiz, modelo, mundo.agora())
    arquivos = Arquivos(pasta)
    envio = Envio(mundo.enviar)
    cliente = modelo_local.ModeloLocal(
        lida,
        arquivos,
        Registro(arquivos),
        executar=lambda comando: saida,  # o porteiro já respondeu; não consulta de novo
        enviar=envio,
        tags=lambda url: tags,
    )
    mundo.escrever(f"Medição de {modelo}, {len(pedidos)} chamadas. Pasta: {pasta}")
    medidas: list[Medida] = []
    fim, codigo = "parou por erro do programa.", 1
    ultima = Memoria(None, None, None)
    try:
        for numero, (grupo, pedido) in enumerate(pedidos, start=1):
            limite = memoria_no_limite(pior([ultima, mundo.memoria()]))
            if limite is not None:
                fim, codigo = f"parou por memória antes da chamada {numero}: {limite}.", 2
                if num_ctx > JANELA_MENOR:
                    fim += f" Repita com `--num-ctx {JANELA_MENOR}`."
                break
            pedido = pedido.model_copy(update={"modelo": modelo})
            arquivos.gravar_json(f"{PEDIDOS}/{pedido.nome}.json", pedido)
            medida = _medir_uma(numero, grupo, pedido, cliente, envio, mundo, pasta)
            ultima = Memoria(medida.memoria_pior, medida.troca_pior, medida.pressao_pior)
            medidas.append(medida)
            _acrescentar(pasta / "chamadas.jsonl", dataclasses.asdict(medida))
            mundo.escrever(
                f"{numero}/{len(pedidos)} {pedido.nome}: {medida.situacao}, "
                f"{_mil(medida.caracteres)} caracteres, {_mil(medida.tokens_lidos)} tokens, "
                f"{_num(medida.segundos_total, 1)} s, "
                f"memória disponível no pior momento: {_gb(medida.memoria_pior)}"
            )
        else:
            fim, codigo = "completa.", 0
    except KeyboardInterrupt:
        fim, codigo = f"interrompida na chamada {len(medidas) + 1}.", 130
    finally:
        cabecalho = {
            "Modelo": modelo,
            "Digest": digest,
            "Ollama": versao,
            "Janela (`num_ctx`)": _mil(num_ctx),
            "Raciocínio": "desligado (`think: false`)",
        }
        with (pasta / "resumo.md").open("x", encoding="utf-8") as saida_resumo:
            saida_resumo.write(montar_resumo(raiz, cabecalho, medidas, fim, len(pedidos)))
    mundo.escrever(f"Fim: {fim}")
    mundo.escrever(f"Resumo: {pasta / 'resumo.md'}")
    return codigo


def main() -> int:
    leitor = argparse.ArgumentParser(description="Mede um modelo no lugar do conferente local.")
    leitor.add_argument("--modelo", required=True)
    leitor.add_argument("--num-ctx", type=int, default=JANELA, choices=(JANELA, JANELA_MENOR))
    opcoes = leitor.parse_args()
    limite = config.carregar(Arquivos(RAIZ)).geral.modelo_local.porteiro_tempo_limite_segundos
    mundo = Mundo(
        executar=lambda comando: modelo_local._executar_processo(comando, limite),
        enviar=modelo_local._enviar_http,
        tags=modelo_local._consultar_tags,
        memoria=ler_memoria,
        agora=datetime.datetime.now,
        escrever=lambda linha: print(linha, flush=True),
    )
    return medir(RAIZ, opcoes.modelo, opcoes.num_ctx, mundo)


if __name__ == "__main__":
    sys.exit(main())
