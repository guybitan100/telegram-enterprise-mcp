"""NOVA ISR Movie Store: rights-cleared films sold for Telegram Stars.

/start and /movies post a playable, protected trailer for every published film
with a Stars purchase button. After payment the film is delivered in the chat
by its Telegram file_id (or uploaded once from the local master if it is
small enough for the cloud Bot API, after which its file_id is reused).
"""

from __future__ import annotations

import asyncio
import json
import logging
import sqlite3
import subprocess
from dataclasses import asdict, dataclass
from pathlib import Path

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.types import (
    CallbackQuery,
    FSInputFile,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    InputPaidMediaVideo,
    LabeledPrice,
    Message,
    PaidMediaPurchased,
    PreCheckoutQuery,
)

from .catalog import Entry, load_catalog
from .config import (
    ADMIN_ID,
    BOT_TOKEN,
    BOT_USERNAME,
    CATALOG_FILE,
    DATA_DIR,
    FILM_DIR,
    LOG_LEVEL,
    MAX_UPLOAD_BYTES,
    PREVIEW_SECONDS,
    PRICE_STARS,
    PROTECT_PURCHASES,
    SUPPORT_HANDLE,
    TRAILER_MAX_HEIGHT,
)
from .media import build_thumbnail, build_trailer, probe, sha256_file, trailer_window
from .presentation import buy_label, display_title, id_from_callback, normalize_title, trailer_caption
from .store import FilmRecord, Store


logging.basicConfig(level=LOG_LEVEL)
log = logging.getLogger("nova-isr-movies")

bot = Bot(BOT_TOKEN)
dp = Dispatcher()
store: Store | None = None  # opened in main(); tests assign their own

REACTIONS = (("🍿", "popcorn"), ("❤️", "heart"), ("🔥", "fire"), ("😱", "wow"))
REACTION_KEYS = {key for _, key in REACTIONS}


def is_admin_private(message: Message) -> bool:
    return message.from_user.id == ADMIN_ID and message.chat.type == "private"


def is_private(query: CallbackQuery) -> bool:
    return getattr(query.message.chat, "type", "private") == "private"


def price_of(film: sqlite3.Row) -> int:
    return film["price"] or PRICE_STARS


# Catalog sync ----------------------------------------------------------------


@dataclass
class SyncReport:
    catalog_entries: int = 0
    rejected: int = 0
    missing_files: int = 0
    failed: int = 0
    indexed: int = 0
    trailers: int = 0
    thumbnails: int = 0
    published: int = 0
    awaiting_upload: int = 0

    def text(self) -> str:
        return "\n".join(f"{key.replace('_', ' ')}: {value}" for key, value in asdict(self).items())


