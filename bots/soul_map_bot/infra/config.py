import os
from pathlib import Path

from dotenv import load_dotenv


ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
# On a server, point DATA_DIR at a persistent volume so paid orders survive restarts.
DATA_DIR = Path(os.getenv("DATA_DIR") or ROOT / "data")
DATA_DIR.mkdir(parents=True, exist_ok=True)


def env_int(name: str, default: int, minimum: int, maximum: int) -> int:
    value = os.getenv(name, str(default))
    try:
        parsed = int(value)
    except ValueError as exc:
        raise RuntimeError(f"{name} must be an integer") from exc
    if not minimum <= parsed <= maximum:
        raise RuntimeError(f"{name} must be between {minimum} and {maximum}")
    return parsed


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
TIME_ZONE = os.getenv("TIME_ZONE", "Asia/Jerusalem")
# Price of one full soul-map reading in Telegram Stars (XTR).
PRICE_STARS = env_int("PRICE_STARS", 2, 1, 25_000)
# FREE_MODE=true skips payment: everyone gets the full map for free.
FREE_MODE = os.getenv("FREE_MODE", "false").strip().lower() in {"1", "true", "yes", "on"}
