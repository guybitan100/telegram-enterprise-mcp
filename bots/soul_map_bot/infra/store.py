"""SQLite order store for paid readings (Telegram Stars, XTR)."""

from __future__ import annotations

import asyncio
import secrets
import sqlite3
from datetime import date
from pathlib import Path

from .parsing import Details


class Store:
    def __init__(self, path: Path | str):
        self.db = sqlite3.connect(path, timeout=30)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA busy_timeout=30000")
        self.db.executescript(
            """
            CREATE TABLE IF NOT EXISTS orders(
                id TEXT PRIMARY KEY,
                uid INTEGER NOT NULL,
                name TEXT NOT NULL,
                mother TEXT NOT NULL,
                female INTEGER NOT NULL,
                dob TEXT NOT NULL,
                amount INTEGER NOT NULL,
                paid INTEGER NOT NULL DEFAULT 0,
                charge TEXT UNIQUE,
                created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE INDEX IF NOT EXISTS orders_uid ON orders(uid, paid);
            """
        )
        self.lock = asyncio.Lock()

    def close(self) -> None:
        self.db.close()

    def get(self, order_id: str) -> sqlite3.Row | None:
        return self.db.execute("SELECT * FROM orders WHERE id=?", (order_id,)).fetchone()

    async def pending_order(self, uid: int, details: Details, amount: int) -> sqlite3.Row:
        """Reuse the user's open order for the same person, or create one."""
        key = (uid, details.name, details.mother, int(details.female), details.dob.isoformat(), amount)
        async with self.lock:
            row = self.db.execute(
                "SELECT * FROM orders WHERE uid=? AND name=? AND mother=? AND female=?"
                " AND dob=? AND amount=? AND paid=0",
                key,
            ).fetchone()
            if row:
                return row
            order_id = secrets.token_urlsafe(18)
            self.db.execute(
                "INSERT INTO orders(id, uid, name, mother, female, dob, amount) VALUES(?,?,?,?,?,?,?)",
                (order_id, *key),
            )
            self.db.commit()
            return self.get(order_id)

    def checkout_valid(self, order_id: str, uid: int, currency: str, total: int) -> bool:
        row = self.get(order_id)
        return bool(row and row["uid"] == uid and not row["paid"]
                    and currency == "XTR" and total == row["amount"])

    async def record_payment(self, payment, uid: int) -> tuple[str, sqlite3.Row | None]:
        """Accept a payment once; reject mismatches; make Telegram replays harmless."""
        async with self.lock:
            row = self.get(payment.invoice_payload)
            valid = bool(row and row["uid"] == uid and payment.currency == "XTR"
                         and payment.total_amount == row["amount"])
            if not valid:
                return "invalid", row
            if row["paid"]:
                same = row["charge"] == payment.telegram_payment_charge_id
                return ("replay" if same else "duplicate"), row
            self.db.execute(
                "UPDATE orders SET paid=1, charge=? WHERE id=? AND paid=0",
                (payment.telegram_payment_charge_id, row["id"]),
            )
            self.db.commit()
            return "accepted", self.get(row["id"])

    def paid_orders(self, uid: int, limit: int = 10) -> list[sqlite3.Row]:
        return self.db.execute(
            "SELECT * FROM orders WHERE uid=? AND paid=1 ORDER BY created DESC, rowid DESC LIMIT ?",
            (uid, limit),
        ).fetchall()

    def stats(self) -> tuple[int, int]:
        row = self.db.execute(
            "SELECT COUNT(*) AS n, COALESCE(SUM(amount), 0) AS stars FROM orders WHERE paid=1"
        ).fetchone()
        return row["n"], row["stars"]


def details_of(row: sqlite3.Row) -> Details:
    return Details(row["name"], row["mother"], bool(row["female"]), date.fromisoformat(row["dob"]))
