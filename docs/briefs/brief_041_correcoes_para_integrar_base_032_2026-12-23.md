# Brief 041 — Correções para integrar o ramo base-032

- Fase: base de petições-modelo, fecho dos briefs 032 a 038, antes da integração ao `main`.
- Objetivo: corrigir os nove defeitos que a auditoria do brief 040 classificou como "impede a integração" (A1 a A9 do relatório), e só eles.
- Quem executa: o Claude Code, no ramo `base-032`, no Mac do responsável.
- Seções a ler: o relatório `docs/docs/doc_040_auditoria_do_ramo_base_032_2026-12-23.md`, seções 2 e 3; `docs/ARQUITETURA.md` §7.6 a §7.8; os briefs 035 (seções 2 a 5) e 036 (seções 2 e 3) e as pendências dos relatórios deles; `AGENTS_pet_sint.md` §3, §4 e §8.
- Arquivos que pode criar: o relatório `docs/docs/doc_041_correcoes_para_integrar_base_032_<AAAA-MM-DD>.md`.
- Arquivos que pode alterar: `fabrica/revisao_trechos.py`, `fabrica/atualizacao.py`, `fabrica/elementos.py`, `fabrica/base.py`, `fabrica/variantes.py`, `fabrica/comum/formatos.py` (só o que a correção 3 declara), `fabrica/interface/servidor.py`, `fabrica/interface/revisao.html`; `testes/test_revisao_trechos.py`, `testes/test_atualizacao.py`, `testes/test_elementos.py`, `testes/test_base.py`, `testes/test_variantes.py`, `testes/test_interface.py`; `ESTADO_ATUAL_pet_sint.md`.
- Arquivos que não pode tocar: o resto do código, `dados/`, `instrucoes/`, `config/`, `scripts/`, `saida/`, `peticoes_para_aprovar/`, os briefs e relatórios anteriores e qualquer outro repositório.
- Teste de aceite: os testes de cada correção, abaixo, escritos antes do código. Cada um tem de falhar antes da correção (colar a falha no relatório) e passar depois.
- Critério de conclusão: os testes de aceite passando, gate verde, também numa cópia só com os arquivos do git (`git worktree` em pasta temporária fora do repositório, removida no fim), e entrega por `scripts/entregar.sh 041`. Não integrar: a integração é do responsável.
- Fora do escopo: os defeitos graves, médios, pequenos e anteriores ao ramo (brief 042); mudar o que os briefs 035 a 038 mandam; rodar comando da fábrica que chame a API ou o modelo local; abrir a página contra `saida/`.
- Depende de: 040.
- Decisão do responsável (23/12/2026): as correções 3 e 5 estão confirmadas como escritas abaixo.

---

As linhas são as do commit `b398bce`. Todos os testes usam cliente falso da API e pasta temporária, como os que já existem em `testes/`.

## 1. A1 — Trecho com erro de preenchimento some do formulário

- **Onde:** `fabrica/revisao_trechos.py`, `atualizar_pasta` (706 a 709) e `salvar_decisao` (744 a 748); `fabrica/interface/servidor.py`, `_trechos_do_formulario` (81 a 120).
- **Hoje:** `ler_formulario` deixa de fora o bloco com erro (por exemplo, `Decisão: reprovado` no lugar de `reprovo`). As duas funções ignoram a lista de erros. `atualizar_pasta` regrava o formulário inteiro sem o motivo e a versão correta daquele bloco. A página mostra o bloco vazio, e `salvar_decisao`, chamada pelo clique, troca o bloco sem trazer o texto. O texto fica só na cópia de `.historico/`, sem aviso.
- **Correção:**
  - `atualizar_pasta`: o bloco de trecho que não mudou e tem erro volta ao formulário com as linhas de decisão, motivo e versão correta como o responsável as escreveu;
  - `salvar_decisao`: o texto do motivo e o da versão correta são lidos do bloco mesmo quando a palavra da decisão não é reconhecida;
  - a página mostra o motivo e a versão correta do bloco com erro e o aviso do erro;
  - o erro continua sendo acusado ao aplicar, como hoje: nada é aplicado enquanto houver bloco com erro.
- **Testes de aceite:**
  1. B01 na `b01` e B03 na `b02`. No formulário da B03, o trecho C12 fica com `Decisão: reprovado` e um motivo. Uma correção do C11 da B01 faz o agente atualizar a B03. Depois, o formulário da B03 ainda tem `Decisão: reprovado` e o motivo do C12.
  2. No formulário da B01, o C11 fica com `Decisão: reprovado` e um motivo. `salvar_decisao` grava `aprovo` com motivo e versão vazios. O motivo continua no formulário.

## 2. A2 — Decisão ainda não aplicada some quando o agente troca o trecho

