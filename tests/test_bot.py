from unittest.mock import AsyncMock, MagicMock, patch

import discord
import pytest
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import StatusCode

from hyperscout import database
from hyperscout.bot import HyperscoutBot


@pytest.fixture
def span_exporter(monkeypatch):
    provider = TracerProvider()
    exporter = InMemorySpanExporter()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    monkeypatch.setattr("hyperscout.bot.tracer", provider.get_tracer(__name__))
    yield exporter
    provider.shutdown()


async def test_syncs_commands_and_sets_presence():
    async with HyperscoutBot(command_prefix="!", intents=discord.Intents.none()) as bot:
        with (
            patch.object(bot.tree, "sync", new_callable=AsyncMock) as sync,
            patch.object(
                bot, "change_presence", new_callable=AsyncMock
            ) as change_presence,
        ):
            await bot.setup_hook()
            await bot.on_ready()

    sync.assert_awaited_once_with()
    change_presence.assert_awaited_once_with(activity=discord.Game("/configure"))


async def test_records_guild_join():
    async with HyperscoutBot(command_prefix="!", intents=discord.Intents.none()) as bot:
        guild = MagicMock(spec=discord.Guild, id=101)
        guild.name = "Test guild"
        with patch("hyperscout.bot.tracer") as tracer:
            await bot.on_guild_join(guild)

    tracer.start_as_current_span.assert_called_once_with("guild_join")
    span = tracer.start_as_current_span.return_value.__enter__.return_value
    span.set_attribute.assert_any_call("guild.id", 101)
    span.set_attribute.assert_any_call("guild.name", "Test guild")


async def test_guild_remove_deletes_only_departing_guild_settings(
    tmp_path, monkeypatch, span_exporter
):
    monkeypatch.setattr(database, "DATABASE_PATH", str(tmp_path / "hyperscout.db"))
    await database.initialize_database()
    await database.configure_guild("101", "201", 5, 1440)
    await database.configure_guild("102", "202", 15, 60)

    guild = MagicMock(spec=discord.Guild, id=101)
    guild.name = "Departing guild"
    async with HyperscoutBot(command_prefix="!", intents=discord.Intents.none()) as bot:
        await bot.on_guild_remove(guild)

    assert await database.get_all_guilds() == [("102", "202", 15, 60)]
    (span,) = span_exporter.get_finished_spans()
    assert span.name == "guild_remove"
    assert span.attributes == {
        "guild.id": 101,
        "guild.name": "Departing guild",
        "result": "success",
    }


async def test_guild_remove_traces_database_failure(span_exporter):
    guild = MagicMock(spec=discord.Guild, id=101)
    guild.name = "Departing guild"
    async with HyperscoutBot(command_prefix="!", intents=discord.Intents.none()) as bot:
        with (
            patch(
                "hyperscout.bot.delete_guild", side_effect=OSError("database failure")
            ),
            pytest.raises(OSError, match="database failure"),
        ):
            await bot.on_guild_remove(guild)

    (span,) = span_exporter.get_finished_spans()
    assert span.name == "guild_remove"
    assert span.attributes == {"guild.id": 101, "guild.name": "Departing guild"}
    assert span.status.status_code is StatusCode.ERROR
    (event,) = span.events
    assert event.name == "exception"
