# Relatório do brief 064 — Campos com nome pelo Haiku, com o Sonnet de reserva

Data: 2026-12-31. Executor: Claude Opus 5.6.

## 1. O que mudou para o responsável

- **Um comando só faz o banco inteiro:** `python -m campos tudo --modelo haiku --reserva sonnet`. O Haiku faz tudo, e o Sonnet recebe só o que o Haiku não resolver em duas tentativas.
- **Uma pergunta só,** antes de gastar. O limite de US$ 10 vale para os dois juntos.
- **O colchete esquecido deixou de ser erro.** O programa completa.
- **O Haiku tem mais espaço para responder:** uma petição por pedido e teto de saída maior.
- **A API não foi chamada.** Se o teto novo resolve as 17 respostas cortadas, só se sabe quando você rodar.

## 2. Prova, com os dados reais, em cópia e sem API

**As respostas guardadas da amostra, conferidas de novo:**

| Regra | Haiku, aprovadas de 40 | Sonnet, aprovadas de 40 |
|---|---|---|
| Antiga | 14 | 37 |
| Com os colchetes (seção 1 do brief) | 23 | 37 |
| Com os colchetes e o resumo (seções 1 e 3) | 23 | 40 |

As 17 que faltam ao Haiku são todas de resposta cortada. São os números do brief.

**O banco inteiro, com o Haiku:**

| | |
|---|---|
| Petições e pedidos | 1.506, um pedido para cada |
| Nomes de campo | 1.655, em 9 pedidos |
| Custo provável | US$ 2,75 |
| Custo máximo mostrado | US$ 8,86, que é o que resta do limite |
| Custo máximo sem o limite | US$ 24,76, com o teto inteiro e o reenvio de todas |
| Sonnet, custo provável por petição | US$ 0,010 |

- **Cabe no limite?** Se o Haiku custar o provável, sobram cerca de US$ 6 para a reserva, o bastante para umas 600 petições. Se não couber, o programa para e diz quantas faltam.
- **Arquivos da amostra:** as 3 ondas, as 72 respostas e os gastos, US$ 1,14, foram lidos sem erro.

## 3. O que convém saber

1. **A amostra não é aproveitada.** As 40 petições vão de novo, porque a instrução mudou e a amostra nunca gravou mapas. Já era assim.
2. **O maior teto do banco fica abaixo de 55.800,** valor que a API já aceitou do Haiku na amostra.
3. **A classificação que rodava em `~/github/pet_sint`** não foi tocada: nem o Ollama nem o porteiro foram usados.

## 4. Decisões de construção

1. **Os nomes de campo vão antes das petições nos dois modelos:** Haiku, depois Sonnet. O pedido de uma petição precisa saber quais nomes mudam de papel.
2. **A reserva só começa quando o Haiku acaba.** Assim os pedidos ao Sonnet saem com dez petições, e o limite serve primeiro ao Haiku.
3. **Na conta, o nome só ganha colchetes se estiver inteiro entre dois sinais** e for de um campo da própria resposta. O resultado é o que o brief pede, do mais longo para o mais curto, e um nome desconhecido mais longo também não é quebrado.
4. **Os colchetes valem também para o nome repetido em "papeis".** O Haiku os esqueceu ali uma vez na amostra.
5. **O primeiro pedido ao Sonnet não leva o motivo da recusa do Haiku.** Só o reenvio leva, e com o motivo do próprio Sonnet.
6. **Numa volta no meio da reserva,** a pergunta inclui o custo do que já espera o Sonnet.
7. **O custo de cada modelo, no relatório,** não inclui a amostra, que continua na tabela de custos. `situacao` mostra as mesmas linhas.
8. **`--reserva` fora de `tudo`** é recusada.

## RELATÓRIO FINAL

