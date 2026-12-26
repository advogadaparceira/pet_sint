# Relatório do brief 056 — O responsável não fica preso à lista de normas

Data: 2026-12-26. Executor: Claude Opus 5.6.

## 1. O que mudou para o responsável

- O que ele escreve numa correção, ou na resposta a uma dúvida, é gravado e aplicado, com qualquer lei, súmula ou julgado. Só não é gravado o que quebraria o arquivo (linha começada por `## ` ou `<!--`, por exemplo), e a mensagem diz o que mudar.
- A norma que ele cita e que não está na tabela passa a valer na fábrica. A página diz em uma linha, na barra de baixo: "Norma nova na fábrica: art. 39, III, do CDC. Vai valer para as próximas petições."
- O que ele digita fica guardado no navegador até ser salvo. Se a gravação falhar ou a página fechar, volta ao campo.
- A IA continua proibida de inventar norma. Ao levar uma correção às outras petições, ela recebe a lista do que pode citar.
- A correção que pede fundamento legal só faz a IA ler as seções que não citam norma nenhuma.

## 2. Prova com os dados reais, em cópia, sem API

Cópias de `~/github/pet_sint` e `~/github/pet_sint_lotes`, sem chave da API, pelas rotas da página, com a classificação simulada (`falta_de_norma` verdadeiro) e o motivo que o responsável já tinha escrito na B07, trecho 9.

| Pergunta | Resultado |
|---|---|
| O caso real foi gravado? | **Sim**, e a página devolveu "art. 39, III, do CDC" como norma nova |
| Foi aplicado? | **Sim**, literalmente, na versão r4 da B07, sem aviso |
| Norma acrescentada | art. 39, caput, III, do CDC, com o link do Planalto e o resumo da lista dos lotes |
| Trechos que a IA leria | **88**: 2 da base (B01 e B09) e 86 dos lotes |
| Pedidos para ler os 88 | 5 |
| Custo de ler | até US$ 1,87 |
| Custo provável, se todos os 88 mudassem | US$ 10,18 |

- **A contagem do brief confere:** nos lotes, 2.185 trechos C12 em 908 seções; 76 seções, em 64 petições, sem norma. Os 86 trechos são os parágrafos marcados dessas 76 seções.
- Na base, são 3 seções sem norma: a própria B07, trecho 9, e uma na B01 e outra na B09.
- Os US$ 10,18 supõem que todo trecho muda. A triagem deve dizer `mantem` nos que só tratam de fato, conta ou bens, e o custo cai. Como passa do limite de US$ 10,00 por aplicação, a página avisa que podem ser precisas duas.
- Na aplicação, a IA falsa respondeu `mantem` a tudo: a prova mede o alcance, e não a qualidade do que a IA escreveria.
- Os lotes ficaram iguais (SHA-256). A cópia foi apagada.

**O leitor de citações.** Reli em memória, com o leitor antigo e o novo, 1.943 textos: as petições dos lotes, as petições-modelo com as versões delas e os exemplos do banco. Nenhuma diferença. As formas novas ("inc. III do art. 39", "alínea a do inciso II do art. 5º") não aparecem em nenhum deles.

## 3. Decisões de construção

1. **"Vale exatamente o que ele citou"** inclui o parágrafo: "art. 39, III" é o inciso III do caput. "Súmula 9.999 do STJ" não libera a de mesmo número do STF.
2. **Lei fora de todas as listas** entra com o nome que ele escreveu ("Lei 99.999/2030"). **Artigo sem o nome da lei** é gravado no texto, mas não vira norma, porque não se sabe de que lei é.
3. **A lista é acertada a cada aplicação** e a cada resposta a uma dúvida: o programa compara o que ele escreveu e ainda vale com o que está no arquivo, e acrescenta `entrou` ou `saiu`. Repetir não grava nada. O arquivo tem dois campos além dos do brief, a correção e a situação, sem os quais não dá para saber quando a norma sai.
4. **O que tira uma norma** é desfazer ou trocar a decisão no cartão do trecho. O botão "Desfazer em todas", do banco inteiro, devolve o texto às petições, mas a decisão continua valendo, e a norma fica.
5. **Normas da petição e da ficha:** a IA pode repetir no trecho novo o que a petição já cita. Nas petições-modelo a conferência não ficou mais larga: vale a tabela mais as normas do responsável.
6. **Rascunho no navegador**, por endereço. Se a página abrir em outra porta, porque a 8765 está ocupada, o rascunho só reaparece quando ela voltar à 8765.

