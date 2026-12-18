# NOVA ISR Music Store

Local polling bot for selling rights-cleared MP3 files with Telegram Stars.
Install Python 3.11+ and FFmpeg (`brew install ffmpeg`), then run `bash
setup.sh`. The script creates a private virtual environment and prompts for the
token and numeric admin ID without writing either value to shell history.

## Configuration

Required in `.env`:

```dotenv
BOT_TOKEN=replace-locally
ADMIN_ID=123456789
```

Optional settings:

```dotenv
BOT_USERNAME=NovaISRMusicBot
SUPPORT_HANDLE=guybit5
PRICE_STARS=50
PREVIEW_SECONDS=30
MAX_UPLOAD_MIB=19
LOG_LEVEL=INFO
```

The bot loads `.env` relative to `bot.py`, so it can be launched from any
working directory. Never commit `.env`, `data/store.db`, or media files.

## Layout

- `bot.py`: minimal launcher kept at the bot root for setup compatibility.
- `infra/bot.py`: public Telegram handlers, catalog, delivery, and payment flow.
- `infra/auth.py`: private admin authorization checks.
- `infra/config.py`: environment loading and validated runtime configuration.
- `catalog.json`: local MP3 titles, descriptions, three-line campaigns, and
  Suno cover metadata.
- `logo.png`: canonical BotFather profile icon; it is not sent inside the bot.
- `tests/test_e2e.py`: the single offline E2E suite.
- `data/`: generated previews, videos, cover art and `store.db`; ignored by Git.

## Usage

- `/start`, `/music`: every catalog track is sent automatically, with no
  song-selection menu, as a playable, protected 30-second MP4 preview with its
  Suno cover, three campaign lines, a **Buy full song** Stars button and
  reaction counters (❤️ 🥰 😍 🔥). Buying opens a Stars invoice; a buyer without
  enough Stars sees Telegram's own top-up screen. After payment the full MP3
  arrives in the chat. Reacting keeps the buy button in place.
- Paid Media is only a fallback for tracks without a playable preview, because
  Telegram does not let anyone play locked paid media before purchase.
- `/purchases`: the buyer's tracks, to download again. `/paysupport`: support.

Admin, in a private chat only: `/admin`, then send an MP3 as Telegram audio
with its title in the caption. The bot rejects duplicate files, creates a
midpoint preview with fade-in/out, and stores the original by SHA-256 content
hash. `/stats` reports paid orders and the Stars actually charged; `/balance`
reads the bot's authoritative Telegram Stars balance.

At startup, the bot indexes MP3s from `mp3/nova_isr/` using `catalog.json`,
generates 30-second previews, preview videos and full paid-media videos with
FFmpeg in the ignored `data/` directory, and caches Suno cover art as each
video's thumbnail. Tracks rejected by Suno's copyright filter keep their local
production-tag descriptions and do not claim Suno-generated cover metadata.

## Tests

Run the single offline E2E suite before and after every change:

```bash
.venv/bin/python -m unittest discover -s tests -p 'test_*.py'
```

It needs no `.env`, live Telegram access, customer media or the runtime
database.

## Bot icon

Set the Telegram profile icon manually in **@BotFather**:

1. Send `/setuserpic`.
2. Select `@NovaISRMusicBot`.
3. Upload `logo.png` from this directory.

Telegram does not provide a supported Bot API method for changing a bot's
profile photo at runtime. Keep the BotFather icon and the tracked
`logo.png` synchronized when branding changes.

SQLite uses WAL mode and serialized mutations for reaction and catalog state.
Telegram Stars purchases use `XTR`, server-side order IDs, pre-checkout
validation, idempotent payment recording, and authorized full-track delivery.

Only publish tracks you may commercially distribute. Use Telegram's test
environment or a controlled purchase before launch; this repository's tests do
not perform live payments.

## Production gaps

Add durable checkout reconciliation, monitoring, admin review before
publication, pagination for large catalogs, automated backups, and a webhook
deployment before using this with real customers.
