"""Render the sample map image shown on /start (assets/sample.png).

Usage, from the bot folder: python tools/render_sample.py
Needs WeasyPrint and Poppler's `pdftoppm`. Re-run after changing the PDF design.
"""

import subprocess
import sys
import tempfile
from datetime import date
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import os  # noqa: E402


os.environ.setdefault("BOT_TOKEN", "1:render-only")
os.environ.setdefault("ADMIN_ID", "0")

from infra.bot import SAMPLE  # noqa: E402
from infra.pdf import render_pdf  # noqa: E402
from infra.soul_map import make_reading  # noqa: E402


# A fixed day keeps the committed image stable.
reading = make_reading(SAMPLE.name, SAMPLE.mother, SAMPLE.dob, SAMPLE.female, date(2026, 12, 13))
with tempfile.TemporaryDirectory() as tmp:
    pdf = Path(tmp) / "sample.pdf"
    pdf.write_bytes(render_pdf(reading))
    subprocess.run(["pdftoppm", "-png", "-r", "110", "-singlefile", str(pdf),
                    str(ROOT / "assets" / "sample")], check=True)
print("wrote", ROOT / "assets" / "sample.png")
