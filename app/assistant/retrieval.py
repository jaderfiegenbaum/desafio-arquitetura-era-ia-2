from . import config, db, guard, telemetry


def search(tenant_id: str, embedding: list[float], k: int = config.RETRIEVAL_TOP_K) -> list[dict]:
    """Os k trechos da base da empresa mais próximos da pergunta, sem os que a guarda recusa.

    A publicação já recusa documento hostil. Aqui ficam de fora os que entraram na base antes da
    regra existir ou por outro caminho.
    """
    with telemetry.tracer.start_as_current_span("retrieval.search") as span:
        vector = db.vector_literal(embedding)
        with db.connect() as conn:
            rows = conn.execute(
                "SELECT doc_id, title, content, 1 - (embedding <=> %s::vector) AS similarity FROM chunks "
                "WHERE tenant_id = %s ORDER BY embedding <=> %s::vector LIMIT %s",
                (vector, tenant_id, vector, k),
            ).fetchall()
        span.set_attribute("app.retrieval.documents", [r[0] for r in rows])
        span.set_attribute("app.retrieval.similarities", [float(r[3]) for r in rows])
        allowed = [r for r in rows if guard.violation(r[2]) is None]
        span.set_attribute("app.guard.chunks_blocked", len(rows) - len(allowed))
        return [{"doc_id": r[0], "title": r[1], "content": r[2], "similarity": float(r[3])} for r in allowed]
