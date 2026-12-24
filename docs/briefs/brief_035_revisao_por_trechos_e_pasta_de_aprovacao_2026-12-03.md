# Brief 035 — Revisão por trechos e pasta de aprovação

- Fase: base de petições-modelo, depois dos briefs 032 e 033. Decisões do responsável de 02/12/2026.
- **O brief 034 não é executado.** Ele corrigia um erro só (o endereçamento). Este brief o substitui: o endereçamento passa a ser corrigido pelo próprio sistema de revisão, como qualquer outro erro. O número 034 fica usado.
- Objetivo: o responsável revisa cada petição por trechos. Trecho aprovado vira modelo para os trechos parecidos das outras petições. Trecho reprovado vira correção: a IA decide se ela é regra do programa, orientação ao redator ou pergunta ao conferente, e a correção passa a valer para todas as petições, as já feitas e as futuras. As petições à espera de revisão ficam numa pasta própria.
- Quem executa: o Claude Code, no ramo `base-032`, no Mac do responsável (`~/github/pet_sint`). Nenhuma chamada à API nem ao modelo local nos testes: cliente falso.
- Arquivos que pode criar: `fabrica/revisao_trechos.py`; `instrucoes/classificar_correcao.md` (texto exato abaixo); `testes/test_revisao_trechos.py`; `docs/briefs/brief_035_revisao_por_trechos_e_pasta_de_aprovacao_2026-12-03.md` (este brief); `docs/docs/doc_035_revisao_por_trechos_e_pasta_de_aprovacao_2026-12-03.md` (o relatório).
- Arquivos que pode alterar, só no que este brief pede: `fabrica/base.py`, `fabrica/elementos.py`, `fabrica/__main__.py`, `fabrica/comum/formatos.py`, `config/config.toml`, `testes/apoio_config.py`, `testes/test_base.py`, `testes/test_elementos.py`, `.gitignore`, `ESTADO_ATUAL_pet_sint.md`, `CONTEXT_pet_sint.md`, `LEIA-ME.md` e `docs/ARQUITETURA.md`.
- Arquivos que não pode tocar: os proibidos nos briefs 032 e 033 (inclusive `fabrica/revisao.py`, que é da esteira); qualquer outro repositório.
- Critério de conclusão: testes deste brief passando, gate verde (também numa cópia só com os arquivos do git), a preparação da rodada `b01` feita no Mac (seção "No Mac") e a entrega por `scripts/entregar.sh 035`, no ramo `base-032`. O pedido de integração #4 recebe os commits. Não integrar.
- Depende de: 033.

---

## Decisões do responsável (02/12/2026)

1. **Pasta de aprovação.** As petições aprovadas pela conferência automática ficam em `~/github/pet_sint/peticoes_para_aprovar/<rodada>/`, para o responsável revisar. Ele não precisa abrir as pastas internas do programa.
2. **A revisão é por trecho.** Trecho é cada parte da petição que o aplicativo já marca com o código do elemento do catálogo (brief 033).
3. **Trecho aprovado vira modelo** para os trechos parecidos das outras petições: mesmo elemento, mesmo tipo de peça, de preferência a mesma matéria.
4. **Trecho reprovado vira informação para as regras fixas (guardrails).** O responsável escreve o motivo em linguagem comum. **A IA classifica** a correção; o responsável não classifica nada.
5. **A correção vale para todas as petições, não só para a revisada.** As já feitas são conferidas de novo; as que tiverem o mesmo erro são refeitas pelo aplicativo; as futuras já nascem com a correção.
6. **Nenhuma sessão do Project nem do Claude Code corrige petição à mão.** Quem escreve e refaz é o aplicativo.
7. **A interface em HTML vem depois**, num brief próprio, depois de o responsável aprovar o modelo de tela. Até lá, a revisão é feita num arquivo de texto ao lado de cada petição, que a interface vai usar também.

---

