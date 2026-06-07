from aiogram import Router
from aiogram.filters import Command, CommandObject
from aiogram.types import Message

from config import get_settings
from database.models import (
    delete_user_data,
    get_user,
    list_filters,
    set_user_active,
    set_user_interval,
    upsert_user,
)


router = Router()


@router.message(Command("pause"))
async def pause(message: Message) -> None:
    if message.from_user is None:
        return
    await upsert_user(message.from_user.id, message.from_user.username)
    await set_user_active(message.from_user.id, False)
    await message.answer("Уведомления приостановлены.")


@router.message(Command("resume"))
async def resume(message: Message) -> None:
    if message.from_user is None:
        return
    await upsert_user(message.from_user.id, message.from_user.username)
    await set_user_active(message.from_user.id, True)
    await message.answer("Уведомления возобновлены.")


@router.message(Command("interval"))
async def set_interval(message: Message, command: CommandObject) -> None:
    if message.from_user is None:
        return

    settings = get_settings()
    await upsert_user(message.from_user.id, message.from_user.username)
    try:
        minutes = int((command.args or "").strip())
    except ValueError:
        await message.answer(
            f"Использование: /interval <минуты>, от {settings.min_interval_minutes} до {settings.max_interval_minutes}."
        )
        return

    if minutes < settings.min_interval_minutes or minutes > settings.max_interval_minutes:
        await message.answer(f"Интервал должен быть от {settings.min_interval_minutes} до {settings.max_interval_minutes} минут.")
        return

    await set_user_interval(message.from_user.id, minutes)
    await message.answer(f"Интервал мониторинга установлен: {minutes} минут.")


@router.message(Command("status"))
async def status(message: Message) -> None:
    if message.from_user is None:
        return

    await upsert_user(message.from_user.id, message.from_user.username)
    user = await get_user(message.from_user.id)
    filters = await list_filters(message.from_user.id)
    if user is None:
        await message.answer("Данные мониторинга не найдены.")
        return

    state = "активен" if user.is_active else "приостановлен"
    await message.answer(
        "Статус мониторинга:\n"
        f"Состояние: {state}\n"
        f"Интервал: {user.check_interval} минут\n"
        f"Активных фильтров: {len(filters)}"
    )


@router.message(Command("stop"))
async def stop(message: Message) -> None:
    if message.from_user is None:
        return

    await delete_user_data(message.from_user.id)
    await message.answer("Мониторинг отключён, ваши данные удалены.")