## 4. Arquivos fora da lista do brief, e por quê

- `fabrica/conferencia/regras.py`, `fabrica/publicacao.py` e `fabrica/erros_plantados.py`: conferem citações dentro de uma rodada e precisam das normas que valiam na abertura dela.
- `ESTADO_ATUAL_pet_sint.md` e `CONTEXT_pet_sint.md`: a linha do brief e o número de testes.

## 5. Testes que mudaram por causa da decisão

Seis testes diziam que o texto do responsável era recusado; agora dizem que é aceito. São quatro em `test_norma_inventada.py` (047) e dois em `test_propagacao.py` (054). Os testes do 047 sobre texto da IA ficaram iguais.

## RELATÓRIO FINAL

- Brief executado: 056, "O responsável não fica preso à lista de normas".
- Arquivos criados: `testes/test_norma_do_responsavel.py` e este relatório. O brief, que não estava no git, entra nesta entrega.
- Arquivos alterados (com resumo da mudança em uma linha cada):
  - `fabrica/conferencia/citacoes.py`: as formas novas de citar e as normas do responsável junto da tabela;
  - `fabrica/comum/formatos.py`: `NormaDoResponsavel`, `falta_de_norma` e as normas da rodada;
  - `fabrica/propagacao.py`: a lista de normas dele, a lista no pedido à IA, o aviso no lugar da recusa e o alcance por falta de norma;
  - `fabrica/acervo.py`: a seção do trecho, as normas da ficha, o link e o resumo de cada norma;
  - `fabrica/atualizacao.py`, `fabrica/elementos.py`, `fabrica/revisao_trechos.py` e `fabrica/revisao_fabrica.py`: sem recusa ao texto dele; normas congeladas na rodada; normas novas no resultado;
  - `fabrica/base.py`: as normas dele no material da conferência por IA;
  - `fabrica/conferencia/regras.py`, `fabrica/publicacao.py` e `fabrica/erros_plantados.py`: as normas da rodada;
  - `fabrica/interface/servidor.py` e `fabrica/interface/revisao.html`: a linha da norma nova, o rascunho guardado e os avisos da resposta a uma dúvida;
  - `instrucoes/atualizar_trecho.md`, `instrucoes/classificar_correcao.md` e `instrucoes/triar_trechos.md`: as frases do brief;
  - `testes/test_norma_inventada.py` e `testes/test_propagacao.py`: os seis testes da seção 5;
  - `testes/test_interface.py`: a linha nova na lista de partes da página;
  - `docs/ARQUITETURA.md`, `docs/PLAN.md`, `ESTADO_ATUAL_pet_sint.md` e `CONTEXT_pet_sint.md`.
- Arquivos preservados literalmente na área afetada: `dados/normas/tabela_normas.json`, `dados/normas/formas_de_norma.json`, `instrucoes/confirmar_troca.md`; `saida/`, `peticoes_para_aprovar/` e `~/github/pet_sint_lotes`, só lidos.
- Testes rodados e resultado (com a saída colada): os testes de aceite foram escritos antes do código e falharam antes dele, já na importação do formato novo. A página também foi aberta no Chrome sem janela: o texto digitado voltou depois de fechar e reabrir, e a linha da norma nova apareceu ao salvar.

