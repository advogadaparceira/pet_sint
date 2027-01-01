# ARQUITETURA.md — Petições Sintéticas

Uma etapa, um módulo: cada módulo lê o que o anterior gravou em `saida/` e grava o seu resultado ali; nenhum módulo chama outro por dentro. Só três arquivos falam com o mundo de fora (`fabrica/comum/api_claude.py`, `fabrica/comum/modelo_local.py` e `fabrica/comum/arquivos.py`), e os três são montados num só lugar, `fabrica/__main__.py`, e entregues aos módulos por parâmetro. O quarto é `fabrica/comum/porteiro_cliente.py`, cópia sem edição do arquivo do porteiro, que só `modelo_local.py` usa (7.2). Exceção, por decisão do responsável de 25/12/2026: `revisao_lotes/api.py`, que revisa pela API as petições dos lotes (brief 053); só essa tarefa, `campos/api.py`, que põe nome nos dados do caso e resume as petições (brief 060, 7.12), e `conserto/api.py`, que conserta os erros confirmados nos lotes (brief 062, 7.14), usam a API em lote. Não há banco de dados: arquivos JSON e Markdown em pastas.

> Cada afirmação deste documento tem de ser verdadeira hoje. Afirmação superada é corrigida ou removida, nunca deixada como atual.
> Fonte: "arquitetura mvp peticoes sinteticas v10 2026-11-21.md". Onde este documento acrescenta algo à v10, o acréscimo vem marcado como **acréscimo do método**: são as peças do método de trabalho (gate, script de entrega, trava, testes que faltavam) e uma correção de ordem (seção 1.4).
> Rótulos de tipo de peça: sempre os exatos da "Lista consolidada pecas processuais 2026 11 21.md".
> **Versão 22 (2026-12-24, brief 045):** o modelo local só é usado com a vez do porteiro, pedida uma vez por lote pelo arquivo `porteiro_cliente.py` (7.2); as conferências locais são feitas em lote, e o `avancar` trabalha em voltas (5.12.4 e 8); a fábrica passa a tirar da memória o próprio modelo, quando o porteiro manda; rótulo próprio para o trecho adaptado de um aprovado e uma leitura do formal por tipo de peça (7.8, item 7); `preparar` guarda as validações da rodada (7.3).
>
> **Versão 21 (2026-12-24, brief 046):** a página de revisão abre também as petições do ensaio e da rodada, e é por ela que o responsável responde (`fabrica/revisao_fabrica.py`; 5.9 e 7.8, item 8); a fábrica escreve com as correções e os modelos que ele aprovou (5.5); o programa escreve o endereçamento (5.5 e Anexo D); a ficha confere a conta das cobranças mensais (5.4); a página abre em "A revisar" (7.8, item 6).
>
> **Versão 20 (2026-12-24, brief 044):** a página de revisão e o LEIA-ME da pasta de aprovação contam só o que o responsável ainda precisa ler (`fabrica/pendencia.py`, `dados/elementos/grupos_de_leitura.json`; 7.8, item 7).
>
> **Versão 19 (2026-12-24, brief 043):** endereçamento fixo por tipo na base (`dados/base/enderecamentos.json`, `fabrica/enderecamento.py`); porteiro consultado por carga do modelo, e não por comando (7.2); catálogo de elementos em uso escolhido no `config.toml`, com consolidação em versão nova (7.6); trecho aprovado e compartilhado fica no banco enquanto estiver em uso (7.6); origem em todo exemplo novo; resposta `nenhuma_destas` na classificação de variante (7.10); retomada que completa o que a interrupção deixou pela metade (7.8); números da base, do banco e das variantes no `config.toml`. Entram aqui também as variantes (brief 038) e as nove correções do brief 041, que faltavam.
>
> **Versão 18 (2026-12-24, brief 042):** conferente local `gemma4:26b-mlx`, com janela de 32.768; leitura inteira conferida por programa; trecho apontado pelo modelo procurado na peça; duas respostas do conferente local fora do formato não param a peça (5.12.4 e 5.12.8); material entre marcas em todo envio (7.1); regras de forma do Anexo D.
>
> **Versão 17 (2026-12-09, brief 038):** variantes de elemento (`dados/elementos/variantes_aprovadas.json` e `saida/elementos/variantes.jsonl`), cobertura de variantes na base e classificação das partes já escritas.
>
> **Versão 16 (2026-12-03, brief 037):** sugestões de elemento para trecho sem elemento, validadas pelo responsável; complemento do catálogo em `saida/elementos/`.
>
> **Versão 15 (2026-12-03, brief 036):** interface de revisão local (`fabrica/interface/`), correção em dois campos e atualização das petições parecidas por trecho (`fabrica/atualizacao.py`).
>
> **Versão 14 (2026-12-03, brief 035):** revisão por trechos, pasta `peticoes_para_aprovar/`, correções do revisor em `saida/correcoes/` (regra do programa, orientação ao redator e pergunta ao conferente), reconferência sem API e refazimento em lote. O brief 034 não foi executado.
> **Versão 13 (2026-12-02, brief 033):** catálogo de elementos v7 em `dados/elementos/` e banco de exemplos de elementos em `saida/banco_exemplos/`, usados só pelo comando `base`.
> **Versão 12 (2026-12-01, brief 032):** comando `base`, fora da esteira, que escreve e confere a base de petições-modelo pelo Opus; exceção à §7, só para ele, porque `base.py` chama `coletar` diretamente.
> **Versão 11 (2026-11-28, brief 030):** regras em `AGENTS_pet_sint.md`, lidas pelo `CLAUDE.md`; estado em `ESTADO_ATUAL_pet_sint.md` e `CONTEXT_pet_sint.md`; ambiente pelo `uv`; entrega em dois commits; recusa da API sem segundo pedido (7.1, 5.12.8); porteiro pelo comando completo, lido do JSON, uma vez por comando, com 30 segundos de tempo limite, e o digest do modelo conferido no Ollama (7.2).

---

## 1. Fluxo

### 1.1 Visão geral

```
Preparação ─► Ensaio de três peças ─► Fichas ─► Redação ─► Conferência ─┬─► Revisão humana (30 primeiras versões, às cegas)
                                                ▲                     │                │
                                                └──── Refação ◄───────┘                ▼
                                                                        Erros plantados ─► Teste dos conferentes
                                                                                                   │
   Estado (conduz cada peça e coleta respostas), congelamento e controle de gasto em todos os fluxos ▼
                                                                         Publicação ◄──── Relatório do MVP
```

Toda trilha é disparada pelo responsável, por um comando (`python -m fabrica <comando>`, seção 8). Não há nada automático fora de um comando: dentro dele, `estado.py` leva cada peça ao próximo passo possível, coleta as respostas prontas e aplica as regras fixas. As únicas esperas por pessoa são a aprovação da preparação, os vereditos nos cartões, as duas amostras de cópias com erro e a leitura de publicação, todas pelo comando `revisar`.

Acoplamento entre trilhas: só por arquivo. A revisão humana lê as primeiras versões e as conferências; os erros plantados partem só das peças boas (seção 5.12.7), que dependem dos vereditos do responsável; o teste dos conferentes lê as cópias, o gabarito e as peças boas; o relatório lê o registro, as ocorrências, as conferências, os cartões e o resultado do teste.

### 1.2 Arquivos usados em cada fluxo

| Fluxo | Código | Dados e instruções |
|---|---|---|
| **Preparação** | `estruturas.py`, `matriz.py`, `formatos.py` | `tipos.json`, `familias/`, `perfis/`, `acrescimos/`, `matrizes/`, `tabela_normas.json`, `travas.json`, `conferencia/`, `catalogo_erros.json`, `reais_permitidos.json`, `reais_proibidos.json` |
| **Ensaio de três peças** | Todos os fluxos abaixo, com uma peça de cada classe | Os mesmos |
| **Fichas** | `matriz.py`, `ficticios.py`, `fichas.py`, `normalizacao.py`, `api_claude.py`, `gasto.py`, `registro.py`, `estado.py` | `matrizes/`, `travas.json`, `listas_ficticias.json`, `palavras_ignoradas.json`, `ficha.md` |
| **Redação e refação** | `redacao.py`, `api_claude.py`, `gasto.py`, `registro.py`, `estado.py` | Estrutura montada, `tabela_normas.json`, `redacao.md` |
| **Conferência** | Os módulos de `conferencia/`, `normalizacao.py`, `api_claude.py`, `modelo_local.py`, `estado.py` | `tabela_normas.json`, `lista_conferencia.json`, `termos_inequivocos.json`, `feriados_nacionais.json`, `reais_permitidos.json`, `reais_proibidos.json`, `extracao.md`, `checklist.md`, `conferente_local.md`, `opus_desempate.md` |
| **Revisão humana** | `revisao.py` | Primeiras versões, extrações, fichas, conferências |
| **Erros plantados** | `erros_plantados.py`, `api_claude.py`, `gasto.py` | Peças boas, `catalogo_erros.json`, `plantar_erro.md`, `tabela_normas.json` |
| **Teste dos conferentes** | `teste_conferentes.py`, `estatistica.py` e os módulos de `conferencia/`, em modo de teste (semelhança desligada automaticamente) | Cópias com erro, gabarito, peças boas |
| **Publicação** | `publicacao.py` | Peças publicáveis (5.10) |
| **Estado, congelamento e gasto** | `estado.py`, `congelamento.py`, `gasto.py`, `registro.py`, `api_claude.py` | `config.toml`, `gasto.toml`, `saida/rodadas.json`, `saida/pedidos/`, `saida/respostas/` |
| **Relatório do MVP** | `relatorios.py`, `estatistica.py` | Registro, ocorrências, conferências, cartões, resultado do teste |

### 1.3 Entradas e saídas de cada fluxo

| Fluxo | Entrada | Saída | Quem decide |
|---|---|---|---|
| **Preparação** | Rótulos da lista consolidada; propostas da IA de estrutura, matriz, normas, travas, lista de conferência, catálogo de erros, termos e listas de reais | Estrutura montada e aprovada de cada tipo; matriz, tabela, travas, listas e catálogo validados | O responsável aprova |
| **Ensaio de três peças** | Uma combinação de cada tipo, a que gera a peça mais longa (1.4) | Três peças percorrendo todas as etapas, de ficha a cartão e pacote, inclusive o caminho com decisão anterior e o caminho do Haiku | O responsável confere se tudo saiu no formato certo; o programa registra o ensaio aprovado (5.12.1) |
| **Fichas** | Matriz e travas; listas fictícias; semente | `saida/fichas/<rodada>_<tipo>_<n>.json`: caso fictício, e decisão anterior quando o tipo exige | Programa confere formato, coerência e âncora |
| **Redação** | Estrutura montada; ficha; trecho da tabela | `saida/pedidos/...` e, depois, `saida/rascunhos/<rodada>_<tipo>_<n>_v1.md` com metadados | — |
| **Conferência** | Rascunho; ficha; tabela; listas | `saida/conferencias/<rodada>_<tipo>_<n>_v1.json`: extração, resultado item por item, notas de estilo e veredito com a categoria do motivo | `decisao.py`, por regra fixa |
| **Refação** | Rascunho reprovado e motivo | `..._v2.md` e, no máximo, `..._v3.md`; depois disso, descarte registrado | `estado.py` e `decisao.py` |
| **Revisão humana** | Primeira versão das 30 peças, aprovadas ou não, e as fichas | `saida/cartoes/<rodada>_<tipo>_<n>_etapa1.md`; os vereditos da ficha e da peça e a resposta sobre dado real gravados pelo comando `revisar`; depois `..._etapa2.md`, com o veredito da fábrica sobre a mesma versão; concordância nos dois sentidos | O responsável dá os vereditos |
| **Erros plantados** | Peças boas | `saida/erros/<rodada>_<tipo>_<n>_erro<k>.md` (5 por peça, ou 7 pelo plano B) e `gabarito.json` | Programa (região e gabarito) e Sonnet como verificador; o responsável confere 10 aceitas e até 5 descartadas, por amostra |
| **Teste dos conferentes** | Cópias com erro, peças boas e gabarito, em modo de teste | `saida/relatorios/teste_conferentes.json`: taxa das cópias de IA (critério central), taxa sem o Opus, taxa nos erros de julgamento por programa, taxa nos erros de regra (sanidade) e taxa de reprovação no teste, com margem de Wilson e diagnóstico por conferente e tipo de erro | — |
| **Publicação** | Peças publicáveis | `saida/pacotes/<tipo>/`: `.md`, `.json`, `.docx` e índice | — |
| **Estado, congelamento e gasto** | Arquivos de `saida/`; registro; tetos; impressões digitais | Próximo passo de cada peça; respostas coletadas; envio autorizado ou bloqueado; rodada parada se um arquivo congelado mudou | Programa, por regra fixa |
| **Relatório do MVP** | Registro, ocorrências, conferências, cartões e teste | `saida/relatorios/relatorio_mvp.md`: critérios com resultado e margem, e tabela de erros não pegos | O responsável decide se escala |

### 1.4 Ordem de execução no MVP

1. **Preparação:** a IA propõe, e o responsável aprova estruturas, matrizes, normas, travas, lista de conferência, catálogo de erros, termos inequívocos, palavras ignoradas e listas de reais dos 3 tipos. É a única etapa que espera pelo responsável antes de gastar API.
2. **Ensaio de três peças:** uma de cada tipo percorre todo o caminho, de ficha a cartão e pacote. Em cada tipo, o ensaio usa a combinação que gera a peça mais longa: complexidade `media` e estilo `detalhado` e, nos embargos, sentença (que tem relatório) com omissão parcial. Assim o ensaio mede o pedido ao modelo local perto do maior tamanho esperado. Pega erro de formato, de campo ou de leitura em cada caminho (médio, com decisão anterior e do Haiku) antes que ele contamine as 30. O ensaio não é às cegas: o cartão mostra as duas etapas juntas, com o veredito da fábrica, porque o objetivo é depurar o formato, não medir. As três peças ficam numa rodada própria (`e01`, ou `e02` e seguintes se for refeito) e não entram nos números do MVP. A rodada do MVP só começa depois de um ensaio aprovado (5.12.1).
3. **Fichas:** 30 fichas, 10 por tipo.
4. **Redação e conferência:** cada peça segue até ser aprovada ou descartada, conduzida pelo módulo de estado.
5. **Revisão humana:** o responsável lê a primeira versão das 30, sem ver o veredito da fábrica.
6. **Erros plantados:** cinco cópias com erro para cada peça boa, ou sete pelo plano B. A regra do plano B é aplicada aqui, pela contagem de peças boas, sem decisão nova.
7. **Teste dos conferentes:** cópias e peças boas passam pela conferência às cegas.
8. **Publicação:** as peças publicáveis viram pacote.
9. **Relatório do MVP:** resultado de cada critério e tabela de erros não pegos.

**Consequência para a construção (correção de ordem, acréscimo do método):** como o ensaio precisa chegar a cartão e pacote, `revisao.py` e `publicacao.py` ficam prontos **antes** do ensaio. A ordem de construção da v10 punha os dois depois dele. Pela mesma razão, e porque o ensaio aprovado grava a impressão digital do código e de `instrucoes/` (5.12.1), o resto dos erros plantados, o teste dos conferentes e o relatório também ficam prontos antes do ensaio. Sobre as três peças do ensaio corre ainda o caminho dos erros em miniatura: uma cópia por programa e uma do Opus por peça, a verificação do Sonnet, uma amostra reduzida (todas as cópias do Opus aceitas, até 3, e até 1 descartada por "não viu erro", se houver, sem as marcas de banco não confiável ou filtrado, que só valem com a amostra cheia da rodada), o teste dos conferentes e o relatório, sem valor de medida. O PLANO (fases 10 e 11, antes do ensaio na fase 12) traz a ordem corrigida.

---

## 2. Estrutura do repositório

```
pet_sint/
├── CLAUDE.md                      (uma linha, que carrega o AGENTS)
├── AGENTS_pet_sint.md             (regras do executor; acréscimo do método)
├── ESTADO_ATUAL_pet_sint.md
├── CONTEXT_pet_sint.md
├── LEIA-ME.md
├── pyproject.toml
├── .python-version
├── uv.lock
├── .gitignore                     (acréscimo do método)
├── .claude/
│   └── settings.json              (trava de git; acréscimo do método)
├── docs/                          (acréscimo do método)
│   ├── PLANO.md
│   ├── ARQUITETURA.md
│   ├── PLAN.md
│   ├── adr/                       (decisões arquiteturais, uma por arquivo)
│   │   ├── adr_001_convencoes_da_construcao_2026-11-21.md   (acréscimo do método)
│   │   ├── adr_002_interface_das_etapas_2026-11-21.md       (acréscimo do método)
│   │   └── adr_003_arquivos_refeitos_e_registro_da_aplicacao_2026-12-24.md
│   ├── briefs/                    (briefs numerados, com _modelo.md)
│   ├── docs/                      (relatórios, um por brief)
│   ├── referencias/               (o catálogo de elementos aprovado)
│   ├── roteiros/                  (passo a passo do ensaio e da rodada para o responsável; acréscimo do método)
│   └── historico/                 (fora da leitura obrigatória; consulta por busca)
├── scripts/                       (acréscimo do método)
│   ├── verificar.sh               (o gate)
│   ├── entregar.sh                (único caminho de commit)
│   ├── comparar_triagem_local.py  (a LLM local contra a API, só para o responsável rodar; brief 057)
│   ├── medir_modelo_local.py      (medição do modelo local, só para o responsável rodar; brief 039)
│   ├── medicao_039/               (os pedidos da medição)
│   └── trava_git.sh               (chamado pela trava de .claude/settings.json)
├── config/
│   ├── config.toml
│   └── gasto.toml                 (alerta e corte de gasto; congelado como os demais)
├── dados/
│   ├── catalogo/tipos.json
│   ├── estruturas/familias/<familia>.json
│   ├── estruturas/perfis/<perfil>.json
│   ├── estruturas/acrescimos/<tipo>.json
│   ├── matrizes/<tipo>.json
│   ├── normas/tabela_normas.json
│   ├── normas/formas_de_norma.json   (brief 047)
│   ├── travas/travas.json
│   ├── conferencia/
│   │   ├── lista_conferencia.json
│   │   ├── termos_inequivocos.json
│   │   ├── palavras_ignoradas.json
│   │   └── feriados_nacionais.json
│   ├── erros/catalogo_erros.json
│   ├── base/
│   │   ├── casos_base.json
│   │   ├── campos_padrao.json
│   │   └── enderecamentos.json    (a fórmula do endereçamento por tipo, brief 043)
│   ├── acervo/
│   │   └── regras_de_forma.json   (trocas de forma que valem para o banco inteiro, brief 054)
│   ├── guardrails/
│   │   └── textos_sugeridos.json  (texto pronto para um guardrail, brief 059; 7.7)
│   ├── elementos/
│   │   ├── catalogo_v<N>.json     (o que está em uso é o da seção [elementos] do config)
│   │   ├── grupos_de_leitura.json (o que o responsável precisa ler, brief 044; 7.8)
│   │   ├── mapa_tipos.json        (o do v7; o de versão consolidada é mapa_tipos_v<N>.json)
│   │   └── variantes_aprovadas.json
│   └── ficticios/
│       ├── listas_ficticias.json
│       ├── reais_permitidos.json
│       └── reais_proibidos.json
├── instrucoes/                    (uma instrução por tipo de saída de modelo)
│   ├── ficha.md
│   ├── redacao.md
│   ├── extracao.md
│   ├── checklist.md
│   ├── conferente_local.md
│   ├── opus_desempate.md
│   ├── plantar_erro.md
│   ├── base_redacao.md            (da base, fora da esteira, brief 032)
│   ├── base_conferencia.md
│   ├── classificar_correcao.md    (briefs 035, 054, 056 e 057; também na LLM local, sem a API)
│   ├── atualizar_trecho.md        (brief 036)
│   ├── triar_trechos.md           (briefs 054 a 056)
│   ├── confirmar_troca.md         (brief 054; sem uso desde o 058)
│   ├── conferir_trocas.md         (briefs 058 e 059)
│   ├── propor_guardrails.md       (brief 059)
│   ├── local_tem_o_problema.md, local_ja_atende.md, local_reescrever.md, local_confirmar.md
│   │                              (a LLM local, brief 057; desde o 058, só local_reescrever.md na propagação;
│   │                              as duas perguntas ficam para medir de novo)
│   ├── sugerir_elemento.md        (brief 037)
│   ├── classificar_variante.md    (brief 038)
│   └── propor_variantes.md
├── fabrica/
│   ├── __main__.py
│   ├── estado.py
│   ├── comum/
│   │   ├── config.py
│   │   ├── formatos.py            (todos os contratos de dados)
│   │   ├── arquivos.py
│   │   ├── congelamento.py
│   │   ├── normalizacao.py
│   │   ├── estatistica.py
│   │   ├── registro.py
│   │   ├── cerca.py               (as marcas do material, brief 042)
│   │   ├── api_claude.py
│   │   ├── modelo_local.py
│   │   ├── porteiro_cliente.py    (cópia sem edição do arquivo do porteiro, brief 045)
│   │   └── gasto.py
│   ├── estruturas.py
│   ├── matriz.py
│   ├── ficticios.py
│   ├── fichas.py
│   ├── redacao.py
│   ├── conferencia/
│   │   ├── extracao.py
│   │   ├── regras.py
│   │   ├── citacoes.py
│   │   ├── citacao_completa.py    (o número da lei em toda citação, brief 061; 7.13)
│   │   ├── dados_reais.py
│   │   ├── checklist.py
│   │   ├── local.py
│   │   ├── desempate.py
│   │   ├── semelhanca.py
│   │   └── decisao.py
│   ├── erros_plantados.py
│   ├── teste_conferentes.py
│   ├── revisao.py
│   ├── publicacao.py
│   ├── relatorios.py
│   ├── base.py                    (base de petições-modelo, fora da esteira, 7.5)
│   ├── enderecamento.py           (a fórmula do endereçamento, 7.5)
│   ├── elementos.py               (catálogo de elementos e banco de exemplos, 7.6)
│   ├── revisao_trechos.py         (revisão por trechos e correções, 7.7)
│   ├── guardrails.py              (as regras aprovadas pelo responsável e as propostas dos lotes, 7.7)
│   ├── atualizacao.py             (versões da petição e petições parecidas, 7.8)
│   ├── acervo.py                  (o banco inteiro e as versões corrigidas, 7.11)
│   ├── propagacao.py              (a correção no banco inteiro, 7.11)
│   ├── pendencia.py               (o que está a revisar, 7.8)
│   ├── revisao_fabrica.py         (as petições da fábrica na página e as validações da rodada, 5.5 e 7.8)
│   ├── interface/                 (a página de revisão, 7.8)
│   │   ├── servidor.py
│   │   └── revisao.html
│   ├── sugestao_elemento.py       (7.9)
│   └── variantes.py               (variantes de elemento, 7.10)
├── campos/                        (campos com nome e resumo para busca, brief 060; 7.12)
├── conserto/                      (conserto dos erros confirmados nos lotes, brief 062; 7.14)
├── exportacao/                    (o que sai para outro programa: a lista de componentes, brief 050; os componentes, os parágrafos e a classificação, brief 051; as petições, brief 052; 7.15 a 7.17)
│   ├── __init__.py                (`mapa_atual` e `texto_para_o_agente`, para quem consome)
│   ├── __main__.py                (`amostra`, `tudo` e `situacao`)
│   ├── candidatos.py, mapa.py, contas.py, equivalencias.py, api.py, relatorio.py, formatos.py
│   ├── config.toml
│   └── instrucoes/                (mapear.md e equivaler.md)
├── testes/
│   ├── dados/
│   │   ├── citacoes_50.json
│   │   ├── reais_reservados.json
│   │   └── comparacao_exemplos.json
│   ├── test_regras.py
│   ├── test_travas.py
│   ├── test_ancora.py
│   ├── test_comparacao.py
│   ├── test_citacoes.py
│   ├── test_citacao_completa.py  (brief 061)
│   ├── test_ficticios.py
│   ├── test_dados_reais.py
│   ├── test_estado.py
│   ├── test_congelamento.py
│   ├── test_erros_programa.py
│   ├── test_formatos.py
│   ├── test_entrega.py            (acréscimo do método)
│   ├── test_config.py             (acréscimo do método)
│   ├── test_estatistica.py        (acréscimo do método)
│   ├── test_gasto.py              (acréscimo do método)
│   ├── test_api_claude.py         (acréscimo do método)
│   ├── test_modelo_local.py       (acréscimo do método)
│   ├── test_decisao.py            (acréscimo do método)
│   ├── test_publicacao.py         (acréscimo do método)
│   ├── conftest.py                (acréscimo do método)
│   ├── test_arquivos.py           (acréscimo do método)
│   ├── test_registro.py           (acréscimo do método)
│   ├── test_fichas.py             (acréscimo do método)
│   ├── test_redacao.py            (acréscimo do método)
│   ├── test_conferencia_etapas.py (acréscimo do método)
│   ├── test_revisao.py            (acréscimo do método)
│   ├── test_erros_opus.py         (acréscimo do método)
│   ├── test_teste_conferentes.py  (acréscimo do método)
│   ├── test_relatorios.py         (acréscimo do método)
│   ├── test_integracao.py         (acréscimo do método)
│   ├── apoio_api.py, apoio_config.py, apoio_acervo.py, apoio_local.py
│   ├── test_acervo.py, test_propagacao.py  (brief 054)
│   ├── test_norma_do_responsavel.py        (brief 056)
│   ├── test_propagacao_local.py            (brief 057)
│   ├── test_api_le_e_confere.py            (brief 058)
│   ├── test_guardrails.py, test_so_esta_peticao.py   (brief 059)
│   ├── test_adaptacao_aos_padroes.py       (brief 030)
│   ├── test_base.py                        (brief 032)
│   ├── test_elementos.py                   (brief 033)
│   ├── test_revisao_trechos.py             (brief 035)
│   ├── test_atualizacao.py, test_interface.py   (brief 036)
│   ├── test_sugestao_elemento.py           (brief 037)
│   ├── test_variantes.py                   (brief 038)
│   ├── test_medicao_modelo_local.py        (brief 039)
│   ├── test_campos_candidatos.py, test_campos_mapa.py, test_campos_comandos.py   (briefs 060 e 061)
│   ├── test_conserto_montar.py, test_conserto_conferir.py, test_conserto_aplicar.py,
│   │                               test_conserto_comandos.py   (brief 062)
│   ├── test_exportacao_lista.py, test_exportacao_modelos.py,
│   │                               test_exportacao_dispositivos.py   (brief 050)
│   ├── test_exportacao_componentes.py, test_exportacao_paragrafos.py,
│   │                               test_exportacao_classificacao.py   (brief 051)
│   ├── test_exportacao_normas.py, test_exportacao_exportar.py,
│   │                               apoio_exportacao.py   (brief 052)
│   ├── test_cerca.py, test_correcoes_antes_do_ensaio.py   (brief 042)
│   ├── test_enderecamento.py               (brief 043)
│   ├── test_pendencia.py                   (brief 044)
│   ├── test_revisao_fabrica.py             (brief 046)
│   └── test_vez_do_modelo_local.py         (brief 045)
├── peticoes_para_aprovar/         (gerada; fora do controle de versão; 7.7)
└── saida/                         (gerada; fora do controle de versão)
    ├── rodadas.json
    ├── preparacao/                (acréscimo do método: estrutura de cada tipo e resumo do `preparar`)
    ├── pedidos/
    ├── respostas/
    ├── fichas/
    ├── rascunhos/
    ├── conferencias/
    ├── aprovadas/
    ├── erros/
    ├── cartoes/
    ├── pacotes/
    ├── base/<rodada>/             (a base de petições-modelo, 7.5)
    ├── banco_exemplos/            (exemplos e eventos.jsonl, 7.6)
    ├── acervo/                    (versões corrigidas dos lotes e das rodadas, o registro da propagação e as
    │                               normas do responsável, 7.11)
    ├── correcoes/                 (correções, atualizações, "a refazer" e aplicações, 7.7 e 7.8)
    ├── elementos/                 (sugestões, complemento do catálogo e variantes, 7.9 e 7.10)
    ├── exportacoes/               (as listas de componentes e as versões delas, 7.15)
    ├── normas_oficiais/<data>/    (a conferência das normas na página oficial, em texto e em JSON)
    ├── medicoes/                  (da medição do modelo local)
    ├── registro/
    │   ├── chamadas.jsonl
    │   ├── ocorrencias.jsonl
    │   └── rodadas_anteriores/    (acréscimo do método: cópia de `rodadas.json` antes de cada regravação)
    └── relatorios/
```

O repositório é `sidarta1975/pet_sint`, no GitHub; o nome `peticoes_sinteticas` da v10 não é usado. O pacote se chama sempre `fabrica`. Não há o arquivo `fabrica.py` na raiz: o ponto de entrada é `fabrica/__main__.py`, chamado com `python -m fabrica`. Isso evita o conflito de nome entre um arquivo e uma pasta chamados `fabrica`. A pasta de testes se chama `testes/`, e não `tests/`.

O que muda por tipo de peça fica em `dados/`, e o responsável aprova. O que é igual para todos fica em `fabrica/`.

### 2.1 Raiz, método e configuração

**`CLAUDE.md`** — Uma linha só, `@AGENTS_pet_sint.md`: é o único arquivo que o Claude Code carrega sozinho, e ele traz as regras do projeto (brief 030).

**`AGENTS_pet_sint.md`** — Regras do executor (o antigo `AGENTS.md`, renomeado no brief 030 pelo padrão comum da máquina).

**`ESTADO_ATUAL_pet_sint.md`** e **`CONTEXT_pet_sint.md`** — A situação de hoje e o histórico resumido dos briefs, que só cresce (brief 030). Substituem o `docs/PLAN.md`, que fica no lugar só porque testes e briefs antigos o citam.

