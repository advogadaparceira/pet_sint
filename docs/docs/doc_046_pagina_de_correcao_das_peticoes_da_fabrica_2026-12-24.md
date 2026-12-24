# Relatório do brief 046 — A página de correção abre as petições da fábrica

Data: 2026-12-24. Ramo `correcoes-antes-do-ensaio`, na cópia `~/github/pet_sint_043`, sobre o brief entregue em `5c87c42`.

## 1. O que mudou

- **Página (partes a e b).** `revisar` abre no navegador também o ensaio (`eNN`) e a rodada (`rNN`). Cada bloco da petição é um trecho; no fim vêm os cartões gerais; cada cópia das amostras é um item da lista. Ao aplicar, o motivo vira correção, a versão correta vira modelo, e a petição sem nada a revisar é respondida, no mesmo arquivo que as perguntas do Terminal gravam. O texto da petição da fábrica não muda. As perguntas antigas ficam em `revisar --terminal`.
- **A fábrica escreve com o que o responsável validou (parte c).** As correções e os modelos aprovados são congelados na abertura do ensaio ou da rodada, vão no pedido de redação, e as regras do programa reprovam na conferência, com o id da correção.
- **Defeitos do `e02` (parte d).** Endereçamento escrito pelo programa; conta das mensalidades conferida na ficha; instrução da omissão parcial com exemplo que passa na regra; local e data uma vez só; nome da ação fora da busca de nomes.
- **Filtro e botão (parte e).** Pedido do responsável feito com o brief já em execução e acrescentado ao texto dele: a página abre em "A revisar"; o trecho que não precisa de revisão mostra só o Reprovar; a mensagem do filtro vazio é "Nada a revisar nesta petição."

## 2. Conferência com os dados reais (2026-12-24)

A preparação da página rodou sobre uma cópia de `saida/` e de `peticoes_para_aprovar/` de `~/github/pet_sint`, em pasta temporária já apagada, sem página, sem comando da fábrica, sem API.

| Petição | Versão | Trechos e cartões | A revisar |
|---|---|---|---|
| `e01_embargos_declaracao_001` | 3 | 11 | 6 |
| `e01_manifestacao_ar_negativo_001` | 3 | 8 | 5 |
| `e01_peticao_inicial_jec_001` | 3 | 11 | 5 |
| `e02_manifestacao_ar_negativo_001` | 1 | 7 | 4 |
| `e02_peticao_inicial_jec_001` | 2 | 11 | 5 |

`revisar` sem argumento abriria no `e02`. A petição de embargos do `e02` não aparece, porque ainda não tem veredito final. Os trechos de provas, audiência e valor da causa das iniciais já saem da conta pelo modelo aprovado na B01.

## 3. O que o brief não dizia e como ficou

1. **Aprovar não entra no banco (b3), mas a página dizia "vira modelo".** Nas petições da fábrica, a nota do cartão passa a "Aprovado: conta para a resposta desta petição.", e o rodapé e o resultado também não falam em modelo. Nas petições-modelo, nada mudou.
2. **Cartões gerais e amostras** não têm o campo da versão correta, que ali não serviria para nada. Nas amostras, Reprovar salva direto.
3. **Pedidos de classificação** das correções da fábrica levam a rodada `revisao_<rodada>`. Com o nome da rodada, um segundo pedido por resposta fora do formato reprovaria o ensaio, e o custo entraria no custo por peça.
4. **Texto antes do primeiro bloco** da petição aparece como o trecho "Antes dos blocos", sem elemento. Bloco repetido ou fora da estrutura também fica sem elemento.
5. **Motivo de cartão geral mudado antes da resposta** vale: a resposta leva o que está escrito no formulário. Em bloco, motivo ou versão mudados depois de aplicados só geram aviso, como nas petições-modelo.
6. **Versão correta trocada:** decisão desfeita e reprovada de novo com outra versão põe a nova no banco e tira a anterior.
7. **"É o erro do gabarito?"** sai da conta quando "O erro existe?" é reprovado.
8. **O que já foi aplicado** fica em `saida/correcoes/decisoes_da_fabrica.jsonl`, só acrescentado. A trava da página é o arquivo `peticoes_para_aprovar/.pagina_aberta`.

## 4. Divergências com o plano v15

Para o Project acrescentar ao arquivo de divergências:

- a redação da fábrica passa a receber as correções e os modelos aprovados pelo responsável;
- o endereçamento das petições da fábrica passa a ser escrito pelo programa, e não pelo redator.

