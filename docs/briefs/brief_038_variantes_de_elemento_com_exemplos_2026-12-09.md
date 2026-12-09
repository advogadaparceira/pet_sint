# Brief 038 — Variantes de elemento, com exemplos de cada uma na base

- Fase: base de petições-modelo, depois do brief 037. Decisões do responsável de 09/12/2026.
- Objetivo: um elemento do catálogo pode ter variantes (tipos diferentes da mesma parte da petição). Cada variante aprovada precisa ter exemplos nas petições sintéticas. A primeira é a representação processual (C04): só com os poderes gerais do foro, ou também com os poderes especiais.
- Quem executa: o Claude Code, no ramo `base-032`, no Mac do responsável. Nenhuma chamada à API nem ao modelo local nos testes: cliente falso.
- Arquivos que pode criar: `dados/elementos/variantes_aprovadas.json` (conteúdo exato abaixo); `fabrica/variantes.py`; `instrucoes/propor_variantes.md` e `instrucoes/classificar_variante.md` (textos exatos abaixo); `testes/test_variantes.py`; este brief em `docs/briefs/`; o relatório `docs/docs/doc_038_variantes_de_elemento_com_exemplos_2026-12-09.md`.
- Arquivos que pode alterar, só no que este brief pede: `fabrica/elementos.py`, `fabrica/base.py`, `fabrica/revisao_trechos.py`, `fabrica/atualizacao.py`, `fabrica/sugestao_elemento.py`, `fabrica/interface/servidor.py`, `fabrica/interface/revisao.html`, `fabrica/__main__.py`, `fabrica/comum/formatos.py`, `config/config.toml`, `testes/apoio_config.py`, `instrucoes/base_redacao.md`, `instrucoes/base_conferencia.md`, `instrucoes/atualizar_trecho.md`, os testes dos briefs 033 a 037, `ESTADO_ATUAL_pet_sint.md`, `CONTEXT_pet_sint.md`, `LEIA-ME.md` e `docs/ARQUITETURA.md`.
- Arquivos que não pode tocar: os proibidos nos briefs anteriores (o catálogo v7, o mapa de tipos e `dados/base/casos_base.json` não mudam); nenhum outro repositório.
- Critério de conclusão: testes passando, gate verde (também numa cópia só com os arquivos do git), o passo "No Mac" feito e a entrega por `scripts/entregar.sh 038`, no ramo `base-032`. Não integrar.
- Depende de: 037.

---

## Decisões do responsável (09/12/2026)

1. **Um elemento pode ter variantes.** A variante é uma marca dentro do elemento; o código do catálogo não muda.
2. **As petições sintéticas precisam ter exemplos de todas as variantes viáveis.** Para cada variante aprovada, a base tem de ter pelo menos uma petição aprovada com ela, em cada tipo de peça em que o elemento aparece.
3. **Representação processual (C04), variantes aprovadas pelo responsável:**
   - **poderes gerais do foro:** procuração só para conduzir o processo;
   - **poderes gerais e especiais:** procuração que acrescenta os poderes especiais do art. 105 do CPC, como transigir, desistir, renunciar, receber e dar quitação.
4. **Variantes novas:** o responsável indica na página que um elemento tem mais de um tipo; a IA propõe as variantes; o responsável valida, como nas sugestões de elemento (brief 037).
5. **Modelos e correções valem por variante:** um modelo serve só aos trechos da mesma variante, e uma correção numa variante só atualiza os trechos dessa variante, salvo quando a correção diz respeito ao elemento inteiro.

---

## 1. Variantes aprovadas

**`dados/elementos/variantes_aprovadas.json`** (conteúdo exato):

```json
{
  "versao": "2026-12-09",
  "variantes": [
    {
      "codigo": "C04",
      "id": "C04-gerais",
      "nome": "Poderes gerais do foro",
      "descricao": "Procuração só com os poderes gerais do foro, para conduzir o processo (CPC, art. 105, caput).",
      "quando_usar": "Quando a petição não pede nem prevê ato que exija poder especial."
    },
    {
      "codigo": "C04",
      "id": "C04-especiais",
      "nome": "Poderes gerais e especiais",
      "descricao": "Procuração com os poderes gerais do foro e os poderes especiais do art. 105 do CPC, como transigir, desistir, renunciar, receber e dar quitação.",
      "quando_usar": "Quando a petição pede ou prevê acordo, desistência, renúncia, levantamento de valores ou quitação, e sempre que se queira deixar esses poderes expressos."
    }
  ],
  "origem": "aprovadas pelo responsável em 09/12/2026"
}
```

