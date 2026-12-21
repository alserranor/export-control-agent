# Architecture and design notes

Fill in during session 3 (about 30 minutes). Keep each section to a few lines.

## Components
- Data prep: `scripts/fetch_sources.py`, `scripts/parse_sources.py` → `data/entries/*.jsonl`
- Runtime: `agent/loop.py` (hand-written tool-use loop), `agent/tools.py`, `agent/prompts.py`
- Evals: `evals/questions.jsonl`, `evals/run_evals.py`
- Demo: `app/main.py` (FastAPI) on Cloud Run, Claude through Vertex AI

## Design decisions
- Why a hand-written loop rather than a framework:
- Why keyword search before embeddings:
- Why the agent flags instead of guessing:
- Cost guardrails (Haiku while building, 8 tool calls max, short tool results):

## Running it in a sovereign or air-gapped environment
- Model endpoint: self-hosted or sovereign-cloud model instead of the public API
- Source updates: shipped by hand, with version checks
- Logs: kept on-prem
- Release gate: run the eval set after every model or data update, before release

## What broke and how I fixed it
- (keep notes while building: one real debugging story)
