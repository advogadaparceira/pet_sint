# Relatório do brief 050, versão 2 — Lista de componentes e modelos formais

Data: 2026-12-31. Executor: Claude Opus 5.6.

## 1. O que mudou para o responsável

- **Há um comando novo,** `python -m exportacao lista`, que grava num arquivo só os elementos, os esqueletos, os tipos de peça e os 22 modelos formais, para o pandora_96.
- **Campo com norma não confirmada sai vazio.** Por isso a conferência das normas vem antes: `scripts/conferir_normas.py --lista`.
- **A conferência nunca abriu uma página de verdade.** O brief proíbe internet na construção; os testes usam páginas falsas. Quantos campos saem cheios só se sabe quando o responsável rodar.

## 2. Prova, com os dados reais, em cópia e sem internet

| | Quantidade |
|---|---|
| Elementos | 216: 213 do catálogo e 3 aprovados pelo responsável (C37, C38 e K30) |
| Esqueletos, tipos de peça e modelos | 11, 3 e 22 |
| Normas diferentes citadas | 669, das quais 34 o programa não sabe identificar |
| Campos vazios sem a conferência | 277 |
| Campos vazios se toda página com endereço conhecido confirmar | 47 |

**Os 47 que continuariam vazios:**

| Motivo | Campos |
|---|---|
| O texto do catálogo: artigo sem lei, lei sem número, "[conferir]", ou RE, ADI e ADC, que o programa não confere | 27 |
| Lei sem endereço oficial conhecido | 15 |
| Os dois | 5 |

- **As 10 súmulas e temas** da lista estão em vigor na exportação do claw_precedentes.
- **Os componentes formais da `b01`** (77 exemplos do banco): 75 receberam um só modelo. Os outros 2 são C04 sem variante, de uma inicial e de embargos; ficaram sem modelo, com o motivo.
- **Versão:** depois da 7.1, o conteúdo novo foi recusado; com `--nova-versao`, saiu a 7.2.
- **YAML:** o arquivo aberto como YAML e como JSON deu o mesmo conteúdo. O ambiente do projeto não tem leitor de YAML, e lá o teste confere só o JSON; esta conferência foi feita com o Ruby do Mac.

## 3. O que a prova corrigiu no caminho

**O leitor de citações da fábrica não serve para confirmar parte por parte.** Em "art. 899, §§ 1º, 9º e 10", da CLT, ele lia os §§ 9º e 10 como arts. 9º e 10, que existem e seriam confirmados no lugar errado. Também perdia artigos depois de uma alínea (K29) e a faixa "arts. 3º-A a 7º" (J15). A lista usa uma leitura própria, `exportacao/dispositivos.py`; o que ela não entende nunca é confirmado. `fabrica/` não mudou.

## 4. Decisões de construção

1. **A regra das normas vale também para `ordem_tipica` e para as variantes,** que saem na lista. O brief só cita cinco campos.
2. **Artigo sem lei** só recebe a que o `fundamento` do próprio elemento dá. A tabela da fábrica não é usada: ela daria o CDC ao "art. 2º" da Lei 9.099/1995, no C37.
3. **Antes de confirmar, a página tem de ser a da lei:** a espécie, o número e o ano, no cabeçalho.
4. **Os endereços** vêm da tabela de normas e de `normas_conferidas.csv`, da pasta dos lotes. Só esse arquivo é lido; as petições dos lotes, não. Sem a pasta, o programa avisa e segue.
5. **Vale o relatório mais recente que conferiu a lista.** O que só olhou a tabela ou os lotes não esvazia campo.
6. **`funcao` vazia vira o nome do elemento,** porque o pandora_96 exige esse campo.
7. **O esqueleto da resposta à acusação** diz "teses de absolvição sumária", sem o "art. 397" do catálogo, para não citar norma sem conferência.
8. **`relatorio.json` sai também com `--tabela` e com `--lotes`.**

## 5. Diferenças da lista de arquivos do brief

- `exportacao/dispositivos.py` e `testes/test_exportacao_dispositivos.py`: a leitura da seção 3.
- `testes/test_adaptacao_aos_padroes.py`: confere a linha do mypy no gate, que ganhou `exportacao`.
- `ESTADO_ATUAL_pet_sint.md` e `CONTEXT_pet_sint.md`: a linha do brief e o número de testes.

## RELATÓRIO FINAL

