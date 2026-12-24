# Brief 046 — A página de correção abre as petições da fábrica

- Situação: escrito em 24/12/2026, a pedido do responsável ("não quero corrigir no terminal; quero usar a página html de correção").
- Fase: correções antes do próximo ensaio, junto com o 045. Os dois são independentes; este pode vir primeiro.
- Objetivo: toda resposta do responsável passa a ser dada na página de revisão, também a do ensaio e a da rodada. O que ele corrige ali vale para as próximas petições da fábrica. Cinco defeitos achados no ensaio `e02` são corrigidos.
- Quem executa: o Claude Code, na cópia `~/github/pet_sint_043`, ramo `correcoes-antes-do-ensaio`.
- Seções a ler: `docs/ARQUITETURA.md` §4, §5.4, §5.5, §5.7, §5.9, §5.12.1, §5.12.7, §7.6 a §7.8, §8 e Anexos D e E; os briefs 020, 035, 036, 043 e 044, com os relatórios; `AGENTS_pet_sint.md` §3, §4, §6 e §8.
- Arquivos que pode criar: `fabrica/revisao_fabrica.py`; `testes/test_revisao_fabrica.py`; o relatório `docs/docs/doc_046_pagina_de_correcao_das_peticoes_da_fabrica_<AAAA-MM-DD>.md`.
- Arquivos que pode alterar:
  - `fabrica/interface/servidor.py` e `fabrica/interface/revisao.html` (partes a e b);
  - `fabrica/revisao.py`, `fabrica/revisao_trechos.py`, `fabrica/atualizacao.py`, `fabrica/pendencia.py`, `fabrica/elementos.py` e `fabrica/enderecamento.py`, só para aceitar as petições da fábrica;
  - `fabrica/redacao.py`, `fabrica/fichas.py`, `fabrica/conferencia/regras.py` e `fabrica/conferencia/dados_reais.py` (partes c e d);
  - `fabrica/__main__.py`, só `comando_revisar` e a mensagem de comando ocupado;
  - `fabrica/comum/formatos.py`, só os formatos citados aqui;
  - `instrucoes/redacao.md`, `instrucoes/ficha.md` e `dados/conferencia/lista_conferencia.json`, só as frases das partes c e d;
  - os testes desses módulos e o apoio deles;
  - `docs/ARQUITETURA.md`, `docs/roteiros/roteiro_ensaio_2026-11-21.md`, `LEIA-ME.md`, `ESTADO_ATUAL_pet_sint.md` e `CONTEXT_pet_sint.md`.
- Arquivos que não pode tocar: `fabrica/estado.py` e `fabrica/comum/modelo_local.py` (são do 045); `config/`; o resto de `dados/` e de `instrucoes/`; `saida/` e `peticoes_para_aprovar/`; briefs e relatórios anteriores; `~/github/pet_sint` (só leitura) e qualquer outro repositório.
- Teste de aceite: os da seção "Testes de aceite", escritos **antes** do código, com dados falsos e pasta temporária.
- Critério de conclusão: testes passando, gate verde, também na cópia só com os arquivos do git, e entrega por `scripts/entregar.sh 046`.
- Fora do escopo: mudar o layout da página, salvo a parte e; rodar comando da fábrica, a API ou o modelo local; mudar o texto de uma petição da fábrica já escrita; trocar os documentos fictícios (CPF, CNPJ, CEP) por campos; abrir ensaio ou rodada.
- Depende de: 044.

---

**Ensaio novo.** Este brief muda código, dados e instruções. Quando chegar a `~/github/pet_sint`, o ensaio `e02` para de avançar (ARQUITETURA 5.12.1). É esperado: as petições dele continuam na página, e as correções feitas nelas valem para o ensaio seguinte.

## Decisões

