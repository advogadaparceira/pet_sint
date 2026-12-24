# Relatório do brief 039 — Medição do gemma4:26b-mlx no conferente local

**Data:** 2026-12-24 · **Ramo:** `correcoes-antes-do-ensaio`

**Situação:** o programa de medição está pronto e testado com falsos, e o responsável rodou a medição em 24/12/2026, completa (14 de 14 chamadas). Os números estão na seção 2.

## 1. Roteiro para o responsável

A medição não gasta API. São quatorze chamadas ao modelo local. No `gemma3`, os seis pedidos do `e01` levaram de 21 a 33 segundos cada um.

1. **Reinicie o Mac** e abra só o Ollama.app e o Terminal. Se outros aplicativos abrirem sozinhos, feche-os.
2. **Veja se cabe.** Este comando só consulta:

```
porteiro cabe gemma4:26b-mlx --porta 11434
```

   Só meça se as duas condições valerem:
   - a primeira linha diz que cabe;
   - a linha "Mac:" mostra **pelo menos 35 GB disponíveis**. O porteiro estima 22,1 GB para este modelo, mas o teste da central mediu de 31 a 33 GB em uso.

   Se uma delas faltar, não meça: feche o que estiver aberto ou espere, e consulte de novo. Não descarregue modelo de outro projeto.

3. **Rode a medição:**

```
cd ~/github/pet_sint
.venv/bin/python scripts/medir_modelo_local.py --modelo gemma4:26b-mlx --num-ctx 32768
```

   Cada chamada mostra uma linha. No fim aparecem "Fim: completa." e o caminho do `resumo.md`. Control+C interrompe sem perder o que já foi medido.

4. **Se ela parar por memória** ("Fim: parou por memória…"), repita os passos 1 e 2 e rode com a janela menor. A nova medição vai para outra pasta, e a primeira fica guardada:

```
.venv/bin/python scripts/medir_modelo_local.py --modelo gemma4:26b-mlx --num-ctx 16384
```

5. **Avise a sessão do Claude Code.** Ela copia os números do `resumo.md` para este relatório. Se a medição parar no meio, avise do mesmo jeito.

**Atenção à memória.** O programa para quando a memória disponível fica abaixo de 2 GB. Com 35 GB disponíveis e um modelo que ocupa de 31 a 33 GB, sobram de 2 a 4 GB: a parada com a janela de 32.768 é possível mesmo com tudo certo. Nesse caso vale o passo 4.

## 2. Resultado da medição

Rodada pelo responsável em 24/12/2026, às 02:02. Números copiados de `saida/medicoes/2026-12-24_0202_gemma4-26b-mlx/resumo.md`, que não traz veredito. O veredito está na conclusão de viabilidade do Project (`relatorio_viabilidade_gemma4_26b_pet_sint_2026-12-24.md`, em `~/github/referencias/propostas/unificacao_llm_offline/respostas/`): **a troca está aprovada.**

- Modelo: gemma4:26b-mlx
- Digest: f0fc7e0ae4947d382989b1f57db3d098a86b87c5b6e9523b9561ba81a2a64879
- Ollama: 0.40.25
- Janela (`num_ctx`): 32.768
- Raciocínio: desligado (`think: false`)
- Chamadas feitas: 14 de 14
- Fim: completa.

### 2.1 Caracteres e tokens

