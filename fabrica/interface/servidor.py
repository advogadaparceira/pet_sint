"""Servidor local da página de revisão (brief 036): `python -m fabrica revisar`.

Só a biblioteca padrão (`http.server`). Escuta só em 127.0.0.1, na primeira porta
livre a partir da do `config.toml` (`[revisao] porta_inicial`), e abre o navegador
padrão na página. `Ctrl+C` no Terminal encerra.

As rotas `/api/...` respondem JSON e só servem à página. Toda decisão é gravada na
hora no formulário `<id>_revisao.md` da pasta de aprovação, o mesmo do caminho pelo
Terminal; o servidor não guarda estado próprio, fora o andamento da aplicação em
curso. Escrita só dentro de `peticoes_para_aprovar/` ou `saida/`.

Brief 043: o pedido de gravação só é atendido se vier da própria página (`Host` e
`Origin` deste servidor, corpo `application/json`), e a revisão só é aplicada com o
código da última estimativa, enquanto as decisões forem as que ela leu.

Brief 046: a página abre também as petições da fábrica (`eNN` e `rNN`). O que muda nelas
está em `fabrica/revisao_fabrica.py`; as rotas são as mesmas.
"""

from __future__ import annotations

import contextlib
import json
import re
import secrets
import threading
import webbrowser
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from http.server import BaseHTTPRequestHandler, HTTPServer, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

from fabrica import (
    acervo,
    atualizacao,
    elementos,
    guardrails,
    pendencia,
    propagacao,
    revisao_fabrica,
    revisao_trechos,
    sugestao_elemento,
    variantes,
)
from fabrica.comum.arquivos import ErroArquivo
from fabrica.comum.formatos import AtualizacaoTrecho, FichaEscolha
from fabrica.estado import Servicos, passou_do_alerta

__all__ = ["criar", "dentro_das_pastas", "rodar"]

HOST = "127.0.0.1"
NOMES_DO_SERVIDOR = (HOST, "localhost")
ALERTA = "O gasto passou do alerta do gasto.toml."
PAGINA = Path(__file__).resolve().parent / "revisao.html"
PASTAS_DE_ESCRITA = (revisao_trechos.PASTA_APROVACAO, "saida")
LEVAR = "levar"  # brief 054
CASOS = "casos"  # brief 057
PROCURA = "guardrails"  # brief 059
_FORMULARIO = re.compile(r"^(B\d{2}(?:-[CDEGHIJK]\d{2}-[a-z0-9]+)?)_revisao\.md$")  # 038


def dentro_das_pastas(raiz: Path, caminho: Path) -> bool:
    """O caminho, resolvido, fica dentro de `peticoes_para_aprovar/` ou de `saida/`."""
    alvo = caminho.resolve()
    for pasta in PASTAS_DE_ESCRITA:
        permitida = (raiz / pasta).resolve()
        if alvo == permitida or permitida in alvo.parents:
            return True
    return False


class ErroPedido(Exception):
    """Pedido da página que não faz sentido: responde 400 com a frase."""

    mudou = False  # brief 041: o trecho mudou depois que a página o leu


class ErroTrechoMudou(ErroPedido):
    mudou = True


class ErroOrigem(Exception):
    """Pedido que não veio da página deste servidor: responde 403 (brief 043)."""


@dataclass(frozen=True)
class _Estimada:
    """A estimativa que a página mostrou: o código dela e o que ela leu."""

    codigo: str
    rodada: str  # LEVAR: o botão "Levar ao banco o que já foi decidido"
    assinatura: str
    classificacoes: int = 0  # brief 054: com correção por classificar, nada se aplica


@dataclass
class _Estado:
    servicos: Servicos
    rodada: str | None
    trava: threading.Lock = field(default_factory=threading.Lock)
    rodando: bool = False
    linhas: list[str] = field(default_factory=list)
    erro: str | None = None
    resultado: dict[str, Any] | None = None
    estimada: _Estimada | None = None  # brief 043
    # Brief 057: o andamento dos trechos, a ordem de parar e o trabalho em curso.
    feitos: int = 0
    total: int = 0
    parar: threading.Event = field(default_factory=threading.Event)
    trabalho: threading.Thread | None = None
    continuar: str = ""  # a rodada cuja aplicação parou e pode seguir

    def andou(self, feitos: int, total: int) -> None:
        with self.trava:
            self.feitos, self.total = feitos, total

    @property
    def controle(self) -> propagacao.Controle:
        return propagacao.Controle(self.parar.is_set, self.andou)


# ---------------------------------------------------------------------------
# Leitura dos formulários
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class _Trecho:
    numero: int
    total: int
    trecho: str
    titulo: str
    texto: str
    decisao: str | None
    motivo: str
    versao: str
    erro: str  # brief 041: o erro de preenchimento do bloco
    so_esta: bool  # brief 059: a correção não vai às outras petições


def _trechos_do_formulario(caminho: Path) -> list[_Trecho]:
    """Os trechos como estão no formulário agora (o Terminal pode tê-lo mudado)."""
    texto = caminho.read_text(encoding="utf-8")
    lidos = {b.trecho: b for b in revisao_trechos.ler_blocos(texto, caminho.name)}
    trechos: list[_Trecho] = []
    atual: tuple[int, int, str, str] | None = None
    corpo: list[str] = []

    def fechar() -> None:
        if atual is None:
            return
        numero, total, trecho, titulo = atual
        fim = next((i for i, li in enumerate(corpo) if li.startswith("Decisão:")), len(corpo))
        d = lidos.get(trecho)
        # Brief 043: a nota do agente não é texto do trecho; a página a mostra à parte.
        texto_do_trecho = [li for li in corpo[:fim] if d is None or not d.nota or li != d.nota]
        trechos.append(
            _Trecho(
                numero=numero,
                total=total,
                trecho=trecho,
                titulo=titulo,
                texto="\n".join(texto_do_trecho).strip("\n"),
                decisao=d.decisao if d else None,
                motivo=d.motivo if d else "",
                versao=d.versao if d else "",
                erro=d.erro if d else "",
                so_esta=d.so_esta if d else False,
            )
        )

    for linha in texto.split("\n"):
        achado = revisao_trechos._BLOCO.match(linha)
        if achado:
            fechar()
            titulo = linha.split(" — ", 1)[1].rsplit("<!--", 1)[0].strip() if " — " in linha else ""
            atual = (int(achado.group(1)), int(achado.group(2)), achado.group(3), titulo)
            corpo = []
        elif atual is not None:
            corpo.append(linha)
    fechar()
    return trechos


def _formularios(estado: _Estado, rodada: str) -> list[tuple[str, Path]]:
    if revisao_fabrica.da_fabrica(rodada):  # brief 046
        return [
            (revisao_fabrica.peticao_do_formulario(c.name), c)
            for c in revisao_fabrica.formularios(estado.servicos.arquivos, rodada)
        ]
    pasta = revisao_trechos.pasta_de_aprovacao(estado.servicos.arquivos, rodada)
    if not pasta.is_dir():
        return []
    achados = [(m.group(1), c) for c in sorted(pasta.iterdir()) if (m := _FORMULARIO.match(c.name))]
    return achados


def _todas_as_rodadas(estado: _Estado) -> list[str]:
    raiz = estado.servicos.arquivos.raiz / revisao_trechos.PASTA_APROVACAO
    if not raiz.is_dir():
        return []
    return sorted(
        p.name
        for p in raiz.iterdir()
        if (revisao_trechos.RODADA.match(p.name) or revisao_fabrica.da_fabrica(p.name))
        and _formularios(estado, p.name)
    )


def _rodadas(estado: _Estado) -> tuple[list[str], int]:
    """As do seletor e quantos ensaios antigos ficaram de fora (brief 054). O ensaio
    pedido pelo Terminal (`--rodada`) continua no seletor."""
    todas = _todas_as_rodadas(estado)
    antigos = revisao_fabrica.ensaios_antigos(todas, estado.servicos) - {estado.rodada}
    return [r for r in todas if r not in antigos], len(antigos)


