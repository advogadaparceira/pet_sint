# Brief 051, versão 2: componentes por posição, parágrafos, classificação e fim dos campos vazios da lista

**Tipo:** feat
**Trilha:** média. Pasta `exportacao/` e `scripts/conferir_normas.py`, fora dos arquivos congelados: o ensaio não precisa ser refeito.
**Depende de:** 050 e 062, entregues em `3e4ac4e`
**Quando:** pode ser construído durante o ensaio e enquanto a curadoria humana espera
**Ramo e pasta:** `correcoes-antes-do-ensaio`, em `~/github/pet_sint_043`
**Entrega:** `scripts/entregar.sh 051`

> **O que mudou da versão 1 (31/12/2026):**
>
> - As petições são lidas por `fabrica.acervo`. O corte e a classificação valem também para os lotes, e não só para a base.
> - O comando ganha a escolha do que classificar, uma amostra para leitura e a previsão de tempo.
> - Parte B, nova: os endereços oficiais das leis que faltavam e a lei nos campos do catálogo que citavam artigo sem ela. O responsável não precisa procurar nada.

## Objetivo

**Decisões do responsável (25/12/2026).** Proposta 4.1, seções 3.2 e 3.3.

- Cada petição sai com os componentes marcados por posição. O texto não muda.
- O pet_sint divide os parágrafos pela regra do pandora_96, dentro de cada componente, e classifica cada um com o modelo local, sem API.

**Decisões de 27 e 31/12/2026.** Toda lei sai com o número. O projeto anda no que não depende da curadoria humana.

**Estado final.**

- Parte A: a montagem dos componentes, a divisão em parágrafos, o arquivo de exemplos dos dois projetos e o comando `uv run python -m exportacao classificar`.
- Parte B: conferidas as normas nas páginas oficiais, a lista para o pandora_96 pode sair sem campo vazio. Hoje sairiam 47 vazios.

# Parte A. Componentes, parágrafos e classificação

## 1. Texto e componentes

A petição lida é a **versão atual**, por `fabrica.acervo.ler`: petições-modelo, lotes e rodadas aprovadas. Os ensaios ficam fora, como no acervo.

1. O texto é o da petição sem os marcadores de elemento, em NFC, com quebra de linha simples e sem espaço nas pontas. Nenhuma outra mudança.
2. As posições contam caracteres desse texto, a partir de zero, com fim exclusivo.
3. O componente vai de um marcador até o seguinte. O título `## ` escrito logo antes do marcador pertence ao componente que ele abre.
4. Cada subtítulo `### ` abre um componente novo, com o mesmo código e variante.
5. Pedaço que só tem título junta-se ao seguinte. Exemplo: "## Do Direito" seguido de "### Do defeito".
6. A linha "DOCUMENTO SINTÉTICO — FICTÍCIO" é um componente do grupo `marca`, sem código, com nome "Marca de documento sintético" e função "Avisar que o documento é fictício". Na base, o acervo entrega o texto sem essa linha: ela volta para o começo, seguida de uma linha em branco, como no arquivo `_marcada.md` da versão.
7. As posições de cada componente não incluem espaço nas pontas. Fora dos componentes só sobra espaço.

**Código e variante.** Os do trecho no acervo, que já aplica o que o responsável atribuiu. Trecho que continua `sem_codigo` fica sem código, e o brief 052 recusa a petição. Hoje são 152 trechos, em 77 petições dos lotes. A classificação dos parágrafos dele acontece do mesmo modo.

**Grupo.** O de `dados/elementos/grupos_de_leitura.json`. Código fora dele: `proprio`.

Petição da rodada não tem marcador. Os componentes dela são os trechos do acervo, com o título `## ` de cada um.

## 2. Parágrafos

Dentro de cada componente, a mesma regra do pandora_96, na mesma ordem:

1. Com duas ou mais linhas que começam por artigo, dividir nelas. Pedaço com menos de 50 caracteres junta-se ao seguinte. Pedaço com mais de 1.500 é dividido nas linhas que começam por "§", se houver duas ou mais, ou pelo item 3.
2. Sem isso, até 800 caracteres é um parágrafo só.
3. Acima, janelas de 800 caracteres, cada uma repetindo os 100 últimos da anterior.
4. Tirar o espaço das pontas e acertar as posições.

