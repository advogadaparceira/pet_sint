# Relatório do brief 041 — Correções para integrar o ramo base-032

Data: 2026-12-23. Ramo `base-032`, sobre o commit `157d1a5`.

As nove correções (A1 a A9) estão feitas, e o gate passa com 1483 testes, também na cópia só com os arquivos do git. A integração em `main` é do responsável.

## 1. O que mudou

| Correção | Antes | Agora | Testes novos |
|---|---|---|---|
| A1 | O bloco com `Decisão: reprovado` perdia o motivo quando o formulário era regravado ou o trecho era clicado | O bloco volta como foi escrito; a página mostra o erro e o texto; aplicar continua recusando | 4 |
| A2 | O texto ainda não aplicado sumia quando o agente trocava o trecho | O motivo e a versão correta passam para o trecho novo, com a decisão vazia; o andamento e o resultado avisam | 3 |
| A3 | Mudar ou desfazer decisão aplicada era ignorado | Vale a última decisão de cada petição; desfazer grava `decisao_desfeita`; motivo mudado depois de aplicado gera aviso | 8 |
| A4 | A terceira troca (A para B, volta, B de novo) era descartada | É gravada; se não for, a página mostra erro | 3 |
| A5 | Trecho reprovado ia no pedido da versão 2 e no da retomada | A lista é filtrada; o pedido não enviado é trocado por outro (`_n2`, `_n3`), e o antigo fica intacto | 6 |
| A6 | A retomada aplicava, sobre a versão correta, a resposta dada ao texto antigo | O nome do pedido leva o trecho: trecho diferente, pedido novo | 2 |
| A7 | Duas decisões ao mesmo tempo: uma se perdia | Uma trava para as seis rotas que gravam; decisão sobre texto que mudou é recusada | 4 |
| A8 | O fim da aplicação apagava o texto não salvo | Aplicar não começa com texto não salvo e diz em quais trechos | 1 |
| A9 | O segundo pedido de tipos era descartado em silêncio | É recusado, com o número e o texto do pedido aberto | 1 |

São 32 testes novos: 30 funções, duas delas com dois casos cada.

## 2. Os testes falhando antes

Os testes foram escritos antes do código. Durante a implementação acrescentei um (a aplicação espera a decisão que está sendo gravada) e ajustei uma conferência de texto da página. Por isso a saída abaixo é a dos testes finais, rodados contra o código do commit `157d1a5` numa cópia temporária:

```
testes/test_atualizacao.py:410: AssertionError: assert 'Decisão: \nMotivo: Motivo pendente.\nVersão correta: Texto pendente.\n' in '4 de 9 — Exposição dos fatos (C11) — a
testes/test_atualizacao.py:410: AssertionError: assert 'Decisão: \nMotivo: Motivo pendente.\nVersão correta: Texto pendente.\n' in '4 de 9 — Exposição dos fatos (C11) — a
testes/test_atualizacao.py:429: AssertionError: assert 'Decisão: \nMotivo: Motivo guardado.\n' in '4 de 9 — Exposição dos fatos (C11) — atualizado pelo agente <!-- trecho
testes/test_atualizacao.py:453: AssertionError: assert (1 == 2)
testes/test_base.py:822: assert ('C11_b01_B01_4' not in '{"model": "...ecusas"]}}}}'
testes/test_base.py:845: assert 'C11_b01_B01_4' not in '{"model": "...ecusas"]}}}}'
testes/test_base.py:860: assert 'C11_b01_B01_4' not in '{"model": "...ecusas"]}}}}'
testes/test_base.py:883: assert 'C11_b01_B01_4' not in '{"model": "...ecusas"]}}}}'
testes/test_base.py:883: assert 'C11_b01_B01_4' not in '{"model": "...ecusas"]}}}}'
testes/test_base.py:898: AssertionError: assert False
testes/test_interface.py:413: AssertionError: assert ('', '') == ('Os fatos es...Texto certo.')
testes/test_interface.py:439: AssertionError: assert 1 == 9
testes/test_interface.py:447: KeyError: 'lido'
testes/test_interface.py:527: AssertionError: assert ['aplicar', 'decisão'] == ['decisão', 'aplicar']
testes/test_interface.py:536: ValueError: substring not found
testes/test_interface.py:550: KeyError: 'avisos'
testes/test_revisao_trechos.py:585: AssertionError: assert 'Decisão: reprovado\nMotivo: O fundamento\nestá raso.\nVersão correta: Outro texto.\n' in '5 de 9 — Fundamentos
testes/test_revisao_trechos.py:599: AssertionError: assert 'Decisão: aprovo\nMotivo: Os fatos estão vagos.\nVersão correta: Texto certo.' in '4 de 9 — Exposição dos fatos
testes/test_revisao_trechos.py:611: AssertionError: assert 'Motivo: Os fatos estão vagos.' in '4 de 9 — Exposição dos fatos (C11) <!-- trecho: C11_b01_B01_4 -->\n\n[NOME 
testes/test_revisao_trechos.py:624: ValueError: not enough values to unpack (expected 1, got 0)
testes/test_revisao_trechos.py:641: AssertionError: assert 'aprovado_pelo_responsavel' == 'decisao_desfeita'
testes/test_revisao_trechos.py:658: AssertionError: assert 'C11_b01_B01_4' in []
testes/test_revisao_trechos.py:677: AssertionError: assert ['Os fatos estão vagos.'] == ['Os fatos es...da consulta.']
testes/test_revisao_trechos.py:717: AttributeError: 'Estimativa' object has no attribute 'avisos'. Did you mean: 'aviso'?
testes/test_revisao_trechos.py:734: AssertionError: assert 'Decisão: aprovo' in '4 de 9 — Exposição dos fatos (C11) <!-- trecho: C11_b01_B01_4 -->\n\n[NOME DA PARTE AUTOR
testes/test_variantes.py:533: AssertionError: assert 'C04-gerais' == 'C04-especiais'
testes/test_variantes.py:544: AssertionError: assert 'C04-gerais' == 'C04-especiais'
testes/test_variantes.py:554: assert (200 == 400)
testes/test_variantes.py:570: assert 200 == 400

FAILED testes/test_atualizacao.py::test_decisao_pendente_passa_para_o_trecho_novo[reprovo]
FAILED testes/test_atualizacao.py::test_decisao_pendente_passa_para_o_trecho_novo[reprovado]
FAILED testes/test_atualizacao.py::test_texto_guardado_depois_de_desfazer_passa_na_mesma_rodada
FAILED testes/test_atualizacao.py::test_retomada_olha_a_versao_nova_do_responsavel
FAILED testes/test_base.py::test_versao_2_nao_leva_trecho_reprovado
FAILED testes/test_base.py::test_lista_gravada_sem_pedido_e_filtrada
FAILED testes/test_base.py::test_pedido_gravado_e_nao_enviado_e_trocado
FAILED testes/test_base.py::test_segundo_pedido_igual_tambem_e_trocado[True]
FAILED testes/test_base.py::test_segundo_pedido_igual_tambem_e_trocado[False]
FAILED testes/test_base.py::test_pedido_novo_continua_valendo_se_o_trecho_volta
FAILED testes/test_interface.py::test_pagina_mostra_o_bloco_com_erro
FAILED testes/test_interface.py::test_decisoes_simultaneas_nao_se_perdem
FAILED testes/test_interface.py::test_decisao_com_texto_lido_antigo_e_recusada
FAILED testes/test_interface.py::test_aplicar_espera_a_decisao_que_esta_sendo_gravada
FAILED testes/test_interface.py::test_aplicar_nao_joga_fora_texto_nao_salvo
FAILED testes/test_interface.py::test_estimativa_leva_os_avisos_a_pagina
FAILED testes/test_revisao_trechos.py::test_bloco_com_erro_continua_no_formulario_regravado
FAILED testes/test_revisao_trechos.py::test_clique_sobre_bloco_com_erro_mantem_o_texto
FAILED testes/test_revisao_trechos.py::test_bloco_sem_a_linha_decisao_nao_perde_o_texto
FAILED testes/test_revisao_trechos.py::test_reprovar_depois_de_aprovado_e_aplicado
FAILED testes/test_revisao_trechos.py::test_desfazer_aprovacao_aplicada
FAILED testes/test_revisao_trechos.py::test_ultima_decisao_vale_na_ida_e_na_volta
FAILED testes/test_revisao_trechos.py::test_reprovar_de_novo_com_outro_motivo_cria_outra_correcao
FAILED testes/test_revisao_trechos.py::test_motivo_mudado_depois_de_aplicado_avisa
FAILED testes/test_revisao_trechos.py::test_formulario_refeito_do_zero_nao_desfaz_o_que_foi_aplicado
FAILED testes/test_variantes.py::test_trocar_voltar_e_trocar_de_novo_vale
FAILED testes/test_variantes.py::test_troca_do_mesmo_trecho_por_duas_peticoes
FAILED testes/test_variantes.py::test_troca_que_nao_foi_gravada_e_erro
FAILED testes/test_variantes.py::test_segundo_pedido_de_tipos_com_outro_texto_e_recusado
29 failed, 109 passed in 24.27s
```

