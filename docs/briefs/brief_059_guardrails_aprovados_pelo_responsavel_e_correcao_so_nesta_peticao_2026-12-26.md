# Brief 059: guardrails aprovados pelo responsável, e correção só nesta petição

**Tipo:** feat
**Trilha:** completa. Muda `fabrica/`, `instrucoes/`, `config/` e `dados/`, que são congelados. Entra antes do próximo ensaio.
**Depende de:** 058, entregue em `f6b521e`
**Ramo e pasta:** `correcoes-antes-do-ensaio`, em `~/github/pet_sint_043`
**Entrega:** `scripts/entregar.sh 059`

## Objetivo

**Guardrail** é a regra que nasce de um erro e vale para as próximas petições. Hoje são as correções de `saida/correcoes/correcoes.jsonl`. Há três problemas:

1. **O guardrail vale sem o responsável aprovar o texto.** A IA escreve a regra, a página a mostra, e não há como corrigir nem desligar. A K0001 diz que a inexigibilidade se apoia no art. 42, parágrafo único, do CDC, que trata da devolução em dobro.
2. **Os erros achados nos lotes não viram guardrail.** Os 332 problemas confirmados pela API estão só em `revisao_api/problemas_confirmados.csv`.
3. **Não há como corrigir uma petição só.** Em 26/12, um texto colado na petição errada, sem motivo, fez a IA adivinhar uma regra e propor a leitura de 2.191 trechos.

## 1. O guardrail só vale depois de aprovado

Arquivo novo, só acrescentado: `saida/correcoes/guardrails.jsonl`. Cada linha é uma decisão do responsável: id, situação, texto, texto anterior, quando. Vale a última linha de cada id. `correcoes.jsonl` não muda.

| Situação | O que significa |
|---|---|
| `a_aprovar` | sem linha no arquivo. Não vale para nada novo |
| `aprovado` | vale, com o texto aprovado |
| `desligado` | não vale. Pode ser ligado de novo |

- K0001 e K0002 começam em `a_aprovar`.
- Uma função só, `guardrails_vigentes`, devolve os aprovados, com o texto aprovado. Usam essa função, e não mais `ler_correcoes`: a redação e a conferência da base (`fabrica/base.py`), as regras do programa e `_reconferir` (`fabrica/revisao_trechos.py`), o congelamento e o pedido das rodadas (`fabrica/revisao_fabrica.py`) e as "Regras fixas em vigor" (`fabrica/atualizacao.py`).
- **Rodada aberta não muda.** `ValidacoesRodada` passa a guardar também o texto dos guardrails que valiam na abertura. Rodada antiga, sem esse campo, segue com o texto original.
- `ensaio --novo` e a abertura da rodada avisam quantos guardrails esperam aprovação. Não bloqueiam.

**A propagação de uma correção não espera a aprovação do guardrail.** O responsável já a confirma em "Aplicar revisão". São duas coisas: a correção conserta o que existe; o guardrail evita o erro no que vier.

**Editar, aprovar ou desligar um guardrail nunca propaga, nunca chama IA e nunca pede de novo uma leitura já paga.** Se ainda houver caso difícil daquela correção, a escrita e a conferência dele usam o texto aprovado, quando houver.

## 2. A aba "Guardrails"

Aba nova, ao lado de "Casos difíceis", com o número dos que esperam: "Guardrails (2)". O resto da página não muda de lugar. A caixa "Correções já criadas" vira uma linha que leva à aba.

Cada cartão mostra:

- o texto da regra;
- onde vale, em português ("em todos os fundamentos jurídicos", "em todas as petições"), sem o código do elemento;
- de onde veio: a petição e o motivo escrito pelo responsável, ou os problemas dos lotes;
- como é usado: "vai no pedido a quem escreve", "é perguntado a quem confere" ou "o programa procura por: …";
- cada norma citada, com o que ela diz e o link oficial. Norma que não está na lista conferida aparece em amarelo, com a frase "A IA citou esta norma. Confira antes de aprovar".

Botões: **"Aprovar"**, **"Corrigir o texto"** e **"Desligar"**; no desligado, **"Ligar de novo"**.

- "Corrigir o texto" abre o campo com o texto atual. Salvar grava **e aprova**: quem escreveu foi o responsável.
- A norma que o responsável escreve no texto segue a regra do brief 056: ele não fica preso à lista.
- Na regra do programa, só o texto se edita. O padrão procurado aparece para leitura.
- Depois de aprovar: "Vale para as próximas petições. As que já existem não mudam."

**Texto sugerido para a K0001.** Vem em `dados/guardrails/textos_sugeridos.json` e aparece no cartão, com o botão **"Usar este texto"**, que grava e aprova:

> Nos fundamentos jurídicos, toda afirmação de direito deve vir com a norma em que se apoia, citada de forma expressa: a lei (com número e nome usual), o artigo, o parágrafo e o inciso, ou a súmula ou o precedente aplicável. Cite o dispositivo exato em que a regra está: se ela está num inciso, cite o inciso, e não só o caput. Use só norma da lista recebida; se nenhuma sustenta a frase, não ponha outra no lugar. Exemplos, quando os fatos forem esses: cobrar por serviço não solicitado é prática abusiva (art. 39, III, do CDC); a inversão do ônus da prova se apoia no art. 6º, VIII, do CDC; a devolução em dobro do que foi pago indevidamente se apoia no art. 42, parágrafo único, do CDC. Não use fórmulas genéricas, como "nos termos da lei".

## 3. Os problemas dos lotes viram propostas de guardrail

Na aba, o botão **"Procurar erros repetidos nos lotes"**. Antes de gastar, mostra o custo provável e o máximo, e só roda com a confirmação.

**O que vai à API.** Os problemas de `problemas_confirmados.csv` com `onde = peticao`, menos os alarmes falsos já provados: `L10_051_v2`, `L10_054`, `L10_055` e `L06_049`. Em 26/12 são 282 problemas, de 249 petições. De cada um: id, tipo de petição, item, trecho e problema. `conferir_na_fonte.csv` não vai, porque não está confirmado.

**O que a API devolve.** Até 15 propostas, cada uma com: o texto da regra, o tipo (`orientacao_ao_redator` ou `pergunta_ao_conferente`), onde vale (todas as petições, um tipo de peça ou um elemento do catálogo) e os ids dos problemas em que se apoia. Instrução nova, `instrucoes/propor_guardrails.md`:

- só erro que se repete: no mínimo três petições diferentes;
- a regra é geral. Não leva fato, nome nem valor de caso;
- não cita norma, salvo quando a regra é sobre ela;
- não repete guardrail que já existe, aprovado ou não;
- duas regras parecidas viram uma.

**O programa confere** antes de mostrar: os ids existem; são três ou mais petições; o tipo e o elemento existem no mapa; a norma citada está nos problemas de origem. Proposta que falha é descartada, com o porquê no registro.

**Na página**, a proposta entra como `a_aprovar`, com o id `G0001` em diante, e o cartão abre os problemas de origem. As propostas ficam em `saida/correcoes/propostas_de_guardrail.jsonl`.

- **A regra proposta não muda nenhuma petição existente.** O conserto das petições com esses problemas é outro trabalho.
- Clicar de novo com o mesmo arquivo não paga de novo.
- Um arquivo de problemas novo, com o mesmo cabeçalho, pode ser lido depois. Nada no código pode depender de serem 282.
- Em `config/config.toml`: `maximo_de_propostas = 15`, `minimo_de_peticoes = 3` e a tarefa `propor_guardrails` (modelo `opus`, esforço `medium`, teto de saída 16000).

## 4. "Corrigir só esta petição"

No cartão aberto em "Reprovar", ao lado de "Salvar correção", o botão **"Corrigir só esta petição"**. Só funciona com a versão correta preenchida.

- "Aplicar revisão" põe o texto na petição, como o responsável escreveu.
- Não lê a correção com IA, não cria guardrail, não vai a nenhuma outra petição, nem às de texto igual. Custo zero.
- O formulário ganha a linha `Só esta petição: sim`, depois de `Decisão:`. Formulário sem a linha é lido como hoje.
- A marca vai também para o registro da versão. `propagacao.causas` hoje transforma em causa toda versão correta sem correção; a marcada fica de fora, agora e nas próximas aplicações.
- Salvar ao sair do campo não tira a marca. "Salvar correção" tira.
- Vale nas petições-modelo, nos ensaios e nas rodadas.

**Sem motivo, a correção fica só na petição.** A IA não adivinha mais a regra. Com a versão correta preenchida e o motivo vazio, o cartão diz: "Sem o motivo, a correção fica só nesta petição. Para levar às outras, escreva qual regra foi violada." Isso substitui, no brief 054, a leitura da correção que só tem a versão correta. O que já foi aplicado antes continua como está.

## 5. Os textos dos campos

| Campo | Hoje | Passa a ser |
|---|---|---|
| Motivo do erro | O que está errado e por quê, em linguagem comum | Qual regra foi violada? Ela será levada às outras petições |
| Versão correta | O trecho como deve ficar, escrito por inteiro | O texto certo desta petição, escrito por inteiro |

O quadro "O que o agente vai fazer" acompanha as seções 1 e 4.

## 6. Dois avisos antes de salvar

De graça, feitos pelo programa. Avisam e não impedem.

1. **Dado de outra petição.** Valor em reais, data, CPF, CNPJ ou número de processo que está na versão correta e não aparece na petição nem na ficha dela: "R$ 49,90 não aparece nesta petição. Confira se o texto é mesmo desta."
2. **Trecho já corrigido.** Reprovar de novo, com o mesmo motivo e sem versão correta, um trecho que a correção já mudou: "Este trecho já foi corrigido por esse motivo. Se o texto está certo, clique em Aprovar." Com o aviso na tela, só grava se o responsável clicar de novo em "Salvar correção"; sair do campo não grava.

