# Brief 055: trecho repetido é reescrito uma vez só

**Tipo:** feat
**Trilha:** leve
**Depende de:** 054, entregue em `2368efe`
**Ramo e pasta:** `correcoes-antes-do-ensaio`, em `~/github/pet_sint_043`
**Entrega:** `scripts/entregar.sh 055`
**Quando:** antes da primeira correção do responsável e antes do próximo ensaio.

## Objetivo

O brief 054 mandou fazer um pedido de reescrita por petição, mesmo quando o trecho é igual em centenas delas. A decisão estava errada para os trechos formais. Este brief a corrige.

Medido em 26/12/2026, numa cópia dos dados reais, com correções simuladas e sem API:

| Correção simulada | Textos diferentes para ler | Petições que a IA reescreveria hoje |
|---|---|---|
| Representação processual (C04), da B01 | 150 | até 1.362 |
| Intimação em nome do advogado (C10), da B01 | 12 | até 394 |

A US$ 0,056 por trecho, o custo medido em 03/12, a primeira pode chegar a US$ 76, e a segunda, a US$ 22. Com o limite de US$ 10 por aplicação, o responsável teria de aplicar várias vezes a mesma correção.

**Estado final.** O texto que se repete e não depende do caso é reescrito e confirmado uma vez, e vai para todas as petições que o têm.

## 1. A triagem diz se o texto novo é o mesmo para todas

A resposta da triagem ganha o campo `vale_para_todas`, por trecho. Acrescentar a `instrucoes/triar_trechos.md`:

> vale_para_todas: verdadeiro só se o texto corrigido seria o mesmo, palavra por palavra, em todas as petições listadas para este trecho, sem depender de fatos, partes, valores, juízo ou rito. Na dúvida, falso.

Triagem já gravada sem o campo vale como falso.

## 2. A reescrita única

Quando a resposta é `muda`, `vale_para_todas` é verdadeiro e o texto **exatamente igual** aparece em duas ou mais petições dos lotes ou das rodadas:

1. **Reescrita.** Um pedido `atualizar_trecho`, com o trecho, todos os contextos em que ele aparece (tipo, área e rito) e a petição inteira de uma delas.
2. **Conferência do programa,** sem custo, em **cada** petição do grupo. A petição reprovada fica como está e vai às dúvidas; as outras seguem.
3. **Confirmação.** Um pedido `confirmar_troca`, com até três petições inteiras do grupo, já com o trecho novo, de tipos diferentes quando houver. `serve` só se servir a todas as enviadas.
4. **Troca.** O texto novo entra em todas as que passaram no item 2, cada uma com a sua versão e a sua linha, como hoje.
5. `nao_serve`, recusa ou resposta fora do formato: o grupo vira **uma** dúvida só, e nenhum pedido por petição é feito.

Continua um pedido por petição, como hoje: petições-modelo da base; `precisa_da_peticao`; `vale_para_todas` falso; texto que só aparece uma vez.

O grupo da reescrita é por texto idêntico, e não pela comparação de `pendencia.igualar`, que continua a valer só para a triagem.

Petição que entrar no banco depois, com um texto já reescrito e confirmado para a mesma causa, recebe o texto novo sem pedido nenhum, depois da conferência do programa.

## 3. O custo provável na tela

A tela mostra só o pior caso, de até US$ 1,65 por trecho, quase 30 vezes o custo medido. Com isso, o responsável não consegue decidir.

Junto do máximo, mostrar o **custo provável**: o número de pedidos esperados vezes o custo médio real de cada tarefa em `saida/registro/`. Sem chamada anterior da tarefa, usar a média de `atualizar_trecho`; sem nenhuma, não mostrar. Antes da triagem, contar que todos os textos lidos vão mudar e escrever "até".

A trava de US$ 10 e a conta pessimista dela não mudam.

## 4. Arquivos

- `fabrica/propagacao.py`, `fabrica/comum/formatos.py`, `fabrica/interface/servidor.py`, `fabrica/interface/revisao.html`
- `instrucoes/triar_trechos.md`; em `instrucoes/confirmar_troca.md`, a frase "Se vier mais de uma petição, responda serve só se a troca servir a todas."
- `testes/test_propagacao.py`, `testes/test_interface.py`
- `docs/ARQUITETURA.md`, `docs/PLAN.md` e o relatório `docs/docs/doc_055_reescrita_unica_para_trechos_repetidos_<data>.md`

## 5. Aceite

Testes escritos antes do código, com cliente falso:

1. Texto igual em cinco petições, `vale_para_todas` verdadeiro: um pedido de reescrita, um de confirmação e cinco petições mudadas.
2. O mesmo com `vale_para_todas` falso: um pedido de reescrita por petição.
3. Textos que só `pendencia.igualar` acha iguais não recebem o mesmo texto novo sem pedido próprio.
4. Uma das cinco reprovada pelo programa: quatro mudam, e uma vira dúvida.
5. `nao_serve`: nenhuma muda, uma dúvida só; a resposta do responsável vale para as cinco.
6. Queda no meio das cinco: ao voltar, as que faltam são trocadas sem pedido novo.
7. Petição nova com o mesmo texto é trocada sem pedido.
8. "Desfazer em todas" e "Desfazer nesta" funcionam no grupo.
9. Triagem gravada antes deste brief continua válida.
10. O custo provável usa o registro e nunca passa do máximo mostrado.
11. Gate verde.

**Prova com os dados reais, em cópia, sem API.** Com cliente falso que responde `muda` e `vale_para_todas` verdadeiro, simular a correção do C04 da B01 e a do C10 da B01. O relatório diz quantos pedidos cada uma faz e quantas petições muda. A cópia é apagada no fim.

## 6. Limites

- Não chamar a API nem o modelo local.
- Não escrever em `~/github/pet_sint/saida`, `peticoes_para_aprovar/` nem `~/github/pet_sint_lotes`.
- As camadas sem IA, o desfazer e a regra do número do juízo não mudam.
- O que o brief não cobre vira pendência no relatório.

## Recomendação de execução

Claude Opus 5.6, esforço alto. O erro caro é um texto que dependia do caso ir para o grupo inteiro.
