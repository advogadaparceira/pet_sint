# Relatório do brief 037 — Sugestão de elemento validada pelo responsável

Data: 2026-12-03 · Ramo: `base-032` · Executor: Claude Code (Opus 5.5), no Mac do responsável.

## Como o senhor usa (em linguagem simples)

1. Para as petições já feitas, rode uma vez:

   ```
   uv run python -m fabrica elementos --sugerir --rodada b01
   ```

   Confira o custo mostrado e confirme. Antes, feche a página de revisão (`Ctrl+C` no Terminal dela): com ela aberta, a fábrica recusa outro comando.
2. Abra a página de revisão e clique em "Sugestões de elemento".
3. Aprove ou recuse cada sugestão. Ao recusar, escreva na observação o motivo, se quiser.
4. Nas próximas rodadas, as sugestões aparecem sozinhas na página.

## RELATÓRIO FINAL

- Brief executado: 037 — Trecho sem elemento: sugestão da IA, validada pelo responsável (`docs/briefs/brief_037_sugestao_de_elemento_validada_pelo_responsavel_2026-12-03.md`).
- Arquivos criados:
  - `fabrica/sugestao_elemento.py`: tem cinco partes.
    - O pedido `sugerir_elemento` e a conferência da resposta.
    - Código recusado vira `criar_novo`, e o código do elemento novo é o próximo livre da família, contando os pendentes.
    - Os eventos.
    - A validação: aprovar, recusar ou desfazer, e repetir a decisão não muda nada.
    - O complemento do catálogo, com cópia do anterior, e a ligação dos trechos, no banco e no formulário.
  - `instrucoes/sugerir_elemento.md`, com o texto exato do brief.
  - `testes/test_sugestao_elemento.py`, com os testes 1 a 11; o 4 roda em duas variações.
  - `docs/briefs/brief_037_sugestao_de_elemento_validada_pelo_responsavel_2026-12-03.md`.
  - Este relatório.
- Arquivos alterados (com resumo da mudança em uma linha cada):
  - `fabrica/comum/formatos.py`: tarefa `sugerir_elemento`; `FichaSugerida`, `ItemSugestao`, `RespostaSugestaoElemento`, `EventoSugestao`, `LiberacaoElemento`, `ElementoNovo`, `ComplementoCatalogo`; eventos do banco `elemento_atribuido` e `atribuicao_desfeita`.
  - `config/config.toml`: `[tarefas.sugerir_elemento]`, com opus, medium e 8000.
  - `fabrica/elementos.py`: `ler_catalogo_gravado` e `ler_mapa` somam o complemento aprovado; `Banco.atribuicoes` e `Banco.codigo_de` dão o código que vale para o trecho; a escolha de exemplos usa esse código.
  - `fabrica/base.py`: a sugestão na produção, depois de cada petição aprovada; a seção "Sugestões de elemento" no relatório da rodada; os exemplos oferecidos e o banco do pedido pelo código que vale.
  - `fabrica/revisao_trechos.py`: os blocos do formulário trazem o código atribuído; `renomear_trechos` troca só o título do trecho, com cópia em `.historico/`.
  - `fabrica/interface/servidor.py`: `GET /api/sugestoes` e `POST /api/sugestao`; as sugestões pendentes de cada petição; o código que vale nos trechos e nos parecidos.
  - `fabrica/interface/revisao.html`: o filtro "Sugestões de elemento (N)", a contagem na lista de petições e o cartão de sugestão. O cartão tem a ação em linguagem simples, a ficha completa, os trechos cobertos, a justificativa, a "Observação" e os botões "Aprovar sugestão" e "Recusar sugestão", além de "Desfazer…" com confirmação. O espaço do "Desfazer" fica sempre reservado, também nos cartões de trecho.
  - `fabrica/__main__.py`: `elementos --sugerir --rodada bNN`, com a estimativa e a confirmação no Terminal.
  - `fabrica/atualizacao.py`: o marcador da parte trocada pelo agente mantém o código original (`sem_codigo`). Está fora da lista do brief; ver a pendência 1.
  - `testes/test_base.py`: o cliente falso ganhou a fila `sugestoes`, com a resposta padrão "criar elemento novo".
  - `docs/ARQUITETURA.md` (versão 16, seção 7.9 e o comando na seção 8), `ESTADO_ATUAL_pet_sint.md` (versão 6 e as decisões 1 a 5), `CONTEXT_pet_sint.md` (a linha do 037) e `LEIA-ME.md` (o comando).
