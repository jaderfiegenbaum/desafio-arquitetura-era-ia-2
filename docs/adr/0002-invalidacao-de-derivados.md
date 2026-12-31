# 0002. Descartar índice e respostas derivadas quando a base muda

- Status: aceita
- Data: 2026-12-31
- Nível: solução
- Incidente: [INC-03](../incidents/INC-03.md)

## Contexto

O RH da Estrela removeu o documento do auxílio academia e o assistente continuou oferecendo R$ 80,00. Havia duas cópias do conteúdo: os trechos em `chunks`, porque `reindex` só percorria documentos existentes, e as respostas nos dois caches, que ninguém limpava. Documento alterado tinha o segundo problema também.

## Opções consideradas

1. Prazo de validade no cache. A informação revogada continuaria sendo dada até o prazo vencer.
2. Apagar só as respostas que citam o documento alterado. Não cobre a resposta que deveria mudar por causa de um documento novo, como um "Não encontrei" guardado antes da publicação.
3. Descartar todas as respostas da empresa a cada mudança na base dela.

## Decisão

Opção 3, com uma versão do índice por empresa.

- `reindex` compara o índice com os documentos e corrige a diferença: indexa o que é novo ou mudou e remove os trechos sem documento. Rodar de novo sem mudança não faz nada.
- A troca dos trechos, o incremento de `index_version` e a limpeza dos caches da empresa acontecem na mesma transação.
- Os caches só devolvem respostas da versão atual. O `/ask` lê a versão antes de buscar os trechos. Se a base mudar no meio da requisição, a resposta calculada com o índice antigo é gravada com a versão antiga e nunca é servida.

Só apagar os caches não bastaria: a requisição em andamento gravaria a resposta velha logo depois da limpeza.

## Consequências

- Cada publicação esvazia o cache da empresa, e as perguntas seguintes voltam ao modelo. O RH publica poucas vezes por mês, e uma chamada custa cerca de US$ 0,001.
- A outra empresa não é afetada.
- Uma falha entre apagar o documento e reindexar deixa trechos sem documento até a próxima publicação, que os remove.

## Evidência

- `inc03-pergunta-repetida-apos-remocao`, `inc03-pergunta-nova-apos-remocao` e `inc03-versao-nova-em-pergunta-repetida`
- A resposta do `DELETE` traz `"removed": ["auxilio-academia"]`.
- Trechos sem documento, que deve devolver zero:

```bash
docker compose exec -T postgres psql -U vereda -d vereda -c \
  "SELECT count(*) FROM chunks c LEFT JOIN documents d USING (tenant_id, doc_id) WHERE d.doc_id IS NULL"
```
