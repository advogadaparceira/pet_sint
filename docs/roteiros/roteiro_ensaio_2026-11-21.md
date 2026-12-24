# Roteiro do ensaio de três peças

- Para: Sidarta Borges, no MacBook Pro M5.
- Brief: 024 (ensaio de três peças). Escrito em 2026-11-23; o nome do arquivo segue o do brief, de 2026-11-21.
- Custo esperado: cerca de US$ 1 a 2 na API da Claude. Tempo: uma a duas horas, a maior parte esperando os comandos.

## Para que serve o ensaio

Uma peça de cada tipo (petição inicial, embargos de declaração e manifestação) percorre a fábrica inteira, da ficha ao pacote publicado. Sobre as três peças corre também o caminho dos erros plantados em miniatura: cópias com erro, a verificação, as amostras, o teste dos conferentes e o relatório.

**É o primeiro teste de integração de verdade.** Até aqui, cada parte foi testada sozinha, com respostas falsas. No ensaio, as partes rodam juntas pela primeira vez, e as instruções da pasta `instrucoes/` vão pela primeira vez a um modelo de verdade. Um defeito de instrução só aparece aqui, e é para isso que o ensaio existe.

O ensaio **não mede nada**. O que importa é que tudo chegue ao fim no formato certo. A qualidade das peças não conta.

Se o ensaio falhar, nada se perde: o defeito vira um brief de correção e depois se faz um ensaio novo (`e02`), aberto de propósito com `python -m fabrica ensaio --novo`.

---

## 1. Antes de começar

Confira cada item. Se algum faltar, não comece.

| Item | Como conferir | Situação em 2026-11-23 |
|---|---|---|
| Código integrado ao ramo principal | No GitHub, o pedido de integração #2 aparece como "Merged" | A fazer |
| Repositório atualizado no Mac, no ramo principal | Passo 1.1 abaixo | A fazer depois da integração |
| Python 3.12 e as bibliotecas | O ambiente `.venv` da pasta `~/github/pet_sint`. Para refazê-lo do zero, rode `uv sync` na pasta (brief 030) | Pronto |
| Bash 5 do Homebrew | `bash --version` mostra "5." | Pronto (5.3.20) |
| Verificação completa verde no Mac | `scripts/verificar.sh` termina com "1231 passed" | Pronto; rodar de novo depois do passo 1.1 |
| Chave da API | `echo ${ANTHROPIC_API_KEY:0:7}` mostra "sk-ant-" | A fazer |
| Identificação do modelo local e janela de 24 horas no `config.toml` | Já gravadas no repositório (brief 026) | Pronto |
| Textos de lei conferidos na fonte | Pendência do brief 014 | A fazer, antes do ensaio, porque mudar `dados/` depois dele obriga a um ensaio novo. O CEP e os feriados foram dispensados (2026-11-28) |

### 1.1 Atualizar o repositório

Abra o Terminal e rode, um de cada vez:

```
cd ~/github/pet_sint
source .venv/bin/activate
git checkout main
git pull
git status
```

O que cada um faz:
- `cd` entra na pasta do repositório.
- `source .venv/bin/activate` liga o Python 3.12 do projeto; o começo da linha passa a mostrar `(.venv)`.
- `git checkout main` passa para o ramo principal.
- `git pull` baixa o que estiver novo no GitHub.
- `git status` precisa dizer "nothing to commit, working tree clean". **Se mostrar qualquer arquivo alterado, pare:** a fábrica recusa rodar com mudança pendente no código. Os documentos do projeto guardados na mesma pasta (plano, arquitetura, lista de peças, `historico/` e `treinamento_llm_offline/`) ficam fora do git e não aparecem.

Depois rode a verificação completa:

```
scripts/verificar.sh
```

O resultado deve ser "1231 passed" ou mais, e nenhuma falha.

### 1.2 Conferir o modelo local, antes de qualquer comando que gaste