- Arquivos preservados literalmente na área afetada:
  - `dados/elementos/catalogo_v7.json`, `dados/elementos/mapa_tipos.json` e `docs/referencias/elementos_peticoes_catalogo_v7_2026-12-01.md`; o teste 10 confere os bytes do catálogo e do mapa;
  - `testes/conftest.py`, `.claude/`, `scripts/`, `docs/PLANO.md`, `docs/adr` e `fabrica/revisao.py`.

  Os formulários de revisão do responsável (`peticoes_para_aprovar/b01/`) e `saida/` não foram tocados.
- Testes rodados e resultado (com a saída colada):
  - Testes escritos antes do código, com o código ainda inexistente:

    ```
    ERROR testes/test_sugestao_elemento.py
    !!!!!!!!!!!!!!!!!!!! Interrupted: 1 error during collection !!!!!!!!!!!!!!!!!!!!
    ```
  - Depois do código: `28 passed` (`test_sugestao_elemento.py` e `test_interface.py`).
  - Gate (`scripts/verificar.sh`):

    ```
    All checks passed!
    176 files already formatted
    Success: no issues found in 41 source files
    ======================= 1410 passed in 177.60s (0:02:57) =======================
    ```
  - Gate numa cópia limpa (os arquivos do `git ls-files` mais os novos):

    ```
    All checks passed!
    81 files already formatted
    Success: no issues found in 41 source files
    1410 passed in 204.45s (0:03:24)
    ```
- Comandos executados:
  - `uv run pytest`, `uv run ruff`, `uv run mypy fabrica`, `scripts/verificar.sh`, o gate na cópia limpa e `scripts/entregar.sh 037`.
  - Conferência no navegador, numa cópia temporária do projeto (servidor na porta 8766), com uma sugestão de exemplo gravada só na cópia, sem API. O filtro mostrou o cartão. A aprovação trocou o título dos dois trechos (B01, trecho 19, e B03, trecho 13) e manteve a decisão "aprovo". O complemento ganhou a liberação e o elemento novo, e "Desfazer aprovação da sugestão", com a confirmação, voltou tudo ao que era. Os botões não mudam de lugar.
  - "No Mac": **não rodado**, como pedido. O executor parou antes de confirmar. O comando é `uv run python -m fabrica elementos --sugerir --rodada b01`. A rodada `b01` tem 2 trechos sem elemento, `sem_codigo_b01_B01_19` e `sem_codigo_b01_B03_13`: serão 2 chamadas, uma por petição.
- Lista de arquivos para `git add` e texto do commit:

  O da segunda correção de 2026-12-09 (página). A primeira entrega está nos commits `27fd8fa` e `5aa6ae4`; a correção de `mesma_sugestao`, nos commits `3107116` e `7e1db93`.

```
fabrica/interface/revisao.html
testes/test_interface.py
docs/docs/doc_037_sugestao_de_elemento_validada_pelo_responsavel_2026-12-03.md
docs/ARQUITETURA.md
ESTADO_ATUAL_pet_sint.md

Brief 037: seleção de texto nos cartões, botão Ver nas outras petições e situação por escrito com só as ações possíveis
```

