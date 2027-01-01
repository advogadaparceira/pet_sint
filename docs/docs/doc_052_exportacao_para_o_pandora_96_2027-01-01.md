# Relatório do brief 052 — Exportação das petições para o pandora_96 (versão 4)

Data: 2027-01-01. Executor: Claude Opus 5.6.

## 1. O que mudou para o responsável

- **Três comandos novos,** sem API e sem modelo local. Só o primeiro abre a internet:
  1. `uv run python scripts/conferir_normas.py --peticoes --precedentes <arquivo.jsonl>` confere as normas de todas as petições;
  2. `uv run python -m exportacao exportar --de todas --lote-de-teste --so-conferir` diz o que sairia;
  3. `uv run python -m exportacao exportar --de todas --lote-de-teste` exporta.
- **Petição que não sai diz por quê,** com o comando que resolve, quando há um.
- **Nada foi rodado de verdade.** As provas abaixo são numa cópia dos dados.

O passo a passo está em `docs/docs/pendencias_para_o_computador.md`.

## 2. Provas, em cópia dos dados reais, sem internet

**Com mapas e relatório de normas falsos (aceite 10):**

| | |
|---|---|
| Petições | 1.506 |
| Saem | 1.461 |
| Não saem | 45: 43 com erro que o conserto não resolveu, 2 da lista das que ficam fora |
| Aceitas pelo conferidor do pandora_96 (aceite 11) | 1.461 de 1.461 |
| Recusas pelas regras de link e de citação sem fonte do pandora_96 | 0 |
| Componentes em que o texto volta letra por letra (aceite 4) | 25.427 de 25.427 |
| Duas exportações seguidas (aceite 8) | iguais; só o manifesto muda, pela data |
| Tempo | 14 segundos |

**Com os mapas reais que existiam às 13h25 de 01/01/2027:** saem 1.424. As outras 38 estavam sem mapa, porque a resposta da IA não passou na conferência dos campos. O `campos tudo` ainda rodava em `~/github/pet_sint` nessa hora, e o número pode ter melhorado.

**A conferência das normas, só com as 45 páginas baixadas em 31/12/2026:**

| Resultado | Normas |
|---|---|
| Não existe | 0 |
| Revogada ou cancelada | 3, da Lei de Execução Penal (art. 122, I; art. 124; art. 124, § 3º), em L16_007 e L16_008 |
| Confirmada | 2.876 |
| Não provada | 1.885, das quais 1.716 por falta da página, que a prova não baixou |

São 4.418 dispositivos de leis; o brief mediu 4.419. Não achei a origem da diferença de um.

**O texto oficial, procurado na página pelo leitor do próprio pandora_96:** 2.622 de 2.623 estão lá. A exceção é o art. 1.079 do Código Civil, por um espaço dentro do "º". Não impede a entrada.

## 3. O que convém saber

1. **Quatro normas que existem apareciam como "não existe".** São erros de digitação das páginas do Planalto: "Vl" e "Il" com a letra "l" no Código de Processo Penal, "Art. . 189" na CLT. Onze petições seriam barradas sem motivo. A leitura agora aceita essas formas, e três textos vizinhos, que vinham misturados com o artigo seguinte ou incompletos, também se acertaram.
2. **As páginas que faltam podem trazer outros casos assim.** Se a lista "Não existe" do passo 1 vier com alguma norma, confira na página antes de concluir que a petição está errada.
3. **Súmula que o claw_precedentes não tem** sai como "não existe" quando ele cobre aquele tribunal. É a regra que já valia para a lista de componentes. Hoje não há nenhuma nesse caso.
4. **103 citações não identificadas** saem marcadas. Umas são súmula ou orientação sem o tribunal; outras, título que só parece lei ("Lei Exige"). O manifesto lista todas.
5. **Emenda, portaria e instrução normativa** podem sair "não provada" mesmo com a página aberta: a conferência não reconhece o cabeçalho delas. Não impede a saída.
6. **Os temas do STJ e do STF** só aparecem no campo "quando não usar" das fichas, nunca no texto. Por isso nenhum item de `normas` é `tema`.

## 4. Decisões de construção

1. **O Ato das Disposições Constitucionais Transitórias e os enunciados do CRPS** saem como `outra`, com o nome por extenso: nenhum tipo da lista do brief os distingue.
2. **Súmula do CARF e enunciado do CRPS** passam a ser identificados, para o link oficial deles chegar em `link_oficial`. Continuam não provados. Isso vale só em `--peticoes`.
3. **"2<sup>o</sup>" da página** é lido como "2º", como o pandora_96 faz. Muda o texto de 23 normas, só no ordinal.
4. **Petição da lista das que ficam fora** recebe só esse motivo; nas outras, os motivos se somam.
5. **Se nenhuma petição sai,** nenhuma pasta é criada: fica só o relatório da conferência, e o comando termina com 1.
6. **`conferir_na_fonte: true`** marca, no lote de teste, a petição que está em `revisao_api/conferir_na_fonte.csv`: 69 das 1.461.
7. **Fora da lista de arquivos do brief,** por necessidade: `exportacao/lista.py` e `exportacao/dispositivos.py` passam a dizer onde cada norma está na linha. Sem isso não há `citacao_literal`. O resultado da lista de componentes não muda.

## RELATÓRIO FINAL

