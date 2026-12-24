import runpy
from unittest.mock import AsyncMock, MagicMock, patch

import discord
import pytest

with patch("hyperscout.tracing.setup_tracing"):
    import main


class TestStartup:
    @pytest.fixture(autouse=True)
    def startup_mocks(self, monkeypatch):
        monkeypatch.setattr(main, "management", MagicMock())
        self.initialize = AsyncMock()
        monkeypatch.setattr(main, "initialize_database", self.initialize)
        self.migrate = AsyncMock()
        monkeypatch.setattr(main, "migrate_schema", self.migrate)
        self.tracer = MagicMock()
        monkeypatch.setattr(main, "tracer", self.tracer)
        self.bot_factory = MagicMock()
        monkeypatch.setattr(main, "HyperscoutBot", self.bot_factory)
        self.bot = self.bot_factory.return_value
        self.bot.load_extension = AsyncMock()
        self.bot.start = AsyncMock()
        self.bot.close = AsyncMock()

    async def test_missing_token_exits_before_constructing_bot(self):
        with (
            patch.dict("os.environ", clear=True),
            pytest.raises(SystemExit) as exit_status,
        ):
            await main.start_bot()

        assert exit_status.value.code == 1
        self.initialize.assert_awaited_once()
        self.migrate.assert_awaited_once()
        self.bot_factory.assert_not_called()
        self.tracer.start_as_current_span.assert_called_once_with("startup_error")

    async def test_loads_cogs_and_starts_bot_with_required_intents(self):
        self.bot.is_closed.return_value = False
        with (
            patch.dict("os.environ", {"HYPERSCOUT_BOT_TOKEN": "test-token"}),
            patch(
                "os.listdir",
                return_value=["voice_events.py", "__init__.py", "notes.txt"],
            ),
        ):
            await main.start_bot()

        self.bot.load_extension.assert_awaited_once_with("hyperscout.cogs.voice_events")
        self.bot.start.assert_awaited_once_with("test-token")
        self.bot.close.assert_awaited_once()
        intents = self.bot_factory.call_args.kwargs["intents"]
        assert all(
            (
                intents.members,
                intents.message_content,
                intents.voice_states,
                intents.guilds,
            )
        )

    async def test_records_startup_failures_and_does_not_close_an_already_closed_bot(
        self,
    ):
        self.bot.is_closed.return_value = True
        for error, span_name in [
            (discord.LoginFailure("bad token"), "login_failure"),
            (RuntimeError("startup failed"), "unexpected_error"),
        ]:
            spans = {name: MagicMock() for name in ("startup", span_name, "shutdown")}
            self.tracer.start_as_current_span.side_effect = spans.__getitem__
            self.bot.start.side_effect = error
            with (
                patch.dict("os.environ", {"HYPERSCOUT_BOT_TOKEN": "test-token"}),
                patch("os.listdir", return_value=[]),
            ):
                await main.start_bot()

            spans[
                span_name
            ].__enter__.return_value.record_exception.assert_called_once_with(error)
            spans["shutdown"].__enter__.assert_called_once()
        self.bot.close.assert_not_awaited()


class TestMain:
    def test_script_dispatches_cli_arguments(self):
        with (
            patch("sys.argv", ["main.py", "--help"]),
            patch("hyperscout.cli.cli") as cli,
            patch("hyperscout.tracing.setup_tracing"),
        ):
            runpy.run_path(main.__file__, run_name="__main__")
        cli.assert_called_once_with()

    def test_no_arguments_starts_bot(self):
        with (
            patch("sys.argv", ["main.py"]),
            patch.object(main, "start_bot") as start_bot,
        ):
            main.main()
        start_bot.assert_awaited_once_with()

    def test_keyboard_interrupt_records_shutdown_request(self):
        with (
            patch("sys.argv", ["main.py"]),
            patch.object(main, "start_bot", side_effect=KeyboardInterrupt),
            patch.object(main, "tracer") as tracer,
        ):
            main.main()
        tracer.start_as_current_span.assert_called_once_with("shutdown_request")
