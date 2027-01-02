# Relatório do brief 066 — Ler pela API um lote novo de petições

Data: 2027-01-02. Executor: Claude Opus 5.6.

## 1. O que mudou para o responsável

- **O programa lê só os lotes pedidos:** `uv run python -m revisao_lotes --lote 20`. Sem `--lote`, ele explica o uso e não envia nada. O comando completo está em `docs/docs/pendencias_para_o_computador.md`.
- **O limite é de US$ 6 por lote pedido,** ou o de `--limite`. O que já se gastou nos outros lotes não conta.
- **Não há mais hora de parar.**
- **O resultado sai por lote,** no relatório e no fim do Terminal, com a soma dos lotes 1 a 19 para comparar.
- **Modelo, esforço e instrução são os mesmos** dos lotes antigos. Na instrução só mudaram as duas datas que o brief pediu.

## 2. Provas, com a API falsa

**Na cópia de `~/github/pet_sint_lotes`, com um lote 20 de três petições de mentira (aceites 2 a 4):**

| | Resultado |
|---|---|
| Petições enviadas | as três do lote 20, e nenhuma outra |
| `problemas_confirmados.csv` | 370 linhas antigas iguais e na mesma ordem, e 2 novas |
| `conferir_na_fonte.csv` e `sem_confirmacao.csv` | iguais: 83 e 168 linhas |
| Soma dos lotes 1 a 19 | 1.486 lidas, 295 com problema confirmado (19,9%), 86 graves, US$ 48,12 |
| `conserto` | lê 329 problemas de 293 petições; antes, 327 de 291 |
| Página dos guardrails | abre e lê 284 problemas de 251 petições; antes, 282 de 249 |

O `conserto` foi provado na função que lê a lista. A página dos guardrails foi aberta pelos testes, num servidor temporário, e calculou a estimativa de "Procurar erros repetidos nos lotes" sobre a cópia.

**Simulação com as petições de verdade dos lotes 20 e 21,** só lidas, e com os custos sorteados entre os reais de 25/12/2026, quatro vezes cada um:

| Lote | Petições | Gasto | Coube em US$ 6 |
|---|---|---|---|
| 20 | 20 | US$ 0,67 a 0,79 | sim |
| 21 | 100 | US$ 2,96 a 3,48 | sim |

Todas têm arquivo e ficha, e todas as normas das fichas estão na lista conferida.

## 3. Para saber antes de rodar

- **Um lote de 100 vai em cerca de quatro ondas seguidas, e mais uma de confirmação.** A trava reserva o pior caso, perto de US$ 0,14 por petição, e por isso só umas 35 cabem de cada vez em US$ 6. Cada onda espera a anterior voltar. Com `--limite 20`, as 100 cabem de uma vez; o gasto provável é o mesmo.
- **Já há lotes até o 35 no índice:** 1.495 petições `conferida` do 20 em diante. Nenhuma é lida sem o número do lote no comando.
- **Lote lido entra na fila do `conserto` e dos guardrails,** porque os dois leem a mesma lista.

## 4. O que o brief não dizia e como ficou

1. **Onda preparada que não chegou a sair,** de um comando anterior: só sai se for toda dos lotes pedidos e couber no limite de agora. Senão é marcada como não enviada, e as petições voltam para a fila do lote delas.
2. **Onda recolhida de um lote que não foi pedido:** a segunda leitura dele só sai quando ele for pedido. Até lá, os problemas ficam em `sem_confirmacao.csv`, e a linha desse lote na tabela mostra menos do que vai mostrar.
3. **O que já se gastou no próprio lote conta no limite dele.** Rodar de novo não dá mais US$ 6.
4. **Lote que nunca foi lido nem pedido** não aparece no relatório, nem em "O que não foi lido".
5. **O teste do formato, com três petições,** não se repete: já houve onda nessa pasta.

## RELATÓRIO FINAL

