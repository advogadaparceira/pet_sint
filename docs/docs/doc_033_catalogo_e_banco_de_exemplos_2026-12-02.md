# Relatório do brief 033 — Catálogo de elementos e banco de exemplos na base de petições-modelo

- Data: 2026-12-02
- Brief: `docs/briefs/brief_033_catalogo_e_banco_de_exemplos_v2_2026-12-02.md` (versão 2)
- Ramo: `base-032`, depois da entrega do 032 (`04348e2` código, `f60aa11` documentos).

## O que foi feito

- **Catálogo:** cópia sem mudança em `docs/referencias/elementos_peticoes_catalogo_v7_2026-12-01.md`, conferida byte a byte com o documento do Project. `python -m fabrica elementos --importar` leu a seção 6 e gravou `dados/elementos/catalogo_v7.json`: 213 elementos, com os totais por família e por peso do brief. Os que têm `conferir` são E03, I08, I19 e K08.
- **Mapa:** `dados/elementos/mapa_tipos.json` tem o conteúdo exato do brief. Os nomes dos blocos existem na estrutura montada dos três tipos.
- **Módulo `fabrica/elementos.py`:** leitura e importação do catálogo, fichas do tipo em Markdown, marcadores, conferência da marcação e o banco de exemplos (escolha, histórico e exemplos em Markdown).
- **Comando `base`:**
  - o pedido de redação traz as fichas na `estrutura` e os exemplos do banco no `conteudo`;
  - o programa confere a marcação antes das regras do 032, que rodam sobre o texto sem marcadores;
  - a conferência recebe as fichas e o item `elementos`;
  - a reprovação grava `erro_apontado`;
  - a aprovada sai limpa e marcada, com a `FichaEscolha` nova;
  - o banco é atualizado antes do caso seguinte;
  - o relatório ganha as seções "Banco de exemplos" e "Reprovadas pelo responsável";
  - `--reprovar` funciona sem chamar a API.
- **Instruções:**
  - `instrucoes/base_redacao.md` tem o texto exato do brief;
  - `instrucoes/base_conferencia.md` tem as duas mudanças.
- **Testes:**
  - `testes/test_elementos.py`, escrito antes do código, tem os 23 testes do brief e mais 4 de apoio: 32 casos com a parametrização;
  - os ajustes pedidos em `testes/test_base.py` foram feitos;
  - **o gate inteiro passa, com 1320 testes.**

## Correção antes da integração (2026-12-02)

O teste `testes/test_base.py::test_casos_base_validos` lia os rótulos em `lista_consolidada_pecas_processuais_2026-11-21.md`, na raiz. Esse documento fica fora do git (`.git/info/exclude`), e o teste falhava em qualquer cópia limpa do repositório: no Project, 1 falha e 1319 testes passando. A pedido do responsável, a fonte dos rótulos passou a ser `dados/catalogo/tipos.json`, que traz os nomes exatos da lista consolidada e está no git. O resto do teste ficou igual.

**Outros casos:** foram conferidos todos os caminhos de arquivo citados nos testes. Nenhum outro teste lê arquivo da raiz que esteja fora do git. Os caminhos `saida/...` que aparecem nos testes são de pastas temporárias.

**Prova na cópia limpa:** os arquivos do git, mais o teste corrigido, foram copiados para uma pasta à parte, sem a lista consolidada, e lá passaram 1320 testes. O gate da pasta do projeto também está verde (saída abaixo).

## Correção depois da primeira execução no Mac (2026-12-02)

**O erro.** Ao rodar `uv run python -m fabrica base --rodada b01 --casos B01,B03,B11`, o SDK da Anthropic recusou a chamada em `ApiClaude.coletar`, no `messages.create`, com "ValueError: Streaming is required for operations that may take longer than 10 minutes". A tarefa `base_redacao` tem teto de saída de 32000 tokens, e o SDK exige streaming quando estima mais de 10 minutos, o que acontece acima de cerca de 21 mil tokens. Nada foi enviado nem cobrado.

**A correção**, autorizada pelo responsável em 02/12/2026, que liberou a alteração de `fabrica/comum/api_claude.py` e dos clientes falsos dos testes, só no que ela pede:

- **Envio por streaming:** `ApiClaude.coletar` envia, para todas as tarefas, por `with messages.stream(model, max_tokens, messages, output_config) as fluxo: fluxo.get_final_message()`, com os mesmos parâmetros de antes. A mensagem devolvida é a mesma `Message` de antes. Continuam iguais a resposta gravada, a situação, os tokens, o registro de custo e as novas tentativas, com o tempo limite no envio tratado como antes.
- **Sem atalhos:** nenhum tempo limite explícito foi passado, e o teto de 32000 não mudou.
- **Clientes falsos:** os seis clientes falsos (`test_api_claude`, `test_fichas`, `test_estado`, `test_erros_opus`, `test_integracao` e `test_base`) herdam `ComFluxo`, do apoio novo `testes/apoio_api.py`. Ele responde a `messages.stream(...)` com um contexto cujo `get_final_message()` devolve a mensagem do `create` de cada cliente. O `create` é procurado na hora da chamada, então os testes que trocam o `create` continuam valendo.
- **Teste novo:** `test_teto_de_32000_coleta_por_stream_e_nunca_por_create`, em `testes/test_api_claude.py`. Com o teto de 32000 da `base_redacao`, a coleta usa `messages.stream` e nunca `messages.create`, e a resposta gravada é igual à que o caminho de antes gravaria com a mesma mensagem.
- **Retomada:** gravar de novo o pedido já gravado devolve o mesmo arquivo, sem criar outro, e a coleta o envia. É o caso do pedido de B01, versão 1, que ficou gravado no Mac sem resposta: a próxima execução o envia.

**Testes.** `scripts/verificar.sh` passou com **1321 testes**. Numa cópia só com os arquivos do git, mais o `testes/apoio_api.py` novo e sem os documentos de fora do git, também passaram 1321.

```
$ scripts/verificar.sh
======================= 1321 passed in 107.27s (0:01:47) =======================

$ (cópia só com os arquivos do git) uv run pytest testes -q
1321 passed in 110.33s (0:01:50)
```

## Como o responsável roda

No Terminal do Mac, depois que o ramo `base-032`, com os briefs 032 e 033, estiver integrado em `main`:

```
cd ~/github/pet_sint
git pull
uv sync
python -m fabrica base --rodada b01 --casos B01,B03,B11
```

- `cd` entra na pasta do projeto.
- `git pull` traz o código novo do GitHub.
- `uv sync` atualiza o ambiente do Python.
- A última linha escreve e confere três casos, como teste: duas petições iniciais (a segunda já recebe os exemplos da primeira) e um embargo. Custo esperado: cerca de US$ 1,50.

Se os três saírem bem, completa as 10 petições para leitura (os já feitos não são refeitos):

```
python -m fabrica base --rodada b01 --casos B01,B03,B05,B07,B09,B11,B13,B16,B17,B20
```

O resultado fica em `saida/base/b01/`:
- as petições aprovadas ficam em `aprovadas/`, em duas versões: uma limpa, para ler, e uma com as marcas dos elementos;
- o resumo fica em `relatorio.md`, com a seção do banco;
- as partes aprovadas ficam em `saida/banco_exemplos/`.

Custo esperado das 10: de US$ 6 a 9.

Leia as versões limpas. Para cada uma que o senhor reprovar:

```
python -m fabrica base --rodada b01 --reprovar B05 --motivo "o que está errado"
```

Isso tira do banco as partes daquela petição, para que as próximas não as copiem. Não gasta crédito.

Depois da leitura, roda os outros 10 casos:

```
python -m fabrica base --rodada b01
```

## RELATÓRIO FINAL
- Brief executado: 033, versão 2 · Catálogo de elementos e banco de exemplos na base de petições-modelo.
- Arquivos criados:
  - `fabrica/elementos.py`
  - `dados/elementos/catalogo_v7.json`, gerado pelo comando `elementos --importar`
  - `dados/elementos/mapa_tipos.json`
  - `testes/test_elementos.py`
  - `docs/referencias/elementos_peticoes_catalogo_v7_2026-12-01.md`
  - `docs/briefs/brief_033_catalogo_e_banco_de_exemplos_v2_2026-12-02.md`
  - `docs/docs/doc_033_catalogo_e_banco_de_exemplos_2026-12-02.md`
