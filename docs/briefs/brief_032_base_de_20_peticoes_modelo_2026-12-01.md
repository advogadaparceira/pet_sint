# Brief 032 — Base de 20 petições-modelo escritas pelo Opus

- Fase: nova fase, fora da fila original do PLANO: base de petições-modelo, aprovada pelo responsável em 01/12/2026. O brief 031, escrito no Project em 01/12/2026, **não é executado**: a estratégia aprovada o substitui. O número 031 fica usado, para a sequência não se repetir.
- Objetivo: um comando simples, separado da esteira, que escreve 20 petições-modelo com o Opus, confere cada uma com o Opus numa chamada separada, refaz uma vez a reprovada e grava as aprovadas com a ficha de escolha.
- Quem executa: o Claude Code, em qualquer máquina com Python 3.12, num ramo novo `base-032`, criado a partir de `main` (commit `e049cfa` ou posterior). Nenhuma chamada à API nem ao modelo local: os testes usam o cliente falso. Quem roda o comando de verdade é o responsável (seção "Como o responsável roda").
- Seções a ler:
  - `AGENTS_pet_sint.md` (todo);
  - `ESTADO_ATUAL_pet_sint.md`, seções 5 e 6, e as armadilhas de `api_claude.py` e `instrucoes/`;
  - ARQUITETURA §7 e §7.1 (cliente da API e gasto);
  - o código de `fabrica/comum/api_claude.py`, `fabrica/comum/gasto.py`, `fabrica/estruturas.py` (`montar`, `em_markdown`, `trecho_da_tabela`), `fabrica/conferencia/citacoes.py` (`conferir`) e `fabrica/conferencia/regras.py` (`termos_inequivocos`).
- Arquivos que pode criar:
  - `fabrica/base.py`;
  - `instrucoes/base_redacao.md` e `instrucoes/base_conferencia.md`, com o texto exato da seção "Instruções";
  - `dados/base/casos_base.json` e `dados/base/campos_padrao.json`, com o conteúdo exato da seção "Dados";
  - `testes/test_base.py`;
  - `docs/briefs/brief_032_base_de_20_peticoes_modelo_2026-12-01.md` (este brief);
  - `docs/docs/doc_032_base_de_20_peticoes_modelo_2026-12-01.md` (o relatório).
- Arquivos que pode alterar, só no que este brief pede:
  - `fabrica/comum/formatos.py`: os contratos novos (seção "Contratos");
  - `fabrica/__main__.py`: o comando `base`;
  - `config/config.toml`: as duas tarefas novas;
  - `testes/apoio_config.py`: as duas tarefas novas;
  - `ESTADO_ATUAL_pet_sint.md`, `CONTEXT_pet_sint.md`, `LEIA-ME.md` e `docs/ARQUITETURA.md`.
- Arquivos que não pode tocar:
  - a esteira: `fabrica/estado.py`, `fabrica/fichas.py`, `fabrica/redacao.py`, `fabrica/conferencia/` (só leitura e importação), `fabrica/erros_plantados.py`, `fabrica/teste_conferentes.py`, `fabrica/revisao.py`, `fabrica/publicacao.py` e `fabrica/relatorios.py`;
  - os arquivos atuais de `instrucoes/` e de `dados/`;
  - `docs/PLANO.md`, `docs/adr/`, `.claude/` e `scripts/`;
  - qualquer outro repositório.
- Teste de aceite (escrito antes do código): `testes/test_base.py`, com os testes da seção "Testes", e o gate inteiro verde.
- Critério de conclusão: cada teste da seção "Testes" passando, o gate verde, os documentos atualizados e a entrega por `scripts/entregar.sh 032`.
- Fora do escopo:
  - rodar o comando com a API (é o responsável quem roda);
  - segunda opinião do modelo local, exportação em Word e banco de elementos;
  - o teste que compara a base com a esteira (próximo brief);
  - mudar a esteira;
  - integrar o ramo em `main`.
- Depende de: 030.

---

## Decisões do responsável que este brief aplica (01/12/2026)

