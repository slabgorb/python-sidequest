"""Tests for KokoroModelManager — download, cache, validate Kokoro TTS models.

Story 34-3: Kokoro model manager — download, cache, validate
RED phase — all tests should fail until implementation exists.

Acceptance criteria covered:
  AC1: KokoroModelManager downloads Kokoro model weights on demand
  AC2: Downloads from HuggingFace Hub (hexgrad/Kokoro-82M)
  AC3: Models cached in ~/.sidequest/models/kokoro/ with integrity checking
  AC4: Download progress logged during startup
  AC5: Validates model files (non-empty .pth, parseable config.json)
  AC6: Graceful error handling — network failures, corrupt files, disk errors
  AC7: Concurrent download safety — deduplicates parallel requests
  AC8: KokoroEngine.warm_up() integrates with KokoroModelManager
  AC9: Path traversal and invalid name rejection

Design notes (from Architect):
  - KokoroModelManager lives in sidequest/voice/model_manager.py (same file as PiperModelManager)
  - Path helpers: model_dir(), model_path(), voice_dir(), voice_path()
  - Cache checks: is_model_cached(), is_voice_cached(), validate_model()
  - Voice management: download_voice(), download_voices(), find_missing_voices(), list_cached_voices()
  - High-level: ensure_model(), ensure_voices(), ensure_ready()
  - Test seam: _download_from_hf() (patch this in tests)
  - Errors: ModelDownloadError (reused from Piper)
"""

from __future__ import annotations

import logging
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest


# ---------------------------------------------------------------------------
# 1. KokoroModelManager — import and construction
# ---------------------------------------------------------------------------


class TestKokoroModelManagerImport:
    """KokoroModelManager should be importable from sidequest.voice.model_manager."""

    def test_import(self) -> None:
        from sidequest.voice.model_manager import KokoroModelManager  # noqa: F401

    def test_default_cache_dir(self) -> None:
        """Default cache directory is ~/.sidequest/models/kokoro/."""
        from sidequest.voice.model_manager import KokoroModelManager

        mgr = KokoroModelManager()
        assert mgr.cache_dir == Path.home() / ".sidequest" / "models" / "kokoro"

    def test_custom_cache_dir(self, tmp_path: Path) -> None:
        """Cache directory is configurable."""
        from sidequest.voice.model_manager import KokoroModelManager

        custom = tmp_path / "custom_kokoro"
        mgr = KokoroModelManager(cache_dir=custom)
        assert mgr.cache_dir == custom


# ---------------------------------------------------------------------------
# 2. Path helpers
# ---------------------------------------------------------------------------


class TestKokoroPathHelpers:
    """Path helpers return expected filesystem locations."""

    def test_model_dir(self, tmp_path: Path) -> None:
        """model_dir returns the directory for a model version."""
        from sidequest.voice.model_manager import KokoroModelManager

        mgr = KokoroModelManager(cache_dir=tmp_path)
        assert mgr.model_dir("kokoro-v0.19") == tmp_path / "kokoro-v0.19"

    def test_model_path_returns_pth(self, tmp_path: Path) -> None:
        """model_path returns the path to the .pth weights file."""
        from sidequest.voice.model_manager import KokoroModelManager

        mgr = KokoroModelManager(cache_dir=tmp_path)
        path = mgr.model_path("kokoro-v0.19")
        assert path == tmp_path / "kokoro-v0.19" / "kokoro-v0.19.pth"

    def test_voice_dir(self, tmp_path: Path) -> None:
        """voice_dir returns the voices subdirectory for a model."""
        from sidequest.voice.model_manager import KokoroModelManager

        mgr = KokoroModelManager(cache_dir=tmp_path)
        path = mgr.voice_dir("kokoro-v0.19")
        assert path == tmp_path / "kokoro-v0.19" / "voices"

    def test_voice_path(self, tmp_path: Path) -> None:
        """voice_path returns the path to a specific voice .pt file."""
        from sidequest.voice.model_manager import KokoroModelManager

        mgr = KokoroModelManager(cache_dir=tmp_path)
        path = mgr.voice_path("kokoro-v0.19", "af_heart")
        assert path == tmp_path / "kokoro-v0.19" / "voices" / "af_heart.pt"


# ---------------------------------------------------------------------------
# 3. Model cache checking (AC3)
# ---------------------------------------------------------------------------


