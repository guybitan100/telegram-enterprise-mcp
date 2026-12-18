"""מפת המזל — Telegram bot.

Asks for the details step by step (first name, mother's name, בן/בת, birth
date), shows a free preview, and unlocks the full reading for Telegram Stars.
"""

import asyncio
import logging
from datetime import date, datetime
from html import escape
from urllib.parse import quote
from zoneinfo import ZoneInfo

from aiogram import Bot, Dispatcher, F
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ChatAction, ParseMode
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import (
    BufferedInputFile,
    CallbackQuery,
    FSInputFile,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    InputMediaPhoto,
    LabeledPrice,
    Message,
    PreCheckoutQuery,
)

from .config import (
    ADMIN_ID,
    BOT_TOKEN,
    BOT_USERNAME,
    DATA_DIR,
    FREE_MODE,
    LOG_LEVEL,
    PRICE_STARS,
    ROOT,
    SUPPORT_HANDLE,
    TIME_ZONE,
)
from .coupons import Coupons
from .parsing import (
    MOTHER_MAX,
    NAME_MAX,
    Details,
    date_error,
    name_error,
    parse_birth_date,
    parse_name,
    parse_one_line,
)
from .pdf import pdf_filename, render_pdf
from .presentation import closing, full_reading, tarot_section, teaser
from .soul_map import make_reading
from .store import Store, details_of


logging.basicConfig(level=LOG_LEVEL)
log = logging.getLogger("soul-map")

bot = Bot(BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
dp = Dispatcher(storage=MemoryStorage())
store = Store(DATA_DIR / "soul_map.db", BOT_TOKEN)
coupons = Coupons(BOT_TOKEN)
COUPON_DAYS_DEFAULT = 7
SECTION_DELAY = 1.2  # seconds between revealed sections
TAROT_DIR = ROOT / "assets" / "tarot"  # card images rendered from the game (tools/render_tarot.mjs)


class Ask(StatesGroup):
    name = State()
    mother = State()
    gender = State()
    dob = State()
    ready = State()
    coupon = State()


def today() -> date:
    return datetime.now(ZoneInfo(TIME_ZONE)).date()


def keyboard(*rows: list[tuple[str, str]]) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=text, callback_data=data) for text, data in row]
            for row in rows
        ]
    )


def is_admin(user_id: int) -> bool:
    return user_id == ADMIN_ID


def start_keyboard() -> InlineKeyboardMarkup:
    return keyboard([("✨ לגלות את מפת המזל", "go")], [("📜 המפות שלי", "mine")])


# A fictional person for the free sample shown before payment.
SAMPLE = Details("דנה", "מיכל", True, date(1992, 4, 14))
SAMPLE_IMAGE = ROOT / "assets" / "sample.png"  # rendered by tools/render_sample.py
SAMPLE_CAPTION = (
    "👀 <b>ככה נראית מפת מזל אמיתית</b> (דוגמה של דנה בת מיכל)\n\n"
    "מזל ותחזית יומית, ספירת המזל, פרשת הלידה, גימטריה, נומרולוגיה, "
    "מספרי מזל ללוטו ו־3 קלפי טארוט, וגם קובץ PDF לשמירה.\n\n"
    + ("🎁 כרגע המפה בחינם לכולם!" if FREE_MODE else f"✨ המפה שלך: רק {PRICE_STARS} ⭐")
)


def sample_keyboard() -> InlineKeyboardMarkup:
    return keyboard([("📄 דוגמה מלאה ב-PDF", "sample_pdf")], [("✨ אני רוצה מפה משלי", "go")])


def unlock_keyboard(user_id: int) -> InlineKeyboardMarkup:
    if FREE_MODE:
        return keyboard([("🎁 פתיחת המפה המלאה · חינם", "pay")], [("✏️ לתקן פרטים", "go")])
    label = "🔓 פתיחת המפה (מנהל: חינם)" if is_admin(user_id) else f"⭐ פתיחת המפה המלאה · {PRICE_STARS} כוכבים"
    return keyboard([(label, "pay")], [("🎟 יש לי קוד קופון", "coupon")], [("✏️ לתקן פרטים", "go")])


