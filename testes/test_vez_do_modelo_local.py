"""Teste de aceite do brief 045: o modelo local só é usado com a vez do porteiro.

A vez, o Ollama e a API são falsos, e tudo corre em pasta temporária. Nenhum teste chama o
porteiro de verdade: o `conftest.py` barra as funções dele.
"""

from __future__ import annotations

import datetime
import hashlib
import json
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from fabrica import __main__ as principal
from fabrica import erros_plantados, estado, fichas, pendencia, teste_conferentes
from fabrica.comum import config, porteiro_cliente
from fabrica.comum.arquivos import Arquivos
from fabrica.comum.config import ErroConfiguracao
from fabrica.comum.formatos import Pedido
from fabrica.comum.modelo_local import ModeloLocal
from fabrica.comum.registro import Registro
from fabrica.estado import RefPeca
from testes import apoio_config
from testes import test_estado as do_estado
from testes import test_modelo_local as do_local
from testes.test_base import Ambiente as AmbienteDaBase
from testes.test_integracao import (
    EMB,
    INICIAL,
    MAN,
    Integracao,
    checklist_que_reprova,
    peca,
    preparar_e_abrir_ensaio,
)
from testes.test_interface import rodar_js
from testes.test_modelo_local import ETIQUETA, SEM_FILA, Porteiro, pedido
from testes.test_pendencia import EMBARGOS, PENDENTE, Mesa

RAIZ = Path(__file__).resolve().parent.parent
COPIA = RAIZ / "fabrica/comum/porteiro_cliente.py"
SHA256 = "43ffa6bde534fdef449d9d5fda4e5c168c8e6bd88e2d0d7396fae2927ee485dc"
RAZOES = ["vez_nao_veio", "sem_servidor", "memoria_ilegivel", "outro_modelo_na_memoria"]
RETIRADAS = {
    "porteiro_intervalo_segundos": "60",
    "porteiro_python": '"/opt/homebrew/bin/python3"',
    "porteiro_caminho": '"/caminho/do/porteiro"',
    "porteiro_tempo_limite_segundos": "30",
}


def _codigo() -> list[Path]:
    """Todo o código da fábrica e dos scripts."""
    return [p for pasta in ("fabrica", "scripts") for p in sorted((RAIZ / pasta).rglob("*.py"))]


# 1 a 3. O arquivo pronto ------------------------------------------------------------


def test_arquivo_copiado_sem_mudar_um_byte() -> None:
    conteudo = COPIA.read_bytes()
    assert hashlib.sha256(conteudo).hexdigest() == SHA256 and len(conteudo) == 9_391
    assert conteudo.decode("utf-8").splitlines()[:2] == [
        "# Origem: ~/github/porteiro_local/cliente/porteiro_cliente.py",
        "# Versão: 0.4.0",
    ]


def test_so_o_modelo_local_usa_o_arquivo_copiado() -> None:
    usam = [p.relative_to(RAIZ) for p in _codigo() if "porteiro_cliente" in p.read_text("utf-8")]
    assert usam == [
        Path("fabrica/comum/modelo_local.py"),
        Path("fabrica/comum/porteiro_cliente.py"),
    ]


def test_vez_de_verdade_num_teste_falha(tmp_path: Path) -> None:
    arquivos = Arquivos(tmp_path)
    local = ModeloLocal(config.carregar(Arquivos(RAIZ)), arquivos, Registro(arquivos))
    with pytest.raises(RuntimeError, match="teste tentou chamar o porteiro"):
        with local.vez():
            raise AssertionError("a vez de verdade foi aberta")
    for chamada in (
        lambda: porteiro_cliente._modelos_carregados(11434),
        lambda: porteiro_cliente._tirar_da_memoria(ETIQUETA, 11434),
    ):
        with pytest.raises(RuntimeError, match="teste tentou chamar o porteiro"):
            chamada()


# 4 a 8. `ModeloLocal` --------------------------------------------------------------


def _ambiente(tmp_path: Path, porteiro: Porteiro, respostas: int = 3) -> do_local.Ambiente:
    ok = do_local.resposta_ollama(json.dumps(do_local.RESPOSTA_OK))
    raiz = do_local.preparar(tmp_path)
    return do_local.Ambiente(raiz, porteiro, do_local.Ollama([ok] * respostas))


