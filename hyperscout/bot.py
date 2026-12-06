import asyncio

import discord
from discord.ext import commands

from hyperscout.database import delete_guild, replace_installed_guilds
from hyperscout.tracing import get_tracer

tracer = get_tracer(__name__)


class HyperscoutBot(commands.Bot):
    def __init__(self, command_prefix, intents):
        super().__init__(command_prefix=command_prefix, intents=intents)
        self._guild_snapshot_lock = asyncio.Lock()

    async def _sync_installed_guilds(self):
        async with self._guild_snapshot_lock:
            guilds = [(guild.id, guild.name) for guild in self.guilds]
            await replace_installed_guilds(guilds)

    # Events
    # --------------------------------
    async def setup_hook(self):
        await self.tree.sync()

    async def on_ready(self):
        with tracer.start_as_current_span("logged_in") as span:
            span.set_attribute("user", str(self.user))
        await self._sync_installed_guilds()
        await self.change_presence(activity=discord.Game("/configure"))

    async def on_guild_join(self, guild: discord.Guild):
        with tracer.start_as_current_span("guild_join") as span:
            span.set_attribute("guild.id", guild.id)
            span.set_attribute("guild.name", guild.name)
        await self._sync_installed_guilds()

    async def on_guild_remove(self, guild: discord.Guild):
        with tracer.start_as_current_span("guild_remove") as span:
            span.set_attribute("guild.id", guild.id)
            span.set_attribute("guild.name", guild.name)
            await delete_guild(str(guild.id))
            await self._sync_installed_guilds()
            span.set_attribute("result", "success")

    async def on_guild_available(self, guild: discord.Guild):
        if self.is_ready():
            await self._sync_installed_guilds()

    async def on_guild_update(self, before: discord.Guild, after: discord.Guild):
        if before.name != after.name:
            await self._sync_installed_guilds()