- Pendências e decisões que ficaram abertas:
  1. **`fabrica/atualizacao.py` foi alterado fora da lista do brief.** Com o código validado valendo nos blocos, a troca de trecho pelo agente (brief 036) reescreveria o marcador `sem_codigo` com o código novo, e a conferência de estrutura recusaria a troca. A mudança são três linhas: o marcador mantém o código da parte.
  2. **A família do elemento novo.** O brief manda "o próximo número livre da família", mas a ficha da resposta não traz a família. A ficha ganhou o campo `familia` (C, D, E, G, H, I, J ou K), e o índice do catálogo no pedido é agrupado por família. A instrução da IA é a do brief, sem mudança; o campo aparece no formato da resposta.
  3. **Código recusado pelo programa vira `criar_novo` sem ficha**, com a recusa na justificativa, porque a IA não escreveu ficha. Essa sugestão não pode ser aprovada: a página diz "a IA não escreveu a ficha. Recuse para que ela sugira de novo". O código só é reservado quando há ficha.
  4. **O marcador na petição continua `sem_codigo`.** O código validado vale pelo banco (`elemento_atribuido`) e aparece no título do trecho no formulário; o texto da petição não muda. As regras do programa das correções, que leem os marcadores, continuam vendo `sem_codigo` nesses trechos.
  5. **O complemento é regravado** a cada validação, com a cópia do anterior em `saida/elementos/.historico/`. É uma exceção declarada à regra de não sobrescrever em `saida/`, como o `rodadas.json`.
  6. **Eventos e campos além dos nomeados:**
     - `validacao_desfeita` em `sugestoes.jsonl`, que o "desfazer" do brief exige;
     - `atribuicao_desfeita` no banco;
     - o campo `pedido` nos eventos, para a retomada sem pedir de novo;
     - o motivo do evento do banco traz o número da validação, porque o banco não grava duas vezes um evento igual.
  7. **Quando a IA erra na produção** (pausa ou corte durante a sugestão), o comando `base` para como numa coleta, e a retomada é por `elementos --sugerir`. O caso já tem desfecho e não é refeito.
  8. **Recusar uma sugestão aprovada** é permitido, como a troca de decisão do 036: os trechos voltam a ficar sem elemento.
  9. **A página do responsável, aberta no Terminal, segura a trava de comandos.** Para rodar `elementos --sugerir`, ela precisa ser fechada antes. Depois da entrega, ela precisa ser reiniciada para mostrar as sugestões, porque o servidor aberto roda o programa antigo.
- Resumo, Doing, Backlog e Done do `docs/PLAN.md` atualizados: não (desde o brief 030, o estado fica em `ESTADO_ATUAL_pet_sint.md` e `CONTEXT_pet_sint.md`, atualizados).

## Correção depois da rodada b01 (2026-12-09)

Decidida pelo responsável. Na rodada `b01`, a sugestão para o trecho `sem_codigo_b01_B03_13` foi recusada como "fora do formato" duas vezes. As duas respostas estavam certas: `acao` = `mesma_sugestao`, com o id `S0001` no campo `codigo` e um texto descritivo no campo `sugestao`. O brief não deixava claro em que campo vai o id.

Conferido só por leitura, sem alterar nada em `saida/`:
- `saida/respostas/b01_B03_sugestao_v1_sugerir_elemento_t1.json` e `_t2.json` estão com situação `ok`, `codigo` = `'S0001'` e, em `sugestao`, o texto "Manifestação de disposição para a conciliação no juizado esp…";
- a S0001 é do tipo `peticao_inicial_jec`, o mesmo da B03, e está pendente.

