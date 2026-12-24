# Brief 042 — Regras de comparação de forma, defeitos da auditoria e itens G1, G3, G5 e G8

- Fase: correções antes do próximo ensaio, depois da integração do `base-032`.
- Objetivo: tirar da conferência as reprovações por diferença só de forma vistas no `e01`, aceitar os dois pedidos acessórios que o responsável decidiu aceitar, corrigir os demais defeitos da auditoria do brief 040 e pôr em prática os itens G1, G3, G5 (só a origem) e G8 (1 e 3) da resposta v2 às propostas de evolução.
- Quem executa: o Claude Code, a partir do `main` já com o `base-032` integrado, no Mac do responsável.
- Seções a ler: `docs/docs/doc_040_auditoria_do_ramo_base_032_2026-12-23.md`, seção 2; `docs/ARQUITETURA.md` §2.1, §5.6, §5.12, §7.1 a §7.9 e Anexos A a D; os briefs 035 a 038; `~/github/referencias/propostas/evolucao_projetos/resposta_pet_sint_v2_2026-12-13.md`, §3 (só leitura); `AGENTS_pet_sint.md` §3, §4 e §8.
- Arquivos que pode criar: o relatório `docs/docs/doc_042_regras_de_comparacao_e_defeitos_da_auditoria_<AAAA-MM-DD>.md`; as instruções da parte b (A22), se o texto não couber nas que existem.
- Arquivos que pode alterar:
  - `fabrica/conferencia/regras.py`, `dados_reais.py` e `extracao.py`; `fabrica/comum/normalizacao.py`, `formatos.py`, `modelo_local.py`, `api_claude.py` e `arquivos.py`;
  - `fabrica/base.py`, `elementos.py`, `variantes.py`, `atualizacao.py`, `revisao_trechos.py`, `sugestao_elemento.py`, `estruturas.py`, `estado.py`, `relatorios.py`, `__main__.py`, `interface/servidor.py` e `interface/revisao.html`;
  - `config/config.toml`; `instrucoes/extracao.md` e as instruções das tarefas do A22; `dados/elementos/` (só arquivo novo, pela importação ou pela consolidação da parte c); `dados/estruturas/perfis/intermediaria_processo_em_curso.json` e `dados/estruturas/perfis/inicial_juizado_especial_civel.json`, só a lista `pedidos_acessorios_padrao` (parte a, item 3);
  - os testes desses módulos, `testes/apoio_api.py` e `testes/dados/comparacao_exemplos.json`;
  - `docs/ARQUITETURA.md`, `docs/adr/` (só um ADR novo, se preciso para o A24), `AGENTS_pet_sint.md` (só a frase da parte b, A36), `ESTADO_ATUAL_pet_sint.md` e `CONTEXT_pet_sint.md`.
- Arquivos que não pode tocar: `saida/`, `peticoes_para_aprovar/`, os dados aprovados fora do que está acima, os briefs e relatórios anteriores e qualquer outro repositório.
- Teste de aceite: os de cada parte, escritos antes do código. Dados falsos, cliente falso, pasta temporária. Nenhum teste lê `saida/`.
- Critério de conclusão: testes de aceite passando, gate verde, também na cópia só com os arquivos do git, e entrega por `scripts/entregar.sh 042`.
- Fora do escopo: oferecer ao redator só exemplo aprovado pelo responsável (G5, item 1); mudar limite numérico declarado na ARQUITETURA; juntar o código repetido (A37); rodar ensaio; mexer no Ollama.
- Decisões do responsável (23/12/2026), já escritas abaixo: os pedidos acessórios (parte a, item 3) e o trecho compartilhado (parte b, T1).
- Depende de: 041; integração do `base-032` ao `main`; e, só na parte e, a conclusão de viabilidade do Project sobre a medição do 039.

---

**Ensaio novo.** Este brief muda código, instruções, dados e configuração. Antes da rodada, é preciso um ensaio novo (ARQUITETURA 5.12.1), rodado pelo responsável.

As linhas são as do commit `b398bce`; o 041 pode tê-las deslocado.

## Parte a — Regras de comparação de forma (A38)

O Anexo D diz que `coerencia_ficha` reprova só por diferença de conteúdo. No `e01`, oito das nove conferências reprovaram por esse item.

### a.1 Comarca, juízo e OAB