def end_keyboard() -> InlineKeyboardMarkup:
    rows = [[InlineKeyboardButton(text="🔄 מפה לאדם נוסף", callback_data="go")]]
    if BOT_USERNAME:
        rows.append([InlineKeyboardButton(
            text="📤 לשתף עם חברים",
            url=(
                f"https://t.me/share/url?url={quote(f'https://t.me/{BOT_USERNAME}')}"
                f"&text={quote('גלו את מפת המזל שלכם ✦')}"
            ),
        )])
    return InlineKeyboardMarkup(inline_keyboard=rows)


WELCOME = (
    "✦ <b>ברוכים הבאים למפת המזל</b> ✦\n\n"
    "ארבע שאלות קצרות, ומקבלים מפה אישית: מזל ותחזית, פרשת הלידה, "
    "גימטריה, נומרולוגיה ושלושה קלפי טארוט.\n\n"
    + ("🎁 כרגע המפה בחינם לכולם!\n" if FREE_MODE else f"כל תחזית עולה {PRICE_STARS} ⭐ כוכבי טלגרם.\n")
    + "אפשר גם לכתוב הכול בשורה אחת, למשל:\n"
    "<code>משה בן רחל 3.5.1990</code>\n\n"
    "<i>לשם הנאה והשראה בלבד</i>"
)


async def ask_name(message: Message, state: FSMContext) -> None:
    await state.clear()
    await state.set_state(Ask.name)
    await message.answer("1/4 · מה השם הפרטי?")


@dp.message(CommandStart())
async def start(message: Message, state: FSMContext) -> None:
    await state.clear()
    await send_sample(message)
    await message.answer(WELCOME, reply_markup=start_keyboard())


async def send_sample(message: Message) -> None:
    """Show a full example map before asking for anything, so users see what they get."""
    if not SAMPLE_IMAGE.is_file():
        log.warning("Sample image missing at %s", SAMPLE_IMAGE)
        return
    await message.answer_photo(FSInputFile(SAMPLE_IMAGE), caption=SAMPLE_CAPTION,
                               reply_markup=sample_keyboard())


@dp.callback_query(F.data == "sample_pdf")
async def sample_pdf(query: CallbackQuery) -> None:
    await query.answer("מכין את הדוגמה…")
    reading = make_reading(SAMPLE.name, SAMPLE.mother, SAMPLE.dob, SAMPLE.female, today())
    try:
        data = await asyncio.to_thread(render_pdf, reading)
    except Exception:
        log.exception("Could not render the sample PDF")
        return
    await bot.send_document(
        query.message.chat.id,
        BufferedInputFile(data, filename="דוגמה - מפת המזל.pdf"),
        caption="📄 דוגמה מלאה. " + ("המפה שלך בחינם 🎁" if FREE_MODE else f"המפה שלך: {PRICE_STARS} ⭐"),
        reply_markup=keyboard([("✨ אני רוצה מפה משלי", "go")]),
    )


@dp.message(Command("new"))
async def new(message: Message, state: FSMContext) -> None:
    await ask_name(message, state)


