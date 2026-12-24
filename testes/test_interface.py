"""Teste de aceite do brief 036: a página de revisão e o servidor local.

O servidor sobe numa porta de teste, em 127.0.0.1; a API é o cliente falso. Os
pedidos chegam por um par de sockets locais, porque o conftest bloqueia a rede.
"""

from __future__ import annotations

import http.client
import json
import socket
import threading
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from fabrica import __main__ as principal
from fabrica import revisao_trechos
from fabrica.interface import servidor
from testes.test_base import RODADA, Ambiente

C11_B01 = f"C11_{RODADA}_B01_4"


@pytest.fixture
def amb(tmp_path: Path) -> Ambiente:
    return Ambiente(tmp_path)


def _porta_livre() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        porta: int = s.getsockname()[1]
        return porta


class Pagina:
    """O servidor criado numa porta de teste, em 127.0.0.1, com pedidos HTTP de verdade.

    O conftest (brief 006) bloqueia toda conexão TCP nos testes, inclusive para
    127.0.0.1. Cada pedido é escrito por um par de sockets locais (AF_UNIX, livre no
    bloqueio) e entregue ao servidor pelo mesmo caminho de uma conexão aceita
    (`finish_request`): análise HTTP, rotas e respostas são as do servidor real.
    """

    def __init__(self, amb: Ambiente, rodada: str | None = RODADA) -> None:
        self.http = servidor.criar(amb.servicos, rodada, porta_inicial=_porta_livre())

    def _pedir(self, metodo: str, caminho: str, corpo: bytes = b"") -> tuple[int, str]:
        cliente, lado_do_servidor = socket.socketpair()
        with cliente:
            cabecalhos = (
                f"{metodo} {caminho} HTTP/1.1\r\nHost: 127.0.0.1\r\n"
                f"Content-Type: application/json\r\nContent-Length: {len(corpo)}\r\n"
                "Connection: close\r\n\r\n"
            )
            cliente.sendall(cabecalhos.encode("ascii") + corpo)

            def atender() -> None:
                with lado_do_servidor:
                    self.http.finish_request(lado_do_servidor, ("127.0.0.1", 0))

            linha = threading.Thread(target=atender)
            linha.start()
            resposta = http.client.HTTPResponse(cliente)
            resposta.begin()
            texto = resposta.read().decode("utf-8")
            linha.join(timeout=10)
            return resposta.status, texto

    def get(self, caminho: str) -> Any:
        status, texto = self._pedir("GET", caminho)
        assert status == 200, texto
        return json.loads(texto) if caminho.startswith("/api/") else texto

    def post(self, caminho: str, dados: dict[str, Any]) -> tuple[int, Any]:
        status, texto = self._pedir("POST", caminho, json.dumps(dados).encode("utf-8"))
        return status, json.loads(texto)

    def fechar(self) -> None:
        self.http.server_close()


@pytest.fixture
def pagina(amb: Ambiente) -> Iterator[Pagina]:
    amb.rodar(["B01", "B03"])
    aberta = Pagina(amb)
    yield aberta
    aberta.fechar()


def _formulario(amb: Ambiente, caso: str = "B01") -> str:
    caminho = amb.raiz / "peticoes_para_aprovar" / RODADA / f"{caso}_revisao.md"
    return caminho.read_text("utf-8")


def _decisao(**campos: str) -> dict[str, str]:
    return {
        "rodada": RODADA,
        "id": "B01",
        "trecho": C11_B01,
        "decisao": "reprovo",
        "motivo": "",
        "versao": "",
        **campos,
    }


# 1 ------------------------------------------------------------------------


def test_servidor_so_em_127_0_0_1(amb: Ambiente) -> None:
    amb.rodar(["B01"])
    porta = _porta_livre()
    with socket.socket() as ocupada:
        ocupada.bind(("127.0.0.1", porta))
        ocupada.listen()
        http = servidor.criar(amb.servicos, RODADA, porta_inicial=porta)
        try:
            assert http.server_address[0] == "127.0.0.1"
            assert http.server_address[1] > porta  # a primeira livre a partir da pedida
        finally:
            http.server_close()
    assert amb.servicos.config.geral.revisao.porta_inicial == 8765


