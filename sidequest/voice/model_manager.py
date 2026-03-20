"""Piper model auto-download and cache management."""

from __future__ import annotations

import asyncio
import json
import logging
import shutil
from pathlib import Path

from sidequest.voice.errors import SynthesisError

logger = logging.getLogger(__name__)

PIPER_RELEASE_BASE = (
    "https://github.com/rhasspy/piper/releases/download/v0.0.2"
)


class ModelDownloadError(SynthesisError):
    """Failed to download a Piper voice model."""

    def __init__(self, message: str, *, model_name: str = "") -> None:
        super().__init__(message)
        self.model_name = model_name


class PiperModelManager:
    """Download, cache, and validate Piper TTS voice models."""

    DEFAULT_CACHE_DIR = Path.home() / ".sidequest" / "models" / "piper"

    def __init__(self, *, cache_dir: Path | None = None) -> None:
        self.cache_dir = cache_dir or self.DEFAULT_CACHE_DIR
        self._locks: dict[str, asyncio.Lock] = {}
        self._global_lock = asyncio.Lock()

    # -- Name validation -----------------------------------------------------

    def validate_model_name(self, name: str) -> None:
        """Raise ValueError if model name is invalid or contains path traversal."""
        if not name:
            raise ValueError("invalid model name: name must not be empty")
        if "/" in name or "\\" in name:
            raise ValueError(f"invalid model name: slashes not allowed: {name!r}")
        if ".." in name:
            raise ValueError(f"invalid model name: path traversal not allowed: {name!r}")

    # -- Path helpers --------------------------------------------------------

    def model_path(self, name: str) -> Path:
        """Return the expected path of the .onnx file for a model."""
        return self.cache_dir / name / f"{name}.onnx"

    # -- Cache checking ------------------------------------------------------

    def is_cached(self, name: str) -> bool:
        """Check if a model is fully cached (non-empty .onnx + .onnx.json)."""
        onnx = self.cache_dir / name / f"{name}.onnx"
        json_cfg = self.cache_dir / name / f"{name}.onnx.json"
        return onnx.exists() and onnx.stat().st_size > 0 and json_cfg.exists()

    def validate_model(self, name: str) -> bool:
        """Validate a cached model: onnx non-empty and json is parseable."""
        onnx = self.cache_dir / name / f"{name}.onnx"
        json_cfg = self.cache_dir / name / f"{name}.onnx.json"
        if not onnx.exists() or onnx.stat().st_size == 0:
            return False
        if not json_cfg.exists():
            return False
        try:
            json.loads(json_cfg.read_text())
        except (json.JSONDecodeError, ValueError):
            return False
        return True

    def list_cached(self) -> list[str]:
        """Return names of all valid cached models."""
        if not self.cache_dir.exists():
            return []
        result = []
        for d in sorted(self.cache_dir.iterdir()):
            if d.is_dir() and self.is_cached(d.name):
                result.append(d.name)
        return result

    def find_missing_models(self, names: list[str]) -> list[str]:
        """Return model names from the list that are not cached."""
        return [n for n in names if not self.is_cached(n)]

    # -- Download ------------------------------------------------------------

    async def _fetch_file(self, url: str) -> bytes:
        """Fetch a file from a URL. Overridden in tests via patch."""
        import aiohttp

        async with aiohttp.ClientSession() as session:
            async with session.get(url) as resp:
                resp.raise_for_status()
                return await resp.read()

    async def download_model(self, name: str) -> None:
        """Download a Piper model (.onnx + .onnx.json) into the cache."""
        self.validate_model_name(name)

        if self.is_cached(name):
            return

        logger.info("Downloading Piper model %s...", name)

        model_dir = self.cache_dir / name
        model_dir.mkdir(parents=True, exist_ok=True)

        onnx_url = f"{PIPER_RELEASE_BASE}/{name}.onnx"
        json_url = f"{PIPER_RELEASE_BASE}/{name}.onnx.json"

        try:
            onnx_data = await self._fetch_file(onnx_url)
            json_data = await self._fetch_file(json_url)

            onnx_path = model_dir / f"{name}.onnx"
            json_path = model_dir / f"{name}.onnx.json"

            with open(onnx_path, "wb") as f:
                f.write(onnx_data)
            with open(json_path, "wb") as f:
                f.write(json_data)
        except ModelDownloadError:
            raise
        except Exception as exc:
            # Clean up partial downloads
            for f in model_dir.iterdir():
                f.unlink(missing_ok=True)
            if model_dir.exists() and not any(model_dir.iterdir()):
                shutil.rmtree(model_dir, ignore_errors=True)
            raise ModelDownloadError(
                f"Failed to download model '{name}': {exc}. "
                f"You can manually download it from {PIPER_RELEASE_BASE}/ "
                f"and place the files in {model_dir}",
                model_name=name,
            ) from exc

        logger.info("Download complete: %s cached in %s", name, model_dir)

    async def ensure_model(self, name: str) -> None:
        """Ensure a model is cached, downloading if necessary. Deduplicates concurrent calls."""
        if self.is_cached(name):
            return

        async with self._global_lock:
            if name not in self._locks:
                self._locks[name] = asyncio.Lock()
            lock = self._locks[name]

        async with lock:
            if self.is_cached(name):
                return
            try:
                await self.download_model(name)
            except ModelDownloadError:
                logger.warning("Failed to download model %s", name)
                raise

    async def ensure_all_models(self, names: list[str]) -> None:
        """Ensure all listed models are cached."""
        for name in names:
            await self.download_model(name)
