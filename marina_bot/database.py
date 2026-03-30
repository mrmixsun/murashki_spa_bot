from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from pathlib import Path
import aiosqlite

SCHEMA = """
CREATE TABLE IF NOT EXISTS programs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    price_rub INTEGER NOT NULL,
    duration_minutes INTEGER NOT NULL,
    sort_order INTEGER NOT NULL DEFAULT 0,
    is_active INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    program_id INTEGER NOT NULL,
    performed_at TEXT NOT NULL,
    note TEXT,
    FOREIGN KEY (program_id) REFERENCES programs(id)
);

CREATE INDEX IF NOT EXISTS idx_sessions_user_time ON sessions(user_id, performed_at);

CREATE TABLE IF NOT EXISTS bot_users (
    telegram_id INTEGER PRIMARY KEY,
    username TEXT,
    display_name TEXT,
    first_seen_at TEXT NOT NULL,
    last_seen_at TEXT NOT NULL
);
"""


@dataclass(frozen=True)
class BotUser:
    telegram_id: int
    username: str | None
    display_name: str | None
    first_seen_at: dt.datetime
    last_seen_at: dt.datetime


@dataclass(frozen=True)
class Program:
    id: int
    name: str
    price_rub: int
    duration_minutes: int
    sort_order: int
    is_active: bool


@dataclass(frozen=True)
class SessionRow:
    id: int
    user_id: int
    program_id: int
    performed_at: dt.datetime
    note: str | None
    program_name: str
    price_rub: int
    duration_minutes: int


def _parse_dt(s: str) -> dt.datetime:
    return dt.datetime.fromisoformat(s)


