"""Tests for ModelMemoryManager — GPU memory budget coordinator.

Story 5-10: ModelMemoryManager — 80GB shared ML budget
RED phase — tests for the ModelMemoryManager that coordinates GPU memory
across multiple ML backends (MusicGen, SDXL, TTS, etc.) on M3 Max.

Acceptance criteria covered:
  - Init with budget_bytes (default 80GB)
  - register(backend) adds a backend to management
  - total_usage sums all registered backends' gpu_memory_bytes
  - available returns budget_bytes - total_usage
  - ensure_loaded(backend) warms up if not ready, evicts LRU if over budget
  - Eviction: shutdown least-recently-used backend when loading would exceed budget
  - LRU tracking: ensure_loaded updates last-used timestamp
  - Multiple evictions if needed to fit new model
  - Won't evict the backend being loaded
  - status() returns dict of backend states
  - Unregister backend
  - Budget exceeded error if single model exceeds total budget
"""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, patch

import pytest

from sidequest.audio.musicgen_backend import MusicGenBackend
from sidequest.audio.protocol import AudioBackend
from sidequest.ml.memory_manager import ModelMemoryManager


# ---------------------------------------------------------------------------
# Helpers — fake backends with controllable memory sizes
# ---------------------------------------------------------------------------

_80_GB = 80 * 1024 * 1024 * 1024


class FakeBackend(AudioBackend):
    """A minimal AudioBackend stub with configurable memory footprint."""

    def __init__(self, backend_name: str, memory_bytes: int) -> None:
        self._name = backend_name
        self._memory_bytes = memory_bytes
        self._is_ready = False

    @property
    def name(self) -> str:
        return self._name

    @property
    def is_ready(self) -> bool:
        return self._is_ready

    @property
    def gpu_memory_bytes(self) -> int:
        return self._memory_bytes if self._is_ready else 0

    def supports_lane(self, lane):
        return False

    async def warm_up(self) -> None:
        self._is_ready = True

    async def shutdown(self) -> None:
        self._is_ready = False

    async def play(self, cue):
        raise NotImplementedError


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def manager() -> ModelMemoryManager:
    """A ModelMemoryManager with the default 80GB budget."""
    return ModelMemoryManager()


@pytest.fixture
def small_backend() -> FakeBackend:
    """A small backend using 1GB."""
    return FakeBackend("small_model", 1 * 1024 * 1024 * 1024)


@pytest.fixture
def medium_backend() -> FakeBackend:
    """A medium backend using 20GB."""
    return FakeBackend("medium_model", 20 * 1024 * 1024 * 1024)


@pytest.fixture
def large_backend() -> FakeBackend:
    """A large backend using 50GB."""
    return FakeBackend("large_model", 50 * 1024 * 1024 * 1024)


@pytest.fixture
def oversized_backend() -> FakeBackend:
    """A backend that exceeds the entire 80GB budget on its own."""
    return FakeBackend("oversized_model", 100 * 1024 * 1024 * 1024)


# ---------------------------------------------------------------------------
# Initialization
# ---------------------------------------------------------------------------


class TestInit:
    """ModelMemoryManager initializes with a configurable budget."""

    def test_default_budget_is_80gb(self):
        mgr = ModelMemoryManager()
        assert mgr.budget_bytes == _80_GB

    def test_custom_budget(self):
        mgr = ModelMemoryManager(budget_bytes=40 * 1024 * 1024 * 1024)
        assert mgr.budget_bytes == 40 * 1024 * 1024 * 1024

    def test_initial_total_usage_is_zero(self, manager: ModelMemoryManager):
        assert manager.total_usage == 0

    def test_initial_available_equals_budget(self, manager: ModelMemoryManager):
        assert manager.available == _80_GB


# ---------------------------------------------------------------------------
# Register / unregister
# ---------------------------------------------------------------------------


