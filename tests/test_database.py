import sqlite3
from contextlib import closing

import pytest

from hyperscout import database


class TestDatabase:
    @pytest.fixture(autouse=True)
    def database_path(self, tmp_path, monkeypatch):
        self.path = tmp_path / "data" / "hyperscout.db"
        monkeypatch.setattr(database, "DATABASE_PATH", self.path)

    async def test_configure_update_and_delete_guild(self):
        await database.initialize_database()
        assert await database.get_all_guilds() == []
        assert await database.get_guild_by_id(101) is None

        await database.configure_guild("101", "201", 5, 1440)
        await database.configure_guild("102", "202", 15, 60)
        assert await database.get_guild_by_id(101) == ("101", "201", 5, 1440)

        await database.configure_guild("101", "203", 0, 0)
        await database.initialize_database()
        assert sorted(await database.get_all_guilds()) == sorted(
            [("101", "203", 0, 0), ("102", "202", 15, 60)]
        )

        await database.delete_guild("101")
        assert await database.get_guild_by_id(101) is None
        assert await database.get_all_guilds() == [("102", "202", 15, 60)]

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
        assert await database.get_guild_by_id(101) == ("101", "201", 5, 1440)

        await database.configure_guild("101", "201", 10, 30)
        await database.migrate_schema()
        assert await database.get_guild_by_id(101) == ("101", "201", 10, 30)