def _ficha(estado: _Estado, rodada: str, caso: str) -> FichaEscolha | None:
    caminho = f"{revisao_trechos.PASTA_BASE}/{rodada}/aprovadas/{caso}_ficha_escolha.json"
    arquivos = estado.servicos.arquivos
    if revisao_fabrica.da_fabrica(rodada):  # brief 046
        return revisao_fabrica.ficha_escolha(caso, arquivos)
    return arquivos.ler_json(caminho, FichaEscolha) if arquivos.existe(caminho) else None


def _rotulo(estado: _Estado, rodada: str, caso: str, ficha: FichaEscolha | None) -> str:
    if ficha is None:
        return caso
    if revisao_fabrica.da_fabrica(rodada):  # brief 046: a leitura de publicação e as amostras
        return revisao_fabrica.rotulo_do_cartao(caso, estado.servicos.arquivos) + ficha.rotulo
    return ficha.rotulo


def _codigo(banco: elementos.Banco, trecho: str) -> str:
    """O elemento do trecho; nos cartões gerais e nos das amostras, o nome do cartão."""
    return revisao_fabrica.cartao_do_trecho(trecho) or banco.codigo_de(trecho)


def _da_fabrica(rodada: str, trecho: str) -> dict[str, Any]:
    """Brief 046: o que a página precisa saber para mostrar o cartão."""
    return {
        "fabrica": revisao_fabrica.da_fabrica(rodada),
        "especie": revisao_fabrica.especie_do_trecho(trecho),
    }


def _contagem(trechos: list[_Trecho]) -> dict[str, int]:
    return {
        "total": len(trechos),
        "revisados": sum(t.decisao is not None for t in trechos),
        "aprovados": sum(t.decisao == "aprovo" for t in trechos),
        "reprovados": sum(t.decisao == "reprovo" for t in trechos),
    }


def _validar_rodada(rodada: str) -> str:
    if not revisao_trechos.RODADA.match(rodada) and not revisao_fabrica.da_fabrica(rodada):
        raise ErroPedido(f"rodada {rodada!r}: b, e ou r e dois dígitos (b01, e01, r01...)")
    return rodada


def _validar_rodada_de_modelos(rodada: str) -> str:
    """As variantes são só das petições-modelo (brief 046)."""
    if not revisao_trechos.RODADA.match(rodada):
        raise ErroPedido(f"rodada {rodada!r}: b e dois dígitos (b01, b02...)")
    return rodada


# ---------------------------------------------------------------------------
# Rotas
# ---------------------------------------------------------------------------


def _api_rodadas(estado: _Estado, _: dict[str, str]) -> dict[str, Any]:
    lista = []
    rodadas, antigos = _rodadas(estado)
    for rodada in rodadas:
        trechos = [t for _, c in _formularios(estado, rodada) for t in _trechos_do_formulario(c)]
        contagem = _contagem(trechos)
        lista.append(
            {
                "rodada": rodada,
                "peticoes": len(_formularios(estado, rodada)),
                "trechos": contagem["total"],
                "revisados": contagem["revisados"],
            }
        )
    inicial = estado.rodada or (lista[0]["rodada"] if lista else None)
    return {"rodadas": lista, "inicial": inicial, "ensaios_antigos": antigos}


def _api_peticoes(estado: _Estado, q: dict[str, str]) -> dict[str, Any]:
    rodada = _validar_rodada(q.get("rodada", ""))
    pendentes: dict[tuple[str, str], int] = {}
    for s in sugestao_elemento.estados(estado.servicos.arquivos).values():
        if s.situacao == "pendente":
            for chave in dict.fromkeys((t.rodada, t.caso) for t in s.trechos):
                pendentes[chave] = pendentes.get(chave, 0) + 1
    situacoes = pendencia.situacoes(estado.servicos.arquivos)  # brief 044
    lista = []
    for caso, caminho in _formularios(estado, rodada):
        ficha = _ficha(estado, rodada, caso)
        trechos = _trechos_do_formulario(caminho)
        lista.append(
            {
                "id": caso,
                "rotulo": _rotulo(estado, rodada, caso, ficha),
                "tipo": ficha.tipo if ficha else "",
                "materia": ficha.materia.replace("_", " ") if ficha else "",
                **_contagem(trechos),
                "a_revisar": pendencia.a_revisar(situacoes, rodada, caso),
                "atualizados": sum(revisao_trechos.ATUALIZADO in t.titulo for t in trechos),
                "sugestoes": pendentes.get((rodada, caso), 0),  # brief 037
            }
        )
    aberta = revisao_trechos._aplicacao_aberta(rodada, estado.servicos.arquivos)
    return {
        "rodada": rodada,
        "peticoes": lista,
        # Brief 059: as regras têm aba própria; a lista só leva a ela.
        "guardrails": {
            "total": len(guardrails.todos(estado.servicos.arquivos)),
            "esperam": guardrails.esperam(estado.servicos.arquivos),
        },
        "interrompida": aberta is not None and not estado.rodando,  # brief 057
    }


def _pendentes(estado: _Estado) -> list[AtualizacaoTrecho]:
    linhas = estado.servicos.arquivos.ler_linhas(atualizacao.ATUALIZACOES, AtualizacaoTrecho)
    return [a for a in linhas if a.situacao == "a_revisar"]


def _api_peticao(estado: _Estado, q: dict[str, str]) -> dict[str, Any]:
    rodada = _validar_rodada(q.get("rodada", ""))
    caso = q.get("id", "")
    caminho = dict(_formularios(estado, rodada)).get(caso)
    if caminho is None:
        raise ErroPedido(f"{caso!r}: não há formulário na rodada {rodada}")
    arquivos = estado.servicos.arquivos
    ficha = _ficha(estado, rodada, caso)
    origens = (
        {o.trecho_novo: o for o in atualizacao.origens_da_peticao(arquivos, rodada, caso)}
        if ficha
        else {}
    )
    correcoes = {c.id: c for c in revisao_trechos.ler_correcoes(arquivos)}
    pendentes = {a.trecho: a for a in _pendentes(estado) if (a.rodada, a.caso) == (rodada, caso)}
    banco = elementos.Banco(arquivos)
    decisoes = banco.ultimas_decisoes()  # brief 059
    todas = variantes.todas(arquivos)  # brief 038
    nenhuma = banco.nenhuma_variante()  # brief 043
    situacoes = pendencia.situacoes(arquivos)  # brief 044
    trechos = []
    da_peticao: set[tuple[str, str]] | None = None  # brief 059: lidos só se preciso
    for t in _trechos_do_formulario(caminho):
        avisos: list[str] = []
        if t.decisao == "reprovo" and t.versao and ficha is not None:
            if da_peticao is None:
                da_peticao = revisao_trechos.dados_da_peticao(arquivos, rodada, caso)
            avisos = revisao_trechos.dados_de_outra_peticao(t.versao, da_peticao)
        o = origens.get(t.trecho)
        troca = None
        if o is not None:
            c = correcoes.get(o.causa)
            troca = {
                "origem": o.origem,
                "causa": o.causa,
                "correcao": c.classificada.texto if c else "",
                "motivo": c.motivo if c else "",
                "texto_antigo": o.texto_antigo,
                "texto_novo": o.texto_novo,
                "justificativa": o.justificativa,
                "avisos": o.avisos,
                "versao": o.numero,
            }
        p = pendentes.get(t.trecho)
        situacao = situacoes[(rodada, caso, t.numero)]
        codigo = _codigo(banco, t.trecho)
        do_elemento = [] if revisao_fabrica.da_fabrica(rodada) else todas.get(codigo, [])
        variante = variantes.que_existe(todas, codigo, banco.variante_de(t.trecho))
        trechos.append(
            {
                "numero": t.numero,
                "total": t.total,
                "trecho": t.trecho,
                "codigo": codigo,
                # Brief 038: a variante do trecho e as do elemento, para "Trocar variante".
                "variante": variante,
                "variante_nome": variantes.nome_da_variante(arquivos, variante),
                # Brief 043: a justificativa da classificação que não achou variante.
                "sem_variante_porque": (
                    nenhuma[t.trecho].motivo if variante is None and t.trecho in nenhuma else ""
                ),
                "variantes": [{"id": v.id, "nome": v.nome} for v in do_elemento],
                "nome": t.titulo.replace(f" — {revisao_trechos.ATUALIZADO}", ""),
                "texto": t.texto,
                "decisao": t.decisao,
                "motivo": t.motivo,
                "versao": t.versao,
                "so_esta": t.so_esta,  # brief 059
                "avisos": avisos,  # brief 059
                # A correção que ficou só nesta petição não vira modelo.
                "so_dela": (
                    (d := decisoes.get((t.trecho, rodada, caso))) is not None and d.so_esta_peticao
                ),
                "erro": t.erro,
                "atualizado": revisao_trechos.ATUALIZADO in t.titulo,
                "troca": troca,
                "subtitulo_a_repor": (  # brief 058
                    atualizacao.subtitulo_a_repor(arquivos, rodada, caso, t.trecho, t.texto)
                    if ficha is not None and not revisao_fabrica.da_fabrica(rodada)
                    else ""
                ),
                "a_revisar": {"origem": p.origem, "motivo": p.motivo} if p else None,
                "pendente": situacao.pendente,
                "rotulo": situacao.rotulo,
                **_da_fabrica(rodada, t.trecho),
            }
        )
    return {
        "rodada": rodada,
        "id": caso,
        "rotulo": _rotulo(estado, rodada, caso, ficha),
        "materia": ficha.materia.replace("_", " ") if ficha else "",
        "tese": ficha.tese if ficha else "",
        "trechos": trechos,
    }


