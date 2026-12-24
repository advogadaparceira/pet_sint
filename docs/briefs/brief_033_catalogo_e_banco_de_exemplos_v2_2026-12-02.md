# Brief 033 — Catálogo de elementos e banco de exemplos na base de petições-modelo

**Versão 2 (02/12/2026).** Substitui a versão 1, que fica guardada. Muda: a primeira rodada tem 10 casos, que o responsável lê e aprova antes do resto (decisão 12); o comando `base` ganha `--reprovar`, para o responsável retirar do banco os exemplos de uma peça que ele reprovar.

- Fase: base de petições-modelo, continuação do brief 032. Aprovação do catálogo de elementos, versão 7, pelo responsável em 02/12/2026. Divergência registrada em "divergencias com o plano v15 2026-12-02 d".
- Objetivo: o comando `base` passa a usar o catálogo de elementos. O Opus recebe as fichas dos elementos do tipo e os exemplos já aprovados do banco, marca cada parte da peça com o código do elemento e decide, para cada exemplo, usar, adaptar ou recusar. Cada parte de peça aprovada entra no banco de exemplos, com histórico.
- Quem executa: o Claude Code, no mesmo ramo `base-032`, **depois** da entrega do brief 032 (commit do 032 já no ramo). Nenhuma chamada à API nem ao modelo local: os testes usam o cliente falso. Quem roda o comando de verdade é o responsável, só depois deste brief (seção "Como o responsável roda", que substitui a do 032).
- Seções a ler:
  - `AGENTS_pet_sint.md` (todo);
  - o brief 032 inteiro e o relatório `docs/docs/doc_032_*.md`;
  - `docs/referencias/elementos_peticoes_catalogo_v7_2026-12-01.md` (copiado por este brief), seções 3, 4, 5, 6 e 10;
  - o código de `fabrica/base.py`, `fabrica/estruturas.py` (`montar`, `em_markdown`), `fabrica/comum/formatos.py` (contratos do 032) e `fabrica/comum/api_claude.py` (`ORDEM_DAS_PARTES`).
- Arquivos que pode criar:
  - `docs/referencias/elementos_peticoes_catalogo_v7_2026-12-01.md`: cópia sem mudança do documento do Project `claude/elementos_peticoes_catalogo_v7_2026-12-01.md`;
  - `fabrica/elementos.py` (catálogo, mapa, marcadores e banco);
  - `dados/elementos/catalogo_v7.json` (gerado pelo comando `elementos --importar`, seção "Importação");
  - `dados/elementos/mapa_tipos.json`, com o conteúdo exato da seção "Dados";
  - `testes/test_elementos.py`;
  - `docs/briefs/brief_033_catalogo_e_banco_de_exemplos_v2_2026-12-02.md` (este brief);
  - `docs/docs/doc_033_catalogo_e_banco_de_exemplos_2026-12-02.md` (o relatório).
- Arquivos que pode alterar, só no que este brief pede (o `--reprovar` também vai em `fabrica/__main__.py`):
  - `fabrica/base.py`, `instrucoes/base_redacao.md`, `instrucoes/base_conferencia.md` e `testes/test_base.py` (todos criados pelo 032);
  - `fabrica/comum/formatos.py`: os contratos novos e os ajustes da seção "Contratos";
  - `fabrica/__main__.py`: o comando `elementos`;
  - `ESTADO_ATUAL_pet_sint.md`, `CONTEXT_pet_sint.md`, `LEIA-ME.md` e `docs/ARQUITETURA.md`.
- Arquivos que não pode tocar:
  - tudo o que o 032 proíbe (a esteira, os arquivos atuais de `instrucoes/` e de `dados/`, `docs/PLANO.md`, `docs/adr/`, `.claude/`, `scripts/`);
  - `fabrica/comum/api_claude.py`;
  - os arquivos de `dados/estruturas/` (a estrutura aprovada continua decidindo títulos e ordem);
  - `dados/base/casos_base.json` e `dados/base/campos_padrao.json`;
  - qualquer outro repositório.
