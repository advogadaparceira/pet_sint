# Relatório do brief 063 — A leitura das páginas oficiais e o artigo revogado no D03

Data: 2026-12-31. Executor: Claude Opus 5.6.

## 1. O que mudou para o responsável

- **A lista sai sem nenhum campo vazio,** na prova com as páginas que você baixou hoje. Antes eram 29.
- **O D03 deixa de citar o art. 194 do Código Civil,** revogado em 2006. A troca vale só na lista; o catálogo não mudou.
- **O ADCT não se confunde mais com a Constituição.** Um artigo que só existe numa das partes não é confirmado na outra.

## 2. Prova, com os dados e as páginas reais, em cópia e sem internet

| | Confirmadas | Revogadas | Não existem | Não provadas |
|---|---|---|---|---|
| Como você rodou | 665 | 1 | 14 | 14 |
| Com a correção, sem a troca do D03 | 693 | 1: art. 194 do Código Civil | 0 | 0 |
| Com a correção e a troca | 693 | 0 | 0 | 0 |

- São os números que o brief esperava.
- As 665 de antes continuam confirmadas, todas com o mesmo texto oficial.
- A lista foi recusada sem `--nova-versao` e, com ela, saiu como 7.2: 0 campos vazios e 0 citações incompletas.
- Nenhuma página foi pedida à internet.

**Efeitos colaterais procurados nas 45 páginas guardadas:** nenhuma traz letra de artigo separada do traço por espaço, que a correção deixaria de ler. Os incisos sem traço que passaram a ser lidos são todos incisos. Além da Constituição, há três: no Código Penal, no Código Eleitoral e na Lei 8.245/1991.

## 3. O que convém saber

- **A mesma leitura vale para `--tabela` e `--lotes`.** Os relatórios dessas duas opções, feitos antes de hoje, podem trazer como "não existe" uma norma que existe. Não refiz essas conferências: o brief só pede a da lista.
- **Página que traga só o ADCT** não confirma artigo dele, porque o título viria antes do primeiro artigo. É a regra do brief; a norma ficaria "não provada", nunca confirmada por engano.

## RELATÓRIO FINAL

- Brief executado: 063, "A leitura das páginas oficiais e o artigo revogado no elemento D03".
- Arquivos criados: este relatório. Entra também o brief 063, que não estava no git.
- Arquivos alterados (com resumo da mudança em uma linha cada):
  - `scripts/conferir_normas.py`: a letra colada no traço, o ADCT depois do primeiro artigo e o inciso sem traço;
  - `exportacao/dados/textos_da_lista.json`: a troca do D03;
  - `testes/test_conferir_normas.py`: seis casos novos, escritos antes do código e vistos falhar; os que já existiam não mudaram;
  - `testes/test_exportacao_lista.py`: a conta das trocas, de 36 para 37;
  - `docs/PLAN.md` e `docs/docs/pendencias_para_o_computador.md`;
  - fora da lista do brief: `docs/ARQUITETURA.md` (o número de trocas), `ESTADO_ATUAL_pet_sint.md` e `CONTEXT_pet_sint.md` (a situação da lista, a linha do brief e o número de testes).
- Arquivos preservados literalmente na área afetada: `fabrica/`, `dados/`, `instrucoes/`, `config/` e `pyproject.toml`; `~/github/pet_sint/saida` e `~/github/pet_sint_lotes`, só lidos.
- Testes rodados e resultado (com a saída colada). O gate foi rodado com os testes em oito partes ao mesmo tempo:

```
ruff check: All checks passed!
ruff format --check: 323 files already formatted
mypy fabrica revisao_lotes campos conserto exportacao: Success: no issues found in 83 source files
pytest, parte 1: 400 passed in 39.48s
pytest, parte 2: 363 passed in 59.15s
pytest, parte 3: 363 passed in 63.47s
pytest, parte 4: 363 passed in 199.01s
pytest, parte 5: 364 passed in 175.18s
pytest, parte 6: 362 passed in 178.31s
pytest, parte 7: 362 passed in 94.85s
pytest, parte 8: 362 passed in 94.85s
```

  São 2.939 testes. O `scripts/entregar.sh 063` roda o gate inteiro de novo antes dos commits.
- Comandos executados: as ferramentas do gate, a prova em cópia dos dados e `scripts/entregar.sh 063`. Nenhuma chamada à API, ao modelo local nem à internet, salvo o envio ao GitHub pela entrega.
- Lista de arquivos para `git add` e texto do commit:

```
CONTEXT_pet_sint.md
ESTADO_ATUAL_pet_sint.md
docs/ARQUITETURA.md
docs/PLAN.md
docs/briefs/brief_063_leitura_das_paginas_oficiais_2026-12-31.md
docs/docs/doc_063_leitura_das_paginas_oficiais_2026-12-31.md
docs/docs/pendencias_para_o_computador.md
exportacao/dados/textos_da_lista.json
scripts/conferir_normas.py
testes/test_conferir_normas.py
testes/test_exportacao_lista.py

Brief 063: leitura das páginas oficiais, e o artigo revogado no D03

conferir_normas.py deixa de tomar a primeira palavra do texto por
letra do artigo, procura o ADCT só depois do primeiro artigo e lê
inciso sem traço no começo da linha. Na lista, o D03 não cita mais o
art. 194 do Código Civil, revogado.

Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>
```

- Pendências e decisões que ficaram abertas:
  1. **Do responsável:** conferir as normas e gerar a lista de novo, com `--nova-versao`. Os comandos estão em `docs/docs/pendencias_para_o_computador.md`.
  2. **Do responsável, se quiser:** refazer a conferência da tabela e a dos lotes, pela razão da seção 3.
- Resumo, Doing, Backlog e Done do `docs/PLAN.md` atualizados: sim, só o Done.
