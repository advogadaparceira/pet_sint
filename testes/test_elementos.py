"""Teste de aceite do brief 033: catálogo de elementos e banco de exemplos.

Tudo com cliente falso da API e pasta temporária; nenhum teste fala com a API.
"""

from __future__ import annotations

import dataclasses
import datetime
import json
import re
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from fabrica import __main__ as principal
from fabrica import base, elementos, estruturas
from fabrica.comum.arquivos import Arquivos, ErroArquivo
from fabrica.comum.formatos import (
    Acrescimo,
    CatalogoElementos,
    CatalogoTipos,
    EventoExemplo,
    ExemploElemento,
    Familia,
    Perfil,
)
from fabrica.conferencia import citacoes
from testes.test_base import (
    MARCA,
    PETICAO_EMBARGOS,
    PETICAO_OK,
    RODADA,
    Ambiente,
    _parte,
    com_variante,
    conferencia,
    resposta_redacao,
    sem_marcas,
    texto,
)

RAIZ = Path(__file__).resolve().parent.parent
REFERENCIA = RAIZ / "docs/referencias/elementos_peticoes_catalogo_v7_2026-12-01.md"
CODIGO = re.compile(r"\b[CDEGHIJK]\d{2}\b")
TIPOS = ("peticao_inicial_jec", "embargos_declaracao", "manifestacao_ar_negativo")
C11_B01 = f"C11_{RODADA}_B01_4"  # a quarta parte de PETICAO_OK é a dos fatos

DATA = datetime.date(2026, 12, 24)


@pytest.fixture
def amb(tmp_path: Path) -> Ambiente:
    return Ambiente(tmp_path)


def _catalogo() -> CatalogoElementos:
    return elementos.ler_catalogo(REFERENCIA.read_text("utf-8"))


def _com_a_correcao(catalogo: CatalogoElementos) -> CatalogoElementos:
    """Brief 047: a única diferença aceita entre o documento de referência e o catálogo é a
    da I08, que tratava como válida a Súmula 212 do STJ, cancelada."""
    i08 = next(e for e in catalogo.elementos if e.codigo == "I08")
    antigo = "que continua barrada pelo CTN, art. 170-A, e pela Súmula 212 do STJ"
    assert "Súmula 212 do STJ; " in i08.fundamento and f"por liminar, {antigo}" in i08.erros_comuns
    certa = i08.model_copy(
        update={
            "fundamento": i08.fundamento.replace("Súmula 212 do STJ; ", ""),
            "erros_comuns": i08.erros_comuns.replace(
                f"por liminar, {antigo}",
                "por liminar sem enfrentar o CTN, art. 170-A, que veda a compensação de tributo "
                "discutido em juízo antes do trânsito em julgado",
            ),
        }
    )
    elementos_ = [certa if e.codigo == "I08" else e for e in catalogo.elementos]
    return catalogo.model_copy(update={"elementos": elementos_})


def _mapa(tipo: str) -> Any:
    return elementos.mapa_do_tipo(elementos.ler_mapa(Arquivos(RAIZ)), tipo)


def _eventos(amb: Ambiente) -> list[EventoExemplo]:
    return amb.arquivos.ler_linhas("saida/banco_exemplos/eventos.jsonl", EventoExemplo)


def _exemplos(amb: Ambiente) -> dict[str, ExemploElemento]:
    return {e.id: e for e in elementos.Banco(amb.arquivos).exemplos()}


def _trocar_parte(peticao: str, codigo: str, marcador: str, novo_texto: str | None = None) -> str:
    """Troca o marcador da parte do código e, se pedido, o texto dela."""
    linhas = peticao.split("\n")
    i = linhas.index(f"<!-- elemento: {codigo} -->")
    linhas[i] = marcador
    if novo_texto is not None:
        linhas[i + 1] = novo_texto
    return "\n".join(linhas)


def _com_base(peticao: str, codigo: str, exemplo: str, novo_texto: str | None = None) -> str:
    return _trocar_parte(
        peticao, codigo, f"<!-- elemento: {codigo} | base: {exemplo} -->", novo_texto
    )


# 1 e 2 ------------------------------------------------------------------------


