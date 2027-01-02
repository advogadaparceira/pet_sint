# Pendências para definir no computador

Lista única dos pontos que pedem uma decisão ou um comando do responsável. Enquanto ele trabalha pelo celular, cada brief segue com o valor provisório que o próprio brief declara (decisão tomada por falta de resposta). Pedido do responsável em 2026-11-21: "Coloque resoluções provisórias e registre esses pontos para serem definidos quando eu estiver no computador".

Cada linha: o ponto, o valor provisório em uso e o brief onde ele aparece. Nada aqui é regra nova: quando o responsável definir, uma sessão troca o valor no arquivo indicado e risca a linha.

## Comandos na máquina do responsável

| Ponto | Provisório em uso | Brief |
|---|---|---|
| ~~Rodar o gate (`scripts/verificar.sh`) na máquina dele~~ | Resolvido em 2026-11-23: 1.180 testes passando no MacBook Pro M5 | 001, 026 |
| ~~Os 5 comandos da conferência da máquina (Python, Ollama, porteiro, memória, disco)~~ | Resolvido em 2026-11-23 (relatório do 002, seção "Conferência da máquina") | 002, 026 |
| Chave da API em `ANTHROPIC_API_KEY` | Sem chave: `ensaio` e `fichas` só gravam pedidos; `avancar` para pedindo a chave | 002, 015 |
| `python -m fabrica preparar` na máquina, para ver `saida/preparacao/<tipo>_estrutura.md` | Rodou só na nuvem (sai sem erro) | 014 |
| Bash 5 no Mac (`brew install bash`): o Bash 3.2 do macOS não tem o recurso que `scripts/entregar.sh` usa, e 4 testes de `test_entrega.py` falham com ele | Bash 5.3.20 instalado pelo Homebrew em 2026-11-23 | 026 |
| ~~Caminhos do porteiro~~ | Saíram do `config.toml` no brief 045: estão no arquivo copiado do porteiro. Antes, resolvido: `/opt/homebrew/bin/python3` e `/Users/sidarta48/github/porteiro_local/bin/porteiro`, conferidos em 28/11/2026, brief 030 | 030 |

### Prova da fila do porteiro (brief 045)

Só para o responsável, com o Ollama.app aberto e o código do 045 na pasta. Não gasta API. Leva cerca de 14 chamadas ao `gemma4:26b-mlx`.

1. Conferir que a fila está vazia:

```
porteiro fila
```

2. No Terminal A, na pasta do repositório que tem a `saida/` do ensaio `e01`:

```
.venv/bin/python scripts/medir_modelo_local.py --modelo gemma4:26b-mlx --num-ctx 32768
```

3. No Terminal B, enquanto a medição roda: precisa mostrar o pet_sint usando o `gemma4:26b-mlx`.

```
porteiro fila
```

4. Terminada a medição: a fila vazia, e o modelo fora da memória.

```
porteiro fila
porteiro status
```

Se a medição disser `O porteiro não deu a vez`, outro projeto está usando um modelo: ela não espera na fila. Rode de novo mais tarde.

### Comparação da LLM local com a API na leitura dos trechos (brief 057)

Só para o responsável, com o Ollama.app aberto. Não gasta API e não muda nenhuma petição.

```
cd ~/github/pet_sint
uv run python scripts/comparar_triagem_local.py --correcao K0001
```

Já rodou em 26/12/2026: a LLM local achou 4 dos 29 trechos que a API achou (14%; o mínimo era 90%). Por isso, desde o brief 058, quem diz quais trechos têm o problema é a API. O programa fica só para medir de novo, por exemplo com outro modelo local.

### Os casos difíceis da correção K0001 (brief 058)

Só para o responsável. **Gasta API: cerca de US$ 0,19 se as propostas servirem, e cerca de US$ 1,61 se nenhuma servir.** A janela mostra como máximo o limite de US$ 10,00 por envio. Não usa a LLM local.

Na página de revisão, em "Casos difíceis", clique em "Selecionar todos" e em "Mandar para a API". As propostas que a API já escreveu são conferidas primeiro; ela só escreve de novo as que não servirem. Isto precisa do código do brief 058 na pasta usada pela página.

### A lei com o número em toda citação (brief 061)

