# Relatório do brief 049 — Número do juízo como campo `[Nº]` e art. 18 do CDC

Data: 2026-12-25. Ramo `correcoes-antes-do-ensaio`, em `~/github/pet_sint_043`, sobre o brief 047. A versão 1 (seções 1 a 3) foi entregue em `c32c91a` e `5ae6c85`; a versão 2 é a seção seguinte.

## Versão 2: art. 18 do CDC na tabela de normas

**O que mudou.** Em `dados/normas/tabela_normas.json`, só quatro linhas:

| Campo | Agora |
|---|---|
| Texto do `cdc_art18` | "com **as** indicações constantes do recipiente"; o resto igual |
| Link do `cdc_art18` | o da Câmara dos Deputados |
| Data da conferência do `cdc_art18` | `2026-12-25` |
| Versão da tabela | `2026-12-25-conferida-2` |

Isto substitui a sua decisão de 28/11/2026 (brief 028), que mandava copiar o erro do Planalto. Os outros 55 dispositivos não mudaram, e os links deles continuam no Planalto.

**Quando entra.** Você disse que o ensaio `e02` está encerrado. A correção já pode ser trazida para `~/github/pet_sint`, antes do próximo ensaio. Eu não a trouxe: o pedido era só a entrega no ramo.

**Os aceites.**

| Aceite | Resultado |
|---|---|
| Texto, link e data do `cdc_art18`; nenhum "com a indicações" | Sim, com teste |
| Os outros 55 links no `planalto.gov.br` | Sim, com teste |
| Só quatro linhas de diferença na tabela | Sim: 4 linhas saem e 4 entram |
| Gate verde | Sim |

**Para saber: o comando `conferir_normas.py` do brief 047.** Este brief diz que o Planalto não abre para programa. Se for assim também no seu Mac, os 55 dispositivos do Planalto e quase todas as leis dos lotes vão sair como "não provada", e não como erro. O programa não os confirma nem os recusa. As súmulas e os temas, conferidos pela exportação do claw_precedentes, não dependem disso. Não testei com a internet.

## 1. O que mudou

No endereçamento, a lacuna `___` virou o campo `[Nº]`:

- `AO JUÍZO DO [Nº] JUIZADO ESPECIAL CÍVEL DA COMARCA DE [CIDADE/UF]`
- `AO JUÍZO DA [Nº] VARA CÍVEL DA COMARCA DE [CIDADE/UF]`

A fábrica escreve e exige a fórmula nova, e a conferência recusa a antiga. `[Nº]` entrou na lista de campos, que passou de 16 para 17.

**As petições já escritas ainda não mudaram.** Mudam quando você rodar o comando abaixo.

## 2. Para rodar

Depois de trazer esta entrega para `~/github/pet_sint`, e **antes** de `preparar` e de `ensaio --novo`:

```
cd ~/github/pet_sint
uv run python -m fabrica base --trocar-enderecamento
```

Não gasta API nem usa o modelo local. Cada petição da base ganha uma versão nova, só com o endereçamento trocado; a versão aprovada fica guardada como está. O endereçamento que você já aprovou continua aprovado. Se rodar de novo, a resposta é que não há nada a trocar.

## 3. Os aceites do brief

| Aceite | Resultado |
|---|---|
| Nenhuma fórmula com `___` em `fabrica/`, `dados/` e `instrucoes/` | Sim, com teste |
| Petição antiga ganha versão nova com `[Nº]`; o segundo uso não muda nada | Sim, com dados falsos, em 4 petições dos três tipos |
| O endereçamento aprovado continua aprovado, e nada volta a "a revisar" | Sim, no mesmo teste |
| A conferência aceita a fórmula nova e recusa a antiga | Sim, nas duas fórmulas |
| Gate verde | Sim |

O ensaio com os dados reais é o que está no brief; não o repeti.

## RELATÓRIO FINAL

- Brief executado: 049, versão 2, só a parte B.
- Arquivos criados: nenhum. O brief foi copiado para `docs/briefs/` e registrado antes, com `scripts/entregar.sh --documentos "Brief 049, versão 2"`.
- Arquivos alterados (com resumo da mudança em uma linha cada):
  - `dados/normas/tabela_normas.json`: as quatro linhas;
  - `testes/test_formatos.py`: um teste novo, dos aceites 1 e 2;
  - `ESTADO_ATUAL_pet_sint.md`, `CONTEXT_pet_sint.md`, `docs/PLAN.md`: uma linha cada;
  - `docs/docs/pendencias_para_o_computador.md`: quando trazer a correção;
  - este relatório.
