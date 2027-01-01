# Contrato da exportação para o pandora_96, versão 2

Brief 052, 2027-01-01. O que `python -m exportacao exportar` grava, para quem lê do lado de lá. Os dados dos exemplos são falsos.

## 1. A pasta

`saida/exportacoes/peticoes_<AAAAMMDD-HHMMSS>/`:

| Arquivo | O que é |
|---|---|
| `petition/<id>.txt` | uma petição, como `petition/L06_081.txt` |
| `componentes_petition.yaml` | a lista de componentes de que os códigos vêm |
| `exemplos_de_corte_v1.json` | os exemplos da regra de corte dos parágrafos |
| `manifesto.json` | o que saiu, o que não saiu e por quê |

O manifesto é gravado por último: pasta sem ele é de uma exportação que parou no meio. Exportação nova nunca reescreve a anterior.

## 2. O arquivo da petição

Dados entre duas linhas `---`, uma linha vazia e o texto. Cada valor é JSON numa linha só, que também é YAML. Campo sem dado não é escrito.

```
---
document_title: "Mandado de Segurança: excesso de prazo"
petition_type: "Mandado de Segurança"
legal_category_1: "publico"
legal_category_2: ["Penal"]
legal_category_3: "excesso_de_prazo"
language: "pt"
natureza_origem: "sintetico"
external_source: "pet_sint"
external_id: "pet_sint:peca:L99_001"
version: 1
rito: "Comum"
polo: "autor"
tese: "excesso de prazo"
situacao_de_fato: "Situação inventada."
pedidos: ["Soltar"]
quando_usar: "Quando há excesso."
quando_nao_usar: "Sem excesso."
fatos_a_substituir: ["Dias de prisão"]
plain_language_summary: "Resumo falso."
problema: "Problema falso."
momento: "Momento falso."
provas: ["Prova falsa."]
document_components: {"lista": "peticao", "versao": "7.2", "itens": [ … ]}
ready_paragraphs: [ … ]
source_metadata: { … }
---

DOCUMENTO SINTÉTICO — FICTÍCIO

## Bloco 1
…
```

- **`external_id`** nunca muda. **`version`** sobe a cada correção da petição.
- **`rito_codigo`** (`juizado_especial_civel` ou `procedimento_comum`) só vai quando o rito é um desses dois.
- **`legal_category_1`** falta quando a área não está em `exportacao/dados/ramo_por_area.json`; o manifesto avisa.
- **As posições** contam caracteres no texto depois da segunda linha `---`, sem os espaços das pontas.

## 3. `source_metadata`

| Campo | Valor |
|---|---|
| `texto_sha256` | `sha256:` e a impressão do texto |
| `origem` | `base` ou `lotes` |
| `leitura_humana` | `feita` ou `pendente` |
| `conferir_na_fonte` | `true`, só na petição que espera conferência na fonte |
| `versao_catalogo`, `versao_da_lista`, `versao_da_regra_de_corte` | as versões usadas |
| `relatorio_das_normas` | o relatório de onde vem a conferência de cada norma |
| `modelo_da_classificacao`, `digest_da_classificacao` | o modelo dos parágrafos |
| `modelo_do_mapa` | o modelo dos campos e do resumo |
| `commit` | a versão do programa; falta se a pasta não é um repositório |
| `aviso_fontes` | "Ao gerar documento com este texto, mostre a fonte oficial de cada norma citada." |
| `lote_de_teste` | `true`, só no lote de teste |

## 4. Um componente

