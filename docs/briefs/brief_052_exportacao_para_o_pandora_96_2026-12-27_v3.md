# Brief 052, versão 3: exportação das petições para o pandora_96

**Tipo:** feat
**Trilha:** média. Só a pasta `exportacao/`, fora dos arquivos congelados: o ensaio não precisa ser refeito.
**Depende de:** briefs 050, 051 e 060, entregues, e o comando `campos tudo` já rodado pelo responsável. Para enviar petição que cite o art. 18 do CDC, como a B06, também a parte B do brief 049, versão 2: sem ela, o pandora_96 recusa a petição
**Ramo e pasta:** `correcoes-antes-do-ensaio`, em `~/github/pet_sint_043`
**Entrega:** `scripts/entregar.sh 052`

> **O que mudou da versão 2 (27/12/2026):** o resumo é o do brief 060, `trocar` leva os campos com nome, cada componente leva também o texto para o agente, e petição sem mapa não sai (seções 1, 2, 5 e 7). O resto é igual à versão 2.

## Objetivo

**Decisões do responsável (24 e 25/12/2026).**

- As petições saem no formato da proposta 4.1, seção 3.
- Toda lei ou jurisprudência citada vai com o link da página oficial, para quem usar o documento poder conferir. O pet_sint entrega dados: não sabe quem vai gerar o documento nem em que formato.
- A exportação não abre links. Ela envia o texto e o link, e o pandora_96 confere.
- Tipo, área, matéria, elemento e norma novos entram sempre. O programa nunca recusa um valor por ser novo.

**Estado final.**

```
uv run python -m exportacao exportar --rodada b01 [--lote-de-teste] [--peticoes B02,B05] [--so-conferir]
```

grava `saida/exportacoes/peticoes_<AAAAMMDD-HHMMSS>/` com `petition/<rodada>_<caso>.txt`, `componentes_petition.yaml`, `exemplos_de_corte_v1.json` e `manifesto.json`. O manifesto traz as petições exportadas, as recusadas e o motivo de cada recusa. O pandora_96 move os arquivos que lê: a pasta exportada é sempre uma cópia, e uma exportação nova nunca reescreve a anterior.

Este brief exporta a **base** (`b01` e as próximas bases).

## 1. Cabeçalho

Cada valor é escrito como JSON numa linha, que também é YAML válido.

| Campo | Valor |
|---|---|
| `document_title` | rótulo do tipo, dois-pontos e tese |
| `petition_type` | rótulo do tipo, como se escreve |
| `legal_category_1` | `privado`, pela tabela `exportacao/dados/ramo_por_area.json` |
| `legal_category_2` | lista com a área da ficha |
| `legal_category_3` | matéria da ficha |
| `language`, `natureza_origem`, `external_source` | `pt`, `sintetico`, `pet_sint` |
| `external_id` | `pet_sint:peca:<rodada>_<caso>`; nunca muda |
| `version` | número da **versão atual** da petição, inteiro. Não é o `versao_aprovada` da ficha, que não acompanha as correções |
| `rito` | rito da ficha |
| `rito_codigo` | `juizado_especial_civel` ou `procedimento_comum`, conforme o rito |
| `polo` | polo da ficha |
| `tese`, `situacao_de_fato`, `pedidos`, `quando_usar`, `quando_nao_usar`, `fatos_a_substituir` | como na ficha |
| `plain_language_summary` | o `resumo` do mapa atual (`campos.mapa_atual`, brief 060) |
| `problema`, `momento`, `provas` | os do mapa atual |
| `document_components` | seção 2 |
| `ready_paragraphs` | `inicio`, `fim`, `etiqueta` e `confianca`, do brief 051 |
| `source_metadata` | seção 4 |

`ramo_por_area.json` tem as áreas de hoje, todas `privado`. Área nova, ainda sem ramo na tabela, não recusa a petição: ela sai sem `legal_category_1`, com aviso no manifesto de qual linha acrescentar.

## 2. Componentes

`document_components`: `lista: peticao`, `versao` da lista (brief 050) e `itens`.

| Campo | Valor |
|---|---|
| `codigo`, `variante`, `inicio`, `fim`, `subtitulo`, `grupo` | brief 051 |
| `nome`, `funcao` | os da lista do brief 050 |
| `obrigatorio` | código entre os obrigatórios do tipo |
| `modelo` | id do modelo, só no grupo `formal`, por `modelo_do_componente` |
| `trocar` | lista, na ordem do texto, uma entrada por campo, sem repetir: `campo` (o nome), `exemplo` (vazio no campo que já era campo), `ocorrencias` (início e fim, contados no texto do componente), `conta`, `dado`, `papel` e `ordem`. Documento numerado ("doc. 3") entra com `dado: documento` |
| `texto_para_o_agente` | o texto do componente com os campos no lugar dos dados. É campo extra |
| `normas` | seção 3 |

