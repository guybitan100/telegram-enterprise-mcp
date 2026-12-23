"""Send one booklet PDF from booklets/ to the daily-halacha channel.

Used by .github/workflows/publish-halacha-booklet.yml. Environment:
  BOT_TOKEN  token of @DailyHalachaBot (GitHub secret DAILYHALACHABOT)
  CHAT_ID    the channel's @username or numeric ID; the only chat allowed
  PDF        path relative to booklets/
  CAPTION    optional, at most 1024 characters
  SEND       "true" sends; anything else is a dry run
  FIND       "true" lists the channels the bot has seen (id, title, username)
             instead of publishing; needs only BOT_TOKEN
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import Telegram, pdf_inside  # noqa: E402


BOOKLETS = Path(__file__).resolve().parent.parent / "booklets"


def find_channels(token: str, client=None) -> list[dict]:
    """Channels named in the bot's pending updates (joins, posts, admin changes)."""
    tg = Telegram(token, [], **({"client": client} if client else {}))
    updates = tg.call("getUpdates", {"allowed_updates": ["my_chat_member", "channel_post"]})
    found: dict[int, dict] = {}
    for update in updates:
        for key in ("my_chat_member", "channel_post", "edited_channel_post"):
            chat = (update.get(key) or {}).get("chat") or {}
            if chat.get("type") == "channel":
                found[chat["id"]] = {k: chat.get(k) for k in ("id", "title", "username")}
    return list(found.values())


def main(env: dict[str, str] | os._Environ[str] = os.environ, client=None) -> dict:
    token, chat = env.get("BOT_TOKEN", "").strip(), env.get("CHAT_ID", "").strip()
    if env.get("FIND") == "true":
        if not token:
            raise SystemExit("BOT_TOKEN is required")
        channels = find_channels(token, client)
        hint = "Put the id in the repository variable DAILY_HALACHA_CHAT_ID."
        if not channels:
            hint = "No channel found: post any message in the channel, then run this again."
        return {"channels": channels, "next": hint}
    if not token or not chat:
        raise SystemExit("BOT_TOKEN and CHAT_ID are required")
    caption = env.get("CAPTION", "")
    if len(caption) > 1024:
        raise SystemExit("CAPTION must be at most 1024 characters")
    pdf = pdf_inside(BOOKLETS, env.get("PDF", ""))
    send = env.get("SEND") == "true"
    tg = Telegram(token, [chat], live=send, **({"client": client} if client else {}))
    result = tg.call(
        "sendDocument",
        {"chat_id": chat, "caption": caption},
        execute=send,
        files={"document": (pdf.name, pdf.read_bytes(), "application/pdf")},
    )
    if send:
        return {"sent": True, "message_id": result.get("message_id")}
    return result


if __name__ == "__main__":
    print(json.dumps(main(), ensure_ascii=False, indent=2))
