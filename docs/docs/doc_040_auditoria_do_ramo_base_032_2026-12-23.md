# Relatório do brief 040 — Auditoria do ramo base-032 contra o main

Data: 2026-12-23. Ramo `base-032`, commit `b398bce`, contra o `main` em `e049cfa` (26 commits, 56 arquivos, +21104/−24).

**Conclusão: integra depois de corrigir A1 a A9.** As correções estão no brief 041.

## 1. Como foi feito

- **Conta:** assinatura Max, conferida pelo responsável (`claude auth status`). A chave da API está na lista de chaves recusadas do Claude Code, e a sessão não a usa.
- **Revisão do conjunto:** `/code-review high --max-findings all --include-nits --include-pre-existing main...base-032`, sem `--fix`. Nesta máquina, o comando abre a skill pessoal `code-review`, e não a revisão embutida. Ela não tem essas opções: faz duas revisões independentes, uma contra as regras do projeto e outra contra os briefs. As opções foram passadas aos dois revisores como instrução: sem limite de achados, com os pequenos e os anteriores ao ramo.
- **Leitura por grupo:** os cinco grupos do brief. O JavaScript da página foi lido, mas não rodado em navegador.
- **Confirmação:** cada defeito da seção 2 foi seguido no código. Os marcados com **T** também foram reproduzidos por teste, com cliente falso da API e pasta temporária fora do repositório. As reproduções não ficaram no repositório; os testes de aceite estão nos briefs 041 e 042.
- **Limites respeitados:** nenhum arquivo existente foi alterado, nenhum comando da fábrica foi rodado e a página não foi aberta. `saida/` foi só lida: `saida/conferencias/e01_*` e, para classificar os casos do 042, também as fichas, os rascunhos, os pedidos e as respostas do `e01`. O brief citava só as conferências; sem a ficha e o texto da peça não dá para dizer se a reprovação foi certa.

Gate (`./scripts/verificar.sh`, código 0):

```
== ruff check
All checks passed!
== ruff format --check
184 files already formatted
== mypy fabrica
Success: no issues found in 42 source files
== pytest testes
============================= test session starts ==============================
platform darwin -- Python 3.12.14, pytest-9.2.0, pluggy-1.7.0
rootdir: /Users/sidarta48/github/pet_sint
configfile: pyproject.toml
plugins: anyio-4.16.0
collected 1451 items

testes/test_adaptacao_aos_padroes.py .........................           [  1%]
testes/test_ancora.py ..........................                         [  3%]
testes/test_api_claude.py ................................               [  5%]
testes/test_arquivos.py ..................                               [  6%]
testes/test_atualizacao.py ...........                                   [  7%]
testes/test_base.py .........................................            [ 10%]
testes/test_citacoes.py ................................................ [ 13%]
............                                                             [ 14%]
testes/test_comparacao.py .............................................. [ 17%]
..............................................                           [ 21%]
testes/test_conferencia_etapas.py ..............                         [ 21%]
testes/test_config.py .................................................. [ 25%]
........................................................................ [ 30%]
........................................................................ [ 35%]
........................................................................ [ 40%]
...................................................                      [ 43%]
testes/test_congelamento.py .................                            [ 45%]
testes/test_correcoes_antes_do_ensaio.py ....................            [ 46%]
testes/test_dados_reais.py ..........................................    [ 49%]
testes/test_decisao.py .................                                 [ 50%]
testes/test_elementos.py ................................                [ 52%]
testes/test_entrega.py .................................                 [ 54%]
testes/test_erros_opus.py .....................                          [ 56%]
testes/test_erros_programa.py ..............                             [ 57%]
testes/test_estado.py ........................................           [ 60%]
testes/test_estatistica.py ..........                                    [ 60%]
testes/test_fichas.py .............                                      [ 61%]
testes/test_ficticios.py ..........................                      [ 63%]
testes/test_formatos.py ................................................ [ 66%]
........................................................................ [ 71%]
........................................................................ [ 76%]
........................................................................ [ 81%]
.....                                                                    [ 82%]
testes/test_gasto.py ..............                                      [ 82%]
testes/test_integracao.py .......                                        [ 83%]
testes/test_interface.py ..................                              [ 84%]
testes/test_modelo_local.py ..........................                   [ 86%]
testes/test_publicacao.py ........                                       [ 87%]
testes/test_redacao.py ......                                            [ 87%]
testes/test_registro.py ...                                              [ 87%]
testes/test_regras.py .......................                            [ 89%]
testes/test_relatorios.py ...........................                    [ 91%]
testes/test_revisao.py .........                                         [ 91%]
testes/test_revisao_trechos.py .....................                     [ 93%]
testes/test_sugestao_elemento.py ....................                    [ 94%]
testes/test_teste_conferentes.py ..........                              [ 95%]
testes/test_travas.py .................................................. [ 98%]
....                                                                     [ 98%]
testes/test_variantes.py ...............                                 [100%]

======================= 1451 passed in 142.10s (0:02:22) =======================
```

