# Brief 058: a API acha e confere, a LLM local escreve

**Tipo:** feat
**Trilha:** completa. Muda `fabrica/`, `instrucoes/` e `config/`, que são congelados. Entra antes do próximo ensaio.
**Depende de:** 057, entregue em `1c5f8b5`
**Ramo e pasta:** `correcoes-antes-do-ensaio`, em `~/github/pet_sint_043`
**Entrega:** `scripts/entregar.sh 058`

## Objetivo

A medição de 26/12/2026 (`saida/medicoes/2026-12-26_204605_triagem_local_K0001.md`) comparou a LLM local com a API nos mesmos 88 trechos:

| | API: tem o problema (29) | API: não tem (58) | API: precisa ver a petição (1) |
|---|---|---|---|
| **LLM local: muda** | 4 | 0 | 0 |
| **LLM local: mantém** | 25 | 58 | 1 |
| **LLM local: difícil** | 0 | 0 | 0 |

Ela achou 14% do que a API achou; o mínimo era 90%. As duas perguntas opostas não ajudaram: ela errou as duas do mesmo lado e não separou nenhum caso difícil. Disse, por exemplo, que um trecho sobre litispendência não tem tese jurídica.

**Conclusão:** a LLM local não serve para dizer **quais** trechos têm o problema. A medição não testou se ela escreve bem.

**O que custa caro.** Na mesma correção, a API gastou US$ 3,46. Ler os 88 trechos custou só US$ 0,31. O resto foi quase todo reescrever e conferir petição por petição.

## 1. Quem faz o quê

| Trabalho | Quem faz |
|---|---|
| Texto igual e troca de forma | programa, como hoje |
| Dizer quais trechos têm o problema | API, 20 trechos por pedido |
| Escrever o trecho corrigido | LLM local |
| Conferir o que ela escreveu | programa e, depois, API, 10 trocas por pedido |
| Correção que obriga a **escolher uma norma** | API, e só depois do clique do responsável |

- "Aplicar revisão" mostra o custo da leitura e da conferência antes de confirmar, como hoje.
- As duas perguntas à LLM local (`local_tem_o_problema`, `local_ja_atende`) e a confirmação dela (`local_confirmar`) saem do caminho. O código de `_PelaApi.triar` volta a ser o da leitura.
- Sem crédito ou sem a API: as camadas sem IA rodam, e o resto espera, com o aviso. A LLM local não assume a leitura.

## 2. A correção que obriga a escolher uma norma

Vale quando `falta_de_norma` é verdadeiro. Escolher a lei que sustenta uma frase é decisão jurídica, e não volume.

1. A API lê os candidatos, dentro de "Aplicar revisão".
2. Os que têm o problema vão para "Casos difíceis", com o número e o custo de resolvê-los.
3. Com o clique em "Mandar para a API", ela escreve e confere. Sem o clique, nada muda.

## 3. A conferência das trocas

Instrução nova, `instrucoes/conferir_trocas.md`, usada para a base, os lotes e as rodadas, tanto para o texto da LLM local quanto para o da API. Cada pedido leva a correção e até 10 trocas, com: tipo, área e rito; o texto antigo; o texto novo; a ficha; e as normas que a petição já cita, com o que cada uma diz.

Responde, por troca, `serve` ou `nao_serve`, com o porquê. Só estes defeitos contam:

- o texto novo não atende à correção;
- contradiz a ficha ou o texto antigo, ou perdeu algo que a correção não mandou tirar;
- a norma citada não sustenta a frase em que está.

**Não são defeito:** norma nova que está na correção, na lista recebida ou no resto da petição; norma que se repete em outra parte da petição, quando a correção pede fundamento; e problema antigo da petição fora do trecho.

- Substitui `confirmar_troca` e, na propagação, a conferência completa da petição-modelo (`base_conferencia`). Em 26/12, a B01 e a B09 foram barradas por um erro que estava em outro trecho.
- Problema antigo visto de passagem não barra: vai para uma lista à parte no resultado, "Vistos em outros trechos".
- `nao_serve`: a petição não muda, e o caso vai para "Casos difíceis" com a proposta.