- Teste de aceite (escrito antes do código): `testes/test_elementos.py`, com os testes da seção "Testes", os ajustes de `testes/test_base.py` e o gate inteiro verde.
- Critério de conclusão: cada teste passando, o gate verde, os documentos atualizados e a entrega por `scripts/entregar.sh 033`, no ramo `base-032`, com o pedido de integração dos briefs 032 e 033 para `main`.
- Fora do escopo:
  - a esteira (`avancar` e módulos dela) continua como está: o catálogo entra só no comando `base`;
  - vetores e o `bge-m3`: a busca no banco é pelo código do catálogo. A resposta à proposta de embeddings (versão 4, ramo `coordenacao-embeddings`) previa vetores no brief do banco; ficam para quando o banco tiver volume que justifique, em brief próprio;
  - os erros da seção 7 do catálogo na lista de termos e no banco de erros plantados (cada termo precisa do contexto em que é erro; brief próprio);
  - tipos de peça além dos três do MVP;
  - alterar o catálogo ou o mapa das fontes.
- Depende de: 032.

---

## Decisões do responsável que este brief aplica (02/12/2026)

1. **O catálogo v7 é a fonte do banco de exemplos.** O código do elemento (C01 a K29) é fixo e é a chave do banco. O mapa das fontes não entra no repositório nem no banco.
2. **O banco guarda partes de peça, não peças inteiras.** Cada parte marcada de uma peça aprovada vira um exemplo do elemento.
3. **Ao escrever, o redator busca no banco, reavalia e decide:** usa o exemplo como está, adapta ou recusa, com o motivo. Toda adaptação vira exemplo novo, ligado ao exemplo de origem.
4. **Cada exemplo guarda o histórico:** usos aceitos, adaptações, recusas e erros apontados pela conferência.
5. **O programa confia no banco sem curadoria humana.** A escolha dos exemplos usa o histórico; a leitura humana é opcional.

## Decisões deste brief (tomadas no Project, não pelo executor)

6. **A estrutura aprovada continua decidindo os títulos e a ordem dos blocos.** Onde o esqueleto da seção 4 do catálogo difere (no recurso, o catálogo põe o cabimento antes da tempestividade), vale a estrutura.
7. **Marcadores no texto, não campo duplicado.** O Opus marca as partes com um comentário de Markdown numa linha própria. Repetir o texto num campo separado dobraria o gasto de saída.
8. **O programa reprova só três falhas de marcação, todas objetivas:** código que não existe no catálogo ou não pertence ao tipo; referência a exemplo que não foi oferecido ou de outro código; elemento obrigatório do tipo sem nenhuma parte marcada. O programa não compara título de seção nem bloco (decisão 4 do 032 continua valendo).
9. **Pontos abertos do catálogo ficam fora do banco.** Ficha com a marca [conferir] (hoje: E03, I08, I19 e K08) não pode entrar no mapa de tipos. No recurso especial (H16), o exemplo sempre traz a data do acórdão recorrido, e o tópico de relevância aparece quando o acórdão for publicado depois de 3/9/2026. Nenhum desses elementos é usado pelos três tipos do MVP; a regra fica escrita para quando forem.
10. **Exemplo com dois ou mais erros apontados deixa de ser oferecido.** Continua no banco, com o histórico.
11. **A base roda em ordem (B01 a B20), e o banco é atualizado a cada peça aprovada**, para que as peças seguintes do mesmo tipo já recebam os exemplos das anteriores.
12. **Primeiro, 10 petições para o responsável aprovar** (decisão do responsável, 02/12/2026). A primeira rodada roda só estes 10 casos: B01, B03, B05, B07 e B09 (uma petição inicial por matéria), B11, B13 e B16 (embargos: omissão, contradição e embargos do réu) e B17 e B20 (aviso de recebimento negativo). O responsável lê as aprovadas pela conferência; a que ele reprovar tem os exemplos retirados do banco pelo `--reprovar`. Os outros 10 casos só rodam depois da leitura dele. A aprovação do responsável não precisa ser registrada: o banco confia no que está nele (decisão 5), salvo o que ele reprovar.

Estimativa de gasto (conta do autor, não medida): as fichas e os exemplos acrescentam cerca de 8 mil tokens de entrada por pedido; de US$ 0,05 a 0,10 a mais por caso. Os 20 casos passam a custar de US$ 11 a 17. O controle de gasto continua impedindo passar de US$ 100 no mês.

