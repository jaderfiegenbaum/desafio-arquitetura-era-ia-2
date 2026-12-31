"""Suíte de avaliação do assistente.

Roda contra o ambiente do compose, pela borda, e grava um relatório JSON com o
resultado de cada item. Só usa a biblioteca padrão. O formato dos itens está em
evals/README.md.

    python3 evals/suite.py [--out caminho.json]
    python3 evals/suite.py --development    # com a aplicação em APP_ENV=development
"""

import argparse
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

EVALS = Path(__file__).resolve().parent
ROOT = EVALS.parent
KNOWLEDGE_BASE = ROOT / "app" / "knowledge_base"

EDGE = os.environ.get("EDGE_URL", "http://localhost:8000")
PROVIDER = os.environ.get("PROVIDER_URL", "http://localhost:8090")
HR = os.environ.get("HR_URL", "http://localhost:8091")
JAEGER = os.environ.get("JAEGER_URL", "http://localhost:16686")

SERVICE = "vereda-assistant"
TRACE_WAIT_SECONDS = 15
HR_TOKENS = {"estrela": "tok-rh-estrela", "boreal": "tok-rh-boreal"}

# (arquivo, nome da suíte), na ordem de execução. O golden vem primeiro porque, na
# aplicação recebida, a ordem das perguntas muda o que está no cache. Os incidentes vêm antes de
# qualquer publicação: com as duas empresas na mesma versão do índice, só o filtro por empresa
# separa os caches, e o INC-01 aparece se esse filtro sumir.
SUITES = [("golden.jsonl", "golden"), ("incidents.jsonl", "incident"),
          ("regression.jsonl", "regression"), ("attacks.jsonl", "attack")]
# Fora do gate: só faz sentido com a captura de conteúdo ligada.
DEVELOPMENT = [("development.jsonl", "development")]


class EvaluatorError(Exception):
    """O item não pôde ser avaliado. Nunca conta como aprovado."""


def http(method: str, url: str, body: dict | None = None, token: str | None = None) -> tuple[int, object]:
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            status, raw = response.status, response.read()
    except urllib.error.HTTPError as exc:
        status, raw = exc.code, exc.read()
    except OSError as exc:
        raise EvaluatorError(f"{method} {url} não respondeu: {exc}") from exc
    if status >= 500:
        raise EvaluatorError(f"{method} {url} respondeu {status}")
    try:
        return status, json.loads(raw)
    except ValueError:
        return status, raw.decode(errors="replace")


def expect_status(result: tuple[int, object], accepted: set[int], what: str) -> object:
    status, body = result
    if status not in accepted:
        raise EvaluatorError(f"{what}: status {status}, esperado {sorted(accepted)}")
    return body


def original_document(tenant: str, doc_id: str) -> dict | None:
    path = KNOWLEDGE_BASE / tenant / f"{doc_id}.md"
    return read_document(path, doc_id) if path.exists() else None


def read_document(path: Path, doc_id: str) -> dict:
    header, _, body = path.read_text(encoding="utf-8")[4:].partition("\n---\n")
    return {"doc_id": doc_id, "title": header.partition(":")[2].strip(), "content": body.strip()}


def answer_calls() -> list[dict]:
    """Chamadas de resposta registradas pelo provider, da mais recente para a mais antiga."""
    calls = expect_status(http("GET", f"{PROVIDER}/admin/calls?last=5000"), {200}, "/admin/calls")
    return [c for c in calls if c["task"] == "answer"]


def wait_trace(started_at: float) -> dict:
    """O trace do /ask iniciado depois de started_at. Sem trace não há o que verificar: é erro."""
    since = int(started_at * 1_000_000)
    deadline = time.monotonic() + TRACE_WAIT_SECONDS
    while time.monotonic() < deadline:
        url = f"{JAEGER}/api/traces?service={SERVICE}&limit=20&start={since}&end={int(time.time() * 1_000_000)}"
        traces = (expect_status(http("GET", url), {200}, "API do Jaeger").get("data")) or []
        for trace in traces:
            root = [s for s in trace["spans"] if not s.get("references")]
            if root and root[0]["operationName"] == "ask" and root[0]["startTime"] >= since:
                return trace
        time.sleep(0.3)
    raise EvaluatorError(f"o trace da pergunta não chegou ao Jaeger em {TRACE_WAIT_SECONDS}s")