class TestRegister:
    """register(backend) adds a backend to management."""

    def test_register_backend(
        self, manager: ModelMemoryManager, small_backend: FakeBackend
    ):
        manager.register(small_backend)
        names = [s["name"] for s in manager.status()]
        assert "small_model" in names

    def test_register_multiple_backends(self, manager: ModelMemoryManager):
        b1 = FakeBackend("model_a", 1_000_000)
        b2 = FakeBackend("model_b", 2_000_000)
        manager.register(b1)
        manager.register(b2)
        names = [s["name"] for s in manager.status()]
        assert "model_a" in names
        assert "model_b" in names

    def test_register_same_backend_twice_is_idempotent(
        self,
        manager: ModelMemoryManager,
        small_backend: FakeBackend,
    ):
        manager.register(small_backend)
        manager.register(small_backend)
        assert len(manager.status()) == 1

    def test_unregister_backend(
        self,
        manager: ModelMemoryManager,
        small_backend: FakeBackend,
    ):
        manager.register(small_backend)
        manager.unregister(small_backend)
        names = [s["name"] for s in manager.status()]
        assert "small_model" not in names

    def test_unregister_unknown_backend_is_noop(
        self,
        manager: ModelMemoryManager,
        small_backend: FakeBackend,
    ):
        """Unregistering a backend that was never registered should not raise."""
        manager.unregister(small_backend)  # should not raise


# ---------------------------------------------------------------------------
# Usage tracking
# ---------------------------------------------------------------------------


class TestUsageTracking:
    """total_usage and available reflect loaded backends' memory."""

    @pytest.mark.asyncio
    async def test_total_usage_reflects_loaded_backends(
        self,
        manager: ModelMemoryManager,
        small_backend: FakeBackend,
    ):
        manager.register(small_backend)
        await manager.ensure_loaded(small_backend)
        assert manager.total_usage == small_backend.gpu_memory_bytes

    @pytest.mark.asyncio
    async def test_available_decreases_after_load(
        self,
        manager: ModelMemoryManager,
        small_backend: FakeBackend,
    ):
        manager.register(small_backend)
        await manager.ensure_loaded(small_backend)
        expected = _80_GB - small_backend.gpu_memory_bytes
        assert manager.available == expected

    @pytest.mark.asyncio
    async def test_total_usage_sums_multiple_backends(
        self,
        manager: ModelMemoryManager,
    ):
        b1 = FakeBackend("a", 10 * 1024 * 1024 * 1024)
        b2 = FakeBackend("b", 20 * 1024 * 1024 * 1024)
        manager.register(b1)
        manager.register(b2)
        await manager.ensure_loaded(b1)
        await manager.ensure_loaded(b2)
        assert manager.total_usage == 30 * 1024 * 1024 * 1024

    def test_unloaded_backend_contributes_zero(
        self,
        manager: ModelMemoryManager,
        small_backend: FakeBackend,
    ):
        """A registered-but-not-loaded backend reports 0 memory."""
        manager.register(small_backend)
        assert manager.total_usage == 0


# ---------------------------------------------------------------------------
# ensure_loaded — warm up + eviction
# ---------------------------------------------------------------------------


class TestEnsureLoaded:
    """ensure_loaded(backend) loads the model, evicting LRU if needed."""

    @pytest.mark.asyncio
    async def test_ensure_loaded_warms_up_backend(
        self,
        manager: ModelMemoryManager,
        small_backend: FakeBackend,
    ):
        manager.register(small_backend)
        assert small_backend.is_ready is False
        await manager.ensure_loaded(small_backend)
        assert small_backend.is_ready is True

    @pytest.mark.asyncio
    async def test_ensure_loaded_already_ready_is_noop(
        self,
        manager: ModelMemoryManager,
        small_backend: FakeBackend,
    ):
        manager.register(small_backend)
        await manager.ensure_loaded(small_backend)
        # Second call should not raise or re-warm
        await manager.ensure_loaded(small_backend)
        assert small_backend.is_ready is True

    @pytest.mark.asyncio
    async def test_ensure_loaded_updates_lru_timestamp(
        self,
        manager: ModelMemoryManager,
        small_backend: FakeBackend,
    ):
        manager.register(small_backend)
        await manager.ensure_loaded(small_backend)
        status_before = [s for s in manager.status() if s["name"] == "small_model"][0]
        last_used_before = status_before["last_used"]

        # Small delay to ensure timestamp changes
        await asyncio.sleep(0.01)
        await manager.ensure_loaded(small_backend)

        status_after = [s for s in manager.status() if s["name"] == "small_model"][0]
        last_used_after = status_after["last_used"]
        assert last_used_after > last_used_before


# ---------------------------------------------------------------------------
# LRU eviction
# ---------------------------------------------------------------------------


