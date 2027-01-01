# Brief 052, versão 4: exportação das petições para o pandora_96, base e lotes

**Tipo:** feat
**Trilha:** média. `exportacao/` e `scripts/`, fora dos arquivos congelados: nenhum ensaio precisa ser refeito.
**Depende de:** briefs 050, 051, 060, 061, 062, 063 e 064, entregues
**Ramo e pasta:** `correcoes-antes-do-ensaio`, em `~/github/pet_sint_043`
**Entrega:** `scripts/entregar.sh 052`
**Substitui:** a versão 3 (27/12/2026), que só exportava a base e nunca foi executada

## Objetivo

Exportar as 1.506 petições do banco (20 da base e 1.486 dos lotes) no formato que o pandora_96 recebe, com toda norma citada ligada à página oficial, e sem nenhuma petição com erro conhecido.

**Decisões do responsável que valem aqui.**

- É proibida norma ou súmula inventada. Norma que a página oficial mostra que não existe impede a saída da petição.
- Toda lei ou jurisprudência vai com o link oficial, quando for viável. Norma revogada vale: ela existiu.
- As classificações do pet_sint saem como estão. Tipo, área, matéria, elemento e norma novos nunca são motivo de recusa.
- A leitura humana fica para depois. Até ela acontecer, a petição só sai em **lote de teste**.
- O texto das petições não muda. O pet_sint não grava no pandora_96.

**Estado final.** Três comandos, todos sem custo, sem API e sem modelo local:

```
uv run python scripts/conferir_normas.py --peticoes --precedentes <arquivo.jsonl>
uv run python -m exportacao exportar --de todas --lote-de-teste --so-conferir
uv run python -m exportacao exportar --de todas --lote-de-teste
```

Só o primeiro abre páginas da internet. A exportação não abre nenhuma.

## 1. Conferência das normas de todas as petições

`scripts/conferir_normas.py` ganha `--peticoes`. Ele lê a **versão atual** de cada petição do banco (`fabrica.acervo`), e não o arquivo original do lote.

**Leitura das normas.** Função nova em `exportacao/normas.py`, usada pela conferência e pela exportação, para as duas verem as mesmas normas:

1. a petição é dividida por `componentes.dividir`;
2. os textos dos componentes passam juntos por `completar_partes`, com as normas da ficha e a petição inteira. Serve só para saber de que lei é cada artigo: o texto completado não é gravado nem exportado;
3. leis: `lista.Leitor.normas`;
4. súmulas, temas: `precedentes_do_texto`, hoje em `scripts/conferir_normas.py`. Passa para `exportacao/normas.py`, e o script a importa de lá. Ela lê "Súmula 479 do Superior Tribunal de Justiça", que o `Leitor` não lê. O que as duas leem entra uma vez só;
5. o que nenhuma identifica fica como norma não identificada.

**Conferência.** A mesma da lista (`_da_lista`, `conferir_precedente`), com os endereços de `paginas_das_leis`. Uma página por vez, com pausa, e a cópia do dia reaproveitada. Grava `relatorio*.json` e `.md` na pasta do dia, com `peticoes` no `escopo`.

**Medido em 01/01/2027** sobre uma cópia dos dados: 4.419 dispositivos diferentes de 180 leis, 10 deles de 9 leis sem endereço; 204 súmulas e temas, 187 já confirmados pela exportação do claw_precedentes; cerca de 170 páginas a abrir, perto de 15 minutos.

**Texto oficial.** O que vai em `main_text` é o `texto_oficial` do relatório, com dois ajustes feitos em `exportacao/normas.py`:

- sem a pontuação e os espaços do começo (". A citação será feita" vira "A citação será feita");
- contínuo na página. O pandora_96 procura o texto na página inteira, com o que está riscado. Onde a leitura pulou um trecho riscado no meio, entra "(...)", que é a marca que ele entende. Para isso, a conferência grava o texto já com "(...)". Medida de hoje: de 682 textos da lista conferidos contra o leitor do pandora_96, 663 batem e 19 não, por esse motivo.

