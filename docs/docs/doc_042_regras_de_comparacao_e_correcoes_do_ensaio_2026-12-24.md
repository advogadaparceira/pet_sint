# Relatório do brief 042 — Regras de comparação e correções do ensaio

Data: 2026-12-24. Ramo `correcoes-antes-do-ensaio`, sobre o commit `db40c97`.

As cinco partes estão feitas, inclusive a troca do modelo local, aprovada na conclusão de viabilidade de 24/12/2026. O gate passa com 1642 testes. **O ensaio ainda não deve rodar:** falta o brief 043, que também muda código.

## 1. O que mudou

| Parte | Antes | Agora |
|---|---|---|
| a. Comparação de forma | Comarca com o estado, OAB escrita de outro jeito e pedidos equivalentes reprovavam peça certa | Só diferença de conteúdo reprova |
| b. Erro no meio do envio à API | O comando caía, ou dizia "a API recusou o pedido" | Mesmo destino do erro no começo: novas tentativas ou pausa; nada pela metade é gravado |
| c. Leitura e trecho | Nada conferia se o modelo local leu o pedido inteiro, nem se o trecho apontado existia | O programa confere os dois; o que falha é fora do formato |
| c. Duas respostas ruins do modelo local | A peça esperava, no risco alto sem fim | A peça segue: Haiku no risco baixo, Opus no médio e no alto |
| d. Ordens escondidas no material | Peça, ficha e motivo iam misturados à instrução | Vão entre marcas, e a instrução manda não obedecer ao que estiver nelas |
| e. Modelo local | `gemma3:27b`, que não está mais instalado | `gemma4:26b-mlx`, janela de 32.768, raciocínio desligado |

**Conferência com as nove versões reais do `e01`, só leitura:**

- as reprovações por `coerencia_ficha` caem de 8 para 3. Duas são certas: o efeito modificativo que faltou nos embargos v1 e o pedido a mais nos embargos v2. A terceira, na inicial v3, é o `numero_processo` "SINT-2026-057752", que o brief manda não mudar: fica para observar no próximo ensaio;
- a procura do trecho na peça achou 194 de 194 textos extraídos: nenhuma reprovação falsa.

## 2. Os testes falhando antes

Os testes de cada parte foram escritos antes do código. A saída abaixo é a dos testes finais, rodados contra o código do commit `db40c97` numa cópia temporária: 66 falham, e os 25 de `test_cerca.py` nem carregam, porque o módulo não existia.

