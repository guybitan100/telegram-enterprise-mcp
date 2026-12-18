"""PDF version of a soul-map reading: two A4 pages of stacked, gold-framed boxes."""

from __future__ import annotations

from html import escape
from pathlib import Path

from .presentation import lotto_factor
from .soul_map import FOOTER, PERSONAL_MONTH, PERSONAL_YEAR, Reading, gematria, gendered


ASSETS = Path(__file__).resolve().parents[1] / "assets"

CSS = """
@font-face { font-family: 'Suez One'; src: url('fonts/SuezOne-Regular.ttf'); }
@font-face { font-family: 'Assistant'; src: url('fonts/Assistant-Variable.ttf'); }
@page { size: A4; margin: 9mm 0; background: #2a1d5c; }
* { box-sizing: border-box; }
body { margin: 0; padding: 0 14mm; direction: rtl; color: #f6f1ff; text-align: center;
       font-family: 'Assistant', 'DejaVu Sans', sans-serif; font-size: 13.7pt; line-height: 1.27; }
h1 { font-family: 'Suez One', serif; color: #f5c556; font-size: 25.2pt; margin: 0 0 2mm; font-weight: normal; }
.capsule { display: table; margin: 1.5mm auto 4mm; border: 1.5px solid #f5c556; border-radius: 12mm;
           background: #3a2a80; border-top-color: #ffe08a;
           box-shadow: 0 0 0 1.2mm #2a1d5c, 0 0 0 1.6mm #8a6a2a, 0 1.2mm 0 1.6mm #140e33;
           padding: 1.5mm 9mm 2mm; font-family: 'Suez One', serif; color: #f5c556; }
.capsule .nm { font-size: 29.4pt; line-height: 1.15; }
.capsule .of { color: #f6f1ff; font-size: 15.8pt; line-height: 1.2; }
.meta { color: #f6f1ff; font-weight: 700; font-size: 14.7pt; margin-bottom: 3.5mm; line-height: 1.4; }
.meta span { color: #f5c556; }
.box { background: #241a52; border: 1.5px solid #c9a24a; border-top-color: #ffe08a; border-radius: 4mm;
       box-shadow: 0 1mm 0 #140e33; padding: 2mm 6mm 2.5mm; margin-bottom: 2.5mm; page-break-inside: avoid; }
h2 { font-family: 'Suez One', serif; font-weight: normal; color: #f5c556; font-size: 16.8pt;
     margin: 0 0 1mm; }
.hero { position: relative; background: #33246e; border-width: 2px; padding: 3mm 6mm 3.5mm; }
.hero .lbl { color: #d8cdf5; font-size: 12.6pt; }
.hero .sign { font-family: 'Suez One', serif; color: #f5c556; font-size: 42pt; line-height: 1.1;
              box-shadow: none; }
.hero .traits { font-weight: 700; font-size: 15.8pt; }
.hero .heb { color: #d8cdf5; font-size: 12.6pt; }
.hero .sym { position: absolute; left: 7mm; top: 9mm; width: 20mm; height: 20mm; border-radius: 50%;
             border: 1.5px solid #c9a24a; box-shadow: 0 0 0 1.5mm #33246e, 0 0 0 2.2mm #8a6a2a;
             color: #f5c556; font-size: 27.3pt; line-height: 20mm; }
.strip { background: #3d2468; border: 1.5px solid #c9a24a; border-radius: 3mm; padding: 1.5mm 4mm;
         margin-bottom: 3mm; font-family: 'Suez One', serif; color: #f5c556; font-size: 15.8pt; }
.strip i { font-style: normal; color: #f6f1ff; margin: 0 3mm; }
b { color: #f5c556; }
.tip { background: #4a2a6e; border-color: #e8b84e; }
.brk { page-break-before: always; height: 0; }
.cards { margin-top: 1mm; }
.card { display: inline-block; vertical-align: top; width: 30%; margin: 0 1.5mm; }
.card .pos { color: #ff9ab8; font-weight: 700; }
.card img { width: 54%; border-radius: 3mm; }
.card p { margin: 1mm 0 0; font-size: 12.1pt; line-height: 1.3; }
.calc { direction: ltr; unicode-bidi: bidi-override; color: #d8cdf5; font-size: 11.6pt; }
.balls { display: inline-flex; gap: 3mm; margin: 1mm 0 2mm; }
.ball { position: relative; width: 11mm; height: 11mm; border-radius: 50%; color: #2a1a00;
        background: #f5c556; box-shadow: 0 0.9mm 0 #a87a1e, 0 1.6mm 0 #4a360c;
        font-weight: 700; font-size: 15.8pt; line-height: 11mm; }
.ball::before { content: ""; position: absolute; top: 1.3mm; left: 2.2mm; width: 3.6mm; height: 2.1mm;
        border-radius: 50%; background: #fff3c4; }
.ball.key { box-shadow: 0 0 0 1.1mm #7fd8ff, 0 2mm 0 #4a360c; }
.ball.strong { margin-right: 4mm; color: #3a0016; background: #ff7aa2;
        box-shadow: 0 0.9mm 0 #b8456a, 0 1.6mm 0 #5a1530; }
.ball.strong::before { background: #ffd6e2; }
small { color: #d8cdf5; font-size: 12.1pt; }
.foot { color: #d8cdf5; margin-top: 2mm; font-size: 11.6pt; }
"""


