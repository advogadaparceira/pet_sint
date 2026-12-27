# Brief 061: lei com número em toda citação, e todos os números vão à IA

**Tipo:** feat
**Trilha:** completa. A parte A muda `fabrica/`, `dados/` e `instrucoes/`, que são congelados. Entra antes do próximo ensaio.
**Depende de:** 060, entregue em `ee28323`
**Ramo e pasta:** `correcoes-antes-do-ensaio`, em `~/github/pet_sint_043`
**Entrega:** `scripts/entregar.sh 061`

## Objetivo

**Parte A. Decisão do responsável (27/12/2026):** "Citar somente CDC está errado, eu quero CDC e o número da lei para gerar segurança para o trabalho com agentes de IA." Um agente pode receber só um pedaço da petição. Por isso a citação é completa **todas as vezes**, na petição inteira, e não só nos fundamentos.

**Parte B.** O brief 060 só leva à IA o número seguido de uma unidade da lista. A prova achou 3.394 números de fora, em 1.140 petições ("78 empregados", "13 testemunhas"), 396 anos soltos, 361 números em tabela e 57 intervalos. Eles iriam ao agente como se fossem fixos.

**Medido em 27/12/2026, no banco inteiro (1.506 petições):**

| | Quantidade |
|---|---|
| Menções a lei só com o nome ou a sigla | cerca de 7.500, em 1.259 petições |
| Artigos sem dizer a lei | 858, em 467 petições |
| — a lei é achada pela lista de normas da ficha | 812 |
| — é achada em outra citação da mesma petição | 23 |
| — restam | 23, e em parte deles a lei está escrita logo depois |

# Parte A. A citação completa

## 1. A forma

`dados/normas/nomes_das_leis.json`, novo, com o que se acrescenta a cada nome:

| Nome no texto | Fica |
|---|---|
| CDC; Código de Defesa do Consumidor | nome – Lei 8.078/90 |
| CPC; Código de Processo Civil | nome – Lei 13.105/2015 |
| CC; Código Civil | nome – Lei 10.406/2002 |
| CLT; Consolidação das Leis do Trabalho | nome – Decreto-Lei 5.452/43 |
| CPP; Código de Processo Penal | nome – Decreto-Lei 3.689/41 |
| CP; Código Penal | nome – Decreto-Lei 2.848/40 |
| CTN; Código Tributário Nacional | nome – Lei 5.172/66 |
| LEP; Lei de Execução Penal | nome – Lei 7.210/84 |
| CTB; Código de Trânsito Brasileiro; Código de Trânsito | nome – Lei 9.503/97 |
| ECA; Estatuto da Criança e do Adolescente | nome – Lei 8.069/90 |
| Código Eleitoral | nome – Lei 4.737/65 |
| Código Florestal | nome – Lei 12.651/2012 |
| LINDB; Lei de Introdução às Normas do Direito Brasileiro | nome – Decreto-Lei 4.657/42 |
| Lei das Contravenções Penais | nome – Decreto-Lei 3.688/41 |
| Estatuto da Pessoa Idosa; Estatuto do Idoso | nome – Lei 10.741/2003 |
| Estatuto da Advocacia | nome – Lei 8.906/94 |
| Lei do Inquilinato | nome – Lei 8.245/91 |
| Lei Maria da Penha | nome – Lei 11.340/2006 |
| Lei dos Juizados Especiais | nome – Lei 9.099/95 |
| Constituição; Constituição Federal; Constituição da República | Constituição Federal de 1988 |
| CF | CF/1988 |

O nome escrito no texto não muda: só ganha o complemento. Exceção: a Constituição, como na tabela. O ano é o da tabela, igual em todas as petições.

**Exemplos:**

- "(art. 39, III, do CDC)" → "(art. 39, III, do CDC – Lei 8.078/90)"
- "(CPC, art. 1.022, II)" → "(CPC – Lei 13.105/2015, art. 1.022, II)"
- "arts. 186 e 927 do Código Civil" → "arts. 186 e 927 do Código Civil – Lei 10.406/2002"