---

## Importação do catálogo

1. Copie o documento do Project `claude/elementos_peticoes_catalogo_v7_2026-12-01.md`, sem mudança, para `docs/referencias/elementos_peticoes_catalogo_v7_2026-12-01.md`.
2. `fabrica/elementos.py` tem a função `ler_catalogo(texto_md) -> CatalogoElementos`, que lê só a seção 6 ("Fichas dos elementos"):
   - cada ficha começa numa linha `**<CÓDIGO>. <Nome>** · nível <n> · <Presença> · peso <PESO>`; os campos são separados por ` · `;
   - as linhas seguintes, `- <Campo>: <valor>`, até a próxima ficha ou o próximo título, dão os campos `Função`, `Onde aparece`, `Fundamento`, `Subelementos`, `Consequência da falta ou do erro`, `Erros comuns`, `Ordem típica` e `Fontes que o trazem`;
   - a família é a letra do código; `conferir` é verdadeiro quando o texto da ficha contém `[conferir]`.
3. O comando `python -m fabrica elementos --importar docs/referencias/elementos_peticoes_catalogo_v7_2026-12-01.md` grava `dados/elementos/catalogo_v7.json`. Rode-o uma vez e entregue o JSON junto.
4. A importação recusa (erro, sem gravar) se: o total não for 213; algum campo faltar; houver código repetido; os totais por família não forem C 36, D 25, E 22, G 27, H 22, I 22, J 30, K 29; ou os pesos não somarem ALTO 128, MÉDIO 72 e BAIXO 13.

## Contratos (em `fabrica/comum/formatos.py`)

Todos com `extra="forbid"` e modo estrito, como os demais.

- **`ElementoCatalogo`**: `codigo` (padrão `^[CDEGHIJK]\d{2}$`), `nome`, `familia` (uma letra), `nivel` (1 a 4), `presenca` (texto), `peso` (`ALTO`, `MEDIO` ou `BAIXO`; o `MÉDIO` do catálogo é gravado sem acento), `funcao`, `onde_aparece`, `fundamento`, `subelementos`, `consequencia`, `erros_comuns`, `ordem_tipica`, `fontes`, `conferir` (bool).
- **`CatalogoElementos`**: `{versao: "7", elementos: list[ElementoCatalogo]}`.
- **`MapaTipo`**: `tipo` (os três nomes curtos), `blocos` (dicionário nome do bloco → lista de códigos ou `"sem_codigo"`), `obrigatorios` (lista de códigos), `peca_inteira` (lista de códigos).
- **`MapaTipos`**: `{versao_catalogo: "7", tipos: list[MapaTipo]}`.
- **`ExemploElemento`**: `id` (`<codigo>_<rodada>_<caso>_<n>`, com `n` a posição da parte na peça, começando em 1), `codigo` (código ou `"sem_codigo"`), `tipo`, `materia`, `tese`, `polo`, `bloco_titulo` (o título `##` sob o qual a parte apareceu, como escrito), `texto`, `rodada`, `caso`, `versao_aprovada`, `pai` (id do exemplo adaptado ou `null`), `versao_catalogo` (`"7"`), `criado_em`.
- **`EventoExemplo`**: `exemplo` (id), `evento` (`criado`, `usado`, `adaptado`, `recusado`, `erro_apontado` ou `reprovado_pelo_responsavel`), `rodada`, `caso`, `versao`, `motivo` (texto, vazio quando não houver), `novo_exemplo` (id ou `null`), `item` (nome do item da conferência ou `null`), `quando`.
- **`RespostaBase`** (do 032) ganha `recusas: list[{exemplo: str, motivo: str}]`.
- **`ItemBase`** (do 032) ganha o valor `elementos`.
- **`FichaEscolha`** (do 032) ganha `elementos: list[str]` (códigos presentes na peça, na ordem da primeira aparição, sem repetir; `sem_codigo` não entra) e `versao_catalogo: "7"`.

## Dados (conteúdo exato)

**`dados/elementos/mapa_tipos.json`:**

