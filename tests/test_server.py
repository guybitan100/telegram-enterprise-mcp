import asyncio
import os

import httpx
import pytest


os.environ["TELEGRAM_BOT_TOKEN"] = "123:offline-test-token"
os.environ["TELEGRAM_ALLOWED_CHATS"] = "@a, -100123"
# Set, not removed, so a developer's real .env can never fill them in.
os.environ["TELEGRAM_ENABLE_WRITES"] = "false"
os.environ["TELEGRAM_ENABLE_REFUNDS"] = "false"
os.environ["TELEGRAM_UPLOAD_DIR"] = ""

import server  # noqa: E402
from core import Telegram  # noqa: E402


def test_every_tool_has_a_description():
    tools = asyncio.run(server.mcp.list_tools())
    assert len(tools) == 15
    assert all(tool.description and tool.description.strip() for tool in tools)


def test_allowlist_comes_from_the_environment():
    assert server.tg.chats == {"@a", "-100123"}
    assert not server.tg.live


def test_missing_token_fails_clearly():
    with pytest.raises(SystemExit, match="TELEGRAM_BOT_TOKEN"):
        server.build_client({})


def test_write_tools_dry_run_with_validated_payloads():
    result = server.send_message("@a", "hello", execute=True)
    assert result == {"dry_run": True, "method": "sendMessage", "payload": {"chat_id": "@a", "text": "hello"}}
    invoice = server.create_invoice("-100123", "Film", "Full film", "order-1", 150)
    assert invoice["payload"]["currency"] == "XTR"
    assert invoice["payload"]["prices"] == [{"label": "Film", "amount": 150}]


@pytest.mark.parametrize(
    "call",
    [
        lambda: server.send_message("@a", ""),
        lambda: server.send_message("@a", "x" * 4097),
        lambda: server.send_message("@other", "hi"),
        lambda: server.publish_video("@a", "https://example.com/v.mp4"),
        lambda: server.publish_paid_media("@a", [], 10),
        lambda: server.publish_paid_media("@a", ["id"], 10, media_type="audio"),
        lambda: server.publish_paid_media("@a", ["id"], 0),
        lambda: server.create_invoice("@a", "x" * 33, "d", "o", 10),
        lambda: server.create_invite("@a", 0),
        lambda: server.transactions(limit=101),
        lambda: server.refund(42, "charge"),
    ],
)
def test_invalid_input_is_refused(call):
    with pytest.raises(ValueError):
        call()


def test_read_tool_reaches_telegram(monkeypatch):
    client = httpx.Client(transport=httpx.MockTransport(
        lambda request: httpx.Response(200, json={"ok": True, "result": {"id": -100123}})))
    monkeypatch.setattr(server, "tg", Telegram("123:offline-test-token", "-100123", client=client))
    assert server.chat_info("-100123") == {"id": -100123}


@pytest.fixture
def upload_dir(tmp_path, monkeypatch):
    (tmp_path / "week.pdf").write_bytes(b"%PDF-1.7 test")
    (tmp_path / "notes.txt").write_text("not a pdf")
    monkeypatch.setenv("TELEGRAM_UPLOAD_DIR", str(tmp_path))
    return tmp_path


def test_publish_document_dry_run_reports_file_not_bytes(upload_dir):
    result = server.publish_document("@a", "week.pdf", "שבוע פרשת בא", execute=True)
    assert result["dry_run"] and result["method"] == "sendDocument"
    assert result["payload"] == {"chat_id": "@a", "caption": "שבוע פרשת בא"}
    assert result["files"] == {"document": {"name": "week.pdf", "bytes": 13}}


def test_publish_document_uploads_multipart_when_live(upload_dir, monkeypatch):
    seen = {}

    def handler(request):
        seen["type"] = request.headers["content-type"]
        seen["body"] = request.content
        return httpx.Response(200, json={"ok": True, "result": {"message_id": 7}})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    monkeypatch.setattr(server, "tg", Telegram("123:offline-test-token", "@a", True, client))
    assert server.publish_document("@a", "week.pdf", execute=True) == {"message_id": 7}
    assert seen["type"].startswith("multipart/form-data")
    assert b"%PDF-1.7 test" in seen["body"] and b'filename="week.pdf"' in seen["body"]


@pytest.mark.parametrize("path", ["../outside.pdf", "notes.txt", "missing.pdf", "/etc/passwd"])
def test_publish_document_refuses_paths_outside_rules(upload_dir, path):
    (upload_dir.parent / "outside.pdf").write_bytes(b"%PDF")
    with pytest.raises(ValueError):
        server.publish_document("@a", path)


def test_publish_document_needs_upload_dir_and_allowlisted_chat(upload_dir, monkeypatch):
    with pytest.raises(ValueError, match="not allowlisted"):
        server.publish_document("@other", "week.pdf")
    monkeypatch.delenv("TELEGRAM_UPLOAD_DIR")
    with pytest.raises(ValueError, match="disabled"):
        server.publish_document("@a", "week.pdf")


def test_env_file_fills_only_unset_values(tmp_path):
    path = tmp_path / ".env"
    path.write_text("# comment\nTELEGRAM_BOT_TOKEN='from-file'\nTELEGRAM_ALLOWED_CHATS=@file\nBROKEN\n")
    env = {"TELEGRAM_ALLOWED_CHATS": "@client"}
    server.load_env_file(path, env)
    assert env == {"TELEGRAM_ALLOWED_CHATS": "@client", "TELEGRAM_BOT_TOKEN": "from-file"}
    server.load_env_file(tmp_path / "missing", env)