# 2 ------------------------------------------------------------------------


def test_rotas_leitura(amb: Ambiente, pagina: Pagina) -> None:
    html = pagina.get("/")
    assert "Aplicar revisão" in html and "<script" in html
    assert "fonts.googleapis" not in html and "http://" not in html.replace("http://127.0.0.1", "")
    rodadas = pagina.get("/api/rodadas")
    assert rodadas["rodadas"] == [{"rodada": RODADA, "peticoes": 2, "trechos": 18, "revisados": 0}]
    assert rodadas["inicial"] == RODADA
    peticoes = pagina.get(f"/api/peticoes?rodada={RODADA}")
    assert [p["id"] for p in peticoes["peticoes"]] == ["B01", "B03"]
    assert peticoes["peticoes"][0]["total"] == 9 and peticoes["correcoes"] == []
    peticao = pagina.get(f"/api/peticao?rodada={RODADA}&id=B01")
    assert len(peticao["trechos"]) == 9
    quarto = peticao["trechos"][3]
    assert quarto["trecho"] == C11_B01 and quarto["codigo"] == "C11"
    assert quarto["decisao"] is None and "Lei 9.099/1995" in quarto["texto"]
    parecidos = pagina.get(f"/api/parecidos?trecho={C11_B01}")
    assert [(p["rodada"], p["id"], p["trecho"]) for p in parecidos["trechos"]] == [
        (RODADA, "B01", C11_B01),
        (RODADA, "B03", f"C11_{RODADA}_B03_4"),
    ]
    assert pagina.get("/api/andamento")["rodando"] is False


# 3 ------------------------------------------------------------------------


def test_decisao_salva_no_formulario(amb: Ambiente, pagina: Pagina) -> None:
    versao = "Primeira linha da versão.\n\nSegunda linha da versão."
    status, _ = pagina.post("/api/decisao", _decisao(motivo="Os fatos estão vagos.", versao=versao))
    assert status == 200
    formulario = _formulario(amb)
    assert "Decisão: reprovo\nMotivo: Os fatos estão vagos.\nVersão correta: Primeira" in (
        formulario
    )
    lidas, erros = revisao_trechos.ler_formulario(formulario, "B01_revisao.md")
    assert erros == []
    [quarto] = [d for d in lidas if d.trecho == C11_B01]
    assert (quarto.decisao, quarto.motivo, quarto.versao) == (
        "reprovo",
        "Os fatos estão vagos.",
        versao,
    )
    assert [d.decisao for d in lidas if d.trecho != C11_B01] == [None] * 8
    status, _ = pagina.post("/api/decisao", _decisao(decisao="aprovo"))
    assert status == 200
    peticao = pagina.get(f"/api/peticao?rodada={RODADA}&id=B01")
    assert peticao["trechos"][3]["decisao"] == "aprovo"
    # Item 6 das correções: trocar de decisão nunca apaga o que foi escrito.
    assert peticao["trechos"][3]["motivo"] == "Os fatos estão vagos."
    assert peticao["trechos"][3]["versao"] == versao


# 4 ------------------------------------------------------------------------


def test_reprovar_exige_um_campo(amb: Ambiente, pagina: Pagina) -> None:
    antes = _formulario(amb)
    status, corpo = pagina.post("/api/decisao", _decisao(motivo="  ", versao=""))
    assert status == 400 and "motivo" in corpo["erro"]
    assert _formulario(amb) == antes
    status, _ = pagina.post("/api/decisao", _decisao(versao="Só a versão correta."))
    assert status == 200


# 5 ------------------------------------------------------------------------


@pytest.mark.parametrize(
    "campos",
    [
        {"rodada": "../../tmp"},
        {"id": "../B01"},
        {"id": "B99"},
        {"trecho": "C11_b01_B01_99"},
        {"decisao": "talvez"},
    ],
)
def test_escrita_fora_das_pastas_recusada(
    amb: Ambiente, pagina: Pagina, campos: dict[str, str]
) -> None:
    antes = _formulario(amb)
    status, corpo = pagina.post("/api/decisao", _decisao(**{"decisao": "aprovo", **campos}))
    assert status == 400 and corpo["erro"]
    assert _formulario(amb) == antes
    raiz = amb.raiz
    assert servidor.dentro_das_pastas(raiz, raiz / "peticoes_para_aprovar" / RODADA / "x.md")
    assert servidor.dentro_das_pastas(raiz, raiz / "saida" / "x.json")
    assert not servidor.dentro_das_pastas(raiz, raiz / "dados" / "x.json")
    assert not servidor.dentro_das_pastas(raiz, raiz / "peticoes_para_aprovar" / ".." / "x")


