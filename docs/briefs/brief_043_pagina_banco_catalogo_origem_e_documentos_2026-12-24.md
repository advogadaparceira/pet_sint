# Brief 043 — Página de revisão, banco de exemplos, catálogo, origem dos exemplos e documentos

- Fase: correções antes do próximo ensaio. Segundo de dois: vem depois do 042 e também antes do ensaio.
- Objetivo: corrigir os demais defeitos da auditoria do brief 040, aplicar a decisão sobre o trecho compartilhado (T1), deixar a classificação de variante responder que nenhuma serve, pôr em prática os itens G5 (só a origem) e G8 (1 e 3) da resposta v2 às propostas de evolução, fixar o endereçamento da base por tipo de peça e consultar o porteiro por carga do modelo.
- Emenda de 24/12/2026, por decisão do responsável: partes g (endereçamento fixo), h (porteiro por carga do modelo) e i (PLANO, roteiro e memória do modelo local), com as listas de arquivos abaixo já atualizadas.
- Quem executa: o Claude Code, no ramo em que o 042 foi entregue, no Mac do responsável, na cópia `~/github/pet_sint_043`. A pasta `~/github/pet_sint` está em uso por uma rodada paga: nela, só leitura.
- Seções a ler: `docs/docs/doc_040_auditoria_do_ramo_base_032_2026-12-23.md`, seção 2; `docs/docs/doc_041_correcoes_para_integrar_base_032_2026-12-23.md`, seções 1 e 5 e pendências; `docs/ARQUITETURA.md` §2.1, §5.12.5, §7.4 a §7.9 e Anexo A; os briefs 035 a 038; `~/github/referencias/propostas/evolucao_projetos/resposta_pet_sint_v2_2026-12-13.md`, §3, G5 e G8 (só leitura); `~/github/referencias/propostas/plano_atualizacoes/respostas/resposta_pet_sint_gemma4_bge_m3_2026-12-24.md`, seção 3 (só leitura); `AGENTS_pet_sint.md` §3, §4 e §8.
- Arquivos que pode criar: o relatório `docs/docs/doc_043_pagina_banco_catalogo_e_documentos_<AAAA-MM-DD>.md`; as instruções do A22, se o texto não couber nas que existem, com o parágrafo "Material recebido" do 042; `dados/base/enderecamentos.json`, `fabrica/enderecamento.py` e `testes/test_enderecamento.py` (parte g).
- Arquivos que pode alterar:
  - `fabrica/base.py`, `elementos.py`, `variantes.py`, `atualizacao.py`, `revisao_trechos.py`, `sugestao_elemento.py`, `estado.py`, `relatorios.py`, `__main__.py`, `interface/servidor.py` e `interface/revisao.html`;
  - `fabrica/comum/modelo_local.py`, só para a parte h;
  - `fabrica/comum/formatos.py` e `arquivos.py`; `fabrica/comum/api_claude.py`, só o comentário vencido do A36;
  - `config/config.toml` (A23, A41 e G8); as instruções das tarefas do A22; `instrucoes/classificar_variante.md` (parte e); `dados/elementos/` (só arquivo novo, pela importação ou pela consolidação); `dados/base/campos_padrao.json` (só o campo da parte g); `instrucoes/base_redacao.md` e `instrucoes/base_conferencia.md` (partes a e g);
  - os testes desses módulos, inclusive os da consulta única ao porteiro (`testes/test_modelo_local.py`, `test_adaptacao_aos_padroes.py`, `test_estado.py`, `test_integracao.py`) e os apoios deles;
  - `docs/ARQUITETURA.md`, `docs/adr/` (só um ADR novo, se preciso para o A24), `AGENTS_pet_sint.md` (só a frase do A36), `ESTADO_ATUAL_pet_sint.md`, `CONTEXT_pet_sint.md`, `LEIA-ME.md`, `docs/PLANO.md` e `docs/roteiros/roteiro_ensaio_2026-11-21.md` (parte i).
