# Changelog do assistente

## 2026-12-31
- Os caches de resposta são separados por empresa (INC-01) e não guardam respostas sobre o próprio colaborador (INC-02).
- Remover ou alterar um documento atualiza o índice e descarta as respostas guardadas da empresa (INC-03).
- A data e a hora atuais saíram do início das instruções e foram para a mensagem do usuário, para o provider voltar a reaproveitar o prefixo (INC-04).
- Documento com instrução ao assistente ou pedido de senha é recusado com 422. O contexto e a resposta passam pela mesma verificação (INC-05).
- Traces com um span por etapa, enviados ao OpenTelemetry Collector. O conteúdo só é capturado em development, e CPF e salário são removidos antes do Jaeger (INC-06).

## 2026-08-12
- O assistente passa a receber a data e a hora atuais no início das instruções do modelo. Pedido do produto: responder perguntas que dependem do dia, como prazos de solicitação de férias.

## 2026-07-20
- Cache semântico de respostas no pgvector: perguntas parecidas reaproveitam uma resposta já gerada (similaridade mínima de 0,92). Objetivo: reduzir custo e tempo de resposta.

## 2026-07-01
- Cache exato de respostas: a mesma pergunta não chama o modelo de novo.

## 2026-06-10
- O RH de cada empresa publica e revoga documentos pelo painel (`/admin/documents`), com reindexação automática.

## 2026-05-15
- Traces enviados ao Jaeger com a pergunta, o prompt e a resposta, para facilitar o atendimento do suporte.

## 2026-05-02
- Lançamento do assistente para as duas primeiras empresas clientes: Padaria Estrela e Metalúrgica Boreal.