| Peça | Versão | Extraído | Ficha | Reprovação |
|---|---|---|---|---|
| Embargos | v1, v2, v3 | comarca "SALVADOR – BAHIA"; juízo "2ª VARA CÍVEL DA COMARCA DE SALVADOR – BAHIA" | "Salvador"; "2ª Vara Cível da Comarca de Salvador" | falsa |
| Manifestação | v1 | comarca "SALVADOR, ESTADO DA BAHIA" | "Salvador" | falsa |
| Manifestação | v3 | comarca "Salvador, Estado da Bahia"; juízo com o mesmo final | "Salvador"; "2ª Vara Cível da Comarca de Salvador" | falsa |
| Inicial | v1, v3 | comarca "GOIÂNIA – GO"; juízo "JUIZADO ESPECIAL CÍVEL DA COMARCA DE GOIÂNIA – GO" | "Goiânia"; "Juizado Especial Cível da Comarca de Goiânia" | falsa |
| Inicial | v2 | comarca "GOIÂNIA – GO"; juízo "JUIZADO ESPECIAL CÍVEL" | os mesmos | falsa |
| Manifestação v1; Inicial v1 e v2 | — | OAB "000.000"; a peça traz "OAB/UF nº 000.000" inteiro | "OAB/UF nº 000.000" | falsa |

- **Onde:** `fabrica/conferencia/regras.py`, `_documentos` (231) e `_comarca_juizo` (257 a 267); `fabrica/comum/normalizacao.py`, `comarca` e `juizo` (112 a 120).
- **Mudança:**
  - a UF no fim da comarca ou do juízo (sigla ou nome por extenso, depois de vírgula, barra ou traço, com ou sem "Estado de/da/do") sai da comparação só quando é a UF da ficha. UF diferente reprova;
  - juízo sem a comarca passa se o resto é igual ao juízo da ficha e a comarca extraída é a certa;
  - OAB só com o número passa se o número é o da ficha. Se o texto traz UF ou letras, compara-se tudo;
  - a normalização roda sobre cópia, na comparação.
- **Testes de aceite:** em `testes/dados/comparacao_exemplos.json`, cada forma da tabela passa. Reprovam: "Goiânia – SP" com ficha de Goiânia/GO; "Anápolis – GO"; "1ª Vara Cível" no lugar da 2ª; "Juizado Especial Cível de Anápolis"; juízo sem comarca com a comarca extraída errada; "OAB/SP nº 000.000"; "000.001".

### a.2 Pedido faltando e pedido a mais

Critério: a reprovação é certa quando a peça pede algo que não está na ficha nem nos acessórios padrão do perfil, ou deixa de pedir algo que a ficha tem; é falsa quando o pedido está na peça e só o nome da natureza mudou. Os casos "aceito" reprovaram pela regra em vigor no `e01` e passam pela decisão do responsável de 23/12/2026 (a.3).

| Nº | Peça e versão | Regra | O que a peça diz | Classificação |
|---|---|---|---|---|
| 1 | Embargos v1 | a mais: `efeito_modificativo` | pede o reconhecimento do efeito modificativo e a adequação do dispositivo | certa: a ficha só prevê ouvir a parte contrária se houver modificação |
| 2 | Embargos v2 | `outro` | pede que se reconheça que os embargos interrompem o prazo de outros recursos | certa: pedido que não está na ficha |
| 3 | Embargos v3 | faltando: `suprir_omissao` | "o acolhimento dos embargos de declaração, para suprir a omissão quanto ao pedido de assistência material", extraído como `acolhimento_embargos` | falsa: o pedido está lá |
| 4 | Manifestação v1 | a mais: `ciencia` | juntada da manifestação e ciência do aviso negativo | aceito: acessório padrão (a.3) |
| 5 | Manifestação v3 | a mais: `ciencia` | juntada da manifestação e ciência do novo endereço | aceito: acessório padrão (a.3) |
| 6 | Inicial v1 | faltando: `danos_materiais` | "restituição das despesas com alimentação", R$ 180,00, extraída como `restituicao_simples` | falsa: é o pedido `pd1` da ficha, com o mesmo valor |
| 7 | Inicial v1 | a mais: `restituicao_simples` | o mesmo pedido do nº 6 | falsa |
| 8 | Inicial v2 | faltando: `danos_materiais` | igual ao nº 6 | falsa |
| 9 | Inicial v2 | a mais: `restituicao_simples` | igual ao nº 7 | falsa |
| 10 a 12 | Inicial v1, v2 e v3 | a mais: `inversao_onus` | inversão do ônus da prova, art. 6º, VIII, do CDC | aceito: acessório padrão (a.3) |