class Database:
    def __init__(self, path: Path) -> None:
        self._path = path

    async def init(self) -> None:
        async with aiosqlite.connect(self._path) as db:
            db.row_factory = aiosqlite.Row
            await db.execute("PRAGMA foreign_keys = ON")
            await db.executescript(SCHEMA)
            await db.commit()
            await self._seed_if_empty(db)

    async def _seed_if_empty(self, db: aiosqlite.Connection) -> None:
        cur = await db.execute("SELECT COUNT(*) FROM programs")
        row = await cur.fetchone()
        if row and row[0] == 0:
            # Справочник СПА (пустая БД). Длительность в минутах.
            samples = [
                ("Массаж 30", 600, 30, 10),
                ("Массаж 45", 800, 45, 20),
                ("Массаж 60", 920, 60, 30),
                ("Массаж 90", 1260, 90, 40),
                ("Симфония", 1050, 90, 50),
                ("Любовь", 1320, 90, 60),
                ("Вечность", 1500, 90, 70),
                ("Здоровье", 1770, 90, 80),
                ("Восстановление", 1920, 90, 90),
                ("Страсть", 2190, 150, 100),
                ("Горгона стандарт", 1320, 90, 110),
                ("Горгона премиум", 1710, 90, 120),
                ("Горгона люкс", 2040, 90, 130),
                ("Парафин", 100, 30, 140),
            ]
            await db.executemany(
                "INSERT INTO programs (name, price_rub, duration_minutes, sort_order) VALUES (?, ?, ?, ?)",
                samples,
            )
            await db.commit()

    async def list_programs(self, active_only: bool = True) -> list[Program]:
        q = "SELECT id, name, price_rub, duration_minutes, sort_order, is_active FROM programs"
        if active_only:
            q += " WHERE is_active = 1"
        q += " ORDER BY sort_order ASC, name ASC"
        async with aiosqlite.connect(self._path) as db:
            db.row_factory = aiosqlite.Row
            await db.execute("PRAGMA foreign_keys = ON")
            cur = await db.execute(q)
            rows = await cur.fetchall()
        return [
            Program(
                id=r["id"],
                name=r["name"],
                price_rub=r["price_rub"],
                duration_minutes=r["duration_minutes"],
                sort_order=r["sort_order"],
                is_active=bool(r["is_active"]),
            )
            for r in rows
        ]

    async def add_program(
        self,
        name: str,
        price_rub: int,
        duration_minutes: int,
        sort_order: int = 0,
    ) -> int:
        async with aiosqlite.connect(self._path) as db:
            await db.execute("PRAGMA foreign_keys = ON")
            cur = await db.execute(
                "INSERT INTO programs (name, price_rub, duration_minutes, sort_order) VALUES (?, ?, ?, ?)",
                (name.strip(), price_rub, duration_minutes, sort_order),
            )
            await db.commit()
            return int(cur.lastrowid)

    async def add_session(
        self,
        user_id: int,
        program_id: int,
        performed_at: dt.datetime,
        note: str | None = None,
    ) -> int:
        ts = performed_at.isoformat(timespec="seconds")
        async with aiosqlite.connect(self._path) as db:
            await db.execute("PRAGMA foreign_keys = ON")
            cur = await db.execute(
                "INSERT INTO sessions (user_id, program_id, performed_at, note) VALUES (?, ?, ?, ?)",
                (user_id, program_id, ts, note),
            )
            await db.commit()
            return int(cur.lastrowid)

    async def delete_session(self, session_id: int, user_id: int) -> bool:
        async with aiosqlite.connect(self._path) as db:
            await db.execute("PRAGMA foreign_keys = ON")
            cur = await db.execute(
                "DELETE FROM sessions WHERE id = ? AND user_id = ?",
                (session_id, user_id),
            )
            await db.commit()
            return cur.rowcount > 0

    async def sessions_for_local_date(
        self,
        user_id: int,
        local_date: dt.date,
        tz: dt.tzinfo,
    ) -> tuple[list[SessionRow], int, int]:
        start = dt.datetime.combine(local_date, dt.time.min, tzinfo=tz)
        end = start + dt.timedelta(days=1)
        start_utc = start.astimezone(dt.timezone.utc)
        end_utc = end.astimezone(dt.timezone.utc)
        q = """
        SELECT s.id, s.user_id, s.program_id, s.performed_at, s.note,
               p.name AS program_name, p.price_rub, p.duration_minutes
        FROM sessions s
        JOIN programs p ON p.id = s.program_id
        WHERE s.user_id = ? AND s.performed_at >= ? AND s.performed_at < ?
        ORDER BY s.performed_at ASC
        """
        async with aiosqlite.connect(self._path) as db:
            db.row_factory = aiosqlite.Row
            await db.execute("PRAGMA foreign_keys = ON")
            cur = await db.execute(
                q,
                (user_id, start_utc.isoformat(timespec="seconds"), end_utc.isoformat(timespec="seconds")),
            )
            rows = await cur.fetchall()

        out: list[SessionRow] = []
        total_rub = 0
        total_min = 0
        for r in rows:
            raw = r["performed_at"]
            if isinstance(raw, str):
                pdt = _parse_dt(raw)
            else:
                pdt = _parse_dt(str(raw))
            if pdt.tzinfo is None:
                pdt = pdt.replace(tzinfo=dt.timezone.utc)
            out.append(
                SessionRow(
                    id=r["id"],
                    user_id=r["user_id"],
                    program_id=r["program_id"],
                    performed_at=pdt,
                    note=r["note"],
                    program_name=r["program_name"],
                    price_rub=r["price_rub"],
                    duration_minutes=r["duration_minutes"],
                )
            )
            total_rub += r["price_rub"]
            total_min += r["duration_minutes"]
        return out, total_rub, total_min

    async def upsert_bot_user(
        self,
        telegram_id: int,
        username: str | None,
        display_name: str | None,
    ) -> None:
        now = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
        async with aiosqlite.connect(self._path) as db:
            await db.execute("PRAGMA foreign_keys = ON")
            await db.execute(
                """
                INSERT INTO bot_users (telegram_id, username, display_name, first_seen_at, last_seen_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(telegram_id) DO UPDATE SET
                    username = excluded.username,
                    display_name = excluded.display_name,
                    last_seen_at = excluded.last_seen_at
                """,
                (telegram_id, username, display_name, now, now),
            )
            await db.commit()

    async def get_bot_user(self, telegram_id: int) -> BotUser | None:
        async with aiosqlite.connect(self._path) as db:
            db.row_factory = aiosqlite.Row
            await db.execute("PRAGMA foreign_keys = ON")
            cur = await db.execute(
                "SELECT telegram_id, username, display_name, first_seen_at, last_seen_at "
                "FROM bot_users WHERE telegram_id = ?",
                (telegram_id,),
            )
            row = await cur.fetchone()
        if not row:
            return None
        return BotUser(
            telegram_id=row["telegram_id"],
            username=row["username"],
            display_name=row["display_name"],
            first_seen_at=_parse_dt(row["first_seen_at"]),
            last_seen_at=_parse_dt(row["last_seen_at"]),
        )

    async def list_bot_user_telegram_ids(self) -> list[int]:
        async with aiosqlite.connect(self._path) as db:
            await db.execute("PRAGMA foreign_keys = ON")
            cur = await db.execute(
                "SELECT telegram_id FROM bot_users ORDER BY telegram_id ASC"
            )
            rows = await cur.fetchall()
        return [int(r[0]) for r in rows]
