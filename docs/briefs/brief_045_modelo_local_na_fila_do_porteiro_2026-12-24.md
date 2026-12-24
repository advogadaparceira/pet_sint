# Brief 045 — O modelo local entra na fila do porteiro, e dois acertos da página

- Situação: versão 2, de 24/12/2026. Substitui a versão 1, do mesmo dia. **Só se executa com a ordem do responsável.**
- Acréscimo de 24/12/2026, a pedido do responsável, depois da primeira entrega (`c4a8a19` e `499f09d`): o item 4 da parte h e os testes 21 a 24. Sai numa segunda entrega por `scripts/entregar.sh 045`.
- Fase: correções antes do ensaio novo, depois do 046.
- Objetivo: a fábrica pede a vez ao porteiro antes de usar o modelo local, pelo arquivo pronto `porteiro_cliente.py`, e devolve ao terminar. Nenhum caminho do código carrega o modelo sem a vez. Junto vão três acertos pequenos do 046 (parte h).
- Quem executa: o Claude Code, **no Mac**, na cópia `~/github/pet_sint_043`, ramo `correcoes-antes-do-ensaio`, sobre `0cd9891`.
- Seções a ler:
  - `~/github/porteiro_local/docs/INTEGRACAO.md`, inteiro, e `~/github/porteiro_local/docs/relatorio_porteiro_0_4_0_para_os_projetos_2026-12-24.md`;
  - `docs/ARQUITETURA.md` §5.12.3, §5.12.4, §7.2, §7.8 e §8;
  - `AGENTS_pet_sint.md` §3, §4, §6 e §7; `ESTADO_ATUAL_pet_sint.md` §5 e §6;
  - o código de `fabrica/comum/modelo_local.py`, de `fabrica/estado.py` (de `_coletar_local` a `avancar`), de `scripts/medir_modelo_local.py` e de `fabrica/pendencia.py`.
- Arquivos que pode criar: `fabrica/comum/porteiro_cliente.py` (cópia, parte a); `testes/test_vez_do_modelo_local.py`; o relatório `docs/docs/doc_045_modelo_local_na_fila_do_porteiro_<AAAA-MM-DD>.md`.
- Arquivos que pode alterar:
  - `fabrica/comum/modelo_local.py`;
  - `fabrica/estado.py`, só `_coletar_local`, `avancar`, `Passo` e `ResumoAvanco`;
  - `fabrica/__main__.py`, só os avisos de `comando_avancar`;
  - `fabrica/comum/formatos.py`, só `ConfigModeloLocal` (parte f);
  - `config/config.toml`, só as linhas da parte f;
  - `scripts/medir_modelo_local.py`;
  - `fabrica/pendencia.py`, `fabrica/comum/arquivos.py` (só `limpar_preparacao`) e `fabrica/interface/revisao.html` (só o quadro da cobertura), para a parte h;
  - `pyproject.toml`, só se o gate reclamar do arquivo copiado (parte a);
  - `testes/conftest.py`, `testes/apoio_config.py` e os testes que hoje simulam o porteiro, leem as chaves retiradas ou esperam os rótulos da parte h;
  - `AGENTS_pet_sint.md`, só nos pontos da parte g;
  - `docs/ARQUITETURA.md`, `docs/PLANO.md`, `LEIA-ME.md`, `ESTADO_ATUAL_pet_sint.md`, `CONTEXT_pet_sint.md`, `docs/roteiros/roteiro_ensaio_2026-11-21.md` e `docs/docs/pendencias_para_o_computador.md`.
- Arquivos que não pode tocar: o resto do código; `dados/`, `instrucoes/`, `config/gasto.toml`, `saida/`, `peticoes_para_aprovar/`; os briefs e relatórios anteriores; `~/github/pet_sint`, `~/github/porteiro_local` (só leitura) e qualquer outro repositório.
- Teste de aceite: os da seção "Testes de aceite", escritos antes do código, com falsos e pasta temporária. Nenhum teste chama o porteiro, o Ollama ou a API de verdade.
- Critério de conclusão: testes de aceite passando, gate verde, também na cópia só com os arquivos do git, e entrega por `scripts/entregar.sh 045`.
- Fora do escopo: rodar comando da fábrica, o programa de medição, o modelo local ou a API; mudar a válvula de escape (ARQUITETURA 5.12.4), a janela ou o modelo; usar `bge-m3`; mudar as chamadas à API da Claude; alterar o porteiro; mudar o layout da página.
- Depende de: 046; porteiro 0.4.0, em uso na máquina desde 24/12/2026.

