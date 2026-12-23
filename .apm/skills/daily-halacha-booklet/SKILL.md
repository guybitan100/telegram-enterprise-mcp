---
name: daily-halacha-booklet
description: Build the weekly "לימוד תורה יומי" booklet (formerly "הלכה יומית"): one vocalised Hebrew A5 PDF of seven days, Sunday to Shabbat, with Mishnah, Gemara, Zohar, halacha, parasha and review in a continuous daily order, Hebrew and Gregorian dates, clickable contents and a sources page. Use when asked for לימוד תורה יומי, הלכה יומית, a booklet for the week, or a single day.
---

# Workflow

A vocalised Hebrew daily-learning booklet. The user approved this format on
23.12.2026 after comparing it with a printed "ותן חלקנו" booklet. Mishnah and
halacha continue from day to day. All commentary is original: never copy
text, the name or the logo of "ותן חלקנו".

All paths below are relative to this skill directory
(`.apm/skills/daily-halacha-booklet/`): `scripts/` (planner, renderer, logo),
`days/` (one finished text per day). Generated PDFs go to an output
directory outside the repository; never commit them.

1. **Scope.** The user asks once a week. Deliver one PDF of seven days,
   Sunday to Shabbat, including days already written. "This week and next
   week" means two PDFs. Write only the days missing from `days/`; reuse
   finished texts and never rewrite them.
2. **Plan the dates.** `python3 scripts/plan2.py` prints checkpoints. For
   exact days, from `scripts/`: `import plan2; rows, _ = plan2.build()`; each
   row is `(date, mishnah, halacha topic, halacha reference, se'ifim count)`.
3. **Choose the other sections.** Gemara: aggadah in daf order, about half a
   daf a day, from the position in the state table. Zohar: the weekly parasha
   or a passage tied to the day, not one used in the previous week. Parasha:
   one or two verses with Rashi.
4. **Fetch every source; never quote from memory.** The shell has no
   internet; use a browser or web-fetch tool.
   - `https://www.sefaria.org/api/bulktext/REF|REF?useTextFamily=0` for
     Mishnah, `Bartenura_on_Mishnah_...`, Gemara, Rashi,
     `Shulchan_Arukh,_Orach_Chayim.4.1-8`, `Mishnah_Berurah.4.1-17`
     (numbers are ס״ק).
   - Zohar by folio: `https://he.wikisource.org/wiki/זהר_חלק_<א/ב/ג>_<דף>_<א/ב>`.
5. **Write one UTF-8 text file per day** as `days/YYYY-MM-DD.txt` in the
   markup below; earlier days serve as the model. Edit Hebrew with Python or
   the Edit tool, never `sed` character classes, which break Hebrew bytes.
6. **Render.**
   - Week: `python3 scripts/render2.py --week 2027-01-10 days OUTDIR`
   - One day: `python3 scripts/render2.py days/DAY.txt OUTDIR`
   Requires Playwright with Chrome and the Cardo and Open Sans fonts. The
   renderer lists missing days. `min free mm` must be zero or more, with no
   `OVERFLOW`. Look at the rendered pages before going on.
7. **QA by a separate agent, always, before delivery:** nikud word by word,
   every quote and ס״ק against the online source, halacha, dates, links and
   layout. Apply the fixes and render again.
8. **Deliver** the weekly PDF with a short Hebrew message. Then update the
   state table below, keep the new texts in `days/`, rebuild the yearly plan
   (step 10), publish (step 9), and report what changed in this skill. Do not commit or push
   unless the user asks.
9. **Publish to the "דף יומי" Telegram channel, only after the user
   approves.** The bot is @DailyHalachaBot; its token is the GitHub secret
   `DAILYHALACHABOT` and never leaves GitHub. Copy the QA-passed PDF into
   `booklets/` at the repository root, commit and push it (with the user's
   approval), then have the user run the **Publish halacha booklet** workflow
   (Actions → Run workflow) with the file name and a short Hebrew caption,
   for example "לימוד תורה יומי – שבוע פרשת בא, 10.1–16.1.2027". Run it
   first with "send" unchecked: the dry run shows chat, file name, size and
   caption. Check "send" only after an explicit yes for that post; never post
   automatically or reuse an earlier approval. The channel is the repository
   variable `DAILY_HALACHA_CHAT_ID` (prefer its numeric ID), and the bot must
   be a channel admin allowed to post. Report the returned `message_id`; on
   a transport error the outcome is unknown, so check the channel before
   sending again. Locally, the MCP tool `publish_document` does the same with
   a token in the ignored `.env`.
