# Brief 036 — Interface de revisão e correção em dois campos

- Fase: base de petições-modelo, depois do brief 035. Modelo de tela aprovado pelo responsável em 03/12/2026.
- Objetivo: uma página no navegador do Mac para o responsável revisar as petições por trechos, com a correção em dois campos (motivo do erro e versão correta). Cada correção é aplicada pelo agente a todas as petições parecidas, trecho a trecho, por raciocínio.
- Quem executa: o Claude Code, no ramo `base-032`, no Mac do responsável (`~/github/pet_sint`). Nenhuma chamada à API nem ao modelo local nos testes: cliente falso.
- Referência visual: `~/github/pet_sint/modelo_tela_revisao_aprovado_2026-12-03.dc.html` (o modelo aprovado, no formato do canvas de design). Reproduza layout, cores, textos e comportamento dele; o código de canvas dele não entra no repositório.
- Arquivos que pode criar: `fabrica/interface/__init__.py`, `fabrica/interface/servidor.py`, `fabrica/interface/revisao.html`, `fabrica/atualizacao.py`, `instrucoes/atualizar_trecho.md` (texto exato abaixo), `testes/test_interface.py`, `testes/test_atualizacao.py`, `docs/briefs/brief_036_interface_de_revisao_e_correcao_em_dois_campos_2026-12-03.md` (este brief), `docs/docs/doc_036_interface_de_revisao_e_correcao_em_dois_campos_2026-12-03.md` (o relatório).
- Arquivos que pode alterar, só no que este brief pede: `fabrica/revisao_trechos.py`, `fabrica/base.py`, `fabrica/elementos.py`, `fabrica/__main__.py`, `fabrica/comum/formatos.py`, `config/config.toml`, `testes/apoio_config.py`, os testes dos briefs 032, 033 e 035, `instrucoes/classificar_correcao.md`, `ESTADO_ATUAL_pet_sint.md`, `CONTEXT_pet_sint.md`, `LEIA-ME.md` e `docs/ARQUITETURA.md`.
- Arquivos que não pode tocar: os proibidos nos briefs 032, 033 e 035; qualquer outro repositório. **Nenhuma dependência nova**: o servidor usa só a biblioteca padrão do Python (`http.server`).
- Critério de conclusão: testes passando, gate verde (também numa cópia só com os arquivos do git), a página aberta no Mac com a rodada `b01` (seção "No Mac") e a entrega por `scripts/entregar.sh 036`, no ramo `base-032`. O pedido de integração #4 recebe os commits. Não integrar.
- Depende de: 035.

---

## Decisões do responsável (03/12/2026)

1. **Visual aprovado** (o modelo de referência): petições à esquerda, com o andamento; a petição aberta no centro, um cartão por trecho, com Aprovar e Reprovar; à direita, o mesmo trecho nas outras petições e as correções já criadas; embaixo, o resumo e o botão "Aplicar revisão".
2. **A correção tem dois campos**, ao reprovar: **1. Motivo do erro** e **2. Versão correta**. O responsável preenche um, outro ou os dois. Abaixo deles, a página mostra o que o agente vai fazer, conforme o que estiver preenchido (os textos do modelo de referência).
3. **Só o motivo:** o motivo entra nas regras fixas (guardrail), com a classificação do brief 035, e o agente revisa por raciocínio todas as petições parecidas, atualizando as que violam a regra nova.
4. **Só a versão correta:** a petição revisada recebe a versão correta **literalmente**. A versão vira exemplo (modelo aprovado pelo responsável). O agente confere por raciocínio se o exemplo serve a cada petição parecida e atualiza as que devem mudar.
5. **Os dois campos:** as duas ações.
6. **A atualização é por trecho**, não pela petição inteira. O refazer inteiro do brief 035 (`--refazer`) continua só para a petição que não se conserta por trecho.

---

## 1. A página

```
uv run python -m fabrica revisar --rodada b01
```

- Sobe um servidor só em `127.0.0.1`, numa porta livre a partir de 8765, e abre o navegador padrão do Mac na página. `Ctrl+C` no Terminal encerra.
- Sem `--rodada`, a página mostra todas as rodadas que têm pasta em `peticoes_para_aprovar/`.
- A página é um arquivo HTML com JavaScript simples (`fabrica/interface/revisao.html`), sem biblioteca externa e sem acesso à internet; fonte do sistema se a Inter não estiver instalada.
- A página tem, além do que o modelo mostra:
  - um filtro na lista de trechos: todos, a revisar, aprovados, reprovados, **atualizados pelo agente**;
  - no painel da direita, a opção "Ver por parte da petição": o mesmo elemento em todas as petições, com Aprovar e Reprovar em cada um;
  - em trecho atualizado pelo agente: o texto antigo e o novo, um sobre o outro, a justificativa do agente e a correção que causou a mudança.