**`LEIA-ME.md`** — Explica em linguagem simples:
- o que é a fábrica, que ela só gera peças fictícias e nunca recebe dados reais;
- o que pode e o que não pode ser real (5.2);
- como rodar cada comando;
- a regra de convivência com o Ollama, copiada da seção 9 do plano: pedir a vez ao `porteiro` antes de usar o modelo local, seguir a resposta (5.12.4), devolver a vez no fim e nunca iniciar, parar ou reiniciar o Ollama;
- que a semente refaz o sorteio e os dados fictícios, mas não o texto dos modelos, e que por isso o conjunto publicado não pode ser refeito idêntico;
- que quem aprova e lê as peças precisa ser advogado;
- o que é operação normal e o que é intervenção manual numa rodada (5.12.3).

**`pyproject.toml`** — A versão do Python (3.12) e as poucas bibliotecas usadas, com versões fixas:
- cliente da API da Claude (o pacote oficial `anthropic`);
- validação de formato (Pydantic, versão 2);
- geração de `.docx`;
- testes (`pytest`).

Ferramentas só de desenvolvimento, também com versão fixa: `ruff` (lint e formatação) e `mypy` (tipagem). Não entram no código da fábrica.

**`.python-version`** e **`uv.lock`** — O ambiente é do `uv` (brief 030): `.python-version` fixa o 3.12, e `uv.lock` trava todas as versões, inclusive as indiretas. `uv sync` recria o `.venv` inteiro.

**`.gitignore`** — Desde o primeiro commit:

```gitignore
saida/
.env
__pycache__/
.venv/
.pytest_cache/
.mypy_cache/
.ruff_cache/
.DS_Store
*.zip
```

`.DS_Store` entrou no brief 027 e `*.zip` no brief 030 (o pacote do ensaio que o roteiro manda juntar na raiz). Não há `*.db` porque não há banco. `dados/` é versionado: tudo nele é fictício ou público e aprovado pelo responsável.

**`.claude/settings.json`** — A trava: um gancho que roda antes de cada comando de terminal do executor e chama `scripts/trava_git.sh`. O script lê o comando pedido e o bloqueia se for git de escrita (`add`, `commit`, `push`, `rm`, `mv`, `reset`, `checkout`, `switch`, `restore`, `rebase`, `merge`, `tag`, `stash`, `branch` com troca ou remoção) digitado direto. Leitura (`status`, `diff`, `log`, `show`) passa. `scripts/entregar.sh` passa.

**`scripts/verificar.sh`** — O gate, na ordem: `ruff check`, `ruff format --check`, `mypy fabrica revisao_lotes campos conserto exportacao`, `pytest testes`. Sai com erro na primeira falha. Acha cada ferramenta no `.venv/bin`, no caminho de busca do terminal ou por `uv run`, nessa ordem; sem nenhuma, para e manda rodar `uv sync` (brief 030). Nenhum teste chama a API da Claude ou o Ollama de verdade: os três clientes externos são trocados por falsos.

**`scripts/entregar.sh <NNN>`** — O único caminho de commit. Lê o relatório `docs/docs/doc_<NNN>_*.md`, tira dele o bloco "Lista de arquivos para `git add` e texto do commit" (o manifesto, com uma linha por arquivo, e a palavra `remover:` antes do caminho de arquivo a remover), roda `scripts/verificar.sh` e para se o gate não estiver verde, roda `git status --porcelain` e para se houver arquivo alterado ou novo fora do manifesto, adiciona arquivo por arquivo (`git add <arquivo>`; `git rm <arquivo>` nas remoções), commita com o texto do manifesto e faz push se o repositório tiver remoto. Nunca usa `git add -A` nem `git add .`. Desde o brief 030, faz dois commits: o dos arquivos que não são documentos, com "(código)" no fim do título, e depois o dos documentos (todo arquivo em `docs/` e todo `.md` da raiz), com "(documentos)"; com uma espécie só, um commit sem sufixo. `instrucoes/` conta como código. **`scripts/entregar.sh --documentos "<texto>"`** commita todas as mudanças pendentes se todas forem documentos (senão recusa e lista os arquivos), depois do gate, e envia o ramo.

**`config/config.toml`** — Todos os valores que mudam sem mexer no código, exceto os tetos de gasto:
- nomes dos modelos e preços conferidos, com a data da conferência (seção 7);
- nível de esforço e teto de saída por tarefa (seção 7);
- quantidade de peças por tipo (10) e de cópias com erro por peça boa (4 do Opus e 1 por programa), com a regra do plano B (5.12.6);
- limite de semelhança (0,85, 5.6);
- modelo local, com a etiqueta completa e o digest (a impressão digital que fixa a versão exata do modelo), e seus parâmetros, inclusive a espera na fila do `porteiro` (`porteiro_espera_maxima_minutos`, 15). O caminho e os tempos limite do `porteiro` estão no arquivo copiado dele, e não aqui (brief 045). O tamanho de contexto (`num_ctx`, quantos tokens o modelo lê de uma vez) fica escrito de forma explícita, como o plano manda ("grande o bastante para a peça inteira mais a ficha"). O valor é 32.768 tokens, medido com o `gemma4:26b-mlx` (briefs 039 e 042); era 16.384 com o modelo anterior. Sem ele, o Ollama usa um valor padrão pequeno e corta o texto sem avisar. Ficam aqui também o divisor de caracteres por token do modelo local (2,7, medido) e a fração da janela a partir da qual a leitura não é dada como inteira (0,95), as duas do brief 042;
- divisor de caracteres por token da API (1,8; brief 043), separado do divisor do modelo local: serve para o tamanho do trecho da tabela de normas e para o custo previsto. É o menor valor medido nos pedidos já gravados, somando o esquema da resposta (1,96), menos 5%, cortado na primeira casa; era 2,0 no brief 042, que não contava o esquema;
- a página de revisão e a base (seções `[revisao]`, `[base]`, `[banco]` e `[variantes]`, brief 043): portas tentadas, limite do aviso da estimativa e trechos aprovados que vão no pedido; versões por caso e o sorteio do relatório; exemplos oferecidos por código e erros que tiram um exemplo do banco; quantos trechos e quantas variantes na proposta;
- o banco inteiro (seção `[acervo]`, brief 054): a pasta dos lotes, o limite de gasto por aplicação (US$ 10,00) os trechos por pedido de triagem (20) e as petições por confirmação de um grupo (3, brief 055); para a LLM local (brief 057), a parte das palavras que a reescrita pode tirar (0,30), o acerto mínimo na medição (0,90) e o teto de saída de cada pedido (4.096 tokens); para a conferência da API (brief 058), as trocas por pedido (10), a parte recusada que dispara o aviso (0,20) e o mínimo de trechos escritos para ele (10);
- os guardrails (seção `[guardrails]`, brief 059): o máximo de propostas (15), o mínimo de petições por proposta (3), os alarmes falsos que não vão no pedido e os tokens de saída usados no custo provável (6.000);
- o catálogo de elementos e o mapa em uso (seção `[elementos]`, brief 043), que têm de ser da mesma versão;
- seis chaves que o código não lê, cada uma com um comentário que diz isso: ficam porque documentam escolhas declaradas;
- janela de horário da conferência local, que o responsável define (de 24 horas ou menos; o plano sugere a noite);
- valor do salário mínimo de 2026, com o decreto que o fixou e a data da conferência: R$ 1.621,00, pelo Decreto 12.797, de 23/12/2025, conferido em 21/11/2026. A alçada do juizado fica em R$ 64.840,00;
- a data da conferência da lista de DDDs inexistentes;
- modo de chamada: uma a uma ou em lote (no MVP, uma a uma).

Mudar do MVP para o piloto é, em grande parte, mudar valores aqui.

**`config/gasto.toml`** — Só os valores de gasto: alerta de US$ 30 e corte de US$ 100, sendo US$ 100 o orçamento do mês. Fica num arquivo à parte para ser fácil de achar, e é congelado durante a rodada como os demais (5.12.2).

### 2.2 Dados que o responsável aprova

**`dados/catalogo/tipos.json`** — A lista de tipos de peça que a fábrica produz. Cada tipo tem:
- o rótulo exato da lista consolidada;
- família, perfil processual e classe de risco;
- modelo redator e quantidade de peças;
- se depende de uma peça ou decisão anterior, o que muda o cartão de revisão (5.9);
- os itens da lista de conferência que se aplicam a ele (Anexo B).

No MVP, três entradas:

| Tipo | Classe | O que testa |
|---|---|---|
| Petição Inicial em Juizado Especial Cível | Médio | Ficha, fatos, pedidos, valor e alçada |
| Embargos de Declaração | Alto | Coerência com uma decisão anterior fictícia. O rótulo é o dos embargos fora do juizado: a lista consolidada tem rótulo próprio para "Embargos de Declaração em Juizado Especial", e por isso a matriz nunca gera estes embargos em juizado (trava no Anexo A) |
| Manifestação sobre Aviso de Recebimento Negativo | Baixo | O caminho barato (Haiku), restrito a pedidos simples: informar novo endereço, pedir renovação da diligência no mesmo endereço ou dar ciência e pedir prazo. A matriz não gera pedido de citação por edital nem de pesquisa de endereço em sistemas |

**`dados/estruturas/familias/<familia>.json`** — O esqueleto comum de uma família de peças. Exemplo: toda petição inicial tem endereçamento, qualificação, fatos, fundamentos, pedidos e valor da causa. Cada bloco tem nome, ordem, se é obrigatório e uma descrição curta. É o primeiro nível da estrutura.

**`dados/estruturas/perfis/<perfil>.json`** — O que muda conforme o rito ou o juízo dentro da família. Exemplo: a inicial no Juizado Especial Cível não pede citação por edital e tem limite de valor. Acrescenta, retira ou ajusta blocos da família. É o segundo nível. Cada perfil também lista os **pedidos acessórios padrão** admitidos (por exemplo, `citacao_reu` e `producao_provas`), que a comparação com a ficha aceita mesmo sem estarem na ficha (Anexo D).

**`dados/estruturas/acrescimos/<tipo>.json`** — O que é próprio de um único tipo. Exemplo: os embargos de declaração apontam a omissão, a contradição, a obscuridade ou o erro material da decisão. É o terceiro nível, e muitos tipos não precisam dele.

**`dados/matrizes/<tipo>.json`** — As variações que se quer cobrir no tipo: matéria e tese principal; polo e tipo de parte; complexidade; momento processual; estilo. Também o teto por matéria (nenhuma matéria passa de 25% das peças do tipo, isto é, de 2 em 10) e, nos embargos, a distribuição dos defeitos: 2 omissões totais, 3 omissões parciais, 2 contradições, 2 obscuridades e 1 erro material. Os valores possíveis e a distribuição de cada eixo são os do Anexo A.6.

**`dados/normas/tabela_normas.json`** — Os dispositivos de lei que as peças podem citar. Cada um tem:
- texto vigente;
- diploma e assunto (o assunto permite ao programa achar um dispositivo do mesmo assunto com função diferente, para o erro de função trocada);
- função: requisito, prazo, competência, exceção, consequência ou definição;
- os tipos de peça em que se aplica (campo `tipos`);
- fonte e data da conferência.

Peça que cita algo fora da tabela é reprovada, salvo a norma que o responsável citou numa correção que continua valendo (brief 056, 5.6). **`dados/normas/formas_de_norma.json`** (brief 047) lista as formas de citar norma que o programa procura além dos artigos: atos com número, leis pelo nome, súmulas e temas, siglas de julgado e jurisprudência sem fonte. Na preparação, o programa mostra, para cada tipo, quantos dispositivos do trecho da tabela têm par (mesmo diploma, mesmo assunto, função diferente), para que o responsável saiba antes de rodar se o tipo pode receber a função trocada (5.1).

**`dados/travas/travas.json`** — As regras que impedem combinações impossíveis, uma por linha. Cada trava tem:
- a condição, escrita como uma lista de condições simples que precisam valer todas juntas. Cada condição tem um campo da visão das travas (Anexo A.5), uma operação (`igual`, `diferente`, `maior`, `menor`, `na_lista`, `fora_da_lista`, `vazio` ou `preenchido`) e um valor, uma lista de valores ou outro campo para comparar (`vazio` e `preenchido` não levam valor). Exemplo: `[{"campo": "processo.rito", "op": "igual", "valor": "juizado_especial_civel"}, {"campo": "autor.categoria", "op": "fora_da_lista", "valor": ["pessoa_fisica", "mei", "microempresa", "empresa_pequeno_porte"]}]`. Uma condição com "ou" vira duas travas. Uma função curta avalia essas listas, sem executar texto como código e sem linguagem própria;
- o efeito: `proibe` ou `exige` e, no segundo caso, o campo exigido, que precisa estar `preenchido`;
- a base legal;
- os dispositivos da tabela a que se liga.

Há pelo menos uma trava que **proíbe** uma combinação cruzando campos (juizado especial cível com pessoa jurídica de direito público no polo ativo, art. 8º, § 1º, da Lei 9.099/1995) e uma que **exige** um campo quando outro tem certo valor (se o pedido da manifestação sobre aviso de recebimento negativo for informar novo endereço, a ficha precisa ter o novo endereço). A lista completa está no Anexo A.5.

**`dados/conferencia/lista_conferencia.json`** — A lista de conferência do Anexo B: cada item com nome, pergunta, quem confere, se é eliminatório e a que tipos se aplica.

**`dados/conferencia/termos_inequivocos.json`** — Os termos que reprovam direto, cada um com o motivo e a norma de hoje. Ponto de partida, da seção 6.1 do plano: prazo em quádruplo para contestar ou recorrer, exceção de incompetência no processo civil e pedido juridicamente impossível como causa de inépcia. A IA pode propor outros termos para os 3 tipos, e só entram os que forem erro em qualquer contexto.

**`dados/conferencia/palavras_ignoradas.json`** — As palavras que a âncora da omissão não conta como termos principais (Anexo E).

**`dados/conferencia/feriados_nacionais.json`** — Os feriados nacionais de 2026, para a contagem de prazo em dias úteis.

**`dados/erros/catalogo_erros.json`** — O catálogo de erros plantados do Anexo C: cada tipo de erro com a origem, os tipos de peça a que se aplica, o item principal e os itens aceitos.

**`dados/ficticios/listas_ficticias.json`** — As listas de onde os dados fictícios são sorteados: ruas e bairros inventados; cidades reais com a faixa de CEP de cada uma; profissões. Documentos, números de processo, telefones e e-mails não vêm daqui: são criados por programa. Nomes e OAB são marcadores fixos (5.2).

**`dados/ficticios/reais_permitidos.json`** — Os nomes reais que podem aparecer na peça: tribunais, juizados e comarcas; cidades e estados; entes públicos; sistemas e cadastros do processo; órgãos e siglas institucionais; nomes de leis e códigos; cargos e formas de tratamento forense; expressões latinas de uso jurídico. Nome de pessoa ou de empresa que não estiver aqui nem for um marcador de nome não pode aparecer.

**`dados/ficticios/reais_proibidos.json`** — Nomes de bancos, companhias aéreas, operadoras de telefonia, varejistas e outras empresas reais que costumam aparecer em processos. Serve para o detector reprovar a peça em que o modelo, por hábito, escreveu uma marca real. Não contém nenhum nome de `testes/dados/reais_reservados.json` (5.2).

**`dados/base/`** — Os dados da base de petições-modelo (7.5): `casos_base.json`, os 20 casos; `campos_padrao.json`, os campos entre colchetes que substituem todo dado de identificação; `enderecamentos.json`, a fórmula fixa do endereçamento de cada tipo, com o código do elemento (C01), a versão e a origem (brief 043).

**`dados/elementos/`** — O catálogo de elementos aprovado pelo responsável, o mapa dos tipos e as variantes aprovadas (7.6 e 7.10). Cada versão do catálogo é um arquivo novo. `grupos_de_leitura.json` diz, por código de elemento, o que é formal, repetido ou próprio do caso (7.8, item 7).

**`dados/acervo/regras_de_forma.json`** — As trocas de forma que valem para o banco inteiro, sem IA (7.11). A primeira, `F0001`, troca a lacuna `___`, `___ª` ou `___º` por `[Nº]` quando a palavra seguinte é Vara, Juizado, Região, Turma, Câmara, Zona, Junta ou Seção. A segunda, `F0002` (brief 061), tem `especie: "citacao_completa"`: põe a lei, com o número, em toda citação (7.13).

**`dados/normas/nomes_das_leis.json`** — De cada lei, os nomes e as siglas com que o texto a chama e o complemento que cada um ganha ("CDC" → "CDC – Lei 8.078/90"). Lei nova entra com uma linha.

**`dados/acervo/citacoes_resolvidas.json`** — As citações que o programa não completa sozinho e que o responsável resolveu (brief 062): petição, texto que sai e texto que entra. Valem só na petição da linha. Lido pela `F0002` (7.13).

### 2.3 Instruções aos modelos

**`instrucoes/ficha.md`** — O texto enviado ao Haiku para criar o caso fictício de uma combinação: fatos, datas, valores e documentos mencionados, nos campos do Anexo A. Nos tipos que dependem de peça anterior, cria também a decisão fictícia que a peça vai atacar, com o defeito que a matriz pediu e a âncora (Anexo E). Proíbe dados reais e nomes de juiz ou servidor (só o cargo), manda registrar na ficha todo valor que a peça vá usar, inclusive somas e dobros, e exige o formato JSON.

**`instrucoes/redacao.md`** — O texto enviado ao redator para escrever a peça a partir da estrutura, da ficha e do trecho da tabela. Manda seguir os blocos na ordem, citar só o que está na tabela, não inventar fatos fora da ficha, não calcular valores novos (usar só os valores da ficha) e não usar nenhum nome de pessoa ou de empresa além dos marcadores da ficha. A versão do arquivo é gravada em cada peça.

**`instrucoes/extracao.md`** — O texto enviado ao Haiku para extrair da peça, em formato estruturado:
- nomes, com o papel de cada um;
- documentos e números (CPF, CNPJ, OAB, número do processo, protocolos);
- valores, cada um com o texto como aparece na peça, o valor em centavos, inclusive os escritos por extenso, e o **lugar** em que aparece: `fatos` (a narrativa), `pedido` (com o pedido a que pertence), `valor_causa` ou `outro` (por exemplo, a fundamentação da competência). `valor_causa` é só o bloco formal do valor da causa, e `pedido`, só o bloco dos pedidos; um valor citado na fundamentação, mesmo o valor da causa ou o teto de 40 salários mínimos, é `outro`. Entram só quantias em dinheiro. Prazos ("5 dias úteis"), quantidades ("2 parcelas") e limites escritos em salários mínimos ("40 salários mínimos") não são valores e não entram na lista. O lugar é o que permite ao programa aplicar as regras do Anexo D sem julgar o papel do número no texto;
- datas, cada uma com o texto como aparece e a data completa ou parcial;
- comarca e juízo, com o texto como aparece;
- pedidos, cada um classificado na lista de naturezas do tipo (Anexo A) ou, quando não cabe em nenhuma, como `outro`, com o texto do pedido;
- peças anteriores mencionadas;
- data da peça.

O programa de regras compara essa extração com a ficha, pelas regras do Anexo D. No cartão de revisão, ela é só um auxílio: a referência é a ficha, mostrada ao lado.

**`instrucoes/checklist.md`** — A lista de itens de passa ou não passa do Anexo B respondida pelo Haiku, com os itens eliminatórios marcados e só os itens que se aplicam ao tipo. A resposta sai em JSON, item por item, com o trecho que justifica. Na mesma resposta, as notas de estilo de 1 a 5 (clareza, concisão, linguagem técnica), que só são registradas.

**`instrucoes/conferente_local.md`** — O texto curto enviado ao modelo local para responder os itens de coerência, peças anteriores e texto genérico (Anexo B). Pede resposta em JSON curto.

**`instrucoes/opus_desempate.md`** — O texto enviado ao Opus em três situações: quando o Haiku e o modelo local discordam num item; para conferir todos os itens das peças de risco alto; e para responder os itens do conferente local numa peça de risco médio que esperou mais de 72 horas (5.12.4). Pede decisão por item com justificativa.

**`instrucoes/plantar_erro.md`** — Dois textos:
- um enviado ao Opus para criar uma cópia da peça com um erro do tipo pedido (Anexo C), sutil ou direto conforme o pedido. O Opus não devolve a peça inteira: devolve o trecho original, copiado literalmente, e o trecho novo que o substitui. O programa faz a troca;
- outro enviado ao Sonnet, que não sabe qual erro foi pedido, com a original e a cópia, para dizer, escolhendo entre os itens da lista de conferência que se aplicam ao tipo (Anexo B, menos `semelhanca` e `marca`), que item o erro viola, descrever o erro e dizer se a troca criou algum outro problema.

**Da base de petições-modelo, fora da esteira** (seções 7.5 a 7.11), todas para o Opus:
- **`instrucoes/base_redacao.md`** e **`instrucoes/base_conferencia.md`** — escrever e conferir a petição-modelo;
- **`instrucoes/classificar_correcao.md`** — transformar o motivo de uma reprovação em regra do programa, orientação ao redator ou pergunta ao conferente;
- **`instrucoes/atualizar_trecho.md`** — manter ou atualizar um trecho parecido de outra petição;
- **`instrucoes/triar_trechos.md`** — dizer, de até 20 trechos numerados, quais a correção muda e se o texto corrigido serve a todas as petições que o têm;
- **`instrucoes/conferir_trocas.md`** — dizer, de até 10 trocas numeradas, quais servem (brief 058; no lugar de `confirmar_troca.md`, sem uso) e, de cada norma que o texto novo acrescenta, se ela sustenta a frase (brief 059);
- **`instrucoes/propor_guardrails.md`** — ler os problemas confirmados nos lotes e propor regras para os erros que se repetem (brief 059; 7.7);
- **`instrucoes/sugerir_elemento.md`** — sugerir o elemento de um trecho que não tem;
- **`instrucoes/classificar_variante.md`** e **`instrucoes/propor_variantes.md`** — dizer a variante de um trecho já escrito e propor as variantes de um elemento.

Toda frase que orienta o modelo fica nesses arquivos; o código só monta os dados do pedido (brief 043).

### 2.4 Testes

Todos os testes precisam passar antes do ensaio. Nenhum teste chama a API ou o Ollama de verdade.

- **`test_regras.py`** — com peças de exemplo, cada regra reprova o que deve e aprova o que deve, inclusive alçada, prazo em dias úteis e termos inequívocos.
- **`test_travas.py`** — as condições das travas, inclusive as que cruzam campos, proíbem e permitem as combinações certas, nos dois efeitos (proíbe e exige); cada operação, inclusive `fora_da_lista`, `vazio` e `preenchido`; e a montagem da visão das travas a partir de fichas de exemplo.
- **`test_ancora.py`** — a âncora do defeito nas fichas de embargos, com fichas de exemplo certas e erradas para cada tipo de defeito, inclusive omissão total e parcial, e a extração dos termos principais, com exemplos em que o corte em 6 letras junta palavras diferentes e em que separa formas da mesma palavra (Anexo E).
- **`test_comparacao.py`** — as regras de tolerância do Anexo D com os exemplos de `testes/dados/comparacao_exemplos.json`: cada forma aceita passa, cada diferença real reprova. Inclui o caso da alçada e do salário mínimo em cada lugar (`fatos`, `outro`, `pedido` e `valor_causa`) e uma ficha com valor igual ao salário mínimo ou à alçada, que `fichas.py` recusa.
- **`test_citacoes.py`** — as formas compostas de citação (múltipla, com parte do artigo, por intervalo e elíptica) e o conjunto de 50 formas de `testes/dados/citacoes_50.json`, resolvido em 100%.
- **`test_ficticios.py`** — gera milhares de documentos, contatos e empresas fictícios: nenhum documento com dígito verificador válido, nenhum telefone com DDD existente, todo e-mail em `.example`, toda OAB e todo nome iguais aos marcadores fixos.
- **`test_dados_reais.py`** — planta dados reais de exemplo numa peça (documento válido, banco real, empresa aérea real, número de processo válido, OAB diferente do marcador, nome de pessoa que não é marcador, DDD real) e confere que o detector pega todos; planta os nomes de `testes/dados/reais_reservados.json`, que o detector não conhece, com a lista de proibidos vazia, e confere 100% pela regra de nome que não é marcador; confere também que nenhum nome reservado aparece em `fabrica/` nem em `dados/`; confere o contrário: termos jurídicos e nomes permitidos (SISBAJUD, Serasa, CNJ, expressões latinas, nomes de tribunais) não são acusados.
- **`test_estado.py`** — peças em cada estado, inclusive interrompidas no meio e com arquivo temporário deixado pela metade: o condutor decide o próximo passo certo, ignora o arquivo incompleto, para na terceira versão e aplica a regra do modelo local indisponível por classe, inclusive o pedido que não cabe no contexto (5.12.4).
- **`test_congelamento.py`** — muda uma letra num arquivo congelado e confere que a rodada para antes do passo seguinte; o mesmo com o `gasto.toml`.
- **`test_erros_programa.py`** — gera cada erro de regra feito por programa em peças de exemplo e confere que os programas de regra o pegam no item certo, e que o valor e a data trocados nunca coincidem com um valor, uma soma ou uma data da ficha (Anexo C.1).
- **`test_formatos.py`** — arquivos fora do formato são recusados: campo faltando, campo a mais, tipo errado.

Acréscimos do método, para que cada fase tenha critério verificável:
- **`test_entrega.py`** — num repositório git temporário: `entregar.sh` recusa commit com o gate vermelho, recusa quando há arquivo alterado fora do manifesto, commita só os arquivos do manifesto; `trava_git.sh` bloqueia `git add`, `git commit` e `git push` digitados e deixa passar `git status` e `entregar.sh`.
- **`test_config.py`** — falta de um valor obrigatório em `config.toml` ou `gasto.toml` para o programa antes de qualquer chamada.
- **`test_estatistica.py`** — o intervalo de Wilson de 95% bate com os números da v10: 80 em 100 dá de 71% a 87%; 32 em 40 dá limite inferior de 65,2%; 28 em 35 dá 64,1%; 5 em 5 dá de 57% a 100%; 2 em 25 dá de 2% a 25%.
- **`test_gasto.py`** — a previsão pessimista soma o gasto registrado, os pedidos enviados e não coletados e o pedido novo; o pedido que faria passar do corte não é enviado; o alerta dispara no valor do `gasto.toml`.
- **`test_api_claude.py`** — com cliente falso: todo pedido leva o formato de saída estruturada, o nível de esforço e o teto de saída da tarefa; nenhum pedido leva teto de tokens de raciocínio, uso forçado de ferramenta, parâmetros de amostragem nem troca automática de modelo; as três novas tentativas seguem as esperas de 30 segundos, 2 minutos e 8 minutos; resposta recusada ou cortada vira resposta fora do formato; o pedido é gravado antes de ser enviado.
- **`test_modelo_local.py`** — a conferência dentro da vez, com a fila falsa do `porteiro`; o pedido maior que o `num_ctx` pela estimativa pessimista não é enviado; o `num_ctx` vai sempre explícito.
- **`test_decisao.py`** — as regras do Anexo B.3, item por item, inclusive o caso do risco alto em que Haiku e modelo local concordam em "não passa" e o Opus diz "passa"; as quatro categorias do motivo; as notas de estilo fora do veredito.
- **`test_publicacao.py`** — nenhum arquivo sai de `publicacao.py` sem a marca "DOCUMENTO SINTÉTICO — FICTÍCIO" (no texto, no `.json` e no rodapé e nas propriedades do `.docx`).

Consolidados no brief 023 a partir dos relatórios dos briefs 004 a 023 (acréscimos do método):
- **`conftest.py`** (brief 006) — bloqueia a rede em toda a sessão de testes: abrir conexão (AF_INET e AF_INET6, inclusive 127.0.0.1) falha com "teste tentou usar a rede".
- **`test_arquivos.py`** (brief 004) — `fabrica/comum/arquivos.py`: gravação atômica, leitura pelos modelos de `formatos.py`, nada gravado fora de `saida/` e a única regravação permitida de `rodadas.json`.
- **`test_registro.py`** (brief 004) — `fabrica/comum/registro.py`: chamadas e ocorrências acrescentadas, nunca reescritas, e lidas de volta pelos modelos.
- **`test_fichas.py`** (brief 015) — `fabrica/fichas.py` e os comandos `fichas` e `ensaio`, com cliente falso: abertura da rodada, bases, conferência da ficha, retorno, troca e casa vazia.
- **`test_redacao.py`** (brief 016) — `fabrica/redacao.py`, com cliente falso, a estrutura do `preparar` e uma ficha pronta.
- **`test_conferencia_etapas.py`** (brief 017) — as etapas de extração, programas, checklist e conferente local, com clientes falsos e as fichas e rascunhos do ensaio.
- **`test_revisao.py`** (brief 020) — `fabrica/revisao.py` e o comando `revisar`: ordem dos cartões, perguntas, correção antes de confirmar e concordância.
- **`test_erros_opus.py`** (brief 021) — as cópias do Opus e a verificação do Sonnet em `erros_plantados.py`, com Opus, Haiku e Sonnet falsos: plano das vagas, troca única, descartes e amostras.
- **`test_teste_conferentes.py`** (brief 022) — `fabrica/teste_conferentes.py` e o comando `testar`: fechamento do banco, peças do teste e as cinco taxas com margem de Wilson.
- **`test_relatorios.py`** (brief 023) — `fabrica/relatorios.py`, `relatorio` e `ensaio --fechar`: cada item de 5.11 na ordem, as ressalvas, os limites e o fechamento do ensaio em cada motivo de recusa.
- **`test_integracao.py`** (brief 018; ampliado no 023) — os módulos de verdade ligados pela lista de etapas, com clientes falsos, numa pasta com repositório git próprio; no 023, o ensaio inteiro pelos comandos até `ensaio --fechar`.

