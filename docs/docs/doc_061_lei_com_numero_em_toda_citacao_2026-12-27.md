# Relatório do brief 061 — Lei com o número em toda citação, e todos os números

Data: 2026-12-27. Executor: Claude Opus 5.6.

## 1. O que mudou para o responsável

- **Banco:** a regra nova, `F0002`, entra pelo botão "Levar ao banco o que já foi decidido". Não gasta nada, não usa IA e pode ser desfeita. **Ela ainda não foi aplicada no banco de verdade:** espera o clique.
- **Petições novas:** saem com a lei e o número em toda citação. A que ficar com nome de lei sem número, ou artigo sem lei, é recusada, e o motivo diz qual.
- **Campos com nome (brief 060):** todos os números da petição passam a ir à IA, com unidade ou sem ela.

## 2. Prova da parte A, com os dados reais, em cópia

| | Quantidade |
|---|---|
| Nomes de lei completados | 7.274, em 1.218 petições |
| Artigos que receberam a lei | 521, em 300 petições |
| Petições mudadas | 1.274 das 1.506 |
| Trechos mudados | 4.665 dos 24.699 |
| Restam na lista | 26 citações, em 24 petições (anexo C) |
| Total a revisar (`b01`, `e01` e `e02`) | 47, 18 e 9, **antes e depois** |
| Trechos aprovados na `b01` | 67, antes e depois |

- **30 nomes e 30 artigos sorteados,** lidos um a um com a frase inteira (anexos A e B): **nenhuma lei errada.**
- **As 24 citações da base** receberam a lei que o brief 052, versão 3, dá como certa. São 23 completadas; a de B05 já dizia a lei.
- **O leitor de citações** acha as mesmas normas antes e depois no banco inteiro; só as dos artigos completados são novas.
- **Segunda aplicação:** nenhum texto e nenhum arquivo mudou.
- **Desfazer em todas:** os 24.699 trechos voltaram ao texto anterior, e a regra não volta sozinha.
- **Originais dos lotes iguais;** nenhum pedido a IA criado.
- **Tempo:** cerca de 15 segundos para a página mostrar o alcance e cerca de 45 para aplicar.

O brief estimava 858 artigos sem lei. São 521 artigos completados, porque os escritos juntos ("arts. 368 e 369") contam uma vez e a lei que já está escrita depois não conta.

Do que restou, 11 são "Código Tributário", sem "Nacional", que não está na tabela da seção 1 do brief. Os outros dizem "do Decreto", "da Resolução", "do estatuto" ou "Regimento Interno" sem dizer qual, ou citam o art. 144-A sem nenhuma pista da lei.

## 3. Prova da parte B, com os dados reais, em cópia, com API falsa

| | Base (20) | Lotes (1.486) |
|---|---|---|
| Números que vão à IA | 549 (eram 415) | 19.112 (eram 13.652) |
| Por petição, em média | 27,4 | 12,9 |
| Na maior | 69 | 48 |
| Petições sem nenhum | 0 | 3 |

- **5.594 números novos, em 1.251 petições;** 1.226 deles em tabela e 385 anos. Nenhum dos antigos se perdeu.
- **O que ainda fica de fora,** além das exclusões do brief 060: só ordinais ("13º", "2ª").
- **30 novos sorteados e lidos** (anexo D): nenhum é número de lei nem de item. Três não são dado do caso, e a IA deve responder que ficam: o "1" de "SDI-1", nome de órgão, e, duas vezes, o "3" de "2/3", fração da lei.
- **Volta dos exemplos, com as citações já completas:** as **1.506 petições voltaram idênticas**, letra por letra.

| Custo | Provável | Máximo |
|---|---|---|
| Amostra, Haiku | US$ 0,03 | US$ 0,20 |
| Amostra, Sonnet | US$ 0,68 | US$ 3,94 |
| Tudo, Haiku | US$ 0,81 | US$ 5,71 |
| Tudo, Sonnet | **US$ 16,12** | US$ 114,18, que o limite corta em US$ 10 |

## 4. O que a prova corrigiu no caminho

1. **Números de norma que escapavam da exclusão** foram tirados, com teste: a segunda súmula de uma lista ("Súmulas 43 e 54"), o item depois da alínea ("V, "c", 6"), o parágrafo sem artigo ("§§ 13 e 14") e o ano da lei ("a lei de 2026").
2. **"19 mil habitantes"** virava dois números; agora é um.
3. **Norma do responsável que não saía** da lista quando ele desfazia a decisão e a `F0002` já tinha passado pelo trecho: corrigido em `propagacao.py`. Um teste antigo mostrou.

## 5. Decisões de construção

1. **Artigo com inciso diferente:** se a petição cita o mesmo artigo com outro parágrafo, e uma única lei o tem na ficha, na petição e na tabela, o programa completa. Com inciso citado, não.
2. **"Constituição da República Federativa do Brasil"** entrou na tabela de nomes: sem ela, sobraria "Federativa do Brasil" depois do complemento.
3. **As triagens já pagas continuam valendo,** mesmo com o texto mudado pela regra, e os casos difíceis abertos continuam respondíveis.
4. **Cópia com erro plantado** não é reprovada por citação incompleta: ela mede só o erro que se plantou.
5. **Rodada nova** é a que grava a marca antes do primeiro pedido. A `b01`, a `e01` e a `e02` não têm a marca e seguem como eram.
6. **O resumo para busca** passa a recusar todo número por extenso de "dois" em diante, porque usa a mesma regra. A instrução já proibia.
7. **Hora com minutos** são dois números. **Algarismo grudado depois de letra** ("m2") é parte do nome e fica fora.
8. **Ano entra em conta** ("[ANO DA SAÍDA] − [ANO DA ENTRADA]").

