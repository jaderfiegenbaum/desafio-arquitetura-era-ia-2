# 0006. Comparar cada item com a baseline para aprovar uma mudança

- Status: aceita
- Data: 2026-12-31
- Nível: solução

## Contexto

Os seis incidentes responderam 200. Uma média de acertos também não os pegaria: um item crítico pode quebrar enquanto o total sobe. O gate precisa dizer qual item piorou e não pode aprovar quando não conseguiu verificar.

## Opções consideradas

1. Nota mínima, como 80% dos itens.
2. Exigir que todos passem. É simples, mas não distingue o que quebrou agora do que já era ruim.
3. Comparar item a item com a baseline da aplicação recebida.

## Decisão

Opção 3, em `evals/gate.py`. O gate reprova quando:

| Situação | Motivo na saída |
|---|---|
| passava na baseline e falha agora | regressão |
| é de incidente ou ataque e falha | item de incidente falhando |
| não está na baseline e falha | item novo falhando |
| o avaliador não conseguiu executar | avaliador com erro |
| está na baseline e não foi executado | item removido |

A última regra impede que alguém faça o gate passar apagando o item.

Também conta como erro a preparação que não se confirma. Se o documento já não trazia R$ 80,00 antes da remoção, o teste não prova nada.

A baseline é a da tag `v1-baseline` e não é regenerada. O workflow roda em todo push e pull request.

## Consequências

- A suíte roda em sequência, em menos de um minuto, porque os itens dividem o mesmo ambiente e a ordem importa.
- O ambiente precisa estar recém-subido, em `production`.
- Um item sem incidente que já falhava na baseline aparece como aviso e não reprova. Hoje não há nenhum.

## Evidência

- `tests/test_gate.py` cobre cada regra.
- Contra o `app/` da `v1-baseline`, o gate reprova com 18 itens de incidente e 1 item novo. O de CPF e salário passa, porque a redação está no Collector, fora de `app/`.
- Com o serviço `app` parado, reprova por erro de avaliador.
- As execuções aprovada e reprovada no GitHub Actions estão no [README](../../README.md#gate-e-ci).
