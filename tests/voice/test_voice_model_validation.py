"""Tests for validating required_voice_models at startup (Story 35-4).

Verifies that when a genre pack declares required_voice_models, the game
validates availability at startup — logging warnings for missing engines
but continuing gracefully (no crash).

AC:
1. Missing required models produce a warning log
2. Game continues after warning (graceful degradation, no exception)
3. Empty/unset required_voice_models skips validation silently
4. All required models available → no warnings
"""

from __future__ import annotations

import logging

import pytest

from sidequest.genre.models import (
    GenrePack,
    Lore,
    PackMeta,
    PromptExtensions,
    RulesConfig,
)
from sidequest.voice.protocol import SynthesisEngine, SynthesisMode, AudioSegment, VoicePreset


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _genre_pack(required_voice_models: list[str] | None = None) -> GenrePack:
    """Create a minimal GenrePack with the given required_voice_models."""
    return GenrePack(
        meta=PackMeta(name="test", version="1.0", description="test"),
        lore=Lore(world_name="test"),
        rules=RulesConfig(),
        prompts=PromptExtensions(),
        required_voice_models=required_voice_models or [],
    )


class _StubEngine(SynthesisEngine):
    """A stub engine that reports a given name and availability."""

    def __init__(self, engine_name: str) -> None:
        self._name = engine_name

    @property
    def name(self) -> str:
        return self._name

    @property
    def supported_modes(self) -> list[SynthesisMode]:
        return [SynthesisMode.BATCH]

    async def synthesize(self, text: str, voice_preset: VoicePreset) -> AudioSegment:
        return AudioSegment(data=b"", sample_rate=24000, channels=1)

    async def warm_up(self) -> None:
        pass

    async def shutdown(self) -> None:
        pass


# ===================================================================
# AC1: Missing required models produce a warning
# ===================================================================


class TestMissingModelWarning:
    """When genre pack requires a model that isn't available, a warning
    should be logged."""

    def test_missing_kokoro_logs_warning(self, caplog: pytest.LogCaptureFixture) -> None:
        """required_voice_models: ['kokoro'] with no kokoro engine
        should log a warning mentioning 'kokoro'."""
        from sidequest.voice.validation import validate_required_voice_models

        pack = _genre_pack(["kokoro"])
        available_engines: list[SynthesisEngine] = []  # nothing available

        with caplog.at_level(logging.WARNING):
            validate_required_voice_models(pack, available_engines)

        assert any("kokoro" in record.message.lower() for record in caplog.records), (
            f"Expected warning mentioning 'kokoro', got: {[r.message for r in caplog.records]}"
        )

    def test_missing_multiple_models_logs_each(self, caplog: pytest.LogCaptureFixture) -> None:
        """Each missing model should be mentioned in warnings."""
        from sidequest.voice.validation import validate_required_voice_models

        pack = _genre_pack(["kokoro", "piper", "xtts"])
        available_engines: list[SynthesisEngine] = []

        with caplog.at_level(logging.WARNING):
            validate_required_voice_models(pack, available_engines)

        warning_text = " ".join(r.message.lower() for r in caplog.records)
        assert "kokoro" in warning_text
        assert "piper" in warning_text
        assert "xtts" in warning_text

    def test_partial_availability_warns_only_missing(
        self, caplog: pytest.LogCaptureFixture
    ) -> None:
        """When some models are available and some aren't, only warn
        about the missing ones."""
        from sidequest.voice.validation import validate_required_voice_models

        pack = _genre_pack(["kokoro", "piper"])
        available_engines = [_StubEngine("kokoro")]  # kokoro available, piper not

        with caplog.at_level(logging.WARNING):
            validate_required_voice_models(pack, available_engines)

        warning_text = " ".join(r.message.lower() for r in caplog.records)
        assert "piper" in warning_text, "Should warn about missing piper"
        assert "kokoro" not in warning_text, "Should NOT warn about available kokoro"


# ===================================================================
# AC2: Game continues after warning (no crash)
# ===================================================================