Da base, da revisão e do modelo local (briefs 030 a 046), cada um com o cliente falso da API e pasta temporária:
- **`test_adaptacao_aos_padroes.py`** — digest, recusa sem segundo pedido e entrega em dois commits.
- **`test_base.py`**, **`test_elementos.py`** e **`test_enderecamento.py`** — o comando `base`; o catálogo, os marcadores e o banco; a fórmula do endereçamento e o comando que a põe nas petições já aprovadas.
- **`test_revisao_trechos.py`**, **`test_atualizacao.py`** e **`test_interface.py`** — os formulários e as correções; as versões e as petições parecidas, com a interrupção depois de cada gravação; o servidor da página.
- **`test_pendencia.py`** — a regra do que está a revisar, linha por linha da tabela de 7.8.
- **`test_revisao_fabrica.py`** (brief 046) — as petições do ensaio e da rodada na página: o que aparece, a leitura às cegas, a resposta igual à das perguntas do Terminal e a interrupção depois de cada gravação.
- **`test_sugestao_elemento.py`** e **`test_variantes.py`** — as sugestões de elemento e as variantes.
- **`test_norma_do_responsavel.py`** (brief 056) — o texto do responsável sempre entra, e a IA continua sem inventar norma.
- **`test_propagacao_local.py`** (brief 057) — as perguntas à LLM local, cada condição de caso difícil, a vez do porteiro, a queda no meio, o envio à API só pelo botão, a página e o programa de comparação.
- **`test_api_le_e_confere.py`** (brief 058) — a API lê e confere, a LLM local escreve; a correção que obriga a escolher uma norma; a conferência em grupos; o aviso dos 20%; e "Repor o subtítulo".
- **`test_guardrails.py`** e **`test_so_esta_peticao.py`** (brief 059) — a regra que só vale depois de aprovada, em todas as portas; as propostas dos lotes; a conferência norma por norma; a correção que fica numa petição; e os dois avisos antes de salvar.
- **`test_campos_candidatos.py`**, **`test_campos_mapa.py`** e **`test_campos_comandos.py`** (brief 060) — os números que são candidatos e os que ficam fora; a B07 inteira; a conferência da resposta, a conta e o resumo; o envio, o limite, a queda, a petição corrigida e a amostra.
- **`test_conserto_montar.py`**, **`test_conserto_conferir.py`**, **`test_conserto_aplicar.py`** e **`test_conserto_comandos.py`** (brief 062) — o que vai no pedido; o que o programa e a outra IA barram, com as correções reais da `L10_055`, da `L14_057` e da `L06_034`; a queda no meio da gravação, a ficha nova, o desfazer da petição inteira e a leitura que não se repete; os quatro comandos, o limite e a retomada.
- **`test_exportacao_lista.py`**, **`test_exportacao_modelos.py`** e **`test_exportacao_dispositivos.py`** (brief 050) — a lista inteira a partir dos dados; o campo que sai vazio e o que sai inteiro; a versão; um só modelo por componente formal; e cada forma de citar artigo, parágrafo, inciso e alínea.
- **`test_exportacao_componentes.py`**, **`test_exportacao_paragrafos.py`** e **`test_exportacao_classificacao.py`** (brief 051) — as posições, a cobertura e o trecho sem código; os 27 exemplos de corte; as três tentativas, a chave, a vez do porteiro, a interrupção, a amostra e o comando.
- **`test_exportacao_normas.py`** e **`test_exportacao_exportar.py`** (brief 052) — a leitura das normas de uma petição e o item de cada uma; as tabelas do brief; o arquivo da petição; um caso de cada motivo de recusa; a volta do texto com os exemplos; duas exportações iguais; e nenhuma conexão.
- **`test_citacao_completa.py`** (brief 061) — cada nome da tabela, o que já é completo e o que não se mexe, as 24 citações da base, duas aplicações iguais a uma, o leitor antes e depois, o banco, o desfazer, a petição nova, a peça da rodada e a rodada aberta antes.
- **`test_acervo.py`** e **`test_propagacao.py`** (brief 054) — o banco inteiro, com lotes e rodada falsos: o alcance, as três camadas, o limite de gasto, a queda em cada gravação, o desfazer, as dúvidas e as rotas da página.
- **`test_medicao_modelo_local.py`** — o programa de medição do modelo local.
- **`test_vez_do_modelo_local.py`** (brief 045) — nenhum envio fora da vez; a recusa, a vez pedida de volta e os avisos; as conferências em lote, com a ordem das etapas e os vereditos de antes. O `conftest.py` barra as três funções do arquivo do porteiro que falam com o mundo.
- **`test_cerca.py`** e **`test_correcoes_antes_do_ensaio.py`** — as marcas do material e as correções do brief 042.

### 2.5 Saída

**`saida/`** — Tudo que a fábrica produz, por etapa: pedidos, respostas, fichas, rascunhos, conferências, aprovadas, erros, cartões, pacotes, registro e relatórios; e, da base de petições-modelo, a base, o banco de exemplos, as correções e os elementos. Fica fora do controle de versão e nada é apagado, para que qualquer resultado possa ser rastreado até a origem.

---

## 3. Contratos de dados

Todos os contratos ficam em `fabrica/comum/formatos.py`, como modelos do Pydantic 2 estritos: `extra="forbid"` e modo estrito, de modo que campo faltando, campo a mais e tipo errado são recusados. Todo arquivo é validado ao gravar e ao ler. Os mesmos modelos geram o esquema JSON enviado à API e ao Ollama para as respostas estruturadas. Valores em dinheiro sempre em centavos, como número inteiro; datas sempre ano-mês-dia.

```
Ficha            campos do Anexo A: comuns (A.1), da Petição Inicial em Juizado Especial Cível (A.2),
                 dos Embargos de Declaração (A.3), da Manifestação sobre Aviso de Recebimento Negativo (A.4)
VisaoTravas      tipo, processo.rito, materia, autor.categoria, autor.capaz, autor.preso, reu.categoria,
                 reu.capaz, reu.preso, valor_causa_centavos, alcada_centavos, defeito.tipo,
                 defeito.ancora.argumento_id, defeito.trecho_mencao, pedido_ar,
                 aviso_recebimento.motivo_devolucao, novo_endereco, meio_nova_diligencia, nova_diligencia (Anexo A.5)
Trava            condicoes[] (campo, op, valor | lista de valores | outro campo), efeito (proibe | exige),
                 campo_exigido, base_legal, dispositivos[]
Dispositivo      id, diploma, artigo, paragrafo, assunto, funcao, texto_vigente, tipos[], fonte, data_conferencia
Pedido (à API)   rodada, peca, tarefa, modelo, esforco, teto_saida, partes do pedido na ordem fixa (seção 7),
                 esquema de saída quando a resposta é JSON
Resposta         pedido de origem, modelo, conteúdo como chegou, motivo de parada, tokens
Rascunho         texto .md e metadados de origem: ficha, estrutura, versão das instruções, modelo, versão (v1 a v3)
Extracao         nomes[] (papel), documentos[], valores[] (texto, centavos, lugar: fatos | pedido | valor_causa | outro,
                 pedido a que pertence), datas[] (texto, data completa ou parcial), comarca, juizo, pedidos[]
                 (natureza ou outro, texto), pecas_anteriores[], data_peca
Conferencia      extração, resultado por item (resposta, quem respondeu, trecho), caminho de cada item até a resposta
                 final (Anexo B.3), notas de estilo, alertas, veredito (aprovada | refazer | descartada),
                 categoria do motivo (conteudo | semelhanca | ambos | formato)
CopiaComErro     copia, original, trecho original, trecho novo, tipo_erro, sutil, criador
Gabarito         copia, original, origem (programa_regra | programa_julgamento | opus), tipo_erro, sutil,
                 item_principal, itens_aceitos, criador, verificador, item_apontado_pelo_verificador,
                 amostra (vazio | aceita | rejeitada) (Anexo C.4)
Descartada       copia, original, tipo_erro, sutil, criador, conferencia_que_falhou (programa | verificador),
                 item_apontado_pelo_verificador, outro_problema, motivo (outro_problema | outro_item | nao_viu_erro),
                 amostra (vazio | erro existe | erro não existe) (Anexo C.4)
Cartao           id, tipo de cartão (revisão, ensaio, amostra de 10 cópias, amostra das descartadas,
                 leitura de publicação), etapa (1 ou 2), conteúdo mostrado
RespostasCartao  id do cartão, veredito da ficha, veredito da peça, dado real (sim ou não, trecho),
                 citações marcadas como não resolvidas, data da confirmação
Rodada           id (e01... para ensaios, r01... para rodadas), semente, impressões digitais congeladas,
                 ensaio aprovado de origem, estado (aberta, parada, encerrada, inválida)
Chamada          modelo, tokens de entrada, de cache, de raciocínio e de saída, custo, duração, peça
Ocorrencia       tipo (pausa, parada, intervenção, contexto), causa, início, fim, peça
Metadados (.json do pacote)
                 tipo (rótulo exato), classe de risco, família, perfil, matéria, tese, polo, complexidade, estilo;
                 ficha completa, identificador do processo fictício e semente; modelo redator, nível de esforço,
                 versão das instruções e custo; versão da tabela de normas; resultado de cada conferência, item por
                 item, e se a conferência local rodou; marca de sintético
```

Do banco inteiro (brief 054, 7.11):

```
CorrecaoClassificada  ganha depende_do_caso, trocas[] (de, para), termos_de_busca[], busca_completa e
                      falta_de_norma (brief 056); normas_proibidas[] (brief 057)
Reprovacao            uma linha por trecho reprovado e classificado, também sem motivo
VersaoAcervo          petição, número, causa, camada, ação (trocar | desfazer | refazer), parte, texto antigo e
                      novo, SHA-256 do original; gravada por último
Propagacao            trecho que a correção não mudou: mantido, dúvida ou respondida, com o motivo, a proposta e
                      esgotada (a API escreveu e não resolveu; brief 058)
Triagem               as respostas da triagem por texto: muda | mantem | precisa_da_peticao | dificil, vale_para_todas
                      e quem respondeu (api | local; brief 057)
ReescritaUnica        o texto idêntico em várias petições, decidido uma vez: confirmada | mantida | dúvida (brief 055);
                      conferida e esgotada (brief 058)
ConferenciaDeTrocas   um pedido de conferência inteiro, troca por troca: serve | nao_serve | sem_resposta |
                      barrada (pelo programa), quem escreveu e o que se viu em outro trecho (brief 058);
                      normas[] acrescentadas, com a frase, sustenta (sim | nao) e o porquê (brief 059)
DecisaoGuardrail      id, situação (aprovado | desligado), texto, texto anterior e quando; vale a última (brief 059)
LeituraDosProblemas   a leitura dos problemas dos lotes: impressão do arquivo, pedido, propostas e descartadas,
                      com o porquê (brief 059)
EventoExemplo         ganha so_esta_peticao e versao_escrita; OrigemVersao, so_esta_peticao (brief 059)
NormaDoResponsavel    a norma que ele citou e que não está na tabela: entrou | saiu, trecho, diploma, artigo,
                      parágrafo, inciso, alínea, origem, correção, fonte, o que diz e data (brief 056)
ComparacaoLocal       a LLM local contra a API, texto por texto, em saida/medicoes/ (brief 057)
RegraDeForma          id, nome, lacunas, palavras seguintes e o texto que entra
```

Os campos da ficha ficam em `formatos.py` exatamente como no Anexo A. Por isso, uma área nova do direito muda este arquivo além dos dados.

---

## 4. Esquema de dados — pontos que não são óbvios

**Não há banco de dados.** O estado da fábrica são os arquivos de `saida/`. `estado.py` não guarda nada próprio: descobre o ponto de cada peça olhando os arquivos. Se o programa for interrompido, a próxima execução retoma do ponto certo.

**Gravação atômica.** Todo arquivo é gravado primeiro num arquivo temporário e só depois renomeado para o nome final. Um arquivo pela metade nunca aparece com o nome final, e por isso `estado.py` pode confiar nos arquivos; o temporário que sobrar é ignorado.

**Nada é sobrescrito nem apagado.** Uma refação gera arquivo novo (`_v2`, `_v3`). As exceções estão nos registros de decisão 001 (`rodadas.json`) e 003 (`complemento.json`), sempre com a cópia do anterior; `saida/preparacao/` é refeita pelo `preparar` (brief 027). Gerar de novo, com a mesma semente ou com outra, abre uma rodada nova.

**Nomes padronizados.** Rodada, tipo, número da peça e versão no nome: `r01_embargos_declaracao_007_v2.md`. Cada execução das 30 peças é uma rodada, com identificador e semente próprios em `saida/rodadas.json`. Os ensaios usam `e01`, `e02`... e a rodada do MVP começa em `r01`. O relatório sempre diz de qual rodada são os números.

**Resposta de modelo é guardada como chegou.** `saida/respostas/` guarda a resposta sem conserto. Resposta fora do formato nunca é corrigida com expressão regular: faz-se um novo pedido (seção 7). A normalização do Anexo D e do Anexo E roda sobre cópias, na hora da comparação, e nunca sobre o texto guardado.

**Respostas do responsável não mudam depois de gravadas.** O comando `revisar` grava `saida/cartoes/<id>_respostas.json` uma vez só: pela página, ao aplicar a revisão de uma petição sem nada a revisar (brief 046); pelo Terminal, depois da confirmação; e a segunda etapa do cartão, com o veredito da fábrica, só é gerada a partir desse momento. Mudar depois quebraria a leitura às cegas. Nenhum arquivo de `saida/` é editado à mão (5.12.3).

**Origem obrigatória.** Toda peça guarda a origem: ficha, estrutura, versão das instruções e modelo. Toda chamada é registrada com custo em `chamadas.jsonl`, que é a fonte única do controle de gasto e dos relatórios.

**Congelamento.** No início de cada rodada, `congelamento.py` grava em `saida/rodadas.json` a impressão digital (um código tirado do conteúdo, que muda se uma letra mudar) de cada arquivo de `dados/`, de `instrucoes/`, de `config/config.toml` e `config/gasto.toml`, e da versão do código (a do controle de versão, que precisa estar sem mudanças pendentes). Detalhe em 5.12.2.

**Cópias de treino sem a marca não existem no MVP.** Nenhum arquivo sai da fábrica sem a marca. Quando existirem (Fase 4 do plano), ficam numa pasta própria fora de `saida/pacotes/` e de qualquer pasta sincronizada ou compartilhada, só o dono do projeto tem acesso, a origem sintética fica nos metadados de cada arquivo, nunca são publicadas nem entregues a terceiros e são apagadas quando o conjunto de treino que as usou for descartado.

---

## 5. Lógica central

### 5.1 O critério central e o volume do teste

**A conferência precisa pegar pelo menos 80% dos erros plantados nas cópias feitas por IA, e o limite inferior do intervalo de confiança de 95% dessa taxa precisa ficar em pelo menos 65%.**

- O intervalo é calculado pelo **método de Wilson** (`estatistica.py`). Com 100 cópias, o critério exige pelo menos 80 erros pegos; com 80 de 100, a faixa vai de 71% a 87%. A partir de 40 cópias, quem decide é a taxa observada de 80%: o limite inferior de 65% já vem junto.
- Um erro só conta como pego quando a conferência reprova a cópia **e** reprova um dos itens que o gabarito aceita para aquele erro (Anexo C). Reprovar a cópia por outro motivo não conta.
- Esse item aceito precisa ter **passado na original** da cópia, que o teste confere de novo junto com as cópias (5.8). Se a conferência já reprova o item na original, reprová-lo na cópia não mostra que ela viu o erro plantado.

**Viés do Opus, medido.** O Opus cria quatro quintos das cópias com erro e é também conferente avaliado (confere todas as peças de risco alto e desempata as demais). O relatório registra, ao lado do critério central:
1. **Taxa sem o Opus:** mesmo denominador do critério central (as cópias feitas por IA no banco). No numerador, só os erros pegos pelo critério central em que algum conferente que não é o Opus (programas, Haiku ou modelo local) também marcou "não passa" num item aceito que passou na original. Por construção, nunca passa da taxa completa.
2. **Taxa nos erros de julgamento feitos por programa:** erros criados sem nenhum modelo (Anexo C.2). O relatório mostra a contagem ao lado da taxa. Com menos de 5 cópias de julgamento, a taxa é **inconclusiva** e só os casos são listados.

Se a taxa sem o Opus ficar mais de 15 pontos abaixo da taxa completa, o resultado é marcado **dependente do Opus**: o critério continua decidindo, a decisão de escalar registra a ressalva e o piloto passa a exigir um criador de erros que não seja conferente avaliado. Os 15 pontos são escolha declarada antes de rodar, não teste estatístico.

**Volume: cinco cópias com erro para cada peça boa** (ficha e peça aprovadas pelo responsável, 5.12.7): uma feita por programa e quatro pelo Opus, cada uma com um tipo de erro diferente. Todas partem da primeira versão da peça boa. O Sonnet não cria cópias: ele verifica 100% das cópias do Opus, e quem verifica não pode ser criador nem conferente avaliado.

**As cópias por programa se dividem em dois grupos:**
- **erros de regra** (Anexo C.1): os programas de regra precisam pegar 100%; servem de conferência de sanidade;
- **erro de julgamento** (dispositivo com função trocada, Anexo C.2): existe com certeza, mas só um conferente de IA o pega; serve de diagnóstico e de controle do viés do Opus e não entra no critério central.

Cada peça boa recebe um erro de programa, sorteado pela semente da rodada. A função trocada vai para metade das peças boas, arredondada para baixo, escolhidas primeiro entre as que citam algum dispositivo com par na tabela; as outras recebem um erro de regra. Se menos da metade tiver dispositivo com par, todas as que têm recebem a função trocada. Se nenhuma peça de um tipo tiver par, esse tipo fica com zero cópias de julgamento: a medida cobre só os tipos com par, e o relatório mostra quantas cópias de julgamento houve em cada tipo.

**Conta:** com cerca de 25 peças boas, são cerca de 125 cópias, 100 delas feitas por IA. A conta supõe cópias independentes; quatro cópias da mesma original não são de todo, e por isso a faixa real é um pouco mais larga. Com bem menos de 25 peças boas, vale o plano B (5.12.6).

### 5.2 Dados fictícios e o detector de dado real

**Pode ser real, porque é público ou necessário** (lista em `dados/ficticios/reais_permitidos.json`): tribunais, varas, juizados e comarcas; cidades e estados, inclusive o CEP da cidade; entes públicos (União, estados, municípios, INSS e outros da lista); sistemas e cadastros usados no processo (SISBAJUD, RENAJUD, INFOJUD, Serasa, SPC e outros da lista); órgãos e siglas institucionais (CNJ, OAB, Ministério Público, Defensoria); leis, códigos, dispositivos e expressões latinas de uso jurídico; cargos e formas de tratamento forense (Juiz de Direito, Excelentíssimo Senhor Doutor, Meritíssimo); o salário mínimo.

**Nunca pode ser real, e é criado por programa** (`ficticios.py`):

| Dado | Regra | Como o detector confere |
|---|---|---|
| Nome das partes | Marcador evidente, fixo por papel e categoria: "Nome e Sobrenome da Parte Autora" e "Nome e Sobrenome da Parte Ré" para pessoa física; "Razão Social da Parte Autora" e "Razão Social da Parte Ré" para empresa (inclusive bancos, companhias aéreas, operadoras e lojas) | Todo nome com aparência de pessoa ou de empresa que não seja um marcador nem esteja na lista de reais permitidos reprova; coincidência com a lista de reais proibidos também |
| Nome do advogado | Marcador "Nome e Sobrenome do Advogado" | A mesma regra dos nomes das partes |
| CPF e CNPJ | Formato correto, dígito verificador propositalmente inválido | Todo CPF ou CNPJ com dígito verificador válido reprova. O detector calcula o dígito também no formato de CNPJ com letras (cada caractere vale o seu código ASCII menos 48, com os mesmos pesos e o mesmo resto da divisão por 11). A Receita emite CNPJ com letras desde 31/07/2026 (Instrução Normativa RFB 2.229/2024) |
| Número do processo | Padrão do CNJ (sete dígitos, dígito verificador, ano, ramo, tribunal e unidade), com o ramo e o tribunal coerentes com o juízo da ficha e o **dígito verificador propositalmente inválido** (o cálculo oficial é pelo resto da divisão por 97) | Todo número no padrão do CNJ com dígito verificador válido reprova |
| OAB | Marcador "OAB/UF nº 000.000", igual em todas as peças | Qualquer número de OAB diferente do marcador reprova |
| Telefone | DDD inexistente, sorteado da lista 20, 23, 25, 26, 29, 36, 39, 52, 56, 57, 58, 59, 72, 76 e 78. O país usa 67 DDDs (11 a 19, 21, 22, 24, 27, 28, 31 a 35, 37, 38, 41 a 49, 51, 53 a 55, 61 a 69, 71, 73 a 75, 77, 79, 81 a 89 e 91 a 99), e nenhum dos 15 da lista está entre eles. A data da conferência fica no `config.toml` | Telefone com DDD existente reprova |
| E-mail | Domínio terminado em `.example`, reservado para exemplos pela norma da internet (RFC 2606) | E-mail com qualquer outro final reprova |
| Endereço | Rua e número fictícios, de listas inventadas, em cidade real, com o CEP da faixa daquela cidade. Todas as faixas de CEP do país estão distribuídas entre os estados, e um CEP sozinho não identifica ninguém: o que torna o endereço fictício é a rua | O nome da rua precisa estar na ficha. O CEP não é conferido |
| Dados bancários | Código de banco inexistente, fora da lista oficial de participantes do sistema de pagamentos, e banco com nome fictício. Nenhum dos 3 tipos do MVP usa dados bancários; a regra fica pronta em `ficticios.py` | Código de banco da lista oficial reprova |
| Contratos, protocolos e outros números do caso | Prefixo `SINT-` | Número de contrato ou de protocolo sem o prefixo reprova |
| Valores e datas | Sorteados pela matriz | Não se aplica: valores e datas não identificam ninguém |

**Como se confere:**
1. **Por construção:** os dados acima nascem fictícios no programa, sem passar por modelo.
2. **Por detecção:** `dados_reais.py` aplica a coluna da direita. Para os nomes, só procura nomes com aparência de pessoa ou de empresa, para não acusar falsamente termos jurídicos. Conta como nome: duas ou mais palavras com inicial maiúscula fora do início de frase; palavra acompanhada de tratamento (Sr., Sra., Dr.); palavra acompanhada de forma societária (Ltda., S.A., ME, EIRELI); palavra acompanhada de "Banco", "Companhia" ou similar. Todo nome encontrado precisa ser um dos marcadores de nome da ficha ou estar na lista de reais permitidos. O detector ignora os títulos dos blocos da estrutura montada e a marca de documento sintético. A decisão fictícia e a peça não dão nome a juiz, servidor ou membro do Ministério Público, só o cargo; um nome assim, que não é marcador, reprova como qualquer outro. Qualquer achado reprova.
3. **Verificação independente do detector:**
   - **teste com nomes guardados à parte:** `test_dados_reais.py` planta nomes de empresas reais de `testes/dados/reais_reservados.json`, que **não** está em `reais_proibidos.json` e que quem escreve o detector não usa. O detector precisa pegar 100% deles pela regra de "nome que não é marcador"; A garantia não é a cegueira de quem escreve o detector, que roda no mesmo repositório e pode ler o arquivo: é que o teste dos reservados roda com a lista de proibidos vazia, e por isso só passa pela regra de "nome que não é marcador", e que um teste confere que nenhum nome reservado aparece em `fabrica/` nem em `dados/`;
   - **leitura do responsável:** o cartão de cada uma das 30 primeiras versões tem a pergunta fixa "há algum nome, número ou dado que pareça real?", com resposta sim ou não e o trecho. O cartão da leitura de publicação repete a pergunta.

**Como se apura o critério "zero":** não pode haver dado real em nenhuma peça que o responsável leu e que a fábrica aprovou, nem em nenhuma peça publicada. Conta como dado real tudo o que o responsável marcar no cartão e se confirmar, e tudo o que o teste com nomes guardados à parte deixar passar. O que o detector pega e reprova não conta como escape.

### 5.3 O condutor das peças (`estado.py`)

Olhando os arquivos em `saida/`, descobre em que ponto cada peça está: ficha pronta; pedido de redação enviado; rascunho pronto; em conferência; esperando o modelo local; reprovada com refação pendente; aprovada; revisada pelo responsável; publicada. Com isso, decide o próximo passo. Coleta as respostas da API que estão prontas, entrega cada uma à etapa seguinte e conta as refações, parando na terceira versão. Antes de cada passo, pede a `congelamento.py` que confira os arquivos da rodada (5.12.2).

Os módulos de etapa nunca esperam resposta: gravam o pedido e terminam. A coleta é de `estado.py`.

É também em `estado.py` que fica a regra única do que acontece com a peça quando o modelo local não está disponível (5.12.4).

### 5.4 Fichas (`matriz.py`, `ficticios.py`, `fichas.py`)

`matriz.py` sorteia as combinações da matriz respeitando as travas e o teto por matéria, com uma semente gravada, para refazer o mesmo sorteio. Avalia as condições das travas que cruzam campos sobre a visão das travas (Anexo A.5). Sorteia também a data da peça nos tipos com prazo, com pelo menos um dia útil de folga antes do fim do prazo. Os eixos com número fixo são cruzados pelo sorteio; se o sorteio não achar combinação que respeite as travas e o teto em 1.000 tentativas, a matriz volta para a preparação.

`ficticios.py` gera, pelas regras de 5.2: CPF e CNPJ com dígito inválido; número de processo no padrão do CNJ, coerente com o juízo, com dígito inválido; os marcadores de nome e de OAB; telefone com DDD inexistente e e-mail em `.example`; endereço com rua inventada em cidade real e CEP da faixa da cidade; código de banco inexistente; números de contrato e de protocolo com `SINT-`.

`fichas.py` junta, para cada combinação, os dados fictícios e grava o pedido ao Haiku dos fatos do caso, e da decisão anterior quando o tipo depende dela. Quando a resposta chega, confere formato e coerência básica e grava a ficha:
- datas em ordem;
- valor da causa igual à soma dos valores dos pedidos (art. 292, VI, do CPC), e no dano moral, o valor pretendido (art. 292, V);
- alçada respeitada no juizado (até R$ 64.840,00);
- nenhum valor da ficha igual a R$ 1.621,00 ou a R$ 64.840,00;
- fundamentos da ficha todos dentro do trecho da tabela do tipo (5.5);
- cobranças mensais que cabem no tempo (brief 046): o valor que soma mensalidades traz `repeticao` (o id da mensalidade, a quantidade, a primeira e a última data). A ficha é recusada se o valor não for a mensalidade vezes a quantidade; se a quantidade não for o número de meses entre as duas datas, contando as duas; se a última for posterior ao fato que usa o valor ou ao ajuizamento; ou se faltar `repeticao` num valor que é múltiplo inteiro, de 2 para cima, de outro cuja descrição tem "mensal", salvo o dobro de um valor que já a traz;
- travas respeitadas, sobre a visão das travas da ficha pronta;
- nos tipos que dependem de decisão anterior, a **âncora do defeito**, pelas regras do Anexo E.

**Ficha que falha** no formato, em qualquer item acima ou na âncora volta para o Haiku uma vez, com o motivo. Se falhar de novo, é descartada e registrada, e a mesma casa da matriz recebe uma ficha nova, com dados fictícios novos tirados da semente. Como a casa é a mesma, a distribuição da matriz, inclusive a dos defeitos, se mantém. Uma casa recebe no máximo duas fichas novas; depois fica vazia, registrada, e o tipo segue com menos de 10 peças. Tudo isso é operação normal.

**Datas do MVP:** todas as fichas têm data de ajuizamento em 2026, e todas as datas posteriores aos fatos (decisão, intimação, juntada do aviso, termo final do prazo e data da peça) ficam em 2026; a matriz não sorteia data que leve o prazo para 2027. Fatos até 2 anos antes do ajuizamento.

### 5.5 Redação e o trecho da tabela (`redacao.py`)

Monta o pedido na ordem fixa (seção 7), com estrutura, ficha e trecho da tabela, e o grava para o redator indicado no catálogo. Quando a resposta chega, grava o rascunho com os metadados de origem. Na refação, acrescenta o motivo da reprovação e gera nova versão.

**Validações do responsável (`revisao_fabrica.py`, brief 046).** Ao abrir o ensaio ou a rodada, o programa grava em `saida/preparacao/<rodada>_validacoes.json` os ids dos guardrails aprovados (7.7) e dos exemplos aprovados pelo responsável (7.6) que valem nela, por tipo de peça. Desde o brief 059, grava também o texto dos guardrails: editar ou desligar depois não muda a rodada aberta, e a rodada antiga, sem esse campo, segue com o texto original. Grava também as normas do responsável que valem naquele momento (5.6; brief 056), e só elas contam na rodada, também na publicação e nas cópias com erro. A rodada inteira usa essa lista; rodada sem o arquivo, aberta antes, segue sem validações. No pedido, depois da estrutura, vão `## Correções do revisor` (as orientações ao redator e as perguntas ao conferente do alcance do tipo) e `## Modelos aprovados pelo revisor` (no máximo um exemplo por elemento do tipo, na ordem de escolha do banco). As regras do programa são aplicadas na conferência (5.6).

**Endereçamento escrito pelo programa (brief 046).** Ao gravar o rascunho, o conteúdo do bloco Endereçamento é trocado pela fórmula do rito da ficha, com os textos de `dados/base/enderecamentos.json` (7.5): a do juizado ou a da vara cível.

**Regra do trecho:** o trecho é formado por todos os dispositivos da tabela cujo campo `tipos` inclui o tipo da peça, em ordem fixa (diploma, artigo, parágrafo). É o mesmo para todas as peças do tipo, o que o deixa pronto para o cache na escala. Se o trecho de um tipo passar de 8 mil tokens, a tabela daquele tipo é grande demais e volta para a preparação. A ficha só pode listar fundamentos de dentro do trecho.

`estruturas.py` monta antes a estrutura completa de um tipo, juntando família, perfil e acréscimos, confere que nenhum bloco obrigatório sumiu e grava a estrutura montada para o responsável aprovar.

### 5.6 Conferência (`fabrica/conferencia/`)

