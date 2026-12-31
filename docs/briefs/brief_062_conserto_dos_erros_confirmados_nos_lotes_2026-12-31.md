# Brief 062: conserto dos erros confirmados nos lotes

**Tipo:** feat
**Trilha:** completa. Muda `fabrica/` e `dados/`, que são congelados. Entra antes do próximo ensaio.
**Depende de:** 061, entregue em `485f93c`
**Ramo e pasta:** `correcoes-antes-do-ensaio`, em `~/github/pet_sint_043`
**Entrega:** `scripts/entregar.sh 062`

## Objetivo

A revisão de 25 e 26/12 achou e confirmou 332 problemas nas petições dos lotes (`~/github/pet_sint_lotes/revisao_api/problemas_confirmados.csv`). Cada um tem o trecho, o problema e uma correção proposta. Nada foi consertado.

**Decisões do responsável (31/12/2026):**

- O conserto anda sem ele, porque a curadoria humana fica para depois. Quem escreve é uma IA, e **outra leitura**, que não vê a justificativa de quem escreveu, confere a petição inteira.
- Norma inventada continua proibida. O que exige norma que não está conferida fica separado, sem conserto.
- O original dos lotes nunca muda. O conserto é versão nova, com desfazer.

**Os números de hoje,** sem os quatro alarmes falsos já provados (`L10_051_v2`, `L10_054`, `L10_055`, `L06_049`): 327 problemas em 291 petições. 82 são graves, em 80 petições; 282 estão no texto e 45 na ficha; 56 dizem precisar de norma nova. Nada no código depende desses números.

# Parte A. O conserto

## 1. A petição é consertada inteira

Um erro raramente está num lugar só. Pedido que muda de valor muda também a tabela, o valor da causa e, às vezes, a ficha. Por isso cada pedido leva **uma petição, com todos os problemas dela**, e vale tudo ou nada.

**O que vai a quem escreve:** a petição na versão atual (`fabrica.acervo`), a ficha inteira, os problemas (trecho, problema, correção proposta e porquê), os guardrails aprovados que valem para ela, e as normas permitidas: as da ficha e as que a correção proposta cita, só as que estão em `normas_conferidas.csv`, com o que cada uma diz.

O trecho apontado é uma pista: o texto pode ter mudado desde então, pela lei completa ou por outra correção.

**O que volta,** no formato fixo:

- por problema: `consertado`, `ja_resolvido`, `nao_procede` ou `precisa_de_norma`, e o porquê em uma frase;
- `trocas`: o texto exato que sai, o que entra e os números dos problemas;
- `trocas_da_ficha`: campo, o que sai e o que entra. Só `situacao_de_fato`, `quando_usar`, `quando_nao_usar`, `fatos_a_substituir`, `pedidos` e `normas`.

**A instrução,** nova, `conserto/instrucoes/consertar.md`, diz:

- mudar o mínimo que resolve, em todos os lugares em que o erro aparece;
- a correção proposta pode ser melhorada ou recusada. Parte dela é recado, e recado não entra no texto: "Inclua a linha c.1 na tabela" é ordem a cumprir, e não texto da petição;
- refazer cada conta mudada, até o valor da causa;
- não inventar fato que mude a tese. Dado de identificação e data são campo entre colchetes. Valor de exemplo novo só se a conta o exigir;
- só norma da lista recebida. Se nenhuma sustenta o conserto, responder `precisa_de_norma`, e não trocar por outra parecida;
- citação completa, como manda o brief 061;
- estratégia é do advogado do caso: não mudar a tese.

## 2. O programa confere primeiro

1. Todo problema tem resposta, e todo `consertado` tem troca.
2. O texto que sai aparece **uma** vez na petição, dentro de um trecho só, fora de título e de marcador.
3. As partes, os marcadores e os títulos continuam os mesmos.
4. Norma no texto novo que não estava no antigo: só da lista recebida. É a mesma conferência das outras portas (briefs 047 e 056).
5. A citação é completada pelo programa, e a que ficar incompleta reprova.
6. Nenhum recado ficou no texto: "[indicar", "se quiser manter", "incluir também", "conferir na fonte" e semelhantes, em lista no `config.toml`.

Falhou: um reenvio só, com o motivo.

## 3. Outra IA confere depois

**O que ela recebe:** a petição e a ficha **já consertadas**, os problemas (sem a justificativa de quem escreveu), as trocas e as normas. **O que responde** (`conserto/instrucoes/conferir_conserto.md`):

- por problema: resolvido, sim ou não, e o porquê;
- por norma acrescentada: sustenta a frase, sim ou não, no dispositivo citado. É a regra da seção 7 do brief 059;
- as contas e as datas da petição inteira, refeitas: fecham ou não;
- defeito novo que o conserto criou: contradição, pedido sem fundamento, fato sem prova, confissão numa defesa.

