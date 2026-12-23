import httpx
import pytest

from tools import publish_booklet


@pytest.fixture
def booklets(tmp_path, monkeypatch):
    (tmp_path / "week.pdf").write_bytes(b"%PDF-1.7 week")
    monkeypatch.setattr(publish_booklet, "BOOKLETS", tmp_path)
    return tmp_path


def env(**extra):
    return {"BOT_TOKEN": "123:offline-test-token", "CHAT_ID": "@daf", "PDF": "week.pdf", **extra}


def test_dry_run_by_default(booklets):
    result = publish_booklet.main(env(CAPTION="שבוע פרשת בא"))
    assert result["dry_run"] and result["payload"] == {"chat_id": "@daf", "caption": "שבוע פרשת בא"}
    assert result["files"] == {"document": {"name": "week.pdf", "bytes": 13}}


def test_send_uploads_and_reports_message_id(booklets):
    seen = {}

    def handler(request):
        seen["body"] = request.content
        return httpx.Response(200, json={"ok": True, "result": {"message_id": 9}})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    assert publish_booklet.main(env(SEND="true"), client) == {"sent": True, "message_id": 9}
    assert b"%PDF-1.7 week" in seen["body"]


@pytest.mark.parametrize("pdf", ["../x.pdf", "missing.pdf", ""])
def test_refuses_files_outside_booklets(booklets, pdf):
    with pytest.raises(ValueError):
        publish_booklet.main(env(PDF=pdf))


@pytest.mark.parametrize("missing", ["BOT_TOKEN", "CHAT_ID"])
def test_requires_token_and_chat(booklets, missing):
    with pytest.raises(SystemExit):
        publish_booklet.main({**env(), missing: ""})


def test_find_lists_channels_only_and_sends_nothing(booklets):
    seen = []
    updates = [
        {"my_chat_member": {"chat": {"id": -1001, "title": "דף יומי", "type": "channel"}}},
        {"channel_post": {"chat": {"id": -1001, "title": "דף יומי", "type": "channel"}}},
        {"message": {"chat": {"id": 5, "type": "private"}}},
    ]

    def handler(request):
        seen.append(request.url.path.rsplit("/", 1)[-1])
        return httpx.Response(200, json={"ok": True, "result": updates})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    result = publish_booklet.main({"BOT_TOKEN": "123:t", "FIND": "true"}, client)
    assert result["channels"] == [{"id": -1001, "title": "דף יומי", "username": None}]
    assert seen == ["getUpdates"]