Só para o responsável. Não gasta API nem usa a LLM local. **Faça antes de rodar os campos**, porque as citações mudam o texto das petições.

```
cd ~/github/pet_sint
git pull origin correcoes-antes-do-ensaio
```

Abra a página de revisão e clique em "Levar ao banco o que já foi decidido". Ela mostra cerca de 1.280 petições e custo zero; confirme. Leva cerca de um minuto. Nenhum trecho aprovado volta para "a revisar". Para voltar atrás: aba "Banco inteiro", "Desfazer em todas".

A citação que o programa não completou fica em `saida/acervo/citacoes_a_completar.md`: é a da `L18_084`, do estatuto de uma associação. Não precisa de resposta.

### O conserto dos erros confirmados nos lotes (brief 062)

Só para o responsável. Usa a API, com limite total de US$ 20. **Faça depois do passo anterior e antes de rodar os campos:** a petição que muda depois de um pedido é paga de novo.

Feche a página de revisão e rode:

```
cd ~/github/pet_sint
uv run python -m conserto teste
```

O programa mostra o custo e pergunta `Seguir? (s/n)`. O teste usa 10 petições, custo provável de US$ 0,65, e **não muda o banco**. O resultado fica em `saida/conserto/teste_<data e hora>.md`, com o problema, o antes, o depois e a conferência. Se estiver bom:

```
uv run python -m conserto graves
uv run python -m conserto tudo
```

| Comando | Petições | Custo provável | Custo máximo |
|---|---|---|---|
| `teste` | 10 | US$ 0,65 | US$ 6,12 |
| `graves` | 80, com as do teste já pagas | US$ 5,31, com o teste | o limite de US$ 20 |
| `tudo` | 291, com as anteriores já pagas | US$ 19,12, com os anteriores | o limite de US$ 20 |

O total provável fica perto do limite. Se ele chegar antes do fim, o programa para, diz quantas faltam, e nada se perde. O limite é `limite_total_dolares`, em `conserto/config.toml`.

Pode fechar o Terminal no meio: o mesmo comando continua de onde parou, sem pagar de novo. `uv run python -m conserto situacao` mostra em que pé está, sem gastar. Para voltar atrás numa petição: página, aba "Banco inteiro", "Erros confirmados na revisão dos lotes", "Desfazer nesta".

### Os campos com nome e o resumo (briefs 060, 061 e 064)

Só para o responsável, com a página fechada ou aberta. Não usa a LLM local. Limite total de US$ 10, em `campos/config.toml`; a amostra de 31/12/2026 gastou US$ 1,14.

A amostra já foi lida, e o modelo está escolhido: o Haiku no banco inteiro, e o Sonnet só no que ele não resolver. O conserto dos lotes já rodou em 31/12/2026. Petição que mudar depois deste comando, como as 23 que ainda esperam norma, pode ser paga de novo: cerca de US$ 0,002 cada, no Haiku.

```
cd ~/github/pet_sint
git pull origin correcoes-antes-do-ensaio
uv run python -m campos tudo --modelo haiku --reserva sonnet
```

O comando mostra o custo e pergunta uma vez só. Provável do Haiku: US$ 2,75. O Sonnet custa cerca de US$ 0,01 por petição e usa o que sobrar do limite. Se o limite chegar antes do fim, o programa para e diz quantas faltam.

Para parar, Control + C. O mesmo comando continua de onde parou, sem pagar duas vezes. `uv run python -m campos situacao` diz quanto falta e não gasta. O resultado fica em `saida/campos/relatorio.md`.

### Os guardrails (brief 059)

Só para o responsável, na página de revisão, na aba "Guardrails". Precisa do código do brief 059 na pasta usada pela página. Enquanto não houver aprovação, nenhuma regra vale para as próximas petições: convém aprovar antes do próximo ensaio.

1. **K0001 e K0002** esperam a decisão. A K0001 tem um texto sugerido, com o botão "Usar este texto". Não gasta API.
2. **"Procurar erros repetidos nos lotes". Gasta API: provável de US$ 0,52 e no máximo US$ 1,43.** Lê 282 problemas de 249 petições, num pedido só. A página mostra o custo antes e só roda com a confirmação.