```
ruff check                    All checks passed!
ruff format --check           249 files already formatted
mypy fabrica revisao_lotes    Success: no issues found in 56 source files
pytest testes, em 9 partes simultâneas: 2.154 passed, 1 failed (7 + 24 + 106 + 189 + 143 + 236 + 622 + 548 + 279)
pytest testes/test_interface.py, depois do acerto: 52 passed
```

  A falha era do teste que lista as partes fixas da página: faltava nele a linha da norma nova. Acertada a lista, o arquivo inteiro passa.

  O `scripts/entregar.sh 056` roda o gate inteiro de novo antes dos commits.
- Comandos executados: as ferramentas do gate, a releitura das citações, a prova em cópia e `scripts/entregar.sh 056`. Nenhuma chamada à API nem ao modelo local.
- Lista de arquivos para `git add` e texto do commit:

```
CONTEXT_pet_sint.md
ESTADO_ATUAL_pet_sint.md
docs/ARQUITETURA.md
docs/PLAN.md
docs/briefs/brief_056_o_responsavel_nao_fica_preso_a_lista_de_normas_2026-12-26.md
docs/docs/doc_056_o_responsavel_nao_fica_preso_a_lista_de_normas_2026-12-26.md
fabrica/acervo.py
fabrica/atualizacao.py
fabrica/base.py
fabrica/comum/formatos.py
fabrica/conferencia/citacoes.py
fabrica/conferencia/regras.py
fabrica/elementos.py
fabrica/erros_plantados.py
fabrica/interface/revisao.html
fabrica/interface/servidor.py
fabrica/propagacao.py
fabrica/publicacao.py
fabrica/revisao_fabrica.py
fabrica/revisao_trechos.py
instrucoes/atualizar_trecho.md
instrucoes/classificar_correcao.md
instrucoes/triar_trechos.md
testes/test_interface.py
testes/test_norma_do_responsavel.py
testes/test_norma_inventada.py
testes/test_propagacao.py

Brief 056: o responsável não fica preso à lista de normas

O texto do responsável é sempre gravado e aplicado, e a norma que ele cita
passa a valer na fábrica enquanto a correção valer. A IA continua proibida
de inventar norma. A correção que pede fundamento legal só lê as seções
que não citam nenhuma.

Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>
```

- Pendências e decisões que ficaram abertas:
  1. **Do responsável:** a versão correta substitui o trecho inteiro, com o subtítulo. O texto do caso real tem uma frase; se ele quiser manter o resto do parágrafo e o "### Da cobrança por serviço não contratado", precisa colá-los no campo. Já era assim antes deste brief.
  2. **Conferência por IA nas rodadas.** Na base, o material da conferência já traz as normas do responsável. No ensaio e na rodada, o programa as aceita, mas os pedidos à redação e aos conferentes ainda levam só o trecho da tabela. Um conferente pode estranhar a norma nova. O brief não trata disso.
  3. **O motivo também conta.** Uma norma citada no motivo para dizer que está errada ("não cite o art. X") também entra na lista, porque o brief manda ler o motivo.
  4. **A correção em texto (`K0001`…) de uma decisão desfeita** continua valendo, como antes, mas a norma dela sai da lista.
  5. **A IA de verdade ainda não respondeu a `falta_de_norma`.** Na primeira aplicação, vale conferir na estimativa se o número de trechos fica perto de 88. Perto de 2.200 quer dizer que ela classificou a correção de outro modo; cancelar não custa mais nada.
  6. **O outro brief com o número 056**, "Norma nova pela página e correção que pede fundamento", não foi executado: o responsável decidiu, em 26/12/2026, que só este vale. O arquivo, que nunca esteve no git, foi movido, sem apagar, para `~/github/referencias/propostas/integracao_pet_sint_pandora_96/`. Ele apontava um defeito de tela que este brief não cobre e que continua aberto: a palavra "null" no quadro "Mesmo trecho nas outras petições".
- Resumo, Doing, Backlog e Done do `docs/PLAN.md` atualizados: sim, só o Done.