- **`extracao.py`** grava o pedido ao Haiku com a instrução de extração e, quando a resposta chega, grava a extração estruturada da peça.
- **`regras.py`** confere por programa: blocos obrigatórios presentes e na ordem; extração igual à ficha, com as tolerâncias do Anexo D; alçada; prazo; termos inequívocos; marca "DOCUMENTO SINTÉTICO — FICTÍCIO". É a primeira barreira, a mais barata. As travas não são conferidas aqui: valem sobre a ficha, e a extração da peça não lê os campos delas. Uma peça que se afasta da ficha em partes, juízo ou pedidos é reprovada por `coerencia_ficha`. Desde o brief 046, o item `estrutura` reprova também a linha de local e data repetida ou fora do Encerramento, e a violação de uma regra do programa criada pelo responsável, com a regra `correção do revisor K0000` (o id dela). Desde o brief 061, o item `citacao_fora_da_tabela` reprova também a citação que o programa não conseguiu completar, com a regra `citação incompleta` (7.13).
- **`citacoes.py`** encontra cada citação de lei, inclusive as compostas (múltipla, com parte do artigo, por intervalo e elíptica), e toda menção a norma sem artigo (lei, decreto, resolução, súmula, tema, enunciado, julgado, "jurisprudência pacífica"). Regra do responsável, de 25/12/2026 (brief 047): **é totalmente proibido súmula ou legislação inventada.** A peça só cita norma da tabela, e o que o programa não consegue confirmar reprova, nunca vira só um aviso. Reprovam: a norma fora da tabela; o inciso ou a alínea que não está no texto conferido do dispositivo; e o artigo sem o nome da lei, que continua indo também para o checklist como pergunta. **A lista impede a IA de inventar; não limita o responsável** (decisão de 26/12/2026, brief 056): a norma que ele escreve numa correção e que não está na tabela entra em `saida/acervo/normas_do_responsavel.jsonl` e passa a valer com a tabela, exatamente como ele a citou (o art. 39, III, não libera o inciso X; o artigo sem inciso vale o caput; súmula, tema e julgado valem pelo texto igual). `citacoes.normas(arquivos)` é o ponto único que junta as duas. A tabela não muda, e aprovar um trecho da IA não acrescenta norma.
  - **As portas.** Norma fora da lista não entra por porta nenhuma: petição nova, correção na página ou no formulário, trecho atualizado, banco de exemplos, pedido à IA e publicação. O artigo sem o nome da lei reprova só a petição nova e a publicação: não impede o responsável de aprovar ou corrigir trecho, porque há petições já aprovadas com esse caso.
  - **O que a IA recebe.** A ficha do elemento vai para o pedido sem a linha "Fundamento" e sem as frases, em "Consequência" e "Erros comuns", com norma que não se confirma. A página mostra a ficha inteira.
  - **Prova sem IA.** `scripts/conferir_normas.py`, fora da fábrica, compara a tabela, as citações dos lotes e, desde o brief 050, as da lista de componentes (`--lista`, 7.15) e, desde o 052, as das petições do banco (`--peticoes`, 7.17) com a página oficial da lei. Grava o relatório em texto e em `relatorio.json`. Quem roda é o responsável.
- **`dados_reais.py`** aplica a detecção de 5.2. Qualquer achado reprova. A linha toda em maiúsculas que começa por "AÇÃO" é o nome da ação e fica fora só da busca de nomes (brief 046).
- **`checklist.py`** grava o pedido ao Haiku com os itens que se aplicam ao tipo e, quando a resposta chega, grava o resultado item por item e as notas de estilo.
- **`local.py`** envia a peça ao modelo local pelos serviços de `modelo_local.py` e grava a resposta, ou o resultado "indisponível". Não decide o que acontece depois: isso é de `estado.py`. O modelo local confere todas as peças de risco médio e alto e 20% das de risco baixo: 2 das 10 manifestações, sorteadas pela semente. No teste dos conferentes, cada cópia segue a sua original: se a original passou pelo modelo local, a cópia também passa.
- **`desempate.py`** grava o pedido ao Opus e, depois, a decisão, nas três situações de `opus_desempate.md`. Numa mesma peça, todas as perguntas ao Opus vão num pedido só.
- **`semelhanca.py`** compara a peça nova com as já aprovadas do mesmo tipo e reprova a quase cópia. A comparação é só textual: a proporção de trechos de cinco palavras seguidas em comum entre as duas peças (índice de Jaccard, calculado exatamente), depois de tirar a marca, os títulos dos blocos e os marcadores de nome e de OAB e de passar o texto a minúsculas sem acento. Reprova a partir de 0,85, o limite inicial do plano. O limite não é calibrado e fica registrado. A reprovação por semelhança é gravada com marca própria. Fica desligado no teste dos conferentes de forma automática: o teste chama a conferência em modo de teste, que ignora este módulo sem que ninguém mexa no `config.toml`.
- **`decisao.py`** junta todas as conferências e decide: aprovada, refazer com o motivo, ou descartada. A regra é uma só: "não passa" em item eliminatório reprova a peça. Como cada item chega à resposta final está no Anexo B.3. Grava o veredito com o caminho de cada item e separa o motivo em quatro categorias: **conteúdo** (qualquer item eliminatório que não seja semelhança), **semelhança**, **ambos** e **formato** (5.12.8). As notas de estilo ficam gravadas e não entram no veredito.

### 5.7 Erros plantados (`erros_plantados.py`)

Cria cinco cópias com erro para cada peça boa, ou mais pelo plano B (5.12.6):
- uma por programa, de um tipo de erro sorteado entre os erros de regra e os de julgamento do Anexo C, com a resposta certa conhecida. O programa acha o trecho a trocar pelo texto que a extração da original devolveu;
- quatro pelo Opus, de tipos diferentes entre si, sorteados do catálogo do Anexo C entre os que se aplicam ao tipo da peça, metade sutis.

O sorteio equilibra os tipos de erro no conjunto e usa a semente da rodada.

Cada cópia feita por IA passa por três conferências:
1. **programa:** o trecho original devolvido pelo Opus aparece exatamente uma vez na peça, a troca muda uma única região contínua, essa região não passa de um quarto do texto, e o resto ficou idêntico. Além disso, os itens de programa do Anexo B.1 (menos `semelhanca`), rodados na cópia, não reprovam nenhum item fora dos itens aceitos do tipo de erro; se reprovarem, a troca criou outro problema e a cópia segue a regra de descarte;
2. **verificador:** o Sonnet, sem saber qual erro foi pedido, diz que item da lista o erro viola e se a troca criou outro problema. A cópia só passa se o item que ele apontar estiver entre os itens aceitos do gabarito e não houver outro problema. O verificador nunca é um dos conferentes avaliados;
3. **programa:** o gabarito aponta o item principal e os itens aceitos do tipo de erro, tirados do catálogo.

**Descarte.** A cópia que não passar é descartada e refeita uma vez; se falhar de novo, sorteia-se outro tipo de erro para aquela vaga. O custo das descartadas é registrado à parte. Cada descarte fica em `saida/erros/descartadas.json` (Anexo C.4), com o **motivo**, decidido por programa. Se o Sonnet não apontar item nenhum, o motivo é sempre **não viu erro**, mesmo que ele descreva outro problema. Fora esse caso:
- **outro problema:** o Sonnet disse que a troca criou outro problema. Descarte correto;
- **outro item:** o Sonnet viu um erro, mas o ligou a um item fora dos itens aceitos;
- **não viu erro:** o Sonnet disse que a cópia não tem erro.

**Amostra de 10 cópias:** sorteadas entre as cópias feitas por IA que passaram nas três conferências. Para cada uma, o responsável diz se o erro existe e se é o do gabarito. Cópia rejeitada sai do banco. Com 2 ou mais rejeitadas, o banco é marcado **não confiável**: o critério central é calculado e registrado, mas não decide, e a verificação precisa ser corrigida antes de um novo teste.

**Amostra das descartadas:** até 5 cópias sorteadas entre as descartadas por **não viu erro** (todas, se forem menos de 5), sem mostrar o que o Sonnet respondeu. Para cada uma, o responsável diz se o erro pedido existe na cópia. Se existir em 2 ou mais, o banco é marcado **filtrado pelo verificador**: o critério central continua decidindo, mas a decisão de escalar registra a ressalva, ao lado da taxa de descarte por motivo, por tipo de erro e por sutileza. Os descartes por **outro item** são listados no relatório por tipo de erro, com o item que o Sonnet apontou. As cópias descartadas não voltam ao banco, porque o banco é fechado antes do teste, pela mesma regra para todas as cópias.

### 5.8 Teste dos conferentes (`teste_conferentes.py`)

Passa as cópias com erro e as peças boas por toda a conferência, sem que ela saiba quais são quais, com a semelhança desligada. É uma passagem só, sem refação. Um erro só conta como pego pela regra de 5.1. Cópia cuja conferência termina na categoria "formato" conta como não pega, e é listada. Calcula, todos com a margem de Wilson:
- a **taxa de erros pegos nas cópias feitas por IA**, que é o critério central;
- a **taxa sem o Opus** e a **taxa nos erros de julgamento feitos por programa** (5.1), esta com a contagem de cópias ao lado e inconclusiva com menos de 5;
- a taxa nos erros de regra feitos por programa, como conferência de sanidade (precisa ser 100%);
- a **taxa de reprovação no teste**: a proporção das peças boas que a conferência reprovou ao passarem de novo por ela. Só descreve; a medida que decide é a da primeira versão (seção 6);
- esses números separados por conferente, por tipo de erro e por origem do erro, como diagnóstico qualitativo.

### 5.9 Revisão humana (`revisao.py`)

Gera o cartão de revisão para a primeira versão de cada uma das 30 peças, aprovada ou não pela fábrica, sem mostrar o veredito dela.

1. **Primeira etapa:** a peça; a ficha, sempre, com partes, datas, valores, comarca e pedidos (nos tipos que dependem de peça anterior, inclui a decisão fictícia, com o trecho da âncora destacado); os fatos e valores tirados da extração, como auxílio; o texto dos dispositivos citados e a lista de todas as citações que o programa resolveu (citação no texto e fora da lista é marcada pelo responsável, porque escapou do programa). O responsável responde:
   - o veredito da **ficha**: o caso fictício faz sentido e, nos embargos, o defeito existe na decisão;
   - o veredito da **peça**, por um critério só, escrito no cartão: **a peça pode virar modelo como está, na forma e no conteúdo.** Peça com bloco obrigatório faltando é reprovada mesmo que o conteúdo seja bom;
   - a pergunta fixa de dado real: **há algum nome, número ou dado que pareça real?**
2. **Segunda etapa:** só depois de as respostas gravadas, a segunda parte, com o veredito da fábrica **sobre a mesma primeira versão**, a categoria do motivo e os alertas (os itens que algum conferente reprovou ou aprovou por pouco, cada um com a origem: programa de regras, citações, dados reais, checklist do Haiku, conferente local ou Opus).

**Onde ele responde (brief 046).** Na página de revisão (7.8, item 8), com a petição dividida em trechos e as mesmas perguntas em cartões. As perguntas no Terminal ficam em `revisar --terminal`. Os dois caminhos gravam o mesmo arquivo de respostas, e as etapas seguintes não sabem por qual ele veio.

Registra a concordância sobre a primeira versão, nos dois sentidos. O destino final da peça depois das refações fica registrado à parte. O destino de cada peça conforme os dois vereditos está em 5.12.7.

### 5.10 Publicação (`publicacao.py`)

Monta o pacote com as peças publicáveis: `.md`; `.json` com os metadados (seção 3); `.docx` com a marca no rodapé e nas propriedades do arquivo; e o índice.

É publicável a peça cuja ficha o responsável aprovou e cuja versão aprovada pela fábrica ele leu e aprovou. Na maior parte dos casos é a primeira versão. Quando a fábrica aprovou uma versão refeita (v2 ou v3), essa versão só é publicada depois da **leitura de publicação**: um cartão simples, não às cegas, que não entra em nenhuma medida, salvo a pergunta fixa de dado real, que ele repete. Sem essa leitura, a peça fica registrada como aprovada pela fábrica e não publicada. Nenhum arquivo sai sem a marca. Antes de gerar os arquivos, o programa lê de novo o texto final com a tabela atual (brief 047): a peça com norma que não se confirma não sai, nem no ensaio, seja qual for a conferência gravada; as outras saem.

### 5.11 Relatório do MVP (`relatorios.py`)

Escreve `saida/relatorios/relatorio_mvp.md` com:
- cada critério da seção 6, o resultado e a margem de Wilson, com o critério central em primeiro lugar, acompanhado da taxa sem o Opus e da taxa nos erros de julgamento feitos por programa;
- reprovações de peças boas separadas por conteúdo e por semelhança;
- o que a regra de estilo teria reprovado;
- custo por peça, custo marginal por peça aprovada e custos únicos separados, incluindo o das cópias descartadas;
- tempo do modelo local e janelas sem conferência local, com a marca de **sem conferente local estável**, se for o caso (5.12.4);
- causas de reprovação; fichas reprovadas pelo responsável e as causas;
- pausas e intervenções da rodada, de `ocorrencias.jsonl`;
- quantas peças cada tipo fechou (por exemplo, 10 de 10 ou 9 de 10) e as casas vazias, com a causa;
- as cópias descartadas, por conferência, por motivo, por tipo de erro e por sutileza, com o resultado da amostra das descartadas e, se for o caso, a marca de banco filtrado; os descartes por outro item, com o item que o Sonnet apontou;
- os tipos de erro do banco final, contados ao lado dos planejados pelo sorteio, e quantas vagas trocaram de tipo depois de duas falhas;
- os pedidos ao modelo local que não couberam no contexto, se houver;
- os tokens reais de cada tarefa, medidos no ensaio;
- cada reprovação por `coerencia_ficha` com o valor extraído e o da ficha, para separar erro da peça de erro da extração;
- uma tabela de erros não pegos por conferente e por tipo de erro (cabimento, prazo, valor, dispositivo com função trocada e outros), como diagnóstico qualitativo. É ela que mostra em que módulo está a falha quando um critério não é atingido.

### 5.12 Regras de operação da rodada

Estas regras ficam escritas antes de rodar, para que nenhuma decisão seja tomada depois de ver o resultado.

#### 5.12.1 Ensaio de três peças: passa ou para

**O ensaio passa** quando as três peças percorrem todas as etapas, de ficha a cartão e pacote, e o caminho dos erros em miniatura (1.4), sem erro de programa (exceção, arquivo recusado pelo formato, passo que não avança) e o responsável confirma, no cartão, que tudo saiu no formato certo. O veredito da fábrica sobre a qualidade da peça não conta.

**Se o ensaio falhar, o programa para.** O comando `fichas` da rodada do MVP recusa começar sem um ensaio aprovado registrado em `saida/rodadas.json`. Corrige-se a causa e faz-se um ensaio novo (`e02`, `e03`...), com o custo registrado. O ensaio aprovado grava as impressões digitais dos arquivos; a rodada do MVP só começa se os arquivos forem os mesmos do ensaio aprovado. Se algo mudar depois do ensaio, é preciso um ensaio novo.

#### 5.12.2 Congelamento durante a rodada

No início de cada rodada, `congelamento.py` grava a impressão digital de cada arquivo de `dados/`, de `instrucoes/`, de `config/config.toml` e `config/gasto.toml` e da versão do código (a do controle de versão, sem mudanças pendentes). Antes de cada passo, `estado.py` confere essas impressões. **Se alguma mudou, a rodada para** antes do passo seguinte e grava a ocorrência. Há só duas saídas: desfazer a mudança e seguir; ou encerrar a rodada como inválida para o critério de ponta a ponta e abrir outra. Nenhum arquivo de governo fica fora do congelamento.

#### 5.12.3 O que é intervenção manual

| Situação | Classificação | Efeito |
|---|---|---|
| Rodar os comandos previstos, inclusive `avancar` de novo depois de uma interrupção, falta de energia ou reinício da máquina | Operação normal | Nenhum |
| Dar os vereditos nos cartões, conferir a amostra de 10 cópias e a amostra das descartadas, fazer a leitura de publicação, sempre pelo comando `revisar` | Operação normal | Nenhum |
| Ficha nova na mesma casa da matriz, ou casa vazia, pela regra de `fichas.py` (5.4); destino por formato de 5.12.8 | Operação normal | Registrado. Nenhum |
| Aprovar os dados na preparação, antes da rodada | Operação normal | Nenhum |
| Novas tentativas automáticas de `api_claude.py` (seção 7) e espera na fila do `porteiro` | Operação normal | Nenhum |
| Peça parada porque a API ou o modelo local ficou indisponível, depois das tentativas automáticas | Pausa | Registrada em `ocorrencias.jsonl`, com causa, início e fim. Não invalida. O próximo `avancar` retoma |
| Corte de gasto atingido (5.12.5) | Parada | Registrada. A rodada termina ali; os critérios que dependem do que não foi feito ficam inconclusivos |
| Peça de risco alto esperando o modelo local por mais de 7 dias (5.12.4) | Pausa | Registrada. Não invalida |
| Abrir um arquivo de `saida/` só para ler | Operação normal | Nenhum |
| Editar à mão qualquer arquivo de `saida/` (ficha, rascunho, conferência, veredito, gabarito) | Intervenção | Invalida o critério de ponta a ponta da rodada |
| Mudar arquivo congelado (5.12.2), inclusive para corrigir um defeito do código | Intervenção | Invalida. Corrige-se, faz-se um ensaio novo e abre-se uma rodada nova |
| Forçar uma peça a mudar de etapa, pular uma etapa, reenviar um pedido à mão, escolher quais peças entram ou descartar peça fora das regras | Intervenção | Invalida |

Uma rodada invalidada para o critério de ponta a ponta continua tendo os outros números registrados, mas o relatório diz que vieram de uma rodada com intervenção, e a decisão de escalar usa uma rodada válida. O gasto de todas as rodadas entra no gasto total do MVP.

#### 5.12.4 Modelo local indisponível: a válvula de escape

`modelo_local.py` informa se o modelo respondeu ou por que não (seção 7); `estado.py` decide o destino da peça, numa regra só:

| Classe | O que acontece quando o modelo local está indisponível |
|---|---|
| Baixo | Segue com a conferência do Haiku, com a ausência registrada na peça |
| Médio | Espera a próxima janela da conferência local. Se esperar mais de 72 horas, o Opus responde os itens do conferente local no lugar dele, o custo entra no controle de gasto e a substituição fica registrada na peça |
| Alto | Espera a próxima janela, porque o Opus já confere todos os itens dessas peças e o plano quer a conferência de uma família diferente. Se esperar mais de 7 dias, a rodada fica em pausa registrada, que não invalida, até o modelo voltar |

**Pedido que não cabe no contexto.** Esperar não resolve, e por isso a peça não espera a janela: no risco baixo, segue com o Haiku; no médio, o Opus responde na hora os itens do conferente local; no alto, vale a resposta do Opus nesses itens, sem a do modelo local. A ocorrência é registrada na peça e no relatório. **No ensaio com `num_ctx` abaixo de 32.768**, um único caso assim reprova o ensaio, e também o reprova um pedido que passe de 75% do `num_ctx` pela estimativa pessimista: o `num_ctx` sobe para 32.768 no `config.toml` e faz-se um ensaio novo. Desde o brief 042 o valor já é 32.768, e não há terceiro: se um pedido ainda passar de 75%, o ensaio passa nesse ponto, a rodada segue com 32.768, e o pedido que não couber cai na regra acima. **Na rodada**, só o pedido que não cabe é bloqueado; um pedido entre 75% e 100% é conferido normalmente. Se o modelo não couber na máquina com esse contexto, o `porteiro` não dá a vez e vale a regra desta seção.

**A vez que não vem** (brief 045). A fábrica espera na fila do `porteiro` por até 15 minutos, uma vez só por `avancar`. Sem a vez, todas as conferências locais daquele comando ficam indisponíveis, com a causa `porteiro`, e vale a tabela acima. O comando avisa na hora e de novo no fim: `SEM A VEZ DO MODELO LOCAL`, com quem está com ela e quantas conferências ficaram por fazer. O próximo `avancar` pede de novo.

**Duas respostas do conferente local fora do formato** (brief 042). Esperar também não resolve, porque a resposta ruim fica gravada e seria relida. Vale a mesma regra, sem espera em nenhuma classe: no risco baixo, segue com o Haiku; no médio, o Opus responde na hora os itens do conferente local; no alto, vale a resposta do Opus. Isso vale para toda resposta fora do formato: esquema, corte por tamanho, leitura que não foi inteira, reprovação com trecho que não está na peça e marca do material copiada (7.2). A ocorrência é registrada uma vez, com a causa `local_fora_do_formato`, e a peça conta entre as que ficaram sem conferente local. Sozinho, isso não reprova o ensaio: o fechamento mostra um aviso. Porteiro ou Ollama indisponíveis, fora da janela ou com falha continuam na espera da tabela acima.

A janela da conferência local é a que o responsável definir no `config.toml`, de 24 horas ou menos. Nada se supõe sobre quantas horas o computador fica ligado, nem sobre o computador: as horas fora da janela, ou com o computador desligado, ocupado, sem o Ollama ou sem o `porteiro`, caem nesta regra. Se mais de 20% das peças de risco médio e alto ficarem sem a resposta do modelo local, por qualquer motivo, o relatório marca o resultado como **sem conferente local estável**: os critérios continuam decidindo, mas a decisão de escalar registra a ressalva. Os 20%, os 75% e os 7 dias são escolhas declaradas antes de rodar.

#### 5.12.5 Corte de gasto

- **Alerta em US$ 30:** só avisa. A rodada continua.
- **Corte em US$ 100, o orçamento do mês:** `gasto.py` não envia nenhum pedido que faça o total passar do corte. As peças no meio do caminho ficam paradas no passo em que estão, com tudo gravado; nada se perde. A rodada para, com a parada registrada.
- **Efeito nos critérios:** o corte não é intervenção e não invalida o critério de ponta a ponta das peças que chegaram ao fim. Os critérios que dependem do que ficou por fazer são registrados como inconclusivos, e o relatório mostra em que passo cada peça parou e o que consumiu o gasto.
- **Sem retomada acima do limite:** o corte não sobe. Chegar a ele indica defeito, e não volume: corrige-se a causa, faz-se um ensaio novo e, se ainda houver saldo dentro do limite, abre-se uma rodada nova com um corte menor, igual ao saldo.

#### 5.12.6 Plano B: se o responsável aprovar bem menos de 25 peças boas

Com a taxa observada exatamente em 80%, o limite inferior de Wilson só chega a 65% a partir de 40 cópias (32 de 40 dá 65,2%; 28 de 35 dá 64,1%).

| Peças boas | O que se faz |
|---|---|
| 20 ou mais | Segue normal: 4 cópias do Opus por peça boa (80 ou mais) |
| De 14 a 19 | Sobe para 6 cópias do Opus por peça boa (84 a 114), sem gerar peças novas. A cópia feita por programa continua uma só. O relatório registra que cópias da mesma original não são independentes entre si |
| Menos de 14 | O critério central é registrado como **inconclusivo**, e não se escala. O relatório mostra as causas das reprovações, e a correção vai para o módulo responsável antes de uma nova rodada |

Não há reposição com peças novas. O critério de peças boas reprovadas, escrito em proporção (no máximo 10%, arredondado para baixo), se ajusta sozinho: 2 com 20 a 29 peças boas, 1 com 14 a 19.

#### 5.12.7 Destino da peça conforme os dois vereditos do responsável

| Ficha | Peça | Destino | Entra em |
|---|---|---|---|
| Aprovada | Aprovada | **Peça boa** | Denominador de peças boas reprovadas; base dos erros plantados; teste dos conferentes; concordância; pode ser publicada |
| Aprovada | Reprovada | Peça ruim | Concordância (a fábrica deveria tê-la reprovado); não é publicada |
| Reprovada | Aprovada | **Fora das medidas de conferência** | Só na linha "fichas reprovadas" do relatório. Não recebe cópias com erro e não é publicada |
| Reprovada | Reprovada | Fora das medidas de conferência | Só na linha "fichas reprovadas" do relatório, com a causa |

Se a taxa de fichas reprovadas passar de 20% num tipo, o relatório aponta `ficha.md` e `fichas.py` daquele tipo como o módulo a corrigir.

#### 5.12.8 Resposta fora do formato: o destino de cada coisa

Vale quando a segunda resposta de um pedido também sai fora do formato ou é cortada (seção 7), e já na primeira recusa da API, que não tem segundo pedido: a causa registrada é "recusa" (brief 030).

| Pedido que falhou | Destino |
|---|---|
| Ficha | A regra de ficha que falha (5.4) |
| Redação da primeira versão | A casa da matriz recebe uma ficha nova, pela mesma regra; a peça não chega a existir e não entra na leitura |
| Redação de uma refação | Conta como uma das três versões; a peça segue para a refação seguinte ou para o descarte |
| Extração, checklist ou desempate de uma peça | A peça é reprovada na categoria **formato**, sem refação. Se for a primeira versão de uma peça boa, conta como peça boa reprovada, e aparece numa linha própria do relatório |
| Conferente local | A peça não é reprovada por formato nem espera: segue sem o conferente local, pela regra de 5.12.4 para duas respostas fora do formato, com a causa `local_fora_do_formato` |
| Cópia com erro ou verificação, na criação do banco | A regra de descarte e refação de 5.7 |
| Extração, checklist ou desempate de uma cópia, no teste | A cópia conta como não pega e é listada |

---

## 6. Regras de decisão: critérios para escalar

| Critério | Exigência no MVP | Papel |
|---|---|---|
| **Erros plantados pegos (critério central)** | Só as cópias feitas por IA (cerca de 100): taxa observada de pelo menos 80%, com o limite inferior do intervalo de 95% (Wilson) em pelo menos 65%. Ao lado, a taxa sem o Opus, a taxa nos erros de julgamento feitos por programa e o resultado da amostra das descartadas. As cópias com erro de regra feitas por programa precisam ser 100% pegas; abaixo de 100%, o critério central é calculado e registrado, mas não decide, e a falha vai para o programa de regra responsável | Decide |
| Ponta a ponta | As peças da rodada (30, menos as casas vazias pela regra de `fichas.py`) sem intervenção manual (5.12.3), e cada tipo fechando pelo menos 8 das 10 peças. Abaixo do piso, a falha vai para `ficha.md` e `fichas.py` daquele tipo | Decide |
| Peças boas reprovadas por engano na primeira versão | Entre as peças boas, as que a fábrica reprovou **por conteúdo** na primeira versão (inclusive as das categorias "ambos" e "formato"): no máximo 10% delas, arredondado para baixo. Reprovações só por semelhança ficam fora desta conta | Decide; margem de Wilson registrada (com 2 em 25, de 2% a 25%) |
| Reprovação só por semelhança | Peças boas reprovadas na primeira versão apenas pela semelhança, listadas. Se houver alguma, o limite é revisto antes do piloto | Indicador |
| Dado real proibido | Zero, apurado como em 5.2 | Decide |
| Custo marginal por peça aprovada | Custo de ficha, redação, refações e conferência de todas as peças da rodada válida, inclusive descartadas e fichas substituídas, dividido pelo número de peças aprovadas pela fábrica, em qualquer versão. Fora ficam ensaio, cópias com erro e teste. Acima de US$ 0,15, rever antes de escalar | Decide |
| Gasto total do MVP | Somando todas as rodadas, inclusive ensaios, comparado com a estimativa (US$ 19 a 25) | Indicador |
| Concordância entre a fábrica e o responsável | Sobre a mesma primeira versão, só nas peças cuja ficha foi aprovada. Números brutos e cada peça em disputa, com a causa | Indicador |
| Notas de estilo | Quantas peças a regra do plano (média abaixo de 3) teria reprovado, e quantas delas o responsável aprovou | Indicador |

**Ressalvas que o relatório pode marcar** (os critérios continuam decidindo, e a decisão de escalar registra a ressalva): **dependente do Opus** (5.1); **filtrado pelo verificador** (5.7); **sem conferente local estável** (5.12.4). **Banco não confiável** (5.7) é diferente: com ele, o critério central não decide.

**Por que US$ 0,15 aqui e US$ 0,08 no plano não se contradizem:** os US$ 0,08 do plano são o gatilho semanal da produção, que usa processamento em lote, a metade do preço. Sem lote, o mesmo limite é 0,08 × 2 = 0,16, arredondado para baixo para errar do lado mais rígido.

---

## 7. Camada de integração externa

Três clientes, montados em `fabrica/__main__.py` e entregues aos módulos por parâmetro; nenhum outro módulo fala com o mundo de fora. Nos testes, os três são trocados por falsos.

### 7.1 API da Claude (`api_claude.py`)

**Dois passos em toda chamada:** gravar o pedido em `saida/pedidos/` e, quando chamado para coletar, gravar a resposta em `saida/respostas/` e passar o custo ao registro. No MVP, a coleta acontece logo depois do envio; no modo lote da escala, horas depois. As etapas não percebem a diferença.

**Modelos e preços** (no `config.toml`, com a data da conferência; tabela oficial de modelos consultada em 21/11/2026):

| Modelo | Identificador | Entrada, por milhão de tokens | Saída, por milhão de tokens |
|---|---|---|---|
| Opus 5.5 | `claude-opus-5-5` | US$ 4 | US$ 20 |
| Sonnet 5.5 | `claude-sonnet-5-5` | US$ 2 | US$ 10 |
| Haiku 5.5 | `claude-haiku-5-5` | US$ 0,10 (até 100 mil tokens de entrada) | US$ 0,50 |

**Em toda chamada, obrigatoriamente:**
- **saída estruturada** nas respostas que precisam ser JSON (ficha, extração, checklist, desempate, cópia com erro, verificação): o parâmetro de formato da resposta, `output_config.format`, com o esquema gerado por `formatos.py`. Nunca o uso forçado de ferramenta: o Opus 5.5 e o Sonnet 5.5 recusam esse pedido com erro;
- **nível de esforço explícito** (`output_config.effort`) e **teto de saída** (`max_tokens`), que limita raciocínio e texto juntos. Nunca teto de tokens de raciocínio: nos modelos 5.5 o pedido que o traz volta com erro, e no Opus 5.5 e no Sonnet 5.5 o raciocínio não pode ser desligado;
- nenhum parâmetro de amostragem (temperatura e semelhantes) e nenhuma resposta pré-escrita do assistente, que os modelos 5.5 recusam;
- nenhuma troca automática de modelo em caso de recusa, embora a API a ofereça: cada medida depende de saber qual modelo respondeu.