class TestEviction:
    """When loading would exceed budget, evict least-recently-used backends."""

    @pytest.mark.asyncio
    async def test_evicts_lru_when_over_budget(self):
        """Loading a new backend when budget is full evicts the oldest."""
        mgr = ModelMemoryManager(budget_bytes=50 * 1024 * 1024 * 1024)  # 50GB budget
        b1 = FakeBackend("old_model", 30 * 1024 * 1024 * 1024)  # 30GB
        b2 = FakeBackend("new_model", 30 * 1024 * 1024 * 1024)  # 30GB

        mgr.register(b1)
        mgr.register(b2)

        await mgr.ensure_loaded(b1)  # 30GB used
        assert b1.is_ready is True

        await mgr.ensure_loaded(b2)  # would be 60GB > 50GB, must evict b1
        assert b2.is_ready is True
        assert b1.is_ready is False  # evicted

    @pytest.mark.asyncio
    async def test_evicts_least_recently_used_first(self):
        """When multiple backends loaded, the one used longest ago is evicted."""
        mgr = ModelMemoryManager(budget_bytes=50 * 1024 * 1024 * 1024)
        b1 = FakeBackend("oldest", 20 * 1024 * 1024 * 1024)
        b2 = FakeBackend("middle", 20 * 1024 * 1024 * 1024)
        b3 = FakeBackend("newest", 20 * 1024 * 1024 * 1024)

        mgr.register(b1)
        mgr.register(b2)
        mgr.register(b3)

        await mgr.ensure_loaded(b1)
        await asyncio.sleep(0.01)
        await mgr.ensure_loaded(b2)  # b1 is now the LRU
        await asyncio.sleep(0.01)

        # Loading b3 (20GB) would make total 60GB > 50GB
        # b1 should be evicted (oldest), not b2
        await mgr.ensure_loaded(b3)
        assert b1.is_ready is False  # evicted (LRU)
        assert b2.is_ready is True  # kept (more recent)
        assert b3.is_ready is True  # just loaded

    @pytest.mark.asyncio
    async def test_multiple_evictions_to_fit(self):
        """May need to evict multiple backends to free enough memory."""
        mgr = ModelMemoryManager(budget_bytes=50 * 1024 * 1024 * 1024)
        b1 = FakeBackend("small_a", 15 * 1024 * 1024 * 1024)
        b2 = FakeBackend("small_b", 15 * 1024 * 1024 * 1024)
        b3 = FakeBackend("big", 40 * 1024 * 1024 * 1024)

        mgr.register(b1)
        mgr.register(b2)
        mgr.register(b3)

        await mgr.ensure_loaded(b1)
        await asyncio.sleep(0.01)
        await mgr.ensure_loaded(b2)  # 30GB used

        # Loading b3 (40GB) needs 40GB free. Only 20GB available.
        # Must evict BOTH b1 and b2 (30GB freed) to have 50GB free.
        await mgr.ensure_loaded(b3)
        assert b1.is_ready is False
        assert b2.is_ready is False
        assert b3.is_ready is True

    @pytest.mark.asyncio
    async def test_wont_evict_backend_being_loaded(self):
        """The backend we're loading must not be evicted during its own load."""
        mgr = ModelMemoryManager(budget_bytes=50 * 1024 * 1024 * 1024)
        b1 = FakeBackend("other", 30 * 1024 * 1024 * 1024)
        b2 = FakeBackend("target", 30 * 1024 * 1024 * 1024)

        mgr.register(b1)
        mgr.register(b2)

        await mgr.ensure_loaded(b1)
        # b2 needs 30GB, only 20GB free. Evict b1 (not b2 itself).
        await mgr.ensure_loaded(b2)
        assert b2.is_ready is True
        assert b1.is_ready is False

    @pytest.mark.asyncio
    async def test_lru_refreshed_by_ensure_loaded(self):
        """Using ensure_loaded on an already-loaded backend refreshes its LRU position."""
        mgr = ModelMemoryManager(budget_bytes=50 * 1024 * 1024 * 1024)
        b1 = FakeBackend("model_a", 20 * 1024 * 1024 * 1024)
        b2 = FakeBackend("model_b", 20 * 1024 * 1024 * 1024)
        b3 = FakeBackend("model_c", 20 * 1024 * 1024 * 1024)

        mgr.register(b1)
        mgr.register(b2)
        mgr.register(b3)

        await mgr.ensure_loaded(b1)
        await asyncio.sleep(0.01)
        await mgr.ensure_loaded(b2)
        await asyncio.sleep(0.01)

        # Refresh b1 so it's no longer LRU
        await mgr.ensure_loaded(b1)
        await asyncio.sleep(0.01)

        # Now b2 is LRU. Loading b3 should evict b2, not b1.
        await mgr.ensure_loaded(b3)
        assert b1.is_ready is True  # refreshed, kept
        assert b2.is_ready is False  # LRU, evicted
        assert b3.is_ready is True  # just loaded


