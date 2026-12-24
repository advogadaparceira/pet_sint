# Relatório do brief 045 — O modelo local entra na fila do porteiro, e dois acertos da página

Data: 2026-12-24. Ramo `correcoes-antes-do-ensaio`, na cópia `~/github/pet_sint_043`, sobre o brief entregue em `38f944d`.

## 1. O que mudou

- **Nenhum envio ao modelo local sem a vez (partes a e b).** A fábrica pede a vez ao porteiro pelo arquivo `porteiro_cliente.py`, copiado sem mudar um byte (versão 0.4.0, 9.391 bytes, a impressão digital do brief). Conferir sem a vez é erro de programa. Vez recusada, por qualquer razão, não envia nada e vale até o fim do comando. Porteiro com falha conta como recusa.
- **Conferências locais em lote (parte c).** O `avancar` leva todas as peças até a conferência local, faz todas com uma vez só e segue com elas. Se o porteiro pede a vez de volta, a fábrica termina a conferência em curso, devolve e entra de novo na fila.
- **Avisos (parte d).** Vez pedida, concedida, pedida de volta e devolvida. Quando ela não vem, `SEM A VEZ DO MODELO LOCAL` sai na hora e de novo no fim, com quem está com ela e quantas conferências ficaram por fazer.
- **Medição (parte e).** Roda dentro da vez, sem esperar na fila. Códigos de saída: 1, sem a vez; 3, parou para devolver a vez.
- **Configuração (parte f).** Saíram as quatro chaves do porteiro. Fica a espera de 15 minutos.
- **Acertos do 046 (parte h).** "Adaptado do modelo aprovado na B01" para o texto diferente do aprovado; `preparar` guarda o `<rodada>_validacoes.json`; o quadro da cobertura não mostra comando no ensaio e na rodada.

## 2. O mesmo ensaio, antes e depois

Um ensaio falso completo (três peças; uma refeita, uma reprovada pelo modelo local e aprovada pelo Opus, uma aprovada direto) rodou no código de `38f944d` e no código novo. Os pedidos de cada peça, na ordem, e as conferências gravadas saíram idênticos, byte a byte. Um teste do gate repete a comparação com cada peça levada sozinha até o fim, que era a ordem antiga.

## 3. O que o brief não dizia e como ficou

1. **Ocorrência da recusa:** sai sem peça e sem rodada, porque a vez é do lote. A ocorrência de cada peça parada (`modelo_local`) continua com as duas.
2. **"Conferência feita"** é a que recebeu resposta do modelo. A que falhou no Ollama não conta.
3. **Linha `passo:`** aparece duas vezes na conferência local: quando a peça chega a ela e quando a conferência é feita. Só a segunda conta no total de passos, que é o mesmo de antes.
4. **Segundo pedido por resposta fora do formato** (`t2`) entra no lote seguinte, com uma vez nova, como a versão nova da peça.
5. **Corte de gasto antes do lote:** as peças que esperavam o lote não são conferidas naquele comando. O comando para, como hoje, com a mensagem do corte.
6. **Medição:** a recusa sai só na tela, sem ocorrência em arquivo, porque gravá-la criaria a pasta de medição.
7. **Medição, vez pedida de volta depois da última chamada:** a medição está completa, e o código é 0.

## 4. Divergências com o plano v15

Para o Project acrescentar ao arquivo de divergências:

- a consulta `cabe` é trocada pelo pedido de vez na fila;
- o programa tira da memória o próprio modelo, ao devolver a vez, quando o porteiro manda.

## 5. Para o responsável, depois da entrega

1. Trazer o código a `~/github/pet_sint`, com a página fechada.
2. Provar a fila na máquina, pelo roteiro "Prova da fila do porteiro" de `docs/docs/pendencias_para_o_computador.md`. Não gasta API.
3. Abrir o ensaio novo, que serve aos briefs 042 a 046.

## RELATÓRIO FINAL

- Brief executado: 045, "O modelo local entra na fila do porteiro, e dois acertos da página", versão 2.
- Arquivos criados:
  - `fabrica/comum/porteiro_cliente.py`: cópia sem edição do arquivo do porteiro;
  - `testes/test_vez_do_modelo_local.py`: os testes de aceite;
  - este relatório.