## 6. Diferenças da lista de arquivos do brief

Entraram, por serem indispensáveis:

- `fabrica/conferencia/citacoes.py`: sem ele, o leitor contaria duas leis em "CDC – Lei 8.078/90";
- `fabrica/revisao_fabrica.py`: é onde a rodada guarda o que vale nela; sem a marca, a rodada aberta antes mudaria;
- `campos/__init__.py`, `campos/__main__.py` e `campos/api.py`: são eles que escolhem o mapa que serve, gravam o mapa e montam a fila;
- `testes/test_acervo.py`, `test_api_le_e_confere.py`, `test_guardrails.py`, `test_norma_do_responsavel.py`, `test_propagacao.py` e `test_so_esta_peticao.py`: esperavam uma regra de forma só, ou a citação sem o número;
- `ESTADO_ATUAL_pet_sint.md` e `CONTEXT_pet_sint.md`: a linha do brief e o número de testes;
- `docs/briefs/brief_052_exportacao_para_o_pandora_96_2026-12-27_v3.md`: **não foi executado.** Estava na pasta, fora do git, e o `entregar.sh` recusa arquivo fora da lista. O 061 o usa como fonte das 24 respostas.

`fabrica/acervo.py` e `fabrica/atualizacao.py` não precisaram mudar.

## 7. Testes

Os testes do aceite foram escritos antes do código. O aceite 4 usa o texto das 24 citações, e a conferência no texto real foi feita na cópia.

## RELATÓRIO FINAL

- Brief executado: 061, "Lei com o número em toda citação, e todos os números".
- Arquivos criados: `dados/normas/nomes_das_leis.json`, `fabrica/conferencia/citacao_completa.py`, `testes/test_citacao_completa.py` e este relatório. Entram também os briefs 061 e 052 (versão 3), que não estavam no git.
- Arquivos alterados (com resumo da mudança em uma linha cada):
  - `dados/acervo/regras_de_forma.json`: a regra `F0002`;
  - `fabrica/propagacao.py`: a regra no banco, o desfazer, a lista do que falta, e a citação completa na reescrita local, na da API e na versão correta;
  - `fabrica/base.py`, `fabrica/redacao.py`, `fabrica/conferencia/regras.py`, `fabrica/revisao_fabrica.py`: completar antes de conferir, recusar o que ficou incompleto, e a marca da rodada;
  - `fabrica/conferencia/citacoes.py`: nome e número da mesma lei são uma lei só;
  - `fabrica/comum/formatos.py`: os formatos novos;
  - `fabrica/interface/servidor.py` e `fabrica/interface/revisao.html`: quantas citações restam;
  - `instrucoes/base_redacao.md`, `redacao.md`, `atualizar_trecho.md`, `local_reescrever.md`, `classificar_correcao.md` e `conferir_trocas.md`: a citação completa;
  - `campos/candidatos.py`, `formatos.py`, `mapa.py`, `api.py`, `__init__.py`, `__main__.py`, `config.toml` e `instrucoes/mapear.md`: todos os números, a tabela e a versão da regra;
  - os testes da seção 6, e `testes/test_campos_candidatos.py`, `test_campos_mapa.py` e `test_campos_comandos.py`;
  - `docs/ARQUITETURA.md` (7.13, 7.12 e as listas), `docs/PLAN.md`, `docs/docs/pendencias_para_o_computador.md`, `ESTADO_ATUAL_pet_sint.md` e `CONTEXT_pet_sint.md`.
- Arquivos preservados literalmente na área afetada: a tabela de normas, os guardrails aprovados, `fabrica/acervo.py`, `fabrica/atualizacao.py` e `fabrica/comum/porteiro_cliente.py`; `saida/`, `peticoes_para_aprovar/` e `~/github/pet_sint_lotes`, só lidos.
- Testes rodados e resultado (com a saída colada). O gate foi rodado com os testes em quatro partes ao mesmo tempo:

```
ruff check: All checks passed!
ruff format --check: 287 files already formatted
mypy fabrica revisao_lotes campos: Success: no issues found in 67 source files
pytest, parte 1: 675 passed in 180.24s
pytest, parte 2: 670 passed in 62.31s
pytest, parte 3: 674 passed in 124.95s
pytest, parte 4: 673 passed in 123.05s
```

  São 2.692 testes. O `scripts/entregar.sh 061` roda o gate inteiro de novo antes dos commits.
- Comandos executados: as ferramentas do gate, as medições só de leitura, a prova em cópia com API falsa e `scripts/entregar.sh 061`. Nenhuma chamada à API nem ao modelo local.
- Lista de arquivos para `git add` e texto do commit:

```
CONTEXT_pet_sint.md
ESTADO_ATUAL_pet_sint.md
campos/__init__.py
campos/__main__.py
campos/api.py
campos/candidatos.py
campos/config.toml
campos/formatos.py
campos/instrucoes/mapear.md
campos/mapa.py
dados/acervo/regras_de_forma.json
dados/normas/nomes_das_leis.json
docs/ARQUITETURA.md
docs/PLAN.md
docs/briefs/brief_052_exportacao_para_o_pandora_96_2026-12-27_v3.md
docs/briefs/brief_061_lei_com_numero_em_toda_citacao_e_todos_os_numeros_2026-12-27.md
docs/docs/doc_061_lei_com_numero_em_toda_citacao_2026-12-27.md
docs/docs/pendencias_para_o_computador.md
fabrica/base.py
fabrica/comum/formatos.py
fabrica/conferencia/citacao_completa.py
fabrica/conferencia/citacoes.py
fabrica/conferencia/regras.py
fabrica/interface/revisao.html
fabrica/interface/servidor.py
fabrica/propagacao.py
fabrica/redacao.py
fabrica/revisao_fabrica.py
instrucoes/atualizar_trecho.md
instrucoes/base_redacao.md
instrucoes/classificar_correcao.md
instrucoes/conferir_trocas.md
instrucoes/local_reescrever.md
instrucoes/redacao.md
testes/test_acervo.py
testes/test_api_le_e_confere.py
testes/test_campos_candidatos.py
testes/test_campos_comandos.py
testes/test_campos_mapa.py
testes/test_citacao_completa.py
testes/test_guardrails.py
testes/test_norma_do_responsavel.py
testes/test_propagacao.py
testes/test_so_esta_peticao.py

Brief 061: lei com o número em toda citação, e todos os números na lista da IA

O programa, sem IA, põe a lei e o número dela em toda citação: no banco,
pela regra de forma F0002, e nas petições novas, antes da conferência,
que recusa a citação incompleta. Na dúvida, não completa, e a citação
vai para uma lista. Rodada aberta antes não muda. Nos campos com nome,
todo número da petição passa a ir à IA, com unidade ou sem ela, e o mapa
guarda a versão da regra.

Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>
```

- Pendências e decisões que ficaram abertas:
  1. **Do responsável: clicar em "Levar ao banco o que já foi decidido",** antes da amostra dos campos.
  2. **Do responsável, opcional: "Código Tributário" sem "Nacional".** Uma linha em `nomes_das_leis.json` completaria as 11 citações.
  3. **Do responsável, só se escolher o Sonnet em `tudo`:** o limite de US$ 10 para antes do fim.
  4. **A etiqueta "atualizado pelo agente"** some do trecho em que a `F0002` passa depois (1 trecho hoje, em `b01`). Ele continua em "a revisar". Já era assim com a `F0001`; corrigir pede mudança em `revisao_trechos.py`.
  5. **Correção desfeita por baixo da `F0002`:** depois disso, desfazer a `F0002` naquele trecho responde "outra correção mexeu depois".
  6. **`instrucoes/ficha.md`** ainda traz o exemplo "art. 292, VI, do CPC", sem o número. Não está na lista do brief.
  7. **`AGENTS_pet_sint.md`** ainda cita uma só exceção para a API (§3) e o gate sem `campos` (§6). Vem do brief 060.
- Resumo, Doing, Backlog e Done do `docs/PLAN.md` atualizados: sim, só o Done.

## Anexo A. 30 nomes de lei completados, sorteados

