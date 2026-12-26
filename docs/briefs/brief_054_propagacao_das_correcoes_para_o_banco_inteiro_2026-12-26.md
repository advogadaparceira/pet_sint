# Brief 054: a correção feita uma vez vale para o banco inteiro

**Tipo:** feat
**Trilha:** completa. Muda `fabrica/`, `instrucoes/` e `config/`, que são congelados. Entra **antes** do próximo ensaio.
**Depende de:** nada
**Ramo e pasta:** `correcoes-antes-do-ensaio`, em `~/github/pet_sint_043`
**Entrega:** `scripts/entregar.sh 054`

## Objetivo

**Decisão do responsável (26/12/2026).** Ele só volta a corrigir quando a correção de um trecho chegar a todos os casos parecidos do banco. Corrigir centenas de petições uma a uma é inviável.

**Estado final.** Ele corrige um trecho na página e clica em "Aplicar revisão". A página mostra quantas petições serão alcançadas e o custo máximo. Ele confirma, e a correção chega às petições-modelo, às petições dos lotes e às rodadas aprovadas. Petição que entrar no banco depois também recebe. Nada disso passa pelo Terminal.

## 1. O que existe hoje

Medido em 26/12/2026, no Mac do responsável:

| Item | Valor |
|---|---|
| Petições-modelo da `b01`, únicas alcançadas pela propagação de hoje | 20 |
| Petições `conferida` dos lotes, fora do alcance | 1.486 |
| Trechos marcados com elemento nos lotes, sem contar `sem_codigo` | 24.219, de 149 elementos |
| Textos diferentes entre eles | 14.483 |
| Trechos cujo elemento também existe na `b01` | 20.072 (83%) |
| Propagação já usada com correção de verdade | 1 vez, em 03/12: 2 trechos olhados, 1 trocado, 1 não conseguiu |
| Custo dela | US$ 0,11, ou US$ 0,056 por trecho, com a conferência |

**O método de hoje não serve para os lotes.** Ele lê um trecho por vez, com a petição inteira. Uma correção no elemento C11, com 1.740 trechos, custaria perto de US$ 97. Por isso as três camadas da seção 3.

As petições dos lotes já usam as marcas da base: `<!-- elemento: C01 -->`, `<!-- elemento: C04 | variante: C04-gerais -->` e `<!-- elemento: sem_codigo -->`.

## 2. O banco

Um módulo novo, `fabrica/acervo.py`, dá acesso a tudo que a correção alcança:

| Parte | Onde está | Alcançada? |
|---|---|---|
| Petições-modelo | `saida/base/` | sim, como hoje |
| Lotes | `pasta_dos_lotes`, linhas `conferida` do `indice.csv` | sim |
| Rodadas aprovadas (`rNN`) | `saida/aprovadas/` | sim, depois de publicadas |
| Ensaios (`eNN`) | `saida/` | **não**: eles medem o que a fábrica escreveu |

- **Original intocado.** Nada é escrito em `pet_sint_lotes` nem em `saida/aprovadas/`. A versão corrigida vai para `saida/acervo/versoes/<id>_r<n>.md`, com `<id>_r<n>.json` gravado por último, no mesmo padrão de `saida/base/<rodada>/versoes/`. O `.json` guarda a causa, a camada, a parte, o texto antigo, o novo e o SHA-256 do original.
- **`acervo.versao_atual(id)`** devolve a versão mais nova. É por ela que a exportação dos lotes vai ler.
- **Original que mudou** depois de existir versão corrigida: não misturar os dois. A petição sai do alcance e aparece no resultado, com o motivo.
- **Petição nova.** A cada "Aplicar revisão", as correções já feitas são comparadas com as petições que elas ainda não viram. As camadas 1 e 2 correm sem custo; a 3 entra na estimativa.
- `pasta_dos_lotes` que não existe: a página funciona só com o resto e avisa.

## 3. As três camadas

A classificação da correção (`instrucoes/classificar_correcao.md`) passa a valer para **toda** reprovação, inclusive a que só traz a versão correta. A resposta ganha quatro campos, com valor padrão para as correções antigas continuarem válidas:

| Campo | Conteúdo |
|---|---|
| `depende_do_caso` | verdadeiro se a correção depende de rito, juízo, partes, fatos ou valores daquele processo |
| `trocas` | pares `{de, para}` de texto exato, só quando a correção é de forma e a troca vale igual em qualquer petição |
| `termos_de_busca` | palavras ou expressões que um trecho com o mesmo erro teria |
| `busca_completa` | verdadeiro se nenhum termo acha o erro e é preciso ler todos os trechos do elemento |

