from __future__ import annotations

import datetime as dt
from zoneinfo import ZoneInfo

from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.types import CallbackQuery, Message

from marina_bot.database import Database
from marina_bot.formatting import format_catalog, format_day_report, format_user_profile
from marina_bot.keyboards import (
    archive_dates_kb,
    back_main_kb,
    main_menu_kb,
    programs_kb,
    today_sessions_kb,
)

router = Router(name="main")


def _parse_add_program(text: str) -> tuple[str, int, int] | None:
    parts = text.split()
    if len(parts) < 4:
        return None
    try:
        duration = int(parts[-1])
        price = int(parts[-2])
    except ValueError:
        return None
    name = " ".join(parts[1:-2]).strip()
    if not name:
        return None
    return name, price, duration


@router.message(CommandStart())
async def cmd_start(message: Message, db: Database) -> None:
    u = message.from_user
    bu = await db.get_bot_user(u.id) if u else None
    profile = format_user_profile(u, bu) if u else ""
    await message.answer(
        "Привет! Я учёт программ за день.\n"
        "Каждый пользователь видит только свои записи и свои суммы.\n\n"
        f"{profile}\n"
        "Выберите действие или команды:\n"
        "/add_program — добавить программу в общий справочник\n"
        "/whoami — ваш профиль",
        reply_markup=main_menu_kb(),
    )


@router.message(Command("whoami"))
async def cmd_whoami(message: Message, db: Database) -> None:
    u = message.from_user
    if not u:
        return
    bu = await db.get_bot_user(u.id)
    await message.answer(format_user_profile(u, bu), reply_markup=main_menu_kb())


@router.message(Command("add_program"))
async def cmd_add_program(message: Message, db: Database) -> None:
    text = message.text or ""
    parsed = _parse_add_program(text)
    if not parsed:
        await message.answer(
            "Формат: /add_program Название цена_руб длительность_мин\n"
            "Пример: /add_program Антицеллюлитный 4200 90"
        )
        return
    name, price, duration = parsed
    pid = await db.add_program(name, price, duration)
    await message.answer(f"Добавлена программа «{name}» (id={pid}).")


@router.callback_query(F.data == "m:main")
async def cb_main(callback: CallbackQuery) -> None:
    await callback.answer()
    await callback.message.edit_text(
        "Главное меню — выберите действие:",
        reply_markup=main_menu_kb(),
    )


@router.callback_query(F.data == "m:add")
async def cb_add(callback: CallbackQuery, db: Database) -> None:
    await callback.answer()
    programs = await db.list_programs()
    if not programs:
        await callback.message.edit_text(
            "Справочник пуст. Добавьте программу командой /add_program",
            reply_markup=back_main_kb(),
        )
        return
    await callback.message.edit_text(
        "Выберите программу (запись с текущим временем):",
        reply_markup=programs_kb(programs),
    )


@router.callback_query(F.data.startswith("p:"))
async def cb_pick_program(callback: CallbackQuery, db: Database, tz: ZoneInfo) -> None:
    await callback.answer()
    try:
        program_id = int(callback.data.split(":", 1)[1])
    except (ValueError, IndexError):
        await callback.answer("Ошибка", show_alert=True)
        return
    uid = callback.from_user.id
    now_local = dt.datetime.now(tz)
    now_utc = now_local.astimezone(dt.timezone.utc)
    sid = await db.add_session(uid, program_id, now_utc)
    programs = {p.id: p for p in await db.list_programs(active_only=False)}
    p = programs.get(program_id)
    name = p.name if p else str(program_id)
    await callback.message.edit_text(
        f"Записано: «{name}» (#{sid}).\nВыберите ещё или вернитесь в меню:",
        reply_markup=programs_kb(await db.list_programs()),
    )


@router.callback_query(F.data == "m:today")
async def cb_today(callback: CallbackQuery, db: Database, tz: ZoneInfo) -> None:
    await callback.answer()
    uid = callback.from_user.id
    today = dt.datetime.now(tz).date()
    rows, total_rub, total_min = await db.sessions_for_local_date(uid, today, tz)
    text = format_day_report(today, rows, total_rub, total_min, tz, title="Сегодня")
    kb = today_sessions_kb([r.id for r in rows]) if rows else back_main_kb()
    await callback.message.edit_text(text, reply_markup=kb)


@router.callback_query(F.data == "m:summary")
async def cb_summary(callback: CallbackQuery, db: Database, tz: ZoneInfo) -> None:
    await callback.answer()
    uid = callback.from_user.id
    today = dt.datetime.now(tz).date()
    rows, total_rub, total_min = await db.sessions_for_local_date(uid, today, tz)
    text = format_day_report(
        today, rows, total_rub, total_min, tz, title="Итог за сегодня"
    )
    await callback.message.edit_text(text, reply_markup=back_main_kb())


@router.callback_query(F.data == "m:archive")
async def cb_archive(callback: CallbackQuery, tz: ZoneInfo) -> None:
    await callback.answer()
    today = dt.datetime.now(tz).date()
    dates = [today - dt.timedelta(days=i) for i in range(14)]
    await callback.message.edit_text(
        "Выберите день (последние 14 дней):",
        reply_markup=archive_dates_kb(dates),
    )


@router.callback_query(F.data.startswith("d:"))
async def cb_archive_day(callback: CallbackQuery, db: Database, tz: ZoneInfo) -> None:
    await callback.answer()
    raw = callback.data[2:]
    try:
        day = dt.date.fromisoformat(raw)
    except ValueError:
        await callback.answer("Неверная дата", show_alert=True)
        return
    uid = callback.from_user.id
    rows, total_rub, total_min = await db.sessions_for_local_date(uid, day, tz)
    text = format_day_report(day, rows, total_rub, total_min, tz)
    await callback.message.edit_text(text, reply_markup=back_main_kb())


@router.callback_query(F.data.startswith("x:"))
async def cb_delete_session(callback: CallbackQuery, db: Database, tz: ZoneInfo) -> None:
    await callback.answer()
    try:
        session_id = int(callback.data.split(":", 1)[1])
    except (ValueError, IndexError):
        return
    uid = callback.from_user.id
    ok = await db.delete_session(session_id, uid)
    if not ok:
        await callback.answer("Запись не найдена", show_alert=True)
        return
    today = dt.datetime.now(tz).date()
    rows, total_rub, total_min = await db.sessions_for_local_date(uid, today, tz)
    text = format_day_report(today, rows, total_rub, total_min, tz, title="Сегодня")
    kb = today_sessions_kb([r.id for r in rows]) if rows else back_main_kb()
    await callback.message.edit_text(text, reply_markup=kb)


@router.callback_query(F.data == "m:profile")
async def cb_profile(callback: CallbackQuery, db: Database) -> None:
    await callback.answer()
    u = callback.from_user
    if not u:
        return
    bu = await db.get_bot_user(u.id)
    await callback.message.edit_text(
        format_user_profile(u, bu),
        reply_markup=back_main_kb(),
    )


@router.callback_query(F.data == "m:catalog")
async def cb_catalog(callback: CallbackQuery, db: Database) -> None:
    await callback.answer()
    programs = await db.list_programs()
    if not programs:
        await callback.message.edit_text(
            "Справочник пуст. /add_program Название цена длительность",
            reply_markup=back_main_kb(),
        )
        return
    pairs = [(p.name, p.price_rub, p.duration_minutes) for p in programs]
    await callback.message.edit_text(
        format_catalog(pairs),
        reply_markup=back_main_kb(),
    )