## 1. Pasta de aprovação

Para cada petição aprovada pela conferência, o comando `base` grava, além do que os briefs 032 e 033 mandam:

- `peticoes_para_aprovar/<rodada>/<id>_<tipo>_<materia>.md`: a versão limpa (marca de documento sintético, linha em branco, petição sem marcadores);
- `peticoes_para_aprovar/<rodada>/<id>_revisao.md`: o formulário de revisão (seção 2);
- `peticoes_para_aprovar/<rodada>/LEIA-ME.md`, refeito a cada execução: uma linha por petição (arquivo, tipo, matéria, tese, quantos trechos já revisados) e, em linguagem simples, como revisar e qual comando rodar.

A pasta fica fora do git: linha `peticoes_para_aprovar/` no `.gitignore`. Nada nela é usado pelo programa, salvo os formulários de revisão.

O comando `python -m fabrica revisao --preparar --rodada bNN` grava a pasta para uma rodada já feita, a partir de `saida/base/<rodada>/aprovadas/`. Não chama a API e não sobrescreve formulário já preenchido.

## 2. Formulário de revisão (`<id>_revisao.md`)

Um bloco por trecho, na ordem da petição:

```
### Trecho 3 de 14 — Exposição dos fatos (C11)

<texto do trecho, sem marcador>

Decisão: 
Motivo: 
```

- O responsável escreve na linha `Decisão:` só `aprovo` ou `reprovo` (aceitar também `a`, `r`, `ok`, `sim` para aprovo e `não`, `nao` para reprovo, sem diferença entre maiúsculas e minúsculas). Linha vazia = trecho ainda não revisado.
- `Motivo:` é obrigatório só para `reprovo`. Pode ter várias linhas, até o próximo `###`.
- Cada bloco guarda, num comentário invisível na linha do título (`<!-- trecho: <id do exemplo no banco> -->`), o trecho a que se refere. O responsável não precisa mexer nisso.
- Trecho `sem_codigo` aparece como "Trecho sem elemento do catálogo".

## 3. Aplicar a revisão

```
python -m fabrica revisao --aplicar --rodada bNN
```

Lê todos os formulários da rodada e, para cada trecho com decisão nova (ainda não aplicada):

**Trecho aprovado:**
- grava o evento `aprovado_pelo_responsavel` no exemplo do banco;
- na escolha dos exemplos (brief 033), exemplo aprovado pelo responsável vem **antes** de todos os outros do mesmo elemento e tipo, e não é afetado pelo limite de erros apontados;
- no pedido de redação, o exemplo aprovado aparece marcado como "modelo aprovado pelo responsável", e a instrução de redação ganha a regra: "Use o modelo aprovado pelo responsável como base do trecho, adaptando só o que o caso exige; recuse-o só se ele não servir ao caso, com o motivo."

**Trecho reprovado:**
- grava o evento `reprovado_pelo_responsavel`, com o motivo (o exemplo sai do banco, como no brief 033);
- pede à IA a **classificação da correção** (seção 4), uma chamada por trecho reprovado;
- aplica a correção (seção 5).

No fim, grava `peticoes_para_aprovar/<rodada>/resultado_da_revisao.md`, em linguagem simples: trechos aprovados; trechos reprovados; cada correção criada, com o tipo escolhido pela IA e o texto dela; e as petições que passaram a ter o erro e precisam ser refeitas. Decisão já aplicada não é aplicada de novo.

## 4. Classificação da correção pela IA