# 6 ------------------------------------------------------------------------


def test_formulario_editado_no_terminal_aparece_na_pagina(amb: Ambiente, pagina: Pagina) -> None:
    caminho = amb.raiz / "peticoes_para_aprovar" / RODADA / "B01_revisao.md"
    texto = caminho.read_text("utf-8")
    texto = texto.replace("Decisão: \n", "Decisão: aprovo\n", 1)
    caminho.write_text(texto, "utf-8")
    peticao = pagina.get(f"/api/peticao?rodada={RODADA}&id=B01")
    assert peticao["trechos"][0]["decisao"] == "aprovo"
    assert pagina.get(f"/api/peticoes?rodada={RODADA}")["peticoes"][0]["revisados"] == 1


# 7 ------------------------------------------------------------------------


def test_estimar_antes_de_aplicar(amb: Ambiente, pagina: Pagina) -> None:
    pagina.post("/api/decisao", _decisao(motivo="Os fatos estão vagos."))
    enviados = len(amb.api.enviados)
    status, estimativa = pagina.post("/api/estimar", {"rodada": RODADA})
    assert status == 200
    assert estimativa["classificacoes"] == 1 and estimativa["trechos"] == 1
    assert estimativa["dolares"] > 0
    assert estimativa["aviso"] == (estimativa["dolares"] > 5)
    assert len(amb.api.enviados) == enviados  # estimar não chama a API
    # No Terminal, sem confirmação nada é aplicado.
    argumentos = ["revisao", "--aplicar", "--rodada", RODADA]
    pagina.fechar()
    assert principal.executar(argumentos, amb.servicos, lambda pergunta: "n") == 1
    assert len(amb.api.enviados) == enviados
    assert revisao_trechos.ler_correcoes(amb.arquivos) == []
    # Pela página: aplicar e acompanhar o andamento.
    nova = Pagina(amb)
    try:
        status, corpo = nova.post("/api/aplicar", {"rodada": RODADA})
        assert status == 200 and corpo["iniciado"] is True
        andamento = nova.get("/api/andamento")
        for _ in range(200):
            if not andamento["rodando"]:
                break
            time.sleep(0.05)
            andamento = nova.get("/api/andamento")
        assert andamento["erro"] is None
        assert andamento["resultado"]["correcoes"] == 1
        assert andamento["resultado"]["olhados"] == 1
    finally:
        nova.fechar()
    assert len(revisao_trechos.ler_correcoes(amb.arquivos)) == 1


# Correções depois da primeira abertura (responsável, 2026-12-03) ----------


def test_pagina_tem_salvar_correcao_e_aviso_de_saida(pagina: Pagina) -> None:
    html = pagina.get("/")
    # 1 e 2: botão depois do aviso do agente, ativo só com texto; avisos de salvo e não salvo.
    assert html.index("O que o agente vai fazer:") < html.index("Salvar correção")
    assert "disabled: !podeSalvar" in html
    assert "Correção salva às " in html and "Alterações não salvas" in html
    # 3: salvar ao sair do campo continua, com o texto novo no pé do cartão.
    assert "Salva ao clicar em Salvar correção ou ao sair do campo." in html
    assert "a reprovação é salva ao sair do campo" not in html
    assert "onchange: sair" in html
    # 4: o navegador avisa antes de fechar ou recarregar com alteração não salva.
    assert 'addEventListener("beforeunload"' in html
    # 5: aprovar continua salvando na hora, com o aviso no cartão.
    assert "Aprovado: vira modelo deste trecho" in html


def test_campo_do_motivo_quebra_linha_sem_rolagem_lateral(pagina: Pagina) -> None:
    html = pagina.get("/")
    regra = html.split(".campo textarea {", 1)[1].split("}", 1)[0]
    assert "overflow-x: hidden" in regra and "overflow-wrap: anywhere" in regra
    assert "white-space: pre-wrap" in regra
    # Os dois campos com a mesma altura inicial: o texto de exemplo cabe sem rolagem.
    assert 'rows: "3", placeholder: "O que está errado' in html


