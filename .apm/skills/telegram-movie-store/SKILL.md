---
name: telegram-movie-store
description: Build and maintain the NOVA movie store Telegram bot that sells rights-cleared films for Telegram Stars, with playable trailers, posters, reactions, and file_id delivery. Use when creating the movie bot, adding films, changing trailers, catalog, payments, or delivery.
---

# Workflow

1. Inspect the repository, `git status`, and `bots/nova_isr_music_bot/` before
   editing. The movie bot lives at `bots/nova_isr_movie_bot/`: `bot.py`
   launcher, `infra/config.py` (settings), `infra/catalog.py` (validation and
   rights gate), `infra/media.py` (hashing, FFprobe, trailers, thumbnails),
   `infra/store.py` (SQLite), `infra/presentation.py`, `infra/bot.py`
   (handlers, sync, delivery), `catalog.json`, `setup.sh`, `.env.example`,
   `requirements.txt`, `tests/test_e2e.py`, and ignored `data/` and `mp4/`
   directories. Read its README first. Keep changes within the requested scope.
2. Testing is a hard gate: before every bot update, run the offline E2E suite
   (`.venv/bin/python -m unittest discover -s tests -p 'test_*.py'` from the
   bot directory) and record the baseline. After the update, rerun it and add
   coverage for changed behavior. Never place tests in `data/` or at the
   repository root. After tests pass, commit, push to `origin/main`, verify the
   push, and restart or start the bot from its directory.
3. Never request or print `BOT_TOKEN`. Do not commit `.env`, `data/store.db`,
   films, trailers, posters, or credentials.
4. Keep admin actions limited to the numeric `ADMIN_ID` in a private chat.
5. Retain `XTR` validation, server-side order IDs, pre-checkout validation
   (answer within 10 seconds), idempotent payment recording, and an auditable
   refund path. Do not claim live payment verification without evidence.
6. Update the bot README, the root README, and `.github/workflows/ci.yml`
   (add `nova_isr_movie_bot` to the `bots` matrix) when behavior, configuration,
   or the bot list changes.

## Rights gate

1. Ingest only films with a recorded `rights` value: `own`, `licensed`,
   `public-domain`, or `creative-commons`. Sync must skip, and log by title
   only, any catalog entry without one.
2. Refuse requests to sell films the owner has no rights to, including
   downloads, rips, or screen recordings of commercial releases.
3. Keep the rights value out of public captions; it is internal audit data.

## Configuration

Required in `.env`: `BOT_TOKEN`, `ADMIN_ID`. Optional, validated with the music
bot's `env_int` helper:

```dotenv
BOT_USERNAME=NovaISRMovieBot
SUPPORT_HANDLE=guybit5
PRICE_STARS=150
PREVIEW_SECONDS=60
TRAILER_MAX_HEIGHT=720
MAX_UPLOAD_MIB=49
PROTECT_PURCHASES=true
LOG_LEVEL=INFO
```

Load `.env` relative to the bot, not the working directory, and fail clearly
at startup on invalid values.

## Catalog

`catalog.json` holds one entry per film:

```json
{
  "file": "night_drive.mp4",
  "title": "night drive",
  "year": 2026,
  "runtime_min": 14,
  "genres": ["thriller", "short"],
  "age_rating": "13+",
  "description": "A courier crosses Tel Aviv after midnight with a package nobody will name.",
  "campaign": ["🎬 Night Drive", "🌃 One courier. One night. No questions.", "▶️ Watch the 60-second trailer now"],
  "poster": "posters/night_drive.jpg",
  "trailer_start": 90,
  "subtitles": ["subs/night_drive.he.srt"],
  "price_stars": null,
  "rights": "own"
}
```

1. Keep titles normalized; apply title case only at the presentation boundary.
2. Campaigns are exactly three short lines. Descriptions are concise and
   spoiler-free.
3. `trailer_start` (seconds) is optional; default to 10% of the runtime, never
   the final 20%. `price_stars` is optional and overrides `PRICE_STARS`.