```
FAILED testes/test_api_claude.py::test_queda_no_meio_e_segunda_que_da_certo[<lambda>0]
FAILED testes/test_api_claude.py::test_queda_no_meio_e_segunda_que_da_certo[<lambda>1]
FAILED testes/test_api_claude.py::test_queda_no_meio_e_segunda_que_da_certo[<lambda>2]
FAILED testes/test_api_claude.py::test_queda_no_meio_e_segunda_que_da_certo[leitura_no_meio]
FAILED testes/test_api_claude.py::test_queda_no_meio_e_segunda_que_da_certo[queda_no_meio]
FAILED testes/test_api_claude.py::test_queda_no_meio_tenta_de_novo_e_pausa[<lambda>0]
FAILED testes/test_api_claude.py::test_queda_no_meio_tenta_de_novo_e_pausa[<lambda>1]
FAILED testes/test_api_claude.py::test_queda_no_meio_tenta_de_novo_e_pausa[<lambda>2]
FAILED testes/test_api_claude.py::test_queda_no_meio_tenta_de_novo_e_pausa[leitura_no_meio]
FAILED testes/test_api_claude.py::test_queda_no_meio_tenta_de_novo_e_pausa[queda_no_meio]
FAILED testes/test_api_claude.py::test_tempo_esgotado_no_meio_pausa_sem_reenviar
FAILED testes/test_comparacao.py::test_caso_do_anexo_d[juizo_08]
FAILED testes/test_comparacao.py::test_caso_do_anexo_d[juizo_09]
FAILED testes/test_comparacao.py::test_caso_do_anexo_d[juizo_10]
FAILED testes/test_comparacao.py::test_caso_do_anexo_d[juizo_11]
FAILED testes/test_comparacao.py::test_caso_do_anexo_d[juizo_12]
FAILED testes/test_comparacao.py::test_caso_do_anexo_d[juizo_13]
FAILED testes/test_comparacao.py::test_caso_do_anexo_d[oab_04]
FAILED testes/test_conferencia_etapas.py::test_duas_extracoes_com_texto_inventado_reprovam_por_formato
FAILED testes/test_conferencia_etapas.py::test_instrucao_do_conferente_local_e_a_medida_no_039
FAILED testes/test_conferencia_etapas.py::test_instrucoes_dizem_o_que_e_passa
FAILED testes/test_conferencia_etapas.py::test_pedidos_levam_a_pergunta_nova
FAILED testes/test_conferencia_etapas.py::test_pergunta_de_texto_generico_e_a_nova
FAILED testes/test_conferencia_etapas.py::test_reprovacao_do_local_sem_trecho_da_peca_e_fora_do_formato[  ]
FAILED testes/test_conferencia_etapas.py::test_reprovacao_do_local_sem_trecho_da_peca_e_fora_do_formato[**]
FAILED testes/test_conferencia_etapas.py::test_reprovacao_do_local_sem_trecho_da_peca_e_fora_do_formato[]
FAILED testes/test_conferencia_etapas.py::test_reprovacao_do_local_sem_trecho_da_peca_e_fora_do_formato[a r\xe9 confessou a d\xedvida]
FAILED testes/test_conferencia_etapas.py::test_texto_que_nao_esta_na_peca_e_fora_do_formato[comarca-Jundia\xed-Jundia\xed]
FAILED testes/test_conferencia_etapas.py::test_texto_que_nao_esta_na_peca_e_fora_do_formato[datas-valor4-04/06/2026]
FAILED testes/test_conferencia_etapas.py::test_texto_que_nao_esta_na_peca_e_fora_do_formato[documentos-valor3-12345678900]
FAILED testes/test_conferencia_etapas.py::test_texto_que_nao_esta_na_peca_e_fora_do_formato[juizo--'']
FAILED testes/test_conferencia_etapas.py::test_texto_que_nao_esta_na_peca_e_fora_do_formato[juizo-2\xaa Vara C\xedvel-2\xaa Vara C\xedvel]
FAILED testes/test_conferencia_etapas.py::test_texto_que_nao_esta_na_peca_e_fora_do_formato[nomes-valor2-Parte Inventada]
FAILED testes/test_conferencia_etapas.py::test_texto_que_nao_esta_na_peca_e_fora_do_formato[pedidos-valor8-indeniza\xe7\xe3o por danos morais]
FAILED testes/test_conferencia_etapas.py::test_texto_que_nao_esta_na_peca_e_fora_do_formato[valores-valor0-mil e duzentos]
FAILED testes/test_conferencia_etapas.py::test_texto_que_nao_esta_na_peca_e_fora_do_formato[valores-valor1-1000 reais]
FAILED testes/test_conferencia_etapas.py::test_valor_por_extenso_no_lugar_do_algarismo_e_fora_do_formato
FAILED testes/test_dados_reais.py::test_incisos_e_fim_de_paragrafo_nao_sao_nome[COMARCA DE GOI\xc2NIA \u2013 GO\n \t\nProcesso de identificador fict\xedcio SINT-2026-000001]
FAILED testes/test_dados_reais.py::test_incisos_e_fim_de_paragrafo_nao_sao_nome[D\xe1-se \xe0 causa o valor da soma, nos termos dos arts. 291 e 292, V e VI, do C\xf3digo.]
FAILED testes/test_dados_reais.py::test_incisos_e_fim_de_paragrafo_nao_sao_nome[JUIZADO DA COMARCA DE GOI\xc2NIA \u2013 GO\n\nProcesso de identificador fict\xedcio SINT-2026-000001]
FAILED testes/test_estado.py::test_duas_respostas_ruins_do_local_seguem_sem_ele[embargos_declaracao]
FAILED testes/test_estado.py::test_duas_respostas_ruins_do_local_seguem_sem_ele[manifestacao_ar_negativo]
FAILED testes/test_estado.py::test_duas_respostas_ruins_do_local_seguem_sem_ele[peticao_inicial_jec]
FAILED testes/test_estado.py::test_erro_no_meio_do_envio_pausa_e_o_proximo_avancar_retoma[queda]
FAILED testes/test_estado.py::test_erro_no_meio_do_envio_pausa_e_o_proximo_avancar_retoma[sobrecarga]
FAILED testes/test_estado.py::test_erro_no_meio_do_envio_pausa_e_o_proximo_avancar_retoma[tempo]
FAILED testes/test_estado.py::test_trecho_recusado_duas_vezes_segue_sem_o_local
FAILED testes/test_medicao_modelo_local.py::test_corrigidos_mudam_so_a_instrucao_e_a_pergunta
FAILED testes/test_medicao_modelo_local.py::test_o_que_vai_ao_modelo
FAILED testes/test_modelo_local.py::test_config_real_traz_o_modelo_aprovado
FAILED testes/test_modelo_local.py::test_janela_cheia_ou_sem_contagem_e_fora_do_formato[0]
FAILED testes/test_modelo_local.py::test_janela_cheia_ou_sem_contagem_e_fora_do_formato[15565]
FAILED testes/test_modelo_local.py::test_janela_cheia_ou_sem_contagem_e_fora_do_formato[16384]
FAILED testes/test_modelo_local.py::test_janela_cheia_ou_sem_contagem_e_fora_do_formato[None]
FAILED testes/test_modelo_local.py::test_num_ctx_explicito_e_esquema_no_formato
FAILED testes/test_modelo_local.py::test_pedido_leva_o_modelo_e_a_janela_do_config_real
FAILED testes/test_regras.py::test_acolhimento_com_o_mesmo_defeito_passa[corrigir_erro_material-o acolhimento, para corrigir o erro material]
FAILED testes/test_regras.py::test_acolhimento_com_o_mesmo_defeito_passa[eliminar_contradicao-o acolhimento, para eliminar a CONTRADI\xc7\xc3O apontada]
FAILED testes/test_regras.py::test_acolhimento_com_o_mesmo_defeito_passa[esclarecer_obscuridade-o acolhimento, para esclarecer a obscuridade]
FAILED testes/test_regras.py::test_acolhimento_com_o_mesmo_defeito_passa[suprir_omissao-o acolhimento, para suprir as omiss\xf5es apontadas]
FAILED testes/test_regras.py::test_casos_do_e01_que_passam
FAILED testes/test_regras.py::test_equivalencia_e_de_um_para_um
FAILED testes/test_regras.py::test_perfis_com_os_acessorios_decididos
FAILED testes/test_relatorios.py::test_segundo_pedido_do_conferente_local_so_avisa
FAILED testes/test_travas.py::test_cada_divisor_muda_so_a_sua_conta
FAILED testes/test_travas.py::test_divisor_do_trecho_e_obrigatorio_e_muda_a_conta
ERROR testes/test_cerca.py
E   ImportError: cannot import name 'cerca' from 'fabrica.comum'
```

