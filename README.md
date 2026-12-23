# Telegram Enterprise MCP

A local STDIO [MCP](https://modelcontextprotocol.io/) server that gives an AI
client guarded access to the Telegram Bot API, plus three Telegram Stars bots
built in the same repository. Use only content you own or are licensed to
distribute.

## Repository layout

| Path | What it is |
| --- | --- |
| `core.py` | Guarded Bot API client: chat allowlist, dry-run default, no retries |
| `server.py` | The MCP server and its 14 tools |
| `tests/` | Offline tests for the MCP server |
| `bots/nova_isr_music_bot/` | Sells music tracks for Stars with playable 30-second previews |
| `bots/nova_isr_movie_bot/` | Sells rights-cleared films for Stars with playable trailers |
| `bots/soul_map_bot/` | "מפת המזל": Hebrew personal reading, unlocked for Stars (also runs 24/7 on GitHub Actions) |
| `.apm/` | Agent package: agents, skills and repository instructions |

Each bot is self-contained, with its own README, `requirements.txt`,
`setup.sh`, `.env.example` and offline test suite.

## MCP server

### Setup

Python 3.12 is recommended. Create the bot with @BotFather and give it only
the channel admin permissions it needs.

```bash
python -m venv .venv
.venv/bin/pip install -r requirements.txt
```

Configure it through your MCP client (see `.env.example` for every variable):

```json
{
  "mcpServers": {
    "telegram": {
      "command": "/absolute/path/.venv/bin/python",
      "args": ["/absolute/path/server.py"],
      "env": {
        "TELEGRAM_BOT_TOKEN": "REPLACE_LOCALLY",
        "TELEGRAM_ALLOWED_CHATS": "@my_channel, -1001234567890",
        "TELEGRAM_ENABLE_WRITES": "false"
      }
    }
  }
}
```

Docker: `docker build -t telegram-mcp .` then
`docker run --rm -i --env-file .env telegram-mcp`.

### Tools

| Kind | Tools |
| --- | --- |
| Read | `bot_info`, `chat_info`, `member_count`, `administrators`, `star_balance`, `transactions` |
| Write | `send_message`, `edit_message`, `pin_message`, `publish_video`, `publish_document`, `publish_paid_media`, `create_invoice`, `create_invite`, `refund` |

Write tools return a dry run (the request they would send) unless
`TELEGRAM_ENABLE_WRITES=true` **and** the call passes `execute=true`. `refund`
also needs `TELEGRAM_ENABLE_REFUNDS=true`. Media tools take existing Telegram
file IDs, never URLs; `publish_document` alone uploads a local PDF (at most
50 MB) and only from `TELEGRAM_UPLOAD_DIR`. Text lengths, Star amounts (1–25,000) and pagination are
validated before anything is sent.

### Safety and limitations

- The write gate is not human approval: configure approvals in your MCP client
  and restrict who can use it.
- Every chat-specific call must name a chat in `TELEGRAM_ALLOWED_CHATS`;
  prefer numeric IDs.
- Writes are never retried automatically, because a transport failure can hide
  a write that succeeded.
- Request logging is kept below the level where HTTP client logs would include
  the bot token in the URL. Audit logging records method and chat only.
- Refunds apply to this bot's invoice payments, not arbitrary channel
  purchases. The bot's Stars balance is not channel revenue.
- An invoice alone does not fulfil an order: the selling bot must answer
  `pre_checkout_query` within 10 seconds, verify `successful_payment`, and
  deliver idempotently. The bots in `bots/` do this.
- No user-account scraping, arbitrary history access or remote endpoint.

## Development

```bash
.venv/bin/pip install pytest ruff
.venv/bin/python -m pytest -q tests        # MCP server
.venv/bin/ruff check .                     # lint, settings in pyproject.toml
cd bots/<bot> && .venv/bin/python -m unittest discover -s tests -p 'test_*.py'
```

CI runs the lint check, the MCP tests, and each bot's suite with its own
dependencies. No test uses `.env`, live Telegram or real payments.

## Production roadmap

1. Durable order and payment service, webhook secret verification,
   deduplication and fulfilment.
2. S3 media ingestion, a local Bot API server for large uploads, scheduling.
3. Remote Streamable HTTP MCP with OAuth, per-principal authorization, an
   approval workflow, immutable audit, rate limits and tenant isolation.
4. AWS deployment (ECS Fargate, Secrets Manager, DynamoDB, SQS, CloudWatch,
   Terraform) with sandbox integration tests.

References: [Bot API](https://core.telegram.org/bots/api) ·
[Telegram Stars payments](https://core.telegram.org/bots/payments-stars) ·
[Model Context Protocol](https://modelcontextprotocol.io/)
