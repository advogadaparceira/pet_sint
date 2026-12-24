# Brief 044, versão 3 — Os números da página mostram o trabalho pendente

- Substitui as versões 1 e 2 (24/12/2026), que não foram executadas. O responsável não quer mudança de layout: quer que os números da página atual mostrem quanto falta para ele analisar.
- Fase: base de petições-modelo, depois do 043 e antes do ensaio novo.
- Objetivo: quando uma validação dele alcança trechos de outras petições, esses trechos saem de "a revisar", e os números diminuem na hora.
- Quem executa: o Claude Code, no ramo `correcoes-antes-do-ensaio`, depois de entregue o 043, na cópia `~/github/pet_sint_043`.
- Numeração: o relatório da API em paralelo reservava o 044 para outra mudança, que não foi aprovada. Se for, recebe o próximo número livre.
- Seções a ler: `docs/ARQUITETURA.md` §7.6 a §7.8; os briefs 035 (seções 2 a 5), 036 (seções 2 e 3) e 043 (partes a, b e g), com os relatórios deles; `AGENTS_pet_sint.md` §3, §4 e §8.
- Arquivos que pode criar: `dados/elementos/grupos_de_leitura.json`; `fabrica/pendencia.py`; `testes/test_pendencia.py`; o relatório `docs/docs/doc_044_contagem_do_trabalho_pendente_<AAAA-MM-DD>.md`.
- Arquivos que pode alterar:
  - `fabrica/comum/formatos.py`, só o formato do arquivo novo;
  - `fabrica/interface/servidor.py`, só os dados e as contagens que manda à página;
  - `fabrica/interface/revisao.html`, só os pontos da parte c;
  - `fabrica/revisao_trechos.py`, só a contagem que `_leia_me` mostra;
  - `testes/test_interface.py` e `testes/test_revisao_trechos.py`;
  - `docs/ARQUITETURA.md`, `LEIA-ME.md`, `ESTADO_ATUAL_pet_sint.md` e `CONTEXT_pet_sint.md`.
- Arquivos que não pode tocar: o resto do código, os outros arquivos de `dados/`, `instrucoes/`, `config/`, `saida/`, `peticoes_para_aprovar/`, os briefs e relatórios anteriores, `~/github/pet_sint` (só leitura) e qualquer outro repositório.
- Teste de aceite: os testes abaixo, escritos antes do código, com dados falsos e pasta temporária. Nenhum teste lê `saida/`.
- Critério de conclusão: testes de aceite passando, gate verde, também na cópia só com os arquivos do git, e entrega por `scripts/entregar.sh 044`.
- Fora do escopo: qualquer mudança de layout (posição, cor, tamanho, botão, filtro, aba ou quadro novo); acompanhar mudança de lei; mudar como o agente atualiza os trechos parecidos; mudar o que o banco oferece ao redator; mudar o formato dos arquivos `<id>_revisao.md`; rodar comando da fábrica, a API ou o modelo local.
- Depende de: 043.

---

**Ensaio novo.** Este brief muda código e dados. O ensaio (ARQUITETURA 5.12.1) vem depois dele e serve também ao 042 e ao 043.

## Decisões do responsável (24/12/2026)

1. Ele não quer reler trechos parecidos em cada petição, sobretudo os formais e sem complexidade, como endereçamento e apresentação das partes.
2. As validações dele se propagam às outras petições.
3. O layout da página não muda. Os números de "a revisar" diminuem quando uma validação ou atualização alcança outros trechos, para ele saber qual é o trabalho pendente.

## Parte a — Os grupos

`dados/elementos/grupos_de_leitura.json`, com `versao`, `origem` e os códigos de cada grupo:

| Grupo | Códigos |
|---|---|
| `formal` | C01 endereçamento, C02 identificação do processo, C03 qualificação das partes, C04 representação processual, C05 preâmbulo, C06 fecho, C07 local e data, C08 assinatura, C09 documentos juntados, C10 intimação do advogado |
| `repetido` | C14 valor da causa, C15 provas, C19 gratuidade, C24 inversão do ônus da prova, H01 cabimento, H02 tempestividade, H03 legitimidade e interesse, C37 disposição para conciliar no juizado |
| `proprio` | C11 fatos, C12 fundamentos, C13 pedidos, C22 pedido de tutela provisória, E01 fundamentação da urgência, H08 reforma ou anulação, H12 vício nos embargos, K27 manifestação sobre determinação do juiz, C38 tentativa prévia de solução, K30 endereço atualizado da parte |

- Código fora da lista e trecho sem elemento (`sem_codigo`) são `proprio`: na dúvida, ele lê.
- C37, C38 e K30 vieram das sugestões que ele aprovou em 24/12/2026. Estão no complemento do catálogo, em `saida/`, e não no `catalogo_v7.json`: o arquivo aceita código que não está no catálogo. O código de cada trecho é o que vale pelo banco (`Banco.codigo_de`).
- Código em dois grupos é erro de validação.

## Parte b — O que está pendente (`fabrica/pendencia.py`)

