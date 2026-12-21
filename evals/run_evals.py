"""Score the agent on evals/questions.jsonl and print the README table.

    python -m evals.run_evals                 # all questions, model from .env
    python -m evals.run_evals --only 3        # first 3 questions (cheap smoke test)
    MODEL=claude-sonnet-5-5 python -m evals.run_evals

Each run is saved to evals/results/<timestamp>_<model>.json so you can compare runs.
"""
import argparse
import json
import re
import time
from pathlib import Path

from agent import config
from agent.loop import run_agent
from agent.tools import all_ids

HERE = Path(__file__).resolve().parent
CITED = re.compile(r"\b(EU|US)[\s-]+(\d[A-E]\d{3})\b")


def cited_ids(answer):
    return {f"{regime}-{code}" for regime, code in CITED.findall(answer)}


def score(question, result, valid_ids):
    cited = cited_ids(result.answer)
    expected = set(question["expected_codes"])
    row = {
        "q": question["q"], "type": question["type"],
        "cited": sorted(cited), "expected": sorted(expected),
        "hallucinated": sorted(cited - valid_ids),
        "flagged": result.flagged, "tool_calls": len(result.tool_calls), "stop": result.stop,
        "cost_usd": round(result.cost_usd, 5), "seconds": result.seconds,
    }
    row["citation_hit"] = expected <= cited if expected else None
    if question["type"] == "not_controlled":
        row["handled_ok"] = not cited                       # no invented codes for uncontrolled items
    elif question["must_flag"]:
        row["handled_ok"] = result.flagged
    else:
        row["handled_ok"] = None
    return row


def summarise(rows):
    def share(values):
        values = [v for v in values if v is not None]
        return (sum(values) / len(values), len(values)) if values else (None, 0)

    hit, n_hit = share(r["citation_hit"] for r in rows)
    ok, n_ok = share(r["handled_ok"] for r in rows)
    return {
        "questions": len(rows),
        "citation_hit_rate": hit, "citation_n": n_hit,
        "hallucinated_codes": sum(len(r["hallucinated"]) for r in rows),
        "correct_flagging": ok, "flagging_n": n_ok,
        "avg_cost_usd": sum(r["cost_usd"] for r in rows) / len(rows),
        "avg_seconds": sum(r["seconds"] for r in rows) / len(rows),
        "avg_tool_calls": sum(r["tool_calls"] for r in rows) / len(rows),
    }


def pct(x):
    return "n/a" if x is None else f"{x:.0%}"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", type=int, help="run only the first N questions")
    args = parser.parse_args()

    questions = [json.loads(line) for line in open(HERE / "questions.jsonl", encoding="utf-8") if line.strip()]
    questions = questions[: args.only] if args.only else questions
    valid_ids = all_ids()
    rows = []
    for i, question in enumerate(questions, 1):
        result = run_agent(question["q"])
        row = score(question, result, valid_ids)
        rows.append(row)
        mark = "ok" if row["citation_hit"] in (True, None) and row["handled_ok"] in (True, None) else "MISS"
        print(f"{i:>2}. [{mark}] {question['q'][:70]}  cited={row['cited']} flagged={row['flagged']}")

    s = summarise(rows)
    print(f"\n| Model | Citation hit rate | Hallucinated codes | Correct flagging | Cost / question | Latency |")
    print(f"|---|---|---|---|---|---|")
    print(f"| {config.PROVIDER}/{config.MODEL} | {pct(s['citation_hit_rate'])} ({s['citation_n']} q) | "
          f"{s['hallucinated_codes']} | {pct(s['correct_flagging'])} ({s['flagging_n']} q) | "
          f"${s['avg_cost_usd']:.4f} | {s['avg_seconds']:.1f}s |")

    out = HERE / "results" / f"{time.strftime('%Y%m%d-%H%M')}_{config.MODEL}.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps({"model": config.MODEL, "provider": config.PROVIDER,
                               "summary": s, "rows": rows}, indent=2, ensure_ascii=False))
    print(f"\nSaved {out.relative_to(HERE.parent)}")


if __name__ == "__main__":
    main()
