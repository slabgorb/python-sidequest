"""Tests for GPU availability detection — story 8-19 AC2.

GPU detection must check for CUDA/MPS availability on startup and report
a clear result so the renderer factory can decide between SubprocessRenderer
and NullRenderer.

Acceptance criteria:
  AC2: GPU availability detection on startup (cuda check or fallback)
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest


# ---------------------------------------------------------------------------
# Module & function existence
# ---------------------------------------------------------------------------


class TestGpuDetectionModuleExists:
    """sidequest.media.gpu_detect module must exist with detect_gpu()."""

    def test_module_importable(self):
        """gpu_detect module must be importable."""
        from sidequest.media import gpu_detect  # noqa: F401

    def test_detect_gpu_function_exists(self):
        """detect_gpu() must be importable from the module."""
        from sidequest.media.gpu_detect import detect_gpu  # noqa: F401

    def test_detect_gpu_returns_gpu_info(self):
        """detect_gpu() should return a GpuInfo dataclass/model."""
        from sidequest.media.gpu_detect import GpuInfo, detect_gpu

        result = detect_gpu()
        assert isinstance(result, GpuInfo)


# ---------------------------------------------------------------------------
# GpuInfo model
# ---------------------------------------------------------------------------


class TestGpuInfoModel:
    """GpuInfo must expose availability, backend type, and device name."""

    def test_gpu_info_has_available_field(self):
        from sidequest.media.gpu_detect import GpuInfo

        info = GpuInfo(available=True, backend="mps", device_name="Apple M2 Max")
        assert info.available is True

    def test_gpu_info_has_backend_field(self):
        from sidequest.media.gpu_detect import GpuInfo

        info = GpuInfo(available=True, backend="cuda", device_name="RTX 4090")
        assert info.backend == "cuda"

    def test_gpu_info_has_device_name(self):
        from sidequest.media.gpu_detect import GpuInfo

        info = GpuInfo(available=False, backend="none", device_name="")
        assert info.device_name == ""

    def test_gpu_info_unavailable_state(self):
        from sidequest.media.gpu_detect import GpuInfo

        info = GpuInfo(available=False, backend="none", device_name="")
        assert info.available is False
        assert info.backend == "none"


# ---------------------------------------------------------------------------
# CUDA detection
# ---------------------------------------------------------------------------


class TestCudaDetection:
    """detect_gpu() must detect CUDA when torch.cuda.is_available() is True."""

    def test_cuda_available(self):
        """When CUDA is available, detect_gpu().available should be True."""
        from sidequest.media.gpu_detect import detect_gpu

        mock_torch = MagicMock()
        mock_torch.cuda.is_available.return_value = True
        mock_torch.cuda.get_device_name.return_value = "NVIDIA RTX 4090"
        mock_torch.backends.mps.is_available.return_value = False

        with patch.dict("sys.modules", {"torch": mock_torch}):
            result = detect_gpu()

        assert result.available is True
        assert result.backend == "cuda"
        assert "RTX 4090" in result.device_name

    def test_cuda_not_available_falls_through(self):
        """When CUDA is not available, should check MPS next."""
        from sidequest.media.gpu_detect import detect_gpu

        mock_torch = MagicMock()
        mock_torch.cuda.is_available.return_value = False
        mock_torch.backends.mps.is_available.return_value = True

        with patch.dict("sys.modules", {"torch": mock_torch}):
            result = detect_gpu()

        assert result.available is True
        assert result.backend == "mps"


# ---------------------------------------------------------------------------
# MPS (Apple Silicon) detection
# ---------------------------------------------------------------------------


class TestMpsDetection:
    """detect_gpu() must detect Apple MPS when available."""

    def test_mps_available(self):
        """When MPS is available (no CUDA), detect_gpu() should report MPS."""
        from sidequest.media.gpu_detect import detect_gpu

        mock_torch = MagicMock()
        mock_torch.cuda.is_available.return_value = False
        mock_torch.backends.mps.is_available.return_value = True

        with patch.dict("sys.modules", {"torch": mock_torch}):
            result = detect_gpu()

        assert result.available is True
        assert result.backend == "mps"


# ---------------------------------------------------------------------------
# No GPU fallback
# ---------------------------------------------------------------------------


class TestNoGpuFallback:
    """detect_gpu() must handle no GPU gracefully."""

    def test_no_gpu_returns_unavailable(self):
        """When neither CUDA nor MPS is available, available should be False."""
        from sidequest.media.gpu_detect import detect_gpu

        mock_torch = MagicMock()
        mock_torch.cuda.is_available.return_value = False
        mock_torch.backends.mps.is_available.return_value = False

        with patch.dict("sys.modules", {"torch": mock_torch}):
            result = detect_gpu()

        assert result.available is False
        assert result.backend == "none"

    def test_no_torch_installed_returns_unavailable(self):
        """When torch is not installed, detect_gpu() should not crash."""
        from sidequest.media.gpu_detect import detect_gpu

        with patch.dict("sys.modules", {"torch": None}):
            result = detect_gpu()

        assert result.available is False
        assert result.backend == "none"

    def test_torch_import_error_returns_unavailable(self):
        """When torch import raises, detect_gpu() should return unavailable."""
        from sidequest.media.gpu_detect import detect_gpu

        import builtins
        real_import = builtins.__import__

        def mock_import(name, *args, **kwargs):
            if name == "torch":
                raise ImportError("No module named 'torch'")
            return real_import(name, *args, **kwargs)

        with patch("builtins.__import__", side_effect=mock_import):
            result = detect_gpu()

        assert result.available is False
