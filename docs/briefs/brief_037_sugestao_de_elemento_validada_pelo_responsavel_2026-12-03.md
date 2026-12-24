# Brief 037 — Trecho sem elemento: sugestão da IA, validada pelo responsável

- Fase: base de petições-modelo, depois do brief 036. Decisão do responsável de 03/12/2026.
- Objetivo: quando um trecho da petição não tem elemento do catálogo, a IA sugere o elemento. A sugestão pode ser liberar para o tipo de peça um elemento que já existe ou criar um elemento novo. A sugestão só vale depois que o responsável a valida na página de revisão.
- Quem executa: o Claude Code, no ramo `base-032`, no Mac do responsável. Nenhuma chamada à API nem ao modelo local nos testes: cliente falso.
- Arquivos que pode criar: `fabrica/sugestao_elemento.py`, `instrucoes/sugerir_elemento.md` (texto exato abaixo), `testes/test_sugestao_elemento.py`, este brief em `docs/briefs/` e o relatório `docs/docs/doc_037_sugestao_de_elemento_validada_pelo_responsavel_2026-12-03.md`.
- Arquivos que pode alterar, só no que este brief pede: `fabrica/elementos.py`, `fabrica/base.py`, `fabrica/revisao_trechos.py`, `fabrica/interface/servidor.py`, `fabrica/interface/revisao.html`, `fabrica/__main__.py`, `fabrica/comum/formatos.py`, `config/config.toml`, `testes/apoio_config.py`, os testes dos briefs 033, 035 e 036, `ESTADO_ATUAL_pet_sint.md`, `CONTEXT_pet_sint.md`, `LEIA-ME.md` e `docs/ARQUITETURA.md`.
- Arquivos que não pode tocar: os proibidos nos briefs anteriores; **`dados/elementos/catalogo_v7.json`, `dados/elementos/mapa_tipos.json` e a cópia do catálogo em `docs/referencias/` não mudam**; nenhum outro repositório.
- Critério de conclusão: testes passando, gate verde (também numa cópia só com os arquivos do git), o passo "No Mac" feito e a entrega por `scripts/entregar.sh 037`, no ramo `base-032`. Não integrar.
- Depende de: 036.

---

## Decisões do responsável (03/12/2026)

1. **Trecho sem elemento do catálogo gera uma sugestão da IA**, de um destes dois tipos:
   - **liberar elemento existente:** um elemento do catálogo já cumpre a função, mas não está liberado para aquele tipo de peça (caso da audiência de conciliação na inicial do juizado);
   - **criar elemento novo:** nenhum elemento cumpre a função; a IA escreve a ficha completa, com os dez campos do catálogo.
2. **Nada muda sem a validação do responsável.** Ele aprova ou recusa cada sugestão na página de revisão.
3. **O catálogo aprovado (versão 7) não é reescrito.** Liberações e elementos novos aprovados ficam num complemento à parte, com data e origem.
4. **Códigos congelados:** elemento novo recebe o próximo número livre da família (regra 7 do catálogo); nenhum código existente muda.
5. Enquanto a sugestão não é validada, o trecho continua "sem elemento" e pode ser revisado normalmente (aprovar ou reprovar o texto).

---

## 1. Quando a IA sugere

- **Na produção:** no comando `base`, depois de uma petição aprovada pela conferência, se ela tiver trechos `sem_codigo`, uma chamada da tarefa nova `sugerir_elemento` cobre todos os trechos sem elemento daquela petição.
- **Para rodadas já feitas:** `uv run python -m fabrica elementos --sugerir --rodada bNN` faz o mesmo para as petições aprovadas da rodada que ainda não têm sugestão.
- **Agrupamento:** trecho sem elemento que cumpre a mesma função de um trecho que já tem sugestão pendente ou aprovada entra nela. A IA recebe as sugestões existentes e responde `mesma_sugestao: <id>` quando for o caso. Assim, uma validação vale para todos os trechos iguais, de todas as petições.
- Tarefa `sugerir_elemento` no `config/config.toml`: modelo `opus`, esforço `medium`, `teto_saida_tokens = 8000`.
- O pedido leva: `instrucoes` = `instrucoes/sugerir_elemento.md`; `estrutura` = o índice do catálogo (código, nome, nível, presença, peso; seção 5 do catálogo), o mapa do tipo e as sugestões já existentes (pendentes e aprovadas) do mesmo tipo de peça; `ficha` = tipo, matéria, tese e rito da petição; `conteudo` = cada trecho sem elemento, com o título da seção onde está e os trechos vizinhos.

**Resposta (`RespostaSugestaoElemento`):** uma lista, um item por trecho, com:
- `trecho` (id);
- `acao`: `liberar_existente`, `criar_novo` ou `mesma_sugestao`;
- `codigo` (para `liberar_existente`) ou `sugestao` (id, para `mesma_sugestao`);
- `ficha` (para `criar_novo`): `nome`, `nivel`, `presenca`, `peso`, `funcao`, `onde_aparece`, `fundamento`, `subelementos`, `consequencia`, `erros_comuns`, `ordem_tipica`, nos critérios da seção 3 do catálogo (nível, presença e peso);
- `bloco`: o bloco da estrutura do tipo em que o elemento entra;
- `justificativa`: duas ou três frases.

O programa confere: código existente que não está no catálogo, ou com a marca `[conferir]`, é recusado e vira `criar_novo` com a justificativa da recusa. Resposta fora do formato: um pedido igual; falhou de novo, o trecho fica sem sugestão e isso aparece no relatório.

**`instrucoes/sugerir_elemento.md`** (texto exato):