- Arquivos alterados (com resumo da mudança em uma linha cada):
  - `fabrica/base.py`: fichas e banco nos pedidos, conferência da marcação, regras do 032 sem marcadores, `erro_apontado`, aprovada limpa e marcada, banco atualizado, seções novas do relatório e `reprovar`.
  - `fabrica/comum/formatos.py`: contratos do catálogo, do mapa e do banco; `recusas` em `RespostaBase`, `elementos` em `ItemConferenciaBase` e `elementos` e `versao_catalogo` em `FichaEscolha`.
  - `fabrica/__main__.py`: `--reprovar` e `--motivo` no comando `base` e o comando `elementos`.
  - `instrucoes/base_redacao.md`: texto novo, exato do brief.
  - `instrucoes/base_conferencia.md`: a frase dos marcadores e o item `elementos`.
  - `testes/test_base.py`: respostas falsas com marcadores e `recusas`; aprovada limpa e marcada; `FichaEscolha` nova; item `elementos`; parte `conteudo` nos pedidos.
  - `docs/ARQUITETURA.md`: versão 13, com os passos novos na §7.5, a §7.6 (banco) e os comandos na §8.
  - `ESTADO_ATUAL_pet_sint.md`: versão 3, com as decisões 1 a 12, o catálogo v7 aprovado, o 033 entregue e a pendência nova.
  - `CONTEXT_pet_sint.md`: linhas das decisões de 2026-12-02 e do 033, a nota sobre os vetores adiados e os commits do 032.
  - `LEIA-ME.md`: o comando `elementos` e a pasta `saida/banco_exemplos/`.
- Arquivos preservados literalmente na área afetada:
  - a esteira inteira;
  - `fabrica/comum/api_claude.py` e `fabrica/comum/arquivos.py`;
  - `fabrica/estruturas.py` e `dados/estruturas/`;
  - `dados/base/casos_base.json` e `dados/base/campos_padrao.json`;
  - os demais arquivos de `instrucoes/` e de `dados/`;
  - `scripts/`, `.claude/`, `docs/PLANO.md` e `docs/adr/`.
- Testes rodados e resultado (com a saída colada):

```
$ scripts/verificar.sh
== ruff check
All checks passed!
== ruff format --check
159 files already formatted
== mypy fabrica
Success: no issues found in 36 source files
======================= 1320 passed in 115.18s (0:01:55) =======================

$ uv run pytest testes/test_elementos.py -q
32 passed in 2.03s

$ uv run pytest testes/test_elementos.py testes/test_base.py -q
73 passed in 7.27s
```

- Comandos executados:
  - `uv run python -m fabrica elementos --importar docs/referencias/elementos_peticoes_catalogo_v7_2026-12-01.md`, que só lê o `.md` e grava o `.json`, sem API nem modelo local;
  - `scripts/verificar.sh`;
  - `uv run pytest`, `uv run ruff check`, `uv run ruff format` e `uv run mypy fabrica`;
  - `scripts/entregar.sh 033`.
  Nenhum comando que gaste API ou use o modelo local.
- Arquivos da primeira entrega (commits `4efbf54`, código, e `c7c2bb8`, documentos):

```
fabrica/elementos.py
fabrica/base.py
fabrica/__main__.py
fabrica/comum/formatos.py
dados/elementos/catalogo_v7.json
dados/elementos/mapa_tipos.json
instrucoes/base_redacao.md
instrucoes/base_conferencia.md
testes/test_elementos.py
testes/test_base.py
docs/referencias/elementos_peticoes_catalogo_v7_2026-12-01.md
docs/briefs/brief_033_catalogo_e_banco_de_exemplos_v2_2026-12-02.md
docs/docs/doc_033_catalogo_e_banco_de_exemplos_2026-12-02.md
docs/ARQUITETURA.md
ESTADO_ATUAL_pet_sint.md
CONTEXT_pet_sint.md
LEIA-ME.md

Brief 033: catálogo de elementos e banco de exemplos na base de petições-modelo

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
```

- Arquivos da correção antes da integração (commits `6ca21b6`, código, e `00353cb`, documentos): `testes/test_base.py` e este relatório.
- Lista de arquivos para `git add` e texto do commit: a correção depois da primeira execução no Mac.

```
fabrica/comum/api_claude.py
testes/apoio_api.py
testes/test_api_claude.py
testes/test_base.py
testes/test_erros_opus.py
testes/test_estado.py
testes/test_fichas.py
testes/test_integracao.py
docs/docs/doc_033_catalogo_e_banco_de_exemplos_2026-12-02.md

Brief 033: envio à API por streaming (teto de 32000 da base_redacao)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
```

