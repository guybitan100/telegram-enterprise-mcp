"""Validation of the details a user types into the bot."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date

from .soul_map import clean_name

NAME_MAX = 22  # same limits as the game page
MOTHER_MAX = 14
_DATE = re.compile(r"^\s*(\d{1,2})\s*[./\-]\s*(\d{1,2})\s*[./\-]\s*(\d{4}|\d{2})\s*$")
_NAME = re.compile(r"^[A-Za-zא-ת][A-Za-zא-ת'\"׳״\- ]*$")
# "משה בן רחל 3.5.1990" — the format TikTok comments use.
_ONE_LINE = re.compile(
    r"^\s*(?P<name>.+)\s+(?P<rel>בן|בת)\s+(?P<mother>.+?)\s+(?P<dob>\d{1,2}\s*[./\-]\s*\d{1,2}\s*[./\-]\s*(?:\d{4}|\d{2}))\s*$"
)


def parse_name(text: str | None, limit: int) -> str | None:
    value = clean_name(text or "")
    if 2 <= len(value) <= limit and _NAME.match(value):
        return value
    return None


def parse_birth_date(text: str | None, today: date) -> date | None:
    match = _DATE.match(text or "")
    if not match:
        return None
    day, month, year = (int(g) for g in match.groups())
    if len(match.group(3)) == 2:
        # Short year: 76 → 1976, 05 → 2005 (anything not after this year is 20xx).
        year += 2000 if year <= today.year % 100 else 1900
    try:
        value = date(year, month, day)
    except ValueError:
        return None
    if value.year < 1900 or value > today:
        return None
    return value


@dataclass(frozen=True)
class Details:
    name: str
    mother: str
    female: bool
    dob: date


def parse_one_line(text: str | None, today: date) -> Details | None:
    match = _ONE_LINE.match(text or "")
    if not match:
        return None
    name = parse_name(match["name"], NAME_MAX)
    mother = parse_name(match["mother"], MOTHER_MAX)
    dob = parse_birth_date(match["dob"], today)
    if not (name and mother and dob):
        return None
    return Details(name, mother, match["rel"] == "בת", dob)