```json
{
  "codigo": "C11",
  "variante": null,
  "inicio": 67,
  "fim": 134,
  "grupo": "proprio",
  "subtitulo": "Bloco 2",
  "nome": "Exposição dos fatos",
  "funcao": "Narrar os fatos que fundam o pedido (causa de pedir remota)",
  "obrigatorio": false,
  "modelo": null,
  "trocar": [
    {"campo": "[DIAS DE PRISÃO]", "exemplo": "40",
     "ocorrencias": [{"inicio": 32, "fim": 34, "texto": "40"}],
     "conta": null, "dado": "numero", "papel": null, "ordem": null},
    {"campo": "[NOME DO REQUERIDO]", "exemplo": "",
     "ocorrencias": [{"inicio": 41, "fim": 60, "texto": "[NOME DO REQUERIDO]"}],
     "conta": null, "dado": "nome", "papel": "polo_passivo", "ordem": 2}
  ],
  "texto_para_o_agente": "## Bloco 2\n\nO réu está preso há [DIAS DE PRISÃO] dias. [NOME DO REQUERIDO] negou.",
  "normas": []
}
```

- **`grupo`**: `marca`, `formal`, `proprio` ou `repetido`. Só a marca pode vir sem `codigo`.
- **`trocar`**: as posições contam dentro do componente. `exemplo` vazio quer dizer que o texto já traz o campo entre colchetes. Trocando em `texto_para_o_agente` cada campo com exemplo pelo `texto` da ocorrência, na ordem, volta o texto do componente, letra por letra.
- **`modelo`**: o id do modelo formal na lista; vazio quando não há um que sirva.

## 5. Uma norma

```json
{
  "norm_type": "decreto_lei",
  "norm_identifier": "3689/1941",
  "document_title": "Código de Processo Penal (Decreto-Lei 3.689/1941)",
  "dispositivo": "art. 41",
  "citacao_literal": ["art. 41 do CPP – Decreto-Lei 3.689/41"],
  "main_text": "Texto oficial.",
  "texto_integral": true,
  "source_url": "https://www.planalto.gov.br/ccivil_03/lei.htm",
  "capturado_em": "2027-01-01",
  "current_status": "vigente",
  "conferencia": "confirmada"
}
```

| `conferencia` | O que quer dizer |
|---|---|
| `confirmada` | a página oficial traz a norma; `current_status` é `vigente` |
| `revogada` | a página diz que foi revogada; a petição sai assim mesmo |
| `nao_provada` | o programa não conseguiu conferir; não quer dizer errada |
| `nao_identificada` | o programa não sabe que norma é; só vêm `norm_type: outra` e `citacao_literal` |

- **Norma que a página mostra que não existe** impede a petição de sair.
- **`main_text`** pode ter "(...)" onde a página tem um trecho riscado. Aí `texto_integral` é `false`, e cada pedaço está contínuo na página.
- **`source_url`** vazio: não há link que o pandora_96 aceite para esse tipo. Se há um oficial em outro site (CARF, CRPS), ele vai em `link_oficial`.
- **`external_id`** da norma: só em súmula, tema e orientação jurisprudencial achados no claw_precedentes. A súmula do CARF e o enunciado do CRPS saem confirmados sem ele (brief 065).
- **Fonte em PDF** (brief 065): o texto que passa de uma folha para a outra vem sem o número da página, e por isso não aparece contínuo no arquivo.
- **Ato das Disposições Constitucionais Transitórias** e enunciado do CRPS saem como `outra`, com o nome em `document_title`: nenhum dos tipos da lista os distingue.

## 6. Um parágrafo

```json
{"inicio": 67, "fim": 134,
 "etiqueta": {"estrutural": {"document_subtype": "mandado_de_seguranca"},
              "teorico": {"legal_category_2": "processo_penal", "legal_category_3": "prisao_preventiva"},
              "factual": {"descriptor": "tempo_de_prisao"}},
 "confianca": {"area": 0.9, "assunto": 0.7}}
```

`origem` só aparece no parágrafo que não foi classificado pelo modelo local.

## 7. O manifesto

`sairam`, `nao_sairam_total`, `peticoes` (id, arquivo, `version` e `texto_sha256`), `nao_sairam` (por motivo, com as petições e o porquê), `nao_provadas`, `nao_identificadas` e `revogadas` (cada norma com as petições que saíram com ela), `avisos`, e a data e as versões usadas.
