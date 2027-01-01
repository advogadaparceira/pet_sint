"""Teste de aceite do brief 052, seções 3 a 5: o arquivo de cada petição e os motivos de recusa."""

from __future__ import annotations

import datetime
import hashlib
import json
import re
import socket
from pathlib import Path
from typing import Any

import pytest

from campos.mapa import NOME_DE_CAMPO
from conserto.api import Registro as RegistroDoConserto
from conserto.formatos import Resultado
from exportacao import __main__ as comando
from exportacao import exportar, lista
from fabrica import acervo
from fabrica.conferencia.regras import MARCA
from testes import apoio_exportacao as falso
from testes.apoio_acervo import com_lotes, impressoes, texto_atual
from testes.test_base import Ambiente, sem_marcas

CPP = "decreto-lei 3689 1941|41|caput||"
FATOS = "O preso está recolhido há 40 dias. Em 10/03/2026, [NOME DO REQUERIDO] negou R$ 500,00."
DIREITO = (
    "### O excesso\n\nVale o art. 41 do CPP – Decreto-Lei 3.689/41, e os 40 dias passaram.\n\n"
    "### A súmula\n\nE a Súmula 479 do STJ."
)


class Bancada:
    """Duas petições dos lotes prontas para sair; a base entra com `da_base`."""

    def __init__(self, tmp_path: Path) -> None:
        self.amb = Ambiente(tmp_path)
        self.lotes = com_lotes(self.amb)
        self.por("L01_01")
        self.por("L01_02", fatos="Outro caso, de 15 dias.")
        self.tela: list[str] = []

    def por(
        self,
        id_: str,
        fatos: str = FATOS,
        direito: str = DIREITO,
        codigo: str = "C11",
        **ficha: Any,
    ) -> None:
        caminho = self.lotes.por(
            id_, ("C01", "AO JUÍZO DA [Nº] VARA"), (codigo, fatos), ("C12", direito)
        )
        lida = json.loads(caminho.with_suffix(".json").read_text("utf-8"))
        lida |= {
            "quando_usar": "Quando há excesso.",
            "quando_nao_usar": "Sem excesso.",
            "fatos_a_substituir": ["Dias de prisão"],
            "pedidos": ["Soltar"],
            "versao_catalogo": "7",
            **ficha,
        }
        caminho.with_suffix(".json").write_text(json.dumps(lida, ensure_ascii=False), "utf-8")

    def da_base(self) -> None:
        self.amb.rodar(["B01"])

    def preparar(self, **conferencia: Any) -> None:
        """Lista, classificação, mapas e relatório das normas."""
        if not self.amb.arquivos.listar(lista.EXPORTACOES, "lista_*/*.yaml"):
            lista.gravar(self.amb.arquivos)
        falso.classificar_tudo(self.amb.servicos, {MARCA})
        falso.mapear_tudo(self.amb.servicos)
        falso.conferir_tudo(self.amb.servicos, **conferencia)

    def rodar(self, *argumentos: str) -> int:
        self.tela.clear()
        return comando.executar(
            ["exportar", *argumentos],
            self.amb.arquivos,
            self.tela.append,
            servicos=self.amb.servicos,
        )

    @property
    def visto(self) -> str:
        return "\n".join(self.tela)

    def pastas(self) -> list[Path]:
        return sorted((self.amb.raiz / "saida/exportacoes").glob("peticoes_*"))

    def manifesto(self) -> dict[str, Any]:
        lido: dict[str, Any] = json.loads((self.pastas()[-1] / "manifesto.json").read_text("utf-8"))
        return lido

    def motivos(self) -> dict[str, dict[int, str]]:
        """Petição → número do motivo → o porquê, da última exportação."""
        lidos: dict[str, dict[int, str]] = {}
        for m in self.manifesto()["nao_sairam"]:
            for x in m["peticoes"]:
                lidos.setdefault(x["id"], {})[m["numero"]] = x["porque"]
        return lidos

    def exportar(self, *argumentos: str) -> dict[str, tuple[dict[str, Any], str]]:
        """Roda o lote de teste e devolve cada petição que saiu: os campos e o texto."""
        assert self.rodar("--lote-de-teste", *argumentos) == 0, self.visto
        return {p.stem: ler(p) for p in sorted((self.pastas()[-1] / "petition").glob("*.txt"))}

    def corrigir(self, id_: str, novo: str) -> None:
        banco = acervo.ler(self.amb.servicos)
        p = banco.peticoes[id_]
        banco.trocar(p, p.trechos[1], novo, "c1", "texto_igual", justificativa="teste")


