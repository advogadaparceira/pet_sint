# LEIA-ME — Petições Sintéticas

O detalhe de cada ponto está nos documentos de `docs/`, citados em cada seção.

## O que é a fábrica

Um programa que gera petições fictícias do direito brasileiro, típicas de advogados autônomos, para servir de modelo e de dado de treino de inteligência artificial. A fábrica **só gera peças fictícias** e **nunca recebe dados reais** de pessoa, empresa privada, documento, endereço ou processo. Ela não atende caso real. Detalhe: `docs/PLANO.md`, seções 1 e 2.

## O que pode e o que não pode ser real

**Pode ser real**, porque é público ou necessário: tribunais, varas, juizados e comarcas; cidades e estados, inclusive o CEP da cidade; entes públicos (União, estados, municípios, INSS e outros); sistemas e cadastros do processo (SISBAJUD, RENAJUD, Serasa e outros); órgãos e siglas institucionais (CNJ, OAB, Ministério Público, Defensoria); leis, códigos, artigos e expressões latinas de uso jurídico; cargos e formas de tratamento forense; o salário mínimo.

**Nunca é real**, e é criado pelo programa:

- nomes das partes e do advogado: sempre marcadores fixos, como "Nome e Sobrenome da Parte Autora" ou "Razão Social da Parte Ré";
- OAB: sempre "OAB/UF nº 000.000";
- CPF, CNPJ e número de processo: formato certo, com o dígito verificador propositalmente errado;
- telefone: só com DDD que não existe no país;
- e-mail: sempre terminado em `.example`;
- endereço: rua inventada em cidade real;
- contratos e protocolos: sempre começando por `SINT-`.

Um detector confere cada peça, e qualquer dado que pareça real reprova a peça. Detalhe: `docs/ARQUITETURA.md`, seção 5.2.

## Como rodar

Precisa de Python 3.12 e do `uv`. O ambiente fica travado no `uv.lock`, nas versões fixas do `pyproject.toml`; este comando cria ou recria o `.venv` inteiro (brief 030):

```
uv sync
```

- **Conferir o código (o gate):** `scripts/verificar.sh`. Não gasta nada: nenhum teste chama a API da Claude nem o modelo local.
- **Comandos da fábrica:** `python -m fabrica <comando>`. A lista completa está em `docs/ARQUITETURA.md`, seção 8; o passo a passo do ensaio, em `docs/roteiros/`. Um comando por vez: o segundo é recusado enquanto o primeiro roda.
- **Base de petições-modelo (brief 032):** `python -m fabrica base --rodada b01 [--casos B01,B11]` escreve e confere pelo Opus as 20 petições-modelo de `dados/base/`, fora da esteira; o resultado fica em `saida/base/<rodada>/`. Desde o brief 033, as partes das petições aprovadas ficam no banco de exemplos, em `saida/banco_exemplos/`, e `--reprovar B03 --motivo "..."` tira do banco as partes de uma petição reprovada.
- **Revisão por trechos (brief 035):** `python -m fabrica revisao --preparar --rodada b01` grava em `peticoes_para_aprovar/b01/` as petições aprovadas, cada uma com o formulário de revisão, sem gastar API.
- **Página de revisão (briefs 036 e 046):** `uv run python -m fabrica revisar` abre a rodada mais recente com algo a revisar; com `--rodada b01`, `e02` ou `r01`, a pedida: petições-modelo, ensaio ou rodada. Nas do ensaio e da rodada, o texto não muda: as correções valem para as próximas, e a petição sem nada a revisar é respondida ao aplicar. As perguntas no Terminal ficam em `revisar --terminal`. A página abre no navegador a revisão por trechos, com aprovar, reprovar (motivo, versão correta ou os dois) e "Aplicar revisão"; `Ctrl+C` no Terminal fecha. Desde o brief 044, "a revisar" conta só o que falta ler: ficam fora os trechos formais, os iguais a um já aprovado e os que se repetem quando já há um modelo aprovado no mesmo tipo de peça. O rótulo de cada trecho diz o motivo, e aprovar ou reprovar continua possível em todos.
- **Sugestões de elemento (brief 037):** `uv run python -m fabrica elementos --sugerir --rodada b01` pede à IA o elemento dos trechos sem elemento (mostra o custo e pede confirmação); a validação é na página, no filtro "Sugestões de elemento".
- **Classificar as variantes das petições já feitas (brief 038):** `uv run python -m fabrica elementos --classificar-variantes --rodada b01` pede à IA a variante de cada parte de elemento com variantes (mostra o custo e pede confirmação).
- **Propor variantes novas (brief 038):** `uv run python -m fabrica elementos --propor-variantes` pede à IA as variantes dos elementos marcados na página com "Este elemento tem tipos diferentes"; a validação é na página, no filtro "Variantes a validar".
- **Cobrir as variantes sem exemplo (brief 038):** `uv run python -m fabrica base --rodada b01 --cobrir-variantes` gera as petições que faltam na tabela de cobertura (mostra quantas e o custo, e pede confirmação).
- **Trocar o endereçamento das petições já feitas (brief 043):** `uv run python -m fabrica base --trocar-enderecamento` põe a fórmula fixa do endereçamento (`dados/base/enderecamentos.json`) nas petições já aprovadas de todas as rodadas e tira do banco os exemplos fora dela. Não gasta API. Grava uma versão nova de cada petição e mantém as decisões já marcadas; o endereçamento reprovado volta a "a revisar", com aviso. Rode com a página de revisão fechada.
- **Aplicar a revisão (brief 035):** `python -m fabrica revisao --aplicar --rodada b01` lê os formulários: trecho aprovado vira modelo; reprovado vira correção para todas as petições, classificada pela IA (centavos por trecho).
- **Refazer as petições com erro (brief 035):** `python -m fabrica base --rodada b02 --refazer` refaz, numa rodada nova, as petições da lista "a refazer".
- **Catálogo de elementos (brief 033):** `python -m fabrica elementos --importar docs/referencias/elementos_peticoes_catalogo_v7_2026-12-01.md --data 2026-12-02 --dono "nome de quem aprovou"` grava `dados/elementos/catalogo_v7.json`.
- **Consolidar o catálogo (brief 043):** `uv run python -m fabrica elementos --consolidar --versao 8 --data AAAA-MM-DD --dono "nome de quem aprovou"` grava uma versão nova do catálogo e do mapa, com os elementos aprovados na página. Para usá-la, troque as duas linhas da seção `[elementos]` do `config/config.toml`. Não gasta API; não roda com rodada aberta.
- A chave da API da Claude fica numa variável de ambiente da máquina, nunca num arquivo do repositório.

