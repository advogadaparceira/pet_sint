# Relatório do brief 043 — Página, banco de exemplos, catálogo, origem, endereçamento, porteiro e documentos

Data: 2026-12-24. Ramo `correcoes-antes-do-ensaio`, sobre o commit `cc465b4`, na cópia `~/github/pet_sint_043`.

As nove partes estão feitas. O gate passa com 1793 testes, também numa cópia só com os arquivos do git. Nenhum comando da fábrica foi rodado, e nada foi enviado à API nem ao modelo local. **Antes do ensaio,** o responsável precisa integrar o ramo e rodar o comando do endereçamento (pendências, no fim).

## 1. O que mudou

| Parte | Antes | Agora |
|---|---|---|
| a. Página (A11, A13, A28, A30) | Outro site aberto no navegador podia gravar ou aplicar; "Nada novo" com trechos pendentes; erro de arquivo derrubava a conexão | Pedido de fora é recusado; aplicar exige a estimativa feita sobre as mesmas decisões; botão "Retomar"; alerta de gasto no andamento; todo erro vira mensagem |
| a. Interrupção (A12, A16, A18 a A20, A25) | Versão pela metade travava ou se perdia; a retomada usava pedido com motivo antigo | A aplicação seguinte termina o que faltou; motivo ou pergunta nova geram pedido novo; o resultado mostra também o que foi feito antes da parada |
| a. Correções (A14, A15, A17, A21, A26, A29) | Valiam o elemento e a variante do marcador; a petição consertada continuava "a refazer" | Valem os do banco; petição sem violação sai da lista; trecho que o agente não conseguiu mudar volta a "a revisar", com o porquê |
| a. Estimativa (A27) | Não contava o segundo pedido nem as repetições | Conta todo envio possível, com o esquema da resposta |
| a. Texto e números no código (A22, A23, A24, A31 a A35, A41) | Frases para o modelo e limites dentro dos módulos | Frases em `instrucoes/`, números no `config.toml`, com os mesmos valores |
| b. Trecho compartilhado | A troca numa petição tirava o trecho aprovado do banco para todas | Fica enquanto outra petição aprovada o usar |
| c. Catálogo | Só a versão 7, fixa no código | A versão em uso é escolhida no `config.toml`; `--consolidar` grava uma nova com os elementos aprovados na página |
| d. Origem | Não se sabia quem escreveu o exemplo | `ia_forte` ou `pessoa` em todo exemplo novo |
| e. Variante | A IA tinha de escolher uma, mesmo errada | Pode responder `nenhuma_destas`; a justificativa aparece na página |
| g. Endereçamento | Quatro formas na `b01` | Uma fórmula por tipo, exigida pelo programa; `base --trocar-enderecamento` para as petições já feitas |
| h. Porteiro | Uma pergunta por comando | Pergunta só quando o modelo não está na memória |
| f e i. Documentos | Frases vencidas sobre porta, modelo, memória e comandos | Acertados; ADR 003; variantes na ARQUITETURA 7.10 |

**Divisor da API: de 2,0 para 1,8.** O menor valor dos pedidos gravados, somando o esquema da resposta, foi 1,96 (sugestão de elemento da B08); menos 5%, cortado na primeira casa, dá 1,8. Os três trechos da tabela de normas continuam dentro do teto de 8.000 tokens: 6.416, 5.252 e 2.174.

## 2. Conferências além dos testes

- **Página num Chrome separado,** com pasta temporária e API falsa: abriu, aprovou um trecho, reprovou outro com motivo, mostrou a estimativa, aplicou e terminou, sem erro de JavaScript. As petições tinham passado pela troca do endereçamento.
- **Estado real, só leitura** (`~/github/pet_sint/saida`, 2026-12-24, 4h25): o código novo lê os 212 exemplos e os eventos da `b01`. Nenhuma origem pendente e nenhuma petição "a refazer". Há 1 decisão marcada e ainda não aplicada. Das 20 petições, 19 têm o endereçamento fora da fórmula.
- **Interrupção:** os testes param a aplicação da revisão e a troca do endereçamento antes de cada gravação, uma a uma. A retomada chega sempre ao mesmo resultado.
- **Busca por `qwen`, `16.384` e `22 GB`** no PLANO, no roteiro, no ESTADO_ATUAL, no LEIA-ME e na ARQUITETURA. O que sobrou é registro histórico: no ESTADO_ATUAL, a decisão de que o qwen não volta, a armadilha literal da janela (com uma nota do valor de hoje) e as linhas 7 e 10 do quadro de 2026-11-28; na ARQUITETURA 2.1, "era 16.384 com o modelo anterior".

