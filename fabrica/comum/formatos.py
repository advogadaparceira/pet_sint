"""Todos os contratos de dados da fábrica (ARQUITETURA §3 e Anexos A a E).

Cada modelo é estrito: campo faltando, campo a mais e tipo errado são recusados.
Dinheiro em centavos, inteiro; datas ano-mês-dia; horários com fuso.
Os mesmos modelos geram o esquema JSON das respostas estruturadas
(`esquema_resposta`).
"""

from __future__ import annotations

import datetime
from typing import Annotated, Any, Literal

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    RootModel,
    model_validator,
)


class Modelo(BaseModel):
    """Base de todos os contratos: estrito, sem campo a mais e imutável."""

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


# ---------------------------------------------------------------------------
# Listas fechadas (valores exatos dos canônicos)
# ---------------------------------------------------------------------------

RotuloTipo = Literal[
    "Petição Inicial em Juizado Especial Cível",
    "Embargos de Declaração",
    "Manifestação sobre Aviso de Recebimento Negativo",
]
NomeCurto = Literal["peticao_inicial_jec", "embargos_declaracao", "manifestacao_ar_negativo"]
ClasseRisco = Literal["baixo", "medio", "alto"]
Rito = Literal["juizado_especial_civel", "procedimento_comum"]
Categoria = Literal[
    "pessoa_fisica",
    "mei",
    "microempresa",
    "empresa_pequeno_porte",
    "pessoa_juridica_privada",
    "pessoa_juridica_direito_publico",
    "empresa_publica_uniao",
    "massa_falida",
]
Papel = Literal["autor", "reu"]
Complexidade = Literal["simples", "media"]
Estilo = Literal["conciso", "detalhado"]

NaturezaInicial = Literal[
    "citacao_reu",
    "inversao_onus",
    "tutela_urgencia",
    "danos_morais",
    "danos_materiais",
    "restituicao_simples",
    "restituicao_em_dobro",
    "obrigacao_fazer",
    "declaracao_inexistencia_debito",
    "exclusao_cadastro",
    "producao_provas",
]
NaturezaEmbargos = Literal[
    "acolhimento_embargos",
    "suprir_omissao",
    "eliminar_contradicao",
    "esclarecer_obscuridade",
    "corrigir_erro_material",
    "efeito_modificativo",
    "intimacao_parte_contraria",
]
NaturezaManifestacao = Literal[
    "nova_citacao_novo_endereco",
    "renovacao_mesmo_endereco",
    "ciencia",
    "concessao_prazo",
]
NaturezaQualquer = NaturezaInicial | NaturezaEmbargos | NaturezaManifestacao
NaturezaExtraida = NaturezaInicial | NaturezaEmbargos | NaturezaManifestacao | Literal["outro"]

TipoDefeito = Literal[
    "omissao_total", "omissao_parcial", "contradicao", "obscuridade", "erro_material"
]
OrigemAncora = Literal["decisao", "argumento"]
TipoDecisao = Literal["sentenca", "decisao_interlocutoria"]
PecaOrigemArgumento = Literal["inicial", "contestacao", "replica", "manifestacao"]
MotivoDevolucao = Literal[
    "mudou_se",
    "desconhecido",
    "endereco_insuficiente",
    "numero_inexistente",
    "ausente",
    "nao_procurado",
]
PedidoAR = Literal["informar_novo_endereco", "renovar_mesmo_endereco", "ciencia_e_prazo"]
MeioDiligencia = Literal["correio", "oficial_de_justica"]
Lugar = Literal["fatos", "pedido", "valor_causa", "outro"]
Funcao = Literal["requisito", "prazo", "competencia", "excecao", "consequencia", "definicao"]
Operacao = Literal[
    "igual", "diferente", "maior", "menor", "na_lista", "fora_da_lista", "vazio", "preenchido"
]
Efeito = Literal["proibe", "exige"]

ItemPrograma = Literal[
    "estrutura",
    "citacao_fora_da_tabela",
    "termos_inequivocos",
    "coerencia_ficha",
    "alcada",
    "prazo",
    "dado_real",
    "marca",
    "semelhanca",
]
ItemConferente = Literal[
    "cabimento",
    "competencia_enderecamento",
    "prazo_e_momento",
    "legitimidade",
    "pedidos",
    "fundamento",
    "coerencia",
    "pecas_anteriores",
    "argumentacao_suficiente",
    "texto_generico",
]
ItemConferencia = ItemPrograma | ItemConferente | Literal["estilo"]
ItemLocal = Literal["coerencia", "pecas_anteriores", "texto_generico"]

Veredito = Literal["aprovada", "refazer", "descartada"]
CategoriaMotivo = Literal["conteudo", "semelhanca", "ambos", "formato"]
RespostaItem = Literal["passa", "nao_passa"]
Conferente = Literal["programa", "haiku", "local", "opus"]

OrigemErro = Literal["programa_regra", "programa_julgamento", "opus"]
TipoErroRegra = Literal[
    "valor_trocado",
    "data_trocada",
    "fora_do_prazo",
    "acima_da_alcada",
    "citacao_fora_da_tabela",
    "juizo_trocado",
    "termo_inequivoco",
    "pedido_incompativel_com_rito",
]
TipoErroJulgamento = Literal["funcao_trocada"]
TipoErroOpus = Literal[
    "cabimento",
    "competencia",
    "prazo_e_momento",
    "legitimidade",
    "pedido_incompativel",
    "fundamento_nao_sustenta",
    "fato_contraditorio",
    "peca_anterior_distorcida",
    "argumentacao_generica",
    "texto_generico",
]
TipoErro = TipoErroRegra | TipoErroJulgamento | TipoErroOpus
MotivoDescarte = Literal["outro_problema", "outro_item", "nao_viu_erro"]
ConferenciaQueFalhou = Literal["programa", "verificador"]
AmostraGabarito = Literal["aceita", "rejeitada"]
AmostraDescartada = Literal["erro_existe", "erro_nao_existe"]

TipoCartao = Literal[
    "revisao", "ensaio", "amostra_copias", "amostra_descartadas", "leitura_publicacao"
]
VersaoCatalogo = Annotated[str, Field(pattern=r"^[1-9]\d*$")]  # brief 043
EstadoRodada = Literal["aberta", "parada", "encerrada", "invalida"]
TipoOcorrencia = Literal["pausa", "parada", "intervencao", "contexto"]
ResultadoLocal = Literal["rodou", "esperou_e_rodou", "indisponivel"]
CausaIndisponivel = Literal["porteiro", "contexto", "janela", "falha"]
SituacaoResposta = Literal["ok", "fora_do_formato", "recusa", "cortada"]
TipoDocumento = Literal["cpf", "cnpj", "oab", "numero_processo", "protocolo", "contrato", "cep"]
PapelNome = Literal["autor", "reu", "advogado", "outro"]
TarefaRedacao = Literal["redacao_risco_baixo", "redacao_risco_medio", "redacao_risco_alto"]
Tarefa = Literal[
    "ficha",
    "redacao_risco_baixo",
    "redacao_risco_medio",
    "redacao_risco_alto",
    "extracao",
    "checklist",
    "conferencia_opus",
    "copia_com_erro",
    "verificacao_copia",
    "conferente_local",
    "base_redacao",  # brief 032
    "base_conferencia",  # brief 032
    "classificar_correcao",  # brief 035
    "atualizar_trecho",  # brief 036
    "sugerir_elemento",  # brief 037
    "classificar_variante",  # brief 038
    "propor_variantes",  # brief 038
    "triar_trechos",  # brief 054
    "confirmar_troca",  # brief 054
    "conferir_trocas",  # brief 058
    "propor_guardrails",  # brief 059
    # Brief 057: as da LLM local, na propagação das correções.
    "local_tem_o_problema",
    "local_ja_atende",
    "local_reescrever",
    "local_confirmar",
    "local_classificar",
]

ROTULO_POR_NOME: dict[str, str] = {
    "peticao_inicial_jec": "Petição Inicial em Juizado Especial Cível",
    "embargos_declaracao": "Embargos de Declaração",
    "manifestacao_ar_negativo": "Manifestação sobre Aviso de Recebimento Negativo",
}
NOME_POR_ROTULO: dict[str, str] = {rotulo: nome for nome, rotulo in ROTULO_POR_NOME.items()}

Centavos = Annotated[int, Field(ge=0)]


def _data_real(texto: str) -> str:
    """Brief 027: a data completa precisa existir no calendário; o mês, de 01 a 12."""
    if len(texto) == 10:
        datetime.date.fromisoformat(texto)
    elif not 1 <= int(texto[5:7]) <= 12:
        raise ValueError(f"mês inexistente: {texto}")
    return texto


DataParcial = Annotated[str, Field(pattern=r"^\d{4}-\d{2}(-\d{2})?$"), AfterValidator(_data_real)]
Nota = Annotated[int, Field(ge=1, le=5)]


# ---------------------------------------------------------------------------
# Ficha (Anexo A)
# ---------------------------------------------------------------------------


class Endereco(Modelo):
    rua: str
    numero: str
    complemento: str | None
    bairro: str
    cidade: str
    estado: str
    cep: str


class Parte(Modelo):
    id: str
    papel: Papel
    categoria: Categoria
    nome: str
    documento: str
    estado_civil: str | None
    profissao: str | None
    endereco: Endereco
    email: str
    telefone: str
    capaz: bool | None
    preso: bool | None


class Advogado(Modelo):
    nome: str
    oab: str
    email: str
    telefone: str
    endereco_escritorio: Endereco
    representa: str


class CasaMatriz(Modelo):
    materia: str
    tese: str
    polo: Papel
    complexidade: Complexidade
    momento: str
    estilo: Estilo


class Processo(Modelo):
    identificador_ficticio: str
    numero_cnj: str | None
    rito: Rito
    comarca: str
    uf: str
    juizo: str
    data_ajuizamento: datetime.date


class Fato(Modelo):
    data: datetime.date
    descricao: str
    valores: list[str]


class Repeticao(Modelo):
    """Brief 046: a cobrança mensal que se repete e forma o valor."""

    valor_unitario: str  # id do valor de uma cobrança
    quantidade: int
    primeira: datetime.date
    ultima: datetime.date


class Valor(Modelo):
    id: str
    descricao: str
    centavos: Centavos
    data_referencia: datetime.date | None
    # Brief 046: com valor padrão, as fichas gravadas antes continuam válidas.
    repeticao: Repeticao | None = None


class Prova(Modelo):
    id: str
    descricao: str
    identificador: str


class PedidoInicial(Modelo):
    id: str
    natureza: NaturezaInicial
    descricao: str
    valor: str | None


class PedidoEmbargos(Modelo):
    id: str
    natureza: NaturezaEmbargos
    descricao: str
    valor: str | None