1. A página é a mesma: mesmos cartões, botões, filtros, cores e quadros. Só entram rodadas novas no seletor.
2. O texto de uma petição da fábrica nunca muda depois de escrito, porque o teste dos conferentes mede esse texto. A correção vale para as petições **seguintes** e, como hoje, para as petições-modelo.
3. O Terminal deixa de ser o caminho das respostas. As perguntas antigas ficam só em `revisar --terminal`.

## Parte a — A página abre as rodadas da fábrica

1. `revisar --rodada` aceita também `eNN` (ensaio) e `rNN` (rodada). `revisar` sem nada abre a página na rodada mais recente com algo a revisar; sem nenhuma, na mais recente. `revisar --resumo` não muda. `revisar --terminal` faz o que `revisar` sem argumento faz hoje.
2. Ao abrir, a página prepara o formulário de cada petição que falta, em `peticoes_para_aprovar/<rodada>/<peça>_revisao.md`, no formato de hoje. Formulário que existe nunca é regravado por cima de uma decisão.
3. Que petições entram, e em que versão:

| Rodada | Versão mostrada |
|---|---|
| Ensaio | A última: a aprovada ou, se foi descartada, a da última tentativa. Só depois do veredito final da fábrica |
| Rodada | A primeira, sem mostrar o veredito da fábrica, como o cartão de hoje. Depois de respondida, se a aprovada for a segunda ou a terceira, ela entra como outra petição da lista, "leitura de publicação" |

4. **Trechos:** cada bloco `##` da petição é um trecho, com o título do bloco. O elemento é o primeiro código do bloco em `dados/elementos/mapa_tipos.json`; o bloco sem código fica `sem_codigo`. A linha de marca de documento sintético não é trecho. Identificador do trecho: `<peça>_v<k>_<bloco>`.
5. **Cartões gerais,** iguais aos dos trechos, depois do último bloco:

| Cartão | Rodadas | Texto mostrado | Aprovar | Reprovar (o motivo é obrigatório) |
|---|---|---|---|---|
| Formato da petição | ensaio | Os blocos presentes e o resultado da conferência de estrutura | Formato certo | Formato errado; o motivo diz o quê |
| Dado que pareça real | ensaio e rodada | O resultado do programa de dados reais | Nenhum | Há; o motivo traz o trecho |
| Caso fictício | rodada | Os fatos, os valores e, nos embargos, a decisão com o defeito destacado | Ficha aprovada | Ficha reprovada |
| Citações | rodada | As citações que o programa reconheceu | Nenhuma ficou de fora | O motivo lista as que ficaram, separadas por ponto e vírgula |

6. **Amostras de cópias com erro:** cada amostra é um item da lista, à esquerda. Cada cópia da primeira amostra tem dois cartões, "O erro existe?" e "É o erro do gabarito?" (este só conta se o primeiro foi aprovado); na das descartadas, um: "O erro pedido existe?". O texto é o do cartão de hoje. Aprovar é sim, Reprovar é não, e aqui o motivo não é exigido.
7. **O que está a revisar,** pela função do 044: os grupos `formal`, `repetido` e `proprio` valem para os trechos da fábrica, junto com as aprovações das petições-modelo do mesmo tipo. Os cartões gerais e os das amostras estão sempre a revisar até a decisão.
8. Nas petições da fábrica não aparecem "Trocar variante" nem "Este elemento tem tipos diferentes".
9. Com a página aberta, outro comando da fábrica passa a responder: `a página de revisão está aberta: feche-a com Control+C na janela do Terminal em que ela roda, e rode de novo.` Para os outros comandos, a frase de hoje.

## Parte b — O que "Aplicar revisão" faz numa rodada da fábrica

A estimativa, o código da estimativa, o botão "Retomar" e o andamento são os de hoje.

