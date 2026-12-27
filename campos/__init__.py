"""Campos com nome no lugar dos dados do caso, e o resumo para busca (brief 060).

O texto do banco não muda. Quem consome usa duas funções:

    mapa_atual(id)            o mapa da versão atual da petição, ou por que não há
    texto_para_o_agente(id)   o texto com os campos no lugar dos dados, ou por que não há

Cada chamada lê o banco de novo. Para muitas petições, abra uma `Consulta` e chame as mesmas
funções nela.
"""

from __future__ import annotations

from pathlib import Path

from campos.api import Andamento, Registro
from campos.candidatos import Buscador
from campos.equivalencias import que_dependem
from campos.formatos import Candidato, Mapa, SemMapa, ler_config
from campos.mapa import Peticao, ler_banco, nas_posicoes_novas, texto_com_campos
from fabrica.conferencia import citacoes
from fabrica.estado import Servicos

__all__ = ["Consulta", "Mapa", "SemMapa", "mapa_atual", "texto_para_o_agente"]

RAIZ = Path(__file__).resolve().parents[1]


def _servicos() -> Servicos:
    from fabrica.__main__ import montar_servicos

    return montar_servicos(RAIZ)


class Consulta:
    """O banco e os mapas, lidos uma vez. Não grava nada."""

    def __init__(self, servicos: Servicos | None = None) -> None:
        self.servicos = servicos or _servicos()
        self.registro = Registro(self.servicos.arquivos.raiz)
        self.peticoes, self.avisos = ler_banco(self.servicos)
        self.buscador = Buscador(ler_config().unidades, citacoes.normas(self.servicos.arquivos))
        self.equivalencias = {e.campo: e for e in self.registro.equivalencias()}
        self.mapas: dict[str, list[Mapa]] = {}
        for m in self.registro.mapas():
            self.mapas.setdefault(m.id, []).append(m)
        self._candidatos: dict[str, list[Candidato]] = {}

    def candidatos(self, p: Peticao) -> list[Candidato]:
        if p.id not in self._candidatos:
            self._candidatos[p.id] = self.buscador.achar(p.texto)
        return self._candidatos[p.id]

    def dependem(self, p: Peticao) -> list[str]:
        return que_dependem(p.nomes, self.equivalencias.values())

    def da_versao(self, p: Peticao) -> Mapa | None:
        """O mapa gravado para este texto ou, se os números não mudaram, o de antes da
        correção com as posições novas. Mapa de outra regra dos candidatos não serve."""
        feitos = [m for m in self.mapas.get(p.id, []) if m.regra == self.buscador.regra]
        for m in reversed(feitos):
            if m.sha256 == p.sha256:
                return m
        for m in reversed(feitos):
            novo = nas_posicoes_novas(m, p.versao, p.texto, self.candidatos(p), self.dependem(p))
            if novo is not None:
                return novo
        return None

    def pendencias(self) -> dict[tuple[str, str], str]:
        """(petição ou nome, impressão do texto) → por que a resposta não serviu, quando ela já
        voltou duas vezes."""
        ruins = {}
        for (tarefa, id_, sha256), tentativas in Andamento(self.registro).tentativas().items():
            if not tarefa.startswith("amostra") and len(tentativas) > 1:
                if motivo := tentativas[-1].desfecho.motivo:
                    ruins[(id_, sha256)] = motivo
        return ruins

    def mapa_atual(self, id_: str) -> Mapa | SemMapa:
        p = self.peticoes.get(id_)
        if p is None:
            return SemMapa(id=id_, motivo=f"{id_} não está no banco")
        if (mapa := self.da_versao(p)) is not None:
            return mapa
        if motivo := self.pendencias().get((id_, p.sha256)):
            return SemMapa(id=id_, motivo=f"{id_} está pendente: {motivo}")
        if id_ in self.mapas:
            return SemMapa(id=id_, motivo=f"{id_} mudou depois do mapa e espera um novo")
        return SemMapa(id=id_, motivo=f"{id_} ainda não tem mapa")

    def texto_para_o_agente(self, id_: str) -> str | SemMapa:
        mapa = self.mapa_atual(id_)
        if isinstance(mapa, SemMapa):
            return mapa
        return texto_com_campos(self.peticoes[id_].texto, mapa)


def mapa_atual(id_: str, servicos: Servicos | None = None) -> Mapa | SemMapa:
    return Consulta(servicos).mapa_atual(id_)


def texto_para_o_agente(id_: str, servicos: Servicos | None = None) -> str | SemMapa:
    return Consulta(servicos).texto_para_o_agente(id_)
