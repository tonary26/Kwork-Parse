from pathlib import Path

import aiosqlite


_connection: aiosqlite.Connection | None = None


async def init_db(path: Path) -> None:
    global _connection
    path.parent.mkdir(parents=True, exist_ok=True)
    _connection = await aiosqlite.connect(path)
    _connection.row_factory = aiosqlite.Row
    await _connection.execute("PRAGMA foreign_keys = ON")
    await _connection.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            is_active BOOLEAN NOT NULL DEFAULT 1,
            check_interval INTEGER NOT NULL DEFAULT 5,
            created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            last_checked_at DATETIME
        );

        CREATE TABLE IF NOT EXISTS filters (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            keywords TEXT NOT NULL,
            min_price INTEGER,
            max_price INTEGER,
            exclude_words TEXT,
            is_active BOOLEAN NOT NULL DEFAULT 1,
            initialized BOOLEAN NOT NULL DEFAULT 0,
            created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS seen_orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id TEXT NOT NULL,
            filter_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            found_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(order_id, filter_id, user_id),
            FOREIGN KEY (filter_id) REFERENCES filters(id) ON DELETE CASCADE,
            FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
        );

        CREATE INDEX IF NOT EXISTS idx_filters_user_active
            ON filters(user_id, is_active);
        CREATE INDEX IF NOT EXISTS idx_seen_orders_lookup
            ON seen_orders(order_id, filter_id, user_id);
        CREATE INDEX IF NOT EXISTS idx_seen_orders_found_at
            ON seen_orders(found_at);
        """
    )
    await _ensure_column("filters", "initialized", "BOOLEAN NOT NULL DEFAULT 0")
    await _connection.commit()


def get_db() -> aiosqlite.Connection:
    if _connection is None:
        raise RuntimeError("Database is not initialized")
    return _connection


async def close_db() -> None:
    global _connection
    if _connection is not None:
        await _connection.close()
        _connection = None


async def _ensure_column(table: str, column: str, definition: str) -> None:
    if _connection is None:
        raise RuntimeError("Database is not initialized")

    async with _connection.execute(f"PRAGMA table_info({table})") as cursor:
        columns = {row["name"] for row in await cursor.fetchall()}

    if column not in columns:
        await _connection.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