1. **Motivo:** é classificado como hoje (`classificar_correcao`) e vira correção em `saida/correcoes/correcoes.jsonl`, com a petição da fábrica como origem. A partir daí, o caminho é o de hoje: o agente olha as petições-modelo e atualiza as que violam a regra.
2. **Versão correta:** entra no banco de exemplos, com origem `pessoa` e já aprovada, no elemento do trecho e no tipo da petição, e se propaga às petições-modelo como hoje. O texto da petição da fábrica não muda. No trecho `sem_codigo`, ela fica só no formulário, com aviso.
3. **Aprovação:** conta para a pendência e para a resposta do item 4. Não entra no banco.
4. **Resposta do cartão:** quando a petição não tem mais nada a revisar, a aplicação grava `saida/cartoes/<id>_respostas.json`, no formato de hoje e uma vez só. As etapas seguintes da fábrica leem esse arquivo sem mudança:
   - ensaio: `formato_certo` e `formato_errado` saem do cartão "Formato"; `dado_real` e o trecho, do cartão próprio. Trecho reprovado por conteúdo não reprova o formato;
   - rodada: `veredito_ficha` e `citacoes_nao_resolvidas` saem dos cartões gerais; `veredito_peca` é "aprovada" se nenhum trecho foi reprovado;
   - leitura de publicação e amostras: pelos cartões correspondentes. A concordância e a segunda etapa são geradas como hoje.
5. Os motivos escritos nos cartões gerais (parte a, item 5) e nos das amostras (parte a, item 6) não passam pela IA e não viram correção.
6. Respondida a petição, mudar uma decisão dela na página é recusado, com a frase `esta petição já foi respondida; a resposta não muda`. É a regra de hoje.
7. O texto "O que o agente vai fazer", nas petições da fábrica, passa a ser:
   - só motivo: `• O motivo vira regra fixa (guardrail).\n• As próximas petições da fábrica já são escritas com ela.\n• O agente revisa as petições-modelo parecidas.`
   - só versão correta: `• A versão vira modelo para as próximas petições.\n• O agente confere se ela serve às petições-modelo parecidas.\n• O texto desta petição não muda.`
   - os dois: as linhas dos dois, sem repetir.

## Parte c — A fábrica passa a escrever com as validações do responsável

Hoje só as petições-modelo usam as correções e o banco. A fábrica passa a usar também.

1. **Ao abrir ensaio ou rodada,** o programa grava em `saida/preparacao/<rodada>_validacoes.json` os ids das correções e dos exemplos que vão valer, por tipo de peça. A rodada inteira usa essa lista, para nada mudar no meio. Rodada sem o arquivo (as antigas) segue sem validações.
2. **No pedido de redação,** depois da estrutura:
   - `## Correções do revisor`: as do alcance do tipo, dos tipos `orientacao_ao_redator` e `pergunta_ao_conferente`;
   - `## Modelos aprovados pelo revisor`: no máximo um exemplo por elemento do tipo, só dos **aprovados pelo responsável** e na ordem de escolha do banco.
3. **Frase nova em `instrucoes/redacao.md`:** `Os modelos aprovados mostram a forma e a linguagem que o revisor quer. Não copie deles fatos, valores, datas, nomes nem números: esses vêm só da ficha. As correções do revisor são obrigatórias.`
4. **Na conferência por programa,** as correções do tipo regra do programa são aplicadas a cada bloco pelo elemento dele. A violação entra como divergência do item `estrutura`, com a regra `correção do revisor K0000` (o id dela), e a petição é refeita com esse motivo.
5. A pergunta ao conferente não vira item novo da lista do Haiku neste brief, porque mudaria a medição. Fica registrada como pendência.

## Parte d — Defeitos vistos no ensaio `e02`