- Arquivos alterados (com resumo da mudança em uma linha cada):
  - `fabrica/comum/modelo_local.py`: sai a consulta `cabe`; entram `vez`, `precisa_da_vez`, `deve_devolver` e a trava de não enviar sem a vez;
  - `fabrica/estado.py`: o passo `vez`, o `avancar` em voltas, o lote local e os avisos;
  - `fabrica/__main__.py`: o aviso de falta da vez no fim do `avancar`;
  - `fabrica/comum/formatos.py` e `config/config.toml`: saem as quatro chaves;
  - `fabrica/comum/arquivos.py`: `limpar_preparacao` guarda as validações das rodadas;
  - `fabrica/pendencia.py`: o rótulo do trecho adaptado;
  - `fabrica/interface/revisao.html`: a frase do quadro da cobertura;
  - `scripts/medir_modelo_local.py`: a medição dentro da vez;
  - `testes/conftest.py`: barra as três funções do arquivo do porteiro que falam com o mundo;
  - `testes/apoio_config.py`: saem as chaves retiradas;
  - `testes/test_modelo_local.py`: a fila falsa no lugar do comando falso; saem os testes da consulta `cabe` e do `/api/ps`;
  - `testes/test_adaptacao_aos_padroes.py`: saem os testes do comando `porteiro cabe`; ficam os do digest;
  - `testes/test_correcoes_antes_do_ensaio.py`: sai a parte do tempo limite do porteiro;
  - `testes/test_estado.py`, `test_integracao.py`, `test_conferencia_etapas.py`, `test_cerca.py`: usam a fila falsa; na integração, todo envio confere que a vez está aberta;
  - `testes/test_medicao_modelo_local.py`: os testes da vez na medição;
  - `testes/test_pendencia.py`: o rótulo novo;
  - `AGENTS_pet_sint.md`: os cinco pontos da parte g;
  - `docs/ARQUITETURA.md` (versão 22), `docs/PLANO.md`, `LEIA-ME.md`, `ESTADO_ATUAL_pet_sint.md` (versão 13), `CONTEXT_pet_sint.md`, `docs/roteiros/roteiro_ensaio_2026-11-21.md` e `docs/docs/pendencias_para_o_computador.md`.
- Arquivos preservados literalmente na área afetada: `fabrica/teste_conferentes.py`, `fabrica/erros_plantados.py`, `fabrica/conferencia/local.py`, `pyproject.toml` (o `ruff` e o `mypy` aceitaram o arquivo copiado), `config/gasto.toml`, `dados/` e `instrucoes/`.
- Testes rodados e resultado (com a saída colada), na cópia só com os arquivos do git, sem `saida/`:

```
ruff check              All checks passed!
ruff format --check     213 files already formatted
mypy fabrica            Success: no issues found in 47 source files
pytest testes, em 7 grupos paralelos:
41 passed in 38.65s
78 passed in 72.21s (0:01:12)
129 passed in 34.13s
343 passed in 24.96s
180 passed in 31.29s
800 passed in 24.96s
307 passed in 50.62s
```

  Total: 1878 testes. O `scripts/entregar.sh 045` roda o gate inteiro outra vez antes dos commits.

  **Ordem dos testes.** Os de aceite e os adaptados foram escritos antes do código e vistos falhando (45 falhas e 14 erros nos dois arquivos do modelo local, já com o arquivo do porteiro copiado). Nenhum mudou depois do código.

  **O que não foi testado:** a fila de verdade, o Ollama e a retirada do modelo da memória. É a prova da seção 5, item 2. A página não foi aberta num navegador; a frase da cobertura foi conferida com o JavaScript da própria página.
- Comandos executados: as quatro ferramentas do gate; a comparação da seção 2, com falsos e em pasta temporária; `scripts/entregar.sh --documentos` (o brief) e `scripts/entregar.sh 045`. Nenhum comando da fábrica, do porteiro, da medição, da API ou do modelo local.
- Lista de arquivos para `git add` e texto do commit:

```
AGENTS_pet_sint.md
CONTEXT_pet_sint.md
ESTADO_ATUAL_pet_sint.md
LEIA-ME.md
config/config.toml
docs/ARQUITETURA.md
docs/PLANO.md
docs/docs/doc_045_modelo_local_na_fila_do_porteiro_2026-12-24.md
docs/docs/pendencias_para_o_computador.md
docs/roteiros/roteiro_ensaio_2026-11-21.md
fabrica/__main__.py
fabrica/comum/arquivos.py
fabrica/comum/formatos.py
fabrica/comum/modelo_local.py
fabrica/comum/porteiro_cliente.py
fabrica/estado.py
fabrica/interface/revisao.html
fabrica/pendencia.py
scripts/medir_modelo_local.py
testes/apoio_config.py
testes/conftest.py
testes/test_adaptacao_aos_padroes.py
testes/test_cerca.py
testes/test_conferencia_etapas.py
testes/test_correcoes_antes_do_ensaio.py
testes/test_estado.py
testes/test_integracao.py
testes/test_medicao_modelo_local.py
testes/test_modelo_local.py
testes/test_pendencia.py
testes/test_vez_do_modelo_local.py

Brief 045: o modelo local entra na fila do porteiro

A fábrica pede a vez ao porteiro antes de usar o modelo local, pelo arquivo
pronto dele, e devolve ao terminar; sem a vez, nada é enviado. O avancar leva
todas as peças até a conferência local e faz todas num lote, com uma vez só.
Quando a vez não vem, o aviso sai na hora e no fim do comando. A medição do
modelo local segue a mesma regra. Do 046: rótulo próprio para o trecho
adaptado de um aprovado, preparar guarda as validações da rodada, e o quadro
da cobertura não mostra comando no ensaio.

Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>
```

- Pendências e decisões que ficaram abertas:
  1. **Do responsável:** a seção 5.
  2. **`ESTADO_ATUAL_pet_sint.md`, seção 3:** diz que a base em paralelo, se aprovada, "vira o brief 044". Esse número já foi usado; será o próximo livre.
  3. **Resolvidas aqui, do relatório do 046:** o item 3 (`preparar` com rodada aberta) e o item 8 (`AGENTS_pet_sint.md` §3).
- Resumo, Doing, Backlog e Done do `docs/PLAN.md` atualizados: não: desde o brief 030 o estado fica em `ESTADO_ATUAL_pet_sint.md`, atualizado.