1. **L15_055** · Consolidação das Leis do Trabalho → Consolidação das Leis do Trabalho – Decreto-Lei 5.452/43. Frase: b) se a ordem não for cumprida, a anotação pela secretaria (art. 39, § 1º, da Consolidação das Leis do Trabalho – Decreto-Lei 5.452/43) e a expedição de alvarás para o FGTS e o seguro-desemprego;
2. **L06_070** · Código Civil → Código Civil – Lei 10.406/2002. Frase: d) a partilha do apartamento e do carro, R$ 275.000,00 para cada um, com a opção de a ré ficar com o apartamento, se ficar sem o carro e pagar R$ 205.000,00 ao autor (arts. 1.660, I, e 1.725 do Código Civil – Lei 10.406/2002).
3. **L16_039** · Código Penal → Código Penal – Decreto-Lei 2.848/40. Frase: ** A lei aceita quatro situações: o dano ressarcido, a absoluta impossibilidade de ressarcir, a renúncia da vítima e a novação da dívida (art. 94, III, do Código Penal – Decreto-Lei 2.848/40).
4. **L07_004** · CPC → CPC – Lei 13.105/2015. Frase: b) a intimação do agravado para responder em 15 dias (art. 1.019, II, do CPC – Lei 13.105/2015);
5. **L18_095** · Código Penal → Código Penal – Decreto-Lei 2.848/40. Frase: Nos crimes materiais, sem lançamento definitivo não há crime consumado, e a prescrição ainda não corre (art. 111, I, do Código Penal – Decreto-Lei 2.848/40).
6. **L07_108_v2** · Código de Defesa do Consumidor → Código de Defesa do Consumidor – Lei 8.078/90. Frase: Se falha, responde sem depender de culpa (arts. 6º, I, e 14 do Código de Defesa do Consumidor – Lei 8.078/90). Óleo no chão por 40 minutos, sem aviso, é falha evidente.
7. **L10_008** · Lei de Introdução às Normas do Direito Brasileiro → Lei de Introdução às Normas do Direito Brasileiro – Decreto-Lei 4.657/42. Frase: A decisão que anula contrato deve dizer as consequências e dar condições para corrigir sem prejuízo exagerado (arts. 20 e 21 da Lei de Introdução às Normas do Direito Brasileiro – Decreto-Lei 4.657/42).
8. **L07_108_v2** · Código Civil → Código Civil – Lei 10.406/2002. Frase: ** Quem fere outro paga o tratamento e o que a pessoa deixou de ganhar até a recuperação (art. 949 do Código Civil – Lei 10.406/2002).
9. **L18_090** · Código Penal → Código Penal – Decreto-Lei 2.848/40. Frase: Não há crime quando o fato ocorre em estado de necessidade (art. 23, I, do Código Penal – Decreto-Lei 2.848/40).
10. **L17_072** · Código de Processo Penal → Código de Processo Penal – Decreto-Lei 3.689/41. Frase: O prazo para denunciar é de 15 dias, com o investigado solto, e corre do recebimento do inquérito (art. 46, caput, do Código de Processo Penal – Decreto-Lei 3.689/41).
11. **b01_B15** · CPC → CPC – Lei 13.105/2015. Frase: Cabem embargos de declaração contra qualquer decisão judicial para corrigir erro material (art. 1.022, III, do CPC – Lei 13.105/2015).
12. **L15_045** · Consolidação das Leis do Trabalho → Consolidação das Leis do Trabalho – Decreto-Lei 5.452/43. Frase: As empresas requerem que o mestre de obras e o almoxarife sejam ouvidos por carta precatória no juízo da obra (art. 800, § 3º, da Consolidação das Leis do Trabalho – Decreto-Lei 5.452/43).
13. **L12_084** · Código Tributário Nacional → Código Tributário Nacional – Lei 5.172/66. Frase: ** Se o vendedor continua a explorar atividade, ou a retoma em seis meses, o comprador responde depois dele (art. 133, II, do Código Tributário Nacional – Lei 5.172/66).
14. **L12_089** · Código de Processo Civil → Código de Processo Civil – Lei 13.105/2015. Frase: por seu procurador, que atua por força do cargo (art. 75 do Código de Processo Civil – Lei 13.105/2015),
15. **L03_07** · CPC → CPC – Lei 13.105/2015. Frase: d) a nomeação de curador especial, se o executado não constituir advogado (art. 72, II, do CPC – Lei 13.105/2015;
16. **L14_034** · Consolidação das Leis do Trabalho → Consolidação das Leis do Trabalho – Decreto-Lei 5.452/43. Frase: A contagem é em dias úteis (art. 775 da Consolidação das Leis do Trabalho – Decreto-Lei 5.452/43).
17. **L15_011** · Código de Processo Civil → Código de Processo Civil – Lei 13.105/2015. Frase: A obrigação está satisfeita, e a execução deve ser extinta (art. 924, II, do Código de Processo Civil – Lei 13.105/2015).
18. **L09_14_v2** · Código de Processo Civil → Código de Processo Civil – Lei 13.105/2015. Frase: b) a nomeação de curador especial para quem for citado por edital e não responder (art. 72, II, do Código de Processo Civil – Lei 13.105/2015);
19. **L06_059** · Código Civil → Código Civil – Lei 10.406/2002. Frase: A proteção do filho permite decidir antes de ouvir o réu (art. 1.585 do Código Civil – Lei 10.406/2002).
20. **L10_093_v2** · Código Tributário Nacional → Código Tributário Nacional – Lei 5.172/66. Frase: Os tributos também foram pagos, como mostram as certidões anexas (art. 191 do Código Tributário Nacional – Lei 5.172/66).
21. **L17_012** · Código de Processo Penal → Código de Processo Penal – Decreto-Lei 3.689/41. Frase: Depois, o suspeito é colocado, se possível, ao lado de outros parecidos, e lavra-se auto (art. 226, I, II e IV, do Código de Processo Penal – Decreto-Lei 3.689/41).
22. **b01_B04** · CDC → CDC – Lei 8.078/90. Frase: O autor contratou o transporte como destinatário final e é consumidor (art. 2º do CDC – Lei 8.078/90); a ré presta serviço de transporte aéreo no mercado e é fornecedora (art. 3º do CDC – Lei 8.078/90).
23. **L15_065** · Constituição Federal → Constituição Federal de 1988. Frase: ** Os furtos são anteriores à lei de 2026, e a regra antiga, de 16%, é mais favorável (art. 112, I, da Lei de Execução Penal – Lei 7.210/84, na redação da Lei 13.964/2019, e art. 5º, XL, da Constituição Federal de 1988).
24. **L17_070** · Código de Processo Penal → Código de Processo Penal – Decreto-Lei 3.689/41. Frase: O relator pode suspendê-lo quando os motivos são relevantes (art. 427, § 2º, do Código de Processo Penal – Decreto-Lei 3.689/41).
25. **L04_35** · CPP → CPP – Decreto-Lei 3.689/41. Frase: A sentença que condena deve fixá-lo, considerando o prejuízo da vítima (art. 387, IV, do CPP – Decreto-Lei 3.689/41).
26. **L17_014** · Estatuto da Criança e do Adolescente → Estatuto da Criança e do Adolescente – Lei 8.069/90. Frase: Para saber qual regra se aplica, vale a idade na data do fato (art. 104, parágrafo único, do Estatuto da Criança e do Adolescente – Lei 8.069/90).
27. **L06_064** · Estatuto da Criança e do Adolescente → Estatuto da Criança e do Adolescente – Lei 8.069/90. Frase: a) a tutela de urgência, com a guarda provisória do neto (art. 300 do CPC – Lei 13.105/2015; art. 33, §§ 1º e 2º, do Estatuto da Criança e do Adolescente – Lei 8.069/90) ou, se ela não for dada a tempo, com a autorização judicial para a autora assinar os papéis da cirurgia;
28. **L11_010** · Código Civil → Código Civil – Lei 10.406/2002. Frase: Se praticar ato de gestão, fica sujeita às responsabilidades de sócio comanditado (art. 1.047 do Código Civil – Lei 10.406/2002).
29. **b01_B14** · CPC → CPC – Lei 13.105/2015. Frase: O dispositivo é o elemento da sentença em que o juiz resolve as questões principais que as partes lhe submetem (art. 489, III, do CPC – Lei 13.105/2015).
30. **L14_069** · Consolidação das Leis do Trabalho → Consolidação das Leis do Trabalho – Decreto-Lei 5.452/43. Frase: Cabe agravo de petição da sentença que julga embargos de terceiro na execução (art. 897, "a", da Consolidação das Leis do Trabalho – Decreto-Lei 5.452/43).