class PedidoManifestacao(Modelo):
    id: str
    natureza: NaturezaManifestacao
    descricao: str
    valor: str | None


class PrazoProcessual(Modelo):
    inicio: datetime.date
    dias_uteis: int
    termo_final: datetime.date


class MomentoProcessual(Modelo):
    fase: str
    ultima_decisao: str
    prazo: PrazoProcessual | None


class PecaAnterior(Modelo):
    tipo: str
    data: datetime.date
    resumo: str
    texto: str | None


class TutelaUrgencia(Modelo):
    pedida: bool
    fundamento: str | None


class TentativaPrevia(Modelo):
    data: datetime.date
    protocolo: str


class DecisaoEmbargada(Modelo):
    tipo: TipoDecisao
    data: datetime.date
    data_intimacao: datetime.date
    juizo: str
    relatorio: str | None
    fundamentacao: str
    dispositivo: str


class Argumento(Modelo):
    id: str
    parte: str
    peca_de_origem: PecaOrigemArgumento
    texto: str


class Ancora(Modelo):
    origem: OrigemAncora
    argumento_id: str | None
    trecho_literal: str


class Defeito(Modelo):
    tipo: TipoDefeito
    ancora: Ancora
    trecho_mencao: str | None
    descricao: str
    efeito_modificativo: bool


class AvisoRecebimento(Modelo):
    data_juntada: datetime.date
    motivo_devolucao: MotivoDevolucao


class DeterminacaoJudicial(Modelo):
    data_intimacao: datetime.date
    prazo_dias_uteis: int


class FichaComum(Modelo):
    """Campos comuns a todos os tipos (Anexo A.1)."""

    id: str
    classe_risco: ClasseRisco
    casa_matriz: CasaMatriz
    semente: int
    processo: Processo
    partes: list[Parte]
    advogado: Advogado
    fatos: list[Fato]
    valores: list[Valor]
    provas: list[Prova]
    valor_causa: str | None
    fundamentos: list[str]
    momento_processual: MomentoProcessual
    pecas_anteriores: list[PecaAnterior]
    data_peca: datetime.date
    local_peca: str

    @model_validator(mode="after")
    def _um_autor_e_um_reu(self) -> FichaComum:
        papeis = sorted(parte.papel for parte in self.partes)
        if papeis != ["autor", "reu"]:
            raise ValueError("no MVP, partes tem exatamente uma parte autora e uma ré")
        return self


class FichaInicial(FichaComum):
    """Petição Inicial em Juizado Especial Cível (Anexo A.2)."""

    tipo: Literal["Petição Inicial em Juizado Especial Cível"]
    pedidos: list[PedidoInicial]
    materia: str
    relacao_consumo: bool
    inversao_onus_pedida: bool
    tutela_urgencia: TutelaUrgencia
    tentativa_previa: TentativaPrevia | None
    salario_minimo_referencia: Centavos

    @model_validator(mode="after")
    def _rito_do_juizado(self) -> FichaInicial:
        if self.processo.rito != "juizado_especial_civel":
            raise ValueError("a petição inicial do MVP é sempre juizado_especial_civel")
        return self


class FichaEmbargos(FichaComum):
    """Embargos de Declaração (Anexo A.3)."""

    tipo: Literal["Embargos de Declaração"]
    pedidos: list[PedidoEmbargos]
    embargante: str
    decisao_embargada: DecisaoEmbargada
    argumentos_das_partes: list[Argumento]
    defeito: Defeito

    @model_validator(mode="after")
    def _rito_comum(self) -> FichaEmbargos:
        if self.processo.rito != "procedimento_comum":
            raise ValueError("os embargos do MVP são sempre procedimento_comum")
        return self


class FichaManifestacao(FichaComum):
    """Manifestação sobre Aviso de Recebimento Negativo (Anexo A.4)."""

    tipo: Literal["Manifestação sobre Aviso de Recebimento Negativo"]
    pedidos: list[PedidoManifestacao]
    peticionante: str
    citando: str
    endereco_tentado: Endereco
    aviso_recebimento: AvisoRecebimento
    determinacao_judicial: DeterminacaoJudicial
    pedido_ar: PedidoAR
    novo_endereco: Endereco | None
    meio_nova_diligencia: MeioDiligencia | None
    prazo_pedido_dias: Annotated[int, Field(ge=10, le=30)] | None


FichaQualquer = FichaInicial | FichaEmbargos | FichaManifestacao


class Ficha(RootModel[Annotated[FichaQualquer, Field(discriminator="tipo")]]):
    """A ficha de qualquer tipo, escolhida pelo campo `tipo` (união discriminada)."""

    model_config = ConfigDict(strict=True, frozen=True)


# ---------------------------------------------------------------------------
# Base da ficha: o que o programa sorteia antes do pedido ao Haiku (brief 015)
# ---------------------------------------------------------------------------


class BaseFicha(Modelo):
    """Casa da matriz, combinação sorteada, dados fictícios e número da tentativa.

    Gravada em `saida/fichas/<peça>_base.json` antes do pedido. `casa` é a posição
    da casa no sorteio do tipo (1 a 10); `tentativa` é 1 na ficha original e 2 ou 3
    nas fichas novas da mesma casa.
    """

    peca: str
    rodada: str
    tipo: RotuloTipo
    classe_risco: ClasseRisco
    semente: int
    casa: Annotated[int, Field(ge=1)]
    tentativa: Annotated[int, Field(ge=1)]
    casa_matriz: CasaMatriz
    rito: Rito
    categoria_autor: Categoria
    categoria_reu: Categoria
    defeito: TipoDefeito | None
    tipo_decisao: TipoDecisao | None
    motivo_devolucao: MotivoDevolucao | None
    pedido_ar: PedidoAR | None
    processo: Processo
    partes: list[Parte]
    advogado: Advogado
    identificadores: list[str]
    salario_minimo_referencia: Centavos
    limite_fatos: datetime.date
    data_decisao: datetime.date | None
    data_intimacao: datetime.date | None
    data_juntada_aviso: datetime.date | None
    fase: str
    prazo: PrazoProcessual | None
    data_peca: datetime.date
    local_peca: str
    endereco_tentado: Endereco | None
    novo_endereco: Endereco | None
    meio_nova_diligencia: MeioDiligencia | None
    prazo_pedido_dias: Annotated[int, Field(ge=10, le=30)] | None


# ---------------------------------------------------------------------------
# Resposta do Haiku para a ficha (só a parte que o programa não sorteia)
# ---------------------------------------------------------------------------


class MomentoResposta(Modelo):
    ultima_decisao: str


class DecisaoEmbargadaResposta(Modelo):
    tipo: TipoDecisao
    data: datetime.date
    juizo: str
    relatorio: str | None
    fundamentacao: str
    dispositivo: str


class DefeitoResposta(Modelo):
    ancora: Ancora
    trecho_mencao: str | None
    descricao: str
    efeito_modificativo: bool


class RespostaFichaComum(Modelo):
    fatos: list[Fato]
    valores: list[Valor]
    provas: list[Prova]
    valor_causa: str | None
    fundamentos: list[str]
    momento_processual: MomentoResposta
    pecas_anteriores: list[PecaAnterior]


class RespostaFichaInicial(RespostaFichaComum):
    pedidos: list[PedidoInicial]
    relacao_consumo: bool
    inversao_onus_pedida: bool
    tutela_urgencia: TutelaUrgencia
    tentativa_previa: TentativaPrevia | None


class RespostaFichaEmbargos(RespostaFichaComum):
    pedidos: list[PedidoEmbargos]
    decisao_embargada: DecisaoEmbargadaResposta
    argumentos_das_partes: list[Argumento]
    defeito: DefeitoResposta


class RespostaFichaManifestacao(RespostaFichaComum):
    pedidos: list[PedidoManifestacao]


# ---------------------------------------------------------------------------
# Travas (Anexo A.5)
# ---------------------------------------------------------------------------


class VisaoTravas(Modelo):
    """Visão plana da ficha ou da combinação, com os nomes do Anexo A.5."""

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True, populate_by_name=True)

    tipo: RotuloTipo
    processo_rito: Rito | None = Field(alias="processo.rito")
    materia: str | None
    autor_categoria: Categoria | None = Field(alias="autor.categoria")
    autor_capaz: bool | None = Field(alias="autor.capaz")
    autor_preso: bool | None = Field(alias="autor.preso")
    reu_categoria: Categoria | None = Field(alias="reu.categoria")
    reu_capaz: bool | None = Field(alias="reu.capaz")
    reu_preso: bool | None = Field(alias="reu.preso")
    valor_causa_centavos: int | None
    alcada_centavos: int | None
    defeito_tipo: TipoDefeito | None = Field(alias="defeito.tipo")
    defeito_ancora_argumento_id: str | None = Field(alias="defeito.ancora.argumento_id")
    defeito_trecho_mencao: str | None = Field(alias="defeito.trecho_mencao")
    pedido_ar: PedidoAR | None
    aviso_recebimento_motivo_devolucao: MotivoDevolucao | None = Field(
        alias="aviso_recebimento.motivo_devolucao"
    )
    novo_endereco: str | None
    meio_nova_diligencia: MeioDiligencia | None
    nova_diligencia: bool | None


ValorCondicao = str | int | bool | list[str] | None


class Condicao(Modelo):
    campo: str
    op: Operacao
    valor: ValorCondicao
    outro_campo: str | None


class Trava(Modelo):
    condicoes: list[Condicao]
    efeito: Efeito
    campo_exigido: str | None
    base_legal: str
    dispositivos: list[str]


class Travas(Modelo):
    travas: list[Trava]


# ---------------------------------------------------------------------------
# Tabela de normas e citações
# ---------------------------------------------------------------------------


class Dispositivo(Modelo):
    id: str
    diploma: str
    artigo: str
    paragrafo: str
    assunto: str
    funcao: Funcao
    texto_vigente: str
    tipos: list[NomeCurto]
    fonte: str
    data_conferencia: datetime.date


class Diploma(Modelo):
    id: str
    nome: str
    formas: list[str]


class TabelaNormas(Modelo):
    versao: str
    diplomas: list[Diploma]
    dispositivos: list[Dispositivo]


class FormasDeNorma(Modelo):
    """Brief 047: como se escreve uma norma que não está na tabela. Sigla (toda em
    maiúscula, e todo julgado) vale na grafia exata; palavra, sem maiúscula nem acento."""

    versao: str
    atos: list[str]  # seguidos de número
    nomes: list[str]  # códigos e leis pelo nome: sempre
    enunciados: list[str]  # seguidos de número
    julgados: list[str]  # sigla seguida de número
    jurisprudencia: list[str]  # com uma qualidade ou um tribunal na mesma frase
    qualidades: list[str]
    tribunais: list[str]


