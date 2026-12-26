"""Banco inteiro de teste (brief 054): lotes e rodada aprovada falsos, em pasta temporária."""

from __future__ import annotations

import hashlib
import json
from dataclasses import replace
from pathlib import Path
from typing import Any

from fabrica import acervo, elementos, estruturas, propagacao, revisao_fabrica
from fabrica.comum.arquivos import PastaDeLeitura
from fabrica.comum.formatos import Acrescimo, Familia, Perfil
from fabrica.conferencia.regras import MARCA
from testes.test_base import CLASSIFICACAO_PADRAO, Ambiente
from testes.test_comparacao import ficha_base

MANDADO = "Mandado de Segurança"
CRIMINAL = "EXCELENTÍSSIMO SENHOR JUIZ DA ___ VARA CRIMINAL DA COMARCA DE [CIDADE/UF]"
DA_RODADA = "r01_peticao_inicial_jec_001_v1"
FAMILIA, PERFIL = "peticao_inicial", "inicial_juizado_especial_civel"
CABECALHO = "id;lote;tipo;area;materia;tese;polo;situacao"
NORMAS = """diploma;dispositivo;fonte;data_da_consulta;o_que_diz
CPP;art. 41;https://www.planalto.gov.br/ccivil_03/decreto-lei/del3689.htm;25/12/2026;denúncia
CPP;art. 647;https://blog.exemplo.com.br/cpp;25/12/2026;habeas corpus
STJ;Súmula 479;https://www.stj.jus.br/sumulas;25/12/2026;fortuito interno
"""


def classificada(**mudar: Any) -> dict[str, Any]:
    """A classificação com os campos do brief 054; por padrão, nada de graça."""
    return {
        **CLASSIFICACAO_PADRAO,
        "depende_do_caso": True,
        "trocas": [],
        "termos_de_busca": [],
        "busca_completa": False,
        **mudar,
    }


class Lotes:
    """`~/github/pet_sint_lotes` de mentira."""

    def __init__(self, raiz: Path) -> None:
        self.raiz = raiz
        (raiz / "lote_01").mkdir(parents=True)
        (raiz / "normas_conferidas.csv").write_text(NORMAS, "utf-8-sig")
        self.linhas: list[str] = []
        self._indice()

    def _indice(self) -> None:
        texto = "\n".join([CABECALHO, *self.linhas]) + "\n"
        (self.raiz / "indice.csv").write_text(texto, "utf-8-sig")

    def por(
        self,
        id_: str,
        *trechos: tuple[str, str],
        tipo: str = MANDADO,
        area: str = "Penal",
        rito: str = "Comum",
        situacao: str = "conferida",
    ) -> Path:
        """Um par (elemento, texto) por parte; `C04 | variante: C04-x` marca a variante."""
        partes = [f"{MARCA}\n"]
        for n, (elemento, texto) in enumerate(trechos, start=1):
            partes.append(f"## Bloco {n}\n\n<!-- elemento: {elemento} -->\n{texto}\n")
        caminho = self.raiz / "lote_01" / f"{id_}.md"
        caminho.write_text("\n".join(partes), "utf-8")
        ficha = {
            "id": id_,
            "tipo": tipo,
            "area": area,
            "materia": "matéria",
            "tese": "tese",
            "rito": rito,
            "polo": "autor",
            "situacao_de_fato": "Situação inventada.",
        }
        caminho.with_suffix(".json").write_text(json.dumps(ficha, ensure_ascii=False), "utf-8")
        self.linhas.append(f"{id_};01;{tipo};{area};matéria;tese;autor;{situacao}")
        self._indice()
        return caminho


def ligar(amb: Ambiente, lotes: Path) -> None:
    amb.servicos = replace(amb.servicos, lotes=PastaDeLeitura(lotes))


def com_lotes(amb: Ambiente) -> Lotes:
    lotes = Lotes(amb.raiz.parent / "lotes")
    ligar(amb, lotes.raiz)
    return lotes


def aprovar_rodada(amb: Ambiente, publicada: bool = True, **textos: str) -> Path:
    """Uma petição da rodada `r01`, aprovada e, se `publicada`, no pacote. `textos` põe um
    texto no primeiro bloco do elemento; os outros blocos têm um texto só deles."""
    tipo = "peticao_inicial_jec"
    lidos = amb.arquivos
    familia = lidos.ler_json(f"dados/estruturas/familias/{FAMILIA}.json", Familia)
    perfil = lidos.ler_json(f"dados/estruturas/perfis/{PERFIL}.json", Perfil)
    acrescimo = lidos.ler_json(f"dados/estruturas/acrescimos/{tipo}.json", Acrescimo)
    montada = estruturas.montar(tipo, familia, perfil, acrescimo)
    lidos.gravar_json(f"{estruturas.PASTA}/{tipo}_estrutura.json", montada)
    ref = DA_RODADA.rsplit("_", 1)[0]
    lidos.gravar_json(f"saida/fichas/{ref}.json", ficha_base().model_copy(update={"id": ref}))
    mapa_tipo = elementos.mapa_do_tipo(elementos.ler_mapa(lidos), tipo)
    partes, faltam = [f"{MARCA}\n"], dict(textos)
    for bloco in montada.blocos:
        codigo = revisao_fabrica.codigo_do_bloco(bloco.titulo, montada, mapa_tipo)
        texto = faltam.pop(codigo, f"Texto do bloco {bloco.nome}.")
        partes.append(f"## {bloco.titulo}\n\n{texto}\n")
    assert faltam == {}, "elemento que o tipo não tem"
    texto = "\n".join(partes)
    aprovada = f"saida/aprovadas/{DA_RODADA}.md"
    lidos.gravar_texto(aprovada, texto)
    if publicada:
        lidos.gravar_texto(f"saida/pacotes/{tipo}/{DA_RODADA}.md", texto)
    return amb.raiz / aprovada


def impressoes(*pastas: Path) -> dict[str, str]:
    return {
        str(c): hashlib.sha256(c.read_bytes()).hexdigest()
        for pasta in pastas
        for c in sorted(pasta.rglob("*"))
        if c.is_file()
    }


def texto_atual(amb: Ambiente, id_: str) -> str:
    return acervo.versao_atual(id_, amb.servicos)


def situacoes(amb: Ambiente, causa: str) -> dict[str, list[tuple[str, str]]]:
    """Petição → (situação, camada) de cada trecho em que a causa mexeu ou olhou."""
    lidas: dict[str, list[tuple[str, str]]] = {}
    for c, itens in propagacao.resultado(amb.servicos):
        if c.id == causa:
            for i in itens:
                lidas.setdefault(i.peticao, []).append((i.situacao, i.camada))
    return lidas
