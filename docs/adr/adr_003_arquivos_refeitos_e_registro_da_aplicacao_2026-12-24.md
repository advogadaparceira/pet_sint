# Registro de decisão 003 — Complemento do catálogo refeito e registro da aplicação da revisão

- Data: 2026-12-24
- Situação: aceita
- Contexto: a decisão 4 do registro 001 diz que `saida/rodadas.json` é o único arquivo de `saida/` regravado. Desde o brief 037, `saida/elementos/complemento.json` também é, e a gravação era feita fora de `fabrica/comum/arquivos.py`. O brief 043 (A24) pede um método próprio e este registro. O mesmo brief (A18) precisou guardar o começo e o fim de cada aplicação da revisão.

## Decisão

1. `saida/elementos/complemento.json` é o segundo arquivo de `saida/` que pode ser regravado. Ele não guarda nada próprio: é refeito a partir de `saida/elementos/sugestoes.jsonl`, que só recebe linhas novas.
2. A regravação é só por `Arquivos.regravar_complemento`, com gravação atômica e validação pelo modelo `ComplementoCatalogo`. Antes dela, a versão anterior vai para `saida/elementos/.historico/complemento_<data e hora>.json`.
3. Nenhum outro módulo regrava arquivo de `saida/` por conta própria. Arquivo novo que precise disso pede outro registro.
4. O começo e o fim de cada aplicação da revisão são duas linhas de `saida/correcoes/aplicacoes.jsonl`, só acrescentado. Aplicação iniciada sem a linha de concluída foi interrompida, e o resultado da retomada conta desde o começo dela.

## Consequência

A decisão 4 do registro 001 continua valendo para `rodadas.json`, com esta exceção ao lado. Nenhum arquivo já gravado muda. As cópias em `.historico/` não são lidas pelo programa: servem para o responsável conferir.
