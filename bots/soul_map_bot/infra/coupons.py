"""Free-reading coupon codes.

A code carries its own expiry day and an HMAC keyed by the bot token, so it
stays valid across restarts without any stored state (the Actions runner
restarts every few hours). Each user can redeem a given code once; that
record lives in SQLite and is kept between runs on a best-effort basis.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import re
from datetime import date, timedelta


PREFIX = "MAZAL-"
_EPOCH = date(2026, 1, 1)
_SIG_LEN = 6
_PATTERN = re.compile(r"^\s*(?:MAZAL-?)?([A-Z2-7]{3})([A-Z2-7]{6})\s*$", re.IGNORECASE)


_ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567"


def _b32(data: bytes) -> str:
    return base64.b32encode(data).decode().rstrip("=")


def _encode_day(offset: int) -> str:
    """Three base32 digits: days since 2026-01-01, up to ~89 years."""
    return "".join(_ALPHABET[(offset >> shift) & 31] for shift in (10, 5, 0))


def _decode_day(text: str) -> int:
    value = 0
    for ch in text:
        value = value * 32 + _ALPHABET.index(ch)
    return value


class Coupons:
    def __init__(self, secret: str):
        self.key = hashlib.sha256(b"soul-map-coupon:" + secret.encode()).digest()

    def _sig(self, day_code: str) -> str:
        return _b32(hmac.new(self.key, day_code.encode(), hashlib.sha256).digest())[:_SIG_LEN]

    def create(self, today: date, days: int) -> tuple[str, date]:
        """A code valid through `today + days - 1` (inclusive)."""
        expires = today + timedelta(days=days - 1)
        day_code = _encode_day((expires - _EPOCH).days)
        return f"{PREFIX}{day_code}{self._sig(day_code)}", expires

    def check(self, code: str, today: date) -> tuple[str | None, date | None]:
        """Return (normalized code, expiry) for a valid unexpired code, else (None, None)."""
        match = _PATTERN.match(code or "")
        if not match:
            return None, None
        day_code, sig = match[1].upper(), match[2].upper()
        if not hmac.compare_digest(sig, self._sig(day_code)):
            return None, None
        expires = _EPOCH + timedelta(days=_decode_day(day_code))
        if expires < today:
            return None, expires
        return f"{PREFIX}{day_code}{sig}", expires
