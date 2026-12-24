# Relatório do brief 035 — Revisão por trechos e pasta de aprovação

- Data: 2026-12-02 (o brief é de 2026-12-03); ramo `base-032`, no Mac do responsável (`~/github/pet_sint`).
- O brief 034 não foi executado: o 035 o substitui. Os dois documentos estão na raiz do repositório e entraram no `.git/info/exclude`, como os outros documentos do Project.
- Nenhuma chamada à API nem ao modelo local: os testes usam o cliente falso. O único comando da fábrica rodado foi `revisao --preparar`, que não chama a API. Nenhum texto de petição foi editado à mão.

## O que foi feito

1. **Pasta de aprovação.** O comando `base` grava cada petição aprovada em `peticoes_para_aprovar/<rodada>/`: a versão limpa (`<id>_<tipo>_<matéria>.md`, igual a `saida/base/<rodada>/aprovadas/<id>.md`), o formulário `<id>_revisao.md` e o `LEIA-ME.md`, refeito a cada execução. `python -m fabrica revisao --preparar --rodada bNN` faz o mesmo para uma rodada já feita, sem API e sem sobrescrever formulário. A pasta está no `.gitignore`.
2. **Formulário.** Há um bloco por trecho marcado, na ordem da petição: `### Trecho n de N — <nome do elemento> (<código>)` e o comentário `<!-- trecho: <id do exemplo> -->`; depois vêm o texto, `Decisão:` e `Motivo:`. O trecho `sem_codigo` aparece como "Trecho sem elemento do catálogo". O exemplo do bloco é o criado pela parte ou, quando a parte usou um exemplo sem mudança, o próprio exemplo de base. Decisões aceitas:
   - aprovo, a, ok, sim;
   - reprovo, r, não, nao;
   - maiúsculas e minúsculas tanto faz;
   - linha vazia: trecho ainda não revisado.

   Se alguma decisão não for reconhecida, ou houver reprovo sem motivo, nada é aplicado, e a mensagem diz o trecho.
3. **Aplicar a revisão** (`revisao --aplicar --rodada bNN`). As aprovações são aplicadas antes das reprovações, para que o trecho aprovado na mesma revisão já proteja contra uma regra insegura.
   - **Trecho aprovado:** recebe o evento `aprovado_pelo_responsavel`. Na escolha dos exemplos, vem antes de todos os outros e não conta o limite de dois erros. No pedido de redação, aparece como "modelo aprovado pelo responsável", e a instrução de redação ganhou a regra 11 (texto exato do brief).
   - **Trecho reprovado:** a IA classifica a correção numa chamada (tarefa `classificar_correcao`). Depois, o trecho recebe `reprovado_pelo_responsavel`, com o id da correção, e sai do banco.
   - **Repetição:** decisão já aplicada não se aplica de novo.
   - **Resultado:** em `resultado_da_revisao.md`.
4. **Classificação da correção.**
   - **Tarefa:** `classificar_correcao` no `config.toml` (Opus, esforço `medium`, teto 8000) e instrução `instrucoes/classificar_correcao.md`, com o texto exato do brief.
   - **Contrato:** `CorrecaoClassificada`.
   - **Segurança da regra do programa:**
     - o padrão compila, acha o erro no trecho reprovado e não acha nada em trecho aprovado pelo responsável;
     - a fórmula falta no reprovado e está nos aprovados do mesmo elemento;
     - se falhar, a regra vira orientação ao redator, com o motivo.
   - **Recusa ou resposta fora do formato duas vezes:** vira orientação ao redator, com o motivo do responsável como texto.
5. **Onde as correções valem.**
   - **Arquivo:** `saida/correcoes/correcoes.jsonl`, só acrescentado, com ids K0001, K0002 e assim por diante.
   - **Regra do programa:** entra no passo do programa do `base` como divergência `correção <id>`, com o texto da correção no motivo da refação.
   - **Orientação ao redator:** vai na parte `estrutura` do pedido de redação, em `## Correções do revisor`.
   - **Pergunta ao conferente:** vira o item `correcao_<id>` da conferência. Quando o item recebe `nao_passa`, a petição é reprovada.
   - **Alcance:**
     - `elemento`: os tipos que têm o elemento nos blocos;
     - `tipo_de_peca`;
     - `todas`.
