# Brief 050, versão 2: lista de componentes, esqueletos e modelos formais

**Tipo:** feat
**Trilha:** média. Pasta nova `exportacao/`, fora dos arquivos congelados: o ensaio não precisa ser refeito.
**Depende de:** 061, entregue em `485f93c`
**Quando:** pode ser construído durante o ensaio e enquanto a curadoria humana espera
**Ramo e pasta:** `correcoes-antes-do-ensaio`, em `~/github/pet_sint_043`
**Entrega:** `scripts/entregar.sh 050`

**Substitui**, com os briefs 051 e 052 (versão 3), as duas versões do brief 048, que ficam canceladas.

> **O que mudou da versão 1 (31/12/2026):** toda lei sai com o número, pela decisão do responsável de 27/12: nos modelos da seção 3 e nos campos da lista (seção 2). O resto é igual.

## Objetivo

**Decisões do responsável (25/12/2026).**

- O pandora_96 recebe um arquivo com todos os elementos, os esqueletos, os tipos de peça e os modelos formais (proposta 4.1, seções 3.4 e 4).
- A lista é aberta. Elemento, tipo, esqueleto e modelo novos entram pelos dados, sem mudar programa.
- É proibida norma inventada. A lista não entrega norma que não foi confirmada na fonte oficial.

**Estado final.** `uv run python -m exportacao lista` grava `saida/exportacoes/lista_<AAAAMMDD-HHMMSS>/componentes_petition.yaml`. O programa lê `dados/` e `saida/` e só escreve em `saida/exportacoes/`.

## 1. Formato do arquivo

O arquivo é gravado como JSON, que também é YAML válido. Não acrescentar dependência ao `pyproject.toml`: ele é congelado.

```yaml
lista: peticao
versao: "7.1"
elementos:     # codigo, nome, familia, funcao, onde_aparece, fundamento, conteudo, erros_comuns, ordem, formal, variantes
esqueletos:    # id, nome, passos: [{texto, codigo, se_houver}]
tipos_de_peca: # tipo, esqueleto, obrigatorios, da_peca_inteira
modelos:       # id, codigo, quando, geral, tipos, texto, campos
```

| Campo | De onde vem |
|---|---|
| elementos | catálogo em uso mais os aprovados em `saida/elementos/complemento.json` (hoje 213 + 3) |
| `conteudo` | `subelementos` |
| `ordem` | posição no catálogo, de 1 em diante; os do complemento vêm depois |
| `ordem_tipica` | dado extra, com o texto do catálogo |
| `formal` | código no grupo `formal` de `dados/elementos/grupos_de_leitura.json` |
| `variantes` | `dados/elementos/variantes_aprovadas.json`: id, nome, descrição e quando usar |
| `tipo` | o rótulo completo, por `ROTULO_POR_NOME` |
| `obrigatorios`, `da_peca_inteira` | `dados/elementos/mapa_tipos.json` |

**Versão da lista.** É a versão do catálogo, um ponto e um número: `7.1`, `7.2`. O número sobe quando o conteúdo muda. O programa guarda em `saida/exportacoes/versoes_da_lista.json` a versão e o SHA-256 do conteúdo. Conteúdo novo com versão velha é recusado: o comando diz qual é a próxima e só a grava com `--nova-versao`.

## 2. Normas citadas na lista

O campo `fundamento` do catálogo tem normas que ninguém conferiu. A ficha I08, por exemplo, citava a Súmula 212 do STJ, cancelada.

- `scripts/conferir_normas.py` (brief 047) ganha a opção `--lista`, que lê as normas dos campos `funcao`, `onde_aparece`, `fundamento`, `conteudo` e `erros_comuns` de todos os elementos. Grava também `relatorio.json`, com as mesmas quatro listas do relatório em texto e, por norma, o link, a data e o texto oficial.
- O comando `lista` lê o `relatorio.json` mais recente. Campo que cita alguma norma não confirmada sai **vazio**. O elemento ganha `campos_retirados: [fundamento]`, e o relatório do comando diz qual norma faltou confirmar.
- Se o campo retirado for `funcao`, o elemento sai com o nome no lugar dela, porque o pandora_96 exige função.
- Sem `relatorio.json`, todo campo que cita norma sai vazio, com aviso. O comando não falha.
- **Citação completa.** Os textos da lista passam por `fabrica.conferencia.citacao_completa` antes de sair: "CPC" vira "CPC – Lei 13.105/2015". O catálogo não muda. O que o programa não conseguir completar aparece no relatório do comando.
- Os modelos citam três artigos: 14 da Lei 9.099/1995, 319 do CPC e 1.022 do CPC. O comando recusa modelo que cite norma fora de `dados/normas/tabela_normas.json`, salvo se ela estiver confirmada no `relatorio.json`.

