from __future__ import annotations

from typing import Any, Awaitable, Callable, Optional, Tuple

from aiogram import Bot
from aiogram.dispatcher.middlewares.base import BaseMiddleware
from aiogram.types import TelegramObject, Update, User

from marina_bot import config
from marina_bot.database import Database


def _extract_user_chat(update: Update) -> Tuple[Optional[User], Optional[int]]:
    if update.message and update.message.from_user:
        return update.message.from_user, update.message.chat.id
    if update.edited_message and update.edited_message.from_user:
        return update.edited_message.from_user, update.edited_message.chat.id
    if update.callback_query and update.callback_query.from_user:
        msg = update.callback_query.message
        cid = msg.chat.id if msg and msg.chat else None
        return update.callback_query.from_user, cid
    return None, None


class AccessAuthMiddleware(BaseMiddleware):
    """Проверка ALLOWED_USER_IDS и сохранение профиля в bot_users."""

    def __init__(self, db: Database) -> None:
        self._db = db

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        if not isinstance(event, Update):
            return await handler(event, data)
        user, _chat_id = _extract_user_chat(event)
        if user is None:
            return await handler(event, data)

        uid = user.id
        if config.ALLOWED_USER_IDS and uid not in config.ALLOWED_USER_IDS:
            bot: Optional[Bot] = data.get("bot")
            text = (
                "У вас нет доступа к этому боту.\n\n"
                "Ваш Telegram user id: {uid}\n"
                "Передайте его администратору, чтобы вас добавили в ALLOWED_USER_IDS."
            ).format(uid=uid)
            if bot is not None:
                try:
                    if event.callback_query:
                        await event.callback_query.answer("Нет доступа", show_alert=True)
                        if event.callback_query.message and event.callback_query.message.chat:
                            await bot.send_message(event.callback_query.message.chat.id, text)
                    elif event.message:
                        await event.message.answer(text)
                except Exception:
                    pass
            return None

        await self._db.upsert_bot_user(uid, user.username, user.full_name)
        data["tg_user"] = user
        return await handler(event, data)


class DbTimezoneMiddleware(BaseMiddleware):
    def __init__(self, db: Database, tz: Any) -> None:
        self.db = db
        self.tz = tz

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        data["db"] = self.db
        data["tz"] = self.tz
        return await handler(event, data)