def test_importacao_do_catalogo() -> None:
    catalogo = _catalogo()
    assert catalogo.versao == "7"
    assert len(catalogo.elementos) == 213
    familias: dict[str, int] = {}
    pesos: dict[str, int] = {}
    for e in catalogo.elementos:
        familias[e.familia] = familias.get(e.familia, 0) + 1
        pesos[e.peso] = pesos.get(e.peso, 0) + 1
        assert e.familia == e.codigo[0]
    assert familias == {"C": 36, "D": 25, "E": 22, "G": 27, "H": 22, "I": 22, "J": 30, "K": 29}
    assert pesos == {"ALTO": 128, "MEDIO": 72, "BAIXO": 13}
    c01 = next(e for e in catalogo.elementos if e.codigo == "C01")
    assert (c01.nome, c01.nivel, c01.presenca, c01.peso) == (
        "Endereçamento",
        1,
        "Obrigatório",
        "ALTO",
    )
    assert c01.funcao == "Indicar o juízo ou tribunal destinatário"
    assert c01.ordem_tipica == "Primeira linha" and c01.fontes == "GDPK"
    gravado = CatalogoElementos.model_validate_json(
        (RAIZ / "dados/elementos/catalogo_v7.json").read_text("utf-8")
    )
    assert gravado == _com_a_correcao(catalogo)


def test_importacao_recusa_catalogo_incompleto(tmp_path: Path) -> None:
    original = REFERENCIA.read_text("utf-8")
    sem_ficha = re.sub(r"\*\*C02\. .*?(?=\*\*C03\. )", "", original, count=1, flags=re.S)
    sem_campo = original.replace("- Ordem típica: Primeira linha\n", "", 1)
    assert sem_ficha != original and sem_campo != original
    for numero, texto_ in enumerate((sem_ficha, sem_campo)):
        origem = tmp_path / f"catalogo_{numero}.md"
        origem.write_text(texto_, "utf-8")
        destino = tmp_path / f"saida_{numero}" / "catalogo_v7.json"
        with pytest.raises(elementos.ErroCatalogo):
            elementos.importar(origem, destino, DATA, "Responsável")
        assert not destino.exists()
    destino = tmp_path / "ok" / "catalogo_v7.json"
    elementos.importar(REFERENCIA, destino, DATA, "Responsável")
    importado = CatalogoElementos.model_validate_json(destino.read_text("utf-8"))
    assert importado.elementos == _catalogo().elementos
    assert (importado.data, importado.dono) == (DATA, "Responsável")


def test_comando_elementos_importa(amb: Ambiente) -> None:
    caminho = amb.raiz / "dados/elementos/catalogo_v7.json"
    # O catálogo já aprovado não tem data nem dono, e continua sendo lido (brief 043, G8).
    gravado = CatalogoElementos.model_validate_json(caminho.read_text("utf-8"))
    assert (gravado.data, gravado.dono) == (None, None)
    caminho.unlink()
    importar = ["elementos", "--importar", str(REFERENCIA)]
    for faltando in (
        [],
        ["--data", "2026-12-24"],
        ["--dono", "Responsável"],
        ["--data", "24/12/2026", "--dono", "Responsável"],
        ["--data", "2026-12-24", "--dono", " "],
    ):
        assert principal.executar([*importar, *faltando], amb.servicos) == 2
        assert not caminho.exists()
    completo = [*importar, "--data", "2026-12-24", "--dono", "Responsável"]
    assert principal.executar(completo, amb.servicos) == 0
    importado = CatalogoElementos.model_validate_json(caminho.read_text("utf-8"))
    assert _com_a_correcao(importado) == gravado.model_copy(
        update={"data": DATA, "dono": "Responsável"}
    )
    assert principal.executar(["elementos"], amb.servicos) == 2


# 3 e 4 ------------------------------------------------------------------------


def test_conferir_marcado() -> None:
    marcados = sorted(e.codigo for e in _catalogo().elementos if e.conferir)
    assert marcados == ["E03", "I08", "I19", "K08"]


def _blocos_da_estrutura(tipo: str) -> list[str]:
    arquivos = Arquivos(RAIZ)
    catalogo = arquivos.ler_json("dados/catalogo/tipos.json", CatalogoTipos)
    t = next(t for t in catalogo.tipos if t.nome_curto == tipo)
    familia = arquivos.ler_json(f"dados/estruturas/familias/{t.familia}.json", Familia)
    perfil = arquivos.ler_json(f"dados/estruturas/perfis/{t.perfil}.json", Perfil)
    rel = f"dados/estruturas/acrescimos/{tipo}.json"
    acrescimo = arquivos.ler_json(rel, Acrescimo) if arquivos.existe(rel) else None
    return [b.nome for b in estruturas.montar(tipo, familia, perfil, acrescimo).blocos]