def cached_hash(source: Path) -> str:
    """SHA-256 of a film, cached by path, size and mtime so restarts stay fast."""
    cache_file = DATA_DIR / "hash-cache.json"
    try:
        cache = json.loads(cache_file.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        cache = {}
    stat = source.stat()
    key = str(source)
    hit = cache.get(key)
    if hit and hit["size"] == stat.st_size and hit["mtime_ns"] == stat.st_mtime_ns:
        return hit["sha256"]
    digest = sha256_file(source)
    cache[key] = {"size": stat.st_size, "mtime_ns": stat.st_mtime_ns, "sha256": digest}
    cache_file.write_text(json.dumps(cache, indent=1), encoding="utf-8")
    return digest


def prepare_film(entry: Entry) -> FilmRecord:
    """Hash the film and build its trailer and thumbnail. Blocking; no database."""
    source = entry.file
    size = source.stat().st_size
    digest = cached_hash(source)
    info = probe(source)

    trailer = DATA_DIR / f"{digest}-trailer.mp4"
    if not trailer.is_file():
        start, length = trailer_window(info.duration, PREVIEW_SECONDS, entry.trailer_start)
        partial = trailer.with_suffix(".part.mp4")
        try:
            build_trailer(source, partial, info, start, length, TRAILER_MAX_HEIGHT)
            partial.replace(trailer)
        except (OSError, ValueError, subprocess.SubprocessError):
            partial.unlink(missing_ok=True)
            log.exception("Could not build a trailer for %s", entry.title)
    trailer_info = probe(trailer) if trailer.is_file() else None

    thumb = DATA_DIR / f"{digest}-thumb.jpg"
    if not thumb.is_file():
        try:
            if entry.poster and entry.poster.is_file():
                build_thumbnail(entry.poster, thumb)
            elif trailer_info:
                build_thumbnail(trailer, thumb, at=trailer_info.duration / 2)
        except (OSError, ValueError, subprocess.SubprocessError):
            log.warning("Could not build a thumbnail for %s", entry.title)

    return FilmRecord(
        hash=digest,
        title=entry.title,
        description=entry.description,
        campaign="\n".join(entry.campaign),
        rights=entry.rights,
        year=entry.year,
        runtime_min=entry.runtime_min or max(1, round(info.duration / 60)),
        genres=list(entry.genres),
        age_rating=entry.age_rating,
        price=entry.price_stars,
        source=str(source),
        size=size,
        subtitles=[str(path) for path in entry.subtitles if path.is_file()],
        trailer=str(trailer) if trailer_info else None,
        trailer_width=trailer_info.width if trailer_info else None,
        trailer_height=trailer_info.height if trailer_info else None,
        trailer_duration=round(trailer_info.duration) if trailer_info else None,
        thumb=str(thumb) if thumb.is_file() else None,
        deliverable_locally=size <= MAX_UPLOAD_BYTES,
    )


async def sync_catalog() -> SyncReport:
    """Publish catalog films idempotently. One bad film never blocks the rest."""
    entries, errors = load_catalog(CATALOG_FILE, FILM_DIR)
    report = SyncReport(catalog_entries=len(entries) + len(errors), rejected=len(errors))
    for error in errors:
        log.warning("Catalog entry skipped: %s", error)
    records = []
    for entry in entries:
        if not entry.file.is_file():
            log.warning("Film file is missing for %s", entry.title)
            report.missing_files += 1
            continue
        try:
            records.append(await asyncio.to_thread(prepare_film, entry))
        except (OSError, ValueError, KeyError, subprocess.SubprocessError):
            log.exception("Could not index %s", entry.title)
            report.failed += 1
    async with store.lock:
        store.unlist_all()
        for record in records:
            store.upsert_film(record)
        store.commit()
    report.indexed = len(records)
    report.trailers = sum(1 for record in records if record.trailer)
    report.thumbnails = sum(1 for record in records if record.thumb)
    report.published = len(store.published())
    report.awaiting_upload = len(store.awaiting_upload())
    return report


# Presentation -----------------------------------------------------------------


def reaction_row(film_id: int, uid: int) -> list[InlineKeyboardButton]:
    counts = store.reaction_counts(film_id)
    mine = store.user_reactions(uid, film_id)
    return [
        InlineKeyboardButton(
            text=f"{emoji}{' ✓' if key in mine else ''} {counts.get(key, 0)}",
            callback_data=f"react:{film_id}:{key}",
        )
        for emoji, key in REACTIONS
    ]


def has_trailer(film: sqlite3.Row) -> bool:
    return bool(film["trailer_file_id"] or (film["trailer"] and Path(film["trailer"]).is_file()))


def local_master(film: sqlite3.Row) -> Path | None:
    """The local file, when the bot may upload it itself (cloud Bot API: 50 MB)."""
    if film["source"] and film["size"] <= MAX_UPLOAD_BYTES:
        path = Path(film["source"])
        if path.is_file():
            return path
    return None


def deliverable(film: sqlite3.Row) -> bool:
    return bool(film["file_id"] or local_master(film))


def uses_paid_media(film: sqlite3.Row) -> bool:
    """Paid Media is only the fallback: its locked preview cannot be played."""
    return not has_trailer(film) and deliverable(film)


def film_keyboard(film: sqlite3.Row, uid: int) -> InlineKeyboardMarkup:
    if uses_paid_media(film):
        return InlineKeyboardMarkup(inline_keyboard=[reaction_row(film["id"], uid)])
    if store.owns(uid, film["id"]):
        action = InlineKeyboardButton(text="▶️ Watch the full film", callback_data=f"w:{film['id']}")
    else:
        action = InlineKeyboardButton(text=buy_label(price_of(film)), callback_data=f"b:{film['id']}")
    return InlineKeyboardMarkup(inline_keyboard=[[action], reaction_row(film["id"], uid)])


def thumb_of(film: sqlite3.Row) -> FSInputFile | None:
    return FSInputFile(film["thumb"]) if film["thumb"] and Path(film["thumb"]).is_file() else None


async def send_trailer(chat_id: int, film: sqlite3.Row, uid: int) -> None:
    caption = trailer_caption(film)
    markup = film_keyboard(film, uid)
    if has_trailer(film):
        cached = film["trailer_file_id"]
        sent = await bot.send_video(
            chat_id,
            cached or FSInputFile(film["trailer"]),
            duration=film["trailer_duration"],
            width=film["trailer_width"],
            height=film["trailer_height"],
            caption=caption,
            thumbnail=None if cached else thumb_of(film),
            supports_streaming=True,
            protect_content=True,
            reply_markup=markup,
        )
        video = getattr(sent, "video", None)
        if not cached and video:
            store.remember_trailer(film["id"], video.file_id)
        return
    if uses_paid_media(film):
        master = local_master(film)
        await bot.send_paid_media(
            chat_id,
            star_count=price_of(film),
            media=[InputPaidMediaVideo(
                media=film["file_id"] or FSInputFile(master),
                thumbnail=None if film["file_id"] else thumb_of(film),
                supports_streaming=True,
            )],
            payload=f"paid:{film['id']}",
            caption=caption,
            protect_content=True,
            reply_markup=markup,
        )
        return
    await bot.send_message(chat_id, caption, reply_markup=markup)


async def deliver(chat_id: int, film: sqlite3.Row) -> None:
    """Send the full film, then any subtitle files. Raises if it cannot."""
    caption = f"🎬 {display_title(film['title'])}\nEnjoy the film! Find it again any time with /purchases."
    if film["file_id"] and film["file_kind"] == "document":
        await bot.send_document(chat_id, film["file_id"], caption=caption,
                                protect_content=PROTECT_PURCHASES)
    elif film["file_id"]:
        await bot.send_video(chat_id, film["file_id"], caption=caption, supports_streaming=True,
                             protect_content=PROTECT_PURCHASES)
    else:
        master = local_master(film)
        if not master:
            raise FileNotFoundError(f"film {film['id']} has no deliverable file")
        sent = await bot.send_video(chat_id, FSInputFile(master), caption=caption,
                                    thumbnail=thumb_of(film), supports_streaming=True,
                                    protect_content=PROTECT_PURCHASES)
        video = getattr(sent, "video", None)
        if video:
            store.remember_film_file(film["id"], video.file_id, video.file_unique_id, "video")
    for subtitle in json.loads(film["subtitles"] or "[]"):
        if Path(subtitle).is_file():
            await bot.send_document(chat_id, FSInputFile(subtitle), protect_content=PROTECT_PURCHASES)


# Public handlers ----------------------------------------------------------------

WELCOME = (
    "🎬 NOVA ISR Movie Store\n"
    "Watch the trailers below. Buy a film with Telegram Stars and it arrives "
    "right here in the chat.\n/purchases · /paysupport"
)


@dp.message(CommandStart())
@dp.message(Command("movies"))
async def start(message: Message) -> None:
    films = store.published()
    if not films:
        await message.answer("No films are available right now. Check back soon.")
        return
    await message.answer(WELCOME)
    for film in films:
        await send_trailer(message.chat.id, film, message.from_user.id)


@dp.message(Command("help"))
async def help_command(message: Message) -> None:
    await message.answer(WELCOME)


@dp.message(Command("purchases"))
async def purchases(message: Message) -> None:
    films = store.purchased(message.from_user.id)
    if not films:
        await message.answer("You have no films yet. Send /movies to see the trailers.")
        return
    await message.answer(
        "🎞 Your films:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text=display_title(film["title"])[:60], callback_data=f"w:{film['id']}")]
            for film in films
        ]),
    )


