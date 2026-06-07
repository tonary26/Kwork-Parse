from apscheduler.schedulers.asyncio import AsyncIOScheduler
from aiogram import Bot
from aiogram.exceptions import TelegramForbiddenError
from loguru import logger

from config import Settings
from database.models import (
    cleanup_seen_orders,
    get_active_users_due,
    has_seen_order,
    list_filters,
    mark_user_checked,
    save_seen_order,
    set_user_active,
)
from parser.kwork import Order, format_published_at, order_matches_filter, parse_orders


def setup_scheduler(bot: Bot, settings: Settings) -> AsyncIOScheduler:
    scheduler = AsyncIOScheduler(timezone="UTC")
    scheduler.add_job(
        check_new_orders,
        "interval",
        seconds=settings.scheduler_tick_seconds,
        args=[bot, settings],
        id="check_new_orders",
        max_instances=1,
        coalesce=True,
        replace_existing=True,
    )
    return scheduler


async def check_new_orders(bot: Bot, settings: Settings) -> None:
    deleted = await cleanup_seen_orders(settings.seen_orders_ttl_days)
    if deleted:
        logger.info("Cleaned {} old seen_orders rows", deleted)

    users = await get_active_users_due()
    for user in users:
        filters = await list_filters(user.user_id)
        for user_filter in filters:
            try:
                orders = await parse_orders(
                    user_filter.keywords,
                    max_price=user_filter.max_price,
                    timeout=settings.request_timeout_seconds,
                )
            except Exception as exc:
                logger.exception("Failed to parse orders for user {} filter {}: {}", user.user_id, user_filter.id, exc)
                continue

            for order in orders:
                if not order_matches_filter(
                    order,
                    user_filter.keywords,
                    user_filter.min_price,
                    user_filter.max_price,
                    user_filter.exclude_words,
                ):
                    continue
                if await has_seen_order(order.order_id, user_filter.id, user.user_id):
                    continue

                try:
                    await bot.send_message(user.user_id, _format_notification(order))
                except TelegramForbiddenError:
                    logger.warning("User {} blocked the bot; marking inactive", user.user_id)
                    await set_user_active(user.user_id, False)
                    break
                except Exception as exc:
                    logger.warning("Failed to send order {} to user {}: {}", order.order_id, user.user_id, exc)
                    continue

                await save_seen_order(order.order_id, user_filter.id, user.user_id)

        await mark_user_checked(user.user_id)


def _format_notification(order: Order) -> str:
    description = order.description[:200]
    if len(order.description) > 200:
        description += "..."

    budget = f"{order.budget} ₽" if order.budget is not None else "не указан"
    return (
        "🆕 Найден новый заказ!\n\n"
        f"📌 {order.title}\n\n"
        f"📝 {description}\n\n"
        f"💰 Бюджет: {budget}\n"
        f"📁 Категория: {order.category}\n"
        f"🕐 Опубликовано: {format_published_at(order.published_at)}\n\n"
        f"🔗 {order.link}"
    )