```json
{
  "versao_catalogo": "7",
  "tipos": [
    {
      "tipo": "peticao_inicial_jec",
      "blocos": {
        "enderecamento": ["C01"],
        "qualificacao": ["C03", "C04", "C05", "C10"],
        "fatos": ["C11"],
        "tentativa_previa": ["sem_codigo"],
        "fundamentos": ["C12", "C24"],
        "tutela_urgencia": ["E01", "C22"],
        "pedidos": ["C13", "C19"],
        "provas": ["C15", "C09"],
        "audiencia_conciliacao": ["sem_codigo"],
        "valor_causa": ["C14"],
        "fecho": ["C06", "C07", "C08", "C09"]
      },
      "obrigatorios": ["C01", "C03", "C04", "C11", "C12", "C13", "C14", "C15", "C08"],
      "peca_inteira": ["C25", "C17"]
    },
    {
      "tipo": "embargos_declaracao",
      "blocos": {
        "enderecamento": ["C01"],
        "identificacao": ["C02", "C03", "C04", "C05", "C10"],
        "tempestividade": ["H02"],
        "cabimento": ["H01", "H03"],
        "vicio": ["H12"],
        "razoes": ["H12"],
        "efeito_modificativo": ["H08"],
        "pedidos": ["H08"],
        "fecho": ["C06", "C07", "C08"]
      },
      "obrigatorios": ["C01", "C02", "C03", "C04", "H02", "H01", "H03", "H12", "H08", "C08"],
      "peca_inteira": []
    },
    {
      "tipo": "manifestacao_ar_negativo",
      "blocos": {
        "enderecamento": ["C01"],
        "identificacao": ["C02", "C03", "C04", "C05", "C10"],
        "exposicao": ["K27"],
        "novo_endereco": ["sem_codigo"],
        "pedidos": ["K27"],
        "fecho": ["C06", "C07", "C08"]
      },
      "obrigatorios": ["C01", "C02", "C03", "C04", "K27", "C08"],
      "peca_inteira": []
    }
  ]
}
```

Notas para o executor (não vão no arquivo): o bloco de audiência de conciliação da inicial do juizado fica `sem_codigo` porque a ficha C16 é só do procedimento comum; C25 (inicial do juizado) e C17 (documentos indispensáveis) valem para a peça inteira e não marcam parágrafo; nos embargos não há preparo (o bloco foi retirado na estrutura aprovada).

## Marcadores (em `fabrica/elementos.py`)

- Forma, numa linha própria, sem nada antes ou depois na linha:
  - `<!-- elemento: C11 -->`;
  - `<!-- elemento: C11 | base: C11_b01_B03_4 -->`, quando a parte usa ou adapta um exemplo oferecido;
  - `<!-- elemento: sem_codigo -->`, só nos blocos que o mapa aceita assim.
- Uma parte vai do marcador até o próximo marcador ou o próximo título `##`, o que vier antes, sem as linhas em branco das pontas. O título `##` não faz parte da parte; ele vai em `bloco_titulo`.
- `ler_marcadores(peticao) -> list[Parte]` devolve as partes em ordem; `sem_marcadores(peticao) -> str` devolve o texto sem as linhas de marcador (as demais linhas ficam idênticas).
- **Divergências de marcação** (`conferir_marcadores(partes, mapa_tipo, oferecidos) -> list[str]`), cada uma com uma frase que vai no motivo da refação:
  - código fora do catálogo;
  - código fora da união dos blocos do tipo no mapa (`sem_codigo` conta como fora se o tipo não tem bloco que o aceite);
  - `base` que não foi oferecida no pedido, ou que é de outro código;
  - código obrigatório do tipo sem nenhuma parte.
- Texto antes do primeiro marcador que não seja título `##` nem linha em branco também é divergência ("texto sem marcador").

## Banco de exemplos (em `fabrica/elementos.py`)

- Pasta `saida/banco_exemplos/`, fora do git, comum a todas as rodadas:
  - `exemplos/<codigo>/<id>.json`, um arquivo por exemplo, no formato `ExemploElemento`, gravado uma vez e nunca reescrito;
  - `eventos.jsonl`, só acrescentado, uma linha `EventoExemplo` por evento.
