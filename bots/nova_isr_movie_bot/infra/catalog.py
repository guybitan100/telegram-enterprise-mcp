"""Validate catalog.json. Only films with a recorded rights basis are published."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from .presentation import normalize_title


RIGHTS = {"own", "licensed", "public-domain", "creative-commons"}
FILM_SUFFIXES = {".mp4", ".mov", ".mkv"}
SUBTITLE_SUFFIXES = {".srt", ".vtt", ".ass"}
POSTER_SUFFIXES = {".jpg", ".jpeg", ".png"}


@dataclass(frozen=True)
class Entry:
    file: Path
    title: str
    description: str
    campaign: tuple[str, str, str]
    rights: str
    year: int | None = None
    runtime_min: int | None = None
    genres: tuple[str, ...] = ()
    age_rating: str | None = None
    poster: Path | None = None
    trailer_start: float | None = None
    subtitles: tuple[Path, ...] = field(default_factory=tuple)
    price_stars: int | None = None


def _inside(base: Path, relative: object, suffixes: set[str]) -> Path:
    """Resolve a catalog path and refuse anything outside the film directory."""
    if not isinstance(relative, str) or not relative.strip():
        raise ValueError("path must be a non-empty string")
    path = (base / relative).resolve()
    if not path.is_relative_to(base.resolve()):
        raise ValueError(f"{relative!r} is outside the film directory")
    if path.suffix.lower() not in suffixes:
        raise ValueError(f"{relative!r} must end with one of {sorted(suffixes)}")
    return path


def _optional_int(item: dict, key: str, low: int, high: int) -> int | None:
    value = item.get(key)
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        raise ValueError(f"{key} must be an integer between {low} and {high}")
    return value


def parse_entry(item: object, film_dir: Path) -> Entry:
    if not isinstance(item, dict):
        raise ValueError("entry must be an object")
    rights = item.get("rights")
    if rights not in RIGHTS:
        raise ValueError(f"rights must be one of {sorted(RIGHTS)}")
    title = normalize_title(str(item.get("title", "")))
    if not title or len(title) > 120:
        raise ValueError("title is required (at most 120 characters)")
    description = " ".join(str(item.get("description", "")).split())
    if not description or len(description) > 600:
        raise ValueError("description is required (at most 600 characters)")
    campaign = item.get("campaign")
    if (
        not isinstance(campaign, list)
        or len(campaign) != 3
        or not all(isinstance(line, str) and line.strip() and len(line) <= 120 for line in campaign)
    ):
        raise ValueError("campaign must be exactly three short lines")
    genres = item.get("genres", [])
    if not isinstance(genres, list) or not all(isinstance(g, str) and g.strip() for g in genres):
        raise ValueError("genres must be a list of strings")
    age_rating = item.get("age_rating")
    if age_rating is not None and (not isinstance(age_rating, str) or len(age_rating) > 10):
        raise ValueError("age_rating must be a short string such as '13+'")
    trailer_start = item.get("trailer_start")
    if trailer_start is not None and (
        isinstance(trailer_start, bool) or not isinstance(trailer_start, (int, float)) or trailer_start < 0
    ):
        raise ValueError("trailer_start must be a non-negative number of seconds")
    poster = item.get("poster")
    subtitles = item.get("subtitles", [])
    if not isinstance(subtitles, list):
        raise ValueError("subtitles must be a list")
    return Entry(
        file=_inside(film_dir, item.get("file"), FILM_SUFFIXES),
        title=title,
        description=description,
        campaign=tuple(line.strip() for line in campaign),
        rights=rights,
        year=_optional_int(item, "year", 1888, 2100),
        runtime_min=_optional_int(item, "runtime_min", 1, 1000),
        genres=tuple(normalize_title(g) for g in genres),
        age_rating=age_rating,
        poster=_inside(film_dir, poster, POSTER_SUFFIXES) if poster is not None else None,
        trailer_start=float(trailer_start) if trailer_start is not None else None,
        subtitles=tuple(_inside(film_dir, s, SUBTITLE_SUFFIXES) for s in subtitles),
        price_stars=_optional_int(item, "price_stars", 1, 25_000),
    )


def validate_catalog(raw: object, film_dir: Path) -> tuple[list[Entry], list[str]]:
    """Return the publishable entries and one error per rejected entry."""
    if not isinstance(raw, list):
        return [], ["catalog must be a JSON list"]
    entries: list[Entry] = []
    errors: list[str] = []
    titles: set[str] = set()
    for index, item in enumerate(raw):
        label = item.get("title", f"#{index}") if isinstance(item, dict) else f"#{index}"
        try:
            entry = parse_entry(item, film_dir)
        except ValueError as exc:
            errors.append(f"{label}: {exc}")
            continue
        if entry.title in titles:
            errors.append(f"{label}: duplicate title")
            continue
        titles.add(entry.title)
        entries.append(entry)
    return entries, errors


def load_catalog(path: Path, film_dir: Path) -> tuple[list[Entry], list[str]]:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return [], []
    except (OSError, json.JSONDecodeError) as exc:
        return [], [f"cannot read catalog: {exc}"]
    return validate_catalog(raw, film_dir)
