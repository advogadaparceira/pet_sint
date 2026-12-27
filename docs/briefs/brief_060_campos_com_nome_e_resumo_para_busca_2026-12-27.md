# Brief 060: campos com nome e resumo para busca

**Tipo:** feat
**Trilha:** média. Pasta nova, `campos/`, fora dos arquivos congelados: o ensaio não precisa ser refeito.
**Depende de:** 059, entregue em `c7992d7`
**Antes de:** 052, a exportação para o pandora_96, que passa a usar o que este brief grava
**Ramo e pasta:** `correcoes-antes-do-ensaio`, em `~/github/pet_sint_043`
**Entrega:** `scripts/entregar.sh 060`

## Objetivo

As petições são modelos para um agente de IA escrever petições de casos reais. **Decisões do responsável (27/12/2026):**

- O agente recebe o texto com **campos com nome** no lugar dos dados do caso: `[VALOR MENSAL DO PACOTE]`, e não `R$ XXX,XX` nem `[VALOR]`.
- No banco, **o texto não muda**. O dado de exemplo fica guardado ao lado do campo, com a conta quando ele é calculado.
- Número que vem da lei não vira campo.
- Os nomes de campo que já existem ganham o papel que representam. O texto delas também não muda.
- Cada petição ganha um **resumo para busca**, na ficha e fora do texto.

**Situação medida em 27/12/2026, nas 1.485 petições dos lotes:** 968 trazem valor em reais; cerca de 13.800 números com unidade (reais, percentuais, durações, quantidades), 9 por petição em média e 44 na maior; 1.523 nomes de campo diferentes. As fichas citam cerca de 30% dos valores em reais.

**Exemplo, na B07:**

| Como está | O que o agente recebe |
|---|---|
| "em 8 faturas consecutivas (...), no total de R$ 399,20 (8 × R$ 49,90)" | "em [QUANTIDADE DE FATURAS] faturas consecutivas (...), no total de [TOTAL PAGO] ([QUANTIDADE DE FATURAS] × [VALOR MENSAL DO PACOTE])" |

## 1. Quais petições

Todas as que `fabrica.acervo` lê: a base, os lotes e, quando houver, as rodadas publicadas. O texto é o da versão atual (`acervo.versao_atual`), sem os marcadores de elemento.

## 2. O programa acha os números; a IA diz o que cada um é

**O programa numera os candidatos,** cada ocorrência com a sua posição:

- valor em reais, com "mil", "milhão" e "milhões";
- percentual;
- data completa;
- número, em algarismo ou por extenso, seguido de unidade, com até uma palavra no meio: dias, meses, anos, horas, minutos, semanas, parcelas, faturas, prestações, vezes, salários, medidas, pessoas. A lista de unidades fica no `config.toml` da pasta.

O candidato é só o número, e não a unidade: "[QUANTIDADE DE FATURAS] faturas". No valor em reais, o "R$" entra no candidato. O valor por extenso entre parênteses, logo depois do algarismo, é outro candidato.

**Ficam fora, sem ir à IA:** o que está entre colchetes, dentro de citação de norma ou de julgado (`fabrica.conferencia.citacoes`), em "doc. 3", ou na numeração de itens e títulos.

**A IA responde,** para cada petição:

1. `campos`: nome do campo, os números das ocorrências e, se for calculado, a conta;
2. `ficam`: os números das ocorrências que não são dado do caso, com o motivo: `lei`, `praxe` ou `outro`. Exemplos: prazo de 15 dias para contestar, 10% de multa do CPC, quarenta salários mínimos do Juizado.

**Regras do nome,** na instrução nova `campos/instrucoes/mapear.md`:

- maiúsculas, entre colchetes, dizendo o papel do dado naquela petição: `[VALOR DO DANO MORAL]`, `[MESES DE ATRASO]`;
- o mesmo dado tem sempre o mesmo nome; dados diferentes, nomes diferentes, mesmo que o número seja igual;
- por extenso: o nome do campo, mais `POR EXTENSO`;
- se a ficha já descreve o dado em `fatos_a_substituir`, usar as palavras dela;
- na dúvida entre lei e caso, é dado do caso.

**A conta** usa só os nomes dos campos, números, `+`, `−`, `×` e `÷`: `[TOTAL PAGO] = [QUANTIDADE DE FATURAS] × [VALOR MENSAL DO PACOTE]`.

## 3. O programa confere a resposta