### Revisão das petições dos lotes pela API (briefs 053 e 066)

Só para o responsável. **Gasta API, até US$ 6 por lote.** O lote 20, com 20 petições, deve custar menos de US$ 1; um lote de 100, perto de US$ 3,30. É uma linha só:

```
cd ~/github/pet_sint && git pull origin correcoes-antes-do-ensaio && caffeinate -i uv run python -m revisao_lotes --lote 20
```

Para outros lotes, troque o número; `--lote` pode ser repetido, e `--limite 10` muda o limite, em dólares inteiros, de todos os lotes pedidos juntos. Para parar, Control + C. O mesmo comando continua de onde parou, sem pagar duas vezes. No fim, o Terminal mostra o resultado do lote e o dos lotes 1 a 19, para comparar. O resto fica em `~/github/pet_sint_lotes/revisao_api/relatorio.md`.

### Troca do endereçamento nas petições da base (brief 049)

Só para o responsável, depois de trazer a entrega para `~/github/pet_sint`. Não gasta API nem usa o modelo local. Tem de rodar **antes** de `preparar` e de `ensaio --novo`.

```
cd ~/github/pet_sint
uv run python -m fabrica base --trocar-enderecamento
```

Rodado de novo, responde que não há nada a trocar.

### Trazer a tabela de normas corrigida (brief 049, versão 2)

A tabela está congelada. A correção do art. 18 do CDC só é trazida para `~/github/pet_sint` com o ensaio `e02` encerrado e antes do próximo ensaio. O responsável disse em 25/12/2026 que o `e02` está encerrado: falta só trazer.

### Correção no banco inteiro (brief 054)

Só para o responsável, com a página de revisão fechada (Control + C no Terminal dela). Trazer não gasta API.

```
cd ~/github/pet_sint
git pull --ff-only origin correcoes-antes-do-ensaio
uv run python -m fabrica revisar --rodada b01
```

Na página, clicar em "Levar ao banco o que já foi decidido". Tem de mostrar 1.135 petições, de graça. Depois, "Confirmar".

### Conferência das normas no texto oficial (brief 047)

Só para o responsável. Não gasta API nem usa o modelo local; só abre páginas oficiais, uma a cada 3 segundos.

1. A tabela da fábrica:

```
cd ~/github/pet_sint_043
uv run python scripts/conferir_normas.py --tabela
```

2. As petições dos lotes, com as súmulas e os temas do claw_precedentes:

```
cd ~/github/pet_sint_043
uv run python scripts/conferir_normas.py --lotes ~/github/pet_sint_lotes --precedentes "$(ls ~/github/claw_precedentes/dados/exportacoes/canonico_*.jsonl | tail -1)"
```

A última linha de cada um diz onde está o relatório. "Não provada" não quer dizer errada: o programa não conseguiu conferir.

### A lista de componentes e a classificação para o pandora_96 (briefs 050, 051 e 063)

Só para o responsável. Não gasta API. Os passos 1 e 2 não usam o modelo local; do 3 em diante, usam. A ordem é esta.

**Os passos 1 e 2 precisam ser rodados de novo** (brief 063). A lista de 31/12/2026, versão 7.1, saiu com 29 campos vazios, porque o programa lia mal algumas páginas. Antes, traga a correção com `git pull origin correcoes-antes-do-ensaio`.

1. Conferir as normas da lista na página oficial. Abre cerca de 45 páginas, uma a cada 3 segundos; no mesmo dia, usa as que já baixou:

```
cd ~/github/pet_sint
uv run python scripts/conferir_normas.py --lista --precedentes "$(ls ~/github/claw_precedentes/dados/exportacoes/canonico_*.jsonl | tail -1)"
```

2. Gerar a lista:

```
uv run python -m exportacao lista --nova-versao
```

Sai como versão 7.2. O esperado é `Campos vazios por norma não confirmada: 0`. A última linha diz onde está o arquivo. Ao lado dele, o `relatorio.md` mostra cada campo que saiu vazio e a norma que faltou. Sem o passo 1, todo campo que cita norma sai vazio. Se o conteúdo mudar depois, o comando avisa e pede `--nova-versao`.

