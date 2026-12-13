"""Offline end-to-end tests for the soul-map bot.

Updates go through the real aiogram dispatcher; a fake session records every
Bot API call instead of reaching Telegram. No .env, network or payments needed.
"""

import os
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone

os.environ["BOT_TOKEN"] = "123456789:offline-test-token"
os.environ["ADMIN_ID"] = "1"
os.environ["BOT_USERNAME"] = "SoulMapTestBot"
os.environ["PRICE_STARS"] = "2"

from aiogram.client.session.base import BaseSession  # noqa: E402
from aiogram.fsm.storage.memory import MemoryStorage  # noqa: E402
from aiogram.methods import (  # noqa: E402
    AnswerCallbackQuery,
    AnswerPreCheckoutQuery,
    RefundStarPayment,
    SendChatAction,
    SendDocument,
    SendInvoice,
    SendMediaGroup,
    SendMessage,
    SendPhoto,
)
from aiogram.types import (  # noqa: E402
    CallbackQuery,
    Chat,
    Message,
    PreCheckoutQuery,
    SuccessfulPayment,
    Update,
    User,
)

from infra import bot as app  # noqa: E402
from infra.parsing import (  # noqa: E402
    NAME_MAX,
    date_error,
    name_error,
    parse_birth_date,
    parse_name,
    parse_one_line,
)
from infra.soul_map import gematria, life_path, make_reading, sign_of  # noqa: E402
from infra.store import Store  # noqa: E402


USER = 42
FIXED_TODAY = date(2026, 12, 13)


class FakeSession(BaseSession):
    def __init__(self):
        super().__init__()
        self.calls = []
        self.fail_messages = 0

    async def make_request(self, bot, method, timeout=None):
        self.calls.append(method)
        if isinstance(method, (SendMessage, SendInvoice, SendDocument, SendPhoto)):
            if self.fail_messages and isinstance(method, SendMessage):
                self.fail_messages -= 1
                raise RuntimeError("telegram down")
            return Message(
                message_id=len(self.calls),
                date=datetime.now(timezone.utc),
                chat=Chat(id=method.chat_id, type="private"),
                text=getattr(method, "text", None),
            )
        if isinstance(method, SendMediaGroup):
            return [
                Message(message_id=len(self.calls) * 10 + i, date=datetime.now(timezone.utc),
                        chat=Chat(id=method.chat_id, type="private"))
                for i, _ in enumerate(method.media)
            ]
        return True

    async def close(self):
        pass

    async def stream_content(self, *args, **kwargs):  # pragma: no cover
        raise NotImplementedError

    def of(self, kind):
        return [call for call in self.calls if isinstance(call, kind)]


def user(uid=USER):
    return User(id=uid, is_bot=False, first_name="Test")


def text_update(text, uid=USER):
    return Update(update_id=1, message=Message(
        message_id=1, date=datetime.now(timezone.utc),
        chat=Chat(id=uid, type="private"), from_user=user(uid), text=text,
    ))


def callback_update(data, uid=USER):
    message = Message(message_id=2, date=datetime.now(timezone.utc),
                      chat=Chat(id=uid, type="private"), from_user=user(uid), text="x")
    return Update(update_id=2, callback_query=CallbackQuery(
        id="cb", from_user=user(uid), chat_instance="ci", message=message, data=data,
    ))


def checkout_update(payload, amount=2, uid=USER):
    return Update(update_id=3, pre_checkout_query=PreCheckoutQuery(
        id="pcq", from_user=user(uid), currency="XTR", total_amount=amount, invoice_payload=payload,
    ))


def paid_update(payload, amount=2, charge="charge-1", uid=USER):
    return Update(update_id=4, message=Message(
        message_id=5, date=datetime.now(timezone.utc), chat=Chat(id=uid, type="private"),
        from_user=user(uid),
        successful_payment=SuccessfulPayment(
            currency="XTR", total_amount=amount, invoice_payload=payload,
            telegram_payment_charge_id=charge, provider_payment_charge_id="",
        ),
    ))


class BotFlowTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.session = FakeSession()
        app.bot.session = self.session
        app.store = Store(os.path.join(self.tmp.name, "test.db"), "offline-secret")
        app.SECTION_DELAY = 0
        app.today = lambda: FIXED_TODAY
        app.dp.fsm.storage = MemoryStorage()

    async def asyncTearDown(self):
        app.store.close()
        self.tmp.cleanup()

    async def feed(self, update):
        await app.dp.feed_update(app.bot, update)

    def texts(self):
        return [m.text for m in self.session.of(SendMessage)]

    async def answer_questions(self):
        await self.feed(text_update("/start"))
        await self.feed(callback_update("go"))
        await self.feed(text_update("משה כהן"))
        await self.feed(text_update("רחל"))
        await self.feed(callback_update("g:m"))
        await self.feed(text_update("3.5.1990"))

    async def test_start_shows_welcome_with_price(self):
        await self.feed(text_update("/start"))
        welcome = self.texts()[-1]
        self.assertIn("מפת המזל", welcome)
        self.assertIn("2 ⭐", welcome)

    async def test_start_shows_a_sample_map_first(self):
        await self.feed(text_update("/start"))
        photo = self.session.of(SendPhoto)[0]
        self.assertEqual(photo.photo.path, app.SAMPLE_IMAGE)
        self.assertTrue(app.SAMPLE_IMAGE.is_file())
        self.assertIn("ככה נראית מפת מזל אמיתית", photo.caption)
        self.assertIn("2 ⭐", photo.caption)
        self.assertLess(self.session.calls.index(photo), self.session.calls.index(self.session.of(SendMessage)[0]))
        await self.feed(callback_update("sample_pdf"))
        document = self.session.of(SendDocument)[-1]
        self.assertEqual(document.document.filename, "דוגמה - מפת המזל.pdf")
        self.assertTrue(document.document.data.startswith(b"%PDF"))
        self.assertFalse(self.session.of(SendInvoice))

    async def test_step_by_step_questions_then_teaser(self):
        await self.answer_questions()
        texts = self.texts()
        self.assertEqual(texts[1], "1/4 · מה השם הפרטי?")
        self.assertIn("2/4", texts[2])
        self.assertIn("3/4 · בן או בת רחל", texts[3])
        self.assertIn("4/4", texts[4])
        teaser = texts[5]
        self.assertIn("משה כהן", teaser)
        self.assertIn("בן רחל", teaser)
        self.assertIn("מזל <b>שור</b>", teaser)
        self.assertIn("🔒", teaser)
        # The paid content is not given away in the teaser.
        self.assertNotIn("נתיב החיים <b>", teaser)
        button = self.session.of(SendMessage)[-1].reply_markup.inline_keyboard[0][0]
        self.assertEqual(button.callback_data, "pay")
        self.assertIn("2 כוכבים", button.text)

    async def test_invalid_answers_are_asked_again(self):
        await self.feed(callback_update("go"))
        await self.feed(text_update("1234"))
        self.assertIn("⚠️", self.texts()[-1])
        await self.feed(text_update("דנה"))
        await self.feed(text_update("לאה"))
        await self.feed(text_update("סתם טקסט"))
        self.assertIn("בכפתורים", self.texts()[-1])
        await self.feed(callback_update("g:f"))
        await self.feed(text_update("31.2.1990"))
        self.assertIn("⚠️", self.texts()[-1])
        await self.feed(text_update("1.1.2099"))
        self.assertIn("⚠️", self.texts()[-1])
        await self.feed(text_update("1.1.1995"))
        self.assertIn("בת לאה", self.texts()[-1])

    async def test_one_line_shortcut(self):
        await self.feed(text_update("נועה לוי בת שרה 29.2.2000"))
        teaser = self.texts()[-1]
        self.assertIn("נועה לוי", teaser)
        self.assertIn("בת שרה", teaser)
        self.assertIn("מזל <b>דגים</b>", teaser)

    async def test_pay_sends_five_star_invoice_and_reuses_order(self):
        await self.answer_questions()
        await self.feed(callback_update("pay"))
        await self.feed(callback_update("pay"))
        invoices = self.session.of(SendInvoice)
        self.assertEqual(len(invoices), 2)
        self.assertEqual(invoices[0].currency, "XTR")
        self.assertEqual(invoices[0].prices[0].amount, 2)
        self.assertEqual(invoices[0].payload, invoices[1].payload)

    async def test_checkout_validation(self):
        await self.answer_questions()
        await self.feed(callback_update("pay"))
        payload = self.session.of(SendInvoice)[0].payload
        await self.feed(checkout_update(payload))
        await self.feed(checkout_update(payload, amount=1))
        await self.feed(checkout_update("forged"))
        await self.feed(checkout_update(payload, uid=99))
        await self.feed(checkout_update(payload.replace("משה", "דוד")))
        answers = [a.ok for a in self.session.of(AnswerPreCheckoutQuery)]
        self.assertEqual(answers, [True, False, False, False, False])

    async def test_longest_names_fit_invoice_payload(self):
        details = parse_one_line("שששששששששש ששששששששששש בת שששששששששששששש 30.12.1999", FIXED_TODAY)
        self.assertIsNotNone(details)
        payload = app.store.invoice_payload(10**12, details, 25_000)
        self.assertLessEqual(len(payload.encode()), 128)

    async def test_payment_delivers_full_reading_once(self):
        await self.answer_questions()
        await self.feed(callback_update("pay"))
        payload = self.session.of(SendInvoice)[0].payload
        before = len(self.texts())
        await self.feed(paid_update(payload))
        sections = self.texts()[before:]
        self.assertEqual(len(sections), 7)
        joined = "\n".join(sections)
        for expected in ("פרשת הלידה: אחרי מות-קדושים", "באהבה:", "גימטריה של משה = 345",
                         "נתיב החיים <b>9</b>", "מספר חזק:", "ספירת המזל:</b> תפארת", "לשם הנאה והשראה בלבד"):
            self.assertIn(expected, joined)

        # The three tarot cards arrive as one album of real card images.
        album = self.session.of(SendMediaGroup)[-1].media
        self.assertEqual(len(album), 3)
        reading = app.make_reading("משה כהן", "רחל", date(1990, 5, 3), False, FIXED_TODAY)
        self.assertEqual(
            [m.media.path for m in album],
            [app.TAROT_DIR / f"{c.index:02d}.png" for c in reading.cards],
        )
        for m in album:
            self.assertTrue(m.media.path.is_file())
        for expected in ("עבר —", "הווה —", "עתיד —"):
            self.assertIn(expected, album[0].caption)
        self.assertLessEqual(len(album[0].caption), 1024)
        self.assertIsNone(album[1].caption)

        # The whole map is attached as a one-page PDF.
        document = self.session.of(SendDocument)[-1].document
        self.assertEqual(document.filename, "מפת המזל - משה כהן.pdf")
        self.assertTrue(document.data.startswith(b"%PDF"))

        self.assertTrue(self.session.of(SendChatAction))
        self.assertIsNotNone(self.session.of(SendMessage)[-1].reply_markup)

        # Telegram replays and forged payments do not deliver again.
        await self.feed(paid_update(payload))
        self.assertIn("כבר עובד", self.texts()[-1])
        await self.feed(paid_update(payload, amount=1, charge="c2"))
        self.assertIn("לא הצלחנו לאמת", self.texts()[-1])
        await self.feed(paid_update(payload, charge="c3", uid=99))
        self.assertIn("לא הצלחנו לאמת", self.texts()[-1])

        # A restart (new store, same token) still accepts the signed invoice.
        app.store.close()
        app.store = Store(os.path.join(self.tmp.name, "fresh.db"), "offline-secret")
        before = len(self.texts())
        await self.feed(paid_update(payload, charge="c4"))
        self.assertEqual(len(self.texts()) - before, 7)

        # The paid map is listed under /mine and opens again.
        await self.feed(text_update("/mine"))
        row = self.session.of(SendMessage)[-1].reply_markup.inline_keyboard[0][0]
        self.assertEqual(row.text, "משה כהן בן רחל")
        before = len(self.texts())
        await self.feed(callback_update(row.callback_data))
        self.assertEqual(len(self.texts()) - before, 7)
        before = len(self.texts())
        await self.feed(callback_update(row.callback_data, uid=99))
        self.assertEqual(len(self.texts()), before)

    async def test_pdf_failure_does_not_block_reading(self):
        original = app.render_pdf
        app.render_pdf = lambda reading: (_ for _ in ()).throw(OSError("no pango"))
        try:
            await self.feed(text_update("משה בן רחל 3.5.1990", uid=1))
            await self.feed(callback_update("pay", uid=1))
        finally:
            app.render_pdf = original
        self.assertFalse(self.session.of(SendDocument))
        self.assertFalse(self.session.of(RefundStarPayment))
        self.assertIn("לשם הנאה והשראה בלבד", self.texts()[-1])

    async def test_failed_delivery_refunds(self):
        await self.answer_questions()
        await self.feed(callback_update("pay"))
        payload = self.session.of(SendInvoice)[0].payload
        self.session.fail_messages = 1
        await self.feed(paid_update(payload))
        refunds = self.session.of(RefundStarPayment)
        self.assertEqual(len(refunds), 1)
        self.assertEqual(refunds[0].telegram_payment_charge_id, "charge-1")
        self.assertIn("הוחזרו", self.texts()[-1])

    async def test_admin_gets_reading_free(self):
        await self.feed(text_update("משה כהן בן רחל 3.5.1990", uid=1))
        button = self.session.of(SendMessage)[-1].reply_markup.inline_keyboard[0][0]
        self.assertIn("חינם", button.text)
        await self.feed(callback_update("pay", uid=1))
        self.assertFalse(self.session.of(SendInvoice))
        self.assertIn("לשם הנאה והשראה בלבד", self.texts()[-1])
        await self.feed(text_update("/stats", uid=1))
        self.assertIn("מפות ששולמו: 0", self.texts()[-1])

    async def test_free_mode_gives_everyone_the_full_map(self):
        import infra.bot as bot_module

        bot_module.FREE_MODE = True
        try:
            await self.feed(text_update("משה כהן בן רחל 3.5.1990"))
            rows = self.session.of(SendMessage)[-1].reply_markup.inline_keyboard
            self.assertIn("חינם", rows[0][0].text)
            self.assertNotIn("coupon", [b.callback_data for row in rows for b in row])
            await self.feed(callback_update("pay"))
            self.assertFalse(self.session.of(SendInvoice))
            self.assertIn("לשם הנאה והשראה בלבד", self.texts()[-1])
        finally:
            bot_module.FREE_MODE = False

    async def test_admin_coupon_gives_one_free_reading_per_user(self):
        await self.feed(text_update("/coupon 3", uid=1))
        created = self.texts()[-1]
        self.assertIn("15.12.2026", created)
        code = created.split("<code>")[1].split("</code>")[0]
        self.assertTrue(code.startswith("MAZAL-"))
        # Non-admins cannot create codes.
        before = len(self.texts())
        await self.feed(text_update("/coupon"))
        self.assertEqual(len(self.texts()), before)

        await self.answer_questions()
        await self.feed(callback_update("coupon"))
        await self.feed(text_update("MAZAL-AAAAAAAAA"))
        self.assertIn("הקוד לא תקין", self.texts()[-1])
        await self.feed(callback_update("coupon"))
        before = len(self.texts())
        await self.feed(text_update(code.lower()))
        self.assertIn("הקופון התקבל", self.texts()[before])
        self.assertIn("לשם הנאה והשראה בלבד", self.texts()[-1])
        self.assertFalse(self.session.of(SendInvoice))

        # The same user cannot reuse it; another user can.
        await self.answer_questions()
        await self.feed(callback_update("coupon"))
        await self.feed(text_update(code))
        self.assertIn("כבר השתמשת", self.texts()[-1])
        await self.feed(text_update("דנה בת לאה 1.1.1995", uid=77))
        await self.feed(callback_update("coupon", uid=77))
        await self.feed(text_update(code, uid=77))
        self.assertIn("לשם הנאה והשראה בלבד", self.texts()[-1])

        # Coupon maps show in /mine, and /stats counts them apart from paid ones.
        await self.feed(text_update("/mine"))
        self.assertEqual(self.session.of(SendMessage)[-1].reply_markup.inline_keyboard[0][0].text, "משה כהן בן רחל")
        await self.feed(text_update("/stats", uid=1))
        self.assertIn("מפות ששולמו: 0", self.texts()[-1])
        self.assertIn("מפות בקופון: 2", self.texts()[-1])

    async def test_coupon_expires(self):
        code, _ = app.coupons.create(FIXED_TODAY, 1)
        app.today = lambda: date(2026, 12, 14)
        await self.answer_questions()
        await self.feed(callback_update("coupon"))
        await self.feed(text_update(code))
        self.assertIn("פג תוקף", self.texts()[-1])

    async def test_pay_without_details_restarts(self):
        await self.feed(callback_update("pay"))
        self.assertFalse(self.session.of(SendInvoice))
        self.assertTrue(self.texts()[-1].startswith("1/4"))
        self.assertTrue(self.session.of(AnswerCallbackQuery)[0].show_alert)


