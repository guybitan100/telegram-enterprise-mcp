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


_LOOSE_DATE = re.compile(r"^\s*(\d+)\s*[./\-]\s*(\d+)\s*[./\-]\s*(\d+)\s*$")


def name_error(text: str | None, limit: int) -> str:
    """Explain in Hebrew why parse_name rejected this text."""
    value = clean_name(text or "")
    if not value:
        return "לא קיבלתי שם. כתבו את השם במילים"
    if re.search(r"\d", value):
        return f"השם \"{value}\" מכיל ספרות. כתבו אותו באותיות בלבד"
    if len(value) < 2:
        return "השם קצר מדי, צריך לפחות 2 אותיות"
    if len(value) > limit:
        return f"השם ארוך מדי ({len(value)} תווים). המקסימום הוא {limit} תווים"
    bad = sorted({ch for ch in value if not re.match(r"[A-Za-zא-ת'\"׳״\- ]", ch)})
    if bad:
        return f"השם מכיל תווים שאי אפשר להשתמש בהם: {' '.join(bad)}. כתבו באותיות עברית או אנגלית"
    return "השם צריך להתחיל באות"


def date_error(text: str | None, today: date) -> str:
    """Explain in Hebrew why parse_birth_date rejected this text."""
    match = _LOOSE_DATE.match(text or "")
    if not match:
        return "לא זיהיתי תאריך. כתבו יום, חודש ושנה עם נקודה או לוכסן ביניהם"
    day_s, month_s, year_s = match.groups()
    day, month, year = int(day_s), int(month_s), int(year_s)
    if len(year_s) not in (2, 4):
        return f"השנה {year_s} לא תקינה. כתבו 4 ספרות (1990) או 2 ספרות (90)"
    if len(year_s) == 2:
        year += 2000 if year <= today.year % 100 else 1900
    if not 1 <= month <= 12:
        return f"אין חודש {month}. החודש צריך להיות בין 1 ל־12 (הסדר הוא יום.חודש.שנה)"
    if not 1 <= day <= 31:
        return f"אין יום {day} בחודש. היום צריך להיות בין 1 ל־31"
    try:
        value = date(year, month, day)
    except ValueError:
        return f"אין {day} ימים בחודש {month} בשנת {year}"
    if value.year < 1900:
        return "השנה צריכה להיות 1900 ומעלה"
    if value > today:
        return f"התאריך {day}.{month}.{year} עוד לא הגיע. בדקו את השנה"
    return "התאריך לא תקין"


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