O que mudou:
1. **O id de `mesma_sugestao` vale em qualquer dos dois campos.** `_id_da_mesma` aceita o id (`S` mais 4 dígitos) do campo `sugestao` ou do `codigo`, o que tiver o padrão. É fora do formato quando nenhum dos dois tem o padrão ou quando os dois têm ids diferentes. A regra vale na conferência (`_aceita`) e no registro (`_registrar_resposta`). A resposta guardada não muda.
2. **`instrucoes/sugerir_elemento.md`, item 2:** agora diz "responda mesma_sugestao e ponha o id dela (por exemplo, S0001) no campo sugestao".
3. **A retomada relê as respostas gravadas antes de pedir de novo.** A nova função `reavaliar_gravadas` faz isso, sem chamar a API:
   - lê as respostas `ok` das versões de pedido de que nenhuma tentativa foi usada num evento, isto é, as recusadas como fora do formato;
   - vai na ordem da versão e da tentativa e registra a primeira que vale pela regra atual, com o nome desse pedido no evento.

   `elementos --sugerir` faz essa releitura em todas as petições da rodada antes da estimativa. Se depois dela não sobra nada a pedir, o comando não mostra estimativa nem pergunta nada. `sugerir_peticao`, também usada no `base`, faz a mesma releitura antes de gravar um pedido novo. Se o responsável responde "n" à estimativa depois de uma releitura que ligou trechos, o comando informa as sugestões ligadas em vez de "nada foi pedido".
4. **Testes, escritos antes do código:**
   - `test_mesma_sugestao_aceita_o_id_no_codigo_ou_na_sugestao` roda em três variações: id no `codigo` com texto na `sugestao`, id na `sugestao` e o mesmo id nos dois;
   - `test_mesma_sugestao_sem_id_ou_com_dois_ids_e_fora_do_formato` roda em quatro variações: texto sem id em cada campo, dois ids diferentes e código de elemento no lugar do id;
   - `test_retomada_reavalia_respostas_gravadas_sem_chamar_a_api` reproduz a B03. As duas respostas são gravadas e recusadas pela regra antiga, imitada no teste. A retomada liga o trecho à S0001 com o pedido `t1`, sem envio à API, sem pergunta e sem pedido novo.

Antes do código (as variações de fora do formato já passavam com a regra antiga, como deviam):

```
FAILED testes/test_sugestao_elemento.py::test_mesma_sugestao_aceita_o_id_no_codigo_ou_na_sugestao[S0001-Mesma fun\xe7\xe3o de requerer a cita\xe7\xe3o no novo endere\xe7o.]
FAILED testes/test_sugestao_elemento.py::test_retomada_reavalia_respostas_gravadas_sem_chamar_a_api
2 failed, 18 passed in 2.71s
```

Depois do código: `20 passed in 1.58s`. Gate (`scripts/verificar.sh`):

```
== ruff check
All checks passed!
== ruff format --check
177 files already formatted
== mypy fabrica
Success: no issues found in 41 source files
== pytest testes
======================= 1418 passed in 85.71s (0:01:25) ========================
```

Documentos: `docs/ARQUITETURA.md` §7.9, item 2, e `ESTADO_ATUAL_pet_sint.md` (a correção e a contagem do gate).

Comando para o responsável, com a página de revisão fechada, porque ela segura a trava de comandos: `uv run python -m fabrica elementos --sugerir --rodada b01`. A B03 deve aparecer como "B03: sugestão S0001" sem estimativa nem pergunta, se a B01 não tiver outro trecho pendente. Depois, reabra a página: a S0001 passa a cobrir os dois trechos.

Pendência: nenhuma nova. O ramo `base-032` não foi integrado à `main`.

## Correções da página de revisão (2026-12-09)

Decididas pelo responsável, para os cartões dos briefs 036 e 037. Só mudaram `fabrica/interface/revisao.html` e `testes/test_interface.py`. O servidor e os formulários não mudaram.

1. **Seleção de texto.**
   - **O defeito:** o clique no cartão abria o painel "Mesmo trecho nas outras petições" e redesenhava a página inteira. O clique que termina uma seleção, ou o primeiro clique de um duplo clique, refazia os cartões, e a seleção sumia.
   - **O clique no cartão:** com texto selecionado, não faz nada. Sem texto selecionado, abre o painel, como antes.
   - **O painel:** abri-lo agora redesenha só o painel e o destaque do cartão escolhido; os cartões não são refeitos, e a seleção continua. Um segundo clique no mesmo trecho não muda nada.
   - **O botão novo:** "Ver nas outras petições", embaixo do nome do elemento, faz o mesmo que o clique no cartão.
   - **Copiar:** nenhuma regra da página impede a seleção, nos campos, no texto, na justificativa e na ficha das sugestões. O cartão de sugestão não tem clique próprio.
