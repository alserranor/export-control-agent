"""Score the agent on evals/questions.jsonl and print the README table.

    python -m evals.run_evals --dry-run           # free: fake Claude, checks the plumbing only
    python -m evals.run_evals --only 3            # first 3 questions (cheap smoke test)
    python -m evals.run_evals                     # all 25 questions, model from .env
    python -m evals.run_evals --model claude-sonnet-5-6 --label final

Each run is saved to evals/results/<timestamp>_<model>.json so you can compare runs
(only files named final_*.json are committed; see .gitignore).
"""
import argparse
import json
import re
import time
from pathlib import Path
from types import SimpleNamespace as NS

from agent import config
from agent.loop import AgentResult, run_agent
from agent.tools import all_ids

HERE = Path(__file__).resolve().parent
CITED = re.compile(r"\b(EU|US)[\s-]+(\d[A-E]\d{3})\b")


def load_questions(path=HERE / "questions.jsonl"):
    questions = []
    for n, line in enumerate(open(path, encoding="utf-8"), 1):
        if not line.strip():
            continue
        q = json.loads(line)
        missing = {"q", "type", "expected_codes", "must_flag"} - set(q)
        if missing:
            raise SystemExit(f"questions.jsonl line {n} is missing {sorted(missing)}")
        questions.append(q)
    return questions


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
        "answer": result.answer,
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
    n = len(rows) or 1
    return {
        "questions": len(rows),
        "errors": sum(1 for r in rows if r["stop"] == "error"),
        "citation_hit_rate": hit, "citation_n": n_hit,
        "hallucinated_codes": sum(len(r["hallucinated"]) for r in rows),
        "correct_flagging": ok, "flagging_n": n_ok,
        "total_cost_usd": sum(r["cost_usd"] for r in rows),
        "avg_cost_usd": sum(r["cost_usd"] for r in rows) / n,
        "avg_seconds": sum(r["seconds"] for r in rows) / n,
        "avg_tool_calls": sum(r["tool_calls"] for r in rows) / n,
    }


def pct(x):
    return "n/a" if x is None else f"{x:.0%}"


def table(summary, label):
    s = summary
    return "\n".join([
        "| Model | Citation hit rate | Hallucinated codes | Correct flagging | Cost / question | Latency |",
        "|---|---|---|---|---|---|",
        f"| {label} | {pct(s['citation_hit_rate'])} ({s['citation_n']} q) | {s['hallucinated_codes']} | "
        f"{pct(s['correct_flagging'])} ({s['flagging_n']} q) | ${s['avg_cost_usd']:.4f} | {s['avg_seconds']:.1f}s |",
    ])


class DryRunClient:
    """Fake Claude for --dry-run: answers at once, no network, no cost."""

    def __init__(self):
        self.messages = NS(create=self._create)

    def _create(self, **kwargs):
        text = "No matching entry found. Not a classification decision. Confirm with your export-control officer."
        return NS(stop_reason="end_turn", content=[NS(type="text", text=text)],
                  usage=NS(input_tokens=0, output_tokens=0))


def run_one(question, client, model):
    """One question; an API or code error becomes a scored row instead of stopping the whole run."""
    try:
        return run_agent(question["q"], client=client, model=model)
    except Exception as exc:
        return AgentResult(answer=f"ERROR {type(exc).__name__}: {exc}", stop="error", model=model)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", type=int, help="run only the first N questions")
    parser.add_argument("--model", help="override MODEL from .env, e.g. claude-sonnet-5-6")
    parser.add_argument("--label", default="", help="saved as <label>_<model>.json, e.g. final")
    parser.add_argument("--dry-run", action="store_true", help="fake Claude: checks the plumbing for free")
    args = parser.parse_args()

    model = "dry-run" if args.dry_run else (args.model or config.MODEL)
    client = DryRunClient() if args.dry_run else config.get_client()
    questions = load_questions()
    questions = questions[: args.only] if args.only else questions
    valid_ids = all_ids()

    rows = []
    for i, question in enumerate(questions, 1):
        row = score(question, run_one(question, client, model), valid_ids)
        rows.append(row)
        ok = row["citation_hit"] in (True, None) and row["handled_ok"] in (True, None) and row["stop"] != "error"
        print(f"{i:>2}. [{'ok' if ok else 'MISS'}] {question['q'][:70]}  cited={row['cited']} "
              f"flagged={row['flagged']}" + (f"  {row['answer'][:120]}" if row["stop"] == "error" else ""))

    s = summarise(rows)
    print("\n" + table(s, f"{'dry-run' if args.dry_run else config.PROVIDER}/{model}"))
    print(f"\nTotal cost ${s['total_cost_usd']:.4f} (Claude API list prices)"
          + (f" | {s['errors']} questions failed with an error" if s["errors"] else ""))

    stamp = args.label or time.strftime("%Y%m%d-%H%M")
    out = HERE / "results" / f"{stamp}_{model}.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps({"model": model, "provider": config.PROVIDER, "summary": s, "rows": rows},
                              indent=2, ensure_ascii=False))
    print(f"Saved {out.relative_to(HERE.parent)}")


if __name__ == "__main__":
    main()
