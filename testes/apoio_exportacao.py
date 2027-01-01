"""O que a exportação precisa e a fábrica não tem nos testes (brief 052): classificação, mapas,
papéis e relatório das normas, todos falsos, para o banco inteiro de um `Servicos`."""

from __future__ import annotations

import datetime
from collections.abc import Iterable, Mapping

from campos.api import Registro
from campos.candidatos import Buscador
from campos.formatos import (
    Campo,
    Equivalencia,
    Mapa,
    Ocorrencia,
    PapelNaPeticao,
    Resumo,
    ler_config,
)
from campos.mapa import frases_com_numero, ler_banco
from exportacao import classificacao as cl
from exportacao import componentes, lista, normas, paragrafos
from fabrica import acervo
from fabrica.conferencia import citacoes
from fabrica.estado import Servicos

DIA = datetime.date(2027, 1, 1)
MOMENTO = datetime.datetime(2027, 1, 1, 12, tzinfo=datetime.UTC)
LEI = "https://www.planalto.gov.br/ccivil_03/lei.htm"
TRIBUNAL = "https://scon.stj.jus.br/sumula"
NAO_PROVADA = "não provada"


def classificar_tudo(servicos: Servicos, menos: Iterable[str] = ()) -> None:
    """Uma resposta boa para cada parágrafo que ainda não a tem, menos os de `menos`."""
    perguntas, respostas = cl.ler_perguntas(), cl.Respostas(servicos.arquivos)
    grupos = componentes.ler_grupos(servicos.arquivos)
    area = cl.RespostaDeArea(
        legal_category_2="consumidor", legal_category_3="vicio", confidence=0.9
    )
    assunto = cl.RespostaDeAssunto(descriptor="assunto", confidence=0.7)
    for p in acervo.ler(servicos).peticoes.values():
        d = componentes.dividir(p, grupos)
        for x in paragrafos.dos_componentes(d.texto, d.componentes):
            texto = d.texto[x.inicio : x.fim]
            chave = perguntas.chave(texto)
            if texto not in menos and respostas.da(chave) is None:
                respostas.gravar(
                    cl.Linha(
                        chave=chave,
                        situacao="ok",
                        area=area,
                        assunto=assunto,
                        motivo="",
                        ultima_semente=1,
                        segundos=1.0,
                        data=MOMENTO,
                    )
                )


def mapear_tudo(servicos: Servicos, so: Iterable[str] | None = None) -> None:
    """Um mapa em que cada número diferente é um campo, e um papel para cada nome de campo."""
    buscador = Buscador(ler_config().unidades, citacoes.normas(servicos.arquivos))
    peticoes, _ = ler_banco(servicos)
    mapas: list[Mapa] = []
    nomes: dict[str, None] = {}
    for p in peticoes.values():
        nomes |= dict.fromkeys(p.nomes)
        if so is not None and p.id not in so:
            continue
        candidatos = buscador.achar(p.texto)
        iguais: dict[tuple[str, str, bool], list[Ocorrencia]] = {}
        for c in candidatos:
            iguais.setdefault((c.tipo, c.valor, c.extenso), []).append(
                Ocorrencia(numero=c.numero, inicio=c.inicio, fim=c.fim, texto=c.texto)
            )
        tipos = {c.numero: c.tipo for c in candidatos}
        campos = [
            Campo(
                nome=f"[DADO FALSO {n}]",
                exemplo=ocorrencias[0].texto,
                tipo=tipos[ocorrencias[0].numero],
                ocorrencias=ocorrencias,
                conta=None,
            )
            for n, ocorrencias in enumerate(iguais.values(), 1)
        ]
        mapas.append(
            Mapa(
                id=p.id,
                versao=p.versao,
                regra=buscador.regra,
                sha256=p.sha256,
                frases_sha256=frases_com_numero(p.texto, candidatos),
                campos=campos,
                ficam=[],
                contas_fora=[],
                papeis=[
                    PapelNaPeticao(campo=x, papel="polo_passivo", ordem=2)
                    for x in p.nomes
                    if "REQUERIDO" in x
                ],
                resumo=Resumo(
                    problema="Problema falso.",
                    resumo="Resumo falso.",
                    momento="Momento falso.",
                    provas=["Prova falsa."],
                ),
                modelo="haiku",
                origem="api",
                data=MOMENTO,
            )
        )
    registro = Registro(servicos.arquivos.raiz)
    registro.acrescentar("mapas.jsonl", mapas)
    feitos = {e.campo for e in registro.equivalencias()}
    registro.acrescentar(
        "equivalencias.jsonl",
        [
            Equivalencia(
                campo=nome,
                dado="nome",
                papel="depende" if "REQUERIDO" in nome else "polo_ativo",
                ordem=1,
                modelo="haiku",
                data=MOMENTO,
            )
            for nome in nomes
            if nome not in feitos
        ],
    )


def conferir_tudo(
    servicos: Servicos,
    situacoes: Mapping[str, str] | None = None,
    textos: Mapping[str, str] | None = None,
    menos: Iterable[str] = (),
) -> str:
    """O relatório de `--peticoes` com toda norma confirmada, salvo as de `situacoes` (chave →
    lista do relatório). Devolve o caminho."""
    situacoes, textos, menos = situacoes or {}, textos or {}, set(menos)
    leitor = normas.LeitorDasPeticoes(servicos.arquivos)
    grupos = componentes.ler_grupos(servicos.arquivos)
    listas: dict[str, list[lista.NormaConferida]] = {
        s: [] for s in ("não existe", "revogada ou cancelada", NAO_PROVADA, "confirmada")
    }
    vistas: dict[str, lista.NormaConferida] = {}
    for p in acervo.ler(servicos).peticoes.values():
        for do_componente in leitor.da_peticao(p, componentes.dividir(p, grupos)):
            for c in do_componente:
                qual = c.norma.chave or c.norma.norma
                if qual in vistas:
                    vistas[qual].peticoes.append(p.id)
                    continue
                if qual in menos:
                    continue
                situacao = situacoes.get(qual, "confirmada" if c.norma.chave else NAO_PROVADA)
                confirmada = situacao == "confirmada"
                texto = textos.get(qual, ". Texto oficial.") if confirmada else ""
                link = (TRIBUNAL if ":" in qual else LEI) if situacao != NAO_PROVADA else ""
                vistas[qual] = lista.NormaConferida(
                    norma=c.norma.norma,
                    chave=c.norma.chave,
                    motivo="",
                    link=link,
                    data=DIA,
                    texto_oficial=texto,
                    peticoes=[p.id],
                    onde=[],
                )
                listas[situacao].append(vistas[qual])
    n = len(servicos.arquivos.listar(lista.NORMAS_OFICIAIS, "*/relatorio*.json")) + 1
    caminho = f"{lista.NORMAS_OFICIAIS}/{DIA}/relatorio{f'_{n}' if n > 1 else ''}.json"
    servicos.arquivos.gravar_json(
        caminho,
        lista.RelatorioDasNormas(data=DIA, escopo=[normas.DAS_PETICOES], listas=listas),
    )
    return caminho
