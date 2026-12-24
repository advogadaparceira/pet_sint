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

import json
import re
import secrets
import threading
import webbrowser
from collections.abc import Callable
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, HTTPServer, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

from fabrica import (
    atualizacao,
    elementos,
    pendencia,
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
    rodada: str
    assinatura: str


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


def _rodadas(estado: _Estado) -> list[str]:
    raiz = estado.servicos.arquivos.raiz / revisao_trechos.PASTA_APROVACAO
    if not raiz.is_dir():
        return []
    return sorted(
        p.name
        for p in raiz.iterdir()
        if (revisao_trechos.RODADA.match(p.name) or revisao_fabrica.da_fabrica(p.name))
        and _formularios(estado, p.name)
    )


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
    for rodada in _rodadas(estado):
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
    return {"rodadas": lista, "inicial": inicial}


def _correcoes(estado: _Estado) -> list[dict[str, Any]]:
    return [
        {
            "id": c.id,
            "tipo": revisao_trechos.NOMES_DOS_TIPOS[c.classificada.tipo],
            "alcance": c.classificada.alcance,
            "texto": c.classificada.texto,
            "motivo": c.motivo,
            "caso": c.caso,
            "rodada": c.rodada,
            "codigo": c.codigo,
        }
        for c in revisao_trechos.ler_correcoes(estado.servicos.arquivos)
    ]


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
    return {"rodada": rodada, "peticoes": lista, "correcoes": _correcoes(estado)}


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
    todas = variantes.todas(arquivos)  # brief 038
    nenhuma = banco.nenhuma_variante()  # brief 043
    situacoes = pendencia.situacoes(arquivos)  # brief 044
    trechos = []
    for t in _trechos_do_formulario(caminho):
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
                "erro": t.erro,
                "atualizado": revisao_trechos.ATUALIZADO in t.titulo,
                "troca": troca,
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
    for rodada in _rodadas(estado):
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
        )
    except revisao_trechos.TrechoMudou as erro:
        raise ErroTrechoMudou(str(erro)) from None
    except revisao_trechos.ErroRevisao as erro:
        raise ErroPedido(str(erro)) from None
    return {"salvo": True, "lido": {"decisao": decisao, "motivo": motivo, "versao": versao}}


def _post_estimar(estado: _Estado, corpo: dict[str, Any]) -> dict[str, Any]:
    rodada = _validar_rodada(_texto(corpo, "rodada"))
    arquivos = estado.servicos.arquivos
    try:
        # Brief 046: os mesmos passos, com as regras das petições da fábrica.
        if revisao_fabrica.da_fabrica(rodada):
            novidades = revisao_fabrica.novidades_da_rodada(rodada, arquivos)
            e = revisao_fabrica.estimar(rodada, estado.servicos, novidades)
            assinatura = revisao_fabrica.assinatura(rodada, arquivos, novidades)
        else:
            novidades = revisao_trechos.novidades_da_rodada(rodada, arquivos)
            e = revisao_trechos.estimar(rodada, estado.servicos, novidades)
            assinatura = revisao_trechos.assinatura(rodada, arquivos, novidades)
    except revisao_trechos.ErroRevisao as erro:
        raise ErroPedido(str(erro)) from None
    codigo = secrets.token_hex(8)
    with estado.trava:
        estado.estimada = _Estimada(codigo, rodada, assinatura)
    return {
        "codigo": codigo,
        "retomar": e.retomar,
        "decisoes": e.decisoes,
        "classificacoes": e.classificacoes,
        "versoes": e.versoes,
        "trechos": e.trechos,
        "chamadas": e.chamadas,  # brief 043
        "dolares": round(e.dolares, 2),
        "aviso": e.aviso,
        "limite_dolares": e.limite_centavos / 100,
        "avisos": list(e.avisos),  # brief 041
    }