class TestKokoroModelCacheCheck:
    """AC3: Models cached in ~/.sidequest/models/kokoro/ with integrity checking."""

    def test_is_model_cached_false_when_missing(self, tmp_path: Path) -> None:
        """is_model_cached returns False when model files don't exist."""
        from sidequest.voice.model_manager import KokoroModelManager

        mgr = KokoroModelManager(cache_dir=tmp_path)
        assert mgr.is_model_cached("kokoro-v0.19") is False

    def test_is_model_cached_true_when_pth_and_config_present(self, tmp_path: Path) -> None:
        """is_model_cached returns True when .pth and config.json both exist and are non-empty."""
        from sidequest.voice.model_manager import KokoroModelManager

        mgr = KokoroModelManager(cache_dir=tmp_path)
        model_dir = tmp_path / "kokoro-v0.19"
        model_dir.mkdir()
        (model_dir / "kokoro-v0.19.pth").write_bytes(b"\x00" * 2048)
        (model_dir / "config.json").write_text('{"model_type": "kokoro"}')
        assert mgr.is_model_cached("kokoro-v0.19") is True

    def test_is_model_cached_false_when_pth_empty(self, tmp_path: Path) -> None:
        """Zero-byte .pth file is not considered cached (corrupt download)."""
        from sidequest.voice.model_manager import KokoroModelManager

        mgr = KokoroModelManager(cache_dir=tmp_path)
        model_dir = tmp_path / "kokoro-v0.19"
        model_dir.mkdir()
        (model_dir / "kokoro-v0.19.pth").write_bytes(b"")
        (model_dir / "config.json").write_text('{"model_type": "kokoro"}')
        assert mgr.is_model_cached("kokoro-v0.19") is False

    def test_is_model_cached_false_when_config_missing(self, tmp_path: Path) -> None:
        """Model needs both .pth and config.json to be considered cached."""
        from sidequest.voice.model_manager import KokoroModelManager

        mgr = KokoroModelManager(cache_dir=tmp_path)
        model_dir = tmp_path / "kokoro-v0.19"
        model_dir.mkdir()
        (model_dir / "kokoro-v0.19.pth").write_bytes(b"\x00" * 2048)
        # No config.json
        assert mgr.is_model_cached("kokoro-v0.19") is False


# ---------------------------------------------------------------------------
# 4. Voice cache checking
# ---------------------------------------------------------------------------


class TestKokoroVoiceCacheCheck:
    """Voice file caching — individual voice .pt files in voices/ subdirectory."""

    def test_is_voice_cached_false_when_missing(self, tmp_path: Path) -> None:
        """is_voice_cached returns False when voice file doesn't exist."""
        from sidequest.voice.model_manager import KokoroModelManager

        mgr = KokoroModelManager(cache_dir=tmp_path)
        assert mgr.is_voice_cached("kokoro-v0.19", "af_heart") is False

    def test_is_voice_cached_true_when_present(self, tmp_path: Path) -> None:
        """is_voice_cached returns True when voice .pt file exists and is non-empty."""
        from sidequest.voice.model_manager import KokoroModelManager

        mgr = KokoroModelManager(cache_dir=tmp_path)
        voices_dir = tmp_path / "kokoro-v0.19" / "voices"
        voices_dir.mkdir(parents=True)
        (voices_dir / "af_heart.pt").write_bytes(b"\x00" * 512)
        assert mgr.is_voice_cached("kokoro-v0.19", "af_heart") is True

    def test_is_voice_cached_false_when_empty(self, tmp_path: Path) -> None:
        """Zero-byte voice file is not considered cached."""
        from sidequest.voice.model_manager import KokoroModelManager

        mgr = KokoroModelManager(cache_dir=tmp_path)
        voices_dir = tmp_path / "kokoro-v0.19" / "voices"
        voices_dir.mkdir(parents=True)
        (voices_dir / "af_heart.pt").write_bytes(b"")
        assert mgr.is_voice_cached("kokoro-v0.19", "af_heart") is False

    def test_list_cached_voices_empty(self, tmp_path: Path) -> None:
        """list_cached_voices returns empty list when no voices downloaded."""
        from sidequest.voice.model_manager import KokoroModelManager

        mgr = KokoroModelManager(cache_dir=tmp_path)
        assert mgr.list_cached_voices("kokoro-v0.19") == []

    def test_list_cached_voices_finds_valid(self, tmp_path: Path) -> None:
        """list_cached_voices returns names of valid cached voice .pt files."""
        from sidequest.voice.model_manager import KokoroModelManager

        mgr = KokoroModelManager(cache_dir=tmp_path)
        voices_dir = tmp_path / "kokoro-v0.19" / "voices"
        voices_dir.mkdir(parents=True)
        (voices_dir / "af_heart.pt").write_bytes(b"\x00" * 512)
        (voices_dir / "af_bella.pt").write_bytes(b"\x00" * 512)
        cached = mgr.list_cached_voices("kokoro-v0.19")
        assert sorted(cached) == ["af_bella", "af_heart"]

    def test_find_missing_voices(self, tmp_path: Path) -> None:
        """find_missing_voices returns voice names that are not cached."""
        from sidequest.voice.model_manager import KokoroModelManager

        mgr = KokoroModelManager(cache_dir=tmp_path)
        voices_dir = tmp_path / "kokoro-v0.19" / "voices"
        voices_dir.mkdir(parents=True)
        (voices_dir / "af_heart.pt").write_bytes(b"\x00" * 512)

        missing = mgr.find_missing_voices("kokoro-v0.19", ["af_heart", "af_bella", "am_adam"])
        assert sorted(missing) == ["af_bella", "am_adam"]


