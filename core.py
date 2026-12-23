"""Guarded Telegram Bot API client used by the MCP server.

Every call passes three gates:

1. Chat allowlist: a payload with ``chat_id`` must name an allowlisted chat.
2. Dry run by default: methods outside ``READ`` only reach Telegram when the
   client is live (``TELEGRAM_ENABLE_WRITES=true``) *and* the caller passes
   ``execute=True``. Otherwise the call returns a description of what it would
   have sent.
3. No retries: a transport failure may hide a write that succeeded, so the
   caller is told the outcome is unknown instead of the request being repeated.
"""

from __future__ import annotations

import logging
from collections.abc import Iterable
from pathlib import Path
from typing import Any

import httpx


READ = {
    "getMe",
    "getChat",
    "getChatMemberCount",
    "getChatAdministrators",
    "getMyStarBalance",
    "getStarTransactions",
    "getUpdates",
}
STARS_MIN, STARS_MAX = 1, 25_000
UPLOAD_MAX_BYTES = 50 * 1024 * 1024  # Bot API upload limit

audit = logging.getLogger("audit")

# httpx logs every request URL at INFO, and Bot API URLs contain the token.
for _name in ("httpx", "httpcore"):
    logging.getLogger(_name).setLevel(logging.WARNING)


def parse_chats(raw: str | Iterable[object]) -> set[str]:
    """Normalize an allowlist from ``"@a, -100123"`` or an iterable; drop blanks."""
    items = raw.split(",") if isinstance(raw, str) else raw
    return {str(item).strip() for item in items if str(item).strip()}


class Telegram:
    def __init__(
        self,
        token: str,
        chats: str | Iterable[object],
        live: bool = False,
        client: httpx.Client | None = None,
    ):
        self.token = token
        self.chats = parse_chats(chats)
        self.live = live
        self.client = client or httpx.Client(timeout=30, follow_redirects=False)

    def call(
        self,
        method: str,
        payload: dict[str, Any] | None = None,
        execute: bool = False,
        files: dict[str, tuple[str, bytes, str]] | None = None,
    ) -> Any:
        """Call a Bot API method through the allowlist and dry-run gates.

        ``files`` maps a field to ``(filename, bytes, mime)`` and sends the call
        as multipart; the dry run reports file names and sizes only.
        """
        payload = payload or {}
        if "chat_id" in payload and str(payload["chat_id"]).strip() not in self.chats:
            raise ValueError("Chat not allowlisted")
        if method not in READ and not (self.live and execute):
            result: dict[str, Any] = {"dry_run": True, "method": method, "payload": payload}
            if files:
                result["files"] = {
                    field: {"name": name, "bytes": len(data)} for field, (name, data, _) in files.items()
                }
            return result
        url = f"https://api.telegram.org/bot{self.token}/{method}"
        try:
            if files:
                form = {key: str(value) for key, value in payload.items()}
                response = self.client.post(url, data=form, files=files)
            else:
                response = self.client.post(url, json=payload)
            data = response.json()
        except (httpx.HTTPError, ValueError):
            # `from None` keeps the token-bearing URL out of the traceback.
            raise RuntimeError("Telegram transport failure; write outcome may be unknown") from None
        if not response.is_success or not isinstance(data, dict) or not data.get("ok"):
            parameters = data.get("parameters", {}) if isinstance(data, dict) else {}
            raise RuntimeError(
                f"Telegram rejected request ({response.status_code}); "
                f"retry_after={parameters.get('retry_after')}"
            )
        audit.info("method=%s chat=%s status=success", method, payload.get("chat_id", "-"))
        return data["result"]


def stars(amount: int) -> int:
    """Validate a Telegram Stars amount."""
    if not STARS_MIN <= amount <= STARS_MAX:
        raise ValueError(f"Stars must be {STARS_MIN}..{STARS_MAX}")
    return amount


def pdf_inside(root: str | Path, path: str) -> Path:
    """Resolve `path` to an existing PDF of at most 50 MB inside `root`."""
    base = Path(root).expanduser().resolve()
    target = (base / path).resolve()
    if not target.is_relative_to(base) or target.suffix.lower() != ".pdf" or not target.is_file():
        raise ValueError("Document must be an existing .pdf file inside the upload folder")
    if not 0 < target.stat().st_size <= UPLOAD_MAX_BYTES:
        raise ValueError("Document must be 1 byte..50 MB")
    return target
