"""Teste de aceite do brief 043, parte g: o endereçamento fixo por tipo.

Tudo com cliente falso da API e pasta temporária; nenhum teste fala com a API.
"""

from __future__ import annotations

import dataclasses
import re
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest

from fabrica import __main__ as principal
from fabrica import (
    atualizacao,
    base,
    elementos,
    enderecamento,
    pendencia,
    propagacao,
    revisao_trechos,
)
from fabrica.comum import arquivos as modulo_arquivos
from fabrica.comum.formatos import EventoExemplo, ResultadoProgramaBase
from fabrica.conferencia import regras
from testes.test_atualizacao import (
    _aplicar_e_mandar,
    _copia,
    _decidir,
    _formulario,
    _fotografia,
    _versoes,
)
from testes.test_base import (
    ATUALIZACAO_PADRAO,
    MARCA,
    PETICOES,
    RODADA,
    Ambiente,
    _parte,
    resposta_redacao,
    texto,
)

JUIZADO = "AO JUÍZO DO [Nº] JUIZADO ESPECIAL CÍVEL DA COMARCA DE [CIDADE/UF]"
VARA = "AO JUÍZO DA [Nº] VARA CÍVEL DA COMARCA DE [CIDADE/UF]"
FORMULAS = {
    "peticao_inicial_jec": JUIZADO,
    "embargos_declaracao": VARA,
    "manifestacao_ar_negativo": JUIZADO,
}
DO_CASO = {"B01": "peticao_inicial_jec", "B03": "peticao_inicial_jec"}
DO_CASO |= {"B11": "embargos_declaracao", "B17": "manifestacao_ar_negativo"}
ANTIGO = "EXCELENTÍSSIMO SENHOR JUIZ DE DIREITO DO [JUÍZO] DA COMARCA DE [COMARCA/UF]"
TROCAR = ["base", "--trocar-enderecamento"]


@pytest.fixture
def amb(tmp_path: Path) -> Ambiente:
    return Ambiente(tmp_path)


def _peticao(caso: str, endereco: str) -> str:
    peticao = PETICOES[DO_CASO[caso]]
    assert peticao.count(FORMULAS[DO_CASO[caso]]) == 1
    return peticao.replace(FORMULAS[DO_CASO[caso]], endereco)


def _antigas(amb: Ambiente, casos: Sequence[str] = ("B01", "B03", "B11", "B17")) -> None:
    """Petições aprovadas antes do brief: a regra do endereçamento ainda não existia."""
    with pytest.MonkeyPatch.context() as m:
        m.setattr(enderecamento, "fora_da_formula", lambda *a, **k: [])
        for caso in casos:
            amb.api.redacoes.append(texto(resposta_redacao(peticao=_peticao(caso, ANTIGO))))
            amb.rodar([caso])
            assert amb.desfecho(caso).situacao == "aprovada"


def _trocar(amb: Ambiente) -> int:
    """Sem chave da API, como o responsável pode rodar."""
    sem_api = dataclasses.replace(amb.servicos, api_claude=None)
    return principal.executar(TROCAR, sem_api, lambda pergunta: "s")


def _aplicar(amb: Ambiente) -> int:
    argumentos = ["revisao", "--aplicar", "--rodada", RODADA]
    return principal.executar(argumentos, amb.servicos, lambda pergunta: "s")


def _eventos(amb: Ambiente, nome: str) -> list[EventoExemplo]:
    return [e for e in elementos.Banco(amb.arquivos).eventos() if e.evento == nome]


def _c01(amb: Ambiente, caso: str) -> str:
    banco = elementos.Banco(amb.arquivos)
    _, lista = atualizacao.blocos_atuais(amb.arquivos, RODADA, caso, banco)
    return next(b.trecho for b in lista if b.codigo == "C01")


def _oferecidos(amb: Ambiente, tipo: str) -> list[str]:
    mapa = elementos.mapa_do_tipo(elementos.ler_mapa(amb.arquivos), tipo)
    escolhidos = elementos.Banco(amb.arquivos).escolher(tipo, "M", mapa, amb.numeros)
    return [e.id for e in escolhidos.get("C01", [])]