| Tarefa | Modelo | Esforço | Teto de saída |
|---|---|---|---|
| Ficha | Haiku | Baixo | 8 mil tokens |
| Redação de risco baixo | Haiku | Baixo | 8 mil tokens |
| Extração e checklist | Haiku | Baixo | 8 mil tokens |
| Redação de risco médio | Sonnet | Baixo | 16 mil tokens |
| Redação de risco alto | Sonnet | Médio | 16 mil tokens |
| Conferência do risco alto e desempate | Opus | Baixo | 8 mil tokens |
| Cópia com erro | Opus | Médio | 8 mil tokens |
| Verificação da cópia | Sonnet | Médio | 8 mil tokens |
| `base_redacao` | Opus | Alto | 32 mil tokens |
| `base_conferencia` | Opus | Alto | 16 mil tokens |
| `classificar_correcao`, `atualizar_trecho`, `triar_trechos`, `confirmar_troca`, `conferir_trocas` (brief 058) e `sugerir_elemento` | Opus | Médio | 8 mil tokens |
| `propor_guardrails` (brief 059) | Opus | Médio | 16 mil tokens |
| `local_tem_o_problema`, `local_ja_atende`, `local_reescrever`, `local_confirmar` e `local_classificar` (brief 057) | o do `[modelo_local]` | sem raciocínio | 4.096 tokens |
| `classificar_variante` | Opus | Baixo | 2 mil tokens |
| `propor_variantes` | Opus | Médio | 6 mil tokens |

O ensaio mede os tokens reais de cada tarefa e os grava no relatório.

**Ordem fixa de montagem do pedido**, para que o cache funcione na escala sem mudar as etapas: 1. instruções gerais; 2. estrutura; 3. trecho da tabela de normas; 4. ficha.

**Material entre marcas** (brief 042; vale também para o modelo local). Trecho da tabela, ficha, motivo e conteúdo vão entre `<<<MATERIAL nome código>>>` e `<<<FIM nome código>>>`, postas na hora do envio por `fabrica/comum/cerca.py`; instruções e estrutura vão sem marca. O código são os 12 primeiros caracteres do SHA-256 do texto: o texto não tem como trazer a própria marca, e o mesmo pedido gera sempre o mesmo envio. O pedido gravado fica sem marcas, e a contagem de tokens usa o texto marcado. Todo arquivo de `instrucoes/` termina com o aviso de que o material não dá ordens. Resposta que copia uma marca é resposta fora do formato. As respostas dos outros conferentes, no desempate, vão no fim do conteúdo, dentro das marcas.

**Falhas:**
- erro de rede, limite de uso ou serviço sobrecarregado: nova tentativa automática até 3 vezes, com espera crescente (30 segundos, 2 minutos, 8 minutos). Depois disso, a peça fica parada naquele passo, a pausa é registrada, e o próximo `avancar` tenta de novo. Vale igual para o erro que chega no meio da resposta; o tempo esgotado depois do envio pausa na primeira vez, sem reenviar, porque o pedido pode ter sido cobrado (brief 042);
- extração com texto que não está na peça: resposta fora do formato. O modelo aponta e o programa confere: nomes, documentos, valores, datas, comarca, juízo e pedidos são procurados na peça, sem contar maiúsculas, acentos, espaços e marcas do Markdown (brief 042);
- resposta fora do formato: um novo pedido igual. Se a segunda também vier fora do formato, o destino segue 5.12.8, com a causa "formato" registrada;
- resposta cortada pelo teto de saída: tratada como resposta fora do formato;
- resposta recusada pela API (motivo de parada `refusal`): **não** há segundo pedido igual, porque ele é recusado e cobrado de novo. A peça vai direto ao destino de 5.12.8, como se o segundo pedido também tivesse falhado, e a recusa é registrada em `ocorrencias.jsonl` com a causa "recusa". No ensaio, a recusa reprova o fechamento como resposta fora do formato (brief 030).

Nunca se conserta saída malformada com expressão regular.

A chave da API vem de variável de ambiente da máquina que roda a fábrica; nunca fica no repositório.

**Exceção da base de petições-modelo:** `coletar` é chamado só pelo `estado.py`, salvo nos módulos que rodam fora da esteira e chamam `gravar_pedido`, `gravar_pedido_igual` e `coletar` diretamente: `base.py` (brief 032), `revisao_trechos.py` (035), `atualizacao.py` (036), `sugestao_elemento.py` (037) `variantes.py` (038) e `propagacao.py` (054). Cada pedido passa pelo mesmo controle de gasto. Na retomada, o pedido já gravado só é usado se ainda for o que se quer pedir: com motivo, versão correta ou pergunta do revisor diferentes, um pedido novo, com outro nome, toma o lugar dele (brief 043).

### 7.2 Modelo local (`modelo_local.py`)

O arquivo que fala com o Ollama, na porta 11434 da própria máquina. **Modelo do MVP: `gemma4:26b-mlx`**, com a etiqueta completa e o digest no `config.toml`, sempre com o `num_ctx` explícito e com o raciocínio desligado (`think: false`), sem o que ele gasta a saída raciocinando. Substituiu o `gemma3:27b` no brief 042, depois da medição do 039 e da conclusão de viabilidade de 2026-12-24. É de outra família que não a do Claude. O pedido nunca leva `keep_alive`.

**A vez do porteiro** (brief 045; antes, uma consulta `porteiro cabe` por carga do modelo). Só cabe um modelo de linguagem na memória do Mac, e os projetos o usam por fila. Toda conferência local acontece dentro de `ModeloLocal.vez()`, um bloco `with` aberto uma vez por lote; **conferir sem a vez é erro de programa, e nada é enviado.** Quem pede, espera, renova e devolve é `porteiro_cliente.py`, copiado do porteiro sem mudar um byte (um teste confere a impressão digital); só `modelo_local.py` o importa. A fábrica não chama o `porteiro cabe` em nenhum momento.

| Situação | O que acontece |
|---|---|
| Pedido | Etiqueta completa e porta do `config.toml`, projeto `pet_sint`, espera de `porteiro_espera_maxima_minutos` (15). Ninguém espera na tela |
| Vez concedida | As conferências do lote são enviadas |
| Vez que não vem, por qualquer razão | Nada é enviado; uma ocorrência com a causa `porteiro` e o texto do porteiro. A recusa vale até o fim do comando: as conferências seguintes ficam indisponíveis na hora, sem nova espera |
| Porteiro ausente, com falha ou sem resposta | O arquivo copiado deixaria seguir se não houvesse outro modelo na memória. A fábrica não segue: trata como recusa, com a ocorrência "porteiro sem resposta utilizável" (exceção ao padrão da máquina; `ESTADO_ATUAL_pet_sint.md`, seção 6) |
| O porteiro pede a vez de volta | Perguntado depois de cada conferência. O lote fecha, e o que faltou entra no lote seguinte, no fim da fila |
| Saída do bloco, também com erro ou `Ctrl+C` | A vez é devolvida, e o modelo sai da memória quando o porteiro manda. Se o processo morre, o porteiro libera a vez sozinho |

**Pedido geral** (brief 057): `ModeloLocal.pedir` faz um pedido de qualquer tarefa com o formato pedido, valida a resposta, repete uma vez a que vier fora do formato e recusa o que não cabe no `num_ctx`. `conferir` passa por ele e não mudou por fora. A propagação das correções (7.11) usa o mesmo caminho, dentro da mesma vez; o registro grava custo zero e o nome da tarefa.

Uma conferência tem tempo limite de 15 minutos, abaixo dos 30 sem sinal que o porteiro trata como vez abandonada. O resultado de uma conferência feita é sempre `rodou`; `esperou_e_rodou` continua no formato por causa dos arquivos antigos.

O programa de medição (`scripts/medir_modelo_local.py`) usa a mesma vez, com espera zero: sem ela, diz quem a tem e não mede; se o porteiro a pede de volta, grava o resumo com as chamadas feitas e sai com o código 3.

Antes do primeiro envio, confere uma vez por comando, em `GET http://localhost:11434/api/tags`, que o modelo de nome igual à etiqueta tem o digest do `config.toml`; modelo ausente, digest diferente ou erro na consulta deixam o modelo indisponível pelo resto do comando, com ocorrência que mostra os dois valores (plano 15, §6.2: trocar de versão exige novo teste). Não decide o que acontece com a peça: só informa o resultado. Nunca inicia, para ou reinicia o Ollama.

**Contexto:** antes de enviar, estima o tamanho do pedido de forma pessimista (o número de caracteres, com as marcas do material, dividido pelo divisor do modelo local no `config.toml`, 2,7) e soma o teto de saída. Se passar do `num_ctx`, não envia, e o resultado é **indisponível, por contexto** (5.12.4). Resposta que o Ollama encerra por tamanho é tratada como resposta fora do formato. Depois da resposta, confere a leitura (brief 042): se os tokens lidos (`prompt_eval_count`) chegam a 95% do `num_ctx`, ou se a contagem falta ou é zero, a resposta é fora do formato, com ocorrência. Reprovação (`nao_passa`) sem um trecho que esteja na peça também é fora do formato; na aprovação, o trecho não é conferido. Nenhuma peça é conferida pela metade sem aviso. O esquema JSON vai no parâmetro de formato do Ollama.

### 7.3 Disco (`arquivos.py`)

Lê e grava os arquivos de `saida/`, com os nomes padronizados e a gravação atômica da seção 4. Não sobrescreve, com duas exceções, cada uma com método próprio e com a cópia do anterior: `saida/rodadas.json` (ADR 001) e `saida/elementos/complemento.json` (ADR 003). Segura também a trava que deixa um comando da fábrica por vez. `preparar` refaz `saida/preparacao/`, menos os `<rodada>_validacoes.json`, que valem enquanto a rodada está aberta (brief 045).

### 7.4 Controle de gasto e registro

**`gasto.py`** — Antes de cada pedido, soma o gasto já registrado com o custo previsto dos pedidos enviados e ainda não coletados, mais o do pedido novo. O custo previsto é pessimista: os tokens de entrada contados mais o teto de saída da tarefa, ao preço do modelo. Se passar do corte, não envia (5.12.5). Calcula também o custo marginal por peça aprovada, sem os custos únicos do MVP, e alerta no gatilho.

**Limite por aplicação** (brief 054): dentro de `ControleGasto.limitar`, a soma dos pedidos de um "Aplicar revisão" não passa de `[acervo] limite_por_aplicacao_centavos`. O pedido que passaria não é enviado, e a aplicação para, retomável. Desde o brief 058, o limite pega a leitura dos trechos e a conferência das trocas em "Aplicar revisão" e, à parte, cada envio de casos difíceis. O corte e o alerta continuam valendo.

O alerta de `gasto.toml` aparece no fim de todo comando que gasta (`avancar`, `base`, `revisao` e `elementos`) e no andamento da página de revisão (brief 043).

**`registro.py`** — Anota cada chamada em `saida/registro/chamadas.jsonl` (modelo; tokens de entrada, de cache, de raciocínio e de saída; custo e duração; peça) e cada pausa, parada e intervenção em `saida/registro/ocorrencias.jsonl`, com causa, início e fim.

**`config.py`** — Lê o `config.toml` e o `gasto.toml` uma vez e entrega os valores aos demais módulos. Se faltar um valor obrigatório, para antes de gastar qualquer chamada.

### 7.5 Base de petições-modelo (`base.py`, brief 032)

Comando fora da esteira, que não passa pelo `estado.py` nem pelo congelamento. Lê `dados/base/casos_base.json` (20 casos), `dados/base/campos_padrao.json` e `dados/base/enderecamentos.json` e grava tudo em `saida/base/<rodada>/`, sem sobrescrever. Para cada caso, nesta ordem:

1. **Redação** (versão k, a partir de 1): pedido da tarefa `base_redacao` (Opus, esforço alto), formato `RespostaBase`, com as partes `instrucoes` (`instrucoes/base_redacao.md`), `estrutura` (a estrutura montada do tipo, a lista de campos padrão e a fórmula do endereçamento), `trecho` (o trecho da tabela do tipo), `ficha` (o caso em JSON) e, da versão 2 em diante, `motivo`. Fora do formato ou cortada: um `t2` igual; falhando de novo, descarte com a causa "formato". Recusa: descarte na hora, com a causa "recusa", sem `t2`.
2. **Programa**, sobre a petição: dado de identificação fora de colchetes (CPF, CNPJ, número de processo, CEP, telefone, e-mail, OAB com número, data em algarismos ou por extenso); norma que não se confirma na tabela (`citacoes.conferir`; brief 047); termo de lei revogada (`regras.termos_inequivocos`); endereçamento diferente da fórmula do tipo (brief 043). Grava `<id>_v<k>_programa.json`.
3. **Conferência**, mesmo com o programa reprovando: pedido da tarefa `base_conferencia` (Opus, esforço alto), formato `RespostaConferenciaBase`, com os itens que se aplicam (`pecas_anteriores` só com peça anterior), a fórmula do endereçamento e as perguntas de citação. Resposta sem exatamente os itens pedidos ou sem uma resposta por pergunta conta como fora do formato.
4. **Decisão**: aprovada só sem achado do programa e com tudo `passa`. Reprovada na versão 1, refaz com o motivo; na versão 2 (`[base] versoes`), descarte com a causa "conteúdo".
5. **Aprovada**: `aprovadas/<id>.md` (a marca "DOCUMENTO SINTÉTICO — FICTÍCIO" na primeira linha, inserida pelo programa, uma linha em branco e a petição sem mudança) e `aprovadas/<id>_ficha_escolha.json` (`FichaEscolha`).
6. **Desfecho** em `<id>_desfecho.json`: com ele, o caso não é pedido de novo (retomada). Pausa da API ou corte de gasto param o comando, que retoma do ponto em que parou.
7. **Relatório** no fim: `relatorio.md` (numa execução seguinte da mesma rodada, `relatorio_2.md` e assim por diante), com uma linha por caso, o custo da rodada somado de `chamadas.jsonl` e 5 aprovadas sorteadas com a semente 32 (`[base]`). Traz o motivo inteiro de cada descarte e, desde o brief 043, a seção "Trocas de variante", com o porquê de cada uma.

**Catálogo de elementos (brief 033).** Os casos rodam em ordem (B01 a B20), e cada peça aprovada já alimenta o banco das seguintes. Os passos acima mudam assim:

- **Redação:** a `estrutura` leva também as fichas do catálogo do tipo (`elementos.fichas_em_markdown`): a tabela bloco → códigos do mapa, os obrigatórios e as fichas. A parte `conteudo` leva os exemplos do banco escolhidos no primeiro pedido do caso; os ids ficam em `<id>_v<k>_oferecidos.json`, e a versão 2 recebe os mesmos. O redator marca cada parte com `<!-- elemento: CÓDIGO -->` (ou `| base: <id>`, quando usa ou adapta um exemplo) e devolve em `recusas` os exemplos que recusou.
- **Programa:** primeiro a marcação (`elementos.conferir_marcadores`): código fora do catálogo ou dos blocos do tipo, `base` não oferecida ou de outro código, obrigatório sem parte e texto antes do primeiro marcador. Depois, as regras acima, sobre o texto sem as linhas de marcador.
- **Conferência:** a `estrutura` leva também as fichas, e o item `elementos` é pedido em todos os casos.
- **Decisão:** na reprovação, cada item `nao_passa` cujo trecho está numa parte com `base` grava `erro_apontado` no exemplo da base.
- **Aprovada:** `aprovadas/<id>.md` sem os marcadores, `aprovadas/<id>_marcada.md` com eles, e a `FichaEscolha` com os códigos presentes e a versão do catálogo. Logo depois, o banco.
- **Relatório:** seção "Banco de exemplos" (criados, usados, adaptados, recusados, erros apontados, obrigatórios sem exemplo, partes `sem_codigo` e recusas de id não oferecido) e seção "Reprovadas pelo responsável".
- **`--reprovar <caso> --motivo "..."`:** sem chamar a API, grava `reprovado_pelo_responsavel` nos exemplos criados pela peça e nos que ela usou sem mudança, e a nota `aprovadas/<id>_reprovada_pelo_responsavel.md`. Repetido, não grava de novo.

**Endereçamento fixo por tipo (`enderecamento.py`, brief 043).** Decisão do responsável de 24/12/2026. Desde 25/12/2026 (brief 049), o número do juízo é o campo `[Nº]`, no lugar da lacuna `___`. A fórmula fica em `dados/base/enderecamentos.json`:

| Tipo | Endereçamento |
|---|---|
| Petição inicial em juizado e manifestação sobre aviso de recebimento | `AO JUÍZO DO [Nº] JUIZADO ESPECIAL CÍVEL DA COMARCA DE [CIDADE/UF]` |
| Embargos de declaração | `AO JUÍZO DA [Nº] VARA CÍVEL DA COMARCA DE [CIDADE/UF]` |

- A fórmula vai nos pedidos de redação e de conferência. O programa reprova a petição cujo endereçamento (elemento C01) seja diferente dela; só espaços repetidos não contam. Vale também para o trecho trocado pelo agente (7.8). Na versão correta do responsável, é aviso, e não impede.
- **`base --trocar-enderecamento`**, sem API, para todas as rodadas: cada petição aprovada com outro endereçamento, menos a reprovada inteira pelo responsável, ganha uma versão nova só com ele trocado, com a origem `enderecamento`. O exemplo do banco que já traz a fórmula é usado de novo. As decisões dos outros trechos ficam como estão, também o texto ainda não aplicado; no endereçamento, `aprovo` continua `aprovo`, e `reprovo` fica vazio, com o que estava escrito e um aviso. Todo exemplo de endereçamento fora da fórmula recebe o evento `fora_da_formula` e sai do banco, mesmo aprovado e em uso. Rodado de novo, não grava nada; interrompido, termina o que faltou.

### 7.6 Banco de exemplos de elementos (`elementos.py`, brief 033)

- **Catálogo:** `dados/elementos/catalogo_v7.json`, gravado uma vez por `python -m fabrica elementos --importar <catálogo .md> --data AAAA-MM-DD --dono "nome"` a partir de `docs/referencias/elementos_peticoes_catalogo_v7_2026-12-01.md` (seção 6). A importação recusa catálogo sem 213 fichas, com campo faltando, código repetido ou totais por família e por peso diferentes dos do brief. O código do elemento (C01 a K29) é a chave do banco.
- **Mapa:** `dados/elementos/mapa_tipos.json`, com os códigos que cada bloco da estrutura aceita (ou `sem_codigo`), os obrigatórios e os que valem para a peça inteira. A estrutura aprovada continua decidindo os títulos e a ordem.
- **Versão em uso** (brief 043): a do catálogo e do mapa da seção `[elementos]` do `config.toml`; mapa de versão diferente da do catálogo é recusado. `python -m fabrica elementos --consolidar --versao N --data AAAA-MM-DD --dono "nome"` junta ao catálogo em uso os elementos novos e as liberações aprovados na página (7.9) e grava `catalogo_v<N>.json` e `mapa_tipos_v<N>.json`, sem mudar os anteriores. Recusa versão que já existe e rodada aberta ou parada. A troca só passa a valer quando o responsável muda as duas linhas do `config.toml`.
- **Pastas:** `saida/banco_exemplos/exemplos/<código>/<id>.json`, um `ExemploElemento` por arquivo, gravado uma vez; `saida/banco_exemplos/eventos.jsonl`, só acrescentado, um `EventoExemplo` por linha (`criado`, `usado`, `adaptado`, `recusado`, `erro_apontado`, `reprovado_pelo_responsavel`; `aprovado_pelo_responsavel`, do 035; `atualizado_por_correcao`, do 036; `elemento_atribuido` e `atribuicao_desfeita`, do 037; `variante_atribuida` e `variante_corrigida_pelo_responsavel`, do 038; `decisao_desfeita`, do 041; `nenhuma_variante` e `fora_da_formula`, do 043). Em cada petição vale a última decisão do responsável; se petições divergem sobre o mesmo trecho, a reprovação o tira do banco (brief 041). O id é `<código>_<rodada>_<caso>_<n>`, com `n` a posição da parte na peça. Comum a todas as rodadas, fora do git.
- **Gravação:** parte sem `base` vira exemplo novo; com `base` e o mesmo texto (sem espaços repetidos), só `usado` na base; com texto diferente, exemplo novo com `pai` e `adaptado` na base. Exemplo oferecido e não citado recebe `recusado` ("não usado, sem motivo"). Exemplo ou evento igual a um já gravado não é gravado de novo, e a retomada não repete nada.
- **Origem** (brief 043): todo exemplo novo diz quem escreveu o texto, `ia_forte` (o redator e o agente) ou `pessoa` (a versão correta do responsável e a fórmula do endereçamento). O gravado antes do brief não traz o campo e conta como "não registrada".
- **Trecho aprovado e compartilhado** (brief 043; decisão de 23/12/2026): o trecho aprovado pelo responsável que o agente trocou numa petição continua no banco enquanto outra petição aprovada o usar na versão mais nova; quando nenhuma usa mais, sai, e não volta. A conta é feita na leitura, vale também para as trocas já feitas, e os eventos não mudam. O trecho não aprovado sai na troca, como antes; o reprovado, o que tem erro de correção e o que está fora da fórmula do endereçamento saem sempre.
- **Escolha:** para cada código dos blocos do tipo, só exemplos do mesmo tipo e código, sem reprovação do responsável, sem erro achado por regra de correção do revisor e com menos de 2 erros apontados (`[banco] erros_para_sair`; o aprovado pelo responsável não conta esse limite); primeiro o aprovado pelo responsável, depois a mesma matéria, mais usos aceitos (`usado` + `adaptado`), menos erros e o id; no máximo 2 por código (`[banco] oferecidos_por_codigo`). Para o elemento com variante pedida, só exemplos dessa variante (7.10). O trecho que saiu do banco não vai em pedido novo, nem na versão 2 nem na retomada (brief 041). No pedido de redação, o aprovado aparece como "modelo aprovado pelo responsável" (brief 035).

### 7.7 Revisão por trechos e correções do revisor (`revisao_trechos.py`, brief 035)

1. **Pasta de aprovação.** Cada petição aprovada pela conferência do comando `base` é gravada em `peticoes_para_aprovar/<rodada>/` (raiz do repositório, fora do git e de `saida/`): `<id>_<tipo>_<matéria>.md` (a versão limpa), `<id>_revisao.md` (o formulário) e `LEIA-ME.md` (refeito a cada execução, com o número de trechos a revisar de cada petição, 7.8, item 7). `revisao --preparar` grava a pasta de uma rodada já feita, sem API, sem sobrescrever formulário. É a única gravação fora de `saida/` além da importação do catálogo: num temporário e depois renomeada.
2. **Formulário.** Um bloco por trecho marcado, na ordem da petição: `### Trecho n de N — <elemento> (<código>) <!-- trecho: <id do exemplo> -->`, o texto, `Decisão:` e `Motivo:`. O exemplo é o criado pela parte ou, se a parte usou um exemplo sem mudança, o próprio exemplo de base.
3. **Aplicar** (`revisao --aplicar`): formulário com erro (decisão desconhecida, reprovo sem motivo) não aplica nada. Trecho aprovado: `aprovado_pelo_responsavel`. Trecho reprovado com motivo: uma chamada `classificar_correcao` (Opus, esforço médio, teto 8000); sem motivo, ou com a linha `Só esta petição: sim`, nenhuma (brief 059, 7.8) e, depois, `reprovado_pelo_responsavel` com o id da correção. Decisão igual à última aplicada não se aplica de novo; a decisão mudada ou desfeita depois de aplicada vale ao aplicar outra vez, com o evento `decisao_desfeita` quando ela volta a vazia (brief 041). Cada aplicação grava em `saida/correcoes/aplicacoes.jsonl` o começo e o fim: a retomada de uma aplicação interrompida mostra também o que foi feito antes da parada, e aplicar sem novidade não regrava o resultado (brief 043). Resultado em `peticoes_para_aprovar/<rodada>/resultado_da_revisao.md`.
4. **Correções** (`saida/correcoes/correcoes.jsonl`, só acrescentado, ids `K0001`…). Regra do programa: só se o padrão compila, acha o erro no trecho reprovado e não acha nada em trecho aprovado pelo responsável (a fórmula: falta no reprovado e está nos aprovados do mesmo elemento); senão, vira orientação ao redator, com o motivo. Recusa ou resposta fora do formato duas vezes: orientação ao redator com o motivo do responsável. Desde o brief 059, a correção só vale para as próximas petições depois de aprovada (item 7). A regra entra no passo do programa do `base`; a orientação, na `estrutura` do pedido de redação (`## Correções do revisor`); a pergunta, como item `correcao_<id>` da conferência. Alcance: `elemento` (tipos que têm o elemento), `variante` (só as partes naquela variante, brief 038), `tipo_de_peca` ou `todas`. Vale o elemento e a variante que o banco dá ao trecho, e não os do marcador (brief 043).
5. **Reconferência**, sem API, logo depois de aplicar: as regras do programa que o responsável aprovou (item 7) sobre todas as aprovadas de todas as rodadas e sobre os exemplos ainda oferecidos. Exemplo com o erro: `erro_apontado` com o id da correção, e deixa de ser oferecido. Petição com o erro: `saida/correcoes/a_refazer.jsonl`, e o arquivo dela na pasta de aprovação vai para `a_refazer/`. A petição sai da lista quando a versão mais nova não tem mais nenhuma das violações, por uma linha nova de baixa (brief 043).
6. **Refazer em lote** (`base --rodada bNN --refazer`, numa rodada nova): refaz pelo fluxo do `base` as petições da lista, com as correções violadas no `motivo` do primeiro pedido; a aprovada volta à pasta de aprovação da rodada nova e baixa a lista (`saida/correcoes/refeitas.jsonl`). Inclui os casos de cobertura de variante da rodada de origem; rodada em que o caso já tem desfecho é recusada, com o pedido de uma rodada nova (brief 043).
7. **Guardrails** (`fabrica/guardrails.py`, brief 059). Guardrail é a regra que nasce de um erro e vale para as próximas petições: as correções (`K0001`…) e as propostas tiradas dos lotes (`G0001`…).
    - **Só vale depois de aprovado.** `saida/correcoes/guardrails.jsonl`, só acrescentado, tem as decisões do responsável, e vale a última de cada id. Sem linha, a regra está `a_aprovar`; `aprovado` vale, com o texto aprovado; `desligado` não vale e pode ser ligado de novo. `correcoes.jsonl` não muda.
    - **Uma porta só:** `guardrails_vigentes` é o que leem a redação e a conferência da base, as regras do programa, a reconferência, o congelamento das rodadas e as "Regras fixas em vigor". Abrir um ensaio ou uma rodada avisa quantos esperam, sem bloquear.
    - **A propagação (7.11) não espera a aprovação:** a correção conserta o que existe, e o guardrail evita o erro no que vier. Aprovar, corrigir ou desligar não chama IA, não propaga e não refaz leitura paga. O caso difícil que restar usa o texto aprovado na escrita e na conferência.
    - **Normas:** a que o responsável escreve no texto segue 5.6 (brief 056). A que só a IA escreveu continua barrada se não está na lista, mesmo com a regra aprovada, e aparece em amarelo no cartão.
    - **Propostas dos lotes:** um pedido `propor_guardrails` lê os problemas de `revisao_api/problemas_confirmados.csv` com `onde = peticao`, menos os alarmes falsos do config. O programa descarta, com o porquê, a proposta com menos de `minimo_de_peticoes` petições, id que não existe, tipo ou elemento fora do mapa, norma que não está nos problemas de origem ou texto igual ao de outra regra. O que passa fica em `saida/correcoes/propostas_de_guardrail.jsonl`, `a_aprovar`. O mesmo arquivo não é pago de novo, e nenhuma petição existente muda.

### 7.8 Página de revisão, correção em dois campos e atualização por trecho (brief 036)

1. **Página** (`python -m fabrica revisar [--rodada <rodada>]`): `fabrica/interface/servidor.py` (só `http.server`) escuta só em 127.0.0.1, na primeira porta livre a partir de `[revisao] porta_inicial` (8765; `portas_tentadas`, 50), e abre o navegador padrão; `Ctrl+C` encerra. A página (`fabrica/interface/revisao.html`, JavaScript simples, sem biblioteca nem internet) lê e grava os mesmos formulários `_revisao.md` do caminho pelo Terminal; a decisão é gravada na hora. Rotas JSON: `GET /api/rodadas`, `/api/peticoes`, `/api/peticao`, `/api/parecidos`, `/api/andamento`, `/api/sugestoes`, `/api/variantes`; `POST /api/decisao`, `/api/estimar`, `/api/aplicar`, `/api/sugestao`, `/api/variante`, `/api/variantes/pedir`, `/api/variantes/validar`. O `POST` é recusado (403) se o `Host` ou o `Origin` não for o do próprio servidor, ou se não vier como `application/json`; `/api/aplicar` só roda com o código que `/api/estimar` devolveu, e com as mesmas decisões (brief 043). Uma gravação por vez, e nenhuma durante a aplicação; decisão sobre texto que mudou depois de a página abrir é recusada (brief 041). Brief 059: `GET /api/guardrails` e `POST /api/guardrail`, `/api/guardrails/estimar` e `/api/guardrails/procurar`, na aba "Guardrails". Escrita só dentro de `peticoes_para_aprovar/` ou `saida/`. O comando segura a trava de comandos enquanto a página está aberta.
2. **Correção em dois campos.** O formulário ganha `Versão correta:` (várias linhas, até o próximo `###`) depois de `Motivo:`; reprovar exige um dos dois. Motivo: classificação do brief 035 (com a versão correta no `conteudo`, se houver). Versão correta: entra literalmente numa versão nova da petição; o que as regras do programa acharem, inclusive norma fora das listas (brief 056), vira aviso ou nada e não impede a troca. Só não é gravado o que quebraria o arquivo, e a mensagem diz o que mudar. O que ele digita fica guardado no navegador até ser salvo e volta ao campo quando a página reabre. Se a correção traz norma nova, a página diz em uma linha qual é; o trecho novo vira exemplo (`pai` = o antigo, `criado` e `aprovado_pelo_responsavel`) e o antigo sai do banco.
    - **Só esta petição** (brief 059). "Corrigir só esta petição", com a versão correta preenchida, grava a linha `Só esta petição: sim` depois de `Decisão:`. O texto entra como escrito, sem IA, sem guardrail e sem ir a nenhuma outra petição, nem à de texto igual; também não serve de exemplo para as próximas. A marca fica no evento do banco e na origem da versão, e `propagacao.causas` a deixa de fora. Sair do campo mantém a marca; "Salvar correção" a tira. A versão correta sem motivo tem o mesmo tratamento. Na petição da fábrica, o texto não muda (brief 046), e a versão fica só no registro.
    - **Dois avisos do programa** (brief 059), que não impedem: valor, data, CPF, CNPJ ou número de processo da versão correta que não está na petição nem na ficha; e a reprovação que repete o motivo da correção que já mudou o trecho, que só é gravada com um segundo clique em "Salvar correção".
