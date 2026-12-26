# Relatório do brief 057 — Propagação pela LLM local, e casos difíceis para o responsável

Data: 2026-12-26. Executor: Claude Opus 5.6.

## 1. O que mudou para o responsável

- **"Aplicar revisão" não manda mais nenhum trecho das outras petições para a API.** A API só lê a correção, uma vez. O programa troca os textos iguais e as formas. A LLM local lê e reescreve o resto, sem custo.
- **O que a LLM local não decide com segurança não muda** e fica na aba "Casos difíceis" (antes, "Dúvidas"). Lá se resolve cada caso ou se marcam os que vão para a API. O custo aparece antes, e nada sai sem a confirmação.
- **Com a LLM local ocupada por outro projeto,** a página diz quantos trechos faltam e mostra o botão "Continuar". Nada vai para a API no lugar dela.
- **Sem a API** (falta de crédito, por exemplo), a LLM local lê a própria correção, e a página avisa para conferir o texto da regra.
- **No cartão do trecho:** a correção salva aparece primeiro, e o texto atual, em cinza, embaixo; a página avisa quando o subtítulo ficou de fora e o repõe com um clique; o campo "Versão correta" cresce com o texto; a palavra "null" sumiu; e "O que o agente vai fazer" diz quem faz o quê.

## 2. Prova com os dados reais, em cópia, sem API nem modelo local

Cópias de `~/github/pet_sint` e `~/github/pet_sint_lotes`, pelas rotas da página, com a API e a LLM local falsas. A correção é a da B07, trecho 9, com a leitura que a API já tinha gravado em 26/12/2026.

| Pergunta | Resultado |
|---|---|
| Trechos a ler | 88, todos com texto diferente: 2 da base e 86 dos lotes |
| Pedidos à LLM local, se nenhum trecho mudar | **176** (duas perguntas por trecho) |
| Pedidos à LLM local, se todos mudarem | **352** (mais uma reescrita e uma confirmação por trecho) |
| Pedidos à API ao aplicar | **0**: a leitura desta correção já estava gravada. Numa correção nova, seria **1** |
| Pedidos à API com os 88 em "Casos difíceis" | 0, enquanto o responsável não mandar |
| Se ele mandar os 88 | custo provável e máximo no limite de US$ 10,00 por envio |
| Maior pedido à LLM local | cerca de 20.500 caracteres |

- Resposta fora do formato é pedida de novo uma vez. Os números acima não contam essas repetições: elas podem, no pior caso, dobrar os pedidos.
- Foram três simulações, cada uma numa cópia: tudo se mantém, tudo muda, e as duas respostas nunca combinam. Nesta última, os 88 foram para "Casos difíceis" e nenhuma petição mudou.
- **A prova mede quantidade, e não qualidade.** A LLM local de verdade não foi chamada, e o tempo real não foi medido.
- Os lotes ficaram iguais (SHA-256). As cópias foram apagadas.

## 3. Decisões de construção

1. **Um texto novo do responsável vence a espera.** Trecho que ele muda à mão não volta a ser lido pela API sozinho.
2. **Quem escreveu o trecho fica registrado.** O exemplo reescrito pela LLM local entra no banco com a origem `ia_local`, e não como se fosse da API. Os arquivos antigos, sem o campo, contam como da API.
3. **Qualquer erro da API na leitura da correção,** e não só falta de crédito, chave ou recusa, passa a leitura para a LLM local, com a mensagem da API mostrada. A queda da rede continua sendo pausa. Resposta da API fora do formato duas vezes segue como antes: vira orientação.
4. **Norma proibida no motivo e usada na versão correta** vale: o que ele escreveu no texto prevalece.
5. **A comparação deixa de fora** os textos que a LLM local já tinha separado antes de a API ler. Contá-los daria sempre 100%.
6. **Queda no envio de um caso difícil à API:** o caso cuja troca já foi gravada não reaparece na aba, mesmo se o programa parou antes de fechá-lo. O defeito apareceu no teste que interrompe o programa depois de cada gravação, e foi corrigido.