Três testes novos já passavam antes, ao contrário do que o brief pede. Eles guardam comportamento que já estava certo e que a correção podia quebrar:

- `test_peticao_reprovada_inteira_nao_volta_pelo_formulario` (correção 3, teste 5);
- `test_retomada_sem_mudanca_nao_pede_de_novo` (correção 6, teste 2);
- `test_com_a_aplicacao_em_andamento_nada_grava` (correção 7, teste 3). O defeito real, a decisão que começa a ser gravada junto com a aplicação, é o do teste acrescentado, que falhava.

## 3. Depois da correção

Gate na pasta do projeto, código 0:

```
== ruff check
All checks passed!
== ruff format --check
187 files already formatted
== mypy fabrica
Success: no issues found in 42 source files
== pytest testes
============================= test session starts ==============================
======================= 1483 passed in 186.43s (0:03:06) =======================
```

Gate na cópia (`git worktree` do `157d1a5` com os 13 arquivos mudados por cima, sem `saida/` nem `peticoes_para_aprovar/`), código 0, com as ferramentas do `.venv` do projeto. A cópia foi removida.

```
======================= 1483 passed in 140.88s (0:02:20) =======================
```

`test_banco_so_acrescenta`, `test_retomada_nao_repete_pedido` e `test_retomada_depois_de_pausa_continua_de_onde_parou` passam sem mudança.

Outras duas conferências:

- **Página no navegador:** 17 verificações num Chrome separado, com pasta temporária e API falsa, todas certas. Incluem o roteiro abaixo, duas gravações seguidas, a edição por outra aba e o segundo pedido de tipos.
- **Estado real:** li uma cópia de `saida/` com o código novo, sem rodar comando da fábrica. Nenhuma decisão nova, nenhum aviso e nenhum bloco com erro na `b01`: o que já foi aplicado não será aplicado de novo. A cópia foi apagada.

## 4. Roteiro para o responsável conferir a correção 8

1. Abra a página de revisão e, num trecho, clique em Reprovar.
2. Na versão correta, escreva duas linhas: `Texto de teste` e `## teste`. Clique fora do campo. A página recusa e mostra "Alterações não salvas".
3. Clique em Aplicar revisão. A página diz "Há texto não salvo", com o trecho, e não aplica nada.
4. Feche o aviso: o texto continua no campo. Para descartar, use "Descartar este texto" no próprio aviso.

## 5. Decisões do executor

1. **Troca por duas petições (A4).** O brief compara o evento com o último da mesma petição. Quando duas petições usam o mesmo trecho, isso ainda perderia uma troca de variante. O evento só é tido como repetido se o valor também for o que vale hoje para o trecho.
2. **Reprovar de novo com outro motivo (A3)** cria outra correção; com o mesmo motivo, reaproveita a que existe.
3. **Trecho aprovado e agora reprovado (A3)** não conta como aprovado na classificação da própria correção. Se contasse, a regra nova seria tida como insegura por reprovar o trecho que a motivou.
4. **Formulário apagado e refeito (A3)** traz as decisões já aplicadas. Vazio, ele pareceria desfazer todas.
5. **Mesmo trecho em duas partes da petição (A3):** a reprovação vale sobre a aprovação, e as duas sobre a vazia.
6. **Exemplo com dois erros apontados (A5)** não é tirado da lista já gravada. O brief só manda tirar o reprovado, o substituído e o com erro de correção.
7. **Segunda tentativa (A5):** o pedido que substitui o `t2` conta como a segunda. Continua não existindo terceira.
8. **Avisos no Terminal (A3)** saem ao aplicar, depois da confirmação, porque `fabrica/__main__.py` não pode mudar neste brief. Na página aparecem antes.