1. **Petição sintética é peça-modelo.** Um agente de IA recebe o caso do usuário, escolhe na base a petição-modelo mais próxima e a adapta. O valor está nos fatos de exemplo, na tese, nos fundamentos e nos pedidos.
2. **Todo dado de identificação é campo padrão**, em maiúsculas entre colchetes:
   - nomes e qualificação das partes;
   - CPF, CNPJ e endereço;
   - cidade, comarca e juízo;
   - número do processo;
   - datas e local;
   - nome do advogado e OAB.

   Valores em dinheiro, durações e quantidades continuam concretos, porque fazem parte da tese.
3. **A base de 20 é escrita direto pelo Opus**, numa chamada por petição, com esforço alto, fora da esteira. Outra chamada do Opus, separada, confere. Se reprovar, a peça é refeita uma vez; se reprovar de novo, é descartada.
4. **As regras do programa só reprovam erro objetivo:**
   - dado de identificação fora de campo padrão;
   - citação fora da tabela de leis conferida;
   - termo de lei revogada.

   Nenhuma comparação de forma, como cidade, OAB, título de seção ou pedido "a mais".
5. **A marca "DOCUMENTO SINTÉTICO — FICTÍCIO" é inserida pelo programa** na primeira linha do arquivo gravado. Nunca é pedida ao modelo e nunca reprova.
6. **Cada petição aprovada sai com a ficha de escolha**, que o agente usa para escolher a base: tipo, área, matéria, tese, situação de fato, rito, polo, pedidos, quando usar, quando não usar e os fatos a substituir.
7. **Os 20 casos são os da seção "Dados".** Eles cobrem os três tipos do MVP, cujas estruturas e tabela de leis já estão conferidas: 10 petições iniciais em juizado especial cível, 6 embargos de declaração e 4 manifestações sobre aviso de recebimento negativo.

Estimativa de gasto (conta do autor, não medida): cerca de US$ 0,50 por caso, com a refação; de US$ 10 a 15 para os 20. O controle de gasto continua impedindo passar de US$ 100 no mês.

---

## Contratos (em `fabrica/comum/formatos.py`)

Todos com `extra="forbid"` e modo estrito, como os demais.

- **`CasoBase`**, com os campos:
  - `id` (`B01` a `B20`);
  - `tipo` (nome curto: `peticao_inicial_jec`, `embargos_declaracao` ou `manifestacao_ar_negativo`);
  - `rotulo` (exato da lista consolidada);
  - `area`, `materia`, `tese`, `rito`, `polo`;
  - `situacao_de_fato` (texto);
  - `pedidos_esperados` (lista de textos);
  - `complexidade` (`simples` ou `media`) e `estilo` (`conciso` ou `detalhado`);
  - `peca_anterior` (texto ou `null`).
- **`CasosBase`**: `{versao: str, casos: list[CasoBase]}`.
- **`CamposPadrao`**: `{campos: list[str], prefixo_livre: list[str]}`.
- **`RespostaBase`**: `{peticao: str, quando_usar: str, quando_nao_usar: str, fatos_a_substituir: list[str], pedidos: list[str]}`.
- **`ItemBase`**: `item` é um destes valores:
  - `cabimento`, `competencia_enderecamento`, `prazo_e_momento`, `legitimidade`, `pedidos`;
  - `fundamento`, `coerencia`, `pecas_anteriores`, `argumentacao_suficiente`, `texto_generico`;
  - `campos_padrao`, `tese_serve_aos_fatos`, `descricao_de_uso`.

  Cada item tem `resposta` (`passa` ou `nao_passa`) e `trecho` (texto).
- **`RespostaConferenciaBase`**: `{itens: list[ItemBase], citacoes: list[{pergunta: str, resposta: "passa"|"nao_passa", trecho: str}]}`.
- **`FichaEscolha`**: os campos de `CasoBase`, salvo `pedidos_esperados`, `complexidade`, `estilo` e `peca_anterior`, mais os quatro de `RespostaBase`, salvo `peticao`. Também `versao_aprovada` (int) e `rodada` (str).
- `ConfigTarefas` ganha `base_redacao` e `base_conferencia`.
- `MODELOS_RESPOSTA` ganha `RespostaBase` e `RespostaConferenciaBase`.

## Configuração (em `config/config.toml`)