---

**Ensaio novo.** Este brief muda código e o `config.toml`. O ensaio (ARQUITETURA 5.12.1) vem depois dele e serve também ao 042, ao 043, ao 044 e ao 046.

## 1. O que muda, em linguagem simples

Hoje a fábrica pergunta ao porteiro "cabe?" e, se cabe, usa o modelo. A pergunta vale só por aquele instante e não guarda lugar: outro programa pode carregar outro modelo logo em seguida.

Desde 24/12/2026 só cabe **um** modelo de linguagem na memória do Mac, e existe uma fila. A fábrica passa a pedir a vez, esperar, usar o modelo e devolver.

O pet_sint já não tinha o "rodar assim mesmo": quando o porteiro diz não, a fábrica não carrega o modelo. Isso continua.

## 2. Onde o projeto carrega modelo de linguagem

**Só um ponto envia pedido a um modelo local:** `ModeloLocal.conferir`, em `fabrica/comum/modelo_local.py`. Três caminhos chegam a ele:

| Nº | Caminho | Quem dispara | Alguém espera na tela? | Se a vez acabar no meio |
|---|---|---|---|---|
| 1 | `avancar`, peças do ensaio e da rodada (`estado.py`, `_coletar_local`) | O responsável, no Terminal | **Não.** É lote | Termina a conferência em curso, devolve, entra de novo na fila e continua. O pedido já está em disco; nada se perde nem se refaz |
| 2 | `avancar`, peças do teste dos conferentes (`teste_conferentes.coletar`) | O mesmo comando | **Não.** É lote | Igual ao caminho 1 |
| 3 | `scripts/medir_modelo_local.py` | O responsável, à mão | **Não** (decisão 4) | Para, grava o resumo dizendo em que chamada parou, e o responsável roda de novo |

Não carregam modelo local: a página de revisão e os outros comandos (só API ou disco); a semelhança entre peças; o banco de exemplos; as leituras `GET /api/tags` e `GET /api/ps`; os testes.

## 3. Decisões

1. **As conferências locais passam a ser feitas em lote, dentro do `avancar`.** Primeiro todas as peças andam até a conferência local. Depois, com uma vez só, a fábrica faz as conferências uma atrás da outra e devolve.
   - Motivo: cada conferência leva segundos, e as etapas pela API levam minutos. Segurar a vez o comando inteiro prenderia o modelo parado. Pedir a vez a cada peça é proibido pelo porteiro.
   - Consequência: muda a ordem do trabalho **entre** as peças; dentro de cada peça, a ordem das etapas é a mesma. Se o corte de gasto chegar no meio, haverá mais peças pela metade. Quando duas peças do mesmo tipo se parecem demais, a reprovada pode ser a outra das duas.
2. **A fábrica passa a tirar o próprio modelo da memória** ao devolver a vez, e só quando o porteiro manda. Quem faz é o arquivo pronto. Muda a regra "a fábrica nunca descarrega modelo".
3. **Porteiro ausente, com falha ou sem resposta: a fábrica continua sem usar o modelo local** (regra do responsável de 28/11/2026). O arquivo pronto deixaria seguir quando não há outro modelo de texto na memória. Aqui não.
4. **Ninguém espera na tela pelo modelo local.** `tela=True` não é usado em nenhum ponto.
5. **Espera na fila: 15 minutos**, o valor que já está no `config.toml`. Sem a vez, vale a válvula de escape de hoje: peça de risco baixo segue só com o Haiku, com a ausência registrada; de risco médio e alto espera o próximo `avancar` (72 horas e 7 dias).
6. **O programa de medição não espera na fila.** Se a vez não vem na hora, ele diz quem está com ela e não mede.
7. **Saem do `config.toml` quatro chaves do porteiro** que o código deixa de ler (parte f).
8. **O arquivo pronto é o quarto arquivo que fala com o mundo de fora,** copiado sem editar. É exceção escrita a duas regras do `AGENTS_pet_sint.md`: "só três arquivos falam com o mundo de fora" e "sem caminho fixo no código".

## Parte a — O arquivo pronto