def _tudo(amb: Ambiente) -> dict[str, bytes]:
    return {
        str(c.relative_to(amb.raiz)): c.read_bytes()
        for pasta in ("saida", "peticoes_para_aprovar")
        for c in sorted((amb.raiz / pasta).rglob("*"))
        if c.is_file() and "trava" not in c.name
    }


# 1 ------------------------------------------------------------------------


@pytest.mark.parametrize("caso", ["B01", "B11", "B17"])
def test_formula_vai_nos_pedidos(amb: Ambiente, caso: str) -> None:
    amb.rodar([caso])
    formula = FORMULAS[DO_CASO[caso]]
    redacao = _parte(amb.pedido(f"{RODADA}_{caso}_v1_base_redacao_t1"), "estrutura") or ""
    conferir = _parte(amb.pedido(f"{RODADA}_{caso}_v1_base_conferencia_t1"), "estrutura") or ""
    for estrutura in (redacao, conferir):
        assert formula in estrutura.split("\n")
        assert ({JUIZADO, VARA} - {formula}).pop() not in estrutura
    assert "- [Nº]" in redacao  # brief 049
    assert "- [CIDADE/UF]" in redacao and "- [COMARCA/UF]" in redacao
    pasta = amb.raiz / "instrucoes"
    assert "fórmula fixa do endereçamento" in (pasta / "base_redacao.md").read_text("utf-8")
    assert "fórmula fixa do endereçamento" in (pasta / "base_conferencia.md").read_text("utf-8")


def test_dados_do_enderecamento(amb: Ambiente) -> None:
    lidos = enderecamento.ler(amb.arquivos)
    assert lidos.codigo == "C01" and lidos.versao and "24/12/2026" in lidos.origem
    assert lidos.formulas == FORMULAS


# 2 ------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("caso", "endereco"),
    [
        ("B01", ANTIGO),
        ("B01", VARA),
        ("B17", VARA),
        ("B11", JUIZADO),
        ("B01", JUIZADO.replace("[Nº]", "___")),  # brief 049: a fórmula antiga
        ("B11", VARA.replace("[Nº]", "___")),
    ],
)
def test_enderecamento_diferente_reprova(amb: Ambiente, caso: str, endereco: str) -> None:
    amb.api.redacoes.append(texto(resposta_redacao(peticao=_peticao(caso, endereco))))
    amb.rodar([caso])
    programa = amb.arquivos.ler_json(
        f"saida/base/{RODADA}/{caso}_v1_programa.json", ResultadoProgramaBase
    )
    assert [(d.regra, d.extraido) for d in programa.divergencias] == [("endereçamento", endereco)]
    motivo = _parte(amb.pedido(f"{RODADA}_{caso}_v2_base_redacao_t1"), "motivo") or ""
    assert FORMULAS[DO_CASO[caso]] in motivo
    assert amb.desfecho(caso).situacao == "aprovada" and amb.desfecho(caso).versao == 2


def test_so_espacos_repetidos_nao_contam(amb: Ambiente) -> None:
    com_espacos = JUIZADO.replace("DO [Nº] ", "DO  [Nº]\n")
    amb.api.redacoes.append(texto(resposta_redacao(peticao=_peticao("B01", com_espacos))))
    amb.rodar(["B01"])
    assert amb.desfecho("B01").versao == 1


# 3 ------------------------------------------------------------------------


def test_agente_que_muda_o_enderecamento_recebe_segundo_pedido(amb: Ambiente) -> None:
    amb.rodar(["B01", "B03"])
    trocado = {"decisao": "atualiza", "trecho_novo": ANTIGO, "justificativa": "x"}
    amb.api.atualizacoes += [texto(trocado), texto(ATUALIZACAO_PADRAO)]
    _decidir(amb, "B01", {1: ("reprovo", "Falta o juízo.", "")})
    assert _aplicar_e_mandar(amb) == 0
    pedidos = [amb.pedido(Path(c).stem) for c in amb.pedidos("*_atualizar_trecho_t1.json")]
    assert len(pedidos) == 2
    motivo = next(m for p in pedidos if (m := _parte(p, "motivo")))
    assert JUIZADO in motivo and ANTIGO in motivo
    assert not (_versoes(amb) / "B03_r2.md").exists()