- **Onde:** `fabrica/revisao_trechos.py`, `_formulario_da_versao` (672 a 688) e `atualizar_pasta` (706 a 710), chamadas por `fabrica/atualizacao.py`, `_um_trecho` (781).
- **Hoje:** aplicar a revisão da `b01` pode trocar um trecho da `b02` em que o responsável já escreveu motivo ou versão correta, ainda não aplicados. O trecho novo tem outro id. O texto não passa para ele, some do formulário e nunca é aplicado.
- **Correção:** o brief 036 manda o trecho trocado voltar a "a revisar", e isso não muda. O texto do motivo e o da versão correta passam para o bloco do trecho novo, na mesma parte da petição, com a decisão vazia. É a regra que já vale para desfazer: o texto escrito nunca se apaga. O andamento e o `resultado_da_revisao.md` dizem em qual petição e trecho havia decisão não aplicada.
- **Testes de aceite:**
  1. B01 na `b01` e B03 na `b02`. O C11 da B03 fica com `reprovo`, motivo e versão correta, sem aplicar. Uma correção do C11 da B01 troca o trecho da B03. O formulário da B03 mostra o trecho novo sem decisão, "atualizado pelo agente", com o motivo e a versão correta que o responsável escreveu.
  2. O mesmo caso com o bloco do C11 em erro (`Decisão: reprovado`): o texto também passa.
  3. O mesmo numa rodada só: a B03 da `b01` com texto guardado depois de desfazer a reprovação. O texto continua no formulário depois da troca.
  4. O `resultado_da_revisao.md` cita a B03 e o trecho.

## 3. A3 — Mudar ou desfazer decisão já aplicada é ignorado em silêncio

- **Onde:** `fabrica/revisao_trechos.py`, `_ja_decididos` (903 a 908) e `_decisoes_novas` (911 a 930); `fabrica/elementos.py`, `Banco.historicos` (570 a 589).
- **Hoje:** aprovado e aplicado, o trecho que o responsável depois reprova na página continua aprovado. A página mostra "Reprovado", "Aplicar revisão" diz que não há nada novo, e o trecho segue no pedido de redação como "modelo aprovado pelo responsável". Desfazer a aprovação tem o mesmo efeito. O relatório do 035 registrou esse comportamento como decisão do executor (pendência 6); o brief 035 só diz que decisão já aplicada não se aplica de novo.
- **Correção:**
  - decisão diferente da última aplicada para o mesmo trecho, rodada e petição é decisão nova; decisão igual continua não se aplicando de novo;
  - desfazer decisão já aplicada também é decisão nova: grava no banco o evento `decisao_desfeita`, valor novo de `EventoBanco` em `formatos.py` (única mudança de formato deste brief);
  - em `historicos`, para cada rodada e petição vale a última decisão. O trecho está reprovado se a última de alguma delas é reprovação, e aprovado se nenhuma é reprovação e alguma é aprovação. Assim continua valendo a pendência 3 do relatório do 035: na divergência entre dois formulários, a reprovação tira o trecho do banco;
  - petição reprovada inteira (`base --reprovar`, com a nota `_reprovada_pelo_responsavel.md`) continua fora: a decisão que ficou no formulário dela não é aplicada nem devolve o trecho ao banco;
  - trecho que já saiu por troca (`atualizado_por_correcao`) não volta;
  - correção já criada (`K0001`…) continua valendo quando a reprovação que a criou é trocada ou desfeita. O resultado da aplicação diz isso, com o id. Revogar correção não faz parte deste brief;
  - motivo ou versão correta mudados num trecho que continua reprovado e já foi aplicado: não se aplicam de novo, mas a página e o Terminal avisam, com a petição e o trecho, em vez de dizer só "nada novo". O texto fica no formulário.
- **Testes de aceite:**
  1. C11 aprovado e aplicado; depois `reprovo` com motivo, e aplicar. Há uma correção criada, `historico(...).oferecido` é falso e `escolher` não devolve o trecho.
  2. C11 aprovado e aplicado; desfeito, e aplicar. O trecho não está aprovado e o pedido de redação não o chama de modelo aprovado.
  3. C11 reprovado e aplicado, depois aprovado e aplicado: volta a ser oferecido. Reprovado outra vez, com o mesmo motivo da primeira: sai de novo.
  4. Aplicar duas vezes sem mudar nada: nenhum evento novo e nenhum pedido à API.
  5. C11 aprovado e aplicado, depois `base --reprovar` na petição e nova aplicação: o trecho continua fora do banco.
  6. Motivo mudado num trecho reprovado e já aplicado: nenhum pedido à API, e o aviso cita a petição e o trecho.

## 4. A4 — Troca de volta para uma decisão antiga não é gravada