- Arquivos preservados literalmente na área afetada: o brief 028 e o relatório dele; `saida/`.
- Testes rodados e resultado (com a saída colada):

```
antes da mudança na tabela:  1 failed, 269 passed (testes/test_formatos.py)
pytest testes, em 10 partes simultâneas: 2.011 passed (7 + 24 + 50 + 127 + 63 + 134 + 317 + 596 + 527 + 166)
```

  O teste foi escrito antes da mudança. O `scripts/entregar.sh 049` roda o gate inteiro antes dos commits.
- Comandos executados: os testes; `scripts/entregar.sh --documentos` e `scripts/entregar.sh 049`. Nenhuma chamada à API nem ao modelo local, e nenhum acesso às páginas das leis.
- Lista de arquivos para `git add` e texto do commit:

```
CONTEXT_pet_sint.md
ESTADO_ATUAL_pet_sint.md
dados/normas/tabela_normas.json
docs/PLAN.md
docs/docs/doc_049_numero_do_juizo_como_campo_2026-12-25.md
docs/docs/pendencias_para_o_computador.md
testes/test_formatos.py

Brief 049, versão 2: art. 18 do CDC na tabela de normas

O texto volta a "com as indicações constantes do recipiente", e o link, só
nesse dispositivo, passa a ser o da Câmara. Substitui a decisão do brief 028.

Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>
```

- Pendências e decisões que ficaram abertas:
  1. **Do responsável:** trazer a entrega para `~/github/pet_sint` antes do próximo ensaio e, depois, rodar o comando da seção 2.
  2. Se `conferir_normas.py` der "não provada" para o Planalto, falta decidir se os outros 55 links também passam para a Câmara.
- Resumo, Doing, Backlog e Done do `docs/PLAN.md` atualizados: sim, só o Done.

## Relatório final da versão 1 (já entregue)

- Brief executado: 049, "Número do juízo como campo `[Nº]`".
- Arquivos criados: este relatório.
- Arquivos alterados (com resumo da mudança em uma linha cada):
  - `dados/base/enderecamentos.json`: as três fórmulas;
  - `dados/base/campos_padrao.json`: o campo `[Nº]`;
  - `fabrica/conferencia/regras.py`: `FORMULAS_DO_RITO`;
  - `dados/conferencia/lista_conferencia.json`: a pergunta de `competencia_enderecamento`;
  - `instrucoes/base_conferencia.md`: a linha 7;
  - `testes/test_enderecamento.py`, `testes/test_base.py`, `testes/test_redacao.py`: os textos esperados e os testes novos;
  - `docs/ARQUITETURA.md`, `docs/PLAN.md`, `docs/docs/pendencias_para_o_computador.md`: as fórmulas, a linha do brief e o comando;
  - `ESTADO_ATUAL_pet_sint.md` e `CONTEXT_pet_sint.md`: as fórmulas e uma linha cada, porque são os documentos vivos desde o brief 030.
- Arquivos preservados literalmente na área afetada: `fabrica/pendencia.py`, como o brief manda, e `testes/test_pendencia.py`, que o brief listava mas não precisou mudar: o `___` que aparece ali testa a comparação de textos, e não a fórmula.
- Testes rodados e resultado (com a saída colada):

```
ruff check              All checks passed!
ruff format --check     232 files already formatted
mypy fabrica revisao_lotes   Success: no issues found in 54 source files
pytest testes, em 6 partes simultâneas: 2.010 passed (257 + 163 + 554 + 250 + 463 + 323)
```

  O `scripts/entregar.sh 049` roda o gate inteiro de novo antes dos commits. Os testes foram escritos antes do código: 38 falhavam antes da troca.
- Comandos executados: as ferramentas do gate e `scripts/entregar.sh 049`. O comando de troca não foi rodado. Nenhuma chamada à API nem ao modelo local.
- Arquivos e texto do commit: os de `c32c91a` (código) e `5ae6c85` (documentos).
- Pendências e decisões que ficaram abertas:
  1. **Do responsável:** rodar o comando da seção 2.
  2. `instrucoes/base_redacao.md`, regra 5, ainda diz "sem preencher a lacuna". Não estava na lista do brief e não mudei. O sentido continua certo, porque a IA é mandada copiar a fórmula sem mudar nada, mas a palavra ficou antiga.
- Resumo, Doing, Backlog e Done do `docs/PLAN.md` atualizados: sim, só o Done.