3. Classificar uma amostra. **Não rode com um ensaio andando.** O programa pede a vez ao porteiro sozinho; se ela não vier, ele diz por quê e não usa o modelo:

```
uv run python -m exportacao classificar --de todas --amostra 40
```

A última linha diz onde está o arquivo. Leia nele a área e o assunto de cada parágrafo, e a tabela com o tempo previsto para o resto.

4. Se a amostra estiver boa, classificar a base (344 textos, 688 perguntas):

```
uv run python -m exportacao classificar
```

5. Os lotes, **só depois de `conserto tudo`** (ver "O conserto dos erros confirmados nos lotes"), porque parágrafo mudado é perguntado de novo. São perto de 15 mil textos:

```
uv run python -m exportacao classificar --de lotes
```

Pode fechar com Ctrl+C: o mesmo comando continua de onde parou. `--so-contar` mostra quanto falta, sem usar o modelo. Se algum parágrafo falhar, repita o comando com `--refazer-falhas`.

### O primeiro lote: um comando só (brief 065)

Só para o responsável. Substitui os passos da seção seguinte e o `campos tudo` da seção dos campos. **Gasta API:** pouco, no Sonnet, só com as 9 petições sem campos; o programa mostra o custo e pergunta antes. Não usa o modelo local. É uma linha só:

```
cd ~/github/pet_sint && git pull origin correcoes-antes-do-ensaio && caffeinate -i uv run python -m campos tudo --modelo sonnet; caffeinate -i uv run --with pypdf python scripts/conferir_normas.py --peticoes --precedentes "$(ls ~/github/claw_precedentes/dados/exportacoes/canonico_*.jsonl | tail -1)"; uv run python -m exportacao exportar --de todas --lote-de-teste
```

### As petições para o pandora_96 (brief 052)

Só para o responsável. Não gasta API nem usa o modelo local. Precisa da lista gerada, da classificação e dos mapas de campos. A ordem é esta.

1. Trazer o programa novo:

```
cd ~/github/pet_sint
git pull origin correcoes-antes-do-ensaio
```

2. Conferir as normas de todas as petições na página oficial. É o único passo que abre a internet: perto de 185 páginas, uma a cada 3 segundos. No mesmo dia, usa as que já baixou:

```
uv run python scripts/conferir_normas.py --peticoes --precedentes "$(ls ~/github/claw_precedentes/dados/exportacoes/canonico_*.jsonl | tail -1)"
```

A lista "Não existe" do relatório é a que importa: petição que cita uma dessas não sai.

3. Ver o que sairia, sem exportar:

```
uv run python -m exportacao exportar --de todas --lote-de-teste --so-conferir
```

4. Exportar o lote de teste:

```
uv run python -m exportacao exportar --de todas --lote-de-teste
```

A última linha diz onde está a pasta. Petição corrigida depois precisa de mapa, de classificação e, se a correção trouxe norma nova, do passo 2 outra vez; o programa diz qual comando falta. Sem `--lote-de-teste`, só saem as que você já leu.

## Valores do `config/config.toml`

| Ponto | Provisório em uso | Brief |
|---|---|---|
| ~~`modelo_local.etiqueta_completa` e `modelo_local.digest` do `gemma3:27b`~~ | Resolvido em 2026-11-23: `gemma3:27b`, digest `6be2e2ba…eefe7d` | 002, 026 |
| ~~Janela da conferência local (`janela_local.inicio` e `fim`)~~ | Resolvido em 2026-11-23: 24 horas, escrita como 00:00 às 23:59 | 002, 026 |
| ~~Janela de 24 horas: a regra de `estado.py` trata início igual ao fim como janela vazia~~ | Resolvido em 2026-11-28: início igual ao fim vale como 24 horas | 026, 027 |
| Data da conferência da lista de DDDs inexistentes | 2026-11-21 | 002 |
| Quantidade de peças por tipo | 10 | 002 |

## Dados de `dados/`

