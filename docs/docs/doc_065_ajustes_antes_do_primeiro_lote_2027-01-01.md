# Relatório do brief 065 — Ajustes antes de exportar o primeiro lote

Data: 2027-01-01. Executor: Claude Opus 5.6.

## 1. O que mudou para o responsável

- **Um comando só** faz o que falta: os campos das 9 petições, a conferência das normas e a exportação do lote de teste. Está em `docs/docs/pendencias_para_o_computador.md`, na seção "O primeiro lote". Ele gasta API só nas 9 petições, e mostra o custo antes.
- **Nada foi rodado de verdade.** As provas abaixo são numa cópia dos dados, com as páginas que a conferência de 01/01/2027 guardou e sem internet.
- **O texto das petições não mudou.**

## 2. A conferência das normas, antes e depois

| Resultado | Antes | Depois |
|---|---|---|
| Não existe | 0 | 0 |
| Revogada ou cancelada | 4 | 3 |
| Não provada | 442 | 219 |
| Confirmada | 4.318 | 4.489 |
| Normas ao todo | 4.764 | 4.711 |

- **Nenhuma norma confirmada deixou de ser.** Três saíram da lista porque nenhuma petição as cita mais sem o artigo: o Decreto-Lei 3.365/1941, a Lei 11.101/2005 e a Lei 8.072/1990. Antes, `art. 22, I, "e" e "f", da Lei 11.101/2005` era lido como a lei inteira; agora são duas alíneas, as duas confirmadas.
- **Art. 60, parágrafo único, da Lei 11.101:** era dado como revogado; saiu confirmado.
- **As três da Lei de Execução Penal** (art. 122, I, e art. 124, caput e § 3º) continuam revogadas.
- **Das 219 não provadas, 55 esperam só a internet:** 37 súmulas do CARF, 11 enunciados do CRPS e 7 leis com endereço novo. Essas páginas não estão guardadas.
- **As outras 164:** 133 de atos e regimentos cujo endereço não traz o texto ou não abre, 8 súmulas do TCU e do TSE, que o claw_precedentes não tem, e 23 citações sem identificação.

Citações sem identificação, contadas uma vez por componente: eram 205, são 35. As 123 normas novas foram lidas uma a uma contra a citação.

## 3. O texto oficial sem o título seguinte

223 textos ficaram mais curtos. Nenhum texto oficial termina mais com título de divisão. Vinte deles, sorteados:

| Norma | Antes, o fim | Depois, o fim |
|---|---|---|
| Decreto-Lei 2.848/40, art. 129, § 13 | …edação dada pela Lei nº 14.994, de 2024) CAPÍTULO III DA PERICLITAÇÃO DA VIDA E DA SAÚDE Perigo de contágio venéreo | …edação dada pela Lei nº 14.994, de 2024) |
| Decreto-Lei 2.848/40, art. 76 | …ão dada pela Lei nº 7.209, de 11.7.1984) CAPÍTULO IV DA SUSPENSÃO CONDICIONAL DA PENA Requisitos da suspensão da pena | …ão dada pela Lei nº 7.209, de 11.7.1984) |
| Decreto-Lei 3.689/41 | …da Constituição, decreta a seguinte Lei: LIVRO I DO PROCESSO EM GERAL TÍTULO I DISPOSIÇÕES PRELIMINARES | …da Constituição, decreta a seguinte Lei: |
| Decreto-Lei 3.689/41, art. 111 | …ão, em regra, o andamento da ação penal. CAPÍTULO III DAS INCOMPATIBILIDADES E IMPEDIMENTOS | …ão, em regra, o andamento da ação penal. |
| Decreto-Lei 3.689/41, art. 350-B | …. (Incluído pela Lei nº 15.280, de 2025) TÍTULO X DAS CITAÇÕES E INTIMAÇÕES CAPÍTULO I DAS CITAÇÕES | …. (Incluído pela Lei nº 15.280, de 2025) |
| Decreto-Lei 3.689/41, art. 75, parágrafo único | …cia ou queixa prevenirá a da ação penal. CAPÍTULO V DA COMPETÊNCIA POR CONEXÃO OU CONTINÊNCIA | …cia ou queixa prevenirá a da ação penal. |
| Decreto-Lei 5.452/43, art. 872, parágrafo único | …ão dada pela Lei nº 2.275, de 30.7.1954) SEÇÃO V DA REVISÃO | …ão dada pela Lei nº 2.275, de 30.7.1954) |
| Lei 10.741/2003, art. 77 | … a requerimento de qualquer interessado. CAPÍTULO III Da Proteção Judicial dos Interesses Difusos, Coletivos e Individuais Indisponíveis ou Homogêneos | … a requerimento de qualquer interessado. |
| Lei 11.101/2005, art. 46 | …os) dos créditos presentes à assembléia. CAPÍTULO III DA RECUPERAÇÃO JUDICIAL Seção I Disposições Gerais | …os) dos créditos presentes à assembléia. |
| Lei 11.101/2005, art. 54, § 2º | … pela Lei nº 14.112, de 2020) (Vigência) Seção IV Do Procedimento de Recuperação Judicial | … pela Lei nº 14.112, de 2020) (Vigência) |
| Lei 12.846/2013 | …al decreta e eu sanciono a seguinte Lei: CAPÍTULO I DISPOSIÇÕES GERAIS | …al decreta e eu sanciono a seguinte Lei: |
| Lei 12.846/2013, art. 4º, § 2º | …ta e reparação integral do dano causado. CAPÍTULO II DOS ATOS LESIVOS À ADMINISTRAÇÃO PÚBLICA NACIONAL OU ESTRANGEIRA | …ta e reparação integral do dano causado. |
| Lei 13.105/2015, art. 350 | …rmitindo-lhe o juiz a produção de prova. Seção III Das Alegações do Réu | …rmitindo-lhe o juiz a produção de prova. |
| Lei 13.105/2015, art. 614 | …ano a que, por dolo ou culpa, der causa. Seção II Da Legitimidade para Requerer o Inventário | …ano a que, por dolo ou culpa, der causa. |
| Lei 13.105/2015, art. 805, parágrafo único | …ção dos atos executivos já determinados. CAPÍTULO II DA EXECUÇÃO PARA A ENTREGA DE COISA Seção I Da Entrega de Coisa Certa | …ção dos atos executivos já determinados. |
| Lei 13.105/2015, art. 830, § 3º | … em penhora, independentemente de termo. Seção III Da Penhora, do Depósito e da Avaliação Subseção I Do Objeto da Penhora | … em penhora, independentemente de termo. |
| Lei 6.404/1976, art. 170, § 7º | …a. (Incluído pela Lei nº 9.457, de 1997) Direito de Preferência | …a. (Incluído pela Lei nº 9.457, de 1997) |
| Lei 7.210/84, art. 14, § 4º | …. (Incluído pela Lei nº 14.326, de 2022) Seção IV Da assistência jurídica | …. (Incluído pela Lei nº 14.326, de 2022) |
| Lei 9.430/1996, art. 74, § 3º | …. (Incluído pela Lei nº 14.873, de 2024) (...) Vigência encerrada | …. (Incluído pela Lei nº 14.873, de 2024) |
| Lei Complementar 87/1996, art. 12, § 4º | …o pela Lei Complementar nº 204, de 2023) Vigência | …o pela Lei Complementar nº 204, de 2023) |