def _outro(n: int) -> Pedido:
    return pedido().model_copy(update={"nome": f"{do_local.PECA}_v{n}_conferente_local_t1"})


def test_conferir_sem_a_vez_e_erro_de_programa(tmp_path: Path) -> None:
    amb = _ambiente(tmp_path, Porteiro())
    with pytest.raises(RuntimeError, match="sem a vez"):
        amb.local.conferir(pedido())
    with amb.local.vez():
        assert amb.local.conferir(_outro(1)).resultado == "rodou"
    with pytest.raises(RuntimeError, match="sem a vez"):  # a vez devolvida não serve mais
        amb.local.conferir(_outro(2))
    assert len(amb.ollama.pedidos) == 1


def test_como_a_vez_e_pedida(tmp_path: Path) -> None:
    amb = _ambiente(tmp_path, Porteiro())
    with amb.local.vez():
        pass
    esperado = {"modelo": ETIQUETA, "porta": 11434, "projeto": "pet_sint", "esperar_s": 900}
    assert amb.porteiro.pedidos == [esperado]
    # Com o config.toml real, a mesma espera e a etiqueta de verdade.
    real, fila = config.carregar(Arquivos(RAIZ)), Porteiro()
    with ModeloLocal(real, amb.arquivos, amb.registro, abrir_vez=fila).vez():
        pass
    assert fila.pedidos == [esperado | {"modelo": real.geral.modelo_local.etiqueta_completa}]


@pytest.mark.parametrize("razao", RAZOES)
def test_sem_vez_nada_e_enviado_e_nao_se_pede_de_novo(tmp_path: Path, razao: str) -> None:
    amb = _ambiente(tmp_path, Porteiro([razao]))
    assert amb.local.precisa_da_vez()
    with amb.local.vez() as concedida:
        assert not concedida
        for n in (1, 2):
            resultado = amb.local.conferir(_outro(n))
            assert (resultado.resultado, resultado.causa) == ("indisponivel", "porteiro")
    # A recusa vale até o fim do comando, também fora do bloco e num bloco novo.
    assert not amb.local.precisa_da_vez()
    assert amb.local.conferir(_outro(3)).causa == "porteiro"
    with amb.local.vez() as concedida:
        assert not concedida
    assert len(amb.porteiro.pedidos) == 1 and amb.ollama.pedidos == []
    [ocorrencia] = amb.registro.ocorrencias()
    assert (ocorrencia.tipo, ocorrencia.causa) == ("pausa", "porteiro")
    assert ocorrencia.detalhe == f"sem a vez para usar {ETIQUETA} ({razao})"
    # O comando seguinte pede de novo.
    amb.local.nova_consulta()
    assert amb.local.precisa_da_vez()
    with amb.local.vez() as concedida:
        assert concedida and amb.local.conferir(_outro(4)).resultado == "rodou"
    assert len(amb.porteiro.pedidos) == 2


def test_arquivo_que_segue_sem_a_fila_vale_como_recusa(tmp_path: Path) -> None:
    amb = _ambiente(tmp_path, Porteiro([SEM_FILA]))
    with amb.local.vez() as concedida:
        assert not concedida
        assert amb.porteiro.devolvidas == 1  # saiu do bloco do arquivo na hora
        assert amb.local.conferir(pedido()).causa == "porteiro"
    assert amb.porteiro.devolvidas == 1
    assert amb.ollama.pedidos == [] and not amb.local.precisa_da_vez()
    [ocorrencia] = amb.registro.ocorrencias()
    assert ocorrencia.causa == "porteiro"
    assert ocorrencia.detalhe == "porteiro sem resposta utilizável"


@pytest.mark.parametrize("erro", [ValueError("erro de teste"), KeyboardInterrupt()])
def test_erro_no_meio_do_bloco_devolve_a_vez(tmp_path: Path, erro: BaseException) -> None:
    amb = _ambiente(tmp_path, Porteiro())
    with pytest.raises(type(erro)):
        with amb.local.vez():
            assert amb.porteiro.aberta
            raise erro
    assert not amb.porteiro.aberta and amb.porteiro.devolvidas == 1
    assert amb.local.precisa_da_vez()


