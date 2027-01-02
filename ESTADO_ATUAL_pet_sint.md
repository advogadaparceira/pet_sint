# ESTADO ATUAL — pet_sint (Petições Sintéticas)

**Nome do arquivo:** `ESTADO_ATUAL_pet_sint.md`.

**Versão:** 13 · **Data:** 2026-12-24 · **Medido em:** a data de cada linha; o gate, em 2026-12-24

Situação de hoje. Cada versão nova substitui esta; as anteriores ficam no histórico do git. Todo número vem com a data da medição. Substitui, desde o brief 030, as seções vivas de `docs/PLAN.md`, que fica no lugar só porque testes e briefs antigos o citam. O histórico dos briefs está em `CONTEXT_pet_sint.md`.

## 1. O que o software faz

A fábrica (`python -m fabrica`) gera petições fictícias do direito brasileiro, de três tipos (petição inicial em juizado especial cível, embargos de declaração e manifestação sobre aviso de recebimento negativo), com dados inventados e a marca "DOCUMENTO SINTÉTICO — FICTÍCIO". Cada peça vai da ficha à redação e à conferência por modelos (Haiku, Sonnet, Opus e o `gemma4:26b-mlx` local), e o responsável, advogado, lê às cegas a primeira versão. O MVP mede se a conferência pega erros plantados (critério central: 80%, com limite inferior de Wilson de 65%).

## 2. O que existe

| Peça | Onde está | Estado | Medição |
|---|---|---|---|
| Fábrica, com os comandos `preparar`, `ensaio`, `fichas`, `avancar`, `revisar`, `erros`, `testar`, `publicar`, `relatorio` | `fabrica/` (ponto de entrada `fabrica/__main__.py`) | Ensaio `e01` rodado em 2026-11-28: 42 chamadas, US$ 0,67; as três peças descartadas na terceira versão, sobretudo pelas regras de comparação de forma (`saida/conferencias/e01_*_v3.json`, no Mac) | 47 arquivos de código no mypy (2026-12-24, brief 045). Ensaio `e02` aberto, com duas das três petições já com veredito final (2026-12-24) |
| Base de petições-modelo: comando `base`, fora da esteira | `fabrica/base.py`, `dados/base/`, `instrucoes/base_*.md` | Construído no brief 032; catálogo de elementos e banco de exemplos no brief 033; `--refazer` e pasta de aprovação no brief 035; endereçamento fixo por tipo no brief 043; rodada `b01` completa no Mac, com o código do brief 042 | 20 casos, 20 aprovadas; US$ 10,54 na rodada (2026-12-24, 4h25) |
| Revisão por trechos e correções do revisor: comando `revisao` | `fabrica/revisao_trechos.py`; `peticoes_para_aprovar/` e `saida/correcoes/` (fora do git) | Construído no brief 035; revisão da `b01` começada pelo responsável, no Mac | 20 petições, 328 trechos nos formulários, 23 com decisão, 22 da B01 e 1 da B02; a revisar, pela regra do brief 044, 76 (2026-12-24, 4h34); no banco, 22 aprovações e 1 reprovação (2026-12-24, 4h25) |
| Sugestões de elemento validadas pelo responsável: `elementos --sugerir` e o filtro da página | `fabrica/sugestao_elemento.py`; `saida/elementos/` (fora do git) | Construído no brief 037; em uso na `b01` | 3 sugestões aprovadas, 14 trechos ligados a um elemento (2026-12-24, 4h25) |
| Página de revisão e atualização por trecho: `revisar` | `fabrica/interface/`, `fabrica/atualizacao.py`, `fabrica/pendencia.py`, `fabrica/revisao_fabrica.py`; versões em `saida/base/<rodada>/versoes/` | Construída no brief 036; uma aplicação feita na `b01`; desde o brief 044, os números contam só o que falta o responsável ler; desde o 046, abre também o ensaio e a rodada | versões `B01_r2` e `B11_r2`; dos trechos olhados pelo agente, 1 atualizado e 1 a revisar (2026-12-24, 4h25) |
| Correção no banco inteiro: petições-modelo, lotes e rodadas aprovadas | `fabrica/acervo.py`, `fabrica/propagacao.py`, `dados/acervo/`; versões em `saida/acervo/` (fora do git) | Construída no brief 054; desde o 058, a API lê e confere, a LLM local escreve, e o que não serve vai para "Casos difíceis"; já usada pelo responsável com a correção K0001, no código do 057 | Prova em cópia dos dados reais, sem API (2026-12-26): 1.486 petições dos lotes lidas, 1.135 com versão nova, 1.195 trocas de `___` por `[Nº]`; originais iguais |
| Guardrails: as regras que valem para as próximas petições | `fabrica/guardrails.py`; decisões em `saida/correcoes/guardrails.jsonl` (fora do git) | Construído no brief 059; a regra só vale depois de aprovada na página; K0001 e K0002 esperam a decisão do responsável | Prova em cópia dos dados reais, sem API (2026-12-27): 2 regras esperando; correção só na B07, e nenhuma das outras 1.505 petições mudou |
| Lei com o número em toda citação | `fabrica/conferencia/citacao_completa.py`, `dados/normas/nomes_das_leis.json`; regra `F0002` | Construído no brief 061; nas petições novas já vale; no banco, espera o clique do responsável | Prova em cópia dos dados reais, sem IA (2026-12-27): 7.274 nomes e 521 artigos completados em 1.274 petições; 26 citações na lista, e só 1 depois do brief 062; total a revisar igual |
| Conserto dos erros confirmados nos lotes | `conserto/`; causa `P0001`; resultado em `saida/conserto/` e `saida/acervo/` (fora do git) | Construído no brief 062; nunca rodou com a API; espera o responsável rodar `conserto teste` | Prova em cópia dos dados reais, com API falsa (2026-12-31): 327 problemas em 291 petições; 145 consertadas e desfeitas, e as 1.506 voltaram idênticas |
| Lista de componentes para o pandora_96 | `exportacao/`; resultado em `saida/exportacoes/` (fora do git) | Construído no brief 050; desde o 051, com 16 endereços a mais; desde o 063, com 37 textos corrigidos e a leitura das páginas consertada; a versão 7.1 saiu com 29 campos vazios, e espera o responsável conferir de novo e gerar a 7.2 | Prova em cópia dos dados reais, sem internet (2026-12-31): 216 elementos, 22 modelos; com as páginas oficiais baixadas nesse dia, 693 normas confirmadas de 693 e nenhum campo vazio |
| Componentes, parágrafos e classificação para o pandora_96 | `exportacao/`; respostas em `saida/exportacoes/classificacao/` (fora do git) | Construído no brief 051; nunca rodou com o modelo de verdade; espera a amostra | Prova em cópia dos dados reais, com modelo falso (2026-12-31): 1.506 petições, 26.227 componentes, 26.553 parágrafos, 15.171 textos diferentes; todas aceitas pelo conferidor do pandora_96 |
| Exportação das petições para o pandora_96 | `exportacao/exportar.py`; resultado em `saida/exportacoes/` (fora do git) | Construído no brief 052; normas conferidas pelo responsável em 2027-01-01 (4.318 confirmadas, 442 não provadas, 4 revogadas, nenhuma inexistente); desde o 065, lê PDF, CARF, CRPS e as páginas que faltavam; espera o comando único do responsável | Prova em cópia dos dados reais, sem internet (2027-01-01, brief 065): 4.489 confirmadas, 219 não provadas, 3 revogadas; saem 1.461 de 1.506, todas aceitas pelo conferidor do pandora_96 |
| Campos com nome e resumo para busca | `campos/`; resultado em `saida/campos/` (fora do git) | Construído no brief 060; amostra rodada pelo responsável em 2026-12-31; desde o 064, Haiku no banco inteiro e Sonnet de reserva; rodado no banco: 1.497 petições com mapa; as 9 que faltam esperam o comando do brief 065 | Amostra de 40 petições, por US$ 1,14; com a conferência do 064 sobre as mesmas respostas, o Haiku passa de 14 para 23 aprovadas, e as outras 17 são de resposta cortada |
| Catálogo de elementos, versão 7 | `docs/referencias/elementos_peticoes_catalogo_v7_2026-12-01.md`, `dados/elementos/` | Aprovado pelo responsável em 2026-12-02; importado no brief 033; o brief 043 permite consolidar os elementos novos numa versão nova, escolhida no `config.toml` | 213 elementos; mapa dos 3 tipos do MVP (2026-12-02) |
| Banco de exemplos de elementos | `fabrica/elementos.py`; `saida/banco_exemplos/` (fora do git) | Construído no brief 033; alimentado pela rodada `b01` | 627 eventos, dos quais 212 exemplos criados (2026-12-24, 4h25) |
| Gate | `scripts/verificar.sh` | Em uso | 3174 testes passando no Mac (2027-01-02, brief 066) |
| Medição do modelo local, só para o responsável rodar | `scripts/medir_modelo_local.py`, `scripts/medicao_039/`; resultados em `saida/medicoes/` (fora do git) | Rodada pelo responsável em 2026-12-24, completa | 14 de 14 chamadas; resultado na seção 2 do relatório do 039 |
| Uso do modelo local pela fila do porteiro | `fabrica/comum/modelo_local.py`, `fabrica/comum/porteiro_cliente.py` (cópia da versão 0.4.0) | Construído no brief 045; ainda sem prova com o modelo de verdade | — |
| Entrega | `scripts/entregar.sh <NNN>` e `scripts/entregar.sh --documentos` | Em uso | Dois commits por brief, código e documentos (brief 030) |
| Ambiente do Python | `uv.lock`, `.python-version`; `uv sync` recria o `.venv` | Em uso | Python 3.12.14 (2026-11-28) |
| Dados aprovados | `dados/` | Aprovados; textos de lei conferidos | 56 dispositivos na tabela de normas (2026-11-28, brief 028). Em 2026-12-25 (brief 049, versão 2), o art. 18 do CDC passou a "com as indicações", com o link da Câmara, no lugar da decisão de 28/11/2026, que copiava o erro do Planalto |
| Instruções aos modelos | `instrucoes/` | Sem a frase que provocava a recusa do Opus (brief 030) | 14 arquivos (2026-12-09, brief 038) |
| Roteiro do ensaio | `docs/roteiros/roteiro_ensaio_2026-11-21.md` | Pronto | — |

