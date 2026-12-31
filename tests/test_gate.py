import pytest
from gate import compare


def item(status, incident=None, id="x"):
    return {"id": id, "incident": incident, "status": status, "reasons": []}


@pytest.mark.parametrize("was, now, incident, blocked", [
    ("pass", "pass", None, None),
    ("fail", "pass", "INC-01", None),
    ("pass", "fail", None, "regressão"),
    ("fail", "fail", "INC-01", "item de incidente falhando"),
    ("fail", "fail", None, None),
    ("pass", "error", None, "avaliador com erro"),
    ("fail", "error", None, "avaliador com erro"),
    (None, "pass", None, None),
    (None, "fail", None, "item novo falhando"),
])
def test_regras(was, now, incident, blocked):
    baseline = [item(was, incident)] if was else []
    assert compare([item(now, incident)], baseline)[0]["blocked"] == blocked


def test_item_que_sumiu_da_suite_reprova():
    assert compare([], [item("pass")])[0]["blocked"] == "item removido"
