"""Tests for MusicGenBackend — AI music generation via Meta's MusicGen model.

Story 5-9: MusicGen AI generation backend + worker
RED phase — tests for the MusicGenBackend wrapper around MusicGen.

Acceptance criteria covered:
  - Implements AudioBackend protocol (name, play, warm_up, shutdown, supports_lane)
  - generate(prompt, duration_seconds) -> Path produces audio from text
  - play(cue) generates from cue mood/description, returns AudioResult
  - Worker pattern: generation in background (doesn't block game loop)
  - warm_up() loads model to GPU, shutdown() releases it
  - supports_lane: MUSIC yes, SFX no (generative music, not effects)
  - GPU memory tracking: reports estimated memory usage
  - Handles model load failures gracefully
  - Output is a valid audio file path (temp dir)
  - Generation timeout (don't block forever)
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

from sidequest.audio.models import AudioCue, AudioLane, AudioResult, MoodCategory
from sidequest.audio.musicgen_backend import MusicGenBackend
from sidequest.audio.protocol import AudioBackend


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def backend() -> MusicGenBackend:
    """A MusicGenBackend with the model mocked out."""
    return MusicGenBackend()


@pytest.fixture
def music_cue() -> AudioCue:
    return AudioCue(
        lane=AudioLane.MUSIC,
        mood=MoodCategory.COMBAT,
        intensity=0.8,
        subject="epic battle orchestral",
    )


@pytest.fixture
def sfx_cue() -> AudioCue:
    return AudioCue(
        lane=AudioLane.SFX,
        sfx_id="sword_clash",
    )


# ---------------------------------------------------------------------------
# Protocol conformance
# ---------------------------------------------------------------------------


class TestMusicGenBackendProtocol:
    """MusicGenBackend implements the AudioBackend ABC."""

    def test_is_audio_backend_subclass(self):
        assert issubclass(MusicGenBackend, AudioBackend)

    def test_instantiates(self, backend: MusicGenBackend):
        assert isinstance(backend, AudioBackend)

    def test_name_is_musicgen(self, backend: MusicGenBackend):
        assert backend.name == "musicgen"

    def test_has_play_method(self, backend: MusicGenBackend):
        assert callable(getattr(backend, "play", None))

    def test_has_warm_up_method(self, backend: MusicGenBackend):
        assert callable(getattr(backend, "warm_up", None))

    def test_has_shutdown_method(self, backend: MusicGenBackend):
        assert callable(getattr(backend, "shutdown", None))

    def test_has_supports_lane_method(self, backend: MusicGenBackend):
        assert callable(getattr(backend, "supports_lane", None))


# ---------------------------------------------------------------------------
# supports_lane — MUSIC yes, SFX no
# ---------------------------------------------------------------------------


class TestSupportsLane:
    """MusicGen generates music, not sound effects."""

    def test_supports_music(self, backend: MusicGenBackend):
        assert backend.supports_lane(AudioLane.MUSIC) is True

    def test_does_not_support_sfx(self, backend: MusicGenBackend):
        assert backend.supports_lane(AudioLane.SFX) is False


# ---------------------------------------------------------------------------
# warm_up — loads model to GPU
# ---------------------------------------------------------------------------


class TestWarmUp:
    """warm_up() loads the MusicGen model into GPU memory."""

    @pytest.mark.asyncio
    async def test_warm_up_loads_model(self, backend: MusicGenBackend):
        with patch.object(backend, "_load_model", new_callable=AsyncMock) as mock_load:
            await backend.warm_up()
            mock_load.assert_called_once()

    @pytest.mark.asyncio
    async def test_warm_up_sets_ready_flag(self, backend: MusicGenBackend):
        with patch.object(backend, "_load_model", new_callable=AsyncMock):
            assert backend.is_ready is False
            await backend.warm_up()
            assert backend.is_ready is True

    @pytest.mark.asyncio
    async def test_warm_up_handles_load_failure(self, backend: MusicGenBackend):
        with patch.object(
            backend,
            "_load_model",
            new_callable=AsyncMock,
            side_effect=RuntimeError("CUDA out of memory"),
        ):
            with pytest.raises(RuntimeError, match="CUDA out of memory"):
                await backend.warm_up()
            assert backend.is_ready is False

    @pytest.mark.asyncio
    async def test_warm_up_idempotent(self, backend: MusicGenBackend):
        """Calling warm_up twice doesn't reload."""
        with patch.object(backend, "_load_model", new_callable=AsyncMock) as mock_load:
            await backend.warm_up()
            await backend.warm_up()
            mock_load.assert_called_once()


# ---------------------------------------------------------------------------
# shutdown — releases GPU memory
# ---------------------------------------------------------------------------


class TestShutdown:
    """shutdown() releases model and GPU memory."""

    @pytest.mark.asyncio
    async def test_shutdown_releases_model(self, backend: MusicGenBackend):
        with patch.object(backend, "_load_model", new_callable=AsyncMock):
            await backend.warm_up()
        await backend.shutdown()
        assert backend.is_ready is False

    @pytest.mark.asyncio
    async def test_shutdown_when_not_loaded_is_noop(self, backend: MusicGenBackend):
        """Shutting down without warm_up should not raise."""
        await backend.shutdown()
        assert backend.is_ready is False


# ---------------------------------------------------------------------------
# generate — core text-to-music generation
# ---------------------------------------------------------------------------