@dp.callback_query(F.data.startswith("react:"))
async def react(query: CallbackQuery) -> None:
    parts = (query.data or "").split(":")
    film = store.film(int(parts[1])) if len(parts) == 3 and parts[1].isdigit() else None
    if not film or parts[2] not in REACTION_KEYS:
        await query.answer("Reaction unavailable.", show_alert=True)
        return
    await store.toggle_reaction(query.from_user.id, film["id"], parts[2])
    await query.answer("Reaction updated")
    await query.message.edit_reply_markup(reply_markup=film_keyboard(film, query.from_user.id))


@dp.callback_query(F.data.startswith("b:"))
async def buy(query: CallbackQuery) -> None:
    if not is_private(query):
        await query.answer("Purchases are available in a private chat with the bot.", show_alert=True)
        return
    film_id = id_from_callback(query.data, "b:")
    film = store.film(film_id) if film_id is not None else None
    if not film or not film["listed"] or film["status"] != "ready" or not deliverable(film):
        await query.answer("This film is not available right now.", show_alert=True)
        return
    if store.owns(query.from_user.id, film["id"]):
        await query.answer("You already own this film. Sending it now…")
        await watch_film(query.message.chat.id, film)
        return
    await query.answer()
    order = await store.pending_order(query.from_user.id, film["id"], price_of(film))
    title = display_title(film["title"])
    await bot.send_invoice(
        query.message.chat.id,
        title=title[:32],
        description=f"The full film “{title}”, delivered in this chat."[:255],
        payload=order["id"],
        currency="XTR",
        prices=[LabeledPrice(label=title[:32], amount=order["amount"])],
        provider_token="",
    )


