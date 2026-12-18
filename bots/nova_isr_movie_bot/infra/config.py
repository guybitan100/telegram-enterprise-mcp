import os
from pathlib import Path

from dotenv import load_dotenv


ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
DATA_DIR.mkdir(exist_ok=True)
FILM_DIR = ROOT / "mp4" / "nova_isr"
CATALOG_FILE = ROOT / "catalog.json"
load_dotenv(ROOT / ".env")


def env_int(name: str, default: int, minimum: int, maximum: int) -> int:
    value = os.getenv(name, str(default))
    try:
        parsed = int(value)
    except ValueError as exc:
        raise RuntimeError(f"{name} must be an integer") from exc
    if not minimum <= parsed <= maximum:
        raise RuntimeError(f"{name} must be between {minimum} and {maximum}")
    return parsed


def env_bool(name: str, default: bool) -> bool:
    value = os.getenv(name, "true" if default else "false").strip().lower()
    if value in {"1", "true", "yes", "on"}:
        return True
    if value in {"0", "false", "no", "off"}:
        return False
    raise RuntimeError(f"{name} must be true or false")


BOT_TOKEN = os.getenv("BOT_TOKEN")
if not BOT_TOKEN:
    raise RuntimeError("BOT_TOKEN is required in .env")

try:
    ADMIN_ID = int(os.environ["ADMIN_ID"])
except (KeyError, ValueError) as exc:
    raise RuntimeError("ADMIN_ID must be a numeric Telegram user ID") from exc

BOT_USERNAME = os.getenv("BOT_USERNAME", "").lstrip("@")
SUPPORT_HANDLE = os.getenv("SUPPORT_HANDLE", "guybit5").lstrip("@")
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
# Default price of one film in Telegram Stars (XTR); a catalog entry may override it.
PRICE_STARS = env_int("PRICE_STARS", 150, 1, 25_000)
PREVIEW_SECONDS = env_int("PREVIEW_SECONDS", 60, 5, 180)
TRAILER_MAX_HEIGHT = env_int("TRAILER_MAX_HEIGHT", 720, 240, 1080)
# The cloud Bot API accepts bot uploads up to 50 MB.
MAX_UPLOAD_BYTES = env_int("MAX_UPLOAD_MIB", 49, 1, 50) * 1024 * 1024
PROTECT_PURCHASES = env_bool("PROTECT_PURCHASES", True)
