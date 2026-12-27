"""Teste de aceite do brief 046, partes a e b: as petições da fábrica na página.

As petições saem do fluxo de verdade com os clientes falsos (ensaio `e01` e rodada `r01`
de manifestações, as mesmas de `test_revisao.py`), copiadas para um ambiente com
petições-modelo `b01`. A API é a falsa de `test_base.py`; a página é o servidor de
verdade, por sockets locais.
"""

from __future__ import annotations

import json
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from fabrica import (
    __main__ as principal,
)
from fabrica import (
    atualizacao,
    elementos,
    pendencia,
    propagacao,
    revisao,
    revisao_fabrica,
    revisao_trechos,
)
from fabrica.comum.formatos import Conferencia, ExemploElemento, RespostasCartao
from fabrica.conferencia import regras
from fabrica.interface import servidor
from testes import test_atualizacao
from testes.test_base import Ambiente, texto
from testes.test_integracao import (
    EMB,
    INICIAL,
    MAN,
    TIPOS,
    Integracao,
    ensaio_aprovado,
    ensaio_pelos_comandos,
)
from testes.test_interface import Pagina, rodar_js
from testes.test_pendencia import Mesa
from testes.test_revisao import Teclado, base_da_rodada, gravar_amostras
from testes.test_revisao_trechos import _classificacao

__all__ = ["base_da_rodada"]  # a fixture de test_revisao.py, uma vez por módulo

RESPONDIDA = "esta petição já foi respondida; a resposta não muda"
OCUPADO = "outro comando da fábrica está rodando: espere ele terminar e rode de novo."
ABERTA = (
    "a página de revisão está aberta: feche-a com Control+C na janela do Terminal em que ela "
    "roda, e rode de novo."
)
MOTIVO = "Falta dizer quando o aviso voltou."
VERSAO = "O aviso de recebimento voltou sem entrega em [DATA DA DEVOLUÇÃO]."
CARTOES_DO_ENSAIO = ["Formato da petição", "Dado que pareça real"]
CARTOES_DA_RODADA = ["Dado que pareça real", "Caso fictício", "Citações"]


def peca(tipo: str = MAN, n: int = 1, rodada: str = "e01") -> str:
    return f"{rodada}_{tipo}_{n:03d}"


# ---------------------------------------------------------------------------
# Ambientes
# ---------------------------------------------------------------------------


def _copiar(origem: Path, destino: Path) -> Ambiente:
    amb = Ambiente(destino)
    for pasta in ("saida", "peticoes_para_aprovar"):
        if (origem / pasta).is_dir():
            shutil.copytree(origem / pasta, amb.raiz / pasta)
    return amb


@pytest.fixture
def so_fabrica(base_da_rodada: Path, tmp_path: Path) -> Ambiente:  # noqa: F811
    """O ensaio e01 e a rodada r01, sem petição-modelo."""
    return _copiar(base_da_rodada, tmp_path / "fabrica")


@pytest.fixture(scope="module")
def base_com_modelos(
    base_da_rodada: Path,  # noqa: F811
    tmp_path_factory: pytest.TempPathFactory,
) -> Path:
    amb = _copiar(base_da_rodada, tmp_path_factory.mktemp("modelos"))
    amb.rodar(["B01", "B17"])
    return amb.raiz


@pytest.fixture
def amb(base_com_modelos: Path, tmp_path: Path) -> Ambiente:
    """Com as petições-modelo B01 (inicial) e B17 (manifestação) na rodada b01."""
    return _copiar(base_com_modelos, tmp_path / "com_modelos")


# ---------------------------------------------------------------------------
# Apoio
# ---------------------------------------------------------------------------


def trechos(pagina: Pagina, rodada: str, caso: str) -> list[dict[str, Any]]:
    lidos: list[dict[str, Any]] = pagina.get(f"/api/peticao?rodada={rodada}&id={caso}")["trechos"]
    return lidos


def ids(pagina: Pagina, rodada: str) -> list[str]:
    return [p["id"] for p in pagina.get(f"/api/peticoes?rodada={rodada}")["peticoes"]]


def formulario(amb: Ambiente, caso: str) -> Path:
    pasta = revisao_trechos.pasta_de_aprovacao(amb.arquivos, caso[:3])
    return pasta / revisao_trechos.nome_do_formulario(caso)


def decidir(
    amb: Ambiente, caso: str, trecho: str, decisao: str, motivo: str = "", versao: str = ""
) -> None:
    revisao_trechos.salvar_decisao(amb.arquivos, caso[:3], caso, trecho, decisao, motivo, versao)


def id_do(amb: Ambiente, caso: str, titulo: str) -> str:
    """O id do trecho pelo começo do título."""
    for linha in formulario(amb, caso).read_text("utf-8").split("\n"):
        achado = revisao_trechos._BLOCO.match(linha)
        if achado and linha.split(" — ", 1)[1].startswith(titulo):
            return str(achado.group(3))
    raise AssertionError(f"{caso}: sem o trecho {titulo!r}")


