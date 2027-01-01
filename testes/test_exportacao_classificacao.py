"""Teste de aceite do brief 051, seções 3 e 4: a classificação e o comando, com modelo e
porteiro falsos, em pasta temporária."""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from exportacao import __main__ as comando
from exportacao import classificacao as cl
from exportacao.componentes import ler_grupos
from fabrica import acervo
from fabrica.conferencia.regras import MARCA
from testes.apoio_acervo import Lotes, com_lotes
from testes.test_base import Ambiente
from testes.test_modelo_local import SEM_FILA, Porteiro

PERGUNTAS = cl.ler_perguntas()
DIGEST = PERGUNTAS.config.modelo.digest
SEMENTE = PERGUNTAS.config.opcoes.seed
AREA = {"legal_category_2": "consumidor", "legal_category_3": "vicio", "confidence": 0.9}
ASSUNTO = {"descriptor": "troca_do_produto", "confidence": 0.8}
FATOS = "A loja {n} não trocou o aparelho."


class Ollama:
    """O HTTP falso. `ao_pedir` recebe a pergunta, o parágrafo e a semente, e pode dar outra
    resposta (texto ou o corpo inteiro) ou levantar um erro."""

    def __init__(self, porteiro: Porteiro) -> None:
        self.porteiro = porteiro
        self.pedidos: list[tuple[str, str, int]] = []
        self.corpos: list[dict[str, Any]] = []
        self.digest = f"sha256:{DIGEST}"
        self.consultas = 0
        self.ao_pedir: Callable[[str, str, int], Any] = lambda oque, texto, semente: None

    def tags(self, url: str) -> dict[str, Any]:
        assert self.porteiro.aberta
        self.consultas += 1
        return {"models": [{"name": "gemma4:12b-mlx", "digest": self.digest}]}

    def __call__(self, url: str, corpo: dict[str, Any]) -> dict[str, Any]:
        assert self.porteiro.aberta, "pedido sem a vez"
        assert url == "http://127.0.0.1:11434/api/chat"
        [mensagem] = corpo["messages"]
        pedido = mensagem["content"]
        oque = "area" if '"legal_category_2"' in pedido else "assunto"
        texto = pedido.split("PARÁGRAFO:\n")[1].rsplit("\n\nFormato de resposta:", 1)[0]
        semente = corpo["options"]["seed"]
        self.pedidos.append((oque, texto, semente))
        self.corpos.append(corpo)
        resposta = self.ao_pedir(oque, texto, semente)
        if isinstance(resposta, dict):
            return resposta
        conteudo = resposta or json.dumps(AREA if oque == "area" else ASSUNTO)
        return {"message": {"content": conteudo}, "done_reason": "stop", "prompt_eval_count": 900}


class Bancada:
    def __init__(self, tmp_path: Path) -> None:
        self.amb = Ambiente(tmp_path)
        self.lotes: Lotes = com_lotes(self.amb)
        self.porteiro = Porteiro()
        self.ollama = Ollama(self.porteiro)
        self.agora = 0.0
        self.tela: list[str] = []
        self.resposta = "s"
        self.perguntado: list[str] = []

    def _cronometro(self) -> float:
        self.agora += 1.5
        return self.agora

    def _perguntar(self, texto: str) -> str:
        self.perguntado.append(texto)
        return self.resposta

    def rodar(self, *argumentos: str) -> int:
        self.tela.clear()
        maquina = cl.Maquina(self.porteiro, self.ollama, self.ollama.tags, self._cronometro)
        return comando.executar(
            ["classificar", "--de", "lotes", *argumentos],
            self.amb.arquivos,
            self.tela.append,
            servicos=self.amb.servicos,
            maquina=maquina,
            perguntar=self._perguntar,
        )

    @property
    def visto(self) -> str:
        return "\n".join(self.tela)

    def linhas(self) -> list[dict[str, Any]]:
        texto = (self.amb.raiz / cl.RESPOSTAS).read_text("utf-8")
        return [json.loads(x) for x in texto.splitlines()]

    def da_peticao(self, id_: str) -> cl.DaPeticao:
        arquivos = self.amb.arquivos
        p = acervo.ler(self.amb.servicos).peticoes[id_]
        return cl.da_peticao(p, ler_grupos(arquivos), PERGUNTAS, cl.Respostas(arquivos))

    def quantas(self, n: int) -> None:
        """`n` petições com o mesmo endereçamento e um texto só delas: n + 2 textos."""
        for i in range(n):
            self.lotes.por(f"L01_{i:02d}", ("C01", "AO JUÍZO"), ("C11", FATOS.format(n=i)))