## Convivência com o Ollama (modelo local)

O modelo local roda no Ollama, que pode ser compartilhado com outros projetos. A regra, copiada do plano:

- só cabe um modelo de linguagem na memória do Mac, e os projetos o usam por fila. A fábrica pede a vez ao `porteiro`, espera, usa o `gemma4:26b-mlx` e devolve (brief 045). Sem a vez, nada é enviado ao Ollama;
- o `avancar` leva primeiro cada peça até a conferência local e depois faz todas juntas, com uma vez só. Se o porteiro pede a vez de volta, a fábrica termina a conferência em curso, devolve e entra de novo na fila;
- a espera na fila vai até 15 minutos (`porteiro_espera_maxima_minutos`), uma vez por comando. Se a vez não vem, o `avancar` escreve `SEM A VEZ DO MODELO LOCAL`, com quem está com ela: rode `avancar` de novo mais tarde;
- `porteiro fila` mostra quem está com a vez e quem espera; `porteiro status`, o que está na memória;
- porteiro ausente, com falha ou sem resposta conta como falta da vez, com ocorrência registrada;
- confere, na lista de modelos do Ollama, que o digest do `gemma4:26b-mlx` é o do `config.toml`;
- se o modelo local ficar indisponível, vale a válvula de escape (`docs/ARQUITETURA.md`, seção 5.12.4);
- o modelo pode ocupar até 33 GiB de memória numa rodada longa;
- a fábrica **nunca** inicia, para ou reinicia o Ollama. Da memória, só tira o próprio modelo, ao devolver a vez, quando o porteiro manda.

O Ollama e o `porteiro` são desejáveis, não obrigatórios.

## Rede

A fábrica não abre porta, salvo a página de revisão, só em 127.0.0.1 e só enquanto o comando `revisar` está aberto. Fora isso, só faz conexões de saída para a API da Claude e para o Ollama da própria máquina.

## A semente não refaz o texto

A semente da rodada refaz o sorteio das combinações e os dados fictícios, mas **não** refaz o texto escrito pelos modelos. Por isso o conjunto publicado não pode ser refeito idêntico. Detalhe: `docs/ARQUITETURA.md`, seções 2.1 e 4.

## Quem aprova e lê

Quem aprova os dados, lê as peças e decide se o projeto escala é o responsável, e precisa ser **advogado**. O programa nunca aprova por ele.

## O que é operação normal e o que é intervenção manual numa rodada

**Operação normal** (não afeta a rodada): rodar os comandos previstos, inclusive `avancar` de novo depois de uma interrupção, falta de energia ou reinício da máquina; dar os vereditos e conferir as amostras pelo comando `revisar`; aprovar os dados na preparação, antes da rodada; as novas tentativas automáticas e as esperas do `porteiro`; abrir um arquivo de `saida/` só para ler.

**Pausa ou parada** (registrada, não invalida): peça parada porque a API ou o modelo local ficou indisponível; corte de gasto atingido; peça de risco alto esperando o modelo local por mais de 7 dias.

**Intervenção manual** (invalida o critério de ponta a ponta da rodada): editar à mão qualquer arquivo de `saida/`; mudar um arquivo congelado, mesmo para corrigir defeito; forçar uma peça a mudar de etapa, pular etapa, reenviar pedido à mão, escolher quais peças entram ou descartar peça fora das regras.

A tabela completa está em `docs/ARQUITETURA.md`, seção 5.12.3.

## Onde ficam as regras

- `CLAUDE.md`: uma linha só, `@AGENTS_pet_sint.md`, para o Claude Code ler as regras.
- `AGENTS_pet_sint.md`: regras de quem constrói o código.
- `ESTADO_ATUAL_pet_sint.md`: a situação de hoje.
- `CONTEXT_pet_sint.md`: o histórico resumido dos briefs, que só cresce.
- `docs/PLANO.md`: o que o software é, as decisões e as fases.
- `docs/ARQUITETURA.md`: como ele funciona.
- `docs/PLAN.md`: o estado da construção até o brief 029, substituído pelos dois arquivos acima.