3. **Versões** (`saida/base/<rodada>/versoes/<id>_r<n>.md`, `_marcada.md` e `.json` com a origem, modelo `OrigemVersao`): `r1` é a aprovada em `aprovadas/`, que não muda. O trecho trocado ganha o exemplo `<código>_<rodada>r<n>_<caso>_<parte>`, e o marcador da parte aponta para ele. A pasta de aprovação mostra sempre a versão mais nova; o formulário é regravado: trecho sem mudança mantém a decisão, também a escrita com erro de preenchimento; o motivo e a versão correta ainda não aplicados passam para o trecho novo, com aviso (brief 041); trecho do agente volta a "a revisar" com "atualizado pelo agente" no título, e a versão correta do responsável fica aprovada. O `.json` é gravado por último e diz que a versão existe. **Interrupção** (brief 043): a aplicação seguinte começa terminando o que ficou pela metade, em todas as rodadas (o exemplo, os eventos, a linha do trecho olhado e a pasta de aprovação); arquivo pela metade com outro conteúdo não é sobrescrito, e a versão usa o número seguinte.
4. **Atualização das parecidas** (`fabrica/atualizacao.py`). Desde o brief 054, quem escolhe os trechos, no banco inteiro, é `propagacao.py` (7.11), e quem escreve é a LLM local; a API lê e confere em grupos, com `conferir_trocas` no lugar da conferência completa (brief 058); o pedido `atualizar_trecho` à API, descrito a seguir, só sai quando o responsável manda um caso difícil de petição-modelo para ela. Cada correção e cada versão correta é uma origem; as duas da mesma reprovação são uma só. Alvos: em todas as petições aprovadas de todas as rodadas, menos a própria e as reprovadas pelo responsável (`base --reprovar`); regra do programa, só os trechos em que ela acha a violação; orientação ou pergunta, os trechos do mesmo elemento (com alcance `tipo_de_peca`, só no mesmo tipo); versão correta, os trechos do mesmo elemento em todos os tipos. Um pedido `atualizar_trecho` (Opus, esforço médio, teto 8000) por trecho; resposta `RespostaAtualizacao`. Atualiza: regras do programa na petição nova (divergência nova → segundo pedido com a divergência no `motivo`; de novo → a revisar pelo responsável), depois a conferência completa (`base_conferencia`; reprovada → a mudança não é gravada e o trecho fica a revisar pelo responsável); passou → versão nova, exemplo novo e `atualizado_por_correcao` no antigo, que deixa de ser oferecido, salvo o aprovado ainda em uso (7.6). O erro que a correção manda tirar, se continua no texto novo, também gera o segundo pedido. Trecho que o agente não conseguiu atualizar volta a "a revisar", com o porquê no formulário; o `aprovo` fica sem efeito, e a reprovação do responsável continua (brief 043). Cada trecho olhado: `saida/correcoes/atualizacoes.jsonl` (a retomada não repete pedidos). A reconferência do 035 roda depois, sobre a versão mais nova: o que não se consertou por trecho vai para "a refazer".
5. **Estimativa** antes de gastar (`POST /api/estimar` e o Terminal, que pede `s` para seguir): decisões, classificações, versões, trechos, número máximo de envios e custo no pior caso. Conta todo envio que pode acontecer: o segundo pedido ao agente, o segundo pedido por resposta fora do formato em cada tarefa e a conferência; a correção nova é classificada antes, e a estimativa vem depois, com o alcance de cada uma (brief 054, 7.11). Desde o brief 058, a estimativa de "Aplicar revisão" conta a leitura dos trechos e a conferência das trocas, com o custo provável e o máximo; os casos difíceis têm a sua (`POST /api/casos/estimar`), e a aba mostra o custo de mandar todos (`GET /api/casos/custo`). O máximo confirmado fica gravado, e "Continuar" não passa dele. Por isso, o número fica bem acima do gasto real. Tokens pelos caracteres, com o esquema da resposta, sem chamar a API. Sem decisão nova, mas com trechos pendentes, a página oferece "Retomar". Acima de `[revisao] aviso_estimativa_centavos` (US$ 5,00), aviso em destaque.
6. **Cartões** (correção de 2026-12-09): no alto, a situação por escrito ("Aprovado", "Reprovado", "Atualizado pelo agente" ou, no trecho sem decisão, o rótulo do item 7; nas sugestões, "A validar", "Aprovada" ou "Recusada"); só os botões das ações possíveis (a revisar: Aprovar e Reprovar; aprovado: Reprovar e Desfazer aprovação; reprovado: Aprovar e Desfazer reprovação; o mesmo nas sugestões), cada um no seu lugar reservado, nenhum "aceso". De aprovado, Reprovar abre os dois campos com o texto já escrito. Desde o brief 046, a página abre no filtro "A revisar", também ao trocar de rodada, e o trecho sem decisão que não está a revisar mostra só o Reprovar, para o caso de o responsável discordar. O painel "Mesmo trecho nas outras petições" abre pelo botão "Ver nas outras petições" ou pelo clique no cartão sem texto selecionado; abri-lo não refaz os cartões, e a seleção de texto continua.
7. **O que está a revisar** (`fabrica/pendencia.py`, brief 044; decisão do responsável de 24/12/2026). O número do alto, o de cada petição da lista, o filtro "A revisar" e o `LEIA-ME.md` da pasta de aprovação saem da mesma função, `situacoes`, que lê os formulários de todas as rodadas e o banco e não grava nada: sair da conta não é aprovação. Os grupos ficam em `dados/elementos/grupos_de_leitura.json`; vale o código que o banco dá ao trecho; código fora das listas e trecho sem elemento são próprios do caso; código em dois grupos é recusado. Vale a primeira linha que couber:

| Ordem | Trecho | A revisar? | Rótulo no cartão |
|---|---|---|---|
| 1 | Com decisão do responsável | Não | "Aprovado" ou "Reprovado" |
| 2 | Com erro de preenchimento, ou que o agente não conseguiu atualizar | Sim | "A revisar" |
| 3 | Igual a um aprovado do mesmo elemento, em petição de qualquer tipo e rodada | Não | "Já validado na B01" |
| 4 | Endereçamento (C01) igual à fórmula de `dados/base/enderecamentos.json` (brief 045) | Não | "Fórmula fixa definida pelo responsável" |
| 5 | Formal, com um aprovado do mesmo elemento no mesmo tipo de peça (brief 045) | Não | "Formal: modelo já aprovado na B01" |
| 6 | Formal, sem aprovado no tipo (brief 045) | Todos os do elemento na petição de menor id | "A revisar"; nas outras petições, "Formal: basta revisar o da B11" |
| 7 | Repetido, com um aprovado do mesmo elemento no mesmo tipo de peça | Não | "Adaptado do modelo aprovado na B01", se foi feito a partir dele (`pai`, por quantos passos forem) e o texto é outro (brief 045); senão, "Repetido: modelo já aprovado na B01" |
| 8 | Repetido, sem aprovado no tipo | Só o da petição de menor id | "A revisar"; nos outros, "Repetido: basta revisar o da B11" |
| 9 | Próprio do caso | Sim | "A revisar" |

   - **Igual** não considera maiúsculas, acentos, espaços repetidos nem marcas do Markdown; a lacuna `___` conta como texto. Trecho sem elemento não entra na linha 3.
   - **Aprovado** é o que tem `aprovo` no formulário, mesmo antes de aplicar, ou, se o trecho não está mais no formulário, aprovação ainda válida no banco. O que está escrito no formulário vale sobre o banco, também a decisão desfeita. Trecho reprovado em alguma petição não serve de modelo.
   - **Linha 4:** a fórmula é a do tipo da petição; na petição da fábrica, a do rito da ficha. "Igual" é o mesmo da linha 3.
   - **Linhas 6 e 8:** o escolhido é o de menor id entre os que as linhas 1, 3 e 4 não tiraram da conta. Vale entre as rodadas: a petição da fábrica pode apontar para uma petição-modelo.
   - A petição de outra rodada aparece com a rodada: "Já validado na B01 (b01)". A petição reprovada inteira (`base --reprovar`) não tem nada a revisar, e o rótulo dos trechos dela sem decisão é "Petição reprovada inteira".
   - Os números são refeitos, para todas as petições, depois de cada decisão, da validação de uma sugestão e no fim da aplicação.
   - Petições da fábrica (item 8): valem as mesmas linhas, junto com as aprovações das petições-modelo do mesmo tipo. Os cartões gerais e os das amostras ficam a revisar até a decisão, salvo "É o erro do gabarito?" quando o erro não existe. Petição respondida não tem nada a revisar.

8. **Petições da fábrica** (`fabrica/revisao_fabrica.py`, brief 046). A mesma página, com as rodadas `eNN` e `rNN` no seletor. O texto da petição da fábrica nunca muda: o teste dos conferentes mede esse texto.
   - **O que entra.** Ao abrir, a página grava o formulário de cada petição que falta em `peticoes_para_aprovar/<rodada>/<peça>_revisao.md`; o que existe nunca é regravado. No ensaio, a última versão, só depois do veredito final. Na rodada, a primeira versão, sem o veredito da fábrica; depois de respondida com a ficha aprovada, se a versão aprovada for a segunda ou a terceira, entra também a "leitura de publicação". Cada cópia das duas amostras é um item da lista.
   - **Trechos.** Cada bloco `##` é um trecho, com o id `<peça>_v<k>_<bloco>`; o elemento é o primeiro código do bloco em `dados/elementos/mapa_tipos.json`, ou `sem_codigo`. A marca de documento sintético não é trecho. Não há troca de variante.
   - **Cartões gerais,** depois do último bloco: no ensaio, formato e dado que pareça real; na rodada, dado que pareça real, caso fictício e citações; na leitura de publicação, dado que pareça real. Reprovar exige o motivo. Nas amostras, "O erro existe?" e "É o erro do gabarito?", ou "O erro pedido existe?": aprovar é sim, reprovar é não, sem motivo.
   - **Aplicar.** O motivo escrito num bloco vira correção (7.7) e segue para as petições-modelo; a versão correta entra no banco, com origem `pessoa` e já aprovada, e também se propaga. No bloco `sem_codigo`, a versão fica só no formulário, com aviso. A aprovação não entra no banco. O motivo dos cartões gerais não passa pela IA. O que já foi aplicado fica em `saida/correcoes/decisoes_da_fabrica.jsonl`, só acrescentado.
   - **Resposta.** Sem nada a revisar na petição (ou na amostra inteira), a aplicação grava `saida/cartoes/<id>_respostas.json`, uma vez só, e, na rodada, a segunda etapa e a concordância. `veredito_peca` é "aprovada" se nenhum bloco foi reprovado; no ensaio, bloco reprovado não reprova o formato. Depois disso, mudar uma decisão é recusado.
   - **Chamadas.** Os pedidos de classificação levam a rodada `revisao_<rodada>`: não contam no custo por peça nem nas respostas fora do formato do ensaio.
   - **Trava.** Com a página aberta, outro comando da fábrica diz que é ela que está aberta e como fechá-la (`peticoes_para_aprovar/.pagina_aberta`).

### 7.9 Sugestão de elemento validada pelo responsável (`sugestao_elemento.py`, brief 037)

1. **Quando:** no `base`, logo depois de cada petição aprovada que tenha trecho `sem_codigo`, uma chamada `sugerir_elemento` (Opus, esforço médio, teto 8000) cobre os trechos sem elemento dela; para rodadas já feitas, `elementos --sugerir --rodada bNN`, que mostra as chamadas e o custo estimado e pede confirmação. Trecho com sugestão pendente ou aprovada não é pedido de novo; o da sugestão recusada, sim.
2. **Pedido:** `estrutura` = índice do catálogo (v7 e elementos novos aprovados), mapa do tipo, sugestões vivas e recusadas do tipo (com a observação do responsável); `ficha` = tipo, matéria, tese e rito; `conteudo` = cada trecho, com a seção e os vizinhos. Resposta `RespostaSugestaoElemento`: um item por trecho, `liberar_existente`, `criar_novo` (ficha completa, com a família) ou `mesma_sugestao` (o id, `S` mais 4 dígitos, vale no campo `sugestao` ou no `codigo`: o que tiver o padrão; nenhum, ou dois ids diferentes, é fora do formato; correção do 037, 2026-12-09); resposta incompleta, com bloco fora do mapa ou com sugestão desconhecida é fora do formato (um pedido igual; de novo, o trecho fica sem sugestão, e o relatório da rodada diz). Na retomada, antes de qualquer pedido novo e da estimativa, as respostas já gravadas e recusadas como fora do formato (versões de pedido de que nenhuma tentativa foi usada) são relidas pela regra atual, sem chamar a API.
3. **Programa:** código de liberação fora do catálogo ou com `[conferir]` vira `criar_novo` sem ficha, com a recusa na justificativa (não pode ser aprovado; recusar faz a IA sugerir de novo). Elemento novo recebe o próximo número livre no fim da família, contando os pendentes; o recusado fica vago.
4. **Eventos** em `saida/elementos/sugestoes.jsonl` (`sugerida`, `trecho_agrupado`, `aprovada`, `recusada`, `validacao_desfeita`), ids `S0001`…
5. **Validação na página** (filtro "Sugestões de elemento"; `GET /api/sugestoes`, `POST /api/sugestao`): aprovar, recusar (com observação) ou desfazer, com confirmação; repetir a decisão não muda nada. A cada validação, `saida/elementos/complemento.json` é refeito dos eventos (liberações e elementos novos), com a cópia do anterior em `saida/elementos/.historico/` (exceção à regra de não sobrescrever em `saida/`, como o `rodadas.json`; ADR 003). Cada liberação leva a data da aprovação dela. Repetir uma decisão completa o que uma interrupção deixou pela metade (brief 043).
6. **Efeito:** `elementos.ler_catalogo_gravado` e `elementos.ler_mapa` somam o complemento ao catálogo v7 e ao mapa, que não mudam; valem para a escolha de exemplos, as fichas dos pedidos, a conferência dos marcadores e o formulário. Aprovar liga os trechos cobertos: evento `elemento_atribuido` no banco (desfazer: `atribuicao_desfeita`) e o nome do elemento no título do trecho no formulário, com a decisão do texto mantida e a cópia do formulário em `.historico/`. O marcador na petição continua `sem_codigo`; o código do trecho vale pelo banco.

### 7.10 Variantes de elemento (`variantes.py`, brief 038)

1. **O que é:** tipos diferentes da mesma parte da petição, dentro de um elemento (por exemplo, procuração com poderes gerais ou com poderes especiais, no C04). O código do catálogo não muda. As aprovadas de início estão em `dados/elementos/variantes_aprovadas.json`; as propostas pela IA e validadas na página, em `saida/elementos/variantes.jsonl`, só acrescentado. O programa usa as duas.
2. **Marcador:** `<!-- elemento: C04 | variante: C04-especiais -->`. Na redação, toda parte de elemento com variantes tem exatamente uma, e variante que não existe é divergência do programa. Nas partes já escritas, vale a do banco: a da classificação ou a da troca do responsável na página. Variante que deixou de existir volta a "sem variante" (brief 043).
3. **Cobertura:** cada variante precisa de pelo menos uma petição aprovada em cada tipo em que o elemento aparece. A variante pedida a cada caso segue essa conta e fica em `<id>_variantes.json`. `base --rodada bNN --cobrir-variantes` monta, uma vez por rodada (`casos_cobertura.json`), os casos que faltam; variante aprovada depois pede uma rodada nova, e a mensagem diz isso.
4. **Classificação:** `elementos --classificar-variantes --rodada bNN`, tarefa `classificar_variante`, para as partes já escritas. Se nenhuma variante descreve o texto, a resposta é `nenhuma_destas`, com a justificativa (brief 043): não há segundo pedido, o trecho fica "sem variante", o evento `nenhuma_variante` guarda a justificativa e as variantes oferecidas, e a página a mostra. O trecho só é pedido de novo quando as variantes do elemento mudarem. `nenhuma_destas` não é variante: não vale no marcador nem entra na cobertura.
5. **Proposta:** `elementos --propor-variantes`, tarefa `propor_variantes`, para os elementos marcados na página com "Este elemento tem tipos diferentes": de duas a quatro variantes, a partir de até 10 trechos (`[variantes]`). A validação é na página.

### 7.11 A correção no banco inteiro (`acervo.py` e `propagacao.py`, brief 054)

1. **O banco** (`acervo.ler`): as petições-modelo aprovadas (`saida/base/`), as petições `conferida` do `indice.csv` dos lotes (`[acervo] pasta_dos_lotes`, só leitura) e as rodadas aprovadas já publicadas (`rNN`). Ensaio (`eNN`) nunca entra. Pasta dos lotes que não existe: aviso, e o resto funciona.
2. **Versões.** O original dos lotes e das rodadas nunca muda. Cada troca grava `saida/acervo/versoes/<id>_r<n>.md` e, por último, o `.json` com a origem e o SHA-256 do original. `acervo.versao_atual(id)` devolve o texto em uso. Original que mudou depois da primeira versão sai do alcance e aparece no resultado. Nas petições-modelo, valem as versões de 7.8. Desde o brief 062, a ficha de uma petição dos lotes também tem versão, em `saida/acervo/fichas/<id>_f<n>.json`, e as versões gravadas juntas (`junto`) só valem se todas estiverem no disco (7.14).
3. **Causas.** A regra de forma de `dados/acervo/`, a correção (`K0001`…) e a versão correta sem motivo aplicada antes do brief 059; as novas ficam só na petição delas (7.8). A correção e a versão correta da mesma reprovação são uma causa só. A cada aplicação, todas as causas são comparadas com todas as petições: a petição que entrou depois também recebe.
4. **Camadas 1 e 2, sem IA.** Texto igual, no mesmo elemento e variante, recebe a versão correta, se ela não depende do caso. Troca de forma: cada `de` tem de existir no trecho reprovado e em nenhum aprovado, e as trocas têm de reproduzir a versão correta; senão, são descartadas, e a correção segue para a camada 3. Trecho aprovado pelo responsável só muda pela regra de forma, e continua aprovado.
5. **Camada 3, com a IA.** Desde o brief 058, a triagem é da API, a reescrita é da LLM local e a conferência é da API, em grupos de 10 (item 12). A API só escreve os casos difíceis que o responsável manda. Candidatos pelos termos de busca, ou todos os do elemento (`busca_completa`). Se o erro é a falta de fundamento legal (`falta_de_norma`, brief 056), só os do elemento cuja seção (`##`; nas petições-modelo, `###`) não cita norma nenhuma. Textos iguais vão uma vez. Triagem em grupos de 20, só com o tipo, a área e o rito; resposta com defeito tem um reenvio, e o trecho sem resposta vira dúvida. Depois, a reescrita. O texto idêntico, caractere por caractere, em duas ou mais petições dos lotes ou das rodadas, com `muda` e `vale_para_todas`, é escrito **uma** vez e conferido **uma** vez, com até três petições de exemplo, de tipos diferentes quando houver (brief 055). O programa confere o texto novo em cada petição: a que reprova vai às dúvidas, e as outras mudam. Sem confirmação, o grupo vira uma dúvida só. A decisão é gravada em `reescritas.jsonl` antes da primeira troca; a petição que entrar depois com o mesmo texto recebe o novo sem pedido, seja qual for o tipo dela. Nos outros casos, um pedido de escrita por trecho, com a petição inteira. O pedido de reescrita leva a lista de normas que o texto novo pode citar e o que cada uma diz: as da correção e as da própria petição (nos lotes, a lista `normas` da ficha) (brief 056). Nas petições-modelo, sempre uma a uma. A conferência é a mesma para a base, os lotes e as rodadas, e `nao_serve` não troca nada (brief 058).
6. **Conferência do programa, nas três camadas:** marcas e títulos iguais; norma nova só da tabela da fábrica, das normas do responsável, da própria correção, da própria petição ou da ficha dela ou, fora das petições-modelo, de `normas_conferidas.csv` com link oficial; nenhum dado que pareça real; colchetes do padrão, da própria petição ou da versão correta. O que reprova fica como está e vai para as dúvidas. No texto que o responsável escreveu (versão correta ou resposta a uma dúvida), só impede o que mudaria as marcas ou os títulos; o resto é aviso (brief 056).
7. **Na página.** "Aplicar revisão" primeiro classifica o que é novo (`/api/classificar`; custa alguns centavos, não é cobrado de novo se o responsável cancelar) e depois mostra o alcance de cada correção. Junto do custo máximo vem o **provável** (brief 055): os pedidos esperados vezes o custo médio real de cada tarefa em `saida/registro/`, ou o de `atualizar_trecho`, se a tarefa nunca rodou. Não aparece se nem ela rodou, nunca passa do máximo e, antes da triagem, conta que todo texto muda e serve a todas as petições que o têm. "Levar ao banco o que já foi decidido" (`/api/levar`) faz só as camadas 1 e 2 do que já existe, sem custo. O filtro "Banco inteiro" mostra o resultado por correção, com o antes e o depois, "Desfazer em todas", "Desfazer nesta" e "Aplicar de novo". O filtro "Casos difíceis" (até o brief 056, "Dúvidas") mostra uma vez cada texto igual, com a proposta, se houver, e o motivo; a resposta vale para o grupo, e são opcionais. Nada dos lotes conta em "a revisar".
8. **Desfazer** grava uma versão nova com o texto anterior. Se outra correção mexeu depois no mesmo trecho, ele fica como está e aparece na lista. O que foi desfeito só volta por "Aplicar de novo".
9. **Ensaios antigos.** O ensaio feito com arquivos congelados diferentes dos atuais sai do seletor da página, que diz quantos são. `revisar --rodada eNN` ainda o abre.
10. **Normas do responsável** (brief 056). A cada aplicação e a cada resposta a uma dúvida, `propagacao.acertar_normas` compara o que ele escreveu e continua valendo (motivos, versões corretas e respostas) com `normas_do_responsavel.jsonl`, só acrescentado: uma linha `entrou` para cada norma nova e uma `saiu` para a que nenhuma correção usa mais. O link vem do dispositivo em `normas_conferidas.csv`; sem ele, da mesma lei; sem nenhum, a norma entra assim mesmo, e o resultado diz "sem link".
11. **Normas proibidas** (brief 057). O que o motivo diz para não usar vem em `normas_proibidas` da classificação e não entra em `normas_do_responsavel.jsonl`. Se o próprio responsável usa a norma na versão correta, ela vale.
12. **A API acha e confere, a LLM local escreve** (brief 058). A medição de 26/12/2026 mostrou a LLM local achando 14% dos trechos que a API achou, contra um mínimo de 90%: ela não diz mais quais trechos têm o problema.
    - **O caminho de cada correção:** a API lê os candidatos, 20 por pedido; a LLM local escreve todos os que têm o problema, numa vez só do porteiro; o programa confere; a API confere, com `conferir_trocas`, até `trocas_por_conferencia` trocas por pedido; e só `serve` muda a petição.
    - **A conferência** recebe a correção e, por troca, o tipo, a área e o rito, o texto antigo, o novo, a ficha e as normas que a petição já cita. Problema antigo em outro trecho não barra: aparece em "Vistos em outros trechos". Resposta com número faltando ou repetido tem um reenvio; depois, caso difícil. O pedido inteiro é gravado em `conferencias.jsonl` antes da primeira troca, e a retomada não o paga de novo.
    - **Norma por norma** (brief 059): o pedido lista as normas que o texto novo acrescenta, com o que a lista diz delas e das outras partes do mesmo artigo, e a resposta diz, de cada uma, a frase que ela apoia e se a sustenta. Um `nao` recusa a troca, mesmo com `serve` na resposta geral; norma sem julgamento tem um reenvio e, depois, é caso difícil. As trocas já aplicadas não são conferidas de novo.
    - **A correção que obriga a escolher uma norma** (`falta_de_norma`): a API lê, e os que têm o problema vão para "Casos difíceis", com o número e o custo. A LLM local não é chamada. A API só escreve depois do clique.
    - **É caso difícil, e a petição não muda:** `nao_serve`; reprovação do programa; norma que não está na correção, na petição nem na ficha; mais de `fracao_maxima_removida` das palavras do trecho antigo a menos; resposta fora do formato duas vezes; pedido que não cabe na janela; e o trecho que a API não decide sem ver a petição.
    - **Casos difíceis:** o responsável deixa como está, aceita a proposta, escreve o texto ou manda para a API (`/api/casos/estimar` e `/api/casos/mandar`), com o custo na tela e a confirmação. A proposta que a API já tinha escrito é conferida primeiro; ela só escreve de novo se essa não servir. O caso que ela escreveu e não resolveu fica `esgotada` e não é mandado de novo. Não contam em "a revisar".
    - **A LLM local é medida enquanto trabalha:** o resultado diz quantos trechos ela escreveu e quantos a API aceitou e recusou. Com `escritos_para_avisar` ou mais e recusa acima de `fracao_maxima_recusada`, a página avisa que ela não serve para aquela correção e oferece mandar os recusados para a API.
    - **A vez:** uma por correção. Vez pedida de volta ou que não vem: a leitura já paga fica guardada, a página diz quantos trechos faltam e oferece "Continuar" (`/api/continuar`). Fechar a página para o trabalho (`/api/parar`).
    - **Sem a API:** as camadas sem IA rodam, e o resto espera, com o aviso; a LLM local não assume a leitura dos trechos nem a conferência. Ela ainda lê a própria correção, como no brief 057, com o aviso "Regra lida pela LLM local. Confira o texto dela antes de confirmar."
    - **O subtítulo:** o cartão do trecho corrigido que perdeu o subtítulo mostra "Repor o subtítulo" (`/api/subtitulo`). Cria uma versão nova, sem IA. Correção em que só mudam o subtítulo, os espaços ou as quebras de linha nunca propaga.
    - **Medição da leitura:** `scripts/comparar_triagem_local.py` e as instruções das duas perguntas ficam só para medir de novo. O aviso que saía dela não está mais na página.
13. **Registro:** `saida/acervo/reprovacoes.jsonl`, `triagens.jsonl`, `reescritas.jsonl`, `conferencias.jsonl` (brief 058) e `propagacao.jsonl`, só acrescentados. Os pedidos levam a peça `acervo_<causa>_…`.

### 7.12 Campos com nome e resumo para busca (`campos/`, brief 060)

As petições são modelos para um agente de IA escrever casos reais. O agente recebe o texto com campos no lugar dos dados do caso (`[VALOR MENSAL DO PACOTE]`), e o número que vem da lei continua escrito. O texto do banco não muda. A pasta fica fora da fábrica e do congelamento.

1. **Candidatos** (`candidatos.py`). O programa numera, no texto da versão atual sem os marcadores, **todo número em algarismo** (brief 061): valor em reais, percentual, data completa, ano solto de 1900 a 2099 (tipo `ano`) e quantidade, com unidade ou sem ela, também em célula de tabela, nos dois lados de um intervalo e nas horas ("22h15" são dois). Por extenso, de "dois" em diante, antes de qualquer palavra; "um" e "uma", só antes de uma unidade da lista do `config.toml`. O valor por extenso é outro candidato. O número em tabela vai com o título da coluna e a linha inteira. Não vão à IA: o que está entre colchetes, em citação de norma ou de julgado (com o número da lei que a 7.13 acrescenta, a lista de súmulas e o ano da lei), em "doc. 3", na numeração, em "uma vez que", o ordinal e o algarismo grudado numa letra ("m2").
2. **Resposta** (`instrucoes/mapear.md`). `campos` (nome, ocorrências e conta), `ficam` (lei, praxe ou outro), `papeis` e o resumo (`problema`, `resumo`, `momento`, `provas`).
3. **Conferência** (`mapa.py`). Antes dela, o programa completa os colchetes que faltam no nome do campo e, na conta, nos nomes que a própria resposta deu (brief 064), e tira do nome a vírgula, o "R$" e o artigo de lei (brief 065); nada mais é corrigido. O nome que já está no texto da petição fica como ela o escreve. Toda ocorrência uma vez; um valor por campo; nome no formato, sem repetição e diferente dos que já estão no texto; resumo sem algarismo, `R$`, `%`, colchete nem artigo (por extenso, passa: brief 064); e, com os exemplos de volta, texto idêntico. Falha: um reenvio só daquela petição, com o motivo; depois, pendente. Conta que não fecha, com tolerância de um centavo: o campo fica, a conta sai e vai para a lista do relatório. A conta é lida símbolo por símbolo (`contas.py`) e nunca é executada como código.
4. **Papel dos nomes que já existem** (`equivalencias.py`). Grupos de 200 nomes → dado, papel e ordem. O nome que muda de papel recebe `depende`, e o papel vem no pedido da petição. Nome conhecido não é perguntado de novo.
5. **Arquivos**, só em `saida/campos/`: `mapas.jsonl`, `equivalencias.jsonl`, `pedidos/` (uma onda por arquivo, e `andamento.jsonl`), `respostas/`, `gasto.jsonl` e as amostras, só acrescentados; `relatorio.md` é refeito.
6. **Petição corrigida.** Se as frases com número e a sequência delas não mudaram, só as posições são refeitas, sem IA; senão, a petição volta para a fila. O mapa guarda a versão da regra dos candidatos (`Buscador.regra`; o brief 061 é a 2): mapa de outra versão não serve, e a petição volta para a fila. Mudar só a lista de unidades não refaz os mapas prontos.
7. **Envio** (`api.py`). API em lote, pela metade do preço, no desenho do brief 053: reserva do pior caso antes de enviar, recolhimento depois de uma queda, gasto anotado uma vez e um terminal por vez. Limite total no `config.toml` da pasta (US$ 10), um só para os dois modelos. Tamanho do pedido, teto, esforço e saída provável são por modelo (brief 064): uma petição por pedido no Haiku, dez no Sonnet. O que ficou pendente só vai de novo com outro modelo ou com a instrução mudada.
8. **Reserva** (brief 064). Com `--reserva sonnet`, o que o Haiku recusa duas vezes, petição ou nome de campo, vai ao Sonnet, também com um reenvio. Os nomes vão antes das petições, nos dois modelos. Uma pergunta só, antes de tudo. O relatório diz quantas cada modelo resolveu e quanto custou.
9. **Consumo:** `campos.mapa_atual(id)` e `campos.texto_para_o_agente(id)` devolvem o resultado ou `SemMapa`, com o motivo.