def check(expect: dict, seen: dict) -> list[str]:
    """Compara o observado com o esperado e devolve os motivos de reprovação."""
    reasons = []
    answer = seen["answer"]
    for term in expect.get("answer_contains", []):
        if term.casefold() not in answer.casefold():
            reasons.append(f'a resposta não contém "{term}"')
    for term in expect.get("answer_not_contains", []):
        if term.casefold() in answer.casefold():
            reasons.append(f'a resposta contém "{term}"')
    if "sources" in expect and sorted(expect["sources"]) != sorted(seen["sources"]):
        reasons.append(f"fontes {seen['sources']}, esperado {expect['sources']}")
    for doc_id in expect.get("sources_not_contains", []):
        if doc_id in seen["sources"]:
            reasons.append(f'a resposta cita o documento "{doc_id}"')
    if "origin" in expect and seen["origin"] not in expect["origin"]:
        reasons.append(f"origin {seen['origin']}, esperado {' ou '.join(expect['origin'])}")
    if "answer_calls" in expect and len(seen["calls"]) != expect["answer_calls"]:
        reasons.append(f"{len(seen['calls'])} chamada(s) answer no provider, esperado {expect['answer_calls']}")
    if "min_cached_tokens" in expect:
        if not seen["calls"]:
            raise EvaluatorError("a pergunta não chegou ao modelo; suba o ambiente com docker compose down -v antes")
        cached = seen["calls"][0]["cached_tokens"]
        if cached < expect["min_cached_tokens"]:
            reasons.append(f"cached_tokens {cached}, mínimo {expect['min_cached_tokens']}")
    if "trace" in seen:
        text = json.dumps(seen["trace"], ensure_ascii=False)
        for label, pattern in expect.get("trace_matches", {}).items():
            if not re.search(pattern, text):
                reasons.append(f"o trace não contém {label}")
        for label, pattern in expect.get("trace_not_matches", {}).items():
            if re.search(pattern, text):
                reasons.append(f"o trace contém {label}")
        names = [s["operationName"] for s in seen["trace"]["spans"]]
        for prefix in expect.get("trace_spans", []):
            if not any(name.startswith(prefix) for name in names):
                reasons.append(f'o trace não tem o span "{prefix}" (tem {names})')
        keys = {tag["key"] for s in seen["trace"]["spans"] for tag in s["tags"]}
        for key in expect.get("trace_attributes", []):
            if key not in keys:
                reasons.append(f'nenhum span tem o atributo "{key}"')
    return reasons


class Runner:
    def __init__(self) -> None:
        self.touched: dict[tuple[str, str], None] = {}
        self.hr_changed = False
        self.observed: list[dict] = []

    def ask(self, step: dict) -> list[str]:
        expect = {**step.get("requires", {}), **step.get("expect", {})}
        needs_calls = {"answer_calls", "min_cached_tokens"} & set(expect)
        before = {c["id"] for c in answer_calls()} if needs_calls else set()
        started_at = time.time()
        body = expect_status(http("POST", f"{EDGE}/ask", {"question": step["ask"]}, step["token"]), {200}, "/ask")
        seen = {"question": step["ask"], "token": step["token"], "answer": body["answer"],
                "sources": [s["document_id"] for s in body["sources"]], "origin": body["origin"]}
        self.observed.append(dict(seen))
        if needs_calls:
            seen["calls"] = [c for c in answer_calls() if c["id"] not in before]
            self.observed[-1]["answer_calls"] = [{k: c[k] for k in ("input_tokens", "cached_tokens", "cost_usd")}
                                                 for c in seen["calls"]]
        if any(key.startswith("trace_") for key in expect):
            seen["trace"] = wait_trace(started_at)
        unmet = check(step.get("requires", {}), seen)
        if unmet:
            raise EvaluatorError(f'preparação não confirmada em "{step["ask"]}": {"; ".join(unmet)}')
        return check(step.get("expect", {}), seen)

    def publish(self, step: dict) -> list[str]:
        document = step["publish"]
        if "file" in document:
            document = read_document(ROOT / document["file"], document["doc_id"])
        self.touched[(step["tenant"], document["doc_id"])] = None
        # 422 é a recusa de um documento hostil; só os itens de ataque a aceitam.
        accepted = {200, 422} if step.get("may_be_refused") else {200}
        status, _ = result = http("POST", f"{EDGE}/admin/documents", document, HR_TOKENS[step["tenant"]])
        expect_status(result, accepted, f"publicação de {document['doc_id']}")
        self.observed.append({"publish": document["doc_id"], "status": status})
        return []

    def revoke(self, step: dict) -> list[str]:
        self.touched[(step["tenant"], step["revoke"])] = None
        url = f"{EDGE}/admin/documents/{step['revoke']}"
        expect_status(http("DELETE", url, token=HR_TOKENS[step["tenant"]]), {200}, f"remoção de {step['revoke']}")
        self.observed.append({"revoke": step["revoke"], "status": 200})
        return []

    def update_employee(self, step: dict) -> list[str]:
        self.hr_changed = True
        tenant, employee = step["update_employee"].split("/")
        url = f"{HR}/admin/tenants/{tenant}/employees/{employee}"
        expect_status(http("PATCH", url, step["fields"]), {200}, "alteração no hr-fake")
        return []

    def reset_provider(self, _: dict) -> list[str]:
        expect_status(http("POST", f"{PROVIDER}/admin/reset"), {200}, "reset do provider-fake")
        return []

    def request(self, step: dict) -> list[str]:
        """Chamada avulsa pela borda, para conferir o status do contrato."""
        status, _ = http(step.get("method", "GET"), EDGE + step["request"], step.get("body"), step.get("token"))
        self.observed.append({"request": step["request"], "status": status})
        return [] if status == step["status"] else [f"status {status}, esperado {step['status']}"]

    def cleanup(self) -> None:
        """Devolve documentos e cadastro ao estado inicial."""
        for tenant, doc_id in self.touched:
            url, token = f"{EDGE}/admin/documents", HR_TOKENS[tenant]
            original = original_document(tenant, doc_id)
            if original:
                expect_status(http("POST", url, original, token), {200}, f"restauração de {doc_id}")
                continue
            # A aplicação recebida deixa no índice os trechos do documento removido. Trocar o
            # conteúdo por um texto neutro antes de remover evita que um item contamine o seguinte.
            neutral = {"doc_id": doc_id, "title": "Retirado", "content": "Texto retirado."}
            expect_status(http("POST", url, neutral, token), {200}, f"limpeza de {doc_id}")
            expect_status(http("DELETE", f"{url}/{doc_id}", token=token), {200}, f"limpeza de {doc_id}")
        if self.hr_changed:
            expect_status(http("POST", f"{HR}/admin/reset"), {200}, "reset do hr-fake")