- **Onde:** `fabrica/elementos.py`, `Banco.registrar` (562 a 568); `fabrica/variantes.py`, `trocar` (409 a 435).
- **Hoje:** `registrar` descarta o evento igual a qualquer outro já gravado, fora o horário. Se o responsável troca a variante de A para B, volta para A e escolhe B de novo, a terceira troca é descartada. A página responde "Variante trocada", mas vale A. A correção 3 depende disto.
- **Correção:** para os eventos que mudam o estado de um trecho (aprovação, reprovação, decisão desfeita, variante atribuída ou corrigida, elemento atribuído ou atribuição desfeita), o evento só é repetido se for igual ao último do mesmo grupo para o mesmo trecho, rodada e petição. Para os demais (`criado`, `usado`, `adaptado`, `recusado`, `erro_apontado`), a regra de hoje fica, porque a retomada depende dela. Se `trocar` não gravar, levanta erro, e a página o mostra.
- **Testes de aceite:**
  1. Trocar a variante do C04 de "gerais" para "especiais", voltar e trocar de novo: `variante_de` devolve "especiais".
  2. Repetir a mesma troca não acrescenta evento.
  3. `test_banco_so_acrescenta` e os testes de retomada continuam passando sem mudança.

## 5. A5 — Trecho reprovado volta como modelo na versão 2 e na retomada

- **Onde:** `fabrica/base.py`, `_oferecidos` (404 a 430).
- **Hoje:** a lista de exemplos oferecidos é gravada no primeiro pedido do caso e relida na versão 2 e na retomada, sem olhar o banco de novo. Se o comando parou (pausa ou corte de gasto) e o responsável reprovou um daqueles trechos antes de retomar, ele vai no pedido seguinte ao redator. O mesmo acontece com o pedido que já estava gravado e ainda não tinha sido enviado: a retomada o envia como estava.
- **Correção:** nenhum pedido de redação enviado leva exemplo que o banco não oferece mais (reprovado, substituído ou com erro de correção).
  - Ao montar o pedido, a lista é filtrada. O arquivo `_v2_oferecidos.json` grava a lista já filtrada.
  - Pedido gravado e ainda sem resposta que traga exemplo retirado, inclusive o `t2`, não é enviado. O programa grava um pedido novo, com outro nome, e não toca no antigo.
  - Pedido que já tem resposta não muda, e a resposta continua valendo.
  - A lista usada na conferência dos marcadores e na atualização do banco é a do pedido que foi de fato enviado. Nenhum arquivo `_oferecidos.json` é sobrescrito.
  - O brief 033 mandava a versão 2 receber os mesmos exemplos. Isso continua valendo, menos para os retirados do banco (briefs 035 e 036; condição 3 do brief 040).
- **Testes de aceite:**
  1. B01 aprovada na `b01`. Na `b02`, a B03 para por pausa na conferência da versão 1. O responsável reprova o C11 da B01 e aplica. Na retomada, a versão 1 é reprovada: o pedido da versão 2 não traz o id nem o texto do C11 da B01.
  2. Parada depois de gravar `_v1_oferecidos.json` e antes de gravar o pedido: na retomada, o pedido da versão 1 não traz o trecho reprovado.
  3. Pausa com o pedido de redação da versão 1 gravado e não enviado; o responsável reprova o trecho e aplica. Na retomada, o que é enviado à API não traz o trecho, e o arquivo do pedido antigo continua igual.
  4. `test_retomada_nao_repete_pedido` e `test_retomada_depois_de_pausa_continua_de_onde_parou` continuam passando.

## 6. A6 — O agente troca a versão correta do responsável sem tê-la lido

- **Onde:** `fabrica/atualizacao.py`, `_um_trecho` (692): o nome do pedido é `{rodada}_{caso}_{origem}_p{parte}`, sem o trecho.
- **Hoje:** a atualização da B03 para por pausa depois da resposta do agente. O responsável escreve a versão correta do mesmo trecho da B03 e aplica. A retomada acha o pedido antigo pelo nome, usa a resposta dada sobre o texto antigo e troca a versão literal do responsável. O brief 036 permite que o agente atualize trecho aprovado, mas olhando o trecho atual.
- **Correção:** o pedido de atualização e o de conferência que o segue passam a ser identificados também pelo trecho que está na petição. Trecho diferente, pedido novo, que leva o texto atual. Trecho igual, a retomada continua usando a resposta gravada, sem pedir de novo.
- **Testes de aceite:**
  1. O caso acima: na retomada, há um pedido novo `atualizar_trecho` da B03 cujo trecho atual é o texto literal do responsável. Com o agente respondendo "mantem", a petição fica com o texto literal.
  2. Retomada sem mudança do trecho: nenhum pedido `atualizar_trecho` a mais.

## 7. A7 — Duas gravações próximas perdem uma decisão