Como nenhum teste falhou, o brief não pedia o gate na cópia só do git. O segundo revisor rodou-o assim mesmo numa cópia feita com `git archive`: 1451 passaram.

## 2. Defeitos por gravidade

Origem: "conjunto" é a revisão do conjunto; "grupo N", a leitura por grupo; "ambos", os dois.

### Impede a integração

| Nº | Arquivo | Linha | Como acontece | Condição | Origem |
|---|---|---|---|---|---|
| A1 **T** | `fabrica/revisao_trechos.py`; `fabrica/interface/servidor.py` | 706-709, 744-748; 81-120 | Trecho com a decisão mal escrita (`reprovado` no lugar de `reprovo`): quando o agente atualiza outra parte da petição, ou quando se clica no trecho na página, o motivo e a versão correta somem do formulário, sem aviso. Fica só a cópia em `.historico/` | 1 | ambos (grupo 2) |
| A2 **T** | `fabrica/revisao_trechos.py`; `fabrica/atualizacao.py` | 672-714; 781 | Há reprovação com motivo na `b02`, ainda não aplicada. Aplicar a `b01` faz o agente trocar esse trecho. O motivo e a versão correta saem do formulário e nunca são aplicados | 1 | ambos (grupo 2) |
| A3 **T** | `fabrica/revisao_trechos.py`; `fabrica/elementos.py` | 903-930; 570-589 | Trecho aprovado e aplicado, depois reprovado ou desfeito na página: a página confirma, mas "Aplicar" diz que não há nada novo. O trecho continua indo ao redator como "modelo aprovado pelo responsável" | 1 e 3 | ambos (grupos 1 e 2) |
| A4 **T** | `fabrica/elementos.py`; `fabrica/variantes.py` | 562-568; 409-435 | Variante trocada de A para B, de volta para A e outra vez para B: a terceira troca é descartada por ser igual à primeira. A página diz "Variante trocada", mas vale A | 1 | ambos (grupo 1) |
| A5 **T** | `fabrica/base.py` | 404-430 | O comando `base` para por pausa ou corte, e o responsável reprova um trecho que estava na lista de exemplos. Na retomada, o trecho reprovado vai ao redator, no pedido já gravado ou no da versão 2 | 3 | ambos (grupo 1) |
| A6 **T** | `fabrica/atualizacao.py` | 692-707 | A atualização para depois da resposta do agente, e o responsável escreve a versão correta do mesmo trecho. A retomada usa a resposta antiga e troca o texto literal do responsável por um escrito sem lê-lo. A versão dele fica guardada e o trecho volta a "a revisar", mas nenhum pedido mostrou o texto dele ao agente | 1 | ambos (grupo 2) |
| A7 **T** | `fabrica/interface/servidor.py`; `fabrica/revisao_trechos.py` | 374-520, 557; 717-772 | Duas decisões gravadas no mesmo instante: a segunda apaga a primeira, e as duas respondem "salvo". A janela é de poucos milésimos de segundo, rara com uma aba só. Com duas abas, a que ficou aberta com o texto antigo sobrescreve o novo | 1 | ambos (grupo 3) |
| A8 | `fabrica/interface/revisao.html` | 788 | Texto recusado ao salvar fica no campo como "Alterações não salvas". O fim da aplicação limpa todos os campos, e o texto não está em nenhum arquivo | 1 | ambos (grupo 3) |
| A9 **T** | `fabrica/variantes.py`; `fabrica/interface/revisao.html` | 481-487; 438-448 | Segundo pedido de "Este elemento tem tipos diferentes" para o mesmo elemento: a página diz "Pedido V0001 gravado", mas o texto novo é descartado | 1 | conjunto |

