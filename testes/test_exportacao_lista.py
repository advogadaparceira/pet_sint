"""Teste de aceite do brief 050: a lista de componentes, em pasta temporária e sem internet."""

from __future__ import annotations

import datetime
import json
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from exportacao import __main__ as comando
from exportacao import lista, modelos
from fabrica.comum.arquivos import Arquivos
from fabrica.comum.formatos import ROTULO_POR_NOME
from fabrica.conferencia import citacao_completa

RAIZ = Path(__file__).resolve().parent.parent
CATALOGO = "dados/elementos/catalogo_v7.json"
COMPLEMENTO = "saida/elementos/complemento.json"
MAPA = "dados/elementos/mapa_tipos.json"
CAMPOS = ("funcao", "onde_aparece", "fundamento", "conteudo", "erros_comuns")


class Relogio:
    def __init__(self) -> None:
        self.agora = datetime.datetime(2026, 12, 31, 12, 0, tzinfo=datetime.UTC)

    def __call__(self) -> datetime.datetime:
        self.agora += datetime.timedelta(seconds=1)
        return self.agora


class Bancada:
    def __init__(self, raiz: Path) -> None:
        self.raiz = raiz
        self.dados = raiz / "modelos"
        for nome in ("dados", "config"):
            shutil.copytree(RAIZ / nome, raiz / nome)
        shutil.copytree(modelos.DADOS, self.dados)
        self.arquivos = Arquivos(raiz, Relogio())
        self.tela: list[str] = []

    def mudar(self, caminho: str | Path, como: Callable[[Any], None]) -> None:
        onde = self.raiz / caminho
        dados = json.loads(onde.read_text("utf-8"))
        como(dados)
        onde.write_text(json.dumps(dados, ensure_ascii=False), "utf-8")

    def elemento(self, codigo: str, **campos: Any) -> dict[str, Any]:
        """Uma ficha nova, sem norma nenhuma."""
        [ficha] = json.loads((self.raiz / CATALOGO).read_text("utf-8"))["elementos"][:1]
        textos = ("funcao", "onde_aparece", "fundamento", "subelementos", "erros_comuns")
        ficha |= dict.fromkeys(textos, "Texto simples") | {"ordem_tipica": "No fim"}
        return {**ficha, "codigo": codigo, "nome": f"Elemento {codigo}", **campos}

    def aprovar(self, *fichas: dict[str, Any]) -> None:
        """O complemento, como a página o grava."""
        novos = [
            {
                "codigo": f["codigo"],
                "elemento": f,
                "sugestao": f"S{n:04d}",
                "origem": "teste",
                "data": "2026-12-24T07:02:22Z",
            }
            for n, f in enumerate(fichas, 1)
        ]
        caminho = self.raiz / COMPLEMENTO
        caminho.parent.mkdir(parents=True, exist_ok=True)
        dados = {"versao_catalogo": "7", "liberacoes": [], "elementos_novos": novos}
        caminho.write_text(json.dumps(dados, ensure_ascii=False), "utf-8")

    def confirmar(self, *normas: str, dia: str = "2026-12-31", escopo: str = "lista") -> None:
        """O `relatorio.json` de `conferir_normas.py --lista`, com estas confirmadas."""
        leitor = lista.Leitor(self.arquivos)
        linhas = [
            lista.NormaConferida(
                norma=n.norma,
                chave=n.chave,
                motivo="",
                link="https://www.planalto.gov.br/x.htm",
                data=datetime.date.fromisoformat(dia),
                texto_oficial="Texto.",
                peticoes=[],
                onde=[],
            )
            for texto in normas
            for n in leitor.normas(leitor.completar(texto).texto)
        ]
        assert all(x.chave for x in linhas)
        relatorio = lista.RelatorioDasNormas(
            data=datetime.date.fromisoformat(dia),
            escopo=[escopo],
            listas={lista.CONFIRMADA: linhas},
        )
        self.arquivos.gravar_json(f"{lista.NORMAS_OFICIAIS}/{dia}/relatorio.json", relatorio)

    def rodar(self, *argumentos: str) -> int:
        self.tela.clear()
        return comando.executar(["lista", *argumentos], self.arquivos, self.tela.append, self.dados)

    def pastas(self) -> list[Path]:
        return sorted((self.raiz / "saida/exportacoes").glob("lista_*"))

    def ultima(self) -> dict[str, Any]:
        texto = (self.pastas()[-1] / "componentes_petition.yaml").read_text("utf-8")
        lida: dict[str, Any] = json.loads(texto)
        return lida

    def relatorio(self) -> str:
        return (self.pastas()[-1] / "relatorio.md").read_text("utf-8")

    def do_codigo(self, codigo: str) -> dict[str, Any]:
        [achado] = [e for e in self.ultima()["elementos"] if e["codigo"] == codigo]
        return dict(achado)


