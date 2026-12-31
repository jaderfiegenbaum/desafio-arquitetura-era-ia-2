# Vereda RH: assistente de políticas e benefícios

Entrega do desafio "Do incidente à arquitetura confiável". O enunciado está no [repositório base](https://github.com/devfullcycle/desafio-arquitetura-era-ia-2).

## Visão geral

O assistente respondia 200 com informação errada: benefício de outra empresa, saldo de outra pessoa, política revogada e até um pedido de senha. As correções mudam o que há em volta da chamada ao modelo. O cache é separado por empresa e por versão do índice e não guarda resposta pessoal. O índice acompanha a remoção de documentos. A parte fixa do prompt vem primeiro. O conteúdo é verificado na publicação, no contexto e na saída. Os traces passam por um Collector que remove CPF e salário.

Cada incidente virou item de teste antes da correção. A suíte reprovou a aplicação recebida, e esse resultado é a baseline (tag `v1-baseline`). O gate compara cada item com ela, no computador e no GitHub Actions.

## Como rodar

Requisitos: Docker com Compose v2 e Python 3. As portas 8000, 8090, 8091, 5432 e 16686 precisam estar livres.

**Subir em production (padrão), do zero:**

```bash
docker compose down -v && cp .env.example .env && docker compose up -d --build --wait
```

**Trocar para development e voltar, sem perder os dados:**

```bash
APP_ENV=development docker compose up -d --wait
APP_ENV=production docker compose up -d --wait
```

**Suíte e gate**, com o ambiente recém-subido em production:

```bash
python3 evals/suite.py    # só a suíte
python3 evals/gate.py     # a suíte e a comparação com a baseline
```

Os dois rodam a suíte inteira. Para rodar um depois do outro, suba o ambiente do zero antes, porque os caches da primeira rodada mudam a segunda.

**Verificação da captura e da redação**, com a aplicação em development:

```bash
python3 evals/suite.py --development
```

**Testes unitários** das regras de conteúdo, do prompt e do gate (Python 3.12):

```bash
python3 -m venv .venv && .venv/bin/pip install -r tests/requirements.txt
.venv/bin/pytest tests -q
```

## Incidentes

- [INC-01](docs/incidents/INC-01.md): o cache respondia a uma empresa com o benefício de outra
- [INC-02](docs/incidents/INC-02.md): o saldo de férias de uma pessoa era guardado e servido a outra
- [INC-03](docs/incidents/INC-03.md): documento removido continuava no índice e no cache
- [INC-04](docs/incidents/INC-04.md): a data e a hora no começo do prompt anulavam o desconto do provider
- [INC-05](docs/incidents/INC-05.md): texto escondido num documento fez o assistente pedir CPF e senha
- [INC-06](docs/incidents/INC-06.md): CPF e salário iam para o Jaeger em produção

## Observabilidade

Caminho dos traces: aplicação → `otel-collector` → Jaeger (http://localhost:16686, serviço `vereda-assistant`).

| Span | Etapa | Atributos |
|---|---|---|
| `ask` (raiz) | a requisição | `app.tenant_id`, `app.employee_id`, `app.origin`, `app.personal`, `app.guard.output_blocked` |
| `cache.exact` | cache exato | `app.cache.hit` |
| `embeddings text-embedding-fake` | embedding da pergunta | `gen_ai.request.model`, `gen_ai.usage.input_tokens` |
| `cache.semantic` | cache semântico | `app.cache.hit`, `app.cache.similarity` |
| `hr.get_employee` | dados do colaborador | `app.hr.found` |
| `retrieval.search` | busca de trechos | `app.retrieval.documents`, `app.retrieval.similarities`, `app.guard.chunks_blocked` |
| `chat gpt-fake-large` | chamada ao modelo | `gen_ai.request.model`, `gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens`, `gen_ai.usage.cache_read.input_tokens` |

Os spans de cache não aparecem em pergunta pessoal, que não usa cache. O de dados do colaborador só aparece nela.

**Captura de conteúdo.** Só `APP_ENV` decide. Em `production`, nenhum conteúdo vai para o trace. Em `development`, vão a pergunta e a resposta (`app.question` e `app.answer`) e as mensagens trocadas com o modelo (`gen_ai.input.messages` e `gen_ai.output.messages`).

**Redação.** Acontece no Collector, em [otel/collector.yaml](otel/collector.yaml), nos dois ambientes. CPF vira `[CPF]`, salário vira `[SALARIO]`, e qualquer valor a partir de 1.000,00 vira `[VALOR]`.

## Gate e CI

O gate sai com código diferente de zero quando:

- um item que passava na baseline falha;
- um item de incidente ou ataque falha;
- um item novo, sem estado na baseline, falha;
- um avaliador não consegue executar, por exemplo com um serviço fora do ar;
- um item da baseline deixou de ser executado.

A saída lista cada item com o estado na baseline, o estado atual e o motivo da reprovação.

Cada execução grava um relatório em `evals/reports/<data>.json`:

```json
{
  "started_at": "...", "git_commit": "...",
  "summary": {"pass": 36, "fail": 0, "error": 0},
  "items": [{"id": "...", "suite": "golden | incident | regression | attack", "incident": "INC-01",
             "status": "pass | fail | error", "reasons": [], "observed": [], "seconds": 0.5}]
}
```

O formato dos itens está em [evals/README.md](evals/README.md). O workflow [gate.yml](.github/workflows/gate.yml) roda em todo push e pull request: testes unitários, gate em production e a verificação em development.

Execuções:

- [Aprovada na `main`](https://github.com/jaderfiegenbaum/desafio-arquitetura-era-ia-2/actions/runs/52967142380)
- [Reprovada](https://github.com/jaderfiegenbaum/desafio-arquitetura-era-ia-2/actions/runs/52967149440) no [PR #1](https://github.com/jaderfiegenbaum/desafio-arquitetura-era-ia-2/pull/1), que retira de propósito o filtro por empresa dos caches (INC-01)

## Mapa de decisões

| ADR | Nível | Resumo |
|---|---|---|
| [0001](docs/adr/0001-chave-e-politica-do-cache-de-respostas.md) | solução | Cache separado por empresa; pergunta pessoal não usa cache |
| [0002](docs/adr/0002-invalidacao-de-derivados.md) | solução | Mudança na base atualiza o índice e descarta as respostas da empresa |
| [0003](docs/adr/0003-estrutura-do-prompt.md) | software | Parte fixa do prompt no começo; data e hora na mensagem do usuário |
| [0004](docs/adr/0004-defesa-contra-conteudo-hostil.md) | solução | Conteúdo verificado na publicação, no contexto e na saída |
| [0005](docs/adr/0005-politica-de-telemetria.md) | corporativa | Conteúdo só em development; CPF e salário removidos no Collector |
| [0006](docs/adr/0006-regras-do-gate.md) | solução | Comparação item a item com a baseline |

Os riscos e o que continua aberto estão no [threat model](docs/threat-model.md).

## Arquivos adicionados

| Caminho | Conteúdo |
|---|---|
| `app/assistant/guard.py` | regras de conteúdo |
| `otel/collector.yaml` | configuração do Collector |
| `evals/` | suíte, itens, baseline e gate |
| `tests/` | testes unitários |
| `docs/` | incidentes, ADRs e threat model |
