# Relatório do brief 062 — Conserto dos erros confirmados nos lotes

Data: 2026-12-31. Executor: Claude Opus 5.6.

## 1. O que mudou para o responsável

- **Há um comando novo,** `python -m conserto`, que conserta as petições dos lotes com erro confirmado. **Ele nunca rodou com a API:** a prova usou respostas falsas. A qualidade dos consertos só se conhece no `teste`, que não muda o banco.
- **Na página,** os consertos aparecem na aba "Banco inteiro", como "Erros confirmados na revisão dos lotes". Desfazer em um trecho desfaz a petição inteira, com a ficha.
- **As 25 citações que faltavam** entram no mesmo clique de "Levar ao banco o que já foi decidido", que ainda não foi dado.
- **A ordem importa:** primeiro o clique, depois o `teste`. Petição que muda depois do pedido é paga de novo.

## 2. Prova da parte A, com os dados reais, em cópia

| | Quantidade |
|---|---|
| Problemas, sem os alarmes falsos | 327, em 291 petições |
| Pedidos montados | 291, em 2 segundos |
| Trechos achados no texto de hoje | 281 dos 282 |
| Trechos achados na ficha | 45 dos 45 |
| Petições com todas as normas da correção na lista | 177 |
| Petições cuja correção não cita norma | 80 |
| Petições com alguma norma da correção fora da lista | 34 |

- **O trecho que falta** é o endereçamento da `L17_053`, que a K0001 já mudou.
- **As 34** citam, em boa parte, só o nome da lei ("CLT", "Lei 9.784/1999") ou uma expressão geral ("entendimento do Supremo Tribunal Federal"). Lei sem artigo não entra na lista.
- **Depois da `F0002`,** 184 dos 287 trechos do arquivo (com os alarmes falsos) continuam iguais, letra por letra; eram 286. Os outros ganharam o número da lei. A instrução já diz que o trecho é uma pista.

**As 10 do teste,** todas de tipos diferentes:

| Petição | Tipo | Por que entrou |
|---|---|---|
| L06_033_v2 | Reclamação Trabalhista em Rito Sumaríssimo | grave, de conta |
| L10_030 | Defesa em Processo de Responsabilização de Licitante ou Contratado | grave, de conta |
| L06_002 | Impugnação aos Cálculos de Liquidação Trabalhista | grave, de pedido |
| L07_024 | Embargos à Execução | grave, de pedido |
| L02_14 | Justificativa de Ausência à Audiência | grave |
| L04_12 | Pedido de Gratuidade da Justiça | grave |
| L06_054 | Requerimento de Cumprimento de Sentença de Alimentos | grave |
| L06_065 | Ação de Guarda | grave |
| L07_001 | Agravo de Instrumento | grave |
| L07_015 | Apelação | grave |

**Custo, com as petições como estão hoje:**

| Comando | Petições | Provável | Máximo | Conta do brief |
|---|---|---|---|---|
| `teste` | 10 | US$ 0,65 | US$ 6,12 | US$ 0,50 |
| `graves` | 80 | US$ 5,31 | US$ 49,21 | US$ 4 |
| `tudo` | 291 | **US$ 19,12** | US$ 178,46 | US$ 14 |

Cada linha inclui as anteriores. O máximo supõe toda petição voltando e toda resposta no teto; o limite de US$ 20 corta antes. **O provável de `tudo` fica a US$ 0,88 do limite:** ele pode parar com algumas petições por fazer. A conta supõe que 25% das petições voltam uma vez, e isso ninguém mediu ainda; o `teste` mede.

**Um conserto aplicado e desfeito,** a `L06_034` real, com resposta falsa: linha nova na tabela, total e valor da causa de R$ 3.150,00 para R$ 6.510,00, pedido c e ficha. O programa pôs o número da lei sozinho. "Desfazer nesta" devolveu o texto igual, letra por letra, e a ficha com o mesmo conteúdo.

**Todas de uma vez,** com respostas falsas que copiam a correção proposta como ela veio e uma conferência que aceita tudo:

- 145 petições mudaram. As outras 146 ficaram como estavam: a resposta falsa não tinha onde aplicar a correção, ou o programa a barrou.
- **O programa sozinho barrou** 131 recados, 39 campos fora do padrão, 24 citações sem prova, 17 normas fora da lista e 4 datas que pareciam reais.
- **Nenhuma leitura paga nova** apareceu para a `K0001` nem para a `K0002`.
- Desfeitas todas, **as 1.506 petições voltaram idênticas,** com a ficha.
- Nenhum arquivo dos lotes mudou.

## 3. Prova da parte B