## 3. O gate

Rodado na cópia, que tem só os arquivos do git mais as mudanças deste brief. São as quatro checagens de `scripts/verificar.sh`, com os testes divididos em 12 processos:

```
All checks passed!
198 files already formatted
Success: no issues found in 43 source files
1642 testes, 0 com falha
```

A entrega roda `scripts/verificar.sh` de novo, no repositório, e só faz o commit se ele passar.

Trecho da tabela de normas com o divisor 2,0 da API, conferido nos três tipos (teto de 8.000 tokens): inicial, 5.774; embargos, 4.726; manifestação, 1.957.

## 4. O que observar no ensaio

| O quê | Onde |
|---|---|
| Pedidos repetidos por trecho não achado | `saida/registro/ocorrencias.jsonl`, causa `trecho_nao_achado`; o segundo pedido termina em `_t2` em `saida/pedidos/` |
| Pedidos repetidos por marca copiada na resposta | Resposta `_t1` em `saida/respostas/` com situação `fora_do_formato` e o texto `<<<MATERIAL` ou `<<<FIM`. Não há ocorrência própria |
| Leitura incompleta do modelo local | `ocorrencias.jsonl`, causa `leitura_incompleta` |
| Peça que seguiu sem o modelo local | `ocorrencias.jsonl`, causa `local_fora_do_formato`, e aviso no fechamento |

**Erros plantados que o conferente local pegou:** o relatório do ensaio já mostra, e nada foi mudado. Está em `saida/relatorios/relatorio_<rodada>.md`, seção 14, coluna "Local", e em `saida/relatorios/teste_conferentes_ensaio_<rodada>.json`, em `por_conferente`. Duas ressalvas: a conta só inclui o erro em que a reprovação dele fez parte da resposta final, e o total inclui cópias que ele não conferiu.