def aprovar_pendentes(amb: Ambiente, caso: str) -> None:
    """Aprova, um a um, o que está a revisar na petição."""
    for _ in range(60):
        lidas = pendencia.situacoes(amb.arquivos)
        numeros = [n for (r, c, n), s in lidas.items() if c == caso and s.pendente]
        if not numeros:
            return
        blocos = revisao_trechos.ler_blocos(formulario(amb, caso).read_text("utf-8"), caso)
        decidir(amb, caso, next(b.trecho for b in blocos if b.numero == min(numeros)), "aprovo")
    raise AssertionError("a petição não terminou")


def aplicar(amb: Ambiente, rodada: str) -> revisao_trechos.ResultadoRevisao:
    return revisao_fabrica.aplicar(rodada, amb.servicos)


def respostas(amb: Ambiente, identificador: str) -> RespostasCartao | None:
    caminho = revisao.caminho_respostas(identificador)
    if not amb.arquivos.existe(caminho):
        return None
    return amb.arquivos.ler_json(caminho, RespostasCartao)


def sem_data(lida: RespostasCartao | None) -> dict[str, Any]:
    assert lida is not None
    return lida.model_dump(exclude={"data_confirmacao"})


def mudar_veredito(amb: Ambiente, nome: str, veredito: str, destino: str | None = None) -> None:
    """Escreve a conferência de uma versão (dados falsos, direto no disco do teste)."""
    pasta = amb.raiz / "saida" / "conferencias"
    lida = json.loads((pasta / f"{nome}.json").read_text("utf-8"))
    lida["veredito"] = veredito
    if destino is not None:
        lida["versao"] = int(destino[-1])
        nome = destino
    novo = json.dumps(lida, ensure_ascii=False)
    Conferencia.model_validate_json(novo)
    (pasta / f"{nome}.json").write_text(novo, "utf-8")


def pelo_terminal(amb: Ambiente, *digitadas: str) -> str | None:
    return revisao.revisar(amb.servicos, Teclado(list(digitadas)), lambda linha: None)


# 1 ------------------------------------------------------------------------


def test_ensaio_abre_com_a_ultima_versao_e_um_trecho_por_bloco(so_fabrica: Ambiente) -> None:
    amb = so_fabrica
    # A manifestação foi reprovada na v1 e aprovada na v2; os embargos não terminaram.
    man, emb = peca(MAN), peca(EMB)
    rascunhos = amb.raiz / "saida" / "rascunhos"
    v1 = (rascunhos / f"{man}_v1.md").read_text("utf-8")
    (rascunhos / f"{man}_v2.md").write_text(v1.replace("## ", "Linha da segunda.\n\n## ", 3))
    mudar_veredito(amb, f"{man}_v1", "aprovada", f"{man}_v2")
    mudar_veredito(amb, f"{man}_v1", "refazer")
    mudar_veredito(amb, f"{emb}_v1", "refazer")
    pagina = Pagina(amb, "e01")
    assert pagina.get("/api/rodadas")["inicial"] == "e01"
    assert ids(pagina, "e01") == sorted([peca(INICIAL), man])
    lidos = trechos(pagina, "e01", man)
    v2 = (rascunhos / f"{man}_v2.md").read_text("utf-8")
    titulos = regras.titulos(v2)
    blocos = [t for t in lidos if t["especie"] == "bloco" and t["nome"] != "Antes dos blocos"]
    assert [t["nome"].rsplit(" (", 1)[0] for t in blocos] == titulos
    assert all(t["trecho"].startswith(f"{man}_v2_") for t in lidos)
    assert blocos[0]["trecho"] == f"{man}_v2_enderecamento" and blocos[0]["codigo"] == "C01"
    assert any("Linha da segunda." in t["texto"] for t in lidos)
    for t in blocos:
        assert t["texto"] in v2 and "DOCUMENTO SINTÉTICO" not in t["texto"]
    assert [t["nome"] for t in lidos[-2:]] == CARTOES_DO_ENSAIO
    assert "Endereçamento" in lidos[-2]["texto"]  # os blocos presentes
    assert next(t for t in lidos if "Novo Endereço" in t["nome"])["codigo"] == "sem_codigo"


