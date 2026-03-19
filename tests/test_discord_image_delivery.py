"""Tests for Discord image delivery via RenderQueue on_complete callback.

Story 12-1: Wire RenderQueue on_complete callback to Discord image upload
Images are delivered to the game channel (not DMs).

The callback:
  - Receives a RenderResult from the RenderQueue
  - Creates a nextcord.File from the image_path
  - Sends the file to the game channel
  - Handles errors gracefully (missing file, API errors)
  - Works with all RenderTier types

Acceptance criteria covered:
  AC1: RenderQueue on_complete callback invokes Discord upload handler
  AC2: Uploaded images are sent to the game channel
  AC3: Error handling for failed uploads (invalid format, Discord API errors, etc.)
  AC4: Integration tests verify callback-to-upload flow end-to-end
"""

from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest

from sidequest.renderer.models import RenderResult, RenderTier, StageCue
from sidequest.renderer.null import NullRenderer
from sidequest.renderer.queue import CachedRenderQueue, RenderQueue


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_render_result(
    tier: RenderTier = RenderTier.SCENE_ILLUSTRATION,
    subject: str = "A ruined temple",
    image_path: Path | None = None,
) -> RenderResult:
    """Create a RenderResult for testing."""
    return RenderResult(
        image_path=image_path or Path("/tmp/test_image.png"),
        width=1024,
        height=768,
        generation_time_ms=3500,
        tier=tier,
        cue=StageCue(tier=tier, subject=subject),
        worker="test",
    )


def _mock_discord_user(user_id: int = 12345, name: str = "Player1"):
    """Create a mock Discord user with DM capabilities."""
    user = MagicMock()
    user.id = user_id
    user.name = name
    dm_channel = AsyncMock()
    dm_channel.send = AsyncMock()
    user.create_dm = AsyncMock(return_value=dm_channel)
    return user, dm_channel


def _mock_bot_with_players(player_ids: list[int] | None = None):
    """Create a mock SidequestBot with player tracking and game channel."""
    from sidequest.discord.bot import SidequestBot

    bot = SidequestBot()
    if player_ids is None:
        player_ids = [12345, 67890]
    bot.players = set(player_ids)

    # Set up game channel mock
    game_channel = AsyncMock()
    game_channel.send = AsyncMock()
    bot.game_channel = game_channel

    # Set up get_user to return mock users
    users = {}
    dm_channels = {}
    for pid in player_ids:
        user, dm = _mock_discord_user(user_id=pid, name=f"Player{pid}")
        users[pid] = user
        dm_channels[pid] = dm

    bot.get_user = MagicMock(side_effect=lambda uid: users.get(uid))
    return bot, users, dm_channels


# ---------------------------------------------------------------------------
# AC1: RenderQueue on_complete callback invokes Discord upload handler
# ---------------------------------------------------------------------------


class TestCallbackInvocation:
    """AC1: The on_complete callback triggers Discord image upload."""

    @pytest.mark.asyncio
    async def test_discord_image_callback_exists(self):
        """A DiscordImageCallback class/function must exist that can serve
        as the on_complete handler for RenderQueue."""
        from sidequest.discord.image_delivery import DiscordImageCallback

        assert DiscordImageCallback is not None

    @pytest.mark.asyncio
    async def test_callback_is_callable_with_render_result(self):
        """The callback accepts a RenderResult and returns an awaitable."""
        from sidequest.discord.image_delivery import DiscordImageCallback

        bot, _, _ = _mock_bot_with_players([12345])
        callback = DiscordImageCallback(bot)
        result = _make_render_result()

        # Should not raise — the callback must be awaitable
        await callback(result)

    @pytest.mark.asyncio
    async def test_callback_compatible_with_render_queue_signature(self):
        """The callback satisfies RenderQueue's on_complete type:
        Callable[[RenderResult], Awaitable[None]]."""
        from sidequest.discord.image_delivery import DiscordImageCallback

        bot, _, _ = _mock_bot_with_players([12345])
        callback = DiscordImageCallback(bot)

        # This must not raise a TypeError — the queue accepts the callback
        queue = RenderQueue(NullRenderer(), on_complete=callback)
        assert queue is not None

    @pytest.mark.asyncio
    async def test_callback_invoked_by_render_queue(self):
        """When RenderQueue completes a render, the Discord callback fires."""
        from sidequest.discord.image_delivery import DiscordImageCallback

        bot, users, dm_channels = _mock_bot_with_players([12345])
        callback = DiscordImageCallback(bot)

        queue = RenderQueue(NullRenderer(), on_complete=callback)
        await queue.start()

        cue = StageCue(tier=RenderTier.PORTRAIT, subject="A mysterious stranger")
        await queue.submit(cue)

        await asyncio.sleep(0.2)
        await queue.stop()

        # The game channel's send method must have been called
        bot.game_channel.send.assert_called()