@dp.callback_query(F.data.startswith("w:"))
async def watch(query: CallbackQuery) -> None:
    if not is_private(query):
        await query.answer("Films are delivered in a private chat with the bot.", show_alert=True)
        return
    film_id = id_from_callback(query.data, "w:")
    film = store.film(film_id) if film_id is not None else None
    if not film or not store.owns(query.from_user.id, film["id"]):
        await query.answer("Buy the film to watch it.", show_alert=True)
        return
    await query.answer("Sending your film…")
    await watch_film(query.message.chat.id, film)


async def watch_film(chat_id: int, film: sqlite3.Row) -> None:
    try:
        await deliver(chat_id, film)
    except Exception:
        log.exception("Could not deliver film %s", film["id"])
        await bot.send_message(
            chat_id, f"The film could not be sent right now. Try /purchases again later or contact @{SUPPORT_HANDLE}."
        )


@dp.pre_checkout_query()
async def checkout(query: PreCheckoutQuery) -> None:
    order = store.checkout_valid(query.invoice_payload, query.from_user.id, query.currency, query.total_amount)
    film = store.film(order["film"]) if order else None
    ok = bool(film and film["listed"] and film["status"] == "ready" and deliverable(film))
    error = None if ok else "This invoice is no longer valid. Send /movies to start again."
    await query.answer(ok=ok, error_message=error)


@dp.message(F.successful_payment)
async def payment(message: Message) -> None:
    paid = message.successful_payment
    status, order = await store.record_payment(paid, message.from_user.id)
    if status == "accepted" and order:
        # The order is paid and stays paid; a failed delivery is retried via /purchases.
        await watch_film(message.chat.id, store.film(order["film"]))
        return
    if status in {"replay", "duplicate"}:
        await message.answer("This payment was already processed. Your films are in /purchases.")
        return
    log.warning("Rejected successful payment for user %s", message.from_user.id)
    await message.answer(f"We could not match this payment. Contact @{SUPPORT_HANDLE} for support.")


@dp.purchased_paid_media()
async def purchased_paid_media(update: PaidMediaPurchased) -> None:
    film_id = id_from_callback(update.paid_media_payload, "paid:")
    film = store.film(film_id) if film_id is not None else None
    if not film:
        log.warning("Ignoring paid-media purchase with an unknown payload")
        return
    await store.record_paid_media(update.from_user.id, film["id"], price_of(film), update.paid_media_payload)


@dp.message(Command("paysupport"))
async def support(message: Message) -> None:
    await message.answer(f"Payment support: @{SUPPORT_HANDLE}")


# Admin handlers -----------------------------------------------------------------


