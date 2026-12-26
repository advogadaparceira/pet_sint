# Brief 049, versão 2: número do juízo como campo `[Nº]` e correção do art. 18 do CDC

**Tipo:** fix
**Trilha:** leve
**Depende de:** brief 047, entregue
**Quando:** antes do próximo ensaio, porque muda arquivos congelados
**Ramo e pasta:** `correcoes-antes-do-ensaio`, em `~/github/pet_sint_043`
**Entrega:** `scripts/entregar.sh 049`

> **O que falta executar é só a parte B.** A parte A é o brief original e já foi entregue no ramo, nos commits `c32c91a` (código) e `5ae6c85` (documentos). Não refazer.

# Parte B: art. 18 do CDC na tabela de normas (a executar)

## Objetivo

**Decisão do responsável (25/12/2026).** O texto do `cdc_art18` volta a ser "com as indicações constantes do recipiente", e o link, só nesse dispositivo, passa a ser o da Câmara.

**Isto substitui a decisão de 28/11/2026 (brief 028),** que mandou copiar o erro do Planalto, "com a indicações". Motivos:

- o Planalto não abre para programa;
- a Câmara traz o texto certo, na publicação original e no texto atualizado;
- o pandora_96 recusa o texto com erro. Na conferência da tarefa 145 do pandora_96, em 25/12/2026, 55 dos 56 dispositivos foram confirmados, e este foi o único recusado. Com o texto e o link abaixo, ele sai confirmado.

**Estado final.** Em `dados/normas/tabela_normas.json`:

| Campo | De | Para |
|---|---|---|
| `texto_vigente` do `cdc_art18` | "com a indicações constantes do recipiente" | "com as indicações constantes do recipiente", com o resto igual |
| `fonte` do `cdc_art18` | `https://www.planalto.gov.br/ccivil_03/leis/l8078compilado.htm` | `https://www2.camara.leg.br/legin/fed/lei/1990/lei-8078-11-setembro-1990-365086-normaatualizada-pl.html` |
| `data_conferencia` do `cdc_art18` | `2026-11-28` | `2026-12-25` |
| `versao` da tabela | `2026-11-28-conferida-1` | `2026-12-25-conferida-2` |

Os outros 55 dispositivos não mudam, e os links deles continuam os do Planalto.

## Quando entra

A tabela está congelada. A execução é no ramo, em `~/github/pet_sint_043`, onde não há ensaio. A mudança só é trazida para `~/github/pet_sint` **quando o ensaio `e02` estiver encerrado e antes do próximo**. Quem diz que o `e02` está encerrado é o responsável: o campo `estado` de `saida/rodadas.json` não serve de sinal, porque o `e01`, já terminado, também aparece como `aberta`.

## Arquivos-alvo

| Arquivo | Mudança |
|---|---|
| `dados/normas/tabela_normas.json` | os quatro valores acima |
| `testes/test_formatos.py` | o teste dos aceites 1 e 2, que lê a tabela do repositório |
| `ESTADO_ATUAL_pet_sint.md` e `CONTEXT_pet_sint.md` | uma linha cada: a correção e a decisão que ela substitui |
| `docs/PLAN.md` e `docs/docs/pendencias_para_o_computador.md` | a linha do brief e a condição de "Quando entra" |
| `docs/docs/doc_049_numero_do_juizo_como_campo_2026-12-25.md` | uma seção nova, "Versão 2". O manifesto passa a listar só os arquivos desta parte, com o texto do commit dela |

O relatório é o mesmo arquivo porque `entregar.sh` exige exatamente um `doc_049_*.md` e lê o primeiro manifesto dele.

O brief 028 e o relatório dele não mudam: são o registro da decisão antiga.

## Aceite

1. O `cdc_art18` tem o texto, o link e a data da tabela acima, e nenhum dispositivo traz "com a indicações".
2. Os links dos outros 55 dispositivos continuam no `planalto.gov.br`.
3. A diferença do arquivo da tabela são só essas quatro linhas.
4. Gate verde.

## Limites

- Não tocar em `saida/`. Os pedidos e os outros registros do `e01` e do `e02` guardam a frase antiga e ficam como estão.
- Não abrir internet: o texto e o link já foram conferidos no pandora_96.
- Nenhuma chamada à API nem ao modelo local.
- O que o brief não cobre vira pendência no relatório.

# Parte A: número do juízo como campo `[Nº]` (já entregue)

Texto do brief original, sem mudança.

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
