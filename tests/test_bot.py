from unittest.mock import AsyncMock, MagicMock, patch

import discord

from hyperscout.bot import HyperscoutBot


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