- Brief executado: 052, versão 4, "Exportação para o pandora_96".
- Arquivos criados:
  - `exportacao/normas.py` e `exportacao/exportar.py`;
  - `exportacao/dados/`: `codigos_dos_trechos.json` (152), `classificacao_a_mao.json` (41), `ramo_por_area.json` (22), `fora_da_exportacao.json` (2) e `sites_do_pandora_96.json`;
  - `testes/test_exportacao_normas.py`, `testes/test_exportacao_exportar.py` e `testes/apoio_exportacao.py`;
  - `docs/contrato_exportacao_pandora_96_v2.md` e este relatório. Entra também o brief, versão 4, que não estava no git.
- Arquivos alterados (com resumo da mudança em uma linha cada):
  - `exportacao/__main__.py`: o comando `exportar`;
  - `exportacao/componentes.py`: a tabela dos trechos sem código;
  - `exportacao/classificacao.py`: a tabela dos 41 parágrafos, com `origem`;
  - `exportacao/lista.py` e `exportacao/dispositivos.py`: a posição de cada norma, e o último relatório por escopo;
  - `scripts/conferir_normas.py`: `--peticoes`, o "(...)", as formas tortas das páginas e o ordinal no alto;
  - `testes/test_conferir_normas.py`, `testes/test_exportacao_componentes.py`, `testes/test_exportacao_classificacao.py` e `testes/test_exportacao_dispositivos.py`: os casos novos; o último, ajustado à posição;
  - `docs/ARQUITETURA.md` (7.17), `docs/PLAN.md` e `docs/docs/pendencias_para_o_computador.md`;
  - fora da lista do brief: `ESTADO_ATUAL_pet_sint.md` e `CONTEXT_pet_sint.md`.
- Arquivos preservados literalmente na área afetada: `exportacao/paragrafos.py`, `exportacao/modelos.py`, `exportacao/config.toml`, `exportacao/instrucoes/`; `fabrica/`, `dados/`, `instrucoes/`, `config/` e `pyproject.toml`; `~/github/pet_sint/saida`, `~/github/pet_sint_lotes` e `~/github/pandora_96`, só lidos.
- Testes rodados e resultado (com a saída colada). Os do aceite foram escritos antes do código e vistos falhar. O gate foi rodado com os testes em oito partes ao mesmo tempo:

```
ruff check: All checks passed!
ruff format --check: 333 files already formatted
mypy fabrica revisao_lotes campos conserto exportacao: Success: no issues found in 85 source files
pytest, parte 1: 400 passed in 3.70s
pytest, parte 2: 379 passed in 24.61s
pytest, parte 3: 377 passed in 81.50s
pytest, parte 4: 378 passed in 70.77s
pytest, parte 5: 377 passed in 104.86s
pytest, parte 6: 377 passed in 31.36s
pytest, parte 7: 380 passed in 39.16s
pytest, parte 8: 376 passed in 108.20s
```

  São 3.044 testes. O `scripts/entregar.sh 052` roda o gate inteiro de novo antes dos commits.
- Comandos executados: as ferramentas do gate, as provas em cópia dos dados, as funções de conferência do pandora_96 em modo de leitura e `scripts/entregar.sh 052`. Nenhuma chamada à API, ao modelo local ou às páginas oficiais. O envio ao GitHub é feito pela entrega.
- Lista de arquivos para `git add` e texto do commit:

```
CONTEXT_pet_sint.md
ESTADO_ATUAL_pet_sint.md
docs/ARQUITETURA.md
docs/PLAN.md
docs/briefs/brief_052_exportacao_para_o_pandora_96_2027-01-01_v4.md
docs/contrato_exportacao_pandora_96_v2.md
docs/docs/doc_052_exportacao_para_o_pandora_96_2027-01-01.md
docs/docs/pendencias_para_o_computador.md
exportacao/__main__.py
exportacao/classificacao.py
exportacao/componentes.py
exportacao/dados/classificacao_a_mao.json
exportacao/dados/codigos_dos_trechos.json
exportacao/dados/fora_da_exportacao.json
exportacao/dados/ramo_por_area.json
exportacao/dados/sites_do_pandora_96.json
exportacao/dispositivos.py
exportacao/exportar.py
exportacao/lista.py
exportacao/normas.py
scripts/conferir_normas.py
testes/apoio_exportacao.py
testes/test_conferir_normas.py
testes/test_exportacao_classificacao.py
testes/test_exportacao_componentes.py
testes/test_exportacao_dispositivos.py
testes/test_exportacao_exportar.py
testes/test_exportacao_normas.py

Brief 052: exportação das petições para o pandora_96

python -m exportacao exportar grava cada petição da base e dos lotes no
formato do pandora_96, com a página oficial de cada norma, e diz por que
cada uma das outras não sai. conferir_normas.py --peticoes confere as
normas da versão atual do banco, e aceita erros de digitação das páginas
oficiais. Sem leitura humana, só em lote de teste.

Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>
```

- Pendências e decisões que ficaram abertas:
  1. **Do responsável:** rodar os três comandos da seção 1, depois que o `campos tudo` terminar.
  2. **Petição que continuar sem mapa** depois disso não sai. A mesma resposta ruim pode se repetir, e aí é preciso decidir como resolver.
  3. **As 43 com erro não resolvido** continuam fora até serem consertadas; a exportação as acha sozinha quando forem.
- Resumo, Doing, Backlog e Done do `docs/PLAN.md` atualizados: sim, só o Done.