6. **Reconferência sem API**, logo depois de aplicar. As regras do programa rodam sobre todas as petições aprovadas, de todas as rodadas, e sobre os exemplos ainda oferecidos.
   - **Exemplo com o erro:** recebe `erro_apontado`, com o id da correção, e deixa de ser oferecido.
   - **Petição com o erro:** entra em `saida/correcoes/a_refazer.jsonl`, e o arquivo dela vai para `a_refazer/`.
7. **Refazer em lote** (`base --rodada bNN --refazer`, numa rodada nova).
   - Refaz as petições da lista pelo fluxo do `base`, com as correções violadas no `motivo` do primeiro pedido.
   - A aprovada volta à pasta de aprovação da rodada nova, com formulário novo, e baixa a lista (`saida/correcoes/refeitas.jsonl`).
   - Usar a rodada de origem é recusado.

## No Mac (seção 8 do brief)

```
$ uv run python -m fabrica revisao --preparar --rodada b01
revisao: 3 petição(ões) em /Users/sidarta48/github/pet_sint/peticoes_para_aprovar/b01; 3 formulário(s) novo(s).
saida=0
$ ls peticoes_para_aprovar/b01/
B01_peticao_inicial_jec_negativacao_indevida.md
B01_revisao.md
B03_peticao_inicial_jec_voo_atrasado_cancelado.md
B03_revisao.md
B11_embargos_declaracao_negativacao_indevida.md
B11_revisao.md
LEIA-ME.md
peticoes_para_aprovar/b01/B01_revisao.md: 23 trechos
peticoes_para_aprovar/b01/B03_revisao.md: 17 trechos
peticoes_para_aprovar/b01/B11_revisao.md: 16 trechos
$ cmp (cada petição limpa com saida/base/b01/aprovadas/<id>.md)
B01 igual
B03 igual
B11 igual
```

Os três pares de arquivos e o `LEIA-ME.md` estão lá. O número de trechos de cada formulário é o número de marcadores da petição: 23, 17 e 16. Depois disso, nenhum outro comando foi rodado.

## Como o responsável usa

1. Abra `~/github/pet_sint/peticoes_para_aprovar/b01/`. Leia a petição e, no arquivo `_revisao.md` dela, escreva `aprovo` ou `reprovo` em cada trecho; quando reprovar, escreva o motivo. Pode revisar só alguns trechos e continuar depois.
2. No Terminal: `uv run python -m fabrica revisao --aplicar --rodada b01`. Os trechos aprovados viram modelo; os reprovados viram correções para todas as petições. Custa centavos por trecho reprovado (a IA classifica a correção).
3. Leia `resultado_da_revisao.md`: mostra as correções criadas e as petições que precisam ser refeitas.
4. Para refazer essas petições: `uv run python -m fabrica base --rodada b02 --refazer`.

## RELATÓRIO FINAL
- Brief executado: 035 · Revisão por trechos e pasta de aprovação (o 034 não foi executado: foi substituído pelo 035).
- Arquivos criados:
  - `fabrica/revisao_trechos.py`
  - `instrucoes/classificar_correcao.md` (texto exato do brief)
  - `testes/test_revisao_trechos.py`
  - `docs/briefs/brief_035_revisao_por_trechos_e_pasta_de_aprovacao_2026-12-03.md`
  - `docs/docs/doc_035_revisao_por_trechos_e_pasta_de_aprovacao_2026-12-03.md`