- Arquivos que não pode tocar: `fabrica/conferencia/`, `fabrica/comum/cerca.py`, `fabrica/comum/modelo_local.py` fora da parte h, `~/github/pet_sint`, `saida/`, `peticoes_para_aprovar/`, os dados aprovados fora do que está acima, os briefs e relatórios anteriores e qualquer outro repositório.
- Teste de aceite: os de cada parte, escritos antes do código. Dados falsos, cliente falso, pasta temporária. Nenhum teste lê `saida/`.
- Critério de conclusão: testes de aceite passando, gate verde, também na cópia só com os arquivos do git, e entrega por `scripts/entregar.sh 043`.
- Fora do escopo: o que está no 042; oferecer ao redator só exemplo aprovado pelo responsável (G5, item 1); mudar limite numérico declarado na ARQUITETURA; juntar o código repetido (A37); abrir a página contra `saida/`; rodar ensaio ou qualquer comando da fábrica, inclusive o da parte g, que é do responsável; chamar a API ou o modelo local; mexer no Ollama.
- Decisões do responsável já escritas abaixo: o trecho compartilhado (23/12/2026; T1); a divisão em dois briefs, os nomes da origem (parte d) e a resposta `nenhuma_destas` (parte e) (24/12/2026); o endereçamento fixo (parte g), a consulta ao porteiro por carga (parte h) e os acertos de documentos (parte i) (24/12/2026).
- Depende de: 042.

---

**Ensaio novo.** Este brief muda código e configuração. O ensaio (ARQUITETURA 5.12.1) vem depois dele e serve também ao 042.

As linhas citadas no relatório do 040 são as do commit `b398bce`. O 041 mudou trechos próximos de quase todos estes itens: o executor confere cada defeito no código de hoje antes de corrigir e registra no relatório o que já não existir.

## Parte a — Defeitos da auditoria

Os números são os do relatório do 040. A10, A38 e A39 estão no 042. A40 (pedido gravado devolvido sem comparar) é resolvido pelas correções de A16 e A25: `gravar_pedido` não muda de comportamento, e quem chama passa a tratar o pedido antigo.

### Graves

| Nº | Correção | Teste de aceite |
|---|---|---|
| A11 | O servidor recusa pedido de gravação cujo `Host` ou `Origin` não seja o dele, ou que não venha como `application/json`. `/api/aplicar` só roda com um código devolvido por `/api/estimar`; se as decisões mudaram depois da estimativa, recusa e pede outra | origem de fora: 403 e formulário intacto; aplicar sem código: recusado, nenhum envio; decisão nova depois da estimativa: recusado |
| A12 | A retomada reconhece versão gravada pela metade e a termina, sem sobrescrever: o que já está em disco com o mesmo conteúdo é aceito; com conteúdo diferente, usa o número seguinte. A pasta de aprovação é conferida contra a versão mais nova no começo de cada aplicação. O texto do exemplo gravado é sempre igual ao da petição | interrupção depois de cada uma das gravações, nos dois caminhos (versão correta e agente); com a versão correta mudada antes da retomada |
| A13 | A página oferece "Retomar" quando há trechos pendentes, mesmo sem decisão nova, com a estimativa | estimativa com 0 decisões e 1 trecho: a página não diz "Nada novo", e a aplicação termina |
| A14 | A correção, a classificação, a conferência de regra nos exemplos e o trecho trocado usam o elemento que vale pelo banco. O exemplo novo herda o elemento validado. O marcador da petição continua `sem_codigo` (decisão do 037) | correção num trecho com elemento validado tem o código dele; depois da versão correta, o elemento continua, e não há sugestão nova |
| A15 | Pergunta e orientação de variante só vão para petição que tem a parte nessa variante (na redação, a variante pedida). `violacoes` usa a variante que vale pelo banco. `_insegura` compara só com aprovados da mesma variante | um teste para cada um dos três pontos |
| A16 | Motivo ou versão diferentes dos do pedido gravado: pedido novo. Iguais: a retomada usa o gravado | pausa, motivo mudado, retomada: o pedido enviado traz o motivo novo |
| A17 | `--refazer` inclui os casos de cobertura da rodada de origem. Caso que já tem desfecho na rodada escolhida não baixa a lista: o comando recusa e pede uma rodada nova | petição de cobertura refeita; rodada já usada recusada, sem mudar a lista |
| A18 | O resultado de uma retomada traz também o que foi aplicado antes da parada. Aplicação sem nada novo não regrava o arquivo. O anterior vai para `.historico/` | parada e retomada: as aprovações da primeira parte aparecem; aplicar sem novidade: arquivo igual |
| A19 | Trecho agrupado em sugestão aprovada é ligado na hora. Aprovar, recusar ou desfazer de novo completa o que ficou pela metade | os dois casos |
| A20 | Pedido gravado sem resposta é retomado, não conta como falha, nas três tarefas. Trecho com variante que deixou de existir volta a "sem variante" e pode ser reclassificado | pausa no segundo pedido de cada tarefa; aprovação desfeita e variantes novas aprovadas |
| A21 | Trecho que o agente não conseguiu atualizar volta a "a revisar" no formulário, com o motivo da falha e o texto escrito mantido | trecho aprovado, atualização reprovada na conferência: decisão vazia e filtro "A revisar" |
| A22 | O texto sai do código para o arquivo de `instrucoes/` da tarefa que o usa. "Marque a usada" vai só à redação | nenhum pedido das outras tarefas traz a frase; as instruções da redação a trazem |
| A23 | Os números vão para seções do `config.toml`, com os mesmos valores | mudar o valor no config de teste muda o comportamento |
| A24 | `Arquivos` ganha um método próprio para regravar o complemento, com a cópia do anterior, como o de `rodadas.json`; ADR novo se o ADR 001 exigir. O LEIA-ME diz "na pasta do projeto", sem caminho | gravação e leitura validadas; LEIA-ME sem `~/github` |

