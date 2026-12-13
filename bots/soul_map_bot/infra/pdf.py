"""PDF version of a soul-map reading: one A4 page in the game's night-sky style."""

from __future__ import annotations

from html import escape
from pathlib import Path

from .presentation import lotto_factor
from .soul_map import FOOTER, PERSONAL_MONTH, PERSONAL_YEAR, Reading, gendered

ASSETS = Path(__file__).resolve().parents[1] / "assets"

CSS = """
@font-face { font-family: 'Suez One'; src: url('fonts/SuezOne-Regular.ttf'); }
@font-face { font-family: 'Assistant'; src: url('fonts/Assistant-Variable.ttf'); }
@page { size: A4; margin: 0; background: #100c2e; }
* { box-sizing: border-box; }
body { margin: 0; padding: 9mm 14mm 4mm; direction: rtl; color: #f6f1ff;
       font-family: 'Assistant', 'DejaVu Sans', sans-serif; font-size: 10.5pt; line-height: 1.35; }
h1 { font-family: 'Suez One', serif; color: #f5c556; text-align: center; font-size: 24pt;
     margin: 0 0 2mm; font-weight: normal; }
.capsule { margin: 0 auto 3mm; width: fit-content; border: 1.5px solid #f5c556; border-radius: 999px;
           background: linear-gradient(180deg, #3b2f86 0%, #241b5c 45%, #120c33 100%);
           box-shadow: 0 1.6mm 0 #8a6a1c, 0 2.6mm 3mm rgba(0,0,0,.65),
                       inset 0 0.8mm 0 rgba(255,255,255,.28), inset 0 -1.2mm 2mm rgba(0,0,0,.45);
           padding: 2mm 8mm; text-align: center;
           font-family: 'Suez One', serif; font-size: 17pt; color: #f5c556; }
.capsule span { color: #f6f1ff; font-size: 13pt; }
.meta { text-align: center; color: #bdb3e0; margin-bottom: 4mm; }
.sec { background: #1c1747; border: 1px solid #3a3175; border-radius: 4mm; padding: 2.5mm 5mm;
       margin-bottom: 2.5mm; page-break-inside: avoid; }
h2 { font-family: 'Suez One', serif; font-weight: normal; color: #f5c556; font-size: 13pt; margin: 0 0 1mm; }
b { color: #f5c556; }
.row { display: flex; gap: 4mm; }
.row .sec { flex: 1; }
.cards { text-align: center; margin-top: 1mm; }
.card { display: inline-block; vertical-align: top; width: 17%; margin: 0 2.5mm; text-align: center; }
.card .pos { color: #ff7aa2; font-weight: 700; }
.card img { width: 100%; border-radius: 3mm; }
.card p { margin: 1mm 0 0; font-size: 9.5pt; }
.calc { direction: ltr; unicode-bidi: bidi-override; text-align: right; color: #bdb3e0; font-size: 9pt; }
.balls { display: inline-flex; gap: 2.5mm; margin: 0 0 0 4mm; vertical-align: middle; }
.ball { width: 9mm; height: 9mm; border-radius: 50%; color: #2a1a00;
        background: radial-gradient(circle at 35% 30%, #fff6d8 0%, #f5c556 38%, #c48a1e 78%, #7a520c 100%);
        box-shadow: 0 1mm 1.6mm rgba(0,0,0,.7), inset 0 -0.8mm 1.2mm rgba(0,0,0,.35);
        font-weight: 700; font-size: 12pt; text-align: center; line-height: 9mm; }
.ball.key { box-shadow: 0 0 0 1.1mm #7fd8ff, 0 1.6mm 2mm rgba(0,0,0,.75), inset 0 -0.8mm 1.2mm rgba(0,0,0,.35); }
.ball.strong { margin-right: 4mm; color: #3a0016;
        background: radial-gradient(circle at 35% 30%, #ffe1ea 0%, #ff7aa2 40%, #c93c68 80%, #7d1a3a 100%); }
.lotto small { color: #bdb3e0; }
.foot { text-align: center; color: #bdb3e0; margin-top: 1mm; font-size: 9.5pt; }
"""


