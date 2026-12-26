# Brief 057: a LLM local propaga as correções; os casos difíceis são separados

**Tipo:** feat
**Trilha:** completa. Muda `fabrica/`, `instrucoes/` e `config/`, que são congelados. Entra antes do próximo ensaio.
**Depende de:** 056, entregue em `d5ac727`
**Ramo e pasta:** `correcoes-antes-do-ensaio`, em `~/github/pet_sint_043`
**Entrega:** `scripts/entregar.sh 057`

## Objetivo

**Decisão do responsável (26/12/2026).** Levar a correção humana às outras petições é trabalho de volume, e não de qualidade. Não é tarefa para a API, que deve gerar material novo. Os casos difíceis são separados, e ele escolhe se os resolve ou se os manda para a API.

| Trabalho | Quem faz | Custo |
|---|---|---|
| Entender a correção: uma leitura por correção | API | centavos |
| Texto igual e troca de forma | programa | nenhum |
| Achar e reescrever os trechos com o mesmo erro | LLM local | nenhum |
| Casos difíceis | o responsável, ou a API se ele mandar | mostrado antes |
| Petição nova | API | como hoje |

**Regra.** "Aplicar revisão" nunca manda trecho das outras petições para a API. Só o botão da seção 4 manda.

## 1. O risco conhecido

Na medição de 24/12/2026, o `gemma4:26b-mlx` respondeu `passa` em 35 itens de 35 e deixou passar um erro claro. Ele tende a dizer que está tudo certo. Na propagação, isso quer dizer trecho errado que fica como estava. Por isso:

- a mesma pergunta é feita dos dois lados (seção 2);
- quem decide que um caso é difícil é o **programa**, por regra, e não o modelo;
- a qualidade é medida contra a API (seção 6).

## 2. O caminho de cada trecho

As camadas sem IA e a escolha dos candidatos não mudam, inclusive `falta_de_norma`. A triagem, a reescrita e a confirmação passam para o modelo do `[modelo_local]`, um trecho por pedido. O texto idêntico continua a ser tratado uma vez só.

1. **Duas perguntas, em pedidos separados.** "Este trecho tem o problema que o revisor apontou?" e "Este trecho já atende ao que o revisor pediu?". No formato, o `porque` vem **antes** da resposta. "Tem" com "não atende" quer dizer muda. "Não tem" com "atende" quer dizer mantém. O resto é difícil.
2. **Reescrita,** com a petição inteira, a ficha e a lista de normas que podem ser citadas, com o que cada uma diz.
3. **Confirmação,** em pedido separado, com o trecho antigo, o novo e a petição.
4. **Conferência do programa,** a de hoje.

**É difícil, e nada muda na petição, quando:**

- as duas perguntas não combinam, ou o modelo pede para ver mais;
- a confirmação responde `nao_serve`;
- o programa reprova o trecho novo;
- o trecho novo traz norma que não está na correção, no texto da petição nem na ficha dela;
- a reescrita mexeu além do necessário: mais de 30% das palavras do trecho antigo sumiram (`fracao_maxima_removida = 0.30`, no `config.toml`);
- a resposta veio fora do formato duas vezes, ou o pedido não cabe na janela do modelo.

As petições-modelo seguem o mesmo caminho e continuam a aparecer em "Atualizados pelo agente".

## 3. A vez do modelo

- Todo pedido acontece dentro de `ModeloLocal.vez()`. `modelo_local.py` ganha um método geral, que valida o formato pedido; `conferir` passa a usá-lo e não muda por fora.
- Uma vez por lote. Se o porteiro pedir a vez de volta, o lote fecha, a vez é devolvida e o que falta volta à fila.
- Sem a vez, nada vai para a API. A página diz: "A LLM local está ocupada com outro projeto. Faltam N trechos. Clique em Continuar mais tarde." O que já foi feito fica guardado.
- A página mostra o andamento: "37 de 88 trechos". Fechar a página para o trabalho sem perder nada.
- Chamadas no registro com custo zero e o nome da tarefa.

## 4. Casos difíceis

A aba "Dúvidas" passa a se chamar **"Casos difíceis"**. Textos iguais aparecem uma vez. Cada caso mostra o trecho, a proposta da LLM local, se houver, e o motivo em uma linha.

- **O responsável resolve:** deixar como está, aceitar a proposta ou escrever o texto.
- **Ou manda para a API:** seleciona um, vários ou todos e clica em "Mandar para a API". A página mostra a quantidade e o custo, provável e máximo, e espera a confirmação. Usa os pedidos à API que já existem, com o limite de US$ 10,00.
- Sem o clique, o caso fica guardado. Não entra no número "a revisar" e não impede nada.

## 5. Entender a correção

