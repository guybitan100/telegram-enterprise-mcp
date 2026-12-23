"""Telegram Enterprise MCP: a local STDIO MCP server over the Telegram Bot API.

Configuration (environment):
  TELEGRAM_BOT_TOKEN      required
  TELEGRAM_ALLOWED_CHATS  comma-separated chat usernames or numeric IDs
  TELEGRAM_ENABLE_WRITES  "true" lets write tools run when called with execute=true
  TELEGRAM_ENABLE_REFUNDS "true" additionally enables the refund tool
  TELEGRAM_UPLOAD_DIR     folder publish_document may upload PDFs from

Write tools default to a dry run that returns the request they would send.
"""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP

from core import Telegram, pdf_inside, stars


# STDIO MCP uses stdout for the protocol; logging goes to stderr.
logging.basicConfig(level=logging.INFO)
log = logging.getLogger("telegram-mcp")


def load_env_file(path: Path, env: os._Environ[str] | dict[str, str] = os.environ) -> None:
    """Fill unset variables from a local KEY=VALUE file; values are never logged."""
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        key, sep, value = line.strip().partition("=")
        if sep and key and not key.startswith("#"):
            env.setdefault(key.strip(), value.strip().strip("'\""))


load_env_file(Path(__file__).with_name(".env"))