def ler(caminho: Path) -> tuple[dict[str, Any], str]:
    linhas = caminho.read_bytes().decode("utf-8").split("\n")
    fim = linhas.index("---", 1)
    assert linhas[0] == "---"
    campos = (x.split(": ", 1) for x in linhas[1:fim])
    return {nome: json.loads(valor) for nome, valor in campos}, "\n".join(linhas[fim + 1 :]).strip()


@pytest.fixture
def bancada(tmp_path: Path) -> Bancada:
    return Bancada(tmp_path)


# O arquivo ------------------------------------------------------------------------------------


def test_o_arquivo_de_uma_peticao(bancada: Bancada) -> None:
    bancada.preparar()
    dados, texto = bancada.exportar("--peticoes", "L01_01")["L01_01"]
    assert list(dados) == [
        *("document_title", "petition_type", "legal_category_1", "legal_category_2"),
        *("legal_category_3", "language", "natureza_origem", "external_source", "external_id"),
        *("version", "rito", "polo", "tese", "situacao_de_fato", "pedidos", "quando_usar"),
        *("quando_nao_usar", "fatos_a_substituir", "plain_language_summary", "problema"),
        *("momento", "provas", "document_components", "ready_paragraphs", "source_metadata"),
    ]
    assert dados["document_title"] == "Mandado de Segurança: tese"
    assert (dados["legal_category_1"], dados["legal_category_2"]) == ("publico", ["Penal"])
    assert dados["external_id"] == "pet_sint:peca:L01_01" and dados["version"] == 1
    assert dados["plain_language_summary"] == "Resumo falso."
    meta = dados["source_metadata"]
    assert meta["texto_sha256"] == f"sha256:{hashlib.sha256(texto.encode()).hexdigest()}"
    assert (meta["origem"], meta["leitura_humana"]) == ("lotes", "pendente")
    assert meta["lote_de_teste"] is True and "conferir_na_fonte" not in meta
    assert meta["aviso_fontes"].startswith("Ao gerar documento com este texto")
    assert meta["relatorio_das_normas"].endswith("relatorio.json")
    assert meta["modelo_da_classificacao"] == "gemma4:12b-mlx"
    assert len(meta["digest_da_classificacao"]) > 10 and meta["modelo_do_mapa"] == "haiku"
    original = (bancada.lotes.raiz / "lote_01/L01_01.md").read_text("utf-8")
    assert texto == sem_marcas(original).strip()
    pasta = bancada.pastas()[-1]
    da_lista = max((bancada.amb.raiz / "saida/exportacoes").glob("lista_*")) / lista.ARQUIVO
    assert (pasta / lista.ARQUIVO).read_bytes() == da_lista.read_bytes()
    assert (pasta / "exemplos_de_corte_v1.json").is_file()


def test_os_componentes(bancada: Bancada) -> None:
    bancada.preparar()
    dados, texto = bancada.exportar()["L01_01"]
    componentes = dados["document_components"]
    assert (componentes["lista"], componentes["versao"]) == ("peticao", "7.1")
    itens = componentes["itens"]
    assert [x["codigo"] for x in itens] == [None, "C01", "C11", "C12", "C12"]
    assert [x["subtitulo"] for x in itens] == [
        *(None, "Bloco 1", "Bloco 2", "Bloco 3", "A súmula"),
    ]
    assert [x["grupo"] for x in itens] == ["marca", "formal", "proprio", "proprio", "proprio"]
    assert itens[0]["nome"] == "Marca de documento sintético"
    assert itens[1]["nome"] == "Endereçamento" and itens[1]["funcao"]
    assert all(x["modelo"] is None for x in itens if x["grupo"] != "formal")
    assert all(x["obrigatorio"] is False for x in itens)  # tipo sem a informação
    assert [[n["citacao_literal"] for n in x["normas"]] for x in itens] == [
        *([], [], []),
        [["art. 41 do CPP – Decreto-Lei 3.689/41"]],
        [["Súmula 479 do STJ"]],
    ]
    fatos = texto[itens[2]["inicio"] : itens[2]["fim"]]
    assert fatos.endswith(FATOS)
    trocar = {x["campo"]: x for x in itens[2]["trocar"]}
    requerido = trocar["[NOME DO REQUERIDO]"]
    assert requerido["exemplo"] == "" and requerido["conta"] is None
    # O papel que depende da petição vem do mapa dela.
    assert (requerido["dado"], requerido["papel"], requerido["ordem"]) == (
        "nome",
        "polo_passivo",
        2,
    )
    for x in trocar.values():
        for o in x["ocorrencias"]:
            assert fatos[o["inicio"] : o["fim"]] == o["texto"]
    dinheiro = next(x for x in trocar.values() if x["exemplo"] == "R$ 500,00")
    assert (dinheiro["dado"], dinheiro["papel"], dinheiro["ordem"]) == ("valor", None, None)


