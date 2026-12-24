import asyncio

import click

from .database import (
    configure_guild,
    delete_guild,
    get_installed_guilds,
    initialize_database,
)
from .web import standalone


@click.group()
def cli():
    """Manage Hyperscout guild configurations and view bot activity."""

@cli.command()
@click.option('--guild-id', required=True, help='The Discord Guild ID.')
@click.option('--destination-channel-id', required=True, help='The destination channel ID for the guild.')
def set(guild_id, destination_channel_id):
    """Adds or updates a guild configuration."""
    async def main():
        await initialize_database()
        await configure_guild(guild_id, destination_channel_id, 5, 1440)
        click.echo(f"Guild configuration for guild '{guild_id}' has been set.")
    asyncio.run(main())

@cli.command()
@click.option('--guild-id', required=True, help='The guild ID of the guild to delete.')
def delete(guild_id):
    """Deletes a guild configuration."""
    async def main():
        await initialize_database()
        await delete_guild(guild_id)
        click.echo(f"Guild configuration for guild '{guild_id}' has been deleted.")
    asyncio.run(main())


@cli.command()
def status():
    """Show installed servers and last post times (UTC) from the database."""
    async def main():
        guilds = await get_installed_guilds()
        if not guilds:
            click.echo("No installed servers recorded in the database.")
            return

        for guild_id, name, last_post in guilds:
            click.echo(
                f"{name or 'Unknown server'} ({guild_id})  Last post: {last_post or 'Unknown'}"
            )

    asyncio.run(main())


@cli.command()
def web():
    """Run the management UI without connecting to Discord."""
    asyncio.run(standalone())


if __name__ == '__main__':
    cli()