def test_versao_correta_fora_da_formula_entra_com_aviso(amb: Ambiente) -> None:
    amb.rodar(["B01"])
    _decidir(amb, "B01", {1: ("reprovo", "", VARA)})
    assert _aplicar(amb) == 0
    origem = atualizacao.ler_origem(amb.arquivos, RODADA, "B01", 2)
    assert origem.texto_novo == VARA
    assert any("endereçamento" in a and JUIZADO in a for a in origem.avisos)


# 4 ------------------------------------------------------------------------


def test_comando_troca_so_o_enderecamento(
    amb: Ambiente, capsys: pytest.CaptureFixture[str]
) -> None:
    _antigas(amb)
    amb.rodar(["B02"])  # já na fórmula
    aprovadas = {c.name: c.read_bytes() for c in (amb.pasta() / "aprovadas").iterdir()}
    enviados = len(amb.api.enviados)
    capsys.readouterr()
    assert _trocar(amb) == 0
    assert "4 petição(ões)" in capsys.readouterr().out
    assert len(amb.api.enviados) == enviados
    assert {c.name: c.read_bytes() for c in (amb.pasta() / "aprovadas").iterdir()} == aprovadas
    for caso, tipo in DO_CASO.items():
        antes = (amb.pasta() / "aprovadas" / f"{caso}.md").read_text("utf-8")
        depois = (_versoes(amb) / f"{caso}_r2.md").read_text("utf-8")
        assert depois == antes.replace(ANTIGO, FORMULAS[tipo]) and depois.startswith(MARCA)
        [vitrine] = (amb.raiz / "peticoes_para_aprovar" / RODADA).glob(f"{caso}_*_*_*.md")
        assert vitrine.read_text("utf-8") == depois
        origem = atualizacao.ler_origem(amb.arquivos, RODADA, caso, 2)
        assert (origem.origem, origem.texto_antigo) == ("enderecamento", ANTIGO)
    assert not (_versoes(amb) / "B02_r2.md").exists()
    # O trecho com a fórmula que já está no banco é usado de novo; o novo é do responsável.
    assert _c01(amb, "B01") == _c01(amb, "B03") == f"C01_{RODADA}_B02_1"
    banco = elementos.Banco(amb.arquivos)
    for caso in ("B11", "B17"):
        novo = banco.exemplo(_c01(amb, caso))
        assert novo is not None and (novo.id, novo.origem) == (f"C01_{RODADA}r2_{caso}_1", "pessoa")
        assert novo.texto == FORMULAS[DO_CASO[caso]]


# 5 ------------------------------------------------------------------------


def test_decisoes_marcadas_continuam(amb: Ambiente, capsys: pytest.CaptureFixture[str]) -> None:
    _antigas(amb, ["B01", "B03", "B11"])
    # Já aplicadas na B01; escritas e ainda não aplicadas na B03 e na B11.
    _decidir(amb, "B01", {1: ("aprovo", "", ""), 2: ("aprovo", "", "")})
    assert _aplicar(amb) == 0
    _decidir(
        amb,
        "B03",
        {
            1: ("reprovo", "É juizado, e não vara.", ""),
            2: ("aprovo", "", ""),
            4: ("reprovo", "Falta a data.", "Texto certo dos fatos."),
        },
    )
    _decidir(amb, "B11", {1: ("aprovo", "", ""), 3: ("reprovo", "Vago.", "")})
    escritos = _formulario(amb, "B03")

    def lidas(caso: str) -> list[tuple[str | None, str, str]]:
        blocos, erros = revisao_trechos.ler_formulario(_formulario(amb, caso), f"{caso}.md")
        assert erros == []
        return [(d.decisao, d.motivo, d.versao) for d in blocos]

    antes = {caso: lidas(caso) for caso in ("B01", "B03", "B11")}
    capsys.readouterr()
    assert _trocar(amb) == 0
    saida = capsys.readouterr().out
    assert lidas("B01") == antes["B01"] and lidas("B11") == antes["B11"]
    assert lidas("B03")[0] == (None, "É juizado, e não vara.", "")
    assert lidas("B03")[1:] == antes["B03"][1:]
    assert "B03" in saida and "reprov" in saida and "B11, trecho" not in saida
    historico = amb.raiz / "peticoes_para_aprovar" / RODADA / ".historico"
    assert escritos in [c.read_text("utf-8") for c in historico.glob("B03_revisao_*.md")]
    # A aprovação já aplicada vale para o trecho novo: nada fica por aplicar na B01.
    novas = revisao_trechos.novidades_da_rodada(RODADA, amb.arquivos).decisoes
    assert {caso for caso, _ in novas} == {"B03", "B11"}
    assert elementos.Banco(amb.arquivos).historico(_c01(amb, "B01")).aprovado
    assert "atualizado pelo agente" not in _formulario(amb, "B01")


