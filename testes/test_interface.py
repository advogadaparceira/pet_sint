"""Teste de aceite do brief 036: a página de revisão e o servidor local.

O servidor sobe numa porta de teste, em 127.0.0.1; a API é o cliente falso. Os
pedidos chegam por um par de sockets locais, porque o conftest bloqueia a rede.
"""

from __future__ import annotations

import http.client
import json
import re
import shutil
import socket
import subprocess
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
from testes.test_pendencia import EMBARGOS, INICIAL, Mesa

C11_B01 = f"C11_{RODADA}_B01_4"


@pytest.fixture
def amb(tmp_path: Path) -> Ambiente:
    return Ambiente(tmp_path)


def rodar_js(html: str, inicios: list[str], expressao: str) -> Any:
    """Brief 046: roda funções puras da página no Node; sem ele, o teste é pulado."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("sem o Node para rodar a função da página")
    partes = []
    for inicio in inicios:
        resto = html.split(inicio, 1)[1]
        fim = "\n}\n" if inicio.startswith("function") else ";\n"
        partes.append(inicio + resto.split(fim, 1)[0] + fim)
    programa = "\n".join([*partes, f"console.log(JSON.stringify({expressao}));"])
    feito = subprocess.run([node, "-e", programa], capture_output=True, text=True, check=True)
    return json.loads(feito.stdout)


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

    @property
    def endereco(self) -> str:
        return f"127.0.0.1:{self.http.server_address[1]}"

    def _pedir(
        self, metodo: str, caminho: str, corpo: bytes = b"", **trocados: str | None
    ) -> tuple[int, str]:
        """`trocados`: cabeçalhos no lugar dos da página (`Content_Type=...`); None tira."""
        cabecalhos: dict[str, str | None] = {
            "Host": self.endereco,
            "Origin": f"http://{self.endereco}",
            "Content-Type": "application/json",
            "Content-Length": str(len(corpo)),
            "Connection": "close",
            **{k.replace("_", "-"): v for k, v in trocados.items()},
        }
        linhas = [f"{k}: {v}" for k, v in cabecalhos.items() if v is not None]
        cliente, lado_do_servidor = socket.socketpair()
        with cliente:
            inicio = "\r\n".join([f"{metodo} {caminho} HTTP/1.1", *linhas]) + "\r\n\r\n"
            cliente.sendall(inicio.encode("ascii") + corpo)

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

    def post(self, caminho: str, dados: dict[str, Any], **trocados: str | None) -> tuple[int, Any]:
        corpo = json.dumps(dados).encode("utf-8")
        status, texto = self._pedir("POST", caminho, corpo, **trocados)
        return status, json.loads(texto)

    def estimar(self) -> dict[str, Any]:
        status, estimativa = self.post("/api/estimar", {"rodada": RODADA})
        assert status == 200, estimativa
        lida: dict[str, Any] = estimativa
        return lida

    def aplicar(self) -> tuple[int, Any]:
        """Brief 043: aplicar exige o código da estimativa. Brief 054: antes, a
        classificação do que é novo."""
        self.classificar()
        return self.post("/api/aplicar", {"rodada": RODADA, "codigo": self.estimar()["codigo"]})

    def classificar(self, rodada: str = RODADA) -> None:
        assert self.post("/api/classificar", {"rodada": rodada})[0] == 200
        andamento = self.esperar()
        assert andamento["erro"] is None, andamento

    def esperar(self) -> dict[str, Any]:
        """O andamento, depois de a aplicação terminar."""
        for _ in range(400):
            andamento: dict[str, Any] = self.get("/api/andamento")
            if not andamento["rodando"]:
                return andamento
            time.sleep(0.02)
        raise AssertionError("a aplicação não terminou")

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
    assert peticoes["peticoes"][0]["total"] == 9 and peticoes["guardrails"] == {
        "total": 0,
        "esperam": 0,
    }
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
    # Brief 054: antes da classificação, só o custo dela; o alcance vem depois.
    assert estimativa["classificacoes"] == 1 and estimativa["trechos"] == 0
    assert estimativa["chamadas"] == 2 and estimativa["alcance"] == []
    assert estimativa["dolares"] > 0
    assert estimativa["aviso"] == (estimativa["dolares"] > 5)
    assert len(amb.api.enviados) == enviados  # estimar não chama a API
    # No Terminal, sem confirmação nada é aplicado: só a classificação foi feita.
    argumentos = ["revisao", "--aplicar", "--rodada", RODADA]
    pagina.fechar()
    assert principal.executar(argumentos, amb.servicos, lambda pergunta: "n") == 1
    assert len(amb.api.enviados) == enviados + 1
    assert revisao_trechos.ler_correcoes(amb.arquivos) == []
    # Pela página: aplicar e acompanhar o andamento.
    nova = Pagina(amb)
    try:
        estimativa = nova.estimar()  # a classificação ficou guardada
        assert estimativa["classificacoes"] == 0 and estimativa["trechos"] == 1
        # Brief 058: um pedido para ler e um para conferir, cada um com um reenvio possível.
        assert estimativa["chamadas"] == 4 and estimativa["dolares"] > 0
        assert estimativa["alcance"][0]["trechos"] == 1
        status, corpo = nova.aplicar()
        assert status == 200 and corpo["iniciado"] is True
        andamento = nova.esperar()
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
    assert html.index("O que o agente vai fazer:") < html.index('onclick: aoSalvar }, "Salvar')
    assert "disabled: !podeSalvar" in html
    assert '"Correção salva"' in html and "Alterações não salvas" in html
    # 3: salvar ao sair do campo continua, com o texto novo no pé do cartão.
    assert "Salva ao clicar num dos botões ou ao sair do campo." in html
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
    assert re.search(r'rows: "3", placeholder: soMotivo \? "[^"]+" : "Qual regra foi violada', html)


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
    assert pagina.aplicar()[0] == 200
    try:
        assert comecou.wait(10)
        gravam = set(servidor.ROTAS_POST) - set(servidor.SEM_TRAVA)
        assert len(gravam) == 16
        for rota in sorted(gravam):
            status, resposta = pagina.post(rota, _decisao(decisao="aprovo"))
            assert status == 400 and "sendo aplicada" in resposta["erro"], rota
        assert _formulario(amb) == antes
    finally:
        pode_acabar.set()
    pagina.esperar()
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

    # Brief 043: a decisão gravada de novo é a mesma, e o código da estimativa continua valendo.
    assert pagina.post("/api/decisao", _decisao(decisao="aprovo"))[0] == 200
    codigo = pagina.estimar()["codigo"]
    monkeypatch.setattr(revisao_trechos, "salvar_decisao", salvar_devagar)
    monkeypatch.setattr(revisao_trechos, "aplicar", aplicar)
    pedidos = [
        ("/api/decisao", _decisao(decisao="aprovo")),
        ("/api/aplicar", {"rodada": RODADA, "codigo": codigo}),
    ]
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


# Brief 043 ----------------------------------------------------------------


# A11


@pytest.mark.parametrize(
    "trocados",
    [
        {"Host": "outro-site.example"},
        {"Host": "127.0.0.1:1"},
        {"Host": None},
        {"Origin": "http://outro-site.example"},
        {"Origin": "null"},
        {"Content_Type": "text/plain"},
        {"Content_Type": None},
    ],
)
def test_pedido_de_outra_origem_e_recusado(
    amb: Ambiente, pagina: Pagina, trocados: dict[str, str | None]
) -> None:
    codigo = pagina.estimar()["codigo"]
    antes, enviados = _formulario(amb), len(amb.api.enviados)
    status, corpo = pagina.post("/api/decisao", _decisao(decisao="aprovo"), **trocados)
    assert status == 403 and corpo["erro"]
    dados = {"rodada": RODADA, "codigo": codigo}
    assert pagina.post("/api/aplicar", dados, **trocados)[0] == 403
    assert pagina.post("/api/estimar", {"rodada": RODADA}, **trocados)[0] == 403
    assert _formulario(amb) == antes and len(amb.api.enviados) == enviados
    assert pagina.get("/api/andamento")["rodando"] is False


def test_pedido_da_propria_pagina_e_aceito(amb: Ambiente, pagina: Pagina) -> None:
    porta = pagina.http.server_address[1]
    corpo = _decisao(decisao="aprovo")
    assert pagina.post("/api/decisao", corpo, Origin=None)[0] == 200
    local = {"Host": f"localhost:{porta}", "Origin": f"http://localhost:{porta}"}
    assert pagina.post("/api/decisao", corpo, **local)[0] == 200
    tipo = "application/json; charset=utf-8"
    assert pagina.post("/api/decisao", corpo, Content_Type=tipo)[0] == 200


def test_aplicar_sem_estimativa_e_recusado(amb: Ambiente, pagina: Pagina) -> None:
    pagina.post("/api/decisao", _decisao(motivo="Os fatos estão vagos."))
    enviados = len(amb.api.enviados)
    for dados in ({"rodada": RODADA}, {"rodada": RODADA, "codigo": "inventado"}):
        status, corpo = pagina.post("/api/aplicar", dados)
        assert status == 400 and "estimativa" in corpo["erro"]
    # Decisão nova depois da estimativa: recusa e pede outra.
    codigo = pagina.estimar()["codigo"]
    pagina.post("/api/decisao", _decisao(motivo="Falta a data."))
    status, corpo = pagina.post("/api/aplicar", {"rodada": RODADA, "codigo": codigo})
    assert status == 400 and "mudaram depois da estimativa" in corpo["erro"]
    assert len(amb.api.enviados) == enviados
    assert revisao_trechos.ler_correcoes(amb.arquivos) == []
    # Brief 054: com correção por classificar, o alcance ainda não foi mostrado.
    dados = {"rodada": RODADA, "codigo": pagina.estimar()["codigo"]}
    status, corpo = pagina.post("/api/aplicar", dados)
    assert status == 400 and "por classificar" in corpo["erro"]
    pagina.classificar()
    # O código vale uma vez.
    codigo = pagina.estimar()["codigo"]
    dados = {"rodada": RODADA, "codigo": codigo}
    assert pagina.post("/api/aplicar", dados)[0] == 200
    pagina.esperar()
    assert pagina.post("/api/aplicar", dados)[0] == 400
    assert "codigo: codigo" in _funcao(pagina.get("/"), "confirmar")


# A13


def test_pagina_retoma_trechos_pendentes(amb: Ambiente, pagina: Pagina) -> None:
    pagina.post("/api/decisao", _decisao(motivo="Os fatos estão vagos."))

    amb.porteiro.respostas = ["vez_nao_veio"]
    amb.local.sempre_muda(
        "[NOME DA PARTE AUTORA] descobriu, em [DATA DA CONSULTA], a inscrição de R$ 1.380,00, "
        "com rito especial."
    )
    assert pagina.aplicar()[0] == 200
    andamento = pagina.esperar()
    assert "Clique em Continuar mais tarde." in andamento["erro"]
    estimativa = pagina.estimar()
    assert (estimativa["decisoes"], estimativa["trechos"]) == (0, 1)
    # Brief 058: a leitura já está paga; falta conferir o que a LLM local escrever.
    assert estimativa["retomar"] is True and estimativa["alcance"][0]["leituras"] == 0
    assert estimativa["alcance"][0]["conferencias"] == 1 and estimativa["dolares"] > 0
    assert pagina.aplicar()[0] == 200
    andamento = pagina.esperar()
    assert andamento["erro"] is None and andamento["resultado"]["olhados"] == 1
    assert pagina.estimar()["retomar"] is False
    aplicar = _funcao(pagina.get("/"), "aoAplicar")
    assert "if (!e.decisoes && !e.retomar)" in aplicar and "Retomar" in aplicar


# A28


def test_alerta_de_gasto_no_andamento(amb: Ambiente, pagina: Pagina) -> None:
    assert pagina.get("/api/andamento")["alerta"] == ""
    amb.servicos.gasto._alerta = amb.servicos.gasto.total_gasto()
    pagina.post("/api/decisao", _decisao(motivo="Os fatos estão vagos."))
    assert pagina.aplicar()[0] == 200
    andamento = pagina.esperar()
    assert "alerta" in andamento["alerta"]
    assert "a.alerta" in _funcao(pagina.get("/"), "acompanhar")


# A30


def test_arquivo_invalido_vira_mensagem(amb: Ambiente, pagina: Pagina) -> None:
    caminho = amb.raiz / "saida" / "elementos" / "variantes.jsonl"
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text("isto não é JSON\n", "utf-8")
    status, texto = pagina._pedir("GET", f"/api/peticao?rodada={RODADA}&id=B01")
    assert status == 500 and "variantes.jsonl, linha 1" in json.loads(texto)["erro"]
    status, corpo = pagina.post(
        "/api/variante",
        {"rodada": RODADA, "id": "B01", "trecho": C11_B01, "variante": "C11-um"},
    )
    assert status == 500 and "variantes.jsonl, linha 1" in corpo["erro"]


# A23


def test_portas_tentadas_vem_do_config(tmp_path: Path) -> None:
    amb = Ambiente(tmp_path, portas_tentadas=1)
    with socket.socket() as ocupada:
        ocupada.bind(("127.0.0.1", 0))
        ocupada.listen()
        porta = ocupada.getsockname()[1]
        with pytest.raises(revisao_trechos.ErroRevisao, match="nenhuma porta livre"):
            servidor.criar(amb.servicos, None, porta)


# A27


def test_pagina_diz_o_que_a_estimativa_conta(pagina: Pagina) -> None:
    aplicar = _funcao(pagina.get("/"), "aoAplicar")
    for frase in (
        "das outras petições para a API ler",
        "Custo provável: US$ ",
        "da leitura e da conferência",
    ):
        assert frase in aplicar


# Brief 044: os números mostram o trabalho pendente --------------------------


@pytest.fixture
def mesa(amb: Ambiente) -> Mesa:
    return Mesa(amb)


@pytest.fixture
def da_mesa(amb: Ambiente) -> Iterator[Pagina]:
    aberta = Pagina(amb)
    yield aberta
    aberta.fechar()


IDS_DA_PAGINA = [
    *(
        "titulo",
        "ensaios-antigos",
        "n-aprov",
        "n-reprov",
        "n-pend",
        "peticoes",
        "nome-peticao",
        "sub-peticao",
    ),
    *("filtro", "trechos", "parecidos", "correcoes", "cobertura", "norma-nova", "resumo"),
    *("continuar", "levar"),  # brief 057: "continuar"; brief 056: "norma-nova"
    *("aplicar", "janela"),
]


def _numeros(pagina: Pagina, rodada: str = RODADA) -> dict[str, int]:
    """O "a revisar" de cada petição da lista, de uma resposta só."""
    lista = pagina.get(f"/api/peticoes?rodada={rodada}")["peticoes"]
    return {p["id"]: p["a_revisar"] for p in lista}


def _no_filtro(pagina: Pagina, caso: str, rodada: str = RODADA) -> list[str]:
    """Os trechos do filtro "A revisar"."""
    trechos = pagina.get(f"/api/peticao?rodada={rodada}&id={caso}")["trechos"]
    return [t["trecho"] for t in trechos if t["pendente"]]


def _nove_iguais(mesa: Mesa) -> None:
    for n in range(1, 10):
        mesa.peticao(f"B{n:02d}", ("C12", "A mesma tese."), ("C11", f"Os fatos do caso {n}."))


def test_aprovar_um_trecho_baixa_o_numero_nas_nove(mesa: Mesa, da_mesa: Pagina) -> None:
    _nove_iguais(mesa)
    assert _numeros(da_mesa) == {f"B{n:02d}": 2 for n in range(1, 10)}
    c12 = f"C12_{RODADA}_B01_1"
    assert da_mesa.post("/api/decisao", _decisao(trecho=c12, decisao="aprovo"))[0] == 200
    assert _numeros(da_mesa) == {f"B{n:02d}": 1 for n in range(1, 10)}
    primeira = da_mesa.get(f"/api/peticoes?rodada={RODADA}")["peticoes"][0]
    assert (primeira["aprovados"], primeira["reprovados"]) == (1, 0)
    outras = da_mesa.get(f"/api/peticoes?rodada={RODADA}")["peticoes"][1:]
    assert all((p["aprovados"], p["reprovados"]) == (0, 0) for p in outras)
    # No cartão e no quadro das outras petições, o mesmo rótulo.
    na_b05 = da_mesa.get(f"/api/peticao?rodada={RODADA}&id=B05")["trechos"][0]
    assert (na_b05["pendente"], na_b05["rotulo"]) == (False, "Já validado na B01")
    assert na_b05["decisao"] is None
    parecidos = da_mesa.get(f"/api/parecidos?trecho={c12}")["trechos"]
    assert [t["rotulo"] for t in parecidos] == ["Aprovado"] + ["Já validado na B01"] * 8
    assert not any(t["pendente"] for t in parecidos)
    # Desfeita, os números voltam ao que eram.
    assert da_mesa.post("/api/decisao", _decisao(trecho=c12, decisao=""))[0] == 200
    assert _numeros(da_mesa) == {f"B{n:02d}": 2 for n in range(1, 10)}


def test_numeros_mudam_depois_de_aplicar(amb: Ambiente) -> None:
    """Reprovado o único modelo do formal no tipo, o da outra petição conta (brief 045), e
    continua a contar depois de atualizado pelo agente, como o próprio do caso."""
    amb.rodar(["B01", "B03"])
    pagina = Pagina(amb)
    try:
        # B01 e B03 têm os mesmos textos: tudo aprovado na B01 sai da conta na B03.
        for t in _trechos(pagina):
            pagina.post("/api/decisao", _decisao(trecho=t["trecho"], decisao="aprovo"))
        assert _numeros(pagina) == {"B01": 0, "B03": 0}
        for numero, codigo in ((2, "C03"), (4, "C11")):
            corpo = _decisao(
                trecho=f"{codigo}_{RODADA}_B01_{numero}", motivo=f"Falta algo em {codigo}."
            )
            assert pagina.post("/api/decisao", corpo)[0] == 200
        assert _numeros(pagina) == {"B01": 0, "B03": 2}
        velhos = {t["codigo"]: t["texto"] for t in _trechos(pagina)}
        amb.local.muda(*(f"{velhos[c]} Com a data." for c in ("C03", "C11")))
        assert pagina.aplicar()[0] == 200
        assert pagina.esperar()["resultado"]["atualizados"] == 2
        assert _numeros(pagina) == {"B01": 0, "B03": 2}
        trechos = pagina.get(f"/api/peticao?rodada={RODADA}&id=B03")["trechos"]
        mudados = {t["codigo"]: t for t in trechos if t["atualizado"]}
        assert {c: t["pendente"] for c, t in mudados.items()} == {"C03": True, "C11": True}
        c03, c11 = mudados["C03"]["trecho"], mudados["C11"]["trecho"]
        assert _no_filtro(pagina, "B03") == [c03, c11]
        leia_me = amb.raiz / "peticoes_para_aprovar" / RODADA / "LEIA-ME.md"
        linhas = [li for li in leia_me.read_text("utf-8").split("\n") if "; a revisar: " in li]
        assert [li.rsplit(": ", 1)[1] for li in linhas] == ["0", "2"]
        for trecho in (c03, c11):
            corpo = _decisao(id="B03", trecho=trecho, decisao="aprovo")
            assert pagina.post("/api/decisao", corpo)[0] == 200
        assert _numeros(pagina) == {"B01": 0, "B03": 0}
    finally:
        pagina.fechar()


def _mesa_variada(mesa: Mesa) -> None:
    mesa.peticao("B01", ("C01", mesa.formula(INICIAL)), ("C11", "Fatos um."), ("C15", "Provas um."))
    mesa.peticao(
        "B02", ("C01", mesa.formula(INICIAL)), ("C11", "Fatos dois."), ("C15", "Provas dois.")
    )
    mesa.peticao("B11", ("H02", "Prazo um."), ("H12", "Vício um."), tipo=EMBARGOS)
    mesa.peticao("B12", ("H02", "Prazo dois."), ("sem_codigo", "Solto."), tipo=EMBARGOS)


def test_o_numero_do_alto_e_a_soma_da_lista_e_do_filtro(mesa: Mesa, da_mesa: Pagina) -> None:
    _mesa_variada(mesa)
    numeros = _numeros(da_mesa)
    assert numeros == {"B01": 2, "B02": 1, "B11": 2, "B12": 1}
    assert {caso: len(_no_filtro(da_mesa, caso)) for caso in numeros} == numeros
    assert _no_filtro(da_mesa, "B02") == [f"C11_{RODADA}_B02_2"]
    html = da_mesa.get("/")
    # O alto soma os números da lista; o filtro mostra os mesmos trechos.
    assert "const pend = estado.peticoes.reduce((s, p) => s + p.a_revisar, 0);" in html
    assert 'getElementById("n-pend").textContent = pend + " a revisar";' in html
    assert 'case "revisar": return t.pendente;' in html
    assert '(p.a_revisar ? p.a_revisar + " a revisar" : "Nada a revisar")' in html
    assert "trechos revisados" not in html


def test_os_numeros_sao_refeitos_sem_recarregar_a_pagina(pagina: Pagina) -> None:
    """Depois de decidir, de validar sugestão e no fim de "Aplicar revisão", a página pede
    de novo a lista inteira de petições."""
    html = pagina.get("/")
    assert "/api/peticoes?rodada=" in _funcao(html, "recarregar")
    assert "await recarregar();" in _funcao(html, "salvarAgora")
    assert "await recarregar();" in _funcao(html, "validarSugestao")
    assert "await carregarTudo();" in _funcao(html, "acompanhar")
    assert "await carregarRodada();" in _funcao(html, "carregarTudo")
    assert "/api/peticoes?rodada=" in _funcao(html, "carregarRodada")


def test_percorrer_a_pagina_nao_muda_nenhum_arquivo(
    amb: Ambiente, mesa: Mesa, da_mesa: Pagina
) -> None:
    _mesa_variada(mesa)
    mesa.decidir(f"C15_{RODADA}_B01_3", "aprovo")

    def tudo() -> dict[str, bytes]:
        pastas = (amb.raiz / "saida", amb.raiz / "peticoes_para_aprovar")
        return {str(c): c.read_bytes() for p in pastas for c in p.rglob("*") if c.is_file()}

    antes = tudo()
    da_mesa.get("/")
    da_mesa.get("/api/rodadas")
    for caso in _numeros(da_mesa):
        for t in da_mesa.get(f"/api/peticao?rodada={RODADA}&id={caso}")["trechos"]:
            da_mesa.get(f"/api/parecidos?trecho={t['trecho']}")
    assert tudo() == antes
    assert mesa.banco.eventos() == []


def test_a_estrutura_da_pagina_e_a_mesma(pagina: Pagina) -> None:
    html = pagina.get("/")
    opcoes = html.split("const opcoes = [", 1)[1].split("];", 1)[0]
    assert re.findall(r'\["(\w+)", "([^"(]+)', opcoes) == [
        ("todos", "Todos"),
        ("revisar", "A revisar"),
        ("aprovados", "Aprovados"),
        ("reprovados", "Reprovados"),
        ("atualizados", "Atualizados pelo agente"),
        ("sugestoes", "Sugestões de elemento "),
        ("variantes", "Variantes a validar "),
        ("banco", "Banco inteiro"),  # brief 054
        ("duvidas", "Casos difíceis "),  # briefs 054 e 057
        ("guardrails", "Guardrails "),  # brief 059
    ]
    corpo = html.split("<body>", 1)[1].split("<script", 1)[0]
    assert re.findall(r'id="([^"]+)"', corpo) == IDS_DA_PAGINA
    cartao = html.split("function cartao(", 1)[1].split("\n}", 1)[0]
    assert re.findall(r'botao\("([^"]+)", acoes', cartao) == ["desfazer", "bt a", "bt r"]
    # O agente continua com o rótulo dele; os outros sem decisão dizem a pendência.
    situacao = html.split("function situacaoDoTrecho(", 1)[1].split("\n}", 1)[0]
    assert situacao.index("t.atualizado") < situacao.index("return [t.rotulo")


# Brief 046, parte e --------------------------------------------------------


def test_a_pagina_abre_no_filtro_a_revisar(pagina: Pagina) -> None:
    html = pagina.get("/")
    inicial = html.split("const estado = {", 1)[1].split("};", 1)[0]
    assert 'filtro: "revisar"' in inicial and 'filtro: "todos"' not in inicial
    # Trocar de rodada também abre no filtro "A revisar".
    cabecalho = html.split("function desenharCabecalho(", 1)[1].split("\n}", 1)[0]
    assert 'estado.filtro = "revisar"' in cabecalho


@pytest.mark.parametrize(
    ("decisao", "pendente", "esperadas"),
    [
        (None, True, ["aprovar", "reprovar"]),
        (None, False, ["reprovar"]),
        ("aprovo", False, ["reprovar", "desfazer"]),
        ("reprovo", False, ["aprovar", "desfazer"]),
    ],
)
def test_sem_aprovar_no_que_nao_esta_a_revisar(
    pagina: Pagina, decisao: str | None, pendente: bool, esperadas: list[str]
) -> None:
    html = pagina.get("/")
    cartao = html.split("function cartao(", 1)[1].split("\n}", 1)[0]
    assert "const acoes = acoesDoTrecho(t);" in cartao
    assert (
        rodar_js(
            html,
            ["const ACOES_DO_TRECHO = ", "function acoesDoTrecho("],
            f"acoesDoTrecho({json.dumps({'decisao': decisao, 'pendente': pendente})})",
        )
        == esperadas
    )


def test_mensagem_do_filtro_vazio(pagina: Pagina) -> None:
    html = pagina.get("/")
    trechos = ["function mensagemVazia("]
    assert rodar_js(html, trechos, 'mensagemVazia("revisar")') == "Nada a revisar nesta petição."
    assert rodar_js(html, trechos, 'mensagemVazia("aprovados")') == "Nenhum trecho neste filtro."
    peticao = html.split("function desenharPeticao(", 1)[1].split("\n}", 1)[0]
    assert "mensagemVazia(estado.filtro)" in peticao


# Brief 055: o custo provável ------------------------------------------------


def test_pagina_mostra_o_custo_provavel_junto_do_maximo(pagina: Pagina) -> None:
    mandar = _funcao(pagina.get("/"), "aoMandar")  # brief 057: só ao mandar para a API
    assert "e.provavel_dolares === null" in mandar and "Custo provável: " in mandar
    assert "e.maximo_dolares" in mandar and "e.limite_dolares" in mandar
    alcance = pagina.get("/").split("function alcanceDaRevisao(", 1)[1].split("\n}", 1)[0]
    assert "a.prontas" in alcance and "sem custo" in alcance