## 4. Arquivos fora da lista do brief, e por quê

- `fabrica/__main__.py`: as mensagens do Terminal ainda diziam que a IA da API leria os trechos.
- `fabrica/elementos.py`: a mensagem de erro com as origens aceitas de um exemplo.
- `testes/apoio_local.py` e `testes/test_base.py`: a LLM local e o porteiro falsos dos testes.
- `ESTADO_ATUAL_pet_sint.md` e `CONTEXT_pet_sint.md`: a linha do brief e o número de testes.
- `fabrica/comum/config.py` está na lista e não precisou mudar: os campos novos ficam em `formatos.py`.

## 5. Testes que mudaram por causa da decisão

Os testes antigos que esperavam a API lendo os trechos ao aplicar passaram a uma de duas formas: a LLM local falsa faz o trabalho, ou o caso vai para "Casos difíceis" e é mandado para a API, para continuar provando esse caminho. São de `test_atualizacao.py`, `test_propagacao.py`, `test_norma_do_responsavel.py`, `test_revisao_trechos.py`, `test_interface.py`, `test_revisao_fabrica.py` e `test_enderecamento.py`. Duas verificações mudaram de sentido:

- a recusa da API na leitura da correção não vira mais orientação: quem lê é a LLM local (agora em `test_propagacao_local.py`);
- o custo provável e o máximo saíram da janela de "Aplicar revisão" e são provados em "Mandar para a API".

**Fora da ordem do brief:** ele pede os testes de aceite antes do código, e nesta sessão o código veio primeiro. Os testes foram escritos depois.

## RELATÓRIO FINAL

- Brief executado: 057, "Propagação pela LLM local, e casos difíceis para o responsável".
- Arquivos criados: `scripts/comparar_triagem_local.py`; as quatro instruções `instrucoes/local_*.md`; `testes/apoio_local.py`; `testes/test_propagacao_local.py`; e este relatório. O brief, que não estava no git, entra nesta entrega.
- Arquivos alterados (com resumo da mudança em uma linha cada):
  - `config/config.toml`: os três números do brief para a LLM local;
  - `fabrica/comum/formatos.py`: as tarefas e respostas da LLM local, `normas_proibidas`, quem respondeu e a comparação;
  - `fabrica/comum/modelo_local.py`: o pedido geral, usado também por `conferir`;
  - `fabrica/propagacao.py`: as duas perguntas, a reescrita, a confirmação, os casos difíceis, a vez e o envio à API só pelo botão;
  - `fabrica/atualizacao.py`: a troca na petição-modelo feita pela LLM local e o caso mandado para a API;
  - `fabrica/revisao_trechos.py` e `fabrica/revisao_fabrica.py`: a leitura da correção sem a API, a estimativa e a parada do trabalho;
  - `fabrica/__main__.py` e `fabrica/elementos.py`: as mensagens;
  - `fabrica/interface/servidor.py` e `fabrica/interface/revisao.html`: "Casos difíceis", "Mandar para a API", "Continuar", o andamento e os cinco pontos da seção 7;
  - `instrucoes/classificar_correcao.md`: as normas que o motivo manda não usar;
  - os testes da seção 5 e `testes/test_base.py`;
  - `docs/ARQUITETURA.md`, `docs/PLAN.md`, `docs/docs/pendencias_para_o_computador.md`, `ESTADO_ATUAL_pet_sint.md` e `CONTEXT_pet_sint.md`.
- Arquivos preservados literalmente na área afetada: `fabrica/comum/porteiro_cliente.py`, `fabrica/comum/api_claude.py`, `instrucoes/triar_trechos.md`, `instrucoes/atualizar_trecho.md`, `instrucoes/confirmar_troca.md`; `saida/`, `peticoes_para_aprovar/` e `~/github/pet_sint_lotes`, só lidos.
- Testes rodados e resultado (com a saída colada):

