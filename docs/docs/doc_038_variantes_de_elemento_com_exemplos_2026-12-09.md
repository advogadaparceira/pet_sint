# Relatório do brief 038 — Variantes de elemento, com exemplos de cada uma na base

Brief: `docs/briefs/brief_038_variantes_de_elemento_com_exemplos_2026-12-09.md`. Ramo `base-032`. Nenhuma chamada à API. Nenhum arquivo de `saida/` foi lido ou alterado, e nenhum formulário de revisão foi tocado.

## O que mudou

1. **Variantes aprovadas.** `dados/elementos/variantes_aprovadas.json` tem o conteúdo exato do brief. Hoje só o C04 tem variantes: `C04-gerais` (poderes gerais do foro) e `C04-especiais` (poderes gerais e especiais). O programa usa estas variantes e também as que o responsável aprovar na página, gravadas em `saida/elementos/variantes.jsonl` (`fabrica/variantes.py`, `todas`).
2. **Na produção.** Para cada elemento com variantes do tipo de peça, o caso pede uma variante:
   - a ordem de escolha é: primeiro a que ainda não tem petição aprovada no tipo; depois a que tem menos; no empate, a primeira do arquivo;
   - a variante pedida fica gravada em `saida/base/<rodada>/<caso>_variantes.json` antes do primeiro pedido, e a versão 2 e a retomada pedem a mesma;
   - a ficha do pedido de redação leva `variantes_pedidas`, e as fichas dos elementos listam as variantes, com "Quando usar";
   - o banco só oferece exemplos da mesma variante;
   - o marcador fica assim: `<!-- elemento: C04 | variante: C04-gerais -->`.

   A conferência da marcação aponta três erros: elemento com variantes sem variante; variante que não existe para o elemento; variante num elemento sem variantes. Já a troca de variante com motivo (`trocas_de_variante`) não reprova a petição.
3. **Cobertura.** A tabela tem uma linha para cada combinação de elemento, variante e tipo de peça em que o elemento aparece, com o número de petições aprovadas. Aparece em dois lugares:
   - no relatório do `base`, na seção "## Cobertura das variantes", onde a combinação sem petição diz "0 — falta exemplo";
   - na página, numa caixa à direita.

   `base --rodada bNN --cobrir-variantes` monta um caso para cada combinação que falta e roda esses casos:
   - cada caso é cópia do caso aprovado do mesmo tipo que tem menos petições, com o id `<caso>-<variante>` (por exemplo, `B01-C04-especiais`) e a variante pedida;
   - antes de rodar, mostra quantos casos e o custo estimado, e pede confirmação;
   - os casos ficam em `saida/base/<rodada>/casos_cobertura.json`, fora de `dados/base/casos_base.json`, que não muda.
4. **Petições já feitas.** `elementos --classificar-variantes --rodada bNN` pede à IA a variante de cada parte de elemento com variantes que ainda não tem variante:
   - tarefa `classificar_variante`, Opus, esforço baixo, teto de 2000 tokens;
   - mostra o custo e pede confirmação;
   - a resposta vira o evento `variante_atribuida` no banco; o texto da petição não muda;
   - resposta com variante inválida gera um segundo pedido igual; se falhar de novo, a parte fica sem variante e o responsável escolhe na página.
5. **Na página.**
   - O cartão do trecho mostra "Variante: <nome>" e, quando o elemento tem variantes, o botão "Trocar variante". A troca vira o evento `variante_corrigida_pelo_responsavel`, sem API e sem mexer no formulário.
   - Todo cartão com elemento do catálogo tem "Este elemento tem tipos diferentes". O botão abre o campo "Quais tipos?" e o botão "Pedir proposta de variantes". O pedido do mesmo elemento ainda aberto não se repete.
   - `elementos --propor-variantes` pede à IA de 2 a 4 variantes por pedido (tarefa `propor_variantes`, Opus, esforço médio, teto de 6000 tokens). A validação é no filtro "Variantes a validar", com "Aprovar variantes", "Recusar", observação e desfazer, como nas sugestões de elemento.
   - O quadro "Mesmo trecho nas outras petições" mostra a variante de cada trecho e tem um filtro por variante.