@pytest.fixture
def bancada(tmp_path: Path) -> Bancada:
    return Bancada(tmp_path)


# 1, 2 e 7: a lista inteira, aberta aos dados, em JSON que é YAML ------------------------------


def test_todos_os_elementos_do_catalogo_e_do_complemento(bancada: Bancada) -> None:
    bancada.aprovar(bancada.elemento("K90"), bancada.elemento("K91"))
    assert bancada.rodar() == 0, bancada.tela
    dados = bancada.ultima()
    somados = [
        *json.loads((bancada.raiz / CATALOGO).read_text("utf-8"))["elementos"],
        *json.loads((bancada.raiz / COMPLEMENTO).read_text("utf-8"))["elementos_novos"],
    ]
    assert [e["codigo"] for e in dados["elementos"]] == [e["codigo"] for e in somados]
    assert [e["ordem"] for e in dados["elementos"]] == list(range(1, len(somados) + 1))
    assert (dados["lista"], dados["versao"]) == ("peticao", "7.1")
    primeiro = dados["elementos"][0]
    assert {"codigo", "nome", "familia", *CAMPOS, "ordem", "formal", "variantes"} <= set(primeiro)
    formais = {e["codigo"] for e in dados["elementos"] if e["formal"]}
    assert formais == {f"C{n:02d}" for n in range(1, 11)}
    [c04] = [e for e in dados["elementos"] if e["codigo"] == "C04"]
    assert [v["id"] for v in c04["variantes"]] == ["C04-gerais", "C04-especiais"]


def test_esqueletos_tipos_e_modelos(bancada: Bancada) -> None:
    assert bancada.rodar() == 0
    dados = bancada.ultima()
    assert len(dados["esqueletos"]) == 11 and len(dados["modelos"]) == 22
    esqueletos = {e["id"]: e for e in dados["esqueletos"]}
    assert esqueletos["inicial"]["passos"][0]["codigo"] == "C01"
    assert [p["codigo"] for p in esqueletos["inicial"]["passos"]] == (
        "C01 C03 C04 C05 C11 C12 C22 C13 C14 C15 C16 C19 C20 C21 C06 C07 C08 C09".split()
    )
    assert {"texto", "codigo", "se_houver"} == set(esqueletos["recurso"]["passos"][0])
    sem = [p for p in esqueletos["tutela_antecedente"]["passos"] if p["codigo"] is None]
    assert len(sem) == 4
    assert {t["tipo"]: t["esqueleto"] for t in dados["tipos_de_peca"]} == dict(
        zip(ROTULO_POR_NOME.values(), ("inicial", "recurso", "peticao_do_dia_a_dia"), strict=True)
    )
    assert dados["tipos_de_peca"][0]["da_peca_inteira"] == ["C25", "C17"]
    assert set(dados["modelos"][0]) == {
        *("id", "codigo", "quando", "geral", "tipos", "texto", "campos")
    }


