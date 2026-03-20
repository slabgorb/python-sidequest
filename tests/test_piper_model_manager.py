"""Tests for Piper model auto-download and management.

Story 22-2: Piper model auto-download and management
RED phase — all tests must FAIL before implementation.

Acceptance criteria covered:
  AC1: PiperEngine auto-downloads models on warm_up() if not present locally
  AC2: Downloads from Piper GitHub releases or HuggingFace Hub
  AC3: Models cached in ~/.sidequest/models/piper/ with integrity checking
  AC4: Download progress logged and visible during startup
  AC5: Genre packs declare which models they require
  AC6: GenrePackLoader validates model availability at load time
  AC7: Graceful fallback if download fails
  AC8: All tests pass (unit + integration)
  AC9: No resource leaks or unclosed file handles
"""

from __future__ import annotations

import logging
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest


# ---------------------------------------------------------------------------
# PiperModelManager — import and construction
# ---------------------------------------------------------------------------


class TestPiperModelManagerImport:
    """PiperModelManager should be importable from sidequest.voice.model_manager."""

    def test_import(self) -> None:
        from sidequest.voice.model_manager import PiperModelManager  # noqa: F401

    def test_default_cache_dir(self) -> None:
        """Default cache directory is ~/.sidequest/models/piper/."""
        from sidequest.voice.model_manager import PiperModelManager

        mgr = PiperModelManager()
        assert mgr.cache_dir == Path.home() / ".sidequest" / "models" / "piper"

    def test_custom_cache_dir(self, tmp_path: Path) -> None:
        """AC9: Cache directory is configurable."""
        from sidequest.voice.model_manager import PiperModelManager

        custom = tmp_path / "custom_models"
        mgr = PiperModelManager(cache_dir=custom)
        assert mgr.cache_dir == custom


# ---------------------------------------------------------------------------
# Model cache checking (AC3)
# ---------------------------------------------------------------------------


class TestModelCacheCheck:
    """AC3: Models cached in ~/.sidequest/models/piper/."""

    def test_is_cached_false_when_missing(self, tmp_path: Path) -> None:
        """is_cached returns False when model files don't exist."""
        from sidequest.voice.model_manager import PiperModelManager

        mgr = PiperModelManager(cache_dir=tmp_path)
        assert mgr.is_cached("en_US-lessac-medium") is False

    def test_is_cached_true_when_onnx_present(self, tmp_path: Path) -> None:
        """is_cached returns True when .onnx file exists and is non-zero."""
        from sidequest.voice.model_manager import PiperModelManager

        mgr = PiperModelManager(cache_dir=tmp_path)
        model_dir = tmp_path / "en_US-lessac-medium"
        model_dir.mkdir()
        (model_dir / "en_US-lessac-medium.onnx").write_bytes(b"\x00" * 1024)
        (model_dir / "en_US-lessac-medium.onnx.json").write_text("{}")
        assert mgr.is_cached("en_US-lessac-medium") is True

    def test_is_cached_false_when_onnx_empty(self, tmp_path: Path) -> None:
        """Zero-byte .onnx file is not considered cached (corrupt download)."""
        from sidequest.voice.model_manager import PiperModelManager

        mgr = PiperModelManager(cache_dir=tmp_path)
        model_dir = tmp_path / "en_US-lessac-medium"
        model_dir.mkdir()
        (model_dir / "en_US-lessac-medium.onnx").write_bytes(b"")
        assert mgr.is_cached("en_US-lessac-medium") is False

    def test_is_cached_false_when_json_missing(self, tmp_path: Path) -> None:
        """Model needs both .onnx and .onnx.json config to be considered cached."""
        from sidequest.voice.model_manager import PiperModelManager

        mgr = PiperModelManager(cache_dir=tmp_path)
        model_dir = tmp_path / "en_US-lessac-medium"
        model_dir.mkdir()
        (model_dir / "en_US-lessac-medium.onnx").write_bytes(b"\x00" * 1024)
        # No .json config file
        assert mgr.is_cached("en_US-lessac-medium") is False

    def test_model_path_returns_onnx_path(self, tmp_path: Path) -> None:
        """model_path returns the path to the .onnx file."""
        from sidequest.voice.model_manager import PiperModelManager

        mgr = PiperModelManager(cache_dir=tmp_path)
        path = mgr.model_path("en_US-lessac-medium")
        assert path == tmp_path / "en_US-lessac-medium" / "en_US-lessac-medium.onnx"

    def test_list_cached_models_empty(self, tmp_path: Path) -> None:
        """list_cached returns empty list when no models downloaded."""
        from sidequest.voice.model_manager import PiperModelManager

        mgr = PiperModelManager(cache_dir=tmp_path)
        assert mgr.list_cached() == []

    def test_list_cached_models_finds_valid(self, tmp_path: Path) -> None:
        """list_cached returns names of models with valid .onnx files."""
        from sidequest.voice.model_manager import PiperModelManager

        mgr = PiperModelManager(cache_dir=tmp_path)
        for name in ["en_US-lessac-medium", "en_US-ryan-high"]:
            model_dir = tmp_path / name
            model_dir.mkdir()
            (model_dir / f"{name}.onnx").write_bytes(b"\x00" * 1024)
            (model_dir / f"{name}.onnx.json").write_text("{}")
        cached = mgr.list_cached()
        assert sorted(cached) == ["en_US-lessac-medium", "en_US-ryan-high"]