- **As 14 linhas batem** com a lista de normas da ficha de cada petição, conferidas uma a uma (anexo A). Nenhuma ficou de fora.
- **"Código Tributário" sozinho** ganhou a lei em 11 petições (anexo B).
- **Aplicada na cópia,** a `F0002` mudou 1.278 petições. Só sobrou na lista a `L18_084`, do estatuto.

## 4. O que a prova corrigiu no caminho

1. **Recados que passavam.** A lista do brief deixava entrar "Ajustar também o pedido b", "Substituir o pedido "c" por:" e outros, em cerca de 30 petições. A lista do `config.toml` cresceu. Nenhuma expressão nova aparece hoje como texto normal nos lotes. Recado escrito de outro jeito ainda pode passar pelo programa; a outra IA tem ordem de procurá-lo.
2. **"Resolução CNJ 586/2024"** saía repetida quando a citação já estava completa em outra frase.

## 5. Decisões de construção

1. **Quantos pedidos por petição:** até três escritas (uma repetição pelo programa e uma volta da conferência) e até três conferências (uma repetição por formato).
2. **Quem confere não recebe a justificativa** de quem escreveu, mas vê a situação que ele deu a cada problema, porque a pergunta muda em "não procede".
3. **Conta ou data que já estava errada** e não está na lista de problemas também faz a conferência recusar. Pode deixar petição sem conserto; é o lado seguro.
4. **Norma acrescentada só no texto da ficha** não vai numerada à outra IA. O programa só a aceita se está na lista recebida.
5. **A petição não consertada** só volta à fila se mudarem a instrução, o modelo ou a lista de recados. A que o responsável desfez não volta.
6. **Quem escreve diz também que norma falta.** É o que permite tentar de novo só aquele problema quando ela entra em `normas_conferidas.csv`.
7. **Queda depois da última gravação:** o resultado é recuperado do disco, sem pagar.

## 6. Diferenças da lista de arquivos do brief

- `campos/mapa.py`: lia a ficha direto do lote; sem a mudança, o resumo para busca usaria a ficha antiga.
- `testes/test_adaptacao_aos_padroes.py`: confere a linha do mypy no gate, que ganhou `conserto`.
- `ESTADO_ATUAL_pet_sint.md` e `CONTEXT_pet_sint.md`: a linha do brief e o número de testes.

## 7. Testes

Os testes seguem os 14 itens do aceite, com API falsa. As correções da `L10_055`, da `L14_057` e da `L06_034` são as reais.

## RELATÓRIO FINAL

- Brief executado: 062, "Conserto dos erros confirmados nos lotes".
- Arquivos criados: `conserto/` (11 arquivos), `dados/acervo/citacoes_resolvidas.json`, os quatro `testes/test_conserto_*.py` e este relatório. Entra também o brief 062, que não estava no git.
- Arquivos alterados (com resumo da mudança em uma linha cada):
  - `fabrica/acervo.py`: a versão nova da ficha, e as versões gravadas juntas, que só valem completas;
  - `fabrica/propagacao.py`: a causa `P0001`, o desfazer da petição inteira, a leitura que não se repete e as citações resolvidas;
  - `fabrica/conferencia/citacao_completa.py`: as citações resolvidas, e "Código Tributário" sozinho;
  - `fabrica/comum/formatos.py`: os formatos novos;
  - `fabrica/interface/servidor.py` e `fabrica/interface/revisao.html`: a ficha no antes e depois, e o aviso de que o desfazer vale para a petição inteira;
  - `dados/normas/nomes_das_leis.json`: "Código Tributário";
  - `campos/mapa.py`: usa a ficha corrigida;
  - `scripts/verificar.sh`: o mypy passa por `conserto`;
  - `testes/test_adaptacao_aos_padroes.py` e `testes/test_citacao_completa.py`;
  - `docs/ARQUITETURA.md` (7.14, 7.13, 7.11 e as listas), `docs/PLAN.md`, `docs/docs/pendencias_para_o_computador.md`, `ESTADO_ATUAL_pet_sint.md` e `CONTEXT_pet_sint.md`.
- Arquivos preservados literalmente na área afetada: a tabela de normas, `campos/api.py`, `revisao_lotes/` e `fabrica/comum/porteiro_cliente.py`; `saida/`, `peticoes_para_aprovar/` e `~/github/pet_sint_lotes`, só lidos.
- Testes rodados e resultado (com a saída colada). O gate foi rodado com os testes em oito partes ao mesmo tempo:

```
ruff check: All checks passed!
ruff format --check: 303 files already formatted
mypy fabrica revisao_lotes campos conserto: Success: no issues found in 67 source files
pytest, parte 1: 400 passed in 8.70s
pytest, parte 2: 341 passed in 38.08s
pytest, parte 3: 340 passed in 104.31s
pytest, parte 4: 341 passed in 191.97s
pytest, parte 5: 341 passed in 142.96s
pytest, parte 6: 341 passed in 121.98s
pytest, parte 7: 340 passed in 152.68s
pytest, parte 8: 340 passed in 133.04s
```

  São 2.784 testes. O `scripts/entregar.sh 062` roda o gate inteiro de novo antes dos commits.