# ---------------------------------------------------------------------------
# AC2: Uploaded images are sent to the configured DM channel
# ---------------------------------------------------------------------------


class TestImageDeliveryToChannel:
    """AC2: Images are sent to the game channel."""

    @pytest.mark.asyncio
    async def test_image_sent_to_game_channel(self):
        """The image is posted to the game channel."""
        from sidequest.discord.image_delivery import DiscordImageCallback

        bot, users, dm_channels = _mock_bot_with_players([12345])
        callback = DiscordImageCallback(bot)

        result = _make_render_result()
        await callback(result)

        bot.game_channel.send.assert_called_once()
        call_kwargs = bot.game_channel.send.call_args
        assert call_kwargs is not None
        assert "file" in call_kwargs.kwargs or (
            len(call_kwargs.args) > 0
        ), "send() must be called with a file argument"

    @pytest.mark.asyncio
    async def test_image_sent_once_regardless_of_player_count(self):
        """Image goes to channel once, not per-player."""
        from sidequest.discord.image_delivery import DiscordImageCallback

        player_ids = [11111, 22222, 33333, 44444]
        bot, users, dm_channels = _mock_bot_with_players(player_ids)
        callback = DiscordImageCallback(bot)

        result = _make_render_result()
        await callback(result)

        bot.game_channel.send.assert_called_once()

    @pytest.mark.asyncio
    async def test_image_file_references_correct_path(self, tmp_path):
        """The nextcord.File is created from the RenderResult's image_path."""
        from sidequest.discord.image_delivery import DiscordImageCallback

        image_file = tmp_path / "test_scene.png"
        image_file.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 100)

        bot, users, dm_channels = _mock_bot_with_players([12345])
        callback = DiscordImageCallback(bot)

        result = _make_render_result(image_path=image_file)
        await callback(result)

        call_kwargs = bot.game_channel.send.call_args
        assert call_kwargs is not None
        file_arg = call_kwargs.kwargs.get("file")
        assert file_arg is not None, "send() must be called with file= keyword"
        assert str(image_file) in str(file_arg.fp) or image_file.name in str(
            file_arg.filename or ""
        )

    @pytest.mark.asyncio
    async def test_all_render_tiers_delivered(self):
        """Every RenderTier type is delivered — no tier is silently skipped."""
        from sidequest.discord.image_delivery import DiscordImageCallback

        bot, users, dm_channels = _mock_bot_with_players([12345])
        callback = DiscordImageCallback(bot)

        for tier in RenderTier:
            bot.game_channel.send.reset_mock()
            result = _make_render_result(tier=tier, subject=f"Test {tier.value}")
            await callback(result)
            bot.game_channel.send.assert_called_once(), (
                f"Tier {tier.value} was not delivered"
            )

    @pytest.mark.asyncio
    async def test_no_game_channel_logs_warning(self, caplog):
        """If no game channel is set, log a warning and don't crash."""
        from sidequest.discord.image_delivery import DiscordImageCallback

        bot, users, dm_channels = _mock_bot_with_players([12345])
        bot.game_channel = None
        callback = DiscordImageCallback(bot)

        result = _make_render_result()
        with caplog.at_level(logging.WARNING):
            await callback(result)

        assert any("game channel" in r.message.lower() for r in caplog.records)


# ---------------------------------------------------------------------------
# AC3: Error handling for failed uploads
# ---------------------------------------------------------------------------


