"""Tests for ChannelMirror — post shared narration to a spectator channel.

Story 14-2: Shared channel mirror — post shared narration block to #slabgorb
RED phase — these tests define the ChannelMirror that copies narration
embeds to a spectator-facing mirror channel.

FR39: Bot mirrors the shared narration block to a designated server text channel.

Architecture:
  - ChannelMirror wraps a target Discord text channel (e.g. #slabgorb)
  - mirror(embed) posts an embed to the mirror channel
  - mirror_text(text, turn_number) builds and posts an embed
  - Preserves embed formatting (description, title, color, fields, footer)
  - Errors are logged, never raised — mirror failures must not crash the game
  - Can be disabled (no mirror channel configured → no-op)

Acceptance criteria covered:
  AC1: Shared narration blocks can be posted to the mirror channel
  AC2: Posts preserve formatting (embeds, markdown)
  AC3: Spectators see shared blocks in real-time (async, no batching)
  AC4: Error handling for missing channel, permissions, delivery failures
"""

from __future__ import annotations

import logging
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from sidequest.discord.channel_mirror import ChannelMirror


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _mock_text_channel(channel_id=70001, name="slabgorb"):
    """Create a mock Discord text channel."""
    channel = AsyncMock()
    channel.id = channel_id
    channel.name = name
    channel.send = AsyncMock()
    return channel


def _mock_embed(title="Turn 3", description="The heroes charge forward.", color=0x9B59B6):
    """Create a mock Discord embed."""
    import nextcord

    return nextcord.Embed(title=title, description=description, color=color)


# ---------------------------------------------------------------------------
# AC1: Mirror posts shared narration to spectator channel
# ---------------------------------------------------------------------------


class TestMirrorDelivery:
    """AC1+AC3: Shared narration blocks are posted to the mirror channel."""

    @pytest.mark.asyncio
    async def test_mirror_embed_posts_to_channel(self):
        """mirror(embed) sends the embed to the mirror channel."""
        channel = _mock_text_channel()
        mirror = ChannelMirror(channel=channel)
        embed = _mock_embed()

        await mirror.mirror(embed)

        channel.send.assert_called_once()
        call_kwargs = channel.send.call_args
        assert call_kwargs.kwargs.get("embed") is not None

    @pytest.mark.asyncio
    async def test_mirror_text_builds_and_posts_embed(self):
        """mirror_text(text, turn_number) builds an embed and posts it."""
        channel = _mock_text_channel()
        mirror = ChannelMirror(channel=channel)

        await mirror.mirror_text("The goblins scatter.", turn_number=5)

        channel.send.assert_called_once()
        call_kwargs = channel.send.call_args
        sent_embed = call_kwargs.kwargs.get("embed")
        assert sent_embed is not None
        assert "The goblins scatter." in sent_embed.description

    @pytest.mark.asyncio
    async def test_mirror_text_includes_turn_number_in_title(self):
        """The mirrored embed title includes the turn number."""
        channel = _mock_text_channel()
        mirror = ChannelMirror(channel=channel)

        await mirror.mirror_text("Action happens.", turn_number=7)

        call_kwargs = channel.send.call_args
        sent_embed = call_kwargs.kwargs.get("embed")
        assert "7" in sent_embed.title

    @pytest.mark.asyncio
    async def test_mirror_called_per_turn(self):
        """Each call to mirror sends a separate message (no batching)."""
        channel = _mock_text_channel()
        mirror = ChannelMirror(channel=channel)

        await mirror.mirror(_mock_embed(title="Turn 1"))
        await mirror.mirror(_mock_embed(title="Turn 2"))

        assert channel.send.call_count == 2


# ---------------------------------------------------------------------------
# AC2: Formatting preservation
# ---------------------------------------------------------------------------


