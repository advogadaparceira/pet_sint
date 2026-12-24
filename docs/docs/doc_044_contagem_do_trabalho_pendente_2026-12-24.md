# Relatório do brief 044 — Os números da página mostram o trabalho pendente

Data: 2026-12-24. Ramo `correcoes-antes-do-ensaio`, na cópia `~/github/pet_sint_043`, sobre o 043 entregue (`b65582c`).

## 1. O que mudou

- O número "a revisar" (no alto, em cada petição da lista, no filtro e no `LEIA-ME.md` da pasta de aprovação) conta só o que o responsável ainda precisa ler. Tudo sai de uma função só, `situacoes`, em `fabrica/pendencia.py`, que lê e não grava nada.
- O cartão sem decisão diz por que está fora da conta: "Formal: não precisa revisar", "Já validado na B01", "Repetido: modelo já aprovado na B01" ou "Repetido: basta revisar o da B11". Aprovar e Reprovar continuam em todos.
- Nenhum botão, filtro, quadro, cor ou posição mudou. A página já pedia a lista inteira de novo depois de cada decisão, da validação de sugestão e no fim da aplicação; por isso os números de todas as petições mudam sem recarregar.

## 2. Conferência com os dados reais (`b01`, 2026-12-24, 4h34)

A função rodou sobre uma cópia de `saida/` e de `peticoes_para_aprovar/` de `~/github/pet_sint`, em pasta temporária, sem página, sem comando da fábrica, sem API.

**Resultado: 76 a revisar, de 328 trechos, com 23 aprovados. É o número de referência do brief,** com o endereçamento da B03, que o agente não conseguiu atualizar. Não há diferença a explicar.

| Petição | A revisar | Trechos | Elementos a revisar |
|---|---|---|---|
| B01 | 1 | 23 | E01 |
| B02 | 3 | 17 | C11, C12, C13 |
| B03 | 4 | 17 | C01 (não atualizado pelo agente), C11, C12, C13 |
| B04 | 3 | 17 | C11, C12, C13 |
| B05 | 3 | 17 | C11, C12, C13 |
| B06 | 4 | 18 | C11, C38, C12, C13 |
| B07 | 7 | 21 | C11, C12 (5), C13 |
| B08 | 4 | 18 | C11, C12 (2), C13 |
| B09 | 9 | 23 | C11, C38, C12 (6), C13 |
| B10 | 4 | 18 | C11, C12 (2), C13 |
| B11 | 7 | 16 | H01, H02, H03, H12 (2), H08 (2) |
| B12 | 3 | 15 | H12 (2), H08 |
| B13 | 4 | 16 | H12 (2), H08 (2) |
| B14 | 3 | 15 | H12 (2), H08 |
| B15 | 3 | 15 | H12 (2), H08 |
| B16 | 4 | 16 | H12 (2), H08 (2) |
| B17 | 3 | 12 | K27 (2), K30 |
| B18 | 2 | 11 | K27 (2) |
| B19 | 3 | 12 | K27 (2), K30 |
| B20 | 2 | 11 | K27 (2) |
| **Total** | **76** | **328** | |

Os outros 252: 23 aprovados; 105 formais; 100 iguais a um aprovado ou feitos a partir dele (93 da B01 e 7 da B02); 9 repetidos com modelo aprovado na B01; 15 repetidos que esperam o da B11. Nenhum trecho tem código fora das listas nem está sem elemento.

## 3. O que o brief não dizia e como ficou

Nos cinco pontos, a escolha foi a que não tira da conta um trecho que ele deveria ler.

1. **Modelo de outra rodada:** o rótulo leva a rodada, "Já validado na B01 (b01)", como o quadro das outras petições já faz. Sem isso, a B01 da `b02` diria "Já validado na B01", como se fosse ela mesma.
2. **Petição reprovada inteira:** os trechos dela sem decisão mostram "Petição reprovada inteira". O brief dizia que ela não tem pendência, sem dar o rótulo.
3. **Trecho sem elemento igual a um aprovado:** continua a revisar, porque sem elemento não há "mesmo elemento".
4. **Mesmo trecho do banco aprovado numa petição e reprovado noutra:** não serve de modelo, como já é no banco desde o 041.
5. **Repetido, "o de menor id":** é o de menor id entre os que ainda não saíram da conta. Se o da B11 for igual a um aprovado numa inicial, quem fica a revisar é o da B12; senão, ninguém leria os dos embargos.

## RELATÓRIO FINAL

- Brief executado: 044, versão 3, "Os números da página mostram o trabalho pendente".
- Arquivos criados:
  - `fabrica/pendencia.py`: a regra do que está a revisar;
  - `dados/elementos/grupos_de_leitura.json`: os três grupos de elementos;
  - `testes/test_pendencia.py`: a regra, linha por linha;
  - `docs/briefs/brief_044_contagem_do_trabalho_pendente_2026-12-24.md` e este relatório.
