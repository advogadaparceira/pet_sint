# Relatório do brief 047 — Proibição de norma inventada

Data: 2026-12-25. Ramo `correcoes-antes-do-ensaio`, em `~/github/pet_sint_043`, sobre `b18b551` (brief 053).

## 1. O que mudou

A fábrica agora só aceita norma que está na tabela conferida. O que o programa não confirma reprova; não vira mais só um aviso.

**O leitor de citações** passou a achar também norma citada sem artigo: lei, decreto, resolução, súmula, tema, enunciado, julgado e "jurisprudência pacífica". Confere ainda o inciso e a alínea no texto da lei que está na tabela. As 18 linhas da tabela do brief dão o resultado pedido.

| Porta | O que acontece agora |
|---|---|
| Petição nova, na base e no ensaio | Norma que não se confirma reprova, e a petição é refeita com o motivo |
| Correção sua na página, na base ou no ensaio | Com norma fora da lista, aquele trecho não é gravado, e o cartão mostra "Não gravei: a norma … não está na lista conferida." As outras decisões são gravadas |
| Correção escrita direto no formulário | O trecho é pulado na hora de aplicar, com o mesmo aviso; os outros são aplicados |
| Banco de exemplos | Exemplo com norma fora da lista não entra |
| Pedido à IA | Exemplo antigo com norma fora da lista não vai. A ficha do elemento vai sem a linha "Fundamento" e sem as frases com norma que não se confirma |
| Publicação | O texto final é lido de novo. A petição com problema não sai, e o comando diz qual é; as outras saem |
| Cópia com erro plantado | Continua só no teste dos conferentes. Testes provam que não chega ao banco nem à publicação |

Artigo sem o nome da lei reprova a petição nova e a publicação. Não impede você de aprovar nem de corrigir trecho na página.

A ficha I08 não trata mais a Súmula 212 do STJ como válida. As três instruções à IA e a pergunta da lista de conferência têm o texto do brief.

## 2. A leitura das 20 petições da base

Só leitura, em `~/github/pet_sint/saida/base/b01/aprovadas/`. **Zero norma fora da lista e zero inciso ausente**, como o brief esperava. Os artigos sem o nome da lei são 24, nas 9 petições que o brief lista (B01 a B07, B09 e B10).

Li também, com o mesmo resultado de zero: as 21 versões guardadas da base, os 12 rascunhos dos ensaios (7 artigos sem o nome da lei, em 3 deles) e os 214 exemplos do banco.

## 3. Os dois comandos para você rodar

O programa novo compara as normas com a página oficial da lei, sem IA. Não gasta API. Abra o Terminal e cole um bloco de cada vez.

A tabela da fábrica:

```
cd ~/github/pet_sint_043
uv run python scripts/conferir_normas.py --tabela
```

As petições dos lotes, com as súmulas e os temas do claw_precedentes:

```
cd ~/github/pet_sint_043
uv run python scripts/conferir_normas.py --lotes ~/github/pet_sint_lotes --precedentes "$(ls ~/github/claw_precedentes/dados/exportacoes/canonico_*.jsonl | tail -1)"
```

O segundo abre até 169 páginas, com 3 segundos entre elas. A última linha diz onde está o relatório.

**Este programa só foi testado com páginas falsas.** As páginas de verdade podem ter um formato que ele não lê bem. Por isso, antes de corrigir uma petição por causa da lista "não existe" ou "revogada", abra a página e confira.

Já dá para saber, sem internet, o que vai sair em "não provada" nos lotes: 543 artigos citados sem o nome da lei ou de lei fora da lista dos lotes, e 25 normas sem página nessa lista (a mais citada é a Lei 14.843/2024, em 11 petições). As súmulas e os temas, conferidos com a exportação de hoje: 187 confirmados, nenhum inexistente e nenhum cancelado; 17 não provados.

## 4. O que o brief não dizia e como ficou

1. **Ensaio.** A petição do ensaio com norma que não se confirma também fica fora do pacote. Sem o pacote das três, `ensaio --fechar` não passa.
2. **Trecho atualizado pela IA** (`atualizar_trecho`) segue a mesma regra da correção: com norma fora da lista, não é aplicado.
3. **Frases tiradas da ficha:** saem também as que têm artigo sem o nome da lei, porque a IA poderia copiá-las.
4. **Plural, feminino e "referido artigo"** contam como as formas do brief.
5. **Conferência dos lotes:** súmula ou tema com situação sem registro, "afetado", "suspenso" ou "revisado" sai como "não provada", porque o brief só aceita `vigente` e `alterado`; "cancelado" e "superado" saem como "revogada ou cancelada".
6. **Página em PDF** sai como "não provada".

## 5. Limites que ficam

- **Forma de citar que não está na lista não é achada:** lei por outro nome ("Lei do Superendividamento"), "Recurso Especial nº…" por extenso, súmula sem número. Para incluir, acrescenta-se em `dados/normas/formas_de_norma.json`.
- **Inciso ou parágrafo solto,** longe do artigo ("(inciso II)"), não é conferido.
- **"Subelementos"** da ficha (C04, C13, C14, C19, C25 e E01) e algumas descrições de variantes e da estrutura ainda citam artigo sem o nome da lei no pedido à IA. O brief só mandou filtrar "Consequência" e "Erros comuns".
- **O seu motivo e as regras tiradas das correções** não são filtrados: se você citar uma súmula no motivo, a IA a lê. A petição que a copiar reprova.
- **Aprovar** na página um trecho antigo com norma fora da lista não é barrado, só a correção. O trecho não vai a pedido nem à publicação.
- **Cartão de amostra** (brief 046): a cópia com erro aparece na página, identificada como amostra, porque é o teste dos conferentes. Nunca aparece como petição a aprovar.