def _api_parecidos(estado: _Estado, q: dict[str, str]) -> dict[str, Any]:
    trecho = q.get("trecho", "")
    if not trecho:
        raise ErroPedido("falta o trecho")
    arquivos = estado.servicos.arquivos
    banco = elementos.Banco(arquivos)
    codigo = _codigo(banco, trecho)
    do_elemento = variantes.todas(arquivos).get(codigo, [])  # brief 038
    situacoes = pendencia.situacoes(arquivos)  # brief 044
    lista = []
    for rodada in _todas_as_rodadas(estado):
        for caso, caminho in _formularios(estado, rodada):
            for t in _trechos_do_formulario(caminho):
                if _codigo(banco, t.trecho) == codigo:
                    lista.append(
                        {
                            "rodada": rodada,
                            "id": caso,
                            "trecho": t.trecho,
                            "numero": t.numero,
                            "total": t.total,
                            "nome": t.titulo.replace(f" — {revisao_trechos.ATUALIZADO}", ""),
                            "texto": t.texto,
                            "decisao": t.decisao,
                            "motivo": t.motivo,
                            "versao": t.versao,
                            "so_esta": t.so_esta,  # brief 059
                            "erro": t.erro,
                            "igual": t.trecho == trecho,
                            "pendente": situacoes[(rodada, caso, t.numero)].pendente,
                            "rotulo": situacoes[(rodada, caso, t.numero)].rotulo,
                            "variante": variantes.que_existe(
                                {codigo: do_elemento}, codigo, banco.variante_de(t.trecho)
                            ),
                            **_da_fabrica(rodada, t.trecho),
                        }
                    )
    return {
        "codigo": codigo,
        "trechos": lista,
        "variantes": [{"id": v.id, "nome": v.nome} for v in do_elemento],
    }


def _api_sugestoes(estado: _Estado, _: dict[str, str]) -> dict[str, Any]:
    """Brief 037: as sugestões de elemento, com os trechos que cada uma cobre."""
    arquivos = estado.servicos.arquivos
    catalogo = elementos.ler_catalogo_gravado(arquivos)
    nomes = {e.codigo: e.nome for e in catalogo.elementos}
    banco = elementos.Banco(arquivos)
    lista = []
    for s in sugestao_elemento.estados(arquivos).values():
        trechos = []
        for t in s.trechos:
            exemplo = banco.exemplo(t.trecho)
            ficha = _ficha(estado, t.rodada, t.caso)
            trechos.append(
                {
                    "rodada": t.rodada,
                    "id": t.caso,
                    "trecho": t.trecho,
                    "rotulo": ficha.rotulo if ficha else "",
                    "titulo": exemplo.bloco_titulo if exemplo else "",
                    "texto": exemplo.texto if exemplo else "",
                }
            )
        nome = s.ficha.nome if s.acao == "criar_novo" and s.ficha else nomes.get(s.codigo, "")
        lista.append(
            {
                "id": s.id,
                "situacao": s.situacao,
                "acao": s.acao,
                "codigo": s.codigo,
                "nome": nome,
                "ficha": s.ficha.model_dump() if s.ficha else None,
                "bloco": s.bloco,
                "tipo_peca": s.tipo_peca,
                "justificativa": s.justificativa,
                "observacao": s.observacao,
                "trechos": trechos,
            }
        )
    return {"sugestoes": lista, "pendentes": sum(s["situacao"] == "pendente" for s in lista)}


def _post_sugestao(estado: _Estado, corpo: dict[str, Any]) -> dict[str, Any]:
    try:
        s = sugestao_elemento.validar(
            _texto(corpo, "id"),
            _texto(corpo, "decisao"),
            _texto(corpo, "observacao"),
            estado.servicos,
        )
    except sugestao_elemento.ErroSugestao as erro:
        raise ErroPedido(str(erro)) from None
    return {"id": s.id, "situacao": s.situacao}


# ---------------------------------------------------------------------------
# Variantes (brief 038)
# ---------------------------------------------------------------------------


def _api_variantes(estado: _Estado, _: dict[str, str]) -> dict[str, Any]:
    """As propostas de variantes novas e a tabela de cobertura."""
    arquivos = estado.servicos.arquivos
    catalogo = elementos.ler_catalogo_gravado(arquivos)
    nomes = {e.codigo: e.nome for e in catalogo.elementos}
    propostas = [
        {
            "id": p.id,
            "codigo": p.codigo,
            "nome": nomes.get(p.codigo, p.codigo),
            "situacao": p.situacao,
            "tipos": p.tipos,
            "observacao": p.observacao,
            "origem": {"rodada": p.rodada, "id": p.caso, "trecho": p.trecho},
            "variantes": [v.model_dump() for v in p.variantes],
        }
        for p in variantes.estados(arquivos).values()
    ]
    cobertura = [
        {
            "codigo": li.codigo,
            "variante": li.variante,
            "nome": li.nome,
            "tipo": li.tipo,
            "quantas": li.quantas,
            "falta": li.falta,
        }
        for li in variantes.cobertura(arquivos)
    ]
    return {
        "propostas": propostas,
        "pendentes": sum(p["situacao"] == "pendente" for p in propostas),
        "pedidas": sum(p["situacao"] == "pedida" for p in propostas),
        "cobertura": cobertura,
    }


def _post_variante(estado: _Estado, corpo: dict[str, Any]) -> dict[str, Any]:
    """ "Trocar variante": vale como correção do banco, sem API."""
    try:
        variantes.trocar(
            _validar_rodada_de_modelos(_texto(corpo, "rodada")),
            _texto(corpo, "id"),
            _texto(corpo, "trecho"),
            _texto(corpo, "variante"),
            estado.servicos,
        )
    except variantes.ErroVariantes as erro:
        raise ErroPedido(str(erro)) from None
    return {"salvo": True}