## Anexo B. 30 artigos que receberam a lei, sorteados

1. **L04_34** · art. 5º, XXXVIII, "c" → da Constituição Federal de 1988. Frase: A Constituição Federal de 1988 garante a soberania dos veredictos (art. 5º, XXXVIII, "c", da Constituição Federal de 1988).
2. **L04_14** · art. 98, § 5º → do CPC – Lei 13.105/2015. Frase: Se o juízo entender que a autora pode pagar uma parte, a lei permite reduzir o percentual das despesas (art. 98, § 5º, do CPC – Lei 13.105/2015) ou parcelar o que deve ser adiantado (art. 98, § 6º, do CPC – Lei 13.105/2015).
3. **L07_093_v2** · art. 52, II e V → do CDC – Lei 8.078/90. Frase: No crédito, o fornecedor deve informar a taxa anual de juros e a soma a pagar (art. 52, II e V, do CDC – Lei 8.078/90).
4. **L07_049** · art. 311, parágrafo único → do CPC – Lei 13.105/2015. Frase: O pedido é feito agora porque a lei exige que o réu seja ouvido antes, e ele já contestou (art. 311, parágrafo único, do CPC – Lei 13.105/2015).
5. **L07_045** · art. 453, § 1º → do CPC – Lei 13.105/2015. Frase: Uma mora em outra comarca e pode ser ouvida por vídeo (art. 453, § 1º, do CPC – Lei 13.105/2015).
6. **L05_47_v2** · art. 1º, I a IV → da Resolução CNJ 586/2024. Frase: A Resolução 586/2024 do Conselho Nacional de Justiça reconhece esse efeito quando o acordo cumpre quatro condições (art. 1º, I a IV, da Resolução CNJ 586/2024):
7. **L09_14_v2** · art. 34, parágrafo único → do Decreto-Lei 3.365/1941. Frase: O dinheiro fica depositado até que se saiba de quem é (art. 34, parágrafo único, do Decreto-Lei 3.365/1941).
8. **L07_078** · art. 46, § 1º → da Lei 8.245/1991. Frase: Se o locatário fica por mais de 30 dias sem oposição, a locação continua sem prazo certo (art. 46, § 1º, da Lei 8.245/1991).
9. **L10_063** · art. 56, § 1º → da Lei 9.784/1999. Frase: Se a decisão não for revista em cinco dias, deve ir à autoridade superior (art. 56, § 1º, da Lei 9.784/1999).
10. **L05_13** · art. 117, I → do Código Penal – Decreto-Lei 2.848/40. Frase: A contagem começou no dia do fato (art. 111, I, do Código Penal – Decreto-Lei 2.848/40) e só seria interrompida pelo recebimento da denúncia (art. 117, I, do Código Penal – Decreto-Lei 2.848/40).
11. **L06_070** · arts. 1.660, I, e 1.725 → do Código Civil – Lei 10.406/2002. Frase: São R$ 550.000,00, e cabem R$ 275.000,00 a cada um (arts. 1.660, I, e 1.725 do Código Civil – Lei 10.406/2002).
12. **L08_19_v2** · art. 61-A, § 3º → do Código Florestal – Lei 12.651/2012. Frase: Para imóvel com mais de dois e até quatro módulos, a faixa é de 15 metros (art. 61-A, § 3º, do Código Florestal – Lei 12.651/2012).
13. **L07_100_v2** · art. 86 → da Lei 15.040/2024. Frase: / 30 dias para responder, depois de receber os documentos, sob pena de perder o direito de recusar (art. 86 da Lei 15.040/2024) / levou 70 dias /
14. **L06_048** · art. 616, VI → do CPC – Lei 13.105/2015. Frase: Passados sete, a credora pode pedi-lo (art. 616, VI, do CPC – Lei 13.105/2015).
15. **L04_15** · art. 99, § 3º → do CPC – Lei 13.105/2015. Frase: O pedido que surge durante o processo pode ser feito por petição simples, nos próprios autos (art. 99, § 1º, do CPC – Lei 13.105/2015), e a alegação da pessoa natural se presume verdadeira (art. 99, § 3º, do CPC – Lei 13.105/2015).
16. **L05_17** · art. 57, § 5º → da Lei 8.213/1991. Frase: O tempo trabalhado com exposição permanente a agente nocivo, provado por formulário da empresa baseado em laudo técnico (art. 58, § 1º, da Lei 8.213/1991), pode ser convertido em tempo comum e somado para qualquer benefício (art. 57, § 5º, da Lei 8.213/1991).
17. **L02_15** · art. 362, § 2º → do CPC – Lei 13.105/2015. Frase: A dispensa das provas da parte cujo advogado falta é uma faculdade do juiz, e não uma consequência obrigatória (art. 362, § 2º, do CPC – Lei 13.105/2015).
18. **L10_044** · art. 40, § 3º → da Lei 14.133/2021. Frase: Ela só é afastada por motivo escrito, como economia de escala ou sistema único (art. 40, § 3º, da Lei 14.133/2021).
19. **L10_075_v2** · art. 174, § 2º → da Lei 8.112/1990. Frase: Em caso de incapacidade mental do servidor, o pedido é feito pelo curador (art. 174, § 2º, da Lei 8.112/1990).
20. **b01_B05** · art. 292, V → do CPC – Lei 13.105/2015. Frase: Atribui-se à causa o valor de **R$ 7.200,00**, que corresponde à soma dos pedidos cumulados (arts. 291 e 292, VI, do Código de Processo Civil – Lei 13.105/2015): R$ 3.200,00, quantia paga cuja restituição se pede, e R$ 4.000,00, valor pretendido a título de dano moral (art. 292, V, do CPC – Lei 13.105/2015).
21. **L10_098** · art. 22, III, "p" → da Lei 11.101/2005. Frase: Deve prestar contas de cada mês, com clareza sobre receita e despesa (art. 22, III, "p", da Lei 11.101/2005).
22. **L03_07** · art. 258 → do CPC – Lei 13.105/2015. Frase: O exequente afirma, sob as penas do art. 258 do CPC – Lei 13.105/2015, que não conhece outro endereço.
23. **L07_062** · arts. 368 e 369 → do Código Civil – Lei 10.406/2002. Frase: Elas são dívida vencida e de valor certo, e devem ser descontadas do que se achar devido (arts. 368 e 369 do Código Civil – Lei 10.406/2002).
24. **b01_B02** · art. 292, V → do CPC – Lei 13.105/2015. Frase: Atribui-se à causa o valor de **R$ 8.000,00** (art. 291 do Código de Processo Civil – Lei 13.105/2015), que corresponde ao valor pretendido a título de dano moral (art. 292, V, do CPC – Lei 13.105/2015).
25. **L08_22_v2** · art. 139 → do Decreto 6.514/2008. Frase: A infração não causou morte humana (art. 139 do Decreto 6.514/2008).
26. **L03_18** · art. 620, § 2º → do CPC – Lei 13.105/2015. Frase: As primeiras declarações devem trazer a relação completa dos bens, com o valor de cada um (art. 620, IV, do Código de Processo Civil – Lei 13.105/2015), e podem ser prestadas por petição assinada por procurador com poderes especiais (art. 620, § 2º, do CPC – Lei 13.105/2015).
27. **L09_40_v2** · art. 11, § 5º → da Lei 8.429/1992. Frase: A simples nomeação por quem tem mandato não é improbidade sem dolo com fim ilícito (art. 11, § 5º, da Lei 8.429/1992).
28. **L08_24** · art. 139 → do Decreto 6.514/2008. Frase: A infração não causou morte humana (art. 139 do Decreto 6.514/2008).
29. **L02_22** · art. 335, II → do CPC – Lei 13.105/2015. Frase: Se a autora também desistir da audiência, o prazo se conta do protocolo do pedido de cancelamento feito pela ré (art. 335, II, do CPC – Lei 13.105/2015), isto é, desta petição.
30. **L07_033_v2** · art. 520, § 3º → do CPC – Lei 13.105/2015. Frase: O depósito feito agora pela ré, para evitar a multa, não prejudica o recurso dela (art. 520, § 3º, do CPC – Lei 13.105/2015).

