# Relatório do brief 054 — Propagação das correções para o banco inteiro

Data: 2026-12-26. Executor: Claude Opus 5.6.

## 1. O que mudou para o responsável

- A correção feita na página agora chega às petições-modelo, às 1.486 petições dos lotes e às rodadas aprovadas. Antes, só chegava às 20 petições-modelo.
- "Aplicar revisão" tem dois passos. Primeiro a IA lê o que é novo, o que custa alguns centavos. Depois a página mostra, por correção, quantas petições mudam de graça, quantos trechos a IA vai ler e o custo máximo. Nada muda antes de "Confirmar".
- O botão novo "Levar ao banco o que já foi decidido" faz só as trocas que não precisam da IA. Não custa nada.
- O filtro novo "Banco inteiro" mostra o que cada correção fez, com o antes e o depois, "Desfazer em todas", "Desfazer nesta" e "Aplicar de novo".
- O filtro novo "Dúvidas" faz uma pergunta por texto igual. Responder é opcional, e nada disso conta em "a revisar".
- Os ensaios `e01` e `e02` saíram do seletor. Uma linha diz que estão guardados.
- Os originais dos lotes e das rodadas nunca mudam. O texto corrigido fica em `saida/acervo/versoes/`.

## 2. Prova com os dados reais, em cópia, sem API

Cópias de `~/github/pet_sint` e `~/github/pet_sint_lotes` numa pasta temporária, com o código novo e sem chave da API. O botão foi acionado pelas rotas da própria página. A contagem final foi feita por um programa à parte, que compara cada petição com o original, palavra por palavra.

| Medida | Esperado | Encontrado |
|---|---|---|
| Petições com versão nova | 1.135 | 1.135 |
| Trocas | 1.195 | 1.195 |
| Petições com diferença fora do número do juízo | 0 | 0 |
| Números que ficaram sem trocar | 0 | 0 |
| Originais iguais (SHA-256 de 5.595 arquivos) | todos | todos |
| Arquivos que já existiam em `saida/` e mudaram | 0 | 0 |
| "A revisar" da `b01` | sem mudança | 53 antes e 53 depois |
| Ensaios antigos fora do seletor | 2 | 2 |

Trocas pela palavra seguinte: Vara 923, Região 76, Juizado 74, Turma 44, Câmara 40, Zona 14, Junta 13, Seção 11.

As 1.195 trocas estão em 1.160 trechos, porque alguns trechos têm mais de um número. O botão levou 3,7 segundos. Clicado de novo, não achou nada a fazer. "Desfazer em todas" levou 1,2 segundo e devolveu o texto original às 1.135. A cópia foi apagada.

A página também foi aberta num Chrome separado, com dados falsos: a tela do alcance, a do resultado, o antes e depois, as dúvidas e o desfazer.

## 3. Decisões de construção

Onde o brief deixava mais de um caminho:

1. **O motivo e a versão correta da mesma reprovação são uma causa só.** O trecho parecido é olhado uma vez, e não duas.
2. **Trecho aprovado pelo responsável** não muda pelas trocas das camadas 1 e 2 de uma correção. A regra de forma muda, e a aprovação continua. Na camada 3, vale o que já valia antes.
3. **O que foi desfeito não volta sozinho** na aplicação seguinte. Volta pelo botão "Aplicar de novo", que o brief não citava, mas o aceite 9 exige poder aplicar, desfazer e aplicar outra vez.
4. **Triagem com um número faltando duas vezes:** as respostas que vieram valem, e só o que faltou vira dúvida. Resposta repetida ou ilegível duas vezes: o grupo inteiro vira dúvida.
5. **A regra de forma também acerta a versão correta** antes de ela virar modelo para as outras petições.
6. **No Terminal** (`revisao --aplicar`), a classificação também acontece antes da pergunta. Responder "n" não a perde.
7. **Versão correta com norma fora da lista** continua recusada já na gravação, pela regra do brief 047. Por isso ela nem chega às camadas.
8. **`revisar --rodada e02`** ainda abre o ensaio antigo, se pedido pelo nome.
9. O arquivo `saida/correcoes/origens_concluidas.jsonl` não é mais gravado: o que falta olhar é calculado a cada aplicação.

## 4. Arquivos fora da lista do brief, e por quê

- `fabrica/comum/arquivos.py`, `fabrica/estado.py`, `fabrica/__main__.py`: a leitura da pasta dos lotes tem de passar pelo arquivo que fala com o disco e ser entregue por parâmetro (AGENTS, seção 3).
- `fabrica/comum/gasto.py`: o limite por aplicação.
- `testes/test_base.py`, `testes/apoio_acervo.py`: as respostas falsas das duas tarefas novas e os lotes falsos.
- `fabrica/pendencia.py` estava na lista e não precisou mudar.

## 5. Testes antigos que mudaram, e por quê

- `test_atualizacao.py`: a reprovação só com versão correta agora também é classificada; motivo e versão contam como uma causa.
- `test_interface.py`, `test_revisao_fabrica.py`, `test_revisao_trechos.py`: a classificação vem antes da estimativa, e a triagem acrescenta um pedido. A página tem dois filtros, um botão e uma linha a mais.
- `test_enderecamento.py`: a função que o teste interrompia foi substituída por `propagacao.propagar`.