4. Never fabricate year, runtime, cast, or ratings. Probe runtime with
   FFprobe; take the rest from the owner or a source the owner names.

## Ingestion

1. Scan only the configured `mp4/nova_isr/` directory for `.mp4`, `.mov`, and
   `.mkv`. Never recurse into `.env`, `.venv`, databases, caches, or unrelated
   media. Reject paths supplied by users.
2. Startup sync is idempotent: hash each local film with SHA-256 (streamed in
   chunks), upsert by hash, and tolerate one missing poster or failed trailer
   without blocking the others.
3. Generate trailers inside `data/` with FFmpeg and bounded timeouts:
   H.264 (`-preset veryfast -crf 23`), AAC 128k, scaled to at most
   `TRAILER_MAX_HEIGHT`, 1-second fade in/out, `-movflags +faststart`, burned-in
   subtitles only if the owner asks. Verify the result with FFprobe and keep it
   under 50 MB.
4. Build the Telegram thumbnail from the poster: JPEG, at most 320 px on the
   longest side and under 200 kB. Without a poster, grab a frame from the
   trailer midpoint.
5. Full films over the 50 MB cloud upload limit are not uploaded by the bot.
   Mark them `awaiting_upload` and tell the admin to send the file privately to
   the bot as a video or document; the authenticated upload handler stores the
   `file_id` and `file_unique_id` without downloading (bots cannot download
   files over 20 MB). Alternatively, the owner may run a local Bot API server.
   Never split or recompress a paid film to fit.
6. Report exact counts: source files, indexed films, trailers, thumbnails,
   films with a stored `file_id`, and films awaiting admin upload. Do not
   claim Telegram delivery when only local indexing ran.

## Public flow

1. `/start` and `/movies` send every published film's trailer as a protected,
   playable video (`supports_streaming=True`, poster thumbnail, caption with
   the three campaign lines, runtime, and age rating) with a Stars purchase
   button. No selection menu, no next/previous navigation.
2. The purchase callback validates the film and creates one Stars invoice for
   the stored price. Paid Media (`sendPaidMedia`) is only a fallback when no
   trailer exists, because locked paid media cannot be played before purchase.
3. If the buyer lacks Stars, Telegram's native top-up screen appears; do not
   build a custom card/ILS checkout or hard-code top-up packages.
4. After `successful_payment`, record the order idempotently, then deliver the
   film by `file_id` with `protect_content` set from `PROTECT_PURCHASES`. A
   delivery failure must not lose the order; `/purchases` lets the buyer
   re-request any film they own. Send subtitle files as documents after the
   film when present.
5. Reaction buttons show server-counted per-film totals, toggled by
   `(user, film, reaction)` under the SQLite mutation lock; never trust
   client-supplied counts.
6. Admin commands (private, `ADMIN_ID` only): `/admin`, `/sync` (re-read the
   catalog and report counts), `/stats` (paid orders and Stars per film),
   `/balance` (authoritative Telegram Stars balance), `/refund <order id>`
   (refund an invoice payment and revoke ownership), and video/document upload
   with the film's catalog title in the caption.
7. A failed delivery after payment never refunds automatically: the order
   stays paid and the buyer retries from `/purchases`. Refunds are an explicit
   admin action.

## Offline E2E coverage

Cover in `bots/nova_isr_movie_bot/tests/test_e2e.py`, with stubbed Telegram
calls and tiny generated clips (for example
`ffmpeg -f lavfi -i testsrc=duration=3:size=320x240 -f lavfi -i sine=duration=3`):

- catalog validation, the rights gate, and idempotent sync;
- trailer and thumbnail generation limits, skipped when FFmpeg is unavailable;
- trailer post contents and the purchase button;
- invoice creation, pre-checkout validation (wrong amount, currency, user,
  stale order), payment idempotency, and delivery authorization;
- oversized films marked `awaiting_upload` and admin `file_id` capture;
- reaction toggles and admin authorization;
- no token or secret appears in logs or errors.