Condição 2 (gasto sem controle): nenhum caso. Todo pedido passa por `gasto.py`, as repetições têm teto e recarregar a página não envia nada. O A11 trata da confirmação que falta no servidor.

Condição 4 (testes): 1451 passando.

### Grave

| Nº | Arquivo | Linha | Como acontece | Origem |
|---|---|---|---|---|
| A10 **T** | `fabrica/comum/api_claude.py` | 43-48, 197-214, 279-292 | O envio passou a ser por fluxo (streaming). Queda ou tempo esgotado no meio da resposta sai como erro cru, e sobrecarga no meio vira "a API recusou o pedido". Não há pausa registrada nem nova tentativa (ARQUITETURA §7.1 e 5.12.3). **Atinge também a esteira do ensaio**, que no `main` envia sem fluxo | conjunto; confirmado no grupo 3 |
| A11 **T** | `fabrica/interface/servidor.py` | 557-589, 641-653 | `/api/aplicar` gasta sem estimativa confirmada no servidor, e nenhuma rota confere de onde vem o pedido. Com a página aberta, outro site aberto no navegador pode gravar decisão e mandar aplicar. O corte de gasto continua valendo (AGENTS §4 e §8; brief 036) | ambos (grupo 3) |
| A12 **T** | `fabrica/atualizacao.py` | 167-172, 275-276, 765-782 | Interrupção no meio da gravação de uma versão: toda aplicação seguinte falha com "já existe; nunca se sobrescreve". Interrupção logo depois: o formulário fica na versão velha, e a retomada não o corrige. Se o responsável mudar a versão correta antes de retomar, o banco fica com o texto antigo | ambos (grupo 2) |
| A13 **T** | `fabrica/interface/revisao.html`; `servidor.py` | 745; 574-578 | Depois de uma pausa, a página manda clicar de novo em "Aplicar revisão", mas responde "Nada novo para aplicar". Só o Terminal retoma | ambos (grupo 3) |
| A14 **T** | `fabrica/revisao_trechos.py`; `fabrica/atualizacao.py` | 1109, 265, 424; 154 | O elemento validado pelo responsável (brief 037) não vale na correção, que é gravada como "sem elemento". Também se perde quando o trecho é trocado, e o trecho entra na fila de uma sugestão nova, paga | ambos (grupo 2) |
| A15 **T** | `fabrica/revisao_trechos.py` | 157-196, 234, 309-324 | Correção que vale só para uma variante: a pergunta e a orientação vão também para petições de outra variante; a regra não acha o erro em petição classificada depois; trecho aprovado de outra variante rebaixa a regra (brief 038) | ambos (grupos 1 e 2) |
| A16 **T** | `fabrica/revisao_trechos.py` | 1021-1022 | A classificação para por pausa, e o responsável reescreve o motivo. A correção guarda o motivo novo com a regra tirada do antigo | ambos (grupo 2) |
| A17 **T** | `fabrica/base.py` | 1060-1064, 1220, 1228-1231 | `--refazer` ignora, sem aviso, petição de cobertura de variante. Numa rodada em que o caso já rodou, usa o resultado antigo e tira a petição da lista sem refazê-la (brief 035, seção 6) | ambos (grupo 1) |
| A18 **T** | `fabrica/revisao_trechos.py` | 1254-1328 | `resultado_da_revisao.md` é reescrito a cada aplicação. A retomada omite o que foi aplicado antes da parada, e aplicar sem nada novo apaga o resultado anterior (brief 035, seção 3) | ambos (grupo 2) |
| A19 **T** | `fabrica/sugestao_elemento.py` | 499-507, 740-749 | Trecho agrupado numa sugestão já aprovada nunca é ligado ao elemento. Interrupção no meio de uma aprovação deixa-a pela metade, e aprovar de novo não faz nada (brief 037) | ambos (grupo 2) |
| A20 **T** | `fabrica/variantes.py`; `fabrica/sugestao_elemento.py` | 296-315, 519-538; 360-381 | Pausa no segundo pedido conta como falha: a classificação não é retomada, e a proposta e a sugestão viram pedido novo, pago. Variante de aprovação desfeita fica no trecho e nunca é reclassificada (brief 038, seção 5) | ambos (grupo 1) |
| A21 **T** | `fabrica/atualizacao.py` | 669-707 | O agente não consegue atualizar um trecho já aprovado. O brief 036 manda ficar "a revisar pelo responsável", mas o formulário continua com "aprovo" | conjunto |
| A22 | `fabrica/elementos.py`; `sugestao_elemento.py`; `base.py` | 276, 309; 326; 455 | Texto de instrução a modelo dentro do código ("marque a usada", "não marcar", "não repita", "cada uma é um item"). O "marque a usada" vai também a tarefas que não marcam nada (AGENTS §4) | ambos (grupo 4) |
| A23 | `fabrica/base.py`; `elementos.py`; `revisao_trechos.py`; `variantes.py`; `servidor.py` | 112-114; 69-70; 96; 70, 547; 33 | Quantidades e limites escritos no código, e não no `config.toml` (AGENTS §3). Os valores são os dos briefs | ambos (grupo 4) |
| A24 | `fabrica/sugestao_elemento.py`; `revisao_trechos.py` | 219-230; 869 | `saida/elementos/complemento.json` é lido e regravado fora de `arquivos.py` (a regravação está declarada na ARQUITETURA; o desvio, não). O LEIA-ME gerado traz o caminho fixo `~/github/pet_sint` (AGENTS §3 e §4) | ambos (grupo 2) |