## Anexo C. As 26 citações que restam

1. **L05_47_v2** · “art. 1º, parágrafo único, I e II”: o que está escrito depois do artigo não diz a lei com o número. Frase: A quitação não alcança doença do trabalho ou sequela de acidente desconhecida ou não mencionada no acordo, nem fato que o trabalhador não pudesse conhecer hoje (art. 1º, parágrafo único, I e II, da Resolução).
2. **L08_25** · “art. 144-A, § 1º”: artigo sem a lei: nem a ficha, nem a petição, nem a tabela dizem qual é. Frase: b) o prazo de 60 dias para juntar o projeto (art. 144-A, § 1º);
3. **L08_44** · “Regimento Interno”: regimento interno sem dizer de qual tribunal. Frase: O relator decidiu sozinho, porque o acórdão regional estaria de acordo com a jurisprudência do tribunal (Súmula 30 do TSE e art. 36, § 6º, do Regimento Interno).
4. **L08_01_v2** · “art. 28-A”: o que está escrito depois do artigo não diz a lei com o número. Frase: O que serviu para a pena-base não pode voltar como agravante (art. 28-A do Decreto).
5. **L08_02_v2** · “art. 45”: o que está escrito depois do artigo não diz a lei com o número. Frase: / Motivo para recusar prova (art. 45 do Decreto) / silêncio sobre as testemunhas /
6. **L08_02_v2** · “art. 28”: o que está escrito depois do artigo não diz a lei com o número. Frase: / Critérios da multa (art. 28 do Decreto) / valor sem explicação /
7. **L08_10_v2** · “art. 40, § 2º”: o que está escrito depois do artigo não diz a lei com o número. Frase: b) se o auto for corrigido, novo prazo de 20 dias para a defesa (art. 40, § 2º, do Decreto);
8. **L08_10_v2** · “arts. 25 e 28”: o que está escrito depois do artigo não diz a lei com o número. Frase: d) em último caso, multa no menor valor (arts. 25 e 28 do Decreto).
9. **L08_21_v2** · “art. 144-A, §§ 1º e 2º”: artigo sem a lei: nem a ficha, nem a petição, nem a tabela dizem qual é. Frase: b) a aprovação do projeto anexo ou, se faltar algo, prazo para ajustar (art. 144-A, §§ 1º e 2º);
10. **L08_23_v2** · “art. 144-A, §§ 1º e 2º”: artigo sem a lei: nem a ficha, nem a petição, nem a tabela dizem qual é. Frase: b) a aprovação do projeto anexo ou, se faltar algo, prazo para ajustar (art. 144-A, §§ 1º e 2º);
11. **L08_31_v2** · “arts. 4º e 123”: o que está escrito depois do artigo não diz a lei com o número. Frase: c) em último caso, a redução da multa, pela boa-fé e pela falta de antecedentes (arts. 4º e 123 do Decreto).
12. **L08_35_v2** · “art. 4º”: o que está escrito depois do artigo não diz a lei com o número. Frase: d) em último caso, multa no menor valor (art. 4º do Decreto).
13. **L08_45_v2** · “Regimento Interno”: regimento interno sem dizer de qual tribunal. Frase: Além disso, o relator só pode dar provimento sozinho quando o acórdão contraria claramente súmula ou jurisprudência dominante (art. 36, § 7º, do Regimento Interno).
14. **L10_014_v2** · “art. 8º”: o que está escrito depois do artigo não diz a lei com o número. Frase: E processo parado por mais de três anos também prescreve (art. 8º da resolução).
15. **L11_037** · “Código Tributário”: nome de lei sem o número, e a lei não está em nomes_das_leis.json. Frase: **O Código Tributário diz o mesmo.
16. **L11_038** · “Código Tributário”: nome de lei sem o número, e a lei não está em nomes_das_leis.json. Frase: O Código Tributário também os trata assim (art. 188 do Código Tributário Nacional – Lei 5.172/66).
17. **L13_041** · “Código Tributário”: nome de lei sem o número, e a lei não está em nomes_das_leis.json. Frase: **A decisão deve examinar todas as razões da defesa.** É regra do processo administrativo fiscal (art. 31 do Decreto 70.235/1972) e do Código Tributário, que exige motivos claros de fato e de direito (art. 208-F do Código Tributário Nacional – Lei 5.172/66).
18. **L13_043** · “Código Tributário”: nome de lei sem o número, e a lei não está em nomes_das_leis.json. Frase: O Código Tributário também prevê embargos para erro material (art. 208-C, § 1º, do Código Tributário Nacional – Lei 5.172/66).
19. **L13_044** · “Código Tributário”: nome de lei sem o número, e a lei não está em nomes_das_leis.json. Frase: O Código Tributário garante embargos de declaração no processo administrativo de todos os entes, para esclarecer obscuridade (art. 208-C, § 1º, do Código Tributário Nacional – Lei 5.172/66).
20. **L13_048** · “Código Tributário”: nome de lei sem o número, e a lei não está em nomes_das_leis.json. Frase: A mesma regra está no Código Tributário (art. 208-D, § 5º, do Código Tributário Nacional – Lei 5.172/66).
21. **L13_063** · “Código Tributário”: nome de lei sem o número, e a lei não está em nomes_das_leis.json. Frase: O Código Tributário diz o mesmo (art. 208-E, parágrafo único, do Código Tributário Nacional – Lei 5.172/66).
22. **L13_065** · “Código Tributário”: nome de lei sem o número, e a lei não está em nomes_das_leis.json. Frase: ** Ela é de 50% do imposto, abaixo dos 75% que o Código Tributário admite (art. 113-A, § 1º, I, do Código Tributário Nacional – Lei 5.172/66).
23. **L13_069** · “Código Tributário”: nome de lei sem o número, e a lei não está em nomes_das_leis.json. Frase: O Código Tributário garante recurso voluntário em 20 dias úteis da ciência (art. 208-D, II e § 3º, do Código Tributário Nacional – Lei 5.172/66).
24. **L13_084** · “Código Tributário”: nome de lei sem o número, e a lei não está em nomes_das_leis.json. Frase: O Código Tributário garante impugnação em 20 dias úteis da ciência do auto (art. 208-D, I e § 3º, do Código Tributário Nacional – Lei 5.172/66).
25. **L13_085** · “Código Tributário”: nome de lei sem o número, e a lei não está em nomes_das_leis.json. Frase: O Código Tributário garante prazo de 20 dias úteis (art. 208-D, I e § 3º, do Código Tributário Nacional – Lei 5.172/66).
26. **L18_084** · “Artigo 2º”: o que está escrito depois do artigo não diz a lei com o número. Frase: / Finalidade de defender o consumidor / Artigo 2º do estatuto da associação /