```
# Sugestão de elemento para trecho sem elemento do catálogo

Você recebe trechos de uma petição-modelo que não foram ligados a nenhum elemento do catálogo, o índice do catálogo e as sugestões já feitas. Para cada trecho, diga que elemento ele é.

1. Se um elemento do catálogo cumpre a função do trecho, mas não está liberado para este tipo de peça, sugira liberar_existente, com o código. Verifique na ficha se o elemento cabe neste rito; se não couber, não o sugira.
2. Se uma sugestão já existente cobre a mesma função, responda mesma_sugestao, com o id dela.
3. Se nenhum elemento cumpre a função, sugira criar_novo, com a ficha completa, nos mesmos critérios do catálogo: elemento é uma parte da peça com uma só função processual; o nome descreve a função, não a peça; o peso vem da consequência da falta ou do erro.
4. Se o trecho for juridicamente inadequado para o tipo de peça, diga isso na justificativa. A validação é do revisor.

Não corrija o trecho. Escreva em português claro.
```

## 2. Onde as sugestões ficam

- `saida/elementos/sugestoes.jsonl`, só acrescentado: cada linha é um evento (`sugerida`, `trecho_agrupado`, `aprovada`, `recusada`), com id da sugestão (`S0001`…), data, rodada, petição, trecho, a sugestão e a observação do responsável.
- **Complemento do catálogo:** `saida/elementos/complemento.json`, refeito a partir do histórico de eventos a cada validação, com `liberacoes` (tipo, bloco, código) e `elementos_novos` (código, ficha completa, origem). Nunca é editado à mão.
- O programa usa **catálogo v7 + complemento aprovado** em tudo que hoje usa só o catálogo e o mapa: escolha de exemplos, fichas no pedido de redação e de conferência, marcadores permitidos e o formulário de revisão.

## 3. Validação na página

- Novo filtro na página: **"Sugestões de elemento"**, com o número de pendentes. A lista de petições mostra também quantas sugestões cada uma tem.
- Cada sugestão aparece num cartão:
  - os trechos que ela cobre (de todas as petições), com petição e tipo;
  - a ação sugerida, em linguagem simples: "Usar o elemento existente: <nome> (<código>)" ou "Criar elemento novo: <nome> (<código proposto>)", com a ficha completa visível no segundo caso;
  - a justificativa da IA;
  - botões **"Aprovar sugestão"** e **"Recusar sugestão"**, e um campo **"Observação"**, opcional;
  - os mesmos cuidados do brief 036: segundo clique não desfaz; desfazer só pelo botão próprio, com confirmação; cópia do arquivo antes de gravar.
- **Aprovar:** grava o evento, refaz o complemento e liga os trechos cobertos ao código: o exemplo do banco recebe o código (evento `elemento_atribuido`), o formulário de revisão passa a mostrar o nome do elemento, e a decisão de revisão do texto, se houver, continua.
- **Recusar:** grava o evento com a observação. Os trechos continuam sem elemento. Na próxima vez, a IA recebe a recusa e a observação e não repete a mesma sugestão.
- O código proposto para elemento novo é reservado na hora da sugestão (próximo livre da família, contando os pendentes) e fica vago se a sugestão for recusada.

## 4. Testes (`testes/test_sugestao_elemento.py`)

1. `test_sugestao_gerada_na_producao_so_com_trecho_sem_elemento`.
2. `test_sugerir_para_rodada_existente`.
3. `test_agrupamento_em_sugestao_existente`.
4. `test_codigo_inexistente_ou_conferir_vira_criar_novo`.
5. `test_codigo_novo_e_o_proximo_livre_da_familia`, contando os pendentes.
6. `test_nada_vale_antes_da_aprovacao`: marcador, escolha e fichas continuam sem o elemento.
7. `test_aprovar_liberacao_liga_trechos_e_libera_para_o_tipo`.
8. `test_aprovar_elemento_novo_entra_nas_fichas_e_no_banco`.
9. `test_recusar_mantem_sem_elemento_e_passa_observacao_a_ia`.
10. `test_catalogo_v7_e_mapa_nao_mudam`.
11. `test_pagina_mostra_e_valida_sugestoes`, com os cuidados do 036.

## 5. No Mac, depois do gate verde

1. Rode `uv run python -m fabrica elementos --sugerir --rodada b01`. **É a única chamada à API deste brief:** uma por petição com trecho sem elemento, de poucos centavos cada uma. Antes de chamar, o comando mostra quantas chamadas fará e o custo estimado, e pede confirmação no Terminal. **Quem confirma é o responsável:** o executor para aqui e diz a ele o comando.
2. Não valide nenhuma sugestão: é o responsável quem valida.

## 6. Documentos

- `docs/ARQUITETURA.md`, versão 16: "Versão 16 (2026-12-03, brief 037): sugestões de elemento para trecho sem elemento, validadas pelo responsável; complemento do catálogo em `saida/elementos/`."
- `ESTADO_ATUAL_pet_sint.md`: decisões 1 a 5.
- `CONTEXT_pet_sint.md`: a linha do 037.
- `LEIA-ME.md`: o comando `elementos --sugerir`, em uma linha.

## Como o responsável usa (vai no relatório, em linguagem simples)

1. Para as petições já feitas, rode uma vez: `uv run python -m fabrica elementos --sugerir --rodada b01`. Confira o custo mostrado e confirme.
2. Abra a página de revisão e clique em "Sugestões de elemento".
3. Aprove ou recuse cada sugestão. Ao recusar, escreva na observação o motivo, se quiser.
4. Nas próximas rodadas, as sugestões aparecem sozinhas na página.