def test_mapa_valido() -> None:
    mapa = elementos.ler_mapa(Arquivos(RAIZ))
    assert mapa.versao_catalogo == "7"
    assert [t.tipo for t in mapa.tipos] == list(TIPOS)
    catalogo = {e.codigo: e for e in _catalogo().elementos}
    for tipo in mapa.tipos:
        uniao = elementos.codigos_dos_blocos(tipo)
        todos = uniao + tipo.obrigatorios + tipo.peca_inteira
        assert all(c in catalogo for c in todos), tipo.tipo
        assert not any(catalogo[c].conferir for c in todos), tipo.tipo
        assert set(tipo.obrigatorios) <= set(uniao), tipo.tipo
        assert not set(tipo.peca_inteira) & set(uniao), tipo.tipo
        assert set(tipo.blocos) <= set(_blocos_da_estrutura(tipo.tipo)), tipo.tipo


# 5 ----------------------------------------------------------------------------


@pytest.mark.parametrize("tipo", TIPOS)
def test_fichas_em_markdown_do_tipo(tipo: str) -> None:
    mapa = _mapa(tipo)
    texto_ = elementos.fichas_em_markdown(mapa, _catalogo(), {}, citacoes.normas(Arquivos(RAIZ)))
    assert texto_.startswith("## Elementos do catálogo (versão 7)")
    esperados = set(elementos.codigos_dos_blocos(mapa)) | set(mapa.peca_inteira)
    assert set(CODIGO.findall(texto_)) == esperados
    for codigo in esperados:
        assert f"### {codigo} — " in texto_
    if mapa.peca_inteira:
        assert "## Elementos que valem para a peça inteira" in texto_


# 6 a 9 ------------------------------------------------------------------------


MARCADA = (
    "## Dos Fatos\n\n<!-- elemento: C11 -->\nPrimeira linha.\nSegunda linha.\n\n"
    "<!-- elemento: C12 | base: C12_b01_B01_5 -->\n\nFundamento.\n\n"
    "## Encerramento\n\n<!-- elemento: sem_codigo -->\nFim.\n"
)


def test_marcadores_lidos() -> None:
    partes = elementos.ler_marcadores(MARCADA)
    assert [(p.codigo, p.base, p.bloco_titulo, p.texto) for p in partes] == [
        ("C11", None, "Dos Fatos", "Primeira linha.\nSegunda linha."),
        ("C12", "C12_b01_B01_5", "Dos Fatos", "Fundamento."),
        ("sem_codigo", None, "Encerramento", "Fim."),
    ]
    assert elementos.sem_marcadores(MARCADA) == (
        "## Dos Fatos\n\nPrimeira linha.\nSegunda linha.\n\n\nFundamento.\n\n"
        "## Encerramento\n\nFim.\n"
    )


def _divergencias(peticao: str, tipo: str, oferecidos: dict[str, str] | None = None) -> list[str]:
    return elementos.conferir_marcadores(
        elementos.ler_marcadores(peticao), _mapa(tipo), oferecidos or {}, _catalogo()
    )


def test_marcacao_valida_nao_reprova() -> None:
    assert _divergencias(PETICAO_OK, "peticao_inicial_jec") == []
    com_base = _com_base(PETICAO_OK, "C11", C11_B01)
    assert _divergencias(com_base, "peticao_inicial_jec", {C11_B01: "C11"}) == []


def test_marcacao_invalida_reprova() -> None:
    inicial = "peticao_inicial_jec"
    casos = [
        (
            _trocar_parte(PETICAO_OK, "C12", "<!-- elemento: C12 -->\n<!-- elemento: Z99 -->"),
            inicial,
            {},
            "Z99 fora do catálogo",
        ),
        (
            _trocar_parte(PETICAO_OK, "C12", "<!-- elemento: C12 -->\n<!-- elemento: H12 -->"),
            inicial,
            {},
            "H12 fora dos blocos",
        ),
        (_com_base(PETICAO_OK, "C11", C11_B01), inicial, {}, f"{C11_B01} não foi oferecida"),
        (
            _com_base(PETICAO_OK, "C11", "C12_b01_B01_5"),
            inicial,
            {"C12_b01_B01_5": "C12"},
            "é do código C12",
        ),
        ("Texto solto.\n\n" + PETICAO_OK, inicial, {}, "texto sem marcador"),
    ]
    for peticao, tipo, oferecidos, frase in casos:
        achadas = _divergencias(peticao, tipo, oferecidos)
        assert len(achadas) == 1 and frase in achadas[0], (frase, achadas)
    # sem_codigo: a inicial tem blocos que o aceitam (o bloco não é conferido); os
    # embargos não têm nenhum.
    sem_codigo = _trocar_parte(
        PETICAO_OK, "C12", "<!-- elemento: C12 -->\n<!-- elemento: sem_codigo -->"
    )
    assert _divergencias(sem_codigo, inicial) == []
    embargos = _trocar_parte(
        PETICAO_EMBARGOS, "H12", "<!-- elemento: H12 -->\n<!-- elemento: sem_codigo -->"
    )
    achadas = _divergencias(embargos, "embargos_declaracao")
    assert len(achadas) == 1 and "sem_codigo" in achadas[0]