O programa só aceita sem nenhum "não" e sem defeito novo. Recusado: volta uma vez a quem escreve, com o porquê, e é conferido de novo. Recusado outra vez: **nada é aplicado** naquela petição, e ela vai para a lista das que não foram consertadas.

Problema `nao_procede` ou `ja_resolvido` também passa pela conferência. Se ela discorda, o problema volta a quem escreve.

## 4. Como entra no banco

- Uma causa só, `P0001`, "Erros confirmados na revisão dos lotes", com uma versão por trecho mudado, no mecanismo que já existe (`saida/acervo/versoes/`). Aparece na aba "Banco inteiro".
- **"Desfazer nesta" desfaz a petição inteira,** com a ficha, porque os trechos dependem um do outro.
- **Ficha corrigida:** versão nova em `saida/acervo/fichas/<id>_f<n>.json`, com o antigo, o novo, a causa e a data. `fabrica.acervo` passa a ler a mais nova, também em `normas`. O `.json` do lote não muda.
- As versões de uma petição são gravadas juntas: uma queda no meio não deixa conserto pela metade.
- **Não provoca leitura paga.** Trecho mudado por `P0001` conta como já lido para as correções que o responsável aplicou antes, como na `F0002`.
- Petição que o responsável corrigiu depois da montagem do pedido não é sobrescrita: volta para a fila.
- Os trechos de lote não são perguntados ao responsável. Nenhum total "a revisar" muda.

## 5. As que esperam norma

`saida/conserto/esperam_norma.csv`: petição, problema, trecho, correção proposta e a norma que falta, quando se sabe. Se a petição tem outros problemas que não dependem de norma, eles são consertados.

Quando uma norma nova entra em `normas_conferidas.csv`, o comando seguinte tenta de novo só essas.

## 6. Os comandos

Pacote novo, `conserto/`. O responsável roda em `~/github/pet_sint`, com a página fechada:

```
uv run python -m conserto teste
uv run python -m conserto graves
uv run python -m conserto tudo
uv run python -m conserto situacao
```

- **`teste`:** 10 petições com problema grave, de tipos diferentes, com ao menos duas de conta e duas de pedido. **Não aplica nada no banco.** Grava `saida/conserto/teste_<data e hora>.md`, com o problema, o antes e o depois de cada troca e a conferência.
- **`graves`:** as petições com ao menos um problema grave, com todos os problemas delas. Aproveita o que o teste já pagou.
- **`tudo`:** o resto.
- **`situacao`:** quantas foram consertadas, recusadas e esperam norma, e o custo. Não gasta.

Os três primeiros mostram quantas petições são, o custo provável e o máximo, e perguntam `Seguir? (s/n)`. No fim, gravam `saida/conserto/relatorio.md`.

**Modelos:** quem escreve, `sonnet`; quem confere, `opus`; os dois com esforço `medium`. Ficam em `conserto/config.toml`. Os nomes e os preços vêm de `config/config.toml`.

**Custo.** Envio em lote, pela metade do preço, no desenho de `campos/api.py`: reserva do pior caso, retomada depois de queda, nada pago duas vezes, um terminal por vez. Conta de planejamento, pelos gastos medidos no brief 053: teste, US$ 0,50; graves, US$ 4; tudo, US$ 14. **Limite total: US$ 20.**

# Parte B. As 25 citações que faltaram

O brief 061 deixou 26 citações na lista. Uma, a da `L18_084`, é estatuto de associação e fica como está. As outras têm resposta.

**`dados/normas/nomes_das_leis.json`:** "Código Tributário", sozinho, ganha a linha do Código Tributário Nacional: "Código Tributário – Lei 5.172/66". "Código Tributário do Município", "Municipal" e "Estadual" continuam de fora. Resolve 11.

**`dados/acervo/citacoes_resolvidas.json`,** novo, lido pela `F0002`: petição, texto que sai e texto que entra. Resolve 14:

| Petição | Sai | Entra |
|---|---|---|
| L05_47_v2 | art. 1º, parágrafo único, I e II, da Resolução | art. 1º, parágrafo único, I e II, da Resolução CNJ 586/2024 |
| L08_01_v2 | art. 28-A do Decreto | art. 28-A do Decreto 2.181/1997 |
| L08_02_v2 | art. 45 do Decreto | art. 45 do Decreto 2.181/1997 |
| L08_02_v2 | art. 28 do Decreto | art. 28 do Decreto 2.181/1997 |
| L08_10_v2 | art. 40, § 2º, do Decreto | art. 40, § 2º, do Decreto 2.181/1997 |
| L08_10_v2 | arts. 25 e 28 do Decreto | arts. 25 e 28 do Decreto 2.181/1997 |
| L08_21_v2 | art. 144-A, §§ 1º e 2º | art. 144-A, §§ 1º e 2º, do Decreto 6.514/2008 |
| L08_23_v2 | art. 144-A, §§ 1º e 2º | art. 144-A, §§ 1º e 2º, do Decreto 6.514/2008 |
| L08_25 | art. 144-A, § 1º | art. 144-A, § 1º, do Decreto 6.514/2008 |
| L08_31_v2 | arts. 4º e 123 do Decreto | arts. 4º e 123 do Decreto 6.514/2008 |
| L08_35_v2 | art. 4º do Decreto | art. 4º do Decreto 6.514/2008 |
| L08_44 | art. 36, § 6º, do Regimento Interno | art. 36, § 6º, do Regimento Interno do TSE |
| L08_45_v2 | art. 36, § 7º, do Regimento Interno | art. 36, § 7º, do Regimento Interno do TSE |
| L10_014_v2 | art. 8º da resolução | art. 8º da Resolução TCU 344/2022 |

