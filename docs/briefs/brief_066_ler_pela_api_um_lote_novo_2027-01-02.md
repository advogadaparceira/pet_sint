# Brief 066: ler pela API um lote novo de petições

**Tipo:** feat
**Trilha:** leve. Só `revisao_lotes/` e os testes dele, fora dos arquivos congelados.
**Depende de:** brief 053, entregue
**Ramo e pasta:** `correcoes-antes-do-ensaio`, em `~/github/pet_sint_043`
**Entrega:** `scripts/entregar.sh 066`

## Objetivo

O programa `python -m revisao_lotes` leu as 1.486 petições dos lotes 1 a 19 em 25/12/2026. Ele parou de servir depois disso por três motivos: tem hora marcada para não enviar mais nada (26/12/2026), um limite de gasto para todos os lotes juntos e a data de 25/12/2026 escrita na instrução.

A frente de produção vai escrever lotes novos, a partir do lote 20. Este brief faz o programa ler **só os lotes pedidos**, com um limite de gasto próprio, e mostrar o resultado **por lote**, para comparar com os antigos.

## 1. O comando

```
uv run python -m revisao_lotes --lote 20
uv run python -m revisao_lotes --lote 21 --lote 22 --limite 10
```

1. `--lote` é obrigatório e pode ser repetido. Aceita `20` e `lote_20`. Sem ele, o programa explica o uso e não envia nada.
2. Só entram na fila as petições desses lotes que estão como `conferida` no `indice.csv`. Lote que não está no índice: o programa diz, e não envia nada de nenhum lote.
3. Petição que já foi lida não é lida de novo, como hoje.
4. Onda que ficou aberta de um comando anterior é recolhida, seja de que lote for.
5. `--limite`, em dólares inteiros, vale para o gasto das duas leituras **dos lotes pedidos**. Sem ele, o limite é `limite_por_lote_dolares` vezes o número de lotes pedidos.

## 2. Limite e hora

- No `config.toml` do programa: saem `limite_total_dolares`, `limite_primeira_leitura_dolares`, `ultima_onda_ate` e `cancelar_em`; entram `limite_por_lote_dolares = 6` e `fracao_da_primeira_leitura = 0.8`, a parte do limite que a primeira leitura pode usar.
- O gasto já feito nos lotes 1 a 19 continua em `gasto.jsonl` e no total do relatório, mas não conta no limite dos lotes novos.
- A trava pelo pior caso continua igual: nenhuma onda sai se o pior caso dela não couber no que resta.
- Não há mais hora de parar nem de cancelar. Sai o código que só servia a isso, com os testes dele.

Referência: os 1.486 custaram US$ 48,12, cerca de US$ 0,03 por petição. Um lote de 100 deve custar perto de US$ 3,30, e o de teste, com 20, menos de US$ 1.

## 3. A instrução

- "Hoje é 25/12/2026", nos dois arquivos de `instrucoes/`, passa a receber a data do dia do envio, no mesmo formato.
- "conferida na fonte oficial em dezembro de 2026" passa a "conferida na fonte oficial entre dezembro de 2026 e hoje".
- **Nada mais muda nas instruções, no modelo nem no esforço.** A comparação com os lotes antigos depende disso.

## 4. O relatório

No `relatorio.md` entra, logo depois do resumo, a tabela por lote, com todos os lotes já lidos:

| Lote | Lidas | Com problema confirmado | Parte das lidas | Problemas graves | Gasto |
|---|---|---|---|---|---|

"Com problema confirmado" conta petições, e não problemas. A última linha soma os lotes 1 a 19. No Terminal, no fim, saem as linhas dos lotes pedidos e a da soma dos antigos.

Os arquivos `.csv` continuam com as mesmas colunas, e as linhas dos lotes antigos não mudam: `conserto/` e `fabrica/guardrails.py` leem dali.

## 5. Aceite

1. Um teste para cada regra das seções 1 a 4. Todos com a API falsa.
2. Sobre uma cópia de `~/github/pet_sint_lotes` com um lote 20 de três petições de mentira: só essas três seriam enviadas, e `problemas_confirmados.csv`, `conferir_na_fonte.csv` e `sem_confirmacao.csv` mantêm, iguais, todas as linhas antigas.
3. Na mesma cópia, a linha dos lotes 1 a 19 mostra 1.486 lidas, 295 com problema confirmado, 86 problemas graves e US$ 48,12.
4. `conserto` e a página dos guardrails leem a cópia sem erro.
5. `docs/ARQUITETURA.md` e o `LEIA-ME`, se citarem o comando antigo, são acertados.
6. `saida/` e `~/github/pet_sint_lotes` não são tocados. Gate verde.

## 6. O que o responsável roda depois

Em `docs/docs/pendencias_para_o_computador.md`, numa linha só, sem quebra:

```
cd ~/github/pet_sint && git pull origin correcoes-antes-do-ensaio && caffeinate -i uv run python -m revisao_lotes --lote 20
```

## 7. Limites

- Nenhuma chamada à API, ao modelo local ou à internet na construção.
- Nenhuma petição é mudada: o programa só aponta problemas.
- O que o brief não cobre vira pendência no relatório, nunca invenção.