| Ponto | Provisório em uso | Brief |
|---|---|---|
| ~~Conferir os 56 textos de lei da tabela de normas na fonte oficial (o Planalto não abriu da nuvem)~~ | Resolvido em 2026-11-28, pelo navegador do Mac: 54 conferem; 2 corrigidos | 014, 028 |
| Aprovar cada arquivo de `dados/` pelo roteiro do relatório do 014 | Aprovação antecipada ("Aprovo pode seguir até o fim de todos os briefs sem mais aprovação futuras") | 014 |
| ~~Faixas de CEP das 12 cidades~~ | Dispensado pelo responsável em 2026-11-28: irrelevante para gerar petições sintéticas; os valores atuais ficam | 014, 027 |
| ~~Carnaval, Sexta-feira da Paixão e Corpus Christi como feriado~~ | Dispensado pelo responsável em 2026-11-28: as datas são irrelevantes para gerar petições sintéticas; fica fora da lista | 014, 027 |
| Dias de eleição (4 e 25 de outubro de 2026) como feriado | Dentro da lista | 014 |
| Recesso do art. 220 do CPC (20/12 a 20/01) | A contagem de prazo não o trata; as datas do MVP ficam até agosto para o ajuizamento | 014 |
| Itens de conferência por tipo em `tipos.json` | Os que o relatório do 014 lista (item 3 das pendências) | 014 |

## Regras do programa

