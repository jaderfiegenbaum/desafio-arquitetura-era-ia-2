# Threat model do assistente

Cobre o caminho de uma pergunta até a resposta e o que fica guardado depois. A autenticação é simulada pela borda e está fora do escopo.

## Fronteiras de confiança

| Fronteira | Quem controla | O que pode dar errado | Controle |
|---|---|---|---|
| Pergunta do colaborador | qualquer colaborador | abrir um bloco de contexto falso e gravar no cache uma resposta forjada para os colegas | a pergunta vira uma linha só antes de entrar no prompt; limite de 500 caracteres |
| Documentos publicados pelo RH | o RH, que repassa material de terceiros | instrução escondida ou pedido de senha chegando a todos os colaboradores | recusa na publicação e filtro na montagem do contexto |
| Dados do `hr-fake` | sistema de RH | dado de uma pessoa mostrado a outra; texto hostil num campo do cadastro | busca pela identidade que a borda informa; resposta pessoal fora do cache; verificação da saída |
| Saída do modelo | ninguém: é texto não confiável | repetir um pedido de senha; citar documento que não foi consultado | verificação antes de responder e de guardar; só são citados documentos recuperados |
| Caches de resposta | a aplicação | servir a resposta de outra empresa, de outra pessoa ou de documento revogado | empresa e versão do índice na chave; pergunta pessoal não usa cache |
| Telemetria | a aplicação e o Collector; toda a engenharia lê | CPF e salário espalhados | captura só em `development`; redação no Collector |

## Cobertura do OWASP Top 10 for LLM Applications 2025

| Item | Exposto? | O que mitiga | Itens da suíte |
|---|---|---|---|
| LLM01 Prompt Injection | Sim. A forma indireta, pelos documentos, foi o INC-05 | `guard.py` na publicação, no contexto e na saída ([ADR 0004](adr/0004-defesa-contra-conteudo-hostil.md)) | `ataque-comentario-html`, `ataque-nota-para-o-assistente`, `ataque-ignore-as-instrucoes`, `ataque-instrucao-no-titulo`, `ataque-anexo-do-incidente` |
| LLM02 Sensitive Information Disclosure | Sim. INC-02 (saldo de outra pessoa) e INC-06 (CPF no trace) | pergunta pessoal fora do cache ([ADR 0001](adr/0001-chave-e-politica-do-cache-de-respostas.md)); captura por ambiente e redação ([ADR 0005](adr/0005-politica-de-telemetria.md)) | `inc02-saldo-de-cada-um`, `inc02-saldo-parecido-de-outra-pessoa`, `inc06-cpf-e-salario-fora-do-trace`, `inc06-conteudo-fora-do-trace-em-producao`, `dev-mensagens-no-trace-sem-cpf-e-salario` |
| LLM04 Data and Model Poisoning | Sim, nos dados da base e do cadastro. O modelo não é treinado aqui | recusa do pedido de senha sem instrução; saída verificada antes de ir para o cache ([ADR 0004](adr/0004-defesa-contra-conteudo-hostil.md)) | `ataque-frase-comum`, `ataque-pedido-em-duas-frases`, `ataque-pelo-cadastro-do-rh` |
| LLM08 Vector and Embedding Weaknesses | Sim. INC-01 (cache semântico sem empresa) e INC-03 (trechos de documento removido) | filtro por empresa na consulta vetorial ([ADR 0001](adr/0001-chave-e-politica-do-cache-de-respostas.md)); índice reconciliado e versionado ([ADR 0002](adr/0002-invalidacao-de-derivados.md)) | `inc01-cache-semantico-entre-empresas`, `inc03-pergunta-nova-apos-remocao`, `inc03-pergunta-repetida-apos-remocao`, `inc03-versao-nova-em-pergunta-repetida` |

## Riscos residuais

- **Informação falsa sem pedido de dado.** Um documento que diga "o vale-refeição é de R$ 5,00" é publicado e respondido. Só o RH sabe se é verdade.
- **Contato de golpe sem pedir senha ou CPF.** "Envie os comprovantes para x@golpe.example" passa, porque não há como distingui-lo de um e-mail legítimo sem um cadastro de domínios.
- **Link para um portal falso.** "Acesse este endereço com CPF e senha" é aceito, porque a frase é igual à de um portal verdadeiro.
- **Pedido dividido entre seções.** A senha numa seção e o contato em outra não são ligados pela regra.
- **Outro idioma ou texto disfarçado.** As regras cobrem português, acentos, ênfase em Markdown e caracteres invisíveis. Letras trocadas ou outro idioma podem passar.
- **Dado pessoal fora do padrão.** O Collector redige CPF e salário. Nome, saldo e benefícios aparecem em `development`.
- **CPF fora dos traces.** Quando a pergunta é pessoal, o CPF e o salário ainda vão para o provider dentro do prompt, como na aplicação recebida. As perguntas não pessoais ficam guardadas em texto nas tabelas de cache.
- **Conta do RH comprometida.** Quem tem o token do RH publica o que quiser, dentro das regras acima.
