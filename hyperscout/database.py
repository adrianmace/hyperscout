import os
from collections.abc import Iterable
from datetime import UTC, datetime
from pathlib import Path
from typing import cast

import aiosqlite as sqlite3

DATABASE_PATH = os.getenv('HYPERSCOUT_DATABASE_PATH', '/data/hyperscout.db')

async def initialize_database():
    """Initializes the database and creates the guilds table if it doesn't exist."""
    os.makedirs(os.path.dirname(DATABASE_PATH), exist_ok=True)
    async with sqlite3.connect(DATABASE_PATH) as conn:
        await conn.execute('''
            CREATE TABLE IF NOT EXISTS guilds (
                id INTEGER PRIMARY KEY,
                guild_id TEXT NOT NULL UNIQUE,
                destination_channel_id TEXT NOT NULL,
                spam_protection_minutes INTEGER DEFAULT 5,
                delete_after_minutes INTEGER DEFAULT 1440
            )
        ''')
        await conn.execute('''
            CREATE TABLE IF NOT EXISTS installed_guilds (
                guild_id INTEGER PRIMARY KEY,
                name TEXT
            )
        ''')
        await conn.execute('''
            CREATE TABLE IF NOT EXISTS guild_posts (
                guild_id INTEGER PRIMARY KEY,
                posted_at TEXT NOT NULL
            )
        ''')
        await conn.commit()

async def migrate_schema():
    """Applies any necessary schema migrations."""
    async with sqlite3.connect(DATABASE_PATH) as conn:
        cursor = await conn.execute('PRAGMA table_info(guilds)')
        columns = [row[1] for row in await cursor.fetchall()]
        if 'spam_protection_minutes' not in columns:
            await conn.execute('ALTER TABLE guilds ADD COLUMN spam_protection_minutes INTEGER DEFAULT 5')
        if 'delete_after_minutes' not in columns:
            await conn.execute('ALTER TABLE guilds ADD COLUMN delete_after_minutes INTEGER DEFAULT 1440')
        await conn.commit()

async def configure_guild(guild_id: str, destination_channel_id: str, spam_protection_minutes: int, delete_after_minutes: int):
    """Adds or updates a guild configuration in the database."""
    async with sqlite3.connect(DATABASE_PATH) as conn:
        await conn.execute('''
            INSERT OR REPLACE INTO guilds (guild_id, destination_channel_id, spam_protection_minutes, delete_after_minutes)
            VALUES (?, ?, ?, ?)
        ''', (guild_id, destination_channel_id, spam_protection_minutes, delete_after_minutes))
        await conn.commit()

async def delete_guild(guild_id: str):
    """Deletes a guild configuration from the database."""
    async with sqlite3.connect(DATABASE_PATH) as conn:
        await conn.execute('DELETE FROM guilds WHERE guild_id = ?', (guild_id,))
        await conn.commit()

async def get_all_guilds() -> list[tuple[str, str, int, int]]:
    """Retrieves all guild configurations from the database."""
    async with (
        sqlite3.connect(DATABASE_PATH) as conn,
        conn.execute(
            "SELECT guild_id, destination_channel_id, spam_protection_minutes, delete_after_minutes FROM guilds"
        ) as cursor,
    ):
        return cast(list[tuple[str, str, int, int]], await cursor.fetchall())


async def get_guild_by_id(guild_id: int) -> tuple[str, str, int, int] | None:
    """Retrieves a single guild configuration by its ID."""
    async with (
        sqlite3.connect(DATABASE_PATH) as conn,
        conn.execute(
            "SELECT guild_id, destination_channel_id, spam_protection_minutes, delete_after_minutes "
            "FROM guilds WHERE guild_id = ?",
            (str(guild_id),),
        ) as cursor,
    ):
        return cast(tuple[str, str, int, int] | None, await cursor.fetchone())


async def replace_installed_guilds(guilds: Iterable[tuple[int, str | None]]) -> None:
    """Updates the installation snapshot from the bot's current guilds."""
    async with sqlite3.connect(DATABASE_PATH) as conn:
        await conn.execute("BEGIN IMMEDIATE")
        async with conn.execute("SELECT guild_id, name FROM installed_guilds") as cursor:
            previous_guilds = cast(list[tuple[int, str | None]], await cursor.fetchall())
        previous_names = dict(previous_guilds)
        await conn.execute("DELETE FROM installed_guilds")
        await conn.executemany(
            "INSERT INTO installed_guilds (guild_id, name) VALUES (?, ?)",
            [(guild_id, name or previous_names.get(guild_id)) for guild_id, name in guilds],
        )
        await conn.commit()


async def record_guild_post(guild_id: int, posted_at: datetime) -> None:
    """Records the time of the newest message sent by the bot in the guild."""
    async with sqlite3.connect(DATABASE_PATH) as conn:
        await conn.execute(
            """INSERT INTO guild_posts (guild_id, posted_at) VALUES (?, ?)
            ON CONFLICT (guild_id) DO UPDATE
            SET posted_at = MAX(guild_posts.posted_at, excluded.posted_at)""",
            (guild_id, posted_at.astimezone(UTC).isoformat(timespec="seconds")),
        )
        await conn.commit()


async def get_installed_guilds() -> list[tuple[int, str | None, str | None]]:
    """Reads the most recent installation snapshot and last post times."""
    path = Path(DATABASE_PATH).absolute()
    if not path.exists():
        return []
    async with sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True) as conn:
        async with conn.execute(
            "SELECT 1 FROM sqlite_schema WHERE type = 'table' AND name = 'installed_guilds'"
        ) as cursor:
            if await cursor.fetchone() is None:
                return []
        async with conn.execute(
            """SELECT installed_guilds.guild_id, name, posted_at
            FROM installed_guilds LEFT JOIN guild_posts USING (guild_id)
            ORDER BY name COLLATE NOCASE, installed_guilds.guild_id"""
        ) as cursor:
            return cast(list[tuple[int, str | None, str | None]], await cursor.fetchall())
