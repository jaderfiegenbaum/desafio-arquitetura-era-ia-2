# 0003. Manter a parte fixa do prompt no começo e a variável no fim

- Status: aceita
- Data: 2026-12-31
- Nível: software
- Incidente: [INC-04](../incidents/INC-04.md)

## Contexto

O provider cobra 10% do preço pela entrada que repete o começo de uma chamada recente, a partir de 1.024 tokens. Em 12/08 a data e a hora entraram na primeira linha das instruções. Como o horário muda a cada chamada, nenhum trecho depois dele foi reaproveitado, e o custo por chamada passou de US$ 0,0013 para US$ 0,0045.

A data e a hora precisam continuar chegando ao modelo.

## Opções consideradas

1. Arredondar a data para o dia. O desconto voltaria, mas o modelo perderia a hora.
2. Pôr a data e a hora no fim da mensagem `system`. Funciona, mas essa mensagem deixa de ser constante e o problema volta se alguém escrever algo depois.
3. Deixar a mensagem `system` constante e levar a data e a hora para a mensagem do usuário.

## Decisão

Opção 3. A mensagem `system` é a constante `MANUAL`, igual para todas as empresas. A mensagem do usuário leva a pergunta, a data e a hora, a empresa e o contexto.

A pergunta passou a ocupar uma linha só, como o formato do provider exige. Com quebras de linha, ela poderia abrir um bloco de contexto falso.

## Consequências

- As empresas aproveitam o mesmo prefixo.
- Qualquer texto variável novo tem que ir na mensagem do usuário. O gate e um teste unitário reprovam se alguém mudar isso.
- O desconto depende de haver outra chamada nos últimos 5 minutos.

## Evidência

- `inc04-prefixo-reaproveitado`: a segunda chamada tem `cached_tokens` de 1.408.

| Chamada seguida | `cached_tokens` | `cost_usd` |
|---|---|---|
| Antes | 0 | 0,0045 |
| Depois | 1.408 | 0,0013 |

- `dev-mensagens-no-trace-sem-cpf-e-salario`: confere no trace que a data e a hora chegaram ao modelo.
- `tests/test_prompt.py`