## Para o Project acrescentar ao arquivo de divergências

- O plano v15 (5.2) manda a citação não resolvida ao conferente, como alerta. Desde o brief 047 ela reprova, por decisão do responsável em 25/12/2026.
- Catálogo v7, ficha I08: o documento de referência trata como válida a Súmula 212 do STJ, cancelada em 14/09/2022. Corrigido só em `dados/elementos/catalogo_v7.json` (`fundamento` e `erros_comuns`).

## RELATÓRIO FINAL

- Brief executado: 047, "Proibição de norma inventada".
- Arquivos criados:
  - `dados/normas/formas_de_norma.json`;
  - `scripts/conferir_normas.py`;
  - `testes/test_norma_inventada.py` e `testes/test_conferir_normas.py`;
  - este relatório.
- Arquivos alterados (com resumo da mudança em uma linha cada):
  - `fabrica/conferencia/citacoes.py`: o leitor, as regras novas e a classe `Normas`, usada pelas portas;
  - `fabrica/conferencia/regras.py`, `fabrica/base.py`, `fabrica/erros_plantados.py`: passam as formas de norma ao leitor; a base não oferece nem guarda exemplo com norma fora da lista;
  - `fabrica/elementos.py`: banco que recusa, escolha que filtra e ficha sem "Fundamento";
  - `fabrica/variantes.py`, `fabrica/atualizacao.py`, `fabrica/revisao_trechos.py`, `fabrica/revisao_fabrica.py`: a regra nas correções e nos pedidos;
  - `fabrica/publicacao.py` e `fabrica/__main__.py`: a releitura antes de publicar e o aviso;
  - `fabrica/comum/formatos.py` e `fabrica/estruturas.py`: o formato do arquivo novo e a conferência dele no `preparar`;
  - `dados/elementos/catalogo_v7.json`, `dados/conferencia/lista_conferencia.json`, `instrucoes/base_redacao.md`, `instrucoes/redacao.md`, `instrucoes/atualizar_trecho.md`: os textos do brief;
  - `testes/test_citacoes.py`, `test_conferencia_etapas.py`, `test_elementos.py`, `test_erros_programa.py`, `test_sugestao_elemento.py`, `test_travas.py`: a regra nova e, na I08, a única diferença aceita;
  - `docs/ARQUITETURA.md`, `docs/PLAN.md`, `docs/docs/pendencias_para_o_computador.md`, `ESTADO_ATUAL_pet_sint.md`, `CONTEXT_pet_sint.md`.
- Arquivos preservados literalmente na área afetada: `dados/normas/tabela_normas.json`, `docs/referencias/`, a página (`fabrica/interface/`), `saida/` e `peticoes_para_aprovar/`.
- Testes rodados e resultado (com a saída colada):

```
ruff check              All checks passed!
ruff format --check     232 files already formatted
mypy fabrica revisao_lotes   Success: no issues found in 54 source files
pytest testes, em 10 partes simultâneas: 2.006 passed (7 + 24 + 50 + 134 + 391 + 125 + 312 + 327 + 424 + 212)
```

  O `scripts/entregar.sh 047` roda o gate inteiro de novo antes dos commits.

  **Ordem dos testes:** os casos da tabela do brief foram escritos junto com o leitor, num arquivo de prova. Os testes das portas e os do `conferir_normas.py` foram escritos depois do código.

  **O que não foi testado:** `conferir_normas.py` com a internet.
- Comandos executados: as ferramentas do gate; a leitura das petições da seção 2; a leitura dos lotes sem internet, para a seção 3; `scripts/entregar.sh 047`. Nenhuma chamada à API nem ao modelo local.
- Lista de arquivos para `git add` e texto do commit:

```
CONTEXT_pet_sint.md
ESTADO_ATUAL_pet_sint.md
dados/conferencia/lista_conferencia.json
dados/elementos/catalogo_v7.json
dados/normas/formas_de_norma.json
docs/ARQUITETURA.md
docs/PLAN.md
docs/docs/doc_047_proibicao_de_norma_inventada_2026-12-25.md
docs/docs/pendencias_para_o_computador.md
fabrica/__main__.py
fabrica/atualizacao.py
fabrica/base.py
fabrica/comum/formatos.py
fabrica/conferencia/citacoes.py
fabrica/conferencia/regras.py
fabrica/elementos.py
fabrica/erros_plantados.py
fabrica/estruturas.py
fabrica/publicacao.py
fabrica/revisao_fabrica.py
fabrica/revisao_trechos.py
fabrica/variantes.py
instrucoes/atualizar_trecho.md
instrucoes/base_redacao.md
instrucoes/redacao.md
scripts/conferir_normas.py
testes/test_citacoes.py
testes/test_conferencia_etapas.py
testes/test_conferir_normas.py
testes/test_elementos.py
testes/test_erros_programa.py
testes/test_norma_inventada.py
testes/test_sugestao_elemento.py
testes/test_travas.py

Brief 047: proibição de norma inventada

Norma que não se confirma na tabela conferida reprova: menção a lei, súmula,
tema ou julgado fora da lista, inciso ausente e artigo sem o nome da lei.
Norma fora da lista não entra por correção, banco de exemplos, pedido à IA
nem publicação. Programa novo confere as normas na página oficial, sem IA.

Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>
```

- Pendências e decisões que ficaram abertas:
  1. **Do responsável:** rodar os dois comandos da seção 3.
  2. **Do Project:** acrescentar as duas linhas ao arquivo de divergências.
  3. Os limites da seção 5, se algum merecer brief.
- Resumo, Doing, Backlog e Done do `docs/PLAN.md` atualizados: sim, só o Done.
