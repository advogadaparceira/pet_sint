# Relatório do brief 049 — Número do juízo como campo `[Nº]`

Data: 2026-12-25. Ramo `correcoes-antes-do-ensaio`, em `~/github/pet_sint_043`, sobre o brief 047.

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
- Lista de arquivos para `git add` e texto do commit:

```
CONTEXT_pet_sint.md
ESTADO_ATUAL_pet_sint.md
dados/base/campos_padrao.json
dados/base/enderecamentos.json
dados/conferencia/lista_conferencia.json
docs/ARQUITETURA.md
docs/PLAN.md
docs/docs/doc_049_numero_do_juizo_como_campo_2026-12-25.md
docs/docs/pendencias_para_o_computador.md
fabrica/conferencia/regras.py
instrucoes/base_conferencia.md
testes/test_base.py
testes/test_enderecamento.py
testes/test_redacao.py

Brief 049: número do juízo como campo [Nº]

No endereçamento, a lacuna ___ vira o campo [Nº], na fórmula fixa, na
conferência e nas instruções. As petições já escritas mudam pelo comando
base --trocar-enderecamento, que o responsável roda.

Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>
```

- Pendências e decisões que ficaram abertas:
  1. **Do responsável:** rodar o comando da seção 2.
  2. `instrucoes/base_redacao.md`, regra 5, ainda diz "sem preencher a lacuna". Não estava na lista do brief e não mudei. O sentido continua certo, porque a IA é mandada copiar a fórmula sem mudar nada, mas a palavra ficou antiga.
- Resumo, Doing, Backlog e Done do `docs/PLAN.md` atualizados: sim, só o Done.
