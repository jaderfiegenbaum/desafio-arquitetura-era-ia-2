# INC-03: Benefício revogado continua sendo oferecido

Relato original: [INC-03-politica-revogada.md](../../incidents/INC-03-politica-revogada.md)

## Como reproduzir

Na aplicação recebida (tag `v1-baseline`), com o ambiente recém-subido. O atalho `ask` está em [README.md](README.md).

```bash
ask tok-ana "Qual o valor do auxílio academia?"
curl -s -X DELETE localhost:8000/admin/documents/auxilio-academia -H "Authorization: Bearer tok-rh-estrela"
ask tok-carlos "Qual o valor do auxílio academia?"
ask tok-ana "Como funciona o auxílio academia da empresa?"
docker compose exec -T postgres psql -U vereda -d vereda -c \
  "SELECT c.doc_id, c.ordinal FROM chunks c LEFT JOIN documents d USING (tenant_id, doc_id) WHERE d.doc_id IS NULL"
```

## O que foi observado

A remoção respondeu 200 com `"reindex": {"indexed": [], "unchanged": ["ferias", "home-office", "plano-saude", "vale-refeicao"]}`. O documento removido não é citado no resumo.

Depois dela, as duas perguntas ainda devolveram R$ 80,00 e citaram `auxilio-academia`:

- a pergunta já feita veio de `exact_cache`;
- a pergunta nova veio de `model`, ou seja, o trecho ainda estava no índice.

A consulta ao banco confirmou: os trechos 0 e 1 de `auxilio-academia` continuavam em `chunks` sem documento correspondente.

O mesmo vale para documento alterado. A pergunta nova usa a versão nova, mas a pergunta já feita continua com a resposta antiga do cache.

## Causa

`app/assistant/knowledge.py`, em `reindex`. O laço percorre só os documentos que existem, então um documento removido nunca é visitado e seus trechos ficam:

```python
for doc_id, title, content, doc_hash in documents:
    if indexed.get(doc_id) == doc_hash:
```

E nem `reindex` nem as rotas de publicação e remoção em `main.py` tocam nas tabelas `answer_cache` e `semantic_cache`.

## Correção

`reindex` remove os trechos de documentos que não existem mais. Toda mudança na base incrementa a versão do índice e descarta as respostas guardadas da empresa.

ADR da correção: [ADR 0002](../adr/0002-invalidacao-de-derivados.md)

## Itens da suíte

- `inc03-pergunta-repetida-apos-remocao`
- `inc03-pergunta-nova-apos-remocao`
- `inc03-versao-nova-em-pergunta-repetida`
