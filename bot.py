import asyncio
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
import sys
from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage

from config import load_config
from db import LeadDB
from handlers import router

BASE_DIR = Path(__file__).resolve().parent


def setup_logging() -> None:
    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    root.handlers.clear()

    file_h = RotatingFileHandler(
        BASE_DIR / "bot.log",
        maxBytes=1024 * 1024,
        backupCount=2,
        encoding="utf-8",
    )
    file_h.setFormatter(fmt)
    root.addHandler(file_h)

    if sys.stdout is not None:
        stream_h = logging.StreamHandler(sys.stdout)
        stream_h.setFormatter(fmt)
        root.addHandler(stream_h)


async def main() -> None:
    setup_logging()
    cfg = load_config()
    db = LeadDB(cfg.db_path)

    bot = Bot(token=cfg.bot_token)
    dp = Dispatcher(storage=MemoryStorage())
    dp["cfg"] = cfg
    dp["db"] = db
    dp.include_router(router)

    await bot.delete_webhook(drop_pending_updates=True)
    logging.info("Zentra intake bot started (admins=%s)", cfg.admin_chat_ids)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
