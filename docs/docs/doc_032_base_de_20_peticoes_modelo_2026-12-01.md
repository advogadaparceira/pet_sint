# Relatório do brief 032 — Base de 20 petições-modelo escritas pelo Opus

- Data: 2026-12-01
- Brief: `docs/briefs/brief_032_base_de_20_peticoes_modelo_2026-12-01.md`
- Ramo: `base-032`, a partir de `main` em `e049cfa`.

## O que foi feito

- **Comando `base`:** `python -m fabrica base --rodada bNN [--casos B01,B11]`, em `fabrica/base.py`, ligado em `fabrica/__main__.py`. Para cada caso, segue a ordem do brief: redação, programa, conferência mesmo com o programa reprovando, decisão, gravação da aprovada e relatório no fim.
- **Contratos:** os do brief estão em `fabrica/comum/formatos.py` (`CasoBase`, `CasosBase`, `CamposPadrao`, `RespostaBase`, `ItemBase`, `RespostaConferenciaBase`, `FichaEscolha`), mais os dois contratos dos arquivos de trabalho (ver as pendências).
- **Configuração:** as duas tarefas novas estão no `config.toml`, com os valores do brief.
- **Dados e instruções:** os quatro arquivos têm o conteúdo exato do brief.
- **Testes:** `testes/test_base.py`, escrito antes do código, com os 15 testes do brief e mais 11 de apoio, num total de 41 casos com a parametrização. O gate inteiro passa: **1288 testes**.

## Como o responsável roda

No Terminal do Mac, depois que o ramo `base-032` estiver integrado em `main`:

```
cd ~/github/pet_sint
git pull
uv sync
python -m fabrica base --rodada b01 --casos B01,B11
```

- `cd` entra na pasta do projeto.
- `git pull` traz o código novo do GitHub.
- `uv sync` atualiza o ambiente do Python.
- A última linha escreve e confere só dois casos (uma petição inicial e um embargo), como teste. Custo esperado: cerca de US$ 1.

Se os dois saírem bem, rode os 20. Os dois já feitos não são refeitos:

```
python -m fabrica base --rodada b01
```

O resultado fica em `saida/base/b01/`: as petições aprovadas em `aprovadas/` e o resumo em `relatorio.md`. A segunda execução da mesma rodada grava o resumo em `relatorio_2.md`, porque nada é sobrescrito. Se o comando parar por falha da API ou pelo corte de gasto, rode o mesmo comando de novo: ele continua de onde parou.

## RELATÓRIO FINAL
- Brief executado: 032 · Base de 20 petições-modelo escritas pelo Opus.
- Arquivos criados:
  - `fabrica/base.py`
  - `instrucoes/base_redacao.md`
  - `instrucoes/base_conferencia.md`
  - `dados/base/casos_base.json`
  - `dados/base/campos_padrao.json`
  - `testes/test_base.py`
  - `docs/briefs/brief_032_base_de_20_peticoes_modelo_2026-12-01.md`
  - `docs/docs/doc_032_base_de_20_peticoes_modelo_2026-12-01.md`
- Arquivos alterados (com resumo da mudança em uma linha cada):
  - `fabrica/comum/formatos.py`: contratos da base; `base_redacao` e `base_conferencia` em `Tarefa` e `ConfigTarefas`; `RespostaBase` e `RespostaConferenciaBase` em `MODELOS_RESPOSTA`.
  - `fabrica/__main__.py`: comando `base`.
  - `config/config.toml`: `[tarefas.base_redacao]` e `[tarefas.base_conferencia]`.
  - `docs/ARQUITETURA.md`: versão 12, com a exceção à §7, a seção 7.5 e a linha do comando na §8.
  - `ESTADO_ATUAL_pet_sint.md`: versão 2, com as decisões 1 a 7, o 031 não executado, o estado do ensaio `e01` corrigido e a pendência nova.
  - `CONTEXT_pet_sint.md`: linhas do ensaio `e01`, das decisões, do 031 e do 032.
  - `LEIA-ME.md`: o comando `base`, em uma linha.
