# Brief 047: proibição de norma inventada

**Data:** 25/12/2026
**Ramo:** `correcoes-antes-do-ensaio`, a partir de `d343fb2`
**Pasta de trabalho:** `~/github/pet_sint_043`
**Entrega:** `scripts/entregar.sh 047`
**Quando:** antes do próximo ensaio

## 1. A regra

Decisão do responsável, de 25/12/2026: **é totalmente proibido súmula ou legislação inventada nas petições sintéticas.**

Para o programa, isso quer dizer:

1. Uma petição só cita norma que está na tabela conferida (`dados/normas/tabela_normas.json`).
2. O que o programa não consegue confirmar **reprova**. Nunca vira só um aviso.
3. A regra vale para todo texto que entra na fábrica: petição, trecho corrigido, exemplo do banco e petição publicada.

"Norma" aqui é lei, código, decreto, medida provisória, resolução, portaria, instrução normativa, emenda, súmula, tema, orientação jurisprudencial, enunciado e número de julgado.

## 2. O que passa hoje

Testado em 25/12/2026 com `citacoes.conferir` e a tabela atual (56 dispositivos):

| Texto | Hoje | Depois deste brief |
|---|---|---|
| Aplica-se a Súmula 9.999 do STJ e o Tema 1.043 do STF. | passa, sem aviso | não passa |
| Incide a Súmula Vinculante 11. | passa, sem aviso | não passa |
| Conforme a OJ 1 da SDI-1 do TST. | passa, sem aviso | não passa |
| Aplica-se o REsp 1.340.553 e a ADI 4.296. | passa, sem aviso | não passa |
| Aplica-se a Lei 99.999/2030. | passa, sem aviso | não passa |
| A Medida Provisória 9.999/2026 determina. | passa, sem aviso | não passa |
| A Resolução 999 do Banco Central obriga. | passa, sem aviso | não passa |
| O Enunciado 999 do FONAJE dispõe. | passa, sem aviso | não passa |
| Conforme jurisprudência pacífica do STJ, o banco responde. | passa, sem aviso | não passa |
| O art. 300, inciso XV, do CPC autoriza. | passa, sem aviso | não passa |
| O art. 6º, XXX, do CDC garante. | passa, sem aviso | não passa |
| Aplica-se o art. 5º da Lei 99.999/2030. | passa, com aviso | não passa |
| Nos termos do art. 12 do Decreto 77.777/2031. | passa, com aviso | não passa |
| O art. 400 da CLT prevê. | passa, com aviso | não passa |
| Conforme o art. 999. | passa, com aviso | não passa |
| O art. 300, § 9º, do CPC autoriza. | não passa | não passa |
| O art. 300 do CPC autoriza. | passa | passa |
| A Lei 9.099/1995 rege o caso. | passa | passa |

Além disso, `ler` para com erro (`ValueError`) em "arts. 855-B a 855-E da CLT", em `_Leitor.grupo`.

**Petições já escritas.** Lidas em 25/12/2026: as 20 da base aprovada (366 citações) e as 12 versões dos ensaios (137 citações). Nenhuma cita norma fora da tabela nem inciso ausente do texto conferido. Há artigos citados sem o nome da lei em 9 petições da base (B01 a B07, B09 e B10) e em 3 versões do primeiro ensaio.

## 3. O que fazer

### a) O leitor de citações (`fabrica/conferencia/citacoes.py`)

1. **Citação não resolvida reprova.** `conferir` devolve `nao_passa` quando há citação não resolvida, com uma divergência por citação: regra `artigo sem o nome da lei, ou de lei fora da tabela`. Os alertas e as perguntas continuam como estão, para não mudar os formatos gravados.
2. **Inciso e alínea são conferidos.** Quando a citação resolvida traz inciso, ele precisa aparecer no `texto_vigente` do dispositivo, no formato `<ROMANO> -` (aceite também `–` e `—`). Quando traz alínea, a letra precisa aparecer como `<letra>)`. Se não aparecer, reprova, com a regra `inciso ou alínea que não está no texto conferido`. O texto cortado com `(...)` não confirma o que foi cortado.
3. **Intervalo com letra.** "arts. 855-B a 855-E" vira 855-B, 855-C, 855-D e 855-E. Intervalo com letra e números diferentes, ou de trás para a frente, vira citação não resolvida. Nenhum texto pode derrubar o leitor.
4. **Função nova, `fora_da_lista(texto, tabela, formas)`.** Acha menção a norma mesmo sem artigo. Devolve o trecho e a posição de cada uma que não seja diploma da tabela. `conferir` usa o resultado e reprova, com a regra `norma fora da tabela`.

