"""Tests for scene illustration delivery in Discord DMs.

Story 12-2: Scene illustrations embedded inline with narration in DMs
RED phase — these tests define the scene illustration delivery behavior
that builds on 12-1's DiscordImageCallback.

The scene illustration delivery:
  - Sends images with descriptive embeds (title from StageCue.subject)
  - Includes tier-appropriate formatting (landscape, scene illustration, tactical sketch)
  - Handles multiple images per turn (SceneInterpreter produces up to 2 cues)
  - Maintains ordering: narration arrives before images

Acceptance criteria covered:
  AC1: Scene illustration arrives in DM after (not before) the narration it illustrates
  AC2: Image includes context (embed title or filename) indicating what it depicts
  AC3: Multiple images from one turn (up to 2 cues) both arrive
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, call

import pytest

from sidequest.renderer.models import RenderResult, RenderTier, StageCue
from sidequest.renderer.null import NullRenderer
from sidequest.renderer.queue import RenderQueue


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_render_result(
    tier: RenderTier = RenderTier.SCENE_ILLUSTRATION,
    subject: str = "A ruined temple shrouded in mist",
    location: str = "Temple of the Lost",
    image_path: Path | None = None,
) -> RenderResult:
    """Create a RenderResult for testing scene illustration delivery."""
    return RenderResult(
        image_path=image_path or Path("/tmp/test_image.png"),
        width=1024,
        height=768,
        generation_time_ms=3500,
        tier=tier,
        cue=StageCue(
            tier=tier,
            subject=subject,
            location=location,
        ),
        worker="test",
    )


def _mock_bot_with_players(player_ids: list[int] | None = None):
    """Create a mock SidequestBot with player tracking."""
    from sidequest.discord.bot import SidequestBot

    bot = SidequestBot()
    if player_ids is None:
        player_ids = [12345, 67890]
    bot.players = set(player_ids)

    users = {}
    dm_channels = {}
    for pid in player_ids:
        user = MagicMock()
        user.id = pid
        user.name = f"Player{pid}"
        dm_channel = AsyncMock()
        dm_channel.send = AsyncMock()
        user.create_dm = AsyncMock(return_value=dm_channel)
        users[pid] = user
        dm_channels[pid] = dm_channel

    bot.get_user = MagicMock(side_effect=lambda uid: users.get(uid))
    return bot, users, dm_channels


# ---------------------------------------------------------------------------
# AC1: Scene illustration arrives after narration
# ---------------------------------------------------------------------------


class TestNarrationBeforeImage:
    """AC1: Images arrive after their associated narration."""

    @pytest.mark.asyncio
    async def test_callback_does_not_send_narration(self):
        """The image callback is fire-and-forget — it sends only the image,
        not the narration. Narration is handled by _deliver_narration."""
        from sidequest.discord.image_delivery import DiscordImageCallback

        bot, users, dm_channels = _mock_bot_with_players([12345])
        callback = DiscordImageCallback(bot)

        result = _make_render_result()
        await callback(result)

        # The callback should send the image (with embed), not narration text
        send_calls = dm_channels[12345].send.call_args_list
        assert len(send_calls) >= 1, "At least one send call expected"
        for c in send_calls:
            # Should not contain plain narration text (that's _deliver_narration's job)
            content = c.kwargs.get("content", c.args[0] if c.args else None)
            if content:
                assert "Turn" not in str(content), (
                    "Image callback should not send turn narration"
                )

    @pytest.mark.asyncio
    async def test_image_delivery_is_independent_of_narration(self):
        """The image callback works standalone — it doesn't depend on
        _deliver_narration having been called first."""
        from sidequest.discord.image_delivery import DiscordImageCallback

        bot, users, dm_channels = _mock_bot_with_players([12345])
        callback = DiscordImageCallback(bot)

        result = _make_render_result()
        # Call directly without any prior narration delivery
        await callback(result)

        dm_channels[12345].send.assert_called_once()


# ---------------------------------------------------------------------------
# AC2: Image includes context indicating what it depicts
# ---------------------------------------------------------------------------


class TestImageContext:
    """AC2: Images include descriptive context (embed title or caption)."""

    @pytest.mark.asyncio
    async def test_image_sent_with_embed(self):
        """The image must be sent with a nextcord.Embed, not just a raw file."""
        from sidequest.discord.image_delivery import DiscordImageCallback
        import nextcord

        bot, users, dm_channels = _mock_bot_with_players([12345])
        callback = DiscordImageCallback(bot)

        result = _make_render_result(subject="A crumbling watchtower")
        await callback(result)

        call_kwargs = dm_channels[12345].send.call_args.kwargs
        assert "embed" in call_kwargs, (
            "Image must be sent with an embed for context"
        )
        embed = call_kwargs["embed"]
        assert isinstance(embed, nextcord.Embed), (
            "embed must be a nextcord.Embed instance"
        )

    @pytest.mark.asyncio
    async def test_embed_contains_subject_description(self):
        """The embed title or description contains the StageCue subject."""
        from sidequest.discord.image_delivery import DiscordImageCallback

        bot, users, dm_channels = _mock_bot_with_players([12345])
        callback = DiscordImageCallback(bot)

        result = _make_render_result(subject="A vast desert under twin moons")
        await callback(result)

        call_kwargs = dm_channels[12345].send.call_args.kwargs
        embed = call_kwargs["embed"]
        # Subject should appear in either title or description
        embed_text = f"{embed.title or ''} {embed.description or ''}".lower()
        assert "desert" in embed_text or "twin moons" in embed_text, (
            f"Embed must contain subject description. Got: title={embed.title!r}, "
            f"description={embed.description!r}"
        )

    @pytest.mark.asyncio
    async def test_embed_includes_location_when_available(self):
        """When the StageCue has a location, it appears in the embed."""
        from sidequest.discord.image_delivery import DiscordImageCallback

        bot, users, dm_channels = _mock_bot_with_players([12345])
        callback = DiscordImageCallback(bot)

        result = _make_render_result(
            subject="Ancient ruins",
            location="The Forgotten Valley",
        )
        await callback(result)

        call_kwargs = dm_channels[12345].send.call_args.kwargs
        embed = call_kwargs["embed"]
        embed_text = (
            f"{embed.title or ''} {embed.description or ''} "
            f"{' '.join(f.value for f in embed.fields) if embed.fields else ''}"
        ).lower()
        assert "forgotten valley" in embed_text, (
            f"Embed should include location. Got embed text: {embed_text}"
        )

    @pytest.mark.asyncio
    async def test_embed_still_includes_file(self):
        """Even with an embed, the file must still be attached."""
        from sidequest.discord.image_delivery import DiscordImageCallback

        bot, users, dm_channels = _mock_bot_with_players([12345])
        callback = DiscordImageCallback(bot)

        result = _make_render_result()
        await callback(result)

        call_kwargs = dm_channels[12345].send.call_args.kwargs
        assert "file" in call_kwargs, (
            "Image file must still be attached alongside embed"
        )
        assert "embed" in call_kwargs, (
            "Embed must be present alongside file"
        )

    @pytest.mark.asyncio
    async def test_scene_tiers_get_contextual_embeds(self):
        """SCENE_ILLUSTRATION, LANDSCAPE, and TACTICAL_SKETCH all get embeds."""
        from sidequest.discord.image_delivery import DiscordImageCallback

        scene_tiers = [
            RenderTier.SCENE_ILLUSTRATION,
            RenderTier.LANDSCAPE,
            RenderTier.TACTICAL_SKETCH,
        ]

        for tier in scene_tiers:
            bot, users, dm_channels = _mock_bot_with_players([12345])
            callback = DiscordImageCallback(bot)

            result = _make_render_result(tier=tier, subject=f"Test {tier.value}")
            await callback(result)

            call_kwargs = dm_channels[12345].send.call_args.kwargs
            assert "embed" in call_kwargs, (
                f"Tier {tier.value} must include an embed"
            )

    @pytest.mark.asyncio
    async def test_all_tiers_get_embeds(self):
        """All RenderTier types should get contextual embeds, not just scene tiers."""
        from sidequest.discord.image_delivery import DiscordImageCallback

        for tier in RenderTier:
            bot, users, dm_channels = _mock_bot_with_players([12345])
            callback = DiscordImageCallback(bot)

            result = _make_render_result(tier=tier, subject=f"Test {tier.value}")
            await callback(result)

            call_kwargs = dm_channels[12345].send.call_args.kwargs
            assert "embed" in call_kwargs, (
                f"Tier {tier.value} must include an embed for context"
            )

    @pytest.mark.asyncio
    async def test_embed_without_location_still_works(self):
        """If location is empty, embed still has subject but no location field."""
        from sidequest.discord.image_delivery import DiscordImageCallback

        bot, users, dm_channels = _mock_bot_with_players([12345])
        callback = DiscordImageCallback(bot)

        result = _make_render_result(subject="Magical explosion", location="")
        await callback(result)

        call_kwargs = dm_channels[12345].send.call_args.kwargs
        embed = call_kwargs["embed"]
        embed_text = f"{embed.title or ''} {embed.description or ''}".lower()
        assert "explosion" in embed_text, (
            "Embed should still have subject even without location"
        )


# ---------------------------------------------------------------------------
# AC3: Multiple images from one turn both arrive
# ---------------------------------------------------------------------------


class TestMultipleImagesPerTurn:
    """AC3: SceneInterpreter can produce up to 2 cues; both must be delivered."""

    @pytest.mark.asyncio
    async def test_two_cues_both_delivered_via_queue(self):
        """Two StageCues submitted to RenderQueue both produce image deliveries."""
        from sidequest.discord.image_delivery import DiscordImageCallback

        bot, users, dm_channels = _mock_bot_with_players([12345])
        callback = DiscordImageCallback(bot)

        queue = RenderQueue(NullRenderer(), on_complete=callback)
        await queue.start()

        # Submit two cues (SceneInterpreter max is 2)
        await queue.submit(
            StageCue(tier=RenderTier.LANDSCAPE, subject="A misty forest clearing")
        )
        await queue.submit(
            StageCue(
                tier=RenderTier.SCENE_ILLUSTRATION,
                subject="A glowing magical rune",
            )
        )

        await asyncio.sleep(0.3)
        await queue.stop()

        # Both images should be delivered
        assert dm_channels[12345].send.call_count == 2, (
            "Both cues must produce separate image deliveries"
        )

    @pytest.mark.asyncio
    async def test_two_images_to_multiple_players(self):
        """Two images × 4 players = 8 total DM sends."""
        from sidequest.discord.image_delivery import DiscordImageCallback

        player_ids = [11111, 22222, 33333, 44444]
        bot, users, dm_channels = _mock_bot_with_players(player_ids)
        callback = DiscordImageCallback(bot)

        queue = RenderQueue(NullRenderer(), on_complete=callback)
        await queue.start()

        await queue.submit(
            StageCue(tier=RenderTier.LANDSCAPE, subject="Scene one")
        )
        await queue.submit(
            StageCue(tier=RenderTier.TACTICAL_SKETCH, subject="Scene two")
        )

        await asyncio.sleep(0.3)
        await queue.stop()

        for pid in player_ids:
            assert dm_channels[pid].send.call_count == 2, (
                f"Player {pid} should receive 2 images"
            )

    @pytest.mark.asyncio
    async def test_each_image_has_distinct_context(self):
        """Each image in a multi-cue turn has its own embed with the correct subject."""
        from sidequest.discord.image_delivery import DiscordImageCallback

        bot, users, dm_channels = _mock_bot_with_players([12345])
        callback = DiscordImageCallback(bot)

        queue = RenderQueue(NullRenderer(), on_complete=callback)
        await queue.start()

        await queue.submit(
            StageCue(tier=RenderTier.LANDSCAPE, subject="Moonlit castle")
        )
        await queue.submit(
            StageCue(
                tier=RenderTier.SCENE_ILLUSTRATION,
                subject="Dragon in flight",
            )
        )

        await asyncio.sleep(0.3)
        await queue.stop()

        calls = dm_channels[12345].send.call_args_list
        assert len(calls) == 2, "Should have 2 sends"

        # Each send should have an embed with its own subject
        embeds_text = []
        for c in calls:
            embed = c.kwargs.get("embed")
            assert embed is not None, "Each image send must have an embed"
            text = f"{embed.title or ''} {embed.description or ''}".lower()
            embeds_text.append(text)

        assert any("castle" in t or "moonlit" in t for t in embeds_text), (
            "First image embed should reference 'castle' or 'moonlit'"
        )
        assert any("dragon" in t for t in embeds_text), (
            "Second image embed should reference 'dragon'"
        )

    @pytest.mark.asyncio
    async def test_single_cue_still_works(self):
        """A turn with only one cue (common case) still delivers correctly."""
        from sidequest.discord.image_delivery import DiscordImageCallback

        bot, users, dm_channels = _mock_bot_with_players([12345])
        callback = DiscordImageCallback(bot)

        queue = RenderQueue(NullRenderer(), on_complete=callback)
        await queue.start()

        await queue.submit(
            StageCue(tier=RenderTier.LANDSCAPE, subject="A quiet village at dawn")
        )

        await asyncio.sleep(0.2)
        await queue.stop()

        assert dm_channels[12345].send.call_count == 1
        call_kwargs = dm_channels[12345].send.call_args.kwargs
        assert "embed" in call_kwargs, "Single cue should still get an embed"
        assert "file" in call_kwargs, "Single cue should still have a file"