def _post_pedir_variantes(estado: _Estado, corpo: dict[str, Any]) -> dict[str, Any]:
    """ "Este elemento tem tipos diferentes": grava o pedido de proposta."""
    trecho = _texto(corpo, "trecho")
    codigo = elementos.Banco(estado.servicos.arquivos).codigo_de(trecho)
    try:
        p = variantes.pedir(
            codigo,
            _texto(corpo, "tipos"),
            _validar_rodada_de_modelos(_texto(corpo, "rodada")),
            _texto(corpo, "id"),
            trecho,
            estado.servicos,
        )
    except (variantes.ErroVariantes, revisao_trechos.ErroRevisao) as erro:
        raise ErroPedido(str(erro)) from None
    return {"id": p.id, "situacao": p.situacao, "codigo": p.codigo}


def _post_validar_variantes(estado: _Estado, corpo: dict[str, Any]) -> dict[str, Any]:
    try:
        p = variantes.validar(
            _texto(corpo, "id"),
            _texto(corpo, "decisao"),
            _texto(corpo, "observacao"),
            estado.servicos,
        )
    except variantes.ErroVariantes as erro:
        raise ErroPedido(str(erro)) from None
    return {"id": p.id, "situacao": p.situacao}


def _api_andamento(estado: _Estado, _: dict[str, str]) -> dict[str, Any]:
    with estado.trava:
        return {
            "rodando": estado.rodando,
            "linhas": list(estado.linhas),
            "erro": estado.erro,
            "resultado": estado.resultado,
            # Brief 057: "37 de 88 trechos", e se há o que continuar.
            "trechos": f"{estado.feitos} de {estado.total} trechos" if estado.total else "",
            "continuar": estado.continuar,
            "alerta": ALERTA if passou_do_alerta(estado.servicos) else "",  # brief 043
        }


def _texto(corpo: dict[str, Any], nome: str) -> str:
    valor = corpo.get(nome, "")
    if not isinstance(valor, str):
        raise ErroPedido(f"{nome}: texto")
    return valor


def _lido(corpo: dict[str, Any]) -> tuple[str, str, str] | None:
    """Brief 041: a decisão, o motivo e a versão que a página leu do servidor."""
    lido = corpo.get("lido")
    if lido is None:
        return None
    if not isinstance(lido, dict):
        raise ErroPedido("lido: objeto com decisao, motivo e versao")
    return _texto(lido, "decisao"), _texto(lido, "motivo"), _texto(lido, "versao")


def _post_decisao(estado: _Estado, corpo: dict[str, Any]) -> dict[str, Any]:
    rodada, caso = _texto(corpo, "rodada"), _texto(corpo, "id")
    raiz = estado.servicos.arquivos.raiz
    caminho = raiz / revisao_trechos.PASTA_APROVACAO / rodada / f"{caso}_revisao.md"
    if not dentro_das_pastas(raiz, caminho):
        raise ErroPedido("caminho fora de peticoes_para_aprovar/ e de saida/: recusado")
    if not corpo.get("confirmado") and (repetido := _ja_corrigido(estado, rodada, caso, corpo)):
        return {"salvo": False, "repetido": repetido, "avisos": []}
    try:
        decisao, motivo, versao = revisao_trechos.salvar_decisao(
            estado.servicos.arquivos,
            rodada,
            caso,
            _texto(corpo, "trecho"),
            _texto(corpo, "decisao"),
            _texto(corpo, "motivo"),
            _texto(corpo, "versao"),
            _lido(corpo),
            _marca(corpo),
        )
    except revisao_trechos.TrechoMudou as erro:
        raise ErroTrechoMudou(str(erro)) from None
    except revisao_trechos.ErroRevisao as erro:
        raise ErroPedido(str(erro)) from None
    # Brief 056: a norma que só passa a existir na fábrica com esta correção, para a página
    # dizer em uma linha. Brief 057: só a da versão correta; a do motivo pode ser proibida, e
    # quem diz é a leitura da correção.
    escrito = versao if decisao == "reprovo" else ""
    return {
        "salvo": True,
        "lido": {"decisao": decisao, "motivo": motivo, "versao": versao},
        "normas_novas": propagacao.normas_novas(escrito, estado.servicos),
        "repetido": "",
        "avisos": _de_outra_peticao(estado, rodada, caso, escrito),
    }


def _marca(corpo: dict[str, Any]) -> bool | None:
    """Brief 059: "Corrigir só esta petição" põe a marca, "Salvar correção" a tira, e sair do
    campo, sem dizer nada, a deixa como está."""
    marca = corpo.get("so_esta")
    if marca is not None and not isinstance(marca, bool):
        raise ErroPedido("so_esta: verdadeiro ou falso")
    return marca


def _ja_corrigido(estado: _Estado, rodada: str, caso: str, corpo: dict[str, Any]) -> str:
    """Brief 059, seção 6: o aviso que segura a gravação até o segundo clique."""
    if _texto(corpo, "decisao") != "reprovo" or caso not in dict(_formularios(estado, rodada)):
        return ""
    ja = revisao_trechos.ja_corrigido(
        estado.servicos.arquivos,
        rodada,
        caso,
        _texto(corpo, "trecho"),
        _texto(corpo, "motivo"),
        _texto(corpo, "versao"),
    )
    return revisao_trechos.JA_CORRIGIDO if ja else ""


def _de_outra_peticao(estado: _Estado, rodada: str, caso: str, versao: str) -> list[str]:
    if not versao or _ficha(estado, rodada, caso) is None:
        return []
    da_peticao = revisao_trechos.dados_da_peticao(estado.servicos.arquivos, rodada, caso)
    return revisao_trechos.dados_de_outra_peticao(versao, da_peticao)


def _das_novidades(estado: _Estado, rodada: str) -> tuple[revisao_trechos.Estimativa, str]:
    """A estimativa e a assinatura das decisões que ela leu."""
    servicos = estado.servicos
    # Brief 046: os mesmos passos, com as regras das petições da fábrica.
    if revisao_fabrica.da_fabrica(rodada):
        novidades = revisao_fabrica.novidades_da_rodada(rodada, servicos.arquivos)
        return (
            revisao_fabrica.estimar(rodada, servicos, novidades),
            revisao_fabrica.assinatura(rodada, servicos, novidades),
        )
    novidades = revisao_trechos.novidades_da_rodada(rodada, servicos.arquivos)
    return (
        revisao_trechos.estimar(rodada, servicos, novidades),
        revisao_trechos.assinatura(rodada, servicos, novidades),
    )


def _guardar_estimativa(
    estado: _Estado, rodada: str, e: revisao_trechos.Estimativa, assinatura: str
) -> dict[str, Any]:
    codigo = secrets.token_hex(8)
    with estado.trava:
        estado.estimada = _Estimada(codigo, rodada, assinatura, e.classificacoes)
    # Brief 055: o provável nunca passa do máximo mostrado; se não cabe nele, a página avisa.
    provavel = propagacao.previsao_provavel(e.alcances)
    cabe = provavel is None or provavel <= e.custo_milionesimos
    return {
        "codigo": codigo,
        "retomar": e.retomar,
        "interrompida": e.interrompida,  # brief 054
        "decisoes": e.decisoes,
        "classificacoes": e.classificacoes,
        "versoes": e.versoes,
        "so_nesta": e.so_nesta,  # brief 059
        "trechos": e.trechos,
        "chamadas": e.chamadas,  # brief 043
        "dolares": propagacao.em_dolares(e.custo_milionesimos),
        "provavel_dolares": (
            propagacao.em_dolares(min(provavel, e.custo_milionesimos))
            if provavel is not None
            else None
        ),
        "provavel_cabe": cabe,
        "aviso": e.aviso,
        "limite_dolares": e.limite_centavos / 100,
        "avisos": list(e.avisos),  # brief 041
        # Brief 054: por correção, o que muda no banco inteiro.
        "alcance": [_do_alcance(a) for a in e.alcances],
        "fora": list(e.fora),
        "limite_por_aplicacao": (
            estado.servicos.config.geral.acervo.limite_por_aplicacao_centavos / 100
        ),
        "lidas_pela_local": list(e.lidas_pela_local),  # brief 057
    }