Expressões, com MULTILINE nas duas e IGNORECASE na primeira:

- artigo: `^\s*(?:Art\.?|ARTIGO)\s*\d+`
- parágrafo de lei: `^\s*§\s*\d+`

**Referência de leitura:** `~/github/pandora_96/pandora/modules/module_03_segmentation/sub_stage_1_paragraphs/parser.py`, SHA-256 `c4cf9cd9ad1c566d6fe27a760da3d19f7fd9643d2e8eb83e6750aa0f624b3ecc`, conferido em 31/12/2026. Se o arquivo tiver outro SHA-256, parar e relatar. Onde o resumo acima e o programa divergirem, vale o programa, e o relatório diz onde. Reescrever a regra em `exportacao/paragrafos.py`, sem importar o pandora_96.

**Arquivo de exemplos** `exportacao/dados/exemplos_de_corte_v1.json`: `{versao_da_regra: "1", exemplos: [{id, texto, paragrafos: [{inicio, fim}]}]}`. Só textos inventados. Um exemplo, no mínimo, para cada caso:

- texto curto; exatamente 800 e 801 caracteres; duas janelas e três janelas; a última janela menor que 100;
- dois artigos; um só artigo; abertura com menos de 50 caracteres antes do primeiro artigo;
- artigo com mais de 1.500 caracteres com dois "§", com um "§" e sem "§";
- espaço e linha em branco nas pontas; letra acentuada; linha que começa por "Artigo" no meio da frase.

As posições esperadas são escritas a partir da execução do programa do pandora_96, **só leitura**, num ambiente separado. O relatório diz o comando usado. O teste do pet_sint confere o arquivo contra a sua própria regra. O mesmo arquivo é entregue ao pandora_96 para o teste dele.

## 3. Classificação

| Item | Valor |
|---|---|
| Modelo | `gemma4:12b-mlx` |
| Digest | `ded7a27350032202d9e9b2a6071e8aa89959ab156771b5228f30863c741c4970` |
| Janela, temperatura, semente | 8192, 0.0, 20261204 |
| Raciocínio, saída máxima | desligado, 1024 |
| Pedido de área | `m03_class_v002.txt`, SHA-256 `8e9e3912087e5e2eea74859f67b85797ec752620f2a14c85c3939a87449b06d0` |
| Pedido de assunto | `m03_element_v002.txt`, SHA-256 `d58e08b4decdd7bac4764c75e9dd749a00b69317a068c99c183e629a3957a6f2` |

São os valores que o pandora_96 usa para parágrafo, conferidos em 31/12/2026. O `m03_class_v003.txt`, que também existe lá, pede o contexto de uma decisão judicial e não serve para petição.

- Copiar os dois pedidos, sem mudar uma letra, para `exportacao/instrucoes/`. Origem: `~/github/pandora_96/packs/sample/prompts/`. As 46 áreas vão para `exportacao/dados/areas_do_pandora_96.json`, copiadas de `packs/sample/schemas/metadados_all.csv`, linha `legal_category_2`, com a data e o commit. Se a contagem der outro número, copiar as que estiverem lá e relatar.
- Os valores da tabela ficam em `exportacao/config.toml`. `config/config.toml` não muda.
- Preencher `{allowed_domains}` com as áreas e `{paragraph_text}` com o parágrafo inteiro, numa única passada: chaves escritas dentro do parágrafo não são trocadas.
- **Resposta de área:** JSON com `legal_category_2`, `legal_category_3` e `confidence`. A área é comparada sem maiúsculas e sem espaço nas pontas, e gravada como na lista. **Resposta de assunto:** `descriptor` e `confidence`. As confianças vão de 0 a 1.
- Resposta inválida ou área fora da lista: nova tentativa, até três ao todo, e a semente aumenta em um a cada nova tentativa, para a resposta poder mudar. Depois, o parágrafo fica como `falhou`, com o motivo. Nunca recebe um valor de reserva. `--refazer-falhas` tenta de novo só esses.
- **Tipo de documento do parágrafo** (`document_subtype`): o nome curto do tipo, quando ele é um dos tipos da fábrica; nos outros, o nome do tipo em minúsculas, sem acento e com sublinhado no lugar dos espaços. Não usa modelo e não entra na chave: é posto na leitura.
- **O que o brief 052 vai ler:** uma função que, dada uma petição, devolve por parágrafo `inicio`, `fim`, `etiqueta` (`estrutural.document_subtype`, `teorico.legal_category_2`, `teorico.legal_category_3`, `factual.descriptor`) e `confianca` (`area`, `assunto`), ou diz quais parágrafos faltam.