```
[tarefas.base_redacao]
modelo = "opus"   # brief 032, decisão 3
esforco = "high"   # brief 032, decisão 3
teto_saida_tokens = 32000   # brief 032: raciocínio alto e peça inteira
[tarefas.base_conferencia]
modelo = "opus"   # brief 032, decisão 3
esforco = "high"   # brief 032: a base serve de modelo para tudo
teto_saida_tokens = 16000   # brief 032
```

---

## O comando `base` (em `fabrica/base.py`, chamado por `fabrica/__main__.py`)

```
python -m fabrica base --rodada bNN [--casos B01,B11]
```

- `--rodada` é obrigatório, começa com `b` e tem dois dígitos. `--casos` limita aos casos listados. Sem ele, rodam os 20.
- Usa o `ApiClaude` montado em `__main__.py`. Este módulo chama `gravar_pedido`, `gravar_pedido_igual` e `coletar` diretamente, fora do `estado.py`. É exceção declarada à ARQUITETURA §7, que diz que `coletar` é chamado só pelo `estado.py`. A exceção vale só para o comando `base` e vai escrita na ARQUITETURA.
- Grava tudo em `saida/base/<rodada>/`. Nada é sobrescrito. O comando é retomável: o que já tem arquivo de resultado não é pedido de novo.

**Para cada caso, nesta ordem:**

1. **Redação (versão k, começando em 1).**
   - Grava o pedido da tarefa `base_redacao`, com peça `<rodada>_<id>`, versão k e formato `RespostaBase`. As partes são:
     - `instrucoes`: o texto de `instrucoes/base_redacao.md`;
     - `estrutura`: a estrutura montada do tipo (`estruturas.montar` e `em_markdown`, com os arquivos de `dados/estruturas/`) e, depois dela, a lista de `campos_padrao.json`;
     - `trecho`: `estruturas.trecho_da_tabela(tabela, tipo)`;
     - `ficha`: o caso, em JSON;
     - `motivo`: só a partir da versão 2, com o motivo da reprovação anterior.
   - Coleta. Situação `ok`: segue. Situação `fora_do_formato` ou `cortada`: um pedido igual (t2), uma vez só; se falhar de novo, o caso é descartado com a causa "formato". Situação `recusa`: descartado na hora, com a causa "recusa", sem segundo pedido (regra do brief 030).
2. **Programa, sobre o campo `peticao`:**
   - **Campos padrão:** procura, fora de colchetes, cada padrão abaixo, e cada achado é uma divergência:
     - CPF: `\d{3}\.?\d{3}\.?\d{3}-?\d{2}`;
     - CNPJ: 14 dígitos, com ou sem pontuação;
     - número de processo no padrão do CNJ: `\d{7}-?\d{2}\.?\d{4}\.?\d\.?\d{2}\.?\d{4}`;
     - CEP: `\d{5}-\d{3}`;
     - telefone: `\(?\d{2}\)?\s?9?\d{4}-?\d{4}`;
     - e-mail;
     - "OAB" seguido de dígito;
     - data completa em algarismos (`\d{1,2}/\d{1,2}/\d{2,4}`);
     - data completa por extenso ("<dia> de <mês> de <ano>").

     Número de lei no formato "Lei 9.099/1995" e valores em reais não são achados.
   - **Citações:** `citacoes.conferir(peticao, tabela)`. O item reprovado reprova. As `perguntas` (citações não reconhecidas) vão para a conferência do passo 3.
   - **Termos:** `regras.termos_inequivocos(peticao, termos)`, com `dados/conferencia/termos_inequivocos.json`.
   - Grava o resultado em `<id>_v<k>_programa.json`.
3. **Conferência, mesmo que o programa tenha reprovado,** para que o motivo da refação venha completo.
   - Grava o pedido da tarefa `base_conferencia`, com formato `RespostaConferenciaBase`. As partes são:
     - `instrucoes`: o texto de `instrucoes/base_conferencia.md`;
     - `estrutura`: os itens que se aplicam e as perguntas de citação;
     - `trecho`: a tabela do tipo;
     - `ficha`: o caso;
     - `conteudo`: a `RespostaBase` inteira.
   - `pecas_anteriores` só vai quando o caso tem `peca_anterior`.
   - A resposta precisa trazer exatamente os itens pedidos e uma resposta por pergunta de citação. Se não trouxer, conta como `fora_do_formato` e vale a mesma regra do passo 1 (t2 uma vez; depois, o caso é descartado com a causa "formato").
