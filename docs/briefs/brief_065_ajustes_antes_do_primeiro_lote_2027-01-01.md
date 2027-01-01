# Brief 065: ajustes antes de exportar o primeiro lote

**Tipo:** fix
**Trilha:** leve. `scripts/conferir_normas.py`, `exportacao/` e `campos/`, fora dos arquivos congelados.
**Depende de:** briefs 052 (versão 4) e 064, entregues
**Ramo e pasta:** `correcoes-antes-do-ensaio`, em `~/github/pet_sint_043`
**Entrega:** `scripts/entregar.sh 065`

## Objetivo

A conferência de 01/01/2027 leu as normas das 1.506 petições: **nenhuma inexistente**, 4.318 confirmadas, 442 não provadas e 4 revogadas. Podem sair 1.452 petições. Antes de exportar, este brief acerta quatro coisas pequenas: o texto oficial que leva título junto, as páginas que o programa não soube ler, as citações que ele não soube identificar e as 9 petições sem campos.

O texto das petições não muda. Nenhum conserto pode transformar norma não confirmada em confirmada sem achá-la na página.

## 1. Título da lei fora do texto oficial

Em 122 dos 2.826 textos medidos, o texto termina com o título da divisão seguinte ("Seção II Do Pedido"). Em mais umas 50, termina com a rubrica do artigo seguinte ("Dano qualificado") ou com "Produção de efeitos" e "Vigência".

Ao separar cada parte do artigo (caput, parágrafo, inciso, alínea), sai do fim dela:

1. a partir da primeira linha que começa com LIVRO, PARTE, TÍTULO, SUBTÍTULO, CAPÍTULO, SEÇÃO ou SUBSEÇÃO seguida de número romano, "ÚNICO" ou "ÚNICA", em maiúsculas ou não, tudo até o fim da parte;
2. a linha final que é só "Produção de efeitos", "Produção de efeito" ou "Vigência", com ou sem parênteses;
3. a linha final curta (até 120 caracteres) que começa com maiúscula, não termina em pontuação nem parêntese e não começa com "Pena", "Art.", "§", "Parágrafo", inciso ou alínea.

As regras se repetem até nada mais sair, e valem só quando sobra texto. O que fica continua contínuo na página. Citação de divisão dentro de frase ("no Capítulo I do Título X do Livro I.") não é título e fica.

## 2. Páginas que o programa não soube ler

| Caso | Normas | O que fazer |
|---|---|---|
| Lei Maria da Penha (`l11340.htm`) | 41 | a página é UTF-16, com marca no começo: reconhecer a marca antes de tentar UTF-8 |
| "Parágrafo-único." com hífen (Lei 11.101, art. 60) | 1 | aceitar o hífen. Hoje a norma sai como revogada, e está em vigor |
| Emenda constitucional | 19 | reconhecer "EMENDA CONSTITUCIONAL Nº 103, DE … 2019" no cabeçalho. "EC 103/2019" e "Emenda Constitucional 103/2019" são a mesma lei |
| Portaria, portaria conjunta, instrução normativa, resolução | cerca de 30 | reconhecer no cabeçalho a espécie, o número e o ano, também com o nome do órgão no meio ("RESOLUÇÃO - TCU Nº 344, DE … 2022"; "INSTRUÇÃO NORMATIVA PRES/INSS Nº 138"). O órgão escrito na citação (CNJ, CNMP, TCU, TSE, INSS, MDS) tem de aparecer no cabeçalho ou no endereço |
| Regimento do CRPS | 49 | está em PDF: seção 2.1. Cabeçalho: o nome do regimento |
| ADCT | 3 | "Ato das Disposições Constitucionais Transitórias" é o `adct` que o programa já lê na página da Constituição |
| Súmulas do CARF e enunciados do CRPS | 56 | seção 2.2 |
| Leis sem endereço | 7 | seção 2.3 |

### 2.1 PDF

