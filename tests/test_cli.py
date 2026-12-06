import runpy
import sqlite3
import warnings
from contextlib import closing
from unittest.mock import patch

import pytest
from click.testing import CliRunner

from hyperscout import database
from hyperscout.cli import cli


class TestCli:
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