# ---------------------------------------------------------------------------
# 5. Model validation (AC5)
# ---------------------------------------------------------------------------


class TestKokoroModelValidation:
    """AC5: Validates model files — non-empty .pth, parseable config.json."""

    def test_validate_model_valid(self, tmp_path: Path) -> None:
        """validate_model returns True for valid model files."""
        from sidequest.voice.model_manager import KokoroModelManager

        mgr = KokoroModelManager(cache_dir=tmp_path)
        model_dir = tmp_path / "kokoro-v0.19"
        model_dir.mkdir()
        (model_dir / "kokoro-v0.19.pth").write_bytes(b"\x00" * 2048)
        (model_dir / "config.json").write_text('{"model_type": "kokoro"}')
        assert mgr.validate_model("kokoro-v0.19") is True

    def test_validate_model_missing(self, tmp_path: Path) -> None:
        """validate_model returns False for missing model."""
        from sidequest.voice.model_manager import KokoroModelManager

        mgr = KokoroModelManager(cache_dir=tmp_path)
        assert mgr.validate_model("nonexistent-model") is False

    def test_validate_model_zero_byte_pth(self, tmp_path: Path) -> None:
        """validate_model returns False for zero-byte .pth (corrupt)."""
        from sidequest.voice.model_manager import KokoroModelManager

        mgr = KokoroModelManager(cache_dir=tmp_path)
        model_dir = tmp_path / "kokoro-v0.19"
        model_dir.mkdir()
        (model_dir / "kokoro-v0.19.pth").write_bytes(b"")
        (model_dir / "config.json").write_text('{"model_type": "kokoro"}')
        assert mgr.validate_model("kokoro-v0.19") is False

    def test_validate_model_invalid_json(self, tmp_path: Path) -> None:
        """validate_model returns False when config.json is malformed."""
        from sidequest.voice.model_manager import KokoroModelManager

        mgr = KokoroModelManager(cache_dir=tmp_path)
        model_dir = tmp_path / "kokoro-v0.19"
        model_dir.mkdir()
        (model_dir / "kokoro-v0.19.pth").write_bytes(b"\x00" * 2048)
        (model_dir / "config.json").write_text("not json{{{")
        assert mgr.validate_model("kokoro-v0.19") is False

    def test_validate_model_missing_config(self, tmp_path: Path) -> None:
        """validate_model returns False when config.json is absent."""
        from sidequest.voice.model_manager import KokoroModelManager

        mgr = KokoroModelManager(cache_dir=tmp_path)
        model_dir = tmp_path / "kokoro-v0.19"
        model_dir.mkdir()
        (model_dir / "kokoro-v0.19.pth").write_bytes(b"\x00" * 2048)
        assert mgr.validate_model("kokoro-v0.19") is False


# ---------------------------------------------------------------------------
# 6. Model download (AC1, AC2)
# ---------------------------------------------------------------------------


