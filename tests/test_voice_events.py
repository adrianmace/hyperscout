from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import discord
import pytest

from hyperscout.cogs.voice_events import VoiceEventsCog


class TestVoiceEvents:
    @pytest.fixture(autouse=True)
    def mock_record_post(self, monkeypatch):
        self.record_post = AsyncMock()
        monkeypatch.setattr(
            "hyperscout.cogs.voice_events.record_guild_post", self.record_post
        )

    def setup_method(self):
        self.afk = SimpleNamespace(id=1)
        self.voice = SimpleNamespace(id=2, name="Voice (general)")
        self.member = MagicMock(
            spec=discord.Member,
            id=42,
            display_name="Member [42]",
            guild=SimpleNamespace(id=101, afk_channel=self.afk),
        )
        self.posted_at = datetime(2026, 12, 6, tzinfo=UTC)
        self.destination = MagicMock(
            send=AsyncMock(
                return_value=SimpleNamespace(guild=self.member.guild, created_at=self.posted_at)
            )
        )
        self.bot = SimpleNamespace(
            user=object(), fetch_channel=AsyncMock(return_value=self.destination)
        )
        self.cog = VoiceEventsCog(self.bot)

    async def test_voice_transitions_trigger_notifications(self):
        other_voice = SimpleNamespace(id=3)
        scenarios = [
            (None, self.voice, True),
            (self.afk, self.voice, True),
            (None, self.afk, False),
            (self.voice, self.afk, False),
            (self.voice, None, False),
            (self.voice, other_voice, False),
            (self.voice, self.voice, False),
        ]

        for before_channel, after_channel, should_notify in scenarios:
            before = MagicMock(spec=discord.VoiceState, channel=before_channel)
            after = MagicMock(spec=discord.VoiceState, channel=after_channel)
            with patch.object(self.cog, "send_join_message") as send:
                await self.cog.on_voice_state_update(self.member, before, after)
                if should_notify:
                    send.assert_awaited_once_with(self.member, before, after)
                else:
                    send.assert_not_awaited()

    async def test_unconfigured_guild_skips_fetching_destination(self):
        with patch(
            "hyperscout.cogs.voice_events.get_guild_by_id", return_value=None
        ) as lookup:
            await self.cog.on_voice_state_update(
                self.member,
                MagicMock(spec=discord.VoiceState, channel=None),
                MagicMock(spec=discord.VoiceState, channel=self.voice),
            )

        lookup.assert_awaited_once_with(101)
        self.bot.fetch_channel.assert_not_awaited()

    async def test_only_matching_bot_message_suppresses_notification(self):
        message = "Member [42] joined Voice (general)!"
        for author, should_send in [(object(), True), (self.bot.user, False)]:
            self.destination.send.reset_mock()
            self.record_post.reset_mock()
            self.destination.history.return_value.__aiter__.return_value = [
                SimpleNamespace(author=author, content=message)
            ]

            with (
                patch(
                    "hyperscout.cogs.voice_events.get_guild_by_id",
                    return_value=("101", "201", 5, 60),
                ),
                patch(
                    "hyperscout.cogs.voice_events.random.choice",
                    return_value="joined",
                ),
            ):
                await self.cog.on_voice_state_update(
                    self.member,
                    MagicMock(spec=discord.VoiceState, channel=None),
                    MagicMock(spec=discord.VoiceState, channel=self.voice),
                )

            if should_send:
                self.destination.send.assert_awaited_once()
                args, kwargs = self.destination.send.await_args
                assert args == (message,)
                assert kwargs["allowed_mentions"].to_dict() == {"parse": []}
                self.record_post.assert_awaited_once_with(101, self.posted_at)
            else:
                self.destination.send.assert_not_awaited()
                self.record_post.assert_not_awaited()


async def test_registered_cog_sends_without_reading_history_if_spam_protection_is_disabled():
    from hyperscout.cogs import voice_events

    destination = MagicMock(send=AsyncMock(return_value=SimpleNamespace(guild=None)))
    bot = SimpleNamespace(
        add_cog=AsyncMock(), fetch_channel=AsyncMock(return_value=destination)
    )
    member = MagicMock(
        spec=discord.Member,
        id=42,
        display_name="Member",
        guild=SimpleNamespace(id=101, afk_channel=None),
    )
    channel = SimpleNamespace(id=2, name="General")
    with (
        patch.object(
            voice_events, "get_guild_by_id", return_value=("101", "201", 0, 60)
        ),
        patch.object(voice_events.random, "choice", return_value="joined"),
    ):
        await voice_events.setup(bot)
        bot.add_cog.assert_awaited_once()
        cog = bot.add_cog.await_args.args[0]
        await cog.on_voice_state_update(
            member,
            MagicMock(spec=discord.VoiceState, channel=None),
            MagicMock(spec=discord.VoiceState, channel=channel),
        )

    bot.fetch_channel.assert_awaited_once_with(201)
    destination.history.assert_not_called()
    destination.send.assert_awaited_once()
    assert destination.send.await_args.args == ("Member joined General!",)