def _do_alcance(a: propagacao.Alcance) -> dict[str, Any]:
    return {
        "causa": "" if a.causa.startswith("nova:") else a.causa,
        "nome": a.nome,
        "iguais": a.iguais,
        "formas": a.formas,
        "ler": a.ler,
        "trechos": a.trechos,  # brief 057: os que têm esses textos
        # Brief 058: os pedidos à API, e se a escrita espera o clique do responsável.
        "leituras": a.leituras,
        "conferencias": a.conferencias,
        "escolhe_norma": a.escolhe_norma,
        "reescrever": a.reescrever,
        "prontas": a.prontas,  # brief 055
        "desfeitas": a.desfeitas,
        "descarte": a.descarte,
    }


def _post_estimar(estado: _Estado, corpo: dict[str, Any]) -> dict[str, Any]:
    rodada = _validar_rodada(_texto(corpo, "rodada"))
    try:
        e, assinatura = _das_novidades(estado, rodada)
    except revisao_trechos.ErroRevisao as erro:
        raise ErroPedido(str(erro)) from None
    return _guardar_estimativa(estado, rodada, e, assinatura)


def _assinatura_de_levar(estado: _Estado) -> str:
    return repr([c.id for c in propagacao.causas(estado.servicos)])


def _post_estimar_levar(estado: _Estado, _: dict[str, Any]) -> dict[str, Any]:
    """Brief 054: o que o botão "Levar ao banco o que já foi decidido" mudaria."""
    e = revisao_trechos.estimar_levar(estado.servicos)
    return _guardar_estimativa(estado, LEVAR, e, _assinatura_de_levar(estado))


def _da_local(lista: list[propagacao.DaLocal], servicos: Servicos) -> dict[str, Any]:
    """Brief 058, seção 4: quanto do que ela escreveu a API aceitou."""
    por_causa = {x.causa: x for x in lista}
    return {
        "frase": propagacao.frase_da_local(lista),
        "avisos": [
            {"frase": frase, "casos": propagacao.casos_recusados(por_causa[causa], servicos)}
            for causa, frase in propagacao.avisos_da_local(lista, servicos)
        ],
    }


def _do_envio(envio: propagacao.Envio | None, servicos: Servicos) -> dict[str, Any]:
    """Quantos casos e o custo de mandá-los para a API."""
    provavel = envio.provavel if envio is not None else 0
    limite = servicos.config.geral.acervo.limite_por_aplicacao_centavos
    return {
        "casos": envio.casos if envio is not None else 0,
        "trechos": envio.trechos if envio is not None else 0,
        "provavel_dolares": propagacao.em_dolares(provavel) if provavel is not None else None,
        "maximo_dolares": propagacao.em_dolares(envio.maximo if envio is not None else 0),
        "limite_dolares": limite / 100,
    }


def _resumo(r: revisao_trechos.ResultadoRevisao, servicos: Servicos) -> dict[str, Any]:
    feitas = r.atualizacoes
    return {
        "aprovados": len(r.aprovados),
        "reprovados": len(r.reprovados),
        "desfeitos": len(r.desfeitos),  # brief 041
        "avisos": list(r.avisos),  # brief 041
        "correcoes": len(r.correcoes),
        "versoes": len(r.versoes),
        "banco": sum(
            n for x in r.no_banco for k, n in x.contas.items() if k not in ("mantido", "duvida")
        ),  # brief 054
        "olhados": len(feitas),
        "atualizados": sum(a.situacao == "atualizado" for a in feitas),
        "mantidos": sum(a.situacao == "mantido" for a in feitas),
        "dificeis": len(propagacao.duvidas(servicos)),  # brief 057
        "custo_dos_casos": _do_envio(propagacao.custo_dos_casos(servicos), servicos),  # brief 058
        "da_local": _da_local(r.da_local, servicos),
        "vistos": list(r.vistos),
        "a_refazer": len(r.a_refazer),
        "dolares": round(r.custo_milionesimos / revisao_trechos.MILIONESIMOS_POR_DOLAR, 2),
        "arquivo": str(r.arquivo) if r.arquivo else None,
    }


def _conferir_estimativa(estado: _Estado, rodada: str, codigo: str) -> None:
    """Brief 043: só se aplica o que foi estimado e mostrado; o código vale uma vez."""
    estimada = estado.estimada
    if estimada is None or not codigo or (estimada.codigo, estimada.rodada) != (codigo, rodada):
        raise ErroPedido("falta a estimativa: clique de novo em Aplicar revisão")
    try:
        if rodada == LEVAR:
            agora = _assinatura_de_levar(estado)
        elif revisao_fabrica.da_fabrica(rodada):
            agora = revisao_fabrica.assinatura(rodada, estado.servicos)
        else:
            agora = revisao_trechos.assinatura(rodada, estado.servicos)
    except revisao_trechos.ErroRevisao as erro:
        raise ErroPedido(str(erro)) from None
    estado.estimada = None
    if agora != estimada.assinatura:
        raise ErroPedido(
            "as decisões mudaram depois da estimativa: nada foi aplicado; clique de novo em "
            "Aplicar revisão para ver a estimativa nova"
        )
    if estimada.classificacoes:  # brief 054: o alcance ainda não foi mostrado
        raise ErroPedido("há correção por classificar: clique de novo em Aplicar revisão")


def _em_segundo_plano(
    estado: _Estado,
    trabalho: Callable[[Callable[[str], None]], dict[str, Any]],
    rodada: str = "",
) -> dict[str, Any]:
    """Começa o trabalho e responde na hora; a página acompanha por `/api/andamento`.
    `rodada`: a que está sendo aplicada, para o botão "Continuar" (brief 057)."""
    estado.rodando, estado.linhas, estado.erro, estado.resultado = True, [], None, None
    estado.feitos = estado.total = 0
    estado.continuar = ""
    estado.parar.clear()

    def anotar(linha: str) -> None:
        with estado.trava:
            estado.linhas.append(linha)

    def trabalhar() -> None:
        resultado: dict[str, Any] | None = None
        erro: str | None = None
        continuar = ""
        try:
            resultado = trabalho(anotar)
        except revisao_trechos.Parada as parada:
            erro = _da_parada(estado, parada)
            continuar = rodada if parada.frase else ""
        except (revisao_trechos.ErroRevisao, guardrails.ErroGuardrails) as falha:
            # a frase é para o responsável
            erro = str(falha)
        except Exception as falha:  # a página mostra a falha em vez de travar
            erro = f"{type(falha).__name__}: {falha}"
        with estado.trava:
            estado.rodando, estado.erro, estado.resultado = False, erro, resultado
            estado.continuar = continuar

    estado.trabalho = threading.Thread(target=trabalhar, daemon=True)
    estado.trabalho.start()
    return {"iniciado": True}


def _da_parada(estado: _Estado, parada: revisao_trechos.Parada) -> str:
    if parada.frase:  # brief 057
        return parada.frase
    if parada.situacao != "limite":
        return (
            f"parou ({parada.situacao}): clique em Aplicar revisão e em Retomar; "
            "o que já foi feito não é pedido de novo"
        )
    limite = estado.servicos.config.geral.acervo.limite_por_aplicacao_centavos / 100
    return (
        f"parou no limite de US$ {limite:.2f} por envio à API. O que já foi feito está "
        "guardado, e nada é pedido duas vezes: para continuar, faça o mesmo de novo; os casos "
        "difíceis que faltaram continuam na aba deles"
    )


