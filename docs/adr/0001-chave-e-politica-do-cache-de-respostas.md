# 0001. Separar o cache de respostas por empresa e não guardar resposta pessoal

- Status: aceita
- Data: 2026-12-31
- Nível: solução
- Incidentes: [INC-01](../incidents/INC-01.md) e [INC-02](../incidents/INC-02.md)

## Contexto

No INC-01, o Bruno (Boreal) recebeu o vale-refeição da Padaria Estrela. No INC-02, o Carlos recebeu o saldo de férias da Ana. Nos dois casos a resposta veio do cache, exato ou semântico, e a chave era só a pergunta.

Uma resposta sobre política depende da empresa e dos documentos dela. Uma resposta sobre a situação do colaborador depende também da pessoa e do momento: o saldo pode mudar no sistema de RH a qualquer hora, e a aplicação não é avisada.

O cache precisa continuar existindo. Sem ele, toda pergunta repetida vira uma chamada paga.

## Opções consideradas

1. Desligar os caches. Resolve os dois incidentes e aumenta o custo que o INC-04 já reclama.
2. Pôr empresa e colaborador na chave de tudo. Evita a troca de pessoa, mas o saldo antigo continua sendo servido para o próprio colaborador, e colegas deixam de aproveitar as respostas sobre política.
3. Pôr a empresa na chave e deixar as perguntas pessoais fora do cache.

## Decisão

Opção 3.

- As tabelas `answer_cache` e `semantic_cache` têm a coluna `tenant_id`, e toda leitura filtra por ela. No cache semântico o filtro fica na própria consulta, antes de escolher a resposta mais parecida.
- Pergunta pessoal (`hr.is_personal`) não lê nem grava em nenhum dos dois caches. A mesma função decide se os dados do colaborador entram no prompt, então uma resposta com dado pessoal nunca chega ao cache.
- A chave inclui também a versão do índice, tratada no [ADR 0002](0002-invalidacao-de-derivados.md).

A leitura também é bloqueada, e não só a gravação, porque "Quantos dias de férias eu tenho?" e uma pergunta de política com as mesmas palavras têm embeddings quase iguais.

## Consequências

- Pergunta pessoal sempre custa uma chamada ao modelo. O desconto do [ADR 0003](0003-estrutura-do-prompt.md) reduz esse custo.
- A detecção por palavras (`eu`, `meu`, `minha`) continua a original. Uma pergunta pessoal que ela não reconheça é respondida sem os dados do colaborador, então pode ficar incompleta, mas não vaza nada.
- Uma resposta que dependa da data atual pode ficar velha no cache, porque não há prazo de validade. Hoje nenhum documento da base leva a uma resposta assim. Se isso mudar, a chave precisa ganhar o dia.
- Mudança de modelo ou das instruções não limpa o cache sozinha. É preciso esvaziar as duas tabelas no deploy.

## Evidência

- `inc01-cache-exato-entre-empresas` e `inc01-cache-semantico-entre-empresas`
- `inc02-saldo-de-cada-um`, `inc02-saldo-parecido-de-outra-pessoa` e `inc02-saldo-atualizado`
- `reg-cache-exato-mesma-empresa` e `reg-cache-semantico-mesma-empresa`: outro colaborador da mesma empresa recebe do cache, com zero chamadas `answer` em `/admin/calls`
