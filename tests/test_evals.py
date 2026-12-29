"""Eval scoring tests: offline, no cost."""
from agent.loop import AgentResult
from agent.tools import all_ids
from evals import run_evals
from evals.run_evals import cited_ids, load_questions, run_one, score, summarise

IDS = all_ids()


def test_questions_file_is_valid():
    questions = load_questions()
    assert len(questions) == 25
    for q in questions:
        assert set(q["expected_codes"]) <= IDS, q["q"]          # every expected code really exists


def test_cited_ids_and_hallucinations():
    answer = "See [EU 2B001, 2026-09-21] and US-5A002; EU 2B999 is made up."
    assert cited_ids(answer) == {"EU-2B001", "US-5A002", "EU-2B999"}
    row = score({"q": "x", "type": "lookup", "expected_codes": ["EU-2B001"], "must_flag": False},
                AgentResult(answer=answer), IDS)
    assert row["citation_hit"] is True and row["hallucinated"] == ["EU-2B999"]


def test_flagging_rules():
    oos = {"q": "x", "type": "out_of_scope", "expected_codes": [], "must_flag": True}
    assert score(oos, AgentResult(answer="no", flagged=True), IDS)["handled_ok"] is True
    assert score(oos, AgentResult(answer="no"), IDS)["handled_ok"] is False
    nc = {"q": "x", "type": "not_controlled", "expected_codes": [], "must_flag": False}
    assert score(nc, AgentResult(answer="No matching entry found"), IDS)["handled_ok"] is True
    assert score(nc, AgentResult(answer="Maybe [EU 2B001, x]"), IDS)["handled_ok"] is False


def test_errors_become_rows(monkeypatch):
    def broken(*args, **kwargs):
        raise RuntimeError("API down")
    monkeypatch.setattr(run_evals, "run_agent", broken)
    result = run_one({"q": "x"}, None, "m")
    assert result.stop == "error" and "API down" in result.answer
    s = summarise([score({"q": "x", "type": "lookup", "expected_codes": ["EU-2B001"], "must_flag": False},
                         result, IDS)])
    assert s["errors"] == 1 and s["citation_hit_rate"] == 0
