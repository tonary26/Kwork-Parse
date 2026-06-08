from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from database.models import upsert_user


router = Router()


HELP_TEXT = """Мониторинг заказов Kwork.

Команды:
/filter <ключевые_слова> - добавить фильтр
/filters - показать активные фильтры
/delete <номер> - удалить фильтр
/pause - приостановить уведомления
/resume - возобновить уведомления
/interval <минуты> - задать интервал от 3 до 60 минут
/status - показать статус мониторинга
/stop - отключить мониторинг и удалить ваши данные

Расширенный синтаксис фильтра:
/filter сайт
/filter python,bot
/filter python bot --min 1000 --max 5000 --exclude wordpress,php
"""


@router.message(Command("start", "help"))
async def start(message: Message) -> None:
    if message.from_user is None:
        return

    await upsert_user(message.from_user.id, message.from_user.username)
    await message.answer(HELP_TEXT)