## 2. Dados que já vêm decididos neste brief

O executor grava as tabelas como estão. Nenhuma pede escolha do responsável.

### 2.1 Elemento dos 152 trechos sem código

`exportacao/dados/codigos_dos_trechos.json`, no formato petição, número do trecho (`Trecho.parte`) e código. Lidos um a um em 01/01/2027. Vale só na exportação e só enquanto o trecho estiver `sem_codigo` no banco; código dado na página vence a tabela.

**C08 (10):** L02_06:9 L02_07:11 L02_08:9 L02_09:9 L02_10:11 L06_071:12 L06_072:13 L06_073:13 L06_074:13 L06_075:12

**C11 (53):** L01_01:6 L01_02:6 L01_02:7 L01_04:6 L01_05:6 L01_06:7 L01_06:8 L01_07:7 L01_08:7 L01_09:7 L01_10:7 L01_10:8 L01_11:7 L01_12:7 L01_13:7 L01_14:7 L01_15:7 L01_19:7 L02_11:7 L02_12:7 L02_13:7 L02_13:8 L02_14:7 L02_15:7 L02_16:7 L02_17:6 L02_18:7 L02_19:7 L02_20:7 L03_01:7 L03_02:7 L03_03:7 L03_04:7 L03_05:7 L04_01:7 L04_01:8 L04_02:7 L04_03:7 L04_03:8 L04_04:7 L04_05:7 L04_05:8 L04_06:7 L04_07:7 L04_09:7 L04_10:7 L04_28:6 L05_04:7 L05_11:7 L05_31:9 L01_03_v2:6 L01_03_v2:7 L01_17_v2:9

**C12 (49):** L01_04:7 L01_07:8 L01_08:8 L01_08:9 L01_09:8 L01_13:8 L01_14:9 L02_11:8 L02_12:8 L02_12:9 L02_13:9 L02_14:8 L02_15:8 L02_16:8 L02_18:8 L02_19:8 L02_20:8 L02_21:8 L02_22:9 L02_23:8 L02_24:7 L02_25:10 L03_01:8 L03_02:8 L03_03:8 L03_04:8 L03_05:8 L03_18:8 L03_24:8 L04_02:8 L04_04:8 L04_05:9 L04_08:8 L04_09:8 L04_17:8 L04_18:8 L04_19:8 L04_20:9 L04_22:9 L04_23:8 L04_25:9 L05_04:10 L05_24:8 L13_020:11 L13_031:14 L13_032:13 L13_033:14 L13_034:15 L13_035:15

**C13 (40):** L01_01:8 L01_02:8 L01_04:8 L01_05:8 L01_06:9 L01_07:11 L01_08:10 L01_09:9 L01_10:9 L01_11:8 L01_13:9 L01_14:10 L01_15:8 L02_11:9 L02_12:10 L02_13:10 L02_14:9 L02_15:9 L02_16:9 L02_17:7 L02_18:9 L02_19:9 L02_20:9 L03_01:9 L03_03:9 L03_04:9 L03_05:9 L04_01:9 L04_02:9 L04_03:9 L04_04:9 L04_05:11 L04_07:9 L04_08:9 L04_09:9 L04_18:9 L04_20:10 L04_22:10 L05_04:13 L01_03_v2:8

### 2.2 Classificação dos 41 parágrafos que o modelo local não conseguiu

`exportacao/dados/classificacao_a_mao.json`. A chave é o começo (16 caracteres) do SHA-256 do texto do parágrafo. Confiança 0,8 nas duas perguntas, e `origem: claude_2027-01-01`. Resposta boa do modelo local para o mesmo parágrafo vence a tabela. **O primeiro é a linha "DOCUMENTO SINTÉTICO — FICTÍCIO", que está nas 1.506 petições: sem ele, nenhuma sai.**