class TestGenerate:
    """generate(prompt, duration_seconds) -> Path."""

    @pytest.mark.asyncio
    async def test_generate_returns_path(self, backend: MusicGenBackend):
        with patch.object(backend, "_load_model", new_callable=AsyncMock):
            await backend.warm_up()
        with patch.object(
            backend,
            "_run_inference",
            new_callable=AsyncMock,
            return_value=Path("/tmp/musicgen_out.wav"),
        ):
            result = await backend.generate(
                "epic battle orchestral", duration_seconds=10
            )
            assert isinstance(result, Path)

    @pytest.mark.asyncio
    async def test_generate_passes_prompt_and_duration(self, backend: MusicGenBackend):
        with patch.object(backend, "_load_model", new_callable=AsyncMock):
            await backend.warm_up()
        with patch.object(
            backend,
            "_run_inference",
            new_callable=AsyncMock,
            return_value=Path("/tmp/out.wav"),
        ) as mock_infer:
            await backend.generate("tavern ambient folk music", duration_seconds=15)
            mock_infer.assert_called_once_with("tavern ambient folk music", 15)

    @pytest.mark.asyncio
    async def test_generate_requires_warm_up(self, backend: MusicGenBackend):
        """generate() raises if model not loaded."""
        with pytest.raises(RuntimeError, match="not ready|not loaded|warm_up"):
            await backend.generate("test prompt", duration_seconds=5)

    @pytest.mark.asyncio
    async def test_generate_timeout(self, backend: MusicGenBackend):
        """Generation that exceeds timeout raises TimeoutError."""
        with patch.object(backend, "_load_model", new_callable=AsyncMock):
            await backend.warm_up()

        async def slow_inference(prompt: str, duration: int) -> Path:
            await asyncio.sleep(999)
            return Path("/tmp/never.wav")

        with patch.object(backend, "_run_inference", side_effect=slow_inference):
            with pytest.raises((asyncio.TimeoutError, TimeoutError)):
                await backend.generate(
                    "test",
                    duration_seconds=5,
                    timeout_seconds=0.01,
                )


# ---------------------------------------------------------------------------
# play — AudioBackend.play() wraps generate()
# ---------------------------------------------------------------------------


class TestPlay:
    """play(cue) generates music from the cue and returns AudioResult."""

    @pytest.mark.asyncio
    async def test_play_returns_audio_result(
        self,
        backend: MusicGenBackend,
        music_cue: AudioCue,
    ):
        with patch.object(backend, "_load_model", new_callable=AsyncMock):
            await backend.warm_up()
        with patch.object(
            backend,
            "_run_inference",
            new_callable=AsyncMock,
            return_value=Path("/tmp/generated.wav"),
        ):
            result = await backend.play(music_cue)
            assert isinstance(result, AudioResult)

    @pytest.mark.asyncio
    async def test_play_result_fields(
        self,
        backend: MusicGenBackend,
        music_cue: AudioCue,
    ):
        with patch.object(backend, "_load_model", new_callable=AsyncMock):
            await backend.warm_up()
        with patch.object(
            backend,
            "_run_inference",
            new_callable=AsyncMock,
            return_value=Path("/tmp/generated.wav"),
        ):
            result = await backend.play(music_cue)
            assert result.source == "musicgen"
            assert result.lane == AudioLane.MUSIC
            assert result.cue == music_cue
            assert result.audio_path == Path("/tmp/generated.wav")

    @pytest.mark.asyncio
    async def test_play_builds_prompt_from_cue(
        self,
        backend: MusicGenBackend,
        music_cue: AudioCue,
    ):
        """play() converts cue mood/subject into a text prompt for generation."""
        with patch.object(backend, "_load_model", new_callable=AsyncMock):
            await backend.warm_up()
        with patch.object(
            backend,
            "_run_inference",
            new_callable=AsyncMock,
            return_value=Path("/tmp/out.wav"),
        ) as mock_infer:
            await backend.play(music_cue)
            prompt_arg = mock_infer.call_args[0][0]
            # Prompt should incorporate mood and/or subject
            assert "combat" in prompt_arg.lower() or "battle" in prompt_arg.lower()

    @pytest.mark.asyncio
    async def test_play_tracks_generation_time(
        self,
        backend: MusicGenBackend,
        music_cue: AudioCue,
    ):
        with patch.object(backend, "_load_model", new_callable=AsyncMock):
            await backend.warm_up()
        with patch.object(
            backend,
            "_run_inference",
            new_callable=AsyncMock,
            return_value=Path("/tmp/out.wav"),
        ):
            result = await backend.play(music_cue)
            assert result.generation_time_ms >= 0


# ---------------------------------------------------------------------------
# GPU memory tracking
# ---------------------------------------------------------------------------


class TestGPUMemory:
    """Backend reports estimated GPU memory usage."""

    def test_memory_usage_before_load(self, backend: MusicGenBackend):
        assert backend.gpu_memory_bytes == 0

    @pytest.mark.asyncio
    async def test_memory_usage_after_warm_up(self, backend: MusicGenBackend):
        with patch.object(backend, "_load_model", new_callable=AsyncMock):
            await backend.warm_up()
        assert backend.gpu_memory_bytes > 0

    @pytest.mark.asyncio
    async def test_memory_released_after_shutdown(self, backend: MusicGenBackend):
        with patch.object(backend, "_load_model", new_callable=AsyncMock):
            await backend.warm_up()
        await backend.shutdown()
        assert backend.gpu_memory_bytes == 0


# ---------------------------------------------------------------------------
# Worker pattern — background generation
# ---------------------------------------------------------------------------


class TestWorkerPattern:
    """Generation runs in background so it doesn't block the game loop."""

    @pytest.mark.asyncio
    async def test_generate_is_async(self, backend: MusicGenBackend):
        """generate() is a coroutine (async)."""
        import inspect

        assert inspect.iscoroutinefunction(backend.generate)

    @pytest.mark.asyncio
    async def test_play_is_async(self, backend: MusicGenBackend):
        """play() is a coroutine (async)."""
        import inspect

        assert inspect.iscoroutinefunction(backend.play)
