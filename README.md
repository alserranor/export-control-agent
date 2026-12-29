# export-control-agent

A Claude agent that matches item descriptions to EU 2021/821 Annex I and US EAR Part 774 control entries,
cites the exact entry and version every time, and flags anything it can't ground for human review.
Public sources only. Not legal advice. *Work in progress (MVP: Dec 2026 – Jan 2027).*

<!-- Session 3: add a screenshot of one answer with citations here. -->

## How it works

```
question ──► agent loop (agent/loop.py) ──► Claude (Anthropic API or Vertex AI)
                   ▲        │ tool_use
                   │        ▼
                   └── tools (agent/tools.py): search_entries · get_entry · compare_entries · flag_for_review
                                │
                                ▼
                     data/entries/{eu,us}.jsonl  (parsed by scripts/parse_sources.py)
```

Claude never sees the regulation text directly, only what the tools return, so every citation can be checked.

## Results

<!-- Session 2/3: paste the table printed by `python -m evals.run_evals`. Only claim numbers shown here. -->

| Model | Citation hit rate | Hallucinated codes | Correct flagging | Cost / question | Latency |
|---|---|---|---|---|---|
| _pending_ | | | | | |

## Run it

```bash
python3 --version                                        # needs 3.10+; macOS's built-in python3 may be 3.9
python3 -m venv .venv && source .venv/bin/activate       # if too old: brew install python@3.12 && python3.12 -m venv .venv
pip install -r requirements-dev.txt
cp .env.example .env                                     # add your ANTHROPIC_API_KEY
python scripts/check_setup.py                            # free: checks Python, packages, data, .env
pytest -q                                                # offline tests, no API cost
python -m agent.loop "What does EU 5A002 cover, and what's the US equivalent?"
python -m evals.run_evals --dry-run                      # free: checks the eval plumbing
python -m evals.run_evals --only 3                       # cheap smoke test, then the full set
uvicorn app.main:app --reload                            # web page on http://127.0.0.1:8000
```

Vertex AI and Cloud Run: see [docs/deploy.md](docs/deploy.md).

## Design decisions

<!-- Session 3: why a hand-written loop, why keyword search before embeddings, why it flags instead of guessing. -->

## Running it in a sovereign or air-gapped environment

<!-- Session 3: see docs/architecture.md. -->

## Sources

See [data/SOURCES.md](data/SOURCES.md). Official texts on EUR-Lex and eCFR prevail.
