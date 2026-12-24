"""As marcas que separam o material de trabalho da instrução (brief 042, parte d).

A peça, a ficha, o motivo e o trecho da tabela são textos que um modelo lê e que outro
modelo escreveu. Vão entre marcas, postas na hora do envio pelos dois clientes, para que
uma ordem escrita dentro deles seja lida como texto do documento. O código da marca sai do
próprio texto: ele não tem como trazer a sua marca, e o mesmo pedido gera sempre o mesmo
envio. O pedido gravado em `saida/pedidos/` fica sem marcas.
"""

from __future__ import annotations

import hashlib

from fabrica.comum.formatos import ParteDoPedido

ABRE = "<<<MATERIAL"
FECHA = "<<<FIM"
CARACTERES_DO_CODIGO = 12
# O que o modelo tem de cumprir. Toda outra parte, inclusive uma nova, vai entre marcas.
FORA_DAS_MARCAS = frozenset({"instrucoes", "estrutura"})


def texto_da_parte(parte: ParteDoPedido) -> str:
    """O texto da parte como vai ao modelo, sem mudar uma letra do original."""
    if parte.nome in FORA_DAS_MARCAS:
        return parte.texto
    resumo = hashlib.sha256(parte.texto.encode("utf-8")).hexdigest()
    marca = f"{parte.nome} {resumo[:CARACTERES_DO_CODIGO]}"
    return f"{ABRE} {marca}>>>\n{parte.texto}\n{FECHA} {marca}>>>"


def tem_marca(resposta: str) -> bool:
    """A resposta que copia uma marca é "fora do formato": a marca não entra em rascunho."""
    return ABRE in resposta or FECHA in resposta
