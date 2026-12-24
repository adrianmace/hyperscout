import asyncio
import base64
import os
import re
import secrets
from contextlib import asynccontextmanager
from pathlib import Path

from aiohttp import web

from . import database as db
from .bot import HyperscoutBot

STATIC = Path(__file__).with_name("static")


def valid_id(value):
    return (
        isinstance(value, str)
        and re.fullmatch(r"[1-9][0-9]{0,18}", value)
        and int(value) < 2**63
    )


def application(bot: HyperscoutBot | None, password: str) -> web.Application:
    expected = b"Basic " + base64.b64encode(f"admin:{password}".encode())

    @web.middleware
    async def protect(request, handler):
        if password:
            if not secrets.compare_digest(
                request.headers.get("Authorization", "").encode(), expected
            ):
                raise web.HTTPUnauthorized(
                    headers={
                        "WWW-Authenticate": 'Basic realm="Hyperscout", charset="UTF-8"'
                    }
                )
        elif request.host.split(":")[0] not in ("localhost", "127.0.0.1"):
            raise web.HTTPForbidden()
        if (
            request.method in ("PUT", "DELETE")
            and request.headers.get("X-Hyperscout") != "1"
        ):
            raise web.HTTPForbidden()
        response = await handler(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; frame-ancestors 'none'; base-uri 'none'"
        )
        return response

    async def index(request):
        return web.FileResponse(STATIC / "index.html")

    async def servers(request):
        rows: dict[str, dict[str, object]] = {
            str(i): {"id": str(i), "name": name, "last": last, "installed": True}
            for i, name, last in await db.get_installed_guilds()
        }
        for key, channel, spam, deletion in await db.get_all_guilds():
            row = rows.setdefault(key, {"id": key, "installed": False})
            row.update(channel=channel, spam=spam, deletion=deletion)
        return web.json_response(
            {
                "connected": bot.is_ready() if bot else None,
                "servers": list(rows.values()),
            }
        )

    async def change(request):
        key = request.match_info["key"]
        if not valid_id(key):
            raise web.HTTPBadRequest(text="Invalid server ID.")
        if request.method == "DELETE":
            await db.delete_guild(key)
        else:
            try:
                data = await request.json()
            except ValueError:
                raise web.HTTPBadRequest(text="Expected JSON.") from None
            if not isinstance(data, dict) or not valid_id(data.get("channel")):
                raise web.HTTPBadRequest(text="Invalid channel ID.")
            spam, deletion = data.get("spam"), data.get("deletion")
            if (
                type(spam) is not int
                or spam not in (0, 5, 10, 15)
                or type(deletion) is not int
                or deletion not in (0, 1440, 2880, 4320)
            ):
                raise web.HTTPBadRequest(text="Invalid notification intervals.")
            if bot and bot.is_ready():
                guild = bot.get_guild(int(key))
                if not guild or not any(
                    str(c.id) == data["channel"] for c in guild.text_channels
                ):
                    raise web.HTTPBadRequest(
                        text="Choose a text channel in a server the bot has joined."
                    )
            await db.configure_guild(key, data["channel"], spam, deletion)
        return web.Response(status=204)

    app = web.Application(middlewares=[protect], client_max_size=4096)
    app.router.add_get("/", index)
    app.router.add_static("/static", STATIC)
    app.router.add_get("/api/servers", servers)
    app.router.add_put("/api/servers/{key}", change)
    app.router.add_delete("/api/servers/{key}", change)
    return app


@asynccontextmanager
async def management(bot=None):
    password = os.getenv("HYPERSCOUT_WEB_PASSWORD", "")
    runner = web.AppRunner(application(bot, password))
    await runner.setup()
    try:
        await web.TCPSite(runner, "0.0.0.0" if password else "127.0.0.1", 8080).start()
        yield
    finally:
        await runner.cleanup()


async def standalone():
    await db.initialize_database()
    await db.migrate_schema()
    async with management():
        await asyncio.Event().wait()