# ---------------------------------------------------------------------------
# Model download (AC1, AC2)
# ---------------------------------------------------------------------------


class TestModelDownload:
    """AC1/AC2: Download models from Piper GitHub releases."""

    @pytest.mark.asyncio
    async def test_download_model_creates_files(self, tmp_path: Path) -> None:
        """download_model fetches .onnx and .onnx.json into cache dir."""
        from sidequest.voice.model_manager import PiperModelManager

        mgr = PiperModelManager(cache_dir=tmp_path)
        fake_onnx = b"\x00" * 2048
        fake_json = b'{"sample_rate": 22050}'

        with patch.object(mgr, "_fetch_file", new_callable=AsyncMock) as mock_fetch:
            mock_fetch.side_effect = [fake_onnx, fake_json]
            await mgr.download_model("en_US-lessac-medium")

        onnx_path = tmp_path / "en_US-lessac-medium" / "en_US-lessac-medium.onnx"
        json_path = tmp_path / "en_US-lessac-medium" / "en_US-lessac-medium.onnx.json"
        assert onnx_path.exists()
        assert json_path.exists()
        assert onnx_path.read_bytes() == fake_onnx

    @pytest.mark.asyncio
    async def test_download_skips_if_cached(self, tmp_path: Path) -> None:
        """AC3: Don't re-download if model already cached."""
        from sidequest.voice.model_manager import PiperModelManager

        mgr = PiperModelManager(cache_dir=tmp_path)
        # Pre-populate cache
        model_dir = tmp_path / "en_US-lessac-medium"
        model_dir.mkdir()
        (model_dir / "en_US-lessac-medium.onnx").write_bytes(b"\x00" * 1024)
        (model_dir / "en_US-lessac-medium.onnx.json").write_text("{}")

        with patch.object(mgr, "_fetch_file", new_callable=AsyncMock) as mock_fetch:
            await mgr.download_model("en_US-lessac-medium")
            mock_fetch.assert_not_called()

    @pytest.mark.asyncio
    async def test_download_creates_cache_dir(self, tmp_path: Path) -> None:
        """download_model creates the cache directory tree if it doesn't exist."""
        from sidequest.voice.model_manager import PiperModelManager

        cache = tmp_path / "deep" / "nested" / "cache"
        mgr = PiperModelManager(cache_dir=cache)

        with patch.object(mgr, "_fetch_file", new_callable=AsyncMock, return_value=b"\x00"):
            await mgr.download_model("en_US-lessac-medium")

        assert (cache / "en_US-lessac-medium").is_dir()

    @pytest.mark.asyncio
    async def test_download_url_format(self, tmp_path: Path) -> None:
        """AC2: Downloads use correct URL format from Piper releases."""
        from sidequest.voice.model_manager import PiperModelManager

        mgr = PiperModelManager(cache_dir=tmp_path)

        with patch.object(mgr, "_fetch_file", new_callable=AsyncMock, return_value=b"\x00") as mock_fetch:
            await mgr.download_model("en_US-lessac-medium")
            # Verify URLs contain the model name
            calls = mock_fetch.call_args_list
            assert len(calls) >= 2
            urls = [str(call.args[0]) for call in calls]
            assert any("en_US-lessac-medium" in url for url in urls)