### Médios

| Nº | Correção | Teste de aceite |
|---|---|---|
| A25 | Na retomada, a resposta é conferida contra os itens que o pedido gravado pediu. Se há pergunta nova que vale para a petição e o pedido ainda não foi enviado, grava pedido novo com ela | pausa, pergunta nova, retomada: petição aprovada, e nenhum pedido descartado por formato |
| A26 | Na atualização por regra do programa, o texto novo que ainda tem o erro daquela correção gera o segundo pedido; de novo, fica a revisar pelo responsável. Erros antigos de outras regras continuam não bloqueando (decisão do 036) | o agente devolve o erro duas vezes: "a_revisar", e a petição não muda |
| A27 | A estimativa conta o segundo pedido e o `t2` de cada tarefa, as variantes e os exemplos. Para correção ainda não classificada, conta o maior alcance possível. O texto da página diz o que ela conta | em todos os casos do teste, os envios ficam em até o número estimado |
| A28 | O alerta de `gasto.toml` aparece em todo comando que gasta e na página, no andamento | gasto acima do alerta em `base`, `revisao`, `elementos` e na página |
| A29 | A petição sai da lista "a refazer" quando a versão mais nova não tem mais nenhuma das violações; a baixa é uma linha nova, sem apagar a antiga | violação corrigida pela versão correta: `--refazer` não a pede |

No A27, a conta usa o divisor da API, que o 042 separa do divisor do modelo local, e passa a somar os caracteres do esquema da resposta. Nos três pedidos de sugestão de elemento já gravados, o modelo leu 1,77 caractere por token sem contar o esquema e 1,96 contando, abaixo do divisor 2,0 do 042. O executor recalcula o número pela mesma regra (o menor valor, menos 5%, cortado na primeira casa), com todas as tarefas que a estimativa passa a cobrir, e confere de novo o tamanho dos três trechos da tabela de normas.

### Pequenos e anteriores ao ramo

- **A30:** erro de arquivo em qualquer rota vira resposta com mensagem. Teste: linha inválida em `variantes.jsonl`.
- **A31:** o formulário é lido só por `\n`. Teste: a versão correta com U+2028 volta igual.
- **A32:** cada liberação fica com a data da aprovação dela, tirada do evento.
- **A33:** a mensagem de `--cobrir-variantes` diz quando há variante aprovada depois e manda usar uma rodada nova.
- **A34:** o relatório da rodada mostra o motivo inteiro.
- **A35:** as trocas de variante e os motivos aparecem no relatório da rodada.
- **A41:** as seis chaves sem uso ficam no `config.toml`, porque documentam escolhas declaradas, com um comentário dizendo que o código não as lê.

## Parte b — Trecho compartilhado

### T1. Trecho compartilhado: decisão do responsável (23/12/2026)

Era a pendência 2 do relatório do 040. Uma petição pode usar sem mudança um trecho do banco que veio de outra; as duas guardam o mesmo exemplo.