**Cliente do modelo.** Próprio, em `exportacao/`: o `ModeloLocal` da fábrica lê as opções de `config/config.toml`, que é de outro modelo, e grava um arquivo por pedido. O que se aproveita, sem mudança, é `fabrica/comum/porteiro_cliente.py`, com o projeto `pet_sint`:

- sem a vez, ou sem a fila do porteiro, o comando para com a mensagem e não chama o Ollama;
- o digest é conferido antes do primeiro pedido;
- depois de cada parágrafo, o programa pergunta se o porteiro quer a vez de volta. Se quiser, devolve e entra na fila de novo. Se a vez não voltar no prazo, para e diz o comando para continuar;
- Ctrl+C devolve a vez e não perde o que já foi gravado.

**Sem repetição.** O resultado é guardado em `saida/exportacoes/classificacao/paragrafos.jsonl`, só com acréscimo, uma linha por parágrafo. A chave é o SHA-256 do texto do parágrafo, dos dois pedidos, da lista de áreas, do digest e das opções. Parágrafo igual em outra petição usa o resultado já gravado. Linha cortada no fim do arquivo, por queda, é ignorada e refeita.

## 4. O comando

```
uv run python -m exportacao classificar [--de base|lotes|rodadas|todas] [--amostra N] [--so-contar] [--refazer-falhas]
```

- `--de`: o padrão é `base`.
- `--so-contar`: petições, componentes, parágrafos, textos diferentes, quantos já têm resposta, quantos faltam e quantos trechos estão sem código. Não pede a vez.
- `--amostra N`: classifica N parágrafos diferentes, de petições de tipos e áreas variados, sempre os mesmos para o mesmo banco. Grava `saida/exportacoes/classificacao/amostra_<data e hora>.md` com o parágrafo, a petição, a área da ficha, a resposta, as confianças, o tempo por parágrafo e a previsão para o que falta em cada origem. Endereçamento, assinatura e outros formais são no máximo um quinto da amostra. O que ela classifica vale para depois.
- Sem `--amostra`: mostra quantos faltam e, se já houver tempo medido, a previsão; pergunta `Seguir? (s/n)`; e diz o andamento e o tempo que falta a cada 50 parágrafos.

O mesmo comando continua de onde parou.

**Tamanho do trabalho,** medido em 31/12/2026, antes do clique "Levar ao banco" e do conserto dos lotes:

| | Componentes | Parágrafos | Textos diferentes | Perguntas |
|---|---|---|---|---|
| Base, 20 petições | 370 | 494 | 344 | 688 |
| Lotes, 1.486 petições | 25.857 | 26.057 | 14.835 | 29.670 |

O tempo por pergunta não foi medido com este modelo e estes textos: a amostra mede. **Os lotes só devem ser classificados depois do conserto deles** (`conserto tudo`), porque parágrafo mudado é perguntado de novo. As instruções ao responsável dizem isso.

# Parte B. Nenhum campo da lista vazio por falta de dado

O brief 050 deixa vazio o campo que cita norma não confirmada. Com todas as páginas conhecidas confirmando, 47 campos continuariam vazios, por dois motivos: a lei não tem endereço conhecido, ou o catálogo cita o artigo sem dizer a lei. Os dois se resolvem com dados.

## 5. Os endereços

