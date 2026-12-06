from unittest.mock import AsyncMock, MagicMock, PropertyMock, patch

import discord
import pytest

from hyperscout.bot import HyperscoutBot
from hyperscout.database import get_installed_guilds, initialize_database


@pytest.fixture(autouse=True)
async def activity_database(tmp_path, monkeypatch):
    monkeypatch.setattr("hyperscout.database.DATABASE_PATH", tmp_path / "hyperscout.db")
    await initialize_database()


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


async def test_syncs_installed_guilds_from_gateway_cache():
    first = MagicMock(spec=discord.Guild, id=101)
    first.name = "First"
    second = MagicMock(spec=discord.Guild, id=102)
    second.name = "Second"
    async with HyperscoutBot(command_prefix="!", intents=discord.Intents.none()) as bot:
        with (
            patch.object(HyperscoutBot, "guilds", new_callable=PropertyMock) as guilds,
            patch.object(bot, "change_presence", new_callable=AsyncMock),
            patch.object(bot, "is_ready", return_value=False) as ready,
        ):
            guilds.return_value = [first]
            await bot.on_guild_available(first)
            assert await get_installed_guilds() == []
            await bot.on_ready()
            assert await get_installed_guilds() == [(101, "First", None)]

            guilds.return_value = [first, second]
            await bot.on_guild_join(second)
            assert await get_installed_guilds() == [
                (101, "First", None),
                (102, "Second", None),
            ]

            guilds.return_value = [second]
            await bot.on_guild_remove(first)
            assert await get_installed_guilds() == [(102, "Second", None)]

            ready.return_value = True
            second.name = None
            await bot.on_guild_available(second)
            assert await get_installed_guilds() == [(102, "Second", None)]

            before = MagicMock(spec=discord.Guild, id=102)
            before.name = "Second"
            second.name = "Renamed"
            await bot.on_guild_update(second, second)
            assert await get_installed_guilds() == [(102, "Second", None)]
            await bot.on_guild_update(before, second)
            assert await get_installed_guilds() == [(102, "Renamed", None)]
