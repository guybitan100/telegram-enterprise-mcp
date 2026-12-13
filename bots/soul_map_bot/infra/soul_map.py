"""מפת הנשמה — Python port of the soul-map-game reading.

The tables, gender templates and seeded randomness are copied from the
soul-map-game skill (`scripts/reading.mjs` / `assets/game.html`) so the bot
gives the same reading as the game for the same person on the same day.
Keep them identical: change both together.

Entertainment only. Nothing here is a real prediction.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, timedelta

from pyluach import dates as heb_dates
from pyluach import parshios


SIGNS = [
    ("טלה", "♈", "אש", "אומץ, יוזמה וקצב מהיר", (3, 21)),
    ("שור", "♉", "אדמה", "יציבות, נאמנות ואהבת יופי", (4, 20)),
    ("תאומים", "♊", "אוויר", "סקרנות, שנינות וכישרון דיבור", (5, 21)),
    ("סרטן", "♋", "מים", "רגישות, בית וחום משפחתי", (6, 21)),
    ("אריה", "♌", "אש", "נדיבות, כריזמה ולב גדול", (7, 23)),
    ("בתולה", "♍", "אדמה", "דיוק, סדר ורצון לעזור", (8, 23)),
    ("מאזניים", "♎", "אוויר", "הרמוניה, צדק ואהבת יופי", (9, 23)),
    ("עקרב", "♏", "מים", "עוצמה, עומק ותשוקה", (10, 23)),
    ("קשת", "♐", "אש", "אופטימיות, חופש וחוכמה", (11, 22)),
    ("גדי", "♑", "אדמה", "שאפתנות, אחריות והתמדה", (12, 22)),
    ("דלי", "♒", "אוויר", "מקוריות, חזון וחברות", (1, 20)),
    ("דגים", "♓", "מים", "דמיון, חמלה ואינטואיציה", (2, 19)),
]

# Same order as pyluach's parsha indices (0 = Bereshit … 53 = Vezot Haberakhah).
PARASHOT = [
    ("בראשית", "התחלות חדשות וכוח הבריאה"), ("נח", "חוסן ותקווה בתוך הסערה"),
    ("לך לך", "אומץ לצאת לדרך חדשה"), ("וירא", "חסד והכנסת אורחים"),
    ("חיי שרה", "מורשת ונאמנות"), ("תולדות", "זהות ובחירה אישית"),
    ("ויצא", "חלומות וסולם של עלייה"), ("וישלח", "התמודדות, תפילה ופיוס"),
    ("וישב", "חלומות שמתגשמים בדרך עקלקלה"), ("מקץ", "מהבור אל ההנהגה"),
    ("ויגש", "פיוס ואחדות משפחתית"), ("ויחי", "ברכה שעוברת לדורות"),
    ("שמות", "שליחות שמתגלה בסנה"), ("וארא", "אמונה בשעת קושי"),
    ("בא", "יציאה מהמצרים האישיים"), ("בשלח", "אמונה בפעולה — לקפוץ למים"),
    ("יתרו", "הקשבה וקבלת עצה"), ("משפטים", "יושר בפרטים הקטנים"),
    ("תרומה", "נתינה מהלב"), ("תצוה", "אור תמידי"),
    ("כי תשא", "תיקון אחרי נפילה"), ("ויקהל", "כוחה של קהילה"),
    ("פקודי", "שלמות ושקיפות"), ("ויקרא", "קריאה אישית וקרבה"),
    ("צו", "אש של התמדה"), ("שמיני", "שמחה ויראה"),
    ("תזריע", "לידה והתחדשות"), ("מצורע", "כוחה של מילה"),
    ("אחרי מות", "תשובה וטהרה"), ("קדושים", "ואהבת לרעך כמוך"),
    ("אמור", "קדושה בזמן"), ("בהר", "אמונה ושמיטה"),
    ("בחוקותי", "התמדה שמביאה ברכה"), ("במדבר", "לכל אחד מקום במחנה"),
    ("נשא", "ברכה ושלום"), ("בהעלותך", "להעלות את האור"),
    ("שלח", "לראות את הטוב"), ("קרח", "ענווה מול מחלוקת"),
    ("חוקת", "אמונה מעל ההיגיון"), ("בלק", "קללה שהופכת לברכה"),
    ("פנחס", "קנאות לאמת"), ("מטות", "כוחו של דיבור"),
    ("מסעי", "כל תחנה בדרך חשובה"), ("דברים", "תוכחה באהבה"),
    ("ואתחנן", "תפילה ונחמה"), ("עקב", "שכר על העקביות"),
    ("ראה", "הבחירה בידיים שלך"), ("שופטים", "צדק וגבולות"),
    ("כי תצא", "רגישות לכל נברא"), ("כי תבוא", "הכרת הטוב ושמחה"),
    ("נצבים", "עומדים יחד"), ("וילך", "להעביר את הלפיד"),
    ("האזינו", "שירת החיים"), ("וזאת הברכה", "ברכה לכל אחד"),
]

HEBREW_MONTH_MAZAL = {
    "תשרי": "מאזניים", "חשון": "עקרב", "חשוון": "עקרב", "מרחשון": "עקרב",
    "מרחשוון": "עקרב", "כסלו": "קשת", "כסליו": "קשת", "טבת": "גדי", "שבט": "דלי",
    "ניסן": "טלה", "אייר": "שור", "סיון": "תאומים", "סיוון": "תאומים",
    "תמוז": "סרטן", "אב": "אריה", "מנחם אב": "אריה", "אלול": "בתולה",
}

GEMATRIA = {
    "א": 1, "ב": 2, "ג": 3, "ד": 4, "ה": 5, "ו": 6, "ז": 7, "ח": 8, "ט": 9,
    "י": 10, "כ": 20, "ך": 20, "ל": 30, "מ": 40, "ם": 40, "נ": 50, "ן": 50,
    "ס": 60, "ע": 70, "פ": 80, "ף": 80, "צ": 90, "ץ": 90, "ק": 100, "ר": 200,
    "ש": 300, "ת": 400,
}

NUMBERS = [
    "",
    "[מנהיג|מנהיגה] [טבעי|טבעית] — [יוזם|יוזמת], [עצמאי|עצמאית] ו[נחוש|נחושה]",
    "[מגשר|מגשרת] [רגיש|רגישה] — שותפות, אינטואיציה ושלום",
    "[יוצר|יוצרת] [מלא|מלאת] שמחה — ביטוי, הומור והשראה",
    "[בונה|בונה] [יציב|יציבה] — [אמין|אמינה], [מסודר|מסודרת] ו[נאמן|נאמנה]",
    "[הרפתקן|הרפתקנית] [חופשי|חופשייה] — סקרנות, תנועה ושינוי",
    "[מטפל|מטפלת] [אוהב|אוהבת] — משפחה, אחריות ונתינה",
    "[מחפש|מחפשת] אמת — עומק, רוחניות וחוכמה",
    "[מוביל|מובילה] [שאפתן|שאפתנית] — עוצמה, הצלחה ושפע",
    "[נותן|נותנת] [נדיב|נדיבה] — חמלה, אהבת אדם והשלמה",
]
PERSONAL_YEAR = [
    "", "שנה של התחלות חדשות — זמן לזרוע", "שנה של שותפויות, סבלנות וקשרים",
    "שנה של יצירה, חברה וביטוי עצמי", "שנה של עבודה, בנייה ויסודות",
    "שנה של שינויים, תנועה וחופש", "שנה של בית, משפחה ואחריות",
    "שנה של התבוננות, לימוד ורוחניות", "שנה של הישגים, פרנסה והצלחה",
    "שנה של סגירת מעגלים ופינוי מקום לחדש",
]
PERSONAL_MONTH = [
    "", "חודש ליזום ולהתחיל", "חודש להקשיב ולשתף פעולה", "חודש ליצור ולהיפגש",
    "חודש לסדר ולבנות", "חודש לגמישות ולהרפתקה", "חודש לבית ולקרובים",
    "חודש לשקט ולהתבוננות", "חודש לפעולה עניינית ולהישגים", "חודש לשחרר ולסיים",
]
MASTER = {
    11: "מספר מאסטר של השראה ואינטואיציה",
    22: "מספר מאסטר של בנייה בגדול",
    33: "מספר מאסטר של נתינה ואהבה",
}
OPENING = {
    "אש": "יש [בך|בך] אש של התחלה — היום [תרגיש|תרגישי] דחף ליזום. [לך|לכי] על זה.",
    "אדמה": "היציבות היא הכוח שלך. צעד קטן ועקבי היום יבנה לך משהו גדול.",
    "אוויר": "הראש שלך מלא רעיונות. שיחה אחת היום עשויה לפתוח לך דלת חדשה.",
    "מים": "האינטואיציה שלך חדה במיוחד. [סמוך|סמכי] על התחושה הפנימית.",
}
LOVE = [
    "מילה טובה [שתאמר|שתאמרי] היום תחזור אליך כפולה.",
    "[פנה|פני] זמן איכות למי שקרוב ללבך — בלי טלפון.",
    "מישהו מחכה [שתיזום|שתיזמי] את הצעד הראשון.",
    "הקשבה אמיתית שווה היום יותר ממאה מתנות.",
]
WORK = [
    "רעיון שנזנח חוזר — הפעם עם תזמון טוב יותר.",
    "[סיים|סיימי] משימה אחת שמחכה מזמן, [ותרגיש|ותרגישי] קלילות.",
    "שיתוף פעולה לא צפוי עשוי להפתיע לטובה.",
    "[אל תמהר|אל תמהרי] להחליט — המידע החסר בדרך.",
]
ENERGY = [
    "[צא|צאי] להליכה קצרה באוויר הפתוח — הראש יתבהר.",
    "שינה טובה הלילה היא הקסם של מחר.",
    "כוס מים, נשימה עמוקה ותודה קטנה — וכבר [אתה|את] במקום אחר.",
    "מוזיקה שאת[ה|] אוהב[|ת] תחזיר לך את הקצב.",
]
DAYS = ["ראשון", "שני", "שלישי", "רביעי", "חמישי", "שישי"]
TAROT = [
    ("השוטה", "✦", "התחלה חדשה וקפיצה אל הלא נודע בלב פתוח"),
    ("הקוסם", "✧", "כל הכלים כבר בידיים — זמן לפעול"),
    ("הכוהנת הגדולה", "☾", "ידיעה פנימית וסוד שמתגלה"),
    ("הקיסרית", "❀", "שפע, צמיחה ויצירה"),
    ("הקיסר", "♛", "סדר, מבנה ויציבות"),
    ("הכוהן הגדול", "❖", "מסורת, לימוד ומורה דרך"),
    ("האוהבים", "♥", "בחירה מהלב וחיבור עמוק"),
    ("המרכבה", "➶", "ניצחון בזכות נחישות"),
    ("הכוח", "∞", "כוח רך ואומץ פנימי"),
    ("הנזיר", "✷", "שקט, התבוננות ואור פנימי"),
    ("גלגל המזל", "☸", "סיבוב לטובה ותזמון מפתיע"),
    ("הצדק", "⚖", "איזון, יושר ותוצאה הוגנת"),
    ("התלוי", "⟲", "מבט אחר על אותו מצב"),
    ("התמורה", "⌛", "סוף שמפנה מקום להתחלה"),
    ("המתינות", "⚱", "סבלנות ומזיגה נכונה"),
    ("השטן", "⛓", "שחרור מכבלים והרגלים"),
    ("המגדל", "ϟ", "טלטלה שמנקה את הדרך"),
    ("הכוכב", "★", "תקווה, ריפוי והשראה"),
    ("הירח", "☽", "דמיון, חלומות ותחושת בטן"),
    ("השמש", "☀", "שמחה, הצלחה ובהירות"),
    ("הדין", "✺", "התעוררות וקריאה חדשה"),
    ("העולם", "◯", "שלמות, סגירת מעגל והגשמה"),
]
ROMAN = ["0", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI",
         "XII", "XIII", "XIV", "XV", "XVI", "XVII", "XVIII", "XIX", "XX", "XXI"]
POSITIONS = ["עבר", "הווה", "עתיד"]
# The ten sefirot, numbered 1–10, with a short line for each.
SEFIROT = [
    ("כתר", "רצון עליון והשראה שמעל ההיגיון"),
    ("חכמה", "ברק של רעיון, תובנה ראשונית"),
    ("בינה", "הבנה עמוקה שבונה מהרעיון דרך"),
    ("חסד", "נתינה, אהבה והתרחבות"),
    ("גבורה", "גבולות, משמעת וכוח פנימי"),
    ("תפארת", "איזון, הרמוניה ואמת"),
    ("נצח", "התמדה, ניצחון ושאיפה קדימה"),
    ("הוד", "ענווה, הודיה והקשבה"),
    ("יסוד", "חיבור, אמון ויציבות בקשרים"),
    ("מלכות", "הגשמה בפועל, נוכחות בעולם"),
]
# Sefer Yetzirah assigns each sign one of the twelve "simple" letters.
SIGN_LETTERS = {
    "טלה": "ה", "שור": "ו", "תאומים": "ז", "סרטן": "ח", "אריה": "ט", "בתולה": "י",
    "מאזניים": "ל", "עקרב": "נ", "קשת": "ס", "גדי": "ע", "דלי": "צ", "דגים": "ק",
}

# Israel's Mifal HaPais Lotto: 6 numbers from 1–37 plus a strong number from 1–7.
LOTTO_MAX = 37
LOTTO_PICKS = 6
LOTTO_STRONG_MAX = 7
FOOTER = "לשם הנאה והשראה בלבד ✦"

_GENDER = re.compile(r"\[([^|\]]*)\|([^\]]*)\]")
_HEB_LETTER = re.compile(r"[א-ת]")
_GERESH = re.compile(r"[֑-ׇ'\"׳״]")
_WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
_MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
_MASK = 0xFFFFFFFF


# ---- 32-bit integer helpers that mirror JavaScript semantics ----

def _imul(a: int, b: int) -> int:
    return ((a & _MASK) * (b & _MASK)) & _MASK


def _js_hash(text: str) -> int:
    units = text.encode("utf-16-le")
    codes = [int.from_bytes(units[i:i + 2], "little") for i in range(0, len(units), 2)]
    h = (1779033703 ^ len(codes)) & _MASK
    for code in codes:
        h = _imul(h ^ code, 3432918353)
        h = ((h << 13) | (h >> 19)) & _MASK
    return h


def _mulberry32(seed: int):
    state = seed & _MASK

    def next_float() -> float:
        nonlocal state
        state = (state + 0x6D2B79F5) & _MASK
        t = _imul(state ^ (state >> 15), 1 | state)
        t = ((t + _imul(t ^ (t >> 7), 61 | t)) & _MASK) ^ t
        return ((t ^ (t >> 14)) & _MASK) / 4294967296

    return next_float


def _js_date_string(day: date) -> str:
    """JavaScript Date.prototype.toDateString(), e.g. 'Sun Dec 06 2026'."""
    return f"{_WEEKDAYS[day.weekday()]} {_MONTHS[day.month - 1]} {day.day:02d} {day.year}"


# ---- number helpers ----

def gematria(text: str) -> int:
    return sum(GEMATRIA.get(ch, 0) for ch in text)


def _digit_sum(value) -> int:
    return sum(int(ch) for ch in str(value))


def reduce_number(n: int) -> int:
    while n > 9:
        n = _digit_sum(n)
    return n


def life_path(y: int, m: int, d: int) -> int:
    n = _digit_sum(f"{y}{m}{d}")
    while n > 9 and n not in (11, 22, 33):
        n = _digit_sum(n)
    return n


def _keep_master(n: int) -> int:
    while n > 9 and n not in (11, 22):
        n = _digit_sum(n)
    return n


def sign_of(month: int, day: int):
    value = month * 100 + day
    best, best_value = None, -1
    for sign in SIGNS:
        start = sign[4][0] * 100 + sign[4][1]
        if best_value < start <= value:
            best, best_value = sign, start
    return best or SIGNS[9]


def gendered(template: str, female: bool) -> str:
    return _GENDER.sub(lambda m: m.group(2) if female else m.group(1), template)


def _js_birthday(year: int, month: int, day: int) -> date:
    """new Date(year, month-1, day): Feb 29 rolls over to Mar 1 in common years."""
    try:
        return date(year, month, day)
    except ValueError:
        return date(year, month, 1) + timedelta(days=day - 1)


# ---- Hebrew calendar ----

@dataclass
class Parasha:
    name: str
    theme: str
    holiday: str | None = None


def hebrew_calendar(dob: date) -> tuple[str, str, str | None, Parasha | None]:
    """Hebrew date, Hebrew month, Hebrew mazal and the birth parasha (Israel schedule)."""
    hd = heb_dates.GregorianDate(dob.year, dob.month, dob.day).to_heb()
    heb_date = hd.hebrew_date_string()
    month = _GERESH.sub("", hd.month_name(hebrew=True)).strip()
    mazal = "דגים" if month.startswith("אדר") else HEBREW_MONTH_MAZAL.get(month)
    shabbat = hd + ((7 - hd.weekday()) % 7)  # pyluach: Sunday=1 … Shabbat=7
    holiday = None
    parasha = None
    for _ in range(5):
        indices = parshios.getparsha(shabbat, israel=True)
        if indices:
            parasha = Parasha(
                "-".join(PARASHOT[i][0] for i in indices),
                " · ".join(PARASHOT[i][1] for i in indices),
                holiday,
            )
            break
        holiday = holiday or shabbat.holiday(israel=True, hebrew=True)
        shabbat = shabbat + 7
    return heb_date, month, mazal, parasha


# ---- reading ----

@dataclass
class TarotCard:
    index: int
    position: str
    name: str
    numeral: str
    symbol: str
    meaning: str


@dataclass
class Reading:
    name: str
    mother: str
    female: bool
    dob: date
    today: date
    son_of: str
    age: int
    days_to_birthday: int
    hebrew_date: str
    sign: tuple
    hebrew_month: str
    hebrew_mazal: str | None
    opening: str
    love: str
    work: str
    energy: str
    lucky_day: str
    parasha: Parasha | None
    first_name: str
    first_gematria: int
    full_gematria: int
    name_number: int
    name_meaning: str | None
    life_path: int
    life_path_calc: str
    life_path_meaning: str
    birthday_number: int
    birthday_meaning: str
    personal_year: int
    personal_month: int
    cards: list[TarotCard] = field(default_factory=list)
    lotto: list[int] = field(default_factory=list)
    lotto_strong: int = 0
    lotto_mazal: str = ""
    lotto_gematria: int = 0
    lotto_parts: tuple = ()
    lotto_key: int = 0
    sefira_mazal: str = ""
    sefira_number: int = 0
    sefira_name: str = ""
    sefira_meaning: str = ""
    sign_letter: str = ""

    @property
    def has_kabbalah(self) -> bool:
        return bool(_HEB_LETTER.search(self.name))


def clean_name(text: str) -> str:
    return " ".join(text.split())


def make_reading(name: str, mother: str, dob: date, female: bool, today: date) -> Reading:
    name, mother = clean_name(name), clean_name(mother)
    y, m, d = dob.year, dob.month, dob.day
    g = lambda template: gendered(template, female)  # noqa: E731

    age = today.year - y
    if (today.month, today.day) < (m, d):
        age -= 1
    next_birthday = _js_birthday(today.year, m, d)
    if next_birthday < today:
        next_birthday = _js_birthday(today.year + 1, m, d)
    days_to_birthday = (next_birthday - today).days

    sign = sign_of(m, d)
    heb_date, heb_month, mazal, parasha = hebrew_calendar(dob)

    seed = f"{name}{mother}{y}{m}{d}{_js_date_string(today)}"
    rand = _mulberry32(_js_hash(seed))
    pick = lambda items: items[int(rand() * len(items))]  # noqa: E731

    first = name.split(" ")[0]
    full_gem, first_gem = gematria(name), gematria(first)
    lp = life_path(y, m, d)
    deck = list(range(22))
    for i in range(21, 0, -1):
        j = int(rand() * (i + 1))
        deck[i], deck[j] = deck[j], deck[i]
    love, work, energy, lucky_day = g(pick(LOVE)), g(pick(WORK)), g(pick(ENERGY)), pick(DAYS)

    def meaning(n: int) -> str:
        return MASTER[n] if n > 9 else g(NUMBERS[n])

    digits = f"{d}{m}{y}"
    total = _digit_sum(digits)
    calc = "+".join(digits) + f" = {total}" + (f" → {lp}" if total != lp else "")
    birthday = _keep_master(d)
    personal_year = reduce_number(reduce_number(d) + reduce_number(m) + reduce_number(today.year))
    personal_month = reduce_number(personal_year + today.month)
    has_hebrew = bool(_HEB_LETTER.search(name))
    # Lucky Lotto numbers. The kabbalistic factor is the gematria of the Hebrew
    # mazal plus the person's name plus the mother's name. Folded into 1–37 it
    # is always one of the six, and it also seeds the random draw of the rest.
    # A separate stream keeps the game's reading identical.
    lotto_mazal = mazal or sign[0]
    lotto_parts = (gematria(lotto_mazal), full_gem, gematria(mother))
    lotto_gematria = sum(lotto_parts)
    lotto_key = (lotto_gematria - 1) % LOTTO_MAX + 1
    # The mazal's sefira: the mazal's gematria folded into the ten sefirot.
    sefira_number = (gematria(lotto_mazal) - 1) % 10 + 1
    sefira_name, sefira_meaning = SEFIROT[sefira_number - 1]
    lotto_rand = _mulberry32(_js_hash(f"{seed}lotto{lotto_gematria}"))
    balls = [n for n in range(1, LOTTO_MAX + 1) if n != lotto_key]
    lotto = [lotto_key]
    for _ in range(LOTTO_PICKS - 1):
        lotto.append(balls.pop(int(lotto_rand() * len(balls))))
    lotto_strong = (lotto_gematria + int(lotto_rand() * LOTTO_STRONG_MAX)) % LOTTO_STRONG_MAX + 1

    return Reading(
        name=name, mother=mother, female=female, dob=dob, today=today,
        son_of=g(f"[בן|בת] {mother}"), age=age, days_to_birthday=days_to_birthday,
        hebrew_date=heb_date, sign=sign, hebrew_month=heb_month, hebrew_mazal=mazal,
        opening=g(OPENING[sign[2]]), love=love, work=work, energy=energy, lucky_day=lucky_day,
        parasha=parasha, first_name=first, first_gematria=first_gem, full_gematria=full_gem,
        name_number=reduce_number(full_gem),
        name_meaning=meaning(reduce_number(full_gem)) if has_hebrew else None,
        life_path=lp, life_path_calc=calc, life_path_meaning=meaning(lp),
        birthday_number=birthday, birthday_meaning=meaning(birthday),
        personal_year=personal_year, personal_month=personal_month,
        cards=[
            TarotCard(c, POSITIONS[i], TAROT[c][0], ROMAN[c], TAROT[c][1], TAROT[c][2])
            for i, c in enumerate(deck[:3])
        ],
        lotto=sorted(lotto),
        lotto_strong=lotto_strong,
        lotto_mazal=lotto_mazal,
        lotto_gematria=lotto_gematria,
        lotto_parts=lotto_parts,
        lotto_key=lotto_key,
        sefira_mazal=lotto_mazal,
        sefira_number=sefira_number,
        sefira_name=sefira_name,
        sefira_meaning=sefira_meaning,
        sign_letter=SIGN_LETTERS.get(lotto_mazal, ""),
    )