- Brief executado: 064, "Campos com nome pelo Haiku, com o Sonnet de reserva".
- Arquivos criados: este relatório. Entra também o brief 064, que não estava no git.
- Arquivos alterados (com resumo da mudança em uma linha cada):
  - `campos/mapa.py`: os colchetes, e o resumo com número por extenso;
  - `campos/api.py`: teto, esforço e saída provável por modelo;
  - `campos/__main__.py`: `--reserva`, e `--modelo` na amostra;
  - `campos/formatos.py` e `campos/config.toml`: a linha de cada modelo, e 150 pedidos por onda;
  - `campos/relatorio.py`: o que cada modelo resolveu e quanto custou;
  - `campos/instrucoes/mapear.md`: os exemplos de lei e a regra do nome;
  - `testes/test_campos_mapa.py` e `testes/test_campos_comandos.py`: escritos antes do código e vistos falhar. Os antigos que contavam dez petições por pedido no Haiku, ou que recusavam nome sem colchetes e resumo com número por extenso, foram ajustados à regra nova;
  - `docs/ARQUITETURA.md` (7.12), `docs/PLAN.md` e `docs/docs/pendencias_para_o_computador.md`;
  - fora da lista do brief: `ESTADO_ATUAL_pet_sint.md` e `CONTEXT_pet_sint.md` (a situação dos campos, a linha do brief e o número de testes).
- Arquivos preservados literalmente na área afetada: `campos/candidatos.py`, `campos/contas.py`, `campos/equivalencias.py`, `campos/instrucoes/equivaler.md`; `fabrica/`, `dados/`, `instrucoes/`, `config/` e `pyproject.toml`; `~/github/pet_sint/saida` e `~/github/pet_sint_lotes`, só lidos.
- Testes rodados e resultado (com a saída colada). O gate foi rodado com os testes em oito partes ao mesmo tempo:

```
ruff check: All checks passed!
ruff format --check: 325 files already formatted
mypy fabrica revisao_lotes campos conserto exportacao: Success: no issues found in 83 source files
pytest, parte 1: 400 passed in 1.89s
pytest, parte 2: 368 passed in 188.94s
pytest, parte 3: 368 passed in 143.52s
pytest, parte 4: 368 passed in 118.91s
pytest, parte 5: 366 passed in 188.66s
pytest, parte 6: 368 passed in 188.67s
pytest, parte 7: 367 passed in 88.31s
pytest, parte 8: 367 passed in 63.91s
```

  São 2.972 testes. O `scripts/entregar.sh 064` roda o gate inteiro de novo antes dos commits.
- Comandos executados: as ferramentas do gate, a prova em cópia dos dados e `scripts/entregar.sh 064`. Nenhuma chamada à API nem ao modelo local. O envio ao GitHub é feito pela entrega.
- Lista de arquivos para `git add` e texto do commit:

```
CONTEXT_pet_sint.md
ESTADO_ATUAL_pet_sint.md
campos/__main__.py
campos/api.py
campos/config.toml
campos/formatos.py
campos/instrucoes/mapear.md
campos/mapa.py
campos/relatorio.py
docs/ARQUITETURA.md
docs/PLAN.md
docs/briefs/brief_064_campos_com_o_haiku_e_o_sonnet_de_reserva_2026-12-31.md
docs/docs/doc_064_campos_com_o_haiku_e_o_sonnet_de_reserva_2026-12-31.md
docs/docs/pendencias_para_o_computador.md
testes/test_campos_comandos.py
testes/test_campos_mapa.py

Brief 064: campos com nome pelo Haiku, com o Sonnet de reserva

python -m campos tudo --modelo haiku --reserva sonnet: o que o Haiku
não resolve em duas tentativas vai ao Sonnet, com um limite só. O
programa completa os colchetes que faltam no nome do campo; teto e
tamanho do pedido passam a ser por modelo; número por extenso não
recusa mais o resumo.

Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>
```

- Pendências e decisões que ficaram abertas:
  1. **Do responsável:** rodar o comando da seção 1. O conserto dos lotes já terminou; as 23 petições que ele deixou à espera de norma podem ser pagas de novo se mudarem depois, a cerca de US$ 0,002 cada. O passo a passo está em `docs/docs/pendencias_para_o_computador.md`.
- Resumo, Doing, Backlog e Done do `docs/PLAN.md` atualizados: sim, só o Done.