**Já é completa, e não muda:** a que traz o número logo depois ou logo antes do nome, com traço, vírgula ou parênteses, e com o ano em dois ou quatro algarismos: "CDC (Lei 8.078/90)", "Lei 8.078/1990 (Código de Defesa do Consumidor)". Lei citada só pelo número também está completa.

**Não se mexe:** nos títulos (linhas com `#`), no que está entre colchetes, no trecho entre aspas e na linha de citação (`>`), nem em nome seguido de outra lei: "Código Civil de 1916", "Código Penal Militar", "Constituição do Estado". Vale sempre o nome mais longo.

**Regimento interno** fica completo com o nome do tribunal. "Regimento Interno do Tribunal", sem dizer qual, vai para a lista da seção 3.

Nome de lei que não está na tabela e aparece sem número vai para a mesma lista. A tabela é aberta: lei nova entra com uma linha.

## 2. O artigo sem a lei

A lei é achada pelo programa, nesta ordem, e só quando há **uma** resposta:

1. a que está escrita depois, na mesma frase e antes de outro artigo: "art. 3º, caput e I, da Lei 9.099/1995". Nesse caso a citação já é completa, e nada muda;
2. a única lei da lista de normas da ficha que tem aquele artigo, com o parágrafo e o inciso, se citados;
3. a única lei citada na mesma petição com aquele artigo;
4. a única lei da tabela de normas da fábrica com aquele artigo.

Achada, o programa acrescenta: "(art. 927)" → "(art. 927 do Código Civil – Lei 10.406/2002)". A preposição e a vírgula seguem a forma que o banco já usa: "art. 292, V, do CPC – Lei 13.105/2015".

As 24 citações da base têm a resposta certa no brief 052, versão 3, seção 3. Elas são teste.

## 3. No banco que já existe

- É uma **regra de forma**, a `F0002`, no mecanismo da `F0001` (`dados/acervo/regras_de_forma.json`): sem IA, sem custo, no botão **"Levar ao banco o que já foi decidido"**, com o desfazer da aba "Banco inteiro". `RegraDeForma` ganha o que for preciso para isso, e a `F0001` continua igual.
- Trecho aprovado continua aprovado, e nenhum volta a "a revisar".
- Original dos lotes e das rodadas nunca muda: é versão nova, como sempre.
- Rodar de novo não muda nada.
- O que o programa não resolveu fica em `saida/acervo/citacoes_a_completar.md`: petição, trecho, frase e motivo. A página mostra quantas são. Não vira caso difícil nem pede leitura.

## 4. Nas petições novas

- O programa completa as citações logo depois de a IA escrever, antes de conferir: na base, nas rodadas, na reescrita pela LLM local e pela API.
- A versão correta escrita pelo responsável passa pela mesma regra, como já acontece com a `F0001`.
- Depois disso, a conferência recusa a petição nova que ainda tenha nome de lei sem número ou artigo sem lei. O motivo diz qual.
- As instruções `base_redacao.md`, `redacao.md`, `atualizar_trecho.md`, `local_reescrever.md` e `classificar_correcao.md` passam a pedir a citação completa em todas as vezes, com o exemplo "art. 39, III, do CDC – Lei 8.078/90". Os exemplos delas que trazem só a sigla são corrigidos.
- `conferir_trocas.md`: o número da lei acrescentado não é defeito nem norma nova.
- Rodada já aberta não muda.

# Parte B. Todos os números

## 5. O que passa a ser candidato, em `campos/candidatos.py`

- **Todo número em algarismo** que não esteja numa das exclusões do brief 060. A lista de unidades deixa de ser condição.
- **Ano solto**, de 1900 a 2099, com tipo próprio (`ano`).
- **Número em célula de tabela.** A IA recebe a linha e o título da coluna.
- **Os dois lados de um intervalo:** "de 9 e 13 anos", "entre 10 e 15 dias", "das 8h às 18h".
- **Número por extenso, de "dois" em diante,** seguido de qualquer palavra. "Um" e "uma" só com a lista de unidades, que fica para isso.