def test_com_os_exemplos_de_volta_o_texto_e_o_da_peticao(bancada: Bancada) -> None:
    """Aceite 4, também na base, onde o mapa não conta a marca."""
    bancada.da_base()
    bancada.preparar()
    exportadas = bancada.exportar()
    assert set(exportadas) == {"L01_01", "L01_02", "b01_B01"}
    for dados, texto in exportadas.values():
        mudou = 0
        for x in dados["document_components"]["itens"]:
            do_mapa = {t["campo"]: iter(t["ocorrencias"]) for t in x["trocar"] if t["exemplo"]}
            volta = NOME_DE_CAMPO.sub(
                lambda m, c=do_mapa: next(c[m[0]])["texto"] if m[0] in c else m[0],
                x["texto_para_o_agente"],
            )
            assert volta == texto[x["inicio"] : x["fim"]]
            mudou += volta != x["texto_para_o_agente"]
        assert mudou, "nenhum campo entrou"


def test_a_base_sai_com_a_ficha_o_rito_e_os_obrigatorios(bancada: Bancada) -> None:
    bancada.da_base()
    bancada.preparar()
    dados, texto = bancada.exportar("--de", "base")["b01_B01"]
    assert dados["external_id"] == "pet_sint:peca:b01_B01"
    assert dados["rito_codigo"] == "juizado_especial_civel"
    assert dados["petition_type"] == "Petição Inicial em Juizado Especial Cível"
    assert texto.startswith(MARCA)
    itens = dados["document_components"]["itens"]
    assert itens[1]["obrigatorio"] is True and itens[1]["modelo"] == "C01-juizado"
    assert dados["source_metadata"]["origem"] == "base"


@pytest.mark.parametrize(
    ("rito", "codigo"),
    [
        ("Juizado Especial Cível (Lei 9.099/1995)", "juizado_especial_civel"),
        ("Procedimento comum", "procedimento_comum"),
        ("Procedimento comum, arts. 318 e seguintes do CPC", "procedimento_comum"),
        ("Procedimento comum; tutela", "procedimento_comum"),
        ("Procedimento comum ordinário penal", None),
        ("Juizado Especial Federal", None),
    ],
)
def test_codigo_do_rito(rito: str, codigo: str | None) -> None:
    assert exportar.codigo_do_rito(rito) == codigo


def test_versao_atual_e_numero_que_sobe(bancada: Bancada) -> None:
    """Aceite 3."""
    bancada.preparar()
    antes = bancada.exportar()["L01_01"][0]["version"]
    bancada.corrigir("L01_01", "O preso está recolhido há 99 dias.")
    bancada.preparar()
    dados, texto = bancada.exportar()["L01_01"]
    assert (antes, dados["version"]) == (1, 2)
    assert "99 dias" in texto and "40 dias. Em" not in texto
    assert texto == sem_marcas(texto_atual(bancada.amb, "L01_01")).strip()
    declarado = dados["source_metadata"]["texto_sha256"]
    assert declarado == f"sha256:{hashlib.sha256(texto.encode()).hexdigest()}"


def test_paragrafo_da_tabela_e_resposta_boa_que_vence(bancada: Bancada) -> None:
    bancada.preparar()  # todos, menos a marca
    dados, _ = bancada.exportar()["L01_01"]
    marca, seguinte = dados["ready_paragraphs"][:2]
    assert marca["etiqueta"]["teorico"] == {
        "legal_category_2": "processo_civil",
        "legal_category_3": "geral",
    }
    assert marca["confianca"] == {"area": 0.8, "assunto": 0.8}
    assert marca["origem"] == "claude_2027-01-01" and "origem" not in seguinte
    falso.classificar_tudo(bancada.amb.servicos)  # agora, também a marca
    dados, _ = bancada.exportar()["L01_01"]
    assert dados["ready_paragraphs"][0]["etiqueta"]["teorico"]["legal_category_2"] == "consumidor"
    assert "origem" not in dados["ready_paragraphs"][0]