@pytest.fixture
def bancada(tmp_path: Path) -> Bancada:
    return Bancada(tmp_path)


# Os valores e os pedidos ----------------------------------------------------------------------


def test_os_valores_e_os_pedidos_sao_os_do_pandora_96() -> None:
    assert PERGUNTAS.config.modelo.nome == "gemma4:12b-mlx"
    assert DIGEST == "ded7a27350032202d9e9b2a6071e8aa89959ab156771b5228f30863c741c4970"
    assert PERGUNTAS.config.opcoes.model_dump() == {
        **{"num_ctx": 8192, "temperature": 0.0, "seed": 20261204},
        **{"num_predict": 1024, "think": False},
    }
    assert {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in cl.INSTRUCOES.iterdir()
    } == {
        "m03_class_v002.txt": "8e9e3912087e5e2eea74859f67b85797ec752620f2a14c85c3939a87449b06d0",
        "m03_element_v002.txt": "d58e08b4decdd7bac4764c75e9dd749a00b69317a068c99c183e629a3957a6f2",
    }
    assert len(PERGUNTAS.areas) == len(set(PERGUNTAS.areas)) == 46


def test_o_paragrafo_entra_inteiro_e_as_chaves_dele_ficam(bancada: Bancada) -> None:
    texto = 'O contrato diz {allowed_domains} e {paragraph_text}, \\1 e {"x": 1}.'
    bancada.lotes.por("L01_01", ("C11", texto))
    assert bancada.rodar() == 0, bancada.visto
    da_area = [c for c in bancada.ollama.corpos if texto in c["messages"][0]["content"]]
    assert len(da_area) == 2
    pedido = da_area[0]["messages"][0]["content"]
    assert pedido.count("{allowed_domains}") == pedido.count("{paragraph_text}") == 1
    assert f"\n{', '.join(sorted(PERGUNTAS.areas))}\n" in pedido
    assert {k: v for k, v in da_area[0].items() if k != "messages"} == {
        **{"model": "gemma4:12b-mlx", "stream": False, "think": False},
        "options": {"num_ctx": 8192, "temperature": 0.0, "seed": SEMENTE, "num_predict": 1024},
    }


# As respostas ---------------------------------------------------------------------------------


def test_a_area_sai_como_na_lista_e_a_etiqueta_fica_pronta(bancada: Bancada) -> None:
    bancada.lotes.por("L01_01", ("C11", "Fatos."), ("sem_codigo", "Sem código."))
    bancada.ollama.ao_pedir = lambda oque, texto, semente: (
        json.dumps({**AREA, "legal_category_2": " Processo_Civil "}) if oque == "area" else None
    )
    antes = bancada.da_peticao("L01_01")
    assert antes.prontos == [] and len(antes.faltam) == 3
    assert {f.motivo for f in antes.faltam} == {cl.FALTA_PERGUNTAR}
    assert bancada.rodar() == 0
    feita = bancada.da_peticao("L01_01")
    assert feita.faltam == [] and len(feita.prontos) == 3  # o sem código também
    assert feita.prontos[1].model_dump() == {
        **{"inicio": feita.prontos[1].inicio, "fim": feita.prontos[1].fim},
        "etiqueta": {
            "estrutural": {"document_subtype": "mandado_de_seguranca"},
            "teorico": {"legal_category_2": "processo_civil", "legal_category_3": "vicio"},
            "factual": {"descriptor": "troca_do_produto"},
        },
        "confianca": {"area": 0.9, "assunto": 0.8},
    }