10. **Yearly plan.** `python3 scripts/build_plan2.py OUT.pdf` makes the yearly
   plan PDF: logo cover, a clickable list of all 56 weeks, and a "מוכן" mark on
   every week whose days are all in `days/`. Rebuild it after each new week.

## State

Update this table and `days/` after every batch.

| Week (Sunday to Shabbat) | Parasha | Days written | State |
|---|---|---|---|
| 20.12 – 26.12.2026 | ויחי | 24, 25, 26.12 | series began Thursday 24.12, so only 3 days |
| 27.12.2026 – 2.1.2027 | שמות | all 7 | complete |
| 3.1 – 9.1.2027 | וארא | all 7 | complete |

- **Next week to write: 10.1 – 16.1.2027 (בא).** It opens with Berakhot
  6:4–5 and Orach Chayim 8:17 – 9:3.
- Gemara aggadah reached Berakhot 12a.
- Zohar passages used in the last week: II 22b, 25a (three passages), 88a,
  88b, III 175a.

## Learning plan

Range 24.12.2026 to 15.1.2028:

1. Two mishnayot a day: Berakhot, then Seder Moed.
2. Four se'ifim a day of Shulchan Arukh Orach Chayim; festival laws before
   each festival.
3. Siman 3 is condensed into one day out of delicacy.

## Structure

1. **Name.** The weekly PDF is "לימוד תורה יומי שבוע פרשת <שם הפרשה>", for
   example "לימוד תורה יומי שבוע פרשת וארא" (chosen by the user on
   23.12.2026), on its cover, in its title and in its file name. No quotation
   marks in file names. The logo and the daily footer read "לימוד תורה יומי".
2. **Day.** Cover (the user's round logo "לימוד תורה יומי, מבית אור לנשמה"
   from `scripts/logo.png`, already cut to the circle with a transparent
   background and used automatically; dates, parasha, clickable contents,
   dedication line), prayer before learning (Berakhot 28b), משנה, גמרא, זוהר,
   הלכה, פרשה, חזרה (five questions, answers, action, tomorrow's portion,
   disclaimer), מקורות (clickable links).
3. **Week.** Week cover with a clickable list of the seven days, the prayer
   once, then each day with its own cover, contents and sources. Every footer
   links back to the day and to the week.
4. **Hidden signature.** The user asked for the logo hidden on every page.
   `render2.py` places it behind each page at about 1% strength: invisible in
   reading, visible when contrast is raised. Keep it on every PDF.

## Markup

```
@date= @parasha= @slug= @mishna= @halacha= @tomorrow=     optional: @dedication=
#section|source|title|line for the contents
>[[caption]]source text      source box on the right
<commentary beside the box    [[תרגום]] = small heading; must directly follow the > line
=subheading   1. question   ~small text   !box title|text   **bold**   {1} note number
%1. note|2. note              "מקורות והערות" at the end of a section
&label|url                    one link on the closing sources page
```

Cantillation is stripped, nikud stays, and the Divine Name becomes ה׳.
Footer, side tabs and notes stay without nikud.

## Rules learned from QA

### Sources and attribution

1. Attribute precisely: Bartenura, Rashi, Shulchan Arukh, Rema, Mishnah
   Berurah with ס״ק. Never put the author's idea or question in a source's
   mouth.
2. Mark every cut with "...", also at the end of a quote that continues.
3. Nikud added to Zohar and Shulchan Arukh is ours: say so in the notes.
4. Sources page: one reference per link, and one link for every text cited in
   the notes.

### Halacha

1. When a mishnah differs from practice, add the practical halacha with a
   source. Where customs differ, say so and end with "בשאלה למעשה יש לפנות
   לרב".
2. In a doubt, give the Mishnah Berurah's own leaning.
3. Travel prayer: one who can stand stands for the whole Amidah.
4. Sensitive mishnayot: brief and dignified, with the practical halacha.
5. Friday: remind to check candle-lighting time and print the Shabbat
   booklet. Shabbat action: nothing involving writing, a phone or fire. No
   Torah study before birkot haTorah.

### Nikud

1. Participles take הַמְ without dagesh (הַמְנַקֶּה, הַמְבָרֵךְ); construct
   forms: בִּמְקוֹם, שְׁלֹשׁ הַבְּרָכוֹת.
2. Aramaic: שְׁלִים, עֲצִיב, פְּגִים; vav before chataf patach takes patach.
3. מַה with dagesh before most letters, מֶה before עָ/חָ/הָ, מָה before א, ר
   and the definite article. Keep one form throughout the booklet.

### Layout

1. Body text at least 12 pt; if a day runs long, cut words, not font size.

## Open choices

Sephardi rulings beside Shulchan Arukh, Rema and Mishnah Berurah.
