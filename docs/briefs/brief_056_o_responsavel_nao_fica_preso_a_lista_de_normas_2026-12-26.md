# Brief 056: o responsável não fica preso à lista de normas

**Tipo:** fix
**Trilha:** completa. Muda `fabrica/` e `instrucoes/`, que são congelados. Entra antes do próximo ensaio.
**Depende de:** 055, entregue em `5e2c31f`
**Ramo e pasta:** `correcoes-antes-do-ensaio`, em `~/github/pet_sint_043`
**Entrega:** `scripts/entregar.sh 056`
**Quando:** já. O responsável está com uma correção parada na página.

## Objetivo

**Decisão do responsável (26/12/2026).** As listas de normas existem para impedir que a **IA** invente lei ou súmula. Elas não limitam o curador humano. O que ele escreve é gravado e vale, com qualquer norma.

Isso muda a regra 3 da seção 1 do brief 047, que aplicava a lista também ao "trecho corrigido". Para o que a IA escreve, a proibição continua igual.

**O caso real.** B07, trecho 9, elemento C12. Ele escreveu:

> Sem manifestação de vontade do autor expressa violação do inc. III do art. 39 do CDC (Lei 8.078/90); não há contratação do pacote, e sem contratação não há obrigação de pagar.

A página respondeu "Não gravei: a norma art. 39 do CDC não está na lista conferida". O dispositivo existe, está no Planalto e já consta de `normas_conferidas.csv`. A página só consultou `dados/normas/tabela_normas.json`.

## 1. O texto do responsável é sempre gravado

- Nenhuma norma impede gravar nem aplicar a versão correta, o motivo ou a resposta a uma dúvida. Vale para `gravar_decisao`, `_novidades`, `aplicar_versao`, `propagacao.causas`, `propagacao.responder`, a versão escrita nas petições da fábrica e o banco de exemplos.
- O mesmo princípio vale para as outras conferências de conteúdo, como dado que parece real e campo fora do padrão: no texto dele, viram aviso e não impedem.
- Só continua a impedir o que quebraria o arquivo: linha que o formulário não consegue guardar, ou texto que mudaria as partes da petição. A mensagem diz o que fazer.
- **O que ele digitou nunca se perde.** Se algo impedir a gravação, o texto fica guardado como rascunho e volta ao campo quando a página é reaberta.
- Depois de gravar, uma linha neutra: "Norma nova na fábrica: art. 39, III, do CDC. Vai valer para as próximas petições." Sem alerta e sem pedir confirmação.

## 2. A norma que ele usa passa a valer

Arquivo novo, só acrescentado: `saida/acervo/normas_do_responsavel.jsonl`. Recebe, ao aplicar a revisão, cada norma da versão correta, do motivo ou da resposta dele que não esteja na tabela da fábrica:

| Campo | Conteúdo |
|---|---|
| `trecho` | como ele escreveu |
| `diploma`, `artigo`, `paragrafo`, `inciso`, `alinea` | quando o leitor de citações entende |
| `origem` | `responsavel`, com o id da correção |
| `fonte` | o link oficial, ou vazio |
| `o_que_diz` | o resumo de `normas_conferidas.csv`, ou vazio |
| `data` | quando entrou |

- **O link é tarefa do programa, e não dele.** Procurar o dispositivo em `normas_conferidas.csv`; sem ele, usar o link oficial da mesma lei na tabela ou no CSV; sem nenhum, deixar vazio. Link vazio nunca impede nada. Aparece no relatório da aplicação como "sem link".
- **Vale exatamente o que ele citou.** O art. 39, III, não libera o art. 39, X, nem o art. 40. Quando ele cita o artigo sem inciso, vale o caput.
- Norma que o leitor não entende, como súmula, tema ou julgado, vale pelo texto igual.
- `citacoes.normas(arquivos)` passa a devolver a tabela da fábrica **mais** as normas do responsável. É o ponto único: todas as portas passam a aceitá-las, inclusive a conferência das petições novas e a escolha dos exemplos.
- A rodada ou o ensaio aberto usa as que valiam na abertura, gravadas com as validações.
- **Aprovar não é escrever.** Aprovar um trecho escrito pela IA não põe norma nenhuma nessa lista.
- Correção desfeita ou trocada: a norma sai se nenhuma outra correção dele a usa.

## 3. O leitor entende a ordem que ele usou

Testado em 26/12/2026 na versão `5e2c31f`: "inc. III do art. 39 do CDC" é lido como art. 39, caput, e o inciso se perde. Passar a ler:

- inciso, alínea ou parágrafo **antes** do artigo: "inc. III do art. 39", "inciso III do artigo 39", "§ 1º do art. 18", "parágrafo único do art. 42", "alínea a do inciso II do art. 5º";
- ano com dois números: "Lei 8.078/90" é a Lei 8.078/1990.