As formas ficam num arquivo novo, `dados/normas/formas_de_norma.json`, com estes valores:

| Grupo | Valores | Quando conta |
|---|---|---|
| Atos com número | Lei, Lei Complementar, LC, Lei Delegada, Decreto, Decreto-Lei, Medida Provisória, MP, Emenda Constitucional, EC, Resolução, Portaria, Portaria Conjunta, Instrução Normativa, IN, Provimento, Circular, Deliberação, Norma Regulamentadora, NR | seguido de número, com ou sem "nº", sigla do órgão, ano ou data |
| Códigos e leis pelo nome | CLT, Consolidação das Leis do Trabalho, CPP, Código de Processo Penal, CP, Código Penal, CTN, Código Tributário Nacional, CTB, Código de Trânsito Brasileiro, Código Eleitoral, Código Florestal, Código Comercial, LEP, Lei de Execução Penal, LINDB, LGPD, Lei Geral de Proteção de Dados, ECA, Estatuto da Criança e do Adolescente, Estatuto do Idoso, Estatuto da Pessoa Idosa, Estatuto da Pessoa com Deficiência, Estatuto da Advocacia, Marco Civil da Internet, Lei do Inquilinato, Lei Maria da Penha, Código Brasileiro de Aeronáutica, Convenção de Montreal, Convenção de Varsóvia | sempre |
| Enunciados | Súmula, Súmulas, Súmula Vinculante, SV, Tema, Temas, Tema Repetitivo, Tema de Repercussão Geral, OJ, Orientação Jurisprudencial, Precedente Normativo, Enunciado, IRDR, IAC, PUIL | seguido de número |
| Julgados | REsp, AREsp, EREsp, RE, ARE, HC, RHC, MS, RMS, ADI, ADC, ADO, ADPF, Rcl, RR, AIRR, AgInt, AgRg, EDcl | sigla exatamente nessa grafia, seguida de número |
| Jurisprudência sem fonte | "jurisprudência", "entendimento" ou "precedentes", com "pacífica", "pacífico", "pacificado", "consolidada", "consolidado", "dominante", "firme", "reiterada", "sumulado", ou com "do STJ", "do STF", "do TST" ou o nome do tribunal por extenso | na mesma frase |

Regras da comparação:

- Maiúscula e acento não contam nas palavras. Contam nas siglas.
- "Tema" e "Enunciado" sem número são palavras comuns e passam.
- Ato que é diploma da tabela passa. A comparação é pela espécie e pelo número, sem ponto e sem "nº". O ano, quando escrito, tem de ser o mesmo: "Lei 8.078/1991" reprova.
- Marcadores de elemento e campos entre colchetes ficam fora da leitura.

### b) As portas por onde o texto entra

Duas situações, com efeitos diferentes:

- **Norma fora da lista** (menção fora da tabela, dispositivo fora da tabela, inciso ou alínea ausente): bloqueia em todas as portas.
- **Artigo sem o nome da lei**: reprova só petição nova. Não impede o responsável de aprovar ou corrigir trecho na página, porque 9 petições já aprovadas têm esse caso.

