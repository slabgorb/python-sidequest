"""Tests for wiring Kokoro as the default TTS engine in orchestrator.

Story 34-4: Wire Kokoro as default engine — replace Piper for narration
RED phase — all tests should FAIL until implementation exists.

Acceptance criteria covered:
  AC1: Default engine is KokoroEngine (not Piper) in _init_voice_pipeline
  AC2: Fallback to PiperEngine if KokoroEngine import fails + warning logged
  AC3: Warm-up calls through to model_manager.ensure_ready()
  AC4: Backward compat — existing orchestrator construction still works
"""

from __future__ import annotations

import logging
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from sidequest.game.character import Character
from sidequest.game.state import GameState
from sidequest.genre.models import (
    AudioConfig,
    GenrePack,
    Lore,
    PackMeta,
    PromptExtensions,
    RulesConfig,
)
from sidequest.orchestrator import Orchestrator


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_game_state() -> GameState:
    return GameState(
        characters=[
            Character(
                name="Thrain", char_class="Fighter", race="Dwarf", hp=12, max_hp=12
            ),
        ],
        location="A dim corridor",
        time_of_day="night",
    )


def _make_genre_pack() -> GenrePack:
    return GenrePack(
        meta=PackMeta(name="test_pack", version="1.0.0", description="Test"),
        lore=Lore(world_name="Testland"),
        rules=RulesConfig(),
        prompts=PromptExtensions(
            narrator="Narrate.",
            combat="Fight.",
            npc="Talk.",
            world_state="Update.",
        ),
        audio=AudioConfig(),
    )


def _stub_subprocess() -> MagicMock:
    """Patch subprocess.run so ClaudeAgent.send() returns canned text."""
    mock_run = MagicMock()
    mock_run.return_value = MagicMock(
        returncode=0,
        stdout='{"result": "The sword clashes against the shield."}',
        stderr="",
    )
    return mock_run


def _make_orchestrator(*, voice_adapter=MagicMock(), **overrides):
    """Build an Orchestrator with minimal mocks for voice pipeline testing."""
    state = _make_game_state()
    genre_pack = _make_genre_pack()

    kwargs = {
        "voice_adapter": voice_adapter,
    }
    kwargs.update(overrides)

    with patch("subprocess.run", _stub_subprocess()):
        orch = Orchestrator(state, genre_pack=genre_pack, **kwargs)

    return orch


# ---------------------------------------------------------------------------
# AC1: Default engine is KokoroEngine
# ---------------------------------------------------------------------------


class TestDefaultEngineIsKokoro:
    """_init_voice_pipeline should create KokoroEngine with KokoroModelManager."""

    def test_synthesis_stream_uses_kokoro_engine(self):
        """The synthesis stream's engine should be a KokoroEngine instance."""
        from sidequest.voice.kokoro import KokoroEngine

        orch = _make_orchestrator()

        assert orch._synthesis_stream is not None
        engine = orch._synthesis_stream._engine
        assert isinstance(engine, KokoroEngine), (
            f"Expected KokoroEngine but got {type(engine).__name__}"
        )

    def test_kokoro_engine_has_model_manager(self):
        """KokoroEngine should be constructed with a KokoroModelManager."""
        from sidequest.voice.model_manager import KokoroModelManager

        orch = _make_orchestrator()

        engine = orch._synthesis_stream._engine
        assert engine._model_manager is not None
        assert isinstance(engine._model_manager, KokoroModelManager), (
            f"Expected KokoroModelManager but got {type(engine._model_manager).__name__}"
        )

    def test_engine_name_is_kokoro(self):
        """The default engine's .name property should return 'kokoro'."""
        orch = _make_orchestrator()

        engine = orch._synthesis_stream._engine
        assert engine.name == "kokoro"


# ---------------------------------------------------------------------------
# AC2: Fallback to PiperEngine on import failure
# ---------------------------------------------------------------------------