```
ruff check                    All checks passed!
ruff format --check           256 files already formatted
mypy fabrica revisao_lotes    Success: no issues found in 56 source files
pytest testes, em 9 partes simultâneas: 2.230 passed, 1 failed (7 + 24 + 129 + 159 + 206 + 192 + 311 + 850 + 353)
pytest testes/test_revisao_fabrica.py, os 2 testes mudados, depois do acerto: 2 passed
```

  A falha era de um teste adaptado, que usava um módulo sem importá-lo. Acertada a importação, ele passa.

  A página foi aberta no Chrome sem janela, com dados de teste: o cartão com a correção salva, o aviso do subtítulo e o botão que o repõe, "Continuar", "Casos difíceis" e a janela de "Mandar para a API".

  O `scripts/entregar.sh 057` roda o gate inteiro de novo antes dos commits.
- Comandos executados: as ferramentas do gate, a prova em cópia, a página no Chrome sem janela e `scripts/entregar.sh 057`. Nenhuma chamada à API nem ao modelo local.
- Lista de arquivos para `git add` e texto do commit:

```
CONTEXT_pet_sint.md
ESTADO_ATUAL_pet_sint.md
config/config.toml
docs/ARQUITETURA.md
docs/PLAN.md
docs/briefs/brief_057_propagacao_pela_llm_local_e_casos_dificeis_2026-12-26.md
docs/docs/doc_057_propagacao_pela_llm_local_e_casos_dificeis_2026-12-26.md
docs/docs/pendencias_para_o_computador.md
fabrica/__main__.py
fabrica/atualizacao.py
fabrica/comum/formatos.py
fabrica/comum/modelo_local.py
fabrica/elementos.py
fabrica/interface/revisao.html
fabrica/interface/servidor.py
fabrica/propagacao.py
fabrica/revisao_fabrica.py
fabrica/revisao_trechos.py
instrucoes/classificar_correcao.md
instrucoes/local_confirmar.md
instrucoes/local_ja_atende.md
instrucoes/local_reescrever.md
instrucoes/local_tem_o_problema.md
scripts/comparar_triagem_local.py
testes/apoio_local.py
testes/test_atualizacao.py
testes/test_base.py
testes/test_enderecamento.py
testes/test_interface.py
testes/test_norma_do_responsavel.py
testes/test_propagacao.py
testes/test_propagacao_local.py
testes/test_revisao_fabrica.py
testes/test_revisao_trechos.py

Brief 057: propagação pela LLM local, e casos difíceis para o responsável

Aplicar uma correção não manda mais trecho das outras petições para a API:
a LLM local lê e reescreve, e o que ela não decide com segurança espera o
responsável, que resolve ou manda para a API com o custo na tela. A página
mostra primeiro a correção salva e avisa do subtítulo perdido.

Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>
```

- Pendências e decisões que ficaram abertas:
  1. **Do responsável: a medição da LLM local ainda não tem com o que comparar.** A API não leu nenhum trecho das outras petições até hoje. Pela regra nova, ela só leria os que a LLM local já separou, e esses não medem nada. O programa de comparação diz isso e termina. Para medir os 90%, a API teria de ler uma vez, de propósito, os 88 trechos de uma correção. Na prova do brief 056, essa leitura custaria até US$ 1,87. Isso pede uma decisão e um brief.
  2. **Enquanto não houver medição,** a página não mostra aviso sobre a qualidade da LLM local. O que protege são as duas perguntas, as regras do programa e a leitura do responsável: nas petições-modelo, em "Atualizados pelo agente"; nos lotes, em "Banco inteiro", com o antes e o depois.
  3. **Trecho reescrito pela LLM local numa petição-modelo** pode servir de exemplo às próximas petições antes de o responsável o aprovar. Já era assim com o que a API reescrevia. O brief não trata disso.
  4. **Conferentes das rodadas:** os pedidos a eles ainda não levam as normas do responsável (pendência 2 do relatório do 056).
  5. **Recarregar a página também para o trabalho,** porque o navegador não distingue recarregar de fechar. "Continuar" retoma sem repetir nada.
  6. **O tempo real** dos 176 a 352 pedidos só se sabe na primeira aplicação.
- Resumo, Doing, Backlog e Done do `docs/PLAN.md` atualizados: sim, só o Done.
