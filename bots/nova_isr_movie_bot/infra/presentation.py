"""User-facing text for the movie store. Storage keeps normalized titles."""

from __future__ import annotations

import json
import sqlite3


def normalize_title(title: str) -> str:
    """Lowercase and collapse whitespace so titles match deterministically."""
    return " ".join(title.split()).lower()


def display_title(title: str) -> str:
    return title.title()


def id_from_callback(data: str, prefix: str) -> int | None:
    """Parse a numeric callback ID only when the expected prefix is present."""
    if not data.startswith(prefix):
        return None
    rest = data[len(prefix) :]
    return int(rest) if rest.isdigit() else None


def details_line(film: sqlite3.Row) -> str:
    parts = []
    if film["runtime_min"]:
        parts.append(f"⏱ {film['runtime_min']} min")
    genres = json.loads(film["genres"] or "[]")
    if genres:
        parts.append(" / ".join(genre.title() for genre in genres))
    if film["age_rating"]:
        parts.append(film["age_rating"])
    if film["year"]:
        parts.append(str(film["year"]))
    return " · ".join(parts)


def trailer_caption(film: sqlite3.Row) -> str:
    """Three campaign lines, then runtime, genres, age rating and year."""
    lines = [line for line in film["campaign"].splitlines() if line.strip()]
    details = details_line(film)
    if details:
        lines += ["", details]
    return "\n".join(lines)[:1024]


def buy_label(price: int) -> str:
    return f"🎬 Buy the full film • {price}⭐"