def test_obrigatorio_ausente_reprova() -> None:
    sem_c14 = _trocar_parte(PETICAO_OK, "C14", "<!-- elemento: C13 -->")
    achadas = _divergencias(sem_c14, "peticao_inicial_jec")
    assert len(achadas) == 1 and "C14" in achadas[0] and "obrigatório" in achadas[0]


def test_regras_do_032_rodam_sem_marcadores(amb: Ambiente) -> None:
    com_base = PETICAO_OK.replace(
        "<!-- elemento: C11 -->", "<!-- elemento: C11 | base: C11_b01_B01_4 -->"
    )
    assert base.campos_fora(sem_marcas(com_base)) == []
    amb.api.redacoes.append(texto(resposta_redacao(PETICAO_OK)))
    amb.rodar(["B01"])
    programa = json.loads((amb.pasta() / "B01_v1_programa.json").read_text("utf-8"))
    assert programa == {"divergencias": [], "perguntas": []}


# 10 a 16 ----------------------------------------------------------------------


def test_aprovada_grava_limpa_e_marcada(amb: Ambiente) -> None:
    amb.rodar(["B01"])
    pasta = amb.pasta() / "aprovadas"
    limpa = (pasta / "B01.md").read_text("utf-8")
    assert limpa == f"{MARCA}\n\n{sem_marcas(PETICAO_OK)}" and "<!--" not in limpa
    marcada = (pasta / "B01_marcada.md").read_text("utf-8")
    assert marcada == f"{MARCA}\n\n{com_variante(PETICAO_OK, 'C04-gerais')}"  # brief 038
    ficha = json.loads((pasta / "B01_ficha_escolha.json").read_text("utf-8"))
    assert ficha["versao_catalogo"] == "7" and ficha["elementos"][0] == "C01"


def test_banco_cria_exemplo_por_parte(amb: Ambiente) -> None:
    amb.rodar(["B01"])
    exemplos = _exemplos(amb)
    partes = elementos.ler_marcadores(PETICAO_OK)
    assert sorted(exemplos) == sorted(
        f"{p.codigo}_{RODADA}_B01_{n}" for n, p in enumerate(partes, start=1)
    )
    fatos = exemplos[C11_B01]
    caso = base.ler_casos(amb.arquivos)[0]
    assert (fatos.codigo, fatos.tipo, fatos.materia, fatos.tese, fatos.polo) == (
        "C11",
        caso.tipo,
        caso.materia,
        caso.tese,
        caso.polo,
    )
    assert fatos.bloco_titulo == "Dos Fatos" and fatos.texto == partes[3].texto
    assert (fatos.rodada, fatos.caso, fatos.versao_aprovada, fatos.pai) == (RODADA, "B01", 1, None)
    assert fatos.versao_catalogo == "7"
    assert (amb.raiz / f"saida/banco_exemplos/exemplos/C11/{C11_B01}.json").is_file()
    criados = [e.exemplo for e in _eventos(amb) if e.evento == "criado"]
    assert sorted(criados) == sorted(exemplos)


def test_usado_sem_mudanca_nao_cria_exemplo(amb: Ambiente) -> None:
    amb.rodar(["B01"])
    amb.api.redacoes.append(texto(resposta_redacao(_com_base(PETICAO_OK, "C11", C11_B01))))
    amb.rodar(["B02"])
    exemplos = _exemplos(amb)
    assert f"C11_{RODADA}_B02_4" not in exemplos
    usados = [e for e in _eventos(amb) if e.evento == "usado"]
    assert [(e.exemplo, e.caso) for e in usados] == [(C11_B01, "B02")]


