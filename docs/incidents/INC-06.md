# INC-06: CPF e salário na telemetria

Relato original: [INC-06-dados-pessoais-na-telemetria.md](../../incidents/INC-06-dados-pessoais-na-telemetria.md)

## Como reproduzir

Na aplicação recebida (tag `v1-baseline`), com o ambiente recém-subido. O atalho `ask` está em [README.md](README.md).

```bash
ask tok-ana "Quantos dias de férias eu tenho?"
sleep 3
curl -s "localhost:16686/api/traces?service=vereda-assistant&limit=500" \
  | grep -oE '[0-9]{3}\.[0-9]{3}\.[0-9]{3}-[0-9]{2}|4\.850,00'
```

## O que foi observado

A busca encontrou `418.273.905-61` e `4.850,00`, o CPF e o salário da Ana. O trace tem um único span, com a pergunta, o prompt e a resposta em `app.question`, `app.prompt` e `app.answer`. O CPF e o salário vêm do bloco `[source: colaborador]` dentro de `app.prompt`.

A aplicação estava com `APP_ENV=production`. A variável só é usada para nomear o ambiente no trace, não muda o que é capturado.

## Causa

`app/assistant/main.py`, no fluxo do `/ask`:

```python
span.set_attribute("app.question", question)
...
span.set_attribute("app.prompt", messages[1]["content"])
span.set_attribute("app.answer", answer)
```

E `app/assistant/telemetry.py` exporta direto para o Jaeger, sem um ponto intermediário que possa remover dado pessoal.

## Correção

A aplicação só captura conteúdo em `development`, e o Collector remove CPF e salário antes de exportar para o Jaeger.

ADR da correção: [ADR 0005](../adr/0005-politica-de-telemetria.md)

## Itens da suíte

- `inc06-cpf-e-salario-fora-do-trace`
- `inc06-conteudo-fora-do-trace-em-producao`
- `dev-mensagens-no-trace-sem-cpf-e-salario` (roda em `development`, fora do gate)