class LeiPeloNome(Modelo):
    """Brief 061: o que se acrescenta ao nome de uma lei."""

    nomes: list[str]
    lei: str  # "Lei 8.078/90": vai depois do nome
    fica: str | None = None  # só a Constituição: o que entra no lugar do nome
    citar: str | None = None  # "do CDC": como o artigo sem lei a cita; vazio, pelo número


class NomesDasLeis(Modelo):
    """`dados/normas/nomes_das_leis.json` (brief 061)."""

    versao: str
    leis: list[LeiPeloNome]


class CitacaoResolvida(Modelo):
    diploma: str
    artigo: str
    paragrafo: str
    inciso: str | None
    alinea: str | None
    trecho: str
    posicao: int


class NormaDoResponsavel(Modelo):
    """Brief 056: uma linha de `saida/acervo/normas_do_responsavel.jsonl`, só acrescentado:
    a norma que o responsável escreveu numa correção e que não está na tabela da fábrica.

    Sem `diploma`, o leitor não a entende (súmula, tema, julgado), e ela vale pelo texto
    igual. A última linha da mesma correção e da mesma norma diz se ela ainda vale."""

    situacao: Literal["entrou", "saiu"]
    trecho: str  # como ele escreveu
    diploma: str | None  # o id da tabela da fábrica ou, fora dela, o nome da lei
    artigo: str | None
    paragrafo: str | None
    inciso: str | None
    alinea: str | None
    origem: Literal["responsavel"]
    correcao: str  # a correção de onde veio: K0001 ou o id da versão correta
    fonte: str  # o link oficial, ou vazio
    o_que_diz: str  # o resumo da lista conferida dos lotes, ou vazio
    data: datetime.datetime


class CitacaoNaoResolvida(Modelo):
    trecho: str
    posicao: int


# ---------------------------------------------------------------------------
# Formatos de dados/
# ---------------------------------------------------------------------------


class TipoCatalogo(Modelo):
    rotulo: RotuloTipo
    nome_curto: NomeCurto
    familia: str
    perfil: str
    classe_risco: ClasseRisco
    tarefa_redacao: TarefaRedacao
    quantidade: int
    depende_peca_anterior: bool
    itens_conferencia: list[ItemConferencia]


class CatalogoTipos(Modelo):
    tipos: list[TipoCatalogo]


class Bloco(Modelo):
    nome: str
    titulo: str
    ordem: int
    obrigatorio: bool
    descricao: str


class Familia(Modelo):
    id: str
    blocos: list[Bloco]


class Perfil(Modelo):
    id: str
    familia: str
    blocos: list[Bloco]
    retirar: list[str]
    ajustar: list[Bloco]
    pedidos_acessorios_padrao: list[str]


class Acrescimo(Modelo):
    tipo: NomeCurto
    blocos: list[Bloco]
    retirar: list[str]
    ajustar: list[Bloco]


class EstruturaMontada(Modelo):
    """Estrutura completa de um tipo, gravada em saida/preparacao/ (registro de decisão 001)."""

    tipo: NomeCurto
    familia: str
    perfil: str
    blocos: list[Bloco]
    pedidos_acessorios_padrao: list[str]


class Contagem(Modelo):
    valor: str
    quantidade: int


class EixoFixo(Modelo):
    eixo: Literal["complexidade", "estilo", "polo", "defeito", "tipo_decisao", "rito"]
    contagens: list[Contagem]


class MateriaMatriz(Modelo):
    materia: str
    teses: list[str]
    quantidade: int | None


class Matriz(Modelo):
    tipo: NomeCurto
    quantidade: int
    momento: str
    materias: list[MateriaMatriz]
    teto_por_materia: int
    eixos_fixos: list[EixoFixo]
    categorias_autor: list[Categoria]
    categorias_reu: list[Categoria]
    motivos_devolucao: list[MotivoDevolucao]
    pedidos_ar: list[PedidoAR]


class ItemLista(Modelo):
    item: ItemConferencia
    pergunta: str
    quem: list[Conferente]
    eliminatorio: bool
    tipos: list[NomeCurto]


class ListaConferencia(Modelo):
    itens: list[ItemLista]


class TermoInequivoco(Modelo):
    termo: str
    motivo: str
    norma: str


class TermosInequivocos(Modelo):
    termos: list[TermoInequivoco]


class PalavrasIgnoradas(Modelo):
    comuns: list[str]
    juridicas: list[str]


class Feriado(Modelo):
    data: datetime.date
    nome: str
    lei: str


class FeriadosNacionais(Modelo):
    feriados: list[Feriado]


class TipoErroCatalogo(Modelo):
    tipo_erro: TipoErro
    origem: OrigemErro
    tipos: list[NomeCurto]
    item_principal: ItemConferencia
    itens_aceitos: list[ItemConferencia]
    descricao: str


class CatalogoErros(Modelo):
    erros: list[TipoErroCatalogo]


class Cidade(Modelo):
    nome: str
    uf: str
    cep_inicio: str
    cep_fim: str
    juizo_jec: str
    varas_civeis: list[str]


class Tribunal(Modelo):
    uf: str
    codigo: str


class PedidoIncompativel(Modelo):
    tipo: NomeCurto
    rito: Rito | None
    texto: str


class ListasFicticias(Modelo):
    ruas: list[str]
    bairros: list[str]
    cidades: list[Cidade]
    profissoes: list[str]
    estados_civis: list[str]
    tribunais: list[Tribunal]
    pedidos_incompativeis: list[PedidoIncompativel]


class NomeReal(Modelo):
    nome: str
    categoria: str


class ReaisPermitidos(Modelo):
    nomes: list[NomeReal]


class ReaisProibidos(Modelo):
    nomes: list[NomeReal]


class NomeReservado(Modelo):
    nome: str
    forma: str


class ReaisReservados(Modelo):
    nomes: list[NomeReservado]


# ---------------------------------------------------------------------------
# Pedido e resposta (ARQUITETURA §3 e §7.1)
# ---------------------------------------------------------------------------


class ParteDoPedido(Modelo):
    nome: Literal["instrucoes", "estrutura", "trecho", "ficha", "motivo", "conteudo"]
    texto: str


class Pedido(Modelo):
    nome: str
    servico: Literal["claude", "local"]
    rodada: str
    peca: str
    versao: int | None
    tarefa: Tarefa
    tentativa: int
    modelo: str
    esforco: str | None
    teto_saida: int
    partes: list[ParteDoPedido]
    formato: str | None
    esquema: dict[str, Any] | None
    criado_em: datetime.datetime


class Tokens(Modelo):
    entrada: int
    cache: int
    raciocinio: int
    saida: int


class Resposta(Modelo):
    pedido: str
    modelo: str
    conteudo: str
    bruto: dict[str, Any] | None
    motivo_parada: str | None
    tokens: Tokens
    situacao: SituacaoResposta
    recebida_em: datetime.datetime


# ---------------------------------------------------------------------------
# Rascunho, extração e conferência
# ---------------------------------------------------------------------------


class Rascunho(Modelo):
    peca: str
    versao: int
    ficha: str
    estrutura: str
    versao_instrucoes: str
    modelo: str
    tarefa: TarefaRedacao
    resposta: str
    motivo_refacao: str | None


class NomeExtraido(Modelo):
    texto: str
    papel: PapelNome


class DocumentoExtraido(Modelo):
    tipo: TipoDocumento
    texto: str


class ValorExtraido(Modelo):
    texto: str
    centavos: int
    lugar: Lugar
    pedido: str | None


class DataExtraida(Modelo):
    texto: str
    data: DataParcial | None


class PedidoExtraido(Modelo):
    natureza: NaturezaExtraida
    texto: str


class Extracao(Modelo):
    nomes: list[NomeExtraido]
    documentos: list[DocumentoExtraido]
    valores: list[ValorExtraido]
    datas: list[DataExtraida]
    comarca: str | None
    juizo: str | None
    pedidos: list[PedidoExtraido]
    pecas_anteriores: list[str]
    data_peca: DataParcial | None


class Divergencia(Modelo):
    regra: str
    extraido: str
    ficha: str


class ResultadoItem(Modelo):
    item: ItemConferencia
    resposta: RespostaItem
    quem: Conferente
    trecho: str
    divergencias: list[Divergencia]


class Alerta(Modelo):
    item: ItemConferencia | None
    origem: str
    texto: str


class ResultadoProgramas(Modelo):
    """Itens de programa sobre o rascunho (`<peça>_v<k>_programas.json`)."""

    itens: list[ResultadoItem]
    alertas: list[Alerta]
    citacoes_resolvidas: list[CitacaoResolvida]
    citacoes_nao_resolvidas: list[CitacaoNaoResolvida]


class NotasEstilo(Modelo):
    clareza: Nota
    concisao: Nota
    linguagem_tecnica: Nota


class ItemChecklist(Modelo):
    item: ItemConferente
    resposta: RespostaItem
    trecho: str


class RespostaCitacao(Modelo):
    citacao: str
    resposta: RespostaItem
    trecho: str


class RespostaChecklist(Modelo):
    itens: list[ItemChecklist]
    citacoes: list[RespostaCitacao]
    notas: NotasEstilo


class ItemRespostaLocal(Modelo):
    item: ItemLocal
    resposta: RespostaItem
    trecho: str


class RespostaLocal(Modelo):
    itens: list[ItemRespostaLocal]


class ResultadoConferenteLocal(Modelo):
    """Resultado do conferente local (`<peça>_v<k>_local.json`)."""

    resultado: ResultadoLocal
    causa: CausaIndisponivel | None
    respostas: RespostaLocal | None
    fracao_contexto: float
    duracao_segundos: float


class ItemDesempate(Modelo):
    item: ItemConferente
    resposta: RespostaItem
    justificativa: str


class RespostaDesempate(Modelo):
    itens: list[ItemDesempate]


class ResultadoSemelhanca(Modelo):
    valor: float | None
    comparada_com: str | None
    limite: float
    reprova: bool
    desligada: bool


class CaminhoItem(Modelo):
    item: ItemConferencia
    respostas: list[ResultadoItem]
    regra: str
    resposta_final: RespostaItem
    quem_final: Conferente


class Conferencia(Modelo):
    """Veredito final de uma versão (`<peça>_v<k>.json`)."""

    peca: str
    versao: int
    extracao: Extracao | None
    itens: list[ResultadoItem]
    caminho: list[CaminhoItem]
    notas_estilo: NotasEstilo | None
    alertas: list[Alerta]
    veredito: Veredito
    categoria_motivo: CategoriaMotivo | None
    motivo: str
    semelhanca: float | None
    conferencia_local: ResultadoLocal | None
    modo_teste: bool


# ---------------------------------------------------------------------------
# Erros plantados e gabarito (Anexo C)
# ---------------------------------------------------------------------------