class TestFallbackToPiper:
    """If KokoroEngine import fails, fall back to PiperEngine with warning."""

    def test_falls_back_to_piper_on_import_error(self):
        """When KokoroEngine import fails, PiperEngine should be used as fallback.

        This test verifies explicit fallback behavior: the orchestrator must
        FIRST try KokoroEngine, and ONLY fall back to PiperEngine on failure.
        """
        import sys

        from sidequest.voice.piper import PiperEngine

        # Remove kokoro module from sys.modules so the import inside
        # _init_voice_pipeline will fail when we block it
        saved_modules = {}
        kokoro_keys = [k for k in sys.modules if "kokoro" in k]
        for k in kokoro_keys:
            saved_modules[k] = sys.modules.pop(k)

        original_import = __builtins__["__import__"] if isinstance(__builtins__, dict) else __builtins__.__import__

        def _block_kokoro(name, *args, **kwargs):
            if "kokoro" in name:
                raise ImportError("kokoro not installed")
            return original_import(name, *args, **kwargs)

        try:
            with patch("builtins.__import__", side_effect=_block_kokoro):
                orch = _make_orchestrator()

            assert orch._synthesis_stream is not None
            engine = orch._synthesis_stream._engine
            assert isinstance(engine, PiperEngine), (
                f"Expected PiperEngine fallback but got {type(engine).__name__}"
            )
        finally:
            # Restore kokoro modules
            sys.modules.update(saved_modules)

    def test_fallback_logs_warning(self, caplog):
        """Falling back to Piper should emit a warning log about Kokoro."""
        import sys

        saved_modules = {}
        kokoro_keys = [k for k in sys.modules if "kokoro" in k]
        for k in kokoro_keys:
            saved_modules[k] = sys.modules.pop(k)

        original_import = __builtins__["__import__"] if isinstance(__builtins__, dict) else __builtins__.__import__

        def _block_kokoro(name, *args, **kwargs):
            if "kokoro" in name:
                raise ImportError("kokoro not installed")
            return original_import(name, *args, **kwargs)

        try:
            with (
                caplog.at_level(logging.WARNING),
                patch("builtins.__import__", side_effect=_block_kokoro),
            ):
                _make_orchestrator()

            kokoro_warnings = [
                r for r in caplog.records
                if "kokoro" in r.message.lower() or "fallback" in r.message.lower()
            ]
            assert len(kokoro_warnings) > 0, (
                "Expected a warning about Kokoro fallback, but none was logged"
            )
        finally:
            sys.modules.update(saved_modules)


# ---------------------------------------------------------------------------
# AC3: Warm-up integration — ensure_ready called
# ---------------------------------------------------------------------------


class TestWarmUpIntegration:
    """warm_up() should propagate through to KokoroModelManager.ensure_ready()."""

    @pytest.mark.asyncio
    async def test_warm_up_calls_model_manager_ensure_ready(self):
        """SynthesisStream.warm_up() should trigger model_manager.ensure_ready()."""
        from unittest.mock import patch
        from sidequest.voice.kokoro import KokoroEngine

        mock_manager = AsyncMock()
        mock_manager.ensure_ready = AsyncMock()

        engine = KokoroEngine(model_manager=mock_manager)

        with patch.object(engine, "_load_model"):
            await engine.warm_up()

        mock_manager.ensure_ready.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_warm_up_sets_engine_ready(self):
        """After warm_up(), KokoroEngine.is_ready should be True."""
        from unittest.mock import patch
        from sidequest.voice.kokoro import KokoroEngine

        mock_manager = AsyncMock()
        mock_manager.ensure_ready = AsyncMock()

        engine = KokoroEngine(model_manager=mock_manager)
        assert not engine.is_ready

        with patch.object(engine, "_load_model"):
            await engine.warm_up()

        assert engine.is_ready

    @pytest.mark.asyncio
    async def test_orchestrator_warm_up_propagates_to_kokoro(self):
        """Orchestrator startup warm_up should reach the Kokoro engine."""
        from sidequest.voice.kokoro import KokoroEngine

        orch = _make_orchestrator()

        assert orch._synthesis_stream is not None
        engine = orch._synthesis_stream._engine
        assert isinstance(engine, KokoroEngine)

        # Patch the engine's warm_up to track the call
        engine.warm_up = AsyncMock()

        await orch._synthesis_stream.warm_up()

        engine.warm_up.assert_awaited_once()


# ---------------------------------------------------------------------------
# AC4: Backward compatibility
# ---------------------------------------------------------------------------


class TestBackwardCompatibility:
    """Existing orchestrator construction should still work."""

    def test_orchestrator_without_voice_adapter_has_no_stream(self):
        """When voice_adapter is None and LocalVoiceAdapter unavailable, no stream."""
        with patch(
            "sidequest.voice.local_adapter.LocalVoiceAdapter",
            side_effect=Exception("no local adapter"),
        ):
            orch = _make_orchestrator(voice_adapter=None)

        assert orch._synthesis_stream is None

    def test_voice_router_still_created(self):
        """VoiceRouter should still be initialized with a registry."""
        orch = _make_orchestrator()

        assert orch.voice_router is not None
        assert orch.voice_registry is not None

    def test_digest_processor_still_created(self):
        """DigestProcessor should still be initialized."""
        orch = _make_orchestrator()

        assert orch.digest_processor is not None
