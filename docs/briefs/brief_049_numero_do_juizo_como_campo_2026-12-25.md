# Brief 049: número do juízo como campo `[Nº]`

**Tipo:** fix
**Trilha:** leve
**Depende de:** brief 047, entregue
**Quando:** antes do próximo ensaio, porque muda arquivos congelados
**Ramo e pasta:** `correcoes-antes-do-ensaio`, em `~/github/pet_sint_043`
**Entrega:** `scripts/entregar.sh 049`

## Objetivo

**Decisão do responsável (25/12/2026).** Proposta 4.1, seção 4: no endereçamento, a lacuna `___` passa a ser o campo `[Nº]`, na fórmula fixa, na conferência e nas petições já escritas.

**Estado final.** As duas fórmulas ficam assim:

- `AO JUÍZO DO [Nº] JUIZADO ESPECIAL CÍVEL DA COMARCA DE [CIDADE/UF]`
- `AO JUÍZO DA [Nº] VARA CÍVEL DA COMARCA DE [CIDADE/UF]`

## Arquivos-alvo

| Arquivo | Mudança |
|---|---|
| `dados/base/enderecamentos.json` | as três fórmulas |
| `dados/base/campos_padrao.json` | acrescentar `[Nº]` à lista de campos |
| `fabrica/conferencia/regras.py` | `FORMULAS_DO_RITO` |
| `dados/conferencia/lista_conferencia.json` | na pergunta de `competencia_enderecamento`, "As lacunas ___ e [CIDADE/UF]" vira "Os campos [Nº] e [CIDADE/UF]", com o resto da frase igual |
| `instrucoes/base_conferencia.md`, linha 7 | "a lacuna `___` e o campo entre colchetes não reprovam" vira "os campos entre colchetes não reprovam" |
| `docs/ARQUITETURA.md` | as fórmulas e a pergunta, onde aparecem |
| `testes/test_enderecamento.py`, `test_base.py`, `test_redacao.py`, `test_pendencia.py` | os textos esperados; em `test_campos_padrao_validos`, 16 campos viram 17 |
| `docs/PLAN.md` e `docs/docs/pendencias_para_o_computador.md` | a linha do brief e os comandos do responsável |
| `docs/docs/doc_049_numero_do_juizo_como_campo_<data>.md` | o relatório |

`fabrica/pendencia.py` não muda: `___` continua a contar como texto em outros lugares, como "em ___ dias".

## Aceite

1. Nenhuma fórmula de endereçamento em `fabrica/`, `dados/` ou `instrucoes/` traz `___`.
2. Com dados falsos, petição com a fórmula antiga recebe uma versão nova com `[Nº]`. O segundo uso do comando não muda nada.
3. O endereçamento aprovado continua aprovado depois da troca. Nenhum trecho volta a "a revisar".
4. A conferência aceita a fórmula nova e recusa a antiga.
5. Gate verde.

## Já ensaiado

Em 25/12/2026, numa cópia de `d343fb2` com os dados reais, fora do repositório:

- o comando trocou o endereçamento nas 20 petições da base;
- os trechos a revisar eram 83 antes e continuaram 83;
- dos 1.883 testes, só `test_campos_padrao_validos` falhou, pelo número de campos.

## Limites

- Não rodar o comando de troca: quem roda é o responsável, depois de trazer a entrega para `~/github/pet_sint`.
- Não tocar em `saida/`, `peticoes_para_aprovar/` nem `~/github/pet_sint_lotes`.
- Nenhuma chamada à API nem ao modelo local.
- O que o brief não cobre vira pendência no relatório.

## Depois da entrega, o responsável roda em `~/github/pet_sint`

```
uv run python -m fabrica base --trocar-enderecamento
```

Não gasta API nem modelo local. Tem de rodar **antes** de `preparar` e de `ensaio --novo`.