def _box(title: str, body: str, cls: str = "") -> str:
    return f'<div class="box {cls}"><h2>{title}</h2>{body}</div>'


def _html(r: Reading, pad1: float = 0, pad2: float = 0) -> str:
    name, symbol, element, traits, _ = r.sign
    born = gendered("[נולד|נולדה]", r.female)
    birthday = (f"עוד {r.days_to_birthday} ימים ליום ההולדת"
                if r.days_to_birthday else "מזל טוב! היום יום ההולדת")
    mazal_heb = (f'<div class="heb">במזלות העבריים: חודש {escape(r.hebrew_month)}, מזל {r.hebrew_mazal}</div>'
                 if r.hebrew_mazal else "")
    if r.parasha:
        parasha = f"<b>{escape(r.parasha.name)}</b><br>{escape(r.parasha.theme)}"
        if r.parasha.holiday:
            parasha += (f"<br><small>(שבת הלידה חלה ב{escape(r.parasha.holiday)}, "
                        "ולכן זו הפרשה של השבת שאחריה)</small>")
    else:
        parasha = "לא נמצאה פרשה"
    letter = f" · אות המזל בספר יצירה: <b>{r.sign_letter}</b>" if r.sign_letter else ""
    kabbalah = ""
    if r.has_kabbalah:
        full = (f"<br>גימטריה של {escape(r.name)} = <b>{r.full_gematria}</b>"
                if r.first_name != r.name else "")
        kabbalah = _box("קבלה ומספרים",
                        f"גימטריה של {escape(r.first_name)} = <b>{r.first_gematria}</b>{full}<br>"
                        f"מספר השם <b>{r.name_number}</b>: {r.name_meaning}")
    balls = "".join(
        f'<span class="ball{" key" if n == r.lotto_key else ""}">{n}</span>' for n in r.lotto
    )
    cards = "".join(
        f'<div class="card"><div class="pos">{c.position}</div>'
        f'<img src="tarot/{c.index:02d}.png"><p><b>{c.name}</b> ({c.numeral})<br>{c.meaning}</p></div>'
        for c in r.cards
    )
    return f"""<!doctype html><html lang="he" dir="rtl"><head><meta charset="utf-8">
<style>{CSS}</style></head><body>
<div class="pg" style="padding-top: {pad1}mm">
<h1>✦ מפת המזל ✦</h1>
<div class="capsule"><div class="nm">{escape(r.name)}</div><div class="of">{escape(r.son_of)}</div></div>
<div class="meta">{born} ב{escape(r.hebrew_date)} · {r.dob.day}.{r.dob.month}.{r.dob.year}<br>
<span>גיל {r.age} · {birthday}</span></div>
<div class="box hero"><div class="sym">{symbol}\ufe0e</div>
<div class="lbl">המזל שלך</div><div class="sign">{name}</div>
<div class="traits">{traits}</div><div class="heb">יסוד ה{element}</div>{mazal_heb}</div>
<div class="strip">מספר המזל: {r.sefira_number}<i>•</i>ספירה: {r.sefira_name}</div>
{_box("ספירת המזל", f"<b>{r.sefira_name}</b> (ספירה {r.sefira_number}): {r.sefira_meaning}"
                     f"<br><small>מזל {r.sefira_mazal}, גימטריה {gematria(r.sefira_mazal)}{letter}</small>")}
{_box("התחזית שלך", r.opening)}
{_box("אהבה וזוגיות", r.love)}
{_box("עבודה וקריירה", r.work)}
{_box("אנרגיה", r.energy)}
{_box("פרשת הלידה", parasha)}
</div>

<div class="brk"></div><div class="pg" style="padding-top: {pad2}mm">
{kabbalah}
{_box("נומרולוגיה",
      f'נתיב החיים <b>{r.life_path}</b>: {r.life_path_meaning}<div class="calc">{r.life_path_calc}</div>'
      f"יום הלידה <b>{r.birthday_number}</b>: {r.birthday_meaning}<br>"
      f"שנה אישית <b>{r.personal_year}</b>: {PERSONAL_YEAR[r.personal_year]}<br>"
      f"חודש אישי <b>{r.personal_month}</b>: {PERSONAL_MONTH[r.personal_month]}")}
{_box("פתיחה בקלפים", f'<div class="cards">{cards}</div>')}
{_box("מספרי המזל ללוטו",
      f'<div class="balls">{balls}<span class="ball strong">{r.lotto_strong}</span></div><br>'
      f"מספר חזק (בוורוד): <b>{r.lotto_strong}</b><br>"
      f"<small>המספר הקבלי (מסומן): {lotto_factor(r)} → <b>{r.lotto_key}</b>, והוא גם הפקטור של ההגרלה<br>"
      "6 מספרים מ־1 עד 37 ומספר חזק מ־1 עד 7, לפי טופס הלוטו של מפעל הפיס. "
      "המספרים מתחלפים כל יום. אין בהם הבטחה לזכייה.</small>")}
<div class="box tip"><h2>יום המזל השבוע</h2>יום <b>{r.lucky_day}</b></div>
<div class="foot">{FOOTER} · {r.today.day}.{r.today.month}.{r.today.year}</div>
</div>
</body></html>"""


PAGE_HEIGHT_MM = 279  # A4 minus the 9 mm top and bottom page margins
PX_PER_MM = 96 / 25.4


def _content_heights(document) -> list[float]:
    """Height in mm of the laid-out content on each page."""
    heights = []
    for page in document.pages:
        top = page._page_box.margin_top
        bottom = top
        for box in page._page_box.descendants():
            if getattr(box, "element_tag", None) == "div" and box.height:
                bottom = max(bottom, box.position_y + box.margin_height())
        heights.append((bottom - top) / PX_PER_MM)
    return heights


def render_pdf(r: Reading) -> bytes:
    # Imported here so the bot still runs (without PDFs) where Pango is missing.
    from weasyprint import HTML

    # Lay out once to measure each page, then pad so every page is vertically centered.
    first = HTML(string=_html(r), base_url=str(ASSETS)).render()
    pads = [max(0.0, (PAGE_HEIGHT_MM - h) / 2 - 1) for h in _content_heights(first)]
    pads += [0.0, 0.0]
    return HTML(string=_html(r, pads[0], pads[1]), base_url=str(ASSETS)).write_pdf()


def pdf_filename(r: Reading) -> str:
    return f"מפת המזל - {r.name}.pdf"