class TestErrorHandling:
    """AC3: Failed uploads are handled gracefully without crashing."""

    @pytest.mark.asyncio
    async def test_missing_image_file_logged_not_crashed(self, caplog):
        """If image_path does not exist, log a warning and don't crash."""
        from sidequest.discord.image_delivery import DiscordImageCallback

        bot, users, dm_channels = _mock_bot_with_players([12345])
        callback = DiscordImageCallback(bot)

        result = _make_render_result(
            image_path=Path("/nonexistent/path/image.png")
        )

        with caplog.at_level(logging.WARNING):
            await callback(result)

        # Should log a warning, not raise
        assert any(
            "image" in record.message.lower() or "file" in record.message.lower()
            for record in caplog.records
            if record.levelno >= logging.WARNING
        ), "Missing image file should produce a WARNING log"

    @pytest.mark.asyncio
    async def test_channel_send_failure_logged(self, caplog):
        """If sending to game channel fails, log a warning."""
        from sidequest.discord.image_delivery import DiscordImageCallback

        bot, users, dm_channels = _mock_bot_with_players([12345])
        bot.game_channel.send = AsyncMock(
            side_effect=Exception("Discord API error")
        )
        callback = DiscordImageCallback(bot)

        result = _make_render_result()
        with caplog.at_level(logging.WARNING):
            await callback(result)

        assert any(
            record.levelno >= logging.WARNING for record in caplog.records
        ), "Channel send errors should be logged"

    @pytest.mark.asyncio
    async def test_callback_error_does_not_crash_render_queue(self):
        """A failing callback must not crash the RenderQueue worker.
        The queue should continue processing subsequent cues."""
        from sidequest.discord.image_delivery import DiscordImageCallback

        bot, users, dm_channels = _mock_bot_with_players([12345])

        call_count = 0
        original_callback = DiscordImageCallback(bot)

        async def flaky_callback(result: RenderResult) -> None:
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                raise RuntimeError("Discord API exploded")
            await original_callback(result)

        queue = RenderQueue(NullRenderer(), on_complete=flaky_callback)
        await queue.start()

        await queue.submit(
            StageCue(tier=RenderTier.PORTRAIT, subject="Will fail callback")
        )
        await queue.submit(
            StageCue(tier=RenderTier.PORTRAIT, subject="Should still work")
        )

        await asyncio.sleep(0.3)
        await queue.stop()

        assert call_count == 2, "Queue must continue processing after callback error"
        bot.game_channel.send.assert_called()

    @pytest.mark.asyncio
    async def test_errors_are_logged_not_swallowed(self, caplog):
        """Errors must produce log output, not be silently swallowed."""
        from sidequest.discord.image_delivery import DiscordImageCallback

        bot, users, dm_channels = _mock_bot_with_players([12345])
        bot.game_channel.send = AsyncMock(
            side_effect=Exception("Rate limited by Discord")
        )
        callback = DiscordImageCallback(bot)

        result = _make_render_result()
        with caplog.at_level(logging.WARNING):
            await callback(result)

        assert len(caplog.records) > 0, (
            "Errors must be logged, not silently swallowed"
        )
        assert any(
            record.levelno >= logging.WARNING for record in caplog.records
        ), "Delivery errors should be logged at WARNING or higher"


# ---------------------------------------------------------------------------
# AC4: Integration tests — full pipeline
# ---------------------------------------------------------------------------