- Arquivos preservados literalmente na área afetada: toda a esteira (`estado.py`, `fichas.py`, `redacao.py`, `fabrica/conferencia/`, `erros_plantados.py`, `teste_conferentes.py`, `revisao.py`, `publicacao.py`, `relatorios.py`), `fabrica/comum/api_claude.py`, os arquivos atuais de `instrucoes/` e de `dados/` e `testes/apoio_config.py`.
- Testes rodados e resultado (com a saída colada):

```
$ scripts/verificar.sh
== ruff check
All checks passed!
== ruff format --check
152 files already formatted
== mypy fabrica
Success: no issues found in 35 source files
======================= 1288 passed in 111.44s (0:01:51) =======================

$ uv run pytest testes/test_base.py -q
41 passed in 1.53s
```

- Comandos executados: `scripts/verificar.sh`; `uv run pytest testes/test_base.py -q`; `uv run ruff check`, `uv run ruff format` e `uv run mypy fabrica`; `scripts/entregar.sh 032`. Nenhum comando que gaste API ou use o modelo local.
- Lista de arquivos para `git add` e texto do commit:

```
fabrica/base.py
fabrica/__main__.py
fabrica/comum/formatos.py
config/config.toml
instrucoes/base_redacao.md
instrucoes/base_conferencia.md
dados/base/casos_base.json
dados/base/campos_padrao.json
testes/test_base.py
docs/briefs/brief_032_base_de_20_peticoes_modelo_2026-12-01.md
docs/docs/doc_032_base_de_20_peticoes_modelo_2026-12-01.md
docs/ARQUITETURA.md
ESTADO_ATUAL_pet_sint.md
CONTEXT_pet_sint.md
LEIA-ME.md

Brief 032: base de 20 petições-modelo escritas pelo Opus

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
```

- Pendências e decisões que ficaram abertas (decisões do executor onde o brief não dizia; o responsável pode mudar qualquer uma):
  1. **Dois contratos a mais em `formatos.py`.** O brief manda gravar `<id>_v<k>_programa.json` e pede um comando retomável, mas não dá o formato desses arquivos. Ficaram dois contratos:
     - `ResultadoProgramaBase` (`divergencias`, `perguntas`);
     - `DesfechoBase` (`id`, `situacao`, `versao`, `causa`, `motivo`), gravado em `<id>_desfecho.json`. O caso com desfecho não é pedido de novo.
  2. **Mais de uma execução na mesma rodada.** O comando roda primeiro B01 e B11 e depois os 20, e nada é sobrescrito. Por isso a segunda execução grava `relatorio_2.md`, e assim por diante. Cada relatório lista os 20 casos, com "ainda não rodado" nos que faltam, e sorteia entre todos os aprovados da rodada.
  3. **Pausa e corte de gasto.** Quando `coletar` devolve `pausa` ou `corte`, o comando para com saída 1, sem desfecho para o caso. A próxima execução retoma: o que já tem resposta gravada não é reenviado.
  4. **Recusa no `t2`.** Se o pedido igual (`t2`) vier recusado, a causa registrada é "recusa", e não "formato".
  5. **Perguntas de citação.** A resposta precisa trazer exatamente os itens pedidos e o mesmo número de citações que de perguntas. O texto de cada pergunta não é comparado: o modelo pode reescrevê-lo.
  6. **`polo` dos casos B14 a B16.** Ficou "réu", com acento, como na tabela do brief. Nos demais casos ficou "autor".
  7. **Brief gravado de forma resumida.** As seções "Instruções", "Dados" e "Testes" apontam para os arquivos criados, que têm o texto exato do brief. O resto está como foi recebido.
  8. **`testes/apoio_config.py` não mudou.** Os testes leem o `config.toml` real, que já tem as duas tarefas novas.
  9. **Seção "Testes" do brief.** O teste 1 está dividido em dois: um parametrizado com os 11 formatos e um com a lei e os valores em reais.
  10. **Aceitar o pedido de integração do ramo `base-032`** e rodar o comando, pelo roteiro acima.
- Resumo, Doing, Backlog e Done do `docs/PLAN.md` atualizados: não. Desde o brief 030, o estado vive em `ESTADO_ATUAL_pet_sint.md` e `CONTEXT_pet_sint.md`, que foram atualizados.
