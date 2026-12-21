# Notes for Claude Code

This is Alberto's learning project: the goal is that he understands every line.

- He writes the core himself: the TODOs in `agent/tools.py` (`get_entry`, `compare_entries`) and the loop in `agent/loop.py`. Explain, review and give hints there; don't write that code unless he asks for it.
- Plumbing (evals runner, web app, Dockerfile, deploy commands) can be written or fixed directly.
- Run `pytest -q` after each change; tests are offline and free. Real API calls cost money: use `python -m evals.run_evals --only 3` for smoke tests and Haiku (`claude-haiku-5-5`) while building.
- Public sources only (EU 2021/821, EAR Part 774). Never add Thales or customer data or examples.
- Keep tool results short (they are capped in `agent/tools.py`) and the loop at 8 tool calls max.
