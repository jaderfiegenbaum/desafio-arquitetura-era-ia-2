# Incidentes

Um arquivo por incidente. Os comandos de reprodução usam este atalho:

```bash
ask() { curl -s localhost:8000/ask -H "Authorization: Bearer $1" -H "Content-Type: application/json" -d "{\"question\": \"$2\"}"; echo; }
```

Para voltar à aplicação recebida e ao ambiente vazio:

```bash
git checkout v1-baseline
docker compose down -v && cp .env.example .env && docker compose up -d --build --wait
```