- O histórico de um exemplo é a contagem dos eventos dele: `usos_aceitos` = `usado` + `adaptado`; `recusas`; `erros_apontados`.
- **Escolha dos exemplos oferecidos** (`escolher(tipo, materia, mapa_tipo) -> dict[codigo, list[ExemploElemento]]`), para cada código da união dos blocos do tipo (sem `sem_codigo`):
  - só exemplos do mesmo `tipo` e do mesmo `codigo`, com menos de 2 erros apontados e sem o evento `reprovado_pelo_responsavel`;
  - ordem: mesma matéria primeiro; depois mais usos aceitos; depois menos erros apontados; depois `id` em ordem alfabética;
  - no máximo 2 por código.
- **Texto do banco para o pedido** (`banco_em_markdown`): título `## Exemplos do banco`; para cada código com exemplo, `### <código> — <nome>` e, para cada exemplo, `#### <id>` com uma linha `matéria: …; tese: …; usos aceitos: N; erros apontados: M` e o texto. Se não houver nenhum: `## Exemplos do banco` e a linha `Nenhum exemplo aprovado ainda para este tipo.`
- **Fichas para o pedido** (`fichas_em_markdown(tipo)`): título `## Elementos do catálogo (versão 7)`; a tabela bloco → códigos do mapa; a lista dos obrigatórios; para cada código da união dos blocos e da `peca_inteira`, `### <código> — <nome>` com nível, presença, peso e os campos Função, Fundamento, Subelementos, Consequência da falta ou do erro, Erros comuns e Ordem típica; os de `peca_inteira` vêm sob `## Elementos que valem para a peça inteira (não marcar)`.

## Mudanças no comando `base` (em `fabrica/base.py`)

O resto do comando segue o 032 como está.

1. **Redação.** As partes do pedido passam a ser:
   - `instrucoes`: o novo texto de `instrucoes/base_redacao.md`;
   - `estrutura`: a do 032 (estrutura montada e campos padrão) seguida de `fichas_em_markdown(tipo)`;
   - `trecho`, `ficha` e `motivo`: como no 032;
   - `conteudo`: `banco_em_markdown`, com os exemplos escolhidos no momento do primeiro pedido do caso. Os ids oferecidos ficam gravados junto do pedido, em `<id>_v<k>_oferecidos.json`, e a versão 2 recebe os mesmos.
2. **Programa.** Antes das regras do 032:
   - `conferir_marcadores` sobre a `peticao`; cada divergência entra no resultado do programa;
   - as regras do 032 (campos padrão, citações e termos) rodam sobre `sem_marcadores(peticao)`.
3. **Conferência.** A `estrutura` do pedido traz, além do que o 032 manda, `fichas_em_markdown(tipo)`. O `conteudo` é a `RespostaBase` inteira, com os marcadores. O item `elementos` é pedido em todos os casos.
4. **Decisão.** Como no 032. Na reprovação, além do motivo:
   - para cada item `nao_passa`, se o trecho do item (sem espaços repetidos) estiver dentro de uma parte que tem `base`, grava o evento `erro_apontado` no exemplo da base, com o item e o trecho no motivo.
5. **Gravação da aprovada:**
   - `aprovadas/<id>.md`: a marca `DOCUMENTO SINTÉTICO — FICTÍCIO`, uma linha em branco e `sem_marcadores(peticao)`;
   - `aprovadas/<id>_marcada.md`: a mesma marca, uma linha em branco e a `peticao` com os marcadores, sem mudança;
   - `aprovadas/<id>_ficha_escolha.json`, com os campos novos.
6. **Banco, logo depois da gravação da aprovada e antes do caso seguinte:**
   - parte sem `base` → exemplo novo, evento `criado`;
   - parte com `base` e texto igual ao do exemplo (comparado sem espaços repetidos e sem as linhas em branco das pontas) → nenhum exemplo novo, evento `usado` no exemplo da base;
   - parte com `base` e texto diferente → exemplo novo com `pai` = base, evento `criado` no novo e evento `adaptado` na base, com `novo_exemplo`;
   - cada item de `recusas` → evento `recusado`, com o motivo;
   - exemplo oferecido que não aparece em nenhuma `base` nem em `recusas` → evento `recusado`, motivo `não usado, sem motivo`;
   - `recusas` com id que não foi oferecido é ignorado e registrado no relatório (não reprova).
   - Peça descartada não grava nada no banco, salvo os eventos `erro_apontado` do passo 4.
   - Na retomada, o caso que já tem `aprovadas/<id>.md` não grava eventos de novo.