# ---------------------------------------------------------------------------
# Model validation (AC3)
# ---------------------------------------------------------------------------


class TestModelValidation:
    """AC3: Integrity checking on downloaded models."""

    def test_validate_model_valid(self, tmp_path: Path) -> None:
        """validate_model returns True for valid model files."""
        from sidequest.voice.model_manager import PiperModelManager

        mgr = PiperModelManager(cache_dir=tmp_path)
        model_dir = tmp_path / "en_US-lessac-medium"
        model_dir.mkdir()
        (model_dir / "en_US-lessac-medium.onnx").write_bytes(b"\x00" * 1024)
        (model_dir / "en_US-lessac-medium.onnx.json").write_text('{"sample_rate": 22050}')
        assert mgr.validate_model("en_US-lessac-medium") is True

    def test_validate_model_missing(self, tmp_path: Path) -> None:
        """validate_model returns False for missing model."""
        from sidequest.voice.model_manager import PiperModelManager

        mgr = PiperModelManager(cache_dir=tmp_path)
        assert mgr.validate_model("nonexistent-model") is False

    def test_validate_model_zero_byte_onnx(self, tmp_path: Path) -> None:
        """validate_model returns False for zero-byte .onnx (corrupt)."""
        from sidequest.voice.model_manager import PiperModelManager

        mgr = PiperModelManager(cache_dir=tmp_path)
        model_dir = tmp_path / "en_US-lessac-medium"
        model_dir.mkdir()
        (model_dir / "en_US-lessac-medium.onnx").write_bytes(b"")
        (model_dir / "en_US-lessac-medium.onnx.json").write_text("{}")
        assert mgr.validate_model("en_US-lessac-medium") is False

    def test_validate_model_invalid_json(self, tmp_path: Path) -> None:
        """validate_model returns False when .onnx.json is malformed."""
        from sidequest.voice.model_manager import PiperModelManager

        mgr = PiperModelManager(cache_dir=tmp_path)
        model_dir = tmp_path / "en_US-lessac-medium"
        model_dir.mkdir()
        (model_dir / "en_US-lessac-medium.onnx").write_bytes(b"\x00" * 1024)
        (model_dir / "en_US-lessac-medium.onnx.json").write_text("not json{{{")
        assert mgr.validate_model("en_US-lessac-medium") is False


# ---------------------------------------------------------------------------
# Auto-download on demand (AC1)
# ---------------------------------------------------------------------------


