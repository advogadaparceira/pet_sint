# Brief 063: a leitura das páginas oficiais e o artigo revogado no elemento D03

**Tipo:** fix
**Trilha:** curta. `scripts/conferir_normas.py` e um dado de `exportacao/`, fora dos arquivos congelados: o ensaio não precisa ser refeito.
**Depende de:** 051, entregue em `d317bea`
**Ramo e pasta:** `correcoes-antes-do-ensaio`, em `~/github/pet_sint_043`
**Entrega:** `scripts/entregar.sh 063`

## Problema

O responsável rodou `conferir_normas.py --lista` em 31/12/2026. De 694 normas, 29 não foram confirmadas, e 29 campos da lista saíram vazios. As páginas abriram, e a conferência foi refeita sobre as mesmas páginas guardadas, em cópia:

| Causa | Normas | O que acontece |
|---|---|---|
| "Art. 40 - O Juiz", "§ 1º - A petição" | 14 | O programa lê a primeira palavra, de uma letra só, como parte do número: artigo 40-O, parágrafo 1-A |
| Constituição | 14 | O índice, no alto da página, tem um link "Ato das Disposições Constitucionais Transitórias". O programa acha que o ADCT começa ali e fica sem artigo nenhum |
| Código Civil, art. 194 | 1 | **O programa está certo:** o artigo foi revogado pela Lei 11.280/2006. O elemento D03 cita "arts. 189 a 211" |

Há um quarto defeito, escondido pelo segundo: na Constituição, "IX todos os julgamentos" vem sem o traço depois do número, e o art. 93, IX, não seria achado.

O segundo defeito tem um efeito mais grave que o campo vazio: na leitura do ADCT, o programa recebe a página inteira. Um artigo que só existe na Constituição seria confirmado como se fosse do ADCT.

## 1. A correção, em `scripts/conferir_normas.py`

1. **Letra do artigo e do parágrafo.** A letra só faz parte do número se vier colada no traço. Em `_ARTIGO` e em `_PARAGRAFO`, sai o `\s*` entre o traço e a letra: `(?:\s*[-–]([A-Z]{1,2})(?![a-zA-Z]))?` e `(?:\s*[-–]([A-Z])(?![a-zA-Z]))?`. "Art. 879-A" e "§ 1º-A" continuam como hoje.
2. **ADCT.** O título é procurado só depois do primeiro artigo da página. Se não for achado, a leitura do ADCT não tem texto nenhum, e a da Constituição tem a página inteira.
3. **Inciso sem traço.** No começo da linha, numeral romano seguido de espaço e de letra minúscula é inciso. No meio da linha, o traço continua obrigatório.

## 2. O elemento D03, em `exportacao/dados/textos_da_lista.json`

| Elemento | Campo | Sai | Entra |
|---|---|---|---|
| D03 | fundamento | `arts. 189 a 211` | `arts. 189 a 193 e 195 a 211` |

Como as outras 36 trocas, vale só na lista exportada. O catálogo não muda.

## 3. Arquivos-alvo

- `scripts/conferir_normas.py`, `exportacao/dados/textos_da_lista.json`
- `testes/test_conferir_normas.py` e `testes/test_exportacao_lista.py`, que conta 36 trocas e passa a contar 37
- `docs/PLAN.md`, `docs/docs/pendencias_para_o_computador.md` e o relatório `docs/docs/doc_063_leitura_das_paginas_oficiais_<data>.md`

Em `docs/docs/pendencias_para_o_computador.md`, a conferência e a lista são rodadas de novo. A lista de hoje é a versão 7.1, com 29 campos vazios. A nova pede `python -m exportacao lista --nova-versao` e sai como 7.2.

## 4. Aceite

Testes escritos antes do código, com páginas falsas:

1. "Art. 40 - O Juiz" é o artigo 40. "§ 1º - A petição" é o parágrafo 1º. "Art. 879-A" e "§ 1º-A" continuam artigo e parágrafo próprios.
2. Página com o link do ADCT no índice: a Constituição é dividida em artigos. O mesmo número de artigo, na Constituição e no ADCT, dá o texto de cada um.
3. Artigo que só existe na Constituição não é confirmado na leitura do ADCT. Página sem o título do ADCT não confirma nenhum artigo dele.
4. "IX todos os julgamentos", no começo da linha, é inciso. "(...) no inciso IX todos", no meio, não é.
5. Os testes que já existem passam sem mudança, salvo a conta das trocas, que passa de 36 para 37.

**Prova com os dados reais, em cópia e sem internet,** com as páginas de `~/github/pet_sint/saida/normas_oficiais/2026-12-31/paginas`. O programa usa a cópia do dia: na pasta de teste, dar a elas a data em que a prova rodar. Resultado esperado, já medido:

- sem a troca do D03: 693 confirmadas e uma revogada, o art. 194 do Código Civil;
- com a troca: 693 confirmadas, e nenhuma de outro tipo;
- as 665 confirmadas de antes continuam confirmadas, com o mesmo texto oficial;
- a lista sai sem campo vazio.

Se der outro número, relatar, sem ajustar.

## 5. Limites

- Nenhuma chamada à API, ao modelo local nem à internet na construção.
- `~/github/pet_sint/saida` e `~/github/pet_sint_lotes` são só leitura.
- Nenhum arquivo congelado muda: `fabrica/`, `dados/`, `instrucoes/`, `config/` e `pyproject.toml`.
- O que o brief não cobre vira pendência no relatório.