class TestFormattingPreservation:
    """AC2: Posts preserve embed formatting."""

    @pytest.mark.asyncio
    async def test_embed_description_preserved(self):
        """The embed description is passed through unchanged."""
        channel = _mock_text_channel()
        mirror = ChannelMirror(channel=channel)
        embed = _mock_embed(description="**Bold** and *italic* text.")

        await mirror.mirror(embed)

        sent_embed = channel.send.call_args.kwargs["embed"]
        assert sent_embed.description == "**Bold** and *italic* text."

    @pytest.mark.asyncio
    async def test_embed_title_preserved(self):
        """The embed title is passed through unchanged."""
        channel = _mock_text_channel()
        mirror = ChannelMirror(channel=channel)
        embed = _mock_embed(title="Combat Round 3")

        await mirror.mirror(embed)

        sent_embed = channel.send.call_args.kwargs["embed"]
        assert sent_embed.title == "Combat Round 3"

    @pytest.mark.asyncio
    async def test_embed_color_preserved(self):
        """The embed color is passed through unchanged."""
        channel = _mock_text_channel()
        mirror = ChannelMirror(channel=channel)
        embed = _mock_embed(color=0xE74C3C)

        await mirror.mirror(embed)

        sent_embed = channel.send.call_args.kwargs["embed"]
        assert sent_embed.color.value == 0xE74C3C

    @pytest.mark.asyncio
    async def test_embed_with_fields_preserved(self):
        """Embeds with inline fields are passed through with fields intact."""
        import nextcord

        channel = _mock_text_channel()
        mirror = ChannelMirror(channel=channel)
        embed = nextcord.Embed(title="Combat", description="Swords clash.", color=0xE74C3C)
        embed.add_field(name="Aldric", value="20 → 15 HP (-5)", inline=True)
        embed.add_field(name="Brynn", value="18 → 18 HP", inline=True)

        await mirror.mirror(embed)

        sent_embed = channel.send.call_args.kwargs["embed"]
        assert len(sent_embed.fields) == 2
        assert sent_embed.fields[0].name == "Aldric"

    @pytest.mark.asyncio
    async def test_embed_with_footer_preserved(self):
        """Embeds with footers are passed through with footer intact."""
        import nextcord

        channel = _mock_text_channel()
        mirror = ChannelMirror(channel=channel)
        embed = nextcord.Embed(title="Turn 1", description="The quest begins.")
        embed.set_footer(text="Genre: Low Fantasy")

        await mirror.mirror(embed)

        sent_embed = channel.send.call_args.kwargs["embed"]
        assert sent_embed.footer.text == "Genre: Low Fantasy"

    @pytest.mark.asyncio
    async def test_mirror_text_preserves_markdown(self):
        """mirror_text preserves markdown formatting in the generated embed."""
        channel = _mock_text_channel()
        mirror = ChannelMirror(channel=channel)
        markdown_text = "The **ancient door** creaks open, revealing:\n- A dark corridor\n- `Strange runes` on the walls"

        await mirror.mirror_text(markdown_text, turn_number=1)

        sent_embed = channel.send.call_args.kwargs["embed"]
        assert "**ancient door**" in sent_embed.description
        assert "- A dark corridor" in sent_embed.description
        assert "`Strange runes`" in sent_embed.description


# ---------------------------------------------------------------------------
# AC4: Error handling — mirror failures must not crash the game
# ---------------------------------------------------------------------------