class TestAutoDownloadOnDemand:
    """AC1: PiperEngine auto-downloads models on warm_up()."""

    @pytest.mark.asyncio
    async def test_ensure_model_downloads_if_missing(self, tmp_path: Path) -> None:
        """ensure_model triggers download when model not cached."""
        from sidequest.voice.model_manager import PiperModelManager

        mgr = PiperModelManager(cache_dir=tmp_path)

        with patch.object(mgr, "download_model", new_callable=AsyncMock) as mock_dl:
            await mgr.ensure_model("en_US-lessac-medium")
            mock_dl.assert_called_once_with("en_US-lessac-medium")

    @pytest.mark.asyncio
    async def test_ensure_model_skips_if_cached(self, tmp_path: Path) -> None:
        """ensure_model does nothing when model is already cached."""
        from sidequest.voice.model_manager import PiperModelManager

        mgr = PiperModelManager(cache_dir=tmp_path)
        # Pre-populate
        model_dir = tmp_path / "en_US-lessac-medium"
        model_dir.mkdir()
        (model_dir / "en_US-lessac-medium.onnx").write_bytes(b"\x00" * 1024)
        (model_dir / "en_US-lessac-medium.onnx.json").write_text("{}")

        with patch.object(mgr, "download_model", new_callable=AsyncMock) as mock_dl:
            await mgr.ensure_model("en_US-lessac-medium")
            mock_dl.assert_not_called()

    @pytest.mark.asyncio
    async def test_piper_engine_warm_up_triggers_auto_download(self, tmp_path: Path) -> None:
        """AC1: PiperEngine.warm_up() auto-downloads model if not present."""
        from sidequest.voice.model_manager import PiperModelManager
        from sidequest.voice.piper import PiperEngine

        mgr = PiperModelManager(cache_dir=tmp_path)
        engine = PiperEngine(model="en_US-lessac-medium", model_manager=mgr)

        with patch.object(mgr, "ensure_model", new_callable=AsyncMock) as mock_ensure:
            with patch.object(engine, "_load_model"):
                await engine.warm_up()
            mock_ensure.assert_called_once_with("en_US-lessac-medium")

    @pytest.mark.asyncio
    async def test_piper_engine_uses_model_manager_path(self, tmp_path: Path) -> None:
        """PiperEngine resolves model path through the model manager."""
        from sidequest.voice.model_manager import PiperModelManager
        from sidequest.voice.piper import PiperEngine

        mgr = PiperModelManager(cache_dir=tmp_path)
        engine = PiperEngine(model="en_US-lessac-medium", model_manager=mgr)

        expected_path = tmp_path / "en_US-lessac-medium" / "en_US-lessac-medium.onnx"
        assert engine.resolved_model_path("en_US-lessac-medium") == expected_path


# ---------------------------------------------------------------------------
# Progress logging (AC4)
# ---------------------------------------------------------------------------


class TestProgressLogging:
    """AC4: Download progress logged and visible during startup."""

    @pytest.mark.asyncio
    async def test_download_logs_progress(
        self, tmp_path: Path, caplog: pytest.LogCaptureFixture
    ) -> None:
        """Download emits log messages with progress info."""
        from sidequest.voice.model_manager import PiperModelManager

        mgr = PiperModelManager(cache_dir=tmp_path)

        with patch.object(mgr, "_fetch_file", new_callable=AsyncMock, return_value=b"\x00" * 100):
            with caplog.at_level(logging.INFO):
                await mgr.download_model("en_US-lessac-medium")

        # Should log at least start and completion
        messages = [r.message for r in caplog.records]
        assert any("en_US-lessac-medium" in m for m in messages)
        assert any("download" in m.lower() for m in messages)

    @pytest.mark.asyncio
    async def test_download_logs_start_and_complete(
        self, tmp_path: Path, caplog: pytest.LogCaptureFixture
    ) -> None:
        """Download logs both start and completion."""
        from sidequest.voice.model_manager import PiperModelManager

        mgr = PiperModelManager(cache_dir=tmp_path)

        with patch.object(mgr, "_fetch_file", new_callable=AsyncMock, return_value=b"\x00"):
            with caplog.at_level(logging.INFO):
                await mgr.download_model("en_US-lessac-medium")

        log_text = " ".join(r.message.lower() for r in caplog.records)
        assert "download" in log_text
        # Should indicate completion
        assert any(
            word in log_text for word in ["complete", "done", "finished", "saved", "cached"]
        )