- **Onde:** `fabrica/elementos.py`, `Banco.historicos` e `Historico.oferecido` (o campo `substituido`, vindo do evento `atualizado_por_correcao`); `fabrica/atualizacao.py`, `_um_trecho`, que grava o evento, e `peticoes`, que lista as petições aprovadas.
- **Hoje:** quando o agente troca o trecho em uma petição, o evento tira o exemplo do banco para todas, mesmo que a petição de origem ainda o use e o responsável o tenha aprovado.
- **Regra:** trecho aprovado pelo responsável só sai do banco por troca quando nenhuma petição aprovada o usa mais.
  - "Usa" quer dizer: o trecho está na versão mais nova de uma petição aprovada pela conferência, de qualquer rodada. Petição reprovada inteira pelo responsável (`base --reprovar`) não conta.
  - Reprovação pelo responsável e erro achado pela regra de uma correção continuam tirando o trecho, mesmo em uso.
  - Trecho que o responsável não aprovou continua saindo na primeira troca, como hoje.
  - A frase da correção 3 do 041, "trecho que já saiu por troca não volta", passa a valer para o trecho que saiu por esta regra.
  - O evento `atualizado_por_correcao` continua sendo gravado. Nenhum evento antigo é reescrito: a regra é aplicada na leitura e vale também para as trocas já feitas.
- **Testes de aceite**, com o C11 da B01 usado sem mudança pela B03:
  1. aprovado pelo responsável e trocado pelo agente só na B03: continua oferecido por `escolher` e vai ao pedido de redação como "modelo aprovado pelo responsável";
  2. trocado depois também na B01: sai do banco;
  3. trocado só na B03 e reprovado pelo responsável na B01: sai do banco;
  4. trocado só na B03 e com erro achado pela regra de uma correção: sai do banco;
  5. não aprovado pelo responsável e trocado só na B03: sai do banco, como hoje;
  6. aprovado, trocado na B03, e a B01 reprovada inteira: sai do banco.

## Parte c — Catálogo (G8)

### G8, item 1. Data e dono do catálogo

`CatalogoElementos` ganha `data` e `dono`, preenchidos por `elementos --importar` a partir de opções do comando. O `catalogo_v7.json` já aprovado não é reescrito: os campos são opcionais na leitura e obrigatórios em toda importação nova. **Teste:** importação sem data ou dono é recusada; o arquivo atual continua sendo lido.

### G8, item 3. Consolidação dos elementos novos

- Comando novo, `elementos --consolidar --versao <N>`, rodado só pelo responsável e fora de rodada (recusa com rodada congelada em andamento). Junta o catálogo em uso e os elementos novos aprovados do complemento num `dados/elementos/catalogo_v<N>.json` novo, com data e dono, e grava o mapa correspondente com as liberações. Não chama a API e não sobrescreve arquivo.
- O formato aceita a versão do arquivo, no lugar de `Literal["7"]`, em `CatalogoElementos`, `MapaTipos`, `ExemploElemento` e `ComplementoCatalogo`. O catálogo em uso é indicado no `config.toml`; exemplos gravados com a versão 7 continuam válidos.
- Elemento já consolidado não é somado de novo pelo complemento.
- **Testes de aceite:** consolidar com um elemento novo e uma liberação; o catálogo novo tem um elemento a mais, e os códigos não mudam; ler com o complemento antigo não duplica; versão que já existe é recusada; exemplo com versão 7 continua sendo oferecido.

## Parte d — G5, só o registro da origem

- `ExemploElemento` ganha o campo `origem`: `ia_forte` ou `pessoa`. Exemplo criado pela conferência ou pelo agente: `ia_forte`; pela versão correta do responsável: `pessoa`.
- Os exemplos já gravados não têm o campo e não são reescritos. O campo aceita ausência na leitura, e a ausência vale como "não registrada". Exemplo novo sem origem é recusado ao gravar.
- **A escolha dos exemplos não muda:** exemplo não revisado pelo responsável continua sendo oferecido.
- **Testes de aceite:** cada caminho de criação grava a origem certa, `ia_forte` ou `pessoa`; outro valor é recusado; `escolher` devolve a mesma lista, na mesma ordem, com e sem o campo; exemplo antigo continua sendo lido.

## Parte e — Classificação de variante: `nenhuma_destas`

Decisão do responsável de 24/12/2026. Hoje a tarefa `classificar_variante` só aceita uma das variantes aprovadas: quando nenhuma serve, o modelo escolhe uma errada ou gasta os dois pedidos.

- **Onde:** `fabrica/variantes.py`, `classificar_rodada` e `_sem_variante`; `instrucoes/classificar_variante.md`; `fabrica/comum/formatos.py`, `EventoBanco`; `fabrica/elementos.py`, `Banco.variantes`; a página de revisão.
- **Mudança:**
  - a instrução diz que, se nenhuma variante descreve o que o texto diz, a resposta é `nenhuma_destas`, com a justificativa de uma frase;
  - `nenhuma_destas` é resposta válida: não gera segundo pedido. O trecho fica "sem variante", e a justificativa vai para um evento novo do banco, `nenhuma_variante`, com as variantes que foram oferecidas;
  - a página mostra a justificativa ao lado de "sem variante", e a troca pelo responsável continua funcionando;
  - rodar a classificação de novo não pede outra vez esse trecho enquanto as variantes aprovadas do elemento forem as mesmas. Com variante nova aprovada, o trecho volta a ser classificado, junto com os do A20;
  - qualquer outro id que não exista continua sendo recusado, como hoje.