## 3. Normas de cada componente

Uma entrada por dispositivo citado naquele componente, sem repetir. É campo extra: o pandora_96 já aceita campo extra no componente.

| Campo | Exemplo |
|---|---|
| `norm_type` | `lei`; Constituição: `constituicao`; enunciado: `sumula`, `tema` |
| `norm_identifier` | `13105/2015`; Constituição: `1988` |
| `document_title` | "Código de Processo Civil (Lei 13.105/2015)" |
| `dispositivo` | "art. 300, § 3º" |
| `citacao_literal` | como está no texto, lista |
| `main_text` | texto oficial guardado na tabela de normas |
| `texto_integral` | `false` quando o texto guardado tem "(...)" |
| `source_url` | link oficial: a `fonte` da tabela de normas, copiada como está |
| `capturado_em` | `data_conferencia` da tabela |
| `current_status` | `vigente` |
| `external_id` | só em enunciado: o identificador do claw_precedentes, como `STJ:SUMULA:479` |
| `lei_identificada_pelo_programa` | `true` no caso abaixo |

Os cinco diplomas de hoje: CPC `13105/2015`, CDC `8078/1990`, Código Civil `10406/2002`, Lei 9.099 `9099/1995` e Constituição `1988`. Ficam em `exportacao/dados/diplomas.json`. Diploma novo, que já está na tabela de normas e ainda não está nesse arquivo, não recusa a petição: a norma sai com nome, dispositivo, texto e link, sem `norm_identifier`, e com aviso no manifesto.

**De onde é o link.** A exportação só copia a `fonte`. A regra é para quem escreve a tabela de normas:

| Redação do dispositivo | Link |
|---|---|
| De hoje ou da publicação original | o do Planalto. Quando ele não abre, o pandora_96 procura o texto nas páginas da Câmara da mesma lei, se ela estiver na tabela dele. Os cinco diplomas de hoje estão |
| `cdc_art18` | o da Câmara, pela parte B do brief 049, versão 2 |
| Outra, que não é a original nem a de hoje | o da página da Câmara da lei que deu aquela redação. Com link do Planalto, o pandora_96 recusa enquanto o Planalto não abrir |

Com link da Câmara, o pandora_96 acrescenta o aviso "norma federal: prefira o link de planalto.gov.br". Ele não impede a entrada.

Hoje nenhum dos 56 dispositivos está no terceiro caso (conferido em 25/12/2026). A tabela não tem campo que diga qual é a redação, e `current_status` sai sempre `vigente`. Antes de entrar a primeira redação antiga, o responsável decide como marcá-la. Até lá, isso é pendência, e não trabalho deste brief.

**Artigo sem o nome da lei.** Em 9 petições da base há 24 citações assim, como "(art. 927)". O texto não muda. A lei é achada nesta ordem:

1. a que vem escrita logo depois, na mesma frase e antes de outro artigo: "art. 3º, caput e I, da Lei 9.099/1995";
2. a única lei da tabela que tem aquele artigo;
3. entre as que têm, a última citada antes, no mesmo componente.

Sem resposta, a petição é recusada. O teste usa as 24, com o resultado certo:

| Petições | Citação | Lei |
|---|---|---|
| B01, fundamentos | art. 3º, I; art. 3º, § 2º; art. 14, § 1º | Lei 9.099 |
| B01, fundamentos | arts. 186, 187 e 927 | Código Civil |
| B01, B02, B03, B04, B05, B07, B09, valor da causa | art. 292, V | CPC |
| B02, valor da causa | art. 292, VI | CPC |
| B04, fundamentos | arts. 737 e 734 | Código Civil |
| B04, fundamentos | art. 14, § 3º, I | CDC |
| B05, fundamentos | art. 3º, caput e I | Lei 9.099 (regra 1; a regra 3 daria CDC, errado) |
| B06, fundamentos | art. 18 (três vezes) | CDC |
| B07, fundamentos | arts. 187 e 927 | Código Civil |
| B10, fundamentos | art. 14, § 3º | CDC |

## 4. Procedência