# ---------------------------------------------------------------------------
# Genre pack model requirements (AC5)
# ---------------------------------------------------------------------------


class TestGenrePackModelRequirements:
    """AC5: Genre packs declare which voice models they require."""

    def test_genre_pack_has_required_voice_models_field(self) -> None:
        """GenrePack model should have a required_voice_models field defined in the schema."""
        from sidequest.genre.models import GenrePack

        # required_voice_models must be a declared field, not just accepted via extra="allow"
        assert "required_voice_models" in GenrePack.model_fields

        pack = GenrePack(
            meta={"name": "test", "version": "1.0", "description": "test"},
            lore={"world_name": "Test"},
            rules={},
            prompts={},
            required_voice_models=["en_US-lessac-medium", "en_US-ryan-high"],
        )
        assert pack.required_voice_models == ["en_US-lessac-medium", "en_US-ryan-high"]

    def test_genre_pack_default_empty_models(self) -> None:
        """required_voice_models defaults to empty list."""
        from sidequest.genre.models import GenrePack

        pack = GenrePack(
            meta={"name": "test", "version": "1.0", "description": "test"},
            lore={"world_name": "Test"},
            rules={},
            prompts={},
        )
        assert pack.required_voice_models == []

    def test_voice_presets_yaml_extracts_models(self) -> None:
        """VoicePresets should expose which unique models are referenced."""
        from sidequest.genre.models import VoicePresets

        presets = VoicePresets(
            narrator={"model": "en_US-lessac-high"},
            innkeeper={"model": "en_US-ryan-high"},
            elf_mage={"model": "en_US-lessac-high"},  # duplicate
        )
        models = presets.referenced_models()
        assert sorted(models) == ["en_US-lessac-high", "en_US-ryan-high"]


# ---------------------------------------------------------------------------
# GenrePackLoader validation (AC6)
# ---------------------------------------------------------------------------


class TestGenrePackLoaderModelValidation:
    """AC6: GenrePackLoader validates model availability at load time."""

    def test_loader_warns_missing_models(self, tmp_path: Path) -> None:
        """GenrePackLoader.validate_voice_models warns about missing models."""
        from sidequest.voice.model_manager import PiperModelManager

        mgr = PiperModelManager(cache_dir=tmp_path)
        # No models cached
        missing = mgr.find_missing_models(["en_US-lessac-medium", "en_US-ryan-high"])
        assert sorted(missing) == ["en_US-lessac-medium", "en_US-ryan-high"]

    def test_loader_reports_no_missing_when_all_cached(self, tmp_path: Path) -> None:
        """find_missing_models returns empty when all models present."""
        from sidequest.voice.model_manager import PiperModelManager

        mgr = PiperModelManager(cache_dir=tmp_path)
        for name in ["en_US-lessac-medium"]:
            model_dir = tmp_path / name
            model_dir.mkdir()
            (model_dir / f"{name}.onnx").write_bytes(b"\x00" * 1024)
            (model_dir / f"{name}.onnx.json").write_text("{}")
        missing = mgr.find_missing_models(["en_US-lessac-medium"])
        assert missing == []

    @pytest.mark.asyncio
    async def test_ensure_all_models_downloads_missing(self, tmp_path: Path) -> None:
        """ensure_all_models downloads each missing model."""
        from sidequest.voice.model_manager import PiperModelManager

        mgr = PiperModelManager(cache_dir=tmp_path)
        models = ["en_US-lessac-medium", "en_US-ryan-high"]

        with patch.object(mgr, "download_model", new_callable=AsyncMock) as mock_dl:
            await mgr.ensure_all_models(models)
            assert mock_dl.call_count == 2
            downloaded = sorted(call.args[0] for call in mock_dl.call_args_list)
            assert downloaded == sorted(models)


# ---------------------------------------------------------------------------
# Error handling (AC7)
# ---------------------------------------------------------------------------


