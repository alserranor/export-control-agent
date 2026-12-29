# Notes for Claude Code

Alberto's portfolio project: the goal is that he understands every part of it.

- The core (`get_entry`, `compare_entries` in `agent/tools.py`, the loop in `agent/loop.py`) was written by Claude on 29 Dec 2026 at his request. `docs/how-it-works.md` explains it; keep that file in step when the core changes, and explain changes in plain English.
- Plumbing (evals runner, web app, Dockerfile, deploy commands) can be written or fixed directly.
- Run `pytest -q` after each change; tests are offline and free. Real API calls cost money: use `python -m evals.run_evals --only 3` for smoke tests and Haiku (`claude-haiku-5-5`) while building.
- Public sources only (EU 2021/821, EAR Part 774). Never add Thales or customer data or examples.
- Keep tool results short (they are capped in `agent/tools.py`) and the loop at 8 tool calls max.
