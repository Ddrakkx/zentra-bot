from dataclasses import dataclass
import logging
import os
from pathlib import Path
from dotenv import load_dotenv

log = logging.getLogger(__name__)
BASE_DIR = Path(__file__).resolve().parent


@dataclass(frozen=True)
class Config:
    bot_token: str
    admin_chat_ids: tuple[int, ...]
    admin_thread_id: int | None
    always_plural_reply: bool
    db_path: str


def _parse_chat_ids(raw: str) -> tuple[int, ...]:
    ids: list[int] = []
    for part in raw.split(","):
        s = part.strip()
        if s:
            ids.append(int(s))
    return tuple(ids)


def load_config() -> Config:
    load_dotenv(BASE_DIR / ".env")
    token = os.getenv("BOT_TOKEN", "").strip()
    if not token:
        raise RuntimeError("Не задан BOT_TOKEN в .env")

    raw_admins = os.getenv("ADMIN_CHAT_IDS", "").strip()
    admin_ids = _parse_chat_ids(raw_admins)
    if not admin_ids:
        log.warning("ADMIN_CHAT_IDS пока не задан — напишите боту /id в личку или в группу и добавьте ID в .env")

    raw_thread = os.getenv("ADMIN_THREAD_ID", "").strip()
    thread_id = int(raw_thread) if raw_thread else None

    always_plural = os.getenv("ALWAYS_PLURAL_REPLY", "false").strip().lower() in ("1", "true", "yes", "on")
    db_raw = os.getenv("DB_PATH", "leads.db").strip() or "leads.db"
    db_path = Path(db_raw)
    if not db_path.is_absolute():
        db_path = BASE_DIR / db_path

    return Config(
        bot_token=token,
        admin_chat_ids=admin_ids,
        admin_thread_id=thread_id,
        always_plural_reply=always_plural,
        db_path=str(db_path),
    )