class TestErrorHandling:
    """AC4: Errors are logged, never raised."""

    @pytest.mark.asyncio
    async def test_channel_send_failure_does_not_raise(self):
        """If the mirror channel send fails, no exception propagates."""
        channel = _mock_text_channel()
        channel.send = AsyncMock(side_effect=Exception("Forbidden"))
        mirror = ChannelMirror(channel=channel)

        # Should not raise
        await mirror.mirror(_mock_embed())

    @pytest.mark.asyncio
    async def test_channel_send_failure_is_logged(self, caplog):
        """Mirror delivery failures are logged as warnings."""
        channel = _mock_text_channel()
        channel.send = AsyncMock(side_effect=Exception("Forbidden"))
        mirror = ChannelMirror(channel=channel)

        with caplog.at_level(logging.WARNING):
            await mirror.mirror(_mock_embed())

        log_text = " ".join(r.message for r in caplog.records).lower()
        assert any(
            word in log_text for word in ["mirror", "fail", "error", "deliver"]
        ), f"Mirror failure should be logged, got: {log_text}"

    @pytest.mark.asyncio
    async def test_mirror_text_failure_does_not_raise(self):
        """mirror_text also swallows exceptions."""
        channel = _mock_text_channel()
        channel.send = AsyncMock(side_effect=Exception("Channel not found"))
        mirror = ChannelMirror(channel=channel)

        await mirror.mirror_text("Some narration.", turn_number=1)

    @pytest.mark.asyncio
    async def test_mirror_text_failure_is_logged(self, caplog):
        """mirror_text failures are logged."""
        channel = _mock_text_channel()
        channel.send = AsyncMock(side_effect=Exception("Rate limited"))
        mirror = ChannelMirror(channel=channel)

        with caplog.at_level(logging.WARNING):
            await mirror.mirror_text("Some narration.", turn_number=1)

        log_text = " ".join(r.message for r in caplog.records).lower()
        assert any(word in log_text for word in ["mirror", "fail", "error"])

    @pytest.mark.asyncio
    async def test_subsequent_mirrors_work_after_failure(self):
        """After a failure, the next mirror call still attempts delivery."""
        channel = _mock_text_channel()
        # First call fails, second succeeds
        channel.send = AsyncMock(side_effect=[Exception("Transient error"), None])
        mirror = ChannelMirror(channel=channel)

        await mirror.mirror(_mock_embed(title="Turn 1"))
        await mirror.mirror(_mock_embed(title="Turn 2"))

        assert channel.send.call_count == 2


# ---------------------------------------------------------------------------
# Disabled mirror (no channel configured)
# ---------------------------------------------------------------------------


class TestDisabledMirror:
    """When no mirror channel is set, operations are silent no-ops."""

    @pytest.mark.asyncio
    async def test_none_channel_mirror_is_noop(self):
        """ChannelMirror(channel=None) silently does nothing."""
        mirror = ChannelMirror(channel=None)
        # Should not raise
        await mirror.mirror(_mock_embed())

    @pytest.mark.asyncio
    async def test_none_channel_mirror_text_is_noop(self):
        """mirror_text with no channel is a no-op."""
        mirror = ChannelMirror(channel=None)
        await mirror.mirror_text("Some text.", turn_number=1)

    def test_is_enabled_property_true_when_channel_set(self):
        """is_enabled returns True when a channel is configured."""
        channel = _mock_text_channel()
        mirror = ChannelMirror(channel=channel)
        assert mirror.is_enabled is True

    def test_is_enabled_property_false_when_no_channel(self):
        """is_enabled returns False when channel is None."""
        mirror = ChannelMirror(channel=None)
        assert mirror.is_enabled is False


# ---------------------------------------------------------------------------
# Mirror embed customization
# ---------------------------------------------------------------------------


class TestMirrorEmbedCustomization:
    """Mirror adds a spectator-friendly footer to mirrored embeds."""

    @pytest.mark.asyncio
    async def test_mirror_text_embed_has_spectator_color(self):
        """Embeds built by mirror_text use a consistent color."""
        channel = _mock_text_channel()
        mirror = ChannelMirror(channel=channel)

        await mirror.mirror_text("Adventure continues.", turn_number=1)

        sent_embed = channel.send.call_args.kwargs["embed"]
        # Should have a color set (not None/default)
        assert sent_embed.color is not None

    @pytest.mark.asyncio
    async def test_mirror_text_embed_has_spectator_footer(self):
        """Embeds built by mirror_text include a spectator-mode footer."""
        channel = _mock_text_channel()
        mirror = ChannelMirror(channel=channel)

        await mirror.mirror_text("The quest continues.", turn_number=2)

        sent_embed = channel.send.call_args.kwargs["embed"]
        # Footer should indicate this is a spectator mirror
        assert sent_embed.footer is not None
        footer_text = sent_embed.footer.text.lower()
        assert any(
            word in footer_text for word in ["spectator", "mirror", "shared"]
        )