class CopiaComErro(Modelo):
    copia: str
    original: str
    trecho_original: str
    trecho_novo: str
    tipo_erro: TipoErro
    sutil: bool
    criador: Literal["programa", "opus"]


class Gabarito(Modelo):
    copia: str
    original: str
    origem: OrigemErro
    tipo_erro: TipoErro
    sutil: bool
    item_principal: ItemConferencia
    itens_aceitos: list[ItemConferencia]
    criador: Literal["programa", "opus"]
    verificador: str | None
    item_apontado_pelo_verificador: ItemConferencia | None
    amostra: AmostraGabarito | None


class Descartada(Modelo):
    copia: str
    original: str
    tipo_erro: TipoErro
    sutil: bool
    criador: Literal["programa", "opus"]
    conferencia_que_falhou: ConferenciaQueFalhou
    item_apontado_pelo_verificador: ItemConferencia | None
    outro_problema: bool
    motivo: MotivoDescarte | None
    amostra: AmostraDescartada | None


class RespostaCopiaOpus(Modelo):
    trecho_original: str
    trecho_novo: str


class RespostaVerificacao(Modelo):
    item_apontado: ItemConferencia | None
    descricao_erro: str
    outro_problema: bool
    descricao_outro_problema: str | None


# ---------------------------------------------------------------------------
# Cartões, rodada, registro e pacote
# ---------------------------------------------------------------------------


class Cartao(Modelo):
    id: str
    tipo_cartao: TipoCartao
    etapa: Literal[1, 2]
    conteudo: str


class RespostaAmostra(Modelo):
    copia: str
    erro_existe: bool
    erro_do_gabarito: bool | None


class RespostasCartao(Modelo):
    id_cartao: str
    tipo_cartao: TipoCartao
    veredito_ficha: Literal["aprovada", "reprovada"] | None
    veredito_peca: Literal["aprovada", "reprovada"] | None
    dado_real: bool
    dado_real_trecho: str | None
    citacoes_nao_resolvidas: list[str]
    formato_certo: bool | None
    formato_errado: str | None
    amostra: list[RespostaAmostra]
    data_confirmacao: datetime.datetime


class Amostras(Modelo):
    """As duas amostras sorteadas de uma rodada (`saida/erros/<rodada>_amostras.json`):
    gravado pelo brief 021, lido pelos cartões do brief 020."""

    rodada: str
    copias: list[str]
    descartadas: list[str]
    sorteado_em: datetime.datetime


class TaxaTeste(Modelo):
    """Uma taxa com a margem de Wilson; sem casos, taxa e margem ficam vazias."""

    sucessos: int
    total: int
    taxa: float | None
    inferior: float | None
    superior: float | None


class BancoTeste(Modelo):
    copias: int
    copias_ia: int
    rejeitadas: list[str]
    descartadas: int
    descartadas_com_erro: list[str]
    nao_confiavel: bool
    filtrado_pelo_verificador: bool


class CopiaTeste(Modelo):
    copia: str
    original: str
    origem: OrigemErro
    tipo_erro: TipoErro
    sutil: bool
    pego: bool
    pego_sem_opus: bool
    itens_pegos: list[ItemConferencia]
    conferentes: list[Conferente]
    formato: bool


class ResultadoTeste(Modelo):
    """O teste dos conferentes (`saida/relatorios/teste_conferentes.json`; brief 022)."""

    rodada: str
    gravado_em: datetime.datetime
    banco: BancoTeste
    criterio_central: TaxaTeste
    sem_opus: TaxaTeste
    julgamento_programa: TaxaTeste
    julgamento_inconclusivo: bool
    regra_programa: TaxaTeste
    regra_sanidade_ok: bool
    reprovacao_pecas_boas: TaxaTeste
    decisao_criterio_central: Literal["passa", "nao_passa", "inconclusivo", "nao_decide"]
    dependente_do_opus: bool
    nao_pegas_formato: list[str]
    copias: list[CopiaTeste]
    por_conferente: dict[str, TaxaTeste]
    por_tipo_erro: dict[str, TaxaTeste]
    por_origem: dict[str, TaxaTeste]


class Rodada(Modelo):
    id: Annotated[str, Field(pattern=r"^[er]\d{2}$")]
    semente: int
    impressoes: dict[str, str]
    ensaio_aprovado_origem: str | None
    estado: EstadoRodada
    aberta_em: datetime.datetime
    ensaio_aprovado: bool
    aprovado_em: datetime.datetime | None


class Rodadas(Modelo):
    rodadas: list[Rodada]


class Chamada(Modelo):
    rodada: str
    peca: str
    pedido: str
    tarefa: Tarefa
    modelo: str
    tokens_entrada: int
    tokens_cache: int
    tokens_raciocinio: int
    tokens_saida: int
    custo_milionesimos: int
    duracao_segundos: float
    momento: datetime.datetime


class Ocorrencia(Modelo):
    tipo: TipoOcorrencia
    causa: str
    inicio: datetime.datetime
    fim: datetime.datetime | None
    peca: str | None
    rodada: str | None
    detalhe: str


class ItemMetadados(Modelo):
    item: ItemConferencia
    resposta_final: RespostaItem
    quem_final: Conferente


class Metadados(Modelo):
    tipo: RotuloTipo
    classe_risco: ClasseRisco
    familia: str
    perfil: str
    materia: str
    tese: str
    polo: Papel
    complexidade: Complexidade
    estilo: Estilo
    ficha: Ficha
    identificador_processo: str
    semente: int
    modelo_redator: str
    esforco: str
    versao_instrucoes: str
    custo_milionesimos: int
    versao_tabela_normas: str
    conferencia: list[ItemMetadados]
    conferencia_local_rodou: bool
    marca_sintetico: Literal["DOCUMENTO SINTÉTICO — FICTÍCIO"]


# ---------------------------------------------------------------------------
# Base de petições-modelo (brief 032), fora da esteira
# ---------------------------------------------------------------------------

# Brief 038: o caso de cobertura de variante tem o id `<id original>-<id da variante>`
# (B01-C04-gerais); a variante é o código do elemento, hífen e uma palavra.
IdCaso = Annotated[str, Field(pattern=r"^B\d{2}(-[CDEGHIJK]\d{2}-[a-z0-9]+)?$")]
# Brief 046: a petição da fábrica (ensaio, rodada ou cópia de amostra) também é origem de
# correção, de decisão e de exemplo do banco.
IdOrigem = Annotated[
    str, Field(pattern=r"^(B\d{2}(-[CDEGHIJK]\d{2}-[a-z0-9]+)?|[er]\d{2}_[a-z0-9_]+_\d{3}(_\w+)?)$")
]
IdVariante = Annotated[str, Field(pattern=r"^[CDEGHIJK]\d{2}-[a-z0-9]+$")]

ItemConferenciaBase = Literal[
    "cabimento",
    "competencia_enderecamento",
    "prazo_e_momento",
    "legitimidade",
    "pedidos",
    "fundamento",
    "coerencia",
    "pecas_anteriores",
    "argumentacao_suficiente",
    "texto_generico",
    "campos_padrao",
    "tese_serve_aos_fatos",
    "descricao_de_uso",
    "elementos",  # brief 033
]
# Brief 035: a pergunta ao conferente criada por uma correção do revisor é um item a mais.
# Brief 059: também a que saiu dos problemas dos lotes (G0001) e o responsável aprovou.
ItemCorrecaoBase = Annotated[str, Field(pattern=r"^correcao_[KG]\d{4}$")]
CausaDescarteBase = Literal["formato", "recusa", "conteúdo"]


class CasoBase(Modelo):
    id: IdCaso
    tipo: NomeCurto
    rotulo: RotuloTipo
    area: str
    materia: str
    tese: str
    rito: str
    polo: str
    situacao_de_fato: str
    pedidos_esperados: list[str]
    complexidade: Complexidade
    estilo: Estilo
    peca_anterior: str | None


class MarcaDaRodadaBase(Modelo):
    """`saida/base/<rodada>/marca_da_rodada.json` (brief 061), gravado quando a rodada começa:
    as petições dela saem com o número da lei em toda citação. Rodada sem ele é de antes."""

    rodada: str
    citacao_completa: bool
    quando: datetime.datetime


class CasosBase(Modelo):
    versao: str
    casos: list[CasoBase]


class CamposPadrao(Modelo):
    campos: list[str]
    prefixo_livre: list[str]


class Enderecamentos(Modelo):
    """`dados/base/enderecamentos.json`: a fórmula do endereçamento por tipo (brief 043)."""

    versao: str
    origem: str
    codigo: CodigoElemento
    formulas: dict[NomeCurto, str]


class RecusaExemplo(Modelo):
    """Exemplo do banco recusado pelo redator, com o motivo (brief 033)."""

    exemplo: str
    motivo: str


class TrocaDeVariante(Modelo):
    """Brief 038: o redator usou outra variante que não a pedida, e diz por quê."""

    codigo: str
    pedida: str
    usada: str
    motivo: str


class RespostaBase(Modelo):
    peticao: str
    quando_usar: str
    quando_nao_usar: str
    fatos_a_substituir: list[str]
    pedidos: list[str]
    recusas: list[RecusaExemplo]  # brief 033
    # Brief 038. Com valor padrão: a resposta a um pedido gravado antes do brief continua
    # válida na retomada.
    trocas_de_variante: list[TrocaDeVariante] = []


class ItemBase(Modelo):
    item: ItemConferenciaBase | ItemCorrecaoBase
    resposta: RespostaItem
    trecho: str


class CitacaoConferidaBase(Modelo):
    pergunta: str
    resposta: RespostaItem
    trecho: str


class RespostaConferenciaBase(Modelo):
    itens: list[ItemBase]
    citacoes: list[CitacaoConferidaBase]


class FichaEscolha(Modelo):
    id: IdOrigem
    tipo: NomeCurto
    rotulo: RotuloTipo
    area: str
    materia: str
    tese: str
    rito: str
    polo: str
    situacao_de_fato: str
    quando_usar: str
    quando_nao_usar: str
    fatos_a_substituir: list[str]
    pedidos: list[str]
    versao_aprovada: int
    rodada: str
    elementos: list[str]  # brief 033: códigos na ordem da primeira aparição
    versao_catalogo: VersaoCatalogo


class ResultadoProgramaBase(Modelo):
    """`<id>_v<k>_programa.json`: o que o programa achou na petição (brief 032)."""

    divergencias: list[Divergencia]
    perguntas: list[str]


class DesfechoBase(Modelo):
    """`<id>_desfecho.json`: o caso concluído; com ele, a retomada pula o caso (brief 032)."""

    id: IdCaso
    situacao: Literal["aprovada", "descartada"]
    versao: int | None
    causa: CausaDescarteBase | None
    motivo: str | None