# Correções depois da primeira abertura, segunda leva (responsável, 2026-12-03) ---


def _trecho(pagina: Pagina) -> dict[str, Any]:
    trecho: dict[str, Any] = pagina.get(f"/api/peticao?rodada={RODADA}&id=B01")["trechos"][3]
    return trecho


def test_trocar_ou_desfazer_decisao_nunca_apaga_o_texto(amb: Ambiente, pagina: Pagina) -> None:
    versao = "A versão correta do trecho."
    pagina.post("/api/decisao", _decisao(motivo="Os fatos estão vagos.", versao=versao))
    # De reprovado para aprovado, e para desfeito, sem mandar o texto: nada se apaga.
    for decisao, esperada in (("aprovo", "aprovo"), ("", None), ("reprovo", "reprovo")):
        status, _ = pagina.post("/api/decisao", _decisao(decisao=decisao))
        assert status == 200
        trecho = _trecho(pagina)
        assert trecho["decisao"] == esperada
        assert (trecho["motivo"], trecho["versao"]) == ("Os fatos estão vagos.", versao)
    # O responsável pode mudar o próprio texto ao reprovar.
    pagina.post("/api/decisao", _decisao(motivo="Motivo novo.", versao=versao))
    assert _trecho(pagina)["motivo"] == "Motivo novo."


def test_copia_do_formulario_antes_de_cada_gravacao(amb: Ambiente, pagina: Pagina) -> None:
    historico = amb.raiz / "peticoes_para_aprovar" / RODADA / ".historico"
    original = _formulario(amb)
    pagina.post("/api/decisao", _decisao(motivo="Primeiro motivo."))
    depois_da_primeira = _formulario(amb)
    pagina.post("/api/decisao", _decisao(decisao="aprovo"))
    copias = sorted(historico.glob("B01_revisao_*.md"))
    assert [c.read_text("utf-8") for c in copias] == [original, depois_da_primeira]
    # Pedido recusado não grava, e não faz cópia.
    status, _ = pagina.post("/api/decisao", _decisao(decisao="talvez"))
    assert status == 400
    assert len(sorted(historico.glob("B01_revisao_*.md"))) == 2


def test_pagina_desfazer_so_pelo_botao_proprio(pagina: Pagina) -> None:
    html = pagina.get("/")
    assert "Desfazer reprovação" in html and "Desfazer aprovação" in html
    assert "Reprovação desfeita" in html and "Aprovação desfeita" in html
    assert "Decisão apagada" not in html
    # A confirmação é na própria página e diz que o texto escrito fica.
    assert "O motivo e a versão correta continuam no formulário." in html
    assert "window.confirm" not in html


# Correções da página, decididas pelo responsável (2026-12-09) --------------


def test_clique_no_cartao_nao_apaga_a_selecao(pagina: Pagina) -> None:
    html = pagina.get("/")
    # 1: com texto selecionado, o clique no cartão não abre o painel nem redesenha.
    assert "function temSelecao()" in html
    assert "window.getSelection()" in html
    cartao = html.split("function cartao(", 1)[1].split("\nfunction ", 1)[0]
    assert "if (temSelecao()) return;" in cartao
    # O botão próprio faz o mesmo que o clique no cartão.
    assert "Ver nas outras petições" in cartao and "escolher(t.trecho)" in cartao
    # Nenhuma regra impede a seleção de texto, nem nos campos nem na ficha.
    assert "user-select" not in html
    # Um segundo clique no mesmo trecho não redesenha a página.
    escolher = html.split("async function escolher(", 1)[1].split("\n}", 1)[0]
    assert "estado.escolhido === trecho" in escolher