## 3. Os testes falhando antes

Os testes de cada parte foram escritos e rodados antes do código dela. Os da parte h foram rodados de novo contra o `modelo_local.py` do commit anterior, numa cópia temporária, porque a primeira saída não foi guardada.

```
Parte a (71):
FAILED testes/test_interface.py::test_estimar_antes_de_aplicar
FAILED testes/test_interface.py::test_com_a_aplicacao_em_andamento_nada_grava
FAILED testes/test_interface.py::test_aplicar_espera_a_decisao_que_esta_sendo_gravada
FAILED testes/test_interface.py::test_pedido_de_outra_origem_e_recusado[trocados0]
FAILED testes/test_interface.py::test_pedido_de_outra_origem_e_recusado[trocados1]
FAILED testes/test_interface.py::test_pedido_de_outra_origem_e_recusado[trocados2]
FAILED testes/test_interface.py::test_pedido_de_outra_origem_e_recusado[trocados3]
FAILED testes/test_interface.py::test_pedido_de_outra_origem_e_recusado[trocados4]
FAILED testes/test_interface.py::test_pedido_de_outra_origem_e_recusado[trocados5]
FAILED testes/test_interface.py::test_pedido_de_outra_origem_e_recusado[trocados6]
FAILED testes/test_interface.py::test_aplicar_sem_estimativa_e_recusado
FAILED testes/test_interface.py::test_pagina_retoma_trechos_pendentes
FAILED testes/test_interface.py::test_alerta_de_gasto_no_andamento
FAILED testes/test_interface.py::test_arquivo_invalido_vira_mensagem
FAILED testes/test_atualizacao.py::test_interrupcao_em_cada_gravacao_e_retomada
FAILED testes/test_atualizacao.py::test_versao_correta_mudada_antes_da_retomada
FAILED testes/test_atualizacao.py::test_versao_pela_metade_com_outro_conteudo_usa_o_numero_seguinte
FAILED testes/test_atualizacao.py::test_pasta_atrasada_e_acertada_no_comeco
FAILED testes/test_revisao_trechos.py::test_decisao_aplicada_nao_repete
FAILED testes/test_revisao_trechos.py::test_resultado_da_retomada_traz_o_que_ja_foi_aplicado
FAILED testes/test_revisao_trechos.py::test_resultado_so_e_regravado_com_novidade
FAILED testes/test_atualizacao.py::test_trecho_que_o_agente_nao_atualizou_volta_a_revisar
FAILED testes/test_atualizacao.py::test_texto_novo_com_o_erro_da_propria_correcao_e_pedido_de_novo[False]
FAILED testes/test_atualizacao.py::test_texto_novo_com_o_erro_da_propria_correcao_e_pedido_de_novo[True]
FAILED testes/test_revisao_trechos.py::test_motivo_mudado_na_pausa_vai_num_pedido_novo
FAILED testes/test_revisao_trechos.py::test_refazer_em_rodada_com_o_caso_ja_rodado_e_recusado
FAILED testes/test_revisao_trechos.py::test_pergunta_nova_na_pausa_vai_num_pedido_novo
FAILED testes/test_revisao_trechos.py::test_resposta_ja_dada_e_conferida_contra_o_que_foi_pedido
FAILED testes/test_revisao_trechos.py::test_peticao_consertada_sai_da_lista_a_refazer
FAILED testes/test_sugestao_elemento.py::test_elemento_validado_vale_na_correcao_e_na_versao_correta
FAILED testes/test_sugestao_elemento.py::test_trecho_agrupado_em_sugestao_aprovada_e_ligado_na_hora
FAILED testes/test_sugestao_elemento.py::test_repetir_a_validacao_completa_o_que_ficou_pela_metade[aprovar-_refazer_complemento]
FAILED testes/test_sugestao_elemento.py::test_repetir_a_validacao_completa_o_que_ficou_pela_metade[aprovar-_ligar]
FAILED testes/test_sugestao_elemento.py::test_repetir_a_validacao_completa_o_que_ficou_pela_metade[recusar-_refazer_complemento]
FAILED testes/test_sugestao_elemento.py::test_repetir_a_validacao_completa_o_que_ficou_pela_metade[recusar-_ligar]
FAILED testes/test_sugestao_elemento.py::test_repetir_a_validacao_completa_o_que_ficou_pela_metade[desfazer-_refazer_complemento]
FAILED testes/test_sugestao_elemento.py::test_repetir_a_validacao_completa_o_que_ficou_pela_metade[desfazer-_ligar]
FAILED testes/test_sugestao_elemento.py::test_segundo_pedido_de_sugestao_sem_resposta_e_retomado
FAILED testes/test_sugestao_elemento.py::test_pedido_de_sugestao_com_outros_trechos_nao_e_retomado
FAILED testes/test_sugestao_elemento.py::test_cada_liberacao_tem_a_data_da_aprovacao_dela
FAILED testes/test_variantes.py::test_pergunta_e_orientacao_so_para_a_peticao_com_a_variante[pergunta_ao_conferente-base_conferencia-- correcao_K0001: S\xf3 da especial.]
FAILED testes/test_variantes.py::test_pergunta_e_orientacao_so_para_a_peticao_com_a_variante[orientacao_ao_redator-base_redacao-- K0001: S\xf3 da especial.]
FAILED testes/test_variantes.py::test_regra_de_variante_usa_a_variante_que_vale_no_banco
FAILED testes/test_variantes.py::test_regra_de_variante_so_e_comparada_com_aprovados_dela[variante-regra_do_programa]
FAILED testes/test_variantes.py::test_segundo_pedido_de_classificacao_sem_resposta_e_retomado
FAILED testes/test_variantes.py::test_segundo_pedido_de_proposta_sem_resposta_e_retomado
FAILED testes/test_variantes.py::test_variante_que_deixou_de_existir_volta_a_sem_variante
FAILED testes/test_variantes.py::test_refazer_inclui_a_peticao_de_cobertura
FAILED testes/test_arquivos.py::test_complemento_regravado_com_copia_anterior
FAILED testes/test_base.py::test_ordem_ao_modelo_so_nas_instrucoes
FAILED testes/test_base.py::test_versoes_vem_do_config
FAILED testes/test_base.py::test_sorteio_vem_do_config
FAILED testes/test_base.py::test_estimativa_da_cobertura_conta_todos_os_pedidos
FAILED testes/test_base.py::test_cobertura_diz_que_ha_variante_aprovada_depois
FAILED testes/test_base.py::test_relatorio_mostra_o_motivo_inteiro
FAILED testes/test_base.py::test_trocas_de_variante_no_relatorio
FAILED testes/test_config.py::test_chave_que_o_codigo_nao_le_esta_marcada
FAILED testes/test_elementos.py::test_numeros_do_banco_vem_do_config[numeros0-esperados0]
FAILED testes/test_elementos.py::test_numeros_do_banco_vem_do_config[numeros1-esperados1]
FAILED testes/test_elementos.py::test_numeros_do_banco_vem_do_config[numeros2-esperados2]
FAILED testes/test_interface.py::test_portas_tentadas_vem_do_config
FAILED testes/test_interface.py::test_pagina_diz_o_que_a_estimativa_conta
FAILED testes/test_revisao_trechos.py::test_aprovados_no_pedido_vem_do_config
FAILED testes/test_revisao_trechos.py::test_leia_me_sem_caminho_da_maquina
FAILED testes/test_revisao_trechos.py::test_formulario_e_lido_so_pela_quebra_de_linha
FAILED testes/test_revisao_trechos.py::test_envios_ficam_ate_o_numero_estimado[elemento]
FAILED testes/test_revisao_trechos.py::test_envios_ficam_ate_o_numero_estimado[tipo_de_peca]
FAILED testes/test_revisao_trechos.py::test_envios_ficam_ate_o_numero_estimado[todas]
FAILED testes/test_sugestao_elemento.py::test_estimativa_da_sugestao_conta_o_segundo_pedido
FAILED testes/test_variantes.py::test_numeros_das_variantes_vem_do_config
FAILED testes/test_variantes.py::test_estimativas_das_variantes_contam_o_segundo_pedido

Parte b (2):
FAILED testes/test_atualizacao.py::test_aprovado_e_trocado_so_na_outra_continua_oferecido
FAILED testes/test_atualizacao.py::test_compartilhado_com_erro_de_correcao_sai

Parte c (5):
FAILED testes/test_elementos.py::test_importacao_recusa_catalogo_incompleto
FAILED testes/test_elementos.py::test_comando_elementos_importa
FAILED testes/test_sugestao_elemento.py::test_consolidar_grava_catalogo_e_mapa_novos
FAILED testes/test_sugestao_elemento.py::test_consolidar_recusa_versao_que_existe_e_rodada_aberta
FAILED testes/test_sugestao_elemento.py::test_mapa_de_outra_versao_e_recusado

Parte d (4):
FAILED testes/test_elementos.py::test_escolha_ordem_e_limite
FAILED testes/test_elementos.py::test_exemplo_novo_sem_origem_e_recusado
FAILED testes/test_elementos.py::test_escolha_nao_muda_com_a_origem
FAILED testes/test_atualizacao.py::test_cada_caminho_grava_a_origem_do_exemplo

Parte e (4):
FAILED testes/test_variantes.py::test_nenhuma_destas_e_resposta_valida
FAILED testes/test_variantes.py::test_nenhuma_destas_so_volta_com_variante_nova
FAILED testes/test_variantes.py::test_escolha_do_responsavel_vale_depois_de_nenhuma_destas
FAILED testes/test_variantes.py::test_id_que_nao_existe_continua_recusado

Parte h (6):
FAILED testes/test_modelo_local.py::test_so_porteiro_cabe_e_conversa_no_127
FAILED testes/test_modelo_local.py::test_modelo_carregado_nao_consulta_o_porteiro
FAILED testes/test_modelo_local.py::test_modelo_que_sai_da_memoria_pede_nova_consulta
FAILED testes/test_modelo_local.py::test_leitura_da_memoria_e_um_get_sem_keep_alive
FAILED testes/test_adaptacao_aos_padroes.py::test_porteiro_consultado_uma_vez_por_carga
FAILED testes/test_adaptacao_aos_padroes.py::test_digest_igual_segue

Parte g (o módulo não existia, e o arquivo de teste inteiro, com 18 testes, não carregava):
ERROR testes/test_enderecamento.py
E   ImportError: cannot import name 'enderecamento' from 'fabrica'
```