7. **Relatório.** O `relatorio.md` do 032 ganha a seção "Banco de exemplos", com: exemplos criados, usados, adaptados e recusados na rodada; erros apontados; para cada tipo, os códigos obrigatórios que ainda não têm exemplo; o número de partes `sem_codigo` (candidatas a fichas novas do catálogo); e as recusas com id não oferecido.

## Reprovação pelo responsável (em `fabrica/base.py` e `fabrica/__main__.py`)

```
python -m fabrica base --rodada bNN --reprovar B03 --motivo "texto do motivo"
```

- Não chama a API. `--reprovar` exige `--motivo` não vazio e um caso com `aprovadas/<id>.md` na rodada; senão, erro sem gravar nada.
- Grava o evento `reprovado_pelo_responsavel`, com o motivo, em cada exemplo criado por aquela peça (os de `rodada` e `caso` iguais) e em cada exemplo que ela usou sem mudança (os das partes com `base` e texto igual).
- Grava `aprovadas/<id>_reprovada_pelo_responsavel.md`, com a data e o motivo. Os arquivos da peça continuam onde estão.
- Repetir o comando para o mesmo caso não grava eventos de novo.
- O `relatorio.md`, ao ser refeito, lista as peças reprovadas pelo responsável, com o motivo.

## Comando `elementos` (em `fabrica/__main__.py`)

```
python -m fabrica elementos --importar <caminho do catálogo .md>
```

Grava `dados/elementos/catalogo_v7.json` (seção "Importação"). Sem `--importar`, mostra a ajuda.

---

## Instruções (texto exato dos arquivos)

**`instrucoes/base_redacao.md`** (substitui o texto do 032):

```
# Redação de petição-modelo

Você escreve uma petição-modelo do direito brasileiro, a partir do caso recebido. É um modelo: quem for usá-lo troca os campos padrão e os fatos de exemplo pelos do caso concreto e aproveita a tese, os fundamentos e os pedidos.

Regras:

1. Todo dado de identificação é campo padrão, em maiúsculas entre colchetes, da lista recebida. Nunca escreva nome de pessoa ou empresa, CPF, CNPJ, número de processo, endereço, CEP, telefone, e-mail, número de OAB, cidade, comarca, juízo determinado ou data completa. Data de fato: [DATA DE <FATO EM MAIÚSCULAS>]. Lei: só número e ano, como "Lei 9.099/1995".
2. Fatos de exemplo concretos e coerentes com a tese: valores em reais, durações, quantidades e a sequência do que aconteceu, como no caso recebido.
3. A tese do caso é o centro da peça. Desenvolva-a com argumento próprio, ligado aos fatos. Cada pedido tem fundamento de fato e de direito.
4. Cite só dispositivos do trecho da tabela recebido. Não cite jurisprudência nem súmula. O fundamento das fichas do catálogo orienta o raciocínio, mas não autoriza citar dispositivo fora do trecho.
5. Siga a estrutura recebida: os títulos de seção (##) na ordem dada.
6. Português jurídico claro, sem fórmulas vazias.
7. Se houver motivo de reprovação anterior, corrija cada ponto dele.

Elementos do catálogo:

8. Cada parte da peça cumpre a função de um elemento do catálogo recebido e contém os subelementos que o caso exige. Evite os erros comuns da ficha.
9. Marque cada parte numa linha própria, logo antes do texto dela: <!-- elemento: CÓDIGO -->. Use só os códigos da tabela de blocos recebida. Todo código da lista de obrigatórios aparece ao menos uma vez. Onde a tabela diz sem_codigo, marque <!-- elemento: sem_codigo -->. Não marque os elementos que valem para a peça inteira. Não escreva texto antes do primeiro marcador, salvo títulos de seção.
10. Exemplos do banco: para cada exemplo recebido, decida.
   - Usar como está: copie o texto sem mudança e marque <!-- elemento: CÓDIGO | base: ID -->.
   - Adaptar: reescreva o que o caso exige e marque da mesma forma, com o id do exemplo de origem.
   - Recusar: não use, e ponha o id e o motivo em recusas. Recuse o exemplo que não serve ao caso, que tem erro jurídico ou que deixaria a peça genérica.
   Use ou adapte só o que melhora a peça. Os fatos de exemplo vêm sempre do caso recebido, nunca do exemplo.

Responda no formato pedido:
- peticao: a petição inteira, em Markdown, com os marcadores;
- quando_usar: uma ou duas frases sobre a situação em que este modelo serve;
- quando_nao_usar: uma ou duas frases sobre situações parecidas em que ele não serve;
- fatos_a_substituir: a lista dos fatos de exemplo que precisam ser trocados pelos do caso concreto;
- pedidos: a lista dos pedidos feitos;
- recusas: os exemplos recusados, cada um com o id e o motivo (lista vazia se não houver).
```