| Nº | Grupo | Pedido | Caracteres | Tokens lidos | Caracteres por token | Reaproveitados | Esquema | Resposta |
|---|---|---|---|---|---|---|---|---|
| 1 | e01 | e01_peticao_inicial_jec_001_v1_conferente_local_t1 | 11.166 | 3.871 | 2,88 | 0 | 621 | válida |
| 2 | repetido | e01_peticao_inicial_jec_001_v1_conferente_local_t1_repetido | 11.166 | 3.871 | 2,88 | 3.867 | 621 | válida |
| 3 | e01 | e01_peticao_inicial_jec_001_v2_conferente_local_t1 | 10.740 | 3.767 | 2,85 | 0 | 621 | válida |
| 4 | e01 | e01_peticao_inicial_jec_001_v3_conferente_local_t1 | 11.225 | 3.914 | 2,87 | 2.176 | 621 | válida |
| 5 | e01 | e01_embargos_declaracao_001_v1_conferente_local_t1 | 14.713 | 4.722 | 3,12 | 0 | 621 | válida |
| 6 | e01 | e01_embargos_declaracao_001_v2_conferente_local_t1 | 15.474 | 5.020 | 3,08 | 125 | 621 | válida |
| 7 | e01 | e01_embargos_declaracao_001_v3_conferente_local_t1 | 14.441 | 4.702 | 3,07 | 3.036 | 621 | válida |
| 8 | corrigido | e01_peticao_inicial_jec_001_v1_conferente_local_t1_corrigido | 11.395 | 3.933 | 2,90 | 43 | 621 | válida |
| 9 | corrigido | e01_peticao_inicial_jec_001_v2_conferente_local_t1_corrigido | 10.969 | 3.829 | 2,86 | 0 | 621 | válida |
| 10 | corrigido | e01_peticao_inicial_jec_001_v3_conferente_local_t1_corrigido | 11.454 | 3.976 | 2,88 | 2.238 | 621 | válida |
| 11 | corrigido | e01_embargos_declaracao_001_v1_conferente_local_t1_corrigido | 14.942 | 4.784 | 3,12 | 0 | 621 | válida |
| 12 | corrigido | e01_embargos_declaracao_001_v2_conferente_local_t1_corrigido | 15.703 | 5.082 | 3,09 | 183 | 621 | válida |
| 13 | corrigido | e01_embargos_declaracao_001_v3_conferente_local_t1_corrigido | 14.670 | 4.764 | 3,08 | 3.098 | 621 | válida |
| 14 | longo | medicao_pedido_longo | 59.383 | 17.539 | 3,39 | 3.046 | 621 | válida |

### 2.2 Divisor

- Caracteres por token: menor 2,85, do meio 3,07, maior 3,39.
- **Divisor proposto: 2,7** (o menor valor, menos 5%, cortado na primeira casa).
- Chamadas na conta: 7 (os seis pedidos do e01 e o longo).
- Como os tokens foram somados: o pedido repetido leu o mesmo número de tokens: `prompt_eval_count` já é o total.
- Pedido longo: 3,39 caracteres por token, contra 2,85 a 3,12 nos do e01. Um número bem maior no longo indicaria texto não lido inteiro.

### 2.3 Respostas

| | Chamadas | Válidas | Vazias | Cortadas | Fora do formato | Falhas |
|---|---|---|---|---|---|---|
| Antes da correção | 6 | 6 | 0 | 0 | 0 | 0 |
| Depois da correção | 6 | 6 | 0 | 0 | 0 | 0 |

- Pedido repetido: válida.
- Pedido longo: válida.

Respostas `nao_passa` com trecho que não está na peça. O brief 042 passa a recusá-las:

| | Respostas `nao_passa` | Com trecho fora da peça |
|---|---|---|
| Antes da correção | 0 | 0 |
| Depois da correção | 0 | 0 |

`texto_generico` com `nao_passa`: 0 de 6 antes, 0 de 6 depois.

### 2.4 Tempo, em segundos

| Nº | Total | Carga | Leitura | Resposta | Tokens de resposta |
|---|---|---|---|---|---|
| 1 | 6,8 | 3,0 | 1,9 | 1,9 | 124 |
| 2 | 2,1 | 0,0 | 0,0 | 2,1 | 166 |
| 3 | 3,6 | 0,0 | 1,3 | 2,3 | 189 |
| 4 | 2,5 | 0,0 | 0,7 | 1,9 | 143 |
| 5 | 4,6 | 0,0 | 2,1 | 2,5 | 201 |
| 6 | 4,7 | 0,0 | 1,8 | 2,9 | 220 |
| 7 | 3,3 | 0,0 | 0,7 | 2,7 | 220 |
| 8 | 3,0 | 0,0 | 1,4 | 1,7 | 129 |
| 9 | 3,0 | 0,0 | 1,4 | 1,6 | 139 |
| 10 | 2,3 | 0,0 | 0,7 | 1,7 | 143 |
| 11 | 5,1 | 0,0 | 1,7 | 3,4 | 280 |
| 12 | 6,2 | 0,0 | 1,8 | 4,4 | 377 |
| 13 | 4,3 | 0,0 | 0,6 | 3,6 | 297 |
| 14 | 9,1 | 0,0 | 6,3 | 2,8 | 180 |

### 2.5 Memória do Mac

Pressão: 1 normal, 2 aviso, 4 crítica.

