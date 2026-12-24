from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aiohttp.test_utils import TestClient, TestServer
from click.testing import CliRunner

from hyperscout import database as db
from hyperscout.cli import cli
from hyperscout.web import application

HEADERS = {"X-Hyperscout": "1"}
SETTINGS = {"channel": "222", "spam": 5, "deletion": 1440}
URL = "/api/servers/111"


@pytest.fixture
async def client(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DATABASE_PATH", tmp_path / "test.db")
    await db.initialize_database()
    async with TestClient(TestServer(application(None, "")), headers=HEADERS) as client:
        yield client


async def test_dashboard(client):
    await db.replace_installed_guilds([(111, "Guild")])
    await db.record_guild_post(111, datetime(2026, 1, 1, tzinfo=UTC))
    assert "Hyperscout" in await (await client.get("/")).text()
    assert (await client.get("/static/app.js")).status == 200
    assert (await client.put(URL, json=SETTINGS)).status == 204
    assert (await client.put(URL, json={**SETTINGS, "spam": 10})).status == 204
    assert await (await client.get("/api/servers")).json() == {
        "connected": None,
        "servers": [
            {
                "id": "111",
                "name": "Guild",
                "installed": True,
                "last": "2026-01-01T00:00:00+00:00",
                "channel": "222",
                "spam": 10,
                "deletion": 1440,
            }
        ],
    }
    assert (await client.delete(URL)).status == 204
    assert await db.get_guild_by_id(111) is None
    assert len(await db.get_installed_guilds()) == 1


async def test_bad_requests(client):
    assert (await client.get("/", headers={"Host": "example.org"})).status == 403
    assert (await client.delete(URL, headers={"X-Hyperscout": "0"})).status == 403
    assert (await client.delete(URL + "x")).status == 400
    assert (
        await client.put(URL, data="{", headers={"Content-Type": "application/json"})
    ).status == 400
    for bad in (
        {"channel": "0"},
        {"spam": False},
        {"spam": 4},
        {"deletion": True},
        {"deletion": 2},
    ):
        assert (await client.put(URL, json={**SETTINGS, **bad})).status == 400
    assert not await db.get_all_guilds()


async def test_authenticated_bot(client):
    bot = MagicMock()
    bot.is_ready.return_value = True
    guild = bot.get_guild.return_value
    async with TestClient(TestServer(application(bot, "test"))) as protected:
        assert (await protected.get("/api/servers")).status == 401
        headers = {**HEADERS, "Authorization": "Basic YWRtaW46dGVzdA=="}
        assert (await protected.get("/api/servers", headers=headers)).status == 200
        guild.text_channels = [MagicMock(id=333)]
        assert (await protected.put(URL, json=SETTINGS, headers=headers)).status == 400
        guild.text_channels.append(MagicMock(id=222))
        assert (await protected.put(URL, json=SETTINGS, headers=headers)).status == 204


@pytest.mark.parametrize("password,host", [("", "127.0.0.1"), ("test", "0.0.0.0")])
def test_standalone(tmp_path, monkeypatch, password, host):
    monkeypatch.setenv("HYPERSCOUT_WEB_PASSWORD", password)
    monkeypatch.setattr(db, "DATABASE_PATH", tmp_path / "test.db")
    with (
        patch("hyperscout.web.web.TCPSite") as site,
        patch("hyperscout.web.asyncio", Event=MagicMock(return_value=AsyncMock())),
    ):
        site.return_value.start = AsyncMock()
        result = CliRunner().invoke(cli, ["web"])
        assert result.exit_code == 0, repr(result.exception)
        assert site.call_args.args[1:] == (host, 8080)
        site.return_value.start.assert_awaited_once()