## Anexo D. 30 dos números novos, sorteados

1. **L16_025** · / Trabalho / 210 dividido por ⟦3⟧ / 70 /
2. **L09_24_v2** · / Oferta / ⟦800⟧ m² × R$ 260,00 / R$ 208.000,00 /
3. **L17_062** · **Cláusula 3ª. Distância.** Os ⟦dois⟧ não irão ao endereço da empresa nem procurarão os donos, salvo pelos defensores (art. 28-
4. **L11_047** · / ⟦2⟧ / R$ 31.000,00 / Lançada, sem pagamento /
5. **L13_078** · **Na declaração ⟦3⟧, o crédito existe e está provado.** É de pagamento em dobro do imposto de renda de um tri
6. **L13_019** · A SÓCIA], casados entre si, oferecem uma sala comercial própria, livre de ônus, avaliada em R$ 230.000,00. Os ⟦dois⟧ assinam a autorização anexa.
7. **L13_078** · b) o reconhecimento de que as compensações 1 e ⟦2⟧ estão confirmadas pelo fim do prazo;
8. **L03_05** · As ⟦duas⟧ condições estão presentes: houve duas visitas, e a certidão e a mensagem indicam que o ré
9. **L16_015** · **As ⟦duas⟧ penas podem ser cumpridas ao mesmo tempo.** O regime aberto se baseia na autodisciplina,
10. **L14_020** · Município contrata médicos e engenheiros pela CLT – Decreto-Lei 5.452/43, depois de concurso. Responde hoje a ⟦63⟧ ações que pedem o piso das leis profissionais. A tese terá efeito direto no orçamento del
11. **L14_024** · c) rejeitada a proposta, o prosseguimento dos embargos na SDI-⟦1⟧.
12. **L06_018** · A recorrente pediu indenização por assédio moral. Levou à audiência ⟦duas⟧ testemunhas. O juízo dispensou as duas, porque "os documentos bastam", e depois julgou o
13. **L14_094** · iretamente envolvidos: dos 118 presentes na segunda convocação, 109 aprovaram a pauta e a ação, mais que os 2/⟦3⟧ exigidos (art. 859 da Consolidação das Leis do Trabalho – Decreto-Lei 5.452/43).
14. **L15_085** · d) subsidiariamente, a autorização permanente para trabalhar nas três cidades, das 7h às ⟦19⟧h, com envio mensal do roteiro;
15. **L13_087** · sso à Câmara, para adequar o acórdão (art. 123, § 4º, do Regimento Interno do CRPS), com o reconhecimento dos ⟦dois⟧ períodos como especiais;
16. **L08_23_v2** · mata de um parque público do município e instalar nele um programa de educação ambiental para as escolas. Os ⟦dois⟧ serviços estão na lista do decreto (art. 140 do Decreto 6.514/2008). A infração não causo
17. **L13_096** · Os algarismos foram trocados: ⟦168⟧ no lugar de 186.
18. **L18_097** · 3. Comprovante da compra na máquina de café, às ⟦23⟧h31;
19. **b01_B04** · 4. Para não faltar ao casamento, o autor comprou, às ⟦23⟧h05 da mesma noite, passagem de outra companhia aérea para voo com partida às 16h20 de [DA
20. **L16_046** · ravação da câmera do restaurante / Disco rígido recuperado na troca do sistema / O requerente serve mesas das ⟦21⟧h50 às 22h40, sem interrupção /
21. **L07_012** · / Dias de trabalho em 40 dias corridos / 40 x ⟦24⟧ ÷ 30 / 32 dias /
22. **L19_002** · ens compartilhadas, com quatro ocupantes. No porta-malas, em mala sem etiqueta, havia 6 quilos de maconha. Os ⟦quatro⟧ foram denunciados. Sobre a acusada, a denúncia diz: "estava no veículo e não explicou de
23. **L08_35_v2** · / Matéria orgânica (DBO) / 60 mg/L / ⟦34⟧ mg/L /
24. **L13_100** · 3. Os ⟦quatro⟧ documentos e o laudo do hospital, já nos autos.
25. **L03_01** · Os atos processuais são feitos, em regra, em dias úteis, das ⟦6⟧ às 20 horas (art. 212 do Código de Processo Civil – Lei 13.105/2015). Sábados e domingos
26. **L15_039** · O prazo é de 48 horas (art. 2º, § 1º, da Lei 5.584/1970). A decisão foi dada ontem, às ⟦15⟧h, e este pedido é protocolado hoje, às 13h.
27. **L10_063** · **Ela vive da pesca.** Entrega ⟦80⟧ quilos por mês à cooperativa, com notas dos últimos 24 meses.
28. **L09_44** · de asfalto e fez 3. O dano apontado é de R$ 160.000,00. O laudo do inquérito mediu dois pontos de uma rua de ⟦1.200⟧ metros. A ré sustenta que a rua tem a espessura contratada e que os dois pontos ficam ond
29. **L14_092** · convocada por edital. Na segunda convocação, 286 dos 301 presentes aprovaram a pauta e a ação, mais que os 2/⟦3⟧ exigidos (art. 859 da Consolidação das Leis do Trabalho – Decreto-Lei 5.452/43). A ação v
30. **L13_036** · 4. ⟦Oito⟧ comprovantes de pagamento.
