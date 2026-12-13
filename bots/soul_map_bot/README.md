# מפת המזל · Soul Map Bot

A Hebrew Telegram bot that builds a personal "מפת המזל" reading (the soul-map-game "מפת הנשמה" method), using the
same method, tables and daily seeding as the `soul-map-game` skill. It works
like the NOVA music bot: buttons, a free preview, and Telegram Stars to unlock
the full content. Entertainment only; never presented as a real prediction.

## Flow

1. `/start` first sends a sample map image (a fictional person, `assets/sample.png`)
   with a **📄 דוגמה מלאה ב-PDF** button, then the welcome and the price. **✨ לגלות את מפת המזל** starts
   four questions: first name (no family name needed), mother's name, בן/בת (buttons) and Gregorian
   birth date (`3.5.1990`). Users can also send everything in one line, the way
   TikTok comments look: `משה בן רחל 3.5.1990`.
2. The bot replies with a free preview (name, age, Hebrew birth date, sign) and
   a **⭐ פתיחת המפה המלאה** button.
3. The button sends a Telegram Stars invoice (`PRICE_STARS`, default 2 per
   reading). After payment the bot reveals the reading section by section:
   identity card, sign and daily forecast, birth parasha (Israel schedule),
   gematria and name number, numerology, lucky Lotto numbers (6 of 1–37 plus
   a strong number of 1–7, the Mifal HaPais form), and three tarot cards sent as an
   album of card images, then the whole map as a one-page PDF.
4. `/mine` lists the user's paid maps; reopening one shows that day's forecast.

The configured `ADMIN_ID` unlocks readings for free (handy for recording
TikTok videos) and can use `/stats` for paid counts and total Stars.
`/paysupport`, `/new`, `/cancel` and `/help` are also available.

**Coupons.** The admin sends `/coupon` (valid 7 days) or `/coupon 30` (1–365
days) in a private chat to get a free-reading code like `MAZAL-ALAKGUYU7`.
Users tap **🎟 יש לי קוד קופון** on the preview and send the code. A code works
once per user until it expires. Codes are signed with the bot token, so they
survive restarts and rotating the token invalidates them. `/stats` counts
coupon readings separately.

## Run

Install Python 3.11+ and Pango for the PDF (`brew install pango` on a Mac),
then run `bash setup.sh`. Without Pango the bot still runs and skips the PDF. It creates `.venv`, installs
the requirements, and asks for the token and your numeric Telegram user ID
without writing them to shell history. Optional `.env` settings:

```dotenv
BOT_USERNAME=SoulMapBot     # checked at startup, used for the share button
SUPPORT_HANDLE=guybit5
PRICE_STARS=2
FREE_MODE=false   # true = everyone gets the full map for free, no payment
TIME_ZONE=Asia/Jerusalem    # decides when "today's" forecast changes
LOG_LEVEL=INFO
```

Keep one polling instance per token. Never commit `.env` or `data/`.

## Run 24/7 on GitHub Actions

`.github/workflows/soul-map-bot.yml` runs the bot on a GitHub runner without
your computer. Set it up once in the repository settings:

1. **Secrets and variables → Actions → Secrets**: `SOULMAPISRAELBOT` = the
   bot token from @BotFather.
2. Your numeric Telegram user ID (free readings and `/stats`) is read from an
   Actions variable or secret named `SOUL_MAP_ADMIN_ID` or `ADMIN_ID`, if one
   exists; otherwise the bot runs with no admin. Optional variable:
   `SOUL_MAP_BOT_USERNAME` (without `@`) for the share button.
3. **Actions → Soul Map bot → Run workflow** to start it now.

A job may run for at most 6 hours, so a scheduled run starts every 5 hours and
replaces the running one; a push to the bot's files on `main` restarts it too.
Expect a short gap during each handover, and stop any local copy first
(two pollers on one token conflict). Invoices are signed, so a payment made
across a restart is still accepted and delivered. The list of paid readings
(`/mine`, `/stats`) is carried between runs in the Actions cache, which is
best effort: the cache can be evicted. GitHub pauses scheduled workflows after
60 days without repository activity, and its terms limit using Actions as a
hosting service, so move to a server (below) for a long-term launch.

## Run on a server (24/7)

The bot uses long polling, so it needs no public URL. Any host that runs a
Docker container works (for example Railway or Fly.io):

```bash
docker build -t soul-map-bot bots/soul_map_bot
docker run -d --restart unless-stopped \
  -e BOT_TOKEN=... -e ADMIN_ID=... -e BOT_USERNAME=SoulMapIsraelBot \
  -v soul-map-data:/data soul-map-bot
```

On a hosting service, set `BOT_TOKEN` and `ADMIN_ID` as its secret
variables, attach a volume at `/data` (paid orders live in
`/data/soul_map.db`), and run a single instance: two pollers on one token
conflict. Stop the local copy before starting the server one.

## Layout

- `infra/soul_map.py`: the reading, a Python port of the skill's
  `reading.mjs`. Keep its tables and seeding identical to the skill.
- `infra/presentation.py`: Telegram HTML for the preview and each section.
- `infra/pdf.py`: the one-page PDF (WeasyPrint), with the bundled Suez One
  and Assistant fonts in `assets/fonts/` (SIL Open Font License).
- `infra/parsing.py`: validation of names, dates and the one-line format.
- `infra/coupons.py`: signed coupon codes with a built-in expiry day.
- `infra/store.py`: HMAC-signed invoice payloads, XTR checks, and the SQLite
  record of paid readings (one row per Telegram charge id).
- `infra/bot.py`: aiogram handlers and the question flow.
- `assets/tarot/`: the 22 Major Arcana card images, rendered from the
  game page's own card art. Re-render after changing the art with
  `node tools/render_tarot.mjs <path to soul-map-game>/assets/game.html`
  (needs Node and Playwright).

## Tests

```bash
.venv/bin/python -m unittest discover -s tests -p 'test_*.py'
```

The offline suite drives the real dispatcher with a fake Telegram session:
questions, validation, the one-line shortcut, invoices, pre-checkout,
payment replay and forgery, refund on failed delivery, `/mine` and admin access.
It also checks the reading against reference values from the skill's script.
No `.env`, network or real payments are used.

## Before launch

Test a purchase with a small price in Telegram's test environment. Questions
are kept in memory, so a restart asks users to start again; paid orders are in
SQLite and survive restarts.

## Free mode

With `FREE_MODE=true` the bot skips payment and coupons and sends every user the full map. On GitHub Actions it is on by default; to turn payment back on, add the repository variable `SOUL_MAP_FREE` = `false` (Settings → Secrets and variables → Actions → Variables) and restart the workflow.