- Variantes propostas pela IA e aprovadas na página ficam em `saida/elementos/variantes.jsonl` (só acrescentado, com eventos `proposta`, `aprovada` e `recusada`). O programa usa as do arquivo de dados mais as aprovadas na página.
- Um elemento com variantes tem sempre duas ou mais; toda parte marcada com ele tem exatamente uma variante.

## 2. Na produção (comando `base`)

- **Variante pedida pelo caso.** Para cada caso e cada elemento com variantes do tipo, o programa escolhe a variante, nesta ordem:
  1. a que ainda não tem nenhuma petição aprovada naquele tipo de peça (a primeira, pela ordem do arquivo);
  2. se todas já têm, a que tem menos petições aprovadas naquele tipo;
  3. em empate, a primeira pela ordem do arquivo.
- A escolha vai no pedido de redação, na `ficha`, como `variantes_pedidas: [{codigo, variante, nome, descricao}]`. As fichas do catálogo (parte `estrutura`) mostram, para cada elemento com variantes, as variantes com a descrição e o "quando usar".
- **Marcador:** a parte de um elemento com variantes leva a variante no marcador: `<!-- elemento: C04 | variante: C04-especiais -->` (com `| base: …` depois, quando houver).
- **Programa:** marcador de elemento com variantes sem variante, ou com variante que não existe, é divergência de marcação (como no brief 033). Variante diferente da pedida **não** é divergência: o redator pode trocar quando o caso exigir, e diz por quê no campo novo `trocas_de_variante: [{codigo, pedida, usada, motivo}]` da `RespostaBase`.
- **Conferência:** o item `elementos` passa a perguntar também se a variante usada combina com o caso e com os pedidos (por exemplo, pedido de levantamento de valores com procuração só de poderes gerais não passa).
- **Instrução de redação** (`instrucoes/base_redacao.md`), novo item depois do item 10: `Se o caso pedir uma variante de elemento, escreva a parte nessa variante e marque-a no marcador. Se o caso exigir outra variante, use a outra e explique em trocas_de_variante.`
- **Banco:** cada exemplo guarda a variante; a escolha de exemplos (brief 033) só oferece exemplos da mesma variante da parte pedida.

## 3. Cobertura das variantes

- O `relatorio.md` de cada rodada e a página de revisão mostram uma tabela: elemento, variante, tipo de peça e quantas petições aprovadas têm cada combinação. Combinação com zero fica destacada como "falta exemplo".
- O comando `uv run python -m fabrica base --rodada bNN --cobrir-variantes` monta, para cada combinação com zero, um caso: copia o caso aprovado do mesmo tipo de peça com menos petições, com `id` novo (`<id original>-<id da variante>`, por exemplo `B01-C04-gerais`) e a variante pedida, e roda o fluxo normal do comando `base`. Antes de chamar a API, mostra quantos casos vai rodar e o custo estimado, e pede confirmação.
- Os casos novos não entram em `dados/base/casos_base.json`: ficam em `saida/base/<rodada>/casos_cobertura.json`.

## 4. Petições já feitas

- `uv run python -m fabrica elementos --classificar-variantes --rodada bNN`: para cada parte de elemento com variantes que ainda não tem variante, uma chamada da tarefa nova `classificar_variante` decide qual é. Antes, mostra o custo e pede confirmação.
- Tarefa `classificar_variante` no `config/config.toml`: modelo `opus`, esforço `low`, `teto_saida_tokens = 2000`. Resposta: `{variante: <id>, justificativa}`. Variante que não existe: um pedido igual; falhou de novo, a parte fica "sem variante" e aparece na página para o responsável escolher.
- A classificação grava o evento `variante_atribuida` no exemplo do banco e o marcador nas versões novas; a petição gravada não é reescrita.

**`instrucoes/classificar_variante.md`** (texto exato):

```
# Classificação de variante de elemento

Você recebe uma parte de petição-modelo, o elemento do catálogo a que ela pertence e as variantes desse elemento, com descrição e quando usar. Diga a qual variante a parte pertence, pelo que o texto efetivamente diz, e não pelo que seria melhor. Responda com o id da variante e uma justificativa de uma frase.
```

## 5. Na página de revisão

- O cartão de uma parte de elemento com variantes mostra **"Variante: <nome>"** ao lado do nome do elemento e um botão **"Trocar variante"**, que abre a lista das variantes. Trocar grava o evento `variante_corrigida_pelo_responsavel` e vale como correção do banco (sem chamar a API).
- Todo cartão de parte com elemento tem o botão **"Este elemento tem tipos diferentes"**. Ao clicar, abre um campo opcional, "Quais tipos?", e o botão **"Pedir proposta de variantes"**. Isso grava o pedido; a proposta é feita pelo comando abaixo.
- `uv run python -m fabrica elementos --propor-variantes`: para cada pedido pendente, uma chamada da tarefa nova `propor_variantes` (modelo `opus`, esforço `medium`, `teto_saida_tokens = 6000`), com o custo mostrado e a confirmação antes. A proposta aparece na página, no filtro **"Variantes a validar"**, com os botões **"Aprovar variantes"** e **"Recusar"** e o campo "Observação", com os mesmos cuidados dos cartões do brief 037.
- Ao aprovar, as partes daquele elemento passam a ser classificadas (seção 4) na próxima execução de `--classificar-variantes`, e a cobertura (seção 3) passa a contar as variantes novas.
- O painel "Mesmo trecho nas outras petições" mostra a variante de cada trecho e permite filtrar por variante.