Na parte b, 4 dos 6 testes já passavam: eles cobrem o que não podia mudar. O mesmo vale para o quinto da parte e e para os da parte h que não estão na lista.

## 4. Decisões do executor

1. **Reprovação e falha do agente (A21).** Quando o agente não consegue atualizar um trecho, só o `aprovo` volta a vazio. O `reprovo` do responsável continua.
2. **Versão do catálogo em uso (parte c).** `elementos.py` lê a seção `[elementos]` do `config.toml` direto do disco, para não mudar a assinatura de todas as funções que leem o catálogo.
3. **Leitura do `/api/ps` (parte h).** Usa a mesma função de leitura (GET) que já servia ao `/api/tags`. Assim, o programa de medição do 039 e os testes não passam a falar com o Ollama.
4. **O que o "não cabe" bloqueia (parte h).** Só o "não cabe" que esgotou a espera vale até o fim do comando, como o brief diz. As respostas 2 e 3 do porteiro, que não esperam, são perguntadas de novo na conferência seguinte; antes, valiam para o comando inteiro. Com o porteiro quebrado, haverá uma ocorrência por conferência.
5. **Digest errado (parte h).** O comando não pergunta mais nada ao porteiro, porque nenhum pedido sairia.
6. **Aprovação do endereçamento (parte g).** A aprovação já aplicada passa também para o banco, no trecho da fórmula. Sem isso, a revisão seguinte leria a troca como decisão desfeita.
7. **Versão correta fora da fórmula (parte g).** Entra com aviso e, se o comando for rodado depois, é trocada e não serve de modelo para as outras petições.
8. **Testes fora da lista do brief.** `testes/test_travas.py` mudou só pela assinatura nova da estimativa; `test_config.py`, `test_arquivos.py` e `apoio_config.py`, pelos itens A23 e A24. Em `test_base.py`, as petições de exemplo passaram a usar a fórmula.
9. **Um teste da estimativa** espera agora quatro envios a menos que o máximo: a troca do endereçamento para no programa e não chega à conferência.