1. Toda ocorrência aparece uma vez, em `campos` ou em `ficam`.
2. As ocorrências de um campo têm o mesmo valor. A forma por extenso é comparada pelo valor.
3. O nome segue o formato, não se repete para dois dados e não é igual a um campo que já está no texto.
4. A conta fecha com os exemplos, com tolerância de um centavo.
5. Pondo os exemplos de volta nos campos, o texto é idêntico ao original, letra por letra.

Falha nos itens 1, 2, 3 ou 5: um reenvio só daquela petição, com o motivo; se falhar de novo, ela fica **pendente**, com o porquê. Falha no item 4: o campo fica, a conta sai, e o caso entra na lista "Contas que não fecham", porque pode ser erro da petição.

## 4. O papel dos campos que já existem

`[NOME DO AUTOR]`, `[NOME DA AUTORA]` e `[NOME DA PARTE AUTORA]` são o mesmo papel. Um pedido à parte, com a lista dos nomes de campo do banco, em grupos de 200, devolve de cada um:

- `dado`: nome, documento, endereço, qualificação, data, número, valor, lugar ou outro;
- `papel`: `polo_ativo`, `polo_passivo`, `advogado`, `juizo`, `ministerio_publico`, `testemunha`, `terceiro`, `orgao` ou outro, em uma palavra nova quando nenhum servir. A lista é aberta;
- `ordem`: 1, 2, 3, quando há mais de uma pessoa no mesmo papel. Litisconsorte é `ordem` 2 em diante. Sem indicação, 1.

Nome de campo que depende da petição ("[NOME DO REQUERIDO]" num recurso, por exemplo) recebe `depende`, e o papel vem no pedido daquela petição, pelo polo da ficha. Só nome de campo novo é perguntado de novo.

## 5. O resumo para busca

No mesmo pedido da seção 2. Vai na ficha, nunca no texto da petição.

| Campo | O que é |
|---|---|
| `problema` | uma frase: quem é a pessoa, o que aconteceu e o que ela quer |
| `resumo` | duas a quatro frases, até 600 caracteres: situação, tese e pedido, com as palavras que o advogado usaria para contar o caso |
| `momento` | em que ponto está: "ainda não há processo", "depois da sentença, no prazo do recurso" |
| `provas` | lista curta dos documentos e provas de que a petição depende |

O resumo não leva número do caso, nome, campo entre colchetes nem artigo de lei. O programa confere isso e o tamanho.

**Exemplo, na B07:** "Consumidor de telefonia pagou por meses, em débito automático, um serviço que não contratou. Quer cancelar o serviço, receber em dobro o que pagou e ser indenizado por dano moral."

## 6. Onde fica

Tudo em `~/github/pet_sint/saida/campos/`, só acrescentado:

| Arquivo | O que guarda |
|---|---|
| `mapas.jsonl` | por petição e versão: SHA-256 do texto, os campos (nome, exemplo, posições, conta), o que fica, o resumo e o modelo de IA |
| `equivalencias.jsonl` | nome do campo → dado, papel e ordem |
| `pedidos/`, `respostas/`, `gasto.jsonl` | o que foi enviado, o que voltou e quanto custou |
| `relatorio.md` | feitas, pendentes, contas que não fecham e custo |

Funções para quem consome, em `campos/__init__.py`:

- `mapa_atual(id)`: o mapa da versão atual, ou o motivo de não haver;
- `texto_para_o_agente(id)`: o texto com os campos no lugar dos dados.

**Petição corrigida depois do mapa.** Se as frases que têm número e a sequência delas não mudaram, o programa refaz só as posições, sem IA. Se mudaram, a petição volta para a fila. O resumo só é refeito junto com o mapa.

## 7. Os comandos

Rodados pelo responsável em `~/github/pet_sint`, com a página fechada ou aberta: nada do que a página usa é gravado.

```
uv run python -m campos amostra
uv run python -m campos tudo --modelo haiku
uv run python -m campos situacao
```

- **`amostra`:** 40 petições, as 20 da base e 20 dos lotes: a de mais candidatos de cada lote, e mais uma, da área com mais petições entre as que ficaram de fora. Roda com os dois modelos, `haiku` e `sonnet`, e grava `saida/campos/amostra_<data e hora>.md`: de cada petição, o texto para o agente, a tabela dos campos e o resumo, **lado a lado**. No começo, um quadro por modelo: aprovadas de primeira, com reenvio, pendentes, contas que não fecham e custo. A amostra não entra em `mapas.jsonl`.
- **`tudo`:** as petições sem mapa atual e os nomes de campo sem papel. Mostra quantas são, o custo provável e o máximo, e pergunta `Seguir? (s/n)`. Sem `--modelo`, para e pede: a escolha é feita depois da amostra.
- **`situacao`:** quantas têm mapa, quantas faltam e quanto já custou. Não gasta.

