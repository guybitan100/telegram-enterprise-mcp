"""SQLite store for films, Stars orders and reactions."""

from __future__ import annotations

import asyncio
import json
import secrets
import sqlite3
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class FilmRecord:
    """Everything sync knows about one catalog film."""

    hash: str
    title: str
    description: str
    campaign: str
    rights: str
    year: int | None
    runtime_min: int | None
    genres: list[str]
    age_rating: str | None
    price: int | None
    source: str
    size: int
    subtitles: list[str]
    trailer: str | None
    trailer_width: int | None
    trailer_height: int | None
    trailer_duration: int | None
    thumb: str | None
    deliverable_locally: bool


class Store:
    def __init__(self, path: Path | str):
        self.db = sqlite3.connect(path, timeout=30)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA busy_timeout=30000")
        self.db.executescript(
            """
            CREATE TABLE IF NOT EXISTS films(
                id INTEGER PRIMARY KEY,
                hash TEXT UNIQUE NOT NULL,
                title TEXT NOT NULL,
                description TEXT NOT NULL,
                campaign TEXT NOT NULL,
                rights TEXT NOT NULL,
                year INTEGER,
                runtime_min INTEGER,
                genres TEXT NOT NULL DEFAULT '[]',
                age_rating TEXT,
                price INTEGER,
                source TEXT,
                size INTEGER NOT NULL DEFAULT 0,
                subtitles TEXT NOT NULL DEFAULT '[]',
                trailer TEXT,
                trailer_width INTEGER,
                trailer_height INTEGER,
                trailer_duration INTEGER,
                trailer_file_id TEXT,
                thumb TEXT,
                file_id TEXT,
                file_unique_id TEXT UNIQUE,
                file_kind TEXT NOT NULL DEFAULT 'video',
                status TEXT NOT NULL DEFAULT 'awaiting_upload',
                listed INTEGER NOT NULL DEFAULT 1
            );
            CREATE TABLE IF NOT EXISTS orders(
                id TEXT PRIMARY KEY,
                uid INTEGER NOT NULL,
                film INTEGER NOT NULL REFERENCES films(id),
                amount INTEGER NOT NULL,
                paid INTEGER NOT NULL DEFAULT 0,
                charge TEXT UNIQUE,
                refunded INTEGER NOT NULL DEFAULT 0,
                created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE UNIQUE INDEX IF NOT EXISTS one_pending ON orders(uid, film) WHERE paid=0;
            CREATE TABLE IF NOT EXISTS reactions(
                uid INTEGER NOT NULL,
                film INTEGER NOT NULL,
                reaction TEXT NOT NULL,
                PRIMARY KEY(uid, film, reaction)
            );
            """
        )
        # One connection is shared by all handlers: serialize every mutation.
        self.lock = asyncio.Lock()

    def close(self) -> None:
        self.db.close()

    # Films -----------------------------------------------------------------

    def film(self, film_id: int) -> sqlite3.Row | None:
        return self.db.execute("SELECT * FROM films WHERE id=?", (film_id,)).fetchone()

    def published(self) -> list[sqlite3.Row]:
        return self.db.execute(
            "SELECT * FROM films WHERE listed=1 AND status='ready' ORDER BY id DESC"
        ).fetchall()

    def awaiting_upload(self) -> list[sqlite3.Row]:
        return self.db.execute(
            "SELECT * FROM films WHERE listed=1 AND status='awaiting_upload' ORDER BY title"
        ).fetchall()

    def unlist_all(self) -> None:
        self.db.execute("UPDATE films SET listed=0")

    def upsert_film(self, record: FilmRecord) -> None:
        """Insert or refresh a film by content hash, keeping any stored file_id."""
        self.db.execute(
            """
            INSERT INTO films(hash, title, description, campaign, rights, year, runtime_min,
                genres, age_rating, price, source, size, subtitles, trailer, trailer_width,
                trailer_height, trailer_duration, thumb, status, listed)
            VALUES(:hash, :title, :description, :campaign, :rights, :year, :runtime_min,
                :genres, :age_rating, :price, :source, :size, :subtitles, :trailer,
                :trailer_width, :trailer_height, :trailer_duration, :thumb, :status, 1)
            ON CONFLICT(hash) DO UPDATE SET
                title=excluded.title, description=excluded.description,
                campaign=excluded.campaign, rights=excluded.rights, year=excluded.year,
                runtime_min=excluded.runtime_min, genres=excluded.genres,
                age_rating=excluded.age_rating, price=excluded.price, source=excluded.source,
                size=excluded.size, subtitles=excluded.subtitles,
                trailer_file_id=CASE WHEN films.trailer IS excluded.trailer
                    THEN films.trailer_file_id ELSE NULL END,
                trailer=excluded.trailer, trailer_width=excluded.trailer_width,
                trailer_height=excluded.trailer_height,
                trailer_duration=excluded.trailer_duration, thumb=excluded.thumb,
                status=CASE WHEN films.file_id IS NOT NULL THEN 'ready' ELSE excluded.status END,
                listed=1
            """,
            {
                "hash": record.hash,
                "title": record.title,
                "description": record.description,
                "campaign": record.campaign,
                "rights": record.rights,
                "year": record.year,
                "runtime_min": record.runtime_min,
                "genres": json.dumps(record.genres),
                "age_rating": record.age_rating,
                "price": record.price,
                "source": record.source,
                "size": record.size,
                "subtitles": json.dumps(record.subtitles),
                "trailer": record.trailer,
                "trailer_width": record.trailer_width,
                "trailer_height": record.trailer_height,
                "trailer_duration": record.trailer_duration,
                "thumb": record.thumb,
                "status": "ready" if record.deliverable_locally else "awaiting_upload",
            },
        )

    def commit(self) -> None:
        self.db.commit()

    def remember_trailer(self, film_id: int, file_id: str) -> None:
        self.db.execute("UPDATE films SET trailer_file_id=? WHERE id=?", (file_id, film_id))
        self.db.commit()

    def remember_film_file(self, film_id: int, file_id: str, file_unique_id: str | None,
                           kind: str = "video") -> None:
        self.db.execute(
            "UPDATE films SET file_id=?, file_unique_id=COALESCE(?, file_unique_id), file_kind=?,"
            " status='ready' WHERE id=?",
            (file_id, file_unique_id, kind, film_id),
        )
        self.db.commit()

    def film_by_title(self, title: str) -> sqlite3.Row | None:
        return self.db.execute(
            "SELECT * FROM films WHERE listed=1 AND title=?", (title,)
        ).fetchone()

    def film_by_unique_id(self, file_unique_id: str) -> sqlite3.Row | None:
        return self.db.execute(
            "SELECT * FROM films WHERE file_unique_id=?", (file_unique_id,)
        ).fetchone()

    # Orders ----------------------------------------------------------------

    def order(self, order_id: str) -> sqlite3.Row | None:
        return self.db.execute("SELECT * FROM orders WHERE id=?", (order_id,)).fetchone()

    def owns(self, uid: int, film_id: int) -> bool:
        return bool(self.db.execute(
            "SELECT 1 FROM orders WHERE uid=? AND film=? AND paid=1 AND refunded=0",
            (uid, film_id),
        ).fetchone())

    async def pending_order(self, uid: int, film_id: int, amount: int) -> sqlite3.Row:
        """Reuse the user's open order for this film at the current price."""
        async with self.lock:
            row = self.db.execute(
                "SELECT * FROM orders WHERE uid=? AND film=? AND paid=0", (uid, film_id)
            ).fetchone()
            if row:
                if row["amount"] != amount:
                    self.db.execute("UPDATE orders SET amount=? WHERE id=?", (amount, row["id"]))
                    self.db.commit()
                return self.order(row["id"])
            order_id = secrets.token_urlsafe(18)
            self.db.execute(
                "INSERT INTO orders(id, uid, film, amount) VALUES(?,?,?,?)",
                (order_id, uid, film_id, amount),
            )
            self.db.commit()
            return self.order(order_id)

    def checkout_valid(self, order_id: str, uid: int, currency: str, total: int) -> sqlite3.Row | None:
        row = self.order(order_id)
        if row and row["uid"] == uid and not row["paid"] and currency == "XTR" and total == row["amount"]:
            return row
        return None

    async def record_payment(self, payment, uid: int) -> tuple[str, sqlite3.Row | None]:
        """Accept a payment once; reject mismatches; make Telegram replays harmless."""
        async with self.lock:
            row = self.order(payment.invoice_payload)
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
            return "accepted", self.order(row["id"])

    async def record_paid_media(self, uid: int, film_id: int, amount: int, payload: str) -> None:
        """Record a Paid Media unlock. Telegram gives no charge id for these."""
        async with self.lock:
            self.db.execute(
                "INSERT OR IGNORE INTO orders(id, uid, film, amount, paid) VALUES(?,?,?,?,1)",
                (f"pm:{uid}:{film_id}:{payload}", uid, film_id, amount),
            )
            self.db.commit()

    async def mark_refunded(self, order_id: str) -> None:
        async with self.lock:
            self.db.execute("UPDATE orders SET refunded=1 WHERE id=?", (order_id,))
            self.db.commit()

    def purchased(self, uid: int) -> list[sqlite3.Row]:
        return self.db.execute(
            "SELECT DISTINCT f.* FROM films f JOIN orders o ON o.film=f.id"
            " WHERE o.uid=? AND o.paid=1 AND o.refunded=0 ORDER BY f.title",
            (uid,),
        ).fetchall()

    def sales_by_film(self) -> list[sqlite3.Row]:
        return self.db.execute(
            "SELECT f.title, COUNT(o.id) AS sales, COALESCE(SUM(o.amount), 0) AS stars"
            " FROM orders o JOIN films f ON f.id=o.film"
            " WHERE o.paid=1 AND o.refunded=0 GROUP BY f.id ORDER BY stars DESC"
        ).fetchall()

    # Reactions -------------------------------------------------------------

    async def toggle_reaction(self, uid: int, film_id: int, reaction: str) -> None:
        async with self.lock:
            key = (uid, film_id, reaction)
            if self.db.execute(
                "SELECT 1 FROM reactions WHERE uid=? AND film=? AND reaction=?", key
            ).fetchone():
                self.db.execute("DELETE FROM reactions WHERE uid=? AND film=? AND reaction=?", key)
            else:
                self.db.execute("INSERT INTO reactions(uid, film, reaction) VALUES(?,?,?)", key)
            self.db.commit()

    def reaction_counts(self, film_id: int) -> dict[str, int]:
        return dict(self.db.execute(
            "SELECT reaction, COUNT(*) FROM reactions WHERE film=? GROUP BY reaction", (film_id,)
        ).fetchall())

    def user_reactions(self, uid: int, film_id: int) -> set[str]:
        return {r for (r,) in self.db.execute(
            "SELECT reaction FROM reactions WHERE film=? AND uid=?", (film_id, uid)
        ).fetchall()}