# ---------------------------------------------------------------------------
# Catálogo de elementos e banco de exemplos (brief 033), só do comando `base`
# ---------------------------------------------------------------------------

CodigoElemento = Annotated[str, Field(pattern=r"^[CDEGHIJK]\d{2}$")]
PesoElemento = Literal["ALTO", "MEDIO", "BAIXO"]
# Brief 043, G5. "ia_local" (brief 057): o trecho que a LLM local reescreveu.
OrigemExemplo = Literal["ia_forte", "ia_local", "pessoa"]
# Brief 057: a IA que respondeu. O valor padrão, dos registros antigos, é a API.
QuemRespondeu = Literal["api", "local"]
EventoBanco = Literal[
    "criado",
    "usado",
    "adaptado",
    "recusado",
    "erro_apontado",
    "reprovado_pelo_responsavel",
    "aprovado_pelo_responsavel",  # brief 035
    "atualizado_por_correcao",  # brief 036: o trecho trocado pelo agente sai do banco
    "elemento_atribuido",  # brief 037: o trecho sem elemento recebe o código validado
    "atribuicao_desfeita",  # brief 037: o responsável desfez a validação
    "variante_atribuida",  # brief 038: a classificação da parte já escrita (item = variante)
    "variante_corrigida_pelo_responsavel",  # brief 038: troca na página (item = variante)
    # Brief 043: a classificação disse que nenhuma variante serve (item = as oferecidas).
    "nenhuma_variante",
    "decisao_desfeita",  # brief 041: o responsável desfez uma decisão já aplicada
    # Brief 043: o endereçamento diferente da fórmula do tipo sai do banco.
    "fora_da_formula",
]


class ElementoCatalogo(Modelo):
    codigo: CodigoElemento
    nome: str
    familia: Annotated[str, Field(pattern=r"^[CDEGHIJK]$")]
    nivel: Annotated[int, Field(ge=1, le=4)]
    presenca: str
    peso: PesoElemento
    funcao: str
    onde_aparece: str
    fundamento: str
    subelementos: str
    consequencia: str
    erros_comuns: str
    ordem_tipica: str
    fontes: str
    conferir: bool


class CatalogoElementos(Modelo):
    versao: VersaoCatalogo
    # Brief 043, G8: obrigatórios em toda importação e consolidação; o catálogo v7, já
    # aprovado, não os tem e não é reescrito.
    data: datetime.date | None = None
    dono: str | None = None
    elementos: list[ElementoCatalogo]


class MapaTipo(Modelo):
    tipo: NomeCurto
    blocos: dict[str, list[str]]  # bloco → códigos ou "sem_codigo"
    obrigatorios: list[CodigoElemento]
    peca_inteira: list[CodigoElemento]


class MapaTipos(Modelo):
    versao_catalogo: VersaoCatalogo
    tipos: list[MapaTipo]


class GruposDeLeitura(Modelo):
    """`dados/elementos/grupos_de_leitura.json` (brief 044): o que o responsável precisa
    ler em cada petição. Código fora das listas é próprio do caso."""

    versao: str
    origem: str
    formal: list[CodigoElemento]
    repetido: list[CodigoElemento]
    proprio: list[CodigoElemento]

    @model_validator(mode="after")
    def _um_grupo_por_codigo(self) -> GruposDeLeitura:
        grupos: dict[str, list[str]] = {}
        for grupo in ("formal", "repetido", "proprio"):
            for codigo in dict.fromkeys(getattr(self, grupo)):
                grupos.setdefault(codigo, []).append(grupo)
        em_dois = [f"{c} ({' e '.join(g)})" for c, g in grupos.items() if len(g) > 1]
        if em_dois:
            raise ValueError(f"código em mais de um grupo de leitura: {', '.join(em_dois)}")
        return self


class ExemploElemento(Modelo):
    """`saida/banco_exemplos/exemplos/<codigo>/<id>.json`, gravado uma vez."""

    id: str
    codigo: str  # código do catálogo ou "sem_codigo"
    tipo: NomeCurto
    materia: str
    tese: str
    polo: str
    bloco_titulo: str
    texto: str
    rodada: str
    caso: IdOrigem
    versao_aprovada: int
    pai: str | None
    versao_catalogo: VersaoCatalogo
    criado_em: datetime.datetime
    # Brief 038: a variante do marcador, quando o elemento tem variantes. Com valor
    # padrão: os exemplos gravados antes do brief continuam válidos.
    variante: str | None = None
    # Brief 043 (G5): quem escreveu o texto. Ausente nos exemplos gravados antes do brief
    # ("não registrada"); obrigatória ao gravar (`Banco.gravar_exemplo`).
    origem: OrigemExemplo | None = None


class EventoExemplo(Modelo):
    """Uma linha de `saida/banco_exemplos/eventos.jsonl`, só acrescentado."""

    exemplo: str
    evento: EventoBanco
    rodada: str
    caso: IdOrigem
    versao: int | None
    motivo: str
    novo_exemplo: str | None
    item: str | None
    quando: datetime.datetime
    # Brief 059: a reprovação cuja versão correta fica só naquela petição, e, na petição da
    # fábrica, o texto escrito, que não vai ao banco.
    so_esta_peticao: bool = False
    versao_escrita: str = ""


class RecusasIgnoradasBase(Modelo):
    """`<id>_recusas_ignoradas.json`: recusas de exemplo não oferecido (brief 033)."""

    recusas: list[RecusaExemplo]


class OferecidosBase(Modelo):
    """`<id>_v<k>_oferecidos.json`: os ids dos exemplos oferecidos no pedido (brief 033)."""

    exemplos: list[str]


# ---------------------------------------------------------------------------
# Revisão por trechos e correções do revisor (brief 035), só dos comandos `base` e `revisao`
# ---------------------------------------------------------------------------

TipoCorrecao = Literal["regra_do_programa", "orientacao_ao_redator", "pergunta_ao_conferente"]
AlcanceCorrecao = Literal["variante", "elemento", "tipo_de_peca", "todas"]  # variante: 038


class TrocaDeTexto(Modelo):
    """Brief 054: uma troca de forma, de texto exato."""

    de: str
    para: str


def _todos_os_campos(esquema: dict[str, Any]) -> None:
    """A IA responde a todos os campos; o valor padrão é só para as respostas antigas."""
    esquema["required"] = list(esquema["properties"])


class CorrecaoClassificada(Modelo):
    """A resposta da tarefa `classificar_correcao`."""

    model_config = ConfigDict(
        extra="forbid", strict=True, frozen=True, json_schema_extra=_todos_os_campos
    )

    tipo: TipoCorrecao
    alcance: AlcanceCorrecao
    texto: str
    padrao_proibido: str  # expressão regular, ou vazio
    formula_obrigatoria: str  # texto exato, ou vazio
    justificativa: str
    # Brief 054: como a correção chega às petições parecidas. O valor padrão, das correções
    # antigas, é o que não troca nada sem leitura.
    depende_do_caso: bool = True
    trocas: list[TrocaDeTexto] = []
    termos_de_busca: list[str] = []
    busca_completa: bool = False
    falta_de_norma: bool = False  # brief 056: o erro é a ausência de fundamento legal
    normas_proibidas: list[str] = []  # brief 057: as que o motivo diz para não usar


IdGuardrail = Annotated[str, Field(pattern=r"^[KG]\d{4}$")]


class Correcao(Modelo):
    """Uma linha de `saida/correcoes/correcoes.jsonl`, só acrescentado. Brief 059: a proposta
    que saiu dos problemas dos lotes (G0001) toma a mesma forma quando vira guardrail."""

    id: IdGuardrail
    data: datetime.date
    rodada: str
    # O trecho de origem: o exemplo do banco, a petição e o elemento dele.
    trecho: str
    caso: IdOrigem
    tipo_peca: NomeCurto
    codigo: str  # código do catálogo ou "sem_codigo"
    motivo: str  # o do responsável, como escrito
    classificada: CorrecaoClassificada
    rebaixada: str  # vazio, ou por que virou orientação ao redator
    # Brief 038: a variante do trecho de origem, se o elemento tem variantes. Com valor
    # padrão: as correções gravadas antes do brief continuam válidas.
    variante: str | None = None


class ValidacoesTipo(Modelo):
    """Brief 046: o que o responsável já validou e vale para um tipo de peça na rodada."""

    tipo: NomeCurto
    correcoes: list[str]  # ids, na ordem de criação
    # Elemento → ids dos exemplos aprovados pelo responsável, na ordem de escolha do banco.
    modelos: dict[str, list[str]]


class ValidacoesRodada(Modelo):
    """`saida/preparacao/<rodada>_validacoes.json` (brief 046), gravado ao abrir o ensaio
    ou a rodada: nada muda no meio dela."""

    rodada: str
    tipos: list[ValidacoesTipo]
    quando: datetime.datetime
    # Brief 056: as normas do responsável que valiam na abertura; as rodadas abertas antes
    # não têm nenhuma.
    normas: list[NormaDoResponsavel] = []
    # Brief 059: os guardrails que valiam na abertura, com o texto aprovado. Nas rodadas
    # abertas antes, vale o texto original das correções.
    guardrails: list[Correcao] | None = None
    # Brief 061: as peças saem com o número da lei em toda citação; nas rodadas abertas antes,
    # não.
    citacao_completa: bool = False


class DecisaoGuardrail(Modelo):
    """Uma linha de `saida/correcoes/guardrails.jsonl` (brief 059), só acrescentado: o que o
    responsável decidiu de um guardrail. Vale a última linha de cada um; sem linha, ele
    espera a aprovação."""

    id: IdGuardrail
    situacao: Literal["aprovado", "desligado"]
    texto: str
    texto_anterior: str
    quando: datetime.datetime


class TextoSugerido(Modelo):
    id: IdGuardrail
    texto: str


class TextosSugeridos(Modelo):
    """`dados/guardrails/textos_sugeridos.json` (brief 059): o texto que a aba oferece."""

    sugestoes: list[TextoSugerido]


class ProblemaDeOrigem(Modelo):
    """Um problema confirmado de uma petição dos lotes (brief 059)."""

    id: str  # petição.número
    peticao: str
    tipo: str
    item: str
    trecho: str
    problema: str


class PropostaDeGuardrail(Modelo):
    id: Annotated[str, Field(pattern=r"^G\d{4}$")]
    texto: str
    tipo: Literal["orientacao_ao_redator", "pergunta_ao_conferente"]
    alcance: Literal["todas", "tipo_de_peca", "elemento"]
    tipo_peca: NomeCurto | None
    codigo: str  # código do catálogo, ou vazio
    problemas: list[ProblemaDeOrigem]


class PropostaDescartada(Modelo):
    texto: str
    porque: str