Duas certas (1 e 2), cinco falsas (3 e 6 a 9) e cinco aceitas pela decisão (4, 5 e 10 a 12). A manifestação v2 não teve divergência.

- **Onde:** `fabrica/conferencia/regras.py`, `_pedidos` (270 a 291).
- **Mudança:** um pedido da ficha conta como presente, e o extraído não conta como "a mais", nestes dois casos, um para um:
  - `danos_materiais` na ficha e `restituicao_simples` na extração, quando o texto do pedido extraído traz o valor que a ficha dá a esse pedido. `restituicao_em_dobro` não entra: é outro pedido;
  - `suprir_omissao`, `eliminar_contradicao`, `esclarecer_obscuridade` ou `corrigir_erro_material` na ficha e `acolhimento_embargos` na extração, quando o texto do pedido extraído fala do mesmo defeito (omissão, contradição, obscuridade ou erro material).
- **Testes de aceite:** os casos 3 e 6 a 9 passam por esta mudança, e os casos 4, 5 e 10 a 12, pela de a.3; os casos 1 e 2 continuam reprovando. Reprovam também: restituição com valor diferente; restituição em dobro; "acolhimento dos embargos" sem dizer o defeito; "acolhimento para sanar contradição" quando a ficha traz omissão; dois pedidos na ficha e um só na peça. Os testes de `pedido_incompativel_com_rito` continuam passando.
- O Anexo D da ARQUITETURA ganha as duas equivalências e as formas de a.1.

### a.3 Pedidos acessórios: decisão do responsável (23/12/2026)

O redator escreveu `ciencia` em duas das três versões da manifestação e `inversao_onus` nas três da inicial, sem que estivessem na ficha nem nos `pedidos_acessorios_padrao` do perfil. O responsável decidiu aceitar os dois como acessórios padrão.

- **Mudança, só nos dados:**
  - `ciencia` entra em `pedidos_acessorios_padrao` de `dados/estruturas/perfis/intermediaria_processo_em_curso.json`, o perfil da manifestação sobre aviso de recebimento negativo, hoje com a lista vazia;
  - `inversao_onus` entra em `pedidos_acessorios_padrao` de `dados/estruturas/perfis/inicial_juizado_especial_civel.json`, ao lado de `citacao_reu` e `producao_provas`.
- **O que não muda:** a regra de `_pedidos`; o perfil dos embargos; as fichas. Acessório padrão pode aparecer ou faltar sem reprovar, mas, se estiver entre os pedidos da ficha, a falta dele continua reprovando.
- A lista de acessórios também vai na estrutura mandada ao redator, que passa a ver os dois nomes. O Anexo D da ARQUITETURA cita os acessórios novos.
- **Testes de aceite**, com os perfis lidos de `dados/`:
  1. manifestação com `ciencia` a mais passa (casos 4 e 5), e inicial com `inversao_onus` a mais passa (casos 10 a 12);
  2. `ciencia` ou `inversao_onus` na ficha e ausente da peça reprova como "pedido faltando";
  3. outro pedido a mais (por exemplo, `restituicao_em_dobro` na inicial) e pedido `outro` continuam reprovando nos dois tipos;
  4. o perfil dos embargos continua só com `acolhimento_embargos` e `intimacao_parte_contraria`;
  5. em `testes/dados/comparacao_exemplos.json`, a lista `pedidos_acessorios_padrao` da base ganha `inversao_onus`, e o exemplo `pedidos_07` passa de "reprova" para "passa", com a nota ajustada.

### a.4 Nomes falsos do detector de dado real

| Peça e versão | Achado | No texto | Classificação |
|---|---|---|---|
| Inicial v1 | "V e VI" | "nos termos dos arts. 291 e 292, V e VI, do Código de Processo Civil" | falsa: incisos |
| Inicial v3 | "GO Processo" | "COMARCA DE GOIÂNIA – GO", linha em branco, "Processo de identificador fictício…" | falsa: fim de um parágrafo e começo de outro |

- **Onde:** `fabrica/conferencia/dados_reais.py`, `SEQUENCIA` (30) e `_nomes` (262 a 291).
- **Mudança:** uma sequência de nome não atravessa linha em branco; sequência formada só por algarismos romanos não é nome.
- **Testes de aceite:** os dois textos da tabela, reescritos com dados falsos, não geram achado. Continuam gerando: "João Carlos da Silva" no meio da frase; o mesmo nome partido por uma quebra de linha simples; "Dr. Vitor Vidal"; "Banco Inventado"; "Construtora V e VI Ltda."; "Carlos VI de Almeida".