def test_area_fora_da_tabela_sai_sem_o_ramo_e_com_aviso(bancada: Bancada) -> None:
    bancada.lotes.por("L01_03", ("C01", "AO JUÍZO"), area="Espacial", tipo="Peça Nova")
    bancada.preparar()
    dados, _ = bancada.exportar()["L01_03"]
    assert "legal_category_1" not in dados and dados["legal_category_2"] == ["Espacial"]
    assert any("Espacial" in x and "ramo_por_area" in x for x in bancada.manifesto()["avisos"])


# Os motivos (aceites 1 e 6) -------------------------------------------------------------------


def test_motivo_1_fora_da_exportacao(bancada: Bancada) -> None:
    bancada.por("L17_053")
    bancada.preparar()
    assert set(bancada.exportar()) == {"L01_01", "L01_02"}
    assert list(bancada.motivos()["L17_053"]) == [1]
    assert "EXCELENTÍSSIMO(A) PROCURADOR(A)" in bancada.motivos()["L17_053"][1]


def test_motivo_2_conserto_que_nao_resolveu(bancada: Bancada) -> None:
    def resultado(id_: str, **problemas: str) -> Resultado:
        return Resultado.model_validate(
            {
                "peticao": id_,
                "situacao": "sem_mudanca",
                "problemas": problemas,
                "porques": {},
                "normas_que_faltam": {},
                "motivos": [],
                **{"receita": "", "normas_vistas": "", "escrita": ""},
                "data": datetime.datetime(2027, 1, 1, tzinfo=datetime.UTC),
            }
        )

    bancada.por("L01_03")
    bancada.preparar()
    registro = RegistroDoConserto(bancada.amb.raiz)
    registro.acrescentar(
        "resultados.jsonl",
        [
            resultado("L01_01", a="recusado", b="consertado"),
            resultado("L01_02", a="precisa_de_norma"),
            resultado("L01_03", a="recusado"),
            resultado("L01_03", a="consertado"),  # só o último vale
        ],
    )
    assert set(bancada.exportar()) == {"L01_03"}
    assert {k: list(v) for k, v in bancada.motivos().items()} == {"L01_01": [2], "L01_02": [2]}


def test_motivo_3_norma_que_nao_existe_e_as_que_nao_recusam(bancada: Bancada) -> None:
    bancada.por("L01_03", direito="Sem artigo de lei, só a Súmula 479 do STJ.")
    bancada.preparar(situacoes={CPP: "não existe", "STJ:SUMULA:479": "revogada ou cancelada"})
    assert set(bancada.exportar()) == {"L01_03"}
    motivos = bancada.motivos()
    assert list(motivos["L01_01"]) == [3] and "art. 41" in motivos["L01_01"][3]
    [revogada] = bancada.manifesto()["revogadas"]
    assert (revogada["norma"], revogada["peticoes"]) == ("Súmula 479 do STJ", ["L01_03"])
    falso.conferir_tudo(bancada.amb.servicos, {CPP: falso.NAO_PROVADA})
    assert set(bancada.exportar()) == {"L01_01", "L01_02", "L01_03"}
    [nao_provada] = bancada.manifesto()["nao_provadas"]
    assert nao_provada["peticoes"] == ["L01_01", "L01_02"]


def test_motivo_4_norma_fora_do_relatorio(bancada: Bancada) -> None:
    bancada.preparar(menos=[CPP])
    assert bancada.rodar("--lote-de-teste") == 1
    assert "conferir_normas.py --peticoes" in bancada.visto
    assert "4. Cita norma que não está no relatório das petições: 2" in bancada.visto
    assert bancada.pastas() == []  # nenhuma saiu: nada é gravado


def test_sem_relatorio_das_peticoes_o_da_lista_nao_serve(bancada: Bancada) -> None:
    bancada.preparar()
    for caminho in (bancada.amb.raiz / lista.NORMAS_OFICIAIS).rglob("relatorio.json"):
        caminho.write_text(caminho.read_text("utf-8").replace('"peticoes"\n  ]', '"lista"\n  ]'))
        assert '"lista"' in caminho.read_text("utf-8")
    assert bancada.rodar("--lote-de-teste") == 1
    assert "Nenhum relatório das normas das petições" in bancada.visto