## 5. Para o responsável, depois da entrega

1. Trazer o código a `~/github/pet_sint`, com a página fechada. O `e02` para de avançar com o código novo: é esperado, e as petições dele continuam na página.
2. `uv run python -m fabrica revisar --rodada e02`: ler e corrigir na página, e aplicar.
3. Decidido o 045, abrir o ensaio novo.

## RELATÓRIO FINAL

- Brief executado: 046, "A página de correção abre as petições da fábrica", com a parte e.
- Arquivos criados:
  - `fabrica/revisao_fabrica.py`: as petições da fábrica na página, a aplicação, a resposta do cartão e as validações da rodada;
  - `testes/test_revisao_fabrica.py`: 24 testes das partes a e b;
  - este relatório.
- Arquivos alterados (com resumo da mudança em uma linha cada):
  - `fabrica/interface/servidor.py`: as rotas aceitam `eNN` e `rNN`; prepara os formulários ao abrir; segura a trava da página;
  - `fabrica/interface/revisao.html`: textos e cartões das petições da fábrica; parte e;
  - `fabrica/revisao.py`: partes do cartão separadas em funções, para o Terminal e a página usarem as mesmas;
  - `fabrica/revisao_trechos.py`: trava da página, motivo obrigatório nos cartões gerais, título próprio dos trechos da fábrica;
  - `fabrica/atualizacao.py`, `fabrica/pendencia.py`, `fabrica/elementos.py`: aceitam as petições da fábrica;
  - `fabrica/enderecamento.py`: a fórmula por rito;
  - `fabrica/redacao.py`: validações no pedido e endereçamento escrito pelo programa;
  - `fabrica/fichas.py`: conta das mensalidades e validações gravadas ao abrir;
  - `fabrica/conferencia/regras.py`: regras do revisor, local e data, endereçamento igual à fórmula;
  - `fabrica/conferencia/dados_reais.py`: nome da ação;
  - `fabrica/__main__.py`: `revisar`, `--terminal` e a frase da página aberta;
  - `fabrica/comum/formatos.py`: `Repeticao`, `ValidacoesTipo`, `ValidacoesRodada`, e a petição da fábrica como origem de correção, decisão e exemplo;
  - `instrucoes/redacao.md`, `instrucoes/ficha.md`, `dados/conferencia/lista_conferencia.json`: as frases das partes c e d;
  - `testes/test_ancora.py`, `test_dados_reais.py`, `test_erros_programa.py`, `test_fichas.py`, `test_interface.py`, `test_redacao.py`, `test_regras.py`: testes novos;
  - `testes/test_integracao.py`, `test_revisao.py`, `test_correcoes_antes_do_ensaio.py`: `revisar` sem argumento virou `revisar --terminal`; na integração, a redação falsa escreve o endereçamento, e a semelhança entre duas petições iguais passou de "1,0" para "mais de 0,9", porque o endereçamento muda com o rito;
  - `docs/briefs/brief_046_pagina_de_correcao_abre_as_peticoes_da_fabrica_2026-12-24.md`: a parte e e os testes 22 a 24;
  - `docs/ARQUITETURA.md` (versão 21), `docs/roteiros/roteiro_ensaio_2026-11-21.md`, `LEIA-ME.md`, `ESTADO_ATUAL_pet_sint.md` (versão 12) e `CONTEXT_pet_sint.md`.
- Arquivos preservados literalmente na área afetada: `fabrica/estado.py`, `fabrica/comum/modelo_local.py`, `fabrica/relatorios.py`, `fabrica/erros_plantados.py`, `fabrica/comum/arquivos.py`, `config/`, o resto de `dados/` e de `instrucoes/`.
- Testes rodados e resultado (com a saída colada), na cópia só com os arquivos do git, sem `saida/`:

```
ruff check              All checks passed!
ruff format --check     209 files already formatted
mypy fabrica            Success: no issues found in 46 source files
pytest testes, em 7 grupos paralelos:
80 passed in 27.50s
392 passed in 69.21s (0:01:09)
303 passed in 32.54s
205 passed in 34.94s
214 passed in 30.96s
408 passed in 23.20s
275 passed in 37.86s
```

  Total: 1877 testes. O `scripts/entregar.sh 046` roda o gate inteiro outra vez antes dos commits.

  **Ordem dos testes.** Os de aceite foram escritos antes do código e vistos falhando. Quatro mudanças vieram depois do código: em dois testes da página, a preparação estava errada (um veredito que o formato não aceita e uma rodada inválida testada com o servidor já trocado por falso); e foram acrescentadas a conferência do Reprovar direto nas amostras e a do erro plantado "juízo trocado" sobre o endereçamento escrito pelo programa, nos três tipos.

  **Testes do 044.** Nenhum precisou de ajuste por causa da parte e.

  **O que não foi testado:** a página não foi aberta num navegador. Os cartões foram montados por programa, com o JavaScript da própria página, e os textos e campos conferidos.