class TestKokoroModelDownload:
    """AC1/AC2: Download Kokoro model weights from HuggingFace Hub."""

    @pytest.mark.asyncio
    async def test_download_model_creates_files(self, tmp_path: Path) -> None:
        """download_model fetches .pth and config.json into cache dir."""
        from sidequest.voice.model_manager import KokoroModelManager

        mgr = KokoroModelManager(cache_dir=tmp_path)
        fake_pth = b"\x00" * 4096
        fake_config = b'{"model_type": "kokoro"}'

        with patch.object(mgr, "_download_from_hf", new_callable=AsyncMock) as mock_dl:
            mock_dl.side_effect = [fake_pth, fake_config]
            await mgr.download_model("kokoro-v0.19")

        pth_path = tmp_path / "kokoro-v0.19" / "kokoro-v0.19.pth"
        config_path = tmp_path / "kokoro-v0.19" / "config.json"
        assert pth_path.exists()
        assert config_path.exists()
        assert pth_path.read_bytes() == fake_pth

    @pytest.mark.asyncio
    async def test_download_skips_if_cached(self, tmp_path: Path) -> None:
        """Don't re-download if model already cached."""
        from sidequest.voice.model_manager import KokoroModelManager

        mgr = KokoroModelManager(cache_dir=tmp_path)
        model_dir = tmp_path / "kokoro-v0.19"
        model_dir.mkdir()
        (model_dir / "kokoro-v0.19.pth").write_bytes(b"\x00" * 2048)
        (model_dir / "config.json").write_text('{"model_type": "kokoro"}')

        with patch.object(mgr, "_download_from_hf", new_callable=AsyncMock) as mock_dl:
            await mgr.download_model("kokoro-v0.19")
            mock_dl.assert_not_called()

    @pytest.mark.asyncio
    async def test_download_creates_cache_dir(self, tmp_path: Path) -> None:
        """download_model creates the cache directory tree if it doesn't exist."""
        from sidequest.voice.model_manager import KokoroModelManager

        cache = tmp_path / "deep" / "nested" / "cache"
        mgr = KokoroModelManager(cache_dir=cache)

        with patch.object(mgr, "_download_from_hf", new_callable=AsyncMock, return_value=b"\x00" * 100):
            await mgr.download_model("kokoro-v0.19")

        assert (cache / "kokoro-v0.19").is_dir()

    @pytest.mark.asyncio
    async def test_download_uses_huggingface_urls(self, tmp_path: Path) -> None:
        """AC2: Downloads use HuggingFace Hub URL format."""
        from sidequest.voice.model_manager import KokoroModelManager

        mgr = KokoroModelManager(cache_dir=tmp_path)

        with patch.object(mgr, "_download_from_hf", new_callable=AsyncMock, return_value=b"\x00" * 100) as mock_dl:
            await mgr.download_model("kokoro-v0.19")
            assert mock_dl.call_count >= 2
            urls = [str(call.args[0]) for call in mock_dl.call_args_list]
            assert any("huggingface" in url.lower() for url in urls)
            assert any("kokoro" in url.lower() for url in urls)


# ---------------------------------------------------------------------------
# 7. Voice download
# ---------------------------------------------------------------------------


class TestKokoroVoiceDownload:
    """Download individual voice .pt files from HuggingFace Hub."""

    @pytest.mark.asyncio
    async def test_download_voice_creates_file(self, tmp_path: Path) -> None:
        """download_voice fetches a single voice .pt file."""
        from sidequest.voice.model_manager import KokoroModelManager

        mgr = KokoroModelManager(cache_dir=tmp_path)
        fake_voice = b"\x00" * 1024

        with patch.object(mgr, "_download_from_hf", new_callable=AsyncMock, return_value=fake_voice):
            await mgr.download_voice("kokoro-v0.19", "af_heart")

        voice_path = tmp_path / "kokoro-v0.19" / "voices" / "af_heart.pt"
        assert voice_path.exists()
        assert voice_path.read_bytes() == fake_voice

    @pytest.mark.asyncio
    async def test_download_voice_skips_if_cached(self, tmp_path: Path) -> None:
        """Don't re-download if voice already cached."""
        from sidequest.voice.model_manager import KokoroModelManager

        mgr = KokoroModelManager(cache_dir=tmp_path)
        voices_dir = tmp_path / "kokoro-v0.19" / "voices"
        voices_dir.mkdir(parents=True)
        (voices_dir / "af_heart.pt").write_bytes(b"\x00" * 512)

        with patch.object(mgr, "_download_from_hf", new_callable=AsyncMock) as mock_dl:
            await mgr.download_voice("kokoro-v0.19", "af_heart")
            mock_dl.assert_not_called()

    @pytest.mark.asyncio
    async def test_download_voices_fetches_multiple(self, tmp_path: Path) -> None:
        """download_voices downloads multiple voice files concurrently."""
        from sidequest.voice.model_manager import KokoroModelManager

        mgr = KokoroModelManager(cache_dir=tmp_path)

        with patch.object(mgr, "_download_from_hf", new_callable=AsyncMock, return_value=b"\x00" * 512):
            await mgr.download_voices("kokoro-v0.19", ["af_heart", "af_bella", "am_adam"])

        voices_dir = tmp_path / "kokoro-v0.19" / "voices"
        assert (voices_dir / "af_heart.pt").exists()
        assert (voices_dir / "af_bella.pt").exists()
        assert (voices_dir / "am_adam.pt").exists()

    @pytest.mark.asyncio
    async def test_download_voice_creates_voices_dir(self, tmp_path: Path) -> None:
        """download_voice creates the voices/ subdirectory if needed."""
        from sidequest.voice.model_manager import KokoroModelManager

        mgr = KokoroModelManager(cache_dir=tmp_path)

        with patch.object(mgr, "_download_from_hf", new_callable=AsyncMock, return_value=b"\x00" * 512):
            await mgr.download_voice("kokoro-v0.19", "af_heart")

        assert (tmp_path / "kokoro-v0.19" / "voices").is_dir()


