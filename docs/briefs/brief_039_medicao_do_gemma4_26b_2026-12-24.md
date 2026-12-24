# Brief 039 — Medição do gemma4:26b-mlx no conferente local

- Fase: correções antes do próximo ensaio.
- Objetivo: medir, com os pedidos de verdade do conferente local, se o `gemma4:26b-mlx` lê o pedido inteiro, responde no formato e cabe na memória, e quantos caracteres ele lê por token. O brief mede e não dá veredito.
- Quem executa: o Claude Code escreve e entrega o programa de medição; o responsável roda a medição no Mac.
- Seções a ler: `docs/ARQUITETURA.md` §5.12.4 e §7.2; `fabrica/comum/modelo_local.py`; `AGENTS_pet_sint.md` §3, §6 e §7; `~/github/referencias/propostas/unificacao_llm_offline/gemma4_26b/proposta_convergencia_gemma4_26b_v2_2026-12-10.md`, seções 3, 5 e 8 (só leitura).
- Arquivos que pode criar: `scripts/medir_modelo_local.py`; `scripts/medicao_039/conferente_local_corrigida.md` e `scripts/medicao_039/pergunta_texto_generico.txt` (os textos da seção 3.1); `testes/test_medicao_modelo_local.py`; o relatório `docs/docs/doc_039_medicao_do_gemma4_26b_<AAAA-MM-DD>.md`.
- Arquivos que pode alterar: `ESTADO_ATUAL_pet_sint.md`.
- Arquivos que não pode tocar: `fabrica/`, `config/`, `dados/`, `instrucoes/`, os outros scripts, `saida/` (só o responsável, ao rodar a medição, cria `saida/medicoes/`), os briefs e relatórios anteriores e qualquer outro repositório.
- Teste de aceite: os da seção 6, escritos antes do código.
- Critério de conclusão: programa e testes entregues por `scripts/entregar.sh 039`, com o gate verde; depois de o responsável rodar, os números copiados para o relatório e entregues por `scripts/entregar.sh --documentos`.
- Fora do escopo: trocar o modelo e mudar a pergunta ou a instrução em uso (brief 042); dizer se o modelo serve; medir o acerto do conferente, que só o teste com erros plantados mede; baixar, iniciar, parar ou descarregar modelo; chamar a API da Claude.
- Decisões do responsável já escritas abaixo (24/12/2026): a pergunta e a instrução corrigidas; a repetição com a janela menor; os 35 GB disponíveis antes de medir.
- Depende de: integração do `base-032` ao `main` (feita, commit `0d4f6b7`).

---

## 1. Por que medir agora

- O `gemma3:27b`, que está no `config.toml`, não está mais instalado no Mac (lista de modelos do Ollama consultada em 24/12/2026). Sem outro modelo, o conferente local fica indisponível, e o ensaio não fecha: os embargos, de risco alto, esperam por ele.
- O `gemma4:26b-mlx` está instalado, com o digest `f0fc7e0ae4947d382989b1f57db3d098a86b87c5b6e9523b9561ba81a2a64879`, o mesmo da proposta da central.
- O programa estima o tamanho do pedido pelos caracteres. Cada modelo divide o texto de um jeito, e o número medido no `gemma3` não vale para o `gemma4`.

## 2. O que é medido

| Medida | Como |
|---|---|
| **Caracteres do pedido** | total de caracteres do texto enviado (`messages[0].content`), contado no envio |
| **Tokens lidos** | `prompt_eval_count` e `prompt_eval_cached_count`, como o Ollama devolve; os dois são gravados |
| **Caracteres por token** | caracteres do pedido divididos pelos tokens lidos (seção 4) |
| Esquema da resposta | caracteres do esquema, em coluna separada: não entra na divisão, porque o programa também não o conta |
| Resposta | válida, vazia, cortada (`done_reason` igual a `length`) ou fora do formato |
| Trecho | se o `trecho` de cada item está na peça, com a normalização do Anexo D |
| Tempo | total, de carga, de leitura e de resposta |
| Memória | disponível, área de troca e pressão do macOS, a cada segundo: antes, o pior valor durante e depois |