def test_vez_dentro_de_outra_e_erro_de_programa(tmp_path: Path) -> None:
    amb = _ambiente(tmp_path, Porteiro())
    with amb.local.vez():
        assert not amb.local.precisa_da_vez()
        with pytest.raises(RuntimeError, match="outra vez aberta"):
            with amb.local.vez():
                raise AssertionError("abriu duas vezes")
        assert amb.local.conferir(pedido()).resultado == "rodou"  # a primeira continua
    assert len(amb.porteiro.pedidos) == amb.porteiro.devolvidas == 1


def test_deve_devolver_repassa_o_do_arquivo(tmp_path: Path) -> None:
    amb = _ambiente(tmp_path, Porteiro())
    amb.porteiro.devolver_apos = [2]
    assert not amb.local.deve_devolver()
    with amb.local.vez():
        assert [amb.local.deve_devolver() for _ in range(2)] == [False, True]


@pytest.mark.parametrize(("etiqueta", "digest"), [("", "sha256:abc"), (ETIQUETA, "")])
def test_sem_etiqueta_ou_digest_nao_precisa_da_vez(
    tmp_path: Path, etiqueta: str, digest: str
) -> None:
    amb = do_local.Ambiente(
        do_local.preparar(tmp_path, etiqueta, digest), Porteiro(), do_local.Ollama()
    )
    assert not amb.local.precisa_da_vez()


# 9 a 12 e 14. O lote no `avancar` ----------------------------------------------------


@pytest.fixture
def amb(tmp_path: Path) -> do_estado.Ambiente:
    ambiente = do_estado.Ambiente(do_estado.preparar(tmp_path))
    enviar = ambiente.ollama

    def so_com_a_vez(url: str, corpo: dict[str, Any]) -> dict[str, Any]:
        assert ambiente.porteiro.aberta, "envio ao modelo local fora da vez"
        return enviar(url, corpo)

    ambiente.servicos.modelo_local._enviar = so_com_a_vez
    return ambiente


def _iniciais(amb: do_estado.Ambiente, quantas: int) -> list[RefPeca]:
    return [amb.peca(numero=n) for n in range(1, quantas + 1)]


def _recebidas(amb: do_estado.Ambiente) -> list[tuple[int, str]]:
    return [(ref.numero, r.resultado) for ref, r in amb.local.recebidas]


def test_uma_vez_para_todas_as_pecas(amb: do_estado.Ambiente) -> None:
    pecas = _iniciais(amb, 5)
    resumo = amb.avancar(*pecas)
    assert len(amb.porteiro.pedidos) == amb.porteiro.devolvidas == 1
    assert len(amb.ollama.pedidos) == 5
    assert _recebidas(amb) == [(n, "rodou") for n in range(1, 6)]
    assert all(amb.ponto(p).acao == "aprovada" for p in pecas)
    # Os mesmos passos de quando cada peça ia sozinha até o fim: 8 por peça.
    assert (resumo.passos, resumo.esperando) == (5 * 8, [])
    assert amb.ocorrencias() == []


def test_vez_pedida_de_volta_no_meio_do_lote(amb: do_estado.Ambiente) -> None:
    amb.porteiro.devolver_apos = [2]
    avisos: list[str] = []
    pecas = _iniciais(amb, 5)
    amb.servicos.modelo_local.nova_consulta()
    resumo = estado.avancar(amb.etapas, amb.servicos, pecas, avisos.append)
    assert len(amb.porteiro.pedidos) == amb.porteiro.devolvidas == 2
    assert _recebidas(amb) == [(n, "rodou") for n in range(1, 6)]  # cada uma, uma vez só
    assert len(amb.ollama.pedidos) == 5
    assert len(amb.arquivos.listar("saida/respostas", "*conferente_local*")) == 5
    assert all(amb.ponto(p).acao == "aprovada" for p in pecas)
    assert resumo.esperando == [] and resumo.passos == 5 * 8
    assert [a for a in avisos if a.startswith("modelo local:")] == [
        "modelo local: pedindo a vez ao porteiro para 5 conferência(s); "
        "a espera pode chegar a 15 minutos",
        "modelo local: vez concedida",
        "modelo local: o porteiro pediu a vez de volta; faltam 3 conferência(s); "
        "a fábrica entra de novo na fila",
        "modelo local: 2 conferência(s) feita(s); vez devolvida",
        "modelo local: pedindo a vez ao porteiro para 3 conferência(s); "
        "a espera pode chegar a 15 minutos",
        "modelo local: vez concedida",
        "modelo local: 3 conferência(s) feita(s); vez devolvida",
    ]


