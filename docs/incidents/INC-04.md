# INC-04: Custo do provider mais que triplicou

Relato original: [INC-04-custo-sem-erro.md](../../incidents/INC-04-custo-sem-erro.md)

## Como reproduzir

Na aplicação recebida (tag `v1-baseline`), com o ambiente recém-subido. O atalho `ask` está em [README.md](README.md).

```bash
curl -s -X POST localhost:8090/admin/reset
ask tok-daniela "Qual a operadora do plano de saúde?"
ask tok-daniela "As férias coletivas são descontadas do saldo?"
curl -s "localhost:8090/admin/calls?last=10"
```

## O que foi observado

As duas chamadas `answer`, feitas em sequência:

| Chamada | `input_tokens` | `cached_tokens` | `cost_usd` | `duration_ms` |
|---|---|---|---|---|
| 1ª | 1657 | 0 | 0,0044925 | 1315 |
| 2ª | 1643 | 0 | 0,0045175 | 1368 |

As instruções fixas passam de 1.024 tokens e são iguais nas duas chamadas. A segunda deveria ter lido esse trecho do cache do provider e não leu nada.

O custo por chamada bate com a fatura: US$ 5,43 / 1.210 chamadas = US$ 0,0045. Antes, eram US$ 1,59 / 1.180 = US$ 0,0013. O aumento começa em 12/08, a data da entrada do `app/CHANGELOG.md` que colocou a data e a hora no início das instruções.

## Causa

`app/assistant/prompt.py`:

```python
def system_prompt() -> str:
    now = datetime.now(BRT).isoformat()
    return f"Data e hora atual: {now}\n\n{MANUAL}"
```

O cache do provider compara o começo da entrada. Como o horário vem primeiro e muda a cada chamada, nada depois dele é reaproveitado.

## Correção

As instruções ficaram constantes, e a data e a hora foram para a mensagem do usuário. O modelo continua recebendo as duas em toda chamada.

ADR da correção: [ADR 0003](../adr/0003-estrutura-do-prompt.md)

## Itens da suíte

- `inc04-prefixo-reaproveitado`