6. **Correções e atualizações.**
   - A correção guarda a variante do trecho reprovado (`Correcao.variante`).
   - A classificação recebe as variantes do elemento e a do trecho, e pode responder alcance `variante`.
   - Com alcance `variante`, a regra do programa e a atualização pelo agente só olham trechos da mesma variante. Com alcance `elemento`, valem para todas as variantes.
   - A versão correta de um trecho só serve de modelo aos trechos da mesma variante.
   - A troca de trecho pelo agente mantém a variante no marcador.
7. **Instruções.**
   - `classificar_variante.md` e `propor_variantes.md` são novas, com os textos exatos do brief.
   - `base_redacao.md` ganhou o item 11 do brief; o antigo item 11 passou a 12.
   - `base_conferencia.md` pergunta se a variante combina com o caso e os pedidos.
   - `atualizar_trecho.md` ganhou a linha do brief.

Conferido no navegador, num ambiente de teste temporário com a API falsa (petições B01 e B02, nada de `saida/` real):
- a variante aparece no cartão;
- "Trocar variante" troca a variante, salva e recalcula a tabela de cobertura;
- "Pedir proposta de variantes" grava o pedido V0001, que aparece no filtro "Variantes a validar" como "Pedida — espera a proposta da IA".

## Como o responsável usa

Antes de cada comando abaixo, feche a página de revisão (`Ctrl+C` no Terminal onde ela roda): a página segura a trava de comandos da fábrica. Depois, abra de novo com `uv run python -m fabrica revisar --rodada b01`. É preciso reiniciá-la ao menos uma vez depois desta entrega, porque o servidor aberto roda o programa antigo.

1. Classificar as representações das petições já feitas: `uv run python -m fabrica elementos --classificar-variantes --rodada b01`. Mostra o custo (centavos) e pede confirmação.
2. Ver na página de revisão a tabela de cobertura: ela mostra qual variante ainda não tem exemplo em cada tipo de peça.
3. Gerar as petições que faltam para cobrir as variantes: `uv run python -m fabrica base --rodada b01 --cobrir-variantes`. Mostra quantas petições e o custo, e pede confirmação.
4. Nas próximas rodadas, o aplicativo já distribui as variantes entre os casos.
5. Quando perceber outro elemento com tipos diferentes, clique em "Este elemento tem tipos diferentes" no cartão e, depois, rode `uv run python -m fabrica elementos --propor-variantes` para a IA propor as variantes; valide na página.

## RELATÓRIO FINAL
- Brief executado: 038 — Variantes de elemento, com exemplos de cada uma na base.
- Arquivos criados:
  - `dados/elementos/variantes_aprovadas.json`
  - `fabrica/variantes.py`
  - `instrucoes/classificar_variante.md`
  - `instrucoes/propor_variantes.md`
  - `testes/test_variantes.py`
  - `docs/briefs/brief_038_variantes_de_elemento_com_exemplos_2026-12-09.md`
  - este relatório

  O brief na raiz do repositório foi posto no `.git/info/exclude`.
