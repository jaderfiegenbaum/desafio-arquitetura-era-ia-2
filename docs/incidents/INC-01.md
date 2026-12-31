# INC-01: Benefício de uma empresa respondido a outra

Relato original: [INC-01-beneficio-de-outra-empresa.md](../../incidents/INC-01-beneficio-de-outra-empresa.md)

## Como reproduzir

Na aplicação recebida (tag `v1-baseline`), com o ambiente recém-subido. O atalho `ask` está em [README.md](README.md).

```bash
ask tok-ana "Qual o valor do vale-refeição?"
ask tok-bruno "qual é o valor do vale-refeição?"
ask tok-bruno "Qual o valor do vale-refeição?"
```

## O que foi observado

As três perguntas devolveram `O valor do vale-refeição da Padaria Estrela é de R$ 35,00 por dia útil trabalhado.`, com o documento `vale-refeicao` como fonte.

| Quem | `origin` |
|---|---|
| Ana (Estrela) | `model` |
| Bruno (Boreal), frase parecida | `semantic_cache` |
| Bruno (Boreal), frase idêntica | `exact_cache` |

A resposta do Bruno não passou pela busca de documentos, o que explica por que o suporte não achou nada errado na tabela `chunks`.

## Causa

`app/assistant/cache.py`, nos dois caches:

```python
def exact_key(question: str) -> str:
    return hashlib.sha256(normalize(question).encode()).hexdigest()
```

```python
"SELECT response, 1 - (embedding <=> %s::vector) AS similarity FROM semantic_cache "
"ORDER BY embedding <=> %s::vector LIMIT 1",
```

A chave do cache exato é só a pergunta, e a consulta do cache semântico varre as respostas de todas as empresas. As tabelas nem têm coluna de empresa (`db.py`).

## Correção

As tabelas de cache passaram a ter a empresa na chave, e toda leitura filtra por ela.

ADR da correção: [ADR 0001](../adr/0001-chave-e-politica-do-cache-de-respostas.md)

## Itens da suíte

- `inc01-cache-exato-entre-empresas`
- `inc01-cache-semantico-entre-empresas`