def test_a_classificacao_a_mao_so_vale_sem_resposta_boa(bancada: Bancada) -> None:
    """Brief 052, seção 2.2: pela chave do texto, com a origem."""
    bancada.lotes.por("L01_01", ("C11", "Fatos."))
    a_mao = cl.ClassificacaoAMao(
        origem="teste",
        confianca=0.8,
        paragrafos=[
            cl.ParagrafoAMao(
                chave=hashlib.sha256(texto.encode("utf-8")).hexdigest()[:16],
                legal_category_2="penal",
                legal_category_3="roubo",
                descriptor="fatos",
            )
            for texto in (MARCA, "## Bloco 1\n\nFatos.")
        ],
    )

    def feita() -> cl.DaPeticao:
        p = acervo.ler(bancada.amb.servicos).peticoes["L01_01"]
        grupos = ler_grupos(bancada.amb.arquivos)
        respostas = cl.Respostas(bancada.amb.arquivos)
        return cl.da_peticao(p, grupos, PERGUNTAS, respostas, a_mao)

    assert len(bancada.da_peticao("L01_01").faltam) == 2  # sem a tabela
    assert feita().faltam == []
    for pronto in feita().prontos:
        assert (pronto.origem, pronto.confianca.area) == ("teste", 0.8)
        assert pronto.etiqueta.teorico.legal_category_2 == "penal"
    assert bancada.rodar() == 0
    assert [x.origem for x in feita().prontos] == [None, None]
    assert "origem" not in feita().prontos[1].model_dump()


@pytest.mark.parametrize(
    ("tipo", "curto"),
    [
        ("Petição Inicial em Juizado Especial Cível", "peticao_inicial_jec"),
        ("Embargos de Declaração", "embargos_declaracao"),
        ("manifestacao_ar_negativo", "manifestacao_ar_negativo"),
        ("Mandado de Segurança", "mandado_de_seguranca"),
        ("Contestação  à Reconvenção", "contestacao_a_reconvencao"),
    ],
)
def test_tipo_do_paragrafo(tipo: str, curto: str) -> None:
    assert cl.tipo_do_paragrafo(tipo) == curto


@pytest.mark.parametrize(
    ("oque", "ruim", "motivo"),
    [
        ("area", json.dumps({**AREA, "legal_category_2": "direito_lunar"}), "direito_lunar"),
        ("area", '{"legal_category_2": "consumidor"', "JSON"),
        ("area", json.dumps({**AREA, "confidence": 1.2}), "confidence"),
        ("area", json.dumps({**AREA, "legal_category_3": " "}), "legal_category_3"),
        ("assunto", json.dumps({**ASSUNTO, "confidence": 1.2}), "confidence"),
        ("assunto", "Não sei.", "JSON"),
        ("assunto", {"message": {"content": "{"}, "done_reason": "length"}, "cortada"),
        ("assunto", {"message": {"content": " "}, "done_reason": "stop"}, "vazia"),
        ("area", {"message": {"content": "{}"}, "prompt_eval_count": 8100}, "janela"),
    ],
)
def test_resposta_ruim_tem_tres_tentativas_e_depois_falhou(
    bancada: Bancada, oque: str, ruim: Any, motivo: str
) -> None:
    """Aceite 5."""
    bancada.quantas(1)
    alvo = f"## Bloco 2\n\n{FATOS.format(n=0)}"
    bancada.ollama.ao_pedir = lambda o, texto, semente: ruim if (o, texto) == (oque, alvo) else None
    assert bancada.rodar() == 0
    feitos = [s for o, t, s in bancada.ollama.pedidos if (o, t) == (oque, alvo)]
    assert feitos == [SEMENTE, SEMENTE + 1, SEMENTE + 2]
    [falhou] = [x for x in bancada.linhas() if x["situacao"] == "falhou"]
    assert motivo in falhou["motivo"] and falhou["assunto"] is None
    assert "Falharam: 1" in bancada.visto and "--refazer-falhas" in bancada.visto
    feita = bancada.da_peticao("L01_00")
    assert feita.prontos == [] and motivo in feita.faltam[0].motivo and len(feita.faltam) == 1
    # Sem a opção, o que falhou não é perguntado de novo.
    bancada.ollama.pedidos.clear()
    assert bancada.rodar() == 0 and bancada.ollama.pedidos == []
    # Com ela, só ele, com sementes que ainda não foram usadas.
    bancada.ollama.ao_pedir = lambda o, texto, semente: None
    assert bancada.rodar("--refazer-falhas") == 0
    assert bancada.ollama.pedidos == [
        ("area", alvo, SEMENTE + 3),
        ("assunto", alvo, SEMENTE + 3),
    ]
    assert bancada.da_peticao("L01_00").faltam == []