- `classificar_correcao` continua na API: uma chamada por correção. A de 26/12/2026 custou US$ 0,04.
- Sem crédito, sem chave ou com recusa da API, a LLM local faz essa leitura, e a página avisa: "Regra lida pela LLM local. Confira o texto dela antes de confirmar."
- Campo novo, `normas_proibidas`: as normas que o motivo diz para **não** usar. Elas não entram em `normas_do_responsavel.jsonl`. Hoje, "não cite o art. X" libera o art. X.

## 6. A medição

Programa novo, `scripts/comparar_triagem_local.py`, rodado pelo responsável. Lê as decisões que a API já deixou em `saida/acervo/` para uma correção, pede as mesmas à LLM local e grava a comparação em `saida/medicoes/`. Não muda nenhuma petição e não chama a API.

O relatório diz, em português simples: em quantos trechos as duas concordaram; quantos a API mudou e a local deixou passar, com o texto; quantos a local mandou para os casos difíceis; e o tempo.

**Critério:** dos trechos que a API mudou, a local tem de mudar ou separar como difícil pelo menos 90%. Abaixo disso, o relatório diz que a LLM local ainda não serve para essa etapa, e a página mostra o aviso ao aplicar. Sem decisões da API para comparar, o programa diz isso e termina.

## 7. A página: o que confundiu o responsável

1. **Depois de salvar, o texto errado continuava em destaque.** Com correção salva e não aplicada, o cartão mostra primeiro a versão correta, com o rótulo "Sua correção, ainda não aplicada", e embaixo o texto atual, em cinza, com o rótulo "Texto atual da petição. Muda quando você clicar em Aplicar revisão".
2. **Subtítulo perdido.** Se o trecho começa com `###` e a versão correta não, a página avisa ao salvar e oferece o botão "Manter o subtítulo", que o põe no começo do campo. Não impede salvar.
3. **O campo "Versão correta"** cresce até mostrar o texto inteiro.
4. **A palavra "null"** no quadro "Mesmo trecho nas outras petições" some.
5. O texto "O que o agente vai fazer" passa a dizer quem faz o quê, como na tabela do objetivo.

## 8. Arquivos

- Novos: `scripts/comparar_triagem_local.py`, `instrucoes/local_tem_o_problema.md`, `instrucoes/local_ja_atende.md`, `instrucoes/local_reescrever.md`, `instrucoes/local_confirmar.md`, `testes/test_propagacao_local.py`
- Alterados: `fabrica/comum/modelo_local.py`, `fabrica/comum/formatos.py`, `fabrica/comum/config.py`, `fabrica/propagacao.py`, `fabrica/atualizacao.py`, `fabrica/revisao_trechos.py`, `fabrica/revisao_fabrica.py`, `fabrica/interface/servidor.py`, `fabrica/interface/revisao.html`, `config/config.toml`, `instrucoes/classificar_correcao.md` e os testes deles
- Documentos: `docs/ARQUITETURA.md`, `docs/PLAN.md`, `docs/docs/pendencias_para_o_computador.md` e o relatório `docs/docs/doc_057_propagacao_pela_llm_local_e_casos_dificeis_<data>.md`

As instruções novas para o modelo local são curtas, com uma tarefa cada, e partem das de hoje: `triar_trechos`, `atualizar_trecho` e `confirmar_troca`.

## 9. Aceite

Testes escritos antes do código, com API e modelo falsos:

1. Aplicar uma correção com 88 candidatos: nenhuma chamada à API além da leitura da correção.
2. As quatro combinações das duas perguntas.
3. Cada condição da seção 2 leva a "difícil", sem mudar a petição.
4. Norma inventada pela LLM local é barrada em todas as portas.
5. Sem a vez do porteiro: nada é enviado, nada vai para a API, e "Continuar" termina o trabalho.
6. Vez pedida de volta no meio e queda no meio: nada é repetido nem perdido.
7. "Mandar para a API" envia só os selecionados, depois da confirmação, e respeita o limite.
8. Sem crédito, a leitura da correção é feita pela LLM local, com o aviso.
9. Norma em `normas_proibidas` não entra na lista.
10. Os cinco pontos da seção 7.
11. Decisões da API já gravadas antes deste brief continuam valendo e não são pedidas de novo.
12. O programa de comparação não muda petição nenhuma.
13. Gate verde.

**Prova com os dados reais, em cópia, sem API nem modelo local:** a correção da B07, trecho 9, com o modelo falso. O relatório diz quantos pedidos iriam para a LLM local e quantos para a API.

## 10. Limites

- A sessão de construção não chama a API nem o modelo local. Quem roda a comparação é o responsável.
- Não escrever em `~/github/pet_sint/saida`, `peticoes_para_aprovar/` nem `~/github/pet_sint_lotes`.
- O porteiro e os outros projetos não mudam.
- O que o brief não cobre vira pendência no relatório.

## Recomendação de execução

Claude Opus 5.6, esforço alto. O erro caro é a LLM local mudar, sem aviso, um trecho que pedia decisão jurídica.