def test_motivo_5_sem_mapa(bancada: Bancada) -> None:
    bancada.preparar()
    bancada.corrigir("L01_01", "O preso está recolhido há 99 dias.")
    falso.classificar_tudo(bancada.amb.servicos)
    assert set(bancada.exportar()) == {"L01_02"}
    assert list(bancada.motivos()["L01_01"]) == [5]
    assert "uv run python -m campos tudo" in bancada.visto


def test_motivo_6_paragrafo_sem_classificacao(bancada: Bancada) -> None:
    bancada.por("L01_03", fatos="Parágrafo que ninguém classificou.")
    lista.gravar(bancada.amb.arquivos)
    falta = "## Bloco 2\n\nParágrafo que ninguém classificou."
    falso.classificar_tudo(bancada.amb.servicos, {MARCA, falta})
    falso.mapear_tudo(bancada.amb.servicos)
    falso.conferir_tudo(bancada.amb.servicos)
    assert set(bancada.exportar()) == {"L01_01", "L01_02"}
    assert list(bancada.motivos()["L01_03"]) == [6]
    assert "uv run python -m exportacao classificar --de todas" in bancada.visto


def test_motivo_7_trecho_sem_codigo_e_a_tabela(bancada: Bancada) -> None:
    sem = "sem_codigo"
    bancada.por("L01_03", codigo=sem)
    bancada.por("L04_28", codigo=sem)  # a tabela tem o trecho 6, e este é o 2
    partes = [("C01", "AO JUÍZO")] + [("C11", f"Fato {n}.") for n in range(4)] + [(sem, "Direito.")]
    bancada.lotes.por("L02_17", *partes)  # trecho 6: C11
    bancada.lotes.por("L01_05", *partes[:-1], ("C14", "Pedidos."))  # o código do banco vence
    bancada.preparar()
    exportadas = bancada.exportar()
    assert set(exportadas) == {"L01_01", "L01_02", "L02_17", "L01_05"}
    assert {k: list(v) for k, v in bancada.motivos().items()} == {"L01_03": [7], "L04_28": [7]}

    def ultimo(id_: str) -> dict[str, Any]:
        achado: dict[str, Any] = exportadas[id_][0]["document_components"]["itens"][-1]
        return achado

    assert (ultimo("L02_17")["codigo"], ultimo("L02_17")["grupo"]) == ("C11", "proprio")
    assert ultimo("L01_05")["codigo"] == "C14"


def test_motivo_8_reprovada(bancada: Bancada) -> None:
    bancada.da_base()
    bancada.preparar()
    bancada.amb.arquivos.gravar_texto(
        "saida/base/b01/aprovadas/B01_reprovada_pelo_responsavel.md", "Não serve.\n"
    )
    assert set(bancada.exportar()) == {"L01_01", "L01_02"}
    assert list(bancada.motivos()["b01_B01"]) == [8]


def test_motivo_9_falha_na_conferencia_do_arquivo(
    bancada: Bancada, monkeypatch: pytest.MonkeyPatch
) -> None:
    bancada.preparar()
    certo = exportar.conferir

    def com_defeito(dados: dict[str, Any], texto: str, areas: set[str]) -> str:
        return "defeito de teste" if "15 dias" in texto else certo(dados, texto, areas)

    monkeypatch.setattr(exportar, "conferir", com_defeito)
    assert set(bancada.exportar()) == {"L01_01"}
    assert bancada.motivos()["L01_02"] == {9: "defeito de teste"}


def _estragos() -> dict[str, Any]:
    def no(campo: str, valor: Any, n: int = 1) -> Any:
        return lambda d: d["document_components"]["itens"][n].update({campo: valor})

    def paragrafo(campo: str, valor: Any) -> Any:
        return lambda d: d["ready_paragraphs"][1].update({campo: valor})

    def area(d: dict[str, Any]) -> None:
        d["ready_paragraphs"][1]["etiqueta"]["teorico"]["legal_category_2"] = "astrologia"

    return {
        "texto_sha256": lambda d: d["source_metadata"].update(texto_sha256="sha256:0"),
        "fora do texto": no("fim", 10**6, 4),
        "sobrepõe": no("inicio", 3),
        "sem componente": lambda d: d["document_components"]["itens"].pop(2),
        "falta o codigo": no("codigo", None),
        "falta o nome": no("nome", ""),
        "falta a funcao": no("funcao", ""),
        "fora de ordem": lambda d: d["ready_paragraphs"].reverse(),
        "não cabe": paragrafo("inicio", 5),
        "sem parágrafo": lambda d: d["ready_paragraphs"].pop(1),
        "não está na lista": area,
        "sem trazer a fonte": no("normas", [], 4),
    }