def test_tudo_que_e_novo_entra_so_pelos_dados(bancada: Bancada) -> None:
    bancada.aprovar(bancada.elemento("K90"))
    bancada.mudar(
        MAPA,
        lambda d: d["tipos"].append(
            {"tipo": "alvara", "blocos": {}, "obrigatorios": ["K90"], "peca_inteira": []}
        ),
    )
    passo = {"texto": "pedido", "codigo": "K90", "se_houver": False}
    bancada.mudar(
        bancada.dados / lista.ESQUELETOS,
        lambda d: d["esqueletos"].append({"id": "novo", "nome": "Novo", "passos": [passo]}),
    )
    bancada.mudar(
        bancada.dados / lista.ESQUELETO_DO_TIPO,
        lambda d: d["tipos"].append({"tipo": "alvara", "esqueleto": "novo", "rotulo": "Alvará"}),
    )
    novo = {"id": "K90-geral", "codigo": "K90", "quando": "Todas", "geral": True, "tipos": []}
    bancada.mudar(
        bancada.dados / modelos.MODELOS,
        lambda d: d["modelos"].append({**novo, "texto": "Pede [PEDIDO]."}),
    )
    assert bancada.rodar() == 0, bancada.tela
    dados = bancada.ultima()
    assert dados["elementos"][-1]["codigo"] == "K90"
    assert dados["esqueletos"][-1]["passos"] == [passo]
    assert dados["tipos_de_peca"][-1] == {
        **{"tipo": "Alvará", "esqueleto": "novo"},
        **{"obrigatorios": ["K90"], "da_peca_inteira": []},
    }
    assert dados["modelos"][-1]["campos"] == ["[PEDIDO]"]


def test_o_arquivo_abre_como_yaml_e_como_json(bancada: Bancada) -> None:
    assert bancada.rodar() == 0
    texto = (bancada.pastas()[-1] / "componentes_petition.yaml").read_text("utf-8")
    dados = json.loads(texto)
    try:
        import yaml  # type: ignore[import-untyped, unused-ignore]
    except ImportError:
        return
    assert yaml.safe_load(texto) == dados


# 3: recusas -----------------------------------------------------------------------------------


def _esqueletos(como: Callable[[Any], None]) -> Callable[[Bancada], None]:
    return lambda b: b.mudar(b.dados / lista.ESQUELETOS, como)


def _modelos(como: Callable[[Any], None]) -> Callable[[Bancada], None]:
    return lambda b: b.mudar(b.dados / modelos.MODELOS, como)


def _tipos(como: Callable[[Any], None]) -> Callable[[Bancada], None]:
    return lambda b: b.mudar(b.dados / lista.ESQUELETO_DO_TIPO, como)


@pytest.mark.parametrize(
    ("estragar", "motivo"),
    [
        (lambda b: b.aprovar(b.elemento("K90"), b.elemento("K90")), "K90"),
        (_esqueletos(lambda d: d["esqueletos"].append(d["esqueletos"][0])), "inicial"),
        (_esqueletos(lambda d: d["esqueletos"][0]["passos"][0].update(codigo="K99")), "K99"),
        (_modelos(lambda d: d["modelos"].append(d["modelos"][0])), "C01-juizado"),
        (_modelos(lambda d: d["modelos"][0].update(codigo="K99")), "K99"),
        (_modelos(lambda d: d["modelos"][0].update(tipos=["Tipo que não há"])), "Tipo que não há"),
        (_tipos(lambda d: d["tipos"][0].update(esqueleto="nenhum")), "nenhum"),
        (_tipos(lambda d: d["tipos"].pop()), "manifestacao_ar_negativo"),
        (_tipos(lambda d: d["tipos"].append(d["tipos"][0])), "peticao_inicial_jec"),
        (_tipos(lambda d: d["tipos"].append({"tipo": "x", "esqueleto": "inicial"})), "x"),
        (lambda b: b.mudar(MAPA, lambda d: d["tipos"][0]["obrigatorios"].append("K99")), "K99"),
    ],
)
def test_repetido_e_referencia_ao_que_nao_existe(
    bancada: Bancada, estragar: Callable[[Bancada], None], motivo: str
) -> None:
    estragar(bancada)
    assert bancada.rodar() == 1
    assert motivo in "\n".join(bancada.tela)
    assert not (bancada.raiz / "saida/exportacoes").exists()


# 4 e 9: as normas -----------------------------------------------------------------------------