## 4. A LLM local é medida enquanto trabalha

- O resultado de cada aplicação diz: "A LLM local escreveu N trechos. A API aceitou X e recusou Y."
- Com 10 ou mais trechos escritos e mais de 20% recusados (`fracao_maxima_recusada = 0.20`), a página avisa que a LLM local não está servindo para aquele tipo de correção e oferece mandar os recusados para a API.
- O aviso antigo, que vinha da medição da leitura, sai da página.

## 5. Os 21 casos da correção K0001

Em 20 deles, a recusa citou como defeito a norma não estar no trecho antigo nem na correção. A instrução estava errada: a correção pedia para acrescentar norma. As propostas da API estão guardadas em `saida/acervo/propagacao.jsonl`.

- Caso difícil que já tem proposta da API: "Mandar para a API" começa pela conferência nova **dessa proposta**. Só escreve de novo se ela não servir.
- B01, trecho 10, e B09, trecho 10, entram no mesmo caminho.
- Nada disso roda sozinho: depende do clique.

## 6. O subtítulo

A versão correta da B07, trecho 9, foi aplicada sem o "### Da cobrança por serviço não contratado".

- No cartão de um trecho já corrigido em que o subtítulo do texto antigo sumiu, aparece o botão **"Repor o subtítulo"**. Cria uma versão nova da mesma correção, sem classificar e sem propagar.
- Correção em que só mudam o subtítulo, os espaços ou as quebras de linha nunca propaga.

## 7. Arquivos

- Novos: `instrucoes/conferir_trocas.md`, `testes/test_api_le_e_confere.py`
- Alterados: `fabrica/propagacao.py`, `fabrica/atualizacao.py`, `fabrica/revisao_trechos.py`, `fabrica/comum/formatos.py`, `fabrica/interface/servidor.py`, `fabrica/interface/revisao.html`, `config/config.toml`, `instrucoes/local_reescrever.md` e os testes deles
- `scripts/comparar_triagem_local.py` e as instruções das duas perguntas ficam, só para medir de novo no futuro.
- Documentos: `docs/ARQUITETURA.md`, `docs/PLAN.md`, `docs/docs/pendencias_para_o_computador.md` e o relatório `docs/docs/doc_058_api_le_e_confere_llm_local_escreve_<data>.md`

## 8. Aceite

Testes escritos antes do código, com API e modelo falsos:

1. Correção comum: a API lê, a LLM local escreve só os que têm o problema, e a API confere em grupos de 10.
2. `falta_de_norma`: a LLM local não é chamada, e nada é escrito antes do clique.
3. Decisões da API já gravadas na K0001 não são pedidas nem pagas de novo.
4. `nao_serve` não muda a petição e vira caso difícil.
5. Caso difícil com proposta da API é conferido antes de ser reescrito.
6. Problema antigo em outro trecho não barra a troca e aparece à parte.
7. Resposta em grupo com número faltando ou repetido: um reenvio; depois, caso difícil.
8. LLM local ocupada: a leitura já paga fica guardada, e "Continuar" termina.
9. Sem crédito no meio: nada se perde, e nenhum trecho muda sem conferência.
10. O aviso dos 20%.
11. "Repor o subtítulo" não chama IA nenhuma e não propaga.
12. Norma inventada continua barrada em todas as portas.
13. Gate verde.

**Prova com os dados reais, em cópia, sem API nem modelo local:** com respostas falsas, dizer quantos pedidos à API e à LLM local faria: (a) "Mandar para a API" os 21 casos da K0001; (b) uma correção que atinja as 10 petições iniciais da base pela citação do art. 319, VII, do CPC no Juizado, e quantos trechos dos lotes ela alcançaria. Com o custo provável de cada uma, pelas médias do registro.

## 9. Limites

- A sessão de construção não chama a API nem o modelo local.
- Não escrever em `~/github/pet_sint/saida`, `peticoes_para_aprovar/` nem `~/github/pet_sint_lotes`.
- O que o brief não cobre vira pendência no relatório.

## Recomendação de execução

Claude Opus 5.6, esforço alto. O erro caro é um texto da LLM local entrar no banco sem a conferência da API.