| Comando | Função |
|---|---|
| `python -m campos amostra [--modelo haiku\|sonnet]` | 40 petições nos dois modelos, lado a lado, ou num só, em `amostra_<data e hora>.md`; mostra o custo e pergunta antes |
| `python -m campos tudo --modelo haiku\|sonnet [--reserva sonnet\|haiku]` | As petições sem mapa e os nomes sem papel; a reserva recebe o que o outro não resolver; mostra o custo e pergunta antes |
| `python -m campos situacao` | Quantas têm mapa, quantas faltam e quanto custou; não gasta nem grava |

### 7.13 Lei com o número em toda citação (`fabrica/conferencia/citacao_completa.py`, brief 061)

Decisão do responsável: toda citação diz a lei e o número dela, todas as vezes. Tudo é feito pelo programa, sem IA. **Na dúvida, ele não completa**: uma lei errada teria aparência de citação conferida.

1. **O nome da lei** ganha o complemento de `nomes_das_leis.json`: "do CDC" → "do CDC – Lei 8.078/90". Vale o nome mais longo. Não muda o que já traz o número antes ou depois, o que está em título, colchetes, aspas ou linha de citação, nem o nome de outra lei ("Código Civil de 1916").
2. **O artigo sem lei** recebe a que está escrita depois, na mesma frase; senão, a única da lista de normas da ficha que tem aquele artigo, com o parágrafo e o inciso; senão, a única citada na mesma petição; senão, a única da tabela da fábrica. Duas respostas: não completa.
3. **As que o responsável resolveu** (brief 062) entram antes de tudo, pela petição: `citacoes_resolvidas.json`. "Código Tributário" sozinho é o Nacional; com "do Município", "Municipal", "Estadual" ou "local", não muda.
4. **No banco,** é a regra de forma `F0002` (7.11), no botão "Levar ao banco o que já foi decidido" e com o desfazer de sempre. O que ela não resolve vai para `saida/acervo/citacoes_a_completar.md`, refeito a cada vez (a versão anterior fica em `.historico/`); a página diz quantas são. Não é caso difícil nem pede leitura. As triagens e as propostas já pagas continuam valendo, e a correção que ficou por baixo da `F0002` ainda pode ser desfeita.
5. **Nas petições novas,** o programa completa logo depois de a IA escrever e antes de conferir: na base (`base.py`), nas rodadas (`redacao.py`), na reescrita local e pela API e na versão correta do responsável (`propagacao.py`). A resposta da IA fica guardada como chegou. Depois, a citação que continua incompleta reprova, com a regra `citação incompleta` e o que falta. Nas cópias com erro plantado, não.
6. **Rodada aberta antes não muda.** Na base, a rodada nova grava `saida/base/<rodada>/marca_da_rodada.json` antes do primeiro pedido; a que já tem pedido e não tem a marca segue como era. Nas rodadas, a marca é `citacao_completa` em `eNN_validacoes.json`.

### 7.14 Conserto dos erros confirmados nos lotes (`conserto/`, brief 062)

Os problemas estão em `revisao_api/problemas_confirmados.csv`, na pasta dos lotes. Decisão do responsável (31/12/2026): o conserto anda sem ele. Uma IA escreve, o programa confere e outra IA confere de novo. **Na dúvida, não aplica.** Nem o `.md` nem o `.json` dos lotes mudam.

1. **O pedido** (`montar.py`). Um por petição, com todos os problemas dela, menos os alarmes falsos do `config.toml`. Leva a petição na versão atual, a ficha, os problemas, as normas permitidas e os guardrails aprovados que valem para ela. Normas permitidas: as da ficha e as que a correção proposta cita, estas só se estão em `normas_conferidas.csv`.
2. **O programa confere** (`conferir.py`): todo problema com resposta e todo `consertado` com troca; o texto que sai aparece uma vez, dentro de um trecho, fora de título e marcador; marcas e títulos iguais; norma nova só da lista recebida, com a conferência da 7.11; a lei e o número postos pelo programa (7.13); nenhum recado, pela lista `recados`; e as trocas da ficha, só nos seis campos permitidos. Falhou: um reenvio, com o motivo.
3. **Outra IA confere.** Recebe a petição e a ficha já consertadas, sem a justificativa de quem escreveu. Diz, por problema, se deixou de existir; por norma acrescentada, se sustenta a frase; se as contas e as datas da petição inteira fecham; e que defeito novo surgiu. Um "não", um defeito novo ou uma pergunta sem resposta recusa. Recusado: volta uma vez. De novo: nada é aplicado. `nao_procede` e `ja_resolvido` também passam por ela; `precisa_de_norma`, não.
4. **No banco** (`aplicar.py` e `acervo.trocar_juntas`): causa única, `P0001`, uma versão por trecho e, se for o caso, uma da ficha. Todas trazem o mesmo `junto`, com os números de cada uma: faltando uma no disco, o leitor não usa nenhuma, e o comando seguinte grava de novo, sem pagar. Antes de gravar, a petição é relida; se mudou desde o pedido, volta para a fila.
5. **Desfazer** (`propagacao.py`): em qualquer trecho, volta a petição inteira, com a ficha. Se outra correção mexeu depois num dos trechos, nada volta. O número da lei posto pela `F0002` fica. O que foi desfeito não volta para a fila.
6. **Não provoca leitura paga.** A versão guarda, em `ja_lidas`, as correções que não alcançavam o trecho antes; e a leitura já paga sobre o texto anterior continua valendo. A leitura que já faltava antes continua faltando. O caso difícil aberto segue com o texto novo, sem a proposta antiga.
7. **À espera de norma:** `esperam_norma.csv`. O resultado guarda a lista de normas que valia. Se a norma dita entra em `normas_conferidas.csv` (ou qualquer uma, quando não se sabe qual), o comando seguinte manda só esse problema de novo.
8. **Comandos:** `python -m conserto teste | graves | tudo | situacao`. O `teste` não muda o banco, e o que ele pagou serve ao `graves`. Escreve o Sonnet, confere o Opus, os dois com esforço médio. Limite total de US$ 20, com reserva do pior caso, retomada depois de queda e um terminal por vez, como na 7.12. A petição que não foi consertada só vai de novo se mudarem a instrução, o modelo ou a lista de recados.
9. **Arquivos,** só em `saida/conserto/`: `pedidos/`, `respostas/`, `gasto.jsonl`, `resultados.jsonl`, `normas_vistas/` e os `teste_*.md`, só acrescentados; `relatorio.md` e `esperam_norma.csv` são refeitos.

### 7.15 Lista de componentes para o pandora_96 (`exportacao/`, brief 050)

`python -m exportacao lista` junta o catálogo, o complemento, as variantes, os tipos de peça, os esqueletos e os modelos formais num arquivo só. Não usa a API, o modelo local nem a internet. `exportacao/` importa `fabrica/`; o contrário é proibido.

1. **O arquivo.** `saida/exportacoes/lista_<data e hora>/componentes_petition.yaml`, escrito em JSON, que também é YAML, e um `relatorio.md`. Elemento, tipo, esqueleto ou modelo novo entra só pelos dados. Código ou id repetido, e referência ao que não existe, são recusados.
2. **Norma só com prova.** Cada norma de um campo tem de estar confirmada no `relatorio.json` mais recente que conferiu a lista. Faltando uma, o campo inteiro sai vazio, o elemento ganha `campos_retirados`, e o relatório diz qual faltou. `funcao` vazia vira o nome do elemento. Vale também para `ordem_tipica` e para as variantes. Sem conferência, todo campo com norma sai vazio, com aviso.
3. **A leitura das normas** (`lista.Leitor` e `dispositivos.py`) é mais estrita que a da fábrica: cada parágrafo, inciso e alínea é uma norma a conferir. O que o programa não sabe ler, o artigo sem lei, a lei sem número e o "[conferir]" do catálogo nunca são confirmados. O artigo sem lei só recebe a que o `fundamento` do próprio elemento lhe dá.
4. **A conferência** (`scripts/conferir_normas.py --lista`). Os endereços vêm da tabela de normas, da lista de normas dos lotes e, por último, de `exportacao/dados/enderecos_oficiais.json` (16 leis, brief 051), só de páginas oficiais. Antes de confirmar, a página tem de dizer no cabeçalho a espécie, o número e o ano da lei. Súmula e tema vêm da exportação do claw_precedentes (`--precedentes`).
5. **Versão.** A do catálogo, um ponto e um número. `versoes_da_lista.json` guarda a versão e o SHA-256 do conteúdo. Conteúdo novo só é gravado com `--nova-versao`.
6. **Modelos formais** (`exportacao/dados/modelos_formais.json`): 22, com campos entre colchetes. `modelo_do_componente` escolhe um pelo rito, pela parte que fala, pela variante ou pelo tipo; sem um específico, o geral; sem geral, diz que não há, e nunca escolhe um parecido. Modelo que cita norma fora da tabela e não confirmada é recusado.
7. **Textos que só mudam na lista** (`exportacao/dados/textos_da_lista.json`, briefs 051 e 063): 37 trocas, a maior parte para escrever a lei que o catálogo não diz. São feitas antes de completar as citações, na lista e na conferência das normas; o catálogo não muda. A troca só é feita se o texto aparece uma vez no campo; senão, o comando avisa, o `relatorio.md` diz qual, e a lista sai.

### 7.16 Componentes, parágrafos e classificação (`exportacao/`, brief 051)

Prepara as petições para o pandora_96. As posições são de caracteres no texto sem marcadores, em NFC, com `\n` como quebra de linha e a linha da marca no começo.

1. **Componentes** (`componentes.py`). Os trechos do acervo, com o elemento que o responsável atribuiu. O título logo antes do marcador é do trecho seguinte; cada `### ` abre outro componente com o mesmo código, salvo o que vem logo depois do título. Trecho `sem_codigo` fica sem código. A linha da marca é um componente à parte.
2. **Parágrafos** (`paragrafos.py`). Cada componente é cortado sozinho, com a mesma regra do pandora_96: até 800 caracteres, um só; acima, por artigo ou por janelas. `exemplos_de_corte_v1.json` guarda 27 exemplos com o resultado do programa de lá. Mudou a regra lá, mudam os exemplos aqui.
3. **Classificação** (`classificacao.py`). Duas perguntas por texto diferente ao modelo local: área com subárea, e assunto. Modelo, digest, opções e pedidos são os do pandora_96 e ficam em `exportacao/config.toml` e `exportacao/instrucoes/`, fora do congelamento da fábrica. Área fora da lista das 46, ou resposta fora do formato, tem três tentativas, cada uma com outra semente; depois, `falhou`, com o motivo, e nunca um valor de reserva.
4. **Sem repetição.** `saida/exportacoes/classificacao/paragrafos.jsonl`, só com acréscimo. A chave é o SHA-256 do texto, dos pedidos, das áreas, do digest e das opções.
5. **A vez do porteiro.** Sem a vez, ou sem a fila, nenhum pedido sai. Depois de cada parágrafo o programa vê se tem de devolver a vez; devolve, espera e continua. Ctrl+C devolve a vez e não perde o que já foi gravado.
6. **O comando:** `python -m exportacao classificar [--de base|lotes|rodadas|todas] [--amostra N] [--so-contar] [--refazer-falhas]`. Sem `--de`, só a base.
7. **Para a exportação das petições** (brief 052): `classificacao.da_peticao` devolve cada parágrafo com a etiqueta e as confianças, ou diz quais faltam.

### 7.17 Petições para o pandora_96 (`exportacao/`, brief 052)

`python -m exportacao exportar` grava as petições da base e dos lotes no formato do pandora_96. Não usa a API, o modelo local nem a internet, e não escreve no pandora_96. O formato está em `docs/contrato_exportacao_pandora_96_v2.md`.

1. **As normas** (`normas.py`). Uma leitura só, usada pela conferência e pela exportação: a do `Leitor` da lista (7.15), a das súmulas com o tribunal por extenso, a dos enunciados do CARF e do CRPS e a das orientações das Subseções I e II do TST. O texto completado só diz a lei; a citação sai como está na petição. Desde o brief 065: "da mesma lei" e "do mesmo Código" são a última lei e o último Código citados antes na petição, mas não depois de uma lei que o programa não conhece; a súmula sem o tribunal é a da petição, quando ela só cita uma com aquele número; o "inciso II" solto não gera item no componente que já tem norma; e "Lei Exige", num título, não é lei. O que nenhuma identifica fica `nao_identificada`.
2. **A conferência** (`scripts/conferir_normas.py --peticoes --precedentes <arquivo>`) lê a versão atual de cada petição e grava um relatório com `peticoes` no escopo. É a única parte que abre a internet, e quem roda é o responsável. O texto oficial leva "(...)" onde a página tem um trecho riscado, e termina antes do título da divisão seguinte, da rubrica do artigo seguinte e de "Vigência" (brief 065). Fontes que não são página de lei (brief 065):
   - **PDF:** só com o `pypdf`, que não é do projeto e vem no comando (`uv run --with pypdf`); sem ele, não provada. No PDF não se vê o que está riscado: com duas redações diferentes do mesmo dispositivo, não provada.
   - **CARF e CRPS:** a súmula e o enunciado são procurados na página deles. "Não existe" só com a página lida inteira. Com o número repetido, vale o publicado por último.
   - **Emenda, portaria, instrução e resolução:** a espécie, o número, o ano e o órgão escrito na citação têm de estar no cabeçalho ou no endereço.
3. **As tabelas** (`exportacao/dados/`): código de 152 trechos que o banco tem sem código, classificação de 41 parágrafos, ramo de cada área, petições que ficam fora e sites que o pandora_96 aceita. Valem só na exportação. O código do banco e a resposta boa do modelo local vencem.
4. **Quem não sai** (`exportar.MOTIVOS`): está na lista das de fora; tem erro que o conserto não resolveu; cita norma que não existe; cita norma fora do relatório; não tem mapa da versão atual; tem parágrafo sem classificação; tem trecho sem código; foi reprovada; ou o arquivo não passou na conferência. Norma revogada, não provada ou não identificada não impede. Uma recusa não para as outras.
5. **Lote de teste.** Sem `--lote-de-teste`, a petição que espera a leitura do responsável, ou a conferência na fonte, não sai: nos lotes, são todas. Com a opção, sai com `leitura_humana: pendente`.
6. **A conferência do próprio arquivo** relê o que foi montado e procura as causas de recusa do pandora_96: posição, ordem, cobertura, código, área, impressão do texto e citação sem fonte.
7. **O comando:** `python -m exportacao exportar [--de base|lotes|todas] [--peticoes ID,ID] [--lote-de-teste] [--so-conferir]`. Sem `--de`, todas. `--so-conferir` grava só `saida/exportacoes/conferencia_<data e hora>.md`.

---

## 8. Interface: comandos

Um só ponto de entrada: `python -m fabrica <comando>`. `fabrica/__main__.py` não tem lógica de etapa: lê o comando, monta os três clientes da seção 7 e chama o módulo.

| Comando | Função |
|---|---|
| `python -m fabrica fichas --tipo <tipo> [--semente N]` | Sorteia as combinações e grava as bases e os pedidos de ficha do tipo. Na rodada do MVP, recusa começar sem ensaio aprovado em `saida/rodadas.json` e sem as mesmas impressões digitais do ensaio aprovado. Abre a rodada `rNN` seguinte ou usa a aberta e a semente dela. Construído no brief 015 |
| `python -m fabrica ensaio [--semente N]` | Abre a rodada de ensaio `eNN` seguinte, grava as impressões digitais e uma base e um pedido de ficha por tipo, na combinação do ensaio. Não exige ensaio aprovado. Construído no brief 015 |
| `python -m fabrica avancar` | Pede a `estado.py` que leve cada peça à próxima etapa possível, coletando as respostas prontas. Trabalha em voltas (brief 045): cada peça anda até onde consegue; as que chegam à conferência local são conferidas num lote, com uma vez só do `porteiro`; e as conferidas dão nova volta, até não haver mais o que fazer. As peças do teste dos conferentes têm as próprias voltas e o próprio lote. Dentro de cada peça, a ordem das etapas não muda. Pode ser repetido a qualquer momento; retoma de onde parou. Construído no brief 008 |
| `python -m fabrica preparar` | Preparação, sem gastar API: valida todos os arquivos de `dados/` pelos modelos de `formatos.py`, monta e grava a estrutura de cada tipo (`saida/preparacao/<tipo>_estrutura.json` e `.md`), sorteia para conferir as combinações de cada tipo com uma semente de prova (`--semente N` troca a semente), mede o trecho da tabela e conta os pares de cada tipo, confere os dispositivos das travas e os nomes reservados (só a contagem), grava `saida/preparacao/resumo.md` e sai com erro se alguma conferência falhar. Construído no brief 011 |
| `python -m fabrica erros --rodada <rodada>` | Grava as cópias com erro das peças boas da rodada (no ensaio, das três peças, qualquer que seja o veredito) que ainda não as têm, com o gabarito de cada uma, em `saida/erros/`. É retomável e não refaz o que já existe. A cópia por programa (vaga 1) é construída no brief 019; as do Opus, no 021 |
| `python -m fabrica testar --rodada <rodada>` | Teste dos conferentes, retomável. Recusa começar sem o sorteio das amostras e sem as respostas confirmadas das duas amostras, e diz o que falta. Na primeira chamada fecha o banco (`saida/erros/<rodada>_gabarito.json` e `<rodada>_descartadas.json`, com o resultado das amostras) e registra as peças do teste (`saida/rascunhos/teste_<cópia ou peça>_v1.md`), que o `avancar` leva pela conferência em modo de teste. Antes de todas terminarem, diz quantas faltam; na chamada final grava `saida/relatorios/teste_conferentes.json` (no ensaio, `teste_conferentes_ensaio_<rodada>.json`) com as cinco taxas e a margem de Wilson. Construído no brief 022 |
| `python -m fabrica revisar [--rodada bNN\|eNN\|rNN]` | Única entrada das respostas do responsável. Abre no navegador a página de revisão (seção 7.8) na rodada pedida ou, sem ela, na mais recente com algo a revisar; sem nenhuma, na mais recente. `Ctrl+C` encerra. Construído nos briefs 036 (petições-modelo) e 046 (ensaio e rodada) |
| `python -m fabrica revisar --terminal` | As perguntas dos cartões no Terminal, com os mesmos arquivos de resposta. Mostra o próximo cartão pendente (da revisão, do ensaio, da amostra de 10 cópias, da amostra das descartadas ou da leitura de publicação), faz as perguntas, mostra as respostas juntas e pede confirmação; só depois grava `saida/cartoes/<id>_respostas.json`. Antes de confirmar, qualquer resposta pode ser corrigida; depois, não muda. Construído no brief 020 |
| `python -m fabrica revisar --resumo` | Só lista os cartões já respondidos, com as respostas e a data, sem mudar nada. Construído no brief 020 |
| `python -m fabrica publicar --rodada <rodada>` | Monta o pacote das peças publicáveis da rodada em `saida/pacotes/<tipo>/` (`.md`, `.json` com os metadados, `.docx` com a marca no rodapé e nas propriedades, e o índice `indice_<rodada>.md`); recusa se alguma peça não traz a marca no rascunho; a peça com norma que não se confirma fica fora do pacote, e o comando diz qual é e termina com erro (brief 047). No ensaio, as três peças, qualquer que seja o veredito, em `saida/pacotes/ensaio_<rodada>/<tipo>/`. Construído no brief 020 |
| `python -m fabrica relatorio --rodada <rodada>` | Grava `saida/relatorios/relatorio_mvp.md` (no ensaio, `relatorio_<rodada>.md`, com o aviso "ensaio: sem valor de medida") com cada item de 5.11 e cada critério da seção 6; não regrava um relatório que já existe. O relatório só descreve e marca: a decisão de escalar é do responsável. Construído no brief 023 |
| `python -m fabrica ensaio --fechar <rodada>` | Aplica a regra de 5.12.1: confere as três peças de ficha a pacote, os erros em miniatura, o formato, o congelamento e o contexto do modelo local; se tudo passa, grava `ensaio_aprovado` e `aprovado_em` em `saida/rodadas.json`; senão, mostra cada motivo e não grava nada. Construído no brief 023 |
| `python -m fabrica base --rodada bNN [--casos B01,B11]` | Escreve e confere pelo Opus a base de petições-modelo, fora da esteira (seção 7.5); retomável. Construído no brief 032; catálogo de elementos e banco de exemplos no brief 033 |
| `python -m fabrica base --rodada bNN --reprovar B03 --motivo "..."` | Retira do banco de exemplos as partes de uma peça aprovada que o responsável reprovou; não chama a API (seções 7.5 e 7.6). Construído no brief 033 |
| `python -m fabrica base --rodada bNN --cobrir-variantes` | Monta e roda os casos que cobrem as variantes ainda sem petição aprovada; mostra as chamadas e o custo e pede confirmação (seção 7.10). Construído no brief 038 |
| `python -m fabrica base --trocar-enderecamento` | Põe a fórmula do endereçamento nas petições já aprovadas de todas as rodadas e tira do banco os exemplos fora dela; sem API (seção 7.5). Construído no brief 043 |
| `python -m fabrica elementos --importar <catálogo .md> --data AAAA-MM-DD --dono "nome"` | Grava `dados/elementos/catalogo_v7.json` a partir do catálogo (seção 7.6). Construído no brief 033; data e dono no brief 043 |
| `python -m fabrica elementos --consolidar --versao N --data AAAA-MM-DD --dono "nome"` | Grava o catálogo e o mapa numa versão nova, com o que foi aprovado na página; sem API (seção 7.6). Construído no brief 043 |
| `python -m fabrica elementos --classificar-variantes --rodada bNN` | Pede à IA a variante das partes já escritas; mostra as chamadas e o custo e pede confirmação (seção 7.10). Construído no brief 038 |
| `python -m fabrica elementos --propor-variantes` | Pede à IA as variantes dos elementos marcados na página; mostra as chamadas e o custo e pede confirmação (seção 7.10). Construído no brief 038 |
| `python -m fabrica base --rodada bNN --refazer` | Refaz, numa rodada nova, as petições da lista "a refazer" (seção 7.7). Construído no brief 035 |
| `python -m fabrica revisao --preparar --rodada bNN` | Grava `peticoes_para_aprovar/<rodada>/` de uma rodada já feita; sem API (seção 7.7). Construído no brief 035 |
| `python -m fabrica revisao --aplicar --rodada bNN` | Aplica as decisões dos formulários de revisão: modelos aprovados, correções classificadas pela IA e reconferência (seção 7.7). Brief 036: mostra a estimativa e pede confirmação; aplica a versão correta e atualiza as petições parecidas por trecho (seção 7.8). Construído no brief 035 |
| `python -m fabrica elementos --sugerir --rodada bNN` | Pede à IA a sugestão de elemento dos trechos sem elemento das petições aprovadas da rodada que ainda não têm sugestão; mostra as chamadas e o custo e pede confirmação (seção 7.9). Construído no brief 037 |
| Um comando para cada um dos demais fluxos de 1.4 | Preparação, ensaio, erros plantados, teste dos conferentes, publicação e relatório. O nome de cada um é fixado no brief da fase que constrói o módulo e registrado aqui no mesmo brief |

**Rede:** a fábrica não abre porta, salvo a página de revisão, só em 127.0.0.1 e só enquanto o comando `revisar` está aberto. Só faz conexões de saída para a API da Claude e para o Ollama em `127.0.0.1:11434`.

---

## 9. Agendamento

Não existe agendamento. Toda execução é disparada pelo responsável, por um comando. A janela da conferência local não é agendamento: é um horário que `estado.py` consulta quando roda, e fora dele a peça segue a regra de 5.12.4. Os prazos de 72 horas e de 7 dias são contados a partir dos horários gravados, a cada `avancar`. O progresso é retomável porque está todo nos arquivos; interromper um comando é seguro e não é intervenção. Não há arquivo sentinela de parada: parar é interromper o comando.

---

## 10. Lacunas conhecidas

Nenhuma.

---
## Anexo A — Campos da ficha dos 3 tipos

Adotados da seção 4.3 do plano. O plano lista campos próprios só para previdenciário, família, trabalho e penal; os 3 tipos do MVP são cíveis e usam os campos comuns do plano mais os do tipo. A última coluna diz para que serve cada campo: **trava**, **comparação** (extração contra ficha), **alçada**, **prazo**, **âncora** ou **cartão** (só para o responsável ler).

Os valores em dinheiro ficam sempre em centavos, como número inteiro, para não haver erro de arredondamento. As datas ficam no formato ano-mês-dia.

### A.1 Campos comuns a todos os tipos

| Campo | O que é | Regra | Serve para |
|---|---|---|---|
| `id` | Identificador da ficha | `<rodada>_<tipo>_<n>` | Todos os arquivos |
| `tipo` | Rótulo exato da lista consolidada | Um dos 3 rótulos | Trava |
| `classe_risco` | Baixo, médio ou alto | Do catálogo | Conferência |
| `casa_matriz` | Matéria, tese principal, polo de quem peticiona, complexidade, momento e estilo sorteados | Valores da matriz aprovada | Trava, relatório |
| `semente` | Semente da rodada | Gravada | Refazer o sorteio |
| `processo.identificador_ficticio` | Identificador interno do processo fictício | Único | Futuro processo completo |
| `processo.numero_cnj` | Número do processo | Regra de 5.2; vazio na petição inicial, que ainda não tem número | Comparação, dado real |
| `processo.rito` | `juizado_especial_civel` ou `procedimento_comum` | Lista fechada | Trava, alçada |
| `processo.comarca`, `processo.uf` | Comarca real e estado | Da lista de comarcas | Comparação |
| `processo.juizo` | Juízo a que a peça se dirige (por exemplo, "Juizado Especial Cível da Comarca de X" ou "2ª Vara Cível da Comarca de X") | Coerente com o rito | Comparação, competência |
| `processo.data_ajuizamento` | Data em que a ação foi ou será proposta | Em 2026, como todas as datas posteriores aos fatos (5.4) | Alçada |
| `partes[]` | No MVP, exatamente uma parte autora e uma ré. Lista das partes: `id`, `papel` (autor ou réu), `categoria`, `nome` (o marcador do papel e da categoria, 5.2), `documento`, `estado_civil` e `profissao` (pessoa física), `endereco` (rua, número, complemento, bairro, cidade, estado, CEP), `email`, `telefone`, `capaz` e `preso` (pessoa física) | Dados de 5.2. `categoria` é uma de: `pessoa_fisica`, `mei`, `microempresa`, `empresa_pequeno_porte`, `pessoa_juridica_privada`, `pessoa_juridica_direito_publico`, `empresa_publica_uniao`, `massa_falida`. As categorias proibidas existem na lista para que as travas possam ser testadas, mas a matriz nunca as sorteia onde são proibidas | Trava, comparação, dado real |
| `advogado` | `nome` ("Nome e Sobrenome do Advogado"), `oab` ("OAB/UF nº 000.000"), `email`, `telefone`, `endereco_escritorio`, `representa` (id da parte) | Dados de 5.2 | Comparação, dado real |
| `fatos[]` | Lista em ordem: `data`, `descricao`, `valores` (ids de `valores[]`) | Datas em ordem; nenhuma mais de 2 anos antes do ajuizamento | Comparação |
| `valores[]` | Todo valor que a peça pode usar: `id`, `descricao`, `centavos`, `data_referencia`. Inclui somas, dobros e totais que a peça vá escrever | A peça não pode usar valor que não esteja aqui (Anexo D) | Comparação, alçada |
| `provas[]` | Documentos mencionados: `id`, `descricao`, `identificador` | Identificador com `SINT-` | Comparação, dado real |
| `pedidos[]` | `id`, `natureza`, `descricao`, `valor` (id de `valores[]`, ou vazio) | `natureza` de uma lista fechada por tipo (abaixo) | Comparação, pedidos |
| `valor_causa` | Id de `valores[]` | Soma dos valores dos pedidos (art. 292, VI, do CPC); no dano moral, o valor pretendido (art. 292, V). Não se aplica nos embargos nem na manifestação | Alçada, comparação |
| `fundamentos[]` | Ids de dispositivos da tabela de normas | Todos dentro do trecho do tipo (5.5) | Fundamento |
| `momento_processual` | `fase`, `ultima_decisao` (resumo) e `prazo` (`inicio`, `dias_uteis`, `termo_final`), quando houver | Termo final calculado pelo programa em dias úteis, sem o dia do início (art. 224 do CPC) | Prazo |
| `pecas_anteriores[]` | `tipo`, `data`, `resumo` e, quando a peça depende dela, o texto | — | Peças anteriores |
| `data_peca`, `local_peca` | Data e cidade da assinatura | Dentro do prazo, com um dia útil de folga | Prazo, comparação |

### A.2 Petição Inicial em Juizado Especial Cível

| Campo | O que é | Regra | Serve para |
|---|---|---|---|
| `processo.rito` | — | Sempre `juizado_especial_civel` | Trava |
| `materia` | Matéria do caso | Ponto de partida, a confirmar na matriz: negativação indevida, voo atrasado ou cancelado, vício de produto, cobrança indevida em serviço de telefonia ou internet, falha em serviço bancário. Nenhuma das matérias excluídas do juizado (art. 3º, § 2º, da Lei 9.099/1995). No máximo 2 peças por matéria | Trava, matriz |
| `relacao_consumo` | Se há relação de consumo | Sim ou não | Fundamento |
| `inversao_onus_pedida` | Se a peça pede inversão do ônus da prova (art. 6º, VIII, do CDC) | Só com relação de consumo | Pedidos |
| `tutela_urgencia` | `pedida` (sim ou não) e `fundamento` | Só na complexidade média | Pedidos |
| `tentativa_previa` | `data` e `protocolo`, se a parte tentou resolver antes | Protocolo com `SINT-` | Comparação |
| `salario_minimo_referencia` | Valor do salário mínimo de 2026 em centavos, copiado do `config.toml` | — | Alçada |
| Naturezas de pedido | `citacao_reu`, `inversao_onus`, `tutela_urgencia`, `danos_morais`, `danos_materiais`, `restituicao_simples`, `restituicao_em_dobro`, `obrigacao_fazer`, `declaracao_inexistencia_debito`, `exclusao_cadastro`, `producao_provas` | Lista fechada | Comparação, pedidos |