class ReadingTest(unittest.TestCase):
    def test_reading_matches_skill_reference(self):
        # Reference values from the soul-map-game skill's reading.mjs for the same input.
        r = make_reading("משה כהן", "רחל", date(1990, 5, 3), False, FIXED_TODAY)
        self.assertEqual((r.age, r.days_to_birthday), (36, 141))
        self.assertEqual(r.hebrew_date, "ח׳ אייר תש״נ")
        self.assertEqual((r.hebrew_month, r.hebrew_mazal), ("אייר", "שור"))
        self.assertEqual(r.parasha.name, "אחרי מות-קדושים")
        self.assertEqual((r.first_gematria, r.full_gematria, r.name_number), (345, 420, 6))
        self.assertEqual(r.life_path_calc, "3+5+1+9+9+0 = 27 → 9")
        self.assertEqual(r.son_of, "בן רחל")

    def test_same_day_same_reading_next_day_new(self):
        a = make_reading("דנה", "לאה", date(1995, 1, 1), True, FIXED_TODAY)
        b = make_reading("דנה", "לאה", date(1995, 1, 1), True, FIXED_TODAY)
        c = make_reading("דנה", "לאה", date(1995, 1, 1), True, date(2026, 12, 14))
        self.assertEqual([x.name for x in a.cards], [x.name for x in b.cards])
        self.assertNotEqual(
            ([x.name for x in a.cards], a.love, a.work, a.energy, a.lucky_day),
            ([x.name for x in c.cards], c.love, c.work, c.energy, c.lucky_day),
        )
        self.assertEqual(len({x.name for x in a.cards}), 3)

    def test_holiday_shabbat_moves_to_next_parasha(self):
        r = make_reading("אבי", "רחל", date(1985, 10, 1), False, FIXED_TODAY)
        self.assertEqual(r.parasha.name, "בראשית")
        self.assertEqual(r.parasha.holiday, "סוכות")

    def test_pdf_fits_two_pages_for_longest_names(self):
        from weasyprint import HTML

        from infra.pdf import ASSETS, _html

        r = make_reading("שששששששששש ששששששששששש", "שששששששששששששש", date(1985, 10, 1), True, FIXED_TODAY)
        document = HTML(string=_html(r), base_url=str(ASSETS)).render()
        self.assertEqual(len(document.pages), 2)

    def test_all_card_images_exist(self):
        for i in range(22):
            path = app.TAROT_DIR / f"{i:02d}.png"
            self.assertTrue(path.is_file(), path)
            self.assertEqual(path.read_bytes()[:8], b"\x89PNG\r\n\x1a\n")

    def test_lotto_numbers_follow_the_rules(self):
        for offset in range(200):
            r = make_reading("דנה", "לאה", date(1995, 1, 1), True, FIXED_TODAY + timedelta(days=offset))
            self.assertEqual(len(r.lotto), 6)
            self.assertEqual(len(set(r.lotto)), 6)
            self.assertEqual(r.lotto, sorted(r.lotto))
            self.assertTrue(all(1 <= n <= 37 for n in r.lotto))
            self.assertTrue(1 <= r.lotto_strong <= 7)
            self.assertIn(r.lotto_key, r.lotto)
        a = make_reading("דנה", "לאה", date(1995, 1, 1), True, FIXED_TODAY)
        b = make_reading("דנה", "לאה", date(1995, 1, 1), True, FIXED_TODAY)
        self.assertEqual((a.lotto, a.lotto_strong), (b.lotto, b.lotto_strong))

    def test_lotto_uses_the_mazal_kabbalistic_number(self):
        # Iyar → mazal שור (506) + משה (345) + רחל (238) = 1089, folded into 1–37 = 16.
        r = make_reading("משה", "רחל", date(1990, 5, 3), False, FIXED_TODAY)
        self.assertEqual(r.lotto_parts, (506, 345, 238))
        self.assertEqual((r.lotto_mazal, r.lotto_gematria, r.lotto_key), ("שור", 1089, 16))
        self.assertIn(16, r.lotto)
        # The mazal's sefira: שור 506 → 6 → תפארת; Sefer Yetzirah letter ו.
        self.assertEqual((r.sefira_number, r.sefira_name, r.sign_letter), (6, "תפארת", "ו"))
        # A different mother changes the factor and the draw.
        other = make_reading("משה", "לאה", date(1990, 5, 3), False, FIXED_TODAY)
        self.assertNotEqual(other.lotto, r.lotto)

    def test_numbers(self):
        self.assertEqual(gematria("משה"), 345)
        self.assertEqual(gematria("ך"), gematria("כ"))
        self.assertEqual(life_path(1990, 9, 5), 33)
        self.assertEqual(sign_of(3, 20)[0], "דגים")
        self.assertEqual(sign_of(12, 25)[0], "גדי")
        self.assertEqual(sign_of(1, 5)[0], "גדי")

    def test_parsing(self):
        self.assertEqual(parse_birth_date("03/05/1990", FIXED_TODAY), date(1990, 5, 3))
        self.assertEqual(parse_birth_date("3.5.90", FIXED_TODAY), date(1990, 5, 3))
        self.assertEqual(parse_birth_date("1/1/76", FIXED_TODAY), date(1976, 1, 1))
        self.assertEqual(parse_birth_date("1.1.05", FIXED_TODAY), date(2005, 1, 1))
        self.assertEqual(parse_one_line("משה בן רחל 3.5.90", FIXED_TODAY).dob, date(1990, 5, 3))
        self.assertIsNone(parse_birth_date("3.5.990", FIXED_TODAY))
        self.assertIn("אין 31 ימים בחודש 2", date_error("31.2.1990", FIXED_TODAY))
        self.assertIn("אין חודש 13", date_error("3.13.1990", FIXED_TODAY))
        self.assertIn("עוד לא הגיע", date_error("3.5.2030", FIXED_TODAY))
        self.assertIn("מכיל ספרות", name_error("דנה3", NAME_MAX))
        self.assertIn("ארוך מדי", name_error("א" * 30, NAME_MAX))
        self.assertIsNone(parse_name("א" * 23, 22))
        line = parse_one_line("אבי בן דוד בן רחל 1-1-1990", FIXED_TODAY)
        self.assertEqual((line.name, line.mother, line.female), ("אבי בן דוד", "רחל", False))
        self.assertIsNone(parse_one_line("שלום", FIXED_TODAY))


if __name__ == "__main__":
    unittest.main()