1. **Endereçamento.** Saiu "EXCELENTÍSSIMO SENHOR DOUTOR JUIZ" na manifestação e "AO JUIZADO ESPECIAL CÍVEL DA COMARCA DE RECIFE – PE" na inicial. O programa passa a escrever o bloco: ao receber a redação, troca o conteúdo de "Endereçamento" pela fórmula do **rito da ficha**, usando os textos que já estão em `dados/base/enderecamentos.json`:
   - juizado: `AO JUÍZO DO ___ JUIZADO ESPECIAL CÍVEL DA COMARCA DE [CIDADE/UF]`;
   - procedimento comum: `AO JUÍZO DA ___ VARA CÍVEL DA COMARCA DE [CIDADE/UF]`.

   Com o bloco igual à fórmula, juízo e comarca tirados dele não são comparados com a ficha. Com o bloco diferente, a comparação de hoje continua e reprova, para que as cópias com juízo trocado sigam sendo pegas. Em `lista_conferencia.json`, a pergunta de competência ganha: `As lacunas ___ e [CIDADE/UF] do endereçamento são campos a preencher e não são erro.`
2. **Conta que não cabe no tempo.** Na inicial, R$ 2.848,50 são 15 mensalidades de R$ 189,90, "cobradas" entre 15/03/2025 e 10/04/2025. Nenhum conferente percebeu.
   - Em `Valor`, o campo opcional `repeticao`: `valor_unitario` (id), `quantidade`, `primeira` e `ultima` (datas), com intervalo mensal. Padrão vazio, para os arquivos antigos.
   - `instrucoes/ficha.md` ganha: `Valor que soma cobranças mensais leva repeticao: o id da mensalidade, quantas foram, a data da primeira e a da última. A quantidade tem de caber entre as duas datas, uma por mês, e a última não pode ser posterior ao fato que usa o valor.`
   - `fichas.py` reprova a ficha quando: o valor não é a mensalidade vezes a quantidade; a quantidade não é o número de meses de `primeira` a `ultima`, contando as duas; `ultima` é posterior à data do fato que usa o valor ou ao ajuizamento; ou falta `repeticao` num valor que é múltiplo inteiro, de 2 para cima, de outro cuja descrição tem "mensal", salvo o dobro de um valor que já a traz (repetição do indébito).
   - A pergunta de coerência de `lista_conferencia.json` ganha: `As contas e as datas fecham: um total de cobranças repetidas cabe no período narrado?`
3. **Omissão parcial nos embargos.** A primeira ficha foi recusada porque a menção não estava na decisão; a segunda, porque a menção repetia 0 das 4 palavras próprias da âncora, e o mínimo era 2. A instrução não diz essa segunda regra. Em `instrucoes/ficha.md`, no item da omissão parcial, trocar "como na omissão total, e mais" por texto que diga: a âncora é um trecho literal do argumento; o `trecho_mencao`, copiado letra por letra da decisão, repete **pelo menos metade** das palavras próprias do trecho da âncora; essas palavras quase não aparecem no resto da decisão. Um exemplo curto, inventado, que passe em `conferir_ancora` (o teste confere o exemplo). A regra do programa não muda.
4. **Local e data repetidos** no fim da manifestação. `instrucoes/redacao.md` ganha: `Local, data, nome e OAB do advogado aparecem uma vez só, no bloco Encerramento.` O programa reprova, no item `estrutura`, a linha de local e data que apareça mais de uma vez ou fora do Encerramento.
5. **Nome da ação lido como nome de pessoa.** "AÇÃO DE REPETIÇÃO DE INDÉBITO C/C INDENIZAÇÃO POR DANO MORAL" foi tomado por dado real e custou uma refação. Em `dados_reais.py`, a linha em maiúsculas que começa por "AÇÃO" é o nome da ação e fica fora da busca de nomes. As outras buscas (documento, telefone, endereço) continuam nela.

## Parte e — Filtro inicial e botão Aprovar (pedido do responsável de 24/12/2026, com o brief já em execução)

1. A página abre no filtro "A revisar", não em "Todos", em qualquer rodada.
2. O trecho que não está a revisar e não tem decisão do responsável (por exemplo, "Já validado na B01") não mostra o botão Aprovar. Continua só o Reprovar, para o caso de ele discordar.
3. No filtro "A revisar" sem nenhum trecho, a mensagem é "Nada a revisar nesta petição."