"Vigência" e "Produção de efeitos" saem também quando estão na mesma linha, depois da nota "(Incluído pela Lei…)": é assim que as páginas as trazem. A nota "(Vigência)", entre parênteses no meio da linha, fica, como as outras notas.

## 4. As outras provas

| Aceite | Resultado |
|---|---|
| Texto oficial na página, pelo leitor do pandora_96 | os 223 encurtados estão lá; as exceções, na seção 5 |
| `campos tudo`, com respostas falsas | pediu as 9 e nenhuma outra; os 1.497 mapas ficaram byte por byte |
| Exportação da cópia, com mapas falsos para as 9 | 1.461 saem, 45 não |
| Aceitas por `document_components.py` | 1.461 de 1.461 |
| Lista de componentes | a mesma, com as 693 normas confirmadas |
| Arquivos congelados, `saida/` e lotes | não mudaram |

## 5. O que não deu para provar, e os limites

- **CARF e CRPS.** As duas páginas não estão guardadas. O leitor segue o formato descrito no brief e foi testado com páginas inventadas nesse formato. Se a página for diferente, a norma sai não provada. "Não existe" só aparece se a página veio inteira e o número não está nela: **convém olhar essa lista no relatório da próxima conferência.**
- **Endereços novos.** As 7 páginas não foram abertas.
- **PDF com duas redações.** No PDF não se vê o que está riscado. Se o dispositivo aparece com dois textos diferentes, fica não provado. Nenhuma citação do banco caiu nisso.
- **O leitor do pandora_96 não acha 47 dos textos confirmados.** Todos estão na página, e nenhum impede a entrada:
  - 43 da Lei Maria da Penha: o pandora_96 não lê a página, que é UTF-16 e se declara de outro jeito;
  - 3 de PDF, em que o número da página cai no meio da frase: art. 11 da Resolução TCU 344/2022 e arts. 78, § 2º, e 89, § 3º, do Regimento do CRPS;
  - o art. 1.079 do Código Civil, que já era assim no brief 052.

## RELATÓRIO FINAL