def test_campo_com_norma_nao_confirmada_sai_vazio(bancada: Bancada) -> None:
    bancada.aprovar(
        bancada.elemento(
            "K90",
            funcao="Cumprir o art. 319 do CPC",
            fundamento="CPC, art. 319, I; STJ, Súmula 309",
            subelementos="Valor (art. 292 do CPC)",
            erros_comuns="Esquecer a data",
        ),
        bancada.elemento("K91", funcao="Aplicar o art. 999 do CPC"),
    )
    bancada.confirmar("CPC, art. 319, I", "art. 319 do CPC", "STJ, Súmula 309")
    assert bancada.rodar() == 0
    k90 = bancada.do_codigo("K90")
    assert k90["funcao"] == "Cumprir o art. 319 do CPC – Lei 13.105/2015"
    assert k90["fundamento"] == "CPC – Lei 13.105/2015, art. 319, I; STJ, Súmula 309"
    assert k90["conteudo"] == "" and k90["erros_comuns"] == "Esquecer a data"
    assert k90["campos_retirados"] == ["conteudo"]
    assert "K90" in bancada.relatorio() and "art. 292" in bancada.relatorio()
    k91 = bancada.do_codigo("K91")
    assert (k91["funcao"], k91["campos_retirados"]) == ("Elemento K91", ["funcao"])


def test_sem_relatorio_todo_campo_com_norma_sai_vazio(bancada: Bancada) -> None:
    bancada.aprovar(bancada.elemento("K90", fundamento="CPC, art. 319"))
    assert bancada.rodar() == 0
    assert "conferir_normas.py --lista" in "\n".join(bancada.tela)
    leitor = lista.Leitor(bancada.arquivos)
    for e in bancada.ultima()["elementos"]:
        for campo in (*CAMPOS, "ordem_tipica"):
            assert leitor.normas(e[campo]) == [], (e["codigo"], campo)
        assert e["funcao"], e["codigo"]
        for v in e["variantes"]:
            assert leitor.normas(v["descricao"] + v["quando_usar"]) == [], v["id"]
    assert bancada.do_codigo("K90")["campos_retirados"] == ["fundamento"]


def test_vale_o_relatorio_mais_recente_que_conferiu_a_lista(bancada: Bancada) -> None:
    bancada.aprovar(bancada.elemento("K90", fundamento="CPC, art. 319"))
    bancada.confirmar("art. 319 do CPC", dia="2026-12-28")
    bancada.confirmar(dia="2026-12-30", escopo="tabela")  # não olhou a lista
    assert bancada.rodar() == 0
    assert bancada.do_codigo("K90")["fundamento"] != ""
    bancada.confirmar(dia="2026-12-31")
    assert bancada.rodar("--nova-versao") == 0
    assert bancada.do_codigo("K90")["fundamento"] == ""


def test_o_artigo_sem_lei_recebe_a_do_proprio_fundamento(bancada: Bancada) -> None:
    bancada.aprovar(
        bancada.elemento(
            "K90", fundamento="CPC, art. 700", subelementos="Cálculo (art. 700, § 2º)"
        ),
        # Só a tabela da fábrica tem este artigo: ela não decide de que lei ele é.
        bancada.elemento(
            "K91", fundamento="Lei 6.830/1980, art. 1º", subelementos="Ver o art. 319"
        ),
    )
    bancada.confirmar("art. 700 do CPC", "art. 700, § 2º, do CPC", "Lei 6.830/1980, art. 1º")
    assert bancada.rodar() == 0
    completo = "Cálculo (art. 700, § 2º, do CPC – Lei 13.105/2015)"
    assert bancada.do_codigo("K90")["conteudo"] == completo
    assert bancada.do_codigo("K91")["conteudo"] == ""
    assert "Ver o art. 319" in bancada.relatorio()


def test_o_que_o_programa_nao_sabe_ler_nunca_passa(bancada: Bancada) -> None:
    textos = [
        "CPPM, arts. 77 e 78",
        "Regra do CPC de 1973",
        "STF, RE 631.240 (Tema 350)",
        "Lei 9.099/1995: art. 2º",
        "Lei 9.099/1995, art. 2º [conferir]",
        "Súmula 309",
    ]
    fichas = [bancada.elemento(f"K{90 + n}", fundamento=t) for n, t in enumerate(textos)]
    bancada.aprovar(*fichas)
    bancada.confirmar("Lei 9.099/1995, art. 2º", "Lei 9.099/1995", "STJ, Súmula 309")
    assert bancada.rodar() == 0
    for f in fichas:
        assert bancada.do_codigo(f["codigo"])["fundamento"] == "", f["fundamento"]