Cada trecho do alcance passa pela primeira camada que servir.

### Camada 1. Texto igual, sem IA

Mesmo elemento, mesma variante e mesmo texto, pela comparação de `pendencia.igualar`, com versão correta e `depende_do_caso` falso: recebe a versão correta literalmente.

### Camada 2. Troca de forma, sem IA

Aplica as `trocas` onde o `de` aparece, dentro do alcance da correção. O resto do trecho não muda. O programa só aceita a troca se:

- `de` existe no trecho reprovado;
- havendo versão correta, as trocas aplicadas ao trecho reprovado dão exatamente a versão correta;
- `de` não aparece em nenhum trecho aprovado pelo responsável, regra que já vale para `padrao_proibido`.

Se falhar, as trocas são descartadas e a correção segue para a camada 3.

### Camada 3. Conteúdo, com IA

1. **Candidatos.** Os trechos do alcance que contêm algum termo de busca. Com `busca_completa`, todos os do elemento. Trechos de texto igual entram uma vez só.
2. **Triagem em grupo.** Pedido novo, `instrucoes/triar_trechos.md`, com a correção e até 20 trechos numerados. De cada petição vão só o tipo, a área e o rito. Resposta por trecho: `muda`, `mantem` ou `precisa_da_peticao`. Todo número enviado volta uma vez.
3. **Reescrita.** Só `muda` e `precisa_da_peticao` seguem para `atualizar_trecho`, com a petição inteira, como hoje. Nos grupos de texto igual, cada petição tem o seu pedido, porque o caso pode ser outro.
4. **Confirmação.** Na base, a conferência completa de hoje. Nos lotes e nas rodadas, um pedido curto novo, `instrucoes/confirmar_troca.md`, que recebe o trecho antigo, o novo, a petição e a correção, e responde `serve` ou `nao_serve`, com o porquê. `nao_serve` não troca nada.

### Conferência do programa, nas três camadas

- As marcas de elemento e os títulos continuam iguais.
- **É proibido inventar norma.** Lei, artigo, súmula, tema ou enunciado que não estava no trecho antigo só entra se estiver na tabela de normas da fábrica ou em `normas_conferidas.csv` com link oficial. Fora disso, não troca.
- Nenhum dado que pareça real; os campos entre colchetes são os do padrão.
- Reprovado pelo programa: o trecho fica como está e vai para as dúvidas.

## 4. Dinheiro

- Tudo passa pelo registro e pelo corte que a fábrica já tem.
- Novo limite por aplicação, no `config.toml`: `limite_por_aplicacao_centavos = 1000` (US$ 10). Ao chegar nele, o programa para, guarda o que fez e mostra quanto falta. Aplicar de novo continua de onde parou, sem repetir pedido.
- A estimativa mostra o máximo possível da triagem. Para a reescrita, mostra o custo por trecho e lembra o limite, porque ainda não se sabe quantos vão mudar.
- `triar_trechos` e `confirmar_troca` usam o mesmo modelo e esforço de `atualizar_trecho`.

## 5. A página

O visual fica como está. Entram só estas partes:

1. **Antes de aplicar.** O botão "Aplicar revisão" primeiro classifica as correções e mostra, para cada uma: "Texto igual: N petições, de graça. Troca de forma: N petições, de graça. A IA vai ler N trechos: até US$ X." Depois vêm "Confirmar" e "Cancelar". A própria tela diz que essa classificação custa alguns centavos. Cancelada, a classificação fica guardada e não é cobrada de novo.
2. **Resultado da propagação.** Por correção: quantas petições mudaram em cada camada, quantas foram mantidas e quantas ficaram em dúvida. Um clique abre a lista com antes e depois.
3. **Desfazer.** "Desfazer em todas" e "Desfazer nesta". Desfazer grava uma versão nova com o texto anterior; nada é apagado. Se outra correção mexeu no mesmo trecho depois, a petição não é desfeita e aparece na lista.
4. **Dúvidas agrupadas.** Textos iguais viram uma pergunta só, e a resposta vale para o grupo. As dúvidas são opcionais e não entram no número "a revisar".
5. **Os lotes nunca aumentam o "a revisar".** O responsável não é chamado a ler os lotes.
6. **Ensaios antigos somem da lista.** `eNN` cujos arquivos congelados diferem dos atuais não aparece no seletor. Uma linha discreta diz: "2 ensaios antigos guardados. Eles não recebem correções." Nada é apagado.
7. **Botão "Levar ao banco o que já foi decidido".** Roda as camadas 1 e 2 para as correções e as regras já existentes, sem custo, com a mesma tela de alcance e de resultado.