### Médio

| Nº | Arquivo | Linha | Como acontece | Origem |
|---|---|---|---|---|
| A25 **T** | `fabrica/base.py` | 504-512, 586-593 | Pergunta nova ao conferente criada entre a parada e a retomada: a resposta ao pedido antigo conta como fora do formato, e uma petição boa é descartada depois de dois pedidos pagos. Declarado no relatório do 035 (pendência 9), sem tratamento | ambos (grupo 1) |
| A26 **T** | `fabrica/atualizacao.py` | 242-248 | Se o texto novo do agente ainda tem o erro que motivou a correção, é aceito como "atualizado", porque o erro já existia antes. Só depois a petição vai para "a refazer". Declarado no relatório do 036 (pendência 7) | conjunto |
| A27 **T** | `fabrica/atualizacao.py`; `revisao_trechos.py`; `base.py` | 586-605; 1209-1250; 1148-1166 | A estimativa mostrada como "pessimista" não conta segundos pedidos nem regra que alcança outros elementos. Num teste contou 1 trecho, e o agente olhou 9; noutro contou 3 chamadas, e saíram 8. O corte continua valendo | ambos (grupo 2) |
| A28 | `fabrica/__main__.py`; `fabrica/estado.py` | 136; 547 | O alerta de US$ 30 só aparece no `avancar`. `base`, `revisao`, `elementos` e a página gastam sem mostrá-lo (ARQUITETURA 5.12.5) | conjunto |
| A29 | `fabrica/revisao_trechos.py` | 329-339 | Petição consertada pelo agente ou pela versão correta continua na lista "a refazer"; `--refazer` paga por ela sem precisar | grupo 2 |

### Pequeno