| Chave | Área | Assunto (`legal_category_3`) | Descrição (`descriptor`) |
|---|---|---|---|
| 730171967de5c6ed | processo_civil | geral | marca |
| 9034236d319a064d | consumidor | plano_de_saude | cumprimento_de_tutela_de_urgencia |
| 8ccffd15490797ae | processo_penal | progressao_de_regime | prazo_para_exame_criminologico |
| 8691c8cbca390c00 | previdenciario | beneficio_de_prestacao_continuada | requisito_da_renda_familiar |
| e4a09d7be224f42d | previdenciario | beneficio_de_prestacao_continuada | calculo_da_renda_familiar |
| 9b6256b44aaa1437 | previdenciario | beneficio_de_prestacao_continuada | documentos_anexos |
| 66b7f61e0149417a | consumidor | plano_de_saude | cobertura_de_medicamento_oral_contra_cancer |
| f1117576c4e3ea7f | processo_civil | prova_documental | documentos_anexos |
| 68fcc1ec22b07f8e | processo_civil | prova_testemunhal | testemunha_nova |
| ed4581f93a0615aa | administrativo | contratacao_direta | quantidade_comprada_e_entregue |
| 5780e864e6efc4d9 | administrativo | bolsa_de_estudos | proposta_de_cumprimento_da_obrigacao |
| 56b9addefd352244 | transito | multa_de_transito | falta_de_notificacao |
| 7c495dcadd23216d | transito | multa_de_transito | tutela_de_urgencia |
| eb88404c8ddc6105 | empresarial | recuperacao_judicial | documentos_anexos |
| 9cbddd8cac4c5601 | empresarial | administrador_judicial | conflito_de_interesses |
| 3e4cbe4f05d665b2 | empresarial | recuperacao_judicial | pacientes_internados |
| b45c7e3fbd3ad4b9 | tributario | multa_tributaria | limites_do_pedido |
| 522bade7b2c24557 | previdenciario | pensao_por_morte | documentos_anexos |
| e9b388ab312cecb2 | previdenciario | qualificacao_das_partes | qualificacao_da_segurada |
| 17deac0b61cbc28d | processo_trabalhista | acao_de_cumprimento | nome_da_peca |
| 7c1af6b2718514e1 | processo_trabalhista | liquidacao_de_sentenca | documentos_anexos |
| b5c54295916ef86a | processo_penal | prisao_domiciliar | tratamento_de_saude_na_unidade |
| acc99024d4ea1db9 | processo_penal | permissao_de_saida | nome_da_peca |
| f2ac38f9f97f1589 | processo_penal | saida_temporaria | documentos_anexos |
| 9ab843ab0881d62f | processo_penal | remicao_de_pena | aprovacao_em_exame |
| 22f83d23a1c3ec29 | processo_penal | remicao_de_pena | resposta_ao_ministerio_publico |
| 559a5450c409e7a6 | penal | crimes_contra_a_honra | motivo_da_critica |
| 89ae761f93c9b93d | crianca_adolescente | medida_socioeducativa | documentos_anexos |
| b24af48cd8dc7262 | processo_penal | acordo_de_nao_persecucao_penal | justificativa_de_descumprimento |
| 19ab448b10d310ef | processo_penal | incidente_de_insanidade_mental | avaliacao_de_urgencia |
| f7ceff513b6c8733 | mulher | medidas_protetivas_de_urgencia | identificacao_do_processo |
| 9b9538cdab55c9a5 | mulher | medidas_protetivas_de_urgencia | pedidos |
| f0485df93c9cbdd6 | mulher | medidas_protetivas_de_urgencia | fundamento_de_cada_medida |
| 01b3c603ebcfb431 | mulher | medidas_protetivas_de_urgencia | nome_da_peca |
| 784e8d49f92af32c | mulher | medidas_protetivas_de_urgencia | troca_de_medidas |
| c684a3fdecb048a0 | processo_penal | monitoracao_eletronica | documentos_anexos |
| 9be6ccaa1d480d72 | processo_penal | prisao_preventiva | tratamento_incompativel_com_a_prisao |
| b6c17858cd9794f4 | penal | absolvicao_sumaria | habilitacao_para_dirigir |
| de07b4a37d31dff8 | processo_penal | sigilo_profissional_do_advogado | colaboracao_premiada |
| c467b8695bec4304 | processo_penal | sigilo_profissional_do_advogado | busca_em_escritorio_de_advocacia |
| a0f3b55089125451 | processo_penal | arquivamento_de_inquerito | documentos_anexos |