Fora das três regras, a inicial v3 também reprovou por `numero_processo`: a peça escreveu "Processo de identificador fictício SINT-2026-057752", que é o identificador da ficha. A regra não muda aqui; registrar no relatório se voltar a acontecer no próximo ensaio.

## Parte b — Defeitos da auditoria

Os números são os do relatório do 040; T1 é a decisão do responsável sobre o trecho compartilhado. A40 (pedido gravado devolvido sem comparar) é resolvido pelas correções de A16 e A25: `gravar_pedido` não muda de comportamento, e quem chama passa a tratar o pedido antigo.

### Graves

| Nº | Correção | Teste de aceite |
|---|---|---|
| A10 | Erro no meio do fluxo tem o mesmo destino de antes: tempo esgotado pausa sem reenviar e diz que o pedido pode ter sido cobrado; queda de conexão e sobrecarga seguem as novas tentativas de 30, 120 e 480 s e depois pausam. Tudo registrado em `ocorrencias` | `testes/apoio_api.py` passa a poder falhar em `get_final_message`; um teste para cada um dos três casos, com os erros que o SDK de fato levanta |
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

### Pequenos e anteriores ao ramo

- **A30:** erro de arquivo em qualquer rota vira resposta com mensagem. Teste: linha inválida em `variantes.jsonl`.
- **A31:** o formulário é lido só por `\n`. Teste: a versão correta com U+2028 volta igual.
- **A32:** cada liberação fica com a data da aprovação dela, tirada do evento.
- **A33:** a mensagem de `--cobrir-variantes` diz quando há variante aprovada depois e manda usar uma rodada nova.
- **A34:** o relatório da rodada mostra o motivo inteiro.
- **A35:** as trocas de variante e os motivos aparecem no relatório da rodada.
- **A36:** ARQUITETURA com o que falta (variantes, comandos, tarefas, módulos, a exceção de `coletar` e o que o 041 mudou nas seções 7.6 a 7.8); as frases sobre porta, na ARQUITETURA e no AGENTS §3, passam a dizer: "a fábrica não abre porta, salvo a página de revisão, só em 127.0.0.1 e só enquanto o comando `revisar --rodada` está aberto"; comentários vencidos do código acertados.
- **A41:** as seis chaves sem uso ficam no `config.toml`, porque documentam escolhas declaradas, com um comentário dizendo que o código não as lê.
- **A39:** resolvido na parte c, G1.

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

## Parte c — G1, G3 e G8

### G1. Leitura integral conferida por programa

- **Depois da chamada** ao modelo local (`fabrica/comum/modelo_local.py`, `conferir`): se os tokens lidos (`prompt_eval_count`) chegam a 95% de `num_ctx`, a resposta é "fora do formato", com ocorrência registrada. O 95% fica no `config.toml`.
- **Divisor:** `divisor_caracteres_por_token` passa de `int` para `float` em `ConfigModeloLocal`, e o valor passa de 3 para 2,7, com o `gemma3:27b`. Este item não espera a troca de modelo da parte e.
- **Usos a conferir:**
  - `modelo_local.py:259`: já arredonda para cima; o comentário "divididos por 3" muda;
  - `estruturas.py:64, 251, 264, 461`: a constante `DIVISOR` e o parâmetro passam a `float`;
  - `base.py:372`: só repassa;
  - `atualizacao.py:581-583`: `len(texto) // divisor + 1` com `float` devolve `float`. Passa a arredondar para cima e converter; `custo_previsto` continua devolvendo inteiro.
- **Medido em 2026-12-23, com 2,7:** o maior trecho da tabela de normas vai a 4.278 tokens (teto de 8.000), e o maior pedido local do `e01`, a 47% de `num_ctx`. Nada passa dos limites. O executor confere de novo.
- **Testes de aceite:** 94% passa e 95% vira "fora do formato", com ocorrência; `custo_previsto` devolve `int` com divisor 2,7; o config aceita 2,7; a preparação dos três tipos continua "ok".

### G3. O modelo aponta, o programa confere