- Arquivos alterados (com resumo da mudança em uma linha cada):
  - `fabrica/base.py`: correções lidas no contexto; regras do revisor no passo do programa; orientações na `estrutura` da redação; perguntas como itens da conferência; `refazer`; pasta de aprovação gravada ao fim do comando.
  - `fabrica/elementos.py`: histórico com `aprovado` e `violou_correcao`; aprovado primeiro na escolha e fora do limite de erros; marca "modelo aprovado pelo responsável" no pedido; `ficha_do_elemento`.
  - `fabrica/__main__.py`: comando `revisao` (`--preparar`, `--aplicar`) e `base --refazer`.
  - `fabrica/comum/formatos.py`: tarefa `classificar_correcao`; evento `aprovado_pelo_responsavel`; item `correcao_K<nnnn>` na conferência; `CorrecaoClassificada`, `Correcao`, `PeticaoARefazer` e `PeticaoRefeita`.
  - `config/config.toml`: `[tarefas.classificar_correcao]` (opus, medium, 8000).
  - `instrucoes/base_redacao.md`: regra 11, com o texto exato do brief (ver a pendência 1).
  - `testes/test_base.py`: o cliente falso responde também à classificação (`CLASSIFICACAO_PADRAO`).
  - `.gitignore`: linha `peticoes_para_aprovar/`.
  - `docs/ARQUITETURA.md`: versão 14; seção 7.7; escolha e eventos da 7.6; três comandos na seção 8; a exceção da 7.1 estendida a `revisao_trechos.py`.
  - `ESTADO_ATUAL_pet_sint.md`: versão 4; decisões 1 a 7 do 035; 034 escrito e não executado; gate 1350.
  - `CONTEXT_pet_sint.md`: linhas do 034 (não executado) e do 035.
  - `LEIA-ME.md`: os três comandos, uma linha cada.
- Arquivos preservados literalmente na área afetada:
  - `fabrica/revisao.py` (da esteira);
  - `instrucoes/base_conferencia.md`;
  - `testes/apoio_config.py`;
  - `testes/test_elementos.py`;
  - `fabrica/comum/api_claude.py`;
  - `fabrica/comum/arquivos.py`;
  - `dados/`;
  - `scripts/`, `.claude/`, `docs/PLANO.md` e `docs/adr/`.
- Testes rodados e resultado (com a saída colada):

  ```
  $ uv run pytest testes/test_revisao_trechos.py -q
  21 passed in 2.29s
  $ scripts/verificar.sh
  ...
  testes/test_revisao_trechos.py .....................                     [ 95%]
  testes/test_teste_conferentes.py ..........                              [ 96%]
  testes/test_travas.py .................................................. [ 99%]
  ....                                                                     [100%]
  ======================= 1350 passed in 152.12s (0:02:32) =======================
  ```

  Os 21 testes de `test_revisao_trechos.py` são os 16 do brief, com o 8 e o 16 em várias variações, mais `test_formulario_com_erro_nao_aplica_nada` e `test_refazer_reprovada_de_novo_continua_na_lista`. O gate também foi rodado numa cópia só com os arquivos do git, mais os arquivos novos; a saída está em "Comandos executados".
- Comandos executados:
  - `uv run ruff check fabrica`, `uv run ruff format fabrica testes`, `uv run mypy fabrica` (sem erros, 37 arquivos)
  - `uv run pytest testes -q` e `scripts/verificar.sh` (1350 passaram)
  - `uv run python -m fabrica revisao --preparar --rodada b01` (seção "No Mac")
  - cópia limpa: os arquivos do `git ls-files` mais os 5 novos ainda fora do git, numa pasta temporária, com o gate rodado nela pelo ambiente do projeto:

    ```
    $ uv run --project ~/github/pet_sint ruff check fabrica testes
    All checks passed!
    $ uv run --project ~/github/pet_sint ruff format --check fabrica testes
    74 files already formatted
    $ uv run --project ~/github/pet_sint mypy fabrica
    Success: no issues found in 37 source files
    $ uv run --project ~/github/pet_sint pytest testes -q
    1350 passed in 136.73s (0:02:16)
    ```
  - `scripts/entregar.sh 035`
- Lista de arquivos para `git add` e texto do commit:

  Primeira entrega: commits `5092c92` (código) e `a7ada0c` (documentos), com os 17 arquivos do brief. O manifesto abaixo é o da segunda entrega, com as decisões do responsável sobre as pendências 1 e 2 (2026-12-03).

