"""Gate de qualidade: roda a suíte e compara cada item com o mesmo item na baseline.

    python3 evals/gate.py

Sai com 0 quando aprova, 1 quando reprova e 2 quando não consegue nem comparar.
As regras estão em docs/adr/0006-regras-do-gate.md.
"""

import json
import sys
from collections import Counter

from suite import EVALS, run_suite

BASELINE = EVALS / "baselines" / "v1-baseline.json"


def compare(current: list[dict], baseline: list[dict]) -> list[dict]:
    """Uma linha por item, com o estado antes, o estado agora e a regra que reprovou (ou None)."""
    before = {item["id"]: item for item in baseline}
    rows = []
    for item in current:
        old = before.pop(item["id"], None)
        was, now = (old["status"] if old else "new"), item["status"]
        blocked = None
        if now == "error":
            blocked = "avaliador com erro"
        elif now != "pass":
            if was == "pass":
                blocked = "regressão"
            elif item["incident"]:
                blocked = "item de incidente falhando"
            elif was == "new":
                blocked = "item novo falhando"
        rows.append({"id": item["id"], "incident": item["incident"], "was": was, "now": now,
                     "reasons": item["reasons"], "blocked": blocked})
    for old in before.values():
        rows.append({"id": old["id"], "incident": old["incident"], "was": old["status"], "now": "missing",
                     "reasons": ["o item está na baseline e não foi executado"], "blocked": "item removido"})
    return rows


def main() -> int:
    try:
        baseline = json.loads(BASELINE.read_text(encoding="utf-8"))["items"]
    except (OSError, ValueError, KeyError) as exc:
        print(f"gate: REPROVADO (baseline ilegível: {exc})")
        return 2

    report, _ = run_suite()
    rows = compare(report["items"], baseline)

    print("\ncomparação com a baseline")
    for row in rows:
        incident = f" ({row['incident']})" if row["incident"] else ""
        mark = "FAIL" if row["blocked"] else "PASS" if row["now"] == "pass" else "WARN"
        print(f"{mark} {row['id']}{incident}  baseline: {row['was'].upper()}  agora: {row['now'].upper()}")
        if row["now"] != "pass":
            for reason in row["reasons"]:
                print(f"     motivo: {reason}")

    blocked = Counter(row["blocked"] for row in rows if row["blocked"])
    if blocked or not rows:
        print("\ngate: REPROVADO (" + (", ".join(f"{n} {rule}" for rule, n in blocked.items()) or "nenhum item") + ")")
        return 1
    print(f"\ngate: APROVADO ({len(rows)} itens)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