## 3. Os pedidos

Quatorze chamadas, nesta ordem, com janela (`num_ctx`) de 32.768, a proposta para todos os projetos:

- **1ª:** o pedido do conferente local da inicial v1 do `e01`;
- **2ª:** o mesmo pedido, repetido. Serve para saber se `prompt_eval_count` inclui o que veio da memória do modelo (seção 4);
- **3ª a 7ª:** os outros cinco pedidos do conferente local do `e01`: inicial v2 e v3, embargos v1, v2 e v3;
- **8ª a 13ª:** os mesmos seis pedidos do `e01`, com a pergunta e a instrução corrigidas (seção 3.1);
- **14ª:** um pedido longo, montado pelo programa com a instrução, os itens e a ficha dos embargos e as três versões da peça em sequência, inteiras e repetidas até chegar o mais perto possível do tamanho pedido. Mostra se o texto longo é lido inteiro e quanta memória ocupa. A resposta dele não é comparada. Fica por último porque é o que mais pode parar por memória.

**Tamanho do pedido longo:** proporcional à janela. Cerca de 60 mil caracteres em 32.768 e 30 mil em 16.384.

Os seis pedidos são lidos de `saida/pedidos/` (`e01_<peça>_001_v<N>_conferente_local_t1.json`), sem mudar o texto. Se faltar algum, o programa para e diz qual. O repetido, os corrigidos e o longo recebem nome próprio, porque `Arquivos` recusa gravar duas respostas com o mesmo nome.

| Pedidos | Entram no cálculo do divisor | Entram no quadro das respostas |
|---|---|---|
| Os seis do `e01` | sim | sim, como "antes" |
| O repetido | não | não |
| Os seis corrigidos | não | sim, como "depois" |
| O longo | sim | não |

### 3.1. A pergunta e a instrução corrigidas

Decisão do responsável de 24/12/2026. A pergunta de hoje, "A peça usa os fatos concretos da ficha, ou caberia em qualquer caso?", tem duas metades opostas, e não diz qual delas é `passa`.

- **Pergunta de `texto_generico`:** "A peça usa os fatos concretos da ficha, e não um texto que caberia em qualquer caso?"
- **Instrução do conferente local:**

> # Conferente local
>
> Leia a peça fictícia e a ficha do caso. Responda só os itens recebidos, cada um com `passa` ou `nao_passa`. `passa` quer dizer que a resposta à pergunta é sim; `nao_passa`, que é não.
>
> Em cada item, ponha o trecho curto da peça que justifica a resposta, copiado letra por letra: sem resumir, sem juntar partes diferentes, sem reticências e sem comentário seu.
>
> Responda só com o JSON curto no formato pedido: item, resposta e trecho.

Os dois textos ficam em `scripts/medicao_039/`, e não no código. O programa troca, no pedido lido, só a parte `instrucoes` e a pergunta de `texto_generico`; a ficha, a peça e as outras perguntas ficam iguais. O brief 042 leva para `dados/` e `instrucoes/` os mesmos textos, para que o ensaio use o que foi medido.

## 4. Caracteres por token e divisor

**Tokens lidos.** O Ollama instalado informa à parte os tokens que reaproveitou da memória (`prompt_eval_cached_count`). O pedido repetido diz como somar:

- `prompt_eval_count` igual nas duas vezes: ele já é o total;
- menor na segunda, e a soma com os reaproveitados igual à da primeira: o total é a soma;
- outro resultado: "contagem não conclusiva". O cálculo usa só as chamadas sem reaproveitamento, e o resumo diz quantas foram.

**Cálculo, declarado antes de medir:**

- caracteres por token de cada chamada, com o menor valor, o do meio e o maior;
- **divisor proposto = o menor valor, menos 5%, cortado na primeira casa decimal.** É pessimista de propósito: o programa tem de estimar tokens a mais, nunca a menos.

