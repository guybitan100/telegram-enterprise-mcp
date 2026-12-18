import logging

import httpx
import pytest

from core import Telegram, parse_chats, stars


def mock_client(status=200, body=None):
    body = {"ok": True, "result": 42} if body is None else body
    return httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(status, json=body)))


def test_writes_are_dry_run_unless_live():
    assert Telegram("secret", ["@a"]).call("sendMessage", {"chat_id": "@a"}, True)["dry_run"]


def test_live_writes_still_need_execute():
    assert Telegram("x", ["@a"], True).call("sendMessage", {"chat_id": "@a"})["dry_run"]


def test_live_execute_reaches_telegram():
    assert Telegram("x", ["@a"], True, mock_client()).call("sendMessage", {"chat_id": "@a"}, True) == 42


def test_allowlist():
    with pytest.raises(ValueError):
        Telegram("x", ["@a"]).call("getChat", {"chat_id": "@b"})


def test_allowlist_parsing_trims_and_drops_blanks():
    assert parse_chats("@a, -100123 ,,") == {"@a", "-100123"}
    assert parse_chats("") == set()
    assert parse_chats([-100123, " @a "]) == {"-100123", "@a"}
    assert Telegram("x", "@a, @b", client=mock_client()).call("getChat", {"chat_id": "@b"}) == 42
    with pytest.raises(ValueError):
        Telegram("x", "").call("getChat", {"chat_id": ""})


def test_rejection_does_not_leak_secrets():
    client = mock_client(400, {"ok": False, "description": "secret"})
    with pytest.raises(RuntimeError, match="Telegram rejected") as error:
        Telegram("secret", [], False, client).call("getMe")
    assert "secret" not in str(error.value)


def test_non_json_response_is_a_transport_failure():
    client = httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(502, text="bad gateway")))
    with pytest.raises(RuntimeError, match="outcome may be unknown"):
        Telegram("x", [], False, client).call("getMe")


def test_request_logging_never_contains_the_token(caplog):
    caplog.set_level(logging.DEBUG)
    Telegram("123:super-secret-token", [], False, mock_client()).call("getMe")
    assert "super-secret-token" not in caplog.text


@pytest.mark.parametrize("amount", [0, 25001, -1])
def test_invalid_stars(amount):
    with pytest.raises(ValueError):
        stars(amount)