- **Onde:** `fabrica/conferencia/extracao.py`, `EtapaExtracao.receber`; `instrucoes/extracao.md`.
- **Mudança:** os textos de nomes, documentos, valores, datas, comarca, juízo e pedidos da `Extracao` são procurados no rascunho em conferência, com a normalização do Anexo D (minúsculas, sem acento, espaços juntados, sem marcas do Markdown), sobre cópias. Texto não achado: "fora do formato", novo pedido, e a regra que já existe para duas falhas. O registro diz qual texto faltou.
- **Fora da conferência:** `pecas_anteriores`, que o modelo descreve com palavras próprias. `data_peca` também não entra: é data já convertida, sem texto.
- **Instrução:** exige o trecho copiado da peça, letra por letra, em cada `texto`, na comarca, no juízo e nos pedidos.
- **Risco a medir no ensaio:** mais pedidos repetidos. O relatório do 042 diz ao responsável onde ver a contagem.
- **Testes de aceite:** extração copiada passa; valor reescrito ("mil reais" onde a peça traz "R$ 1.000,00") é fora do formato; diferença de maiúsculas, acento, negrito ou quebra de linha passa; `pecas_anteriores` com palavras próprias passa; duas falhas seguem a regra existente.

### G8, item 1. Data e dono do catálogo

`CatalogoElementos` ganha `data` e `dono`, preenchidos por `elementos --importar` a partir de opções do comando. O `catalogo_v7.json` já aprovado não é reescrito: os campos são opcionais na leitura e obrigatórios em toda importação nova. **Teste:** importação sem data ou dono é recusada; o arquivo atual continua sendo lido.

### G8, item 3. Consolidação dos elementos novos

- Comando novo, `elementos --consolidar --versao <N>`, rodado só pelo responsável e fora de rodada (recusa com rodada congelada em andamento). Junta o catálogo em uso e os elementos novos aprovados do complemento num `dados/elementos/catalogo_v<N>.json` novo, com data e dono, e grava o mapa correspondente com as liberações. Não chama a API e não sobrescreve arquivo.
- O formato aceita a versão do arquivo, no lugar de `Literal["7"]`, em `CatalogoElementos`, `MapaTipos`, `ExemploElemento` e `ComplementoCatalogo`. O catálogo em uso é indicado no `config.toml`; exemplos gravados com a versão 7 continuam válidos.
- Elemento já consolidado não é somado de novo pelo complemento.
- **Testes de aceite:** consolidar com um elemento novo e uma liberação; o catálogo novo tem um elemento a mais, e os códigos não mudam; ler com o complemento antigo não duplica; versão que já existe é recusada; exemplo com versão 7 continua sendo oferecido.

## Parte d — G5, só o registro da origem

- `ExemploElemento` ganha o campo `origem`: `conferencia_ia` ou `responsavel`. Exemplo criado pela conferência ou pelo agente: `conferencia_ia`; pela versão correta do responsável: `responsavel`.
- Os exemplos já gravados não têm o campo e não são reescritos. O campo aceita ausência na leitura, e a ausência vale como "não registrada". Exemplo novo sem origem é recusado ao gravar.
- **A escolha dos exemplos não muda:** exemplo não revisado pelo responsável continua sendo oferecido.
- **Testes de aceite:** cada caminho de criação grava a origem certa; `escolher` devolve a mesma lista, na mesma ordem, com e sem o campo; exemplo antigo continua sendo lido.

## Parte e — Troca para o `gemma4:26b-mlx`

**Só executar se houver a conclusão de viabilidade do Project aprovando a troca; sem ela, pular e registrar.** O relatório do brief 039 não basta: ele traz a medição, sem veredito. A conclusão é escrita pela sessão do Project depois que o responsável rodar a medição.

Com a conclusão no disco:

- `config/config.toml`, seção `[modelo_local]`: `nome`, `etiqueta_completa` e `digest` com os valores da conclusão, e o divisor do G1 com o valor medido nesse modelo;
- ARQUITETURA e ESTADO_ATUAL com o nome novo;
- o executor não baixa, inicia nem descarrega modelo; `porteiro cabe gemma4:26b-mlx --porta 11434` é rodado pelo responsável antes do ensaio.

Sem ela, fica o `gemma3:27b` com o divisor 2,7.

**Teste de aceite:** o config novo é lido, e os testes do modelo local passam com o nome lido dele.

## Ordem de execução

Parte a; parte b, começando por A10 (atinge o ensaio) e A11; parte c; parte d; parte e. O gate é rodado ao fim de cada parte. A entrega é uma só.

## Recomendação de execução

Claude Opus 5.6, esforço alto: são cinco partes que tocam a conferência, a retomada e os formatos, e um afrouxamento errado nas regras da parte a deixaria passar erro de verdade.