- Brief executado: 066, "Ler pela API um lote novo de petições".
- Arquivos criados: este relatório. Entra também o brief, que não estava no git.
- Arquivos alterados (com resumo da mudança em uma linha cada):
  - `revisao_lotes/__main__.py`: `--lote` e `--limite`, e a recusa do lote que não está no índice;
  - `revisao_lotes/ondas.py`: a fila e o limite só dos lotes pedidos, a data do envio, e sem as horas;
  - `revisao_lotes/relatorio.py`: a tabela por lote, e o gasto dos lotes pedidos;
  - `revisao_lotes/leitura.py`: lê só os lotes que interessam;
  - `revisao_lotes/formatos.py` e `revisao_lotes/config.toml`: os dois valores novos no lugar dos quatro antigos;
  - `revisao_lotes/api.py`: sai o cancelamento, que só servia à hora de cancelar;
  - `revisao_lotes/instrucoes/leitura.md` e `confirmacao.md`: as duas datas;
  - `testes/test_revisao_lotes.py`: os casos novos; saem os três testes de horário;
  - `docs/PLAN.md`, `docs/docs/pendencias_para_o_computador.md`, `ESTADO_ATUAL_pet_sint.md` e `CONTEXT_pet_sint.md`.
- Arquivos preservados literalmente na área afetada: `conserto/`, `campos/`, `fabrica/`, `dados/`, `instrucoes/`, `config/` e `pyproject.toml`. `docs/ARQUITETURA.md` e `LEIA-ME.md` não citam o comando antigo. `saida/` não foi tocada, e `~/github/pet_sint_lotes` foi só lida.
- Testes rodados e resultado (com a saída colada). Os do aceite foram escritos antes do código e vistos falhar. O gate foi rodado com os testes em oito partes ao mesmo tempo:

```
ruff check: All checks passed!
ruff format --check: 337 files already formatted
mypy fabrica revisao_lotes campos conserto exportacao: Success: no issues found in 85 source files
pytest, parte 1: 400 passed in 3.05s
pytest, parte 2: 399 passed in 27.38s
pytest, parte 3: 395 passed in 48.95s
pytest, parte 4: 395 passed in 74.47s
pytest, parte 5: 392 passed in 78.30s
pytest, parte 6: 399 passed in 54.27s
pytest, parte 7: 398 passed in 71.46s
pytest, parte 8: 396 passed in 124.80s
```

  São 3.174 testes. O `scripts/entregar.sh 066` roda o gate inteiro de novo antes dos commits.
- Comandos executados: as ferramentas do gate, as provas na cópia e `scripts/entregar.sh 066`. Nenhuma chamada à API, ao modelo local ou à internet. O envio ao GitHub é feito pela entrega.
- Lista de arquivos para `git add` e texto do commit:

```
CONTEXT_pet_sint.md
ESTADO_ATUAL_pet_sint.md
docs/PLAN.md
docs/briefs/brief_066_ler_pela_api_um_lote_novo_2027-01-02.md
docs/docs/doc_066_ler_pela_api_um_lote_novo_2027-01-02.md
docs/docs/pendencias_para_o_computador.md
revisao_lotes/__main__.py
revisao_lotes/api.py
revisao_lotes/config.toml
revisao_lotes/formatos.py
revisao_lotes/instrucoes/confirmacao.md
revisao_lotes/instrucoes/leitura.md
revisao_lotes/leitura.py
revisao_lotes/ondas.py
revisao_lotes/relatorio.py
testes/test_revisao_lotes.py

Brief 066: ler pela API só os lotes pedidos

python -m revisao_lotes --lote 20 lê só as petições conferidas desse lote,
com limite de gasto próprio. Saem a hora de parar e a de cancelar. A data da
instrução é a do envio; modelo, esforço e o resto da instrução não mudam. O
relatório ganha a tabela por lote, com a soma dos lotes 1 a 19.

Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>
```

- Pendências e decisões que ficaram abertas:
  1. **Do responsável:** rodar o comando da seção 1 para o lote 20.
- Resumo, Doing, Backlog e Done do `docs/PLAN.md` atualizados: sim, só o Done.