def _post_classificar(estado: _Estado, corpo: dict[str, Any]) -> dict[str, Any]:
    """Brief 054: o primeiro passo do "Aplicar revisão": a IA classifica o que é novo."""
    rodada = _validar_rodada(_texto(corpo, "rodada"))

    def classificar(anotar: Callable[[str], None]) -> dict[str, Any]:
        if revisao_fabrica.da_fabrica(rodada):
            revisao_fabrica.classificar_rodada(rodada, estado.servicos, anotar, estado.controle)
        else:
            revisao_trechos.classificar_rodada(rodada, estado.servicos, anotar, estado.controle)
        return {"classificado": True}

    return _em_segundo_plano(estado, classificar)


def _post_aplicar(estado: _Estado, corpo: dict[str, Any]) -> dict[str, Any]:
    rodada = _validar_rodada(_texto(corpo, "rodada"))
    _conferir_estimativa(estado, rodada, _texto(corpo, "codigo"))
    return _aplicar(estado, rodada)


def _aplicar(estado: _Estado, rodada: str) -> dict[str, Any]:
    da_fabrica = revisao_fabrica.da_fabrica(rodada)
    modulo = revisao_fabrica.aplicar if da_fabrica else revisao_trechos.aplicar

    def aplicar(anotar: Callable[[str], None]) -> dict[str, Any]:
        servicos = estado.servicos
        feito = modulo(rodada, servicos, avisar=anotar, controle=estado.controle)
        return _resumo(feito, servicos)

    return _em_segundo_plano(estado, aplicar, rodada)


def _post_continuar(estado: _Estado, corpo: dict[str, Any]) -> dict[str, Any]:
    """Brief 057, seção 3: o resto da aplicação que parou, sem decisão nova. Brief 058: e só
    se couber no custo que o responsável já confirmou; senão, o caminho é "Aplicar revisão",
    que mostra tudo antes."""
    rodada = _validar_rodada(_texto(corpo, "rodada"))
    try:
        e, _ = _das_novidades(estado, rodada)
    except revisao_trechos.ErroRevisao as erro:
        raise ErroPedido(str(erro)) from None
    if not e.interrompida:
        raise ErroPedido("não há trabalho parado nesta rodada")
    if e.decisoes or e.classificacoes:
        raise ErroPedido("há decisão nova: clique em Aplicar revisão, que continua o trabalho")
    if not revisao_trechos.cabe_continuar(rodada, e, estado.servicos):
        raise ErroPedido(
            "o que falta passa do custo confirmado: clique em Aplicar revisão, que mostra o "
            "custo e continua o trabalho"
        )
    return _aplicar(estado, rodada)


def _post_parar(estado: _Estado, _: dict[str, Any]) -> dict[str, Any]:
    """A página fechou: a LLM local termina o pedido em curso e para. Nada se perde."""
    estado.parar.set()
    return {"parando": estado.rodando}


def _post_levar(estado: _Estado, corpo: dict[str, Any]) -> dict[str, Any]:
    """Brief 054: só as trocas sem IA das correções e regras que já existem."""
    _conferir_estimativa(estado, LEVAR, _texto(corpo, "codigo"))

    def levar(anotar: Callable[[str], None]) -> dict[str, Any]:
        revisao_trechos.levar(estado.servicos, anotar)
        return {"levado": True}

    return _em_segundo_plano(estado, levar)


def _parte(corpo: dict[str, Any]) -> int | None:
    parte = corpo.get("parte")
    if parte is not None and (not isinstance(parte, int) or isinstance(parte, bool)):
        raise ErroPedido("parte: número")
    return parte


def _voltar(
    estado: _Estado, corpo: dict[str, Any], acao: Callable[..., propagacao.Volta]
) -> dict[str, Any]:
    """Desfazer ou refazer: em todas ou, com `peticao`, só nela."""
    causa = _texto(corpo, "causa")
    if not causa:
        raise ErroPedido("causa: qual correção")
    peticao, parte = _texto(corpo, "peticao") or None, _parte(corpo)

    def voltar(_: Callable[[str], None]) -> dict[str, Any]:
        volta = acao(causa, estado.servicos, peticao, parte)
        return {"voltaram": len(volta.mudadas), "ficaram": [list(x) for x in volta.nao_mudadas]}

    return _em_segundo_plano(estado, voltar)


def _post_desfazer(estado: _Estado, corpo: dict[str, Any]) -> dict[str, Any]:
    return _voltar(estado, corpo, propagacao.desfazer)


def _post_refazer(estado: _Estado, corpo: dict[str, Any]) -> dict[str, Any]:
    return _voltar(estado, corpo, propagacao.refazer)


def _api_propagacao(estado: _Estado, _: dict[str, str]) -> dict[str, Any]:
    """Brief 054: o resultado por correção, sem os textos, e o que ficou de fora."""
    lista = []
    for causa, itens in propagacao.resultado(estado.servicos):
        contas: dict[str, set[str]] = {}
        for i in itens:
            chave = i.camada if i.situacao == "mudou" else i.situacao
            contas.setdefault(chave, set()).add(i.peticao)
        lista.append(
            {
                "causa": causa.id,
                "nome": causa.nome,
                # Brief 062: o conserto volta com a petição inteira e a ficha.
                "inteira": causa.id == propagacao.CONSERTO.id,
                "contas": {k: len(ids) for k, ids in contas.items()},
                "itens": [
                    {
                        "peticao": i.peticao,
                        "parte": i.parte,
                        "situacao": i.situacao,
                        "camada": i.camada,
                        "motivo": i.motivo,
                    }
                    for i in itens
                ],
            }
        )
    lido = acervo.ler(estado.servicos)
    return {
        "causas": lista,
        "fora": [*lido.avisos, *(f"{id_}: {motivo}" for id_, motivo in lido.fora)],
        "duvidas": len(propagacao.duvidas(estado.servicos)),
        # Brief 061: o que a regra das citações não completou, da última vez que passou.
        "citacoes_a_completar": propagacao.citacoes_a_completar(estado.servicos.arquivos),
        "lista_das_citacoes": propagacao.CITACOES_A_COMPLETAR,
    }


def _api_troca(estado: _Estado, q: dict[str, str]) -> dict[str, Any]:
    """O antes e o depois de um trecho."""
    pedido = (q.get("causa"), q.get("peticao"), q.get("parte"))
    for causa, itens in propagacao.resultado(estado.servicos):
        for i in itens:
            if (causa.id, i.peticao, str(i.parte)) == pedido:
                return {"antes": i.antes, "depois": i.depois, "situacao": i.situacao}
    raise ErroPedido("esta troca não existe")


def _api_duvidas(estado: _Estado, _: dict[str, str]) -> dict[str, Any]:
    return {
        "duvidas": [
            {
                "id": d.id,
                "causa": d.causa,
                "nome": d.nome,
                "texto": d.texto,
                "proposta": d.proposta,
                "motivo": d.motivo,
                "vai_a_api": d.vai_a_api,  # brief 057
                "peticoes": sorted({peticao for peticao, _ in d.onde}),
            }
            for d in propagacao.duvidas(estado.servicos)
        ]
    }


def _ids(corpo: dict[str, Any]) -> list[str]:
    ids = corpo.get("ids")
    if not isinstance(ids, list) or not all(isinstance(x, str) for x in ids):
        raise ErroPedido("ids: lista de casos")
    return sorted(set(ids))


def _post_estimar_casos(estado: _Estado, corpo: dict[str, Any]) -> dict[str, Any]:
    """Brief 057, seção 4: a quantidade e o custo, antes de mandar os casos para a API."""
    ids = _ids(corpo)
    if estado.servicos.api_claude is None:
        raise ErroPedido(propagacao.SEM_CHAVE)
    try:
        envio = propagacao.estimar_envio(ids, estado.servicos)
    except revisao_trechos.ErroRevisao as erro:
        raise ErroPedido(str(erro)) from None
    codigo = secrets.token_hex(8)
    with estado.trava:
        estado.estimada = _Estimada(codigo, CASOS, repr(ids))
    return {"codigo": codigo, **_do_envio(envio, estado.servicos)}