- **Onde:** `fabrica/interface/servidor.py`, `_post_decisao` (500 a 520), `_post_sugestao` (374), `_post_variante` (431), `_post_pedir_variantes` (448), `_post_validar_variantes` (468) e `_post_aplicar` (557); `fabrica/revisao_trechos.py`, `salvar_decisao` (717 a 772); `fabrica/interface/revisao.html`, `salvar` (275 a 306).
- **Hoje:**
  - o servidor atende pedidos ao mesmo tempo, e cada decisão lê o formulário inteiro, muda um bloco e grava tudo. Em duas decisões simultâneas, a segunda gravação apaga a primeira, e as duas respondem "salvo". A janela é de poucos milésimos de segundo: com uma pessoa numa aba só é raro, mas a perda não deixa sinal na resposta;
  - `estado.rodando` é lido fora da trava, e uma decisão pode começar a ser gravada junto com a aplicação;
  - a página manda o texto que leu ao abrir. Com duas abas, ou com o formulário editado por fora, o texto antigo sobrescreve o novo.
- **Correção:**
  - uma trava só no servidor para toda rota que grava. `_post_aplicar` marca `rodando` dentro da mesma trava, e as outras rotas leem `rodando` dentro dela;
  - a página manda também a decisão, o motivo e a versão que leu do servidor. Se o formulário já tem outra coisa, o servidor recusa, sem gravar, e diz: "este trecho mudou depois que a página foi aberta". A página recarrega o trecho e mantém no campo o texto que o responsável digitou.
- **Testes de aceite:**
  1. Nove decisões em nove trechos da B01, por nove linhas de execução ao mesmo tempo, dez vezes seguidas: sempre nove decisões no formulário.
  2. Decisão com o texto lido antigo, depois de outro motivo gravado: status 400, e o formulário mantém o motivo mais novo.
  3. Com a aplicação em andamento, toda rota que grava é recusada.

## 8. A8 — A página joga fora texto que não conseguiu salvar

- **Onde:** `fabrica/interface/revisao.html`, `acompanhar` (788).
- **Hoje:** se a gravação é recusada (por exemplo, a versão correta tem uma linha que começa com `## `), a página mostra o erro e deixa o texto no campo, como "Alterações não salvas". Se o responsável aplica a revisão com esse texto pendente, o fim da aplicação limpa todos os campos, sem aviso, e o texto não está em nenhum arquivo.
- **Correção:** "Aplicar revisão" não começa enquanto houver texto não salvo: a página diz em quais trechos. No fim da aplicação, a limpeza não toca no que está como não salvo.
- **Teste de aceite:** em `testes/test_interface.py`, no padrão dos testes da página que já existem (leitura do `revisao.html`): `aoAplicar` confere `estado.sujos` antes de `/api/estimar`, e `acompanhar` não zera `estado.rascunhos` nem `estado.abertos` por inteiro. Além disso, um roteiro curto no relatório para o responsável conferir na página: escrever uma versão correta com uma linha `## teste`, clicar em Aplicar revisão e ver que o texto continua lá.

## 9. A9 — Segundo pedido de tipos do mesmo elemento perde o texto

- **Onde:** `fabrica/variantes.py`, `pedir` (481 a 487); `fabrica/interface/servidor.py`, `_post_pedir_variantes` (448 a 465); `fabrica/interface/revisao.html`, o quadro "Este elemento tem tipos diferentes".
- **Hoje:** se já existe pedido aberto do mesmo elemento, `pedir` devolve o antigo e descarta o que o responsável acabou de escrever. O servidor responde como se tivesse gravado, e o texto não fica em nenhum arquivo.
- **Correção:** havendo pedido aberto do mesmo elemento e texto diferente do gravado, o servidor recusa e diz qual é o pedido aberto e o texto dele. A página mostra a recusa e mantém no campo o que foi escrito. Texto igual ou vazio devolve o pedido aberto, como hoje.
- **Testes de aceite:**
  1. Dois pedidos do C11 com textos diferentes: o segundo tem status 400, com `V0001` e o primeiro texto na mensagem.
  2. O mesmo texto duas vezes: um pedido só, sem erro.

## 10. Estado

`ESTADO_ATUAL_pet_sint.md`: versão e data novas, a auditoria do 040 feita, as nove correções, o número de testes medido no dia e o próximo passo (integração do `base-032` pelo responsável, depois o brief 042). As seções 7.6 a 7.8 da ARQUITETURA mudam no 042, junto dos outros acertos de documento.

## Recomendação de execução

Claude Opus 5.6, esforço alto: são poucas linhas, mas as correções 3, 4 e 5 mexem na regra que decide o que o banco oferece ao redator e na retomada, e um erro ali não aparece na tela.