## 3. Os 22 modelos

Gravar em `exportacao/dados/modelos_formais.json`. O texto é o da seção 4 da proposta 4.1, com a lei completa, copiado aqui:

| id | Código | Quando | Geral | Tipos |
|---|---|---|---|---|
| `C01-juizado` | C01 | Juizado especial cível | não | inicial, manifestação |
| `C01-vara-civel` | C01 | Vara cível | não | embargos |
| `C01-geral` | C01 | Geral | sim | |
| `C02-processo` | C02 | Toda peça depois da inicial | sim | |
| `C03-autora-inicial` | C03 | Autora, na inicial | não | inicial |
| `C03-re-inicial` | C03 | Ré, na inicial | não | inicial |
| `C03-autora-processo` | C03 | Autora, depois da inicial | não | embargos, manifestação |
| `C03-re-processo` | C03 | Ré, depois da inicial | não | embargos, manifestação |
| `C04-gerais-inicial` | C04 | Poderes gerais, na inicial | não | inicial |
| `C04-especiais-inicial` | C04 | Poderes gerais e especiais, na inicial | não | inicial |
| `C04-gerais-processo` | C04 | Poderes gerais, depois da inicial | não | embargos, manifestação |
| `C04-especiais-processo` | C04 | Poderes gerais e especiais, depois da inicial | não | embargos, manifestação |
| `C05-inicial-juizado` | C05 | Inicial no juizado | não | inicial |
| `C05-embargos` | C05 | Embargos de declaração | não | embargos |
| `C05-manifestacao-ar` | C05 | Manifestação sobre aviso de recebimento | não | manifestação |
| `C05-geral` | C05 | Geral | sim | |
| `C06-inicial` | C06 | Inicial | não | inicial |
| `C06-demais` | C06 | Demais peças | sim | |
| `C07-local-data` | C07 | Todas | sim | |
| `C08-assinatura` | C08 | Todas | sim | |
| `C09-inicial` | C09 | Inicial | não | inicial |
| `C10-intimacao` | C10 | Todas | sim | |

No arquivo, `tipos` leva o rótulo completo: "Petição Inicial em Juizado Especial Cível", "Embargos de Declaração" e "Manifestação sobre Aviso de Recebimento Negativo". `campos` é a lista dos trechos entre colchetes do texto, sem repetir, na ordem.

Textos:

- `C01-juizado`: AO JUÍZO DO [Nº] JUIZADO ESPECIAL CÍVEL DA COMARCA DE [CIDADE/UF]
- `C01-vara-civel`: AO JUÍZO DA [Nº] VARA CÍVEL DA COMARCA DE [CIDADE/UF]
- `C01-geral`: AO [JUÍZO OU TRIBUNAL], [ÓRGÃO JULGADOR], [COMARCA, SEÇÃO OU ESTADO]
- `C02-processo`: Processo nº [NÚMERO DO PROCESSO]: [NOME DA AÇÃO], [PROCEDIMENTO].
- `C03-autora-inicial`: [NOME DA PARTE AUTORA], [QUALIFICAÇÃO DA PARTE AUTORA], inscrito(a) no CPF sob o nº [CPF/CNPJ DA PARTE AUTORA], residente e domiciliado(a) em [ENDEREÇO DA PARTE AUTORA],
- `C03-re-inicial`: em face de [NOME DA PARTE RÉ], [QUALIFICAÇÃO DA PARTE RÉ], inscrita no CNPJ sob o nº [CNPJ DA PARTE RÉ], com sede em [ENDEREÇO DA PARTE RÉ], pelos fatos e fundamentos a seguir expostos.
- `C03-autora-processo`: [NOME DA PARTE AUTORA], já qualificada nos autos da ação que move contra [NOME DA PARTE RÉ], também qualificada,
- `C03-re-processo`: [NOME DA PARTE RÉ], já qualificada nos autos da ação que lhe move [NOME DA PARTE AUTORA], também qualificada,
- `C04-gerais-inicial`: por seu advogado, constituído por procuração com os poderes gerais do foro (doc. [Nº DO DOCUMENTO]),
- `C04-especiais-inicial`: por seu advogado, conforme procuração anexa (doc. [Nº DO DOCUMENTO]), outorgada com os poderes gerais do foro e com os poderes especiais para transigir, desistir, renunciar, receber e dar quitação,
- `C04-gerais-processo`: por seu advogado, constituído por procuração com os poderes gerais do foro, já juntada aos autos,
- `C04-especiais-processo`: por seu advogado, constituído por procuração já juntada aos autos, com os poderes gerais do foro e os poderes especiais para transigir, desistir, renunciar, receber e dar quitação,
- `C05-inicial-juizado`: vem, com fundamento no art. 14 da Lei 9.099/1995 e no art. 319 do Código de Processo Civil – Lei 13.105/2015, propor [NOME DA AÇÃO]
- `C05-embargos`: vem opor EMBARGOS DE DECLARAÇÃO contra [DECISÃO EMBARGADA], com fundamento no art. 1.022, [INCISO], do Código de Processo Civil – Lei 13.105/2015, pelas razões a seguir.
- `C05-manifestacao-ar`: vem, em cumprimento ao despacho que determinou sua manifestação, apresentar MANIFESTAÇÃO SOBRE AVISO DE RECEBIMENTO NEGATIVO, pelas razões a seguir.
- `C05-geral`: vem, com fundamento em [FUNDAMENTO LEGAL], apresentar [NOME DA PEÇA], pelas razões a seguir.
- `C06-inicial`: Termos em que pede a procedência dos pedidos.
- `C06-demais`: Termos em que pede deferimento.
- `C07-local-data`: [LOCAL], [DATA].
- `C08-assinatura`: [NOME DO ADVOGADO] e, na linha de baixo, [OAB/UF Nº]. São duas linhas: gravar com quebra de linha, sem a expressão "e, na linha de baixo,".
- `C09-inicial`: Documentos que acompanham esta inicial: 1. Procuração; 2. [DOCUMENTO DE IDENTIFICAÇÃO DA PARTE]; 3. Comprovante de residência; 4. [DEMAIS DOCUMENTOS, UM POR LINHA].
- `C10-intimacao`: Requer que todas as intimações e publicações relativas a este processo sejam feitas exclusivamente em nome de [NOME DO ADVOGADO], [OAB/UF Nº], sob pena de nulidade.

**Qual modelo vale para cada componente formal.** Função `modelo_do_componente`, usada também pelo brief 052:

| Código | Regra |
|---|---|
| C01 | rito juizado: `C01-juizado`; rito comum: `C01-vara-civel` |
| C03 | parte: a primeira entre `[NOME DA PARTE AUTORA]` e `[NOME DA PARTE RÉ]` no texto; fase: inicial ou depois |
| C04 | variante e fase |
| C05 | tipo da peça |
| C06, C09 | inicial ou demais |
| C02, C07, C08, C10 | o único |

Se nenhum modelo específico couber, vale o geral do código. Se nem ele existir, a função devolve "sem modelo", com o motivo, e nunca escolhe um parecido.

## 4. Os 11 esqueletos

Gravar em `exportacao/dados/esqueletos.json`. Vêm da seção 4 de `docs/referencias/elementos_peticoes_catalogo_v7_2026-12-01.md`. "—" é passo sem código. "(se)" é `se_houver: true`. O texto do passo é o do catálogo. O "parágrafo de abertura" vira três passos: qualificação das partes, representação e nome da peça.