Continuam fora: o que está entre colchetes, em citação de norma ou julgado, em "doc. 3", na numeração, e ordinais. O número da lei acrescentado pela parte A é citação, e fica fora.

`campos/instrucoes/mapear.md` ganha exemplos do que **fica**: "dois requisitos", "as duas partes", "três fundamentos". E do que é **dado do caso**: "78 empregados", "em 2024", "13 testemunhas".

O mapa guarda a versão da regra dos candidatos. Mapa de versão antiga volta para a fila. A tabela de custo do `config.toml` não muda; a prova mede de novo.

# Comum

## 6. Arquivos

- Novos: `dados/normas/nomes_das_leis.json`, `fabrica/conferencia/citacao_completa.py`, `testes/test_citacao_completa.py`
- Alterados: `dados/acervo/regras_de_forma.json`, `fabrica/propagacao.py`, `fabrica/acervo.py`, `fabrica/atualizacao.py`, `fabrica/base.py`, `fabrica/redacao.py`, `fabrica/conferencia/regras.py`, `fabrica/comum/formatos.py`, `fabrica/interface/servidor.py`, `fabrica/interface/revisao.html`, as seis instruções da seção 4, `campos/candidatos.py`, `campos/formatos.py`, `campos/mapa.py`, `campos/config.toml`, `campos/instrucoes/mapear.md` e os testes deles
- Documentos: `docs/ARQUITETURA.md`, `docs/PLAN.md`, `docs/docs/pendencias_para_o_computador.md` e o relatório `docs/docs/doc_061_lei_com_numero_em_toda_citacao_<data>.md`
- Outro arquivo só entra se for indispensável, com o porquê no relatório.

## 7. Aceite

Testes escritos antes do código:

1. Cada linha da tabela da seção 1, com a sigla e com o nome.
2. Os três exemplos da seção 1 e cada caso de "já é completa" e "não se mexe".
3. Duas aplicações seguidas dão o mesmo texto da primeira.
4. As 24 citações da base recebem a lei certa.
5. Artigo que duas leis da ficha têm não é completado e vai para a lista.
6. O leitor de citações acha as mesmas normas antes e depois. As completadas pela seção 2 são as únicas novas.
7. Trecho aprovado continua aprovado; o total a revisar não muda; desfazer devolve o texto anterior.
8. Petição nova: a IA falsa escreve "do CDC", e a petição sai completa, sem reenvio. Com artigo sem lei certa, é recusada com o motivo.
9. Rodada aberta antes não muda.
10. Parte B: "78 empregados", "em 2024", célula de tabela, os dois lados do intervalo e "treze testemunhas" são candidatos. "art. 42", "Lei 8.078/90", "doc. 3", "1." e "primeira" não são.
11. Pôr os exemplos de volta dá o texto idêntico, depois da parte A.
12. Gate verde.

**Prova com os dados reais, em cópia, sem API nem modelo local:**

- quantas menções e quantos artigos foram completados, e em quantas petições; quantas restam na lista, com todas as frases;
- **30 trocas de nome e 30 artigos completados, sorteados, com a frase inteira,** conferidos um a um. Uma lei errada para a entrega;
- o total a revisar, antes e depois;
- quantos candidatos por petição na parte B, e 30 dos novos, sorteados, com a frase;
- o custo provável e o máximo da amostra e de `tudo`, nos dois modelos.

## 8. Limites

- A sessão de construção não chama a API nem o modelo local.
- Não escrever em `~/github/pet_sint/saida`, `peticoes_para_aprovar/` nem `~/github/pet_sint_lotes`.
- Não muda o texto dos guardrails aprovados pelo responsável.
- Fora deste brief: a ficha das petições e a exportação. Nenhum outro repositório é alterado.
- O que o brief não cobre vira pendência no relatório.

## Recomendação de execução

Claude Opus 5.6, esforço alto. O erro caro é pôr a lei errada num artigo: ele passaria a ter aparência de citação conferida. Na dúvida, o programa não completa.