Nada mais muda no layout. Se um teste do 044 exigir o contrário, só esse teste é ajustado, com registro no relatório.

## Testes de aceite

1. `revisar --rodada e01`, com dados falsos, abre a página: petições certas, última versão, trechos por bloco e os dois cartões gerais. Sem veredito final, a petição não aparece.
2. Rodada: primeira versão, sem o veredito da fábrica em nenhuma resposta das rotas; a leitura de publicação só entra depois da resposta.
3. Reabrir a página não apaga nem altera decisão gravada.
4. Bloco formal sem decisão não conta como a revisar; bloco igual a um aprovado numa petição-modelo mostra "Já validado na B01 (b01)"; os cartões gerais contam até a decisão.
5. Motivo numa petição da fábrica: gera a correção, propaga às petições-modelo e deixa o arquivo da petição da fábrica idêntico, byte a byte.
6. Versão correta: entra no banco como `pessoa`, aprovada; no `sem_codigo`, não entra e avisa.
7. A resposta do cartão só é gravada sem nada a revisar, uma vez só, e é igual à que as perguntas do Terminal gravariam. Um caso para cada um dos cinco tipos de cartão.
8. `ensaio --fechar` e o sorteio das amostras aceitam as respostas gravadas pela página, sem mudança neles.
9. Trecho reprovado por conteúdo no ensaio: `formato_certo` continua verdadeiro.
10. Mudar decisão de petição respondida é recusado.
11. Interrupção em cada gravação da aplicação, e retomada: mesmo resultado, sem segundo pedido à API.
12. Ao abrir ensaio, a lista de validações é gravada; uma correção criada depois não entra nos pedidos dessa rodada; rodada antiga, sem o arquivo, produz o mesmo pedido de hoje.
13. Pedido de redação: correções e modelos do tipo, no máximo um por elemento, nenhum que não tenha sido aprovado pelo responsável.
14. Regra do programa violada na petição da fábrica: reprova com o id da correção.
15. Endereçamento: trocado pelo programa nos dois ritos; aprovado com a fórmula; cópia com juízo trocado reprovada.
16. Ficha com 15 mensalidades em menos de um mês: recusada, com e sem `repeticao`. Com 15 meses de intervalo: aceita. O dobro da repetição: aceito.
17. O exemplo de omissão parcial da instrução passa em `conferir_ancora`.
18. Local e data duas vezes: reprova. Uma vez, no Encerramento: passa.
19. O nome da ação do item d.5 não é dado real; um nome de pessoa na linha seguinte continua sendo.
20. Página: `revisar` com outro comando rodando, e outro comando com a página aberta, mostram as frases certas.
21. O layout da página não muda: os testes de estrutura do 044 passam sem alteração, salvo o que a parte e contrariar.
22. A página abre no filtro "A revisar", e trocar de rodada volta a ele.
23. O trecho sem decisão e que não está a revisar não tem o botão Aprovar e tem o Reprovar; o trecho a revisar tem os dois; o aprovado e o reprovado continuam com os de hoje.
24. No filtro "A revisar" vazio, a mensagem é "Nada a revisar nesta petição."; nos outros filtros, a de hoje.

## Divergências com o plano v15

O executor registra no relatório: a redação da fábrica passa a receber correções e modelos aprovados; o endereçamento passa a ser escrito pelo programa. As linhas entram no arquivo de divergências pelo Project.

## Para o responsável, depois da entrega

1. Trazer o código a `~/github/pet_sint`, com a página fechada.
2. `uv run python -m fabrica revisar --rodada e02`: ler e corrigir as petições do ensaio na página, e aplicar.
3. Decidido o 045, abrir o ensaio novo.

## Recomendação de execução

Claude Opus 5.6, esforço alto. O erro caro é perder uma decisão do responsável ou mostrar a ele, numa rodada, o veredito que o teste exige esconder.
