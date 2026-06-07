from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware
from aiogram.types import Message, TelegramObject


class AccessMiddleware(BaseMiddleware):
    def __init__(self, allowed_user_ids: frozenset[int] | None) -> None:
        self.allowed_user_ids = allowed_user_ids

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        if self.allowed_user_ids is None:
            return await handler(event, data)

        if isinstance(event, Message) and event.from_user is not None:
            if event.from_user.id in self.allowed_user_ids:
                return await handler(event, data)
            await event.answer("Доступ запрещён. Ваш Telegram ID не добавлен в список пользователей бота.")
            return None

        return await handler(event, data)