Arquivo novo `exportacao/dados/enderecos_oficiais.json`: lei, endereço e data. `conferir_normas.py --lista` usa a tabela de normas, depois `normas_conferidas.csv` e, por último, este arquivo. As outras opções do programa não mudam.

| Lei | Endereço |
|---|---|
| Lei 4.717/1965 | https://www.planalto.gov.br/ccivil_03/leis/l4717.htm |
| Lei 8.437/1992 | https://www.planalto.gov.br/ccivil_03/leis/l8437.htm |
| Lei 9.494/1997 | https://www.planalto.gov.br/ccivil_03/leis/l9494.htm |
| Lei 9.507/1997 | https://www.planalto.gov.br/ccivil_03/leis/l9507.htm |
| Lei 9.868/1999 | https://www.planalto.gov.br/ccivil_03/leis/l9868.htm |
| Lei 9.882/1999 | https://www.planalto.gov.br/ccivil_03/leis/l9882.htm |
| Lei 12.016/2009 | https://www.planalto.gov.br/ccivil_03/_ato2007-2010/2009/lei/l12016.htm |
| Lei 12.891/2013 | https://www.planalto.gov.br/ccivil_03/_ato2011-2014/2013/lei/l12891.htm |
| Lei 13.300/2016 | https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2016/lei/l13300.htm |
| Lei 13.964/2019 | https://www.planalto.gov.br/ccivil_03/_ato2019-2022/2019/lei/l13964.htm |
| Lei 14.230/2021 | https://www.planalto.gov.br/ccivil_03/_ato2019-2022/2021/lei/l14230.htm |
| Lei 14.843/2024 | https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2024/lei/l14843.htm |
| Lei 15.484/2026 | https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2026/lei/l15484.htm |
| Lei Complementar 64/1990 | https://www.planalto.gov.br/ccivil_03/leis/lcp/lcp64.htm |
| Decreto-Lei 1.002/1969 | https://www.planalto.gov.br/ccivil_03/decreto-lei/del1002.htm |
| Resolução CNJ 65/2008 | https://atos.cnj.jus.br/atos/detalhar/119 |

Cada página do Planalto foi aberta em 31/12/2026, e o título é o da lei. A do CNJ foi achada em busca, e não abriu para leitura automática. Se ela não confirmar, só o fundamento do C02 fica vazio, e o relatório do comando diz por quê. O endereço nunca confirma nada sozinho: a conferência na página, com a espécie, o número e o ano, continua a mesma.

## 6. A lei nos campos do catálogo

Arquivo novo `exportacao/dados/textos_da_lista.json`: elemento, campo, texto que sai e texto que entra. A troca vale **só na lista exportada**. `dados/elementos/catalogo_v7.json` e `saida/elementos/complemento.json` não mudam.

- A troca é feita antes de completar as citações, em `lista` e na leitura das normas a conferir (`normas_da_lista`), por uma função só.
- O texto que sai aparece uma vez no campo. Se não aparecer, porque o catálogo mudou ou o elemento não existe naquele ambiente, a troca não é feita, e o relatório do comando avisa. O comando não falha.
- Mudar este arquivo muda o conteúdo da lista: vale a regra da versão, do brief 050.