| Nº | Disponível antes | Pior durante | Depois | Troca antes | Troca, pior | Pressão |
|---|---|---|---|---|---|---|
| 1 | 35,0 GB | 15,2 GB | 16,2 GB | 0,0 GB | 0,0 GB | 1 |
| 2 | 16,2 GB | 15,1 GB | 15,5 GB | 0,0 GB | 0,0 GB | 1 |
| 3 | 15,5 GB | 13,5 GB | 15,0 GB | 0,0 GB | 0,0 GB | 1 |
| 4 | 15,5 GB | 13,1 GB | 15,1 GB | 0,0 GB | 0,0 GB | 1 |
| 5 | 15,6 GB | 13,6 GB | 14,9 GB | 0,0 GB | 0,0 GB | 1 |
| 6 | 14,9 GB | 13,5 GB | 15,5 GB | 0,0 GB | 0,0 GB | 1 |
| 7 | 15,5 GB | 13,0 GB | 15,0 GB | 0,0 GB | 0,0 GB | 1 |
| 8 | 15,4 GB | 13,2 GB | 15,9 GB | 0,0 GB | 0,0 GB | 1 |
| 9 | 15,9 GB | 13,2 GB | 15,0 GB | 0,0 GB | 0,0 GB | 1 |
| 10 | 15,3 GB | 13,1 GB | 15,0 GB | 0,0 GB | 0,0 GB | 1 |
| 11 | 15,5 GB | 13,5 GB | 15,5 GB | 0,0 GB | 0,0 GB | 1 |
| 12 | 15,5 GB | 13,4 GB | 15,4 GB | 0,0 GB | 0,0 GB | 1 |
| 13 | 15,5 GB | 13,0 GB | 15,6 GB | 0,0 GB | 0,0 GB | 1 |
| 14 | 15,6 GB | 13,2 GB | 14,9 GB | 0,0 GB | 0,0 GB | 1 |

### 2.6 Quadro das respostas

Concordar não é acertar: o quadro só mostra diferenças. Os trechos de cada resposta ficam no `resumo.md`.

| Peça | Item | medido, antes | medido, depois | gemma3 no e01 | Haiku no e01 | Opus no e01 |
|---|---|---|---|---|---|---|
| e01_peticao_inicial_jec_001_v1 | coerencia | passa | passa | passa | passa | — |
| e01_peticao_inicial_jec_001_v1 | texto_generico | passa | passa | nao_passa | passa | passa |
| e01_peticao_inicial_jec_001_v2 | coerencia | passa | passa | passa | passa | — |
| e01_peticao_inicial_jec_001_v2 | texto_generico | passa | passa | nao_passa | passa | passa |
| e01_peticao_inicial_jec_001_v3 | coerencia | passa | passa | passa | passa | — |
| e01_peticao_inicial_jec_001_v3 | texto_generico | passa | passa | nao_passa | passa | passa |
| e01_embargos_declaracao_001_v1 | coerencia | passa | passa | passa | passa | nao_passa |
| e01_embargos_declaracao_001_v1 | pecas_anteriores | passa | passa | passa | passa | passa |
| e01_embargos_declaracao_001_v1 | texto_generico | passa | passa | nao_passa | passa | passa |
| e01_embargos_declaracao_001_v2 | coerencia | passa | passa | passa | passa | passa |
| e01_embargos_declaracao_001_v2 | pecas_anteriores | passa | passa | passa | passa | passa |
| e01_embargos_declaracao_001_v2 | texto_generico | passa | passa | nao_passa | passa | passa |
| e01_embargos_declaracao_001_v3 | coerencia | passa | passa | passa | nao_passa | nao_passa |
| e01_embargos_declaracao_001_v3 | pecas_anteriores | passa | passa | passa | passa | passa |
| e01_embargos_declaracao_001_v3 | texto_generico | passa | passa | nao_passa | passa | nao_passa |

## 3. O que o programa faz

- Lê os seis pedidos do conferente local do `e01`, sem mudar nada em `saida/pedidos/`, e faz as quatorze chamadas na ordem do brief: o primeiro pedido, o mesmo repetido, os outros cinco, os seis com a pergunta e a instrução corrigidas, e o longo.
- Usa `ModeloLocal.conferir`, da fábrica, com `think: false` e sem `keep_alive`. O modelo, o digest e a janela mudam só em memória; o `config.toml` fica igual.
- Consulta o porteiro uma vez. Se ele não liberar, mostra a razão, não chama o Ollama e não cria pasta.
- Grava em `saida/medicoes/<data>_<hora>_<modelo>/`: `chamadas.jsonl`, `memoria.jsonl`, `resumo.md` e, em `saida/` dentro dessa pasta, os pedidos enviados e as respostas como chegaram.
- Em `chamadas.jsonl`, cada linha traz os caracteres do pedido ao lado dos tokens lidos e a divisão de um pelo outro.
- O resumo traz o divisor proposto, as respostas antes e depois da correção, as respostas `nao_passa` com trecho que não está na peça, o tempo, a memória e o quadro das respostas. Não traz veredito.

## 4. Testes

**Antes do código**, os testes de aceite falhavam:

```
ERROR testes/test_medicao_modelo_local.py - FileNotFoundError: [Errno 2] No s...
1 error in 0.13s
```

**Gate, com o código:**

```
== ruff check
All checks passed!
== ruff format --check
193 files already formatted
== mypy fabrica
Success: no issues found in 42 source files
== pytest testes
======================= 1512 passed in 97.09s (0:01:37) ========================
```

São 29 testes novos. O programa também passa no `mypy --strict`, que o gate só roda em `fabrica/`.

**Defeitos plantados:** estraguei o programa de nove modos, um de cada vez, e em todos algum teste falhou: raciocínio ligado; divisor sem os 5%; repetido e corrigidos na conta; pedido longo fixo em 60 mil; limite de memória desligado; porteiro ignorado; instrução trocada; pasta repetida; mandar repetir com a janela menor já estando nela.

**Ensaio a seco, com os pedidos de verdade do `e01`,** numa cópia temporária já apagada e com Ollama falso: as quatorze chamadas saíram na ordem. Os caracteres dos seis pedidos são os da tabela do brief (11.166, 10.740, 11.225, 14.713, 15.474 e 14.441). O pedido longo ficou com 59.383 caracteres em 32.768 e 27.468 em 16.384. Isso não prova nada sobre o modelo, que não foi chamado.

## 5. Decisões do executor

1. **Pedido longo só com peças inteiras.** O programa escolhe a quantidade que deixa o texto mais perto do alvo; por isso 27.468, e não 30 mil exatos.
2. **Resposta vazia vem antes de cortada.** Uma resposta vazia que parou por tamanho conta como vazia; o motivo da parada fica em `chamadas.jsonl`.
3. **Pedido que falha** (queda ou tempo esgotado) tem coluna própria, "Falhas", com o erro.
4. **Os limites do brief** (2 GB, 60 mil caracteres, 5%) ficam no próprio programa, porque o 039 não pode mudar o `config.toml`.
5. **Nome do modelo na pasta:** o ":" vira "-".

## RELATÓRIO FINAL

- Brief executado: 039, medição do `gemma4:26b-mlx` no conferente local (primeira etapa: o programa).
- Arquivos criados: `scripts/medir_modelo_local.py`, `scripts/medicao_039/conferente_local_corrigida.md`, `scripts/medicao_039/pergunta_texto_generico.txt`, `testes/test_medicao_modelo_local.py` e este relatório.
- Arquivos alterados (com resumo da mudança em uma linha cada):
  - `ESTADO_ATUAL_pet_sint.md`: versão 8, com a integração do `base-032`, a situação dos briefs 039, 042 e 043 e o próximo passo.
- Arquivos preservados literalmente na área afetada: `fabrica/`, `config/`, `dados/`, `instrucoes/`, os outros scripts, `saida/` e `peticoes_para_aprovar/`.
- Testes rodados e resultado (com a saída colada): seção 4.
- Comandos executados: `scripts/verificar.sh`; `pytest` e `mypy --strict` do programa; ensaio a seco em pasta temporária; consultas só de leitura (`porteiro cabe`, `porteiro status`, lista de modelos e versão do Ollama, `vm_stat`, `sysctl`); `scripts/entregar.sh 039`. Nenhum modelo foi chamado.
- Lista de arquivos para `git add` e texto do commit:

```
scripts/medir_modelo_local.py
scripts/medicao_039/conferente_local_corrigida.md
scripts/medicao_039/pergunta_texto_generico.txt
testes/test_medicao_modelo_local.py
ESTADO_ATUAL_pet_sint.md
docs/docs/doc_039_medicao_do_gemma4_26b_2026-12-24.md

Brief 039: programa de medição do modelo local

Mede o gemma4:26b-mlx com os pedidos do conferente local do e01: caracteres
por token, formato, tempo e memória, antes e depois da pergunta corrigida.
A medição é rodada pelo responsável.

Co-Authored-By: Claude Code <noreply@anthropic.com>
```

- Pendências e decisões que ficaram abertas:
  1. ~~Rodar a medição (seção 1), pelo responsável.~~ Feita em 24/12/2026 (seção 2).
  2. ~~Os números neste relatório e a conclusão de viabilidade pela sessão do Project.~~ Feitos em 24/12/2026. Falta o brief 042.
  3. **O ensaio não pode começar antes disso:** o `gemma3:27b` do `config.toml` não está mais instalado no Mac.
- Resumo, Doing, Backlog e Done do `docs/PLAN.md` atualizados: não: desde o brief 030 o estado fica em `ESTADO_ATUAL_pet_sint.md`, atualizado.