@pytest.mark.parametrize("espera", list(_estragos()))
def test_a_conferencia_acha_cada_defeito_do_contrato(bancada: Bancada, espera: str) -> None:
    bancada.preparar()
    dados, texto = bancada.exportar()["L01_01"]
    areas = {"consumidor", "processo_civil"}
    assert exportar.conferir(dados, texto, areas) == ""
    _estragos()[espera](dados)
    assert espera in exportar.conferir(dados, texto, areas)


def test_motivo_10_so_fora_do_lote_de_teste(bancada: Bancada) -> None:
    bancada.lotes.raiz.joinpath("revisao_api").mkdir()
    bancada.lotes.raiz.joinpath("revisao_api/conferir_na_fonte.csv").write_text(
        "id;lote;tipo\nL01_02;01;norma\n", "utf-8-sig"
    )
    bancada.preparar()
    assert bancada.rodar() == 1  # sem --lote-de-teste, nenhuma dos lotes sai
    assert "espera a leitura" in bancada.visto and bancada.pastas() == []
    exportadas = bancada.exportar()
    meta = {id_: dados["source_metadata"] for id_, (dados, _) in exportadas.items()}
    assert {m["leitura_humana"] for m in meta.values()} == {"pendente"}
    assert meta["L01_02"]["conferir_na_fonte"] is True
    assert "conferir_na_fonte" not in meta["L01_01"]


# O comando ------------------------------------------------------------------------------------


def test_duas_exportacoes_iguais_em_pastas_diferentes(bancada: Bancada) -> None:
    """Aceite 8; a segunda nunca reescreve a primeira."""
    bancada.preparar()
    bancada.exportar()
    [primeira] = bancada.pastas()
    antes = impressoes(primeira)
    bancada.exportar()
    a, b = bancada.pastas()
    assert impressoes(a) == antes
    assert [p.read_bytes() for p in sorted((a / "petition").iterdir())] == [
        p.read_bytes() for p in sorted((b / "petition").iterdir())
    ]


def test_sem_rede_e_sem_mexer_no_que_ja_existe(
    bancada: Bancada, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Aceites 9 e 12."""

    def proibido(*a: object, **k: object) -> None:
        raise AssertionError("tentou abrir conexão")

    bancada.preparar()
    for nome in ("connect", "connect_ex"):
        monkeypatch.setattr(socket.socket, nome, proibido)
    monkeypatch.setattr(socket, "create_connection", proibido)
    monkeypatch.setattr(socket, "getaddrinfo", proibido)
    antes = impressoes(bancada.amb.raiz, bancada.lotes.raiz)
    bancada.exportar()
    depois = impressoes(bancada.amb.raiz, bancada.lotes.raiz)
    novos = set(depois) - set(antes)
    assert {k: v for k, v in depois.items() if k not in novos} == antes
    assert novos and all("/saida/exportacoes/peticoes_" in x for x in novos)


def test_so_conferir_grava_so_o_relatorio(bancada: Bancada) -> None:
    bancada.por("L01_03", direito="Veja o art. 168 da mesma lei.")
    bancada.por("L17_053")
    bancada.preparar()
    assert bancada.rodar("--lote-de-teste", "--so-conferir") == 0
    assert bancada.pastas() == []
    [caminho] = (bancada.amb.raiz / "saida/exportacoes").glob("conferencia_*.md")
    texto = caminho.read_text("utf-8")
    assert re.search(r"^Podem sair: 3\. Não saem: 1\.$", texto, re.M)
    assert "art. 168" in texto and "L01_03" in texto and "L17_053" in texto
    assert "Podem sair: 3. Não saem: 1." in bancada.visto


def test_escolha_das_peticoes(bancada: Bancada) -> None:
    bancada.da_base()
    bancada.preparar()
    assert set(bancada.exportar("--de", "lotes")) == {"L01_01", "L01_02"}
    assert set(bancada.exportar("--peticoes", "L01_02,b01_B01")) == {"L01_02", "b01_B01"}
    assert bancada.rodar("--lote-de-teste", "--peticoes", "L99_99") == 1
    assert "L99_99" in bancada.visto


def test_sem_a_lista_gerada_o_comando_diz_o_que_fazer(bancada: Bancada) -> None:
    assert bancada.rodar("--lote-de-teste") == 1
    assert "python -m exportacao lista" in bancada.visto
