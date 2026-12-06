import os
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
