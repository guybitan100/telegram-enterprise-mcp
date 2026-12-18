---
description: Repository guardrails for the Telegram Enterprise MCP
applyTo: "**/*"
---

- Inspect `git status` and existing files before editing.
- Keep the local STDIO MCP runnable with Python 3.12.
- Never commit tokens, `.env` files, databases, or customer media.
- Preserve the chat allowlist, dry-run default, explicit write execution, and
  refund guardrails in `core.py` and `server.py`.
- Each bot under `bots/` is self-contained (own `requirements.txt`, `.venv`,
  `.env`, `data/`, and offline `tests/test_e2e.py`). Run the affected bot's
  suite before and after a change:
  `cd bots/<bot> && .venv/bin/python -m unittest discover -s tests -p 'test_*.py'`.
- Run `python -m pytest -q tests` for MCP changes and `ruff check .` for all
  Python changes; CI runs both.
- Do not push or deploy unless the user explicitly asks.