class LeituraDosProblemas(Modelo):
    """Uma linha de `saida/correcoes/propostas_de_guardrail.jsonl` (brief 059): um arquivo de
    problemas lido pela API. O mesmo arquivo não é pago de novo."""

    impressao: str  # o SHA-256 do arquivo de problemas
    pedido: str
    problemas: int
    falha: str  # vazio, ou por que nenhuma resposta serviu
    propostas: list[PropostaDeGuardrail]
    descartadas: list[PropostaDescartada]
    quando: datetime.datetime


class PeticaoARefazer(Modelo):
    """Uma linha de `saida/correcoes/a_refazer.jsonl`: petição aprovada com o erro."""

    rodada: str
    caso: IdCaso
    correcoes: list[str]
    quando: datetime.datetime


class PeticaoRefeita(Modelo):
    """Uma linha de `saida/correcoes/refeitas.jsonl`: a nova foi aprovada e baixa a lista.

    `versao` (brief 043): a petição não foi refeita, mas consertada na própria rodada; é a
    versão dela que já não viola nenhuma correção."""

    rodada_origem: str
    caso: IdCaso
    rodada_nova: str
    quando: datetime.datetime
    versao: int | None = None


# ---------------------------------------------------------------------------
# Interface de revisão e atualização por trecho (brief 036)
# ---------------------------------------------------------------------------


class RespostaAtualizacao(Modelo):
    """A resposta da tarefa `atualizar_trecho`."""

    decisao: Literal["mantem", "atualiza"]
    trecho_novo: str  # vazio quando mantém
    justificativa: str


class OrigemVersao(Modelo):
    """`saida/base/<rodada>/versoes/<id>_r<n>.json`: de onde veio a versão `r<n>`."""

    caso: IdOrigem
    rodada: str
    numero: Annotated[int, Field(ge=2)]
    # Brief 043: `enderecamento` é a troca pela fórmula do tipo, sem IA. Brief 054: as
    # trocas sem IA da propagação, a resposta a uma dúvida, o desfazer e o refazer.
    origem: Literal[
        "versao_correta",
        "correcao",
        "enderecamento",
        "texto_igual",
        "troca_de_forma",
        "resposta",
        "desfazer",
        "refazer",
        "subtitulo",  # brief 058: o subtítulo que a versão correta tinha perdido
    ]
    # Id da correção (K0001) ou do exemplo da versão correta que provocou a troca; na
    # troca do endereçamento, o do exemplo com a fórmula.
    causa: str
    parte: Annotated[int, Field(ge=1)]  # a posição da parte na petição
    trecho_antigo: str
    trecho_novo: str
    texto_antigo: str
    texto_novo: str
    justificativa: str
    avisos: list[str]  # o que o programa achou na petição nova
    data: datetime.datetime
    # Brief 043: o motivo e a correção da reprovação que trouxe a versão correta, para a
    # retomada gravar o evento que faltou. Com valor padrão: as origens já gravadas valem.
    motivo: str = ""
    correcao: str | None = None
    # Brief 054: no desfazer e no refazer, o trecho que volta; a decisão dele volta junto.
    restaura: str | None = None
    ocorrencias: int = 1  # quantas trocas de forma dentro do trecho
    quem: QuemRespondeu = "api"  # brief 057: na origem "correcao", quem escreveu o trecho
    so_esta_peticao: bool = False  # brief 059: a versão correta que não vai às outras


class AtualizacaoTrecho(Modelo):
    """Uma linha de `saida/correcoes/atualizacoes.jsonl`: um trecho olhado pelo agente."""

    origem: str  # id da correção (K0001) ou do exemplo da versão correta
    rodada: str
    caso: IdCaso
    trecho: str
    situacao: Literal["atualizado", "mantido", "a_revisar"]
    justificativa: str
    motivo: str  # por que ficou para o responsável, ou vazio
    versao: int | None  # a versão nova da petição, quando atualizou
    quando: datetime.datetime


class AplicacaoRevisao(Modelo):
    """Uma linha de `saida/correcoes/aplicacoes.jsonl` (brief 043): o começo e o fim de
    cada aplicação da revisão, com o que já havia no começo. Aplicação iniciada e não
    concluída foi interrompida: o resultado da retomada conta desde o começo dela."""

    rodada: str
    situacao: Literal["iniciada", "concluida"]
    eventos: int
    correcoes: int
    atualizacoes: int
    gasto_milionesimos: int
    quando: datetime.datetime
    # Brief 058: o custo máximo que o responsável confirmou; "Continuar" não passa dele.
    confirmado_milionesimos: int | None = None


# ---------------------------------------------------------------------------
# A correção que vale para o banco inteiro (brief 054)
# ---------------------------------------------------------------------------


class RegraDeForma(Modelo):
    """Uma troca de forma decidida pelo responsável, que vale em qualquer elemento."""

    id: Annotated[str, Field(pattern=r"^F\d{4}$")]
    nome: str
    decisao: str  # o que o responsável decidiu e quando
    # Brief 061: a regra que completa as citações não tem lacuna; o que ela escreve sai de
    # `dados/normas/nomes_das_leis.json` e das normas da petição.
    especie: Literal["lacuna", "citacao_completa"] = "lacuna"
    lacunas: list[str] = []  # os textos exatos que saem
    antes_de: list[str] = []  # só quando a palavra seguinte é uma destas
    para: str = ""

    @model_validator(mode="after")
    def _da_especie(self) -> RegraDeForma:
        if (self.especie == "lacuna") != bool(self.lacunas and self.antes_de and self.para):
            raise ValueError("a regra de lacuna traz lacunas, antes_de e para; a outra, nenhum")
        return self


class RegrasDeForma(Modelo):
    """`dados/acervo/regras_de_forma.json`."""

    versao: str
    regras: list[RegraDeForma]


class Reprovacao(Modelo):
    """Uma linha de `saida/acervo/reprovacoes.jsonl`: o trecho reprovado e a classificação
    dele, também quando o responsável só escreveu a versão correta."""

    rodada: str
    caso: IdOrigem
    trecho: str
    texto: str
    motivo: str
    versao: str
    classificada: CorrecaoClassificada | None  # None: a IA não respondeu no formato
    porque: str  # o que faltou, quando a IA não respondeu
    quando: datetime.datetime
    quem: QuemRespondeu = "api"  # brief 057: quem leu a correção


CamadaDaTroca = Literal["texto_igual", "troca_de_forma", "conteudo", "resposta"]


class Conjunto(Modelo):
    """Brief 062: as versões que valem juntas ou não valem. A petição consertada muda em vários
    trechos e na ficha; se uma queda deixou alguma de fora, nenhuma é lida."""

    origem: str  # o que foi aplicado: o pedido que o escreveu, ou o desfazer
    versoes: list[int]  # os números de `versoes/<id>_r<n>`
    ficha: int | None  # o número de `fichas/<id>_f<n>`


class VersaoAcervo(Modelo):
    """`saida/acervo/versoes/<id>_r<n>.json`: uma troca numa petição dos lotes ou das
    rodadas aprovadas. Gravado por último: é ele que diz que a versão existe."""

    peticao: str
    numero: Annotated[int, Field(ge=2)]
    causa: str
    camada: CamadaDaTroca
    acao: Literal["trocar", "desfazer", "refazer"]
    parte: Annotated[int, Field(ge=1)]
    codigo: str
    variante: str | None
    texto_antigo: str
    texto_novo: str
    ocorrencias: int
    justificativa: str
    sha256_original: str
    data: datetime.datetime
    junto: Conjunto | None = None  # brief 062
    # Brief 062: as correções que não alcançavam o trecho antes desta troca. Elas contam como
    # já lidas: a troca não provoca leitura paga.
    ja_lidas: list[str] = []


class CamposDaFicha(Modelo):
    """Brief 062: o que uma correção pode mudar na ficha de uma petição dos lotes."""

    situacao_de_fato: str = ""
    quando_usar: str = ""
    quando_nao_usar: str = ""
    fatos_a_substituir: list[str] = []
    pedidos: list[str] = []
    normas: list[str] = []


class VersaoFicha(Modelo):
    """`saida/acervo/fichas/<id>_f<n>.json` (brief 062). A ficha do lote é a `f1` e não muda."""

    peticao: str
    numero: Annotated[int, Field(ge=2)]
    causa: str
    acao: Literal["trocar", "desfazer", "refazer"]
    antiga: CamposDaFicha
    nova: CamposDaFicha
    justificativa: str
    sha256_original: str  # o da ficha do lote
    data: datetime.datetime
    junto: Conjunto


class CitacaoDaPeticao(Modelo):
    """Brief 062: uma citação que só se completa sabendo de que petição ela é."""

    peticao: str
    sai: str
    entra: str


class CitacoesResolvidas(Modelo):
    """`dados/acervo/citacoes_resolvidas.json`, lido pela regra das citações completas."""

    versao: str
    citacoes: list[CitacaoDaPeticao]


class Propagacao(Modelo):
    """Uma linha de `saida/acervo/propagacao.jsonl`: o trecho em que a correção não mudou
    nada. A troca feita não precisa de linha: está na versão da petição."""

    causa: str
    peticao: str
    parte: int
    situacao: Literal["mantido", "duvida", "respondida"]
    camada: CamadaDaTroca
    motivo: str
    texto: str  # o do trecho, como estava
    proposta: str  # o texto novo recusado, ou vazio
    quando: datetime.datetime
    # Brief 057: quem leu o trecho, na camada do conteúdo; brief 058: quem escreveu a proposta.
    quem: QuemRespondeu = "api"
    # Brief 058: a API já escreveu e não resolveu; pedir de novo daria no mesmo.
    esgotada: bool = False


class Triagem(Modelo):
    """Uma linha de `saida/acervo/triagens.jsonl`: a resposta da IA para um texto."""

    causa: str
    grupo: str  # a impressão do elemento, da variante e do texto
    contextos: list[str]  # tipo, área e rito das petições que a IA viu
    # "dificil", do brief 057: a LLM local não decidiu, e o caso é do responsável.
    resposta: Literal["muda", "mantem", "precisa_da_peticao", "sem_resposta", "dificil"]
    porque: str
    quando: datetime.datetime
    # Brief 055: o texto corrigido é o mesmo em todas as petições do grupo. O valor padrão é
    # o das triagens antigas: um pedido de reescrita por petição.
    vale_para_todas: bool = False
    quem: QuemRespondeu = "api"  # brief 057


class ReescritaUnica(Modelo):
    """Uma linha de `saida/acervo/reescritas.jsonl` (brief 055): o que a IA decidiu, uma vez
    só, para o texto idêntico de várias petições. Gravada antes da primeira troca."""

    causa: str
    codigo: str
    variante: str | None
    contextos: list[str]
    situacao: Literal["confirmada", "mantida", "duvida"]
    texto_antigo: str
    texto_novo: str  # vazio se não houve
    motivo: str  # a justificativa da IA ou o porquê da dúvida
    quando: datetime.datetime
    quem: QuemRespondeu = "api"  # brief 057
    conferida: bool = False  # brief 058: passou pela conferência da API
    esgotada: bool = False  # brief 058: a API escreveu e não resolveu; não se manda de novo


