import sqlite3
from pathlib import Path


class LeadDB:
    """Хранит входящие заявки и выдаёт сквозной номер для карточки админа."""

    def __init__(self, path: str) -> None:
        self.path = path
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with self._conn() as c:
            c.execute(
                """
                CREATE TABLE IF NOT EXISTS leads (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    username TEXT,
                    full_name TEXT NOT NULL,
                    source TEXT,
                    niche TEXT NOT NULL,
                    service TEXT NOT NULL,
                    subtype TEXT NOT NULL,
                    branches TEXT NOT NULL,
                    business_link TEXT,
                    demo_24h TEXT NOT NULL,
                    extra_text TEXT,
                    media_kind TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
                """
            )

    def _conn(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path)

    def save_lead(
        self,
        *,
        user_id: int,
        username: str | None,
        full_name: str,
        source: str,
        niche: str,
        service: str,
        subtype: str,
        branches: str,
        business_link: str,
        demo_24h: str,
        extra_text: str,
        media_kind: str,
    ) -> int:
        with self._conn() as c:
            cur = c.execute(
                """
                INSERT INTO leads (
                    user_id, username, full_name, source, niche,
                    service, subtype, branches, business_link,
                    demo_24h, extra_text, media_kind
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    user_id,
                    username or "",
                    full_name,
                    source,
                    niche,
                    service,
                    subtype,
                    branches,
                    business_link,
                    demo_24h,
                    extra_text,
                    media_kind,
                ),
            )
            assert cur.lastrowid is not None
            return int(cur.lastrowid)