As petições da base e dos lotes são relidas em memória. Nenhuma que passava pode deixar de passar por causa do leitor novo; diferença vai ao relatório.

## 4. O que a IA pode usar ao propagar

A IA pode citar, em cada petição, só:

1. as normas da correção do responsável;
2. as que já estão no trecho ou na petição;
3. as listas que já podia usar.

- O pedido de reescrita leva essa lista, com o que cada norma diz. Nos lotes, entra a lista `normas` da ficha da petição.
- Em `instrucoes/atualizar_trecho.md`, a frase da proibição passa a: "É proibido inventar norma. Só cite lei, artigo, súmula, tema, enunciado ou julgado que esteja na correção do revisor ou na lista recebida."
- `confirmar_troca` já aceita norma da correção e não muda.
- Uma norma da correção só entra em outra petição se servir ao caso dela. Quem decide é a triagem, a reescrita e a confirmação, como hoje.

## 5. Quando o erro é a falta de norma

O motivo dele, neste caso, é uma regra geral: "Não há fundamento jurídico expresso. As normas legais que fundamentam o parágrafo devem ser explícitas". Sem um filtro, a IA leria os 2.185 trechos do elemento nos lotes.

A classificação ganha o campo `falta_de_norma`, com valor padrão falso: verdadeiro quando o erro apontado é a ausência de fundamento legal. Nesse caso, o programa escolhe os candidatos, de graça:

- só trechos do mesmo elemento, em seção sem nenhuma norma citada. Seção é o que está sob o mesmo título `##`; na base, sob o mesmo `###`;
- se outro parágrafo da mesma seção cita a norma, a seção já tem fundamento e fica fora.

**Contado em 26/12/2026 nos lotes:** 908 seções com o elemento C12, das quais **76, em 64 petições,** sem nenhuma norma. O executor confere esse número.

A triagem recebe a instrução: seção que só trata de fato, conta, bens ou consequência prática, sem tese jurídica, recebe `mantem`.

## 6. Arquivos

- `fabrica/conferencia/citacoes.py`, `fabrica/comum/formatos.py`, `fabrica/elementos.py`, `fabrica/atualizacao.py`, `fabrica/revisao_trechos.py`, `fabrica/revisao_fabrica.py`, `fabrica/propagacao.py`, `fabrica/acervo.py`, `fabrica/base.py`, `fabrica/interface/servidor.py`, `fabrica/interface/revisao.html`
- `instrucoes/atualizar_trecho.md`, `instrucoes/classificar_correcao.md`, `instrucoes/triar_trechos.md`
- os testes deles, `docs/ARQUITETURA.md`, `docs/PLAN.md` e o relatório `docs/docs/doc_056_o_responsavel_nao_fica_preso_a_lista_de_normas_<data>.md`

`dados/normas/tabela_normas.json` e `~/github/pet_sint_lotes` não mudam.

## 7. Aceite

Testes escritos antes do código, com cliente falso:

1. O texto do caso real, na B07, trecho 9: grava, aplica e entra literalmente, sem aviso que impeça.
2. O mesmo com uma súmula, uma lei e um julgado fora de todas as listas.
3. O art. 39, III, do CDC entra na lista nova com o link do Planalto, achado em `normas_conferidas.csv`. Norma sem link entra com a fonte vazia.
4. Depois disso, a IA que cita o art. 39, III, passa; a que cita o art. 39, X, ou o art. 40 não passa.
5. Fora de uma correção dele, a IA que inventa norma continua reprovada em todas as portas do brief 047. Os testes do 047 sobre texto da IA continuam iguais.
6. Aprovar um trecho não acrescenta norma.
7. As cinco formas da seção 3 e o ano com dois números são lidos certo.
8. Desfeita a única correção que a usa, a norma sai; usada em duas, fica.
9. Falha ao gravar: o texto digitado volta quando a página é reaberta.
10. `falta_de_norma` escolhe só as seções sem norma, e a base também entra.
11. Rodada aberta antes da norma nova não muda.
12. Gate verde.

**Prova com os dados reais, em cópia, sem API:** gravar e aplicar o caso real com a classificação simulada (`falta_de_norma` verdadeiro). O relatório diz quantos trechos a IA leria, na base e nos lotes, e o custo provável. A cópia é apagada no fim.

## 8. Limites

- Não chamar a API nem o modelo local.
- Não escrever em `~/github/pet_sint/saida`, `peticoes_para_aprovar/` nem `~/github/pet_sint_lotes`.
- A proibição de norma inventada **pela IA** não é afrouxada em nenhum ponto.
- O que o brief não cobre vira pendência no relatório.

## Recomendação de execução

Claude Opus 5.6, esforço alto. São dois erros caros: barrar o texto do responsável e deixar a IA citar norma que ele não citou.
