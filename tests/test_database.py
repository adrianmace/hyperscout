import sqlite3
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from hyperscout import database


class DatabaseTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        directory = self.enterContext(TemporaryDirectory())
        self.path = Path(directory) / "data" / "hyperscout.db"
        self.enterContext(patch.object(database, "DATABASE_PATH", self.path))

    async def test_configure_update_and_delete_guild(self):
        await database.initialize_database()
        self.assertEqual(await database.get_all_guilds(), [])
        self.assertIsNone(await database.get_guild_by_id(101))

        await database.configure_guild("101", "201", 5, 1440)
        await database.configure_guild("102", "202", 15, 60)
        self.assertEqual(await database.get_guild_by_id(101), ("101", "201", 5, 1440))

        await database.configure_guild("101", "203", 0, 0)
        await database.initialize_database()
        self.assertCountEqual(
            await database.get_all_guilds(),
            [("101", "203", 0, 0), ("102", "202", 15, 60)],
        )

        await database.delete_guild("101")
        self.assertIsNone(await database.get_guild_by_id(101))
        self.assertEqual(await database.get_all_guilds(), [("102", "202", 15, 60)])

    async def test_migrate_legacy_guild_and_preserve_custom_values(self):
        self.path.parent.mkdir()
        with (
            closing(sqlite3.connect(self.path, autocommit=False)) as connection,
            connection,
        ):
            connection.execute(
                """CREATE TABLE guilds (
                    id INTEGER PRIMARY KEY,
                    guild_id TEXT NOT NULL UNIQUE,
                    destination_channel_id TEXT NOT NULL
                )"""
            )
            connection.execute(
                "INSERT INTO guilds (guild_id, destination_channel_id) VALUES (?, ?)",
                ("101", "201"),
            )

        await database.initialize_database()
        await database.migrate_schema()
        self.assertEqual(await database.get_guild_by_id(101), ("101", "201", 5, 1440))

        await database.configure_guild("101", "201", 10, 30)
        await database.migrate_schema()
        self.assertEqual(await database.get_guild_by_id(101), ("101", "201", 10, 30))