2. **Situação e botões.**
   - **A situação por escrito** fica no alto de cada cartão: "A revisar", "Aprovado", "Reprovado" ou "Atualizado pelo agente". A decisão vem antes de "Atualizado": um trecho atualizado e já decidido mostra a decisão. Nas sugestões, a situação é "A validar", "Aprovada" ou "Recusada".
   - **Os botões são só os das ações possíveis.** A revisar: "Aprovar" e "Reprovar". Aprovado: "Reprovar" e "Desfazer aprovação". Reprovado: "Aprovar" e "Desfazer reprovação". Nas sugestões vale o mesmo, com "Aprovar sugestão", "Recusar sugestão" e "Desfazer aprovação/recusa da sugestão". Nenhum botão fica "aceso".
   - **De aprovado para reprovado** basta um clique em "Reprovar". O clique abre os dois campos com o texto já escrito, que nunca se apaga. Se já havia motivo ou versão correta, a reprovação é salva no mesmo clique, como no 036.
   - **Além do pedido:** cada botão tem um lugar reservado, e o que não cabe na situação fica invisível, sem sair do lugar. Assim, "Aprovar" e "Reprovar" nunca mudam de posição, como decidido no 036.

Testes escritos antes do código: `test_clique_no_cartao_nao_apaga_a_selecao` e `test_situacao_por_escrito_e_so_as_acoes_possiveis`. Eles conferem o HTML servido, porque o gate não roda navegador.

```
FAILED testes/test_interface.py::test_clique_no_cartao_nao_apaga_a_selecao - ...
FAILED testes/test_interface.py::test_situacao_por_escrito_e_so_as_acoes_possiveis
2 failed, 16 passed in 5.51s
```

Depois do código: `18 passed`. Gate (`scripts/verificar.sh`):

```
All checks passed!
177 files already formatted
Success: no issues found in 41 source files
======================= 1420 passed in 75.15s (0:01:15) ========================
```

**Conferido no navegador** numa pasta temporária, com os dados falsos dos testes (B17 e B18, duas sugestões) e o servidor na porta 8766. O formulário de verdade e `saida/` não foram tocados.
- Arrastar sobre o texto de um trecho: a seleção ficou, e o painel não abriu.
- Na primeira versão da correção, o duplo clique numa palavra perdia a seleção, porque o primeiro clique redesenhava os cartões. Daí veio o painel que não refaz os cartões. Depois disso, o duplo clique deixou "Processo" selecionado, e "Ver nas outras petições" abriu o painel de outro trecho com a seleção mantida.
- Trecho, situação a situação:
  - "A revisar": [Aprovar, Reprovar];
  - "Aprovar": "Aprovado", com [Desfazer aprovação, Reprovar];
  - "Reprovar": os dois campos abertos;
  - motivo escrito e "Salvar correção": "Reprovado", com [Desfazer reprovação, Aprovar];
  - "Aprovar" e de novo "Reprovar": "Reprovado", com o motivo ainda no campo.
- Sugestão: "A validar" com [Aprovar sugestão, Recusar sugestão]; "Aprovada" com [Desfazer aprovação da sugestão, Recusar sugestão]; "Recusada" com [Desfazer recusa da sugestão, Aprovar sugestão].
- Seleção na justificativa da sugestão e no campo "Observação": funcionou.

**A página aberta precisa só ser recarregada**, sem reiniciar o comando, porque o servidor lê o `revisao.html` a cada abertura (036). Antes de recarregar, salve o que estiver escrito: o navegador avisa se houver alteração não salva.

## Recomendação de execução

Executado pelo Opus 5.5, como os briefs 032 a 036.
