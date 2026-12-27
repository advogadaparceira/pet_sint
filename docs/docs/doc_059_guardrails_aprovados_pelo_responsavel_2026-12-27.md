# Relatório do brief 059 — Guardrails aprovados pelo responsável, e correção só nesta petição

Data: 2026-12-27. Executor: Claude Opus 5.6.

## 1. O que mudou para o responsável

- **Guardrail só vale depois de aprovado.** A regra que a IA escreve a partir de uma correção não entra mais sozinha nas próximas petições. Ela espera na aba "Guardrails", onde o responsável aprova, corrige o texto (salvar já aprova) ou desliga.
- **As petições que já existem não esperam a aprovação.** A correção continua sendo levada a elas em "Aplicar revisão", com o custo antes.
- **"Procurar erros repetidos nos lotes":** a IA lê, num pedido só, os problemas já confirmados e propõe regras. Nenhuma vale sem aprovação, e nenhuma petição existente muda.
- **"Corrigir só esta petição":** o texto entra só nela, sem IA, sem custo e sem regra nova. A versão correta sem motivo tem o mesmo efeito.
- **Dois avisos, que não impedem:** dado da versão correta que não está na petição nem na ficha; e reprovação que repete o motivo da correção já feita naquele trecho.
- **A conferência julga norma por norma.** Uma norma que não sustenta a frase recusa a troca, mesmo que a resposta geral diga que serve.

## 2. Prova com os dados reais, em cópia, sem API nem modelo local

Chamadas durante a prova: API 0, LLM local 0, porteiro 0.

| Item | Resultado |
|---|---|
| (a) A aba | K0001 e K0002 esperando. A K0001 tem o texto sugerido e três normas com o link oficial |
| (b) O pedido das propostas | **282 problemas de 249 petições**; custo provável **US$ 0,52** e máximo **US$ 1,43** |
| (c) Correção só na B07 (trecho 9, com motivo) | das **1.506 petições, só a B07 mudou**; nenhuma regra criada; custo US$ 0,00 |
| (d) A página com o que foi aplicado em 26/12 | abre com as rodadas b01, e01 e e02, as causas F0001, K0001 e K0002 e os 2 casos difíceis |

**O que a prova não mede:** a qualidade das regras propostas e da conferência norma por norma. Nenhuma IA foi chamada.

## 3. Decisões de construção

1. **Norma no texto do guardrail.** Só a que o responsável acrescenta é liberada. A que a IA escreveu e não está na lista continua barrada, mesmo com a regra aprovada, e o cartão a mostra em amarelo.
2. **O texto corrigido só numa petição não serve de exemplo para as próximas.** As normas que ele cita entram na lista do responsável, como no brief 056, e o trecho reprovado sai do banco.
3. **Na petição do ensaio ou da rodada,** o texto não muda (regra do brief 046). A correção "só nesta" fica registrada.
4. **A regra do programa** (a que procura um padrão no texto) só marca petições "a refazer" e retira exemplos na primeira aplicação depois de aprovada. Desligá-la não devolve o exemplo já retirado.
5. **Versão correta sem motivo aplicada antes deste brief** continua valendo para as outras petições, como foi aplicada. Só as novas ficam na petição delas.
6. **Proposta com o mesmo texto de uma regra existente** é descartada.
7. **Dois valores a mais no `config.toml`:** `saida_provavel_tokens` (6.000), usado só no custo provável, e a lista dos quatro alarmes falsos.

## 4. Diferenças da lista de arquivos do brief

- `fabrica/conferencia/regras.py` estava na lista e **não precisou mudar**: ele usa a função que agora só recebe as regras aprovadas.
- `ESTADO_ATUAL_pet_sint.md` e `CONTEXT_pet_sint.md` não estavam na lista. Entraram a linha do brief e o número de testes, porque são os documentos que o executor lê primeiro.

## 5. Testes

- Os dois arquivos do aceite foram escritos antes do código, mas não foram rodados antes dele.
- **Um defeito do código novo foi achado e corrigido:** com a aplicação interrompida e a versão correta trocada antes da retomada, o motivo se perdia, e a correção que devia ir às outras ficava só na petição.
- **35 testes antigos falharam na primeira execução inteira** e foram adaptados. Os motivos: a regra agora só vale aprovada; a versão correta sem motivo não vai às outras petições; os textos da página mudaram; e há rotas novas.
- **Ajuste feito depois do gate colado abaixo:** o cartão do trecho corrigido só naquela petição dizia "vira modelo", o que não é verdade. A frase foi corrigida, com teste.

## RELATÓRIO FINAL

