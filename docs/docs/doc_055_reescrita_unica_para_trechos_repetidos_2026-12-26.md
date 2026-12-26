# Relatório do brief 055 — Trecho repetido é reescrito uma vez só

Data: 2026-12-26. Executor: Claude Opus 5.6.

## 1. O que mudou para o responsável

- O trecho idêntico em várias petições dos lotes ou das rodadas, quando a correção não depende do caso, é reescrito e confirmado uma vez. O texto novo vai para todas, depois de o programa conferir cada uma.
- Se a IA não confirmar o texto, o grupo inteiro vira uma pergunta só em "Dúvidas".
- A petição que entrar depois com o mesmo texto recebe o novo sem pedido à IA.
- Antes de aplicar, a página mostra o custo provável junto do máximo. Se tudo não couber numa aplicação de US$ 10,00, ela avisa.

## 2. Prova com os dados reais, em cópia, sem API

Cópias de `~/github/pet_sint` e `~/github/pet_sint_lotes`, sem chave da API, pelas rotas da página. A IA falsa respondeu sempre que o trecho muda e que o texto novo vale para todas. As duas correções foram feitas na B01, uma em cada cópia, e olharam todos os trechos do elemento.

| Medida | Representação processual (C04) | Intimação em nome do advogado (C10) |
|---|---|---|
| Textos para a triagem ler | 150 | 12 |
| Trechos alcançados | 1.362 | 394 |
| **Pedidos à IA, ao todo** | **331** | **60** |
| Classificar a correção | 1 | 1 |
| Triagem | 8 | 1 |
| Reescrever, lotes | 142 | 10 |
| Confirmar, lotes | 142 | 10 |
| Reescrever, petições-modelo | 19 | 19 |
| Conferir, petições-modelo | 19 | 19 |
| Pedidos que o código do 054 faria | 2.733 | 790 |
| **Petições mudadas** | **1.344** (1.325 dos lotes e 19 modelos) | **394** (375 dos lotes e 19 modelos) |
| Dúvidas | 0 | 0 |
| Custo provável | US$ 19,43 | US$ 4,37 |

- A linha do 054 é conta, e não medição: uma reescrita e uma confirmação por trecho.
- Os 142 textos do C04 são 55 repetidos e 87 que só aparecem numa petição. Os do C10 são 4 repetidos e 6 únicos.
- O custo provável do C04 não cabe em US$ 10,00. São duas aplicações, e a página avisa. A média usada vem de só 2 chamadas reais de `atualizar_trecho`; ela fica melhor com o uso.
- Fora do trecho corrigido, nenhuma petição dos lotes mudou. Os originais ficaram iguais (SHA-256).
- Na primeira passagem, a IA falsa respondia mal à conferência de 8 petições-modelo. A tabela é da segunda passagem, em cópias novas, em que a prova aceita essa resposta falsa. O código testado foi o mesmo.
- As cópias foram apagadas.

## 3. Decisões de construção

1. **Um pedido de reescrita mesmo.** No trecho sozinho, o texto que o programa reprova tem um segundo pedido. No grupo, o brief fala em um pedido: se o programa reprova o texto em todas as petições, o grupo vira uma dúvida, sem segundo pedido.
2. **A petição reprovada pelo programa** sai do grupo antes da confirmação. Se o resto também não for confirmado, são duas perguntas: a dela e a do grupo.
3. **Só o texto decidido em grupo** serve à petição que entra depois. O que foi reescrito para uma petição só não foi confirmado para as outras.
4. **Se a IA responde que o trecho do grupo não precisa mudar**, a resposta vale para todas.
5. **A decisão é gravada antes da primeira troca**, em `saida/acervo/reescritas.jsonl`. Uma queda em qualquer ponto não repete pedido.
6. **O custo máximo não mudou**, como o brief manda: continua a contar uma reescrita por petição.
7. **O custo provável antes da triagem** supõe que todo texto muda e serve a todas as petições que o têm. A página diz isso. Se muitos textos dependerem do caso, o custo passa dele.

## 4. Arquivos fora da lista do brief, e por quê

