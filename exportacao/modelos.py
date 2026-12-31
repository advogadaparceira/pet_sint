"""Os modelos dos componentes formais, e qual vale para cada um (brief 050, seção 3).

Os textos são os da proposta 4.1, em `dados/modelos_formais.json`. Modelo novo entra ali, sem
mudar programa. `rito`, `parte` e `variante`, no arquivo, dizem quando o modelo serve, e não
saem na lista. Na dúvida, não há modelo: nunca se escolhe um parecido.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from pydantic import ValidationError

from fabrica.comum.formatos import CodigoElemento, Modelo

DADOS = Path(__file__).resolve().parent / "dados"
MODELOS = "modelos_formais.json"
CAMPO = re.compile(r"\[[^\]\n]+\]")


class ErroDosModelos(Exception):
    """Arquivo de modelos fora do formato, ou com id repetido."""


class ModeloFormal(Modelo):
    id: str
    codigo: CodigoElemento
    quando: str
    geral: bool
    tipos: list[str]  # os rótulos completos
    texto: str
    rito: str | None = None  # a palavra que o rito da petição traz
    parte: str | None = None  # o marcador da parte que fala, o primeiro do trecho
    variante: str | None = None

    @property
    def campos(self) -> list[str]:
        """Os trechos entre colchetes, na ordem, sem repetir."""
        return list(dict.fromkeys(CAMPO.findall(self.texto)))


class ModelosFormais(Modelo):
    versao: str
    origem: str
    modelos: list[ModeloFormal]


@dataclass(frozen=True)
class SemModelo:
    motivo: str


def ler_modelos(pasta: Path = DADOS) -> list[ModeloFormal]:
    try:
        lidos = ModelosFormais.model_validate_json((pasta / MODELOS).read_text("utf-8")).modelos
    except (OSError, ValidationError) as erro:
        raise ErroDosModelos(f"{MODELOS}: {erro}") from erro
    ids = [m.id for m in lidos]
    repetidos = sorted({i for i in ids if ids.count(i) > 1})
    if repetidos:
        raise ErroDosModelos(f"{MODELOS}: id repetido: {', '.join(repetidos)}")
    return lidos


def _quem_fala(texto: str, partes: Sequence[str]) -> str | None:
    """O primeiro dos marcadores de parte que aparece no texto do componente."""
    achados = [(texto.index(p), p) for p in partes if p in texto]
    return min(achados)[1] if achados else None


def modelo_do_componente(
    codigo: str,
    *,
    tipo: str,
    modelos: Sequence[ModeloFormal],
    rito: str = "",
    variante: str | None = None,
    texto: str = "",
) -> ModeloFormal | SemModelo:
    """O modelo do componente `codigo` de uma petição do `tipo` (rótulo completo). `texto` é o
    do componente. O modelo que diz o rito vale pelo rito; os outros, pelo tipo."""
    do_codigo = [m for m in modelos if m.codigo == codigo]
    fala = _quem_fala(texto, sorted({m.parte for m in do_codigo if m.parte}))
    rito_liso = rito.lower()

    def serve(m: ModeloFormal) -> bool:
        if m.geral:
            return False
        if m.rito is not None:
            return m.rito in rito_liso
        return (
            tipo in m.tipos
            and (m.parte is None or m.parte == fala)
            and (m.variante is None or m.variante == variante)
        )

    achados = [m for m in do_codigo if serve(m)] or [m for m in do_codigo if m.geral]
    if len(achados) == 1:
        return achados[0]
    if achados:
        return SemModelo(f"{codigo}: mais de um modelo serve: {', '.join(m.id for m in achados)}")
    if not do_codigo:
        return SemModelo(f"{codigo}: a lista não tem modelo deste componente")
    faltou = []
    if any(m.parte for m in do_codigo) and fala is None:
        faltou.append("o texto não diz qual parte fala")
    if any(m.variante for m in do_codigo) and variante is None:
        faltou.append("o componente está sem variante")
    motivo = "; ".join(faltou) or f"nenhum modelo serve a “{tipo}”, e não há modelo geral"
    return SemModelo(f"{codigo}: {motivo}")