| id | Passos, na ordem |
|---|---|
| `inicial` | endereçamento C01; qualificação C03; representação C04; nome da peça C05; fatos C11; fundamentos C12; tutela provisória C22 (se); pedidos C13; valor da causa C14; provas C15; opção pela audiência C16 (se); gratuidade C19 (se); prioridade C20 (se); segredo C21 (se); fecho C06; local e data C07; assinatura C08; documentos C09 |
| `reclamacao_trabalhista` | endereçamento à vara do trabalho C01; C03; C04; C05; breve exposição dos fatos C11; fundamentos por verba C12; pedidos líquidos, com o valor de cada verba C26; valor da causa C14; gratuidade C19 (se); honorários de sucumbência — (se); assinatura C08; documentos C09 |
| `denuncia_ou_queixa` | endereçamento C01; qualificação do acusado C03; imputação C33; classificação C34; pedido de recebimento e citação —; rol de testemunhas C35; assinatura C08 |
| `resposta_a_acusacao` | endereçamento C01; processo C02; C03; C04; C05; preliminares e nulidades D01; teses de absolvição sumária J14; mérito, se for estratégico antecipar — (se); documentos e justificações —; provas e rol de até 8 testemunhas —; pedidos C13; assinatura C08 |
| `contestacao` | endereçamento C01; processo C02; C03; C04; C05; preliminares D01; convenção de arbitragem D02 (se); impugnação ao valor D10 (se); impugnação à gratuidade D11 (se); prejudiciais D03; impugnação específica dos fatos D04; defesa de mérito D05; impugnação de documentos D06; provas D07; pedidos D08; pedido reconvencional em capítulo próprio D09 (se) |
| `tutela_antecedente` | lide e direito —; perigo —; medida pedida E02; pedido final que virá —; valor da causa C14; declaração de uso do benefício — |
| `cumprimento_e_execucao` | título —; demonstrativo G03; pedido de intimação ou citação —; bens à penhora G09; requerimentos de constrição G10 |
| `defesas_do_executado` | tempestividade —; matérias admitidas —; excesso com valor correto G12; efeito suspensivo com garantia G14 (se) |
| `recurso` | endereçamento C01; cabimento H01; tempestividade H02; preparo H04; depósito H06 (se); legitimidade e interesse H03; repercussão geral H15 (se); relevância H16 (se); transcendência H18 (se); prequestionamento H13 (se); delimitação no agravo de petição H20 (se); impugnação dos fundamentos H07; efeito suspensivo H09 (se); pedido de reforma ou anulação H08 |
| `acao_autonoma` | cabimento e prazo —; legitimidade —; requisito próprio (depósito, prova pré-constituída, cidadania) —; fatos C11; fundamentos C12; liminar — (se); pedidos C13 |
| `peticao_do_dia_a_dia` | endereçamento C01; processo C02; referência ao ato ou despacho K27; pedido objetivo C13; fecho C06 |

**Tipo e esqueleto**, em `exportacao/dados/esqueleto_do_tipo.json`: petição inicial no juizado, `inicial`; embargos de declaração, `recurso`; manifestação sobre aviso de recebimento negativo, `peticao_do_dia_a_dia`. No juizado, a audiência é o elemento C37, e não o C16: a lista mostra C16 como "se houver", e a petição de base traz C37.

## 5. Arquivos-alvo

- `exportacao/__init__.py`, `exportacao/__main__.py`, `exportacao/lista.py`, `exportacao/modelos.py`
- `exportacao/dados/modelos_formais.json`, `esqueletos.json`, `esqueleto_do_tipo.json`
- `scripts/conferir_normas.py` (`--lista` e `relatorio.json`)
- `scripts/verificar.sh` (o mypy inclui `exportacao`, além dos pacotes que já estão lá)
- `testes/test_exportacao_lista.py`, `testes/test_exportacao_modelos.py` e o teste de `conferir_normas.py`
- `docs/ARQUITETURA.md`, `docs/PLAN.md`, `docs/docs/pendencias_para_o_computador.md` e o relatório `docs/docs/doc_050_lista_de_componentes_e_modelos_formais_<data>.md`

## 6. Aceite

1. A lista sai com todos os elementos do catálogo e do complemento. O teste compara com a soma dos dois arquivos, sem número fixo.
2. Elemento, tipo, esqueleto e modelo acrescentados só nos dados de teste aparecem na lista.
3. Código ou id repetido, e referência ao que não existe, são recusados com o motivo.
4. Campo com norma não confirmada sai vazio, e a norma aparece no relatório. Campo com norma confirmada sai inteiro.
5. Conteúdo mudado sem versão nova é recusado.
6. Com petições de teste iguais em forma às da base, cada componente formal recebe um só modelo. Componente sem modelo é relatado, sem escolher outro.
7. O arquivo abre como YAML e como JSON com o mesmo conteúdo. Se o leitor de YAML não estiver instalado, o teste confere só o JSON.
8. Nenhum arquivo congelado muda: `git diff` não toca `fabrica/`, `dados/`, `instrucoes/`, `config/` nem `pyproject.toml`.
9. Nenhum modelo e nenhum campo da lista tem nome de lei sem o número, salvo os do relatório.
10. Gate verde.

## 7. Limites

- Nenhuma chamada à API, ao modelo local nem à internet na construção.
- Nada é escrito em outro repositório.
- `exportacao/` pode importar `fabrica/`. O contrário é proibido.
- Os lotes de `~/github/pet_sint_lotes` ficam fora deste brief.
- O que o brief não cobre vira pendência no relatório.
