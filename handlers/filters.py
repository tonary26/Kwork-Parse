import shlex

from aiogram import Router
from aiogram.filters import Command, CommandObject
from aiogram.types import Message

from config import get_settings
from database.models import (
    add_filter,
    count_active_filters,
    delete_filter_by_position,
    list_filters,
    upsert_user,
)


router = Router()


@router.message(Command("filter"))
async def create_filter(message: Message, command: CommandObject) -> None:
    if message.from_user is None:
        return

    settings = get_settings()
    await upsert_user(message.from_user.id, message.from_user.username)

    try:
        parsed = _parse_filter_args(command.args or "")
    except ValueError as exc:
        await message.answer(f"Некорректный фильтр: {exc}")
        return

    active_count = await count_active_filters(message.from_user.id)
    if active_count >= settings.max_filters_per_user:
        await message.answer(f"Достигнут лимит фильтров: максимум {settings.max_filters_per_user} активных фильтров.")
        return

    filter_id = await add_filter(
        user_id=message.from_user.id,
        keywords=parsed["keywords"],
        min_price=parsed["min_price"],
        max_price=parsed["max_price"],
        exclude_words=parsed["exclude_words"],
    )

    await message.answer(
        f"Фильтр #{filter_id} создан: {_format_filter_details(parsed)}\n"
        "Первый проход запомнит текущие заказы, уведомления будут только по новым объявлениям."
    )


@router.message(Command("filters"))
async def show_filters(message: Message) -> None:
    if message.from_user is None:
        return

    await upsert_user(message.from_user.id, message.from_user.username)
    filters = await list_filters(message.from_user.id)
    if not filters:
        await message.answer("Активных фильтров нет. Добавьте фильтр командой /filter <ключевые_слова>.")
        return

    lines = ["Активные фильтры:"]
    for index, item in enumerate(filters, start=1):
        parts = [f"{index}. {item.keywords}"]
        if item.min_price is not None:
            parts.append(f"мин. {item.min_price} ₽")
        if item.max_price is not None:
            parts.append(f"макс. {item.max_price} ₽")
        if item.exclude_words:
            parts.append(f"исключить: {item.exclude_words}")
        lines.append(" | ".join(parts))

    await message.answer("\n".join(lines))


@router.message(Command("delete"))
async def delete_filter(message: Message, command: CommandObject) -> None:
    if message.from_user is None:
        return

    await upsert_user(message.from_user.id, message.from_user.username)
    try:
        position = int((command.args or "").strip())
    except ValueError:
        await message.answer("Использование: /delete <номер>")
        return

    deleted = await delete_filter_by_position(message.from_user.id, position)
    if deleted is None:
        await message.answer("Фильтр не найден. Используйте /filters, чтобы посмотреть номера фильтров.")
        return

    await message.answer(f"Удалён фильтр: {deleted.keywords}")


def _parse_filter_args(args: str) -> dict[str, object]:
    if not args.strip():
        raise ValueError("использование: /filter <ключевые_слова>")

    try:
        tokens = shlex.split(args)
    except ValueError as exc:
        raise ValueError(str(exc)) from exc

    keywords: list[str] = []
    min_price: int | None = None
    max_price: int | None = None
    exclude_words: str | None = None
    index = 0

    while index < len(tokens):
        token = tokens[index]
        if token in {"--min", "-min"}:
            index += 1
            min_price = _read_positive_int(tokens, index, "--min")
        elif token in {"--max", "-max"}:
            index += 1
            max_price = _read_positive_int(tokens, index, "--max")
        elif token in {"--exclude", "-exclude"}:
            index += 1
            if index >= len(tokens) or tokens[index].startswith("-"):
                raise ValueError("--exclude требует слова через запятую")
            exclude_words = tokens[index]
        else:
            keywords.append(token)
        index += 1

    if keywords and keywords[-1].isdigit() and max_price is None:
        max_price = int(keywords.pop())

    keywords_text = _normalize_keyword_list(keywords)

    if not keywords_text:
        raise ValueError("укажите ключевые слова")
    if min_price is not None and max_price is not None and min_price > max_price:
        raise ValueError("минимальный бюджет не может быть больше максимального")

    return {
        "keywords": keywords_text,
        "min_price": min_price,
        "max_price": max_price,
        "exclude_words": exclude_words,
    }


def _read_positive_int(tokens: list[str], index: int, flag: str) -> int:
    if index >= len(tokens):
        raise ValueError(f"{flag} требует число")
    try:
        value = int(tokens[index])
    except ValueError as exc:
        raise ValueError(f"{flag} требует число") from exc
    if value < 0:
        raise ValueError(f"{flag} не может быть отрицательным")
    return value


def _normalize_keyword_list(keywords: list[str]) -> str:
    return " ".join(" ".join(keywords).replace(",", " ").split())


def _format_filter_details(parsed: dict[str, object]) -> str:
    parts = [str(parsed["keywords"])]
    if parsed["min_price"] is not None:
        parts.append(f"мин. {parsed['min_price']} ₽")
    if parsed["max_price"] is not None:
        parts.append(f"макс. {parsed['max_price']} ₽")
    if parsed["exclude_words"]:
        parts.append(f"исключить: {parsed['exclude_words']}")
    return " | ".join(parts)
