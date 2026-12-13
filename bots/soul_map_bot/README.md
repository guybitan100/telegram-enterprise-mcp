# מפת הנשמה · Soul Map Bot

A Hebrew Telegram bot that builds a personal "מפת הנשמה" reading, using the
same method, tables and daily seeding as the `soul-map-game` skill. It works
like the NOVA music bot: buttons, a free preview, and Telegram Stars to unlock
the full content. Entertainment only; never presented as a real prediction.

## Flow

1. `/start` shows the welcome and the price. **✨ לגלות את מפת הנשמה** starts
   four questions: full name, mother's name, בן/בת (buttons) and Gregorian
   birth date (`3.5.1990`). Users can also send everything in one line, the way
   TikTok comments look: `משה כהן בן רחל 3.5.1990`.
2. The bot replies with a free preview (name, age, Hebrew birth date, sign) and
   a **⭐ פתיחת המפה המלאה** button.
3. The button sends a Telegram Stars invoice (`PRICE_STARS`, default 5 per
   reading). After payment the bot reveals the reading section by section:
   identity card, sign and daily forecast, birth parasha (Israel schedule),
   gematria and name number, numerology, and three tarot cards.
4. `/mine` lists the user's paid maps; reopening one shows that day's forecast.

The configured `ADMIN_ID` unlocks readings for free (handy for recording
TikTok videos) and can use `/stats` for paid counts and total Stars.
`/paysupport`, `/new`, `/cancel` and `/help` are also available.

## Run

Install Python 3.11+, then run `bash setup.sh`. It creates `.venv`, installs
the requirements, and asks for the token and your numeric Telegram user ID
without writing them to shell history. Optional `.env` settings:

```dotenv
BOT_USERNAME=SoulMapBot     # checked at startup, used for the share button
SUPPORT_HANDLE=guybit5
PRICE_STARS=5
TIME_ZONE=Asia/Jerusalem    # decides when "today's" forecast changes
LOG_LEVEL=INFO
```

Keep one polling instance per token. Never commit `.env` or `data/`.

## Layout

- `infra/soul_map.py`: the reading, a Python port of the skill's
  `reading.mjs`. Keep its tables and seeding identical to the skill.
- `infra/presentation.py`: Telegram HTML for the preview and each section.
- `infra/parsing.py`: validation of names, dates and the one-line format.
- `infra/store.py`: SQLite orders with XTR checks, idempotent payments.
- `infra/bot.py`: aiogram handlers and the question flow.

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
