# Relatório do brief 058 — A API acha e confere, a LLM local escreve

Data: 2026-12-26. Executor: Claude Opus 5.6.

## 1. O que mudou para o responsável

- **"Aplicar revisão":** a API diz quais trechos têm o problema, 20 por pedido. A LLM local escreve o texto novo. O programa confere, e a API confere de novo, 10 trocas por pedido. Nenhum texto escrito por uma IA entra numa petição sem o `serve` da API ou a resposta do responsável.
- **O custo provável e o máximo da leitura e da conferência** aparecem antes de confirmar.
- **Correção que obriga a escolher uma lei:** a API só lê. Os trechos com o problema vão para "Casos difíceis", com o número e o custo, e nada é escrito sem o clique.
- **Casos difíceis com proposta da API:** o clique confere primeiro a proposta que já existe. A API só escreve de novo se ela não servir.
- **O resultado** diz quantos trechos a LLM local escreveu e quantos a API aceitou e recusou. Com 10 ou mais escritos e mais de 20% recusados, a página avisa e oferece mandar os recusados para a API.
- **"Vistos em outros trechos":** problema antigo, fora do trecho trocado, aparece nessa lista e não barra mais a troca.
- **"Repor o subtítulo":** botão no cartão do trecho corrigido que perdeu o subtítulo. Não chama IA e não propaga.

## 2. Prova com os dados reais, em cópia, sem API nem modelo local

Cópias de `~/github/pet_sint` e `~/github/pet_sint_lotes`, pelas rotas da página, com respostas falsas. Os custos usam as médias do registro: leitura de trechos US$ 0,0620; escrita pela API US$ 0,0540; leitura da correção US$ 0,0400. **A conferência nova nunca rodou e não tem média:** foi usada a da leitura de trechos.

| Caso | Pedidos à API | Pedidos à LLM local | Custo provável |
|---|---|---|---|
| (a) os 21 casos da K0001, se todas as propostas servirem | **3** (conferências) | 0 | **US$ 0,19** |
| (a) os 23 da aba (os 21, mais B01 e B09, trecho 10), se nenhuma servir | **29** (6 conferências e 23 escritas) | 0 | **US$ 1,61** |
| (b) art. 319, VII, do CPC no Juizado | **3** (1 leitura da correção, 1 dos trechos, 1 conferência) | **9** | **US$ 0,16** |

- **Caso (a).** Com 21 ou com 23 casos, se as propostas servirem, são 3 pedidos. Para os 21, se nenhuma servir, a mesma conta dá 27 pedidos e US$ 1,51 (calculado, não simulado). A janela mostra como máximo o limite de US$ 10,00 por envio.
- **Caso (b).** A correção foi simulada reprovando o trecho 19 da B01, com motivo e versão correta. A B01 recebe o texto do responsável; as outras 9 petições iniciais são lidas e reescritas.
- **Caso (b), resultado:** 6 mudaram (B02, B03, B05, B06, B09, B10), e 3 foram para "Casos difíceis" (B04, B07, B08). Nessas três, só tirar a citação já corta 31% a 44% das palavras do trecho, e o limite é 30%. A proposta fica pronta para aceitar.
- **Caso (b), nos lotes:** **0 trechos** com o alcance "elemento" ou "tipo de peça". Com o alcance "todas as peças", 2 trechos seriam lidos, nenhum do Juizado. Três trechos dos lotes citam "319, VII": um é de procedimento comum, e dois são do Código de Processo Penal.
- Os lotes ficaram iguais. **A prova mede quantidade, e não qualidade:** nenhuma IA foi chamada.

## 3. Decisões de construção

1. **"N trechos escritos" conta textos.** Um texto que serve a várias petições conta uma vez. Os que o programa barra antes da API entram no total e são ditos à parte. O aviso dos 20% usa só as recusas da API.
2. **A conferência é gravada inteira antes da primeira troca,** em `saida/acervo/conferencias.jsonl`. Queda no meio não a paga de novo.
3. **"Continuar" não passa do custo máximo confirmado.** Se passaria, a página manda para "Aplicar revisão", que mostra o custo de novo.
4. **A API tem até duas tentativas de escrita** num caso difícil; a segunda leva o que o programa achou. O que ela não resolve não é oferecido de novo para envio.
5. **Sem a API, a LLM local ainda lê a própria correção,** como no brief 057, com o aviso na tela. O que ela não assume mais é a leitura dos trechos.

## 4. Arquivos fora da lista do brief, e por quê

- `fabrica/revisao_fabrica.py`: a revisão das petições das rodadas usa o mesmo resultado, com a frase da LLM local e os "Vistos em outros trechos".
- `fabrica/__main__.py`: as mensagens do Terminal ainda diziam que a LLM local leria os trechos.
- `testes/apoio_local.py` e `testes/test_base.py`: a API e a LLM local falsas dos testes.
- `ESTADO_ATUAL_pet_sint.md` e `CONTEXT_pet_sint.md`: a linha do brief e o número de testes.

## 5. Testes que mudaram por causa da decisão

Os testes do 057 que esperavam a LLM local lendo e confirmando passaram ao caminho novo, com a API falsa lendo e conferindo. São de `test_propagacao_local.py`, `test_propagacao.py`, `test_atualizacao.py`, `test_norma_do_responsavel.py`, `test_revisao_trechos.py`, `test_interface.py` e `test_revisao_fabrica.py`. O arquivo do aceite, `test_api_le_e_confere.py`, foi escrito antes do código e falhou na importação, como esperado.

A revisão achou e corrigiu dois defeitos do código novo:

- uma queda na gravação de um grupo que a API não resolveu fazia o resto do grupo ser pago outra vez;
- a página ainda tinha duas frases dizendo que as petições parecidas mudam "sem custo de API".