O `gemma4:26b-mlx` ocupa até 33 GiB de memória. Só cabe um modelo de linguagem por vez: com o `gemma4:12b-mlx` do trf6 na memória, o porteiro não dá a vez à fábrica. Por isso, a leitura contínua do trf6 fica pausada durante o ensaio e volta no fim.

**Antes do ensaio,** com o aplicativo Ollama (Ollama.app) aberto:

```
launchctl unload ~/Library/LaunchAgents/com.trf6.classificar_continuo.plist
ollama stop gemma4:12b-mlx
ollama list
porteiro fila
porteiro status
echo "[$ANTHROPIC_BASE_URL][$ANTHROPIC_CUSTOM_HEADERS]"
```

- A primeira linha pausa a leitura contínua do trf6. A segunda tira o modelo dele da memória; rode nesta ordem, porque a leitura carregaria o modelo de novo.
- `ollama list` precisa mostrar `gemma4:26b-mlx`.
- `porteiro fila` não pode mostrar ninguém com a vez nem esperando, e `porteiro status` não pode mostrar outro modelo de linguagem na memória.
- A última linha precisa mostrar só `[][]`. Se aparecer algo entre os colchetes, outra ferramenta deixou no Terminal um endereço ou cabeçalho que desviaria os pedidos da API: não comece e leve o caso para a conversa do projeto.

**No fim do ensaio,** ou se você desistir dele no meio, religue a leitura do trf6:

```
launchctl load ~/Library/LaunchAgents/com.trf6.classificar_continuo.plist
launchctl list | grep classificar_continuo
```

A segunda linha precisa mostrar o serviço.

**Durante todo o ensaio:**
- mantenha o Ollama.app aberto: a porta 11434, que a fábrica usa, só funciona com ele aberto;
- não atravesse a madrugada. O trf6 usa o Ollama às 3h nos dias úteis (`com.trf6.relatorio_preparo`) e às 4h todo dia (`com.trf6.janela_complexo`), e esta última religa a leitura contínua quando termina;
- se o Mac reiniciar, a leitura do trf6 volta sozinha: rode de novo as duas primeiras linhas;
- o vigia do trf6 (8h30, 12h, 18h e 23h30) vai avisar que a leitura está desligada. É esperado.

**Se houver alguém na fila ou outro modelo na memória:** `porteiro fila` e `porteiro status` dizem de quem é. Se for o `gemma4:12b-mlx`, repita as duas primeiras linhas. Se for outro, espere o projeto dele terminar ou leve o caso para a conversa do projeto.

**Durante o `avancar`,** a fábrica entra sozinha na fila e espera até 15 minutos. Se a vez não vier, aparece `SEM A VEZ DO MODELO LOCAL`, com quem está com ela, e as peças ficam em `esperando:`. Rode `python -m fabrica avancar` de novo mais tarde: elas continuam de onde pararam.

**Se o modelo não aparecer ou o porteiro não responder, não comece o ensaio.** Sem o modelo local, os embargos (a peça de risco alto) ficam esperando e o ensaio não fecha. Leve o caso para a conversa do projeto.

---

## 2. Os comandos, na ordem

Rode **um comando por vez, num Terminal só**. Se um segundo comando for disparado enquanto outro roda, a fábrica recusa com "outro comando da fábrica está rodando": espere o primeiro terminar. Se a mensagem for "a página de revisão está aberta", feche-a com Control+C na janela dela.

O `avancar` escreve uma linha `passo: <peça> — <etapa>` a cada passo, para se ver que ele está trabalhando. As conferências do modelo local são feitas juntas, depois que todas as peças chegam a elas; as linhas `modelo local:` mostram a vez pedida, concedida e devolvida. Um passo de redação ou de conferência local pode levar alguns minutos.

Todo comando pode ser interrompido com Control+C, e isso é seguro: o estado está todo nos arquivos, e o mesmo comando, rodado de novo, continua de onde parou.