@dp.message(Command("admin"))
async def admin_menu(message: Message) -> None:
    if not is_admin_private(message):
        return
    waiting = store.awaiting_upload()
    lines = [
        "Admin: /sync re-reads catalog.json · /stats · /balance · /refund <order id>",
        "Films over the bot upload limit: send the file here as a video or document "
        "with the film's catalog title as the caption.",
    ]
    if waiting:
        lines += ["", "Awaiting upload:"] + [f"• {display_title(f['title'])}" for f in waiting]
    await message.answer("\n".join(lines))


@dp.message(Command("sync"))
async def sync_command(message: Message) -> None:
    if not is_admin_private(message):
        return
    await message.answer("Syncing the catalog…")
    report = await sync_catalog()
    await message.answer(report.text())


@dp.message(Command("stats"))
async def stats(message: Message) -> None:
    if not is_admin_private(message):
        return
    rows = store.sales_by_film()
    total_sales = sum(row["sales"] for row in rows)
    total_stars = sum(row["stars"] for row in rows)
    lines = [f"{display_title(row['title'])}: {row['sales']} sold · {row['stars']}⭐" for row in rows]
    await message.answer("\n".join(lines + [f"Total: {total_sales} sold · {total_stars}⭐"]))


@dp.message(Command("balance", "revenue"))
async def balance(message: Message) -> None:
    if not is_admin_private(message):
        return
    try:
        star_balance = await bot.get_my_star_balance()
    except Exception:
        log.exception("Could not read the Telegram Stars balance")
        await message.answer("Could not read the Telegram Stars balance right now.")
        return
    await message.answer(
        f"Telegram bot balance: {star_balance.amount} Stars\n"
        "For withdrawals, open the bot's Stars balance screen in Telegram."
    )


@dp.message(Command("refund"))
async def refund(message: Message, command: CommandObject) -> None:
    if not is_admin_private(message):
        return
    order = store.order((command.args or "").strip())
    if not order or not order["paid"] or order["refunded"] or not order["charge"]:
        await message.answer("Usage: /refund <order id> for a paid, unrefunded invoice order.")
        return
    try:
        await bot.refund_star_payment(order["uid"], order["charge"])
    except Exception:
        log.exception("Refund failed for order %s", order["id"])
        await message.answer("Telegram rejected the refund. Nothing was changed.")
        return
    await store.mark_refunded(order["id"])
    log.info("Refunded order %s", order["id"])
    await message.answer(f"Refunded {order['amount']}⭐. The buyer no longer owns the film.")


@dp.message(F.video | F.document)
async def admin_upload(message: Message) -> None:
    """Attach a Telegram-hosted copy to a catalog film; nothing is downloaded."""
    if not is_admin_private(message):
        return
    media, kind = (message.video, "video") if message.video else (message.document, "document")
    if kind == "document" and not (media.mime_type or "").startswith("video/"):
        await message.answer("Send the film as a video file.")
        return
    film = store.film_by_title(normalize_title(message.caption or ""))
    if not film:
        waiting = ", ".join(display_title(f["title"]) for f in store.awaiting_upload()) or "none"
        await message.answer(
            "Put the film's exact catalog title in the caption. "
            f"Films awaiting upload: {waiting}"
        )
        return
    other = store.film_by_unique_id(media.file_unique_id)
    if other and other["id"] != film["id"]:
        await message.answer(f"This file is already attached to {display_title(other['title'])}.")
        return
    store.remember_film_file(film["id"], media.file_id, media.file_unique_id, kind)
    await message.answer(f"Attached to {display_title(film['title'])}. It is published now.")


async def main() -> None:
    global store
    store = Store(DATA_DIR / "store.db")
    report = await sync_catalog()
    log.info("Catalog sync:\n%s", report.text())
    me = await bot.get_me()
    if BOT_USERNAME and (me.username or "").lower() != BOT_USERNAME.lower():
        raise RuntimeError(f"BOT_TOKEN belongs to @{me.username}, not @{BOT_USERNAME}")
    log.info("Starting @%s", me.username)
    try:
        await dp.start_polling(bot)
    finally:
        store.close()
        await bot.session.close()