def test_conferencia_que_falha_nao_conta_como_feita(amb: do_estado.Ambiente) -> None:
    amb.ollama.respostas = [ConnectionError("caiu")]
    avisos: list[str] = []
    amb.servicos.modelo_local.nova_consulta()
    resumo = estado.avancar(amb.etapas, amb.servicos, _iniciais(amb, 2), avisos.append)
    assert "modelo local: 1 conferência(s) feita(s); vez devolvida" in avisos
    assert resumo.esperando == ["e01_peticao_inicial_jec_001_v1"]
    assert len(amb.porteiro.pedidos) == 1


def test_versao_nova_entra_no_lote_seguinte(amb: do_estado.Ambiente) -> None:
    amb.decisao.plano = {"e01_peticao_inicial_jec_001_v1": "refazer"}
    pecas = _iniciais(amb, 2)
    amb.avancar(*pecas)
    assert [(r.numero, r.versao) for r, _ in amb.local.recebidas] == [(1, 1), (2, 1), (1, 2)]
    assert len(amb.porteiro.pedidos) == 2
    assert all(amb.ponto(p).acao == "aprovada" for p in pecas)


def test_congelamento_que_muda_na_espera_para_o_lote(amb: do_estado.Ambiente) -> None:
    abrir = amb.porteiro.__call__

    def mudar_e_abrir(modelo: str, **opcoes: Any) -> Any:
        (amb.raiz / "instrucoes/ficha.md").write_text("Instrução mudada.\n")
        return abrir(modelo, **opcoes)

    amb.servicos.modelo_local._abrir_vez = mudar_e_abrir
    resumo = amb.avancar(*_iniciais(amb, 2))
    assert (resumo.parada, resumo.rodadas_paradas) == ("congelamento", ["e01"])
    assert amb.ollama.pedidos == [] and amb.porteiro.devolvidas == 1


def test_ctrl_c_no_lote_devolve_a_vez(amb: do_estado.Ambiente) -> None:
    amb.ollama.respostas = [KeyboardInterrupt()]  # type: ignore[list-item]
    original = amb.ollama.respostas

    def interromper(url: str, corpo: dict[str, Any]) -> dict[str, Any]:
        raise original[0]

    amb.servicos.modelo_local._enviar = interromper
    with pytest.raises(KeyboardInterrupt):
        amb.avancar(*_iniciais(amb, 2))
    assert amb.porteiro.devolvidas == 1 and not amb.porteiro.aberta
    # O pedido já estava em disco: o comando seguinte continua de onde parou.
    amb.servicos.modelo_local._enviar = do_estado.Ollama()
    amb.avancar(*_iniciais(amb, 2))
    assert all(amb.ponto(p).acao == "aprovada" for p in _iniciais(amb, 2))


@pytest.fixture
def comando(
    amb: do_estado.Ambiente, monkeypatch: pytest.MonkeyPatch
) -> Callable[..., tuple[int, list[RefPeca]]]:
    """O `avancar` do Terminal, com as etapas falsas; `do_teste`: as peças do teste dos
    conferentes."""

    def rodar(*pecas: RefPeca, do_teste: tuple[RefPeca, ...] = ()) -> tuple[int, list[RefPeca]]:
        monkeypatch.setattr(principal, "ETAPAS", amb.etapas)
        monkeypatch.setattr(fichas, "repor_falhas_de_formato", lambda s: [])
        monkeypatch.setattr(erros_plantados, "refs_do_banco", lambda s: [])
        monkeypatch.setattr(teste_conferentes, "refs_do_teste", lambda r, s: list(do_teste))
        monkeypatch.setattr(estado, "descobrir_pecas", lambda a: list(pecas))
        return principal.comando_avancar([], amb.servicos, input), list(pecas)

    return rodar


AVISO = (
    "SEM A VEZ DO MODELO LOCAL: sem a vez para usar gemma3:27b (vez_nao_veio). "
    "{n} conferência(s) local(is) não foram feitas neste comando. Rode avancar de novo."
)