## RELATÓRIO FINAL

- Brief executado: 054, "Propagação das correções para o banco inteiro".
- Arquivos criados: `fabrica/acervo.py`, `fabrica/propagacao.py`, `instrucoes/triar_trechos.md`, `instrucoes/confirmar_troca.md`, `dados/acervo/regras_de_forma.json`, `testes/apoio_acervo.py`, `testes/test_acervo.py`, `testes/test_propagacao.py`, este relatório. O brief, que não estava no git, entra nesta entrega.
- Arquivos alterados (com resumo da mudança em uma linha cada):
  - `fabrica/atualizacao.py`: a troca sem IA nas petições-modelo; a escolha dos trechos saiu para `propagacao.py`;
  - `fabrica/revisao_trechos.py` e `fabrica/revisao_fabrica.py`: classificar antes, estimar por correção, aplicar no banco inteiro, ensaios antigos;
  - `fabrica/comum/formatos.py`: os quatro campos da classificação e os formatos do banco inteiro;
  - `fabrica/comum/gasto.py`: o limite por aplicação;
  - `fabrica/comum/arquivos.py`, `fabrica/estado.py`, `fabrica/__main__.py`: a pasta dos lotes, só para leitura;
  - `fabrica/interface/servidor.py` e `fabrica/interface/revisao.html`: as rotas e as telas da seção 5 do brief;
  - `instrucoes/classificar_correcao.md`: os quatro campos novos;
  - `config/config.toml`: as duas tarefas e a seção `[acervo]`;
  - `testes/`: o que a seção 5 deste relatório diz;
  - `docs/ARQUITETURA.md`, `docs/PLAN.md`, `ESTADO_ATUAL_pet_sint.md`, `CONTEXT_pet_sint.md`, `docs/docs/pendencias_para_o_computador.md`: a seção 7.11 e as linhas do brief.
- Arquivos preservados literalmente na área afetada: `fabrica/pendencia.py`, `instrucoes/atualizar_trecho.md`, `instrucoes/base_conferencia.md`; `saida/`, `peticoes_para_aprovar/` e `~/github/pet_sint_lotes`, só lidos.
- Testes rodados e resultado (com a saída colada):

```
ruff check                    All checks passed!
ruff format --check           242 files already formatted
mypy fabrica revisao_lotes    Success: no issues found in 56 source files
pytest testes, em 10 partes simultâneas: 2.091 passed (7 + 24 + 66 + 118 + 146 + 236 + 183 + 225 + 824 + 262)
```

  O `scripts/entregar.sh 054` roda o gate inteiro de novo antes dos commits. Os testes de aceite foram escritos depois do motor, e não antes, como o método manda. Eles acharam um erro no pedido de triagem, que foi corrigido.
- Comandos executados: as ferramentas do gate, a prova em cópia e `scripts/entregar.sh 054`. Nenhuma chamada à API nem ao modelo local.
- Lista de arquivos para `git add` e texto do commit:

```
CONTEXT_pet_sint.md
ESTADO_ATUAL_pet_sint.md
config/config.toml
dados/acervo/regras_de_forma.json
docs/ARQUITETURA.md
docs/PLAN.md
docs/briefs/brief_054_propagacao_das_correcoes_para_o_banco_inteiro_2026-12-26.md
docs/docs/doc_054_propagacao_das_correcoes_para_o_banco_inteiro_2026-12-26.md
docs/docs/pendencias_para_o_computador.md
fabrica/__main__.py
fabrica/acervo.py
fabrica/atualizacao.py
fabrica/comum/arquivos.py
fabrica/comum/formatos.py
fabrica/comum/gasto.py
fabrica/estado.py
fabrica/interface/revisao.html
fabrica/interface/servidor.py
fabrica/propagacao.py
fabrica/revisao_fabrica.py
fabrica/revisao_trechos.py
instrucoes/classificar_correcao.md
instrucoes/confirmar_troca.md
instrucoes/triar_trechos.md
testes/apoio_acervo.py
testes/test_acervo.py
testes/test_atualizacao.py
testes/test_base.py
testes/test_enderecamento.py
testes/test_interface.py
testes/test_propagacao.py
testes/test_revisao_fabrica.py
testes/test_revisao_trechos.py

Brief 054: propagação das correções para o banco inteiro

A correção feita na página chega às petições-modelo, às petições dos lotes
e às rodadas aprovadas, em três camadas: texto igual, troca de forma e
leitura pela IA. Os originais não mudam; as versões ficam em saida/acervo/.
Limite de US$ 10,00 por aplicação, desfazer e dúvidas agrupadas.

Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>
```

- Pendências e decisões que ficaram abertas:
  1. **Do responsável:** trazer a entrega para `~/github/pet_sint` e clicar em "Levar ao banco o que já foi decidido".
  2. **A camada 3 nunca rodou com a IA de verdade.** Os testes usam respostas falsas, porque a sessão não podia chamar a API. Na primeira correção com leitura, vale abrir alguns "antes e depois" antes de seguir.
  3. O custo mostrado é o pior caso e fica bem acima do gasto real.
  4. O próximo ensaio já nasce com este código e com `dados/acervo/`, que entra nos arquivos congelados.
- Resumo, Doing, Backlog e Done do `docs/PLAN.md` atualizados: sim, só o Done.