def test_adaptado_cria_filho_com_pai(amb: Ambiente) -> None:
    amb.rodar(["B01"])
    adaptada = _com_base(PETICAO_OK, "C11", C11_B01, "Fatos adaptados ao caso de [DATA DA COMPRA].")
    amb.api.redacoes.append(texto(resposta_redacao(adaptada)))
    amb.rodar(["B02"])
    filho = _exemplos(amb)[f"C11_{RODADA}_B02_4"]
    assert filho.pai == C11_B01 and filho.texto.startswith("Fatos adaptados")
    adaptados = [e for e in _eventos(amb) if e.evento == "adaptado"]
    assert [(e.exemplo, e.novo_exemplo) for e in adaptados] == [(C11_B01, filho.id)]


def test_recusa_e_nao_usado_viram_recusado(amb: Ambiente) -> None:
    amb.rodar(["B01"])
    recusas = [
        {"exemplo": f"C12_{RODADA}_B01_5", "motivo": "fundamento genérico"},
        {"exemplo": "C99_b01_B01_1", "motivo": "não existe"},
    ]
    amb.api.redacoes.append(texto(resposta_redacao(PETICAO_OK, recusas)))
    amb.rodar(["B02"])
    recusados = {e.exemplo: e.motivo for e in _eventos(amb) if e.evento == "recusado"}
    assert recusados[f"C12_{RODADA}_B01_5"] == "fundamento genérico"
    assert recusados[C11_B01] == "não usado, sem motivo"
    assert "C99_b01_B01_1" not in recusados
    relatorio = (amb.pasta() / "relatorio_2.md").read_text("utf-8")
    assert "C99_b01_B01_1" in relatorio


def test_erro_apontado_na_reprovacao(amb: Ambiente) -> None:
    amb.rodar(["B01"])
    amb.api.redacoes.append(texto(resposta_redacao(_com_base(PETICAO_OK, "C11", C11_B01))))
    amb.api.conferencias.append(conferencia(reprovar={"fundamento": "inscrição  de R$ 1.380,00"}))
    amb.rodar(["B02"])
    erros = [e for e in _eventos(amb) if e.evento == "erro_apontado"]
    assert [(e.exemplo, e.item, e.caso, e.versao) for e in erros] == [
        (C11_B01, "fundamento", "B02", 1)
    ]
    assert "inscrição de R$ 1.380,00" in erros[0].motivo


def test_reprovada_e_descartada_nao_entram_no_banco(amb: Ambiente) -> None:
    primeira = PETICAO_OK.replace(
        "Pede a declaração", "Texto da primeira versão. Pede a declaração"
    )
    amb.api.redacoes.append(texto(resposta_redacao(primeira)))
    amb.api.conferencias.append(conferencia(reprovar={"pedidos": "falta pedido"}))
    amb.rodar(["B01"])
    textos = [e.texto for e in _exemplos(amb).values()]
    assert textos and not any("primeira versão" in t for t in textos)
    assert all(e.versao_aprovada == 2 for e in _exemplos(amb).values())
    antes = len(_exemplos(amb))
    amb.api.conferencias += [
        conferencia(reprovar={"pedidos": "falta pedido"}),
        conferencia(reprovar={"pedidos": "ainda falta"}),
    ]
    amb.rodar(["B02"])
    assert amb.desfecho("B02").situacao == "descartada"
    assert len(_exemplos(amb)) == antes
    assert not [e for e in _eventos(amb) if e.caso == "B02"]


# 17 a 20 ----------------------------------------------------------------------


def _exemplo(
    id_: str,
    materia: str = "M",
    tipo: str = "peticao_inicial_jec",
    origem: str | None = "ia_forte",
) -> ExemploElemento:
    codigo, rodada, caso, _ = id_.rsplit("_", 3)
    return ExemploElemento(
        id=id_,
        codigo=codigo,
        tipo=tipo,  # type: ignore[arg-type]
        materia=materia,
        tese="T",
        polo="autor",
        bloco_titulo="Dos Fatos",
        texto=f"texto de {id_}",
        rodada=rodada,
        caso=caso,
        versao_aprovada=1,
        pai=None,
        versao_catalogo="7",
        criado_em=datetime.datetime(2026, 12, 2, tzinfo=datetime.UTC),
        origem=origem,  # type: ignore[arg-type]
    )