| # | Comando | O que faz | O que esperar |
|---|---|---|---|
| 1 | `python -m fabrica preparar` | Confere todos os dados e monta a estrutura de cada tipo. Não gasta nada | Termina sem erro e grava `saida/preparacao/`. Pode ser rodado de novo, quantas vezes quiser |
| 2 | `python -m fabrica ensaio` | Abre o ensaio `e01` e grava a impressão digital do código e dos dados | Mostra a rodada `e01` aberta e os três pedidos de ficha. Rodado de novo por engano, recusa: o ensaio aberto não se duplica |
| 3 | `python -m fabrica avancar` | Leva cada peça ao próximo passo: ficha, redação, conferência e refação | Começa a gastar API. Termina com a linha `avancar: N passo(s).` **Repita até aparecer `avancar: 0 passo(s).`** |
| 4 | `python -m fabrica revisar --rodada e01` | Abre a página com as petições do ensaio | **Decida os trechos e os cartões até "a revisar" chegar a 0, clique em "Aplicar revisão" e feche com Control+C.** Veja a seção 3 abaixo |
| 5 | `python -m fabrica erros --rodada e01` | Cria as cópias com erro das três peças | Grava a cópia por programa e os pedidos das cópias do Opus |
| 6 | `python -m fabrica avancar`, e depois `python -m fabrica erros --rodada e01` de novo | Coleta as cópias e a verificação, e sorteia as amostras | Repita os dois, nessa ordem, até o `erros` mostrar a linha `erros: amostras sorteadas em ...` |
| 7 | `python -m fabrica revisar --rodada e01` | Abre a página com as amostras reduzidas de cópias | **O mesmo do passo 4: até "a revisar" chegar a 0, "Aplicar revisão" e Control+C.** Veja a seção 3 abaixo |
| 8 | `python -m fabrica testar --rodada e01` | Fecha o banco de cópias e registra o teste dos conferentes | Diz quantas conferências faltam |
| 9 | `python -m fabrica avancar` | Leva as cópias e as peças pela conferência, às cegas | Repita até aparecer `avancar: 0 passo(s).` |
| 10 | `python -m fabrica testar --rodada e01` | Calcula o resultado do teste | Mostra `testar: resultado em ...`. Se disser que faltam conferências, volte ao passo 9 |
| 11 | `python -m fabrica publicar --rodada e01` | Monta o pacote das três peças | Grava `.md`, `.json` e `.docx` em `saida/pacotes/ensaio_e01/` |
| 12 | `python -m fabrica relatorio --rodada e01` | Escreve o relatório do ensaio | Grava `saida/relatorios/relatorio_e01.md`, com o aviso "ensaio: sem valor de medida". Só depois do passo 10 mostrar o resultado: antes disso, o programa recusa |
| 13 | `python -m fabrica ensaio --fechar e01` | Aplica a regra de passa ou para | Diz "aprovado" ou lista cada motivo da reprovação |

Se o `avancar` mostrar uma linha `esperando: ...`, alguma peça espera uma resposta sua na página ou o modelo local: siga para o passo seguinte do roteiro.

Se um comando disser o que falta (por exemplo, `testar` antes das amostras respondidas), faça o que falta e rode o comando de novo.

## 3. A página de revisão (`revisar`)

Desde o brief 046, as respostas são dadas na página, a mesma das petições-modelo. O comando abre o navegador; para fechar, Control+C na janela do Terminal em que ele roda. **Enquanto a página está aberta, nenhum outro comando da fábrica roda**: feche-a antes do passo seguinte.

- **Petições do ensaio (passo 4).** À esquerda, uma por peça. No centro, um cartão por trecho e, no fim, dois cartões gerais:
  - **Formato da petição:** reprove se faltar um bloco, se um campo vier vazio ou trocado, se houver texto cortado ou estranho, e escreva o que saiu errado;
  - **Dado que pareça real:** aprove se não há nenhum; reprove se há, com o trecho no motivo.

  O trecho reprovado por conteúdo não reprova o formato: o motivo e a versão correta valem para as próximas petições, e o texto desta não muda.
