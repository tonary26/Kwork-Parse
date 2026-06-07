from dataclasses import dataclass
from datetime import datetime, timedelta

from database.db import get_db


@dataclass(frozen=True)
class User:
    user_id: int
    username: str | None
    is_active: bool
    check_interval: int
    created_at: str
    last_checked_at: str | None


@dataclass(frozen=True)
class Filter:
    id: int
    user_id: int
    keywords: str
    min_price: int | None
    max_price: int | None
    exclude_words: str | None
    is_active: bool
    initialized: bool
    created_at: str


async def upsert_user(user_id: int, username: str | None, default_interval: int = 5) -> None:
    db = get_db()
    await db.execute(
        """
        INSERT INTO users (user_id, username, is_active, check_interval)
        VALUES (?, ?, 1, ?)
        ON CONFLICT(user_id) DO UPDATE SET
            username = excluded.username,
            is_active = 1
        """,
        (user_id, username, default_interval),
    )
    await db.commit()


async def get_user(user_id: int) -> User | None:
    db = get_db()
    async with db.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)) as cursor:
        row = await cursor.fetchone()
    return _user_from_row(row) if row else None


async def get_active_users_due() -> list[User]:
    db = get_db()
    async with db.execute(
        """
        SELECT *
        FROM users
        WHERE is_active = 1
          AND (
              last_checked_at IS NULL
              OR datetime(last_checked_at, '+' || check_interval || ' minutes') <= CURRENT_TIMESTAMP
          )
        """
    ) as cursor:
        rows = await cursor.fetchall()
    return [_user_from_row(row) for row in rows]


async def mark_user_checked(user_id: int) -> None:
    db = get_db()
    await db.execute(
        "UPDATE users SET last_checked_at = CURRENT_TIMESTAMP WHERE user_id = ?",
        (user_id,),
    )
    await db.commit()


async def set_user_active(user_id: int, is_active: bool) -> None:
    db = get_db()
    await db.execute(
        "UPDATE users SET is_active = ? WHERE user_id = ?",
        (int(is_active), user_id),
    )
    await db.commit()


async def set_user_interval(user_id: int, minutes: int) -> None:
    db = get_db()
    await db.execute(
        "UPDATE users SET check_interval = ? WHERE user_id = ?",
        (minutes, user_id),
    )
    await db.commit()


async def delete_user_data(user_id: int) -> None:
    db = get_db()
    await db.execute("DELETE FROM users WHERE user_id = ?", (user_id,))
    await db.commit()


async def count_active_filters(user_id: int) -> int:
    db = get_db()
    async with db.execute(
        "SELECT COUNT(*) AS count FROM filters WHERE user_id = ? AND is_active = 1",
        (user_id,),
    ) as cursor:
        row = await cursor.fetchone()
    return int(row["count"])


async def add_filter(
    user_id: int,
    keywords: str,
    min_price: int | None = None,
    max_price: int | None = None,
    exclude_words: str | None = None,
) -> int:
    db = get_db()
    cursor = await db.execute(
        """
        INSERT INTO filters (user_id, keywords, min_price, max_price, exclude_words)
        VALUES (?, ?, ?, ?, ?)
        """,
        (user_id, keywords, min_price, max_price, exclude_words),
    )
    await db.commit()
    return int(cursor.lastrowid)


async def list_filters(user_id: int, only_active: bool = True) -> list[Filter]:
    db = get_db()
    query = "SELECT * FROM filters WHERE user_id = ?"
    params: tuple[object, ...] = (user_id,)
    if only_active:
        query += " AND is_active = 1"
    query += " ORDER BY id"
    async with db.execute(query, params) as cursor:
        rows = await cursor.fetchall()
    return [_filter_from_row(row) for row in rows]


async def delete_filter_by_position(user_id: int, position: int) -> Filter | None:
    filters = await list_filters(user_id, only_active=True)
    if position < 1 or position > len(filters):
        return None

    selected = filters[position - 1]
    db = get_db()
    await db.execute(
        "DELETE FROM filters WHERE id = ? AND user_id = ?",
        (selected.id, user_id),
    )
    await db.commit()
    return selected


async def has_seen_order(order_id: str, filter_id: int, user_id: int) -> bool:
    db = get_db()
    async with db.execute(
        """
        SELECT 1 FROM seen_orders
        WHERE order_id = ? AND filter_id = ? AND user_id = ?
        LIMIT 1
        """,
        (order_id, filter_id, user_id),
    ) as cursor:
        row = await cursor.fetchone()
    return row is not None


async def save_seen_order(order_id: str, filter_id: int, user_id: int) -> None:
    db = get_db()
    await db.execute(
        """
        INSERT OR IGNORE INTO seen_orders (order_id, filter_id, user_id)
        VALUES (?, ?, ?)
        """,
        (order_id, filter_id, user_id),
    )
    await db.commit()


async def mark_filter_initialized(filter_id: int, user_id: int) -> None:
    db = get_db()
    await db.execute(
        "UPDATE filters SET initialized = 1 WHERE id = ? AND user_id = ?",
        (filter_id, user_id),
    )
    await db.commit()


async def cleanup_seen_orders(ttl_days: int) -> int:
    cutoff = datetime.utcnow() - timedelta(days=ttl_days)
    db = get_db()
    cursor = await db.execute(
        "DELETE FROM seen_orders WHERE found_at < ?",
        (cutoff.strftime("%Y-%m-%d %H:%M:%S"),),
    )
    await db.commit()
    return cursor.rowcount


def _user_from_row(row) -> User:
    return User(
        user_id=row["user_id"],
        username=row["username"],
        is_active=bool(row["is_active"]),
        check_interval=row["check_interval"],
        created_at=row["created_at"],
        last_checked_at=row["last_checked_at"],
    )


def _filter_from_row(row) -> Filter:
    return Filter(
        id=row["id"],
        user_id=row["user_id"],
        keywords=row["keywords"],
        min_price=row["min_price"],
        max_price=row["max_price"],
        exclude_words=row["exclude_words"],
        is_active=bool(row["is_active"]),
        initialized=bool(row["initialized"]),
        created_at=row["created_at"],
    )