class TestIntegrationPipeline:
    """AC4: End-to-end: submit cue → render → on_complete → channel send."""

    @pytest.mark.asyncio
    async def test_full_pipeline_with_render_queue(self):
        """Submit a cue to RenderQueue, verify the image reaches game channel."""
        from sidequest.discord.image_delivery import DiscordImageCallback

        bot, users, dm_channels = _mock_bot_with_players([12345, 67890])
        callback = DiscordImageCallback(bot)

        queue = RenderQueue(NullRenderer(), on_complete=callback)
        await queue.start()

        await queue.submit(
            StageCue(tier=RenderTier.LANDSCAPE, subject="A vast desert")
        )

        await asyncio.sleep(0.2)
        await queue.stop()

        bot.game_channel.send.assert_called_once()

    @pytest.mark.asyncio
    async def test_full_pipeline_with_cached_render_queue(self):
        """Submit a cue to CachedRenderQueue, verify delivery works identically."""
        from sidequest.discord.image_delivery import DiscordImageCallback

        bot, users, dm_channels = _mock_bot_with_players([12345])
        callback = DiscordImageCallback(bot)

        cache = MagicMock()
        cache.get = MagicMock(return_value=None)
        cache.put = MagicMock()

        queue = CachedRenderQueue(
            NullRenderer(), cache=cache, on_complete=callback
        )
        await queue.start()

        await queue.submit(
            StageCue(tier=RenderTier.SCENE_ILLUSTRATION, subject="Magic portal")
        )

        await asyncio.sleep(0.2)
        await queue.stop()

        bot.game_channel.send.assert_called_once()

    @pytest.mark.asyncio
    async def test_multiple_renders_multiple_deliveries(self):
        """Multiple renders each trigger separate channel posts."""
        from sidequest.discord.image_delivery import DiscordImageCallback

        bot, users, dm_channels = _mock_bot_with_players([12345, 67890])
        callback = DiscordImageCallback(bot)

        queue = RenderQueue(NullRenderer(), on_complete=callback)
        await queue.start()

        for subject in ["Scene one", "Scene two", "Scene three"]:
            await queue.submit(
                StageCue(tier=RenderTier.SCENE_ILLUSTRATION, subject=subject)
            )

        await asyncio.sleep(0.3)
        await queue.stop()

        assert bot.game_channel.send.call_count == 3

    @pytest.mark.asyncio
    async def test_cached_hit_still_delivers(self):
        """A cache hit in CachedRenderQueue still triggers the callback."""
        from sidequest.discord.image_delivery import DiscordImageCallback

        bot, users, dm_channels = _mock_bot_with_players([12345])
        callback = DiscordImageCallback(bot)

        cached_result = _make_render_result(subject="Cached scene")

        cache = MagicMock()
        cache.get = MagicMock(return_value=cached_result)
        cache.put = MagicMock()

        queue = CachedRenderQueue(
            NullRenderer(), cache=cache, on_complete=callback
        )
        await queue.start()

        await queue.submit(
            StageCue(
                tier=RenderTier.SCENE_ILLUSTRATION, subject="Cached scene"
            )
        )

        await asyncio.sleep(0.2)
        await queue.stop()

        bot.game_channel.send.assert_called_once()


# ---------------------------------------------------------------------------
# AC5: NullRenderer placeholder — text fallback when no GPU
# ---------------------------------------------------------------------------


class TestNullRendererPlaceholder:
    """When NullRenderer produces a non-renderable image, a text placeholder
    is sent to the game channel so players see what would have been rendered."""

    @pytest.mark.asyncio
    async def test_null_renderer_sends_placeholder(self):
        """NullRenderer's /dev/null path triggers placeholder text, not silence."""
        from sidequest.discord.image_delivery import DiscordImageCallback

        bot, _, _ = _mock_bot_with_players([12345])
        callback = DiscordImageCallback(bot)

        result = _make_render_result(image_path=Path("/dev/null"))
        await callback(result)

        bot.game_channel.send.assert_called_once()
        content = bot.game_channel.send.call_args.kwargs.get("content", "")
        assert "no renderer active" in content.lower()

    @pytest.mark.asyncio
    async def test_placeholder_contains_tier_label(self):
        """Placeholder includes human-readable tier label (e.g. 'Combat')."""
        from sidequest.discord.image_delivery import DiscordImageCallback

        bot, _, _ = _mock_bot_with_players([12345])
        callback = DiscordImageCallback(bot)

        result = _make_render_result(
            tier=RenderTier.TACTICAL_SKETCH,
            subject="Knight vs Dragon",
            image_path=Path("/dev/null"),
        )
        await callback(result)

        content = bot.game_channel.send.call_args.kwargs.get("content", "")
        assert "Battlefield" in content

    @pytest.mark.asyncio
    async def test_placeholder_contains_subject(self):
        """Placeholder includes the cue subject text."""
        from sidequest.discord.image_delivery import DiscordImageCallback

        bot, _, _ = _mock_bot_with_players([12345])
        callback = DiscordImageCallback(bot)

        result = _make_render_result(
            subject="A mysterious portal",
            image_path=Path("/dev/null"),
        )
        await callback(result)

        content = bot.game_channel.send.call_args.kwargs.get("content", "")
        assert "A mysterious portal" in content

    @pytest.mark.asyncio
    async def test_placeholder_for_missing_file(self):
        """Nonexistent image path also triggers placeholder."""
        from sidequest.discord.image_delivery import DiscordImageCallback

        bot, _, _ = _mock_bot_with_players([12345])
        callback = DiscordImageCallback(bot)

        result = _make_render_result(image_path=Path("/nonexistent/image.png"))
        await callback(result)

        bot.game_channel.send.assert_called_once()
        content = bot.game_channel.send.call_args.kwargs.get("content", "")
        assert "no renderer active" in content.lower()

    @pytest.mark.asyncio
    async def test_placeholder_for_empty_file(self, tmp_path):
        """Zero-byte image file triggers placeholder."""
        from sidequest.discord.image_delivery import DiscordImageCallback

        empty_file = tmp_path / "empty.png"
        empty_file.write_bytes(b"")

        bot, _, _ = _mock_bot_with_players([12345])
        callback = DiscordImageCallback(bot)

        result = _make_render_result(image_path=empty_file)
        await callback(result)

        bot.game_channel.send.assert_called_once()
        content = bot.game_channel.send.call_args.kwargs.get("content", "")
        assert "no renderer active" in content.lower()

    @pytest.mark.asyncio
    async def test_placeholder_no_file_kwarg(self):
        """Placeholder sends text only — no file attachment."""
        from sidequest.discord.image_delivery import DiscordImageCallback

        bot, _, _ = _mock_bot_with_players([12345])
        callback = DiscordImageCallback(bot)

        result = _make_render_result(image_path=Path("/dev/null"))
        await callback(result)

        call_kwargs = bot.game_channel.send.call_args.kwargs
        assert "file" not in call_kwargs, "Placeholder should not include a file"

    @pytest.mark.asyncio
    async def test_placeholder_via_render_queue(self):
        """NullRenderer through RenderQueue sends placeholder to channel."""
        from sidequest.discord.image_delivery import DiscordImageCallback

        bot, _, _ = _mock_bot_with_players([12345])
        callback = DiscordImageCallback(bot)

        queue = RenderQueue(NullRenderer(), on_complete=callback)
        await queue.start()

        await queue.submit(
            StageCue(tier=RenderTier.LANDSCAPE, subject="A foggy moor")
        )

        await asyncio.sleep(0.2)
        await queue.stop()

        bot.game_channel.send.assert_called_once()
        content = bot.game_channel.send.call_args.kwargs.get("content", "")
        assert "Landscape" in content
        assert "A foggy moor" in content