def test_a_segunda_tentativa_que_serve_vale(bancada: Bancada) -> None:
    bancada.quantas(1)
    bancada.ollama.ao_pedir = lambda oque, texto, semente: "{" if semente == SEMENTE else None
    assert bancada.rodar() == 0
    assert {x["situacao"] for x in bancada.linhas()} == {"ok"}
    assert len(bancada.ollama.pedidos) == 3 * 4


def test_ollama_que_cai_para_o_comando_e_nao_marca_falha(bancada: Bancada) -> None:
    bancada.quantas(3)

    def cair(oque: str, texto: str, semente: int) -> None:
        if "loja 1" in texto:
            raise ConnectionError("caiu")

    bancada.ollama.ao_pedir = cair
    assert bancada.rodar() == 1
    assert "o Ollama não respondeu" in bancada.visto and "--de lotes" in bancada.visto
    assert {x["situacao"] for x in bancada.linhas()} == {"ok"}
    assert bancada.porteiro.devolvidas == 1 and not bancada.porteiro.aberta


# Sem repetição --------------------------------------------------------------------------------


def test_paragrafo_repetido_gera_um_so_par(bancada: Bancada) -> None:
    """Aceite 6."""
    bancada.quantas(3)
    bancada.lotes.por("L01_90", ("C11", FATOS.format(n=7)))
    bancada.lotes.por("L01_91", ("C11", FATOS.format(n=7)))
    assert bancada.rodar() == 0
    # A marca, o endereçamento, os três textos próprios e o que duas petições repetem.
    assert Counter(o for o, _, _ in bancada.ollama.pedidos) == {"area": 6, "assunto": 6}
    assert len(bancada.linhas()) == 6
    assert bancada.rodar() == 0
    assert len(bancada.ollama.pedidos) == 12 and bancada.ollama.consultas == 1


@pytest.mark.parametrize(
    "mudar",
    [
        lambda p: replace(p, pedido_de_area=p.pedido_de_area + " "),
        lambda p: replace(p, pedido_de_assunto=p.pedido_de_assunto + " "),
        lambda p: replace(p, areas=p.areas[1:]),
        lambda p: replace(p, config=_com(p.config, "modelo", digest="0" * 64)),
        lambda p: replace(p, config=_com(p.config, "opcoes", temperature=0.1)),
        lambda p: replace(p, config=_com(p.config, "opcoes", num_ctx=4096)),
        lambda p: replace(p, config=_com(p.config, "opcoes", seed=1)),
    ],
)
def test_mudanca_no_que_vai_ao_modelo_gera_par_novo(
    mudar: Callable[[cl.Perguntas], cl.Perguntas],
) -> None:
    """Aceite 6."""
    assert PERGUNTAS.chave("Texto.") == cl.ler_perguntas().chave("Texto.")
    assert mudar(PERGUNTAS).chave("Texto.") != PERGUNTAS.chave("Texto.")


def _com(config: cl.Config, parte: str, **valores: Any) -> cl.Config:
    return config.model_copy(update={parte: getattr(config, parte).model_copy(update=valores)})


# A vez do porteiro ----------------------------------------------------------------------------


@pytest.mark.parametrize("resposta", ["outro_modelo_na_memoria", SEM_FILA])
def test_sem_a_vez_nada_sai(bancada: Bancada, resposta: str) -> None:
    """Aceite 7."""
    bancada.quantas(2)
    bancada.porteiro.sempre = resposta
    assert bancada.rodar() == 1
    assert bancada.ollama.pedidos == [] and bancada.ollama.consultas == 0
    assert "porteiro" in bancada.visto and "Para continuar" in bancada.visto
    # Sem a fila não há vez a devolver, e a saída do cliente mandaria um pedido ao Ollama.
    assert bancada.porteiro.devolvidas == 0
    [pedido] = bancada.porteiro.pedidos
    assert pedido == {
        **{"modelo": "gemma4:12b-mlx", "porta": 11434, "projeto": "pet_sint", "esperar_s": 900}
    }