Uma função só, usada pela página e pelo LEIA-ME da pasta de aprovação. Ela só lê: nada é gravado no formulário nem no banco. Vale a primeira linha que couber:

| Ordem | Trecho | Pendente? | Texto do rótulo no cartão |
|---|---|---|---|
| 1 | Tem decisão dele | Não | "Aprovado" ou "Reprovado", como hoje |
| 2 | Tem erro de preenchimento, ou o agente não conseguiu atualizar (`a_revisar`), em qualquer grupo | **Sim** | "A revisar", como hoje |
| 3 | O texto é igual ao de um trecho do mesmo elemento que ele aprovou, em petição de qualquer tipo e rodada | Não | "Já validado na B01" |
| 4 | Formal | Não | "Formal: não precisa revisar" |
| 5 | Repetido, e já há um aprovado do mesmo elemento em petição do mesmo tipo, de qualquer rodada | Não | "Já validado na B01" se foi feito a partir dele (campo `pai` do banco, por quantos passos forem); senão, "Repetido: modelo já aprovado na B01" |
| 6 | Repetido, sem nenhum aprovado no tipo | **Sim**, só o da petição de menor id sem decisão nesse trecho | "A revisar". Nos outros: "Repetido: basta revisar o da B11" |
| 7 | Próprio do caso | **Sim** | "A revisar" |

- **Igual** ignora maiúsculas, acentos, espaços e marcas do Markdown.
- **Aprovado** é o trecho com `aprovo` no formulário, mesmo antes de aplicar, ou com aprovação ainda válida no banco. Reprovado não serve de modelo: no repetido, a pendência passa à petição seguinte.
- **Depois de uma atualização do agente,** a mesma tabela vale para o texto novo: o formal e o repetido continuam fora da conta; o próprio volta a ser pendente, salvo se ficou igual a um aprovado. O rótulo "Atualizado pelo agente" continua como hoje.
- **Desfeita uma aprovação,** os trechos que dependiam dela voltam à conta.
- Petição reprovada inteira (`base --reprovar`) não serve de modelo e não tem pendência.

## Parte c — O que muda na página

Só números e textos, nos lugares que já existem:

1. **No alto:** "a revisar" passa a contar só os pendentes. "Aprovados" e "reprovados" continuam contando só as decisões dele. A soma dos três deixa de ser o total de trechos.
2. **Na lista de petições:** "1 de 17 trechos revisados" passa a "3 a revisar". Sem pendência, "Nada a revisar".
3. **No filtro "A revisar":** aparecem só os pendentes. Os outros filtros não mudam.
4. **No rótulo do cartão:** o texto da tabela da parte b, no lugar e com o estilo do rótulo de hoje. Os botões Aprovar e Reprovar continuam em todos os cartões.
5. **Atualização:** os números do alto e de **todas** as petições da lista são refeitos depois de cada aprovação, reprovação ou desfazer, depois de validar uma sugestão de elemento e no fim de "Aplicar revisão", sem ele recarregar a página.

O `LEIA-ME.md` da pasta de aprovação mostra o mesmo número por petição ("a revisar: 3").

## Testes de aceite

1. Aprovar um trecho cujo texto aparece igual em nove petições: "a revisar" cai pelo número certo no alto e em cada petição da lista, na mesma resposta.
2. Desfazer a aprovação: os números voltam ao que eram.
3. Formal sem decisão não conta; próprio, `sem_codigo` e código fora da lista contam.
4. Repetido em três embargos: conta só o primeiro; aprovado nele, nenhum; reprovado nele, o segundo.
5. Repetido aprovado numa inicial não tira da conta o mesmo elemento nos embargos.
6. Próprio igual a um aprovado não conta; próprio adaptado conta.
7. Aprovação só marcada no formulário já vale; aprovação da `b01` vale na `b02`.
8. `a_revisar` do agente e erro de preenchimento contam, também no formal.
9. Depois de aplicar uma correção: formal atualizado não conta, próprio atualizado conta, e os números da página mudam sem recarregar.
10. O número do alto é a soma dos números da lista, e o filtro "A revisar" mostra exatamente esses trechos.
11. Abrir e percorrer a página não muda nenhum byte do formulário, do banco nem das correções, e nenhum trecho ganha evento de aprovação.
12. A estrutura da página é a mesma: os mesmos filtros, botões e quadros, na mesma ordem.
13. Código em dois grupos é recusado com mensagem clara.

## Conferência com os dados reais, só leitura

Com a rodada `b01` de `~/github/pet_sint`, o executor chama a função da parte b, sem abrir a página e sem comando da fábrica, e põe os números no relatório, por petição.

**Referência, contada no Project em 24/12/2026, com 23 aprovados de 328:** "a revisar" sai de 305 para **76**. São 75 pela regra, mais o endereçamento da B03, que o agente não conseguiu atualizar em 03/12 e que sai da conta quando o comando de endereçamento do 043 rodar.

Diferença que as decisões novas dele e esse comando não expliquem é pendência no relatório.

## Recomendação de execução

Claude Opus 5.6, esforço alto. O erro caro aqui é tirar da conta um trecho que ele deveria ler.
