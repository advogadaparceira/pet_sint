# Relatório do brief 060 — Campos com nome e resumo para busca

Data: 2026-12-27. Executor: Claude Opus 5.6.

## 1. O que mudou para o responsável

- **Comando novo, `python -m campos`.** O programa numera os números da petição, a IA diz quais são dado do caso e dá nome a cada um, e o programa confere a resposta.
- **O texto do banco não muda.** O resultado fica em `saida/campos/`. Quem consome usa `mapa_atual(id)` e `texto_para_o_agente(id)`.
- **Nada foi enviado à API.** A qualidade dos nomes, da separação entre lei e caso e dos resumos só aparece na amostra.

## 2. Prova com os dados reais, em cópia, com API falsa

| Item | Base (20) | Lotes (1.486) |
|---|---|---|
| Números numerados para a IA | 415 | 13.652 |
| Por petição, em média | 20,8 | 9,2 |
| Na maior | 39 | 42 |
| Petições sem nenhum | 0 | 14 |

- **Volta dos exemplos:** com um campo falso em cada número, as **1.506 petições voltaram idênticas**, letra por letra.
- **Só `saida/campos/` mudou:** os outros 9.648 arquivos da cópia (do projeto e dos lotes) ficaram iguais.
- **30 números sorteados, lidos com a frase:** nenhum é número de lei citada nem de item. Alguns são prazos legais escritos como duração ("dez dias (art. 860 da CLT)", "trinta dias para sanar o vício"). Eles vão mesmo à IA, que deve responder `lei`: é o que a amostra tem de mostrar.
- **O que as exclusões tiraram:** só 7 números com forma de candidato, todos lidos e certos (cinco dentro de colchetes, um "uma vez que" e um "art. 50").
- **A amostra:** as 20 da base, a de mais números de cada um dos 19 lotes e a L01_17_v2, de Consumidor.

| Custo | Provável | Máximo |
|---|---|---|
| Amostra, Haiku | US$ 0,03 | US$ 0,18 |
| Amostra, Sonnet | US$ 0,60 | US$ 3,61 |
| Tudo, Haiku | US$ 0,72 | US$ 5,34 |
| Tudo, Sonnet | **US$ 14,48** | US$ 106,87, que o limite corta em US$ 10 |

O brief previa cerca de US$ 9 para `tudo` com o Sonnet. **Pela conta do programa, o limite de US$ 10 para antes do fim, com cerca de dois terços das petições.** O máximo supõe o teto de saída inteiro e o reenvio de todas.

## 3. O risco que a prova mostrou: números fora da lista de unidades

A lista de unidades do brief não alcança tudo. Esses números não vão à IA e **ficam no texto do agente como se fossem fixos**:

- **3.394 números seguidos de outra palavra, em 1.140 petições.** As mais frequentes: testemunhas (137), empregados (78), empresas (71), pontos (71), metros (65), terços (60), filhos (53), quilômetros (47), hectares (35), credores (32), máquinas (30), clientes (28). A contagem é por palavra, e parte delas não é dado do caso ("dois requisitos", "duas partes");
- **396 anos soltos** ("em 2024"), que não são data completa;
- **361 números sozinhos em célula de tabela**, com a unidade no título da linha ou da coluna;
- **57 intervalos**, em que só o segundo número é candidato ("filhos de 9 e 13 anos").

Acrescentar unidade é uma linha do `campos/config.toml`. Anos soltos, células e intervalos pedem brief.

## 4. Decisões de construção

1. **A quantidade ao lado de `×` é candidata,** mesmo sem unidade: o exemplo do Objetivo, "(8 × R$ 49,90)", depende disso.
2. **"Uma vez que" fica fora:** não é número.
3. **No percentual, o "%" continua no texto,** porque o brief só inclui o "R$". A conta com percentual divide por 100.
4. **A amostra também usa o envio em lote** e também mostra o custo e pergunta antes. Rodada de novo, não paga outra vez.
5. **O resumo recusa qualquer algarismo** e número por extenso com unidade da lista. Nome de pessoa o programa não consegue verificar; a instrução proíbe.
6. **O que ficou pendente** só vai de novo com outro modelo ou com a instrução mudada.
7. **Esforço:** médio no Haiku e baixo no Sonnet, em `campos/config.toml`.

## 5. Diferenças da lista de arquivos do brief

- `testes/test_adaptacao_aos_padroes.py` mudou uma linha: ele confere o texto exato do gate, que agora inclui `campos`.
- `ESTADO_ATUAL_pet_sint.md` e `CONTEXT_pet_sint.md` ganharam a linha do brief e o número de testes, porque são os documentos que o executor lê primeiro.
- `pyproject.toml` não precisou mudar.

## 6. Testes