## 6. A primeira regra: o número do juízo

Decisão do responsável de 25/12/2026: usar `[Nº]` no número do juízo. Entra como regra de forma já pronta, em `dados/acervo/regras_de_forma.json`:

- `___`, `___ª` e `___º`, quando a palavra seguinte é Vara, Juizado, Região, Turma, Câmara, Zona, Junta ou Seção, viram `[Nº]`;
- em qualquer elemento, em maiúsculas ou minúsculas;
- o nome do juízo **não** muda: Vara Criminal continua Vara Criminal.

Os números a encontrar nos lotes 1 a 19: **1.195 ocorrências, em 1.135 petições**. Por palavra: Vara 923, Região 76, Juizado 74, Turma 44, Câmara 40, Zona 14, Junta 13 e Seção 11. Outras 76 petições já usam `[Nº]` no endereçamento.

## 7. Arquivos

- Novos: `fabrica/acervo.py`, `fabrica/propagacao.py`, `instrucoes/triar_trechos.md`, `instrucoes/confirmar_troca.md`, `dados/acervo/regras_de_forma.json`, `testes/test_acervo.py`, `testes/test_propagacao.py`
- Alterados: `fabrica/atualizacao.py`, `revisao_trechos.py`, `revisao_fabrica.py`, `pendencia.py`, `comum/formatos.py`, `interface/servidor.py`, `interface/revisao.html`, `instrucoes/classificar_correcao.md`, `config/config.toml` e os testes deles
- Documentos: `docs/ARQUITETURA.md`, `docs/PLAN.md`, `docs/docs/pendencias_para_o_computador.md` e o relatório `docs/docs/doc_054_propagacao_das_correcoes_para_o_banco_inteiro_<data>.md`

## 8. Aceite

Dados falsos, cliente falso, pasta temporária:

1. Correção de forma chega à base, aos lotes e à rodada aprovada, sem nenhuma chamada à API além da classificação.
2. Texto igual com `depende_do_caso` verdadeiro **não** é trocado sem leitura.
3. Troca que não reproduz a versão correta, ou que atinge trecho aprovado, é descartada e segue para a camada 3.
4. A regra do número do juízo muda só o número: "DA ___ VARA CRIMINAL" vira "DA [Nº] VARA CRIMINAL". "Em ___ dias" não muda.
5. Na triagem, resposta faltando, repetida ou fora do formato: um reenvio; depois, dúvida. Nenhum trecho some.
6. Norma fora das duas listas não entra, em nenhuma camada.
7. O limite por aplicação para o trabalho; aplicar de novo termina sem repetir pedido.
8. Queda em qualquer ponto: ao voltar, nenhuma versão duplicada nem pela metade.
9. "Desfazer em todas" devolve o texto anterior, byte a byte. Aplicar, desfazer e aplicar de novo funciona.
10. Petição que entra no índice depois recebe as correções antigas na aplicação seguinte.
11. Original que mudou, sai do alcance e aparece no resultado.
12. `pet_sint_lotes` e `saida/aprovadas/` ficam com o mesmo SHA-256.
13. O número "a revisar" da `b01` não muda com a entrada dos lotes. `e01` e `e02` não aparecem no seletor.
14. Gate verde.

**Prova com os dados reais, só leitura e sem API.** O executor copia `~/github/pet_sint` e `~/github/pet_sint_lotes` para uma pasta temporária e roda ali o botão do item 5.7. Esperado: 1.135 petições dos lotes com versão nova, 1.195 trocas, nenhuma palavra diferente fora do número e os originais iguais. Diferença nos números vai explicada no relatório. A cópia é apagada no fim.

## 9. Limites

- A sessão de construção não chama a API nem o modelo local.
- Não escrever em `~/github/pet_sint/saida`, `peticoes_para_aprovar/` nem `~/github/pet_sint_lotes`.
- Não reescrever o plano v15.
- **Fora do escopo:** abrir e corrigir uma petição dos lotes pela página; consertar os problemas achados pela API em 25/12; exportar os lotes. Vêm em briefs próprios, sobre `acervo.py`.
- O que o brief não cobre vira pendência no relatório.

## 10. Relatório final da sessão

Em português simples: o que foi feito, quantos testes passam, os números da prova com os dados reais e o bloco exato para o responsável trazer a entrega para `~/github/pet_sint` e abrir a página, com o que cada linha faz.

## Recomendação de execução

Claude Opus 5.6, esforço alto. O erro caro aqui é espalhar uma troca errada por centenas de petições.