def _html(r: Reading) -> str:
    name, symbol, element, traits, _ = r.sign
    born = gendered("[נולד|נולדה]", r.female)
    birthday = (f"עוד {r.days_to_birthday} ימים ליום ההולדת"
                if r.days_to_birthday else "מזל טוב! היום יום ההולדת")
    mazal_heb = (f"<br>במזלות העבריים: חודש {escape(r.hebrew_month)} — מזל {r.hebrew_mazal}"
                 if r.hebrew_mazal else "")
    if r.parasha:
        parasha = f"<b>{escape(r.parasha.name)}</b> — {escape(r.parasha.theme)}"
        if r.parasha.holiday:
            parasha += f"<br><small>(שבת הלידה חלה ב{escape(r.parasha.holiday)})</small>"
    else:
        parasha = "לא נמצאה פרשה"
    kabbalah = ""
    if r.has_kabbalah:
        full = (f"<br>גימטריה של {escape(r.name)} = <b>{r.full_gematria}</b>"
                if r.first_name != r.name else "")
        kabbalah = (f'<div class="sec"><h2>קבלה ומספרים</h2>'
                    f"גימטריה של {escape(r.first_name)} = <b>{r.first_gematria}</b>{full}<br>"
                    f"מספר השם <b>{r.name_number}</b>: {r.name_meaning}</div>")
    balls = "".join(
        f'<span class="ball{" key" if n == r.lotto_key else ""}">{n}</span>' for n in r.lotto
    )
    cards = "".join(
        f'<div class="card"><div class="pos">{c.position}</div>'
        f'<img src="tarot/{c.index:02d}.png"><p><b>{c.name}</b><br>{c.meaning}</p></div>'
        for c in r.cards
    )
    return f"""<!doctype html><html lang="he" dir="rtl"><head><meta charset="utf-8">
<style>{CSS}</style></head><body>
<h1>✦ מפת המזל ✦</h1>
<div class="capsule">{escape(r.name)} <span>{escape(r.son_of)}</span></div>
<div class="meta">גיל {r.age} · {birthday}<br>{born} ב{escape(r.hebrew_date)} · {r.dob.day}.{r.dob.month}.{r.dob.year}</div>
<div class="sec"><h2>{symbol} המזל והתחזית</h2>
מזל <b>{name}</b> — יסוד ה{element} · {traits}{mazal_heb}<br>{r.opening}<br>
<b>באהבה:</b> {r.love}<br><b>בעבודה:</b> {r.work}<br><b>באנרגיה:</b> {r.energy}<br>
יום המזל השבוע: יום {r.lucky_day}<br>
<b>ספירת המזל:</b> {r.sefira_name} (ספירה {r.sefira_number}) — {r.sefira_meaning}</div>
<div class="row">
<div class="sec"><h2>פרשת הלידה</h2>{parasha}</div>
{kabbalah}
</div>

<div class="sec"><h2>נומרולוגיה</h2>
נתיב החיים <b>{r.life_path}</b>: {r.life_path_meaning}<div class="calc">{r.life_path_calc}</div>
יום הלידה <b>{r.birthday_number}</b>: {r.birthday_meaning}<br>
שנה אישית <b>{r.personal_year}</b>: {PERSONAL_YEAR[r.personal_year]} ·
חודש אישי <b>{r.personal_month}</b>: {PERSONAL_MONTH[r.personal_month]}</div>
<div class="sec lotto"><h2>מספרי המזל ללוטו</h2>
<div class="balls">{balls}<span class="ball strong">{r.lotto_strong}</span></div>
<small>המספר הקבלי (מסומן): {lotto_factor(r)} → <b>{r.lotto_key}</b> · אין הבטחה לזכייה</small></div>
<div class="sec"><h2>פתיחה בקלפים</h2><div class="cards">{cards}</div>
<div class="foot">{FOOTER} · {r.today.day}.{r.today.month}.{r.today.year}</div></div>
</body></html>"""


def render_pdf(r: Reading) -> bytes:
    # Imported here so the bot still runs (without PDFs) where Pango is missing.
    from weasyprint import HTML

    return HTML(string=_html(r), base_url=str(ASSETS)).write_pdf()


def pdf_filename(r: Reading) -> str:
    return f"מפת המזל - {r.name}.pdf"