def test_situacao_por_escrito_e_so_as_acoes_possiveis(pagina: Pagina) -> None:
    html = pagina.get("/")
    # 2: a situação por escrito no alto de cada cartão.
    for situacao in ("A revisar", "Aprovado", "Reprovado", "Atualizado pelo agente"):
        assert f'"{situacao}"' in html
    assert 'class: "rotulo-estado' in html
    # Só as ações possíveis em cada situação.
    trecho = (
        'ACOES_DO_TRECHO = { "": ["aprovar", "reprovar"], '
        'aprovo: ["reprovar", "desfazer"], reprovo: ["aprovar", "desfazer"] }'
    )
    sugestao_ = (
        'ACOES_DA_SUGESTAO = { pendente: ["aprovar", "recusar"], '
        'aprovada: ["recusar", "desfazer"], recusada: ["aprovar", "desfazer"] }'
    )
    assert trecho in html and sugestao_ in html
    # Nenhum botão "aceso" indica estado.
    assert ".bt.a.on" not in html and ".bt.r.on" not in html and '" on"' not in html
    # De aprovado para reprovado: um clique em Reprovar abre os dois campos com o texto.
    assert "Reprovar abre os dois campos, com o texto já escrito" in html
    sugestao = html.split("function cartaoSugestao(", 1)[1].split("\n}", 1)[0]
    assert "rotulo-estado" in sugestao and "ACOES_DA_SUGESTAO" in sugestao


# Brief 041 ----------------------------------------------------------------


def _trechos(pagina: Pagina) -> list[dict[str, Any]]:
    lidos: list[dict[str, Any]] = pagina.get(f"/api/peticao?rodada={RODADA}&id=B01")["trechos"]
    return lidos


def _funcao(html: str, nome: str) -> str:
    return html.split(f"async function {nome}(", 1)[1].split("\n}", 1)[0]


# A1


def test_pagina_mostra_o_bloco_com_erro(amb: Ambiente, pagina: Pagina) -> None:
    pagina.post("/api/decisao", _decisao(motivo="Os fatos estão vagos.", versao="Texto certo."))
    caminho = amb.raiz / "peticoes_para_aprovar" / RODADA / "B01_revisao.md"
    caminho.write_text(_formulario(amb).replace("Decisão: reprovo", "Decisão: reprovado"), "utf-8")
    trecho = _trechos(pagina)[3]
    assert trecho["decisao"] is None
    assert (trecho["motivo"], trecho["versao"]) == ("Os fatos estão vagos.", "Texto certo.")
    assert "'reprovado' não é aprovo nem reprovo" in trecho["erro"]
    assert _trechos(pagina)[0]["erro"] == ""
    assert "t.erro" in pagina.get("/").split("function cartao(", 1)[1]


# A7


def test_decisoes_simultaneas_nao_se_perdem(amb: Ambiente, pagina: Pagina) -> None:
    trechos = [t["trecho"] for t in _trechos(pagina)]
    assert len(trechos) == 9
    for volta in range(10):
        decisao = "aprovo" if volta % 2 == 0 else ""
        respostas: list[int] = []

        def decidir(trecho: str, decisao: str = decisao, feitas: list[int] = respostas) -> None:
            corpo = _decisao(trecho=trecho, decisao=decisao)
            feitas.append(pagina.post("/api/decisao", corpo)[0])

        linhas = [threading.Thread(target=decidir, args=(t,)) for t in trechos]
        for linha in linhas:
            linha.start()
        for linha in linhas:
            linha.join()
        assert respostas == [200] * 9
        assert _formulario(amb).count("Decisão: aprovo") == (9 if decisao else 0)


def test_decisao_com_texto_lido_antigo_e_recusada(amb: Ambiente, pagina: Pagina) -> None:
    lido = {"decisao": "", "motivo": "", "versao": ""}
    corpo: dict[str, Any] = {**_decisao(motivo="Motivo mais novo."), "lido": lido}
    status, resposta = pagina.post("/api/decisao", corpo)
    assert status == 200
    assert resposta["lido"] == {
        "decisao": "reprovo",
        "motivo": "Motivo mais novo.",
        "versao": "",
    }
    antes = _formulario(amb)
    corpo = {**_decisao(motivo="Motivo da outra aba."), "lido": lido}
    status, resposta = pagina.post("/api/decisao", corpo)
    assert status == 400 and resposta["mudou"] is True
    assert "este trecho mudou depois que a página foi aberta" in resposta["erro"]
    assert "Motivo mais novo." in resposta["erro"]
    assert _formulario(amb) == antes
    html = pagina.get("/")
    salvar = _funcao(html, "salvarAgora")
    assert "lido: lido" in salvar and "falha.mudou" in salvar