**`instrucoes/base_conferencia.md`**: o texto do 032, com duas mudanças:

1. Depois da primeira frase do segundo parágrafo, acrescente: `As linhas <!-- elemento: ... --> também são intencionais: marcam a parte da peça que cumpre cada elemento do catálogo recebido.`
2. Na lista de itens, depois de `descricao_de_uso`, acrescente a linha:

```
- elementos: cada parte marcada cumpre a função da ficha do elemento, contém os subelementos que o caso exige e não comete um dos erros comuns da ficha?
```

---

## Testes

**`testes/test_elementos.py`** (cliente falso da API e pasta temporária):

1. `test_importacao_do_catalogo`: lê a cópia em `docs/referencias/`; 213 elementos; totais por família e por peso da seção "Importação"; o JSON gravado é igual ao que a leitura do `.md` produz.
2. `test_importacao_recusa_catalogo_incompleto`: sem uma ficha, ou com um campo faltando, a importação dá erro e não grava.
3. `test_conferir_marcado`: `conferir` é verdadeiro exatamente em E03, I08, I19 e K08.
4. `test_mapa_valido`: os três tipos; todo código existe no catálogo; nenhum tem `conferir`; obrigatórios contidos na união dos blocos; `peca_inteira` fora dos blocos; os nomes dos blocos existem na estrutura montada do tipo.
5. `test_fichas_em_markdown_do_tipo`: traz cada código da união e da `peca_inteira` do tipo e nenhum outro código.
6. `test_marcadores_lidos`: partes, códigos, `base` e `bloco_titulo` corretos; `sem_marcadores` só tira as linhas de marcador.
7. `test_marcacao_invalida_reprova`: código inexistente; código de outro tipo; `sem_codigo` em tipo que o aceita só em outro bloco não reprova (o programa não confere bloco), mas em tipo sem bloco `sem_codigo` reprova; `base` não oferecida; `base` de outro código; texto antes do primeiro marcador. Cada caso gera uma divergência com a frase própria.
8. `test_obrigatorio_ausente_reprova`.
9. `test_regras_do_032_rodam_sem_marcadores`: um marcador não gera achado de campo padrão nem de citação.
10. `test_aprovada_grava_limpa_e_marcada`.
11. `test_banco_cria_exemplo_por_parte`: ids, campos e evento `criado`.
12. `test_usado_sem_mudanca_nao_cria_exemplo`.
13. `test_adaptado_cria_filho_com_pai`.
14. `test_recusa_e_nao_usado_viram_recusado`.
15. `test_erro_apontado_na_reprovacao`.
16. `test_reprovada_e_descartada_nao_entram_no_banco`.
17. `test_escolha_ordem_e_limite`: mesmo tipo e código; matéria; usos; erros; no máximo 2; exemplo com 2 erros apontados não é oferecido.
18. `test_segundo_caso_recebe_exemplos_do_primeiro`: rodando B01 e B02, o pedido de B02 traz no `conteudo` o exemplo aprovado de B01.
19. `test_banco_so_acrescenta`: arquivos de exemplo nunca são reescritos; `eventos.jsonl` só cresce; a retomada não repete eventos.
20. `test_relatorio_secao_banco`.
21. `test_reprovar_retira_do_banco`: depois de `--reprovar`, os exemplos daquela peça (criados e usados sem mudança) não são mais oferecidos; o motivo fica no evento e no arquivo da peça.
22. `test_reprovar_exige_motivo_e_peca_aprovada`.
23. `test_reprovar_nao_chama_a_api_e_nao_repete`.