def test_enunciados_com_o_tribunal_antes_ou_depois(bancada: Bancada) -> None:
    leitor = lista.Leitor(bancada.arquivos)

    def chaves(texto: str) -> list[str]:
        return [n.chave for n in leitor.normas(texto)]

    assert chaves("STF, Súmulas 282 e 356; STJ, Súmula 211") == [
        *("STF:SUMULA:282", "STF:SUMULA:356", "STJ:SUMULA:211")
    ]
    assert chaves("Súmula 314 e Tema 566 do STJ") == ["STJ:SUMULA:314", "STJ:TEMA_REPETITIVO:566"]
    assert chaves("STF, Tema 350") == ["STF:TEMA_RG:350"]
    assert chaves("Súmula Vinculante 11") == ["STF:SUMULA_VINCULANTE:11"]


def test_modelo_so_cita_norma_da_tabela_ou_confirmada(bancada: Bancada) -> None:
    def citar(texto: str) -> None:
        bancada.mudar(
            bancada.dados / modelos.MODELOS, lambda d: d["modelos"][-1].update(texto=texto)
        )

    citar("Pede, pelo art. 999 do Código de Processo Civil – Lei 13.105/2015.")
    assert bancada.rodar() == 1 and "C10-intimacao" in bancada.tela[-1]
    bancada.confirmar("art. 999 do CPC")
    assert bancada.rodar() == 0, bancada.tela
    citar("Pede, pelo art. 319 do CPC.")  # está na tabela, mas sem o número da lei
    assert bancada.rodar("--nova-versao") == 1 and "CPC" in bancada.tela[-1]


def test_nenhuma_lei_sai_sem_o_numero(bancada: Bancada) -> None:
    """Com todas as normas confirmadas, o que sobra na lista é citação completa."""
    leitor = lista.Leitor(bancada.arquivos)
    todas = [n for n in lista.normas_da_lista(bancada.arquivos, bancada.dados) if n.chave]
    linhas = [
        lista.NormaConferida(
            norma=n.norma, chave=n.chave, motivo="", link="", texto_oficial="",
            data=datetime.date(2026, 12, 31), peticoes=[], onde=[],
        )
        for n in todas
    ]  # fmt: skip
    relatorio = lista.RelatorioDasNormas(
        data=datetime.date(2026, 12, 31), escopo=["lista"], listas={lista.CONFIRMADA: linhas}
    )
    bancada.arquivos.gravar_json(f"{lista.NORMAS_OFICIAIS}/2026-12-31/relatorio.json", relatorio)
    assert bancada.rodar() == 0
    dados, completador = bancada.ultima(), citacao_completa.ler(bancada.arquivos)
    textos = [e[c] for e in dados["elementos"] for c in (*CAMPOS, "ordem_tipica")]
    textos += [v[c] for e in dados["elementos"] for v in e["variantes"] for c in v if c != "id"]
    textos += [lista._sem_campos(m["texto"]) for m in dados["modelos"]]
    assert [f for t in textos for f in completador.faltas(t)] == []
    assert sum(bool(leitor.normas(t)) for t in textos) > 150


# Brief 051: os textos que só mudam na lista ---------------------------------------------------


def _so_estas_trocas(bancada: Bancada, *trocas: tuple[str, str, str, str]) -> None:
    nomes = ("elemento", "campo", "sai", "entra")
    feitas = [dict(zip(nomes, t, strict=True)) for t in trocas]
    bancada.mudar(bancada.dados / lista.TEXTOS_DA_LISTA, lambda d: d.update(trocas=feitas))


def test_a_troca_vem_antes_das_citacoes_e_nao_muda_o_catalogo(bancada: Bancada) -> None:
    bancada.aprovar(
        bancada.elemento("K90", fundamento="Regra do art. 319", subelementos="Um (art. 5º), dois")
    )
    _so_estas_trocas(
        bancada,
        ("K90", "fundamento", "art. 319", "art. 319 do CPC"),
        ("K90", "conteudo", " (art. 5º)", ""),
    )
    bancada.confirmar("art. 319 do CPC")
    antes = {c: (bancada.raiz / c).read_bytes() for c in (CATALOGO, COMPLEMENTO)}
    assert bancada.rodar() == 0
    assert bancada.do_codigo("K90")["fundamento"] == "Regra do art. 319 do CPC – Lei 13.105/2015"
    assert bancada.do_codigo("K90")["conteudo"] == "Um, dois"
    assert {c: (bancada.raiz / c).read_bytes() for c in antes} == antes
    citadas = lista.normas_da_lista(bancada.arquivos, bancada.dados)
    [norma] = [n for n, onde in citadas.items() if "K90.fundamento" in onde]
    assert norma.chave  # a conferência das normas vê o texto trocado
    assert "Aviso" not in "\n".join(bancada.tela)