4. **Decisão:** a versão é aprovada só se o programa não achou nada e todos os itens e citações têm `passa`. Se reprovada:
   - na versão 1, volta ao passo 1 com k = 2. O `motivo` traz cada divergência do programa e cada item `nao_passa` com o trecho;
   - na versão 2, o caso é descartado com a causa "conteúdo".
5. **Gravação da aprovada:**
   - `aprovadas/<id>.md`: a linha `DOCUMENTO SINTÉTICO — FICTÍCIO`, uma linha em branco e o campo `peticao`, sem mudança;
   - `aprovadas/<id>_ficha_escolha.json`, no formato `FichaEscolha`.
6. **No fim,** grava `relatorio.md`, com:
   - uma linha por caso: aprovada na versão 1 ou 2, ou descartada com a causa e o motivo;
   - o custo da rodada, somado de `saida/registro/chamadas.jsonl`;
   - 5 casos aprovados sorteados com a semente fixa `32`, para leitura opcional do responsável.

---

## Instruções (texto exato dos arquivos)

O texto exato está em `instrucoes/base_redacao.md` e `instrucoes/base_conferencia.md`, gravados por este brief a partir do brief recebido.

---

## Dados (conteúdo exato)

O conteúdo exato está em `dados/base/campos_padrao.json` e `dados/base/casos_base.json` (`versao`: `"2026-12-01"`), gravados por este brief a partir da tabela do brief recebido. Os campos que se repetem:
- `area` é sempre `"Consumidor"`.
- Nos casos B01 a B10: `tipo` `peticao_inicial_jec`; `rotulo` "Petição Inicial em Juizado Especial Cível"; `rito` "Juizado Especial Cível (Lei 9.099/1995)"; `polo` "autor"; `peca_anterior` `null`.
- Nos casos B11 a B16: `tipo` `embargos_declaracao`; `rotulo` "Embargos de Declaração"; `rito` "Procedimento comum, vara cível".
- Nos casos B17 a B20: `tipo` `manifestacao_ar_negativo`; `rotulo` "Manifestação sobre Aviso de Recebimento Negativo"; `rito` "Juizado Especial Cível (Lei 9.099/1995)"; `polo` "autor".

---

## Testes (`testes/test_base.py`, com o cliente falso da API e pasta temporária)

1. `test_campos_padrao_acha_dado_fora_de_colchete`
2. `test_caso_aprovado_na_primeira_versao`
3. `test_reprovado_refaz_com_motivo`
4. `test_programa_reprova_e_conferencia_ainda_roda`
5. `test_segunda_reprovacao_descarta`
6. `test_fora_do_formato_uma_t2`
7. `test_recusa_descarta_sem_segundo_pedido`
8. `test_conferencia_sem_item_pedido_e_fora_do_formato`
9. `test_pecas_anteriores_so_com_peca_anterior`
10. `test_retomada_nao_repete_pedido`
11. `test_opcao_casos_limita`
12. `test_rodada_precisa_comecar_com_b`
13. `test_casos_base_validos`
14. `test_instrucoes_sem_treino_de_modelos`
15. `test_relatorio_sorteia_cinco_com_semente_32`

---

## Documentos

- `docs/ARQUITETURA.md`, versão 12, com a linha no topo e uma seção curta sobre o comando.
- `ESTADO_ATUAL_pet_sint.md`, versão 2: as decisões 1 a 7 na seção 5; o brief 031 como "escrito e não executado, substituído pelo 032"; a correção do estado do ensaio (`e01` rodou em 28/11/2026, 42 chamadas, US$ 0,67, três peças descartadas na terceira versão, sobretudo pelas regras de comparação de forma).
- `CONTEXT_pet_sint.md`: as linhas do 031 e do 032.
- `LEIA-ME.md`: o comando `base`, em uma linha.

## Entrega

Relatório pelo AGENTS §9, com o número de testes do gate e a seção "Como o responsável roda"; entrega por `scripts/entregar.sh 032`, no ramo `base-032`, com o pedido de integração para `main`.

## Recomendação de execução

Sonnet 5.5: é um módulo novo e fechado, com contratos, instruções, dados e testes escritos no brief.