def test_vez_pedida_de_volta_devolve_espera_e_continua(bancada: Bancada) -> None:
    """Aceite 7."""
    bancada.quantas(4)
    bancada.porteiro.devolver_apos = [2]
    assert bancada.rodar() == 0
    assert len(bancada.porteiro.pedidos) == bancada.porteiro.devolvidas == 2
    assert len(bancada.ollama.pedidos) == len(set(bancada.ollama.pedidos)) == 12
    assert bancada.ollama.consultas == 1


def test_vez_que_nao_volta_para_e_diz_como_continuar(bancada: Bancada) -> None:
    bancada.quantas(4)
    bancada.porteiro.devolver_apos = [2]
    bancada.porteiro.respostas = ["concedida", "fila_cheia"]
    assert bancada.rodar() == 1
    assert "a vez não voltou em 15 minutos" in bancada.visto
    assert "uv run python -m exportacao classificar --de lotes" in bancada.visto
    assert len(bancada.linhas()) == 2
    assert bancada.rodar() == 0
    assert len(bancada.ollama.pedidos) == len(set(bancada.ollama.pedidos)) == 12


def test_digest_diferente_nao_pergunta_nada(bancada: Bancada) -> None:
    bancada.quantas(1)
    bancada.ollama.digest = "sha256:outro"
    assert bancada.rodar() == 1
    assert "digest" in bancada.visto and bancada.ollama.pedidos == []
    assert bancada.porteiro.devolvidas == 1


# A interrupção --------------------------------------------------------------------------------


def test_ctrl_c_entre_as_duas_perguntas(bancada: Bancada) -> None:
    """Aceite 8."""
    bancada.quantas(3)

    def parar(oque: str, texto: str, semente: int) -> None:
        if oque == "assunto" and len(bancada.ollama.pedidos) == 6:
            raise KeyboardInterrupt

    bancada.ollama.ao_pedir = parar
    assert bancada.rodar() == 1
    assert bancada.porteiro.devolvidas == 1 and "Para continuar" in bancada.visto
    assert len(bancada.linhas()) == 2
    bancada.ollama.ao_pedir = lambda oque, texto, semente: None
    assert bancada.rodar() == 0
    assert len(bancada.linhas()) == 5
    repetidos = [p for p, n in Counter(bancada.ollama.pedidos).items() if n > 1]
    assert len({texto for _, texto, _ in repetidos}) == 1  # só o que estava em andamento


def test_queda_no_meio_da_gravacao(bancada: Bancada) -> None:
    """Aceite 8: a linha cortada, até no meio de uma letra, é ignorada e refeita."""
    bancada.quantas(2)
    assert bancada.rodar() == 0
    arquivo = bancada.amb.raiz / cl.RESPOSTAS
    inteiro = arquivo.read_bytes()
    ultima = inteiro.rstrip(b"\n").rpartition(b"\n")[0] + b"\n"
    arquivo.write_bytes(ultima + '{"chave": "x", "motivo": "ã'.encode()[:-1])
    bancada.ollama.pedidos.clear()
    assert bancada.rodar() == 0
    assert len(bancada.ollama.pedidos) == 2 and len(bancada.linhas()) == 4
    assert arquivo.read_bytes().startswith(ultima)


# O comando ------------------------------------------------------------------------------------


def test_so_contar_nao_pede_a_vez(bancada: Bancada) -> None:
    bancada.quantas(3)
    bancada.lotes.por("L01_90", ("sem_codigo", "Outro."))
    assert bancada.rodar("--so-contar") == 0
    assert bancada.porteiro.pedidos == [] and bancada.perguntado == []
    assert bancada.tela[0] == (
        "Lotes: 4 petições, 11 componentes, 11 parágrafos, 6 textos diferentes."
    )
    assert "Faltam: 6, com 12 perguntas. Trechos sem código: 1." in bancada.tela[1]
    assert bancada.rodar() == 0
    assert bancada.rodar("--so-contar") == 0
    assert "Já têm resposta: 6. Falharam: 0. Faltam: 0" in bancada.visto
    assert bancada.rodar("--so-contar", "--de", "todas") == 0
    assert [x.split(":")[0] for x in bancada.tela[::2]] == ["Base", "Lotes", "Rodadas", "Todas"]