| Elemento | Campo | Sai | Entra |
|---|---|---|---|
| C18 | fundamento | `o art. 319 não exige requerimento` | `o art. 319 do CPC não exige requerimento` |
| C18 | erros_comuns | `regra do CPC de 1973 (art. 282, VII)` | `regra do código anterior, que não vale mais` |
| C27 | fundamento | `STF, RE 631.240 (Tema 350)` | `Tema 350 do STF` |
| D10 | conteudo | `critério do art. 292` | `critério do art. 292 do CPC` |
| D10 | erros_comuns | `(forma do CPC de 1973)` | `(era a forma do código anterior)` |
| E02 | erros_comuns | `a declaração do § 5º` | `a declaração do art. 303, § 5º, do CPC` |
| E05 | erros_comuns | `nos incisos I ou IV` | `no art. 311, I ou IV, do CPC` |
| G08 | conteudo | `(art. 6º, III)` | `(art. 6º, III, da Lei 6.830/1980)` |
| G08 | erros_comuns | `art. 2º, § 5º` | `art. 2º, § 5º, da Lei 6.830/1980` |
| G09 | conteudo | `ordem do art. 835` | `ordem do art. 835 do CPC` |
| G27 | conteudo | `matérias do § 1º` | `matérias do art. 884, § 1º, da CLT` |
| H01 | erros_comuns | `art. 1.009, § 1º` | `art. 1.009, § 1º, do CPC` |
| H08 | erros_comuns | `(art. 1.013, § 3º)` | `(art. 1.013, § 3º, do CPC)` |
| H11 | conteudo | `(§ 5º)` | `(art. 1.017, § 5º, do CPC)` |
| H16 | fundamento | `regra de transição no art. 4º` | `regra de transição no art. 4º da Lei 15.484/2026` |
| H17 | onde_aparece | `pela alínea c` | `por divergência (CF, art. 105, III, c)` |
| I02 | conteudo | `(prova nova, § 2º)` | `(prova nova, art. 975, § 2º, do CPC)` |
| I08 | fundamento | ` (declarado constitucional na ADC 4)` (com o espaço da frente) | nada |
| I08 | fundamento | `[conferir o alcance delas depois da ADI 4296]` | `(antes de usar, confira nas decisões do STF o alcance dessas restrições)` |
| I08 | erros_comuns | `(ADI 4296, 2021)` | `em 2021` |
| I17 | conteudo | `(dispensável, § 4º)` | `(dispensável, art. 5º, § 4º, da Lei 7.347/1985)` |
| I19 | fundamento | ` [conferir]` (com o espaço da frente) | nada |
| I20 | conteudo | `(§ 5º, II)` | `(art. 988, § 5º, II, do CPC)` |
| J02 | fundamento | `arts. 322 a 350` | `arts. 322 a 350 do CPP` |
| J14 | conteudo | `(art. 397)` | `(art. 397 do CPP)` |
| J15 | conteudo | `(art. 4º, I a V)` | `(art. 4º, I a V, da Lei 12.850/2013)` |
| J26 | fundamento | `(revogação contestada no STF na ADI 7665)` | `(revogação contestada no STF: antes de usar, confira a situação)` |
| J30 | fundamento | `CPPM, arts. 77 e 78` | `arts. 77 e 78 do Código de Processo Penal Militar – Decreto-Lei 1.002/1969` |
| J30 | conteudo | `(art. 77, parágrafo único)` | `(art. 77, parágrafo único, do Código de Processo Penal Militar – Decreto-Lei 1.002/1969)` |
| J30 | erros_comuns | `verificar o CPPM` | `verificar o Código de Processo Penal Militar – Decreto-Lei 1.002/1969` |
| K03 | conteudo | `(art. 22, XVI)` | `(art. 22, XVI, da Lei Complementar 64/1990)` |
| K08 | fundamento | `; resolução do TSE vigente [conferir]` | nada |
| C37 | fundamento | `Lei 9.099/1995: art. 2º (` | `art. 2º da Lei 9.099/1995 (` |
| C37 | fundamento | `art. 16 (` | `art. 16 da Lei 9.099/1995 (` |
| C37 | fundamento | `arts. 21 e 22 (` | `arts. 21 e 22 da Lei 9.099/1995 (` |
| C37 | fundamento | `art. 51, I (` | `art. 51, I, da Lei 9.099/1995 (` |

O que cada grupo resolve:

- **Artigo sem a lei:** ganha a lei do próprio elemento.
- **Código revogado** (C18 e D10): a lista não cita norma que não vale mais. A lição do campo continua.
- **Decisão que o programa não confere** (C27, I08 e J26): no C27 fica o Tema 350, que a exportação do claw_precedentes tem, e sai o número do recurso. No I08 e no J26 sai o número da ação e fica o aviso.
- **"[conferir]" do próprio catálogo** (I08, I19 e K08): no I19, a conferência na página da lei faz o que o aviso pedia. No K08, sai a menção a uma resolução do TSE sem número. No I08, o recado vira aviso a quem usa.