- Comandos executados: as ferramentas do gate, as medições só de leitura, a prova em cópias com API falsa e `scripts/entregar.sh 062`. Nenhuma chamada à API nem ao modelo local.
- Lista de arquivos para `git add` e texto do commit:

```
CONTEXT_pet_sint.md
ESTADO_ATUAL_pet_sint.md
campos/mapa.py
conserto/__init__.py
conserto/__main__.py
conserto/api.py
conserto/aplicar.py
conserto/conferir.py
conserto/config.toml
conserto/formatos.py
conserto/instrucoes/conferir_conserto.md
conserto/instrucoes/consertar.md
conserto/montar.py
conserto/relatorio.py
dados/acervo/citacoes_resolvidas.json
dados/normas/nomes_das_leis.json
docs/ARQUITETURA.md
docs/PLAN.md
docs/briefs/brief_062_conserto_dos_erros_confirmados_nos_lotes_2026-12-31.md
docs/docs/doc_062_conserto_dos_erros_confirmados_nos_lotes_2026-12-31.md
docs/docs/pendencias_para_o_computador.md
fabrica/acervo.py
fabrica/comum/formatos.py
fabrica/conferencia/citacao_completa.py
fabrica/interface/revisao.html
fabrica/interface/servidor.py
fabrica/propagacao.py
scripts/verificar.sh
testes/test_adaptacao_aos_padroes.py
testes/test_citacao_completa.py
testes/test_conserto_aplicar.py
testes/test_conserto_comandos.py
testes/test_conserto_conferir.py
testes/test_conserto_montar.py

Brief 062: conserto dos erros confirmados nos lotes, e as 25 citações que faltavam

Uma IA conserta a petição inteira, com a ficha; o programa confere, e
outra IA confere de novo, sem ver a justificativa. O que passa entra no
banco como P0001, com desfazer da petição inteira; o que não passa fica
como estava. O que depende de norma não conferida vai para uma lista.
O original dos lotes não muda. As 14 citações resolvidas pelo
responsável e "Código Tributário" entram pela F0002.

Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>
```

- Pendências e decisões que ficaram abertas:
  1. **Do responsável: clicar em "Levar ao banco o que já foi decidido",** antes do `teste`.
  2. **Do responsável: rodar `conserto teste`, ler o resultado** e decidir se roda `graves` e `tudo`. Os comandos estão em `docs/docs/pendencias_para_o_computador.md`.
  3. **Do responsável, só se o limite parar o `tudo`:** aumentar `limite_total_dolares`, em `conserto/config.toml`.
  4. **Os 79 problemas de `conferir_na_fonte.csv`** e a procura de norma nova ficaram fora, como o brief manda.
  5. **`AGENTS_pet_sint.md`** ainda cita uma só exceção para a API (§3) e o gate sem `campos` nem `conserto` (§6).
- Resumo, Doing, Backlog e Done do `docs/PLAN.md` atualizados: sim, só o Done.

## Anexo A. As 14 citações resolvidas