A lei de cada uma foi conferida com a lista de normas da ficha da petição. O executor confere de novo; a que não bater não entra e vira pendência. O texto que já traz a lei completa em outra frase não muda.

# Comum

## 7. Arquivos

- Novos: `conserto/` (`__init__.py`, `__main__.py`, `montar.py`, `conferir.py`, `aplicar.py`, `api.py`, `relatorio.py`, `formatos.py`, `config.toml`, `instrucoes/consertar.md`, `instrucoes/conferir_conserto.md`), `dados/acervo/citacoes_resolvidas.json`, `testes/test_conserto_montar.py`, `testes/test_conserto_conferir.py`, `testes/test_conserto_aplicar.py`, `testes/test_conserto_comandos.py`
- Alterados: `fabrica/acervo.py` (a ficha nova), `fabrica/propagacao.py` (a causa `P0001`, o desfazer da petição inteira, a leitura que não se repete, as citações resolvidas), `fabrica/conferencia/citacao_completa.py`, `fabrica/comum/formatos.py`, `fabrica/interface/servidor.py`, `fabrica/interface/revisao.html`, `dados/normas/nomes_das_leis.json`, `scripts/verificar.sh` e os testes deles
- Documentos: `docs/ARQUITETURA.md`, `docs/PLAN.md`, `docs/docs/pendencias_para_o_computador.md` e o relatório `docs/docs/doc_062_conserto_dos_erros_confirmados_nos_lotes_<data>.md`
- Outro arquivo só entra se for indispensável, com o porquê no relatório.

## 8. Aceite

Testes escritos antes do código, com API falsa:

1. Os alarmes falsos não vão. Petição com três problemas vai num pedido só.
2. Texto que sai e aparece duas vezes, que cruza dois trechos ou que está em título é recusado, com reenvio.
3. Norma fora da lista recebida é barrada. `precisa_de_norma` vai para a lista e não impede os outros consertos da petição.
4. Recado no texto é barrado: usar as correções reais da `L10_055` e da `L14_057`.
5. Conta: usar a `L06_034`, em que a troca muda o pedido, a tabela e o valor da causa. Se faltar a tabela, a conferência recusa.
6. Conferência com um "não" ou com defeito novo: um retorno; depois, nada é aplicado.
7. Queda entre a primeira e a última versão de uma petição: na volta, ou estão todas, ou nenhuma.
8. "Desfazer nesta" devolve o texto e a ficha, letra por letra.
9. Aplicar `P0001` não cria leitura paga para `K0001` nem `K0002`.
10. Petição corrigida pelo responsável no meio do caminho não é sobrescrita.
11. `teste` não muda o banco, e `graves` não paga de novo o que ele pagou.
12. O limite de US$ 20 para antes do pedido que o passaria.
13. As 14 linhas da parte B e "Código Tributário", sozinho e com "do Município".
14. Nenhum arquivo dos lotes muda. Gate verde.

**Prova com os dados reais, em cópia, sem API nem modelo local:** os pedidos das 291 petições montados, com quantos têm todas as normas da correção na lista; quantos dos 282 trechos ainda são achados no texto atual; as 10 do teste, com o porquê da escolha; o custo provável e o máximo de cada comando; a parte B aplicada, com as frases; e, com respostas falsas, um conserto aplicado e desfeito.

## 9. Limites

- A sessão de construção não chama a API nem o modelo local.
- Não escrever em `~/github/pet_sint/saida`, `peticoes_para_aprovar/` nem `~/github/pet_sint_lotes`.
- Fora deste brief: os 79 problemas de `conferir_na_fonte.csv`, que dependem de abrir a página oficial; a procura de norma nova; as petições da base.
- Nenhum outro repositório é alterado.
- O que o brief não cobre vira pendência no relatório.

## Recomendação de execução

Claude Opus 5.6, esforço alto. O erro caro é um conserto criar um defeito novo numa petição que ninguém vai ler tão cedo. Na dúvida, não aplicar.