**Medido em 31/12/2026,** com estas trocas, na cópia dos dados reais: nenhuma citação sem lei, nenhuma norma que o programa não saiba identificar e, com todas confirmadas, nenhum campo vazio.

# Comum

## 7. Arquivos-alvo

- Novos: `exportacao/componentes.py`, `exportacao/paragrafos.py`, `exportacao/classificacao.py`, `exportacao/config.toml`, `exportacao/instrucoes/` (os dois pedidos)
- Novos, em `exportacao/dados/`: `exemplos_de_corte_v1.json`, `areas_do_pandora_96.json`, `enderecos_oficiais.json`, `textos_da_lista.json`
- Alterados: `exportacao/__main__.py`, `exportacao/lista.py`, `scripts/conferir_normas.py`
- Testes: `testes/test_exportacao_componentes.py`, `testes/test_exportacao_paragrafos.py`, `testes/test_exportacao_classificacao.py`, `testes/test_exportacao_lista.py`, `testes/test_conferir_normas.py`
- Documentos: `docs/ARQUITETURA.md`, `docs/PLAN.md`, `docs/docs/pendencias_para_o_computador.md` e o relatório `docs/docs/doc_051_componentes_paragrafos_e_classificacao_<data>.md`
- Em `docs/docs/pendencias_para_o_computador.md`, a pendência dos 15 endereços sai, e a ordem fica: conferir as normas, gerar a lista, classificar a amostra, classificar a base e, depois do conserto, os lotes.

## 8. Aceite

Testes escritos antes do código.

1. Cada componente e cada parágrafo é igual a `texto[inicio:fim]`, com acentos, subtítulos e linhas em branco.
2. Todo caractere que não é espaço está em algum componente e em algum parágrafo. Nenhum parágrafo cruza dois componentes.
3. Todos os exemplos de corte passam.
4. Trecho com código atribuído pelo responsável recebe o código. Trecho `sem_codigo` fica sem código, e os parágrafos dele são classificados.
5. Com modelo falso: área fora da lista, JSON quebrado e confiança 1,2 geram nova tentativa e, na terceira, `falhou`. `--refazer-falhas` pergunta só por eles.
6. Parágrafo repetido, na mesma petição ou em outra, gera um só par de perguntas. Mudança no pedido, no digest, nas opções ou na lista de áreas gera par novo.
7. Sem a vez do porteiro, nenhum pedido sai. Vez pedida de volta no meio: devolve, espera e continua, sem repetir pergunta.
8. Interrupção entre as duas perguntas e no meio da gravação: na volta, nada se perde além do parágrafo em andamento.
9. A amostra é a mesma em duas execuções e respeita o limite de formais.
10. Conferência só de leitura sobre os dados reais: os números da seção 4. Se der outro número, relatar a diferença, sem ajustar a regra. O clique "Levar ao banco", o conserto ou uma correção do responsável, feitos depois de hoje, mudam a conta.
11. As 36 trocas da seção 6 são feitas nos dados reais, e a lista montada como se toda norma estivesse confirmada não tem campo vazio nem citação incompleta. Troca que não acha o texto avisa e não derruba o comando.
12. Os 16 endereços entram na conferência depois dos que já existiam. Página com o título de outra lei não confirma, e página que não abre deixa a norma como não provada.
13. Nenhum arquivo congelado muda: `git diff` não toca `fabrica/`, `dados/`, `instrucoes/`, `config/` nem `pyproject.toml`. Gate verde.

## 9. Limites

- A sessão de construção **não** chama o Ollama, o porteiro, a API nem a internet. Quem roda `conferir_normas.py --lista` e `classificar` é o responsável, e `classificar` só com nenhum ensaio andando.
- `~/github/pet_sint/saida`, `peticoes_para_aprovar/`, `~/github/pet_sint_lotes` e `~/github/pandora_96` são só leitura. A prova é feita em cópia.
- Fora deste brief: a exportação das petições (brief 052) e o código dos 152 trechos sem elemento.
- `exportacao/` pode importar `fabrica/`. O contrário é proibido.
- O que o brief não cobre vira pendência no relatório.