# ---------------------------------------------------------------------------
# 8. Ensure methods — auto-download on demand (AC1)
# ---------------------------------------------------------------------------


class TestKokoroEnsureMethods:
    """AC1: Auto-download via ensure_model, ensure_voices, ensure_ready."""

    @pytest.mark.asyncio
    async def test_ensure_model_downloads_if_missing(self, tmp_path: Path) -> None:
        """ensure_model triggers download when model not cached."""
        from sidequest.voice.model_manager import KokoroModelManager

        mgr = KokoroModelManager(cache_dir=tmp_path)

        with patch.object(mgr, "download_model", new_callable=AsyncMock) as mock_dl:
            await mgr.ensure_model("kokoro-v0.19")
            mock_dl.assert_called_once_with("kokoro-v0.19")

    @pytest.mark.asyncio
    async def test_ensure_model_skips_if_cached(self, tmp_path: Path) -> None:
        """ensure_model does nothing when model is already cached."""
        from sidequest.voice.model_manager import KokoroModelManager

        mgr = KokoroModelManager(cache_dir=tmp_path)
        model_dir = tmp_path / "kokoro-v0.19"
        model_dir.mkdir()
        (model_dir / "kokoro-v0.19.pth").write_bytes(b"\x00" * 2048)
        (model_dir / "config.json").write_text('{"model_type": "kokoro"}')

        with patch.object(mgr, "download_model", new_callable=AsyncMock) as mock_dl:
            await mgr.ensure_model("kokoro-v0.19")
            mock_dl.assert_not_called()

    @pytest.mark.asyncio
    async def test_ensure_voices_downloads_missing(self, tmp_path: Path) -> None:
        """ensure_voices downloads voices that aren't cached."""
        from sidequest.voice.model_manager import KokoroModelManager

        mgr = KokoroModelManager(cache_dir=tmp_path)
        # Cache one voice
        voices_dir = tmp_path / "kokoro-v0.19" / "voices"
        voices_dir.mkdir(parents=True)
        (voices_dir / "af_heart.pt").write_bytes(b"\x00" * 512)

        with patch.object(mgr, "download_voice", new_callable=AsyncMock) as mock_dl:
            await mgr.ensure_voices("kokoro-v0.19", ["af_heart", "af_bella"])
            # Only af_bella should be downloaded
            assert mock_dl.call_count == 1
            assert mock_dl.call_args.args == ("kokoro-v0.19", "af_bella")

    @pytest.mark.asyncio
    async def test_ensure_ready_downloads_model_and_voices(self, tmp_path: Path) -> None:
        """ensure_ready is the high-level entry point that ensures model + voices."""
        from sidequest.voice.model_manager import KokoroModelManager

        mgr = KokoroModelManager(cache_dir=tmp_path)

        with patch.object(mgr, "ensure_model", new_callable=AsyncMock) as mock_model:
            with patch.object(mgr, "ensure_voices", new_callable=AsyncMock) as mock_voices:
                await mgr.ensure_ready("kokoro-v0.19", voices=["af_heart", "af_bella"])
                mock_model.assert_called_once_with("kokoro-v0.19")
                mock_voices.assert_called_once_with("kokoro-v0.19", ["af_heart", "af_bella"])

    @pytest.mark.asyncio
    async def test_ensure_ready_without_voices(self, tmp_path: Path) -> None:
        """ensure_ready with no voices list only downloads model."""
        from sidequest.voice.model_manager import KokoroModelManager

        mgr = KokoroModelManager(cache_dir=tmp_path)

        with patch.object(mgr, "ensure_model", new_callable=AsyncMock) as mock_model:
            with patch.object(mgr, "ensure_voices", new_callable=AsyncMock) as mock_voices:
                await mgr.ensure_ready("kokoro-v0.19")
                mock_model.assert_called_once_with("kokoro-v0.19")
                mock_voices.assert_not_called()


# ---------------------------------------------------------------------------
# 9. KokoroEngine integration (AC8)
# ---------------------------------------------------------------------------