| Nº | Arquivo | Linha | Como acontece | Origem |
|---|---|---|---|---|
| A30 **T** | `fabrica/interface/servidor.py` | 637-639, 652 | Arquivo de `saida/` com linha inválida derruba a conexão, sem mensagem na página | ambos (grupo 3) |
| A31 **T** | `fabrica/revisao_trechos.py` | 568, 835 | Quebras de linha especiais, como as que vêm do Word, são trocadas por quebra comum na versão correta | ambos (grupo 2) |
| A32 **T** | `fabrica/sugestao_elemento.py` | 184-213 | Cada aprovação regrava a data de todas as anteriores | ambos (grupo 2) |
| A33 **T** | `fabrica/base.py` | 1184-1192 | Variante aprovada depois da primeira cobertura não é coberta na mesma rodada, e a mensagem não diz isso. O limite está declarado no relatório do 038; o defeito é a mensagem | grupo 1 |
| A34 | `fabrica/base.py` | 938-947 | Motivo de `--reprovar` com mais de uma linha aparece cortado na primeira no relatório da rodada | conjunto |
| A35 | `fabrica/comum/formatos.py` | 1394 | `trocas_de_variante` é pedido ao redator e nunca é lido: troca de variante sem motivo passa sem registro | conjunto |
| A36 | `docs/ARQUITETURA.md`; `AGENTS_pet_sint.md`; `ESTADO_ATUAL_pet_sint.md`; comentários do código | — | ARQUITETURA sem as variantes, sem os comandos novos e com a exceção de `coletar` só para dois módulos (`atualizacao.py`, `sugestao_elemento.py` e `variantes.py` também o chamam). AGENTS §3 diz que a fábrica não abre porta; o brief 036 autorizou o servidor, que escuta só em `127.0.0.1`. ESTADO com data de 03/12 e medições de 09/12. Comentários vencidos em `revisao_trechos.py:24`, `elementos.py:3` e `api_claude.py:6` | ambos |
| A37 | vários | — | Código repetido (o laço de primeiro e segundo pedido está escrito cinco vezes) e nomes internos usados entre módulos. Sem erro de resultado; sem correção proposta (AGENTS §4) | conjunto |

### Anterior ao ramo

| Nº | Gravidade | Arquivo | Linha | Como acontece | Origem |
|---|---|---|---|---|---|
| A38 | Grave | `fabrica/conferencia/regras.py`; `dados_reais.py`; `fabrica/comum/normalizacao.py` | 231, 257-291; 30, 262-291; 112-120 | Reprovações por diferença só de forma, que o Anexo D proíbe, e nomes falsos ("V e VI", "GO Processo"). Os casos do `e01` estão no brief 042, parte a | grupo 4 |
| A39 | Médio | `fabrica/comum/modelo_local.py`; `config/config.toml` | 257-259; 124 | O divisor 3 é chamado de pessimista, mas as petições iniciais do `e01` deram 2,85 a 2,89 caracteres por token (item G1) | grupo 4 |
| A40 | Médio | `fabrica/comum/api_claude.py` | 157-160 | Pedido já gravado com o mesmo nome é devolvido sem comparar o conteúdo. É a causa comum de A6, A16 e A25 | ambos (grupo 3) |
| A41 | Pequeno | `config/config.toml` | — | Seis chaves que nenhum código usa: `copias_programa_por_peca_boa`, `faixa_media_de`, `faixa_media_ate`, `salario_minimo_norma`, `salario_minimo_data_conferencia`, `confianca` | grupo 4 |

## 3. Testes que faltam

Nenhum teste chama cliente real nem grava fora de pasta temporária (`testes/conftest.py` bloqueia a rede). Faltam:

- ligados às quatro condições: A1 a A9, todos sem teste hoje. Os testes estão no brief 041;
- decisão pendente numa rodada enquanto outra é aplicada;
- interrupção entre duas gravações, em versão, validação de sugestão e formulário;
- retomada depois de o responsável mudar alguma coisa (motivo, versão, correção nova);
- erro no meio do fluxo da API: o cliente falso só falha antes de começar;
- pedidos simultâneos à página, origem do pedido e aplicação sem estimativa;
- `--refazer` com petição de cobertura e em rodada já usada;
- correção de alcance "variante" na redação e na conferência (só a atualização tem teste);
- o JavaScript da página, conferido só pela leitura do texto do arquivo.

## 4. Descartados

| Achado | Motivo |
|---|---|
| Gasto disparado por outro site, sem confirmação, como impeditivo | Não é nenhum dos três casos da condição 2: passa por `gasto.py` e respeita o corte. Ficou como A11, grave |
| Versão gravada pela metade como impeditivo | A revisão não se perde: o texto continua no formulário. Ficou como A12, grave |
| `campos_fora` não procura nomes de pessoas | É o desenho do brief 032 (ARQUITETURA 7.5): nome é conferido pelo item `campos_padrao` do Opus |
| Formulários sem a marca "DOCUMENTO SINTÉTICO — FICTÍCIO" | Formato definido no brief 035; é folha de trabalho do responsável, e não peça publicada |
| Servidor local contra "não abre porta" | Há decisão escrita no brief 036. Fica só o texto desatualizado (A36) |
| Gravação direta em `peticoes_para_aprovar/` e na importação do catálogo | Exceções declaradas na ARQUITETURA 7.6 e 7.7 |
| Decisões guardadas em Markdown | Declarado na ARQUITETURA 7.7 |
| Texto digitado durante a aplicação se perde | Não se confirmou: a janela de andamento cobre os campos. O caso real é o A8 |
| Mesmo exemplo em duas partes da mesma petição | Não reproduzido; depende de o redator usar o mesmo exemplo, sem mudança, duas vezes |
| Trecho aprovado numa petição sai do banco quando só a cópia dele em outra é trocada | Acontece, mas é a leitura literal do brief 036 ("o antigo sai"). Vai para as pendências |
| Desfazer pelo botão próprio | Permitido (brief 036 e esclarecimento do responsável); o texto escrito fica no formulário |