## RELATÓRIO FINAL

- Brief executado: 041, correções para integrar o ramo `base-032`.
- Arquivos criados: este relatório.
- Arquivos alterados (com resumo da mudança em uma linha cada):
  - `fabrica/revisao_trechos.py`: leitura dos blocos com erro, texto que passa ao trecho novo, decisão mudada ou desfeita, avisos e recusa de texto que mudou.
  - `fabrica/atualizacao.py`: trecho no nome dos pedidos e avisos no andamento.
  - `fabrica/elementos.py`: evento repetido por grupo e última decisão de cada petição.
  - `fabrica/base.py`: lista de exemplos filtrada e pedido não enviado trocado por outro.
  - `fabrica/variantes.py`: erro quando a troca não é gravada e recusa do segundo pedido de tipos.
  - `fabrica/comum/formatos.py`: evento `decisao_desfeita`.
  - `fabrica/interface/servidor.py`: trava única, texto lido pela página, erro do bloco e avisos.
  - `fabrica/interface/revisao.html`: bloco com erro à vista, gravações em fila, texto não salvo protegido e avisos.
  - `testes/test_revisao_trechos.py`, `testes/test_atualizacao.py`, `testes/test_base.py`, `testes/test_variantes.py`, `testes/test_interface.py`: testes de aceite.
  - `ESTADO_ATUAL_pet_sint.md`: versão 7.
- Arquivos preservados literalmente na área afetada: `fabrica/__main__.py`, `fabrica/sugestao_elemento.py`, `testes/test_elementos.py`, `dados/`, `instrucoes/`, `config/`, `scripts/`, `saida/` e `peticoes_para_aprovar/`.
- Testes rodados e resultado (com a saída colada): seções 2 e 3.
- Comandos executados: `scripts/verificar.sh`, aqui e na cópia; `pytest` dos arquivos afetados; `git worktree add` e `remove`; `node --check` do JavaScript; Chrome sem janela contra pasta temporária; `scripts/entregar.sh 041`.
- Lista de arquivos para `git add` e texto do commit:

```
fabrica/atualizacao.py
fabrica/base.py
fabrica/comum/formatos.py
fabrica/elementos.py
fabrica/interface/revisao.html
fabrica/interface/servidor.py
fabrica/revisao_trechos.py
fabrica/variantes.py
testes/test_atualizacao.py
testes/test_base.py
testes/test_interface.py
testes/test_revisao_trechos.py
testes/test_variantes.py
ESTADO_ATUAL_pet_sint.md
docs/docs/doc_041_correcoes_para_integrar_base_032_2026-12-23.md

Brief 041: correções para integrar o ramo base-032

Corrige A1 a A9 da auditoria do 040: texto do responsável que se perdia,
decisão mudada ou desfeita que era ignorada e trecho reprovado que voltava
ao redator.

Co-Authored-By: Claude Code <noreply@anthropic.com>
```

- Pendências e decisões que ficaram abertas:
  1. **Integração do `base-032` em `main`**, pelo responsável. Depois, o brief 042.
  2. **Atualização interrompida antes deste brief:** se houver alguma com resposta já recebida, a retomada pede de novo ao agente, porque o nome do pedido mudou. O custo é o de um pedido por trecho.
  3. **Linhas antigas do `ESTADO_ATUAL_pet_sint.md`:** ainda dizem que a `b01` espera a revisão, mas o banco já tem 22 aprovações e 1 reprovação. O brief não pedia mudar essas linhas; ficam para os acertos de documento do 042.
- Resumo, Doing, Backlog e Done do `docs/PLAN.md` atualizados: não: desde o brief 030 o estado fica em `ESTADO_ATUAL_pet_sint.md`, atualizado.