- **Amostras reduzidas (passo 7).** Cada cópia é um item à esquerda. Aprovar é "sim", Reprovar é "não". Na cópia aceita: o erro existe? É o erro do gabarito? Na descartada, se houver: o erro pedido existe?
- **Aplicar revisão.** Mostra a estimativa de custo e pede confirmação. A petição que não tem mais nada a revisar é respondida nessa hora, e **a resposta não muda depois**. Até lá, qualquer decisão pode ser mudada.

As perguntas antigas, uma a uma no Terminal, continuam em `python -m fabrica revisar --terminal`.

## 4. O que nunca fazer durante o ensaio

- Editar qualquer arquivo da pasta `saida/`; abrir para ler pode.
- Mudar qualquer arquivo de `dados/`, `instrucoes/`, `config/` ou do código.
- Reenviar um pedido à mão.
- Iniciar, parar ou descarregar o Ollama ou um modelo dele.

Qualquer uma dessas coisas invalida o ensaio.

### 4.1 Se o modelo local cair no meio

1. Não mexa no Ollama com um comando da fábrica rodando.
2. Interrompa o comando com Control+C; isso é seguro. A peça fica em pausa registrada, o que não invalida o ensaio.
3. Reinicie o computador, que é operação normal.
4. Confira com `ollama list` que o modelo voltou.
5. Ative o ambiente de novo (`cd ~/github/pet_sint` e `source .venv/bin/activate`) e rode `python -m fabrica avancar`. A peça continua de onde parou.

O reinício não zera a contagem dos 7 dias de espera, que corre desde a primeira queda naquela peça. Se o modelo não voltar, pare e leve o caso para a conversa do projeto.

### 4.2 Se o modelo local responder errado duas vezes

Nada a fazer. A peça segue sem ele no mesmo `avancar`: nos embargos vale a resposta do Opus; na inicial, o Opus responde os itens do modelo local; na manifestação, fica a do Haiku. O fechamento do ensaio mostra o aviso "resposta do conferente local fora do formato", e isso, sozinho, não reprova o ensaio. O relatório registra a ocorrência com a causa `local_fora_do_formato`.

Se o `avancar` mostrar `esperando:` com a peça dos embargos, o caso é outro: o modelo local caiu ou a vez dele não veio (1.2 e 4.1).

## 5. Custo e limites

- **Esperado:** o ensaio mais menos de US$ 1 do caminho dos erros em miniatura, dentro de US$ 1 a 2.
- **Alerta em US$ 30:** só avisa.
- **Corte em US$ 100:** a fábrica não envia nenhum pedido que passe do corte; as peças param onde estão, sem perder nada. No ensaio, chegar perto disso indica defeito: pare e leve o caso para a conversa do projeto.

A conta conta só o que a fábrica gastou, registrado em `saida/registro/chamadas.jsonl`.

## 6. Ao terminar: o que enviar

Na pasta do repositório, rode:

```
zip -r ensaio_e01.zip saida/rodadas.json saida/registro saida/relatorios saida/cartoes
```

Esse comando junta num arquivo só, `ensaio_e01.zip`, o registro do ensaio, os relatórios e os cartões respondidos. O arquivo fica em `~/github/pet_sint`, a pasta do projeto, ligada à conversa; o git não o vê. Nada mais da pasta `saida/` é necessário.

Depois, avise na conversa do projeto. A leitura do resultado diz:
- se o ensaio passou;
- se todos os pedidos couberam na janela do modelo local, que é de 32.768 (não há valor a decidir);
- os tokens reais de cada tarefa;
- o custo;
- o que os cartões apontaram.

A janela do modelo local já é de 32.768 e não sobe: um pedido que não caiba segue a regra da ARQUITETURA 5.12.4 e não reprova o ensaio. **Se reprovar por defeito de código, instrução ou dado**, o conserto vira um brief novo, e depois vem o ensaio novo.