```
instrucoes/classificar_correcao.md
docs/docs/doc_035_revisao_por_trechos_e_pasta_de_aprovacao_2026-12-03.md
ESTADO_ATUAL_pet_sint.md

Brief 035: decisões do responsável sobre o sentido da pergunta ao conferente e a regra 11 da redação
```

- Pendências e decisões que ficaram abertas:
  1. **[Decidida em 2026-12-03: aceita como está.]** **`instrucoes/base_redacao.md` fora da lista de arquivos que o brief deixa alterar.** A seção 3 manda a instrução de redação ganhar a regra "Use o modelo aprovado pelo responsável…", e texto enviado a modelo só fica em `instrucoes/` (AGENTS §4). A regra entrou como item 11, com o texto exato do brief. Se o responsável preferir outro lugar, basta um brief que a mova.
  2. **[Decidida em 2026-12-03: "sim" quer dizer que a petição está certa (passa), escrito em `instrucoes/classificar_correcao.md`.]** **Sentido da pergunta ao conferente.** A instrução de classificação pede "uma pergunta de sim ou não", mas não diz se "sim" é passa ou nao_passa. O item `correcao_<id>` vai na `estrutura` do pedido de conferência, sob "Perguntas do revisor (cada uma é um item)", e é respondido com passa ou nao_passa, como os demais. `instrucoes/base_conferencia.md` não foi alterado, porque não está na lista. Precisa de decisão: escrever na instrução da conferência ou na de classificação que a pergunta é feita de modo que "sim" quer dizer que a petição está certa.
  3. **O mesmo trecho em dois formulários.** Quando uma petição usou um exemplo sem mudança (por exemplo, `C01_b01_B01_1` em B01 e em B03), o mesmo trecho aparece nos dois formulários. Cada decisão é aplicada pelo formulário em que foi escrita. Se uma aprova e a outra reprova, valem as duas, e a reprovação tira o trecho do banco.
  4. **Fórmula obrigatória de alcance `tipo_de_peca` ou `todas`.** Ela é conferida na petição inteira, mas não nos exemplos do banco, porque um trecho isolado não tem a petição toda. Na segurança, a fórmula é comparada só com os trechos aprovados do mesmo elemento.
  5. **Classificação recusada ou fora do formato.** O brief não diz o alcance; a orientação foi gravada com alcance `elemento`, o mais estreito.
  6. **Decisão mudada depois de aplicada não vale.** O brief diz que decisão aplicada não se aplica de novo.
  7. **Arquivos e campos além dos nomeados no brief.** `saida/correcoes/a_refazer.jsonl` e `refeitas.jsonl` guardam a lista "a refazer" e a baixa dela. `Correcao` traz `caso`, `tipo_peca` e `codigo` do trecho de origem, e `rebaixada`, o motivo do rebaixamento.
  8. **Gravação fora de `saida/`.** `revisao_trechos.py` grava `peticoes_para_aprovar/` diretamente, num temporário e depois renomeado, como a importação do catálogo do 033. É uma exceção declarada na ARQUITETURA 7.7.
  9. **Retomada.** Um caso interrompido no meio do `base` antes de um `revisao --aplicar` retoma com os pedidos já gravados. Se o pedido de conferência gravado não tem uma pergunta criada depois, a resposta é tratada como fora do formato, e o caso pode ser descartado. O caso raro não foi tratado.
  10. **Os testes foram escritos depois do código**, e não antes, como pede o AGENTS §6.
- Resumo, Doing, Backlog e Done do `docs/PLAN.md` atualizados: não (desde o brief 030, o estado fica em `ESTADO_ATUAL_pet_sint.md` e `CONTEXT_pet_sint.md`, atualizados).

## Decisões do responsável sobre as pendências (2026-12-03)

1. Pendência 1: a regra 11 fica em `instrucoes/base_redacao.md`, como está. O desvio da lista de arquivos foi aceito.
2. Pendência 2: a pergunta ao conferente é feita de modo que "sim" quer dizer que a petição está certa (passa). A frase entrou em `instrucoes/classificar_correcao.md`, no tipo `pergunta_ao_conferente`; `instrucoes/base_conferencia.md` não mudou.