class TestKokoroEngineIntegration:
    """AC8: KokoroEngine.warm_up() integrates with KokoroModelManager."""

    @pytest.mark.asyncio
    async def test_kokoro_engine_warm_up_triggers_ensure_ready(self, tmp_path: Path) -> None:
        """KokoroEngine.warm_up() calls model_manager.ensure_ready()."""
        from sidequest.voice.kokoro import KokoroEngine
        from sidequest.voice.model_manager import KokoroModelManager

        mgr = KokoroModelManager(cache_dir=tmp_path)
        engine = KokoroEngine(model="kokoro-v0.19", model_manager=mgr)

        with patch.object(mgr, "ensure_ready", new_callable=AsyncMock) as mock_ensure:
            with patch.object(engine, "_load_model"):
                # Patch ensure_model too since current impl calls it
                with patch.object(mgr, "ensure_model", new_callable=AsyncMock):
                    await engine.warm_up()
            # Once KokoroModelManager exists, warm_up should call ensure_ready
            mock_ensure.assert_called_once_with("kokoro-v0.19")

    @pytest.mark.asyncio
    async def test_kokoro_engine_uses_model_manager_path(self, tmp_path: Path) -> None:
        """KokoroEngine resolves model path through the model manager."""
        from sidequest.voice.kokoro import KokoroEngine
        from sidequest.voice.model_manager import KokoroModelManager

        mgr = KokoroModelManager(cache_dir=tmp_path)
        engine = KokoroEngine(model="kokoro-v0.19", model_manager=mgr)

        expected_path = tmp_path / "kokoro-v0.19" / "kokoro-v0.19.pth"
        assert engine.resolved_model_path("kokoro-v0.19") == expected_path

    def test_kokoro_engine_accepts_model_manager(self) -> None:
        """KokoroEngine.__init__ accepts optional model_manager parameter."""
        from sidequest.voice.kokoro import KokoroEngine
        from sidequest.voice.model_manager import KokoroModelManager

        mgr = KokoroModelManager()
        engine = KokoroEngine(model_manager=mgr)
        assert engine._model_manager is mgr

    def test_kokoro_engine_none_model_manager_by_default(self) -> None:
        """KokoroEngine without model_manager has None (backward-compat)."""
        from sidequest.voice.kokoro import KokoroEngine

        engine = KokoroEngine()
        assert engine._model_manager is None


# ---------------------------------------------------------------------------
# 10. Progress logging (AC4)
# ---------------------------------------------------------------------------


class TestKokoroProgressLogging:
    """AC4: Download progress logged during startup."""

    @pytest.mark.asyncio
    async def test_download_model_logs_progress(
        self, tmp_path: Path, caplog: pytest.LogCaptureFixture
    ) -> None:
        """Model download emits log messages with model name."""
        from sidequest.voice.model_manager import KokoroModelManager

        mgr = KokoroModelManager(cache_dir=tmp_path)

        with patch.object(mgr, "_download_from_hf", new_callable=AsyncMock, return_value=b"\x00" * 100):
            with caplog.at_level(logging.INFO):
                await mgr.download_model("kokoro-v0.19")

        messages = [r.message for r in caplog.records]
        assert any("kokoro-v0.19" in m for m in messages)
        assert any("download" in m.lower() for m in messages)

    @pytest.mark.asyncio
    async def test_download_model_logs_completion(
        self, tmp_path: Path, caplog: pytest.LogCaptureFixture
    ) -> None:
        """Model download logs both start and completion."""
        from sidequest.voice.model_manager import KokoroModelManager

        mgr = KokoroModelManager(cache_dir=tmp_path)

        with patch.object(mgr, "_download_from_hf", new_callable=AsyncMock, return_value=b"\x00" * 100):
            with caplog.at_level(logging.INFO):
                await mgr.download_model("kokoro-v0.19")

        log_text = " ".join(r.message.lower() for r in caplog.records)
        assert "download" in log_text
        assert any(
            word in log_text for word in ["complete", "done", "finished", "saved", "cached"]
        )

    @pytest.mark.asyncio
    async def test_download_voice_logs_voice_name(
        self, tmp_path: Path, caplog: pytest.LogCaptureFixture
    ) -> None:
        """Voice download logs the voice name."""
        from sidequest.voice.model_manager import KokoroModelManager

        mgr = KokoroModelManager(cache_dir=tmp_path)

        with patch.object(mgr, "_download_from_hf", new_callable=AsyncMock, return_value=b"\x00" * 100):
            with caplog.at_level(logging.INFO):
                await mgr.download_voice("kokoro-v0.19", "af_heart")

        messages = [r.message for r in caplog.records]
        assert any("af_heart" in m for m in messages)


# ---------------------------------------------------------------------------
# 11. Error handling (AC6)
# ---------------------------------------------------------------------------