1. **L05_47_v2**, trecho 7 · art. 1º, parágrafo único, I e II, da Resolução → art. 1º, parágrafo único, I e II, da Resolução CNJ 586/2024. Frase: A quitação não alcança doença do trabalho ou sequela de acidente desconhecida ou não mencionada no acordo, nem fato que o trabalhador não pudesse conhecer hoje (art. 1º, parágrafo único, I e II, da Resolução CNJ 586/2024).
2. **L08_01_v2**, trecho 10 · art. 28-A do Decreto → art. 28-A do Decreto 2.181/1997. Frase: O que serviu para a pena-base não pode voltar como agravante (art. 28-A do Decreto 2.181/1997).
3. **L08_02_v2**, trecho 11 · art. 45 do Decreto → art. 45 do Decreto 2.181/1997. Frase: / Motivo para recusar prova (art. 45 do Decreto 2.181/1997) / silêncio sobre as testemunhas /
4. **L08_02_v2**, trecho 11 · art. 28 do Decreto → art. 28 do Decreto 2.181/1997. Frase: / Critérios da multa (art. 28 do Decreto 2.181/1997) / valor sem explicação /
5. **L08_10_v2**, trecho 12 · art. 40, § 2º, do Decreto → art. 40, § 2º, do Decreto 2.181/1997. Frase: b) se o auto for corrigido, novo prazo de 20 dias para a defesa (art. 40, § 2º, do Decreto 2.181/1997);
6. **L08_10_v2**, trecho 12 · arts. 25 e 28 do Decreto → arts. 25 e 28 do Decreto 2.181/1997. Frase: d) em último caso, multa no menor valor (arts. 25 e 28 do Decreto 2.181/1997).
7. **L08_21_v2**, trecho 12 · art. 144-A, §§ 1º e 2º → art. 144-A, §§ 1º e 2º, do Decreto 6.514/2008. Frase: b) a aprovação do projeto anexo ou, se faltar algo, prazo para ajustar (art. 144-A, §§ 1º e 2º, do Decreto 6.514/2008);
8. **L08_23_v2**, trecho 11 · art. 144-A, §§ 1º e 2º → art. 144-A, §§ 1º e 2º, do Decreto 6.514/2008. Frase: b) a aprovação do projeto anexo ou, se faltar algo, prazo para ajustar (art. 144-A, §§ 1º e 2º, do Decreto 6.514/2008);
9. **L08_25**, trecho 12 · art. 144-A, § 1º → art. 144-A, § 1º, do Decreto 6.514/2008. Frase: b) o prazo de 60 dias para juntar o projeto (art. 144-A, § 1º, do Decreto 6.514/2008);
10. **L08_31_v2**, trecho 12 · arts. 4º e 123 do Decreto → arts. 4º e 123 do Decreto 6.514/2008. Frase: c) em último caso, a redução da multa, pela boa-fé e pela falta de antecedentes (arts. 4º e 123 do Decreto 6.514/2008).
11. **L08_35_v2**, trecho 13 · art. 4º do Decreto → art. 4º do Decreto 6.514/2008. Frase: d) em último caso, multa no menor valor (art. 4º do Decreto 6.514/2008).
12. **L08_44**, trecho 10 · art. 36, § 6º, do Regimento Interno → art. 36, § 6º, do Regimento Interno do TSE. Frase: O relator decidiu sozinho, porque o acórdão regional estaria de acordo com a jurisprudência do tribunal (Súmula 30 do TSE e art. 36, § 6º, do Regimento Interno do TSE).
13. **L08_45_v2**, trecho 12 · art. 36, § 7º, do Regimento Interno → art. 36, § 7º, do Regimento Interno do TSE. Frase: Além disso, o relator só pode dar provimento sozinho quando o acórdão contraria claramente súmula ou jurisprudência dominante (art. 36, § 7º, do Regimento Interno do TSE).
14. **L10_014_v2**, trecho 10 · art. 8º da resolução → art. 8º da Resolução TCU 344/2022. Frase: E processo parado por mais de três anos também prescreve (art. 8º da Resolução TCU 344/2022).

## Anexo B. "Código Tributário" sozinho

1. **L11_037** · **O Código Tributário – Lei 5.172/66 diz o mesmo.
2. **L11_038** · O Código Tributário – Lei 5.172/66 também os trata assim (art. 188 do Código Tributário Nacional – Lei 5.172/66).
3. **L13_041** · **A decisão deve examinar todas as razões da defesa.** É regra do processo administrativo fiscal (art. 31 do Decreto 70.235/1972) e do Código Tributário – Lei 5.172/66, que exige motivos claros de fato e de direito (art. 208-F do Código Tributário Nacional – Lei 5.172/66).
4. **L13_043** · O Código Tributário – Lei 5.172/66 também prevê embargos para erro material (art. 208-C, § 1º, do Código Tributário Nacional – Lei 5.172/66).
5. **L13_044** · O Código Tributário – Lei 5.172/66 garante embargos de declaração no processo administrativo de todos os entes, para esclarecer obscuridade (art. 208-C, § 1º, do Código Tributário Nacional – Lei 5.172/66).
6. **L13_048** · A mesma regra está no Código Tributário – Lei 5.172/66 (art. 208-D, § 5º, do Código Tributário Nacional – Lei 5.172/66).
7. **L13_063** · O Código Tributário – Lei 5.172/66 diz o mesmo (art. 208-E, parágrafo único, do Código Tributário Nacional – Lei 5.172/66).
8. **L13_065** · ** Ela é de 50% do imposto, abaixo dos 75% que o Código Tributário – Lei 5.172/66 admite (art. 113-A, § 1º, I, do Código Tributário Nacional – Lei 5.172/66).
9. **L13_069** · O Código Tributário – Lei 5.172/66 garante recurso voluntário em 20 dias úteis da ciência (art. 208-D, II e § 3º, do Código Tributário Nacional – Lei 5.172/66).
10. **L13_084** · O Código Tributário – Lei 5.172/66 garante impugnação em 20 dias úteis da ciência do auto (art. 208-D, I e § 3º, do Código Tributário Nacional – Lei 5.172/66).
11. **L13_085** · O Código Tributário – Lei 5.172/66 garante prazo de 20 dias úteis (art. 208-D, I e § 3º, do Código Tributário Nacional – Lei 5.172/66).