## 3. Em andamento

| O quê | Brief | Situação |
|---|---|---|
| Troca de `___` por `[Nº]` no endereçamento das petições da base | 049 | Código pronto em 2026-12-25; espera o responsável rodar `base --trocar-enderecamento` em `~/github/pet_sint`, antes de `preparar` e de `ensaio --novo` |
| Conferência das normas no texto oficial, sem IA | 047 | Programa pronto em 2026-12-25 (`scripts/conferir_normas.py`), testado só com páginas falsas; espera o responsável rodar. Comandos em `docs/docs/pendencias_para_o_computador.md` |
| Revisão das petições dos lotes pela API | 053 e 066 | Lotes 1 a 19 lidos em 2026-12-25: 1.486 petições, 295 com problema confirmado, US$ 48,12. Desde o 066, lê só os lotes pedidos (`--lote 20`), com limite de US$ 6 por lote, e mostra o resultado por lote; espera o responsável rodar o lote 20. Relatório em `docs/docs/doc_066_ler_pela_api_um_lote_novo_2027-01-02.md` |
| Medição do `gemma4:26b-mlx` no conferente local | 039 | Medido em 2026-12-24; a conclusão de viabilidade, da mesma data, aprova a troca |
| O modelo local entra na fila do porteiro, e dois acertos da página | 045 | Executado em 2026-12-24, no ramo `correcoes-antes-do-ensaio`; relatório em `docs/docs/doc_045_modelo_local_na_fila_do_porteiro_2026-12-24.md` |
| A página de correção abre as petições da fábrica | 046 | Executado em 2026-12-24, no ramo `correcoes-antes-do-ensaio`; relatório em `docs/docs/doc_046_pagina_de_correcao_das_peticoes_da_fabrica_2026-12-24.md` |
| Números da página mostram o trabalho pendente | 044 | Executado em 2026-12-24, no ramo `correcoes-antes-do-ensaio`; relatório em `docs/docs/doc_044_contagem_do_trabalho_pendente_2026-12-24.md` |
| Página, banco de exemplos, catálogo, origem, endereçamento, porteiro e documentos | 043 | Executado em 2026-12-24, no ramo `correcoes-antes-do-ensaio`; relatório em `docs/docs/doc_043_pagina_banco_catalogo_e_documentos_2026-12-24.md` |
| Correções para integrar o `base-032` | 041 | Integrado ao `main` em 2026-12-24 (`0d4f6b7`) |
| Auditoria do ramo `base-032` | 040 | Feita em 2026-12-23: integra depois das nove correções do 041; os outros defeitos ficaram no 042 e no 043 |
| O que afeta o ensaio: comparação, envio, leitura integral, proteção dos pedidos e modelo local | 042 | Executado em 2026-12-24, no ramo `correcoes-antes-do-ensaio`; relatório em `docs/docs/doc_042_regras_de_comparacao_e_correcoes_do_ensaio_2026-12-24.md` |
| Base de 20 petições-modelo pelo Opus | 032 | Entregue em 2026-12-01; integrado ao `main` em 2026-12-24 |
| Catálogo de elementos e banco de exemplos na base | 033 (versão 2) | Entregue em 2026-12-02, integrado ao `main` em 2026-12-24; as 20 petições da `b01` foram escritas e aprovadas pela conferência (2026-12-24) |
| Variantes de elemento, com exemplos de cada uma na base | 038 | Integrado ao `main` em 2026-12-24; espera o responsável rodar `elementos --classificar-variantes --rodada b01` e, depois de ver a tabela de cobertura, `base --rodada b01 --cobrir-variantes` |
| Sugestão de elemento validada pelo responsável | 037 | Integrado ao `main` em 2026-12-24; 3 sugestões da `b01` validadas (2026-12-24) |
| Interface de revisão e correção em dois campos | 036 | Integrado ao `main` em 2026-12-24; em uso na revisão da `b01` |
| Revisão por trechos e pasta de aprovação | 035 | Integrado ao `main` em 2026-12-24; das 20 petições da `b01`, só a B01 tem decisões; faltam 19 (2026-12-24, 4h25) |
| Endereçamento do CPC de 2015, regras fixas (guardrails) e pasta de aprovação | 034 | Escrito e não executado, substituído pelo 035 |
| Base de petições (versão anterior) | 031 | Escrito e não executado, substituído pelo 032 |
| Ensaio de três peças | 024 | Rodado (`e01`, 2026-11-28); as três peças descartadas na terceira versão |

Linhas que vinham de `docs/PLAN.md`, Doing:

- 024 · Ensaio de três peças: roteiro entregue; espera o responsável rodar o ensaio e enviar os arquivos · sem commit · — · 2026-11-23

Resumo, como estava em `docs/PLAN.md`:

- Fase atual: Fase 12 — Ensaio de três peças (PLANO, seção 4). As Fases 1 a 11 terminaram com os briefs 001 a 023; o 026 preparou a máquina de produção para o ensaio.
- Repositório: `sidarta1975/pet_sint` (https://github.com/sidarta1975/pet_sint), criado pelo responsável em 2026-11-21. A construção (os briefs 001 a 023) roda em sessões do Claude Code na nuvem, que clonam o repositório; os testes na máquina do responsável e o ensaio ficam para quando ele estiver no computador.
- Último brief concluído: 028 · Textos de lei conferidos na fonte oficial (2026-11-28), entregue por `scripts/entregar.sh 028` no ramo `claude/project-thread-t7c3zg`, no mesmo pedido de integração para `main` (#2). Antes dele, o 027 aplicou as decisões do responsável de 2026-11-28 e as correções da auditoria independente feita pelo Fable 5.2 (AGENTS §11).
- Em execução: 024 · Ensaio de três peças, parado esperando o responsável: o roteiro está em `docs/roteiros/roteiro_ensaio_2026-11-21.md`.
- Próximos três: 025 · Rodada do MVP, depois do ensaio aprovado. Os textos do 024 e do 025 estão em `docs/briefs/`.
- Último commit: `83bd8d3` (brief 027). O do 028 entra no Done pelo brief seguinte.
- Máquina de produção: MacBook Pro M5, 48 GB de memória, com Python 3.12, Bash 5 do Homebrew, Ollama com `gemma3:27b` e `porteiro`, conferida em 2026-11-23.
- Bloqueios: nenhum. O responsável autorizou, em 2026-11-21, seguir até o fim da fila sem novas aprovações; onde um brief pede resposta dele e ela não veio, vale o provisório escrito, registrado no relatório como decisão por falta de resposta.
- Documentos de origem: arquitetura do MVP, versão 10 (2026-11-21); plano v15 (fechado); lista consolidada de peças. Arquitetura dada como pronta para virar instruções na revisão de 2026-11-21. Fila de briefs revista em 2026-11-21 (de 19 para 25 briefs).

As nove correções do brief 041 (A1 a A9 do relatório do 040):

1. Trecho com erro de preenchimento continua no formulário, com o texto escrito, e aparece na página com o erro.
2. Motivo e versão correta ainda não aplicados passam para o trecho novo quando o agente troca o antigo, com a decisão vazia e um aviso.
3. Mudar ou desfazer decisão já aplicada vale ao aplicar de novo; em cada petição vale a última decisão (evento novo `decisao_desfeita`).
4. Trocar a variante, voltar e trocar de novo fica gravado.
5. Trecho que saiu do banco não vai em nenhum pedido novo de redação, nem na versão 2 nem na retomada.
6. A retomada não usa, sobre a versão correta do responsável, a resposta dada pelo agente ao texto antigo.
7. Uma gravação por vez no servidor, e nenhuma durante a aplicação; decisão feita sobre texto que mudou é recusada.
8. "Aplicar revisão" não começa com texto não salvo, e o fim da aplicação não o apaga.
9. Segundo pedido de tipos do mesmo elemento, com outro texto, é recusado com aviso.

Próximo passo: trazer os briefs 045 e 046 a `~/github/pet_sint`; provar a fila do porteiro na máquina; revisar o `e02` na página; rodar `base --trocar-enderecamento` (19 das 20 petições da `b01` têm o endereçamento fora da fórmula, em 2026-12-24); terminar a revisão da `b01`; e um ensaio novo, rodado pelo responsável com o roteiro `docs/roteiros/roteiro_ensaio_2026-11-21.md`.

Em estudo, a pedido do responsável: a API escrevendo várias petições da base ao mesmo tempo (`docs/docs/relatorio_api_claude_em_paralelo_2026-12-24.md`). Se aprovado, vira o brief 044, antes do ensaio.

## 4. Parado

| O quê | Motivo |
|---|---|
| Rodada do MVP (brief 025) | Só depois do ensaio aprovado |
| Integração do ramo `auditoria-029` em `main` | Fora do escopo do brief 030; espera o responsável |

Fila, como estava em `docs/PLAN.md`, Backlog:

Briefs previstos pela ordem de construção (PLANO, seção 4). Ainda não escritos: cada um é escrito e gravado em `docs/briefs/` antes de ser executado, e a numeração pode mudar se um brief for dividido. Fila revista em 2026-11-21.

- Nenhum brief gasta API: o executor nunca roda comando que gaste (AGENTS, seção 6). Só gastam o ensaio (024) e a rodada (025), rodados pelo responsável.
- O gate roda em qualquer máquina com Python 3.12. Só 024 e 025 dependem da máquina de produção.
- Param pelo responsável: 002 (conferir a configuração), 014 (aprovar os dados e a estrutura montada), 024 (ensaio) e 025 (rodada). Dentro do 024 e do 025 há ainda a resposta às amostras pelo comando `revisar`, antes do teste dos conferentes; os briefs 021 e 022 só constroem o código, com dados falsos, e não esperam por ele.
- Depois do ensaio aprovado, qualquer mudança em código, dados, instruções, `config.toml` ou `gasto.toml` obriga a um ensaio novo (ARQUITETURA 5.12.1): o comando `fichas` recusa a rodada. A conferência da configuração no 002 vale, portanto, para a rodada inteira.

- Numeração: o 026 e o 027 foram escritos depois dos textos do 024 e do 025 (versão 5, 2026-11-21) e por isso têm número maior, mas rodam antes deles. O 028 corrigiu só `dados/`, antes do ensaio.
- 025 · Rodada do MVP: roteiro para o responsável e leitura do relatório (Fase 13) · não iniciado · — · —

## 5. Decisões em vigor

Decisões do responsável de 2026-12-24, aplicadas pelo brief 045:

1. **As conferências locais são feitas em lote, dentro do `avancar`,** com uma vez só do porteiro. Muda a ordem do trabalho entre as peças; dentro de cada peça, não.
2. **A fábrica tira o próprio modelo da memória** ao devolver a vez, e só quando o porteiro manda. Nunca inicia, para ou reinicia o Ollama.
3. **Porteiro ausente, com falha ou sem resposta: a fábrica não usa o modelo local** (decisão de 2026-11-28, mantida).
4. **Ninguém espera na tela pelo modelo local.** A espera na fila é de 15 minutos; o programa de medição não espera.
5. **O arquivo do porteiro é copiado sem edição** e é o quarto que fala com o mundo de fora.
6. **Uma leitura do formal por tipo de peça.** O elemento formal só sai da conta quando há um aprovado dele no tipo; o endereçamento igual à fórmula fixa sai sempre. Substitui, do 044, o formal sempre dispensado.

Decisões do responsável de 2026-12-24, aplicadas pelo brief 046:

1. **Toda resposta do responsável é dada na página de revisão**, também a do ensaio e a da rodada. As perguntas no Terminal ficam só em `revisar --terminal`.
2. **O texto de uma petição da fábrica nunca muda.** A correção vale para as petições seguintes e para as petições-modelo.
3. **A fábrica escreve com o que ele validou:** as correções e os modelos aprovados entram no pedido de redação, congelados na abertura do ensaio ou da rodada.
4. **O endereçamento das petições da fábrica é escrito pelo programa**, pela fórmula do rito.
5. **A página abre em "A revisar"**, e o trecho que não precisa de revisão mostra só o Reprovar.

Decisões do responsável de 2026-12-23 e 2026-12-24, aplicadas pelo brief 043:

1. **Trecho compartilhado:** o trecho aprovado pelo responsável só sai do banco por troca quando nenhuma petição aprovada o usa mais. Reprovação e erro de correção continuam tirando na hora.
2. **Endereçamento fixo por tipo**, exigido pelo programa: na inicial e na manifestação, `AO JUÍZO DO [Nº] JUIZADO ESPECIAL CÍVEL DA COMARCA DE [CIDADE/UF]`; nos embargos, `AO JUÍZO DA [Nº] VARA CÍVEL DA COMARCA DE [CIDADE/UF]`. Muda só por decisão do responsável, em `dados/base/enderecamentos.json`.
3. **Porteiro consultado por carga do modelo:** substituída no mesmo dia pela fila do porteiro (brief 045, acima).
4. **Classificação de variante pode responder `nenhuma_destas`**, e o trecho fica sem variante, com a justificativa na página.
5. **Origem dos exemplos:** todo exemplo novo do banco diz se o texto é da IA forte ou de pessoa. A escolha dos exemplos não muda por isso.

Decisões do responsável de 2026-12-24, aplicadas pelo brief 042:

1. **O conferente local passa a ser o `gemma4:26b-mlx`**, com janela de 32.768 tokens e raciocínio desligado. O qwen não volta.
2. **Duas respostas do conferente local fora do formato não fazem a peça esperar**: risco baixo segue com o Haiku; no médio, o Opus responde na hora; no alto, vale a resposta do Opus. A peça conta entre as que ficaram sem conferente local. Isso, sozinho, não reprova o ensaio.
3. **Se o `gemma4` reprovar peças boas demais.** A medida: das peças que o responsável considerou boas e que o conferente local respondeu, quantas ele reprovou em pelo menos um item, na primeira versão. O limite é 10%. Acima dele, primeiro se ajusta a instrução e se mede de novo com o programa do 039; se não resolver, o conferente local só aponta dúvida e os conferentes pagos decidem, por outro brief, que mexe no Anexo B.3.
4. **Onde sai essa conta:** o relatório da rodada ainda não a mostra. Por enquanto, sai dos arquivos `_local.json` e dos vereditos do responsável. O ensaio tem só três peças e não serve para medir os 10%.

Decisões do responsável de 2026-12-01, aplicadas pelo brief 032:

1. **Petição sintética é peça-modelo.** Um agente de IA recebe o caso do usuário, escolhe na base a petição-modelo mais próxima e a adapta. O valor está nos fatos de exemplo, na tese, nos fundamentos e nos pedidos.
2. **Todo dado de identificação é campo padrão**, em maiúsculas entre colchetes: nomes e qualificação das partes; CPF, CNPJ e endereço; cidade, comarca e juízo; número do processo; datas e local; nome do advogado e OAB. Valores em dinheiro, durações e quantidades continuam concretos.
3. **A base de 20 é escrita direto pelo Opus**, numa chamada por petição, com esforço alto, fora da esteira. Outra chamada do Opus, separada, confere. Reprovada, a peça é refeita uma vez; reprovada de novo, é descartada.
4. **As regras do programa só reprovam erro objetivo:** dado de identificação fora de campo padrão; citação fora da tabela de leis conferida; termo de lei revogada. Nenhuma comparação de forma.
5. **A marca "DOCUMENTO SINTÉTICO — FICTÍCIO" é inserida pelo programa** na primeira linha do arquivo gravado. Nunca é pedida ao modelo e nunca reprova.
6. **Cada petição aprovada sai com a ficha de escolha:** tipo, área, matéria, tese, situação de fato, rito, polo, pedidos, quando usar, quando não usar e os fatos a substituir.
7. **Os 20 casos são os de `dados/base/casos_base.json`:** 10 petições iniciais em juizado especial cível, 6 embargos de declaração e 4 manifestações sobre aviso de recebimento negativo.

Decisões do responsável de 2026-12-02, aplicadas pelo brief 033 (as de 6 a 11 foram tomadas no Project, não pelo executor):

1. **O catálogo v7 é a fonte do banco de exemplos.** O código do elemento (C01 a K29) é fixo e é a chave do banco. O mapa das fontes não entra no repositório nem no banco.
2. **O banco guarda partes de peça, não peças inteiras.** Cada parte marcada de uma peça aprovada vira um exemplo do elemento.
3. **Ao escrever, o redator busca no banco, reavalia e decide:** usa o exemplo como está, adapta ou recusa, com o motivo. Toda adaptação vira exemplo novo, ligado ao de origem.
4. **Cada exemplo guarda o histórico:** usos aceitos, adaptações, recusas e erros apontados pela conferência.
5. **O programa confia no banco sem curadoria humana.** A escolha dos exemplos usa o histórico; a leitura humana é opcional.
6. **A estrutura aprovada continua decidindo os títulos e a ordem dos blocos**, onde o esqueleto do catálogo difere.
7. **Marcadores no texto, não campo duplicado**: um comentário de Markdown numa linha própria.
8. **O programa reprova só três falhas de marcação, todas objetivas:** código fora do catálogo ou do tipo; `base` não oferecida ou de outro código; obrigatório do tipo sem parte marcada.
9. **Pontos abertos do catálogo ficam fora do banco:** ficha com "[conferir]" (E03, I08, I19 e K08) não entra no mapa. No recurso especial (H16), o exemplo traz a data do acórdão recorrido, e o tópico de relevância aparece quando o acórdão for publicado depois de 3/9/2026.
10. **Exemplo com dois ou mais erros apontados deixa de ser oferecido**; continua no banco, com o histórico.
11. **A base roda em ordem (B01 a B20), e o banco é atualizado a cada peça aprovada.**
12. **Primeiro, 10 petições para o responsável aprovar:** B01, B03, B05, B07, B09, B11, B13, B16, B17 e B20. A que ele reprovar sai do banco pelo `--reprovar`; os outros 10 casos só rodam depois da leitura dele.

Decisões do responsável de 2026-12-02, aplicadas pelo brief 035 (o brief 034, escrito e não executado, foi substituído pelo 035):

1. **Pasta de aprovação.** As petições aprovadas pela conferência automática ficam em `~/github/pet_sint/peticoes_para_aprovar/<rodada>/`, para o responsável revisar, sem abrir as pastas internas do programa.
2. **A revisão é por trecho**: cada parte marcada com o código do elemento do catálogo.
3. **Trecho aprovado vira modelo** para os trechos parecidos das outras petições: mesmo elemento, mesmo tipo de peça, de preferência a mesma matéria.
4. **Trecho reprovado vira informação para as regras fixas.** O responsável escreve o motivo em linguagem comum; a IA classifica a correção.
5. **A correção vale para todas as petições**: as já feitas são conferidas de novo, as com o mesmo erro são refeitas pelo aplicativo, as futuras já nascem com a correção.
6. **Nenhuma sessão do Project nem do Claude Code corrige petição à mão.** Quem escreve e refaz é o aplicativo.
7. **A interface em HTML vem depois**, num brief próprio; até lá, a revisão é feita no formulário de texto ao lado de cada petição.

Decisões do responsável de 2026-12-03, aplicadas pelo brief 037:

1. **Trecho sem elemento do catálogo gera uma sugestão da IA**: liberar para o tipo de peça um elemento que já existe ou criar um elemento novo, com a ficha completa.
2. **Nada muda sem a validação do responsável**, que aprova ou recusa cada sugestão na página de revisão.
3. **O catálogo aprovado (versão 7) não é reescrito**: liberações e elementos novos aprovados ficam num complemento à parte (`saida/elementos/complemento.json`), com data e origem.
4. **Códigos congelados**: elemento novo recebe o próximo número livre da família; nenhum código existente muda.
5. **Enquanto a sugestão não é validada**, o trecho continua "sem elemento" e pode ser revisado normalmente.

Correção do 037, decidida pelo responsável em 2026-12-09: com `mesma_sugestao`, o id da sugestão vale no campo `sugestao` ou no `codigo`; a retomada de `elementos --sugerir` relê, pela regra nova, as respostas já gravadas e recusadas antes de pedir de novo. Na `b01`, isso liga o trecho `sem_codigo_b01_B03_13` à S0001 sem chamada à API.

Decisões do responsável de 2026-12-09, aplicadas pelo brief 038:

1. **Um elemento pode ter variantes.** A variante é uma marca dentro do elemento; o código do catálogo não muda.
2. **As petições sintéticas precisam ter exemplos de todas as variantes viáveis**: para cada variante aprovada, pelo menos uma petição aprovada com ela em cada tipo de peça em que o elemento aparece.
3. **Representação processual (C04)** tem duas variantes aprovadas: poderes gerais do foro (procuração só para conduzir o processo) e poderes gerais e especiais (acrescenta os poderes especiais do art. 105 do CPC, como transigir, desistir, renunciar, receber e dar quitação).
4. **Variantes novas**: o responsável indica na página que um elemento tem mais de um tipo; a IA propõe as variantes; o responsável valida, como nas sugestões de elemento.
5. **Modelos e correções valem por variante**: um modelo serve só aos trechos da mesma variante, e uma correção numa variante só atualiza os trechos dessa variante, salvo quando a correção diz respeito ao elemento inteiro.

Decisões do responsável de 2026-12-03, aplicadas pelo brief 036 (modelo de tela aprovado):

1. **Visual aprovado**: petições à esquerda, com o andamento; a petição aberta no centro, um cartão por trecho, com Aprovar e Reprovar; à direita, o mesmo trecho nas outras petições e as correções já criadas; embaixo, o resumo e o botão "Aplicar revisão".
2. **A correção tem dois campos**, ao reprovar: motivo do erro e versão correta; o responsável preenche um, outro ou os dois, e a página mostra o que o agente vai fazer.
3. **Só o motivo**: entra nas regras fixas (guardrail), com a classificação do brief 035, e o agente revisa por raciocínio as petições parecidas, atualizando as que violam a regra nova.
4. **Só a versão correta**: a petição revisada a recebe literalmente; a versão vira exemplo, e o agente confere se ela serve a cada petição parecida e atualiza as que devem mudar.
5. **Os dois campos**: as duas ações.
6. **A atualização é por trecho**, não pela petição inteira; o `--refazer` do brief 035 fica para a petição que não se conserta por trecho.

Decisões do responsável de 2026-12-03 sobre as pendências do brief 035:

1. **A regra 11 da redação** ("Use o modelo aprovado pelo responsável…") fica em `instrucoes/base_redacao.md`.
2. **Pergunta ao conferente:** "sim" quer dizer que a petição está certa (passa); escrito em `instrucoes/classificar_correcao.md`.

Decisões anteriores:


- O modelo local fica na porta 11434; ocupa até 33 GiB, e só é usado com a vez do porteiro, pedida uma vez por lote (2026-11-28, brief 030, decisão 1; modelo trocado pelo brief 042; memória, brief 043; fila, brief 045).
- Recusa da API (`stop_reason: refusal`): não se faz o segundo pedido igual; a peça vai direto ao destino de §5.12.8, com a causa "recusa" registrada (2026-11-28, brief 030, decisão 4).
- Documentos do desenvolvimento mudam direto, sem brief, num commit só de documentos; código só por brief; na entrega de um brief, dois commits (2026-11-28, brief 030, decisão 5).
- O ambiente do Python é do `uv`, com `uv.lock`; `uv sync` recria o `.venv` (2026-11-28, brief 030, decisão 6).

Decisões em aberto, como estavam em `docs/PLAN.md`:

- **10 ou 20 peças por tipo.** Adotado por ora: 10, a recomendação da arquitetura. Ampliar para 20 não muda a arquitetura, só a contagem: a quantidade no `config.toml` e as contagens dos eixos da matriz (Anexo A.6 dobra cada uma). Custaria cerca de US$ 20 a 25 a mais (cabe no mês) e cerca de 7,5 horas a mais de leitura. A pergunta está num cartão no chat do projeto, ainda sem resposta. Precisa estar decidida antes do brief 002.
- **Quem roda o git.** Adotado como padrão: o executor autônomo, que commita e faz push ao fim de cada brief só por `scripts/entregar.sh`, só com o gate verde e só os arquivos do manifesto (opção A do método). O responsável pode trocar pela opção B (ele roda o git) numa linha do `AGENTS.md`, seção 5. Vale o padrão enquanto ele não trocar.

## 6. Regras próprias do projeto

As regras do executor estão em `AGENTS_pet_sint.md`. Exceção ao padrão comum da máquina (`~/github/porteiro_local/docs/INTEGRACAO.md`), decidida pelo responsável em 2026-11-28 (brief 030) e mantida em 2026-12-24 (brief 045):

- **Porteiro ausente, com falha ou sem resposta:** a fábrica segue sem o modelo local, como diz o plano 15 (§9: "2 ou 3, segue sem o modelo local"), e registra a ocorrência "porteiro sem resposta utilizável". O arquivo pronto do porteiro deixaria usar o modelo quando não há outro modelo de texto na memória; aqui não, porque rodar às cegas com até 33 GiB pode passar da memória do Mac e atrapalhar os outros projetos.

A outra exceção de 2026-11-28 (não rodar depois de 15 minutos de "não cabe") deixou de ser exceção: desde o porteiro 0.4.0, o padrão da máquina também manda não usar o modelo sem a vez. A peça espera o próximo `avancar`, com a válvula de 72 horas (risco médio) e 7 dias (risco alto).

Nas armadilhas abaixo, que são texto literal, "16.384 no MVP" é o valor antigo da janela do modelo local: desde o brief 042, ela é de 32.768.

### Armadilhas já identificadas — não redescobrir

(texto literal, nunca reescrito. Cada brief cita no cabeçalho, em "Seções a ler", as armadilhas da área que toca. Sem citação, o executor procura aqui, por busca, o nome do módulo que vai editar.)

- **api_claude.py** — Parece certo limitar o raciocínio com um teto de tokens de raciocínio, como o plano v15 previa. Nos modelos 5.5 (Opus, Sonnet e Haiku), o pedido que traz esse teto volta com erro; no Opus 5.5 e no Sonnet 5.5 o raciocínio também não pode ser desligado. Em vez disso: nível de esforço explícito por tarefa (`output_config.effort`) mais o teto de saída (`max_tokens`), que limita raciocínio e texto juntos. Origem: revisão da arquitetura, versão 6.
- **api_claude.py** — Parece certo obter JSON forçando o uso de uma ferramenta. O Opus 5.5 e o Sonnet 5.5 recusam o uso forçado de ferramenta com erro. Em vez disso: saída estruturada pelo parâmetro de formato da resposta (`output_config.format`), com o esquema gerado por `formatos.py`. Origem: revisão da arquitetura, versão 6.
- **api_claude.py** — Parece certo omitir o nível de esforço e ficar com o padrão. O padrão muda de modelo para modelo (no Opus 5.5 e no Haiku 5.5 é médio, no Sonnet 5.5 é alto), e a tarefa sairia com um esforço que a tabela não fixou. Em vez disso: mandar sempre o nível da tabela de roteamento. Origem: conversão para os documentos canônicos, 2026-11-21, conferida na documentação da API.
- **api_claude.py** — Parece certo ligar a troca automática de modelo que a API oferece quando um modelo recusa. A peça passaria a ser respondida por outro modelo sem aviso, e as medidas por conferente perderiam o sentido. Em vez disso: recusa é tratada como resposta fora do formato (novo pedido igual; na segunda, o destino de 5.12.8). Origem: revisão da arquitetura, versão 6.
- **api_claude.py** — Parece certo mandar temperatura ou começar a resposta do assistente para forçar o formato. Os modelos 5.5 recusam esses parâmetros e a resposta pré-escrita. Em vez disso: só saída estruturada e instrução. Origem: conversão para os documentos canônicos, 2026-11-21, conferida na documentação da API.
- **api_claude.py** — Parece certo consertar com expressão regular uma resposta que chegou quase no formato. O conserto esconde a falha e muda o que o modelo respondeu. Em vez disso: novo pedido igual; resposta guardada como chegou. Origem: método de trabalho e revisão da arquitetura.
- **ficticios.py** — Parece certo usar `exemplo.com` nos e-mails, como o plano v15 diz. `exemplo.com` não é domínio reservado e pode pertencer a alguém. Em vez disso: domínio terminado em `.example`, reservado para exemplos pela RFC 2606. Origem: revisão da arquitetura, versão 5.
- **ficticios.py** — Parece certo usar um CEP "fora das faixas usadas" para tornar o endereço fictício. Não existe faixa de CEP livre no país: todas estão distribuídas entre os estados. Em vez disso: CEP da faixa da cidade real; o que torna o endereço fictício é a rua inventada; o detector não confere CEP. Origem: revisão da arquitetura, versão 5.
- **ficticios.py** — Parece certo gerar número de processo com código de tribunal inexistente. Isso contradiz o juízo real escrito na peça. Em vez disso: ramo e tribunal coerentes com o juízo da ficha, e só o dígito verificador inválido (o oficial é pelo resto da divisão por 97). Origem: revisão da arquitetura, versão 5.
- **ficticios.py, dados_reais.py** — Parece certo calcular o dígito verificador do CNPJ só com números. A Receita emite CNPJ com letras desde 31/07/2026, e um detector só numérico deixaria esse formato passar. Em vez disso: cada caractere vale o seu código ASCII menos 48, com os mesmos pesos e o mesmo resto da divisão por 11. Origem: revisão da arquitetura, versão 6.
- **ficticios.py** — Parece certo sortear nomes de listas de nomes e sobrenomes, como o plano v15 diz. Um nome sorteado pode coincidir com o de uma pessoa real. Em vez disso: marcadores fixos por papel ("Nome e Sobrenome da Parte Autora" e afins) e OAB "OAB/UF nº 000.000"; o detector reprova todo nome que não seja marcador nem esteja na lista de permitidos. Origem: decisão do responsável, revisão da arquitetura, versão 9.
- **ficticios.py** — Parece certo inventar um DDD qualquer fora dos conhecidos. Sem a lista escrita, gerador e detector divergem. Em vez disso: só os 15 DDDs da lista (20, 23, 25, 26, 29, 36, 39, 52, 56, 57, 58, 59, 72, 76 e 78), conferidos contra os 67 em uso. Origem: revisão da arquitetura, versão 6.
- **dados_reais.py, test_dados_reais.py** — Parece certo testar o detector com os nomes da própria lista dele. O teste só provaria que o programa lê a própria lista. Em vez disso: nomes guardados à parte em `testes/dados/reais_reservados.json`, que não estão em `reais_proibidos.json` e que quem escreve o detector não usa. Origem: revisão da arquitetura, versão 5.
- **teste_conferentes.py** — Parece certo contar como pego todo erro em que a conferência reprova a cópia num item aceito. Se a conferência já reprova esse item na original, a reprovação na cópia não mostra que ela viu o erro plantado, e a taxa sai inflada. Em vez disso: o erro só conta como pego se o item aceito reprovou na cópia e passou na original, conferida de novo no mesmo teste. Origem: revisão da arquitetura, versão 6.
- **normalizacao.py, fichas.py (âncora)** — Parece certo que cortar as palavras nas 6 primeiras letras só erra para o lado seguro. Erra nos dois sentidos: junta palavras diferentes ("contrato" e "contrário"), o que só descarta a ficha, e separa formas da mesma palavra ("omissão" e "omitido", "nulidade" e "nulo"), o que pode deixar passar uma omissão que a decisão enfrentou. Em vez disso: manter o corte simples, cobrir os dois sentidos em `test_ancora.py` e deixar o sentido perigoso com a conferência da ficha pelo responsável, no cartão. Um radicalizador pronto (como o RSLP) não resolve a derivação. Origem: revisão da arquitetura, versão 7.
- **modelo_local.py** — Parece certo deixar o Ollama usar o contexto padrão. O padrão é pequeno e o Ollama corta o texto sem avisar, e a peça seria conferida pela metade. Em vez disso: `num_ctx` sempre explícito (16.384 no MVP) e pedido maior que ele, pela estimativa pessimista, não é enviado. Origem: revisão da arquitetura, versão 7.
- **modelo_local.py, estado.py** — Parece certo bloquear na rodada todo pedido acima de 75% do contexto, ou subir o contexto de novo depois de 32.768. Os 75% valem só no ensaio; na rodada só bloqueia o pedido que não cabe, e não há terceiro valor: com 32.768, a rodada segue e a válvula cobre o resto. Origem: revisão da arquitetura, versão 10.
- **modelo_local.py** — Parece certo supor que a máquina tem o Ollama e o `porteiro`. Nada se supõe sobre a máquina. Em vez disso: `porteiro` ausente ou com erro é "indisponível", e vale a válvula de escape. Origem: conversão para os documentos canônicos, 2026-11-21.
- **erros_plantados.py** — Parece certo dar o motivo "outro problema" quando o Sonnet não aponta item nenhum mas descreve um problema. Isso esconde a filtragem que tira do banco os erros que o verificador não vê. Em vez disso: sem item apontado, o motivo é sempre "não viu erro". Origem: revisão da arquitetura, versão 10.
- **semelhanca.py, teste_conferentes.py** — Parece certo desligar a semelhança no `config.toml` durante o teste dos conferentes. Alguém esquece de religar. Em vez disso: o teste chama a conferência em modo de teste, que ignora a semelhança sozinha. Origem: revisão da arquitetura, versão 3.
- **fichas.py, regras.py** — Parece inofensivo uma ficha ter valor igual ao salário mínimo (R$ 1.621,00) ou à alçada (R$ 64.840,00). A comparação passaria esse valor como referência legal quando ele está nos fatos. Em vez disso: `fichas.py` recusa ficha com valor igual a um dos dois; `test_comparacao.py` tem o exemplo. Origem: revisão da arquitetura, versão 10.
- **extracao.md, regras.py** — Parece certo que a extração liste prazos, quantidades e "40 salários mínimos" como valores. Não são quantias em dinheiro, e reprovariam peças boas na comparação. Em vez disso: só quantias em dinheiro, cada uma com o lugar (`fatos`, `pedido`, `valor_causa` ou `outro`). Origem: revisão da arquitetura, versões 7 e 10.
- **estatistica.py, plano B** — Parece certo que cerca de 36 cópias bastam para o limite inferior de 65% com 80% de acerto. Pelo método de Wilson, são 40 (32 de 40 dá 65,2%; 28 de 35 dá 64,1%). Origem: revisão da arquitetura, versão 6.
- **matriz.py, travas.json** — Parece certo gerar Embargos de Declaração em juizado. A lista consolidada tem rótulo próprio ("Embargos de Declaração em Juizado Especial"). Em vez disso: trava que proíbe o rito de juizado nesse tipo. Origem: revisão da arquitetura.
- **travas.json** — Parece útil a trava de advogado constituído acima de 20 salários mínimos (art. 9º da Lei 9.099/1995). Toda peça da fábrica é escrita por advogado, e a trava nunca agiria. Em vez disso: a trava que exige o novo endereço na manifestação. Origem: revisão da arquitetura, versão 5.
- **congelamento.py** — Parece certo começar a rodada com mudança de código ainda não commitada. A impressão digital do código é a do controle de versão, que precisa estar sem mudanças pendentes; a rodada não começa ou para. Em vez disso: commit por `entregar.sh` antes de qualquer ensaio ou rodada. Origem: revisão da arquitetura (congelamento).
- **Estrutura do pacote** — Parece natural ter um `fabrica.py` na raiz. Ele entra em conflito de nome com a pasta `fabrica/`. Em vez disso: ponto de entrada em `fabrica/__main__.py`, chamado com `python -m fabrica`. Origem: revisão da arquitetura, versão 2.
- **Ordem de construção** — Parece certo construir revisão e publicação depois do ensaio, como a ordem da v10 dizia. O ensaio vai de ficha a cartão e pacote e não passaria sem eles. Em vez disso: `revisao.py` e `publicacao.py` na Fase 10, antes do ensaio (hoje na Fase 12). Origem: conversão para os documentos canônicos, 2026-11-21.
- **Ordem de construção** — Parece certo construir o resto dos erros plantados, o teste dos conferentes e o relatório depois do ensaio, porque o ensaio não os usa. O ensaio aprovado grava a impressão digital do código e de `instrucoes/`, e qualquer código ou instrução criados depois dele faz o comando `fichas` recusar a rodada até um ensaio novo. Em vez disso: todo o código e todas as instruções prontos antes do ensaio (Fase 11, ensaio na Fase 12). Origem: revisão da fila de briefs, 2026-11-21.
- **dados_reais.py, test_dados_reais.py** — Parece que gravar os nomes reservados num brief anterior ao do detector deixa quem escreve o detector cego a eles. Os dois briefs rodam no mesmo repositório, e o executor do detector pode ler o arquivo. Em vez disso: o teste dos reservados roda com a lista de proibidos vazia, e outro teste confere que nenhum nome reservado aparece em `fabrica/` nem em `dados/`. Origem: segunda revisão da fila de briefs, 2026-11-21.
- **estado.py** — Parece certo construir o condutor logo depois dos contratos de dados. Ele usa configuração, registro, gasto, congelamento e os clientes externos, e nasceria sobre interfaces supostas. Em vez disso: `estado.py` na Fase 4, depois deles, chamando as etapas por uma interface fixa, sem importar os módulos de etapa. Origem: revisão da fila de briefs, 2026-11-21.
- **instrucoes/** — Parece prático escrever o texto enviado ao modelo dentro do módulo que faz o pedido. O texto escaparia do congelamento, que só calcula a impressão digital da pasta `instrucoes/`, e a versão gravada em cada peça não diria nada. Em vez disso: cada instrução num arquivo de `instrucoes/`, criado pelo brief do módulo que a usa, e lido pelo código. Origem: revisão da fila de briefs, 2026-11-21.

## 7. Pendências

Pendências de Sidarta Borges abertas pelos briefs 032 a 046:

- **Decidir sobre a base em paralelo** (2026-12-24): trocar ou não a decisão 11 de 2026-12-02, pelo relatório `docs/docs/relatorio_api_claude_em_paralelo_2026-12-24.md`.
- **Atualizar os mapas de outros repositórios** (`llm_offline_por_projeto.md` e o mapa de portas do porteiro): pet_sint, `gemma4:26b-mlx`, porta 11434.
- Integração do `base-032`: feita em 2026-12-24 (`0d4f6b7`). As 20 petições da `b01` já foram escritas.
- **Trazer os briefs 045 e 046 a `~/github/pet_sint`**, com a página fechada. O ensaio `e02` para de avançar com o código novo: é esperado.
- **Revisar o `e02` na página** (`uv run python -m fabrica revisar --rodada e02`) e aplicar.
- **Provar a fila do porteiro na máquina,** pelo roteiro de `docs/docs/pendencias_para_o_computador.md`, sem gastar API; depois, abrir o ensaio novo, que serve aos briefs 042 a 046.
- **Rodar `uv run python -m fabrica base --trocar-enderecamento`**, sem custo de API, depois da integração e com a página de revisão fechada. Ele tira do banco também o endereçamento da B01 já aprovado, que é o da vara cível.
- **Trazer o brief 054 a `~/github/pet_sint`**, com a página fechada, e clicar em "Levar ao banco o que já foi decidido", que não custa nada. O passo a passo está em `docs/docs/pendencias_para_o_computador.md`.
- **Terminar a revisão da `b01`** pela página: 56 trechos a revisar (2026-12-24, com a regra nova do formal, que acrescentou 12: 6 na B11 e 6 na B17).

Pendências de Sidarta Borges, como estavam em `docs/PLAN.md`:

- **Deixar a chave da API da Claude numa variável de ambiente** (`ANTHROPIC_API_KEY`) do Mac, antes do ensaio (brief 024). Nunca no repositório.
- **Integrar o pedido #2 em `main`** (os briefs 001 a 028), condição do brief 024. Decidido em 2026-11-28: uma integração só, depois do brief dos textos de lei, feita pelo executor.
- Mais adiante, só ele pode: rodar o ensaio, com o caminho dos erros em miniatura, e confirmar o formato nos cartões (brief 024); rodar a rodada do MVP, ler as 30 primeiras versões e conferir as duas amostras de cópias, cerca de 10 horas no total (brief 025); decidir se escala. Quem lê e aprova precisa ser advogado.
- Resolvido em 2026-11-23: a conferência da máquina do brief 002 (relatório do 002, seção "Conferência da máquina"), o gate na máquina dele, a janela da conferência local (24 horas) e o modelo local na máquina (`gemma3:27b` e `porteiro`).

Dívidas conhecidas, como estavam em `docs/PLAN.md`:

> Tudo que for histórico vai para `docs/historico/PLAN_historico_<data>.md`, literalmente, e é consultado por busca.
> Formato de linha em Doing, Backlog e Done:
> `- NNN · título curto · estado (concluído / sem commit / não iniciado) · commit (hash curto ou —) · data`

---

## Resumo

- Fase atual: Fase 12 — Ensaio de três peças (PLANO, seção 4). As Fases 1 a 11 terminaram com os briefs 001 a 023; o 026 preparou a máquina de produção para o ensaio.
- Repositório: `sidarta1975/pet_sint` (https://github.com/sidarta1975/pet_sint), criado pelo responsável em 2026-11-21. A construção (os briefs 001 a 023) roda em sessões do Claude Code na nuvem, que clonam o repositório; os testes na máquina do responsável e o ensaio ficam para quando ele estiver no computador.
- Último brief concluído: 028 · Textos de lei conferidos na fonte oficial (2026-11-28), entregue por `scripts/entregar.sh 028` no ramo `claude/project-thread-t7c3zg`, no mesmo pedido de integração para `main` (#2). Antes dele, o 027 aplicou as decisões do responsável de 2026-11-28 e as correções da auditoria independente feita pelo Fable 5.2 (AGENTS §11).
- Em execução: 024 · Ensaio de três peças, parado esperando o responsável: o roteiro está em `docs/roteiros/roteiro_ensaio_2026-11-21.md`.
- Próximos três: 025 · Rodada do MVP, depois do ensaio aprovado. Os textos do 024 e do 025 estão em `docs/briefs/`.
- Último commit: `83bd8d3` (brief 027). O do 028 entra no Done pelo brief seguinte.
- Máquina de produção: MacBook Pro M5, 48 GB de memória, com Python 3.12, Bash 5 do Homebrew, Ollama com `gemma3:27b` e `porteiro`, conferida em 2026-11-23.
- Bloqueios: nenhum. O responsável autorizou, em 2026-11-21, seguir até o fim da fila sem novas aprovações; onde um brief pede resposta dele e ela não veio, vale o provisório escrito, registrado no relatório como decisão por falta de resposta.
- Documentos de origem: arquitetura do MVP, versão 10 (2026-11-21); plano v15 (fechado); lista consolidada de peças. Arquitetura dada como pronta para virar instruções na revisão de 2026-11-21. Fila de briefs revista em 2026-11-21 (de 19 para 25 briefs).

## Doing

- 024 · Ensaio de três peças: roteiro entregue; espera o responsável rodar o ensaio e enviar os arquivos · sem commit · — · 2026-11-23

## Backlog

Briefs previstos pela ordem de construção (PLANO, seção 4). Ainda não escritos: cada um é escrito e gravado em `docs/briefs/` antes de ser executado, e a numeração pode mudar se um brief for dividido. Fila revista em 2026-11-21.

- Nenhum brief gasta API: o executor nunca roda comando que gaste (AGENTS, seção 6). Só gastam o ensaio (024) e a rodada (025), rodados pelo responsável.
- O gate roda em qualquer máquina com Python 3.12. Só 024 e 025 dependem da máquina de produção.
- Param pelo responsável: 002 (conferir a configuração), 014 (aprovar os dados e a estrutura montada), 024 (ensaio) e 025 (rodada). Dentro do 024 e do 025 há ainda a resposta às amostras pelo comando `revisar`, antes do teste dos conferentes; os briefs 021 e 022 só constroem o código, com dados falsos, e não esperam por ele.
- Depois do ensaio aprovado, qualquer mudança em código, dados, instruções, `config.toml` ou `gasto.toml` obriga a um ensaio novo (ARQUITETURA 5.12.1): o comando `fichas` recusa a rodada. A conferência da configuração no 002 vale, portanto, para a rodada inteira.

- Numeração: o 026 e o 027 foram escritos depois dos textos do 024 e do 025 (versão 5, 2026-11-21) e por isso têm número maior, mas rodam antes deles. O 028 corrigiu só `dados/`, antes do ensaio.
- 025 · Rodada do MVP: roteiro para o responsável e leitura do relatório (Fase 13) · não iniciado · — · —

## Done — últimos 30 dias

- 028 · Textos de lei conferidos na fonte oficial: 54 conferem, 2 corrigidos, marca "a conferir" retirada (Fase 12, preparação) · concluído · — · 2026-11-28
- 027 · Correções antes do ensaio: trava dos comandos, preparação repetível, janela de 24 horas e as correções aprovadas da auditoria do Fable (Fase 12, preparação) · concluído · 83bd8d3 · 2026-11-28
- 026 · Testes independentes dos valores do config.toml (testes/apoio_config.py) e conferência da máquina no config.toml: etiqueta, digest e janela de 24 horas (Fase 12, preparação) · concluído · 95ae4d1 · 2026-11-23
- 023 · Relatório do MVP: relatorios.py, com todos os itens da ARQUITETURA 5.11 (Fase 11) · concluído · 669b09a · 2026-11-21
- 022 · Teste dos conferentes, que recusa começar sem as duas amostras respondidas (Fase 11) · concluído · 47c6937 · 2026-11-21
- 021 · Erros plantados pelo Opus e verificação do Sonnet, com plantar_erro.md e o sorteio das duas amostras, sem alterar revisao.py (Fase 11) · concluído · 3469ccb · 2026-11-21
- 020 · Revisão em duas etapas e publicação: revisao.py com todos os tipos de cartão, inclusive os das amostras, publicacao.py, comando `revisar` e test_publicacao (Fase 10) · concluído · c96791b · 2026-11-21
- 019 · Erros por programa, com test_erros_programa (Fase 9) · concluído · 25f8c29 · 2026-11-21
- 018 · Conferência, parte 2: desempate, semelhança e decisão, com opus_desempate.md e test_decisao (Fase 8) · concluído · 7e8ba5a · 2026-11-21
- 017 · Conferência, parte 1: extração, checklist e conferente local, com extracao.md, checklist.md e conferente_local.md (Fase 8) · concluído · 3ea3a1b · 2026-11-21
- 016 · Redação: redacao.py e instrucoes/redacao.md, com o trecho da tabela (Fase 8) · concluído · 677d0e9 · 2026-11-21
- 015 · Fichas com âncora: fichas.py, instrucoes/ficha.md, comando `fichas` e test_ancora (Fase 8) · concluído · 6badff5 · 2026-11-21
- 014 · Proposta de todos os arquivos de dados/, com a estrutura montada de cada tipo e as conferências cruzadas, para aprovação do responsável (Fase 7) · concluído · 2c6b92b · 2026-11-21
- 013 · Citações de lei: citacoes.py, citacoes_50.json (conteúdo escrito no brief) e test_citacoes (Fase 6) · concluído · 3dfa32c · 2026-11-21
- 012 · Normalização, regras e comparação com a ficha: normalizacao.py, regras.py, comparacao_exemplos.json (conteúdo escrito no brief), test_regras e test_comparacao (Fase 6) · concluído · 96a44ad · 2026-11-21
- 011 · Montagem da estrutura, matriz e travas: estruturas.py, matriz.py, comando da preparação e test_travas, com exemplos dentro do teste (Fase 6) · concluído · 41ab742 · 2026-11-21
- 010 · Detector de dado real: dados_reais.py e test_dados_reais, com o teste dos reservados sobre a lista de proibidos vazia e a busca de nome reservado no código (Fase 5) · concluído · dbb70ce · 2026-11-21
- 009 · Dados fictícios e nomes reservados do teste: ficticios.py, test_ficticios (com listas de exemplo) e testes/dados/reais_reservados.json (Fase 5) · concluído · 14fe5f2 · 2026-11-21
- 008 · Condutor das peças: estado.py com a interface fixa das etapas, comando `avancar` e montagem dos três clientes, test_estado (Fase 4) · concluído · 3763577 · 2026-11-21
- 007 · Modelo local: modelo_local.py e test_modelo_local (Fase 4) · concluído · 8cd6655 · 2026-11-21
- 006 · API da Claude em dois passos: api_claude.py e test_api_claude (Fase 4) · concluído · 5ab94b1 · 2026-11-21
- 005 · Gasto, estatística e congelamento: gasto.py, estatistica.py, congelamento.py, test_gasto, test_estatistica e test_congelamento (Fase 3) · concluído · 52ac72a · 2026-11-21
- 004 · Disco, configuração e registro: arquivos.py, config.py, registro.py e test_config (Fase 3) · concluído · 6802157 · 2026-11-21
- 003 · Contratos de dados: formatos.py com o Anexo A e test_formatos (Fase 3) · concluído · c54e877 · 2026-11-21
- 001 · Fundação do repositório: AGENTS, docs, modelo de brief, gate, script de entrega, trava de git, .gitignore, pyproject, LEIA-ME inicial, pacote `fabrica` com `__main__.py` mínimo, test_entrega (Fase 1) · concluído · 2fb2f12 · 2026-11-21
- 002 · Configuração do MVP travada: config.toml e gasto.toml, conferidos pelo responsável (Fase 2) · concluído · 5a59957 e f803483 (conferência) · 2026-11-21

## Pendências de Sidarta Borges

- **Deixar a chave da API da Claude numa variável de ambiente** (`ANTHROPIC_API_KEY`) do Mac, antes do ensaio (brief 024). Nunca no repositório.
- **Integrar o pedido #2 em `main`** (os briefs 001 a 028), condição do brief 024. Decidido em 2026-11-28: uma integração só, depois do brief dos textos de lei, feita pelo executor.
- Mais adiante, só ele pode: rodar o ensaio, com o caminho dos erros em miniatura, e confirmar o formato nos cartões (brief 024); rodar a rodada do MVP, ler as 30 primeiras versões e conferir as duas amostras de cópias, cerca de 10 horas no total (brief 025); decidir se escala. Quem lê e aprova precisa ser advogado.
- Resolvido em 2026-11-23: a conferência da máquina do brief 002 (relatório do 002, seção "Conferência da máquina"), o gate na máquina dele, a janela da conferência local (24 horas) e o modelo local na máquina (`gemma3:27b` e `porteiro`).

## Decisões em aberto

- **10 ou 20 peças por tipo.** Adotado por ora: 10, a recomendação da arquitetura. Ampliar para 20 não muda a arquitetura, só a contagem: a quantidade no `config.toml` e as contagens dos eixos da matriz (Anexo A.6 dobra cada uma). Custaria cerca de US$ 20 a 25 a mais (cabe no mês) e cerca de 7,5 horas a mais de leitura. A pergunta está num cartão no chat do projeto, ainda sem resposta. Precisa estar decidida antes do brief 002.
- **Quem roda o git.** Adotado como padrão: o executor autônomo, que commita e faz push ao fim de cada brief só por `scripts/entregar.sh`, só com o gate verde e só os arquivos do manifesto (opção A do método). O responsável pode trocar pela opção B (ele roda o git) numa linha do `AGENTS.md`, seção 5. Vale o padrão enquanto ele não trocar.

## Dívidas conhecidas

(nenhuma)

Pendências abertas pelos briefs 029 e 030 (2026-11-28): ver o relatório `docs/docs/doc_030_adaptacao_aos_padroes_da_maquina_2026-11-28.md`, seção "Pendências".

## 8. O que adotou das referências comuns

Quadro "Padrão por padrão", copiado de `historico/adaptacoes_pet_sint_aos_padroes_da_maquina_v2_2026-11-28.md` (seção 2), aprovado pelo responsável em 2026-11-28. As linhas 7 e 8 trazem o que o brief 030 decidiu. As linhas 4 a 8 foram substituídas pela fila do porteiro (brief 045; seções 5 e 6).

| # | Padrão da máquina | pet_sint hoje | Adaptação | Por quê |
|---|---|---|---|---|
| 1 | Regras com o nome do projeto, `AGENTS_<projeto>.md`, e um `CLAUDE.md` de uma linha que as importa (`@AGENTS_<projeto>.md`) | `AGENTS.md`; o próprio arquivo proíbe criar `CLAUDE.md` e diz, errado, que o Claude Code o carrega sozinho | Renomear para `AGENTS_pet_sint.md`; criar `CLAUDE.md` com a linha `@AGENTS_pet_sint.md`; tirar a proibição e a frase errada | Sem isso, toda sessão do Claude Code no Mac começa sem as regras do projeto |
| 2 | Dois documentos de contexto: `ESTADO_ATUAL_<projeto>.md` (situação de hoje) e `CONTEXT_<projeto>.md` (histórico resumido, só cresce) | `docs/PLAN.md` mistura as duas coisas (resumo, fila, feito, pendências, armadilhas) | Dividir: resumo, fila, pendências, dívidas e armadilhas vão para `ESTADO_ATUAL_pet_sint.md`; o histórico dos briefs entregues vai para `CONTEXT_pet_sint.md`. O `PLAN.md` fica como está, com um aviso no topo apontando para os dois | Ordem de leitura comum a todos os projetos: AGENTS → ESTADO_ATUAL → CONTEXT |
| 3 | Documentos do desenvolvimento são alterados diretamente pelo Claude, sem brief; o commit de documento leva só documentos | Todo documento muda por brief, e o mesmo commit mistura código e documento | Documento muda direto, com commit só de documentos (uma opção nova no `entregar.sh`). Código continua só por brief. Na entrega de um brief, o código e os documentos saem em dois commits | Separar o histórico do software do histórico do processo; menos burocracia para mudar texto |
| 4 | Porteiro chamado pelo caminho completo, com o Python na frente: `/opt/homebrew/bin/python3 /Users/sidarta48/github/porteiro_local/bin/porteiro cabe <modelo> --porta <N> --json` | `porteiro` pelo nome curto, que depende do caminho de busca do terminal | Usar o comando completo, com os dois caminhos no `config.toml` | O porteiro avisa que alguns ambientes virtuais não enxergam `~/.local/bin`, e um Python antigo faz ele recusar a chamada |
| 5 | Ler o campo `codigo_de_saida` do JSON, que é a fonte única da verdade | Lê o código de saída do processo | Ler o JSON; JSON ilegível conta como código 3 | É o contrato do porteiro |
| 6 | Consultar uma vez por lote, nunca item por item | Consulta antes de cada conferência local | Consultar uma vez por comando `avancar` e reusar a resposta naquele comando | Item por item é proibido pela integração: cada consulta vira um retrato na medição do porteiro |
| 7 | Código 1 (não cabe): esperar 60 s por até 15 min; depois rodar assim mesmo e registrar "rodou com memória cheia segundo o porteiro" | Código 1 por 15 min vira "modelo local indisponível", e a peça espera o próximo `avancar` | **Decidido no brief 030 (decisão 2):** fica a regra atual: a peça espera o próximo `avancar`, com a válvula de 72 horas e 7 dias. Exceção ao padrão da máquina (seção 6) | "Rodar assim mesmo" foi pensado para modelos pequenos. Com 22 GB por cima de outro modelo, a máquina passa do teto e atrapalha justamente os projetos que o porteiro protege. A peça que espera não se perde, porque a válvula de escape já existe |
| 8 | Código 3, porteiro ausente, travado ou acima de 30 s: seguir como se o porteiro não existisse, com aviso no registro | Tudo isso vira "indisponível" | **Decidido no brief 030 (decisão 3):** a fábrica segue sem o modelo local (indisponível, como diz o plano 15, §9), com aviso em `ocorrencias.jsonl`; tempo limite da consulta de 60 s para 30 s. Exceção ao padrão da máquina (seção 6) | Falha do porteiro não é resposta sobre memória |
| 9 | Código 2 (o Ollama da porta não respondeu): o comportamento que o projeto já tem para "Ollama fora do ar" | "Indisponível" | Fica como está | Já é o comportamento do projeto |
| 10 | Memória: teto de 26 GB e no máximo 2 modelos | `gemma3:27b`, cerca de 22 GB | Fica o `gemma3:27b`. O porteiro decide a cada lote se ele cabe | Cabe quando o Ollama está livre. Trocar de modelo exigiria mudar o plano 15 sem necessidade |
| 11 | Porta 11434 é o Ollama.app, que só serve com o aplicativo aberto; a 11435 é o servidor fixo do cervello | 11434 | Fica 11434, e o roteiro passa a dizer "manter o Ollama.app aberto durante o ensaio" | É a porta onde o `gemma3:27b` já está instalado |
| 12 | Ambiente reproduzível: `uv` com `uv.lock`; `verificar.sh` acha as ferramentas no `.venv`, no caminho de busca ou pelo `uvx` | `pip` à mão, sem travamento; `scripts/verificar.sh` exige o `.venv` no caminho de busca | Adotar `uv` com `uv.lock`. `uv sync` recria o ambiente; `verificar.sh` acha as ferramentas como o do porteiro | Um comando recria o ambiente quebrado, sem depender de quem o montou |
| 13 | Comandos e prompts sozinhos num bloco, sem comentário dentro; explicação fora do bloco | Já segue | — | — |
| 14 | Princípios de modularidade, simplicidade e qualidade, e dados tratados por inteiro | Já segue: a peça vai inteira ao conferente; se não cabe no modelo local, o Opus a confere inteira, sem cortar | — | Conforme; fica registrado no ESTADO_ATUAL |
| 15 | Todo brief termina com o modelo do Claude recomendado para executá-lo, com uma linha de motivo | Não tem | Acrescentar ao modelo de brief (`docs/briefs/_modelo.md`) | Formalidade comum a todos os projetos |
| 16 | `ESTADO_ATUAL` registra o que o projeto adotou das referências comuns | Não existe | Seção 8 do `ESTADO_ATUAL_pet_sint.md`, com este quadro | Mostra, para qualquer sessão, o que vale e por quê |

**Considerados e não adotados agora:**
- **Ganchos de verificação por arquivo e de escopo** (`PostToolUse` e `Stop`, do plano de evolução de 22/10). O `entregar.sh` do pet_sint já confere o escopo pelo manifesto, e o plano de evolução põe o pet_sint fora da sua sequência.
- **Separar as regras em `AGENTS_APP` e `AGENTS_CODE`.** As regras do pet_sint têm cerca de 15 mil caracteres, perto da meta de 12 mil. Fica para quando crescerem.

**O que não posso mudar daqui:** o mapa de modelos (`llm_offline_por_projeto.md`) e o mapa de portas do porteiro não listam o pet_sint. Esses arquivos são de outros repositórios, que a regra do projeto me proíbe alterar. Sugiro que você peça a atualização ao Projeto mantenedor das referências: pet_sint, `gemma3:27b`, porta 11434.
