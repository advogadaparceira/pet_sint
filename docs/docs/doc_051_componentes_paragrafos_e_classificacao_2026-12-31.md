# Relatório do brief 051, versão 2 — Componentes, parágrafos e classificação

Data: 2026-12-31. Executor: Claude Opus 5.6.

## 1. O que mudou para o responsável

- **Há um comando novo,** `python -m exportacao classificar`. Ele corta cada petição em componentes e parágrafos e pergunta ao modelo local a área e o assunto de cada parágrafo, para o pandora_96.
- **A lista de componentes não depende mais de dado que faltava.** Entraram 16 endereços oficiais e 36 correções de texto, que valem só na lista; o catálogo não mudou. Se as páginas oficiais confirmarem tudo, nenhum campo sai vazio.
- **O modelo de verdade nunca foi chamado, e nenhuma página foi aberta.** O brief proíbe os dois na construção. O tempo e a qualidade das respostas só se sabem com a amostra.

## 2. Prova, em cópia dos dados reais, com modelo e porteiro falsos

| | Petições | Componentes | Parágrafos | Textos diferentes | Perguntas |
|---|---|---|---|---|---|
| Base | 20 | 370 | 494 | 344 | 688 |
| Lotes | 1.486 | 25.857 | 26.059 | 14.837 | 29.674 |
| As duas, sem repetir texto | 1.506 | 26.227 | 26.553 | 15.171 | 30.342 |

Há 152 trechos sem código, todos nos lotes, e nenhuma rodada publicada.

- **Diferença do brief:** nos lotes deram 2 parágrafos e 2 textos a mais (o brief diz 26.057 e 14.835). A base e os componentes deram igual. Não achei a causa, e não ajustei a regra. O programa do pandora_96, rodado sobre os mesmos 26.227 componentes, corta igual em todos.
- **O conferidor do pandora_96 aceitou as 1.506 petições,** com as posições, os códigos e as etiquetas, usando respostas inventadas.
- **O comando:** amostra de 40, duas vezes, saiu igual, com 40 tipos de peça e 13 áreas; a base inteira gravou 344 respostas; repetido, não perguntou nada. Os arquivos que já existiam ficaram idênticos.
- **As 36 trocas** foram feitas. As 694 normas citadas são todas identificadas pelo programa. Com todas confirmadas: 0 campos vazios e 0 citações incompletas.
- **Os endereços:** 16 leis não tinham nenhum; agora nenhuma fica sem. As 11 súmulas e temas estão em vigor na exportação do claw_precedentes.

## 3. O que convém saber

1. **A página da Resolução CNJ 65/2008** foi achada em busca e pode não abrir para o programa, como o brief avisa. Se não confirmar, só o fundamento do C02 fica vazio.
2. **O resumo do corte, no brief, difere do programa do pandora_96 num ponto.** O programa só junta ao seguinte o pedaço curto da abertura; um artigo com menos de 50 caracteres fica sozinho. Segui o programa, que o próprio brief manda valer. Nos dados reais não há esse caso.
3. **Os testes foram escritos depois do código,** e não antes, como o brief pede. Os exemplos de corte não dependem do meu código: saíram do programa do pandora_96.

## 4. Decisões de construção

1. **O pedido segue o pandora_96:** sem formato obrigatório de resposta, e com as áreas em ordem alfabética, separadas por vírgula.
2. **`--refazer-falhas` usa sementes novas,** a partir da última usada. A mesma semente daria a mesma resposta.
3. **O Ollama que não responde não é resposta ruim.** O pedido é repetido até três vezes; depois o comando para, sem marcar o parágrafo como `falhou`.
4. **Sem a fila do porteiro, o comando não chama a saída do cliente dele,** que mandaria um pedido ao Ollama. O cliente em si, copiado sem edição, consulta quais modelos estão na memória.
5. **As funções de envio** são as de `fabrica/comum/modelo_local.py`, sem mudança.
6. **Nome e função** só vão no componente da marca; os dos outros virão da lista, pelo código. Trecho sem código entra no grupo "próprio".
7. **Troca de texto que não acha o texto** aparece como aviso na tela e com o motivo no `relatorio.md`.
8. **Os exemplos de corte** foram gerados com `~/github/pandora_96/.venv/bin/python`, depois de conferir o SHA-256 do programa e com a configuração `packs/sample/config/segmentation.yaml`.

## RELATÓRIO FINAL