---

## RELATÓRIO FINAL

- Brief executado: 043, partes a a i.
- Arquivos criados:
  - `dados/base/enderecamentos.json`: a fórmula por tipo;
  - `fabrica/enderecamento.py`: leitura da fórmula, regra do programa e o comando de troca;
  - `testes/test_enderecamento.py`: aceite da parte g;
  - `docs/adr/adr_003_arquivos_refeitos_e_registro_da_aplicacao_2026-12-24.md`;
  - este relatório.
- Arquivos alterados (com resumo da mudança em uma linha cada):
  - `fabrica/__main__.py`: comandos novos, data e dono na importação, alerta de gasto e texto da estimativa;
  - `fabrica/atualizacao.py`: retomada das versões, trecho em uso, estimativa e troca pela fórmula;
  - `fabrica/base.py`: fórmula nos pedidos e na regra, retomada, relatório e números do config;
  - `fabrica/elementos.py`: catálogo por versão, consolidação, trecho compartilhado e origem obrigatória;
  - `fabrica/revisao_trechos.py`: elemento e variante do banco, resultado da retomada, baixa da lista e formulário;
  - `fabrica/sugestao_elemento.py` e `fabrica/variantes.py`: retomada de pedido sem resposta, `nenhuma_destas` e números do config;
  - `fabrica/estado.py`: alerta de gasto para os outros comandos;
  - `fabrica/interface/servidor.py` e `revisao.html`: origem do pedido, código da estimativa, "Retomar" e mensagens;
  - `fabrica/comum/formatos.py`: campos, eventos e seções novas, todos com valor padrão para o que já está gravado;
  - `fabrica/comum/arquivos.py`: regravação do complemento com cópia;
  - `fabrica/comum/modelo_local.py`: consulta por carga do modelo;
  - `fabrica/comum/api_claude.py`: só o comentário do alto;
  - `config/config.toml`: divisor 1,8, seções novas e comentário nas seis chaves sem uso;
  - `dados/base/campos_padrao.json`: `[CIDADE/UF]`;
  - `instrucoes/base_redacao.md`, `base_conferencia.md`, `sugerir_elemento.md` e `classificar_variante.md`: frases que saíram do código, a fórmula e `nenhuma_destas`;
  - os testes e o apoio desses módulos;
  - `AGENTS_pet_sint.md` (só a frase da porta), `CONTEXT_pet_sint.md`, `ESTADO_ATUAL_pet_sint.md`, `LEIA-ME.md`, `docs/ARQUITETURA.md`, `docs/PLANO.md` e o roteiro do ensaio.