## 5. Riscos

1. **O modelo local pode ser permissivo.** Na medição, respondeu "passa" 35 vezes em 35, e deixou passar um erro claro nos embargos v3.
2. **A conferência do trecho dele não foi testada com reprovações de verdade**, porque a medição não teve nenhuma. Com a instrução corrigida, os trechos achados na peça foram de 3 em 15 para 14 em 15.
3. **Os testes mostram que a marca está no pedido, e não que o modelo a respeita.**
4. **Mais pedidos repetidos:** a conferência do trecho pode aumentar os segundos pedidos, e segundo pedido da API reprova o ensaio, como antes.

## 6. Diferenças e acréscimos

- **Marca pelo SHA-256 do texto, e não sorteada**, como o G4 previa. A proteção é a mesma, e o segundo pedido e a retomada saem iguais ao primeiro.
- **`instrucoes/plantar_erro.md` leva o aviso duas vezes**, uma por seção, porque cada pedido usa só uma delas.
- **Arquivos acrescentados à lista do brief** em 24/12/2026, além dos pedidos pelo responsável: `fabrica/relatorios.py` (só `conferir_ensaio`), `scripts/medir_modelo_local.py` (o tamanho passa a contar as marcas) e a seção 4.2 do roteiro.
- **`docs/docs/relatorio_api_claude_em_paralelo_2026-12-24.md`** não é do 042: foi pedido pelo responsável durante a execução e vai junto na entrega. Não muda código.
- **Execução numa cópia.** Às 02:21, com as partes a e b já escritas, a pasta foi trocada para `main` e uma rodada paga (`base --rodada b01`) começou nela. O responsável mandou deixar terminar, e o 042 seguiu numa cópia fora do repositório. Essa rodada usou a pergunta nova de `texto_generico`, da parte a. O registro dela para às 02:32, com a B13 pedida e sem resposta; B16, B17 e B20 não começaram. Não sei por que parou.

## RELATÓRIO FINAL

- Brief executado: 042, partes a, b, c, d e e.
- Arquivos criados: `fabrica/comum/cerca.py`, `testes/test_cerca.py`, este relatório e o relatório da API em paralelo.
- Arquivos alterados (com resumo da mudança em uma linha cada):
  - `fabrica/conferencia/regras.py`, `fabrica/comum/normalizacao.py`: comparação de comarca, juízo, OAB e pedidos; procura do trecho na peça.
  - `fabrica/conferencia/dados_reais.py`: espaços e numerais romanos no detector.
  - `fabrica/conferencia/extracao.py`, `local.py`: trecho que não está na peça é fora do formato.
  - `fabrica/conferencia/desempate.py`: respostas dos outros conferentes no fim do material, dentro das marcas.
  - `fabrica/comum/api_claude.py`: erros no meio do envio, marcas no pedido e na resposta.
  - `fabrica/comum/modelo_local.py`: leitura inteira conferida, marcas e `think: false`.
  - `fabrica/comum/formatos.py`: campos novos da configuração.
  - `fabrica/estado.py`, `fabrica/relatorios.py`: destino das duas respostas ruins do modelo local e aviso no fechamento.
  - `fabrica/estruturas.py`, `redacao.py`, `fichas.py`, `erros_plantados.py`, `base.py`, `atualizacao.py`, `conferencia/checklist.py`: divisor da API lido da configuração.
  - `config/config.toml`: modelo, digest, janela, dois divisores e o limite de 95%.
  - `instrucoes/` (14 arquivos): o aviso do material; em cinco deles, também as correções das partes a, c e d.
  - `dados/conferencia/lista_conferencia.json` e dois perfis: pergunta de `texto_generico` e pedidos acessórios.
  - `scripts/medir_modelo_local.py`: tamanho do texto com as marcas.
  - `testes/`: testes de aceite, e os falsos leem o material sem as marcas.
  - `docs/ARQUITETURA.md`, `docs/PLANO.md`, `LEIA-ME.md`, roteiro do ensaio (1.2 e 4.2) e `ESTADO_ATUAL_pet_sint.md`.