**Custo.** `tudo` usa o envio em lote da API, pela metade do preço, no desenho de `revisao_lotes/` (brief 053): reserva o pior caso antes de enviar, recolhe depois de uma queda, não paga duas vezes e não deixa dois terminais ao mesmo tempo. Dez petições por pedido, e cada uma traz a ficha, o texto e a lista de candidatos.

Limite total, somados amostra, tudo e equivalências: **US$ 10**, em `campos/config.toml`. Chegando nele, para e diz o que falta.

| | Amostra | Tudo |
|---|---|---|
| Haiku | menos de US$ 0,10 | cerca de US$ 0,50 |
| Sonnet | cerca de US$ 0,75 | cerca de US$ 9 |

São contas de planejamento. O programa mostra a dele antes de gastar.

Os preços e os nomes dos modelos vêm de `config/config.toml`, sem repetir número.

## 8. Arquivos

- Novos: `campos/` (`__init__.py`, `__main__.py`, `candidatos.py`, `mapa.py`, `contas.py`, `equivalencias.py`, `api.py`, `relatorio.py`, `formatos.py`, `config.toml`, `instrucoes/mapear.md`, `instrucoes/equivaler.md`), `testes/test_campos_candidatos.py`, `testes/test_campos_mapa.py`, `testes/test_campos_comandos.py`
- Alterados: `scripts/verificar.sh` (o mypy inclui `campos`) e `pyproject.toml`, se for preciso
- Documentos: `docs/ARQUITETURA.md`, `docs/PLAN.md`, `docs/docs/pendencias_para_o_computador.md` e o relatório `docs/docs/doc_060_campos_com_nome_e_resumo_para_busca_<data>.md`
- **Não muda** nada em `fabrica/`, `dados/`, `instrucoes/` nem `config/`. Se for indispensável, parar e relatar.

## 9. Aceite

Testes escritos antes do código, com API falsa:

1. Candidatos: um teste por forma da seção 2 e um por exclusão. "art. 42", "doc. 3", "Súmula 479" e "1." de lista não são candidatos.
2. A B07 inteira, com resposta falsa: o exemplo do Objetivo, o "R$ 49,90" com o mesmo nome em todo o texto e a conta de R$ 798,40.
3. O mesmo número com dois papéis vira dois campos.
4. Pôr os exemplos de volta dá o texto original, nas 20 da base e em todas as dos lotes, com mapas falsos.
5. Ocorrência esquecida, repetida ou com valor diferente: um reenvio; depois, pendente.
6. Conta que não fecha: o campo fica, a conta sai e o caso aparece no relatório.
7. Conta com texto estranho nunca é executada como código.
8. Prazo da lei em `ficam` aparece igual no texto para o agente.
9. Resumo com valor, nome de campo ou artigo é recusado.
10. Petição corrigida: sem mudança nas frases com número, só as posições mudam, sem pedido; com mudança, volta para a fila.
11. Nome de campo já conhecido não é perguntado de novo.
12. O limite de US$ 10 para antes do pedido que o passaria. Queda e volta não pagam duas vezes.
13. Nenhum arquivo congelado muda, e nada é escrito nos lotes, em `peticoes_para_aprovar/` nem no resto de `saida/`.
14. Gate verde.

**Prova com os dados reais, em cópia, sem API:** quantos candidatos por petição, na base e nos lotes; 30 candidatos sorteados com a frase, para ver se há número de lei entrando ou dado do caso de fora; as 40 da amostra; e o custo provável e o máximo da amostra e de `tudo`, nos dois modelos.

## 10. Limites

- A sessão de construção não chama a API nem o modelo local.
- Só `campos/` grava, e só em `saida/campos/`.
- Fora deste brief: a exportação (052) e a busca do pandora_96. Nenhum outro repositório é alterado.
- Dado do caso que não é número, como "débito automático", continua descrito em `fatos_a_substituir`.
- O que o brief não cobre vira pendência no relatório.

## Recomendação de execução

Claude Opus 5.6, esforço alto. O erro caro é um número da lei virar campo, ou um dado do caso passar ao agente como se fosse regra.
