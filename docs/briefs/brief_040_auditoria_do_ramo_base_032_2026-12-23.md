# Brief 040 — Auditoria do ramo base-032 contra o main

- Fase: base de petições-modelo, fecho dos briefs 032 a 038, antes da integração ao `main`. O 039 está reservado (medição do `gemma4:26b-mlx`) e não é pré-requisito deste.
- Objetivo: dizer se o ramo `base-032` pode ser integrado ao `main`, com cada defeito confirmado no código, e deixar escritos os briefs 041 (correções que impedem a integração) e 042 (o resto, depois da integração e antes do próximo ensaio).
- Quem executa: o Claude Code com Opus 5.6, esforço alto, no ramo `base-032`, no Mac do responsável.
- Seções a ler: `ESTADO_ATUAL_pet_sint.md` inteiro; `docs/ARQUITETURA.md` §2, §5.12 e as seções acrescentadas pelos briefs 032 a 038; os briefs 032, 033, 035, 036, 037 e 038 e os relatórios deles em `docs/docs/`; `AGENTS_pet_sint.md` §3, §4 e §8 (são o padrão contra o qual o código é lido).
- Arquivos que pode criar: o relatório `docs/docs/doc_040_auditoria_do_ramo_base_032_2026-12-23.md`; `docs/briefs/brief_041_correcoes_para_integrar_base_032_2026-12-23.md`; `docs/briefs/brief_042_<slug>_2026-12-23.md`. Este brief, já gravado em `docs/briefs/`, entra no manifesto.
- Arquivos que pode alterar: nenhum.
- Arquivos que não pode tocar: todo o código (`fabrica/`, `testes/`, `scripts/`), `dados/`, `instrucoes/`, `config/`, `saida/`, `pyproject.toml`, `uv.lock`, os documentos existentes e qualquer outro repositório.
- Teste de aceite: não há; não há código novo. O gate é rodado só para saber se os testes passam (critério de integração 4, abaixo).
- Critério de conclusão: relatório com o RELATÓRIO FINAL completo, os briefs 041 e 042 gravados e a entrega por `scripts/entregar.sh 040`, no ramo `base-032`. Não integrar.
- Fora do escopo: corrigir qualquer defeito; rodar comando da fábrica; integrar o ramo; abrir pedido de integração.
- Depende de: 038.

---

## 1. Antes de começar

1. Abrir o Claude Code com `env -u ANTHROPIC_API_KEY claude` e conferir em `/status` que a conta em uso é a assinatura, e não a chave da API. Se não for, parar e avisar o responsável.
2. Conferir que o ramo é `base-032` e que `git status` está limpo, salvo este brief.
3. Proibido rodar comando da fábrica que chame a API da Claude ou o modelo local (`fichas`, `avancar`, `ensaio`, `erros`, `testar`, `base`, `atualizar`, `sugerir` e afins) e abrir a página de revisão contra `saida/`.
4. `saida/` só pode ser lida, e só na seção 7, parte a. Nada é copiado, movido nem gravado lá.

## 2. Revisão do conjunto

Rodar, sem `--fix`:

```
/code-review high --max-findings all --include-nits --include-pre-existing main...base-032
```

Guardar a lista que sair. Ela é ponto de partida, não resultado: nenhum achado entra no relatório sem a confirmação da seção 4.

## 3. Leitura por grupo

Depois da revisão do conjunto, uma leitura própria de cada grupo, com o diff `main...base-032` e o código inteiro dos arquivos do grupo. Em cada grupo, procurar em especial as quatro condições que impedem a integração (seção 4).