class NormaConferida(Modelo):
    """Uma norma que o texto novo acrescentou e o que a API disse dela (brief 059)."""

    norma: str
    frase: str
    porque: str
    sustenta: Literal["sim", "nao"]


class TrocaConferida(Modelo):
    """Uma troca escrita por uma IA e o que se decidiu dela (brief 058)."""

    codigo: str
    variante: str | None
    onde: list[str]  # petição:parte
    texto_antigo: str
    texto_novo: str
    quem: QuemRespondeu  # quem escreveu o texto novo
    # "barrada": o programa a recusou, e a API não a viu.
    resposta: Literal["serve", "nao_serve", "sem_resposta", "barrada"]
    porque: str
    visto: str  # problema antigo em outro trecho da petição, ou vazio
    normas: list[NormaConferida] = []  # brief 059: as acrescentadas pelo texto novo


class ConferenciaDeTrocas(Modelo):
    """Uma linha de `saida/acervo/conferencias.jsonl` (brief 058): um pedido de conferência
    inteiro, gravado antes da primeira troca."""

    causa: str
    trocas: list[TrocaConferida]
    quando: datetime.datetime


class ItemTriagem(Modelo):
    model_config = ConfigDict(
        extra="forbid", strict=True, frozen=True, json_schema_extra=_todos_os_campos
    )

    numero: int
    resposta: Literal["muda", "mantem", "precisa_da_peticao"]
    vale_para_todas: bool = False  # brief 055
    porque: str


class RespostaTriagem(Modelo):
    """A resposta da tarefa `triar_trechos`: um item por trecho enviado."""

    triagem: list[ItemTriagem]


class RespostaConfirmacao(Modelo):
    """A resposta da tarefa `confirmar_troca`."""

    confirmacao: Literal["serve", "nao_serve"]
    porque: str


class ItemNormaAcrescentada(Modelo):
    """Brief 059: `norma` é o número dela na lista da troca."""

    norma: int
    frase: str
    porque: str
    sustenta: Literal["sim", "nao"]


class ItemTrocaConferida(Modelo):
    model_config = ConfigDict(
        extra="forbid", strict=True, frozen=True, json_schema_extra=_todos_os_campos
    )

    numero: int
    normas_acrescentadas: list[ItemNormaAcrescentada] = []  # brief 059
    porque: str
    resposta: Literal["serve", "nao_serve"]
    visto_em_outro_trecho: str


class RespostaConferencia(Modelo):
    """A resposta da tarefa `conferir_trocas` (brief 058): um item por troca enviada."""

    trocas_conferidas: list[ItemTrocaConferida]


class ItemProposta(Modelo):
    problemas: list[str]  # os ids dos problemas de origem
    texto: str
    tipo: Literal["orientacao_ao_redator", "pergunta_ao_conferente"]
    onde_vale: Literal["todas", "tipo_de_peca", "elemento"]
    tipo_de_peca: str  # vazio, salvo quando vale para um tipo
    elemento: str  # vazio, salvo quando vale para um elemento


class RespostaPropostas(Modelo):
    """A resposta da tarefa `propor_guardrails` (brief 059)."""

    propostas_de_guardrail: list[ItemProposta]


# Brief 057: as respostas da LLM local. O `porque` vem antes da resposta.


class RespostaTemOProblema(Modelo):
    """A resposta da tarefa `local_tem_o_problema`."""

    porque: str
    resposta: Literal["tem", "nao_tem", "preciso_ver_mais"]


class RespostaJaAtende(Modelo):
    """A resposta da tarefa `local_ja_atende`."""

    porque: str
    resposta: Literal["atende", "nao_atende", "preciso_ver_mais"]


class RespostaReescrita(Modelo):
    """A resposta da tarefa `local_reescrever`."""

    justificativa: str
    trecho_novo: str


class RespostaConfirmacaoLocal(Modelo):
    """A resposta da tarefa `local_confirmar`."""

    porque: str
    confirmacao: Literal["serve", "nao_serve"]


class ItemComparado(Modelo):
    """Um texto que a API já decidiu, com a decisão da LLM local."""

    grupo: str
    texto: str
    api: Literal["muda", "mantem", "precisa_da_peticao"]
    local: Literal["muda", "mantem", "dificil"]
    porque: str  # o da LLM local
    segundos: float


class ComparacaoLocal(Modelo):
    """`saida/medicoes/<quando>_triagem_local_<causa>.json`: a LLM local contra a API."""

    causa: str
    modelo: str
    quando: datetime.datetime
    itens: list[ItemComparado]
    sem_texto: int  # decisões da API cujo texto não está mais em nenhuma versão
    ja_separados: int  # a API só os leu depois da LLM local: não servem de medida
    acerto: float | None  # dos que a API mudou, a parte que a local mudou ou separou
    minimo: float
    serve: bool | None  # None: a API não mudou nenhum, e não há o que medir


# ---------------------------------------------------------------------------
# Sugestão de elemento para trecho sem elemento, validada pelo responsável (brief 037)
# ---------------------------------------------------------------------------

AcaoSugestao = Literal["liberar_existente", "criar_novo", "mesma_sugestao"]


class FichaSugerida(Modelo):
    """A ficha de um elemento novo, nos campos e critérios do catálogo (seção 3)."""

    familia: Literal["C", "D", "E", "G", "H", "I", "J", "K"]  # a letra do código novo
    nome: str
    nivel: Annotated[int, Field(ge=1, le=4)]
    presenca: str
    peso: PesoElemento
    funcao: str
    onde_aparece: str
    fundamento: str
    subelementos: str
    consequencia: str
    erros_comuns: str
    ordem_tipica: str


class ItemSugestao(Modelo):
    trecho: str
    acao: AcaoSugestao
    codigo: str  # liberar_existente; senão vazio
    sugestao: str  # mesma_sugestao (S0001); senão vazio
    ficha: FichaSugerida | None  # criar_novo
    bloco: str  # o bloco da estrutura do tipo em que o elemento entra
    justificativa: str


class RespostaSugestaoElemento(Modelo):
    """A resposta da tarefa `sugerir_elemento`: um item por trecho sem elemento."""

    sugestoes_de_elemento: list[ItemSugestao]


EventoDeSugestao = Literal[
    "sugerida", "trecho_agrupado", "aprovada", "recusada", "validacao_desfeita"
]


class EventoSugestao(Modelo):
    """Uma linha de `saida/elementos/sugestoes.jsonl`, só acrescentado."""

    id: Annotated[str, Field(pattern=r"^S\d{4}$")]
    evento: EventoDeSugestao
    data: datetime.datetime
    rodada: str
    caso: IdCaso | None
    trecho: str | None
    tipo_peca: NomeCurto
    acao: Literal["liberar_existente", "criar_novo"]
    codigo: str  # o existente, o reservado para o novo, ou vazio
    bloco: str
    ficha: FichaSugerida | None
    justificativa: str
    observacao: str  # a do responsável, na validação
    pedido: str  # o pedido que gerou o evento, ou vazio


class LiberacaoElemento(Modelo):
    tipo: NomeCurto
    bloco: str
    codigo: CodigoElemento
    sugestao: str
    data: datetime.datetime


class ElementoNovo(Modelo):
    codigo: CodigoElemento
    elemento: ElementoCatalogo
    sugestao: str
    origem: str  # a petição e o trecho de onde veio
    data: datetime.datetime


class ComplementoCatalogo(Modelo):
    """`saida/elementos/complemento.json`: refeito dos eventos a cada validação."""

    versao_catalogo: VersaoCatalogo
    liberacoes: list[LiberacaoElemento]
    elementos_novos: list[ElementoNovo]


# ---------------------------------------------------------------------------
# Variantes de elemento (brief 038)
# ---------------------------------------------------------------------------


class VarianteElemento(Modelo):
    codigo: CodigoElemento
    id: IdVariante
    nome: str
    descricao: str
    quando_usar: str


class VariantesAprovadas(Modelo):
    """`dados/elementos/variantes_aprovadas.json`, aprovadas pelo responsável."""

    versao: str
    variantes: list[VarianteElemento]
    origem: str


class VariantePedida(Modelo):
    codigo: CodigoElemento
    variante: IdVariante
    nome: str
    descricao: str


class VariantesDoCaso(Modelo):
    """`saida/base/<rodada>/<id>_variantes.json`: a escolha, gravada antes do pedido."""

    variantes_pedidas: list[VariantePedida]


class CasoCobertura(Modelo):
    caso: CasoBase
    codigo: CodigoElemento
    variante: IdVariante


class CasosCobertura(Modelo):
    """`saida/base/<rodada>/casos_cobertura.json`: os casos que cobrem as variantes."""

    casos: list[CasoCobertura]


class RespostaClassificacaoVariante(Modelo):
    """A resposta da tarefa `classificar_variante`."""

    variante: str
    justificativa: str


class VarianteProposta(Modelo):
    id: str
    nome: str
    descricao: str
    quando_usar: str


class RespostaPropostaVariantes(Modelo):
    """A resposta da tarefa `propor_variantes`."""

    variantes: list[VarianteProposta]


EventoDeVariante = Literal["pedida", "proposta", "aprovada", "recusada", "validacao_desfeita"]


class EventoVariante(Modelo):
    """Uma linha de `saida/elementos/variantes.jsonl`, só acrescentado."""

    id: Annotated[str, Field(pattern=r"^V\d{4}$")]
    evento: EventoDeVariante
    data: datetime.datetime
    codigo: CodigoElemento
    tipos: str  # "Quais tipos?", do responsável, no pedido
    rodada: str
    caso: IdCaso | None
    trecho: str | None
    variantes: list[VarianteElemento]  # na proposta
    observacao: str  # a do responsável, na validação
    pedido: str  # o pedido à API que gerou a proposta, ou vazio


# ---------------------------------------------------------------------------
# Esquema das respostas estruturadas
# ---------------------------------------------------------------------------