- Tarefa nova `classificar_correcao` no `config/config.toml`: modelo `opus`, esforço `medium`, `teto_saida_tokens = 8000`.
- Pedido: `instrucoes` = `instrucoes/classificar_correcao.md`; `estrutura` = a ficha do catálogo do elemento do trecho; `ficha` = tipo, matéria e tese da petição; `conteudo` = o trecho reprovado, o motivo do responsável e até 5 trechos do mesmo elemento já aprovados pelo responsável.
- Contrato `CorrecaoClassificada`: `tipo` (`regra_do_programa`, `orientacao_ao_redator` ou `pergunta_ao_conferente`); `alcance` (`elemento` ou `tipo_de_peca` ou `todas`); `texto` (a orientação ou a pergunta, ou a explicação da regra); `padrao_proibido` (expressão regular ou vazio); `formula_obrigatoria` (texto exato ou vazio); `justificativa`.
- **Segurança da regra do programa**, conferida pelo programa antes de aceitá-la: o padrão compila; acha o erro no trecho reprovado; e **não** acha nada em nenhum trecho aprovado pelo responsável. Se falhar em qualquer ponto, a correção é rebaixada para `orientacao_ao_redator`, com o motivo registrado.
- Situação `recusa` ou `fora_do_formato` depois de um pedido igual: a correção é gravada como `orientacao_ao_redator` com o motivo do responsável como texto, e isso vai no resultado.

**`instrucoes/classificar_correcao.md`** (texto exato):

```
# Classificação de correção do revisor

Um advogado revisor reprovou um trecho de uma petição-modelo e escreveu o motivo. Transforme o motivo numa correção que valha para todas as petições, não só para este trecho.

Escolha um tipo:
- regra_do_programa: o erro pode ser achado com certeza por um padrão de texto (palavra, expressão ou fórmula proibida) ou evitado por uma fórmula obrigatória. Prefira este tipo sempre que der.
- orientacao_ao_redator: o erro é de conteúdo e se evita dizendo ao redator como escrever.
- pergunta_ao_conferente: o erro exige raciocínio jurídico para ser achado; escreva uma pergunta de sim ou não para o conferente.

Escolha o alcance: elemento (só este elemento do catálogo), tipo_de_peca (todo este tipo de peça) ou todas (todas as petições).

Para regra_do_programa, dê um padrao_proibido (expressão regular, sem diferença entre maiúsculas e minúsculas) ou uma formula_obrigatoria (texto exato), nunca os dois. O padrão não pode achar nada nos trechos aprovados pelo revisor que você recebeu.

Escreva o texto em português claro. Não corrija o trecho: o aplicativo refaz as petições.
```

## 5. Onde as correções ficam e como valem

- Arquivo `saida/correcoes/correcoes.jsonl`, só acrescentado: cada linha é a correção aceita, com id (`K0001`, `K0002`…), data, rodada, trecho de origem, motivo do responsável e a `CorrecaoClassificada`.
- **Regra do programa:** entra no passo do programa do comando `base` (sobre o texto sem marcadores). Padrão achado ou fórmula ausente é divergência, com o texto da correção no motivo da refação. A fórmula obrigatória de alcance `elemento` é conferida na primeira linha não vazia de cada trecho daquele elemento.
- **Orientação ao redator:** vai na parte `estrutura` do pedido de redação, num título `## Correções do revisor`, para os pedidos do alcance dela.
- **Pergunta ao conferente:** entra como item extra na conferência, com o nome `correcao_<id>`, para os pedidos do alcance dela. `nao_passa` reprova como qualquer item.
- **Reconferência:** logo depois de aplicar as correções, o programa confere de novo, só com as regras do programa (sem API), todas as petições aprovadas de todas as rodadas e todos os exemplos do banco ainda oferecidos:
  - exemplo do banco com o erro → evento `erro_apontado` com o id da correção; deixa de ser oferecido;
  - petição com o erro → entra na lista "a refazer" do resultado e do `LEIA-ME.md`, e o arquivo dela na pasta de aprovação passa para `a_refazer/`.
- Orientações e perguntas não são reconferidas sem API; elas valem para as próximas redações e para as refeitas.

## 6. Refazer em lote

```
python -m fabrica base --rodada bNN --refazer
```