### 2.3 Ramo de cada área

`exportacao/dados/ramo_por_area.json`:

- **privado:** Empresarial, Trabalhista, Trabalho, Cível, Consumidor, Família, Família e sucessões, Sucessões, Imobiliário, Bancário
- **publico:** Penal, Penal empresarial, Execução penal, Administrativo, Tributário, Previdenciário, Acidentário, Assistencial, Ambiental, Eleitoral, Infância e juventude, Saúde

Área nova fora da tabela: a petição sai sem `legal_category_1`, com aviso no manifesto.

### 2.4 Petições que ficam fora

`exportacao/dados/fora_da_exportacao.json`, com o motivo:

| Petição | Motivo |
|---|---|
| L17_053 | endereçamento com "EXCELENTÍSSIMO(A) PROCURADOR(A)", forma não aceita |
| L07_081 | substituída pela L07_081_v2 |

As petições com erro confirmado e não resolvido (43 hoje) **não** entram nesse arquivo: o programa as acha em `saida/conserto/resultados.jsonl` (seção 5, motivo 2), e elas saem sozinhas da recusa quando forem consertadas.

## 3. O arquivo de cada petição

Pasta `saida/exportacoes/peticoes_<AAAAMMDD-HHMMSS>/`, com `petition/<id>.txt` (como `b01_B02.txt` e `L06_081.txt`), `componentes_petition.yaml` da última lista gerada, `exemplos_de_corte_v1.json` e `manifesto.json`. Exportação nova nunca reescreve a anterior.

O formato é o de `tests/fixtures/componentes/peticao_inicial_jec.txt`, do pandora_96: dados entre duas linhas `---` e, depois, o texto de `componentes.dividir`. Cada valor é escrito como JSON numa linha, que também é YAML válido. Campo sem dado não é escrito.

| Campo | Valor |
|---|---|
| `document_title` | rótulo do tipo, dois-pontos e tese |
| `petition_type` | rótulo do tipo |
| `legal_category_1` | seção 2.3 |
| `legal_category_2` | lista com a área |
| `legal_category_3` | matéria |
| `language`, `natureza_origem`, `external_source` | `pt`, `sintetico`, `pet_sint` |
| `external_id` | `pet_sint:peca:<id>`; nunca muda |
| `version` | número da versão atual da petição (`Peticao.numero`) |
| `rito` | como está |
| `rito_codigo` | `juizado_especial_civel`, se o rito começa com "Juizado Especial Cível"; `procedimento_comum`, se é "Procedimento comum" ou começa com isso seguido de vírgula ou ponto e vírgula; nos outros, não vai |
| `polo`, `tese`, `situacao_de_fato`, `pedidos`, `quando_usar`, `quando_nao_usar`, `fatos_a_substituir` | os da ficha; nos lotes, a ficha na versão atual (`ficha_inteira`) |
| `plain_language_summary`, `problema`, `momento`, `provas` | os do mapa atual (`campos.Consulta`) |
| `document_components` | seção 4 |
| `ready_paragraphs` | `classificacao.da_peticao`, com a tabela da seção 2.2 |
| `source_metadata` | `texto_sha256` com o prefixo `sha256:`, `origem` (base ou lotes), `leitura_humana` (`feita` ou `pendente`), `versao_catalogo`, `versao_da_lista`, `versao_da_regra_de_corte`, relatório de normas usado, modelo e digest da classificação, modelo do mapa, `commit`, `aviso_fontes` ("Ao gerar documento com este texto, mostre a fonte oficial de cada norma citada.") e, no lote de teste, `lote_de_teste: true` |