def test_troca_que_nao_acha_o_texto_avisa_e_nao_derruba(bancada: Bancada) -> None:
    bancada.aprovar(bancada.elemento("K90", fundamento="Um e um"))
    _so_estas_trocas(
        bancada,
        ("K90", "fundamento", "dois", "três"),
        ("K90", "fundamento", "Um e", "Dois e"),
        ("K90", "conteudo", "e", "x"),
        ("K91", "fundamento", "x", "y"),
    )
    assert bancada.rodar() == 0
    assert "trocas de texto que não foram feitas: 3" in "\n".join(bancada.tela)
    assert bancada.do_codigo("K90")["fundamento"] == "Dois e um"
    assert bancada.do_codigo("K90")["conteudo"] == "Texto simples"
    relatorio = bancada.relatorio()
    assert 'K90, fundamento, "dois": não achei o texto' in relatorio
    assert 'K90, conteudo, "e": o texto aparece 2 vezes' in relatorio
    assert 'K91, fundamento, "x": o elemento não existe aqui' in relatorio


def test_mudar_os_textos_muda_a_versao(bancada: Bancada) -> None:
    assert bancada.rodar() == 0
    _so_estas_trocas(bancada, ("C01", "funcao", "Identificar", "Dizer"))
    bancada.mudar(CATALOGO, lambda d: d["elementos"][0].update(funcao="Identificar o juízo"))
    assert bancada.rodar() == 1 and "--nova-versao" in bancada.tela[-1]


def test_com_tudo_confirmado_nenhum_campo_do_catalogo_sai_vazio(bancada: Bancada) -> None:
    """Aceite 11, com o catálogo; os elementos aprovados pelo responsável só existem no
    computador dele, e a prova com eles está no relatório do brief."""
    fontes = lista.ler_fontes(bancada.arquivos, bancada.dados)
    trocas = json.loads((bancada.dados / lista.TEXTOS_DA_LISTA).read_text("utf-8"))["trocas"]
    assert len(trocas) == 36
    assert [x.partition(",")[0] for x in fontes.nao_trocados] == ["C37"] * 4
    citadas = lista.normas_da_lista(bancada.arquivos, bancada.dados)
    assert [n.norma for n in citadas if not n.chave] == []
    leitor = lista.Leitor(bancada.arquivos)
    montada = lista.montar(fontes, leitor, {n.chave for n in citadas})
    assert montada.retirados == [] and montada.incompletas == []


# 5: a versão ----------------------------------------------------------------------------------


def test_conteudo_novo_com_versao_velha_e_recusado(bancada: Bancada) -> None:
    assert bancada.rodar() == 0
    assert bancada.rodar("--nova-versao") == 0  # nada mudou: a versão é a mesma
    assert bancada.ultima()["versao"] == "7.1" and len(bancada.pastas()) == 2
    bancada.aprovar(bancada.elemento("K90"))
    assert bancada.rodar() == 1
    assert "7.2" in bancada.tela[-1] and "--nova-versao" in bancada.tela[-1]
    assert len(bancada.pastas()) == 2
    assert bancada.rodar("--nova-versao") == 0
    assert bancada.ultima()["versao"] == "7.2"
    versoes = json.loads((bancada.raiz / lista.VERSOES).read_text("utf-8"))["versoes"]
    assert [v["versao"] for v in versoes] == ["7.1", "7.2"]
    assert len({v["sha256"] for v in versoes}) == 2
    guardadas = list((bancada.raiz / "saida/exportacoes/.historico").glob("*.json"))
    assert len(guardadas) == 1  # a cópia de antes da 7.2


def test_so_escreve_em_exportacoes(bancada: Bancada) -> None:
    def foto() -> dict[Path, bytes]:
        return {
            p: p.read_bytes()
            for p in bancada.raiz.rglob("*")
            if p.is_file() and "exportacoes" not in p.parts
        }

    antes = foto()
    assert bancada.rodar() == 0
    assert foto() == antes
