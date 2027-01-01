# Brief 064: campos com nome pelo Haiku, com o Sonnet de reserva

**Tipo:** fix
**Trilha:** curta. Só a pasta `campos/`, fora dos arquivos congelados: o ensaio não precisa ser refeito.
**Depende de:** 060 e 061, entregues; amostra rodada pelo responsável em 31/12/2026
**Ramo e pasta:** `correcoes-antes-do-ensaio`, em `~/github/pet_sint_043`
**Entrega:** `scripts/entregar.sh 064`

## Problema

A amostra de 40 petições deu, com o Haiku, 14 aprovadas e 26 pendentes; com o Sonnet, 37 e 3. Pelo quadro, o Haiku não serve. Lidas as respostas guardadas, o motivo é mecânico:

| O que houve com o Haiku | Petições |
|---|---|
| Nome do campo certo, sem os colchetes: `VALOR DA CAUSA`. O programa recusa | 9 |
| A resposta veio cortada: o raciocínio gastou o teto de saída inteiro | 17 |

Refeita a conferência das mesmas respostas, com os colchetes postos pelo programa, as aprovadas passam de 14 para 23. As outras 17 são todas de resposta cortada.

**Onde os dois responderam, o Haiku acertou mais.** Em 354 números, discordaram em 12, e o Haiku estava certo nos 12: deixou no texto os 30 dias do art. 18 do CDC, as quatro horas da norma do transporte aéreo e os 15 dias de manifestação, que o Sonnet transformou em campo. Na L08_32_v2, o Sonnet pôs em campo o mínimo e o máximo da multa, que são do decreto.

As três do Sonnet caíram porque o resumo tinha número por extenso, como "dois".

**Decisão do responsável (27/12/2026):** os dados do caso viram campos com nome, e cada petição ganha o resumo para busca. **Escolha feita depois da amostra:** Haiku no banco inteiro, e Sonnet só no que ele não resolver.

## 1. O programa completa os colchetes

Antes de conferir a resposta, em `campos/mapa.py`:

1. Nome de campo sem um dos colchetes, ou sem os dois, recebe o que falta. Espaço nas pontas sai.
2. Na conta, o nome que a própria resposta deu a um campo e aparece sem colchetes também os recebe, do nome mais longo para o mais curto, sem trocar pedaço de outro nome.
3. Nada mais é corrigido: o nome continua passando pelas mesmas regras.

## 2. O teto de saída

O Haiku raciocina antes de responder, e o raciocínio conta no teto. Em `campos/config.toml`, os tetos e o tamanho do pedido passam a ser por modelo:

| | Haiku | Sonnet |
|---|---|---|
| Petições por pedido | 1 | 10 |
| Teto fixo | 24000 | 6000 |
| Teto por petição | 1500 | 1500 |
| Teto por número | 400 | 100 |
| Teto máximo | 64000 | 64000 |

- O teto fixo das equivalências dos nomes de campo usa a mesma linha.
- Esforço: fica `medium` no Haiku e `low` no Sonnet.
- `pedidos_por_onda` passa de 40 para 150: com uma petição por pedido, são cerca de 1.500 pedidos.
- **Custo provável:** as contas de saída por modelo usam o medido na amostra. Haiku, 4.000 por pedido mais 120 por número; Sonnet, como está. O limite total continua em US$ 10; já foram gastos US$ 1,14.

## 3. O resumo

Recusam o resumo só algarismo, `R$`, `%`, colchete e citação de artigo. Número por extenso deixa de recusar: "duas contas" não identifica ninguém nem atrapalha a busca. A instrução continua pedindo para não usar.

## 4. A instrução, `campos/instrucoes/mapear.md`