def _api_custo_dos_casos(estado: _Estado, _: dict[str, str]) -> dict[str, Any]:
    """Brief 058, seção 2: o número e o custo de resolver todos os casos difíceis."""
    return _do_envio(propagacao.custo_dos_casos(estado.servicos), estado.servicos)


def _post_subtitulo(estado: _Estado, corpo: dict[str, Any]) -> dict[str, Any]:
    """Brief 058, seção 6: "Repor o subtítulo". Sem IA; não classifica e não propaga."""
    rodada, caso = _validar_rodada_de_modelos(_texto(corpo, "rodada")), _texto(corpo, "id")
    if (rodada, caso) not in {
        (r, ficha.id) for r, ficha in atualizacao.peticoes(estado.servicos.arquivos)
    }:
        raise ErroPedido("esta petição não está na rodada")
    try:
        feita = atualizacao.repor_subtitulo(rodada, caso, _texto(corpo, "trecho"), estado.servicos)
    except revisao_trechos.ErroRevisao as erro:
        raise ErroPedido(str(erro)) from None
    return {"trecho": feita.trecho_novo}


def _post_mandar_casos(estado: _Estado, corpo: dict[str, Any]) -> dict[str, Any]:
    """Só os casos da estimativa confirmada; o código vale uma vez."""
    ids, estimada = _ids(corpo), estado.estimada
    pedida = (_texto(corpo, "codigo"), CASOS, repr(ids))
    if estimada is None or (estimada.codigo, estimada.rodada, estimada.assinatura) != pedida:
        raise ErroPedido("falta a confirmação: clique de novo em Mandar para a API")
    estado.estimada = None

    def mandar(anotar: Callable[[str], None]) -> dict[str, Any]:
        feito = propagacao.mandar(ids, estado.servicos, anotar, estado.controle)
        return {
            "enviados": True,
            "mudados": feito.mudados,
            "mantidos": feito.mantidos,
            "dificeis": feito.dificeis,
            "vistos": feito.vistos,  # brief 058
        }

    return _em_segundo_plano(estado, mandar)


def _post_duvida(estado: _Estado, corpo: dict[str, Any]) -> dict[str, Any]:
    resposta = _texto(corpo, "resposta")
    if resposta not in ("fica", "proposta", "texto"):
        raise ErroPedido("resposta: fica, proposta ou texto")
    try:
        volta = propagacao.responder(
            _texto(corpo, "id"),
            resposta,  # type: ignore[arg-type]
            _texto(corpo, "texto"),
            estado.servicos,
        )
    except revisao_trechos.ErroRevisao as erro:
        raise ErroPedido(str(erro)) from None
    return {
        "mudadas": len(volta.mudadas),
        "ficaram": [list(x) for x in volta.nao_mudadas],
        "avisos": volta.avisos,  # brief 056
    }


# ---------------------------------------------------------------------------
# Guardrails (brief 059)
# ---------------------------------------------------------------------------


def _api_guardrails(estado: _Estado, _: dict[str, str]) -> dict[str, Any]:
    lista = [asdict(c) for c in guardrails.cartoes(estado.servicos)]
    return {
        "cartoes": [{**c, "problemas": [p.model_dump() for p in c["problemas"]]} for c in lista],
        "esperam": guardrails.esperam(estado.servicos.arquivos),
    }


def _post_guardrail(estado: _Estado, corpo: dict[str, Any]) -> dict[str, Any]:
    """Aprovar, corrigir o texto, desligar e ligar de novo: só grava a decisão."""
    acao = _texto(corpo, "acao")
    try:
        normas = guardrails.decidir(
            _texto(corpo, "id"), acao, _texto(corpo, "texto"), estado.servicos
        )
    except guardrails.ErroGuardrails as erro:
        raise ErroPedido(str(erro)) from None
    return {
        "frase": guardrails.NAO_VALE if acao == "desligar" else guardrails.VALE,
        "avisos": normas,
        "esperam": guardrails.esperam(estado.servicos.arquivos),
    }


def _post_estimar_guardrails(estado: _Estado, _: dict[str, Any]) -> dict[str, Any]:
    """O custo de "Procurar erros repetidos nos lotes", antes de gastar."""
    try:
        e = guardrails.estimar(estado.servicos)
    except guardrails.ErroGuardrails as erro:
        raise ErroPedido(str(erro)) from None
    codigo = secrets.token_hex(8)
    with estado.trava:
        estado.estimada = _Estimada(codigo, PROCURA, e.impressao)
    return {
        "codigo": codigo,
        "problemas": e.problemas,
        "peticoes": e.peticoes,
        "provavel": propagacao.em_dolares(e.provavel),
        "maximo": propagacao.em_dolares(e.maximo),
        "ja_lido": e.ja_lido,
    }


def _post_procurar_guardrails(estado: _Estado, corpo: dict[str, Any]) -> dict[str, Any]:
    estimada, codigo = estado.estimada, _texto(corpo, "codigo")
    if estimada is None or (estimada.codigo, estimada.rodada) != (codigo, PROCURA):
        raise ErroPedido("falta a confirmação: clique de novo em Procurar erros repetidos")
    estado.estimada = None
    try:
        impressao, _ = guardrails.ler_problemas(estado.servicos)
    except guardrails.ErroGuardrails as erro:
        raise ErroPedido(str(erro)) from None
    if impressao != estimada.assinatura:
        raise ErroPedido("o arquivo de problemas mudou: clique de novo para ver o custo")

    def procurar(anotar: Callable[[str], None]) -> dict[str, Any]:
        lida = guardrails.procurar(estado.servicos, anotar)
        return {"propostas": len(lida.propostas), "descartadas": len(lida.descartadas)}

    return _em_segundo_plano(estado, procurar)


ROTAS_GET: dict[str, Callable[[_Estado, dict[str, str]], dict[str, Any]]] = {
    "/api/rodadas": _api_rodadas,
    "/api/peticoes": _api_peticoes,
    "/api/peticao": _api_peticao,
    "/api/parecidos": _api_parecidos,
    "/api/andamento": _api_andamento,
    "/api/sugestoes": _api_sugestoes,  # brief 037
    "/api/variantes": _api_variantes,  # brief 038
    "/api/propagacao": _api_propagacao,  # brief 054
    "/api/propagacao/troca": _api_troca,  # brief 054
    "/api/duvidas": _api_duvidas,  # brief 054
    "/api/casos/custo": _api_custo_dos_casos,  # brief 058
    "/api/guardrails": _api_guardrails,  # brief 059
}
ROTAS_POST: dict[str, Callable[[_Estado, dict[str, Any]], dict[str, Any]]] = {
    "/api/decisao": _post_decisao,
    "/api/estimar": _post_estimar,
    "/api/aplicar": _post_aplicar,
    "/api/sugestao": _post_sugestao,  # brief 037
    "/api/variante": _post_variante,  # brief 038
    "/api/variantes/pedir": _post_pedir_variantes,  # brief 038
    "/api/variantes/validar": _post_validar_variantes,  # brief 038
    "/api/classificar": _post_classificar,  # brief 054
    "/api/levar/estimar": _post_estimar_levar,  # brief 054
    "/api/levar": _post_levar,  # brief 054
    "/api/desfazer": _post_desfazer,  # brief 054
    "/api/refazer": _post_refazer,  # brief 054
    "/api/duvida": _post_duvida,  # brief 054
    "/api/continuar": _post_continuar,  # brief 057
    "/api/parar": _post_parar,  # brief 057
    "/api/casos/estimar": _post_estimar_casos,  # brief 057
    "/api/casos/mandar": _post_mandar_casos,  # brief 057
    "/api/subtitulo": _post_subtitulo,  # brief 058
    "/api/guardrail": _post_guardrail,  # brief 059
    "/api/guardrails/estimar": _post_estimar_guardrails,  # brief 059
    "/api/guardrails/procurar": _post_procurar_guardrails,  # brief 059
}