# 6 ------------------------------------------------------------------------


def test_exemplos_fora_da_formula_saem_do_banco(amb: Ambiente) -> None:
    _antigas(amb)
    _decidir(amb, "B01", {1: ("aprovo", "", "")})
    assert _aplicar(amb) == 0
    amb.rodar(["B02"])
    inicial = "peticao_inicial_jec"
    antigos = [f"C01_{RODADA}_{c}_1" for c in DO_CASO]
    assert antigos[0] in _oferecidos(amb, inicial)
    eventos = (amb.raiz / elementos.EVENTOS).read_text("utf-8")
    assert _trocar(amb) == 0
    assert (amb.raiz / elementos.EVENTOS).read_text("utf-8").startswith(eventos)
    assert sorted(e.exemplo for e in _eventos(amb, "fora_da_formula")) == sorted(antigos)
    assert elementos.Banco(amb.arquivos).historico(antigos[0]).retirado
    for tipo in FORMULAS:
        oferecidos = _oferecidos(amb, tipo)
        assert oferecidos and not set(oferecidos) & set(antigos)
    assert _oferecidos(amb, inicial) == [f"C01_{RODADA}_B02_1"]


def test_versao_correta_pendente_fora_da_formula_nao_vira_modelo(amb: Ambiente) -> None:
    """A versão correta que o comando trocou não é mais levada às outras petições."""
    amb.rodar(["B01", "B03"])
    _decidir(amb, "B01", {1: ("reprovo", "É outro juízo.", VARA)})
    with pytest.MonkeyPatch.context() as m:
        m.setattr(propagacao, "propagar", lambda *a, **k: 1 / 0)
        with pytest.raises(ZeroDivisionError):
            revisao_trechos.aplicar(RODADA, amb.servicos)
    assert [c.caso for c in propagacao.causas(amb.servicos) if c.versao] == ["B01"]
    assert _trocar(amb) == 0
    assert [c for c in propagacao.causas(amb.servicos) if c.versao] == []
    assert JUIZADO in atualizacao.versao_atual(amb.arquivos, RODADA, "B01").marcada


# 7 ------------------------------------------------------------------------


def test_comando_repetido_nao_grava_nada(amb: Ambiente, capsys: pytest.CaptureFixture[str]) -> None:
    _antigas(amb)
    base.reprovar(RODADA, "B17", "A tese está errada.", amb.servicos)
    assert _trocar(amb) == 0
    assert not (_versoes(amb) / "B17_r2.md").exists()
    assert (_versoes(amb) / "B11_r2.md").exists()
    antes = _tudo(amb)
    capsys.readouterr()
    assert _trocar(amb) == 0
    assert "nada a trocar" in capsys.readouterr().out
    assert _tudo(amb) == antes


def test_uso_do_comando(amb: Ambiente) -> None:
    assert principal.executar([*TROCAR, "--rodada", RODADA], amb.servicos) == 2


# 8 ------------------------------------------------------------------------


