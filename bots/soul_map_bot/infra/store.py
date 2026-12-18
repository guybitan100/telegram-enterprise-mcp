"""Signed invoices and the SQLite record of paid readings (Telegram Stars, XTR).

The invoice payload carries the reading details plus an HMAC over the buyer,
the price and the details. Payment checks need no server-side pending order,
so a payment still validates after the bot restarts (for example on the
GitHub Actions runner, which restarts every few hours). Paid readings are
stored once per Telegram charge id, which makes payment replays harmless.
"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import sqlite3
from datetime import date
from pathlib import Path

from .parsing import Details


PAYLOAD_MAX = 128  # Telegram's invoice payload limit, in bytes
_SIG_LEN = 20


class Signer:
    def __init__(self, secret: str):
        self.key = hashlib.sha256(b"soul-map-invoice:" + secret.encode()).digest()

    def _sig(self, uid: int, amount: int, body: str) -> str:
        msg = f"{uid}|{amount}|{body}".encode()
        return hmac.new(self.key, msg, hashlib.sha256).hexdigest()[:_SIG_LEN]

    def payload(self, uid: int, amount: int, details: Details) -> str:
        body = f"{details.dob.isoformat()}|{int(details.female)}|{details.name}|{details.mother}"
        payload = f"{body}|{self._sig(uid, amount, body)}"
        if len(payload.encode()) > PAYLOAD_MAX:
            raise ValueError("invoice payload too long")
        return payload

    def verify(self, payload: str, uid: int, amount: int) -> Details | None:
        body, _, sig = payload.rpartition("|")
        if not body or not hmac.compare_digest(sig, self._sig(uid, amount, body)):
            return None
        try:
            dob, female, name, mother = body.split("|")
            return Details(name, mother, female == "1", date.fromisoformat(dob))
        except ValueError:
            return None


class Store:
    def __init__(self, path: Path | str, secret: str):
        self.signer = Signer(secret)
        self.db = sqlite3.connect(path, timeout=30)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA busy_timeout=30000")
        self.db.executescript(
            """
            CREATE TABLE IF NOT EXISTS readings(
                id INTEGER PRIMARY KEY,
                uid INTEGER NOT NULL,
                name TEXT NOT NULL,
                mother TEXT NOT NULL,
                female INTEGER NOT NULL,
                dob TEXT NOT NULL,
                amount INTEGER NOT NULL,
                charge TEXT UNIQUE NOT NULL,
                created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE INDEX IF NOT EXISTS readings_uid ON readings(uid);
            CREATE TABLE IF NOT EXISTS coupon_uses(
                code TEXT NOT NULL,
                uid INTEGER NOT NULL,
                created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (code, uid)
            );
            """
        )
        self.lock = asyncio.Lock()

    def close(self) -> None:
        self.db.close()

    def invoice_payload(self, uid: int, details: Details, amount: int) -> str:
        return self.signer.payload(uid, amount, details)

    def checkout_valid(self, payload: str, uid: int, currency: str, total: int) -> bool:
        return currency == "XTR" and self.signer.verify(payload, uid, total) is not None

    async def record_payment(self, payment, uid: int, price: int) -> tuple[str, Details | None]:
        """Accept a signed payment once; Telegram replays of the same charge are reported."""
        details = None
        if payment.currency == "XTR" and payment.total_amount == price:
            details = self.signer.verify(payment.invoice_payload, uid, payment.total_amount)
        if details is None:
            return "invalid", None
        async with self.lock:
            cursor = self.db.execute(
                "INSERT OR IGNORE INTO readings(uid, name, mother, female, dob, amount, charge)"
                " VALUES(?,?,?,?,?,?,?)",
                (uid, details.name, details.mother, int(details.female), details.dob.isoformat(),
                 payment.total_amount, payment.telegram_payment_charge_id),
            )
            self.db.commit()
        return ("accepted" if cursor.rowcount else "replay"), details

    async def redeem_coupon(self, code: str, uid: int, details: Details) -> bool:
        """Use a coupon once per user; record the free reading for /mine."""
        async with self.lock:
            cursor = self.db.execute(
                "INSERT OR IGNORE INTO coupon_uses(code, uid) VALUES(?, ?)", (code, uid)
            )
            if cursor.rowcount:
                self.db.execute(
                    "INSERT INTO readings(uid, name, mother, female, dob, amount, charge)"
                    " VALUES(?,?,?,?,?,0,?)",
                    (uid, details.name, details.mother, int(details.female),
                     details.dob.isoformat(), f"coupon:{code}:{uid}"),
                )
            self.db.commit()
        return bool(cursor.rowcount)

    def coupon_count(self) -> int:
        return self.db.execute("SELECT COUNT(*) FROM coupon_uses").fetchone()[0]

    def get(self, reading_id: int) -> sqlite3.Row | None:
        return self.db.execute("SELECT * FROM readings WHERE id=?", (reading_id,)).fetchone()

    def paid_readings(self, uid: int, limit: int = 10) -> list[sqlite3.Row]:
        return self.db.execute(
            "SELECT * FROM readings WHERE uid=? ORDER BY id DESC LIMIT ?", (uid, limit)
        ).fetchall()

    def stats(self) -> tuple[int, int]:
        row = self.db.execute(
            "SELECT COUNT(*) AS n, COALESCE(SUM(amount), 0) AS stars FROM readings WHERE amount > 0"
        ).fetchone()
        return row["n"], row["stars"]


def details_of(row: sqlite3.Row) -> Details:
    return Details(row["name"], row["mother"], bool(row["female"]), date.fromisoformat(row["dob"]))