- Arquivos preservados literalmente na área afetada: `fabrica/conferencia/`, `fabrica/comum/cerca.py`, `fabrica/comum/gasto.py`, `fabrica/comum/config.py`, `dados/elementos/`, `scripts/`, `instrucoes/atualizar_trecho.md`, `classificar_correcao.md` e `propor_variantes.md`.
- Testes rodados e resultado (com a saída colada), na cópia só com os arquivos do git:

```
ruff check .            All checks passed
ruff format --check .   sem diferença
mypy fabrica            Success: no issues found in 44 source files
pytest testes, em 8 grupos paralelos:
190 passed in 21.07s
156 passed in 24.53s
162 passed in 30.42s
150 passed in 15.24s
457 passed in 27.18s
244 passed in 31.35s
375 passed in 11.26s
59 passed in 35.69s
```

  Total: 1793 testes. O `scripts/entregar.sh 043` roda o gate inteiro outra vez antes do commit.
- Comandos executados: `scripts/entregar.sh --documentos` (o brief, commit `cc465b4`); as quatro ferramentas do gate; leituras de `~/github/pet_sint`; `scripts/entregar.sh 043`.
- Lista de arquivos para `git add` e texto do commit:

```
AGENTS_pet_sint.md
CONTEXT_pet_sint.md
ESTADO_ATUAL_pet_sint.md
LEIA-ME.md
config/config.toml
dados/base/campos_padrao.json
dados/base/enderecamentos.json
docs/ARQUITETURA.md
docs/PLANO.md
docs/adr/adr_003_arquivos_refeitos_e_registro_da_aplicacao_2026-12-24.md
docs/docs/doc_043_pagina_banco_catalogo_e_documentos_2026-12-24.md
docs/roteiros/roteiro_ensaio_2026-11-21.md
fabrica/__main__.py
fabrica/atualizacao.py
fabrica/base.py
fabrica/comum/api_claude.py
fabrica/comum/arquivos.py
fabrica/comum/formatos.py
fabrica/comum/modelo_local.py
fabrica/elementos.py
fabrica/enderecamento.py
fabrica/estado.py
fabrica/interface/revisao.html
fabrica/interface/servidor.py
fabrica/revisao_trechos.py
fabrica/sugestao_elemento.py
fabrica/variantes.py
instrucoes/base_conferencia.md
instrucoes/base_redacao.md
instrucoes/classificar_variante.md
instrucoes/sugerir_elemento.md
testes/apoio_config.py
testes/test_adaptacao_aos_padroes.py
testes/test_arquivos.py
testes/test_atualizacao.py
testes/test_base.py
testes/test_config.py
testes/test_elementos.py
testes/test_enderecamento.py
testes/test_integracao.py
testes/test_interface.py
testes/test_modelo_local.py
testes/test_revisao_trechos.py
testes/test_sugestao_elemento.py
testes/test_travas.py
testes/test_variantes.py

Brief 043: página, banco de exemplos, catálogo, endereçamento e porteiro

Corrige os demais defeitos da auditoria do 040, mantém no banco o trecho
aprovado ainda em uso, permite catálogo em versão nova, registra a origem dos
exemplos, fixa o endereçamento por tipo e consulta o porteiro por carga do
modelo. Documentos atualizados.

Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>
```