def test_avancar_sem_a_vez(
    amb: do_estado.Ambiente, comando: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    baixo = amb.peca("manifestacao_ar_negativo")
    medio, alto = amb.peca("peticao_inicial_jec"), amb.peca("embargos_declaracao")
    amb.porteiro.respostas = ["vez_nao_veio"]
    assert comando(alto, baixo, medio)[0] == 0
    assert len(amb.porteiro.pedidos) == 1 and amb.ollama.pedidos == []
    assert amb.ponto(baixo).acao == "aprovada"
    assert [(r.tipo, x.causa) for r, x in amb.local.recebidas] == [(baixo.tipo, "porteiro")]
    assert {amb.ponto(p).acao for p in (medio, alto)} == {"esperar_local"}
    saida = capsys.readouterr()
    assert AVISO.format(n=3) in saida.out.splitlines()  # na hora
    assert AVISO.format(n=3) in saida.err.splitlines()  # e de novo no fim
    assert "vez concedida" not in saida.out and "vez devolvida" not in saida.out
    esperando = next(li for li in saida.out.splitlines() if li.startswith("esperando:"))
    assert alto.nome_versao in esperando and medio.nome_versao in esperando
    assert baixo.nome_versao not in esperando
    # O comando seguinte pede a vez de novo e confere.
    assert comando(alto, baixo, medio)[0] == 0
    assert len(amb.porteiro.pedidos) == 2 and len(amb.ollama.pedidos) == 2
    assert all(amb.ponto(p).acao == "aprovada" for p in (baixo, medio, alto))
    assert "SEM A VEZ" not in "".join(capsys.readouterr())


def test_segunda_vez_recusada_no_mesmo_comando(
    amb: do_estado.Ambiente, comando: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    """A vez foi pedida de volta, e a seguinte não veio: conta só o que ficou sem fazer."""
    amb.porteiro.respostas = ["concedida", "vez_nao_veio"]
    amb.porteiro.devolver_apos = [2]
    comando(*_iniciais(amb, 5))
    assert len(amb.porteiro.pedidos) == 2 and len(amb.ollama.pedidos) == 2
    assert AVISO.format(n=3) in capsys.readouterr().err.splitlines()


def _do_teste(amb: do_estado.Ambiente, quantas: int) -> tuple[RefPeca, ...]:
    return tuple(
        RefPeca("e01", "peticao_inicial_jec", n, copia=f"teste_e01_peticao_inicial_jec_{n:03d}")
        for n in range(1, quantas + 1)
    )


def test_um_lote_para_cada_parte_do_comando(amb: do_estado.Ambiente, comando: Any) -> None:
    comando(*_iniciais(amb, 3), do_teste=_do_teste(amb, 2))
    assert len(amb.porteiro.pedidos) == 2 and len(amb.ollama.pedidos) == 5
    assert [ref.copia is not None for ref, _ in amb.local.recebidas] == [False] * 3 + [True] * 2


def test_recusa_numa_parte_vale_para_a_outra(
    amb: do_estado.Ambiente, comando: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    amb.porteiro.respostas = ["vez_nao_veio"]  # uma segunda pergunta teria a vez
    comando(*_iniciais(amb, 3), do_teste=_do_teste(amb, 2))
    assert len(amb.porteiro.pedidos) == 1 and amb.ollama.pedidos == []
    saida = capsys.readouterr()
    assert AVISO.format(n=3) in saida.out.splitlines()
    assert AVISO.format(n=5) in saida.err.splitlines()  # as duas partes somadas


def test_fora_da_janela_nenhuma_vez_e_pedida(amb: do_estado.Ambiente) -> None:
    amb.relogio.andar(13 * do_estado.HORA)
    assert amb.avancar(*_iniciais(amb, 2)).esperando
    assert amb.porteiro.pedidos == []


def test_pedido_que_nao_cabe_nao_pede_a_vez(amb: do_estado.Ambiente) -> None:
    do_estado.encher_a_janela(amb, 1.05)
    amb.avancar(*_iniciais(amb, 2))
    assert amb.porteiro.pedidos == [] and amb.ollama.pedidos == []


def test_resposta_ja_gravada_nao_pede_a_vez(
    amb: do_estado.Ambiente, monkeypatch: pytest.MonkeyPatch
) -> None:
    receber = amb.local.receber

    def cair(*_: Any) -> None:
        raise RuntimeError("queda depois de gravar a resposta")

    monkeypatch.setattr(amb.local, "receber", cair)
    with pytest.raises(RuntimeError, match="queda"):
        amb.avancar(amb.peca())
    monkeypatch.setattr(amb.local, "receber", receber)
    amb.avancar(amb.peca())
    assert len(amb.porteiro.pedidos) == 1 and len(amb.ollama.pedidos) == 1
    assert amb.ponto(amb.peca()).acao == "aprovada"


def test_chegar_a_vez_nao_grava_ocorrencia(amb: do_estado.Ambiente) -> None:
    """O passo `vez` só diz que a peça chegou ao envio."""
    amb.avancar(amb.peca())
    assert amb.ocorrencias() == []
    amb.relogio.andar(datetime.timedelta(minutes=1))
    assert amb.avancar(amb.peca()).passos == 0


# 13. A mesma peça, a mesma ordem, o mesmo veredito ------------------------------------


def _ensaio(pasta: Path) -> Integracao:
    """Um ensaio com uma refação, uma reprovação do local que o Opus derruba e uma direta."""
    pasta.mkdir()
    integ = Integracao(pasta)
    preparar_e_abrir_ensaio(integ)
    integ.api.especiais[("checklist", INICIAL)] = [checklist_que_reprova("cabimento")]
    integ.local.respostas[EMB] = {"coerencia": "nao_passa"}
    return integ


def _retrato(integ: Integracao, tipo: str) -> tuple[list[str], list[dict[str, Any]]]:
    """Os pedidos da peça, na ordem em que foram feitos, e as conferências dela."""
    pedidos = [c.pedido for c in integ.servicos.registro.chamadas() if c.peca == peca(tipo)]
    caminhos = sorted(integ.arquivos.listar("saida/conferencias", f"{peca(tipo)}_v?.json"))
    lidas = [json.loads(integ.arquivos.ler_texto(c)) for c in caminhos]
    return pedidos, lidas


def test_ordem_e_vereditos_iguais_aos_de_uma_peca_por_vez(tmp_path: Path) -> None:
    """Uma peça por vez é o que o `avancar` fazia antes deste brief: cada uma até o fim."""
    em_lote, sozinhas = _ensaio(tmp_path / "lote"), _ensaio(tmp_path / "sozinhas")
    em_lote.avancar_ate_parar()
    for ref in estado.descobrir_pecas(sozinhas.arquivos):
        sozinhas.servicos.modelo_local.nova_consulta()
        estado.avancar(principal.ETAPAS, sozinhas.servicos, [ref])
    for tipo in (INICIAL, EMB, MAN):
        pedidos, conferencias = _retrato(em_lote, tipo)
        assert pedidos and conferencias
        assert (pedidos, conferencias) == _retrato(sozinhas, tipo), tipo
    assert em_lote.veredito(peca(INICIAL), 1).veredito == "refazer"
    assert em_lote.veredito(peca(INICIAL), 2).veredito == "aprovada"
    assert em_lote.veredito(peca(EMB), 1).veredito == "aprovada"
    assert em_lote.veredito(peca(MAN), 1).veredito == "aprovada"


# 15. O que o código nunca monta ------------------------------------------------------


def test_nenhum_keep_alive_e_nenhum_porteiro_cabe(tmp_path: Path) -> None:
    amb = _ambiente(tmp_path, Porteiro())
    amb.conferir(pedido())
    assert "keep_alive" not in json.dumps(amb.ollama.pedidos[0][1])
    for caminho in _codigo():
        texto = caminho.read_text("utf-8")
        assert '"cabe"' not in texto and "porteiro cabe" not in texto, caminho
        assert '"keep_alive"' not in texto or caminho == COPIA, caminho


# 17. A configuração ------------------------------------------------------------------


def test_config_real_sem_as_chaves_retiradas(tmp_path: Path) -> None:
    local = config.carregar(Arquivos(RAIZ)).geral.modelo_local
    assert local.porteiro_espera_maxima_minutos == 15
    (tmp_path / "config").mkdir()
    texto = (RAIZ / "config/config.toml").read_text("utf-8")
    (tmp_path / "config/gasto.toml").write_bytes((RAIZ / "config/gasto.toml").read_bytes())
    for chave, valor in RETIRADAS.items():
        assert not hasattr(local, chave) and not re.search(rf"(?m)^{chave} =", texto)
        assert chave not in apoio_config.PROVISORIOS
        devolvida = texto.replace("[modelo_local]\n", f"[modelo_local]\n{chave} = {valor}\n", 1)
        (tmp_path / "config/config.toml").write_text(devolvida, "utf-8")
        with pytest.raises(ErroConfiguracao, match=chave):
            config.carregar(Arquivos(tmp_path))


# 18. O rótulo do trecho adaptado -------------------------------------------------------


@pytest.fixture
def mesa(tmp_path: Path) -> Mesa:
    return Mesa(AmbienteDaBase(tmp_path))


def test_rotulo_do_trecho_adaptado(mesa: Mesa) -> None:
    mesa.peticao("B01", ("C14", "Valor um."))
    mesa.peticao("B02", ("C14", "Valor dois."), pais={1: "C14_b01_B01_1"})
    mesa.peticao("B03", ("C14", "Valor um."), pais={1: "C14_b01_B01_1"})
    mesa.peticao("B04", ("C14", "Valor três."), rodada="b02", pais={1: "C14_b01_B01_1"})
    mesa.peticao("B05", ("C14", "Valor um."), rodada="b02", pais={1: "C14_b01_B01_1"})
    mesa.decidir("C14_b01_B01_1", "aprovo")
    assert mesa.situacao("B02") == (False, "Adaptado do modelo aprovado na B01")
    assert mesa.situacao("B03") == (False, "Já validado na B01")
    assert mesa.situacao("B04", 1, "b02") == (False, "Adaptado do modelo aprovado na B01 (b01)")
    assert mesa.situacao("B05", 1, "b02") == (False, "Já validado na B01 (b01)")
    assert mesa.pendentes() == []


def test_numero_a_revisar_nao_muda(mesa: Mesa) -> None:
    mesa.peticao("B01", ("C14", "Valor um."), ("C12", "A tese."))
    mesa.peticao("B02", ("C14", "Valor dois."), ("C12", "Outra tese."), pais={1: "C14_b01_B01_1"})
    mesa.peticao("B11", ("C14", "Valor dos embargos."), tipo=EMBARGOS)
    mesa.decidir("C14_b01_B01_1", "aprovo")
    lidas = pendencia.situacoes(mesa.arquivos)
    assert mesa.pendentes() == [("b01", "B01", 2), ("b01", "B02", 2), ("b01", "B11", 1)]
    assert [pendencia.a_revisar(lidas, "b01", c) for c in ("B01", "B02", "B11")] == [1, 1, 1]
    assert mesa.situacao("B11") == PENDENTE


# 19. `preparar` guarda as validações da rodada ---------------------------------------------


def test_preparar_guarda_as_validacoes_da_rodada(tmp_path: Path) -> None:
    integ = Integracao(tmp_path)
    assert integ.executar("preparar") == 0
    pasta = integ.raiz / "saida/preparacao"
    guardado = b'{"rodada": "e02",\n  "tipos": [ ] }\n'
    (pasta / "e02_validacoes.json").write_bytes(guardado)
    (pasta / "resto.txt").write_text("sobra")
    (pasta / "outra").mkdir()
    (pasta / "outra/e02_validacoes.json").write_bytes(guardado)  # fora do lugar: sai
    (pasta / "resumo.md").write_text("velho")
    assert integ.executar("preparar", "--semente", "11") == 0
    assert (pasta / "e02_validacoes.json").read_bytes() == guardado
    assert not (pasta / "resto.txt").exists() and not (pasta / "outra").exists()
    assert (pasta / "resumo.md").read_text("utf-8") != "velho"


# 20. O quadro da cobertura -----------------------------------------------------------------


def test_quadro_da_cobertura_sem_o_comando_nas_rodadas_da_fabrica() -> None:
    html = (RAIZ / "fabrica/interface/revisao.html").read_text("utf-8")

    def frase(rodada: str) -> str:
        lida = rodar_js(
            html, ["function fraseDaCobertura"], f"fraseDaCobertura(4, {json.dumps(rodada)})"
        )
        assert isinstance(lida, str)
        return lida

    for rodada in ("e01", "r01"):
        assert frase(rodada) == "4 combinação(ões) sem exemplo."
    assert frase("b01") == (
        "4 combinação(ões) sem exemplo. Para gerar as petições que faltam: "
        "uv run python -m fabrica base --rodada b01 --cobrir-variantes"
    )
    assert "fraseDaCobertura(faltam, estado.rodada)" in html