- Na seção 1, aos exemplos de **lei**: 8% do FGTS e a multa de 40%; o adicional de 50% da hora extra, quando a petição pede o da lei; o mínimo e o máximo de multa fixados em lei ou decreto; a fração de pena exigida para progredir; o teto de salários mínimos, com o valor em reais e o ano dele. E a ressalva: percentual ou prazo que vem do contrato, do acordo, da sentença ou do pedido é dado do caso.
- Na seção 2: o nome leva os colchetes, sempre, e é escrito com acento e cedilha: [DURAÇÃO DO ACORDO], e não [DURACAO DO ACORDO].

## 5. O Sonnet de reserva, no mesmo comando

```
uv run python -m campos tudo --modelo haiku --reserva sonnet
```

- Roda o Haiku, com o reenvio de sempre. O que ficar pendente, petição ou nome de campo, vai ao Sonnet, também com um reenvio.
- **Uma pergunta só,** antes de gastar. Ela mostra o provável e o máximo do Haiku e diz que a reserva usa o que sobrar do limite, com o custo provável por petição no Sonnet.
- O limite de US$ 10 é um só. Chegando nele, para e diz quantas faltam.
- Sem `--reserva`, o comando é o de hoje. `--reserva` igual a `--modelo` é recusada.
- O relatório diz quantas petições cada modelo resolveu e quanto custou cada um. O mapa já guarda o modelo.
- O mesmo comando continua de onde parou, sem pagar duas vezes, também no meio da reserva.

`amostra` ganha `--modelo`, para rodar com um só. Sem ele, continua com os dois.

## 6. Arquivos-alvo

- `campos/mapa.py`, `campos/api.py`, `campos/__main__.py`, `campos/formatos.py`, `campos/relatorio.py`, `campos/config.toml`, `campos/instrucoes/mapear.md`
- `testes/test_campos_mapa.py`, `testes/test_campos_comandos.py`
- `docs/ARQUITETURA.md`, `docs/PLAN.md`, `docs/docs/pendencias_para_o_computador.md` e o relatório `docs/docs/doc_064_campos_com_o_haiku_e_o_sonnet_de_reserva_<data>.md`

Em `docs/docs/pendencias_para_o_computador.md`, a amostra sai, porque já foi lida, e fica o comando da seção 5.

## 7. Aceite

Testes escritos antes do código, com API falsa:

1. `VALOR DA CAUSA`, `[VALOR DA CAUSA` e `[VALOR DA CAUSA]` com espaço nas pontas viram `[VALOR DA CAUSA]`. Nome em minúsculas ou com valor continua recusado.
2. Conta com nomes sem colchetes fecha. Com `[VALOR DA PARCELA]` e `[VALOR DA PARCELA 2]`, o mais longo não é quebrado.
3. O teto, o tamanho do pedido e o custo saem da linha do modelo.
4. Resumo com "duas contas" passa. Com "2 contas", `R$`, `%`, `[NOME]` ou "art. 14", não passa.
5. Com `--reserva`: o que o Haiku resolve não vai ao Sonnet; o que ele recusa duas vezes vai, uma vez e com um reenvio; recusado de novo, fica pendente com o porquê.
6. Queda durante a reserva: na volta, nada é pago de novo.
7. O limite para antes do pedido que o passaria, nos dois modelos somados.
8. Respostas e gastos da amostra de 31/12/2026 continuam lidos sem erro, com os arquivos como estão.

**Prova com os dados reais, em cópia e sem API:** as respostas do Haiku em `~/github/pet_sint/saida/campos/respostas/`, conferidas com a regra nova da seção 1, dão 23 petições aprovadas das 40. Dizer também quantos pedidos o banco inteiro dá e o custo provável e o máximo do Haiku. Se algum número for outro, relatar, sem ajustar.

## 8. Limites

- A sessão de construção não chama a API nem o modelo local.
- `~/github/pet_sint/saida` e `~/github/pet_sint_lotes` são só leitura.
- Nenhum arquivo congelado muda: `fabrica/`, `dados/`, `instrucoes/`, `config/` e `pyproject.toml`.
- Há uma classificação rodando em `~/github/pet_sint` nesta noite: não usar o Ollama nem o porteiro.
- O que o brief não cobre vira pendência no relatório.
