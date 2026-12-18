# NOVA ISR Movie Store

Local polling bot that sells rights-cleared films for Telegram Stars. It is the
video counterpart of `bots/nova_isr_music_bot`. Install Python 3.11+ and FFmpeg
(`brew install ffmpeg`), then run `bash setup.sh`. The script creates a private
virtual environment and prompts for the token and numeric admin ID without
writing either value to shell history.

Only sell films you made or are licensed to distribute. Every catalog entry
must record its `rights` basis (`own`, `licensed`, `public-domain`,
`creative-commons`); entries without one are never published.

## Configuration

Required in `.env`:

```dotenv
BOT_TOKEN=replace-locally
ADMIN_ID=123456789
```

Optional settings (see `.env.example`):

| Setting | Default | Meaning |
| --- | --- | --- |
| `BOT_USERNAME` | — | refuse to start if the token belongs to another bot |
| `SUPPORT_HANDLE` | `guybit5` | shown in `/paysupport` and failure messages |
| `PRICE_STARS` | `150` | default film price; `price_stars` in the catalog overrides it |
| `PREVIEW_SECONDS` | `60` | trailer length (5–180) |
| `TRAILER_MAX_HEIGHT` | `720` | trailer resolution cap |
| `MAX_UPLOAD_MIB` | `49` | largest film the bot uploads itself (cloud Bot API limit: 50) |
| `PROTECT_PURCHASES` | `true` | buyers cannot forward or save delivered films |

The bot loads `.env` relative to `bot.py`. Never commit `.env`, `data/`, or
films.

## Adding films

1. Put the film (`.mp4`, `.mov` or `.mkv`), and optionally a poster and
   subtitle files, under `mp4/nova_isr/` (ignored by Git).
2. Add an entry to `catalog.json`:

   ```json
   {
     "file": "night_drive.mp4",
     "title": "night drive",
     "year": 2026,
     "runtime_min": 14,
     "genres": ["thriller", "short"],
     "age_rating": "13+",
     "description": "A courier crosses Tel Aviv after midnight with a package nobody will name.",
     "campaign": ["🎬 Night Drive", "🌃 One courier. One night. No questions.", "▶️ Watch the trailer now"],
     "poster": "posters/night_drive.jpg",
     "trailer_start": 90,
     "subtitles": ["subs/night_drive.he.srt"],
     "price_stars": null,
     "rights": "own"
   }
   ```

   `file`, `title`, `description`, three `campaign` lines and `rights` are
   required. Paths are relative to `mp4/nova_isr/` and may not leave it.
   `runtime_min` is probed with FFprobe when missing.
3. Restart the bot, or send `/sync` to it privately as the admin. The reply
   counts catalog entries, rejected entries, missing files, failures, indexed
   films, trailers, thumbnails, published films and films awaiting upload.

On sync the bot hashes each film (SHA-256, cached by size and mtime), cuts a
trailer from the opening of the film (10% in by default, never more than a
third of the film and never past the 80% mark, so the ending is not given away),
encodes it as H.264/AAC MP4 at up to 720p with fades and `+faststart`, and makes
a JPEG thumbnail of at most 320 px from the poster, or from a trailer frame.
Removing an entry from the catalog unpublishes the film; buyers keep access.

### Films over 50 MB

The cloud Bot API lets a bot upload at most 50 MB, so a larger film is marked
*awaiting upload* and is not shown. Send it to the bot privately, as the admin,
as a video or a video document, with the film's catalog title as the caption.
Telegram keeps the file; the bot stores its `file_id` and publishes the film.
Nothing is downloaded, split, or recompressed. Small films are uploaded by the
bot on the first sale, and their `file_id` is reused afterwards.

## Using the bot

- `/start`, `/movies`: one playable, protected trailer per published film with
  a Stars purchase button and 🍿 ❤️ 🔥 😱 reaction counters. If a film has no
  trailer, Paid Media is used instead (Telegram does not let anyone play
  locked paid media before purchase, so it is only a fallback).
- Buying opens a Stars invoice. A buyer without enough Stars sees Telegram's
  own top-up screen. After payment the film, then its subtitle files, arrive in
  the chat.
- `/purchases`: the buyer's films, to watch again.
- `/paysupport`: payment support contact.

Admin, in a private chat only: `/admin` (help and films awaiting upload),
`/sync`, `/stats` (sales and Stars per film), `/balance` (Telegram's Stars
balance), `/refund <order id>` (refunds an invoice payment and removes access).

If delivery fails after payment, the order stays paid and the buyer can retry
from `/purchases`; refunds are an explicit admin action.

## Layout

- `bot.py`: launcher.
- `infra/config.py`: `.env` loading and validated settings.
- `infra/catalog.py`: catalog validation and the rights gate.
- `infra/media.py`: hashing, FFprobe, trailer and thumbnail generation.
- `infra/store.py`: SQLite films, orders and reactions (WAL, serialized writes).
- `infra/presentation.py`: titles, captions, button labels.
- `infra/bot.py`: Telegram handlers, catalog sync and delivery.
- `tests/test_e2e.py`: the single offline E2E suite.

## Tests

Run before and after every change:

```bash
.venv/bin/python -m unittest discover -s tests -p 'test_*.py'
```

The suite feeds updates through the real dispatcher with a fake Telegram
session. It needs no `.env`, network, payments or real films; the sync test
generates tiny clips with FFmpeg and is skipped when FFmpeg is missing.

## Bot icon

Set the profile icon manually in **@BotFather** with `/setuserpic`. If you add a
`logo.png` here for that, it is for BotFather only; the bot does not send it.

## Production gaps

Live Telegram delivery and Stars payments are not verified by the tests; run a
controlled purchase before launch. Add pagination for large catalogs, webhook
deployment, monitoring, backups, and checkout reconciliation before using this
with real customers.