- `config/config.toml`: o número de petições na confirmação (3), porque limite não fica no código (AGENTS, seção 3).
- `ESTADO_ATUAL_pet_sint.md` e `CONTEXT_pet_sint.md`: a linha do brief e o número de testes.

## RELATÓRIO FINAL

- Brief executado: 055, "Trecho repetido é reescrito uma vez só".
- Arquivos criados: este relatório. O brief, que não estava no git, entra nesta entrega.
- Arquivos alterados (com resumo da mudança em uma linha cada):
  - `fabrica/propagacao.py`: a reescrita única, a petição nova sem pedido e o custo provável;
  - `fabrica/comum/formatos.py`: `vale_para_todas` e `ReescritaUnica`;
  - `fabrica/interface/servidor.py` e `fabrica/interface/revisao.html`: o custo provável e as petições com texto já reescrito;
  - `instrucoes/triar_trechos.md` e `instrucoes/confirmar_troca.md`: as frases do brief;
  - `config/config.toml`: `peticoes_por_confirmacao`;
  - `testes/test_propagacao.py` e `testes/test_interface.py`: o aceite;
  - `docs/ARQUITETURA.md`, `docs/PLAN.md`, `ESTADO_ATUAL_pet_sint.md` e `CONTEXT_pet_sint.md`.
- Arquivos preservados literalmente na área afetada: `fabrica/acervo.py`, `fabrica/atualizacao.py`, `fabrica/revisao_trechos.py`, `instrucoes/atualizar_trecho.md`, `dados/acervo/regras_de_forma.json`; `saida/`, `peticoes_para_aprovar/` e `~/github/pet_sint_lotes`, só lidos.
- Testes rodados e resultado (com a saída colada): os testes de aceite foram escritos antes do código e falharam antes dele (19 falhas).

```
ruff check                    All checks passed!
ruff format --check           244 files already formatted
mypy fabrica revisao_lotes    Success: no issues found in 56 source files
pytest testes, em 10 partes simultâneas: 2.113 passed (7 + 24 + 423 + 147 + 102 + 238 + 206 + 471 + 244 + 251)
```

  O `scripts/entregar.sh 055` roda o gate inteiro de novo antes dos commits.
- Comandos executados: as ferramentas do gate, a prova em cópia e `scripts/entregar.sh 055`. Nenhuma chamada à API nem ao modelo local.
- Lista de arquivos para `git add` e texto do commit:

```
CONTEXT_pet_sint.md
ESTADO_ATUAL_pet_sint.md
config/config.toml
docs/ARQUITETURA.md
docs/PLAN.md
docs/briefs/brief_055_reescrita_unica_para_trechos_repetidos_2026-12-26.md
docs/docs/doc_055_reescrita_unica_para_trechos_repetidos_2026-12-26.md
fabrica/comum/formatos.py
fabrica/interface/revisao.html
fabrica/interface/servidor.py
fabrica/propagacao.py
instrucoes/confirmar_troca.md
instrucoes/triar_trechos.md
testes/test_interface.py
testes/test_propagacao.py

Brief 055: trecho repetido é reescrito uma vez só

O texto idêntico em várias petições, cuja correção não depende do caso, tem
um pedido de reescrita e um de confirmação, e vai para todas depois da
conferência do programa em cada uma. A página mostra o custo provável.

Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>
```

- Pendências e decisões que ficaram abertas:
  1. **Do responsável:** trazer a entrega para `~/github/pet_sint` antes da primeira correção.
  2. **A IA de verdade ainda não respondeu a `vale_para_todas`.** Na primeira correção com grupo, vale abrir alguns "antes e depois" de tipos de peça diferentes.
  3. **Petição nova de um tipo que o grupo não tinha** também recebe o texto sem pedido, porque o brief diz "sem pedido nenhum". Só o programa a confere. Se o responsável preferir, um brief pode exigir a triagem nesse caso.
  4. `instrucoes/atualizar_trecho.md` não estava na lista e não mudou. Ela não diz à IA que o texto vai para várias petições; o pedido só lista onde o trecho aparece. A confirmação com até três petições é a trava.
- Resumo, Doing, Backlog e Done do `docs/PLAN.md` atualizados: sim, só o Done.