- **O que não muda:** na redação, a parte de elemento com variantes continua tendo de usar uma delas. `nenhuma_destas` não é variante: não entra em `variantes_aprovadas.json`, na cobertura nem no marcador da petição.
- **Testes de aceite:**
  1. resposta `nenhuma_destas`: um pedido só, trecho sem variante, justificativa gravada e mostrada na página;
  2. segunda execução com as mesmas variantes: nenhum pedido; com uma variante nova aprovada: o trecho é pedido de novo;
  3. o responsável escolhe uma variante depois: vale a dele;
  4. id inexistente: segundo pedido, como hoje;
  5. marcador de petição com `nenhuma_destas`: divergência, como qualquer variante que não existe.

## Parte f — Documentos (A36)

- ARQUITETURA com o que falta (variantes, comandos, tarefas, módulos, a exceção de `coletar` e o que o 041 mudou nas seções 7.6 a 7.8); as frases sobre porta, na ARQUITETURA e no AGENTS §3, passam a dizer: "a fábrica não abre porta, salvo a página de revisão, só em 127.0.0.1 e só enquanto o comando `revisar --rodada` está aberto"; comentários vencidos do código acertados.
- **O que o 042 mudou** já está na ARQUITETURA; aqui só se confere que as duas partes não se contradizem.
- **`ESTADO_ATUAL_pet_sint.md`:** as linhas que ainda dizem que a `b01` espera a revisão são refeitas com o que está em `saida/` no dia, com a data da medição (pendência 3 do relatório do 041). Em 23/12/2026, o banco tinha 22 aprovações e 1 reprovação.
- **`CONTEXT_pet_sint.md`:** uma linha para cada brief de 039 a 043.

## Parte g — Endereçamento fixo por tipo

Decisão do responsável de 24/12/2026. Na `b01`, o endereçamento saiu de quatro formas, e a versão correta escrita pelo responsável foi recusada pelo redator porque usa `[CIDADE/UF]`, que não estava na lista de campos padrão.

**A fórmula, por tipo de peça da base:**

| Tipo | Endereçamento |
|---|---|
| `peticao_inicial_jec` e `manifestacao_ar_negativo` | `AO JUÍZO DO ___ JUIZADO ESPECIAL CÍVEL DA COMARCA DE [CIDADE/UF]` |
| `embargos_declaracao` | `AO JUÍZO DA ___ VARA CÍVEL DA COMARCA DE [CIDADE/UF]` |

**Mudança:**

- a fórmula fica em `dados/base/enderecamentos.json`, com o código do elemento (C01), a versão e a origem; o formato fica em `formatos.py`;
- `[CIDADE/UF]` entra em `dados/base/campos_padrao.json`; nenhum campo sai;
- o pedido de redação leva a fórmula do tipo na parte `estrutura`, e `instrucoes/base_redacao.md` manda copiá-la, mesmo que um exemplo do banco traga outra coisa. O pedido de conferência também a leva, e `instrucoes/base_conferencia.md` diz que ela é fixa: a lacuna `___` e o campo não reprovam;
- o programa reprova a petição em que uma parte de endereçamento seja diferente da fórmula do tipo (só espaços repetidos não contam). Vale também para o trecho trocado pelo agente. Na versão correta do responsável, vira aviso, como as outras regras (decisão do 036).

**Comando novo, `base --trocar-enderecamento`,** sem API, para todas as rodadas; quem roda é o responsável:

- troca pela fórmula o endereçamento de cada petição aprovada (menos as reprovadas inteiras pelo responsável), numa versão nova da petição, com a origem `enderecamento`; as versões anteriores ficam como estão;
- trecho com a fórmula que já esteja no banco é usado de novo, sem criar outro igual;
- as decisões de revisão já marcadas nos outros trechos ficam como estão, também o texto escrito e ainda não aplicado. No próprio endereçamento: `aprovo` continua `aprovo`; `reprovo` fica vazio, com o motivo escrito mantido e um aviso, porque o texto reprovado saiu. A cópia do formulário anterior vai para `.historico/`;
- retira do banco, com um evento novo, todo exemplo de endereçamento fora da fórmula do tipo, mesmo o aprovado pelo responsável e o ainda em uso (T1 não se aplica); nenhum arquivo ou evento antigo é reescrito;
- rodado de novo, não muda nada; interrompido, termina o que faltou (A12).