## 5. Conclusão

**Integra depois de corrigir A1, A2, A3, A4, A5, A6, A7, A8 e A9.**

As nove correções cabem em arquivos do ramo e não mudam decisão do responsável. Dois pontos para ele conferir no brief 041 antes de mandar executar:

- **A3:** o relatório do 035 registrou, como decisão do executor, que decisão mudada depois de aplicada não vale. O 041 troca isso: decisão diferente passa a valer. O brief 035 só diz que decisão já aplicada não se aplica de novo, o que continua.
- **A5:** o brief 033 manda a versão 2 receber os mesmos exemplos. O 041 abre uma exceção para os trechos reprovados, substituídos ou com erro de correção.

## RELATÓRIO FINAL

- Brief executado: 040, auditoria do ramo `base-032` contra o `main`.
- Arquivos criados: este relatório; `docs/briefs/brief_041_correcoes_para_integrar_base_032_2026-12-23.md`; `docs/briefs/brief_042_regras_de_comparacao_e_defeitos_da_auditoria_2026-12-23.md`. O brief 040, já gravado, entra no manifesto.
- Arquivos alterados (com resumo da mudança em uma linha cada): nenhum.
- Arquivos preservados literalmente na área afetada: todo o código, `dados/`, `instrucoes/`, `config/`, `saida/` e os documentos existentes.
- Testes rodados e resultado (com a saída colada): `scripts/verificar.sh`, código 0, 1451 passaram; saída na seção 1. As reproduções rodaram em pasta temporária, fora do repositório.
- Comandos executados: `scripts/verificar.sh`; `git log`, `git diff`, `git status`, `git show`; leituras; `pytest` das reproduções em pasta temporária; `scripts/entregar.sh 040`.
- Lista de arquivos para `git add` e texto do commit:

```
docs/briefs/brief_040_auditoria_do_ramo_base_032_2026-12-23.md
docs/briefs/brief_041_correcoes_para_integrar_base_032_2026-12-23.md
docs/briefs/brief_042_regras_de_comparacao_e_defeitos_da_auditoria_2026-12-23.md
docs/docs/doc_040_auditoria_do_ramo_base_032_2026-12-23.md

Brief 040: auditoria do ramo base-032, com os briefs 041 e 042

Conclusão: integra depois de corrigir A1 a A9 (brief 041). Os demais defeitos
e as regras de comparação de forma ficam no brief 042.

Co-Authored-By: Claude Code <noreply@anthropic.com>
```

- Pendências e decisões que ficaram abertas:
  1. **Pedidos acessórios (decidir antes de executar o 042).** O redator pediu "ciência" em duas das três versões da manifestação do `e01` e "inversão do ônus da prova" nas três da inicial. Nenhum dos dois está na ficha nem entre os acessórios aceitos. Sem decisão, essas peças continuam reprovando no próximo ensaio, mesmo com as regras de forma corrigidas. O responsável escolhe: aceitar como acessório padrão, pôr na ficha, ou continuar reprovando.
  2. **Trecho compartilhado:** quando só a cópia de um trecho aprovado é trocada em outra petição, o original deve continuar no banco como modelo?
  3. **Dois pontos do 041** (A3 e A5), descritos na seção 5.
  4. **Leitura além de `saida/conferencias/`:** fichas, rascunhos, pedidos e respostas do `e01`, só para leitura, como dito na seção 1.
- Resumo, Doing, Backlog e Done do `docs/PLAN.md` atualizados: não: brief de auditoria; o estado muda no 041.