1. Copiar `~/github/porteiro_local/cliente/porteiro_cliente.py` para `fabrica/comum/porteiro_cliente.py`, **inteiro, com o cabeçalho de origem e versão, sem mudar um byte.**
2. Conferir a cópia: versão 0.4.0, 9.391 bytes, SHA-256 `43ffa6bde534fdef449d9d5fda4e5c168c8e6bd88e2d0d7396fae2927ee485dc` (lido em 24/12/2026, 13h15). Se a origem estiver diferente, copiar a que estiver lá, pôr no teste o SHA-256 dela e registrar a diferença no relatório.
3. Se o `ruff` ou o `mypy` reclamarem do arquivo copiado, **não editar o arquivo**: excluí-lo da ferramenta no `pyproject.toml` e registrar no relatório.
4. Só `fabrica/comum/modelo_local.py` importa esse arquivo. Nenhum outro módulo, e nenhum script, o importa.
5. Em `testes/conftest.py`, uma proteção para todos os testes, ao lado do bloqueio de rede: as três funções do arquivo que falam com o mundo (`_porteiro`, `_modelos_carregados` e `_tirar_da_memoria`) passam a falhar com "teste tentou chamar o porteiro".

## Parte b — `fabrica/comum/modelo_local.py`

**Sai:** a consulta ao `porteiro cabe`, a espera própria, a leitura do `/api/ps` antes de cada conferência e tudo o que só servia a elas. Fica a conferência do digest no `/api/tags`, uma vez por comando.

**Entra a vez.** `ModeloLocal` recebe por parâmetro a função que abre a vez (padrão: `vez_do_modelo`, do arquivo copiado), para os testes a trocarem por uma falsa.

`ModeloLocal.vez()` é um bloco `with`, aberto uma vez por lote:

| Situação | O que acontece |
|---|---|
| Como pede | Etiqueta completa e porta do `config.toml`; `projeto="pet_sint"`; espera de `porteiro_espera_maxima_minutos` × 60 segundos. Nunca `tela=True` |
| Vez concedida pela fila | As conferências dentro do bloco são enviadas |
| `SemVez`, por qualquer razão | Nada é enviado. Uma ocorrência com a causa `porteiro` e o texto do `SemVez`, na mesma forma da ocorrência de hoje. A recusa vale até `nova_consulta()`: o mesmo comando não pede de novo |
| O arquivo seguiu sem a fila (`na_fila` falso) | Decisão 3: sai do bloco na hora, sem enviar nada, e trata como recusa, com a ocorrência "porteiro sem resposta utilizável" |
| Saída do bloco, também com erro ou Ctrl+C | A vez é devolvida pelo próprio arquivo, que tira o modelo da memória quando o porteiro manda. A fábrica não manda `keep_alive` por conta própria |
| Durante o bloco | Oferece `deve_devolver()`, que repassa o do arquivo |
| Abrir uma vez com outra aberta | Erro de programa |

`ModeloLocal.precisa_da_vez()` responde sim quando o envio depende só da vez: há etiqueta e digest no `config.toml`, o digest não foi reprovado neste comando, não há vez aberta e a vez não foi recusada neste comando.

`ModeloLocal.conferir(pedido)`:

| Situação | Resultado |
|---|---|
| Sem etiqueta ou digest, ou com o digest já reprovado no comando | Como hoje, sem a vez |
| Vez recusada neste comando | `indisponivel`, causa `porteiro`, na hora, sem esperar |
| Sem vez aberta e sem recusa | **Erro de programa, nunca envio.** É a trava estrutural |
| Com a vez aberta | Digest, contexto, envio, leitura e gravação como hoje. O pedido continua sem `keep_alive` |

O resultado de uma conferência feita é sempre `rodou`. O valor `esperou_e_rodou` continua no formato, por causa dos arquivos antigos, e deixa de ser produzido.

A fábrica **não** chama o `cabe` em nenhum momento: com a vez na mão, ele responde "não" se houver outro projeto esperando.

## Parte c — As conferências locais em lote (`fabrica/estado.py`)

`_coletar_local` não muda até o ponto de enviar (contexto, resposta já gravada e janela ficam como estão). Ali, se `precisa_da_vez()` responde sim, devolve o passo novo `vez`, sem gravar nada e sem ocorrência.

`avancar` passa a trabalhar em voltas:

1. **Volta das peças.** Como hoje, peça por peça, cada uma até onde consegue. Quando o passo devolve `vez`, a peça entra na lista do lote e o `avancar` passa à peça seguinte.
2. **Lote local.** Com a lista vazia, o `avancar` terminou. Senão, avisa (parte d), abre **uma** vez e executa a conferência de cada peça da lista, na ordem da lista. Cada conferência passa pela conferência do congelamento e conta como passo, como hoje. Depois de cada uma, pergunta `deve_devolver()`; se sim, fecha o lote.
3. **Volta de novo ao 1,** com as peças que não estão em "esperando". As que voltarem à conferência local, numa versão nova, entram no lote seguinte.

Casos:

- **A vez acabou no meio:** as conferências que faltaram voltam à lista na volta seguinte, e o lote seguinte pede a vez de novo, no fim da fila.
- **A vez não veio:** cada conferência da lista volta `indisponivel`, causa `porteiro`, na hora, e a válvula de escape de hoje decide o destino de cada peça. Não há segunda espera no mesmo comando.
- **Rodada parada pelo congelamento e corte de gasto:** como hoje.
- **Teste dos conferentes:** usa o mesmo `avancar`, com as próprias voltas e o próprio lote, dentro do mesmo comando. A recusa da vez numa parte vale para a outra.

Uma conferência tem tempo limite de 15 minutos, abaixo dos 30 minutos sem sinal que o porteiro trata como vez abandonada.

## Parte d — Avisos visíveis (`comando_avancar`)

Uma linha na hora, pelo `avisar` de hoje:

| Momento | Texto |
|---|---|
| Antes de pedir | `modelo local: pedindo a vez ao porteiro para N conferência(s); a espera pode chegar a 15 minutos` |
| Vez concedida | `modelo local: vez concedida` |
| Vez pedida de volta | `modelo local: o porteiro pediu a vez de volta; faltam N conferência(s); a fábrica entra de novo na fila` |
| Lote terminado | `modelo local: N conferência(s) feita(s); vez devolvida` |

Quando a vez não vem, o aviso sai na hora **e de novo no resumo final**, na saída de erro, em linha própria:

`SEM A VEZ DO MODELO LOCAL: <texto do SemVez>. N conferência(s) local(is) não foram feitas neste comando. Rode avancar de novo.`

A linha `esperando:` de hoje continua listando as peças que ficaram à espera. O código de saída do comando não muda.

## Parte e — O programa de medição (`scripts/medir_modelo_local.py`)

- A consulta ao `porteiro cabe` sai. As leituras do `/api/tags` e do `/api/version` ficam onde estão, antes da vez.
- As 14 chamadas passam a rodar dentro de `ModeloLocal.vez()`, com espera zero.
- Sem a vez: escreve `O porteiro não deu a vez: <texto do SemVez>` e `Nada foi enviado ao Ollama.`, e termina com o código 1, sem criar pasta de medição.
- Depois de cada chamada, `deve_devolver()`. Se sim: `Fim: parou para devolver a vez antes da chamada N. Rode de novo.`, código de saída 3, e o resumo é gravado com as chamadas feitas.
- O texto de abertura do programa deixa de dizer que ele não descarrega modelo.

## Parte f — Configuração

Saem de `[modelo_local]`, do `config.toml` e de `ConfigModeloLocal`:

| Chave | Por que sai |
|---|---|
| `porteiro_intervalo_segundos` | Quem espera agora é o porteiro |
| `porteiro_python` e `porteiro_caminho` | O arquivo pronto traz o comando completo do porteiro |
| `porteiro_tempo_limite_segundos` | O arquivo pronto tem os próprios limites |

Fica `porteiro_espera_maxima_minutos = 15`, que passa a ser a espera na fila. O comentário da linha é atualizado.

## Parte g — Regras e documentos

`AGENTS_pet_sint.md`:

- §3, "Só três arquivos falam com o mundo de fora": acrescentar que `fabrica/comum/porteiro_cliente.py` é o quarto, cópia sem edição do arquivo do porteiro, usado só por `modelo_local.py`.
- §3, linha do Ollama: trocar "Antes de cada uso, `porteiro cabe …`" por "todo uso do modelo local acontece com a vez do porteiro, pedida por `ModeloLocal.vez()`, uma vez por lote". Manter "nunca iniciam, param, reiniciam", e trocar a proibição de descarregar por: "só tiram da memória o próprio modelo, pelo arquivo do porteiro, depois de devolver a vez e quando o porteiro manda".
- §3, onde diz "enquanto o comando `revisar --rodada` está aberto": passa a valer para `revisar` com ou sem argumento, salvo `--terminal` e `--resumo`.
- §4, "Sem caminho fixo no código": exceção para o arquivo copiado.
- §7, "qualquer ação sobre o Ollama": a mesma ressalva do §3.