class TestKokoroDownloadErrorHandling:
    """AC6: Graceful error handling — network failures, corrupt files, disk errors."""

    @pytest.mark.asyncio
    async def test_network_failure_raises_model_download_error(self, tmp_path: Path) -> None:
        """Network failure raises ModelDownloadError with descriptive message."""
        from sidequest.voice.model_manager import KokoroModelManager, ModelDownloadError

        mgr = KokoroModelManager(cache_dir=tmp_path)

        with patch.object(
            mgr,
            "_download_from_hf",
            new_callable=AsyncMock,
            side_effect=ConnectionError("network unreachable"),
        ):
            with pytest.raises(ModelDownloadError, match="kokoro-v0.19"):
                await mgr.download_model("kokoro-v0.19")

    @pytest.mark.asyncio
    async def test_download_error_includes_manual_fallback_hint(self, tmp_path: Path) -> None:
        """Error message suggests manual download as fallback."""
        from sidequest.voice.model_manager import KokoroModelManager, ModelDownloadError

        mgr = KokoroModelManager(cache_dir=tmp_path)

        with patch.object(
            mgr,
            "_download_from_hf",
            new_callable=AsyncMock,
            side_effect=ConnectionError("timeout"),
        ):
            with pytest.raises(ModelDownloadError) as exc_info:
                await mgr.download_model("kokoro-v0.19")
            assert "manual" in str(exc_info.value).lower() or "manually" in str(exc_info.value).lower()

    @pytest.mark.asyncio
    async def test_partial_download_cleanup(self, tmp_path: Path) -> None:
        """Failed download cleans up partial files (no corrupt cache entries)."""
        from sidequest.voice.model_manager import KokoroModelManager, ModelDownloadError

        mgr = KokoroModelManager(cache_dir=tmp_path)

        call_count = 0

        async def fail_on_second(url: str) -> bytes:
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                return b"\x00" * 2048  # pth succeeds
            raise ConnectionError("failed on config")

        with patch.object(mgr, "_download_from_hf", new_callable=AsyncMock, side_effect=fail_on_second):
            with pytest.raises(ModelDownloadError):
                await mgr.download_model("kokoro-v0.19")

        model_dir = tmp_path / "kokoro-v0.19"
        if model_dir.exists():
            assert not (model_dir / "kokoro-v0.19.pth").exists()

    @pytest.mark.asyncio
    async def test_disk_write_error_raises(self, tmp_path: Path) -> None:
        """Disk write failure raises ModelDownloadError."""
        from sidequest.voice.model_manager import KokoroModelManager, ModelDownloadError

        mgr = KokoroModelManager(cache_dir=tmp_path)

        with patch.object(mgr, "_download_from_hf", new_callable=AsyncMock, return_value=b"\x00" * 100):
            with patch("builtins.open", side_effect=OSError("disk full")):
                with pytest.raises(ModelDownloadError, match="disk"):
                    await mgr.download_model("kokoro-v0.19")

    @pytest.mark.asyncio
    async def test_ensure_model_logs_warning_on_failure(
        self, tmp_path: Path, caplog: pytest.LogCaptureFixture
    ) -> None:
        """ensure_model logs warning when download fails."""
        from sidequest.voice.model_manager import KokoroModelManager, ModelDownloadError

        mgr = KokoroModelManager(cache_dir=tmp_path)

        with patch.object(
            mgr,
            "download_model",
            new_callable=AsyncMock,
            side_effect=ModelDownloadError("network error", model_name="kokoro-v0.19"),
        ):
            with caplog.at_level(logging.WARNING):
                with pytest.raises(ModelDownloadError):
                    await mgr.ensure_model("kokoro-v0.19")

        messages = " ".join(r.message.lower() for r in caplog.records)
        assert "kokoro-v0.19" in messages

    @pytest.mark.asyncio
    async def test_voice_download_failure_raises(self, tmp_path: Path) -> None:
        """Voice download failure raises ModelDownloadError."""
        from sidequest.voice.model_manager import KokoroModelManager, ModelDownloadError

        mgr = KokoroModelManager(cache_dir=tmp_path)

        with patch.object(
            mgr,
            "_download_from_hf",
            new_callable=AsyncMock,
            side_effect=ConnectionError("failed"),
        ):
            with pytest.raises(ModelDownloadError, match="af_heart"):
                await mgr.download_voice("kokoro-v0.19", "af_heart")


# ---------------------------------------------------------------------------
# 12. Model name validation (AC9)
# ---------------------------------------------------------------------------