## 7. A conferência olha norma por norma

Em 26/12, a API aceitou duas trocas com norma fraca:

- **L09_27:** o art. 9º, IV, da Lei 8.429 e o art. 75 do CPC como fundamento da legitimidade do município;
- **L09_50_v2:** o ressarcimento integral atribuído ao caput do art. 17-B da Lei 8.429, quando está no inciso I.

`instrucoes/conferir_trocas.md` e a resposta mudam:

- para cada troca, a lista das normas **acrescentadas** pelo texto novo, e de cada uma: a frase que ela apoia, se sustenta (`sim` ou `nao`) e o porquê;
- sustentar é dizer aquilo no dispositivo citado. Norma do mesmo assunto não basta. Regra que está num inciso não se atribui ao caput;
- o julgamento usa o que a lista recebida diz da norma, e não a lembrança da IA;
- um `nao` faz a troca ser `nao_serve`, por decisão do programa, mesmo que a resposta geral diga `serve`;
- norma acrescentada que a resposta não julgou: um reenvio; depois, caso difícil.

As trocas já aplicadas não são conferidas de novo.

## 8. Arquivos

- Novos: `fabrica/guardrails.py`, `instrucoes/propor_guardrails.md`, `dados/guardrails/textos_sugeridos.json`, `testes/test_guardrails.py`, `testes/test_so_esta_peticao.py`
- Alterados: `fabrica/revisao_trechos.py`, `fabrica/revisao_fabrica.py`, `fabrica/base.py`, `fabrica/atualizacao.py`, `fabrica/propagacao.py`, `fabrica/elementos.py` (o id `G`), `fabrica/conferencia/regras.py`, `fabrica/comum/formatos.py`, `fabrica/interface/servidor.py`, `fabrica/interface/revisao.html`, `fabrica/__main__.py`, `config/config.toml`, `instrucoes/conferir_trocas.md` e os testes deles
- Documentos: `docs/ARQUITETURA.md`, `docs/PLAN.md`, `docs/docs/pendencias_para_o_computador.md` e o relatório `docs/docs/doc_059_guardrails_aprovados_pelo_responsavel_<data>.md`
- Outro arquivo só entra se for indispensável, com o porquê no relatório.

## 9. Aceite

Testes escritos antes do código, com API e modelo falsos:

1. Guardrail `a_aprovar` ou `desligado` não aparece no pedido de redação, na conferência, nas regras do programa nem nas "Regras fixas em vigor".
2. Aprovado com texto corrigido: os quatro lugares usam o texto corrigido.
3. Rodada aberta antes da edição segue com o texto antigo; rodada antiga, sem o campo novo, abre como antes.
4. Aprovar, corrigir e desligar não chamam IA, não mudam petição e não refazem leitura paga da K0001.
5. "Usar este texto" grava e aprova.
6. Propostas: descartada a que tem menos de três petições, id que não existe ou norma que não está na origem. Os quatro alarmes falsos e os problemas da ficha não vão no pedido.
7. "Procurar erros repetidos" duas vezes, com o mesmo arquivo: um pagamento só.
8. "Corrigir só esta petição": zero chamadas, nenhuma outra petição muda, nem a de texto igual, e a aplicação seguinte também não a propaga.
9. Versão correta sem motivo: o mesmo resultado do item 8.
10. Motivo e versão correta juntos: propaga como hoje.
11. Os dois avisos da seção 6. No primeiro, usar o caso real da B01 com o texto da B07.
12. Conferência com uma norma `nao` é recusada, mesmo com `serve` na resposta geral. Usar os textos da L09_27 e da L09_50_v2.
13. Norma inventada pela IA continua barrada em todas as portas.
14. Gate verde.

**Prova com os dados reais, em cópia, sem API nem modelo local:** (a) a aba com K0001 e K0002 esperando, e o texto sugerido na K0001; (b) o pedido das propostas montado, com o número de problemas e o custo provável e o máximo; (c) uma correção só na B07, e nenhuma outra petição mudada; (d) a página abre com tudo o que já foi aplicado em 26/12.

## 10. Limites

- A sessão de construção não chama a API nem o modelo local.
- Não escrever em `~/github/pet_sint/saida`, `peticoes_para_aprovar/` nem `~/github/pet_sint_lotes`.
- Fora deste brief: a troca de guardrails com o pandora_96; o conserto das petições dos lotes; os erros achados pelos conferentes nas rodadas. Nenhum outro repositório é alterado.
- O que o brief não cobre vira pendência no relatório.

## Recomendação de execução

Claude Opus 5.6, esforço alto. O erro caro é um guardrail não aprovado entrar numa petição, ou a correção de uma petição só chegar às outras.
