"""Telegram HTML rendering of a soul-map reading, one message per section."""

from html import escape

from .soul_map import FOOTER, PERSONAL_MONTH, PERSONAL_YEAR, Reading, gematria, gendered


def identity_card(r: Reading) -> str:
    birthday = (
        f"עוד {r.days_to_birthday} ימים ליום ההולדת"
        if r.days_to_birthday
        else "🎂 מזל טוב! היום יום ההולדת"
    )
    born = gendered("[נולד|נולדה]", r.female)
    return (
        "✦ <b>מפת המזל</b> ✦\n\n"
        f"🪪 <b>{escape(r.name)}</b>\n{escape(r.son_of)}\n"
        f"גיל {r.age} · {birthday}\n"
        f"{born} ב{escape(r.hebrew_date)} · {r.dob.day}.{r.dob.month}.{r.dob.year}"
    )


def teaser(r: Reading) -> str:
    """Free preview shown before payment: identity card and the sign only."""
    name, symbol, element, traits, _ = r.sign
    return (
        f"{identity_card(r)}\n\n"
        f"{symbol} מזל <b>{name}</b> — יסוד ה{element}\n"
        f"<i>{traits}</i>\n\n"
        "🔒 <b>המפה המלאה מחכה לך:</b>\n"
        "🔮 תחזית יומית לאהבה, לעבודה ולאנרגיה\n"
        "📜 פרשת הלידה והמסר שלה\n"
        "א גימטריה ומספר השם\n"
        "# נומרולוגיה: נתיב החיים, שנה וחודש אישיים\n"
        "🎱 מספרי מזל ללוטו: 6 מספרים ומספר חזק\n"
        "🃏 פתיחה ב־3 קלפי טארוט: עבר, הווה ועתיד"
    )


def mazal_section(r: Reading) -> str:
    name, symbol, element, traits, _ = r.sign
    lines = [
        "🔮 <b>המזל והתחזית</b>",
        f"{symbol} מזל <b>{name}</b> — יסוד ה{element} · {traits}",
    ]
    if r.hebrew_mazal:
        lines.append(f"במזלות העבריים: חודש {r.hebrew_month} — מזל {r.hebrew_mazal}")
    lines += [
        "",
        r.opening,
        f"❤️ <b>באהבה:</b> {r.love}",
        f"💼 <b>בעבודה:</b> {r.work}",
        f"⚡ <b>באנרגיה:</b> {r.energy}",
        f"🍀 יום המזל השבוע: יום {r.lucky_day}",
        "",
        sefira_line(r),
    ]
    return "\n".join(lines)


def sefira_line(r: Reading) -> str:
    letter = f" · אות המזל בספר יצירה: <b>{r.sign_letter}</b>" if r.sign_letter else ""
    return (f"✡ <b>ספירת המזל:</b> {r.sefira_name} (ספירה {r.sefira_number}) — {r.sefira_meaning}\n"
            f"<i>מזל {r.sefira_mazal}, גימטריה {gematria(r.sefira_mazal)}{letter}</i>")


def parasha_section(r: Reading) -> str:
    p = r.parasha
    if p is None:
        return "📜 <b>פרשת הלידה</b>\nלא הצלחנו למצוא את הפרשה הפעם."
    text = f"📜 <b>פרשת הלידה: {p.name}</b>\n{p.theme}"
    if p.holiday:
        text += f"\n<i>(שבת הלידה חלה ב{escape(p.holiday)}, ולכן זו הפרשה של השבת שאחריה)</i>"
    return text


def kabbalah_section(r: Reading) -> str | None:
    if not r.has_kabbalah:
        return None
    lines = ["א <b>קבלה ומספרים</b>", f"גימטריה של {escape(r.first_name)} = {r.first_gematria}"]
    if r.first_name != r.name:
        lines.append(f"גימטריה של {escape(r.name)} = {r.full_gematria}")
    lines.append(f"מספר השם <b>{r.name_number}</b>: {r.name_meaning}")
    return "\n".join(lines)


def numerology_section(r: Reading) -> str:
    return "\n".join([
        "# <b>נומרולוגיה</b>",
        f"נתיב החיים <b>{r.life_path}</b> ({r.life_path_calc})",
        r.life_path_meaning,
        f"יום הלידה <b>{r.birthday_number}</b>: {r.birthday_meaning}",
        f"שנה אישית <b>{r.personal_year}</b>: {PERSONAL_YEAR[r.personal_year]}",
        f"חודש אישי <b>{r.personal_month}</b>: {PERSONAL_MONTH[r.personal_month]}",
    ])


def lotto_factor(r: Reading) -> str:
    """e.g. 'מזל שור 506 + משה 345 + רחל 238 = 1089'."""
    mazal, name, mother = r.lotto_parts
    return (f"מזל {r.lotto_mazal} {mazal} + {escape(r.name)} {name} + "
            f"{escape(r.mother)} {mother} = {r.lotto_gematria}")


def lotto_section(r: Reading) -> str:
    numbers = " · ".join(f"<b>⟪{n}⟫</b>" if n == r.lotto_key else f"<b>{n}</b>" for n in r.lotto)
    return (
        "🎱 <b>מספרי המזל שלך ללוטו</b>\n"
        f"{numbers}\n"
        f"מספר חזק: <b>{r.lotto_strong}</b>\n"
        f"✡ המספר הקבלי: {lotto_factor(r)} → <b>{r.lotto_key}</b>, "
        "והוא גם הפקטור של ההגרלה\n"
        "<i>6 מספרים מ־1 עד 37 ומספר חזק מ־1 עד 7, לפי טופס הלוטו של מפעל הפיס. "
        "המספרים מתחלפים כל יום. אין בהם הבטחה לזכייה.</i>"
    )


def tarot_section(r: Reading) -> str:
    """Caption for the three card images (Telegram allows up to 1024 characters)."""
    lines = ["🃏 <b>פתיחה בקלפים</b>"]
    for card in r.cards:
        lines.append(f"\n{card.symbol} <b>{card.position} — {card.name}</b> ({card.numeral})\n{card.meaning}")
    return "\n".join(lines)


def closing() -> str:
    return f"✨ <i>{FOOTER}</i>"


def full_reading(r: Reading) -> list[str]:
    """Text sections before the tarot cards, which are sent as images."""
    sections = [
        identity_card(r),
        mazal_section(r),
        parasha_section(r),
        kabbalah_section(r),
        numerology_section(r),
        lotto_section(r),
    ]
    return [s for s in sections if s]