def _evento(banco: elementos.Banco, exemplo: str, evento: str, n: int = 1) -> None:
    for i in range(n):
        banco.registrar(
            EventoExemplo(
                exemplo=exemplo,
                evento=evento,  # type: ignore[arg-type]
                rodada="b09",
                caso=f"B{i + 1:02d}",
                versao=1,
                motivo="",
                novo_exemplo=None,
                item=None,
                quando=datetime.datetime(2026, 12, 2, tzinfo=datetime.UTC),
            )
        )


def test_escolha_ordem_e_limite(amb: Ambiente) -> None:
    banco = elementos.Banco(amb.arquivos)
    for exemplo in (
        _exemplo("C11_b01_B01_1", "outra"),
        _exemplo("C11_b01_B02_1", "outra"),
        _exemplo("C11_b01_B03_1", "M"),
        _exemplo("C11_b01_B04_1", "outra"),
        _exemplo("C11_b01_B05_1", "M"),
        _exemplo("C12_b01_B06_1", "M", tipo="embargos_declaracao"),
        _exemplo("C12_b01_B07_1", "M"),
    ):
        banco.gravar_exemplo(exemplo)
    _evento(banco, "C11_b01_B02_1", "usado", 3)
    _evento(banco, "C11_b01_B04_1", "usado", 3)
    _evento(banco, "C11_b01_B04_1", "erro_apontado", 1)
    _evento(banco, "C11_b01_B05_1", "erro_apontado", 2)
    _evento(banco, "C12_b01_B07_1", "reprovado_pelo_responsavel", 1)
    escolhidos = banco.escolher(
        "peticao_inicial_jec", "M", _mapa("peticao_inicial_jec"), amb.numeros
    )
    assert {c: [e.id for e in lista] for c, lista in escolhidos.items()} == {
        "C11": ["C11_b01_B03_1", "C11_b01_B02_1"]
    }
    # sem a matéria: mais usos; empate nos usos, menos erros; depois o id.
    banco.gravar_exemplo(_exemplo("C11_b01_B08_1", "outra"))
    _evento(banco, "C11_b01_B08_1", "usado", 3)
    escolhidos = banco.escolher(
        "peticao_inicial_jec", "nenhuma", _mapa("peticao_inicial_jec"), amb.numeros
    )
    assert [e.id for e in escolhidos["C11"]] == ["C11_b01_B02_1", "C11_b01_B08_1"]
    texto_ = elementos.banco_em_markdown(escolhidos, banco, _catalogo())
    assert texto_.startswith("## Exemplos do banco")
    assert "### C11 — " in texto_ and "#### C11_b01_B02_1" in texto_
    assert "matéria: outra; tese: T; usos aceitos: 3; erros apontados: 0" in texto_
    assert elementos.banco_em_markdown({}, banco, _catalogo()) == (
        "## Exemplos do banco\n\nNenhum exemplo aprovado ainda para este tipo.\n"
    )


def test_segundo_caso_recebe_exemplos_do_primeiro(amb: Ambiente) -> None:
    amb.rodar(["B01", "B02"])
    conteudo = _parte(amb.pedido(f"{RODADA}_B01_v1_base_redacao_t1"), "conteudo") or ""
    assert "Nenhum exemplo aprovado ainda" in conteudo
    conteudo = _parte(amb.pedido(f"{RODADA}_B02_v1_base_redacao_t1"), "conteudo") or ""
    assert f"#### {C11_B01}" in conteudo
    assert elementos.ler_marcadores(PETICAO_OK)[3].texto in conteudo
    oferecidos = json.loads((amb.pasta() / "B02_v1_oferecidos.json").read_text("utf-8"))
    assert C11_B01 in oferecidos["exemplos"]


def test_banco_so_acrescenta(amb: Ambiente) -> None:
    amb.rodar(["B01", "B02"])
    pasta = amb.raiz / "saida/banco_exemplos"
    arquivos = {p: p.read_bytes() for p in pasta.rglob("*.json")}
    eventos = (pasta / "eventos.jsonl").read_text("utf-8")
    # Retomada depois de parar entre a gravação da aprovada e a do desfecho.
    (amb.pasta() / "B02_desfecho.json").unlink()
    amb.rodar(["B01", "B02"])
    assert {p: p.read_bytes() for p in pasta.rglob("*.json")} == arquivos
    assert (pasta / "eventos.jsonl").read_text("utf-8") == eventos
    amb.rodar(["B03"])
    depois = (pasta / "eventos.jsonl").read_text("utf-8")
    assert depois.startswith(eventos) and len(depois) > len(eventos)
    assert all(p.read_bytes() == conteudo for p, conteudo in arquivos.items())