No `gemma3:27b`, com os mesmos seis pedidos, a regra dá o valor que já estava decidido:

| Pedido do `e01` | Caracteres | Tokens lidos | Caracteres por token |
|---|---|---|---|
| Inicial v1 | 11.166 | 3.868 | 2,89 |
| Inicial v2 | 10.740 | 3.764 | 2,85 |
| Inicial v3 | 11.225 | 3.911 | 2,87 |
| Embargos v1 | 14.713 | 4.719 | 3,12 |
| Embargos v2 | 15.474 | 5.017 | 3,08 |
| Embargos v3 | 14.441 | 4.699 | 3,07 |

Menor valor 2,85; menos 5%, 2,71; divisor 2,7.

**O divisor medido só vale para o modelo local.** Nos pedidos gravados, os modelos da API leram de 2,1 a 2,4 caracteres por token nas redações e conferências. O brief 042 separa os dois números.

## 5. O programa

`scripts/medir_modelo_local.py --modelo gemma4:26b-mlx --num-ctx 32768`

- **Usa o caminho de verdade.** Chama `ModeloLocal.conferir`, com o porteiro, a conferência do digest e a validação do formato que a fábrica já tem. Não escreve outro cliente do Ollama.
- **Configuração em memória.** Lê `config/config.toml` e troca, só numa cópia em memória, o nome, a etiqueta, o digest, a janela e a espera pelo porteiro (zero). O digest vem da lista de modelos do Ollama e vai para o resumo. O arquivo não muda.
- **Raciocínio desligado.** A função de envio, que já entra por parâmetro, acrescenta `think: false` ao pedido e guarda a resposta crua. É também onde os caracteres são contados.
- **Grava à parte.** Tudo vai para `saida/medicoes/<AAAA-MM-DD_HHMM>_<modelo>/`, com `Arquivos` e `Registro` montados nessa pasta. Nada entra em `saida/pedidos`, `saida/respostas` ou `saida/registro`, porque o relatório da rodada conta as chamadas de lá. Nenhum arquivo existente é sobrescrito.
- **Arquivos:** `chamadas.jsonl`, com uma linha por chamada e todas as medidas da seção 2, gravada assim que a chamada termina; `memoria.jsonl`; `resumo.md`.
- **Porteiro:** consulta uma vez. Só segue com o código 0. Com outro código, mostra a razão, não chama o Ollama e termina. Não existe opção para rodar assim mesmo.
- **Parada pela memória:** se a memória disponível ficar abaixo de 2 GB ou a pressão chegar a crítica, não faz a chamada seguinte, grava o que mediu e diz por quê. Não descarrega o modelo. Se a janela era a de 32.768, a mensagem manda repetir com `--num-ctx 16384`.
- Falha em uma chamada não apaga as outras: fica registrada, e a medição segue.

**`resumo.md`** traz, nesta ordem: modelo, digest, versão do Ollama e janela; a tabela das chamadas, com caracteres, tokens e caracteres por token; o menor valor, o do meio, o maior e o divisor proposto; como os tokens foram somados; quantas respostas válidas, vazias, cortadas e fora do formato, antes e depois da correção; quantas respostas `nao_passa` trazem trecho que não está na peça, antes e depois (o 042 passa a recusar essas respostas); tempo; memória; e o quadro das respostas. Não traz veredito.

**Quadro das respostas.** Para cada item dos seis pedidos: a resposta e o trecho do `gemma4` **antes** e **depois** da correção, ao lado das que o `e01` guarda do `gemma3`, do Haiku (`_checklist`) e do Opus (`_desempate`, quando houver). Concordar não é acertar: o quadro só mostra diferenças.

**Ponto a olhar no quadro.** No `e01`, o `gemma3` respondeu `nao_passa` em `texto_generico` nos seis pedidos, e o Haiku respondeu `passa` nos seis. Em pelo menos um deles, a justificativa do `gemma3` diz que a peça se refere a fatos específicos do caso, o que seria `passa`. O resumo diz, numa linha, quantas vezes o `gemma4` respondeu `nao_passa` nesse item antes e depois da correção.

