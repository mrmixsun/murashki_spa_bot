from __future__ import annotations

import datetime as dt

from typing import Optional

from aiogram.types import User as TgUser
from zoneinfo import ZoneInfo

from marina_bot.database import BotUser, SessionRow


def fmt_money(rub: int) -> str:
    return f"{rub:,}".replace(",", " ") + " ₽"


def format_day_report(
    local_date: dt.date,
    rows: list[SessionRow],
    total_rub: int,
    total_min: int,
    tz: ZoneInfo,
    title: str | None = None,
) -> str:
    header = title or f"📆 {local_date.strftime('%d.%m.%Y')}"
    lines = [header, ""]
    if not rows:
        lines.append("Записей нет.")
        return "\n".join(lines)

    for r in rows:
        local_t = r.performed_at.astimezone(tz)
        t_s = local_t.strftime("%H:%M")
        note = f" ({r.note})" if r.note else ""
        lines.append(
            f"• {t_s} — {r.program_name} — {fmt_money(r.price_rub)} / {r.duration_minutes} мин{note}"
        )
    lines.append("")
    lines.append(f"Итого: {fmt_money(total_rub)}, {total_min} мин")
    return "\n".join(lines)


def format_user_profile(tg_user: TgUser, stored: Optional[BotUser] = None) -> str:
    un = f"@{tg_user.username}" if tg_user.username else "нет username"
    lines = [
        "Ваш профиль",
        f"Имя: {tg_user.full_name}",
        f"Username: {un}",
        f"Telegram user id: {tg_user.id}",
    ]
    if stored:
        lines.append(f"В базе с: {stored.first_seen_at.strftime('%d.%m.%Y %H:%M')} UTC")
    lines.append("")
    lines.append("Учёт сессий ведётся отдельно для каждого user id.")
    return "\n".join(lines)


def format_catalog(names_prices: list[tuple[str, int, int]]) -> str:
    lines = ["Справочник программ", ""]
    for name, price, dur in names_prices:
        lines.append(f"• {name} — {fmt_money(price)} / {dur} мин")
    lines.append("")
    lines.append(
        "Добавить: `/add_program Название цена_руб длительность_мин`\n"
        "Пример: `/add_program Антицеллюлит 4200 90`"
    )
    return "\n".join(lines)