class TestKokoroModelNameValidation:
    """AC9: Model names validated to prevent path traversal and invalid names."""

    def test_valid_model_name(self, tmp_path: Path) -> None:
        from sidequest.voice.model_manager import KokoroModelManager

        mgr = KokoroModelManager(cache_dir=tmp_path)
        mgr.validate_model_name("kokoro-v0.19")  # Should not raise

    def test_path_traversal_rejected(self, tmp_path: Path) -> None:
        from sidequest.voice.model_manager import KokoroModelManager

        mgr = KokoroModelManager(cache_dir=tmp_path)
        with pytest.raises(ValueError):
            mgr.validate_model_name("../../../etc/passwd")

    def test_slash_in_name_rejected(self, tmp_path: Path) -> None:
        from sidequest.voice.model_manager import KokoroModelManager

        mgr = KokoroModelManager(cache_dir=tmp_path)
        with pytest.raises(ValueError):
            mgr.validate_model_name("foo/bar")

    def test_empty_name_rejected(self, tmp_path: Path) -> None:
        from sidequest.voice.model_manager import KokoroModelManager

        mgr = KokoroModelManager(cache_dir=tmp_path)
        with pytest.raises(ValueError):
            mgr.validate_model_name("")

    @pytest.mark.asyncio
    async def test_invalid_model_name_raises_on_download(self, tmp_path: Path) -> None:
        """Invalid model name raises ValueError during download."""
        from sidequest.voice.model_manager import KokoroModelManager

        mgr = KokoroModelManager(cache_dir=tmp_path)
        with pytest.raises(ValueError, match="invalid"):
            await mgr.download_model("../../etc/passwd")


# ---------------------------------------------------------------------------
# 13. Concurrent download safety (AC7)
# ---------------------------------------------------------------------------


class TestKokoroConcurrentDownloads:
    """AC7: Multiple ensure_model calls for same model shouldn't duplicate work."""

    @pytest.mark.asyncio
    async def test_concurrent_ensure_model_downloads_once(self, tmp_path: Path) -> None:
        """Two concurrent ensure_model calls for same model should download only once."""
        import asyncio

        from sidequest.voice.model_manager import KokoroModelManager

        mgr = KokoroModelManager(cache_dir=tmp_path)
        download_count = 0

        async def counting_download(name: str) -> None:
            nonlocal download_count
            download_count += 1
            model_dir = tmp_path / name
            model_dir.mkdir(exist_ok=True)
            (model_dir / f"{name}.pth").write_bytes(b"\x00" * 2048)
            (model_dir / "config.json").write_text('{"model_type": "kokoro"}')

        with patch.object(mgr, "download_model", new_callable=AsyncMock, side_effect=counting_download):
            await asyncio.gather(
                mgr.ensure_model("kokoro-v0.19"),
                mgr.ensure_model("kokoro-v0.19"),
            )

        assert download_count <= 1

    @pytest.mark.asyncio
    async def test_concurrent_different_models_both_download(self, tmp_path: Path) -> None:
        """Concurrent ensure_model for different models should download both."""
        import asyncio

        from sidequest.voice.model_manager import KokoroModelManager

        mgr = KokoroModelManager(cache_dir=tmp_path)
        downloaded = []

        async def tracking_download(name: str) -> None:
            downloaded.append(name)
            model_dir = tmp_path / name
            model_dir.mkdir(exist_ok=True)
            (model_dir / f"{name}.pth").write_bytes(b"\x00" * 2048)
            (model_dir / "config.json").write_text('{"model_type": "kokoro"}')

        with patch.object(mgr, "download_model", new_callable=AsyncMock, side_effect=tracking_download):
            await asyncio.gather(
                mgr.ensure_model("kokoro-v0.19"),
                mgr.ensure_model("kokoro-v1.0"),
            )

        assert sorted(downloaded) == ["kokoro-v0.19", "kokoro-v1.0"]


# ---------------------------------------------------------------------------
# 14. Test seam — _download_from_hf
# ---------------------------------------------------------------------------


class TestKokoroDownloadSeam:
    """The _download_from_hf method is the test seam for network calls."""

    def test_download_from_hf_exists(self) -> None:
        """KokoroModelManager has a _download_from_hf method."""
        from sidequest.voice.model_manager import KokoroModelManager

        mgr = KokoroModelManager()
        assert hasattr(mgr, "_download_from_hf")
        assert callable(mgr._download_from_hf)

    @pytest.mark.asyncio
    async def test_download_from_hf_is_async(self) -> None:
        """_download_from_hf should be an async method."""
        import asyncio

        from sidequest.voice.model_manager import KokoroModelManager

        mgr = KokoroModelManager()
        assert asyncio.iscoroutinefunction(mgr._download_from_hf)