def test_comando_interrompido_termina_depois(amb: Ambiente, tmp_path: Path) -> None:
    _antigas(amb, ["B01", "B03"])
    _decidir(amb, "B01", {1: ("aprovo", "", ""), 2: ("aprovo", "", "")})
    assert _aplicar(amb) == 0
    _decidir(amb, "B03", {1: ("reprovo", "Errado.", ""), 2: ("aprovo", "", "")})

    def rodar(em: Ambiente, parar_em: int | None) -> int:
        """Conta as gravações; na de número `parar_em`, interrompe antes dela."""
        contadas = 0
        with pytest.MonkeyPatch.context() as m:
            for onde, nome in (
                (modulo_arquivos.Arquivos, "_gravar"),
                (modulo_arquivos.Arquivos, "acrescentar_linha"),
                (revisao_trechos, "_gravar"),
            ):
                original = getattr(onde, nome)

                def contar(*a: Any, _original: Any = original, **k: Any) -> Any:
                    nonlocal contadas
                    contadas += 1
                    if contadas == parar_em:
                        raise KeyboardInterrupt
                    return _original(*a, **k)

                m.setattr(onde, nome, contar)
            enderecamento.trocar(em.servicos)
        return contadas

    inteira = _copia(amb, tmp_path / "inteira")
    total = rodar(inteira, None)
    assert total > 10
    esperada = _fotografia(inteira)
    for n in range(1, total + 1):
        outra = _copia(amb, tmp_path / f"queda{n}")
        with pytest.raises(KeyboardInterrupt):
            rodar(outra, n)
        enderecamento.trocar(outra.servicos)
        assert _fotografia(outra) == esperada, f"queda na gravação {n} de {total}"
        assert re.search(r"aprovo", _formulario(outra, "B01"))
        assert enderecamento.trocar(outra.servicos).peticoes == []


# Brief 049: a lacuna `___` do número do juízo passa a ser o campo `[Nº]` ----------


def test_nenhuma_formula_do_enderecamento_com_lacuna() -> None:
    raiz = Path(__file__).resolve().parent.parent
    for pasta in ("fabrica", "dados", "instrucoes"):
        for caminho in (raiz / pasta).rglob("*"):
            if caminho.suffix in (".py", ".json", ".md", ".html", ".toml"):
                lido = caminho.read_text("utf-8")
                assert not re.search(r"JU[ÍI]ZO D[OA] _+|lacunas? `?_+", lido), caminho
    assert set(regras.FORMULAS_DO_RITO.values()) == {JUIZADO, VARA}


def test_formula_antiga_ganha_o_campo_e_nada_volta_a_revisar(
    amb: Ambiente, capsys: pytest.CaptureFixture[str]
) -> None:
    antigas = {c: FORMULAS[t].replace("[Nº]", "___") for c, t in DO_CASO.items()}
    with pytest.MonkeyPatch.context() as m:
        m.setattr(enderecamento, "fora_da_formula", lambda *a, **k: [])
        for caso, antiga in antigas.items():
            amb.api.redacoes.append(texto(resposta_redacao(peticao=_peticao(caso, antiga))))
            amb.rodar([caso])
    # A B01 inteira e o endereçamento da B11, aprovados e aplicados.
    _decidir(amb, "B01", {n: ("aprovo", "", "") for n in range(1, 10)})
    _decidir(amb, "B11", {1: ("aprovo", "", "")})
    assert _aplicar(amb) == 0

    def a_revisar() -> set[tuple[str, int]]:
        lidas = pendencia.situacoes(amb.arquivos)
        return {(caso, n) for (_, caso, n), s in lidas.items() if s.pendente}

    antes = a_revisar()
    assert not any(caso == "B01" for caso, _ in antes) and ("B11", 1) not in antes
    enviados = len(amb.api.enviados)
    assert _trocar(amb) == 0
    assert len(amb.api.enviados) == enviados
    for caso, antiga in antigas.items():
        atual = atualizacao.versao_atual(amb.arquivos, RODADA, caso).marcada
        assert FORMULAS[DO_CASO[caso]] in atual and "___" not in atual
        aprovada = (amb.pasta() / "aprovadas" / f"{caso}.md").read_text("utf-8")
        assert antiga in aprovada  # a que foi aprovada não muda
    for caso in ("B01", "B11"):
        assert elementos.Banco(amb.arquivos).historico(_c01(amb, caso)).aprovado, caso
    assert a_revisar() <= antes
    depois = _tudo(amb)
    capsys.readouterr()
    assert _trocar(amb) == 0
    assert "nada a trocar" in capsys.readouterr().out
    assert _tudo(amb) == depois
