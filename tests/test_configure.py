from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import discord

from hyperscout import database
from hyperscout.cogs import configure
from hyperscout.ui.configure_modal import ConfigureModal


async def test_configure_command_opens_modal_and_saves_selection(tmp_path: Path):
    bot = SimpleNamespace(add_cog=AsyncMock())
    await configure.setup(bot)
    bot.add_cog.assert_awaited_once()
    cog = bot.add_cog.await_args.args[0]
    interaction = MagicMock(spec=discord.Interaction)
    interaction.guild = SimpleNamespace(id=101, name="Test guild")
    interaction.user = SimpleNamespace(id=42, name="Admin")
    interaction.response = SimpleNamespace(
        send_modal=AsyncMock(), send_message=AsyncMock()
    )

    await cog.setup.callback(cog, interaction)

    interaction.response.send_modal.assert_awaited_once()
    modal = interaction.response.send_modal.await_args.args[0]
    assert isinstance(modal, ConfigureModal)
    with (
        patch.object(database, "DATABASE_PATH", tmp_path / "hyperscout.db"),
        patch.object(discord.ui.ChannelSelect, "values", [SimpleNamespace(id=201)]),
        patch.object(discord.ui.Select, "values", ["0"]),
    ):
        await database.initialize_database()
        await modal.on_submit(interaction)
        assert await database.get_guild_by_id(101) == ("101", "201", 0, 0)

    interaction.response.send_message.assert_awaited_once_with(
        "Successfully configured the bot.", ephemeral=True
    )