- Arquivos alterados (com resumo da mudança em uma linha cada):
  - `fabrica/comum/formatos.py`: o formato `GruposDeLeitura`, que recusa código em dois grupos;
  - `fabrica/interface/servidor.py`: `a_revisar` por petição; `pendente` e `rotulo` por trecho;
  - `fabrica/interface/revisao.html`: o número do alto, o da lista, o filtro "A revisar" e o rótulo do cartão;
  - `fabrica/revisao_trechos.py`: o `LEIA-ME.md` mostra "a revisar: N"; saiu `_revisados`, que só servia a ele;
  - `testes/test_interface.py`: os números, o filtro, a atualização sem recarregar e a estrutura da página;
  - `testes/test_revisao_trechos.py`: o texto novo do `LEIA-ME.md`;
  - `docs/ARQUITETURA.md` (versão 20, 7.8, item 7), `LEIA-ME.md`, `ESTADO_ATUAL_pet_sint.md` (versão 11) e `CONTEXT_pet_sint.md`.
- Arquivos preservados literalmente na área afetada: `fabrica/elementos.py`, `fabrica/atualizacao.py`, `fabrica/sugestao_elemento.py`, `fabrica/variantes.py`, `fabrica/enderecamento.py`, os outros arquivos de `dados/`, `instrucoes/` e `config/`.
- Testes rodados e resultado (com a saída colada), na cópia só com os arquivos do git, sem `saida/`:

```
ruff check              All checks passed!
ruff format --check     205 files already formatted
mypy fabrica            Success: no issues found in 45 source files
pytest testes, em 6 grupos paralelos:
240 passed in 29.70s
428 passed in 42.11s
182 passed in 29.70s
265 passed in 42.63s
164 passed in 29.70s
540 passed in 34.69s
```

  Total: 1819 testes. O `scripts/entregar.sh 044` roda o gate inteiro outra vez antes do commit.

  **Ordem dos testes, fora do que o brief manda:** a função `situacoes` e as mudanças da página foram escritas antes dos testes de aceite. Para compensar, 14 defeitos foram postos de propósito no código, um por vez (12 na regra e 2 na página), e os testes acusaram os 14.

  **Página no navegador,** com dados e API falsos: aprovar o C11 da B01 baixou o alto de 15 para 13 e a B03 de 3 para 2; desfazer voltou a 15 e 3; o filtro mostrou só os 2 da B03; depois de aplicar, o C11 da B03, atualizado pelo agente, continuou na conta. Tudo sem recarregar.
- Comandos executados: as quatro ferramentas do gate; a leitura da cópia dos dados da `b01`; a página de teste em 127.0.0.1, com dados falsos, já encerrada; `scripts/entregar.sh 044`. Nenhum comando da fábrica, nenhuma chamada à API nem ao modelo local.
- Lista de arquivos para `git add` e texto do commit:

```
CONTEXT_pet_sint.md
ESTADO_ATUAL_pet_sint.md
LEIA-ME.md
dados/elementos/grupos_de_leitura.json
docs/ARQUITETURA.md
docs/briefs/brief_044_contagem_do_trabalho_pendente_2026-12-24.md
docs/docs/doc_044_contagem_do_trabalho_pendente_2026-12-24.md
fabrica/comum/formatos.py
fabrica/interface/revisao.html
fabrica/interface/servidor.py
fabrica/pendencia.py
fabrica/revisao_trechos.py
testes/test_interface.py
testes/test_pendencia.py
testes/test_revisao_trechos.py

Brief 044: os números da página mostram o trabalho pendente

"A revisar" passa a contar só o que o responsável ainda precisa ler: ficam fora
os trechos formais, os iguais a um já aprovado e os repetidos com modelo
aprovado no mesmo tipo de peça. O rótulo do cartão diz o motivo. O layout não
muda, e nada é gravado no formulário nem no banco.

Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>
```

- Pendências e decisões que ficaram abertas:
  1. **Do responsável, nesta ordem** (a do 043 continua): integrar o ramo no `main`; com a página fechada, rodar `uv run python -m fabrica base --trocar-enderecamento`, que tira da conta o endereçamento da B03; terminar a revisão da `b01`; rodar o ensaio novo.
  2. **Dois textos da página ficaram como estavam,** por não estarem na lista da parte c. A pergunta de desfazer diz que o trecho "volta a 'a revisar'", o que não vale para o formal. O quadro do trecho atualizado pelo agente diz "confira e decida de novo", também no formal e no repetido, que não contam.
  3. **O número do `LEIA-ME.md` da pasta** é o da última vez que `revisao --preparar` ou a aplicação rodou; o da página é sempre o de agora.
  4. **Textos iguais com decisões opostas:** se ele aprovar um texto numa petição e reprovar outro igual, criado à parte, noutra, os demais iguais contam como já validados, porque a tabela do brief só pede um aprovado. Não acontece na `b01`.
  5. O `ESTADO_ATUAL` dizia que as 23 decisões eram todas da B01; são 22 da B01 e 1 da B02. Corrigido.
- Resumo, Doing, Backlog e Done do `docs/PLAN.md` atualizados: não: desde o brief 030 o estado fica em `ESTADO_ATUAL_pet_sint.md`, atualizado.
