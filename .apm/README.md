# Telegram Enterprise MCP agent package

This package contains the agents, skills, and repository instructions for the
Telegram Enterprise MCP repository: a Python STDIO MCP server plus three
Telegram Stars bots under `bots/`. It is not a generic bot template or a
deployed service.

## Package contents

- [`agents/telegram-engineer.agent.md`](./agents/telegram-engineer.agent.md):
  engineer for the MCP server and the NOVA music bot.
- [`agents/code-reviewer.agent.md`](./agents/code-reviewer.agent.md): security
  and correctness reviewer for the MCP server, all bots, the package and CI.
- [`agents/movie-store-engineer.agent.md`](./agents/movie-store-engineer.agent.md):
  agent for the NOVA movie store bot (films sold for Stars with trailers).
- [`skills/telegram-bot-builder/SKILL.md`](./skills/telegram-bot-builder/SKILL.md):
  MCP and NOVA music bot workflow: safety gates, catalog, previews, Suno.
- [`skills/telegram-movie-store/SKILL.md`](./skills/telegram-movie-store/SKILL.md):
  movie bot workflow: rights gate, catalog, trailers, file_id delivery, tests.
- [`skills/daily-halacha-booklet/SKILL.md`](./skills/daily-halacha-booklet/SKILL.md):
  weekly "לימוד תורה יומי" Hebrew PDF booklet: plan, sources, render, QA.
- [`instructions/repository.instructions.md`](./instructions/repository.instructions.md):
  repository-wide guardrails.
- [`instructions/copilot.instructions.md`](./instructions/copilot.instructions.md):
  coding-assistant entry point.

Use the root [`README.md`](../README.md) for setup, environment variables,
runtime behavior, and production limitations. BotFather setup, credentials,
deployment, and live payment testing remain manual and explicit.

APM can install this package into the target agent runtime with `apm install`.
