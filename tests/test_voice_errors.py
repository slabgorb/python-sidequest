"""Tests for voice synthesis error hierarchy.

Story 6-2: Piper TTS integration — SynthesisEngine protocol and PiperEngine
RED phase — error types for voice synthesis failures.

Acceptance criteria covered:
  AC2: PiperEngine error handling (model load failures, unsupported languages)
  AC3: Edge cases (error propagation)
"""

import pytest


class TestVoiceErrorHierarchy:
    """Voice synthesis error types follow the same pattern as media workers."""

    def test_import_base_error(self):
        from sidequest.voice.errors import SynthesisError  # noqa: F401

    def test_base_error_is_exception(self):
        from sidequest.voice.errors import SynthesisError

        assert issubclass(SynthesisError, Exception)

    def test_model_load_error(self):
        from sidequest.voice.errors import ModelLoadError, SynthesisError

        assert issubclass(ModelLoadError, SynthesisError)
        err = ModelLoadError("Failed to load en_US-lessac-medium")
        assert "en_US-lessac-medium" in str(err)

    def test_synthesis_failed_error(self):
        from sidequest.voice.errors import SynthesisFailedError, SynthesisError

        assert issubclass(SynthesisFailedError, SynthesisError)
        err = SynthesisFailedError("Piper returned empty audio")
        assert "empty audio" in str(err)

    def test_unsupported_language_error(self):
        from sidequest.voice.errors import SynthesisError, UnsupportedLanguageError

        assert issubclass(UnsupportedLanguageError, SynthesisError)
        err = UnsupportedLanguageError("klingon")
        assert "klingon" in str(err)

    def test_text_normalization_error(self):
        from sidequest.voice.errors import SynthesisError, TextNormalizationError

        assert issubclass(TextNormalizationError, SynthesisError)

    def test_voice_preset_error(self):
        from sidequest.voice.errors import SynthesisError, VoicePresetError

        assert issubclass(VoicePresetError, SynthesisError)
        err = VoicePresetError("Unknown voice preset: dragon")
        assert "dragon" in str(err)