Demais documentos, no que citam a consulta ao porteiro:

- `docs/ARQUITETURA.md`: nova versão no cabeçalho; §2 (o arquivo novo); §5.12.3 e §5.12.4; §7.2 reescrita com as partes a, b e c; §7.8 (os rótulos da parte h); §8 (o `avancar` em voltas); a lista de testes.
- `docs/PLANO.md` (linhas da inferência e da convivência com o Ollama) e `LEIA-ME.md` (seção do modelo local).
- `ESTADO_ATUAL_pet_sint.md`: §5, a decisão "porteiro consultado por carga do modelo" é substituída por esta; §6, a exceção do código 1 deixa de ser exceção, e a do código 3 continua, com o texto da decisão 3.
- `CONTEXT_pet_sint.md`: a linha do brief.
- `docs/roteiros/roteiro_ensaio_2026-11-21.md`: onde manda conferir com `porteiro cabe`, passa a mandar `porteiro fila` e `porteiro status`; sai a frase que proíbe `preparar` com ensaio aberto (parte h, item 2).
- `docs/docs/pendencias_para_o_computador.md`: a prova da seção "Prova na máquina".

## Parte h — Acertos do 046

1. **Rótulo do trecho adaptado.** Hoje o trecho do grupo `repetido` feito a partir de um aprovado mostra "Já validado na B01" mesmo com texto diferente, e o responsável não leu esse texto. Na `b01` são 27 trechos (valor da causa, provas e inversão do ônus da prova, da B02 à B10). Passa a mostrar `Adaptado do modelo aprovado na B01`, com a rodada entre parênteses quando for outra. "Já validado na …" fica só para o texto igual ao aprovado. O trecho adaptado continua fora da conta, e só com o botão Reprovar.
2. **`preparar` não apaga as validações da rodada.** `limpar_preparacao` preserva os arquivos `<rodada>_validacoes.json` que estão direto em `saida/preparacao/`, e apaga o resto como hoje.
3. **Quadro "Cobertura das variantes".** Nas rodadas da fábrica (`eNN` e `rNN`), a frase com o comando `base --rodada … --cobrir-variantes` não aparece, porque esse comando só aceita `bNN`; fica só `N combinação(ões) sem exemplo.` Na `bNN`, nada muda.
4. **Uma leitura do formal por tipo de peça** (pedido do responsável de 24/12/2026). Em `fabrica/pendencia.py`, o grupo formal deixa de ser dispensado sempre:
   - a) endereçamento (C01) igual à fórmula de `dados/base/enderecamentos.json`: fora da conta, rótulo "Fórmula fixa definida pelo responsável";
   - b) formal com um aprovado do mesmo elemento no mesmo tipo: fora da conta, rótulo "Formal: modelo já aprovado na B01";
   - c) formal sem aprovado no tipo: ficam a revisar todos os trechos desse elemento na petição de menor id que ainda os tenha sem decisão e diferentes de um aprovado; nas outras petições, rótulo "Formal: basta revisar o da B11".

   As regras de decisão, erro e texto igual a um aprovado continuam antes destas. Na `b01` de 24/12/2026, isso acrescenta 12 trechos a revisar: 6 na B11 e 6 na B17. Atualizam-se a tabela da ARQUITETURA 7.8 e os testes que esperam "Formal: não precisa revisar".

## Testes de aceite

Todos com a vez falsa, o Ollama falso e pasta temporária.