`source_metadata`: `texto_sha256` (com o prefixo `sha256:`), `rodada`, `versao_catalogo`, `versao_da_lista`, `versao_tabela_normas`, `versao_da_regra_de_corte`, SHA-256 dos dois pedidos de classificação, `modelo`, `digest`, opções, `commit` do pet_sint, `aviso_fontes` ("Ao gerar documento com este texto, mostre a fonte oficial de cada norma citada.") e, só no lote de teste, `lote_de_teste: true`.

## 5. Quando a petição é recusada

1. Não foi aprovada pela conferência, ou o responsável a reprovou.
2. Tem trecho esperando a leitura dele (`fabrica.pendencia`). **Só esta condição é dispensada com `--lote-de-teste`.**
3. Tem componente sem código, ou sem variante quando o elemento tem variantes. A marca é exceção.
4. Tem componente formal sem um modelo.
5. Tem parágrafo sem classificação válida. A mensagem dá o comando `classificar`.
6. Cita norma fora da tabela, ou com artigo que nenhuma das regras da seção 3 resolveu.
7. Não tem mapa de campos da versão atual (brief 060). A mensagem dá o comando `uv run python -m campos tudo`.
8. Falha numa das conferências do próprio arquivo: as onze causas de recusa da seção 4.3 de `brief_para_pet_sint_situacao_do_pandora_96_2026-12-25.md`, refeitas aqui antes de gravar.

`--so-conferir` mostra o resultado de cada petição e não grava nada.

**Situação em 25/12/2026.** Das 20 petições da base, 14 têm trecho a ler, e B01, B03 e B11 têm a representação sem variante. Prontas nas condições 1 a 4: B02, B05, B06, B08, B09 e B10. Para o **lote de teste**: 17, todas menos B01, B03 e B11. A variante se escolhe na página de revisão.

## 6. Arquivos-alvo

- `exportacao/normas.py`, `exportacao/exportar.py`, `exportacao/__main__.py`
- `exportacao/dados/ramo_por_area.json`, `exportacao/dados/diplomas.json`
- `testes/test_exportacao_normas.py`, `testes/test_exportacao_exportar.py`
- `docs/contrato_exportacao_pandora_96_v2.md` (este formato, com um exemplo de dados falsos)
- `docs/ARQUITETURA.md`, `docs/PLAN.md`, `docs/docs/pendencias_para_o_computador.md` e o relatório `docs/docs/doc_052_exportacao_para_o_pandora_96_<data>.md`

## 7. Aceite

1. Um teste para cada motivo de recusa da seção 5.
2. O texto exportado tem o SHA-256 declarado e é o da versão atual, também quando a petição foi corrigida.
3. `version` sobe depois de uma correção.
4. As 24 citações da seção 3 dão a lei certa.
5. Componente sem norma sai com lista vazia. A mesma norma citada duas vezes no componente dá uma entrada.
6. Tipo, área, matéria, elemento e diploma que nunca existiram são exportados, com aviso quando faltar o ramo ou o número da lei.
7. Duas execuções dão o mesmo conteúdo em pastas diferentes.
8. Em execução só de leitura sobre `~/github/pet_sint/saida`, com classificação e mapas falsos e gravação em pasta temporária, `--lote-de-teste` aceita 17 petições. O programa de conferência do pandora_96 (`pandora/contracts/document_components.py`), rodado à parte e só para leitura, aceita as 17. Se der outro número, relatar.
9. `source_url` é igual à `fonte` da tabela, tanto do Planalto quanto da Câmara.
10. A exportação inteira roda com a rede bloqueada no teste, sem nenhuma tentativa de conexão.
11. Trocando, em `texto_para_o_agente`, cada campo pelo exemplo, o resultado é o texto do componente, letra por letra.
12. O resumo exportado é o do mapa. Petição corrigida depois do mapa, com frase de número mudada, é recusada pela condição 7.
13. Nenhum arquivo congelado muda. Gate verde.

## 8. Limites

- Nada é escrito no pandora_96 nem em banco nenhum. A entrada é comando dele, por ordem do responsável.
- Nenhuma chamada à API, ao modelo local nem à internet, na construção e no uso. Link que não abre nunca impede a exportação, porque ela não abre nenhum.
- **Fora deste brief:** as petições da fábrica (ensaios e rodada) e as dos lotes. As dos lotes precisam antes passar pela página de revisão, trocar `___` por `[Nº]`, dar código a 152 trechos em 77 petições e decidir uma petição com duas versões válidas (`L07_081`).
- O que o brief não cobre vira pendência no relatório.