# ---------------------------------------------------------------------------
# Rule enforcement: Python lang-review checklist
# ---------------------------------------------------------------------------


class TestRuleEnforcement:
    """Tests that enforce Python lang-review rules on the implementation."""

    @pytest.mark.asyncio
    async def test_callback_has_type_annotations(self):
        """Rule #3: Public interfaces must have type annotations.
        The callback class/function must have annotated parameters and return."""
        from sidequest.discord.image_delivery import DiscordImageCallback
        import inspect

        # Check __call__ or __init__ has annotations
        if hasattr(DiscordImageCallback, "__call__"):
            sig = inspect.signature(DiscordImageCallback.__call__)
            # 'result' parameter should be annotated
            params = {
                k: v
                for k, v in sig.parameters.items()
                if k != "self"
            }
            for name, param in params.items():
                assert param.annotation != inspect.Parameter.empty, (
                    f"Parameter '{name}' on __call__ must have a type annotation"
                )

    @pytest.mark.asyncio
    async def test_callback_uses_pathlib_not_strings(self):
        """Rule #5: New code should use pathlib.Path, not string paths.
        Verify the callback references image_path as a Path object."""
        from sidequest.discord.image_delivery import DiscordImageCallback
        import inspect

        source = inspect.getsource(DiscordImageCallback)
        # Should not contain string path manipulation
        assert 'os.path.join' not in source, (
            "Use pathlib.Path, not os.path.join"
        )
        assert '+ "/"' not in source and "+ '/' " not in source, (
            "Use pathlib.Path / operator, not string concatenation"
        )

    @pytest.mark.asyncio
    async def test_no_blocking_calls_in_async_callback(self):
        """Rule #9: No blocking calls inside async functions.
        The callback must not use blocking file I/O or time.sleep."""
        from sidequest.discord.image_delivery import DiscordImageCallback
        import inspect

        source = inspect.getsource(DiscordImageCallback)
        assert "time.sleep" not in source, (
            "Blocking time.sleep in async callback"
        )
        # open() without aiofiles is acceptable for small image files,
        # but requests.get is not
        assert "requests.get" not in source, (
            "Blocking requests.get in async callback"
        )

    @pytest.mark.asyncio
    async def test_module_has_logger(self):
        """Rule #4: Modules with error handling must have logging.
        The image_delivery module must set up a logger."""
        import sidequest.discord.image_delivery as mod

        assert hasattr(mod, "logger") or hasattr(mod, "log"), (
            "Module must define a logger for error path logging"
        )