def build_client(env: os._Environ[str] | dict[str, str] = os.environ) -> Telegram:
    token = env.get("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        raise SystemExit("TELEGRAM_BOT_TOKEN is required")
    client = Telegram(
        token,
        env.get("TELEGRAM_ALLOWED_CHATS", ""),
        env.get("TELEGRAM_ENABLE_WRITES") == "true",
    )
    if not client.chats:
        log.warning("TELEGRAM_ALLOWED_CHATS is empty: every chat-specific tool will be refused")
    return client


def require_text(name: str, value: str, maximum: int, *, allow_empty: bool = False) -> str:
    if (not value and not allow_empty) or len(value) > maximum:
        raise ValueError(f"{name} must be {'0' if allow_empty else '1'}..{maximum} characters")
    return value


def require_file_id(file_id: str) -> str:
    if not file_id or "://" in file_id:
        raise ValueError("Use an existing Telegram file ID, not a URL")
    return file_id


def require_upload(path: str, env: os._Environ[str] | dict[str, str] = os.environ) -> Path:
    """Resolve `path` to a PDF inside TELEGRAM_UPLOAD_DIR, at most 50 MB."""
    root = env.get("TELEGRAM_UPLOAD_DIR", "").strip()
    if not root:
        raise ValueError("TELEGRAM_UPLOAD_DIR is not set: document uploads are disabled")
    return pdf_inside(root, path)


mcp = FastMCP("Telegram Enterprise MCP")
tg = build_client()


# Read tools ------------------------------------------------------------------


@mcp.tool()
def bot_info() -> Any:
    """Return the bot's own Telegram profile (getMe)."""
    return tg.call("getMe")


@mcp.tool()
def chat_info(chat_id: str) -> Any:
    """Return details of an allowlisted chat (getChat)."""
    return tg.call("getChat", {"chat_id": chat_id})


@mcp.tool()
def member_count(chat_id: str) -> Any:
    """Return the member count of an allowlisted chat."""
    return tg.call("getChatMemberCount", {"chat_id": chat_id})


@mcp.tool()
def administrators(chat_id: str) -> Any:
    """List the administrators of an allowlisted chat."""
    return tg.call("getChatAdministrators", {"chat_id": chat_id})


@mcp.tool()
def star_balance() -> Any:
    """Return the bot's Telegram Stars balance (not channel revenue)."""
    return tg.call("getMyStarBalance")


@mcp.tool()
def transactions(offset: int = 0, limit: int = 50) -> Any:
    """List the bot's Telegram Stars transactions, newest first (limit 1-100)."""
    if offset < 0 or not 1 <= limit <= 100:
        raise ValueError("offset must be >= 0 and limit 1..100")
    return tg.call("getStarTransactions", {"offset": offset, "limit": limit})


# Write tools: dry run unless writes are enabled and execute=true ----------------


@mcp.tool()
def send_message(chat_id: str, text: str, execute: bool = False) -> Any:
    """Send a text message to an allowlisted chat. Dry run unless execute=true."""
    return tg.call("sendMessage", {"chat_id": chat_id, "text": require_text("text", text, 4096)}, execute)


@mcp.tool()
def edit_message(chat_id: str, message_id: int, text: str, execute: bool = False) -> Any:
    """Replace the text of a bot message. Dry run unless execute=true."""
    payload = {"chat_id": chat_id, "message_id": message_id, "text": require_text("text", text, 4096)}
    return tg.call("editMessageText", payload, execute)


@mcp.tool()
def pin_message(chat_id: str, message_id: int, execute: bool = False) -> Any:
    """Pin a message in an allowlisted chat. Dry run unless execute=true."""
    return tg.call("pinChatMessage", {"chat_id": chat_id, "message_id": message_id}, execute)


@mcp.tool()
def publish_video(chat_id: str, file_id: str, caption: str = "", execute: bool = False) -> Any:
    """Post a video by existing Telegram file ID. Dry run unless execute=true."""
    payload = {
        "chat_id": chat_id,
        "video": require_file_id(file_id),
        "caption": require_text("caption", caption, 1024, allow_empty=True),
    }
    return tg.call("sendVideo", payload, execute)


@mcp.tool()
def publish_document(chat_id: str, path: str, caption: str = "", execute: bool = False) -> Any:
    """Upload a PDF from TELEGRAM_UPLOAD_DIR to an allowlisted chat.

    `path` is relative to TELEGRAM_UPLOAD_DIR. Dry run unless execute=true.
    """
    target = require_upload(path)
    payload = {"chat_id": chat_id, "caption": require_text("caption", caption, 1024, allow_empty=True)}
    files = {"document": (target.name, target.read_bytes(), "application/pdf")}
    return tg.call("sendDocument", payload, execute, files)


@mcp.tool()
def publish_paid_media(
    chat_id: str,
    file_ids: list[str],
    price: int,
    caption: str = "",
    media_type: str = "video",
    execute: bool = False,
) -> Any:
    """Post 1-10 photos or videos (existing file IDs) unlocked for `price` Stars.

    Dry run unless execute=true.
    """
    if media_type not in ("photo", "video") or not 1 <= len(file_ids) <= 10:
        raise ValueError("media_type must be photo or video, with 1..10 file IDs")
    payload = {
        "chat_id": chat_id,
        "star_count": stars(price),
        "media": [{"type": media_type, "media": require_file_id(file_id)} for file_id in file_ids],
        "caption": require_text("caption", caption, 1024, allow_empty=True),
    }
    return tg.call("sendPaidMedia", payload, execute)


@mcp.tool()
def create_invoice(
    chat_id: str, title: str, description: str, order_id: str, price: int, execute: bool = False
) -> Any:
    """Send a Telegram Stars (XTR) invoice. Dry run unless execute=true.

    Creating an invoice does not fulfil an order: the selling bot must answer
    pre_checkout_query and verify successful_payment itself.
    """
    payload = {
        "chat_id": chat_id,
        "title": require_text("title", title, 32),
        "description": require_text("description", description, 255),
        "payload": require_text("order_id", order_id, 128),
        "currency": "XTR",
        "provider_token": "",
        "prices": [{"label": title, "amount": stars(price)}],
    }
    return tg.call("sendInvoice", payload, execute)


@mcp.tool()
def create_invite(chat_id: str, expire_date: int, execute: bool = False) -> Any:
    """Create a single-use invite link expiring at `expire_date` (Unix time).

    Dry run unless execute=true.
    """
    if expire_date <= 0:
        raise ValueError("expire_date must be a Unix timestamp")
    return tg.call("createChatInviteLink", {"chat_id": chat_id, "expire_date": expire_date, "member_limit": 1}, execute)


@mcp.tool()
def refund(user_id: int, charge_id: str, execute: bool = False) -> Any:
    """Refund a Telegram Stars payment made to this bot.

    Requires TELEGRAM_ENABLE_REFUNDS=true. Dry run unless execute=true.
    """
    if os.getenv("TELEGRAM_ENABLE_REFUNDS") != "true":
        raise ValueError("Refunds disabled")
    return tg.call("refundStarPayment", {"user_id": user_id, "telegram_payment_charge_id": charge_id}, execute)


if __name__ == "__main__":
    mcp.run(transport="stdio")