Refaz, pelo aplicativo, todas as petições da lista "a refazer" de todas as rodadas, numa rodada nova `bNN` (o caso mantém o id; os arquivos ficam na rodada nova). Cada uma recebe no `motivo` as correções que ela violou. O fluxo é o do comando `base` (redação, programa, conferência, uma refação, gravação). Petições aprovadas voltam à pasta de aprovação da rodada nova, com formulário novo. A lista "a refazer" é baixada só quando a petição nova for aprovada.

## 7. Testes (`testes/test_revisao_trechos.py`)

1. `test_pasta_de_aprovacao_gravada`: versão limpa, formulário e `LEIA-ME.md`.
2. `test_preparar_rodada_existente_sem_sobrescrever_formulario`.
3. `test_formulario_tem_um_bloco_por_trecho`, inclusive `sem_codigo`.
4. `test_leitura_das_decisoes`: as formas aceitas de aprovo e reprovo; vazio não é decisão; reprovo sem motivo é erro, com o trecho indicado.
5. `test_aprovado_vem_primeiro_na_escolha`, mesmo com erros apontados.
6. `test_pedido_marca_modelo_aprovado`.
7. `test_reprovado_sai_do_banco_e_pede_classificacao`.
8. `test_regra_insegura_vira_orientacao`: padrão que não compila, que não acha o erro ou que acha trecho aprovado.
9. `test_regra_do_programa_reprova_nova_peticao`.
10. `test_formula_obrigatoria_por_elemento`.
11. `test_orientacao_vai_no_pedido_de_redacao`, só no alcance dela.
12. `test_pergunta_vira_item_da_conferencia`.
13. `test_reconferencia_marca_a_refazer_e_retira_exemplos`, sem chamar a API.
14. `test_refazer_em_lote_leva_as_correcoes_no_motivo`.
15. `test_decisao_aplicada_nao_repete`.
16. `test_recusa_na_classificacao_vira_orientacao`.

## 8. No Mac, depois do gate verde

1. `uv run python -m fabrica revisao --preparar --rodada b01`: grava a pasta de aprovação com as três petições já feitas (B01, B03 e B11) e os formulários. Sem API.
2. Confira que `peticoes_para_aprovar/b01/` tem os três pares de arquivos e o `LEIA-ME.md`.
3. Não rode mais nada.

## 9. Documentos

- `docs/ARQUITETURA.md`, versão 14: "Versão 14 (2026-12-03, brief 035): revisão por trechos, pasta `peticoes_para_aprovar/`, correções do revisor em `saida/correcoes/` (regra do programa, orientação ao redator e pergunta ao conferente), reconferência sem API e refazimento em lote. O brief 034 não foi executado." Uma seção curta com o fluxo das seções 1 a 6.
- `ESTADO_ATUAL_pet_sint.md`: as decisões 1 a 7; brief 034 "escrito e não executado, substituído pelo 035".
- `CONTEXT_pet_sint.md`: linhas do 034 (não executado) e do 035.
- `LEIA-ME.md`: os comandos `revisao --preparar`, `revisao --aplicar` e `base --refazer`, uma linha cada.

## Como o responsável usa (vai no relatório, em linguagem simples)

1. Abra `~/github/pet_sint/peticoes_para_aprovar/b01/`. Leia a petição e, no arquivo `_revisao.md` dela, escreva `aprovo` ou `reprovo` em cada trecho; quando reprovar, escreva o motivo. Pode revisar só alguns trechos e continuar depois.
2. No Terminal: `uv run python -m fabrica revisao --aplicar --rodada b01`. Os trechos aprovados viram modelo; os reprovados viram correções para todas as petições. Custa centavos por trecho reprovado (a IA classifica a correção).
3. Leia `resultado_da_revisao.md`: mostra as correções criadas e as petições que precisam ser refeitas.
4. Para refazer essas petições: `uv run python -m fabrica base --rodada b02 --refazer`.