| Ponto | Provisório em uso | Brief |
|---|---|---|
| ~~`preparar` não roda duas vezes seguidas (não sobrescreve `saida/preparacao/`)~~ | Resolvido: refaz a pasta desde o brief 027 e guarda as validações da rodada desde o 045 | 014, 027, 045 |
| Prazo da determinação judicial na manifestação | Sorteado entre "não fixado" (5 dias úteis), 10 e 15 dias úteis | 015 |
| Prazo pedido na ciência e prazo | Sorteado entre 10, 15, 20 e 30 dias | 015 |
| Resposta da ficha fora do formato duas vezes | Descarte e ficha nova na casa, sem o retorno com motivo | 015 |
| Número da ficha nova da casa | O seguinte do tipo na rodada (011, 012...; no ensaio, 002, 003) | 015 |
| Rodar `preparar` antes do `ensaio`: a redação lê a estrutura de `saida/preparacao/<tipo>_estrutura.json` | Sem a estrutura, `avancar` para na redação com o arquivo que falta | 016 |
| Teto de saída do conferente local (a configuração não tem `[tarefas.conferente_local]`) | 2000 tokens, constante em `fabrica/conferencia/local.py` | 017 |
| Lista oficial dos códigos de banco para o detector | Vazia: nenhum código é acusado | 009, 017 |
| Manifestação do ensaio passa pelo conferente local só se a casa 1 for uma das 2 sorteadas | Sem exceção para o ensaio | 017 |
| Veredito da categoria formato: o condutor grava só o destino `reprovada_formato` e encerra a versão antes da etapa de decisão | O destino é a fonte; `decisao.veredito_de_formato` monta o veredito para quem lê o destino (relatório do 023) | 018 |
| O Opus, no risco alto, recebe as respostas do Haiku e do modelo local? | Não: só na discordância ele as recebe; no risco alto e no médio sem local responde sozinho | 018 |
| Citação não resolvida que o checklist responde "não passa" | Reprova pelo item `citacao_fora_da_tabela` | 018 |
| Peça aprovada em modo de teste vai para `saida/aprovadas/`? | Não (só fora do modo de teste) | 018 |
| Semelhança com mais de uma aprovada do tipo | Vale o maior índice; texto com menos de 5 palavras vira um trecho só | 018 |
| `juizo_trocado` nos embargos: "Tribunal de Justiça do Estado de <estado da ficha>" | O estado vai pela sigla da UF da ficha (os dados não têm o nome por extenso dos estados) | 019 |
| "Bloco de fundamentos" onde entra a frase do `termo_inequivoco` | O primeiro presente entre `fundamentos`, `razoes`, `novo_endereco` e `exposicao` (os embargos e a manifestação não têm bloco `fundamentos`) | 019 |
| `valor_trocado` nos embargos "com valor na decisão" | Só quando a extração da original traz algum valor da ficha; sem valor, os embargos recebem outro erro de regra | 019 |
| Erro de regra sorteado que não cabe na peça (por exemplo, sem citação para trocar) | O sorteio só oferece a cada peça os erros que cabem nela; a peça em que nenhum cabe fica sem cópia por programa | 019 |
| Nomes dos cartões de amostra e de leitura | `saida/cartoes/<rodada>_amostra_copias.md`, `<rodada>_amostra_descartadas.md` e `<peça>_v<k>_leitura_publicacao.md`; o do ensaio, `<peça>_ensaio.md`; as amostras sorteadas em `saida/erros/<rodada>_amostras.json` | 020 |
| Peça com "sim" na pergunta de dado real (no cartão ou na leitura) | Não é publicada | 020 |
| Versão publicada no ensaio | A aprovada pela fábrica; sem versão aprovada, a primeira | 020 |
| `publicar` rodado de novo | Não regrava o que já existe (nem o índice) | 020 |
| Respostas das amostras: `dado_real` | Gravado como "não", porque a pergunta não é feita nesses cartões | 020 |
| `avancar` também coleta as cópias do banco (fora da parte de `__main__.py` que o brief libera) | `avancar` chama `erros_plantados.coletar_banco`; o `erros` só grava pedidos e sorteia | 021 |
| Quantas vezes a vaga do Opus troca de tipo | Uma troca, com duas tentativas no tipo novo; depois a vaga fica perdida | 021 |
| "Troca muda mais de uma região" | Medido por linhas; a fração da região é a maior entre a parte tirada e a posta | 021 |
| Cópia com resposta fora do formato duas vezes | Descartada com motivo vazio (`programa` antes do Sonnet; `verificador` no Sonnet), fora da amostra | 021 |
| Item `estilo` na lista do Sonnet | Fica (o brief só tira `semelhanca` e `marca`) | 021 |
| O Opus recebe a ficha? | Não: recebe o tipo do erro, a descrição, se é sutil e a primeira versão da original | 021 |
| Marca do critério central inconclusivo e da faixa média do plano B | Ocorrência no registro (`criterio_central_inconclusivo`, `plano_b_faixa_media`) | 021 |
| Custo das descartadas à parte | Ocorrência `custo_copia_descartada` por descarte; as chamadas do banco têm `peca` `<cópia>_banco` | 021 |
| `avancar` também leva as peças do teste dos conferentes (fora da parte de `__main__.py` que o brief libera) | `avancar` chama `teste_conferentes.coletar` com a lista `ETAPAS`, em modo de teste | 022 |
| Nomes do banco fechado | `saida/erros/<rodada>_gabarito.json` e `<rodada>_descartadas.json` (ensaio e rodada fecham bancos diferentes) | 022 |
| Resultado do teste no ensaio | `saida/relatorios/teste_conferentes_ensaio_<rodada>.json`; na rodada, `teste_conferentes.json` | 022 |
| Modelos das listas do banco fechado | Em `teste_conferentes.py` (o brief só libera `ResultadoTeste` em `formatos.py`) | 022 |
| Amostra de cópias "rejeitada" | O erro não existe, ou existe mas não é o do gabarito | 022 |
| Original sem veredito no teste (formato) | As cópias dela ficam não pegas; ela conta como reprovada | 022 |
| Diagnóstico por conferente | "Não passa" do conferente num item pego, sobre todas as cópias do banco | 022 |
| Peça boa no relatório | Ficha e peça aprovadas pelo responsável no cartão de revisão | 023 |
| Limite das peças boas reprovadas na primeira versão | Proporção com arredondamento para baixo: 2 de 20 a 29 boas, 1 de 14 a 19 | 023 |
| "Sem conferente local estável" | Mais de 20% das peças de risco médio e alto com rascunho sem a resposta do modelo local | 023 |
| Custo marginal por peça aprovada | Chamadas da rodada fora do banco e do teste, sobre as peças aprovadas pela fábrica | 023 |
| Mudança pendente no código ao fechar o ensaio | Conta como mudança nos arquivos congelados: o ensaio não fecha | 023 |
| Pedido `_t2` no ensaio | Conta como resposta fora do formato: o ensaio não fecha | 023 |
| Fechar um ensaio já aprovado | Não regrava; diz que já está aprovado | 023 |

## Briefs que esperam o computador

| Ponto | Provisório em uso | Brief |
|---|---|---|
| Ensaio de três peças (gasta API e usa o modelo local) | Não executado | 024 |
| Rodada do MVP | Não executada | 025 |