- Brief executado: 051, versão 2, "Componentes, parágrafos e classificação".
- Arquivos criados: `exportacao/componentes.py`, `exportacao/paragrafos.py`, `exportacao/classificacao.py`, `exportacao/config.toml`, os dois pedidos em `exportacao/instrucoes/`, quatro arquivos em `exportacao/dados/`, três testes e este relatório. Entra também o brief 051, que não estava no git.
- Arquivos alterados (com resumo da mudança em uma linha cada):
  - `exportacao/__main__.py`: o comando `classificar`;
  - `exportacao/lista.py`: as trocas de texto e o aviso;
  - `scripts/conferir_normas.py`: os 16 endereços, por último, em `--lista`;
  - `testes/test_exportacao_lista.py` e `testes/test_conferir_normas.py`;
  - `docs/ARQUITETURA.md` (7.15, 7.16 e as listas), `docs/PLAN.md`, `docs/docs/pendencias_para_o_computador.md`, `ESTADO_ATUAL_pet_sint.md` e `CONTEXT_pet_sint.md` (os dois últimos, fora da lista do brief: a linha do brief e o número de testes).
- Arquivos preservados literalmente na área afetada: `fabrica/`, `dados/`, `instrucoes/`, `config/` e `pyproject.toml`; `saida/`, `peticoes_para_aprovar/`, `~/github/pet_sint_lotes` e `~/github/pandora_96`, só lidos.
- Testes rodados e resultado (com a saída colada). O gate foi rodado com os testes em oito partes ao mesmo tempo:

```
ruff check: All checks passed!
ruff format --check: 321 files already formatted
mypy fabrica revisao_lotes campos conserto exportacao: Success: no issues found in 83 source files
pytest, parte 1: 400 passed in 0.68s
pytest, parte 2: 362 passed in 31.80s
pytest, parte 3: 362 passed in 41.62s
pytest, parte 4: 362 passed in 75.80s
pytest, parte 5: 362 passed in 171.13s
pytest, parte 6: 361 passed in 123.72s
pytest, parte 7: 363 passed in 81.01s
pytest, parte 8: 361 passed in 73.16s
```

  São 2.933 testes. O `scripts/entregar.sh 051` roda o gate inteiro de novo antes dos commits.
- Comandos executados: as ferramentas do gate, as medições só de leitura, a prova em cópia dos dados, o programa de corte e o conferidor do pandora_96 (só leitura) e `scripts/entregar.sh 051`. Nenhuma chamada à API, ao Ollama, ao porteiro nem à internet, salvo o envio ao GitHub pela entrega.
- Lista de arquivos para `git add` e texto do commit:

```
CONTEXT_pet_sint.md
ESTADO_ATUAL_pet_sint.md
docs/ARQUITETURA.md
docs/PLAN.md
docs/briefs/brief_051_componentes_paragrafos_e_classificacao_2026-12-31_v2.md
docs/docs/doc_051_componentes_paragrafos_e_classificacao_2026-12-31.md
docs/docs/pendencias_para_o_computador.md
exportacao/__main__.py
exportacao/classificacao.py
exportacao/componentes.py
exportacao/config.toml
exportacao/dados/areas_do_pandora_96.json
exportacao/dados/enderecos_oficiais.json
exportacao/dados/exemplos_de_corte_v1.json
exportacao/dados/textos_da_lista.json
exportacao/instrucoes/m03_class_v002.txt
exportacao/instrucoes/m03_element_v002.txt
exportacao/lista.py
exportacao/paragrafos.py
scripts/conferir_normas.py
testes/test_conferir_normas.py
testes/test_exportacao_classificacao.py
testes/test_exportacao_componentes.py
testes/test_exportacao_lista.py
testes/test_exportacao_paragrafos.py

Brief 051: componentes, parágrafos e classificação para o pandora_96

python -m exportacao classificar corta cada petição em componentes e
parágrafos, com a regra do pandora_96, e pergunta ao modelo local a
área e o assunto de cada texto diferente, só com a vez do porteiro.
A lista de componentes ganha 36 textos corrigidos e a conferência das
normas, 16 endereços oficiais.

Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>
```

- Pendências e decisões que ficaram abertas:
  1. **Do responsável, nesta ordem:** conferir as normas, gerar a lista, classificar a amostra, classificar a base e, depois de `conserto tudo`, os lotes. Os comandos estão em `docs/docs/pendencias_para_o_computador.md`.
  2. **A diferença de 2 parágrafos** nos lotes, sem causa identificada (seção 2).
  3. **Os 152 trechos sem elemento** dos lotes continuam sem código, fora deste brief.
  4. **`AGENTS_pet_sint.md`** ainda cita o gate sem `campos`, `conserto` e `exportacao` (§6).
- Resumo, Doing, Backlog e Done do `docs/PLAN.md` atualizados: sim, só o Done.