- Toda decisão é salva na hora no formulário `_revisao.md` da petição (os mesmos arquivos do brief 035), para o caminho pelo Terminal continuar valendo. O formulário ganha a linha `Versão correta:` (várias linhas, até o próximo `###`), depois de `Motivo:`.
- Reprovar exige ao menos um dos dois campos; a página não deixa salvar sem eles.

**Rotas do servidor** (JSON, só para a página):
- `GET /api/rodadas`; `GET /api/peticoes?rodada=`; `GET /api/peticao?rodada=&id=` (trechos, decisões, atualizações);
- `GET /api/parecidos?trecho=` (o mesmo elemento nas outras petições);
- `POST /api/decisao` (`{rodada, id, trecho, decisao, motivo, versao}`);
- `POST /api/estimar` (seção 3) e `POST /api/aplicar`; `GET /api/andamento` (a página consulta a cada 2 segundos durante a aplicação).
- Qualquer escrita confere que o caminho está dentro de `peticoes_para_aprovar/` ou `saida/`; caminho fora disso é recusado.

## 2. Aplicar a revisão

O botão "Aplicar revisão" (ou `uv run python -m fabrica revisao --aplicar --rodada bNN`) faz, para cada decisão nova:

**Trecho aprovado:** como no brief 035.

**Trecho reprovado, com motivo:**
1. classificação da correção pela IA, como no brief 035 (regra do programa, orientação ao redator ou pergunta ao conferente; regra insegura vira orientação);
2. a correção entra em `saida/correcoes/correcoes.jsonl`;
3. o trecho reprovado sai do banco (evento `reprovado_pelo_responsavel`).

**Trecho reprovado, com versão correta:**
1. a versão substitui o trecho, **sem nenhuma mudança**, numa nova versão da petição (seção 4);
2. o programa roda sobre a petição nova as regras dele (campos padrão, citações, termos, regras fixas). O que ele achar **não impede** a troca, que é decisão do responsável; aparece como aviso no cartão e no resultado;
3. a versão vira exemplo do elemento, com `pai` = o trecho antigo e o evento `aprovado_pelo_responsavel`; o trecho antigo sai do banco.

**Depois de todas as decisões: atualização das petições parecidas** (seção 3).

## 3. Atualização das petições parecidas

**Quais trechos o agente olha:**
- **Correção pelo motivo:** com regra do programa, só os trechos em que o programa acha a violação (sem custo de IA para achar); com orientação ou pergunta, todos os trechos do mesmo elemento, dentro do alcance da correção (elemento, tipo de peça ou todas).
- **Correção pela versão correta:** todos os trechos do mesmo elemento, em todos os tipos de peça.
- Em todas as petições aprovadas pela conferência, de todas as rodadas, menos as reprovadas pelo responsável e a própria petição corrigida.

**Antes de gastar:** `POST /api/estimar` (e o Terminal, antes de seguir) mostra quantos trechos serão olhados e o custo estimado. A página pede confirmação. Se a estimativa passar de US$ 5,00, mostra o aviso em destaque.

**Para cada trecho:** uma chamada da tarefa nova `atualizar_trecho` (Opus, esforço `medium`, `teto_saida_tokens = 8000`). O pedido leva: `instrucoes` = `instrucoes/atualizar_trecho.md`; `estrutura` = a ficha do catálogo do elemento e as regras fixas em vigor; `ficha` = o caso da petição; `conteudo` = a correção (o motivo e a regra, e/ou a versão correta como exemplo, com a petição e o caso de onde veio), o trecho atual e a petição inteira, para contexto.

Resposta (`RespostaAtualizacao`): `decisao` (`mantem` ou `atualiza`), `trecho_novo` (vazio quando mantém), `justificativa`.

**Quando atualiza:**
1. nova versão da petição com o trecho trocado (seção 4);
2. regras do programa sobre a petição nova; divergência → um segundo pedido, com a divergência no motivo; falhou de novo → a petição não muda e fica "a revisar pelo responsável", com o motivo;
3. conferência completa da petição nova (tarefa `base_conferencia`); reprovada → a mudança é desfeita e a petição fica "a revisar pelo responsável", com os itens reprovados;
4. passou → o trecho novo entra no banco (exemplo com `pai` = o antigo, evento `atualizado_por_correcao` com o id da correção); o antigo sai; no formulário, o trecho volta a "a revisar", marcado "atualizado pelo agente".

**Quando mantém:** registra a decisão e a justificativa; nada muda.