**`instrucoes/propor_variantes.md`** (texto exato):

```
# Proposta de variantes de elemento

Um revisor indicou que um elemento do catálogo tem tipos diferentes. Você recebe a ficha do elemento, os trechos dele já escritos e, se houver, a indicação do revisor sobre quais são os tipos.

Proponha de duas a quatro variantes. Cada variante tem: id (código do elemento, hífen e uma palavra), nome curto, descrição (o que a distingue, com o fundamento legal quando houver) e quando_usar (em que casos ela é a certa). As variantes não podem se sobrepor: toda parte do elemento deve caber em exatamente uma. Só proponha variante que seja viável em petição real.
```

## 6. Correções e atualizações (briefs 035 e 036)

- Na classificação da correção, o alcance ganha a opção `variante`, ao lado de `elemento`, `tipo_de_peca` e `todas`. A IA usa `variante` quando o motivo diz respeito só a uma variante.
- Versão correta de uma parte com variante vira modelo daquela variante. Na atualização das petições parecidas, o agente só olha trechos da mesma variante, salvo correção de alcance `elemento` ou mais amplo.
- `instrucoes/atualizar_trecho.md`, acrescente ao fim: `Se o trecho tem variante, mantenha a variante: a versão correta de uma variante não converte o trecho em outra.`

## 7. Testes (`testes/test_variantes.py`)

1. `test_variantes_aprovadas_validas`: o arquivo valida; as duas variantes da C04; ids únicos; o código existe no catálogo.
2. `test_escolha_cobre_variante_sem_exemplo_primeiro`.
3. `test_escolha_equilibra_quando_todas_tem_exemplo`.
4. `test_pedido_de_redacao_traz_variante_pedida_e_fichas_com_variantes`.
5. `test_marcador_sem_variante_ou_inexistente_e_divergencia`.
6. `test_troca_de_variante_com_motivo_nao_reprova`.
7. `test_banco_so_oferece_exemplos_da_mesma_variante`.
8. `test_tabela_de_cobertura_aponta_falta_de_exemplo`.
9. `test_cobrir_variantes_monta_casos_e_pede_confirmacao`.
10. `test_classificar_variantes_das_peticoes_feitas`.
11. `test_trocar_variante_na_pagina`.
12. `test_pedido_e_validacao_de_variantes_novas`.
13. `test_correcao_de_alcance_variante_so_atualiza_a_mesma_variante`.

## 8. No Mac, depois do gate verde

Não rode nenhum comando que chame a API. Diga ao responsável, nesta ordem, os comandos da seção "Como o responsável usa" e se precisa reiniciar a página.

## 9. Documentos

- `docs/ARQUITETURA.md`, versão 17: "Versão 17 (2026-12-09, brief 038): variantes de elemento (`dados/elementos/variantes_aprovadas.json` e `saida/elementos/variantes.jsonl`), cobertura de variantes na base e classificação das partes já escritas."
- `ESTADO_ATUAL_pet_sint.md`: decisões 1 a 5.
- `CONTEXT_pet_sint.md`: a linha do 038.
- `LEIA-ME.md`: os comandos `--classificar-variantes`, `--propor-variantes` e `--cobrir-variantes`, uma linha cada.

## Como o responsável usa (vai no relatório, em linguagem simples)

1. Classificar as representações das petições já feitas: `uv run python -m fabrica elementos --classificar-variantes --rodada b01`. Mostra o custo (centavos) e pede confirmação.
2. Ver na página de revisão a tabela de cobertura: ela mostra qual variante ainda não tem exemplo em cada tipo de peça.
3. Gerar as petições que faltam para cobrir as variantes: `uv run python -m fabrica base --rodada b01 --cobrir-variantes`. Mostra quantas petições e o custo, e pede confirmação.
4. Nas próximas rodadas, o aplicativo já distribui as variantes entre os casos.
5. Quando perceber outro elemento com tipos diferentes, clique em "Este elemento tem tipos diferentes" no cartão e, depois, rode `uv run python -m fabrica elementos --propor-variantes` para a IA propor as variantes; valide na página.