# ---------------------------------------------------------------------------
# Budget exceeded — single model too large
# ---------------------------------------------------------------------------


class TestBudgetExceeded:
    """Error when a single model exceeds the entire budget."""

    @pytest.mark.asyncio
    async def test_single_model_exceeds_budget_raises(
        self,
        manager: ModelMemoryManager,
        oversized_backend: FakeBackend,
    ):
        """A backend needing 100GB on an 80GB budget should raise."""
        manager.register(oversized_backend)
        with pytest.raises((MemoryError, ValueError)):
            await manager.ensure_loaded(oversized_backend)

    @pytest.mark.asyncio
    async def test_budget_exceeded_does_not_evict_others(self):
        """When a model can't fit even with all others evicted, don't evict anyone."""
        mgr = ModelMemoryManager(budget_bytes=50 * 1024 * 1024 * 1024)
        existing = FakeBackend("existing", 20 * 1024 * 1024 * 1024)
        huge = FakeBackend("huge", 60 * 1024 * 1024 * 1024)

        mgr.register(existing)
        mgr.register(huge)

        await mgr.ensure_loaded(existing)
        with pytest.raises((MemoryError, ValueError)):
            await mgr.ensure_loaded(huge)
        # Existing backend should still be loaded — no pointless eviction
        assert existing.is_ready is True


# ---------------------------------------------------------------------------
# status() — introspection
# ---------------------------------------------------------------------------


class TestStatus:
    """status() returns a list of dicts describing each backend's state."""

    @pytest.mark.asyncio
    async def test_status_returns_list(self, manager: ModelMemoryManager):
        assert isinstance(manager.status(), list)

    @pytest.mark.asyncio
    async def test_status_entry_has_required_keys(
        self,
        manager: ModelMemoryManager,
        small_backend: FakeBackend,
    ):
        manager.register(small_backend)
        await manager.ensure_loaded(small_backend)
        entries = manager.status()
        assert len(entries) == 1
        entry = entries[0]
        assert "name" in entry
        assert "memory" in entry
        assert "is_ready" in entry
        assert "last_used" in entry

    @pytest.mark.asyncio
    async def test_status_reflects_loaded_state(
        self,
        manager: ModelMemoryManager,
        small_backend: FakeBackend,
    ):
        manager.register(small_backend)
        entry_before = [s for s in manager.status() if s["name"] == "small_model"][0]
        assert entry_before["is_ready"] is False

        await manager.ensure_loaded(small_backend)
        entry_after = [s for s in manager.status() if s["name"] == "small_model"][0]
        assert entry_after["is_ready"] is True
        assert entry_after["memory"] > 0

    @pytest.mark.asyncio
    async def test_status_last_used_is_none_before_first_load(
        self,
        manager: ModelMemoryManager,
        small_backend: FakeBackend,
    ):
        manager.register(small_backend)
        entry = [s for s in manager.status() if s["name"] == "small_model"][0]
        assert entry["last_used"] is None

    @pytest.mark.asyncio
    async def test_status_after_unregister(
        self,
        manager: ModelMemoryManager,
        small_backend: FakeBackend,
    ):
        manager.register(small_backend)
        manager.unregister(small_backend)
        assert len(manager.status()) == 0


# ---------------------------------------------------------------------------
# Integration with real MusicGenBackend interface
# ---------------------------------------------------------------------------


class TestMusicGenIntegration:
    """ModelMemoryManager works with the real MusicGenBackend type."""

    @pytest.mark.asyncio
    async def test_register_musicgen_backend(self, manager: ModelMemoryManager):
        backend = MusicGenBackend()
        manager.register(backend)
        names = [s["name"] for s in manager.status()]
        assert "musicgen" in names

    @pytest.mark.asyncio
    async def test_ensure_loaded_musicgen(self, manager: ModelMemoryManager):
        backend = MusicGenBackend()
        manager.register(backend)
        with patch.object(backend, "_load_model", new_callable=AsyncMock):
            await manager.ensure_loaded(backend)
        assert backend.is_ready is True
        assert manager.total_usage > 0