- Os três arquivos do aceite foram escritos antes do código, mas não foram rodados antes dele. São 133 testes.
- Seis testes dos comandos falharam na primeira execução, por erro dos próprios testes: limite falso alto demais, queda simulada que não acontecia, e textos procurados que também estão na instrução. Foram corrigidos nos testes.
- **Aceite 4:** os testes usam textos de teste; a volta nas 1.506 petições reais foi feita na prova em cópia.

## RELATÓRIO FINAL

- Brief executado: 060, "Campos com nome e resumo para busca".
- Arquivos criados: `campos/` (`__init__.py`, `__main__.py`, `candidatos.py`, `mapa.py`, `contas.py`, `equivalencias.py`, `api.py`, `relatorio.py`, `formatos.py`, `config.toml`, `instrucoes/mapear.md`, `instrucoes/equivaler.md`), `testes/test_campos_candidatos.py`, `testes/test_campos_mapa.py`, `testes/test_campos_comandos.py` e este relatório. O brief, que não estava no git, entra nesta entrega.
- Arquivos alterados (com resumo da mudança em uma linha cada):
  - `scripts/verificar.sh`: o mypy inclui `campos`;
  - `testes/test_adaptacao_aos_padroes.py`: a linha do gate, com `campos`;
  - `docs/ARQUITETURA.md`: a seção 7.12, a árvore, os testes, o gate e a exceção da API;
  - `docs/PLAN.md`, `CONTEXT_pet_sint.md` e `ESTADO_ATUAL_pet_sint.md`: a linha do brief;
  - `docs/docs/pendencias_para_o_computador.md`: os comandos para o responsável.
- Arquivos preservados literalmente na área afetada: tudo em `fabrica/`, `revisao_lotes/`, `dados/`, `instrucoes/` e `config/`; `saida/`, `peticoes_para_aprovar/` e `~/github/pet_sint_lotes`, só lidos.
- Testes rodados e resultado (com a saída colada). O gate foi rodado com os testes em quatro partes ao mesmo tempo:

```
ruff check: All checks passed!
ruff format --check: 282 files already formatted
mypy fabrica revisao_lotes campos: Success: no issues found in 66 source files
pytest, parte 1: 617 passed in 148.72s (0:02:28)
pytest, parte 2: 616 passed in 108.22s (0:01:48)
pytest, parte 3: 617 passed in 113.26s (0:01:53)
pytest, parte 4: 618 passed in 160.85s (0:02:40)
```

  São 2.468 testes. O `scripts/entregar.sh 060` roda o gate inteiro de novo antes dos commits.
- Comandos executados: as ferramentas do gate, as medições só de leitura, a prova em cópia com API falsa e `scripts/entregar.sh 060`. Nenhuma chamada à API nem ao modelo local.
- Lista de arquivos para `git add` e texto do commit:

```
CONTEXT_pet_sint.md
ESTADO_ATUAL_pet_sint.md
campos/__init__.py
campos/__main__.py
campos/api.py
campos/candidatos.py
campos/config.toml
campos/contas.py
campos/equivalencias.py
campos/formatos.py
campos/instrucoes/equivaler.md
campos/instrucoes/mapear.md
campos/mapa.py
campos/relatorio.py
docs/ARQUITETURA.md
docs/PLAN.md
docs/briefs/brief_060_campos_com_nome_e_resumo_para_busca_2026-12-27.md
docs/docs/doc_060_campos_com_nome_e_resumo_para_busca_2026-12-27.md
docs/docs/pendencias_para_o_computador.md
scripts/verificar.sh
testes/test_adaptacao_aos_padroes.py
testes/test_campos_candidatos.py
testes/test_campos_comandos.py
testes/test_campos_mapa.py

Brief 060: campos com nome no lugar dos dados do caso, e resumo para busca

O programa numera os números de cada petição, a IA diz quais são dado do
caso e dá nome a cada um, e o programa confere. O texto do banco não
muda: o mapa fica em saida/campos/, e quem consome recebe o texto com os
campos. Cada petição ganha um resumo para busca. Envio em lote, com
limite total de US$ 10.

Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>
```

- Pendências e decisões que ficaram abertas:
  1. **Do responsável: rodar a amostra e escolher o modelo.** Provável de US$ 0,63, máximo de US$ 3,80. Comandos em `docs/docs/pendencias_para_o_computador.md`.
  2. **Do responsável: decidir as unidades antes de `tudo`** (seção 3). Mudar a lista depois não refaz os mapas prontos.
  3. **Do responsável, só se escolher o Sonnet: o limite de US$ 10** não chega ao fim.
  4. **Anos soltos, números em célula de tabela e intervalos** não são alcançados pela regra do brief.
  5. **`AGENTS_pet_sint.md`** ainda cita uma só exceção para a API (§3) e o gate sem `campos` (§6). Não foi editado, porque não é alvo deste brief.
- Resumo, Doing, Backlog e Done do `docs/PLAN.md` atualizados: sim, só o Done.