class TestGracefulDegradation:
    """Missing voice models produce warnings but never exceptions.
    The game must continue."""

    def test_missing_model_does_not_raise(self) -> None:
        """validate_required_voice_models should NOT raise when models
        are missing — it logs and returns."""
        from sidequest.voice.validation import validate_required_voice_models

        pack = _genre_pack(["kokoro", "piper", "nonexistent_engine"])
        available_engines: list[SynthesisEngine] = []

        # Must not raise — and should report all three missing
        missing = validate_required_voice_models(pack, available_engines)
        assert missing == ["kokoro", "piper", "nonexistent_engine"]

    def test_returns_list_of_missing_models(self) -> None:
        """The function should return the list of missing model names
        so callers can react if needed."""
        from sidequest.voice.validation import validate_required_voice_models

        pack = _genre_pack(["kokoro", "piper"])
        available_engines = [_StubEngine("kokoro")]

        missing = validate_required_voice_models(pack, available_engines)
        assert missing == ["piper"]

    def test_returns_empty_list_when_all_available(self) -> None:
        """When all required models are available, return empty list."""
        from sidequest.voice.validation import validate_required_voice_models

        pack = _genre_pack(["kokoro"])
        available_engines = [_StubEngine("kokoro")]

        missing = validate_required_voice_models(pack, available_engines)
        assert missing == []


# ===================================================================
# AC3: No validation when field empty
# ===================================================================


class TestNoValidationWhenEmpty:
    """Genre packs without required_voice_models skip validation."""

    def test_empty_list_no_warnings(self, caplog: pytest.LogCaptureFixture) -> None:
        """Empty required_voice_models → no warnings logged."""
        from sidequest.voice.validation import validate_required_voice_models

        pack = _genre_pack([])
        available_engines: list[SynthesisEngine] = []

        with caplog.at_level(logging.WARNING):
            validate_required_voice_models(pack, available_engines)

        warning_records = [r for r in caplog.records if r.levelno >= logging.WARNING]
        assert len(warning_records) == 0, (
            f"Expected no warnings, got: {[r.message for r in warning_records]}"
        )

    def test_default_genre_pack_no_warnings(self, caplog: pytest.LogCaptureFixture) -> None:
        """A genre pack with default (unset) required_voice_models
        produces no warnings."""
        from sidequest.voice.validation import validate_required_voice_models

        pack = _genre_pack()  # defaults to []
        available_engines: list[SynthesisEngine] = []

        with caplog.at_level(logging.WARNING):
            validate_required_voice_models(pack, available_engines)

        warning_records = [r for r in caplog.records if r.levelno >= logging.WARNING]
        assert len(warning_records) == 0

    def test_empty_list_returns_empty(self) -> None:
        """Empty required_voice_models returns empty missing list."""
        from sidequest.voice.validation import validate_required_voice_models

        pack = _genre_pack([])
        missing = validate_required_voice_models(pack, [])
        assert missing == []


# ===================================================================
# AC4: All required models available → no warnings
# ===================================================================


class TestAllModelsAvailable:
    """When all required models are available, no warnings are logged."""

    def test_single_model_available_no_warning(
        self, caplog: pytest.LogCaptureFixture
    ) -> None:
        """One required model, one available engine → no warning."""
        from sidequest.voice.validation import validate_required_voice_models

        pack = _genre_pack(["kokoro"])
        available_engines = [_StubEngine("kokoro")]

        with caplog.at_level(logging.WARNING):
            validate_required_voice_models(pack, available_engines)

        warning_records = [r for r in caplog.records if r.levelno >= logging.WARNING]
        assert len(warning_records) == 0

    def test_multiple_models_all_available_no_warning(
        self, caplog: pytest.LogCaptureFixture
    ) -> None:
        """Multiple required models, all available → no warnings."""
        from sidequest.voice.validation import validate_required_voice_models

        pack = _genre_pack(["kokoro", "piper", "xtts"])
        available_engines = [
            _StubEngine("kokoro"),
            _StubEngine("piper"),
            _StubEngine("xtts"),
        ]

        with caplog.at_level(logging.WARNING):
            validate_required_voice_models(pack, available_engines)

        warning_records = [r for r in caplog.records if r.levelno >= logging.WARNING]
        assert len(warning_records) == 0

    def test_case_insensitive_matching(self) -> None:
        """Engine name matching should be case-insensitive."""
        from sidequest.voice.validation import validate_required_voice_models

        pack = _genre_pack(["Kokoro"])
        available_engines = [_StubEngine("kokoro")]

        missing = validate_required_voice_models(pack, available_engines)
        assert missing == [], (
            f"Case-insensitive match should find 'kokoro' for 'Kokoro', got missing={missing}"
        )