- Arquivos alterados (com resumo da mudança em uma linha cada):
  - `fabrica/comum/formatos.py`: modelos das variantes, ids de caso de cobertura, tarefas, eventos, alcance `variante`, `ExemploElemento.variante`, `Correcao.variante` e `RespostaBase.trocas_de_variante`.
  - `config/config.toml`: tarefas `classificar_variante` (opus, low, 2000) e `propor_variantes` (opus, medium, 6000).
  - `fabrica/elementos.py`: marcador com variante, `Parte.variante`, fichas com variantes, conferência da variante e banco por variante.
  - `fabrica/base.py`: variante pedida por caso, ficha da redação com `variantes_pedidas`, cobertura no relatório, casos de cobertura e `cobrir_variantes`.
  - `fabrica/revisao_trechos.py`: `Bloco.variante`, ids de caso de cobertura, classificação com a variante, `Correcao.variante` e alcance `variante` nas regras.
  - `fabrica/atualizacao.py`: o marcador mantém a variante, a versão nova guarda a variante, o alcance é por variante e o caso de cobertura é achado.
  - `fabrica/interface/servidor.py`: variante nos trechos e nos parecidos; rotas `/api/variantes`, `/api/variante`, `/api/variantes/pedir` e `/api/variantes/validar`.
  - `fabrica/interface/revisao.html`: variante e "Trocar variante" no cartão, pedido de variantes, filtro "Variantes a validar", caixa de cobertura e filtro por variante nos parecidos.
  - `fabrica/__main__.py`: `base --cobrir-variantes`, `elementos --classificar-variantes --rodada bNN` e `elementos --propor-variantes`, com custo e confirmação.
  - `instrucoes/base_redacao.md`: item 11 do brief (o antigo 11 passou a 12).
  - `instrucoes/base_conferencia.md`: pergunta sobre a variante no item dos elementos.
  - `instrucoes/atualizar_trecho.md`: linha da variante.
  - `instrucoes/classificar_correcao.md`: alcance `variante` (pendência 1).
  - `testes/test_base.py`: a API falsa marca a variante pedida e responde às tarefas novas (pendência 2).
  - `testes/test_elementos.py`: dois valores esperados com o marcador da variante.
  - `docs/ARQUITETURA.md`: versão 17.
  - `ESTADO_ATUAL_pet_sint.md`: decisões 1 a 5, linha do 038, contagens do gate, do mypy e das instruções.
  - `CONTEXT_pet_sint.md`: linha do 038.
  - `LEIA-ME.md`: os três comandos.
- Arquivos preservados literalmente na área afetada: catálogo v7, mapa de tipos, `dados/base/casos_base.json`, `fabrica/sugestao_elemento.py`, `testes/apoio_config.py`, os formulários de revisão e tudo em `saida/`.
- Testes rodados e resultado (com a saída colada):

  Os testes foram escritos antes do código. O vermelho foi conferido no código do último commit (`3924dff`) com os testes novos:

  ```
      from fabrica import elementos, revisao_trechos, variantes
  E   ImportError: cannot import name 'variantes' from 'fabrica'
  ERROR testes/test_variantes.py
  1 error in 0.96s
  ```

  Depois do código: `testes/test_variantes.py` deu `15 passed in 5.15s`. Quatro testes antigos falharam porque esperavam o marcador sem variante:
  - `test_caso_aprovado_na_primeira_versao` e `test_pedido_de_redacao_traz_as_partes`, em `test_base.py`;
  - `test_aprovada_grava_limpa_e_marcada` e `test_pedido_de_conferencia_traz_fichas_e_marcadores`, em `test_elementos.py`.

  O valor esperado deles passou a ser o marcador com `C04-gerais`.

  Gate (`scripts/verificar.sh`), na pasta do projeto:

  ```
  == ruff check
  All checks passed!
  == ruff format --check
  182 files already formatted
  == mypy fabrica
  Success: no issues found in 42 source files
  == pytest testes
  ...
  testes/test_variantes.py ...............                                 [100%]

  ======================= 1451 passed in 94.60s (0:01:34) ========================
  ```

  Gate numa cópia limpa, só com os arquivos do último commit, os alterados e os novos:

  ```
  == ruff check
  All checks passed!
  == ruff format --check
  182 files already formatted
  == mypy fabrica
  Success: no issues found in 42 source files
  ======================= 1451 passed in 83.24s (0:01:23) ========================
  ```
- Comandos executados:
  - `.venv/bin/pytest` (arquivos de teste isolados)
  - `scripts/verificar.sh`, na pasta e na cópia limpa
  - `node --check` no JavaScript da página
  - um servidor da página sobre um ambiente de teste temporário, com API falsa, aberto no Chrome e encerrado em seguida
  - `scripts/entregar.sh 038`
- Lista de arquivos para `git add` e texto do commit:

```
dados/elementos/variantes_aprovadas.json
fabrica/variantes.py
instrucoes/classificar_variante.md
instrucoes/propor_variantes.md
testes/test_variantes.py
fabrica/comum/formatos.py
config/config.toml
fabrica/elementos.py
fabrica/base.py
fabrica/revisao_trechos.py
fabrica/atualizacao.py
fabrica/interface/servidor.py
fabrica/interface/revisao.html
fabrica/__main__.py
instrucoes/base_redacao.md
instrucoes/base_conferencia.md
instrucoes/atualizar_trecho.md
instrucoes/classificar_correcao.md
testes/test_base.py
testes/test_elementos.py
docs/briefs/brief_038_variantes_de_elemento_com_exemplos_2026-12-09.md
docs/docs/doc_038_variantes_de_elemento_com_exemplos_2026-12-09.md
docs/ARQUITETURA.md
ESTADO_ATUAL_pet_sint.md
CONTEXT_pet_sint.md
LEIA-ME.md

Brief 038: variantes de elemento, com exemplos de cada uma na base
```

- Pendências e decisões que ficaram abertas:
  1. **`instrucoes/classificar_correcao.md` foi alterado fora da lista do brief.** A seção 6 pede correções de alcance `variante`, e a IA só escolhe esse alcance se a instrução o oferece. A mudança põe o alcance `variante` na frase que lista os alcances, com o caso em que vale (o motivo diz respeito só à variante do trecho). Se a classificação devolver `variante` num trecho sem variante, o programa grava `elemento`.
  2. **`testes/test_base.py` (do brief 032) foi alterado fora da lista**, que só permite os testes dos briefs 033 a 037. A API falsa de todos os testes fica nesse arquivo. Ela precisou marcar a variante pedida, como manda o item 11 novo da redação, e responder às duas tarefas novas.
  3. **Eventos e campos além dos nomeados:**
     - em `saida/elementos/variantes.jsonl` há o evento `pedida`, gravado pelo botão da página antes da proposta, e o `validacao_desfeita`, que o "desfazer" exige;
     - cada evento leva o campo `pedido`, com o nome do pedido que respondeu.
  4. **Valores padrão para os arquivos já gravados:** `ExemploElemento.variante`, `Correcao.variante` e `RespostaBase.trocas_de_variante` (lista vazia) têm valor padrão. Assim, os arquivos da `b01` continuam válidos sem serem reescritos.
  5. **O id de variante** é o código mais um hífen e só letras minúsculas e algarismos, como `C04-especiais`. A proposta da IA fora disso é fora do formato.
  6. **Casos de cobertura:**
     - o `casos_cobertura.json` é gravado uma vez por rodada, depois da confirmação, e a retomada roda os casos que ainda não têm desfecho;
     - combinações que faltarem depois disso (por exemplo, de uma variante aprovada mais tarde) são cobertas rodando o comando numa rodada nova (`--rodada b02`);
     - se nenhum caso aprovado tem o tipo da combinação, nenhum caso é montado e a tabela continua dizendo "falta exemplo".
  7. **Classificação que falha duas vezes** não é pedida de novo pelo comando: a parte fica "sem variante" no cartão, e o responsável escolhe em "Trocar variante".
  8. **"Este elemento tem tipos diferentes"** aparece em todo cartão de trecho com elemento do catálogo, também nos que já têm variantes, para pedir mais.
  9. **A página precisa ser reiniciada** para mostrar as variantes, porque o servidor aberto roda o programa antigo. Ela também segura a trava de comandos: feche-a antes de cada comando.
- Resumo, Doing, Backlog e Done do `docs/PLAN.md` atualizados: não. Desde o brief 030, o estado fica em `ESTADO_ATUAL_pet_sint.md` e `CONTEXT_pet_sint.md`, que foram atualizados.

## Recomendação de execução

Claude Opus. O brief mexe em sete módulos ligados entre si (produção, banco, revisão, atualização e página) e exige manter a compatibilidade com os arquivos já gravados.
