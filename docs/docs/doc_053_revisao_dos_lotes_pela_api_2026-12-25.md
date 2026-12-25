# Relatório do brief 053 — Revisão independente das petições dos lotes, pela API

Data: 2026-12-25. Ramo `correcoes-antes-do-ensaio`, em `~/github/pet_sint_043`, sobre os briefs entregues em `80b2cff`.

## 1. O que foi feito

Um programa novo, na pasta `revisao_lotes/`, fora da fábrica. Ele lê as petições `conferida` dos lotes, manda à API em grupos de até 150, confirma numa segunda leitura os problemas graves e médios e grava as listas para correção. Não muda petição nenhuma. **A API ainda não foi chamada: a primeira prova de verdade são as 3 petições do começo.**

## 2. Para rodar

Abra o Terminal, cole as três linhas e aperte Enter:

```
cd ~/github/pet_sint_043
echo ${ANTHROPIC_API_KEY:0:7}
caffeinate -i uv run python -m revisao_lotes
```

- **1ª linha:** entra na pasta do programa.
- **2ª linha:** mostra só o começo da chave da API. Tem de aparecer `sk-ant-`. Se sair vazia, a chave não está no Terminal, e o programa avisa e não envia nada.
- **3ª linha:** roda a revisão e impede o Mac de dormir. Deixe a tampa aberta e o carregador ligado: com a tampa fechada, ele dorme.

**O que aparece.** Três linhas do teste do formato, nos primeiros minutos. Depois, uma linha quando cada onda sai e outra quando volta. Entre uma e outra pode passar uma hora sem linha nova: é normal.

**Para parar:** Control + C. O que já foi enviado continua na API e é recolhido depois.

**Para continuar:** abra o Terminal e cole as mesmas linhas. Nada é enviado duas vezes.

**Horário:** depois das 19h de 26/12/2026 nada novo sai; às 21h15 o que estiver aberto é cancelado, e o relatório fecha. Quanto antes começar, melhor: a segunda leitura só começa quando a primeira termina.

**Resultado:** `~/github/pet_sint_lotes/revisao_api/relatorio.md`.

## 3. Ensaio a seco com os lotes de verdade

Numa cópia temporária dos lotes, já apagada, com um servidor falso no lugar da API:

- 1.486 petições `conferida` (100 a mais que no brief: entrou lote novo), todas com arquivo;
- 10.211 normas nas fichas, todas achadas na lista conferida;
- pior caso de uma petição, com a resposta mais longa possível: US$ 0,15; por isso a trava começa a reduzir as ondas perto dos US$ 30, sem parar a leitura;
- com respostas do tamanho das do brief (2.300 tokens), a primeira leitura de todas sai por US$ 49. O valor de verdade só a API diz.

## 4. O que o brief não dizia e como ficou

1. **Problema de base `lembranca`** vai só para `conferir_na_fonte.csv`, mesmo confirmado: o modelo falou de memória, e as duas leituras são do mesmo modelo.
2. **`sem_confirmacao.csv`** tem uma coluna a mais, `motivo`: `leve`, `trecho_nao_achado` ou `sem segunda leitura`.
3. **Gravidade e correção** na lista de confirmados são as da segunda leitura; se a correção dela vier vazia, vale a primeira.
4. **Erro da API num pedido do lote:** um reenvio, como a resposta fora do formato. Se o erro é de crédito, chave ou permissão, a petição volta para a fila e o programa para.
5. **Volta depois de queda:** o relógio do Mac pode estar adiantado, então a procura do lote começa 2 minutos antes. Lote já conhecido ou cancelado não conta.
6. **Teste do formato sem resposta** (a rede caiu): não há como saber se foi cobrado. O pior caso fica reservado no limite, e o relatório avisa.
7. **SHA-256:** está na última tabela do relatório, com a marca "versão antiga" quando a petição mudou depois. Petição mudada não é relida.
8. **Dois terminais ao mesmo tempo:** o segundo é recusado, para não gastar em dobro.
9. **Reclamação ao Conselho, Improbidade e os demais nomes** da ordem de envio são comparados como estão escritos no índice.

## 5. Para saber antes de rodar