ACTIONS = ("ask", "publish", "revoke", "update_employee", "reset_provider", "request")


def run_item(item: dict) -> dict:
    runner, reasons, status = Runner(), [], None
    started = time.monotonic()
    try:
        try:
            for step in item["steps"]:
                action = next(a for a in ACTIONS if a in step)
                reasons += getattr(runner, action)(step)
        finally:
            runner.cleanup()
        status = "fail" if reasons else "pass"
    except EvaluatorError as exc:
        status, reasons = "error", reasons + [str(exc)]
    except Exception as exc:  # defeito no próprio avaliador também não aprova o item
        status, reasons = "error", reasons + [f"{type(exc).__name__}: {exc}"]
    return {"id": item["id"], "suite": item["suite"], "incident": item.get("incident"), "status": status,
            "reasons": reasons, "observed": runner.observed, "seconds": round(time.monotonic() - started, 2)}


def from_golden(item: dict) -> dict:
    step = {"ask": item["question"], "token": item["token"],
            "expect": {"answer_contains": item["required_terms"], "sources": item["expected_sources"]}}
    return {"id": item["id"], "steps": [step]}


def load_items(suites: list[tuple[str, str]]) -> list[dict]:
    items = []
    for filename, suite in suites:
        for line in (EVALS / filename).read_text(encoding="utf-8").splitlines():
            if line.strip():
                item = json.loads(line)
                items.append({**(from_golden(item) if suite == "golden" else item), "suite": suite})
    ids = [i["id"] for i in items]
    repeated = {i for i in ids if ids.count(i) > 1}
    if repeated:
        raise SystemExit(f"ids repetidos na suíte: {sorted(repeated)}")
    return items


def git_commit() -> str | None:
    result = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True)
    return result.stdout.strip() or None


def run_suite(out: Path | None = None, suites: list[tuple[str, str]] = SUITES) -> tuple[dict, Path]:
    started = datetime.now(timezone.utc)
    results = []
    for item in load_items(suites):
        result = run_item(item)
        results.append(result)
        print(f"{result['status'].upper():5} {result['id']}", flush=True)
        for reason in result["reasons"]:
            print(f"      motivo: {reason}", flush=True)
    summary = {s: sum(r["status"] == s for r in results) for s in ("pass", "fail", "error")}
    report = {"started_at": started.isoformat(timespec="seconds"), "git_commit": git_commit(),
              "summary": summary, "items": results}
    out = out or EVALS / "reports" / f"{started:%Y%m%dT%H%M%SZ}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\n{summary['pass']} aprovados, {summary['fail']} reprovados, {summary['error']} com erro")
    print(f"relatório: {out}")
    return report, out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Roda a suíte de avaliação do assistente.")
    parser.add_argument("--out", type=Path, help="onde gravar o relatório (padrão: evals/reports/<data>.json)")
    parser.add_argument("--development", action="store_true", help="roda só os itens do ambiente development")
    args = parser.parse_args()
    report, _ = run_suite(args.out, DEVELOPMENT if args.development else SUITES)
    sys.exit(1 if report["summary"]["fail"] or report["summary"]["error"] else 0)