O resultado vai em `resultado_da_revisao.md` e na página: correções criadas, trechos olhados, atualizados, mantidos e os que ficaram para o responsável, e o custo.

**`instrucoes/atualizar_trecho.md`** (texto exato):

```
# Atualização de trecho por correção do revisor

Um advogado revisor corrigiu um trecho de uma petição-modelo. Você recebe a correção e um trecho de outra petição, do mesmo elemento ou do mesmo alcance. Decida se este trecho precisa mudar por causa da correção.

- Se a correção traz um motivo, ele é regra: o trecho que a viola precisa mudar.
- Se traz uma versão correta, ela é exemplo: use-a só se servir a este caso. Adapte o que o caso exige (rito, juízo, partes, fatos, valores); copie literalmente o que não depende do caso.
- Mude só este trecho e só o necessário. Mantenha os campos padrão entre colchetes, os fatos de exemplo e as citações do trecho da tabela.
- Se o trecho já está certo, responda mantem.

Responda no formato pedido: decisao (mantem ou atualiza), trecho_novo (vazio se mantem) e justificativa (uma ou duas frases).
```

## 4. Versões da petição

- Nada é sobrescrito em `saida/`. Cada mudança grava `saida/base/<rodada>/versoes/<id>_r<n>.md` e `<id>_r<n>_marcada.md` (`r1` é a aprovada pela conferência; `r2` em diante, as revisões), mais `<id>_r<n>.json` com a origem (correção, versão correta do responsável, trecho, data).
- A pasta `peticoes_para_aprovar/` mostra sempre a versão mais nova (ela é só a vitrine) e o formulário se ajusta: trechos não alterados mantêm a decisão; trechos alterados voltam a "a revisar".

## 5. Classificação

Em `instrucoes/classificar_correcao.md`, acrescente ao fim: `Se o revisor também escreveu a versão correta, use-a para entender o motivo; ela será aplicada à parte.` O pedido de classificação leva a versão correta no `conteudo`, quando houver.

## 6. Testes

`testes/test_interface.py` (servidor em porta de teste, cliente falso da API):
1. `test_servidor_so_em_127_0_0_1`; 2. `test_rotas_leitura`; 3. `test_decisao_salva_no_formulario`, com as duas linhas; 4. `test_reprovar_exige_um_campo`; 5. `test_escrita_fora_das_pastas_recusada`; 6. `test_formulario_editado_no_terminal_aparece_na_pagina`; 7. `test_estimar_antes_de_aplicar`.

`testes/test_atualizacao.py`:
8. `test_so_motivo_cria_regra_e_atualiza_parecidos`; 9. `test_so_versao_troca_literal_e_vira_exemplo`; 10. `test_versao_com_aviso_do_programa_ainda_e_aplicada`; 11. `test_os_dois_campos_fazem_as_duas_acoes`; 12. `test_regra_do_programa_so_olha_trechos_violados`; 13. `test_mantem_nao_muda_nada`; 14. `test_atualizacao_reprovada_na_conferencia_e_desfeita`; 15. `test_versoes_nunca_sobrescrevem`; 16. `test_trecho_atualizado_volta_a_revisar`; 17. `test_peticao_reprovada_pelo_responsavel_fica_de_fora`.

## 7. No Mac, depois do gate verde

1. `uv run python -m fabrica revisar --rodada b01` e confira que a página abre com as três petições e os 56 trechos.
2. Encerre com `Ctrl+C`. Não aplique nenhuma revisão e não chame a API.

## 8. Documentos

- `docs/ARQUITETURA.md`, versão 15: "Versão 15 (2026-12-03, brief 036): interface de revisão local (`fabrica/interface/`), correção em dois campos e atualização das petições parecidas por trecho (`fabrica/atualizacao.py`)."
- `ESTADO_ATUAL_pet_sint.md`: decisões 1 a 6.
- `CONTEXT_pet_sint.md`: a linha do 036.
- `LEIA-ME.md`: o comando `revisar`, em uma linha.

## Como o responsável usa (vai no relatório, em linguagem simples)

1. No Terminal: `cd ~/github/pet_sint` e `uv run python -m fabrica revisar --rodada b01`. A página abre no navegador.
2. Aprove ou reprove cada trecho. Ao reprovar, preencha o motivo, a versão correta ou os dois.
3. Clique em "Aplicar revisão": a página mostra quantos trechos o agente vai olhar e o custo; confirme.
4. Ao terminar, os trechos que o agente mudou aparecem como "atualizados pelo agente", com o antes e o depois, para o senhor conferir.
5. Para fechar a página, volte ao Terminal e aperte `Ctrl` e `C` juntos.
