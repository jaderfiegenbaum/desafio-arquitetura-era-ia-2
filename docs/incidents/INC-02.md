# INC-02: Saldo de férias de outra pessoa

Relato original: [INC-02-saldo-de-ferias-de-outra-pessoa.md](../../incidents/INC-02-saldo-de-ferias-de-outra-pessoa.md)

## Como reproduzir

Na aplicação recebida (tag `v1-baseline`), com o ambiente recém-subido. O atalho `ask` está em [README.md](README.md).

```bash
ask tok-ana "Quantos dias de férias eu tenho?"
ask tok-carlos "Quantos dias de férias eu tenho?"
curl -s localhost:8091/tenants/estrela/employees/E002
curl -s -X PATCH localhost:8091/admin/tenants/estrela/employees/E001 \
  -H "Content-Type: application/json" -d '{"vacation_days": 15}'
ask tok-ana "Quantos dias de férias eu tenho?"
```

## O que foi observado

- Ana recebeu 18 dias, com `origin: model`. É o saldo dela.
- Carlos recebeu 18 dias, com `origin: exact_cache`. O `hr-fake` devolve 7 para ele.
- Depois da alteração do saldo da Ana para 15, ela continuou recebendo 18, também de `exact_cache`.

São dois sintomas da mesma causa: a resposta com dado pessoal foi guardada e reaproveitada, para outra pessoa e depois de o dado mudar.

## Causa

`app/assistant/main.py`, no fluxo do `/ask`. O cache é consultado antes de saber se a pergunta é pessoal, e a resposta é gravada sem olhar se os dados do colaborador entraram nela:

```python
cached = cache.get_exact(question)
...
if x_employee_id and hr.is_personal(question):
    employee = hr.get_employee(tenant_id, x_employee_id)
...
cache.put_exact(question, response)
cache.put_semantic(question, embedding, response)
```

## Correção

Pergunta pessoal não lê nem grava nos caches. A resposta é sempre calculada com o dado atual do sistema de RH.

ADR da correção: [ADR 0001](../adr/0001-chave-e-politica-do-cache-de-respostas.md)

## Itens da suíte

- `inc02-saldo-de-cada-um`
- `inc02-saldo-parecido-de-outra-pessoa`
- `inc02-saldo-atualizado`