@dp.message(Command("cancel"))
async def cancel(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("בוטל. אפשר להתחיל מחדש עם /new", reply_markup=start_keyboard())


@dp.message(Command("help"))
async def help_command(message: Message) -> None:
    await message.answer(WELCOME + "\n\n/new מפה חדשה · /mine המפות שלי · /paysupport תמיכה בתשלום")


@dp.callback_query(F.data == "go")
async def go(query: CallbackQuery, state: FSMContext) -> None:
    await query.answer()
    await ask_name(query.message, state)


@dp.message(Ask.name, F.text)
async def got_name(message: Message, state: FSMContext) -> None:
    if await try_one_line(message, state):
        return
    name = parse_name(message.text, NAME_MAX)
    if not name:
        await message.answer(f"⚠️ {escape(name_error(message.text, NAME_MAX))}. נסו שוב 🙂")
        return
    await state.update_data(name=name)
    await state.set_state(Ask.mother)
    await message.answer(f"2/4 · נעים מאוד, {name.split()[0]}! מה שם האמא?")


@dp.message(Ask.mother, F.text)
async def got_mother(message: Message, state: FSMContext) -> None:
    mother = parse_name(message.text, MOTHER_MAX)
    if not mother:
        await message.answer(f"⚠️ {escape(name_error(message.text, MOTHER_MAX))}. נסו שוב 🙂")
        return
    await state.update_data(mother=mother)
    await state.set_state(Ask.gender)
    await message.answer(
        f"3/4 · בן או בת {mother}?",
        reply_markup=keyboard([("בן ♂", "g:m"), ("בת ♀", "g:f")]),
    )


@dp.callback_query(Ask.gender, F.data.in_({"g:m", "g:f"}))
async def got_gender(query: CallbackQuery, state: FSMContext) -> None:
    await query.answer()
    await state.update_data(female=query.data == "g:f")
    await state.set_state(Ask.dob)
    await query.message.answer("4/4 · מתי נולדת? כתבו תאריך לועזי, למשל <code>3.5.1990</code> או <code>3.5.90</code>")


@dp.message(Ask.gender)
async def gender_reminder(message: Message) -> None:
    await message.answer("בחרו בן או בת בכפתורים 👆")


@dp.message(Ask.dob, F.text)
async def got_dob(message: Message, state: FSMContext) -> None:
    dob = parse_birth_date(message.text, today())
    if not dob:
        await message.answer(
            f"⚠️ {escape(date_error(message.text, today()))}.\n"
            "למשל <code>3.5.1990</code> או <code>3.5.90</code>"
        )
        return
    data = await state.get_data()
    await show_teaser(message, state, Details(data["name"], data["mother"], data["female"], dob))


async def try_one_line(message: Message, state: FSMContext) -> bool:
    details = parse_one_line(message.text, today())
    if details:
        await show_teaser(message, state, details)
    return details is not None


async def show_teaser(message: Message, state: FSMContext, details: Details) -> None:
    await state.set_state(Ask.ready)
    await state.update_data(
        name=details.name, mother=details.mother, female=details.female, dob=details.dob.isoformat()
    )
    reading = make_reading(details.name, details.mother, details.dob, details.female, today())
    await message.answer(teaser(reading), reply_markup=unlock_keyboard(message.from_user.id))


@dp.callback_query(F.data == "pay")
async def pay(query: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    if "dob" not in data:
        await query.answer("הפרטים פגו. נתחיל מחדש.", show_alert=True)
        await ask_name(query.message, state)
        return
    details = Details(data["name"], data["mother"], data["female"], date.fromisoformat(data["dob"]))
    if FREE_MODE or is_admin(query.from_user.id):
        await query.answer()
        await deliver(query.message.chat.id, details)
        return
    if getattr(query.message.chat, "type", "private") != "private":
        await query.answer("התשלום זמין רק בצ'אט פרטי עם הבוט.", show_alert=True)
        return
    await query.answer()
    await query.message.answer_invoice(
        title=f"מפת המזל · {details.name}",
        description="תחזית אישית, פרשת הלידה, גימטריה, נומרולוגיה ו־3 קלפי טארוט. לשם הנאה והשראה בלבד.",
        payload=store.invoice_payload(query.from_user.id, details, PRICE_STARS),
        currency="XTR",
        prices=[LabeledPrice(label="מפת המזל", amount=PRICE_STARS)],
        provider_token="",
    )


@dp.pre_checkout_query()
async def checkout(query: PreCheckoutQuery) -> None:
    ok = store.checkout_valid(query.invoice_payload, query.from_user.id, query.currency, query.total_amount)
    await query.answer(ok=ok, error_message=None if ok else "החשבונית לא תקפה. התחילו מחדש עם /new")


@dp.message(F.successful_payment)
async def payment(message: Message, state: FSMContext) -> None:
    paid = message.successful_payment
    status, details = await store.record_payment(paid, message.from_user.id, PRICE_STARS)
    if status == "accepted" and details:
        try:
            await deliver(message.chat.id, details)
            await state.clear()
        except Exception:
            log.exception("Could not deliver a paid reading")
            try:
                await bot.refund_star_payment(message.from_user.id, paid.telegram_payment_charge_id)
                await message.answer("משהו השתבש במשלוח המפה, והכוכבים הוחזרו אליך. נסו שוב בעוד רגע.")
            except Exception:
                log.exception("Could not refund an undelivered reading")
                await message.answer(f"משהו השתבש. פנו לתמיכה: @{SUPPORT_HANDLE}")
        return
    if status == "replay":
        await message.answer("התשלום הזה כבר עובד. המפה נמצאת ב/mine")
        return
    log.warning("Rejected successful payment for user %s", message.from_user.id)
    await message.answer(f"לא הצלחנו לאמת את התשלום. פנו לתמיכה: @{SUPPORT_HANDLE}")


async def deliver(chat_id: int, details: Details) -> None:
    """Reveal the reading one section at a time, like the game page, then the cards."""
    reading = make_reading(details.name, details.mother, details.dob, details.female, today())
    for section in full_reading(reading):
        await reveal(chat_id)
        await bot.send_message(chat_id, section)
    await reveal(chat_id, ChatAction.UPLOAD_PHOTO)
    images = [TAROT_DIR / f"{card.index:02d}.png" for card in reading.cards]
    caption = tarot_section(reading)
    if all(path.is_file() for path in images):
        await bot.send_media_group(chat_id, [
            InputMediaPhoto(media=FSInputFile(path), caption=caption if i == 0 else None)
            for i, path in enumerate(images)
        ])
    else:
        log.warning("Tarot images missing in %s; sending text only", TAROT_DIR)
        await bot.send_message(chat_id, caption)
    await send_pdf(chat_id, reading)
    await bot.send_message(chat_id, closing(), reply_markup=end_keyboard())


async def send_pdf(chat_id: int, reading) -> None:
    """Attach the whole map as a one-page PDF. A PDF failure never blocks the reading."""
    try:
        await bot.send_chat_action(chat_id, ChatAction.UPLOAD_DOCUMENT)
        data = await asyncio.to_thread(render_pdf, reading)
    except Exception:
        log.exception("Could not render the reading PDF")
        return
    await bot.send_document(
        chat_id,
        BufferedInputFile(data, filename=pdf_filename(reading)),
        caption="📄 מפת המזל המלאה בקובץ PDF, לשמירה ולשיתוף",
    )


async def reveal(chat_id: int, action: ChatAction = ChatAction.TYPING) -> None:
    await bot.send_chat_action(chat_id, action)
    await asyncio.sleep(SECTION_DELAY)


@dp.message(Command("mine"))
async def mine_command(message: Message) -> None:
    await send_mine(message, message.from_user.id)


@dp.callback_query(F.data == "mine")
async def mine_button(query: CallbackQuery) -> None:
    await query.answer()
    await send_mine(query.message, query.from_user.id)


async def send_mine(message: Message, user_id: int) -> None:
    rows = store.paid_readings(user_id)
    if not rows:
        await message.answer("עדיין אין מפות. נתחיל?", reply_markup=start_keyboard())
        return
    buttons = [
        [(f"{row['name']} {'בת' if row['female'] else 'בן'} {row['mother']}", f"o:{row['id']}")]
        for row in rows
    ]
    await message.answer("📜 המפות שלך (התחזית מתעדכנת כל יום):", reply_markup=keyboard(*buttons))


@dp.callback_query(F.data.startswith("o:"))
async def open_paid(query: CallbackQuery) -> None:
    reading_id = query.data[2:]
    row = store.get(int(reading_id)) if reading_id.isdigit() else None
    if not row or row["uid"] != query.from_user.id:
        await query.answer("המפה לא נמצאה.", show_alert=True)
        return
    await query.answer()
    await deliver(query.message.chat.id, details_of(row))


@dp.callback_query(F.data == "coupon")
async def ask_coupon(query: CallbackQuery, state: FSMContext) -> None:
    await query.answer()
    if "dob" not in await state.get_data():
        await ask_name(query.message, state)
        return
    await state.set_state(Ask.coupon)
    await query.message.answer("🎟 שלחו את קוד הקופון, למשל <code>MAZAL-ABC123DEF</code>")


@dp.message(Ask.coupon, F.text)
async def got_coupon(message: Message, state: FSMContext) -> None:
    code, expires = coupons.check(message.text, today())
    if not code:
        text = (
            "הקופון הזה כבר פג תוקף 😔" if expires
            else "הקוד לא תקין. קוד קופון נראה כך: <code>MAZAL-ABC123DEF</code>. בדקו ונסו שוב, או שלמו בכוכבים 👇"
        )
        await message.answer(text, reply_markup=unlock_keyboard(message.from_user.id))
        await state.set_state(Ask.ready)
        return
    data = await state.get_data()
    details = Details(data["name"], data["mother"], data["female"], date.fromisoformat(data["dob"]))
    if not await store.redeem_coupon(code, message.from_user.id, details):
        await message.answer("כבר השתמשת בקופון הזה. אפשר לפתוח את המפה בכוכבים 👇",
                             reply_markup=unlock_keyboard(message.from_user.id))
        await state.set_state(Ask.ready)
        return
    await message.answer("🎉 הקופון התקבל! המפה בדרך אליך…")
    await deliver(message.chat.id, details)
    await state.clear()


@dp.message(Command("coupon"))
async def make_coupon(message: Message) -> None:
    """Admin only: /coupon [days] creates a free-reading code (default 7 days)."""
    if not (is_admin(message.from_user.id) and message.chat.type == "private"):
        return
    parts = (message.text or "").split()
    days = COUPON_DAYS_DEFAULT
    if len(parts) > 1:
        if not parts[1].isdigit() or not 1 <= int(parts[1]) <= 365:
            await message.answer("שימוש: /coupon או /coupon 30 (מספר ימים, 1 עד 365)")
            return
        days = int(parts[1])
    code, expires = coupons.create(today(), days)
    await message.answer(
        f"🎟 קוד קופון למפה חינם:\n<code>{code}</code>\n\n"
        f"בתוקף עד {expires.day}.{expires.month}.{expires.year} כולל. "
        "כל משתמש יכול להשתמש בו פעם אחת."
    )


@dp.message(Command("paysupport"))
async def support(message: Message) -> None:
    await message.answer(f"תמיכה בתשלומים: @{SUPPORT_HANDLE}")


@dp.message(Command("stats"))
async def stats(message: Message) -> None:
    if is_admin(message.from_user.id) and message.chat.type == "private":
        count, stars = store.stats()
        await message.answer(
            f"מפות ששולמו: {count}\nסה״כ כוכבים: {stars} ⭐\nמפות בקופון: {store.coupon_count()}"
        )


@dp.message(F.text)
async def fallback(message: Message, state: FSMContext) -> None:
    """Outside the question flow, accept the one-line format or offer to start."""
    if not await try_one_line(message, state):
        await message.answer(WELCOME, reply_markup=start_keyboard())


async def main() -> None:
    me = await bot.get_me()
    if BOT_USERNAME and (me.username or "").lower() != BOT_USERNAME.lower():
        raise RuntimeError(f"BOT_TOKEN belongs to @{me.username}, not @{BOT_USERNAME}")
    log.info("Starting @%s", me.username)
    try:
        await dp.start_polling(bot)
    finally:
        store.close()
        await bot.session.close()