## 4. Componentes

`lista: peticao`, `versao` da lista e `itens`. Cada item:

| Campo | Valor |
|---|---|
| `codigo`, `variante`, `inicio`, `fim`, `grupo` | os de `componentes.dividir`, com a tabela da seção 2.1 |
| `subtitulo` | o título escrito no começo do componente, sem os sinais; senão, vazio |
| `nome`, `funcao` | os da lista; na marca, os que `dividir` dá |
| `obrigatorio` | código entre os obrigatórios do tipo; tipo sem essa informação, `false` |
| `modelo` | id do modelo, só no grupo `formal`. **Sem modelo que sirva, vai vazio**, e a petição não é recusada: nos lotes, quase toda qualificação (C03) está nesse caso |
| `trocar` | um item por campo do mapa que aparece no componente: `campo`, `exemplo`, `ocorrencias` (contadas no texto do componente), `conta`, `dado`, `papel` e `ordem`. O campo que já vem entre colchetes no texto entra também, com `exemplo` vazio |
| `texto_para_o_agente` | o texto do componente com os campos no lugar dos dados |
| `normas` | abaixo; lista vazia quando não há nenhuma |

As posições do mapa contam o texto sem a marca. Hoje a diferença é zero nos lotes e 32 na base. O programa a calcula e confere que o texto em cada posição é o do mapa.

**Cada item de `normas`,** sem repetir no mesmo componente:

| Campo | Valor |
|---|---|
| `norm_type` | `lei`, `lei_complementar`, `decreto`, `decreto_lei`, `medida_provisoria`, `emenda_constitucional`, `constituicao`, `resolucao`, `portaria`, `instrucao_normativa`, `regimento`, `sumula`, `tema`; o que não cabe em nenhum, `outra` |
| `norm_identifier` | `13105/2015`; Constituição, `1988`; súmula e tema, só o número |
| `document_title` | "Código de Processo Civil (Lei 13.105/2015)", pelo primeiro nome por extenso de `nomes_das_leis.json`; lei sem nome, "Lei 11.101/2005"; "Súmula 479 do STJ" |
| `dispositivo` | "art. 300, § 3º" |
| `citacao_literal` | lista, como está no texto |
| `main_text`, `texto_integral` | o texto oficial (seção 1), e `false` quando ele tem "(...)" |
| `source_url` | a página que confirmou; sem ela, o link oficial dessa lei ou desse enunciado em `normas_conferidas.csv`; sem nenhum, vazio |
| `capturado_em` | a data da conferência |
| `current_status` | `vigente`, se confirmada; `revogada`, se a página diz; senão, não vai |
| `external_id` | em súmula e tema, o do claw_precedentes |
| `conferencia` | `confirmada`, `revogada`, `nao_provada` ou `nao_identificada` |

- **Súmula e tema:** o pandora_96 só aceita link de `jus.br` e de `tcu.gov.br`. Link oficial de outro site (CARF, CRPS) vai em `link_oficial`, e `source_url` fica vazio. Os sites ficam em `exportacao/dados/sites_do_pandora_96.json`, copiados de `packs/sample/config/fontes_oficiais.yaml`.
- **Norma não identificada** ("art. 168 da mesma lei", "inciso II"): um item só com `norm_type: outra`, `citacao_literal` e `conferencia`. Ele existe para o componente não chegar lá sem fonte nenhuma. O manifesto lista todas.

## 5. Quando a petição não sai