| Porta | O que fazer |
|---|---|
| Petição nova, na base e no ensaio | Já usam `conferir`. Passam a reprovar pelas regras da parte a |
| Trecho corrigido na página de revisão, da base ou do ensaio | Antes de gravar, ler o texto da correção. Com norma fora da lista, a decisão daquele trecho não é gravada e o cartão mostra: "Não gravei: a norma <trecho> não está na lista conferida." As outras decisões são gravadas. Sem mudança de layout |
| Exemplo que entra no banco | Exemplo com norma fora da lista não é gravado, qualquer que seja a origem |
| Exemplo que vai no pedido à IA | O que tiver norma fora da lista fica fora do pedido |
| Publicação | Imediatamente antes de gerar o arquivo final, ler de novo o texto final com a tabela atual. Com qualquer problema, inclusive artigo sem o nome da lei, não publica e diz qual é |
| Cópia com erro plantado | Continua permitida só no teste dos conferentes. Acrescentar teste que prove que ela nunca chega ao banco, a `peticoes_para_aprovar/` nem à publicação |

As petições já aprovadas da base não são reabertas nem mudadas.

### c) O que a IA recebe

A ficha do elemento leva para o pedido normas que não estão na tabela, e a IA pode copiá-las.

1. Nos pedidos à IA, a linha "Fundamento" da ficha sai. O fundamento vem só do trecho da tabela.
2. Em "Consequência da falta ou do erro" e "Erros comuns", sai do pedido a frase que cita norma fora da tabela. Se nada sobrar, sai a linha.
3. Na página de revisão, a ficha continua completa para o responsável.
4. Pedido já gravado não é refeito.

### d) A ficha com súmula cancelada