- Brief executado: 059, "Guardrails aprovados pelo responsável, e correção só nesta petição".
- Arquivos criados: `fabrica/guardrails.py`, `instrucoes/propor_guardrails.md`, `dados/guardrails/textos_sugeridos.json`, `testes/test_guardrails.py`, `testes/test_so_esta_peticao.py` e este relatório. O brief, que não estava no git, entra nesta entrega.
- Arquivos alterados (com resumo da mudança em uma linha cada):
  - `config/config.toml`: a tarefa `propor_guardrails` e a seção `[guardrails]`;
  - `fabrica/comum/formatos.py`: a decisão, a proposta, a leitura dos problemas, a norma conferida e a marca "só esta petição";
  - `fabrica/base.py`: a redação e a conferência da base usam só as regras aprovadas;
  - `fabrica/elementos.py`: o id `G` e o texto que não serve de exemplo;
  - `fabrica/revisao_trechos.py`: a linha "Só esta petição", os dois avisos e a reconferência com as regras aprovadas;
  - `fabrica/atualizacao.py`: a versão que fica só na petição dela;
  - `fabrica/propagacao.py`: o texto aprovado na escrita e na conferência, e o julgamento norma por norma;
  - `fabrica/revisao_fabrica.py`: as regras congeladas, com o texto, na abertura da rodada;
  - `fabrica/__main__.py`: o aviso de quantas regras esperam, ao abrir ensaio ou rodada;
  - `fabrica/interface/servidor.py` e `fabrica/interface/revisao.html`: a aba, o botão novo, os avisos e os textos dos campos;
  - `instrucoes/conferir_trocas.md`: norma por norma, antes da troca;
  - os doze arquivos de testes antigos adaptados e os documentos do manifesto.
- Arquivos preservados literalmente na área afetada: `fabrica/conferencia/regras.py`, `fabrica/comum/porteiro_cliente.py`, `fabrica/comum/api_claude.py`, `fabrica/comum/modelo_local.py`; `saida/`, `peticoes_para_aprovar/` e `~/github/pet_sint_lotes`, só lidos.
- Testes rodados e resultado (com a saída colada):

```
== ruff check
All checks passed!
== ruff format --check
266 files already formatted
== mypy fabrica revisao_lotes
Success: no issues found in 57 source files
== pytest testes
======================= 2335 passed in 326.59s (0:05:26) =======================
```

  Depois dessa execução mudaram a frase do cartão, três textos da página, o teste da frase e os documentos. Os testes dos guardrails, da correção só nesta petição, da página e das duas revisões foram repetidos:

```
164 passed in 106.51s (0:01:46)
```

  A página foi aberta no Chrome sem janela, com a cópia dos dados reais: a aba, "Corrigir o texto", a janela do custo e o cartão com "Corrigir só esta petição". As fotos são de antes do ajuste dos textos.

  O `scripts/entregar.sh 059` roda o gate inteiro de novo antes dos commits.
- Comandos executados: as ferramentas do gate, a prova em cópia, a página no Chrome sem janela e `scripts/entregar.sh 059`. Nenhuma chamada à API nem ao modelo local.
- Lista de arquivos para `git add` e texto do commit:

```
CONTEXT_pet_sint.md
ESTADO_ATUAL_pet_sint.md
config/config.toml
dados/guardrails/textos_sugeridos.json
docs/ARQUITETURA.md
docs/PLAN.md
docs/briefs/brief_059_guardrails_aprovados_pelo_responsavel_e_correcao_so_nesta_peticao_2026-12-26.md
docs/docs/doc_059_guardrails_aprovados_pelo_responsavel_2026-12-27.md
docs/docs/pendencias_para_o_computador.md
fabrica/__main__.py
fabrica/atualizacao.py
fabrica/base.py
fabrica/comum/formatos.py
fabrica/elementos.py
fabrica/guardrails.py
fabrica/interface/revisao.html
fabrica/interface/servidor.py
fabrica/propagacao.py
fabrica/revisao_fabrica.py
fabrica/revisao_trechos.py
instrucoes/conferir_trocas.md
instrucoes/propor_guardrails.md
testes/test_api_le_e_confere.py
testes/test_atualizacao.py
testes/test_base.py
testes/test_enderecamento.py
testes/test_guardrails.py
testes/test_interface.py
testes/test_norma_do_responsavel.py
testes/test_propagacao.py
testes/test_redacao.py
testes/test_revisao_fabrica.py
testes/test_revisao_trechos.py
testes/test_so_esta_peticao.py
testes/test_sugestao_elemento.py
testes/test_variantes.py

Brief 059: guardrails aprovados pelo responsável, e correção só nesta petição

A regra que nasce de uma correção só vale para as próximas petições
depois de aprovada na página. A IA pode propor regras a partir dos
problemas confirmados nos lotes, também à espera da aprovação. A correção
pode ficar numa petição só, sem IA. A conferência das trocas julga norma
por norma.

Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>
```

- Pendências e decisões que ficaram abertas:
  1. **Do responsável: decidir a K0001 e a K0002** na aba "Guardrails". Até lá, nenhuma das duas vale para as próximas petições. Convém decidir antes do próximo ensaio.
  2. **Do responsável, se quiser: "Procurar erros repetidos nos lotes".** Gasta API: provável de US$ 0,52, máximo de US$ 1,43.
  3. **A conferência norma por norma nunca rodou com a API de verdade.** A resposta ficou maior, e o teto de 8.000 tokens de saída, que é do brief 058, foi mantido. Se a resposta não couber, há um reenvio, e depois os trechos viram casos difíceis.
  4. **Aplicação interrompida com a versão correta trocada antes da retomada** pode criar uma segunda correção com o mesmo motivo. O brief não trata disso.
- Resumo, Doing, Backlog e Done do `docs/PLAN.md` atualizados: sim, só o Done.