class TestDownloadErrorHandling:
    """AC7: Graceful fallback if download fails."""

    @pytest.mark.asyncio
    async def test_network_failure_raises_model_download_error(self, tmp_path: Path) -> None:
        """Network failure raises ModelDownloadError with descriptive message."""
        from sidequest.voice.model_manager import ModelDownloadError, PiperModelManager

        mgr = PiperModelManager(cache_dir=tmp_path)

        with patch.object(
            mgr,
            "_fetch_file",
            new_callable=AsyncMock,
            side_effect=ConnectionError("network unreachable"),
        ):
            with pytest.raises(ModelDownloadError, match="en_US-lessac-medium"):
                await mgr.download_model("en_US-lessac-medium")

    @pytest.mark.asyncio
    async def test_invalid_model_name_raises(self, tmp_path: Path) -> None:
        """Invalid model name raises ValueError."""
        from sidequest.voice.model_manager import PiperModelManager

        mgr = PiperModelManager(cache_dir=tmp_path)
        with pytest.raises(ValueError, match="invalid"):
            await mgr.download_model("../../etc/passwd")

    @pytest.mark.asyncio
    async def test_download_error_includes_manual_fallback_hint(self, tmp_path: Path) -> None:
        """AC7: Error message suggests manual download as fallback."""
        from sidequest.voice.model_manager import ModelDownloadError, PiperModelManager

        mgr = PiperModelManager(cache_dir=tmp_path)

        with patch.object(
            mgr,
            "_fetch_file",
            new_callable=AsyncMock,
            side_effect=ConnectionError("timeout"),
        ):
            with pytest.raises(ModelDownloadError) as exc_info:
                await mgr.download_model("en_US-lessac-medium")
            # Error should mention manual download as a fallback
            assert "manual" in str(exc_info.value).lower() or "manually" in str(exc_info.value).lower()

    @pytest.mark.asyncio
    async def test_partial_download_cleanup(self, tmp_path: Path) -> None:
        """Failed download cleans up partial files (no corrupt cache entries)."""
        from sidequest.voice.model_manager import ModelDownloadError, PiperModelManager

        mgr = PiperModelManager(cache_dir=tmp_path)

        call_count = 0

        async def fail_on_second(url: str) -> bytes:
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                return b"\x00" * 1024  # onnx succeeds
            raise ConnectionError("failed on json")

        with patch.object(mgr, "_fetch_file", new_callable=AsyncMock, side_effect=fail_on_second):
            with pytest.raises(ModelDownloadError):
                await mgr.download_model("en_US-lessac-medium")

        # Partial files should be cleaned up
        model_dir = tmp_path / "en_US-lessac-medium"
        if model_dir.exists():
            assert not (model_dir / "en_US-lessac-medium.onnx").exists()

    @pytest.mark.asyncio
    async def test_disk_write_error_raises(self, tmp_path: Path) -> None:
        """Disk write failure raises ModelDownloadError."""
        from sidequest.voice.model_manager import ModelDownloadError, PiperModelManager

        mgr = PiperModelManager(cache_dir=tmp_path)

        with patch.object(mgr, "_fetch_file", new_callable=AsyncMock, return_value=b"\x00" * 100):
            with patch("builtins.open", side_effect=OSError("disk full")):
                with pytest.raises(ModelDownloadError, match="disk"):
                    await mgr.download_model("en_US-lessac-medium")

    @pytest.mark.asyncio
    async def test_ensure_model_logs_warning_on_failure(
        self, tmp_path: Path, caplog: pytest.LogCaptureFixture
    ) -> None:
        """AC7: ensure_model logs warning when download fails but doesn't crash."""
        from sidequest.voice.model_manager import ModelDownloadError, PiperModelManager

        mgr = PiperModelManager(cache_dir=tmp_path)

        with patch.object(
            mgr,
            "download_model",
            new_callable=AsyncMock,
            side_effect=ModelDownloadError("network error"),
        ):
            with caplog.at_level(logging.WARNING):
                with pytest.raises(ModelDownloadError):
                    await mgr.ensure_model("en_US-lessac-medium")

        messages = " ".join(r.message.lower() for r in caplog.records)
        assert "en_us-lessac-medium" in messages


