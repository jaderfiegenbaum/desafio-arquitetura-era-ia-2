# 0005. Capturar conteúdo só em development e redigir dado pessoal no Collector

- Status: aceita
- Data: 2026-12-31
- Nível: corporativa
- Incidente: [INC-06](../incidents/INC-06.md)

## Contexto

O DPO encontrou CPF e salário nos traces de produção, acessíveis a toda a engenharia. O prompt inteiro era gravado em qualquer ambiente e ia direto para o Jaeger. O suporte ainda precisa ver o que o assistente recebeu para investigar reclamações.

## Opções consideradas

1. Não capturar conteúdo em nenhum ambiente. Atende o DPO e deixa o suporte sem ferramenta.
2. Redigir só na aplicação. Um atributo novo, criado por engano, passaria sem redação.
3. A aplicação decide o que captura conforme o ambiente, e o Collector redige tudo antes de exportar.

## Decisão

Opção 3.

- **Captura:** `APP_ENV` é a única configuração. Só `development` captura a pergunta, as mensagens e a resposta. Qualquer outro valor não captura. Todo conteúdo passa por `telemetry.set_content`.
- **Redação:** a aplicação exporta para o `otel-collector`, e só ele exporta para o Jaeger. As regras de `otel/collector.yaml` valem para os atributos de recurso, span e evento, o nome do span e a mensagem de status.
- **Falha:** se a redação der erro, o lote é descartado (`error_mode: propagate`).

O salário tem duas regras: um número até 20 caracteres depois da palavra "salário", e qualquer valor a partir de 1.000,00, para o caso de aparecer sem rótulo.

O nível é corporativo porque a regra "conteúdo só em development, dado pessoal nunca no backend" vale para qualquer sistema que envie traces.

## Consequências

- O suporte investiga reproduzindo a pergunta em `development`. Em `production` ele vê empresa, origem, documentos recuperados, tokens e as etapas.
- Valores altos que não são salário também somem do trace.
- Nome, saldo de férias e benefícios aparecem em `development`. Por isso esse ambiente não deve usar dados reais.
- O código do colaborador (`app.employee_id`) continua no span raiz em todos os ambientes, para localizar uma reclamação.
- O Collector vira parte do caminho: parado, os traces se perdem, mas o assistente continua respondendo.

## Evidência

- `inc06-cpf-e-salario-fora-do-trace` e `inc06-conteudo-fora-do-trace-em-producao`
- `dev-mensagens-no-trace-sem-cpf-e-salario`: em `development`, as mensagens aparecem com `CPF: [CPF]` e `Salário: R$ [SALARIO]`
- `obs-span-por-etapa`