- Comandos executados: as quatro ferramentas do gate; a leitura da cópia dos dados reais (seção 2); `scripts/entregar.sh --documentos` (o brief) e `scripts/entregar.sh 046`. Nenhum comando da fábrica, nenhuma chamada à API nem ao modelo local.
- Lista de arquivos para `git add` e texto do commit:

```
CONTEXT_pet_sint.md
ESTADO_ATUAL_pet_sint.md
LEIA-ME.md
dados/conferencia/lista_conferencia.json
docs/ARQUITETURA.md
docs/briefs/brief_046_pagina_de_correcao_abre_as_peticoes_da_fabrica_2026-12-24.md
docs/docs/doc_046_pagina_de_correcao_das_peticoes_da_fabrica_2026-12-24.md
docs/roteiros/roteiro_ensaio_2026-11-21.md
fabrica/__main__.py
fabrica/atualizacao.py
fabrica/comum/formatos.py
fabrica/conferencia/dados_reais.py
fabrica/conferencia/regras.py
fabrica/elementos.py
fabrica/enderecamento.py
fabrica/fichas.py
fabrica/interface/revisao.html
fabrica/interface/servidor.py
fabrica/pendencia.py
fabrica/redacao.py
fabrica/revisao.py
fabrica/revisao_fabrica.py
fabrica/revisao_trechos.py
instrucoes/ficha.md
instrucoes/redacao.md
testes/test_ancora.py
testes/test_correcoes_antes_do_ensaio.py
testes/test_dados_reais.py
testes/test_erros_programa.py
testes/test_fichas.py
testes/test_integracao.py
testes/test_interface.py
testes/test_redacao.py
testes/test_regras.py
testes/test_revisao.py
testes/test_revisao_fabrica.py

Brief 046: a página de correção abre as petições da fábrica

O responsável passa a responder o ensaio e a rodada na página de revisão. O
motivo vira correção e a versão correta vira modelo para as próximas petições;
o texto da petição da fábrica não muda, e a resposta do cartão é a mesma das
perguntas do Terminal, que ficam em revisar --terminal. A fábrica passa a
escrever com as correções e os modelos aprovados, e o programa escreve o
endereçamento. Corrige os defeitos vistos no ensaio e02. A página abre em
"A revisar".

Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>
```

- Pendências e decisões que ficaram abertas:
  1. **Do responsável:** a seção 5.
  2. **Pergunta ao conferente (parte c, item 5):** a correção desse tipo vai no pedido de redação, mas não vira item da lista do Haiku, porque mudaria a medição.
  3. **`preparar` com rodada aberta:** ele refaz `saida/preparacao/` e apaga o `<rodada>_validacoes.json`; a rodada seguiria sem validações. Não rodar `preparar` depois de abrir o ensaio (escrito no roteiro). A correção depende de arquivo fora da lista deste brief.
  4. **Conta das mensalidades:** um valor redondo que seja, por acaso, múltiplo da mensalidade é recusado se não trouxer `repeticao`. A ficha volta ao Haiku com o motivo.
  5. **Nome da ação:** só fica fora da busca de nomes se a linha inteira estiver em maiúsculas.
  6. **Fórmulas do endereçamento em dois lugares:** `dados/base/enderecamentos.json` e `regras.py`, que não lê arquivo. Um teste prende as duas iguais; mudar uma obriga a mudar a outra.
  7. **Endereço do repositório:** o GitHub avisou, no envio, que ele mudou para `https://github.com/advogadaparceira/pet_sint.git`. O envio pelo endereço antigo ainda funciona; os documentos trazem o antigo.
  8. **`AGENTS_pet_sint.md` §3** ainda diz "enquanto o comando `revisar --rodada` está aberto"; agora vale também para `revisar` sem argumento. O arquivo não é alvo deste brief.
- Resumo, Doing, Backlog e Done do `docs/PLAN.md` atualizados: não: desde o brief 030 o estado fica em `ESTADO_ATUAL_pet_sint.md`, atualizado.