- Arquivos preservados literalmente na área afetada: `fabrica/__main__.py`, `fabrica/comum/gasto.py`, `fabrica/comum/arquivos.py`, `fabrica/conferencia/citacoes.py`, `fabrica/conferencia/semelhanca.py`, `config/gasto.toml`, `saida/` e `peticoes_para_aprovar/`.
- Testes rodados e resultado (com a saída colada): seções 2 e 3.
- Comandos executados: `ruff`, `mypy` e `pytest`, na cópia e contra o código antigo; leitura dos arquivos do `e01`; `scripts/entregar.sh 042`. Nenhum comando da fábrica, nenhuma chamada à API ou ao Ollama.
- Lista de arquivos para `git add` e texto do commit:

```
config/config.toml
dados/conferencia/lista_conferencia.json
dados/estruturas/perfis/inicial_juizado_especial_civel.json
dados/estruturas/perfis/intermediaria_processo_em_curso.json
fabrica/atualizacao.py
fabrica/base.py
fabrica/comum/api_claude.py
fabrica/comum/cerca.py
fabrica/comum/formatos.py
fabrica/comum/modelo_local.py
fabrica/comum/normalizacao.py
fabrica/conferencia/checklist.py
fabrica/conferencia/dados_reais.py
fabrica/conferencia/desempate.py
fabrica/conferencia/extracao.py
fabrica/conferencia/local.py
fabrica/conferencia/regras.py
fabrica/erros_plantados.py
fabrica/estado.py
fabrica/estruturas.py
fabrica/fichas.py
fabrica/redacao.py
fabrica/relatorios.py
instrucoes/atualizar_trecho.md
instrucoes/base_conferencia.md
instrucoes/base_redacao.md
instrucoes/checklist.md
instrucoes/classificar_correcao.md
instrucoes/classificar_variante.md
instrucoes/conferente_local.md
instrucoes/extracao.md
instrucoes/ficha.md
instrucoes/opus_desempate.md
instrucoes/plantar_erro.md
instrucoes/propor_variantes.md
instrucoes/redacao.md
instrucoes/sugerir_elemento.md
scripts/medir_modelo_local.py
testes/apoio_api.py
testes/dados/comparacao_exemplos.json
testes/test_api_claude.py
testes/test_atualizacao.py
testes/test_base.py
testes/test_cerca.py
testes/test_comparacao.py
testes/test_conferencia_etapas.py
testes/test_correcoes_antes_do_ensaio.py
testes/test_dados_reais.py
testes/test_erros_opus.py
testes/test_estado.py
testes/test_fichas.py
testes/test_integracao.py
testes/test_medicao_modelo_local.py
testes/test_modelo_local.py
testes/test_regras.py
testes/test_relatorios.py
testes/test_travas.py
ESTADO_ATUAL_pet_sint.md
LEIA-ME.md
docs/ARQUITETURA.md
docs/PLANO.md
docs/docs/doc_042_regras_de_comparacao_e_correcoes_do_ensaio_2026-12-24.md
docs/docs/relatorio_api_claude_em_paralelo_2026-12-24.md
docs/roteiros/roteiro_ensaio_2026-11-21.md

Brief 042: regras de comparação e correções do ensaio

Compara conteúdo, e não forma; trata o erro no meio do envio; confere a
leitura e os trechos por programa; põe o material entre marcas; troca o
conferente local pelo gemma4:26b-mlx.

Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>
```

- Pendências e decisões que ficaram abertas:
  1. **Extração das cópias com erro:** `fabrica/erros_plantados.py` tem etapa própria de extração, que não confere se o texto está na peça. O brief não a incluía.
  2. **Valores antigos da janela (16.384) em textos fora do escopo:** `docs/PLANO.md`, linhas 82, 127 e 168, onde o brief só autorizava trocar o nome do modelo, e seção 6 do roteiro do ensaio.
  3. **Mapas de outros repositórios** (`llm_offline_por_projeto.md` e portas do porteiro) não listam o pet_sint com o modelo novo.
  4. **Endereço do repositório:** o GitHub avisa que ele mudou para `advogadaparceira/pet_sint`. O envio ainda funciona pelo endereço antigo.
- Resumo, Doing, Backlog e Done do `docs/PLAN.md` atualizados: não: desde o brief 030 o estado fica em `ESTADO_ATUAL_pet_sint.md`, atualizado.