- A segunda leitura fica com o que sobrar até US$ 75. Se faltar, os problemas sem ela aparecem em `sem_confirmacao.csv`.
- A chave está escrita três vezes no arquivo de configuração do Terminal (`~/.zshrc`); vale a última. Se a API recusar a chave, comece por aí. Não abri os valores nem mudei o arquivo.

## RELATÓRIO FINAL

- Brief executado: 053, "Revisão independente das petições dos lotes, pela API".
- Arquivos criados:
  - `revisao_lotes/__init__.py`, `__main__.py`, `leitura.py`, `api.py`, `ondas.py`, `relatorio.py`, `formatos.py`, `config.toml`;
  - `revisao_lotes/instrucoes/leitura.md` e `confirmacao.md`, com o texto exato do brief (um teste compara);
  - `testes/test_revisao_lotes.py`;
  - este relatório.
- Arquivos alterados (com resumo da mudança em uma linha cada):
  - `scripts/verificar.sh`: `revisao_lotes` no `mypy`;
  - `testes/test_adaptacao_aos_padroes.py`: a linha do `mypy` que o teste espera (fora da lista do brief, mas o gate não passa sem isso);
  - `AGENTS_pet_sint.md` e `docs/ARQUITETURA.md`: a frase da exceção e a linha do `mypy`;
  - `docs/PLAN.md`, `docs/docs/pendencias_para_o_computador.md`: a linha do brief e o comando;
  - `ESTADO_ATUAL_pet_sint.md` e `CONTEXT_pet_sint.md`: uma linha cada, porque são os documentos vivos desde o brief 030.
- Arquivos preservados literalmente na área afetada: `fabrica/`, `dados/`, `instrucoes/`, `config/` e `pyproject.toml`. Nenhum arquivo congelado mudou.
- Testes rodados e resultado (com a saída colada):

```
ruff check              All checks passed!
ruff format --check     227 files already formatted
mypy fabrica revisao_lotes   Success: no issues found in 54 source files
pytest testes/test_revisao_lotes.py testes/test_adaptacao_aos_padroes.py
83 passed in 20.36s
```

  O `scripts/entregar.sh 053` roda o gate inteiro antes dos commits.

  **Ordem dos testes:** escritos antes do código. Depois do código mudaram dois números das respostas falsas: a entrada de 4.000 tokens era maior do que o tamanho das petições inventadas permitia, e passou a 1.500.

  **O que não foi testado:** a API de verdade.
- Comandos executados: as ferramentas do gate; o ensaio a seco da seção 3; `scripts/entregar.sh --documentos` (os briefs) e `scripts/entregar.sh 053`. O comando `python -m revisao_lotes` não foi rodado, e a API não foi chamada.
- Lista de arquivos para `git add` e texto do commit:

```
AGENTS_pet_sint.md
CONTEXT_pet_sint.md
ESTADO_ATUAL_pet_sint.md
docs/ARQUITETURA.md
docs/PLAN.md
docs/docs/doc_053_revisao_dos_lotes_pela_api_2026-12-25.md
docs/docs/pendencias_para_o_computador.md
revisao_lotes/__init__.py
revisao_lotes/__main__.py
revisao_lotes/api.py
revisao_lotes/config.toml
revisao_lotes/formatos.py
revisao_lotes/instrucoes/confirmacao.md
revisao_lotes/instrucoes/leitura.md
revisao_lotes/leitura.py
revisao_lotes/ondas.py
revisao_lotes/relatorio.py
scripts/verificar.sh
testes/test_adaptacao_aos_padroes.py
testes/test_revisao_lotes.py

Brief 053: revisão das petições dos lotes pela API

Comando `python -m revisao_lotes`: lê as petições conferidas dos lotes, envia
em ondas à API em lote, confirma os problemas graves e médios numa segunda
leitura e grava as listas em revisao_api/. Trava de US$ 75, horários de
parada e volta depois de queda sem enviar nada duas vezes. Fora da fábrica e
do congelamento.

Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>
```

- Pendências e decisões que ficaram abertas:
  1. **Do responsável:** rodar o comando da seção 2.
  2. As correções saem depois, pelo plano, a partir de `problemas_confirmados.csv`.
- Resumo, Doing, Backlog e Done do `docs/PLAN.md` atualizados: sim, só o Done.