def test_com_a_aplicacao_em_andamento_nada_grava(
    amb: Ambiente, pagina: Pagina, monkeypatch: pytest.MonkeyPatch
) -> None:
    comecou, pode_acabar = threading.Event(), threading.Event()

    def aplicar_devagar(*argumentos: Any, **opcoes: Any) -> revisao_trechos.ResultadoRevisao:
        comecou.set()
        assert pode_acabar.wait(10)
        return revisao_trechos.ResultadoRevisao()

    monkeypatch.setattr(revisao_trechos, "aplicar", aplicar_devagar)
    antes = _formulario(amb)
    assert pagina.post("/api/aplicar", {"rodada": RODADA})[0] == 200
    try:
        assert comecou.wait(10)
        gravam = set(servidor.ROTAS_POST) - {"/api/estimar"}
        assert len(gravam) == 6
        for rota in sorted(gravam):
            status, resposta = pagina.post(rota, _decisao(decisao="aprovo"))
            assert status == 400 and "sendo aplicada" in resposta["erro"], rota
        assert _formulario(amb) == antes
    finally:
        pode_acabar.set()
    for _ in range(200):
        if not pagina.get("/api/andamento")["rodando"]:
            break
        time.sleep(0.05)
    assert pagina.post("/api/decisao", _decisao(decisao="aprovo"))[0] == 200


def test_aplicar_espera_a_decisao_que_esta_sendo_gravada(
    amb: Ambiente, pagina: Pagina, monkeypatch: pytest.MonkeyPatch
) -> None:
    gravando, pode_acabar = threading.Event(), threading.Event()
    ordem: list[str] = []
    salvar = revisao_trechos.salvar_decisao

    def salvar_devagar(*argumentos: Any) -> Any:
        gravando.set()
        assert pode_acabar.wait(10)
        feito = salvar(*argumentos)
        ordem.append("decisão")
        return feito

    def aplicar(*argumentos: Any, **opcoes: Any) -> revisao_trechos.ResultadoRevisao:
        ordem.append("aplicar")
        return revisao_trechos.ResultadoRevisao()

    monkeypatch.setattr(revisao_trechos, "salvar_decisao", salvar_devagar)
    monkeypatch.setattr(revisao_trechos, "aplicar", aplicar)
    pedidos = [("/api/decisao", _decisao(decisao="aprovo")), ("/api/aplicar", {"rodada": RODADA})]
    linhas = [threading.Thread(target=pagina.post, args=p) for p in pedidos]
    linhas[0].start()
    assert gravando.wait(10)
    linhas[1].start()
    linhas[1].join(timeout=0.3)  # sem a trava, a aplicação já teria começado
    pode_acabar.set()
    for linha in linhas:
        linha.join(timeout=10)
    for _ in range(200):
        if len(ordem) == 2:
            break
        time.sleep(0.02)
    assert ordem == ["decisão", "aplicar"]


# A8


def test_aplicar_nao_joga_fora_texto_nao_salvo(pagina: Pagina) -> None:
    html = pagina.get("/")
    aplicar = _funcao(html, "aoAplicar")
    assert aplicar.index("estado.sujos") < aplicar.index("/api/estimar")
    acompanhar = _funcao(html, "acompanhar")
    assert "estado.rascunhos = {}" not in acompanhar and "estado.abertos = {}" not in acompanhar


# A3 na página


def test_estimativa_leva_os_avisos_a_pagina(amb: Ambiente, pagina: Pagina) -> None:
    pagina.post("/api/decisao", _decisao(motivo="Os fatos estão vagos."))
    revisao_trechos.aplicar(RODADA, amb.servicos)
    pagina.post("/api/decisao", _decisao(motivo="Outro motivo."))
    status, estimativa = pagina.post("/api/estimar", {"rodada": RODADA})
    assert status == 200 and estimativa["decisoes"] == 0
    [aviso] = estimativa["avisos"]
    assert "B01, trecho 4" in aviso
    assert "e.avisos" in _funcao(pagina.get("/"), "aoAplicar")