- Pendências e decisões que ficaram abertas:
  1. **Do responsável, nesta ordem:** integrar o ramo; com a página de revisão fechada, rodar `uv run python -m fabrica base --trocar-enderecamento`; terminar a revisão da `b01`; rodar o ensaio novo. O comando tira do banco também o endereçamento da B01 já aprovado, que é o da vara cível.
  2. **Estimativa da revisão muito acima do gasto real.** O brief manda contar, para a correção ainda não classificada, todos os trechos das outras petições no pior caso. No teste da página, 9 trechos deram US$ 13,42. Pela mesma conta, com os 328 trechos da `b01`, cada reprovação com motivo pode mostrar mais de US$ 400. É só o número da tela: o corte do `gasto.toml` continua valendo sobre o gasto de verdade. Se atrapalhar, mostrar também um valor provável pede outro brief.
  3. **Janela diferente no mesmo modelo.** Se outro projeto tiver o `gemma4:26b-mlx` carregado com outra janela, a fábrica envia sem perguntar ao porteiro, e o Ollama pode recarregar o modelo. O brief manda olhar só o nome.
  4. **Endereço do repositório.** No envio do brief, o GitHub avisou que o repositório agora está em `advogadaparceira/pet_sint`; o envio funcionou. Os documentos ainda dizem `sidarta1975/pet_sint`.
- Resumo, Doing, Backlog e Done do `docs/PLAN.md` atualizados: não: desde o brief 030 o estado fica em `ESTADO_ATUAL_pet_sint.md`, atualizado.