## RELATÓRIO FINAL

- Brief executado: 058, "A API acha e confere, a LLM local escreve".
- Arquivos criados: `instrucoes/conferir_trocas.md`, `testes/test_api_le_e_confere.py` e este relatório. O brief, que não estava no git, entra nesta entrega.
- Arquivos alterados (com resumo da mudança em uma linha cada):
  - `config/config.toml`: a tarefa `conferir_trocas` e os três números do brief;
  - `fabrica/comum/formatos.py`: a conferência em grupo, o caso esgotado, a origem "subtitulo" e o custo confirmado;
  - `fabrica/propagacao.py`: quem lê, quem escreve e quem confere; os casos difíceis; a medida da LLM local;
  - `fabrica/atualizacao.py`: a petição-modelo pelo mesmo caminho e "Repor o subtítulo";
  - `fabrica/revisao_trechos.py` e `fabrica/revisao_fabrica.py`: a estimativa, o limite do "Continuar" e o resultado;
  - `fabrica/__main__.py`: as mensagens;
  - `fabrica/interface/servidor.py` e `fabrica/interface/revisao.html`: os custos, o botão do subtítulo, o aviso dos 20% e os "Vistos em outros trechos";
  - `instrucoes/local_reescrever.md`: a LLM local não escolhe lei;
  - os testes da seção 5, `testes/apoio_local.py` e `testes/test_base.py`;
  - `docs/ARQUITETURA.md`, `docs/PLAN.md`, `docs/docs/pendencias_para_o_computador.md`, `ESTADO_ATUAL_pet_sint.md` e `CONTEXT_pet_sint.md`.
- Arquivos preservados literalmente na área afetada: `fabrica/comum/porteiro_cliente.py`, `fabrica/comum/api_claude.py`, `fabrica/comum/modelo_local.py`, `scripts/comparar_triagem_local.py`, `instrucoes/triar_trechos.md`, `instrucoes/atualizar_trecho.md` e as instruções das duas perguntas; `saida/`, `peticoes_para_aprovar/` e `~/github/pet_sint_lotes`, só lidos.
- Testes rodados e resultado (com a saída colada):

```
ruff check .             All checks passed!
ruff format --check .    260 files already formatted
mypy fabrica             Success: no issues found in 49 source files
pytest testes            2276 passed em 323 s
```

  Depois dessa execução mudaram só as duas frases da página e os documentos. Os testes da página, do aceite e da revisão foram repetidos:

```
140 passed in 31.97s
```

  A página foi aberta no Chrome sem janela, com dados de teste: "Repor o subtítulo" antes e depois do clique, a janela de "Aplicar revisão" com os custos, o resultado com o aviso e os "Vistos em outros trechos", a aba "Casos difíceis" e "Mandar os recusados para a API".

  O `scripts/entregar.sh 058` roda o gate inteiro de novo antes dos commits.
- Comandos executados: as ferramentas do gate, a prova em cópia, a página no Chrome sem janela e `scripts/entregar.sh 058`. Nenhuma chamada à API nem ao modelo local.
- Lista de arquivos para `git add` e texto do commit:

```
CONTEXT_pet_sint.md
ESTADO_ATUAL_pet_sint.md
config/config.toml
docs/ARQUITETURA.md
docs/PLAN.md
docs/briefs/brief_058_api_le_e_confere_llm_local_escreve_2026-12-26.md
docs/docs/doc_058_api_le_e_confere_llm_local_escreve_2026-12-26.md
docs/docs/pendencias_para_o_computador.md
fabrica/__main__.py
fabrica/atualizacao.py
fabrica/comum/formatos.py
fabrica/interface/revisao.html
fabrica/interface/servidor.py
fabrica/propagacao.py
fabrica/revisao_fabrica.py
fabrica/revisao_trechos.py
instrucoes/conferir_trocas.md
instrucoes/local_reescrever.md
testes/apoio_local.py
testes/test_api_le_e_confere.py
testes/test_atualizacao.py
testes/test_base.py
testes/test_interface.py
testes/test_norma_do_responsavel.py
testes/test_propagacao.py
testes/test_propagacao_local.py
testes/test_revisao_fabrica.py
testes/test_revisao_trechos.py

Brief 058: a API acha e confere, a LLM local escreve

A API diz quais trechos têm o problema e confere as trocas em grupos de
10; a LLM local só escreve o texto novo. A correção que obriga a escolher
uma norma espera o clique do responsável. Problema antigo em outro trecho
não barra mais a troca, e o cartão ganha o botão que repõe o subtítulo.

Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>
```

- Pendências e decisões que ficaram abertas:
  1. **Do responsável: o limite de 30% de palavras retiradas** barra trechos curtos quando a correção é justamente tirar uma citação (3 das 9 no caso (b)). O brief não trata disso, e o limite não foi mudado. Eles esperam em "Casos difíceis", com a proposta pronta para aceitar.
  2. **O custo da conferência nova** é estimado pela média da leitura de trechos até a primeira conferência de verdade.
  3. **O custo no resultado da aplicação** não soma a leitura das correções novas, feita antes da confirmação. Já era assim desde o brief 054.
  4. **Caso difícil cujo trecho outra correção já mudou** continua na aba até "Deixar como está". Ele não é enviado nem cobrado. Já era assim no brief 057.
  5. **Sem uso, mas não apagados,** porque estão em arquivos fora da lista do brief: `instrucoes/confirmar_troca.md`, `instrucoes/local_confirmar.md`, as tarefas e os formatos deles, `acervo.previa` e `base.custo_de_conferir`.
- Resumo, Doing, Backlog e Done do `docs/PLAN.md` atualizados: sim, só o Done.