1. Está em `fora_da_exportacao.json`.
2. Tem problema confirmado cujo último resultado em `saida/conserto/resultados.jsonl` é `recusado` ou `precisa_de_norma`.
3. Cita norma que o relatório diz que **não existe**.
4. Cita norma que não está no relatório de `--peticoes`. A mensagem dá o comando da seção 1.
5. Não tem mapa de campos da versão atual. A mensagem dá o comando `campos tudo`.
6. Tem parágrafo sem classificação. A mensagem dá o comando `classificar`.
7. Tem trecho sem código, também depois da seção 2.1. A marca é exceção.
8. Foi reprovada pelo responsável ou pela conferência da fábrica.
9. Falha na conferência do próprio arquivo: as causas de recusa de `pandora/contracts/document_components.py` e a citação sem item em `normas`, refeitas aqui antes de gravar.
10. **Só fora do lote de teste:** espera leitura do responsável (`fabrica.pendencia`; nos lotes, todas esperam), ou está em `revisao_api/conferir_na_fonte.csv`.

Com `--lote-de-teste`, as do motivo 10 saem, com `leitura_humana: pendente` e, quando for o caso, `conferir_na_fonte: true` em `source_metadata`.

Uma petição recusada não para as outras. `manifesto.json` e o resumo na tela trazem: quantas saíram, quantas não, a contagem por motivo, a lista de cada motivo, as normas não provadas e as não identificadas com as petições, as revogadas, e os avisos. `--so-conferir` mostra o mesmo e grava só `saida/exportacoes/conferencia_<data>-<hora>.md`.

**Opções:** `--de base|lotes|todas`, `--peticoes L06_081,b01_B02`, `--lote-de-teste`, `--so-conferir`.

## 6. Arquivos-alvo

- `exportacao/normas.py`, `exportacao/exportar.py`, `exportacao/__main__.py`, `exportacao/componentes.py`, `exportacao/classificacao.py`
- `scripts/conferir_normas.py`
- `exportacao/dados/`: `codigos_dos_trechos.json`, `classificacao_a_mao.json`, `ramo_por_area.json`, `fora_da_exportacao.json`, `sites_do_pandora_96.json`
- testes de cada um
- `docs/contrato_exportacao_pandora_96_v2.md`, com um exemplo de dados falsos
- `docs/ARQUITETURA.md`, `docs/PLAN.md`, `docs/docs/pendencias_para_o_computador.md` e o relatório em `docs/docs/`

## 7. Aceite

1. Um teste para cada motivo da seção 5, e um para o motivo 10 com `--lote-de-teste`.
2. As tabelas da seção 2 têm 152, 41, 22 e 2 linhas, e todo código e toda área delas existem no catálogo e na lista de áreas.
3. O texto exportado tem o SHA-256 declarado e é o da versão atual. `version` sobe depois de uma correção.
4. Trocando, em `texto_para_o_agente`, cada campo pelo exemplo da ocorrência, o resultado é o texto do componente, letra por letra.
5. "Súmula 479 do Superior Tribunal de Justiça", "Súmula 479 do STJ" e "STJ, Súmula 479" dão a mesma norma.
6. Norma que não existe recusa a petição. Revogada e não provada não recusam.
7. Trecho riscado no meio do artigo vira "(...)", e cada pedaço está na página.
8. Duas exportações dos mesmos dados dão os mesmos arquivos de petição, em pastas diferentes.
9. A exportação roda com a rede bloqueada, sem tentar conexão.
10. Sobre uma cópia de `~/github/pet_sint/saida`, com mapas e relatório de normas falsos: saem **1.461** petições com `--lote-de-teste`, e ficam fora 45 (43 do motivo 2 e 2 do motivo 1). Se der outro número, relatar quais e por quê.
11. O programa de conferência do pandora_96 (`document_components.py`), rodado à parte e só para leitura, aceita as 1.461.
12. Nenhum arquivo congelado muda. `saida/`, `peticoes_para_aprovar/` e `~/github/pet_sint_lotes` não são tocados na construção. Gate verde.

## 8. Limites

- Nada é escrito no pandora_96 nem em banco nenhum. A entrada é comando dele, por ordem do responsável.
- A sessão de construção não roda a conferência com a internet nem a exportação de verdade. Quem roda é o responsável.
- Fora deste brief: consertar as 43 petições retidas, mudar texto de petição, criar elemento novo e os 30 casos de prova da busca.
- O que o brief não cobre vira pendência no relatório, nunca invenção.
