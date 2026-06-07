from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv
import os


BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


@dataclass(frozen=True)
class Settings:
    bot_token: str
    database_path: Path
    allowed_user_ids: frozenset[int] | None
    scheduler_tick_seconds: int = 60
    min_interval_minutes: int = 3
    max_interval_minutes: int = 60
    max_filters_per_user: int = 20
    seen_orders_ttl_days: int = 30
    request_timeout_seconds: int = 30


def get_settings() -> Settings:
    token = os.getenv("BOT_TOKEN", "").strip()
    if not token:
        raise RuntimeError("BOT_TOKEN is not set. Create .env from .env.example.")

    database_path = Path(os.getenv("DATABASE_PATH", BASE_DIR / "kwork_bot.sqlite3"))
    if not database_path.is_absolute():
        database_path = BASE_DIR / database_path

    return Settings(
        bot_token=token,
        database_path=database_path,
        allowed_user_ids=_parse_allowed_user_ids(os.getenv("ALLOWED_USER_IDS", "")),
    )


def _parse_allowed_user_ids(value: str) -> frozenset[int] | None:
    raw_ids = [item.strip() for item in value.split(",") if item.strip()]
    if not raw_ids:
        return None

    try:
        return frozenset(int(item) for item in raw_ids)
    except ValueError as exc:
        raise RuntimeError("ALLOWED_USER_IDS must contain comma-separated Telegram numeric user IDs.") from exc