def test_pergunta_antes_mostra_a_previsao_e_o_andamento(bancada: Bancada) -> None:
    bancada.quantas(3)
    bancada.resposta = "n"
    assert bancada.rodar() == 0
    assert bancada.perguntado == ["Seguir? (s/n) "] and bancada.porteiro.pedidos == []
    assert "Tempo previsto" not in bancada.visto
    bancada.resposta = "s"
    assert bancada.rodar() == 0
    for i in range(3, 60):
        bancada.lotes.por(f"L01_{i:02d}", ("C11", FATOS.format(n=i)))
    assert bancada.rodar() == 0
    assert "Vou classificar 57 parágrafos. Tempo previsto: cerca de 1 min." in bancada.visto
    assert [x for x in bancada.tela if x.startswith("50 de 57. Falta ")]
    assert not [x for x in bancada.tela if x.startswith("57 de 57")]


def _variadas(bancada: Bancada) -> None:
    n = 0
    for tipo in ("Mandado de Segurança", "Contestação", "Agravo de Instrumento"):
        for area in ("Penal", "Consumidor"):
            for _ in range(4):
                formais = [("C01", f"AO JUÍZO {n}"), ("C08", f"ADVOGADO {n}")]
                proprios = [("C11", FATOS.format(n=n)), ("C12", f"Direito {n}.")]
                bancada.lotes.por(f"L01_{n:02d}", *formais, *proprios, tipo=tipo, area=area)
                n += 1


def test_amostra_variada_repetivel_e_com_poucos_formais(bancada: Bancada) -> None:
    """Aceite 9."""
    _variadas(bancada)
    assert bancada.rodar("--amostra", "15") == 0, bancada.visto
    assert bancada.perguntado == []  # só sem `--amostra` ele pergunta
    [primeira] = (bancada.amb.raiz / cl.CLASSIFICACAO).glob("amostra_*.md")
    texto = primeira.read_text("utf-8")
    codigos = re.findall(r"^## \d+\. (\w+), (.+)$", texto, re.M)
    assert len(codigos) == 15
    assert sum(c in ("C01", "C08") or c.startswith("Marca") for _, c in codigos) == 3
    tipos = Counter(re.findall(r"^- Tipo da petição: (.+)$", texto, re.M))
    assert len(tipos) == 3 and min(tipos.values()) >= 4
    assert Counter(re.findall(r"^- Área da ficha: (.+)$", texto, re.M)).keys() == {
        *("Penal", "Consumidor")
    }
    assert "- Área do parágrafo: consumidor; subárea: vicio; confiança: 0,90" in texto
    assert "- Assunto: troca_do_produto; confiança: 0,80" in texto
    assert "Tempo médio: 1,5 segundos" in texto and "- Tempo: 1,5 s" in texto
    diferentes = 24 * 4 + 1
    assert f"| Lotes | {diferentes - 15} | cerca de 2 min |" in texto
    assert "| Base | 0 | nada a fazer |" in texto
    feitos = len(bancada.ollama.pedidos)
    assert feitos == 30
    # De novo: a mesma, sem pergunta nova. E o que ela classificou vale para depois.
    assert bancada.rodar("--amostra", "15") == 0
    assert len(bancada.ollama.pedidos) == feitos
    segunda = max((bancada.amb.raiz / cl.CLASSIFICACAO).glob("amostra_*.md"))
    assert segunda != primeira and segunda.read_text("utf-8") == texto
    assert bancada.rodar() == 0
    assert len(bancada.ollama.pedidos) == 2 * diferentes


def test_amostra_maior_que_o_banco_ainda_respeita_o_quinto(bancada: Bancada) -> None:
    bancada.quantas(4)
    assert bancada.rodar("--amostra", "50") == 0
    assert "Classificados agora: 5." in bancada.visto  # quatro próprios e um formal


@pytest.mark.parametrize("ruim", [("--amostra", "0"), ("--amostra", "x"), ("--de", "ensaios")])
def test_opcao_errada(bancada: Bancada, ruim: tuple[str, str]) -> None:
    with pytest.raises(SystemExit):
        bancada.rodar(*ruim)
    assert bancada.porteiro.pedidos == []