1. **Base, elementos, variantes e formatos:** `fabrica/base.py`, `fabrica/elementos.py`, `fabrica/variantes.py`, `fabrica/comum/formatos.py`. Conferir: escolha de exemplos (trecho reprovado, substituído ou de outra variante não pode ser oferecido ao redator), gravação só por temporário e renomeação, nada sobrescrito em `saida/`, `extra="forbid"` e modo estrito em todo formato novo, campos novos com valor padrão onde arquivos antigos precisam continuar válidos.
2. **Revisão por trechos, atualização e sugestão de elemento:** `fabrica/revisao_trechos.py`, `fabrica/atualizacao.py`, `fabrica/sugestao_elemento.py`. Conferir: resposta do responsável gravada uma vez e nunca alterada depois de confirmada; retomada que relê as respostas gravadas; correção de uma variante que não atinge as outras; a propagação de correção pode atualizar trecho já aprovado pelo responsável (brief 036, seção 3), desde que a versão anterior continue guardada e o trecho volte a "a revisar", marcado "atualizado pelo agente"; só é defeito se faltar uma dessas condições; todo pedido à API passando pelo controle de gasto.
3. **Interface, `__main__` e `api_claude`:** `fabrica/interface/servidor.py`, `fabrica/interface/revisao.html`, `fabrica/__main__.py`, `fabrica/comum/api_claude.py`. Conferir: o servidor escuta só em `127.0.0.1` (a regra da fábrica é não abrir porta: registrar como achado se a página contraria AGENTS §3 sem decisão escrita num brief); envio duplo, clique repetido ou recarga que grave a mesma revisão duas vezes ou apague a anterior; ação da página que dispare chamada à API sem passar por `gasto.py`; parâmetros proibidos em `api_claude.py` (AGENTS §3); a chave da API fora de arquivo e de log.
4. **Instruções, configuração e dados, contra o código que os usa:** `instrucoes/*.md` novos e alterados, `config/config.toml`, `dados/base/`, `dados/elementos/`. Conferir: cada chave do `config.toml` usada pelo código existe e vice-versa; cada instrução é lida por um módulo e nenhum texto de instrução está embutido no código; esquema pedido na instrução bate com o formato Pydantic; códigos de elemento e variantes dos dados existem no catálogo v7; rótulos de tipo de peça iguais aos da lista consolidada.
5. **Testes, o que não está coberto:** `testes/` do diff. Listar os caminhos dos grupos 1 a 3 sem teste, sobretudo os ligados às quatro condições da seção 4, e os testes que chamam cliente real ou gravam fora de pasta temporária.

Rodar também `scripts/verificar.sh` e colar a saída no relatório. Se houver teste falhando, rodar o gate também numa cópia só com os arquivos rastreados pelo git (`git worktree` numa pasta temporária fora do repositório, removida no fim), para separar falha do ramo de falha de arquivo local.

## 4. Confirmação e gravidade

Cada defeito só entra no relatório depois de confirmado no código: o executor abre o arquivo, segue o caminho de execução e escreve como o defeito acontece (entrada, estado e resultado errado). Achado que não se confirma vai para uma lista à parte, "descartados", com o motivo em uma linha.

Gravidades:

- **Impede a integração:** só estas quatro condições.
  1. perder ou sobrescrever revisão do responsável;
  2. gastar API sem controle (pedido fora de `gasto.py`, repetição sem teto, envio a cada recarga da página);
  3. trecho reprovado voltar como modelo para o redator;
  4. testes falhando.
- **Grave:** contraria regra de AGENTS §3, §4 ou §8 ou um brief, sem cair nas quatro condições.
- **Médio:** resultado errado em caso possível, sem violar regra.
- **Pequeno:** estilo, nome, redundância, comentário errado.
- **Anterior ao ramo:** existia no `main`; vai separado, com a mesma escala.

## 5. Relatório

`docs/docs/doc_040_auditoria_do_ramo_base_032_2026-12-23.md`, nesta ordem:

1. Como foi feito: conta em uso (assinatura), comando da revisão, grupos lidos, saída do gate.
2. Defeitos por gravidade, um por linha de tabela: número (A1, A2…), gravidade, arquivo, linha, como acontece, origem (revisão do conjunto, grupo N ou ambos).
3. Testes que faltam (grupo 5).
4. Descartados.
5. Conclusão, uma só destas três: "integra", "integra depois de corrigir A…" (lista dos números) ou "não integra" (com o motivo). "Integra depois de corrigir" só cabe se todos os impeditivos tiverem correção dentro dos arquivos do ramo, sem mudar decisão do responsável; se algum exigir decisão dele, "não integra" e a decisão vai para as pendências.
6. O RELATÓRIO FINAL de AGENTS §9. Em "Resumo, Doing, Backlog e Done", escrever "não: brief de auditoria; o estado muda no 041".

## 6. Brief 041

`docs/briefs/brief_041_correcoes_para_integrar_base_032_2026-12-23.md`, no modelo de `docs/briefs/_modelo.md`, no ramo `base-032`:

- só os defeitos "impede a integração", cada um com arquivo, linha, a correção pedida e o teste de aceite que falha hoje e passa depois;
- arquivos que pode alterar: só os desses defeitos e os testes deles, mais `ESTADO_ATUAL_pet_sint.md`;
- critério de conclusão: gate verde, também na cópia só com os arquivos do git; entrega por `scripts/entregar.sh 041`; não integrar (a integração é do responsável);
- se a conclusão for "integra", o 041 é escrito mesmo assim, dizendo que não há correção a fazer e que o ramo pode ser integrado.

## 7. Brief 042

`docs/briefs/brief_042_<slug>_2026-12-23.md`, no modelo, a partir do `main` já com o `base-032` integrado, antes do próximo ensaio. Partes, cada uma com arquivos, mudança e teste de aceite:

- **a) Regras de comparação de forma.**
  - Retirar da reprovação as diferenças só de forma em comarca, juízo e OAB (`fabrica/conferencia/regras.py`, `_comarca_juizo` e onde a OAB é comparada; normalização em `fabrica/comum/normalizacao.py`, rodada sobre cópia). Diferença de conteúdo continua reprovando.
  - Rever "pedido a mais" e "pedido faltando" (`_pedidos` em `regras.py`) com os casos do ensaio `e01`: o executor do 040 lê, sem alterar, os arquivos das versões v1, v2 e v3 das três peças em `saida/conferencias/e01_*` (o principal e os `_programas.json` de cada versão), e põe no 042 a lista dos casos que reprovaram por essas regras, cada um classificado como reprovação certa ou falsa.
  - Retirar as reprovações falsas do detector de nomes reais (`fabrica/conferencia/dados_reais.py`) vistas no `e01`, entre elas "V e VI" e "GO Processo". Nome real de verdade continua reprovando, com teste que prove isso.
  - Os casos viram teste de aceite com dados falsos em pasta temporária, não com os arquivos de `saida/`.
- **b) Os demais defeitos da auditoria:** grave, médio, pequeno e anteriores ao ramo, com o número de cada um no relatório. O que exigir decisão do responsável fica de fora, como pendência.
- **c) G1, G3 e G8 (itens 1 e 3)** de `~/github/referencias/propostas/evolucao_projetos/resposta_pet_sint_v2_2026-12-13.md`, §3:
  - G1: depois da chamada ao modelo local, tokens lidos a partir de 95% da janela tornam a resposta "fora do formato", registrada. O divisor passa a aceitar fração: `divisor_caracteres_por_token` é `int` em modo estrito em `formatos.py`; o 042 muda o tipo para `float` e confere os usos em `fabrica/comum/modelo_local.py`, `fabrica/estruturas.py`, `fabrica/base.py` e `fabrica/atualizacao.py` (`custo_previsto` continua devolvendo inteiro). Com o `gemma3:27b`, o divisor é 2,7. O G1 não espera a troca do modelo (parte e);
  - G3 sem peças anteriores: o campo `pecas_anteriores` da `Extracao` fica fora da conferência, porque o modelo o descreve com palavras próprias. Os demais textos da extração (nomes, documentos, valores, datas, comarca, juízo e pedidos) são procurados no rascunho em conferência; texto não achado vale como "fora do formato" e gera novo pedido, com a regra que já existe para duas falhas;
  - G8 item 1: data e dono no formato do catálogo e na importação;
  - G8 item 3: comando, rodado pelo responsável fora de rodada, que consolida os elementos novos aprovados num catálogo novo com versão em `dados/elementos/`; o formato passa a aceitar a versão do arquivo.
- **d) G5, só o registro da origem:** o exemplo ganha o campo `origem` (conferência por IA ou responsável). A escolha dos exemplos não muda: exemplo não revisado pelo responsável continua sendo oferecido. O item 1 do G5 (oferecer só o aprovado pelo responsável) fica fora.
- **e) Troca para o `gemma4:26b-mlx`:** a condição não é o relatório do brief 039, que não dá veredito. É a conclusão de viabilidade escrita pela sessão do Project depois que o responsável rodar a medição. O 042 traz a parte com a condição explícita na abertura: "só executar se houver a conclusão de viabilidade do Project aprovando a troca; sem ela, pular e registrar". Com a troca, o divisor do G1 passa ao valor medido no `gemma4:26b-mlx`; sem ela, fica o 2,7 da parte c.
- Arquivos que pode alterar, critério de conclusão (gate verde e entrega por `scripts/entregar.sh 042`) e "Depende de: 041, integração do `base-032` e, só na parte e, a conclusão de viabilidade do Project sobre a medição do 039".
- Lembrar no 042 que a mudança de código, instruções, dados e configuração exige ensaio novo antes da rodada (ARQUITETURA 5.12.1), rodado pelo responsável.

Os dois briefs terminam com `## Recomendação de execução`.

## 8. Entrega

Manifesto do relatório com só estes arquivos: este brief, o relatório, o brief 041 e o brief 042. São todos documentos: um commit só. `scripts/entregar.sh 040`.

Se o gate falhar, o `entregar.sh` recusa o commit. Nesse caso, deixar os quatro arquivos gravados sem commit, concluir pela condição 4 da seção 4 ("não integra" ou "integra depois de corrigir", conforme a seção 5) e avisar o responsável. Não contornar o script.

Resposta final da sessão: as três linhas de AGENTS §9; na terceira, a conclusão da auditoria e "integrar depois do 041" ou a decisão que cabe ao responsável.

## Recomendação de execução

Claude Opus 5.6, esforço alto: auditoria de 56 arquivos e cerca de 21 mil linhas, com confirmação de cada defeito no código e dois briefs que dependem do julgamento sobre o que impede a integração.