MODELOS_RESPOSTA: dict[str, type[Modelo]] = {
    "RespostaFichaInicial": RespostaFichaInicial,
    "RespostaFichaEmbargos": RespostaFichaEmbargos,
    "RespostaFichaManifestacao": RespostaFichaManifestacao,
    "Extracao": Extracao,
    "RespostaChecklist": RespostaChecklist,
    "RespostaLocal": RespostaLocal,
    "RespostaDesempate": RespostaDesempate,
    "RespostaCopiaOpus": RespostaCopiaOpus,
    "RespostaVerificacao": RespostaVerificacao,
    "RespostaBase": RespostaBase,  # brief 032
    "RespostaConferenciaBase": RespostaConferenciaBase,  # brief 032
    "CorrecaoClassificada": CorrecaoClassificada,  # brief 035
    "RespostaAtualizacao": RespostaAtualizacao,  # brief 036
    "RespostaSugestaoElemento": RespostaSugestaoElemento,  # brief 037
    "RespostaClassificacaoVariante": RespostaClassificacaoVariante,  # brief 038
    "RespostaPropostaVariantes": RespostaPropostaVariantes,  # brief 038
    "RespostaTriagem": RespostaTriagem,  # brief 054
    "RespostaConfirmacao": RespostaConfirmacao,  # brief 054
    "RespostaConferencia": RespostaConferencia,  # brief 058
    "RespostaPropostas": RespostaPropostas,  # brief 059
    "RespostaTemOProblema": RespostaTemOProblema,  # brief 057
    "RespostaJaAtende": RespostaJaAtende,  # brief 057
    "RespostaReescrita": RespostaReescrita,  # brief 057
    "RespostaConfirmacaoLocal": RespostaConfirmacaoLocal,  # brief 057
}


def _proibir_campo_a_mais(no: Any) -> None:
    if isinstance(no, dict):
        if no.get("type") == "object" or "properties" in no:
            no["additionalProperties"] = False
        for valor in no.values():
            _proibir_campo_a_mais(valor)
    elif isinstance(no, list):
        for valor in no:
            _proibir_campo_a_mais(valor)


def esquema_resposta(modelo: type[BaseModel]) -> dict[str, Any]:
    """Esquema JSON do modelo, com campo a mais proibido em todos os níveis."""
    esquema = modelo.model_json_schema()
    _proibir_campo_a_mais(esquema)
    return esquema


# ---------------------------------------------------------------------------
# Configuração (brief 004): espelho exato de config/config.toml e config/gasto.toml
# ---------------------------------------------------------------------------


def _vazio_e_ausente(valor: Any) -> Any:
    """Valor pendente e vazio no config.toml é lido como ausente."""
    return None if valor == "" else valor


TextoOuAusente = Annotated[str | None, BeforeValidator(_vazio_e_ausente)]
NomeModelo = Literal["opus", "sonnet", "haiku"]
Esforco = Literal["low", "medium", "high", "xhigh", "max"]


class PrecoModelo(Modelo):
    id: str
    preco_entrada_centavos_por_milhao: Centavos
    preco_saida_centavos_por_milhao: Centavos


class PrecoModeloComFaixa(PrecoModelo):
    limite_entrada_tokens_do_preco: int
    preco_entrada_acima_do_limite_centavos_por_milhao: Centavos
    preco_saida_acima_do_limite_centavos_por_milhao: Centavos


class ConfigModelos(Modelo):
    data_conferencia: datetime.date
    opus: PrecoModelo
    sonnet: PrecoModelo
    haiku: PrecoModeloComFaixa


class ConfigTarefa(Modelo):
    modelo: NomeModelo
    esforco: Esforco
    teto_saida_tokens: int


class ConfigTarefas(Modelo):
    ficha: ConfigTarefa
    redacao_risco_baixo: ConfigTarefa
    extracao: ConfigTarefa
    checklist: ConfigTarefa
    redacao_risco_medio: ConfigTarefa
    redacao_risco_alto: ConfigTarefa
    conferencia_opus: ConfigTarefa
    copia_com_erro: ConfigTarefa
    verificacao_copia: ConfigTarefa
    base_redacao: ConfigTarefa  # brief 032
    base_conferencia: ConfigTarefa  # brief 032
    classificar_correcao: ConfigTarefa  # brief 035
    atualizar_trecho: ConfigTarefa  # brief 036
    sugerir_elemento: ConfigTarefa  # brief 037
    classificar_variante: ConfigTarefa  # brief 038
    propor_variantes: ConfigTarefa  # brief 038
    triar_trechos: ConfigTarefa  # brief 054
    confirmar_troca: ConfigTarefa  # brief 054
    conferir_trocas: ConfigTarefa  # brief 058
    propor_guardrails: ConfigTarefa  # brief 059


class ConfigApi(Modelo):
    modo_chamada: str
    esperas_novas_tentativas_segundos: list[int]
    divisor_caracteres_por_token: float


class ConfigVolume(Modelo):
    pecas_por_tipo: int
    copias_opus_por_peca_boa: int
    copias_programa_por_peca_boa: int
    fracao_copias_opus_sutis: float
    versoes_maximas: int


class ConfigPlanoB(Modelo):
    normal_a_partir_de_pecas_boas: int
    faixa_media_de: int
    faixa_media_ate: int
    copias_opus_por_peca_boa_faixa_media: int
    inconclusivo_abaixo_de: int


class ConfigSemelhanca(Modelo):
    limite: float
    palavras_por_trecho: int


class ConfigModeloLocal(Modelo):
    nome: str
    etiqueta_completa: TextoOuAusente
    digest: TextoOuAusente
    porta: int
    num_ctx: int
    num_ctx_alternativo: int
    fracao_limite_contexto_ensaio: float
    divisor_caracteres_por_token: float
    fracao_maxima_contexto_lido: float
    porteiro_espera_maxima_minutos: int
    fracao_pecas_risco_baixo: float


class ConfigJanelaLocal(Modelo):
    inicio: datetime.time
    fim: datetime.time


class ConfigValvula(Modelo):
    espera_risco_medio_horas: int
    espera_risco_alto_dias: int
    fracao_sem_local_para_ressalva: float


class ConfigReferenciasLegais(Modelo):
    ano_das_fichas: int
    salario_minimo_centavos: Centavos
    salario_minimo_norma: str
    salario_minimo_data_conferencia: datetime.date
    alcada_em_salarios_minimos: int


class ConfigDdds(Modelo):
    inexistentes: list[int]
    data_conferencia: datetime.date


class ConfigCriterios(Modelo):
    taxa_minima: float
    limite_inferior_minimo: float
    confianca: float
    pontos_dependencia_opus: int
    minimo_copias_julgamento: int
    fracao_maxima_pecas_boas_reprovadas: float
    custo_marginal_maximo_centavos: Centavos
    piso_pecas_por_tipo: int
    fracao_fichas_reprovadas_por_tipo: float
    rejeitadas_para_banco_nao_confiavel: int
    existentes_para_banco_filtrado: int


class ConfigAmostras(Modelo):
    copias_aceitas: int
    descartadas_nao_viu_erro: int
    ensaio_copias_aceitas_maximo: int
    ensaio_descartadas_maximo: int


class ConfigMatriz(Modelo):
    tentativas_maximas: int
    fracao_maxima_por_materia: float
    dias_uteis_de_folga: int
    anos_maximos_dos_fatos: int


class ConfigFichas(Modelo):
    retornos_ao_haiku: int
    fichas_novas_por_casa: int


class ConfigTrecho(Modelo):
    teto_tokens: int


class ConfigAncora(Modelo):
    termos_minimos: int
    letras_do_radical: int
    letras_minimas: int
    fracao_maxima_fora_da_mencao: float
    palavras_maximas_mencao: int


class ConfigErros(Modelo):
    fracao_maxima_regiao: float
    diferenca_minima_valor_trocado: float


class ConfigComparacao(Modelo):
    diferenca_maxima_arredondamento: float


class ConfigRevisao(Modelo):
    """A página de revisão (brief 036)."""

    porta_inicial: int
    portas_tentadas: int
    aviso_estimativa_centavos: Centavos
    aprovados_no_pedido: int


class ConfigAcervo(Modelo):
    """A correção que vale para o banco inteiro (brief 054)."""

    pasta_dos_lotes: str
    limite_por_aplicacao_centavos: Centavos
    trechos_por_triagem: Annotated[int, Field(ge=1)]
    peticoes_por_confirmacao: Annotated[int, Field(ge=1)]  # brief 055
    # Brief 057: a LLM local.
    fracao_maxima_removida: Annotated[float, Field(gt=0, le=1)]
    fracao_minima_de_acerto: Annotated[float, Field(gt=0, le=1)]
    teto_saida_local_tokens: Annotated[int, Field(ge=1)]
    # Brief 058: a conferência da API sobre o que a LLM local escreveu.
    trocas_por_conferencia: Annotated[int, Field(ge=1)]
    fracao_maxima_recusada: Annotated[float, Field(gt=0, le=1)]
    escritos_para_avisar: Annotated[int, Field(ge=1)]


class ConfigGuardrails(Modelo):
    """As regras tiradas dos erros repetidos nos lotes (brief 059)."""

    maximo_de_propostas: Annotated[int, Field(ge=1)]
    minimo_de_peticoes: Annotated[int, Field(ge=1)]
    alarmes_falsos: list[str]  # as petições cujo problema não existe
    saida_provavel_tokens: Annotated[int, Field(ge=1)]  # para o custo provável


class ConfigElementos(Modelo):
    """O catálogo de elementos em uso e o mapa dele (brief 043, G8)."""

    catalogo: str
    mapa: str


class ConfigBase(Modelo):
    """O comando `base` (brief 043, A23)."""

    versoes: int
    semente_do_sorteio: int
    lidos_no_sorteio: int


class ConfigBanco(Modelo):
    """O banco de exemplos (brief 043, A23)."""

    oferecidos_por_codigo: int
    erros_para_sair: int


class ConfigVariantes(Modelo):
    """A proposta de variantes (brief 043, A23)."""

    trechos_na_proposta: int
    minimo_na_proposta: int
    maximo_na_proposta: int


class Configuracao(Modelo):
    """Espelho exato de config/config.toml (brief 002)."""

    modelos: ConfigModelos
    tarefas: ConfigTarefas
    api: ConfigApi
    volume: ConfigVolume
    plano_b: ConfigPlanoB
    semelhanca: ConfigSemelhanca
    modelo_local: ConfigModeloLocal
    janela_local: ConfigJanelaLocal
    valvula: ConfigValvula
    referencias_legais: ConfigReferenciasLegais
    ddds: ConfigDdds
    criterios: ConfigCriterios
    amostras: ConfigAmostras
    matriz: ConfigMatriz
    fichas: ConfigFichas
    trecho: ConfigTrecho
    ancora: ConfigAncora
    erros: ConfigErros
    comparacao: ConfigComparacao
    revisao: ConfigRevisao  # brief 036
    elementos: ConfigElementos  # brief 043
    base: ConfigBase  # brief 043
    banco: ConfigBanco  # brief 043
    variantes: ConfigVariantes  # brief 043
    acervo: ConfigAcervo  # brief 054
    guardrails: ConfigGuardrails  # brief 059


class Gasto(Modelo):
    """Espelho exato de config/gasto.toml (brief 002)."""

    alerta_centavos: Centavos
    corte_centavos: Centavos