def test_revisar_pelo_comando(
    so_fabrica: Ambiente, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    amb = so_fabrica
    abertas: list[str | None] = []

    def rodar(servicos: Any, rodada: str | None, avisar: Any = print, abrir: Any = None) -> None:
        abertas.append(rodada)

    assert principal.executar(["revisar", "--rodada", "x01"], amb.servicos) == 2
    assert principal.executar(["revisar", "--rodada", "e09"], amb.servicos) == 2
    assert "ainda não tem petição para revisar" in capsys.readouterr().err
    monkeypatch.setattr(servidor, "rodar", rodar)
    assert principal.executar(["revisar", "--rodada", "e01"], amb.servicos) == 0
    assert principal.executar(["revisar", "--rodada", "r01"], amb.servicos) == 0
    assert principal.executar(["revisar"], amb.servicos) == 0
    assert abertas == ["e01", "r01", "r01"]  # a mais recente com algo a revisar
    teclado = Teclado(["s", "n", "s"])
    assert principal.executar(["revisar", "--terminal"], amb.servicos, teclado) == 0
    assert len(teclado.perguntas) == 3 and len(abertas) == 3
    assert principal.executar(["revisar", "--outra"], amb.servicos) == 2


def test_revisar_sem_argumento_pula_a_rodada_sem_nada_a_revisar(so_fabrica: Ambiente) -> None:
    amb = so_fabrica
    assert revisao_fabrica.rodada_inicial(amb.servicos) == "r01"
    for n in range(1, 11):
        aprovar_pendentes(amb, peca(n=n, rodada="r01"))
    assert revisao_fabrica.rodada_inicial(amb.servicos) == "e01"
    for tipo in TIPOS:
        aprovar_pendentes(amb, peca(tipo))
    assert revisao_fabrica.rodada_inicial(amb.servicos) == "r01"


# 2 ------------------------------------------------------------------------


def _todas_as_rotas(pagina: Pagina) -> str:
    lidas = [json.dumps(pagina.get("/api/rodadas"), ensure_ascii=False)]
    for rodada in ("r01",):
        lista = pagina.get(f"/api/peticoes?rodada={rodada}")
        lidas.append(json.dumps(lista, ensure_ascii=False))
        for p in lista["peticoes"]:
            peticao = pagina.get(f"/api/peticao?rodada={rodada}&id={p['id']}")
            lidas.append(json.dumps(peticao, ensure_ascii=False))
        for t in peticao["trechos"]:
            parecidos = pagina.get(f"/api/parecidos?trecho={t['trecho']}")
            lidas.append(json.dumps(parecidos, ensure_ascii=False))
    lidas.append(json.dumps(pagina.get("/api/andamento"), ensure_ascii=False))
    return "\n".join(lidas)


def test_rodada_mostra_a_primeira_versao_as_cegas(so_fabrica: Ambiente) -> None:
    amb = so_fabrica
    alvo = peca(rodada="r01")  # reprovada na v1 e aprovada na v2
    pagina = Pagina(amb, "r01")
    assert ids(pagina, "r01") == [peca(n=n, rodada="r01") for n in range(1, 11)]
    lidos = trechos(pagina, "r01", alvo)
    assert all(t["trecho"].startswith(f"{alvo}_v1_") for t in lidos)
    assert [t["nome"] for t in lidos[-3:]] == CARTOES_DA_RODADA
    conferencia = amb.arquivos.ler_json(f"saida/conferencias/{alvo}_v1.json", Conferencia)
    tudo = _todas_as_rotas(pagina)
    assert conferencia.motivo and conferencia.motivo not in tudo
    assert "_v2" not in tudo and "veredito" not in tudo.lower()
    assert "leitura" not in tudo.lower() and conferencia.veredito not in tudo.split('"')
    aprovar_pendentes(amb, alvo)
    assert f"{alvo}_v2" not in ids(pagina, "r01")  # decidida, mas ainda não respondida
    aplicar(amb, "r01")
    assert respostas(amb, alvo) is not None
    assert f"{alvo}_v2" in ids(pagina, "r01")
    assert f"{peca(n=2, rodada='r01')}_v1" not in ids(pagina, "r01")
    leitura = next(
        p for p in pagina.get("/api/peticoes?rodada=r01")["peticoes"] if p["id"] == f"{alvo}_v2"
    )
    assert leitura["rotulo"].startswith("Leitura de publicação")
    lidos = trechos(pagina, "r01", f"{alvo}_v2")
    assert all(t["trecho"].startswith(f"{alvo}_v2_") for t in lidos)
    assert [t["nome"] for t in lidos if t["especie"] != "bloco"] == ["Dado que pareça real"]


def test_ficha_reprovada_nao_tem_leitura_de_publicacao(so_fabrica: Ambiente) -> None:
    amb = so_fabrica
    alvo = peca(rodada="r01")
    pagina = Pagina(amb, "r01")
    decidir(amb, alvo, id_do(amb, alvo, "Caso fictício"), "reprovo", "Não faz sentido.")
    aprovar_pendentes(amb, alvo)
    aplicar(amb, "r01")
    lida = respostas(amb, alvo)
    assert lida is not None and lida.veredito_ficha == "reprovada"
    assert f"{alvo}_v2" not in ids(pagina, "r01")


def test_caso_ficticio_dos_embargos_destaca_o_defeito(so_fabrica: Ambiente) -> None:
    texto_do_caso = revisao_fabrica.texto_do_caso(peca(EMB), so_fabrica.servicos)
    ficha = json.loads(so_fabrica.arquivos.ler_texto(f"saida/fichas/{peca(EMB)}.json"))
    assert f"**[[{ficha['defeito']['ancora']['trecho_literal']}]]**" in texto_do_caso
    assert ficha["decisao_embargada"]["dispositivo"] in texto_do_caso
    assert all(f["descricao"] in texto_do_caso for f in ficha["fatos"])
    assert all(v["descricao"] in texto_do_caso for v in ficha["valores"])


# 3 ------------------------------------------------------------------------


def test_reabrir_a_pagina_nao_muda_decisao(so_fabrica: Ambiente) -> None:
    amb, alvo = so_fabrica, peca()
    Pagina(amb, "e01")
    decidir(amb, alvo, id_do(amb, alvo, "Formato"), "reprovo", "Falta um bloco.")
    antes = formulario(amb, alvo).read_bytes()
    formulario(amb, peca(EMB)).unlink()
    pagina = Pagina(amb, "e01")
    assert formulario(amb, alvo).read_bytes() == antes
    assert formulario(amb, peca(EMB)).is_file()  # o que falta é preparado
    [formato] = [t for t in trechos(pagina, "e01", alvo) if t["nome"] == CARTOES_DO_ENSAIO[0]]
    assert (formato["decisao"], formato["motivo"]) == ("reprovo", "Falta um bloco.")


# 4 ------------------------------------------------------------------------


def test_o_que_esta_a_revisar(so_fabrica: Ambiente) -> None:
    amb, alvo = so_fabrica, peca(INICIAL)
    pagina = Pagina(amb, "e01")
    por_nome = {t["trecho"].rsplit("_v1_", 1)[1]: t for t in trechos(pagina, "e01", alvo)}
    formal = por_nome["enderecamento"]
    assert (formal["pendente"], formal["rotulo"]) == (
        False,
        "Fórmula fixa definida pelo responsável",
    )
    # Brief 045: nos embargos, a fórmula muda com o rito da ficha.
    for outra in (peca(EMB), peca(MAN)):
        [c01] = [t for t in trechos(pagina, "e01", outra) if t["codigo"] == "C01"]
        assert (c01["pendente"], c01["rotulo"]) == (formal["pendente"], formal["rotulo"])
    fundamentos = por_nome["fundamentos"]  # C12, próprio do caso
    assert (fundamentos["pendente"], fundamentos["codigo"]) == (True, "C12")
    cartoes = [t for t in por_nome.values() if t["especie"] != "bloco"]
    assert len(cartoes) == 2 and all(t["pendente"] for t in cartoes)
    # Igual a um trecho aprovado numa petição-modelo do mesmo elemento.
    mesa = Mesa(amb)
    mesa.peticao("B01", ("C12", fundamentos["texto"]))
    mesa.decidir("C12_b01_B01_1", "aprovo")
    por_nome = {t["trecho"].rsplit("_v1_", 1)[1]: t for t in trechos(pagina, "e01", alvo)}
    fundamentos = por_nome["fundamentos"]
    assert (fundamentos["pendente"], fundamentos["rotulo"]) == (False, "Já validado na B01 (b01)")
    # Dois cartões gerais com o mesmo texto não validam um ao outro.
    decidir(amb, peca(MAN), id_do(amb, peca(MAN), "Dado"), "aprovo")
    dado = id_do(amb, alvo, "Dado")
    assert next(t for t in trechos(pagina, "e01", alvo) if t["trecho"] == dado)["pendente"]
    decidir(amb, alvo, dado, "aprovo")
    assert not next(t for t in trechos(pagina, "e01", alvo) if t["trecho"] == dado)["pendente"]


def test_sem_variantes_nas_peticoes_da_fabrica(amb: Ambiente) -> None:
    pagina = Pagina(amb, "e01")
    lidos = trechos(pagina, "e01", peca(INICIAL))
    assert all(t["fabrica"] and t["variantes"] == [] for t in lidos)
    assert not any(t["fabrica"] for t in trechos(pagina, "b01", "B01"))
    html = pagina.get("/")
    assert "compacto || t.fabrica ? null : variantesDoCartao(t, rodada, id)" in html


# 5 ------------------------------------------------------------------------


def test_motivo_vira_correcao_e_atualiza_as_peticoes_modelo(amb: Ambiente) -> None:
    alvo = peca(MAN)
    pagina = Pagina(amb, "e01")
    rascunho = amb.raiz / "saida" / "rascunhos" / f"{alvo}_v1.md"
    antes = rascunho.read_bytes()
    exposicao = next(t for t in trechos(pagina, "e01", alvo) if t["codigo"] == "K27")
    decidir(amb, alvo, exposicao["trecho"], "reprovo", MOTIVO)
    amb.api.classificacoes.append(texto(_classificacao(texto="Diga quando o aviso voltou.")))
    # A leitura não bastou; o responsável manda o caso para a API (briefs 057 e 058).
    amb.api.sempre = "precisa_da_peticao"
    enviados = len(amb.api.enviados)
    status, estimativa = pagina.post("/api/estimar", {"rodada": "e01"})
    assert status == 200 and (estimativa["decisoes"], estimativa["classificacoes"]) == (1, 1)
    assert len(amb.api.enviados) == enviados and estimativa["dolares"] >= 0
    pagina.classificar("e01")  # brief 054
    _, estimativa = pagina.post("/api/estimar", {"rodada": "e01"})
    assert estimativa["classificacoes"] == 0
    status, _ = pagina.post("/api/aplicar", {"rodada": "e01", "codigo": estimativa["codigo"]})
    assert status == 200
    andamento = pagina.esperar()
    assert andamento["erro"] is None, andamento
    amb.api.atualizacoes.append(
        texto({"decisao": "atualiza", "trecho_novo": VERSAO, "justificativa": "Pela regra."})
    )
    propagacao.mandar([d.id for d in propagacao.duvidas(amb.servicos)], amb.servicos)
    [correcao] = revisao_trechos.ler_correcoes(amb.arquivos)
    assert (correcao.rodada, correcao.caso, correcao.codigo) == ("e01", alvo, "K27")
    assert (correcao.trecho, correcao.motivo) == (exposicao["trecho"], MOTIVO)
    assert VERSAO in atualizacao.versao_atual(amb.arquivos, "b01", "B17").marcada
    assert rascunho.read_bytes() == antes
    assert exposicao["texto"] in formulario(amb, alvo).read_text("utf-8")
    # O pedido de classificação não conta como pedido da fábrica: nem no custo da rodada,
    # nem na lista de respostas fora do formato que reprova o ensaio.
    assert not [c for c in amb.arquivos.listar("saida/pedidos", "e01_*classificar_correcao*")]
    novas = [c for c in amb.servicos.registro.chamadas() if c.tarefa == "classificar_correcao"]
    assert novas and all(c.rodada == "revisao_e01" for c in novas)


# 6 ------------------------------------------------------------------------


def test_versao_correta_entra_no_banco_e_o_texto_da_peticao_nao_muda(amb: Ambiente) -> None:
    alvo = peca(MAN)
    pagina = Pagina(amb, "e01")
    rascunho = amb.raiz / "saida" / "rascunhos" / f"{alvo}_v1.md"
    antes = rascunho.read_bytes()
    lidos = trechos(pagina, "e01", alvo)
    exposicao = next(t for t in lidos if t["codigo"] == "K27")
    sem_codigo = next(t for t in lidos if t["nome"].startswith("Do Novo Endereço"))
    decidir(amb, alvo, exposicao["trecho"], "reprovo", "Falta a data.", VERSAO)
    decidir(amb, alvo, sem_codigo["trecho"], "reprovo", "É outro.", "Outro endereço.")
    feito = aplicar(amb, "e01")
    banco = elementos.Banco(amb.arquivos)
    [novo] = [e for e in banco.exemplos() if e.rodada == "e01"]
    assert (novo.codigo, novo.tipo, novo.texto, novo.origem) == ("K27", MAN, VERSAO, "pessoa")
    assert novo.caso == alvo and banco.historico(novo.id).aprovado
    assert elementos.codigo_do_exemplo(novo.id) == "K27"
    assert any(a.origem == "K0001" and a.caso == "B17" for a in feito.atualizacoes)
    assert rascunho.read_bytes() == antes
    [aviso] = [a for a in feito.avisos if "sem elemento" in a]
    assert alvo in aviso and "só no formulário" in aviso
    assert "Outro endereço." in formulario(amb, alvo).read_text("utf-8")
    # Aplicar de novo não faz nada de novo.
    enviados = len(amb.api.enviados)
    aplicar(amb, "e01")
    assert len(amb.api.enviados) == enviados
    assert len([e for e in banco.exemplos() if e.rodada == "e01"]) == 1


def test_aprovacao_nao_entra_no_banco(amb: Ambiente) -> None:
    alvo = peca(MAN)
    Pagina(amb, "e01")
    banco = elementos.Banco(amb.arquivos)
    antes = (banco.exemplos(), banco.eventos())
    aprovar_pendentes(amb, alvo)
    feito = aplicar(amb, "e01")
    assert feito.aprovados and (banco.exemplos(), banco.eventos()) == antes
    assert respostas(amb, alvo) is not None


# 7 ------------------------------------------------------------------------


def test_resposta_so_sem_nada_a_revisar_e_uma_vez_so(so_fabrica: Ambiente) -> None:
    amb, alvo = so_fabrica, peca()
    Pagina(amb, "e01")
    aprovar_pendentes(amb, alvo)
    formato = id_do(amb, alvo, "Formato")
    decidir(amb, alvo, formato, "")
    aplicar(amb, "e01")
    assert respostas(amb, alvo) is None
    decidir(amb, alvo, formato, "aprovo")
    aplicar(amb, "e01")
    gravada = amb.arquivos.ler_texto(revisao.caminho_respostas(alvo))
    aplicar(amb, "e01")
    assert amb.arquivos.ler_texto(revisao.caminho_respostas(alvo)) == gravada


def _dois(base: Path, tmp_path: Path) -> tuple[Ambiente, Ambiente]:
    return _copiar(base, tmp_path / "terminal"), _copiar(base, tmp_path / "pagina")


def test_resposta_do_ensaio_igual_a_do_terminal(
    base_da_rodada: Path,  # noqa: F811
    tmp_path: Path,
) -> None:
    terminal, amb = _dois(base_da_rodada, tmp_path)
    primeira = pelo_terminal(terminal, "n", "faltou o bloco de provas", "s", "CPF 123", "s")
    segunda = pelo_terminal(terminal, "s", "n", "s")
    assert primeira is not None and segunda is not None
    Pagina(amb, "e01")
    decidir(amb, primeira, id_do(amb, primeira, "Formato"), "reprovo", "faltou o bloco de provas")
    decidir(amb, primeira, id_do(amb, primeira, "Dado"), "reprovo", "CPF 123")
    for caso in (primeira, segunda):
        aprovar_pendentes(amb, caso)
    aplicar(amb, "e01")
    for caso in (primeira, segunda):
        assert sem_data(respostas(amb, caso)) == sem_data(respostas(terminal, caso))


def _ensaio_respondido(*ambientes: Ambiente) -> None:
    for amb in ambientes:
        for _ in TIPOS:
            pelo_terminal(amb, "s", "n", "s")


def test_respostas_da_rodada_iguais_as_do_terminal(
    base_da_rodada: Path,  # noqa: F811
    tmp_path: Path,
) -> None:
    """Revisão, amostra de cópias, amostra das descartadas e leitura de publicação."""
    terminal, amb = _dois(base_da_rodada, tmp_path)
    _ensaio_respondido(terminal, amb)
    integ: Any = terminal
    aceita, descartada = gravar_amostras(integ)
    integ = amb
    gravar_amostras(integ)
    um, dois = peca(n=1, rodada="r01"), peca(n=2, rodada="r01")
    pelo_terminal(terminal, "aprovada", "aprovada", "n", "", "s")
    pelo_terminal(terminal, "reprovada", "reprovada", "s", "CPF 123", "art. 1; art. 2", "s")
    for _ in range(8):
        pelo_terminal(terminal, "aprovada", "aprovada", "n", "", "s")
    pelo_terminal(terminal, "s", "n", "s")
    pelo_terminal(terminal, "n", "s")
    leitura = pelo_terminal(terminal, "aprovada", "s", "um nome", "s")
    assert leitura == f"{um}_v2_leitura_publicacao" and revisao.pendente(terminal.servicos) is None

    pagina = Pagina(amb, "r01")
    decidir(amb, dois, id_do(amb, dois, "Caso"), "reprovo", "Não faz sentido.")
    decidir(amb, dois, id_do(amb, dois, "Dado"), "reprovo", "CPF 123")
    decidir(amb, dois, id_do(amb, dois, "Citações"), "reprovo", "art. 1; art. 2")
    decidir(amb, dois, f"{dois}_v1_novo_endereco", "reprovo", "", "Outro texto.")
    for n in range(1, 11):
        aprovar_pendentes(amb, peca(n=n, rodada="r01"))
    cartoes = trechos(pagina, "r01", aceita)
    assert [t["nome"] for t in cartoes] == ["O erro existe?", "É o erro do gabarito?"]
    assert "Trecho com o erro." in cartoes[0]["texto"] and "legitimidade" in cartoes[0]["texto"]
    decidir(amb, aceita, cartoes[0]["trecho"], "aprovo")
    aplicar(amb, "r01")
    assert respostas(amb, "r01_amostra_copias") is None  # falta o segundo cartão
    decidir(amb, aceita, cartoes[1]["trecho"], "reprovo")  # sem motivo: aqui não é exigido
    [unico] = trechos(pagina, "r01", descartada)
    assert unico["nome"] == "O erro pedido existe?" and "nao_viu_erro" not in unico["texto"]
    decidir(amb, descartada, unico["trecho"], "reprovo")
    aplicar(amb, "r01")
    decidir(amb, f"{um}_v2", id_do(amb, f"{um}_v2", "Dado"), "reprovo", "um nome")
    aprovar_pendentes(amb, f"{um}_v2")
    aplicar(amb, "r01")
    esperadas = terminal.arquivos.listar("saida/cartoes", "r01_*_respostas.json")
    assert amb.arquivos.listar("saida/cartoes", "r01_*_respostas.json") == esperadas
    assert len(esperadas) == 13
    for caminho in esperadas:
        nome = caminho.rsplit("/", 1)[1].removesuffix("_respostas.json")
        assert sem_data(respostas(amb, nome)) == sem_data(respostas(terminal, nome)), nome
    for sufixo in ("etapa2.md", "concordancia.json"):
        for caminho in terminal.arquivos.listar("saida/cartoes", f"r01_*_{sufixo}"):
            assert amb.arquivos.ler_texto(caminho) == terminal.arquivos.ler_texto(caminho)
    assert revisao.pendente(amb.servicos) is None
    assert amb.api.enviados == []  # nenhum motivo destes cartões passa pela IA
    assert revisao_trechos.ler_correcoes(amb.arquivos) == []


def test_gabarito_nao_conta_se_o_erro_nao_existe(so_fabrica: Ambiente) -> None:
    amb = so_fabrica
    integ: Any = amb
    aceita, _ = gravar_amostras(integ)
    pagina = Pagina(amb, "r01")
    existe, _ = trechos(pagina, "r01", aceita)
    decidir(amb, aceita, existe["trecho"], "reprovo")
    _, gabarito = trechos(pagina, "r01", aceita)
    assert not gabarito["pendente"]
    aplicar(amb, "r01")
    lida = respostas(amb, "r01_amostra_copias")
    assert lida is not None
    [so] = lida.amostra
    assert (so.erro_existe, so.erro_do_gabarito) == (False, None)


# 8 ------------------------------------------------------------------------


def test_ensaio_fecha_com_as_respostas_da_pagina(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from testes import test_integracao

    def pela_pagina(integ: Integracao) -> None:
        revisao_fabrica.preparar(integ.servicos)
        ambiente: Any = integ
        for caminho in revisao_fabrica.formularios(integ.arquivos, "e01"):
            aprovar_pendentes(ambiente, caminho.name.removesuffix("_revisao.md"))
        revisao_fabrica.aplicar("e01", integ.servicos)
        assert revisao.pendente(integ.servicos) is None

    monkeypatch.setattr(test_integracao, "revisar_tudo", pela_pagina)
    integ = Integracao(tmp_path)
    assert ensaio_pelos_comandos(integ) == 0
    assert ensaio_aprovado(integ)
    assert integ.existe("saida/cartoes/e01_amostra_copias_respostas.json")


# 9 ------------------------------------------------------------------------


def test_reprovar_o_conteudo_nao_reprova_o_formato(amb: Ambiente) -> None:
    alvo = peca(MAN)
    Pagina(amb, "e01")
    decidir(amb, alvo, f"{alvo}_v1_exposicao", "reprovo", MOTIVO)
    aprovar_pendentes(amb, alvo)
    aplicar(amb, "e01")
    lida = respostas(amb, alvo)
    assert lida is not None and lida.formato_certo is True and lida.formato_errado is None


# 10 -----------------------------------------------------------------------


def test_peticao_respondida_recusa_mudanca(so_fabrica: Ambiente) -> None:
    amb, alvo = so_fabrica, peca()
    pagina = Pagina(amb, "e01")
    aprovar_pendentes(amb, alvo)
    aplicar(amb, "e01")
    antes = formulario(amb, alvo).read_bytes()
    formato = id_do(amb, alvo, "Formato")
    for decisao, motivo in (("reprovo", "Mudei."), ("", ""), ("aprovo", "")):
        status, corpo = pagina.post(
            "/api/decisao",
            {
                "rodada": "e01",
                "id": alvo,
                "trecho": formato,
                "decisao": decisao,
                "motivo": motivo,
                "versao": "",
            },
        )
        assert (status, corpo["erro"]) == (400, RESPONDIDA)
    assert formulario(amb, alvo).read_bytes() == antes
    # A respondida pelo Terminal também não fica com nada a revisar.
    outra = pelo_terminal(amb, "s", "n", "s")
    assert outra is not None and outra != alvo
    assert not any(t["pendente"] for t in trechos(pagina, "e01", outra))


def test_cartao_geral_exige_o_motivo(so_fabrica: Ambiente) -> None:
    amb, alvo = so_fabrica, peca()
    Pagina(amb, "e01")
    formato = id_do(amb, alvo, "Formato")
    for versao in ("", "Outro formato."):
        with pytest.raises(revisao_trechos.ErroRevisao, match="motivo"):
            decidir(amb, alvo, formato, "reprovo", "", versao)


# 11 -----------------------------------------------------------------------


def _fotografia(amb: Ambiente) -> dict[str, Any]:
    pasta = amb.raiz / "saida" / "cartoes"
    prontas = {
        c.name: {k: v for k, v in json.loads(c.read_text("utf-8")).items() if "data" not in k}
        for c in sorted(pasta.glob("*.json"))
    }
    return {**test_atualizacao._fotografia(amb), "respostas": prontas}


def _contar(amb: Ambiente) -> int:
    """Quantas gravações a aplicação inteira faz."""
    feitas = 0
    with pytest.MonkeyPatch.context() as m:
        for onde, nome in (
            (revisao_trechos.Arquivos, "_gravar"),
            (revisao_trechos.Arquivos, "acrescentar_linha"),
            (revisao_trechos, "_gravar"),
        ):
            original = getattr(onde, nome)

            def contar(*a: Any, _original: Callable[..., Any] = original, **k: Any) -> Any:
                nonlocal feitas
                feitas += 1
                return _original(*a, **k)

            m.setattr(onde, nome, contar)
        aplicar(amb, "e01")
    return feitas


def test_interrupcao_em_cada_gravacao_e_retomada(amb: Ambiente, tmp_path: Path) -> None:
    for pasta in ("rascunhos", "conferencias", "fichas", "pedidos", "respostas"):
        for caminho in (amb.raiz / "saida" / pasta).glob("r01_*"):
            caminho.unlink()
    alvo = peca(MAN)
    revisao_fabrica.preparar(amb.servicos)
    decidir(amb, alvo, f"{alvo}_v1_exposicao", "reprovo", MOTIVO, VERSAO)
    aprovar_pendentes(amb, alvo)

    def copia(nome: str) -> Ambiente:
        nova = _copiar(amb.raiz, tmp_path / nome)
        nova.api.classificacoes = test_atualizacao._Sempre([texto(_classificacao())])
        return nova

    inteira = copia("inteira")
    total = _contar(inteira)
    esperada = _fotografia(inteira)
    enviados = len(inteira.api.enviados)
    assert esperada["respostas"] and esperada["correcoes"] and total > 15 and enviados
    for n in range(1, total + 1):
        outra = copia(f"queda{n}")
        with pytest.MonkeyPatch.context() as m:
            test_atualizacao._interromper(m, n)
            with pytest.raises(test_atualizacao.Interrompido):
                aplicar(outra, "e01")
        aplicar(outra, "e01")
        assert _fotografia(outra) == esperada, f"queda depois da gravação {n} de {total}"
        nomes = outra.arquivos.listar("saida/pedidos", "*.json")
        assert nomes == inteira.arquivos.listar("saida/pedidos", "*.json")
        # Só se perde, e se pede de novo, a resposta que chegou e não foi gravada.
        assert len(outra.api.enviados) <= enviados + 1


def test_versao_correta_trocada_vale_a_ultima(amb: Ambiente) -> None:
    alvo = peca(MAN)
    revisao_fabrica.preparar(amb.servicos)
    exposicao = f"{alvo}_v1_exposicao"
    decidir(amb, alvo, exposicao, "reprovo", "Falta a data.", VERSAO)
    aplicar(amb, "e01")
    decidir(amb, alvo, exposicao, "")
    aplicar(amb, "e01")
    decidir(amb, alvo, exposicao, "reprovo", "Falta a data.", "Outra versão, por inteiro.")
    aplicar(amb, "e01")
    banco = elementos.Banco(amb.arquivos)
    limite = amb.servicos.config.geral.banco.erros_para_sair
    valem: list[ExemploElemento] = [
        e
        for e in banco.exemplos()
        if e.rodada.startswith("e01") and banco.historico(e.id).oferecido(limite)
    ]
    assert [e.texto for e in valem] == ["Outra versão, por inteiro."]


# 20 -----------------------------------------------------------------------


def test_frases_de_pagina_aberta_e_de_outro_comando(
    so_fabrica: Ambiente, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    amb = so_fabrica
    codigos: list[int] = []

    def atender(http: Any) -> None:
        codigos.append(principal.executar(["avancar"], amb.servicos))
        raise KeyboardInterrupt

    monkeypatch.setattr(servidor.ThreadingHTTPServer, "serve_forever", atender)
    original = servidor.rodar
    monkeypatch.setattr(
        servidor,
        "rodar",
        lambda servicos, rodada, avisar: original(servicos, rodada, avisar, lambda url: None),
    )
    assert principal.executar(["revisar", "--rodada", "e01"], amb.servicos) == 0
    assert codigos == [3]
    assert capsys.readouterr().err.strip() == ABERTA
    # Fechada a página, a frase volta a ser a de hoje.
    with amb.arquivos.travar_comandos():
        assert principal.executar(["revisar"], amb.servicos) == 3
    assert capsys.readouterr().err.strip() == OCUPADO


# Página -------------------------------------------------------------------


def test_efeito_nas_peticoes_da_fabrica(so_fabrica: Ambiente) -> None:
    html = Pagina(so_fabrica, "e01").get("/")
    funcoes = ["const EFEITO =", "const EFEITO_DA_FABRICA =", "function efeito(m, v, t) {"]
    casos = (
        '[["m", ""], ["", "v"], ["m", "v"], ["", ""]]'
        '.map(([m, v]) => efeito(m, v, {especie: "bloco", fabrica: true}))'
    )
    motivo, versao, dois, nada = rodar_js(html, funcoes, casos)
    # Brief 057: depois do efeito nesta petição, quem faz o quê nas parecidas.
    da_motivo = (
        "• O motivo vira guardrail: as próximas petições da fábrica só são escritas com ele "
        "depois que o senhor aprovar o texto, na aba “Guardrails”.\n"
    )
    da_versao = (
        "• A versão vira modelo para as próximas petições. O texto desta petição não muda.\n"
    )
    parecidas = motivo.removeprefix(da_motivo)
    assert parecidas.startswith("• A API lê a correção, uma vez só")
    assert motivo == da_motivo + parecidas
    # Brief 059: a versão sem o motivo fica só nesta petição.
    assert "só nesta petição" in versao and "não muda" in versao and "modelo" not in versao
    assert dois == da_motivo + da_versao + parecidas
    modelo = rodar_js(html, funcoes, 'efeito("m", "", {fabrica: false})')
    assert "vira guardrail" in modelo and modelo.endswith("\n" + parecidas)
    assert nada == rodar_js(html, funcoes, 'efeito("", "", {fabrica: false})')
    # Os cartões gerais e os das amostras não prometem regra nem modelo.
    geral = rodar_js(html, funcoes, 'efeito("m", "", {fabrica: true, especie: "geral"})')
    assert "regra" not in geral and "modelo" not in geral
    # O das amostras é "sim" ou "não": Reprovar salva direto, sem abrir os campos.
    assert 'if (t.especie === "amostra") return salvar(t, rodada, id, "reprovo");' in html
    assert 'const aberto = t.especie !== "amostra" && (' in html