A ficha I08 do catálogo trata como válida a Súmula 212 do STJ, cancelada pela Primeira Seção em 14/09/2022 (https://scon.stj.jus.br/SCON/sumstj/toc.jsp?livre=%40num%3D212). Em `dados/elementos/catalogo_v7.json`:

- `fundamento`: tirar "Súmula 212 do STJ; ".
- `erros_comuns`: trocar "pedir compensação tributária por liminar, que continua barrada pelo CTN, art. 170-A, e pela Súmula 212 do STJ" por "pedir compensação tributária por liminar sem enfrentar o CTN, art. 170-A, que veda a compensação de tributo discutido em juízo antes do trânsito em julgado".

O documento de referência em `docs/referencias/` não muda. Registrar a correção no arquivo de divergências. Se algum teste comparar os dois, o teste passa a aceitar esta diferença, e só ela.

### e) As instruções à IA

Em `instrucoes/base_redacao.md`, a regra 4 passa a ser:

> 4. É proibido inventar norma. Cite só dispositivos do trecho da tabela recebido, com o artigo, o parágrafo e o inciso que estão nele. Não cite nenhuma outra lei, decreto, resolução, súmula, tema, enunciado ou julgado, nem escreva que a jurisprudência é pacífica. Em toda citação, diga de qual lei é o artigo. Se nenhum dispositivo do trecho sustentar a afirmação, escreva o argumento sem citar norma. Uma única norma fora do trecho reprova a petição.

Em `instrucoes/redacao.md`, a linha "Cite só dispositivos que estão no trecho da tabela..." passa a ser:

> - É proibido inventar norma. Cite só dispositivos que estão no trecho da tabela, com o texto que a tabela traz, e com o artigo, o parágrafo e o inciso que estão nele. Não cite nenhuma outra lei, decreto, resolução, súmula, tema, enunciado ou julgado, nem escreva que a jurisprudência é pacífica. Em toda citação, diga de qual lei é o artigo. Se nenhum dispositivo do trecho sustentar a afirmação, escreva o argumento sem citar norma. Uma única norma fora do trecho reprova a peça.

Em `instrucoes/atualizar_trecho.md`, acrescentar às regras:

> - É proibido inventar norma. Não acrescente lei, artigo, súmula, tema, enunciado ou julgado que não esteja no trecho da tabela recebido.

Em `dados/conferencia/lista_conferencia.json`, a pergunta do item `citacao_fora_da_tabela` passa a ser: "Toda norma citada está na tabela, com artigo, parágrafo, inciso e lei identificados? (o que não se confirma reprova)".

### f) A conferência contra o texto oficial

A tabela e as listas foram preparadas por IA. Falta uma prova que não dependa de IA. Programa novo: `scripts/conferir_normas.py`. Não usa a API nem o modelo local, não muda nenhuma petição e não faz parte da fábrica.

**O que confere**

1. `--tabela`: baixa a página oficial de cada dispositivo de `tabela_normas.json` (campo `fonte`). Cada pedaço de `texto_vigente`, separado nos `(...)`, precisa estar na página.
2. `--lotes <pasta>`: para cada petição com situação `conferida` no `indice.csv`, lê as citações e verifica se o artigo, o parágrafo, o inciso e a alínea existem na página oficial. Os diplomas e os endereços vêm de `normas_conferidas.csv` (separador `;`).
3. `--precedentes <arquivo.jsonl>`: com `--lotes`, verifica cada súmula e tema na exportação do claw_precedentes, pelo `external_id`. Situação aceita: `vigente` ou `alterado`.

**Como lê a página oficial**

- Uma página por vez, com 3 segundos entre elas e cópia guardada, para não baixar de novo no mesmo dia.
- Texto riscado (`<strike>`, `<s>`, `<del>`) é redação antiga e não conta.
- Espaços, quebras de linha e tipo de traço ou de aspas não contam.
- Página que não abre, ou que o programa não consegue dividir em artigos: resultado "não provada". Nunca "confirmada".

**O que entrega**

Um relatório em `saida/normas_oficiais/<data>/relatorio.md`, com quatro listas: **confirmada**, **não existe**, **revogada ou cancelada** e **não provada**. As três últimas trazem as petições que citam a norma. O programa termina com erro quando há item em "não existe" ou em "revogada ou cancelada".

Os testes usam páginas falsas. A sessão de construção **não** roda o programa com a internet: quem roda é o responsável. Pôr os dois comandos em `docs/docs/pendencias_para_o_computador.md`.

## 4. Testes obrigatórios

1. Cada linha da tabela da seção 2, com o resultado da última coluna.
2. "Lei 8.078/1991" reprova. "Lei nº 8.078, de 11 de setembro de 1990" passa.
3. "o tema da causa", "o enunciado da questão" e "a jurisprudência não foi citada" passam.
4. "arts. 855-B a 855-E da CLT" e "arts. 5º a 2º do CPC" não derrubam o leitor e reprovam.
5. Correção na página com "Súmula 9.999 do STJ" não é gravada, e as outras do mesmo envio são.
6. Exemplo com norma fora da lista não entra no banco nem no pedido à IA.
7. Publicação recusa texto final com norma fora da lista, mesmo que a conferência gravada diga "passa".
8. Cópia com erro plantado não chega ao banco, à pasta de aprovação nem à publicação.
9. O pedido à IA não leva a linha "Fundamento", e a página de revisão leva.
10. `conferir_normas.py`: um caso de cada uma das quatro listas, texto riscado e página que não abre.

Antes de entregar, rodar a regra nova sobre `saida/base/b01/aprovadas/` da pasta `~/github/pet_sint`, **só leitura**. O esperado é zero norma fora da lista e zero inciso ausente. Se der outro resultado, parar e relatar, sem mudar a petição nem a regra.

## 5. Limites

- Nenhuma chamada à API nem ao modelo local.
- Não mudar petição, `saida/` nem `peticoes_para_aprovar/`.
- Não mudar o layout da página.
- Não acrescentar súmula nem lei à tabela.
- O que o brief não cobre vira pendência no relatório.

## 6. Documentos

- `docs/ARQUITETURA.md`: a seção de citações passa a dizer que citação não resolvida reprova, com a regra da seção 1.
- Arquivo de divergências com o plano v15: uma linha. O plano (5.2) manda a citação não resolvida ao conferente como alerta. Agora ela reprova, por decisão do responsável em 25/12/2026.
- `docs/PLAN.md`: acrescentar este brief.

## 7. Relatório final

Dizer, em português simples: o que mudou em cada porta, o resultado da leitura das 20 petições da base, quantos testes passam, e os dois comandos que o responsável vai rodar.
