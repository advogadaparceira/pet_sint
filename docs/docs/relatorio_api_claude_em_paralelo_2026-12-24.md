# Relatório: a API da Claude trabalhando em várias petições ao mesmo tempo

Data: 2026-12-24. Pedido do responsável. Nada foi mudado no código: este relatório diz o que mudar e o que depende de decisão dele.

## 1. Resposta curta

É possível, e o limite não é a API: é a fábrica, que faz uma chamada por vez. No comando `base`, cinco petições ao mesmo tempo fariam os dez casos que faltam da segunda leva em cerca de 5 minutos, em vez de cerca de 22. O preço por petição não muda.

**Recomendação:** um brief novo, o 044, só para o comando `base`, com até 5 petições ao mesmo tempo. Ele entra depois do 043 e **antes do ensaio**, porque mudar o código depois do ensaio aprovado obriga a fazer outro.

**Hoje, não rode dois comandos ao mesmo tempo.** O segundo é recusado ("outro comando da fábrica está rodando"). Também não use uma segunda cópia da pasta para contornar isso: cada cópia teria o seu banco de exemplos e a sua conta de gasto, e o corte de US$ 100 deixaria de valer para o total.

## 2. Onde o tempo vai

Medido em `saida/registro/chamadas.jsonl`, rodada `b01`, Opus 5.5:

| Petição | Tipo | Redação | Conferência | Sugestão de elemento | Total | Custo |
|---|---|---|---|---|---|---|
| B05 | Inicial | 174 s | 25 s | 12 s | 211 s | US$ 0,71 |
| B07 | Inicial | 131 s | 22 s | 8 s | 161 s | US$ 0,60 |
| B09 | Inicial | 185 s | 20 s | 25 s | 230 s | US$ 0,78 |
| B11 | Embargos | 46 s | 17 s | — | 63 s | US$ 0,25 |

Quase todo o tempo é espera pela redação. Durante essa espera, o programa não faz nada.

**Estimativa para a segunda leva** (B02, B04, B06, B08, B10, B12, B14, B15, B18 e B19), supondo todas aprovadas na primeira versão e a manifestação, ainda não medida, igual aos embargos:

| Modo | Tempo | Custo |
|---|---|---|
| Uma por vez, como hoje | cerca de 22 min | cerca de US$ 4,70 |
| Uma fila por tipo de peça | cerca de 17 min | o mesmo |
| Até 5 ao mesmo tempo | cerca de 5 min | o mesmo |
| Lote da API (*Message Batches*) | horas; até 24 h por etapa | metade |

## 3. O que a API permite

Documentação oficial, consultada em 2026-12-24:

- **Limite por minuto, Opus 5.5, faixa inicial (Start):** 4.000 pedidos, 2 milhões de tokens de entrada e 400 mil de saída. Cinco redações juntas geram cerca de 35 mil tokens de saída por minuto, menos de um décimo disso. Conta nova pode começar abaixo dessa faixa: confira a sua em `platform.claude.com/spending/rate-limits`.
- **Subida brusca:** muitos pedidos no mesmo segundo podem ser recusados por um tempo, mesmo abaixo do limite. A fábrica já espera e tenta de novo; basta espaçar o começo de cada petição em alguns segundos.
- **Lote:** metade do preço, a maioria pronta em menos de 1 hora, com prazo máximo de 24 horas. Cada petição tem de duas a três etapas em sequência, e cada etapa seria um lote. Compensa em volume grande, não em dez petições, em que economizaria cerca de US$ 2.

## 4. O que uma petição depende da outra

A decisão 11 do responsável (2026-12-02) manda rodar a base em ordem, com o banco de exemplos atualizado a cada aprovada. Rodar em paralelo muda isso. O efeito medido é pequeno:

- **Tipos diferentes não dependem um do outro.** O banco só oferece exemplos do mesmo tipo de peça. A B13 (embargos) recebeu 15 exemplos, todos da B11.
- **No mesmo tipo, as primeiras petições dão quase tudo.** O banco oferece no máximo dois exemplos por elemento:

| Petição | Exemplos recebidos | Vindos de B01 e B03 | Vindos das que vieram logo antes |
|---|---|---|---|
| B07 | 27 | 26 | 1 (B05) |
| B09 | 28 | 26 | 2 (B05) |

- **A primeira de cada tipo tem de ir sozinha.** Sem ela, as outras do tipo seriam escritas sem exemplo nenhum. A inicial e os embargos já têm a sua; a manifestação ainda não tem (será a B17).
- **As sugestões de elemento continuam uma por vez.** Cada uma precisa ver as anteriores, para não sugerir o mesmo elemento duas vezes, e o número delas (S0001, S0002) sai da última gravada.

## 5. O que mudaria no código

| Onde | Hoje | Mudança |
|---|---|---|
| `fabrica/base.py`, `_rodar_casos` | Um caso depois do outro | A primeira petição de cada tipo sem exemplo no banco vai sozinha; as demais, até N ao mesmo tempo, dentro do mesmo comando |
| `fabrica/comum/api_claude.py`, `coletar` | Calcula o gasto sem contar pedidos em andamento | Reserva o custo previsto de cada pedido antes do envio e troca pelo real na chegada. `gasto.autorizar` já aceita a lista de pendentes |
| `fabrica/comum/arquivos.py`, `acrescentar_linha` | Supõe um só escritor e pode cortar a linha que outro está gravando | Uma gravação por vez nos arquivos `.jsonl` |
| Banco de exemplos | Atualizado logo após a aprovação | Igual, com uma atualização por vez |
| Sugestões, relatório e pasta de aprovação | Durante e no fim | Sugestões em fila; o resto no fim, uma vez |
| `config/config.toml` e `formatos.py` | `modo_chamada = "uma_a_uma"` | Campo novo com o número de petições ao mesmo tempo; com 1, tudo fica como hoje |

**O que não muda:** a trava de um comando por vez, os dois passos de cada chamada (gravar o pedido, coletar a resposta), as instruções, o modelo, o esforço, o corte de US$ 100 e a retomada pelos arquivos.

**Se algo falhar no meio** (pausa da API ou corte de gasto), nenhuma petição nova começa, as que já foram enviadas terminam e são gravadas, e o mesmo comando retoma o resto.

**Fora do 044:** a rodada do MVP (`avancar`). O conferente local atende um pedido por vez, a rodada é congelada e o tempo dela não é problema hoje.

## 6. Testes de aceite do 044

Com cliente falso, sem gastar:

1. Com 5, há no máximo 5 pedidos abertos; com 1, a ordem e os arquivos são os de hoje.
2. Tipo sem exemplo no banco: a segunda petição só começa depois da primeira.
3. O corte conta os pedidos em andamento: dois que caibam sozinhos, mas não juntos, não saem os dois.
4. Gravações simultâneas não perdem nem emendam linha do registro ou do banco.
5. Pausa em uma petição: as abertas terminam, nenhuma nova começa, e a retomada não paga de novo o que já chegou.
6. Duas petições com o mesmo trecho sem elemento não geram dois números iguais nem duas sugestões do mesmo elemento.

## 7. O que depende do responsável

1. **Trocar a decisão 11.** Texto sugerido: "A primeira petição de cada tipo roda sozinha; as demais podem rodar ao mesmo tempo, com o banco como estava quando cada uma começou."
2. **Quantas ao mesmo tempo.** Sugestão: 5. Acima disso o ganho é pequeno, porque a segunda leva só tem cinco iniciais, que são as demoradas.
3. **Quando.** Sugestão: depois do 043 e antes do ensaio.

**Vale a pena?** Para as dez que faltam, a economia é de cerca de 17 minutos de máquina. O ganho real vem se a base crescer além de 20 petições ou se você quiser refazer muitas de uma vez. Se nenhum dos dois estiver nos planos, seguir uma por vez é aceitável.