- Brief executado: 050, versão 2, "Lista de componentes e modelos formais".
- Arquivos criados: `exportacao/` (5 programas e 3 arquivos de dados), os três `testes/test_exportacao_*.py` e este relatório. Entra também o brief 050, que não estava no git.
- Arquivos alterados (com resumo da mudança em uma linha cada):
  - `scripts/conferir_normas.py`: `--lista`, `relatorio.json` e o texto oficial de cada norma;
  - `scripts/verificar.sh`: o mypy passa por `exportacao`;
  - `testes/test_conferir_normas.py` e `testes/test_adaptacao_aos_padroes.py`;
  - `docs/ARQUITETURA.md` (7.15 e as listas), `docs/PLAN.md`, `docs/docs/pendencias_para_o_computador.md`, `ESTADO_ATUAL_pet_sint.md` e `CONTEXT_pet_sint.md`.
- Arquivos preservados literalmente na área afetada: `fabrica/`, `dados/`, `instrucoes/`, `config/` e `pyproject.toml`; `saida/`, `~/github/pet_sint_lotes` e os outros repositórios, só lidos.
- Testes rodados e resultado (com a saída colada). O gate foi rodado com os testes em oito partes ao mesmo tempo:

```
ruff check: All checks passed!
ruff format --check: 313 files already formatted
mypy fabrica revisao_lotes campos conserto exportacao: Success: no issues found in 80 source files
pytest, parte 1: 400 passed in 1.68s
pytest, parte 2: 347 passed in 205.30s
pytest, parte 3: 349 passed in 48.95s
pytest, parte 4: 347 passed in 127.07s
pytest, parte 5: 353 passed in 215.45s
pytest, parte 6: 353 passed in 148.18s
pytest, parte 7: 351 passed in 159.40s
pytest, parte 8: 349 passed in 138.51s
```

  São 2.849 testes. O `scripts/entregar.sh 050` roda o gate inteiro de novo antes dos commits.
- Comandos executados: as ferramentas do gate, as medições só de leitura, a prova em cópia dos dados e `scripts/entregar.sh 050`. Nenhuma chamada à API, ao modelo local nem à internet, salvo o envio ao GitHub pela entrega.
- Lista de arquivos para `git add` e texto do commit:

```
CONTEXT_pet_sint.md
ESTADO_ATUAL_pet_sint.md
docs/ARQUITETURA.md
docs/PLAN.md
docs/briefs/brief_050_lista_de_componentes_e_modelos_formais_2026-12-31_v2.md
docs/docs/doc_050_lista_de_componentes_e_modelos_formais_2026-12-31.md
docs/docs/pendencias_para_o_computador.md
exportacao/__init__.py
exportacao/__main__.py
exportacao/dados/esqueleto_do_tipo.json
exportacao/dados/esqueletos.json
exportacao/dados/modelos_formais.json
exportacao/dispositivos.py
exportacao/lista.py
exportacao/modelos.py
scripts/conferir_normas.py
scripts/verificar.sh
testes/test_adaptacao_aos_padroes.py
testes/test_conferir_normas.py
testes/test_exportacao_dispositivos.py
testes/test_exportacao_lista.py
testes/test_exportacao_modelos.py

Brief 050: lista de componentes e modelos formais para o pandora_96

python -m exportacao lista grava num arquivo só os elementos, os
esqueletos, os tipos de peça e 22 modelos formais. O campo que cita
norma não confirmada na página oficial sai vazio, e o relatório diz
qual faltou. conferir_normas.py ganha --lista e grava relatorio.json.
Conteúdo novo só sai com versão nova.

Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>
```

- Pendências e decisões que ficaram abertas:
  1. **Do responsável: rodar a conferência das normas e depois gerar a lista.** Os dois comandos estão em `docs/docs/pendencias_para_o_computador.md`.
  2. **Do responsável, para preencher mais campos:** o endereço oficial de 15 normas: Leis 4.717/1965, 8.437/1992, 9.494/1997, 9.507/1997, 9.868/1999, 9.882/1999, 12.016/2009, 12.891/2013, 13.300/2016, 13.964/2019, 14.230/2021, 14.843/2024 e 15.484/2026, Lei Complementar 64/1990 e Resolução CNJ 65/2008. O programa não adivinha endereço.
  3. **Do responsável, na próxima versão do catálogo:** escrever a lei nos campos que citam artigo sem ela. A lista completa sai no `relatorio.md` do comando.
  4. **`AGENTS_pet_sint.md`** ainda cita o gate sem `campos`, `conserto` e `exportacao` (§6).
- Resumo, Doing, Backlog e Done do `docs/PLAN.md` atualizados: sim, só o Done.