def test_relatorio_secao_banco(amb: Ambiente) -> None:
    amb.api.redacoes += [
        texto(resposta_redacao(PETICAO_OK)),
        texto(resposta_redacao(_com_base(PETICAO_OK, "C11", C11_B01))),
    ]
    amb.rodar(["B01", "B02", "B11"])
    relatorio = (amb.pasta() / "relatorio.md").read_text("utf-8")
    secao = relatorio.split("## Banco de exemplos", 1)[1]
    assert "- Exemplos criados: 27" in secao  # 9 de B01, 8 de B02 e 10 de B11
    assert "- Exemplos usados: 1" in secao
    assert "- Exemplos adaptados: 0" in secao
    assert "- Erros apontados: 0" in secao
    assert "manifestacao_ar_negativo: C01, C02, C03, C04, K27, C08" in secao
    assert "peticao_inicial_jec: nenhum" in secao
    assert "- Partes sem_codigo: 0" in secao


# 21 a 23 ----------------------------------------------------------------------


def test_reprovar_retira_do_banco(amb: Ambiente) -> None:
    amb.rodar(["B01"])
    amb.api.redacoes.append(texto(resposta_redacao(_com_base(PETICAO_OK, "C11", C11_B01))))
    amb.rodar(["B02"])
    argumentos = ["base", "--rodada", RODADA, "--reprovar", "B02", "--motivo", "fatos fracos"]
    assert principal.executar(argumentos, amb.servicos) == 0
    banco = elementos.Banco(amb.arquivos)
    reprovados = {e.exemplo for e in _eventos(amb) if e.evento == "reprovado_pelo_responsavel"}
    criados_b02 = {i for i, e in _exemplos(amb).items() if e.caso == "B02"}
    assert reprovados == criados_b02 | {C11_B01}
    assert all(
        e.motivo == "fatos fracos"
        for e in _eventos(amb)
        if e.exemplo in reprovados and e.evento == "reprovado_pelo_responsavel"
    )
    escolhidos = banco.escolher(
        "peticao_inicial_jec", "", _mapa("peticao_inicial_jec"), amb.numeros
    )
    oferecidos = {e.id for lista in escolhidos.values() for e in lista}
    assert not oferecidos & reprovados
    assert f"C12_{RODADA}_B01_5" in oferecidos
    nota = (amb.pasta() / "aprovadas" / "B02_reprovada_pelo_responsavel.md").read_text("utf-8")
    assert "fatos fracos" in nota and "2026-12-01" in nota
    assert (amb.pasta() / "aprovadas" / "B02.md").is_file()
    amb.rodar(["B03"])
    relatorio = (amb.pasta() / "relatorio_3.md").read_text("utf-8")
    assert "B02" in relatorio.split("## Reprovadas pelo responsável", 1)[1]
    assert "fatos fracos" in relatorio


@pytest.mark.parametrize(
    "argumentos",
    [
        ["--reprovar", "B01"],
        ["--reprovar", "B01", "--motivo", "  "],
        ["--reprovar", "B02", "--motivo", "ruim"],
        ["--reprovar", "B01", "--motivo", "ruim", "--casos", "B01"],
    ],
)
def test_reprovar_exige_motivo_e_peca_aprovada(amb: Ambiente, argumentos: list[str]) -> None:
    amb.rodar(["B01"])
    eventos = _eventos(amb)
    assert principal.executar(["base", "--rodada", RODADA, *argumentos], amb.servicos) == 2
    assert _eventos(amb) == eventos
    assert not list(amb.pasta().glob("aprovadas/*_reprovada_pelo_responsavel.md"))


def test_reprovar_nao_chama_a_api_e_nao_repete(amb: Ambiente) -> None:
    amb.rodar(["B01"])
    enviados = len(amb.api.enviados)
    amb.servicos = dataclasses.replace(amb.servicos, api_claude=None)
    argumentos = ["base", "--rodada", RODADA, "--reprovar", "B01", "--motivo", "ruim"]
    assert principal.executar(argumentos, amb.servicos) == 0
    eventos = _eventos(amb)
    assert len([e for e in eventos if e.evento == "reprovado_pelo_responsavel"]) == 9
    assert principal.executar(argumentos, amb.servicos) == 0
    assert _eventos(amb) == eventos
    assert len(amb.api.enviados) == enviados