1. O arquivo copiado tem o SHA-256 da parte a e o cabeçalho com a versão 0.4.0.
2. Só `modelo_local.py` importa o arquivo copiado.
3. Um teste que chame a vez de verdade falha com "teste tentou chamar o porteiro".
4. `conferir` sem vez aberta levanta erro e não envia nada.
5. A vez é pedida com a etiqueta e a porta do `config.toml`, `projeto="pet_sint"`, a espera em segundos (900, com o arquivo real) e sem `tela`.
6. `SemVez` (um teste para cada razão): nenhum envio; ocorrência com a causa `porteiro`; as conferências seguintes do comando voltam `indisponivel` sem novo pedido de vez; depois de `nova_consulta()`, pede de novo.
7. Arquivo que segue sem a fila (`na_fila` falso): nenhum envio, e a ocorrência "porteiro sem resposta utilizável".
8. Erro no meio do bloco: a vez é devolvida.
9. `avancar` com várias peças na conferência local: **uma** vez pedida, todas as conferências dentro dela, e nenhum envio fora dela.
10. `deve_devolver()` responde sim depois da segunda conferência: o lote fecha, a vez é pedida de novo, e todas as conferências terminam no mesmo comando, cada uma feita uma vez só.
11. `avancar` sem a vez: peça de risco baixo segue sem o conferente local; de risco médio e alto fica em "esperando"; uma só espera no comando; o aviso `SEM A VEZ DO MODELO LOCAL` aparece na saída de erro; o `avancar` seguinte pede a vez de novo e confere.
12. As peças do ensaio e as do teste dos conferentes, no mesmo comando: um lote para cada parte; recusada a vez na primeira, a segunda não espera.
13. A ordem das etapas de cada peça é a de hoje. Numa rodada falsa completa, com peças que não se parecem, os vereditos são os mesmos de antes deste brief, peça por peça.
14. Fora da janela, pedido que não cabe no contexto e resposta já gravada: nenhuma vez é pedida.
15. Nenhum pedido enviado ao Ollama leva `keep_alive`, e nenhum comando `porteiro cabe` é montado em lugar nenhum do código.
16. Medição: sem a vez, nada é enviado e nenhuma pasta é criada; com `deve_devolver()` sim depois da quinta chamada, para, grava o resumo com cinco chamadas e sai com o código 3.
17. O `config.toml` real carrega sem as quatro chaves, e uma chave retirada posta de volta é recusada.
18. Trecho repetido com `pai` aprovado e texto diferente: "Adaptado do modelo aprovado na B01"; com texto igual: "Já validado na B01"; de outra rodada, com a rodada. Nos três, fora da conta. O número a revisar de uma mesa de teste não muda com o item 1.
19. `preparar` com `e02_validacoes.json` em `saida/preparacao/`: o arquivo continua idêntico, byte a byte, e os outros são refeitos.
20. O quadro da cobertura numa rodada `eNN` não traz comando; na `bNN`, traz o de hoje.
21. Endereçamento igual à fórmula do tipo: fora da conta, com o rótulo do item 4a, com ou sem aprovado no tipo. Com a fórmula de outro tipo, ou outro texto, valem b e c. Na petição da fábrica, a fórmula é a do rito da ficha.
22. Formal com aprovado no tipo: fora da conta, com o rótulo do item 4b; o aprovado em outro tipo não serve.
23. Formal sem aprovado no tipo: todos os trechos do elemento na petição de menor id ficam a revisar, e as outras apontam para ela. Reprovados todos, passa à seguinte. A petição em que ele é igual à fórmula ou a um aprovado de outro tipo não é a escolhida.
24. Decisão, erro de preenchimento, trecho que o agente não atualizou e texto igual a um aprovado continuam na frente.

## Prova na máquina, pelo responsável

O executor não roda nada disto: põe o roteiro em `docs/docs/pendencias_para_o_computador.md`. Nada aqui gasta API.

1. `porteiro fila`: vazia.
2. No Terminal A: `.venv/bin/python scripts/medir_modelo_local.py --modelo gemma4:26b-mlx --num-ctx 32768`.
3. No Terminal B, enquanto mede: `porteiro fila` mostra o pet_sint usando o `gemma4:26b-mlx`.
4. Terminada a medição: `porteiro fila` vazia, e `porteiro status` sem o modelo na memória.

## Divergências com o plano v15

O executor registra as duas no relatório; as linhas entram no arquivo de divergências pelo Project.

1. A consulta `cabe` é trocada pelo pedido de vez na fila.
2. O programa tira da memória o próprio modelo, ao devolver a vez, quando o porteiro manda.

## Recomendação de execução

Claude Opus 5.6, esforço alto. O brief mexe no condutor das peças (`estado.py`); o erro caro é uma conferência feita fora da vez, ou uma peça que deixa de ser conferida sem aviso.