- Brief executado: 065, "Ajustes antes de exportar o primeiro lote".
- Arquivos criados: este relatório. Entra também o brief, que não estava no git.
- Arquivos alterados (com resumo da mudança em uma linha cada):
  - `scripts/conferir_normas.py`: o corte do título, UTF-16, o hífen, PDF, os cabeçalhos com o órgão, CARF e CRPS;
  - `exportacao/normas.py`: "mesma lei" e "mesmo Código", orientações do TST, súmula sem tribunal, títulos, incisos soltos e ADCT;
  - `exportacao/dispositivos.py`: alíneas entre aspas, ", e" depois de "§§" e de "arts." e o item depois da alínea;
  - `exportacao/dados/enderecos_oficiais.json`: sete endereços;
  - `campos/mapa.py`: o nome arrumado e o número em qualquer posição;
  - `campos/instrucoes/mapear.md`: uma linha;
  - `testes/test_conferir_normas.py`, `testes/test_exportacao_normas.py`, `testes/test_exportacao_dispositivos.py`, `testes/test_campos_mapa.py` e `testes/test_campos_comandos.py`: os casos novos. Um teste antigo mudou: o PDF sem leitor agora volta com o motivo, e não como página vazia;
  - `docs/ARQUITETURA.md` (7.12 e 7.17), `docs/PLAN.md`, `docs/contrato_exportacao_pandora_96_v2.md`, `docs/docs/pendencias_para_o_computador.md`, `ESTADO_ATUAL_pet_sint.md` e `CONTEXT_pet_sint.md`.
- Arquivos preservados literalmente na área afetada: `exportacao/lista.py`, `exportacao/exportar.py`, `exportacao/componentes.py`; `fabrica/`, `dados/`, `instrucoes/`, `config/` e `pyproject.toml`; `~/github/pet_sint/saida`, `~/github/pet_sint_lotes` e `~/github/pandora_96`, só lidos.
- Testes rodados e resultado (com a saída colada). Os do aceite foram escritos antes do código; dois foram acrescentados depois das provas na cópia (o menu do site no cabeçalho e a nota "(Vigência)"). O gate foi rodado com os testes em oito partes ao mesmo tempo:

```
ruff check: All checks passed!
ruff format --check: 335 files already formatted
mypy fabrica revisao_lotes campos conserto exportacao: Success: no issues found in 85 source files
pytest, parte 1: 400 passed in 0.62s
pytest, parte 2: 397 passed in 89.29s
pytest, parte 3: 397 passed in 54.11s
pytest, parte 4: 390 passed in 82.21s
pytest, parte 5: 396 passed in 94.38s
pytest, parte 6: 394 passed in 39.09s
pytest, parte 7: 392 passed in 58.44s
pytest, parte 8: 390 passed in 70.60s
```

  São 3.156 testes. O `scripts/entregar.sh 065` roda o gate inteiro de novo antes dos commits.
- Comandos executados: as ferramentas do gate, as provas em cópia dos dados, as funções de conferência do pandora_96 em modo de leitura e `scripts/entregar.sh 065`. Nenhuma chamada à API, ao modelo local ou às páginas oficiais. O envio ao GitHub é feito pela entrega.
- Lista de arquivos para `git add` e texto do commit:

```
CONTEXT_pet_sint.md
ESTADO_ATUAL_pet_sint.md
campos/instrucoes/mapear.md
campos/mapa.py
docs/ARQUITETURA.md
docs/PLAN.md
docs/briefs/brief_065_ajustes_antes_do_primeiro_lote_2027-01-01.md
docs/contrato_exportacao_pandora_96_v2.md
docs/docs/doc_065_ajustes_antes_do_primeiro_lote_2027-01-01.md
docs/docs/pendencias_para_o_computador.md
exportacao/dados/enderecos_oficiais.json
exportacao/dispositivos.py
exportacao/normas.py
scripts/conferir_normas.py
testes/test_campos_comandos.py
testes/test_campos_mapa.py
testes/test_conferir_normas.py
testes/test_exportacao_dispositivos.py
testes/test_exportacao_normas.py

Brief 065: ajustes antes de exportar o primeiro lote

O texto oficial deixa de levar o título da divisão seguinte. A conferência
lê UTF-16, PDF, as súmulas do CARF e os enunciados do CRPS, e reconhece
emenda, portaria, instrução e resolução com o órgão. A leitura das petições
entende "da mesma lei" e as alíneas entre aspas. O nome do campo é arrumado
antes de conferir, para as 9 petições que ficaram sem mapa.

Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>
```

- Pendências e decisões que ficaram abertas:
  1. **Do responsável:** rodar o comando único da seção 1.
  2. **Fora deste brief, para a próxima rodada de conserto:** as 43 petições retidas, a L17_053 e a súmula sem tribunal de L04_47 (52), L06_095 (297), L10_037 (262) e L10_044 (247). A L07_093_v2 (541) estava nessa lista e se resolveu: a própria petição diz, em outro ponto, que a súmula é do STJ.
  3. **Seguem sem texto no endereço que os lotes usam, e o brief não as cita:** as Portarias PGFN 33/2018 e 6.757/2022, o Regimento Interno do CARF, a Instrução Normativa RFB 2.237/2024 e a Lei 4.950-A/1966. São 77 normas.
  4. **Do pandora_96, e não daqui:** ler a página da Lei Maria da Penha, que é UTF-16.
  5. A L08_42 cita a Súmula 24 sem dizer o tribunal em nenhum ponto. Sai como não identificada.
- Resumo, Doing, Backlog e Done do `docs/PLAN.md` atualizados: sim, só o Done.