# As que só leem; toda outra rota de ROTAS_POST grava e passa pela trava (brief 041).
SO_LEITURA = frozenset(
    {
        "/api/estimar",
        "/api/levar/estimar",
        "/api/casos/estimar",
        "/api/guardrails/estimar",
    }
)
SEM_TRAVA = SO_LEITURA | {"/api/parar"}  # brief 057: parar só serve com o trabalho em curso


def _atender_post(estado: _Estado, caminho: str, corpo: dict[str, Any]) -> dict[str, Any]:
    """Uma gravação por vez, e nenhuma com a revisão sendo aplicada: `rodando` é lido e
    marcado dentro da mesma trava."""
    rota = ROTAS_POST[caminho]
    if caminho in SEM_TRAVA:
        return rota(estado, corpo)
    with estado.trava:
        if estado.rodando:
            raise ErroPedido("a revisão está sendo aplicada; espere terminar")
        return rota(estado, corpo)


def _manipulador(estado: _Estado) -> type[BaseHTTPRequestHandler]:
    class Manipulador(BaseHTTPRequestHandler):
        def log_message(self, formato: str, *args: Any) -> None:  # sem barulho no Terminal
            return

        def _responder(self, status: int, corpo: bytes, tipo: str) -> None:
            self.send_response(status)
            self.send_header("Content-Type", tipo)
            self.send_header("Content-Length", str(len(corpo)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(corpo)

        def _json(self, status: int, dados: dict[str, Any]) -> None:
            corpo = json.dumps(dados, ensure_ascii=False).encode("utf-8")
            self._responder(status, corpo, "application/json; charset=utf-8")

        def _atender(self, acao: Callable[[], dict[str, Any]]) -> None:
            """Todo erro vira resposta com a frase; a conexão nunca cai (brief 043)."""
            try:
                status, dados = 200, acao()
            except ErroOrigem as erro:
                status, dados = 403, {"erro": str(erro)}
            except (ErroPedido, ValueError) as erro:
                status = 400
                dados = {"erro": str(erro), "mudou": getattr(erro, "mudou", False)}
            except ErroArquivo as erro:
                status, dados = 500, {"erro": f"arquivo com erro: {erro}"}
            except Exception as erro:
                status, dados = 500, {"erro": f"{type(erro).__name__}: {erro}"}
            self._json(status, dados)

        def _conferir_origem(self) -> None:
            """Brief 043: outro site aberto no navegador não grava nem gasta."""
            assert isinstance(self.server, HTTPServer)
            porta = self.server.server_port
            nossos = [f"{nome}:{porta}" for nome in NOMES_DO_SERVIDOR]
            if self.headers.get("Host") not in nossos:
                raise ErroOrigem("pedido recusado: o endereço não é o desta página")
            origem = self.headers.get("Origin")
            if origem is not None and origem not in [f"http://{n}" for n in nossos]:
                raise ErroOrigem("pedido recusado: veio de outra página")
            tipo = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
            if tipo != "application/json":
                raise ErroOrigem("pedido recusado: o corpo tem de ser application/json")

        def do_GET(self) -> None:  # noqa: N802 - nome da biblioteca padrão
            partes = urlsplit(self.path)
            if partes.path in ("/", "/index.html"):
                pagina = PAGINA.read_text(encoding="utf-8").encode("utf-8")
                self._responder(200, pagina, "text/html; charset=utf-8")
                return
            rota = ROTAS_GET.get(partes.path)
            if rota is None:
                self._json(404, {"erro": "rota desconhecida"})
                return
            q = {k: v[0] for k, v in parse_qs(partes.query).items()}
            self._atender(lambda: rota(estado, q))

        def do_POST(self) -> None:  # noqa: N802 - nome da biblioteca padrão
            caminho = urlsplit(self.path).path
            if caminho not in ROTAS_POST:
                self._json(404, {"erro": "rota desconhecida"})
                return

            def gravar() -> dict[str, Any]:
                self._conferir_origem()
                tamanho = int(self.headers.get("Content-Length") or 0)
                corpo = json.loads(self.rfile.read(tamanho).decode("utf-8") or "{}")
                if not isinstance(corpo, dict):
                    raise ErroPedido("o corpo do pedido é um objeto JSON")
                return _atender_post(estado, caminho, corpo)

            self._atender(gravar)

    return Manipulador


class _Servidor(ThreadingHTTPServer):
    estado: _Estado

    def parar_o_trabalho(self) -> None:
        """Espera o pedido em curso, para a vez da LLM local ser devolvida na hora."""
        trabalho = self.estado.trabalho
        self.estado.parar.set()
        if trabalho is not None and trabalho.is_alive():
            trabalho.join()


def criar(servicos: Servicos, rodada: str | None, porta_inicial: int) -> _Servidor:
    """O servidor em 127.0.0.1, na primeira porta livre a partir de `porta_inicial`.

    Brief 046: antes, grava o formulário de cada petição da fábrica que ainda não tem."""
    if rodada is not None and not revisao_fabrica.da_fabrica(rodada):
        revisao_trechos._rodada(rodada)
    revisao_fabrica.preparar(servicos)
    estado = _Estado(servicos=servicos, rodada=rodada)
    manipulador = _manipulador(estado)
    tentadas = servicos.config.geral.revisao.portas_tentadas
    for porta in range(porta_inicial, porta_inicial + tentadas):
        try:
            http = _Servidor((HOST, porta), manipulador)
        except OSError:
            continue
        http.daemon_threads = True
        http.estado = estado
        return http
    raise revisao_trechos.ErroRevisao(
        f"nenhuma porta livre de {porta_inicial} a {porta_inicial + tentadas - 1}"
    )


def rodar(
    servicos: Servicos,
    rodada: str | None,
    avisar: Callable[[str], None] = print,
    abrir: Callable[[str], object] = webbrowser.open,
) -> None:
    """Sobe o servidor, abre o navegador e atende até o `Ctrl+C`."""
    arquivos = servicos.arquivos
    if rodada is not None and revisao_fabrica.da_fabrica(rodada):  # brief 046
        revisao_fabrica.preparar(servicos)
        if not revisao_fabrica.formularios(arquivos, rodada):
            raise revisao_trechos.ErroRevisao(
                f"a rodada {rodada} ainda não tem petição para revisar"
            )
    elif rodada is not None:
        revisao_trechos._rodada(rodada)
        pasta = revisao_trechos.pasta_de_aprovacao(arquivos, rodada)
        if not any(pasta.glob("B[0-9][0-9]*_revisao.md")):
            raise revisao_trechos.ErroRevisao(
                f"{revisao_trechos.PASTA_APROVACAO}/{rodada}/ não tem formulário de revisão: "
                f"rode antes `revisao --preparar --rodada {rodada}`"
            )
    http = criar(servicos, rodada, servicos.config.geral.revisao.porta_inicial)
    url = f"http://{HOST}:{http.server_address[1]}/"
    avisar(f"revisar: página em {url} (Ctrl+C aqui no Terminal encerra)")
    # Brief 046: a trava da página diz ao outro comando que é ela que está aberta.
    with revisao_trechos.travar_pagina(arquivos):
        abrir(url)
        try:
            http.serve_forever()
        except KeyboardInterrupt:
            if http.estado.rodando:  # brief 057
                avisar("revisar: terminando o pedido em curso; o resto fica guardado.")
            with contextlib.suppress(KeyboardInterrupt):  # o segundo Ctrl+C não espera
                http.parar_o_trabalho()
            avisar("revisar: encerrado.")
        finally:
            http.server_close()