Dez das fontes oficiais são PDF com texto. O `pyproject.toml` está congelado: o programa usa `pypdf` **se estiver instalado**, e o comando passa a ser `uv run --with pypdf python scripts/conferir_normas.py …`. Sem ele, o PDF fica como hoje, não provado, com o motivo "falta o leitor de PDF". Conferido em 01/01/2027: todos têm texto, e os artigos começam em linha própria. O sumário do começo do regimento do CRPS não pode valer como artigo.

### 2.2 CARF e CRPS

- **CARF:** `https://www.gov.br/carf/pt-br/jurisprudencia/sumulas-carf/sumulas-consolidadas-com-os-acordaos-precedentes`. Cada súmula começa numa linha "Súmula CARF nº 108" (também com "n°"). Depois vêm a linha de aprovação, o enunciado, a nota de efeito vinculante e "Acórdãos Precedentes:". O texto oficial é só o enunciado. "Súmula revogada", entre parênteses ou em nota, dá **revogada**. "Súmula revisada" não é revogada, e a revogação só do caráter vinculante também não.
- **CRPS:** o PDF dos enunciados, pelo endereço que está em `normas_conferidas.csv`. Os títulos variam: "ENUNCIADO 01", "ENUNCIADO Nº 5.", "ENUNCIADO CRPS Nº 19". Se o mesmo número aparece mais de uma vez, vale o publicado por último.
- Número que não está na página, com a página lida inteira: **não existe**. Página que não deu nenhuma súmula: não provada.

### 2.3 Endereços novos

Entram em `exportacao/dados/enderecos_oficiais.json`. Os dois primeiros foram vistos em busca; os outros seguem o padrão do Planalto e não foram abertos. O programa já exige que a página diga de que lei é.

| Lei | Endereço |
|---|---|
| Emenda Constitucional 138/2025 | `https://www.planalto.gov.br/ccivil_03/constituicao/emendas/emc/emc138.htm` |
| Lei Complementar 236/2026 | `https://www.planalto.gov.br/ccivil_03/leis/lcp/lcp236.htm` |
| Lei 15.402/2026 | `https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2026/lei/l15402.htm` |
| Lei 15.272/2025 | `https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2025/lei/l15272.htm` |
| Lei 14.994/2024 | `https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2024/lei/l14994.htm` |
| Lei 11.488/2007 | `https://www.planalto.gov.br/ccivil_03/_ato2007-2010/2007/lei/l11488.htm` |
| Lei 7.209/1984 | `https://www.planalto.gov.br/ccivil_03/leis/1980-1988/l7209.htm` |

Ficam não provadas, porque o endereço não traz o texto ou não abre: Instrução Normativa RFB 2.055/2021, Regimento Interno do TST, Instrução Normativa TST 40/2016 e as resoluções e o regimento do TSE. Elas saem com o link e com `conferencia: nao_provada`, como já é.

## 3. Citações que o programa não identificou

Mudança só em `exportacao/normas.py` e `exportacao/dispositivos.py`. O resultado da lista de componentes não muda.

| Forma no texto | O que fazer |
|---|---|
| "art. 168 da mesma lei", "art. 206-A do mesmo Código" | é a última lei citada antes, na petição. Com "Código", a última que tem esse nome. "da mesma Lei 11.343/2006" já diz qual é |
| `art. 22, III, "a" e "b", da Lei 11.340/2006` | duas ou mais alíneas entre aspas: uma norma para cada |
| "arts. 121, caput, e 14, II"; "art. 334, §§ 4º, I, e 6º"; "art. 157, §§ 2º, II e V, e 2º-A, I" | depois de ", e": número com "º" ou com letra é parágrafo, se a citação abriu com "§§"; em "arts.", é artigo |
| `art. 77, § 2º, V, "c", 6` | o item fica na citação literal; a norma é a alínea |
| "Orientação Jurisprudencial 140 da Subseção I Especializada em Dissídios Individuais do TST" | `TST:OJ:SDI1:140`, no claw_precedentes. Subseção II: `SDI2` |
| "Súmula 24", com "Súmula 24 do TSE" em outro ponto da mesma petição | a mesma súmula |
| Título de seção com "Lei Exige", "Lei Permite", "Lei Pede" e iguais | não é norma: na linha que começa com `#`, lei sem número só conta se o nome está em `nomes_das_leis.json` |
| "inciso II", "§ 3º", "alínea “a”" soltos | não geram item, se o mesmo componente já tem norma identificada |