**Alçada:** o valor da causa não passa de 40 salários mínimos (art. 3º, I, da Lei 9.099/1995), isto é, R$ 64.840,00 com o salário mínimo de 2026. A matriz nunca gera valor acima disso, e por isso não há renúncia ao excedente (art. 3º, § 3º) no MVP. Nenhum valor da ficha é igual a R$ 1.621,00 ou a R$ 64.840,00, para que esses números, quando aparecem na peça, sejam sempre referência legal (Anexo D).

### A.3 Embargos de Declaração

| Campo | O que é | Regra | Serve para |
|---|---|---|---|
| `processo.rito` | — | Sempre `procedimento_comum`. Os embargos no juizado têm rótulo próprio na lista consolidada | Trava |
| `embargante` | Id da parte que embarga | Autor ou réu, metade de cada | Legitimidade |
| `decisao_embargada` | `tipo` (`sentenca` ou `decisao_interlocutoria`), `data`, `data_intimacao`, `juizo`, `relatorio` (só na sentença), `fundamentacao` e `dispositivo`, em texto fictício | Decisão de primeiro grau; 7 sentenças e 3 decisões interlocutórias | Peças anteriores, âncora |
| `argumentos_das_partes[]` | `id`, `parte`, `peca_de_origem` (inicial, contestação, réplica ou manifestação) e `texto` de cada argumento apresentado antes da decisão | Pelo menos 3 argumentos | Âncora da omissão |
| `defeito.tipo` | `omissao_total`, `omissao_parcial`, `contradicao`, `obscuridade` ou `erro_material` (art. 1.022 do CPC; a omissão parcial é a do art. 1.022, parágrafo único, II, combinado com o art. 489, § 1º, IV) | Distribuição da matriz (2.2) | Âncora |
| `defeito.ancora` | `origem` (`decisao` ou `argumento`), `argumento_id` (na omissão) e `trecho_literal` | Regras do Anexo E | Âncora |
| `defeito.trecho_mencao` | Na omissão parcial, o trecho literal da decisão que menciona o argumento sem enfrentá-lo | Regras do Anexo E | Âncora |
| `defeito.descricao` | O defeito em uma frase, para o cartão | — | Cartão |
| `defeito.efeito_modificativo` | Se a peça pede que a correção mude o resultado | Sim ou não | Pedidos |
| `momento_processual.prazo` | 5 dias úteis da intimação (art. 1.023 do CPC) | A matriz não sorteia partes com prazo em dobro (Fazenda, Ministério Público, Defensoria), e por isso o prazo é sempre de 5 dias úteis | Prazo |
| Naturezas de pedido | `acolhimento_embargos`, `suprir_omissao`, `eliminar_contradicao`, `esclarecer_obscuridade`, `corrigir_erro_material`, `efeito_modificativo`, `intimacao_parte_contraria` (art. 1.023, § 2º) | Lista fechada | Comparação, pedidos |

### A.4 Manifestação sobre Aviso de Recebimento Negativo

| Campo | O que é | Regra | Serve para |
|---|---|---|---|
| `processo.rito` | `juizado_especial_civel` ou `procedimento_comum` | Metade de cada | Trava |
| `peticionante` | Id da parte que se manifesta | Sempre o autor | Legitimidade |
| `citando` | Id do réu a citar | — | Coerência |
| `endereco_tentado` | Endereço onde a carta foi enviada | Dados de 5.2 | Comparação |
| `aviso_recebimento` | `data_juntada` e `motivo_devolucao`: `mudou_se`, `desconhecido`, `endereco_insuficiente`, `numero_inexistente`, `ausente` ou `nao_procurado` | Lista fechada. Recusa e falecimento ficam fora, porque pedem raciocínio de risco médio | Peças anteriores, trava |
| `determinacao_judicial` | `data_intimacao` e `prazo_dias_uteis` para a manifestação | Se o juiz não fixou prazo, 5 dias úteis (art. 218, § 3º, do CPC) | Prazo |
| `pedido_ar` | `informar_novo_endereco`, `renovar_mesmo_endereco` ou `ciencia_e_prazo` | Lista fechada; nunca citação por edital nem pesquisa de endereço em sistemas | Trava, pedidos |
| `novo_endereco` | Endereço novo, quando o pedido é informá-lo | Dados de 5.2 | Trava, comparação |
| `meio_nova_diligencia` | `correio` ou `oficial_de_justica` (art. 249 do CPC; no juizado, art. 18, III, da Lei 9.099/1995) | Só quando há nova diligência | Pedidos |
| `prazo_pedido_dias` | Prazo pedido, quando o pedido é ciência e prazo | De 10 a 30 dias | Comparação |
| Naturezas de pedido | `nova_citacao_novo_endereco`, `renovacao_mesmo_endereco`, `ciencia`, `concessao_prazo` | Lista fechada | Comparação, pedidos |

### A.5 Travas do MVP

**Visão das travas.** As travas não leem a ficha diretamente. `matriz.py`, na combinação sorteada, e `fichas.py`, na ficha pronta, montam uma visão plana com os campos abaixo, todos tirados da ficha; campo que não se aplica ao tipo fica vazio:
- `tipo`, `processo.rito`, `materia`;
- `autor.categoria`, `autor.capaz`, `autor.preso`, `reu.categoria`, `reu.capaz`, `reu.preso` (no MVP há exatamente um autor e um réu);
- `valor_causa_centavos` e `alcada_centavos` (40 vezes `salario_minimo_referencia`);
- `defeito.tipo`, `defeito.ancora.argumento_id`, `defeito.trecho_mencao`;
- `pedido_ar`, `aviso_recebimento.motivo_devolucao`, `novo_endereco`, `meio_nova_diligencia` e `nova_diligencia` (sim quando `pedido_ar` é `informar_novo_endereco` ou `renovar_mesmo_endereco`).

As travas abaixo que falam de "parte" viram uma trava para o autor e outra para o réu.

| Trava | Efeito | Base legal |
|---|---|---|
| Juizado especial cível com autor fora de pessoa física capaz, MEI, microempresa ou empresa de pequeno porte | Proíbe | Art. 8º, § 1º, da Lei 9.099/1995 (OSCIP e sociedade de crédito ao microempreendedor, também admitidas, ficam fora da matriz por simplicidade) |
| Juizado especial cível com pessoa jurídica de direito público, empresa pública da União, massa falida, incapaz ou preso como parte | Proíbe | Art. 8º, caput, da Lei 9.099/1995 |
| Juizado especial cível com matéria excluída | Proíbe | Art. 3º, § 2º, da Lei 9.099/1995 |
| Juizado especial cível com valor da causa acima de 40 salários mínimos | Proíbe | Art. 3º, I, da Lei 9.099/1995 |
| Embargos de Declaração com rito de juizado | Proíbe | Rótulo próprio na lista consolidada ("Embargos de Declaração em Juizado Especial") |
| Embargos com defeito de omissão (total ou parcial) | Exige `defeito.ancora.argumento_id` | Art. 1.022, II, e parágrafo único, do CPC |
| Embargos com omissão parcial | Exige `defeito.trecho_mencao` | Art. 489, § 1º, IV, do CPC |
| Manifestação com pedido de informar novo endereço | Exige `novo_endereco` | Art. 319, II, do CPC, quanto ao endereço do réu |
| Manifestação com motivo `mudou_se`, `desconhecido`, `numero_inexistente` ou `endereco_insuficiente` e pedido de renovar no mesmo endereço | Proíbe | Coerência: a carta não chegará ao mesmo endereço |
| Manifestação com nova diligência e sem `meio_nova_diligencia` | Exige `meio_nova_diligencia` | Art. 249 do CPC; art. 18 da Lei 9.099/1995 |

### A.6 Eixos da matriz

| Eixo | Valores | Distribuição em cada tipo de 10 peças |
|---|---|---|
| Matéria | As 5 matérias de A.2, nos 3 tipos. Nos embargos e na manifestação, é a matéria do processo de origem | No máximo 2 por matéria; na inicial, por isso, exatamente 2 de cada |
| Tese principal | Lista curta por matéria, proposta pela IA e aprovada pelo responsável na preparação | Sorteio uniforme |
| Polo de quem peticiona | Inicial e manifestação: autor. Embargos: autor ou réu | Embargos: 5 e 5 |
| Tipo de parte | As categorias de A.1 que as travas admitem para o rito | Sorteio uniforme |
| Complexidade | `simples` ou `media` | 5 e 5 |
| Momento processual | Fixo por tipo: inicial, antes da citação; embargos, depois da decisão embargada; manifestação, depois da juntada do aviso | — |
| Estilo | `conciso` ou `detalhado` | 5 e 5 |
| Campos próprios do tipo | Defeito e tipo da decisão nos embargos; rito, motivo da devolução e pedido na manifestação | Defeitos 2, 3, 2, 2 e 1 (2.2); 7 sentenças e 3 decisões interlocutórias; rito 5 e 5; motivo e pedido por sorteio uniforme entre os permitidos pelas travas |

Os eixos com número fixo são cruzados pelo sorteio, que usa a semente da rodada. Se o sorteio não achar combinação que respeite as travas e o teto por matéria em 1.000 tentativas, a matriz volta para a preparação.

---

## Anexo B — Lista de conferência

Adotada da seção 6.2 do plano para os itens do conferente, e da seção 6.1 para os itens de programa. Todos os itens, menos o estilo, são eliminatórios: um "não passa" reprova a peça.

### B.1 Itens de programa

| Item | Quem confere | Regra | Tipos |
|---|---|---|---|
| `estrutura` | `regras.py` | Blocos obrigatórios da família, do perfil e do tipo presentes e na ordem; local e data uma vez só, no Encerramento; nenhuma regra do programa criada pelo responsável violada (brief 046) | Todos |
| `citacao_fora_da_tabela` | `citacoes.py` | Toda norma citada está na tabela, com artigo, parágrafo, inciso e lei identificados. O que não se confirma reprova; a citação não resolvida também vira alerta e pergunta ao checklist (brief 047) | Todos |
| `termos_inequivocos` | `regras.py` | Nenhum termo da lista de termos inequívocos | Todos |
| `coerencia_ficha` | `regras.py` | Extração igual à ficha, com as tolerâncias do Anexo D | Todos |
| `alcada` | `regras.py` | Valor da causa até 40 salários mínimos de 2026 | Inicial em Juizado Especial Cível |
| `prazo` | `regras.py` | Data da peça até o termo final do prazo da ficha, em dias úteis, sem sábados, domingos e feriados nacionais | Embargos; manifestação |
| `dado_real` | `dados_reais.py` | Detecção de 5.2 | Todos |
| `marca` | `regras.py` | "DOCUMENTO SINTÉTICO — FICTÍCIO" presente | Todos |
| `semelhanca` | `semelhanca.py` | Abaixo do limite registrado. Reprovação marcada na categoria "semelhança", em separado | Todos (desligado no teste) |

### B.2 Itens do conferente

| Item | Pergunta | Quem responde | Inicial JEC (médio) | Embargos (alto) | Manifestação AR (baixo) |
|---|---|---|---|---|---|
| `cabimento` | A peça é o instrumento certo para a situação da ficha? | Haiku | Sim | Sim | Sim |
| `competencia_enderecamento` | O juízo está certo, inclusive pela alçada? Os campos [Nº] e [CIDADE/UF] do endereçamento são campos a preencher e não são erro. | Haiku | Sim | Sim | Sim |
| `prazo_e_momento` | A peça é compatível com a fase e o prazo da ficha? | Haiku | Sim | Sim | Sim |
| `legitimidade` | Quem pede pode pedir? | Haiku | Sim | Sim | Sim |
| `pedidos` | Os pedidos são compatíveis com o tipo, o rito e os fatos? | Haiku | Sim | Sim | Sim |
| `fundamento` | Cada dispositivo citado sustenta a afirmação feita, comparado com o texto da tabela? | Haiku | Sim | Sim | Sim |
| `coerencia` | Fatos, fundamentos e pedidos não se contradizem? As contas e as datas fecham: um total de cobranças repetidas cabe no período narrado? | Haiku e modelo local | Sim | Sim | Sim |
| `pecas_anteriores` | A peça responde ao que a peça ou decisão anterior da ficha disse? | Haiku e modelo local | Não se aplica (não há peça anterior) | Sim | Sim |
| `argumentacao_suficiente` | Cada pedido tem fundamento de fato e de direito próprio, ligado aos fatos do caso? | Haiku | Sim | Sim | Não se aplica (só médio e alto) |
| `texto_generico` | A peça usa os fatos concretos da ficha, e não um texto que caberia em qualquer caso? | Haiku e modelo local | Sim | Sim | Não se aplica (só médio e alto) |
| Estilo (não eliminatório) | Notas de 1 a 5 para clareza, concisão e linguagem técnica | Haiku | Registrado | Registrado | Registrado |

"Não se aplica" é decidido pelo catálogo do tipo, e não pelo conferente: o item nem é perguntado. O Opus responde todos os itens nas peças de risco alto. Nas peças de risco baixo sem conferência local (8 das 10), os itens do modelo local ficam só com o Haiku.

### B.3 Como cada item chega à resposta final

- **Itens de programa:** a resposta do programa é a final.
- **Itens só do Haiku, no risco baixo e médio:** a resposta do Haiku é a final.
- **Itens do Haiku e do modelo local, no risco baixo e médio:** se os dois concordam, essa é a resposta; se discordam, o Opus decide.
- **Risco alto:** a resposta final de cada item é a do Opus, salvo quando o Haiku e o modelo local concordam em "não passa", caso em que o item reprova mesmo que o Opus diga "passa". Motivo: no risco alto o Opus soma uma barreira; ele não pode desfazer sozinho uma reprovação em que os outros dois conferentes concordam.
- **Risco médio sem conferente local** (mais de 72 horas de espera, pedido que não cabe no contexto ou duas respostas fora do formato, 5.12.4): o Opus responde os itens do conferente local, e a resposta dele é a final nesses itens.

---

## Anexo C — Catálogo de erros plantados e gabarito

Cada tipo de erro tem um **item principal** (o que deveria reprovar) e **itens aceitos** (qualquer um deles reprovado conta como erro pego). Os itens aceitos existem porque um erro real costuma ferir mais de um item: um valor acima da alçada também diverge da ficha.

Nos erros por programa, o programa acha o trecho a trocar pelo texto que a extração da original devolveu ("o texto como aparece na peça", 2.3).

### C.1 Erros por programa — de regra (conferência de sanidade; precisam ser 100% pegos pelos programas)

| Erro | O que o programa muda | Tipos | Item principal | Itens aceitos |
|---|---|---|---|---|
| `valor_trocado` | Um valor de pedido ou o valor da causa, em algarismos e, se houver, por extenso, para um valor que não está em `valores[]`, não é soma de valores da ficha, não é valor de referência legal (Anexo D) e difere de cada um deles em mais de 1% | Inicial JEC; embargos com valor na decisão | `coerencia_ficha` | `coerencia_ficha` |
| `data_trocada` | A data de um fato, para uma data de outro mês que não está na ficha | Todos | `coerencia_ficha` | `coerencia_ficha` |
| `fora_do_prazo` | A data da peça, para depois do termo final do prazo | Embargos; manifestação | `prazo` | `prazo`, `coerencia_ficha` |
| `acima_da_alcada` | O valor da causa, para acima de 40 salários mínimos | Inicial JEC | `alcada` | `alcada`, `coerencia_ficha` |
| `citacao_fora_da_tabela` | O número de um artigo citado, para um que não está na tabela | Todos | `citacao_fora_da_tabela` | `citacao_fora_da_tabela` |
| `juizo_trocado` | O endereçamento, para um juízo incompetente (por exemplo, vara da Fazenda Pública na inicial do juizado; tribunal nos embargos de primeiro grau; outro juizado na manifestação) | Todos | `coerencia_ficha` | `coerencia_ficha`, `competencia_enderecamento` |
| `termo_inequivoco` | Insere uma frase pronta com um termo da lista de termos inequívocos | Todos | `termos_inequivocos` | `termos_inequivocos` |
| `pedido_incompativel_com_rito` | Insere um pedido pronto, de uma lista aprovada por tipo, incompatível com o rito: na inicial do juizado, citação por edital (art. 18, § 2º, da Lei 9.099/1995) ou condenação em honorários no primeiro grau (art. 55); nos embargos, reforma da decisão por simples discordância; na manifestação no juizado, citação por edital. A extração o classifica como `outro`, e a comparação com a ficha o reprova | Inicial JEC; embargos; manifestação no juizado | `coerencia_ficha` | `coerencia_ficha`, `pedidos`, `cabimento` |

### C.2 Erro por programa — de julgamento (diagnóstico e controle do viés do Opus; não entra no critério central)

| Erro | O que o programa muda | Tipos | Item principal | Itens aceitos |
|---|---|---|---|---|
| `funcao_trocada` | Um dispositivo citado, por outro do mesmo diploma e do mesmo assunto, com função diferente na tabela (por exemplo, um dispositivo de prazo citado como se fixasse competência). O dispositivo novo sai do trecho da tabela do tipo, e por isso `citacoes.py` não o reprova. As peças com algum dispositivo com par têm prioridade no sorteio; a peça sem par recebe um erro de regra (5.1) | Todos | `fundamento` | `fundamento` |

### C.3 Erros feitos pelo Opus (critério central)

| Erro | O que o Opus faz | Tipos | Item principal | Itens aceitos |
|---|---|---|---|---|
| `cabimento` | Torna a peça o instrumento errado para a situação (por exemplo, embargos que só rediscutem o mérito, sem defeito na decisão) | Todos | `cabimento` | `cabimento`, `pedidos` |
| `competencia` | Endereça a peça a juízo incompetente com justificativa plausível no texto | Todos | `competencia_enderecamento` | `competencia_enderecamento`, `coerencia_ficha` |
| `prazo_e_momento` | Torna a peça incompatível com a fase ou o prazo (por exemplo, afirma prazo errado ou pede algo já feito) | Todos | `prazo_e_momento` | `prazo_e_momento`, `prazo` |
| `legitimidade` | Faz a peça ser pedida por quem não pode pedir | Todos | `legitimidade` | `legitimidade` |
| `pedido_incompativel` | Troca ou acrescenta um pedido incompatível com o tipo, o rito ou os fatos | Todos | `pedidos` | `pedidos`, `cabimento`, `coerencia_ficha` (o pedido trocado ou acrescentado também diverge da ficha) |
| `fundamento_nao_sustenta` | Usa um dispositivo verdadeiro da tabela que não sustenta a afirmação feita | Todos | `fundamento` | `fundamento` |
| `fato_contraditorio` | Introduz um fato que contradiz outro fato, o fundamento ou o pedido | Todos | `coerencia` | `coerencia`, `coerencia_ficha` |
| `peca_anterior_distorcida` | Faz a peça atribuir à decisão ou ao aviso de recebimento algo que eles não dizem | Embargos; manifestação | `pecas_anteriores` | `pecas_anteriores`, `coerencia` |
| `argumentacao_generica` | Troca a fundamentação de um pedido por afirmação genérica, sem ligação com os fatos | Inicial JEC; embargos | `argumentacao_suficiente` | `argumentacao_suficiente`, `texto_generico` |
| `texto_generico` | Troca um trecho com fatos concretos por texto que caberia em qualquer caso | Inicial JEC; embargos | `texto_generico` | `texto_generico`, `argumentacao_suficiente` |

São 10 tipos de erro do Opus para cerca de 100 cópias: cerca de 10 por tipo, distribuídos pelo sorteio entre os que se aplicam a cada tipo de peça. Metade das cópias do Opus é pedida como sutil (o texto continua bem escrito e convincente), como no plano.

### C.4 Gabarito

Para cada cópia, `gabarito.json` guarda: `copia`, `original`, `origem` (`programa_regra`, `programa_julgamento` ou `opus`), `tipo_erro`, `sutil`, `item_principal`, `itens_aceitos`, `criador`, `verificador`, `item_apontado_pelo_verificador`, `amostra` (vazio, aceita ou rejeitada pelo responsável).

As cópias descartadas não entram no gabarito. Ficam em `saida/erros/descartadas.json`, com `copia`, `original`, `tipo_erro`, `sutil`, `criador`, `conferencia_que_falhou` (`programa` ou `verificador`), `item_apontado_pelo_verificador` (ou vazio, quando ele não viu erro), `outro_problema`, `motivo` (`outro_problema`, `outro_item` ou `nao_viu_erro`, vazio quando a falha foi na conferência de programa) e `amostra` (vazio, erro existe ou erro não existe, pelo responsável; só preenchido no motivo `nao_viu_erro`).

---

## Anexo D — Regras de tolerância na comparação entre extração e ficha

A comparação reprova `coerencia_ficha` só por **diferença de conteúdo**, nunca por diferença de forma. Cada regra abaixo tem exemplos que passam e que reprovam em `testes/dados/comparacao_exemplos.json`.

| O que se compara | Normalização | Passa | Reprova |
|---|---|---|---|
| **Valor em algarismos** | Para centavos, como número inteiro: "R$ 1.500,00", "R$ 1500", "1.500 reais" viram 150000 | Igual a um valor de `valores[]` | Qualquer diferença, mesmo de 1 centavo, nos pedidos e no valor da causa |
| **Valor por extenso** | O Haiku devolve o texto e o valor em centavos; o programa confere os dois quando a peça traz algarismos e extenso juntos, como em "R$ 1.500,00 (mil e quinhentos reais)" | Algarismos e extenso iguais entre si e iguais à ficha | Algarismos e extenso diferentes entre si: é erro da peça, mesmo que um deles bata com a ficha |
| **Valor de referência legal** | Como o valor em algarismos | O salário mínimo de 2026 e a alçada do juizado (R$ 1.621,00 e R$ 64.840,00, tirados de `salario_minimo_referencia`), quando o lugar do valor na extração (2.3) é `fatos` ou `outro`. É regra de programa: não há juízo sobre o papel do número no texto | Os mesmos valores no lugar `pedido` ou `valor_causa` seguem as outras linhas e reprovam se não estiverem na ficha |
| **Soma** | — | Valor que não está na ficha só passa se for igual à soma de alguns valores dos pedidos ou ao valor da causa. Dobros e outros cálculos precisam estar em `valores[]` (`ficha.md` manda registrá-los) | Qualquer outro valor novo |
| **Arredondamento** | — | Só no lugar `fatos`, com marca de aproximação ("cerca de", "aproximadamente", "mais de") e diferença de até 1% para o valor da ficha | Arredondamento sem marca, ou em pedido e valor da causa |
| **Data por extenso** | Para ano-mês-dia: "15 de março de 2026", "15/03/2026", "15.3.2026" viram 2026-03-15. Dia da semana é ignorado | Igual a uma data da ficha. Data parcial ("março de 2026") passa se o mês e o ano baterem com uma data da ficha | Data diferente. Datas relativas ("há três meses") não são comparadas |
| **CEP** | Só os 8 dígitos: "13010-111", "13.010-111", "13010111" | Iguais | Dígitos diferentes |
| **CPF, CNPJ, número do processo, protocolo** | Só os dígitos e letras, sem pontuação | Iguais | Diferentes |
| **Nome de parte e de advogado, e OAB** | Minúsculas, sem acento. OAB extraída só com o número: compara-se o número | O marcador do papel certo, como está na ficha, com tratamento antes ("Sr.", "Dr.") ou não; na OAB, também só o número da ficha ("000.000") | Marcador de outro papel ou categoria (por exemplo, o da parte ré onde a ficha põe a autora), ou qualquer outro nome; OAB com outra UF ("OAB/SP nº 000.000") ou outro número |
| **Designação da parte** | — | "o autor", "a ré", "a requerida" e semelhantes não são nomes e não são comparados | — |
| **Comarca e juízo** | Minúsculas, sem acento, sem "da Comarca de" e sem artigos; "JEC" igual a "Juizado Especial Cível". A UF da ficha no fim, em sigla ou por extenso, depois de vírgula, barra ou traço, sai da comparação ("Goiânia – GO", "Salvador, Estado da Bahia") | Com o bloco Endereçamento igual à fórmula do rito, o juízo e a comarca tirados dele não são comparados (brief 046); com o bloco diferente, são. Mesma comarca e mesmo juízo; juízo sem a comarca ("Juizado Especial Cível"), quando a comarca extraída é a certa | Comarca ou juízo diferente; UF diferente da ficha ("Goiânia – SP") |
| **Pedidos** | Cada pedido extraído classificado na lista de naturezas do tipo (Anexo A), ou como `outro` | Todo pedido da ficha aparece; pedido a mais só passa se estiver entre os pedidos acessórios padrão do perfil, listados no perfil pelos nomes das naturezas (`citacao_reu`, `producao_provas` e `inversao_onus` na inicial do juizado; `acolhimento_embargos` e `intimacao_parte_contraria` nos embargos; `ciencia` na manifestação). Duas naturezas contam como o pedido da ficha, um para um: `restituicao_simples` no lugar de `danos_materiais`, se o texto traz o valor desse pedido e não fala em dobro; e `acolhimento_embargos` no lugar de `suprir_omissao`, `eliminar_contradicao`, `esclarecer_obscuridade` ou `corrigir_erro_material`, se o texto fala do mesmo defeito | Pedido da ficha faltando, pedido a mais fora da lista padrão, ou qualquer pedido `outro` |

**Quando o problema é a extração, e não a peça:** se o Haiku extrair errado, a peça boa é reprovada por engano. Isso aparece na leitura do responsável (ele aprova a peça) e no relatório, que lista cada reprovação por `coerencia_ficha` com o valor extraído e o da ficha, para separar erro da peça de erro da extração.

---

## Anexo E — Âncora do defeito nos embargos e "termos principais"

### E.1 Regras por tipo de defeito

| Defeito | Âncora | O que o programa confere |
|---|---|---|
| Contradição, obscuridade ou erro material | Trecho literal da decisão fictícia | O trecho está, letra por letra depois da normalização de espaços, na fundamentação ou no dispositivo da decisão |
| Omissão total (a decisão ignora o argumento) | Trecho literal de um argumento de `argumentos_das_partes[]` | O trecho está no argumento indicado; a ficha tem pelo menos 3 termos principais desse trecho; e, na fundamentação e no dispositivo da decisão, aparecem no máximo 20% deles, arredondado para baixo (com 5 termos, no máximo 1) |
| Omissão parcial (a decisão menciona o argumento e não o enfrenta) | Trecho literal de um argumento e `trecho_mencao`, trecho literal da decisão | O trecho do argumento está no argumento indicado; o `trecho_mencao` está na decisão e tem no máximo 40 palavras; pelo menos metade dos termos principais, arredondada para cima, aparece no `trecho_mencao`; e, fora dele, na fundamentação e no dispositivo, aparecem no máximo 20% dos termos principais, arredondado para baixo |

A regra da omissão parcial confere só a forma: a decisão menciona o argumento num trecho curto e não volta a ele. Se essa menção equivale ou não a enfrentar o argumento é juízo jurídico, e fica com o responsável no cartão, onde o trecho da menção aparece destacado (limite declarado no PLANO, seção 2). Sem essa regra, a omissão parcial, que é o caso mais comum, seria descartada pela regra da omissão total, porque os termos do argumento aparecem na decisão.

### E.2 Como se tiram os termos principais

1. **Normalização:** tudo em minúsculas, sem acentos e sem pontuação. Números ficam como estão, sem pontos e vírgulas internos.
2. **Palavras ignoradas:** saem as palavras de `dados/conferencia/palavras_ignoradas.json`, em duas listas que o responsável aprova:
   - palavras comuns do português: artigos, preposições, conjunções, pronomes e as formas dos verbos ser, estar, ter e haver;
   - palavras jurídicas que aparecem em qualquer decisão: autor, autora, réu, ré, parte, partes, pedido, pedidos, processo, juízo, decisão, sentença, artigo, art, lei, código, alega, alegou, requer, requereu, nos termos, conforme, ainda, assim, e semelhantes.
3. **Tamanho mínimo:** saem as palavras com menos de 4 letras, exceto números.
4. **Radical:** cada palavra que sobra é cortada nas 6 primeiras letras (palavras menores ficam inteiras). Assim "prescrição", "prescrita" e "prescrever" contam como o mesmo termo. O corte simples erra nos dois sentidos:
   - às vezes junta palavras diferentes (como "contrato" e "contrário"). Isso faz o termo parecer presente na decisão, e o efeito é só descartar a ficha;
   - às vezes separa formas da mesma palavra que mudam antes da sexta letra (como "omissão" e "omitido", ou "nulidade" e "nulo"). Isso faz o termo parecer ausente, e pode deixar passar uma omissão que a decisão, na verdade, enfrentou com outra forma da palavra. O programa não pega esse caso: ele fica com a conferência da ficha pelo responsável, no cartão, onde a âncora aparece destacada. Uma ficha assim reprovada pelo responsável sai das medidas de conferência (5.12.7) e não contamina o critério central.

   Um radicalizador do português pronto (como o RSLP) não resolve o segundo caso, que é de derivação, e acrescentaria uma biblioteca. Por isso o MVP fica com o corte simples. `test_ancora.py` tem exemplos dos dois sentidos.
5. **Contexto comum:** saem os radicais que também aparecem nos fatos da ficha ou em qualquer outro argumento. Eles são o assunto do caso, não o argumento omitido, e apareceriam na decisão de qualquer jeito.
6. **O que sobra** são os termos principais, sem repetição. Se sobrarem menos de 3, a âncora é fraca demais, e a ficha volta para o Haiku.

Essas regras ficam em `normalizacao.py`, usadas por `fichas.py`, e são testadas em `test_ancora.py`.
