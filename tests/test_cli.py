import asyncio
import runpy
import sqlite3
import warnings
from contextlib import closing
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

import pytest
from click.testing import CliRunner

from hyperscout import database
from hyperscout.cli import cli


class TestCli:
    def test_status_reads_installations_and_posts_without_a_token(self, tmp_path, monkeypatch):
        monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "hyperscout.db")
        monkeypatch.delenv("HYPERSCOUT_BOT_TOKEN", raising=False)
        posted_at = datetime(2026, 12, 6, 1, 2, 3, tzinfo=UTC)

        async def seed():
            await database.initialize_database()
            await database.replace_installed_guilds(
                [(101, "Beta"), (102, "alpha"), (103, None)]
            )
            await database.configure_guild("999", "201", 5, 1440)
            await database.record_guild_post(101, posted_at)
            await database.record_guild_post(101, posted_at - timedelta(hours=1))
            await database.record_guild_post(999, posted_at)

        asyncio.run(seed())
        with patch("discord.Client") as client:
            result = CliRunner().invoke(cli, ["status"])
        client.assert_not_called()
        assert result.exit_code == 0, result.output or repr(result.exception)
        assert result.output.splitlines() == [
            "Unknown server (103)  Last post: Unknown",
            "alpha (102)  Last post: Unknown",
            "Beta (101)  Last post: 2026-12-06T01:02:03+00:00",
        ]

    def test_status_does_not_create_or_migrate_the_database(self, tmp_path, monkeypatch):
        path = tmp_path / "hyperscout.db"
        monkeypatch.setattr(database, "DATABASE_PATH", path)
        runner = CliRunner()

        result = runner.invoke(cli, ["status"])
        assert result.exit_code == 0, result.output or repr(result.exception)
        assert "No installed servers recorded" in result.output
        assert not path.exists()

        with closing(sqlite3.connect(path)) as connection:
            connection.execute("CREATE TABLE guilds (guild_id TEXT, destination_channel_id TEXT)")
        result = runner.invoke(cli, ["status"])
        assert result.exit_code == 0, result.output or repr(result.exception)
        assert "No installed servers recorded" in result.output
        with closing(sqlite3.connect(path)) as connection:
            assert connection.execute("SELECT name FROM sqlite_schema").fetchall() == [("guilds",)]

    def test_set_and_delete_persist_the_guild_configuration(
        self, tmp_path, monkeypatch
    ):
        path = tmp_path / "hyperscout.db"
        monkeypatch.setattr(database, "DATABASE_PATH", path)
        runner = CliRunner()

        result = runner.invoke(
            cli, ["set", "--guild-id", "101", "--destination-channel-id", "201"]
        )
        assert result.exit_code == 0, result.output or repr(result.exception)
        assert "has been set" in result.output
        with closing(sqlite3.connect(path)) as connection:
            assert connection.execute(
                "SELECT guild_id, destination_channel_id, spam_protection_minutes, delete_after_minutes FROM guilds"
            ).fetchall() == [("101", "201", 5, 1440)]

        result = runner.invoke(cli, ["delete", "--guild-id", "101"])
        assert result.exit_code == 0, result.output or repr(result.exception)
        assert "has been deleted" in result.output
        with closing(sqlite3.connect(path)) as connection:
            assert connection.execute("SELECT * FROM guilds").fetchall() == []

    def test_module_entry_point_shows_help(self, capsys):
        with (
            patch("sys.argv", ["hyperscout.cli", "--help"]),
            warnings.catch_warnings(),
            pytest.raises(SystemExit) as exit_status,
        ):
            warnings.filterwarnings(
                "ignore", message="'hyperscout.cli' found in sys.modules"
            )
            runpy.run_module("hyperscout.cli", run_name="__main__")

        assert exit_status.value.code == 0
        assert "Usage:" in capsys.readouterr().out