# ---------------------------------------------------------------------------
# ModelDownloadError import
# ---------------------------------------------------------------------------


class TestModelDownloadError:
    """ModelDownloadError should be importable from model_manager or errors."""

    def test_import_from_model_manager(self) -> None:
        from sidequest.voice.model_manager import ModelDownloadError  # noqa: F401

    def test_is_synthesis_error_subclass(self) -> None:
        """ModelDownloadError should inherit from SynthesisError."""
        from sidequest.voice.errors import SynthesisError
        from sidequest.voice.model_manager import ModelDownloadError

        assert issubclass(ModelDownloadError, SynthesisError)

    def test_model_download_error_has_model_name(self) -> None:
        """ModelDownloadError stores the model name for programmatic access."""
        from sidequest.voice.model_manager import ModelDownloadError

        err = ModelDownloadError("download failed", model_name="en_US-lessac-medium")
        assert err.model_name == "en_US-lessac-medium"


# ---------------------------------------------------------------------------
# Model name validation
# ---------------------------------------------------------------------------


class TestModelNameValidation:
    """Model names must be validated to prevent path traversal and invalid names."""

    def test_valid_model_name(self, tmp_path: Path) -> None:
        from sidequest.voice.model_manager import PiperModelManager

        mgr = PiperModelManager(cache_dir=tmp_path)
        # Should not raise
        mgr.validate_model_name("en_US-lessac-medium")

    def test_path_traversal_rejected(self, tmp_path: Path) -> None:
        from sidequest.voice.model_manager import PiperModelManager

        mgr = PiperModelManager(cache_dir=tmp_path)
        with pytest.raises(ValueError):
            mgr.validate_model_name("../../../etc/passwd")

    def test_slash_in_name_rejected(self, tmp_path: Path) -> None:
        from sidequest.voice.model_manager import PiperModelManager

        mgr = PiperModelManager(cache_dir=tmp_path)
        with pytest.raises(ValueError):
            mgr.validate_model_name("foo/bar")

    def test_empty_name_rejected(self, tmp_path: Path) -> None:
        from sidequest.voice.model_manager import PiperModelManager

        mgr = PiperModelManager(cache_dir=tmp_path)
        with pytest.raises(ValueError):
            mgr.validate_model_name("")


# ---------------------------------------------------------------------------
# Concurrent download safety
# ---------------------------------------------------------------------------


class TestConcurrentDownloads:
    """Multiple ensure_model calls for the same model shouldn't duplicate work."""

    @pytest.mark.asyncio
    async def test_concurrent_ensure_model_downloads_once(self, tmp_path: Path) -> None:
        """Two concurrent ensure_model calls for same model should download only once."""
        import asyncio

        from sidequest.voice.model_manager import PiperModelManager

        mgr = PiperModelManager(cache_dir=tmp_path)
        download_count = 0

        original_download = mgr.download_model

        async def counting_download(name: str) -> None:
            nonlocal download_count
            download_count += 1
            # Simulate writing files
            model_dir = tmp_path / name
            model_dir.mkdir(exist_ok=True)
            (model_dir / f"{name}.onnx").write_bytes(b"\x00" * 1024)
            (model_dir / f"{name}.onnx.json").write_text("{}")

        with patch.object(mgr, "download_model", new_callable=AsyncMock, side_effect=counting_download):
            await asyncio.gather(
                mgr.ensure_model("en_US-lessac-medium"),
                mgr.ensure_model("en_US-lessac-medium"),
            )

        assert download_count <= 1