O que continuar sem identificação sai como hoje.

## 4. As 9 petições sem campos

L06_031, L06_065, L10_027, L10_096_v2, L11_020, L14_087, L17_075, L18_095 e L19_040. Seis falharam só pelo formato do nome.

1. **O programa arruma o nome** antes de conferir, em toda a resposta (campos, contas e papéis): tira vírgula, "R$" e "DO ART. 467" (também "DA", "ART" e número com letra), e junta os espaços. Se dois nomes ficarem iguais, a conferência recusa, como já faz.
2. **Número de um ou dois algarismos** passa a valer em qualquer posição depois da primeira palavra: "[TOTAL DO ALUGUEL DO GALPÃO 1 NO PERÍODO]".
3. **A instrução** ganha uma linha: nome de campo sem vírgula, sem "R$" e sem artigo de lei; número só para distinguir dois dados iguais, como "GALPÃO 1" e "GALPÃO 2".

A instrução nova faz as 9 irem de novo à API. Os 1.497 mapas prontos continuam valendo e **não** são refeitos: o aceite confere isso.

## 5. Aceite

1. Um teste para cada linha das tabelas das seções 2 e 3 e para cada regra das seções 1 e 4.
2. Sobre uma cópia dos dados reais e das páginas guardadas em `saida/normas_oficiais/2027-01-01/paginas`, sem rede: nenhuma norma hoje confirmada deixa de ser; "não existe" continua em zero, ou o relatório mostra cada caso com o trecho da página; o art. 60, parágrafo único, da Lei 11.101 sai confirmado; as três da Lei de Execução Penal continuam revogadas. O relatório traz a contagem antes e depois.
3. Nenhum texto oficial termina com título de divisão. O relatório mostra 20 dos textos encurtados, com o antes e o depois.
4. O texto encurtado continua na página pelo leitor do pandora_96 (`module_22_source_links/pagina.py`), rodado à parte e só para leitura.
5. `campos tudo` com respostas falsas pede 9 petições e nenhuma das outras.
6. A exportação da cópia, com mapas falsos para as 9, dá 1.461 petições, todas aceitas por `document_components.py`.
7. Nenhum arquivo congelado muda. `saida/` e `~/github/pet_sint_lotes` não são tocados. Gate verde.

## 6. O que o responsável roda depois

Uma linha só, em `docs/docs/pendencias_para_o_computador.md`, sem quebra:

```
cd ~/github/pet_sint && git pull origin correcoes-antes-do-ensaio && caffeinate -i uv run python -m campos tudo --modelo sonnet; caffeinate -i uv run --with pypdf python scripts/conferir_normas.py --peticoes --precedentes "$(ls ~/github/claw_precedentes/dados/exportacoes/canonico_*.jsonl | tail -1)"; uv run python -m exportacao exportar --de todas --lote-de-teste
```

## 7. Limites

- Nenhuma chamada à API, ao modelo local ou à internet na construção.
- **Fora deste brief, para a próxima rodada de conserto:** as 43 petições retidas; L17_053; e cinco petições que citam súmula sem dizer o tribunal: L04_47 (Súmula 52), L06_095 (297), L07_093_v2 (541), L10_037 (262) e L10_044 (247).
- O que o brief não cobre vira pendência no relatório, nunca invenção.