- Pendências e decisões que ficaram abertas. São decisões do executor onde o brief não dizia, e o responsável pode mudar qualquer uma. **As decisões 1, 2 e 3 foram aceitas pelo responsável em 02/12/2026**; na 2, a falha foi do texto do brief.
  1. **Importação grava fora de `saida/`.** `arquivos.py` só grava em `saida/` e não está entre os arquivos que o brief deixa alterar. Por isso `elementos.importar` grava `dados/elementos/catalogo_v7.json` direto: num temporário, com troca de nome, e recusando se o arquivo já existe. O comando lê o `.md` do caminho dado. É uma exceção à regra de que só `arquivos.py` fala com o disco, e só para esse comando. Sem `--importar`, ou com o `.json` já existente, o comando sai com código 2.
  2. **Três contratos a mais em `formatos.py`:**
     - `RecusaExemplo`, o item de `recusas`;
     - `OferecidosBase`, para `<id>_v<k>_oferecidos.json`, cujo formato o brief não dá;
     - `RecusasIgnoradasBase`, para `<id>_recusas_ignoradas.json`, que guarda as recusas de id não oferecido até o relatório.
  3. **Fichas com `conferir`.** O brief diz "contém `[conferir]`", mas a ficha I08 traz "[conferir o alcance delas depois da ADI 4296]". Com o texto literal, sairiam só três fichas, e o teste 3 pede quatro. O programa marca a ficha que contém "[conferir".
  4. **Onde entrou a frase dos marcadores na instrução de conferência.** O brief manda pôr a frase depois da primeira frase do segundo parágrafo. Sem contar o título, o segundo parágrafo é o que começa com "Responda cada item recebido", e foi ali que ela entrou.
  5. **Texto sem marcador.** Só o texto antes do primeiro marcador reprova, como o brief diz. Um título `#` de nível 1 ali também reprova, porque só o título `##` é aceito. Texto entre um título `##` e o marcador seguinte, depois do primeiro marcador, não reprova e não entra no banco.
  6. **Retomada do banco.** Exemplo ou evento igual a um já gravado (igual em tudo, menos o horário) não é gravado de novo. Isso cumpre "o caso que já tem a aprovada não grava eventos de novo" e cobre também a parada no meio da atualização do banco.
  7. **`erro_apontado`.** Vale só para os itens da conferência, não para as perguntas de citação, e só quando a `base` da parte foi de fato oferecida.
  8. **Comparação de texto.** "Sem espaços repetidos" foi aplicado a todo espaço, inclusive quebras de linha, que viram um espaço só.
  9. **Relatório.**
     - "Obrigatórios sem exemplo" conta qualquer exemplo do tipo que está no banco, mesmo os que deixaram de ser oferecidos.
     - As seções do banco e das reprovadas aparecem sempre, com "nenhum" ou "nenhuma" quando vazias.
     - O `--reprovar` não refaz o relatório: a reprovação aparece no relatório seguinte.
  10. **`--reprovar`:**
      - recusa `--casos` junto e `--motivo` sem `--reprovar`;
      - a nota traz a data, o motivo e os exemplos retirados;
      - repetido, mesmo com outro motivo, não grava nada e avisa que a peça já estava reprovada.
  11. **Testes de apoio, além dos 23:**
      - o comando `elementos`;
      - a marcação válida que não reprova;
      - o pedido de conferência com as fichas e os marcadores;
      - a marcação inválida que leva à refação com o motivo.
  12. **Documentos do Project fora do git.** O brief 033 e o catálogo v7 foram movidos de `~/Downloads` para a raiz do repositório, junto do plano v15, da lista de peças e da arquitetura v4, como o responsável pediu. Os antigos ficam fora do git por nome, em `.git/info/exclude`. Esses dois não estão lá, e `scripts/entregar.sh` os acusou como "arquivo novo fora do manifesto". Resolvido com autorização do responsável em 02/12/2026: os dois nomes entraram em `.git/info/exclude`, ancorados à raiz com uma barra no começo (sem ela, escondiam também as cópias de `docs/briefs/` e `docs/referencias/`), e daqui em diante todo documento do Project gravado na raiz entra nesse arquivo no mesmo passo.
  13. **Aceitar o pedido de integração do ramo `base-032`** (briefs 032 e 033) e rodar o roteiro acima.
- Resumo, Doing, Backlog e Done do `docs/PLAN.md` atualizados: não. Desde o brief 030, o estado vive em `ESTADO_ATUAL_pet_sint.md` e `CONTEXT_pet_sint.md`, que foram atualizados.
