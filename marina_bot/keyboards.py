from __future__ import annotations

import datetime as dt

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from marina_bot.database import Program


def main_menu_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="➕ Записать программу", callback_data="m:add"),
                InlineKeyboardButton(text="📋 Сегодня", callback_data="m:today"),
            ],
            [
                InlineKeyboardButton(text="📅 Архив по дням", callback_data="m:archive"),
                InlineKeyboardButton(text="💰 Итог дня", callback_data="m:summary"),
            ],
            [
                InlineKeyboardButton(text="📚 Справочник программ", callback_data="m:catalog"),
            ],
            [
                InlineKeyboardButton(text="👤 Мой профиль", callback_data="m:profile"),
            ],
        ]
    )


def back_main_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="« В меню", callback_data="m:main")]]
    )


def programs_kb(programs: list[Program]) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    for p in programs:
        label = f"{p.name} — {p.price_rub} ₽ / {p.duration_minutes} мин"
        if len(label) > 60:
            label = label[:57] + "…"
        rows.append([InlineKeyboardButton(text=label, callback_data=f"p:{p.id}")])
    rows.append([InlineKeyboardButton(text="« В меню", callback_data="m:main")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def archive_dates_kb(dates: list[dt.date]) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    for d in dates:
        rows.append(
            [
                InlineKeyboardButton(
                    text=d.strftime("%d.%m.%Y (%a)"),
                    callback_data=f"d:{d.isoformat()}",
                )
            ]
        )
    rows.append([InlineKeyboardButton(text="« В меню", callback_data="m:main")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def today_sessions_kb(session_ids: list[int]) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    for sid in session_ids:
        rows.append(
            [InlineKeyboardButton(text=f"🗑 Удалить #{sid}", callback_data=f"x:{sid}")]
        )
    rows.append([InlineKeyboardButton(text="« В меню", callback_data="m:main")])
    return InlineKeyboardMarkup(inline_keyboard=rows)