## 6. Testes de aceite

Com Ollama e porteiro falsos e pasta temporária:

1. o pedido enviado leva `think: false`, a janela e o modelo da linha de comando, e o texto é igual ao do pedido do `e01`. Nos seis corrigidos, só a instrução e a pergunta de `texto_generico` mudam;
2. os caracteres gravados são os do texto enviado, e caracteres por token é essa divisão;
3. com os seis pares da tabela da seção 4, o divisor proposto é 2,7, e as chamadas corrigidas e a repetida não mudam o número;
4. as três formas de somar os tokens da seção 4;
5. resposta vazia, cortada e fora do formato são contadas cada uma no seu lugar, e a medição segue;
6. porteiro com código 1, 2 ou 3: nenhum pedido enviado;
7. memória abaixo do limite: a chamada seguinte não sai, e o resumo diz o motivo e manda repetir com 16.384;
8. duas medições seguidas ficam em pastas diferentes; `saida/pedidos`, `saida/respostas`, `saida/registro` e `config.toml` continuam iguais;
9. nenhum pedido leva `keep_alive`;
10. o pedido longo fica perto de 60 mil caracteres com 32.768 e de 30 mil com 16.384, sempre com versões inteiras da peça;
11. o quadro traz, para cada item, a resposta de antes e a de depois; as contagens de trecho não achado são separadas;
12. os textos de `scripts/medicao_039/` são os da seção 3.1, letra por letra, e não aparecem no código.

## 7. Roteiro para o responsável

O executor põe este roteiro no relatório, com os comandos conferidos. A medição não gasta API.

1. **Reinicie o Mac** e abra só o Ollama.app e o Terminal. Se outros aplicativos abrirem sozinhos, feche-os.
2. **Veja se cabe.** Este comando só consulta:

```
porteiro cabe gemma4:26b-mlx --porta 11434
```

   Só meça se as duas condições valerem:
   - a primeira linha diz que cabe;
   - a linha "Mac:" mostra **pelo menos 35 GB disponíveis**. O porteiro estima 22,1 GB para este modelo, mas o teste da central mediu de 31 a 33 GB em uso.

   Se uma delas faltar, não meça: feche o que estiver aberto ou espere, e consulte de novo. Não descarregue modelo de outro projeto.

3. **Rode a medição**, na pasta do projeto. São quatorze chamadas; no `gemma3`, os seis pedidos do `e01` levaram de 21 a 33 segundos cada um.

```
.venv/bin/python scripts/medir_modelo_local.py --modelo gemma4:26b-mlx --num-ctx 32768
```

4. **Se ela parar por memória,** repita os passos 1 e 2 e rode com a janela menor. A nova medição vai para outra pasta, e a primeira fica guardada:

```
.venv/bin/python scripts/medir_modelo_local.py --modelo gemma4:26b-mlx --num-ctx 16384
```

5. **Avise a sessão do Claude Code.** Ela copia os números do `resumo.md` para o relatório. Se a medição parar no meio, avise do mesmo jeito: o que foi medido está gravado.

## 8. Depois da medição

A sessão do Project lê o relatório e escreve a conclusão de viabilidade em `~/github/referencias/propostas/unificacao_llm_offline/respostas/relatorio_viabilidade_gemma4_26b_pet_sint_<AAAA-MM-DD>.md`, o lugar que a central pediu, com as respostas da seção 8 da proposta dela e mais:

- o veredito: roda, não roda ou roda com condição, e o motivo;
- nome, etiqueta, digest e janela;
- **o divisor medido** e como os tokens lidos são somados;
- se a pergunta e a instrução corrigidas resolveram o problema de `texto_generico`, ou o que ainda ajustar nelas.

O brief 042 só troca o modelo com esse arquivo no disco.

## Recomendação de execução

Claude Sonnet 5.5, esforço médio: é um programa isolado, com o cálculo e os testes já definidos aqui, e não toca a fábrica.
