# Relatório do brief 039 — Medição do gemma4:26b-mlx no conferente local

**Data:** 2026-12-24 · **Ramo:** `correcoes-antes-do-ensaio`

**Situação:** o programa de medição está pronto e testado com falsos. **A medição ainda não foi rodada:** quem roda é o responsável, pelo roteiro da seção 1. Os números entram na seção 2.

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

A preencher depois que o responsável rodar.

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
  1. **Rodar a medição** (seção 1), pelo responsável.
  2. Depois dela: os números neste relatório, a conclusão de viabilidade pela sessão do Project e o brief 042.
  3. **O ensaio não pode começar antes disso:** o `gemma3:27b` do `config.toml` não está mais instalado no Mac.
- Resumo, Doing, Backlog e Done do `docs/PLAN.md` atualizados: não: desde o brief 030 o estado fica em `ESTADO_ATUAL_pet_sint.md`, atualizado.