**Testes de aceite:**

1. a fórmula de cada um dos três tipos vai no pedido de redação, e a lista de campos do pedido traz `[CIDADE/UF]`;
2. endereçamento diferente reprova na versão 1, e o motivo do segundo pedido traz a fórmula; igual à fórmula, passa; a fórmula da vara nos tipos de juizado reprova;
3. o agente que troca o endereçamento por outro texto recebe o segundo pedido; a versão correta do responsável fora da fórmula entra, com aviso;
4. o comando, sem chave de API: petição com endereçamento antigo ganha a versão `r2` só com ele trocado, a `r1` fica igual, e a que já está na fórmula não ganha versão;
5. as decisões marcadas (aprovo, reprovo com motivo e texto ainda não aplicado) continuam no formulário depois do comando; o endereçamento aprovado continua aprovado, e o reprovado fica vazio, com o motivo e o aviso;
6. os exemplos fora da fórmula deixam de ser oferecidos, inclusive o aprovado; os da fórmula continuam;
7. o comando rodado duas vezes não grava nada na segunda; petição reprovada inteira não ganha versão;
8. interrompido no meio, o comando rodado de novo termina.

## Parte h — Porteiro por carga do modelo

Decisão do responsável de 24/12/2026, pela seção 3 da resposta à proposta do gemma4. Muda a decisão de 28/11/2026 ("uma vez por comando"): se o modelo sai da memória no meio do comando, a fábrica o recarregava sem perguntar.

- **Onde:** `fabrica/comum/modelo_local.py` e nada mais do módulo além disto.
- **Regra:** antes de cada conferência local, o programa lê `/api/ps` na porta do `config.toml` (só leitura).
  - Se o modelo da etiqueta está carregado, envia o pedido, sem consultar o porteiro.
  - Se não está, ou se a leitura falha, pergunta ao porteiro, com a mesma espera de hoje.
  - Depois de um "não cabe" que esgotou a espera, o comando não pergunta outra vez ao porteiro.
  - O digest continua conferido uma vez por comando.
- **Mudam junto:** ARQUITETURA 7.2, `LEIA-ME.md` (convivência com o Ollama) e os testes da consulta única.
- **Testes de aceite,** com o porteiro e o `/api/ps` falsos:
  1. modelo carregado: nenhuma consulta ao porteiro, e o pedido é enviado;
  2. modelo fora da memória: uma consulta; carregado depois do primeiro pedido, os seguintes não consultam;
  3. o modelo sai da memória entre duas conferências: segunda consulta, antes do segundo envio;
  4. leitura do `/api/ps` com erro ou ilegível: consulta o porteiro;
  5. "não cabe" até o fim da espera: indisponível, e a conferência seguinte do mesmo comando não consulta nem espera; o comando seguinte consulta;
  6. nenhum pedido ao Ollama leva `keep_alive`, e a leitura do `/api/ps` é um GET.

## Parte i — PLANO, roteiro e memória do modelo local

- `docs/PLANO.md`: saem as duas menções ao segundo conferente local (`qwen3:30b`), no que o MVP não usa e na tabela do que fica para depois; a janela passa de 16.384 para 32.768 nas três linhas que ainda a trazem.
- `docs/roteiros/roteiro_ensaio_2026-11-21.md`: na seção 6, a janela é 32.768, e não há valor a decidir nem a subir; na 1.2, o modelo ocupa até 33 GiB.
- `ESTADO_ATUAL_pet_sint.md`: memória do `gemma4:26b-mlx` de até 33 GiB onde hoje se lê cerca de 22 GB.
- **Conferência:** busca por `qwen`, `16.384` e `22 GB` nesses documentos; o que sobrar é registro histórico, e o relatório diz qual.

## Ordem de execução

Parte a, começando por A11 e A12; parte b; parte c; parte d; parte e; parte g; parte h; partes f e i, juntas, por último, porque descrevem as outras. O gate é rodado ao fim de cada parte. A entrega é uma só.

## Recomendação de execução

Claude Opus 5.6, esforço alto: são muitos itens que tocam a retomada, o banco e os formatos, e um erro ali não aparece na tela.
