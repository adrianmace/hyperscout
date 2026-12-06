from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, call, patch

from hyperscout.cogs import purge


async def test_hourly_purge_skips_disabled_guilds_and_continues_after_failure():
    bot_user = object()
    channel = SimpleNamespace(purge=AsyncMock(return_value=[object()]))
    bot = SimpleNamespace(
        user=bot_user,
        add_cog=AsyncMock(),
        fetch_channel=AsyncMock(
            side_effect=[RuntimeError("channel unavailable"), channel]
        ),
    )
    now = datetime(2026, 1, 1, tzinfo=UTC)
    with (
        patch.object(purge, "AsyncIOScheduler") as scheduler,
        patch.object(purge, "datetime") as clock,
        patch.object(
            purge,
            "get_all_guilds",
            return_value=[
                ("101", "201", 5, 0),
                ("102", "202", 5, 60),
                ("103", "203", 5, 30),
            ],
        ),
    ):
        clock.now.return_value = now
        await purge.setup(bot)
        bot.add_cog.assert_awaited_once()
        cog = bot.add_cog.await_args.args[0]
        scheduler.return_value.add_job.assert_called_once_with(
            cog.purge_bot_messages, "cron", hour="*", minute=0
        )
        scheduler.return_value.start.assert_called_once()
        await cog.purge_bot_messages()

    assert bot.fetch_channel.await_args_list == [call(202), call(203)]
    channel.purge.assert_awaited_once()
    arguments = channel.purge.await_args.kwargs
    assert arguments["before"] == now - timedelta(minutes=30)
    assert arguments["check"](SimpleNamespace(author=bot_user))
    assert not arguments["check"](SimpleNamespace(author=object()))