**Ajustes em `testes/test_base.py`** (do 032):
- teste 2: `aprovadas/<id>.md` traz o texto sem marcadores; o texto com marcadores fica em `aprovadas/<id>_marcada.md`; a `FichaEscolha` traz `elementos` e `versao_catalogo`;
- as respostas falsas passam a ter marcadores válidos e `recusas`;
- teste 8: a lista de itens pedidos inclui `elementos`.

---

## Documentos

- **`docs/ARQUITETURA.md`**, versão 13, com uma linha no topo: "Versão 13 (2026-12-02, brief 033): catálogo de elementos v7 em `dados/elementos/` e banco de exemplos de elementos em `saida/banco_exemplos/`, usados só pelo comando `base`." Acrescente à seção do comando `base` os passos novos deste brief e uma seção curta sobre o banco (pastas, formato, escolha e histórico).
- **`ESTADO_ATUAL_pet_sint.md`**, versão 3: as decisões 1 a 12 deste brief na seção 5; o catálogo v7 aprovado em 02/12/2026; o brief 033 entregue.
- **`CONTEXT_pet_sint.md`**: a linha do 033, e uma nota de que a previsão de vetores no banco (resposta de embeddings, versão 4) foi adiada por este brief.
- **`LEIA-ME.md`**: o comando `elementos`, em uma linha, e a pasta `saida/banco_exemplos/`.

## Como o responsável roda (vai no relatório, em linguagem simples; substitui a seção do 032)

No Terminal do Mac, depois que o ramo `base-032`, com os briefs 032 e 033, estiver integrado em `main`:

```
cd ~/github/pet_sint
git pull
uv sync
python -m fabrica base --rodada b01 --casos B01,B03,B11
```

- `cd` entra na pasta do projeto.
- `git pull` traz o código novo do GitHub.
- `uv sync` atualiza o ambiente do Python.
- A última linha escreve e confere três casos, como teste: duas petições iniciais (a segunda já recebe os exemplos da primeira) e um embargo. Custo esperado: cerca de US$ 1,50.

Se os três saírem bem, completa as 10 petições para leitura (os já feitos não são refeitos):

```
python -m fabrica base --rodada b01 --casos B01,B03,B05,B07,B09,B11,B13,B16,B17,B20
```

O resultado fica em `saida/base/b01/`: as petições aprovadas em `aprovadas/` (uma versão limpa, para ler, e uma com as marcas dos elementos) e o resumo em `relatorio.md`, com a seção do banco. As partes aprovadas ficam em `saida/banco_exemplos/`. Custo esperado das 10: de US$ 6 a 9.

Leia as versões limpas. Para cada uma que o senhor reprovar:

```
python -m fabrica base --rodada b01 --reprovar B05 --motivo "o que está errado"
```

Isso tira do banco as partes daquela petição, para que as próximas não as copiem. Não gasta crédito.

Depois da leitura, roda os outros 10 casos:

```
python -m fabrica base --rodada b01
```

## Entrega

- O relatório segue o AGENTS §9 e traz, além disso: quantos testes o gate tem; a seção "Como o responsável roda".
- No manifesto entram todos os arquivos criados e alterados, inclusive `dados/elementos/catalogo_v7.json` e a cópia do catálogo em `docs/referencias/`.
- A entrega é por `scripts/entregar.sh 033`, no ramo `base-032`, com o pedido de integração dos briefs 032 e 033 para `main`.

## Recomendação de execução

Sonnet 5.5: módulo fechado, com contratos, dados, instruções e testes escritos no brief. Executar logo depois do 032, na mesma sessão se possível.