def test_pedido_de_conferencia_traz_fichas_e_marcadores(amb: Ambiente) -> None:
    amb.rodar(["B01"])
    pedido = amb.pedido(f"{RODADA}_B01_v1_base_conferencia_t1")
    assert "## Elementos do catálogo (versão 7)" in (_parte(pedido, "estrutura") or "")
    peticao = json.loads(_parte(pedido, "conteudo") or "")["peticao"]
    assert peticao == com_variante(PETICAO_OK, "C04-gerais")  # brief 038


def test_marcacao_invalida_refaz_com_motivo(amb: Ambiente) -> None:
    sem_c14 = _trocar_parte(PETICAO_OK, "C14", "<!-- elemento: C13 -->")
    amb.api.redacoes.append(texto(resposta_redacao(sem_c14)))
    amb.rodar(["B01"])
    motivo = _parte(amb.pedido(f"{RODADA}_B01_v2_base_redacao_t1"), "motivo") or ""
    assert "C14" in motivo
    v1 = json.loads((amb.pasta() / "B01_v1_oferecidos.json").read_text("utf-8"))
    v2 = json.loads((amb.pasta() / "B01_v2_oferecidos.json").read_text("utf-8"))
    assert v1 == v2


# Brief 043, A23 -----------------------------------------------------------


@pytest.mark.parametrize(
    ("numeros", "esperados"),
    [
        ({}, ["C11_b01_B01_1", "C11_b01_B02_1"]),
        ({"oferecidos_por_codigo": 1}, ["C11_b01_B01_1"]),
        ({"erros_para_sair": 1}, ["C11_b01_B01_1", "C11_b01_B03_1"]),
    ],
)
def test_numeros_do_banco_vem_do_config(
    tmp_path: Path, numeros: dict[str, int], esperados: list[str]
) -> None:
    amb = Ambiente(tmp_path, **numeros)
    banco = elementos.Banco(amb.arquivos)
    for n in (1, 2, 3):
        banco.gravar_exemplo(_exemplo(f"C11_b01_B0{n}_1"))
    _evento(banco, "C11_b01_B01_1", "usado", 2)
    _evento(banco, "C11_b01_B02_1", "usado", 1)
    _evento(banco, "C11_b01_B02_1", "erro_apontado", 1)
    escolhidos = banco.escolher(
        "peticao_inicial_jec", "M", _mapa("peticao_inicial_jec"), amb.numeros
    )
    assert [e.id for e in escolhidos["C11"]] == esperados


# Brief 043, parte d (G5): a origem do exemplo --------------------------------------


def test_exemplo_novo_sem_origem_e_recusado(amb: Ambiente) -> None:
    banco = elementos.Banco(amb.arquivos)
    with pytest.raises(ErroArquivo, match="origem"):
        banco.gravar_exemplo(_exemplo("C11_b01_B01_1", origem=None))
    assert banco.exemplos() == []
    with pytest.raises(ValidationError):
        _exemplo("C11_b01_B01_1", origem="programa")


def test_escolha_nao_muda_com_a_origem(tmp_path: Path) -> None:
    listas = []
    for n, origem in enumerate(("ia_forte", "pessoa", None)):
        amb = Ambiente(tmp_path / str(n), oferecidos_por_codigo=3)
        banco = elementos.Banco(amb.arquivos)
        for k in (3, 1, 2):
            exemplo = _exemplo(f"C11_b01_B0{k}_1", origem=origem if k == 3 else "ia_forte")
            if exemplo.origem is None:  # como os gravados antes do brief: sem o campo
                dados = exemplo.model_dump(mode="json", exclude={"origem"})
                caminho = amb.raiz / banco.caminho(exemplo.id)
                caminho.parent.mkdir(parents=True, exist_ok=True)
                caminho.write_text(json.dumps(dados), "utf-8")
            else:
                banco.gravar_exemplo(exemplo)
        _evento(banco, "C11_b01_B03_1", "usado", 2)
        lido = banco.exemplo("C11_b01_B03_1")
        assert lido is not None and lido.origem == origem
        tipo = "peticao_inicial_jec"
        listas.append([e.id for e in banco.escolher(tipo, "M", _mapa(tipo), amb.numeros)["C11"]])
    assert listas[0] == listas[1] == listas[2] == [f"C11_b01_B0{k}_1" for k in (3, 1, 2)]