def _resumo(r: revisao_trechos.ResultadoRevisao) -> dict[str, Any]:
    feitas = r.atualizacoes
    return {
        "aprovados": len(r.aprovados),
        "reprovados": len(r.reprovados),
        "desfeitos": len(r.desfeitos),  # brief 041
        "avisos": list(r.avisos),  # brief 041
        "correcoes": len(r.correcoes),
        "versoes": len(r.versoes),
        "olhados": len(feitas),
        "atualizados": sum(a.situacao == "atualizado" for a in feitas),
        "mantidos": sum(a.situacao == "mantido" for a in feitas),
        "a_revisar": sum(a.situacao == "a_revisar" for a in feitas),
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
        if revisao_fabrica.da_fabrica(rodada):
            agora = revisao_fabrica.assinatura(rodada, estado.servicos.arquivos)
        else:
            agora = revisao_trechos.assinatura(rodada, estado.servicos.arquivos)
    except revisao_trechos.ErroRevisao as erro:
        raise ErroPedido(str(erro)) from None
    estado.estimada = None
    if agora != estimada.assinatura:
        raise ErroPedido(
            "as decisões mudaram depois da estimativa: nada foi aplicado; clique de novo em "
            "Aplicar revisão para ver a estimativa nova"
        )


def _post_aplicar(estado: _Estado, corpo: dict[str, Any]) -> dict[str, Any]:
    rodada = _validar_rodada(_texto(corpo, "rodada"))
    _conferir_estimativa(estado, rodada, _texto(corpo, "codigo"))
    estado.rodando, estado.linhas, estado.erro, estado.resultado = True, [], None, None

    def anotar(linha: str) -> None:
        with estado.trava:
            estado.linhas.append(linha)

    def trabalhar() -> None:
        resultado: dict[str, Any] | None = None
        erro: str | None = None
        try:
            if revisao_fabrica.da_fabrica(rodada):
                feito = revisao_fabrica.aplicar(rodada, estado.servicos, avisar=anotar)
            else:
                feito = revisao_trechos.aplicar(rodada, estado.servicos, avisar=anotar)
            resultado = _resumo(feito)
        except revisao_trechos.Parada as parada:
            erro = (
                f"parou ({parada.situacao}): clique em Aplicar revisão e em Retomar; "
                "o que já foi feito não é pedido de novo"
            )
        except Exception as falha:  # a página mostra a falha em vez de travar
            erro = f"{type(falha).__name__}: {falha}"
        with estado.trava:
            estado.rodando, estado.erro, estado.resultado = False, erro, resultado

    threading.Thread(target=trabalhar, daemon=True).start()
    return {"iniciado": True}


ROTAS_GET: dict[str, Callable[[_Estado, dict[str, str]], dict[str, Any]]] = {
    "/api/rodadas": _api_rodadas,
    "/api/peticoes": _api_peticoes,
    "/api/peticao": _api_peticao,
    "/api/parecidos": _api_parecidos,
    "/api/andamento": _api_andamento,
    "/api/sugestoes": _api_sugestoes,  # brief 037
    "/api/variantes": _api_variantes,  # brief 038
}
ROTAS_POST: dict[str, Callable[[_Estado, dict[str, Any]], dict[str, Any]]] = {
    "/api/decisao": _post_decisao,
    "/api/estimar": _post_estimar,
    "/api/aplicar": _post_aplicar,
    "/api/sugestao": _post_sugestao,  # brief 037
    "/api/variante": _post_variante,  # brief 038
    "/api/variantes/pedir": _post_pedir_variantes,  # brief 038
    "/api/variantes/validar": _post_validar_variantes,  # brief 038
}


# As que só leem; toda outra rota de ROTAS_POST grava e passa pela trava (brief 041).
SO_LEITURA = frozenset({"/api/estimar"})


def _atender_post(estado: _Estado, caminho: str, corpo: dict[str, Any]) -> dict[str, Any]:
    """Uma gravação por vez, e nenhuma com a revisão sendo aplicada: `rodando` é lido e
    marcado dentro da mesma trava."""
    rota = ROTAS_POST[caminho]
    if caminho in SO_LEITURA:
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


def criar(servicos: Servicos, rodada: str | None, porta_inicial: int) -> ThreadingHTTPServer:
    """O servidor em 127.0.0.1, na primeira porta livre a partir de `porta_inicial`.

    Brief 046: antes, grava o formulário de cada petição da fábrica que ainda não tem."""
    if rodada is not None and not revisao_fabrica.da_fabrica(rodada):
        revisao_trechos._rodada(rodada)
    revisao_fabrica.preparar(servicos)
    manipulador = _manipulador(_Estado(servicos=servicos, rodada=rodada))
    tentadas = servicos.config.geral.revisao.portas_tentadas
    for porta in range(porta_inicial, porta_inicial + tentadas):
        try:
            http = ThreadingHTTPServer((HOST, porta), manipulador)
        except OSError:
            continue
        http.daemon_threads = True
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
            avisar("revisar: encerrado.")
        finally:
            http.server_close()
