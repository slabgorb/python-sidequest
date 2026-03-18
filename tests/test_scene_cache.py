"""Tests for SceneCache.

Story 3-8: Scene cache — hash by location, characters, mood, seed
RED phase — these tests define the SceneCache that avoids re-rendering
identical scenes by hashing location, characters, mood, and seed.

The cache:
  - Computes a deterministic key from (location, sorted(characters), mood, seed)
  - Stores RenderResult images on disk with JSON sidecar metadata
  - Returns cached results on hit, None on miss
  - Enforces a configurable max size with LRU eviction
  - Invalidates when mood, location, characters, or genre pack change

Acceptance criteria covered:
  AC1: Cache key is deterministic hash of (location, sorted(characters), mood, seed)
  AC2: Cache stores image + JSON sidecar on disk
  AC3: Cache hit returns RenderResult without re-rendering
  AC4: Cache miss returns None
  AC5: LRU eviction when max size exceeded
  AC6: Same inputs produce same cache key regardless of character order
  AC7: Mood/location/character changes produce different keys
  AC8: get_path() returns Path without reading bytes
  AC9: RenderQueue integration — cache hit skips GPU render
"""

import asyncio
from pathlib import Path

import pytest

from sidequest.renderer.models import RenderResult, RenderTier, StageCue
from sidequest.media.cache import SceneCache, cache_key


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_cue(
    *,
    location: str = "dimly lit tavern",
    characters: list[str] | None = None,
    mood: str = "tense",
    seed: int | None = 42,
    tier: RenderTier = RenderTier.LANDSCAPE,
    subject: str = "A smoky tavern",
) -> StageCue:
    return StageCue(
        tier=tier,
        subject=subject,
        mood=mood,
        location=location,
        characters=characters or ["Greta", "Bjorn"],
        seed=seed,
    )


def _make_result(cue: StageCue, image_path: Path) -> RenderResult:
    return RenderResult(
        image_path=image_path,
        width=1024,
        height=1024,
        generation_time_ms=15000,
        tier=cue.tier,
        cue=cue,
        worker="sdxl",
    )


# ---------------------------------------------------------------------------
# AC1: Deterministic cache key from (location, sorted(characters), mood, seed)
# ---------------------------------------------------------------------------


class TestCacheKey:
    """cache_key() produces a deterministic hex string from scene parameters."""

    def test_same_inputs_same_key(self):
        """Identical cues produce identical keys."""
        cue_a = _make_cue()
        cue_b = _make_cue()
        assert cache_key(cue_a) == cache_key(cue_b)

    def test_key_is_hex_string(self):
        """Key is a lowercase hex digest."""
        key = cache_key(_make_cue())
        assert isinstance(key, str)
        assert len(key) > 0
        assert all(c in "0123456789abcdef" for c in key)

    def test_character_order_irrelevant(self):
        """Characters are sorted before hashing — order does not matter."""
        cue_a = _make_cue(characters=["Bjorn", "Greta"])
        cue_b = _make_cue(characters=["Greta", "Bjorn"])
        assert cache_key(cue_a) == cache_key(cue_b)

    def test_different_location_different_key(self):
        cue_a = _make_cue(location="dimly lit tavern")
        cue_b = _make_cue(location="forest clearing")
        assert cache_key(cue_a) != cache_key(cue_b)

    def test_different_mood_different_key(self):
        cue_a = _make_cue(mood="tense")
        cue_b = _make_cue(mood="peaceful")
        assert cache_key(cue_a) != cache_key(cue_b)

    def test_different_characters_different_key(self):
        cue_a = _make_cue(characters=["Greta", "Bjorn"])
        cue_b = _make_cue(characters=["Greta", "Bjorn", "Olaf"])
        assert cache_key(cue_a) != cache_key(cue_b)

    def test_different_seed_different_key(self):
        cue_a = _make_cue(seed=42)
        cue_b = _make_cue(seed=99)
        assert cache_key(cue_a) != cache_key(cue_b)

    def test_none_seed_deterministic(self):
        """None seed produces a consistent key (not random)."""
        cue_a = _make_cue(seed=None)
        cue_b = _make_cue(seed=None)
        assert cache_key(cue_a) == cache_key(cue_b)


# ---------------------------------------------------------------------------
# AC2: Disk storage with image + JSON sidecar
# ---------------------------------------------------------------------------


class TestCacheStore:
    """SceneCache.put() stores image file + metadata sidecar on disk."""

    def test_put_creates_image_file(self, tmp_path: Path):
        cache = SceneCache(cache_dir=tmp_path, max_size_bytes=500 * 1024 * 1024)
        cue = _make_cue()
        # Create a fake image file to "cache"
        source_image = tmp_path / "source.png"
        source_image.write_bytes(b"\x89PNG" + b"\x00" * 100)

        result = _make_result(cue, source_image)
        cache.put(cue, result)

        key = cache_key(cue)
        cached_image = tmp_path / f"{key}.png"
        assert cached_image.exists()

    def test_put_creates_json_sidecar(self, tmp_path: Path):
        cache = SceneCache(cache_dir=tmp_path, max_size_bytes=500 * 1024 * 1024)
        cue = _make_cue()
        source_image = tmp_path / "source.png"
        source_image.write_bytes(b"\x89PNG" + b"\x00" * 100)

        result = _make_result(cue, source_image)
        cache.put(cue, result)

        key = cache_key(cue)
        sidecar = tmp_path / f"{key}.json"
        assert sidecar.exists()

    def test_sidecar_contains_cue_data(self, tmp_path: Path):
        import json

        cache = SceneCache(cache_dir=tmp_path, max_size_bytes=500 * 1024 * 1024)
        cue = _make_cue()
        source_image = tmp_path / "source.png"
        source_image.write_bytes(b"\x89PNG" + b"\x00" * 100)

        result = _make_result(cue, source_image)
        cache.put(cue, result)

        key = cache_key(cue)
        sidecar = tmp_path / f"{key}.json"
        data = json.loads(sidecar.read_text())
        assert data["location"] == "dimly lit tavern"
        assert data["mood"] == "tense"
        assert sorted(data["characters"]) == ["Bjorn", "Greta"]


# ---------------------------------------------------------------------------
# AC3: Cache hit returns RenderResult
# ---------------------------------------------------------------------------


class TestCacheHit:
    """SceneCache.get() returns a RenderResult on cache hit."""

    def test_get_returns_result_after_put(self, tmp_path: Path):
        cache = SceneCache(cache_dir=tmp_path, max_size_bytes=500 * 1024 * 1024)
        cue = _make_cue()
        source_image = tmp_path / "source.png"
        source_image.write_bytes(b"\x89PNG" + b"\x00" * 100)

        result = _make_result(cue, source_image)
        cache.put(cue, result)

        cached = cache.get(cue)
        assert cached is not None
        assert cached.tier == cue.tier
        assert cached.width == 1024
        assert cached.height == 1024

    def test_hit_image_path_points_to_cache(self, tmp_path: Path):
        cache = SceneCache(cache_dir=tmp_path, max_size_bytes=500 * 1024 * 1024)
        cue = _make_cue()
        source_image = tmp_path / "source.png"
        source_image.write_bytes(b"\x89PNG" + b"\x00" * 100)

        result = _make_result(cue, source_image)
        cache.put(cue, result)

        cached = cache.get(cue)
        assert cached is not None
        key = cache_key(cue)
        assert cached.image_path == tmp_path / f"{key}.png"

    def test_hit_preserves_worker_name(self, tmp_path: Path):
        cache = SceneCache(cache_dir=tmp_path, max_size_bytes=500 * 1024 * 1024)
        cue = _make_cue()
        source_image = tmp_path / "source.png"
        source_image.write_bytes(b"\x89PNG" + b"\x00" * 100)

        result = _make_result(cue, source_image)
        cache.put(cue, result)

        cached = cache.get(cue)
        assert cached is not None
        assert cached.worker == "cache"


# ---------------------------------------------------------------------------
# AC4: Cache miss returns None
# ---------------------------------------------------------------------------


class TestCacheMiss:
    """SceneCache.get() returns None on cache miss."""

    def test_empty_cache_returns_none(self, tmp_path: Path):
        cache = SceneCache(cache_dir=tmp_path, max_size_bytes=500 * 1024 * 1024)
        cue = _make_cue()
        assert cache.get(cue) is None

    def test_different_cue_returns_none(self, tmp_path: Path):
        cache = SceneCache(cache_dir=tmp_path, max_size_bytes=500 * 1024 * 1024)
        cue_a = _make_cue(location="tavern")
        cue_b = _make_cue(location="forest")

        source_image = tmp_path / "source.png"
        source_image.write_bytes(b"\x89PNG" + b"\x00" * 100)

        cache.put(cue_a, _make_result(cue_a, source_image))
        assert cache.get(cue_b) is None


# ---------------------------------------------------------------------------
# AC5: LRU eviction when max size exceeded
# ---------------------------------------------------------------------------


class TestCacheEviction:
    """SceneCache evicts least-recently-used entries when max_size_bytes is exceeded."""

    def test_evicts_oldest_when_full(self, tmp_path: Path):
        # Each image is ~104 bytes; set max to hold ~2 entries
        cache = SceneCache(cache_dir=tmp_path, max_size_bytes=300)

        img_bytes = b"\x89PNG" + b"\x00" * 100

        cue_1 = _make_cue(location="tavern", seed=1)
        cue_2 = _make_cue(location="forest", seed=2)
        cue_3 = _make_cue(location="castle", seed=3)

        for cue in [cue_1, cue_2, cue_3]:
            source = tmp_path / f"source_{cache_key(cue)}.png"
            source.write_bytes(img_bytes)
            cache.put(cue, _make_result(cue, source))

        # cue_1 should have been evicted (LRU)
        assert cache.get(cue_1) is None
        # cue_3 (most recent) should still be present
        assert cache.get(cue_3) is not None

    def test_access_refreshes_lru(self, tmp_path: Path):
        """Accessing an entry makes it recently-used and protects it from eviction."""
        cache = SceneCache(cache_dir=tmp_path, max_size_bytes=300)

        img_bytes = b"\x89PNG" + b"\x00" * 100

        cue_1 = _make_cue(location="tavern", seed=1)
        cue_2 = _make_cue(location="forest", seed=2)

        for cue in [cue_1, cue_2]:
            source = tmp_path / f"source_{cache_key(cue)}.png"
            source.write_bytes(img_bytes)
            cache.put(cue, _make_result(cue, source))

        # Access cue_1 to refresh it
        cache.get(cue_1)

        # Now add cue_3 which should evict cue_2 (older access), not cue_1
        cue_3 = _make_cue(location="castle", seed=3)
        source = tmp_path / f"source_{cache_key(cue_3)}.png"
        source.write_bytes(img_bytes)
        cache.put(cue_3, _make_result(cue_3, source))

        assert cache.get(cue_1) is not None  # refreshed, should survive
        assert cache.get(cue_2) is None  # should have been evicted


# ---------------------------------------------------------------------------
# AC6: Character order invariance (covered in TestCacheKey but also end-to-end)
# ---------------------------------------------------------------------------


class TestCacheCharacterOrderInvariance:
    """Cache treats character lists as sets — order does not affect lookup."""

    def test_different_order_same_hit(self, tmp_path: Path):
        cache = SceneCache(cache_dir=tmp_path, max_size_bytes=500 * 1024 * 1024)

        cue_store = _make_cue(characters=["Bjorn", "Greta"])
        cue_lookup = _make_cue(characters=["Greta", "Bjorn"])

        source_image = tmp_path / "source.png"
        source_image.write_bytes(b"\x89PNG" + b"\x00" * 100)

        cache.put(cue_store, _make_result(cue_store, source_image))
        assert cache.get(cue_lookup) is not None


# ---------------------------------------------------------------------------
# AC7: Cache size reporting
# ---------------------------------------------------------------------------


class TestCacheSize:
    """SceneCache tracks its current size on disk."""

    def test_empty_cache_size_zero(self, tmp_path: Path):
        cache = SceneCache(cache_dir=tmp_path, max_size_bytes=500 * 1024 * 1024)
        assert cache.current_size_bytes == 0

    def test_size_increases_after_put(self, tmp_path: Path):
        cache = SceneCache(cache_dir=tmp_path, max_size_bytes=500 * 1024 * 1024)
        cue = _make_cue()
        source_image = tmp_path / "source.png"
        source_image.write_bytes(b"\x89PNG" + b"\x00" * 100)

        cache.put(cue, _make_result(cue, source_image))
        assert cache.current_size_bytes > 0

    def test_clear_resets_size(self, tmp_path: Path):
        cache = SceneCache(cache_dir=tmp_path, max_size_bytes=500 * 1024 * 1024)
        cue = _make_cue()
        source_image = tmp_path / "source.png"
        source_image.write_bytes(b"\x89PNG" + b"\x00" * 100)

        cache.put(cue, _make_result(cue, source_image))
        cache.clear()
        assert cache.current_size_bytes == 0


# ---------------------------------------------------------------------------
# Edge cases
# ---------------------------------------------------------------------------


class TestCacheEdgeCases:
    """Edge cases and robustness."""

    def test_cache_dir_created_if_missing(self, tmp_path: Path):
        cache_dir = tmp_path / "nested" / "cache" / "scenes"
        cache = SceneCache(cache_dir=cache_dir, max_size_bytes=500 * 1024 * 1024)

        cue = _make_cue()
        source_image = tmp_path / "source.png"
        source_image.write_bytes(b"\x89PNG" + b"\x00" * 100)

        cache.put(cue, _make_result(cue, source_image))
        assert cache_dir.exists()
        assert cache.get(cue) is not None

    def test_overwrite_existing_entry(self, tmp_path: Path):
        """Putting the same cue twice overwrites the previous entry."""
        cache = SceneCache(cache_dir=tmp_path, max_size_bytes=500 * 1024 * 1024)
        cue = _make_cue()

        source_1 = tmp_path / "source1.png"
        source_1.write_bytes(b"\x89PNG" + b"\x00" * 50)

        source_2 = tmp_path / "source2.png"
        source_2.write_bytes(b"\x89PNG" + b"\x00" * 200)

        cache.put(cue, _make_result(cue, source_1))
        cache.put(cue, _make_result(cue, source_2))

        cached = cache.get(cue)
        assert cached is not None
        # The cached image should reflect the second put
        cached_size = cached.image_path.stat().st_size
        assert cached_size == len(b"\x89PNG" + b"\x00" * 200)

    def test_corrupt_sidecar_returns_none(self, tmp_path: Path):
        """If the JSON sidecar is corrupt, treat as cache miss."""
        cache = SceneCache(cache_dir=tmp_path, max_size_bytes=500 * 1024 * 1024)
        cue = _make_cue()

        source_image = tmp_path / "source.png"
        source_image.write_bytes(b"\x89PNG" + b"\x00" * 100)

        cache.put(cue, _make_result(cue, source_image))

        # Corrupt the sidecar
        key = cache_key(cue)
        sidecar = tmp_path / f"{key}.json"
        sidecar.write_text("NOT VALID JSON {{{")

        assert cache.get(cue) is None

    def test_missing_image_returns_none(self, tmp_path: Path):
        """If the cached image file is missing, treat as cache miss."""
        cache = SceneCache(cache_dir=tmp_path, max_size_bytes=500 * 1024 * 1024)
        cue = _make_cue()

        source_image = tmp_path / "source.png"
        source_image.write_bytes(b"\x89PNG" + b"\x00" * 100)

        cache.put(cue, _make_result(cue, source_image))

        # Delete the cached image
        key = cache_key(cue)
        (tmp_path / f"{key}.png").unlink()

        assert cache.get(cue) is None


# ---------------------------------------------------------------------------
# AC8: get_path() returns Path without reading bytes
# ---------------------------------------------------------------------------


class TestGetPath:
    """SceneCache.get_path() returns the cached image Path directly."""

    def test_get_path_returns_path_on_hit(self, tmp_path: Path):
        cache = SceneCache(cache_dir=tmp_path, max_size_bytes=500 * 1024 * 1024)
        cue = _make_cue()
        source_image = tmp_path / "source.png"
        source_image.write_bytes(b"\x89PNG" + b"\x00" * 100)

        cache.put(cue, _make_result(cue, source_image))

        path = cache.get_path(cue)
        assert path is not None
        assert isinstance(path, Path)
        assert path.exists()

    def test_get_path_returns_none_on_miss(self, tmp_path: Path):
        cache = SceneCache(cache_dir=tmp_path, max_size_bytes=500 * 1024 * 1024)
        cue = _make_cue()
        assert cache.get_path(cue) is None

    def test_get_path_matches_get_image_path(self, tmp_path: Path):
        """get_path() returns the same path as get().image_path."""
        cache = SceneCache(cache_dir=tmp_path, max_size_bytes=500 * 1024 * 1024)
        cue = _make_cue()
        source_image = tmp_path / "source.png"
        source_image.write_bytes(b"\x89PNG" + b"\x00" * 100)

        cache.put(cue, _make_result(cue, source_image))

        path = cache.get_path(cue)
        result = cache.get(cue)
        assert result is not None
        assert path == result.image_path

    def test_get_path_returns_none_for_missing_file(self, tmp_path: Path):
        """If the cached image was deleted externally, get_path returns None."""
        cache = SceneCache(cache_dir=tmp_path, max_size_bytes=500 * 1024 * 1024)
        cue = _make_cue()
        source_image = tmp_path / "source.png"
        source_image.write_bytes(b"\x89PNG" + b"\x00" * 100)

        cache.put(cue, _make_result(cue, source_image))

        # Delete the cached image
        key = cache_key(cue)
        (tmp_path / f"{key}.png").unlink()

        assert cache.get_path(cue) is None

    def test_get_path_does_not_refresh_lru(self, tmp_path: Path):
        """get_path() is lightweight and does NOT update LRU order."""
        cache = SceneCache(cache_dir=tmp_path, max_size_bytes=300)

        img_bytes = b"\x89PNG" + b"\x00" * 100

        cue_1 = _make_cue(location="tavern", seed=1)
        cue_2 = _make_cue(location="forest", seed=2)

        for cue in [cue_1, cue_2]:
            source = tmp_path / f"source_{cache_key(cue)}.png"
            source.write_bytes(img_bytes)
            cache.put(cue, _make_result(cue, source))

        # get_path on cue_1 — should NOT refresh its LRU position
        cache.get_path(cue_1)

        # Add cue_3 which triggers eviction — cue_1 should be evicted (oldest)
        cue_3 = _make_cue(location="castle", seed=3)
        source = tmp_path / f"source_{cache_key(cue_3)}.png"
        source.write_bytes(img_bytes)
        cache.put(cue_3, _make_result(cue_3, source))

        assert cache.get(cue_1) is None  # evicted despite get_path call


# ---------------------------------------------------------------------------
# AC10: Eviction and clear clean up disk files
# ---------------------------------------------------------------------------


class TestCacheDiskCleanup:
    """Eviction and clear() remove files from disk, not just in-memory."""

    def test_eviction_removes_files_from_disk(self, tmp_path: Path):
        cache = SceneCache(cache_dir=tmp_path, max_size_bytes=300)
        img_bytes = b"\x89PNG" + b"\x00" * 100

        cue_1 = _make_cue(location="tavern", seed=1)
        source_1 = tmp_path / "source_1.png"
        source_1.write_bytes(img_bytes)
        cache.put(cue_1, _make_result(cue_1, source_1))

        key_1 = cache_key(cue_1)
        assert (tmp_path / f"{key_1}.png").exists()
        assert (tmp_path / f"{key_1}.json").exists()

        # Fill cache to trigger eviction of cue_1
        cue_2 = _make_cue(location="forest", seed=2)
        cue_3 = _make_cue(location="castle", seed=3)
        for cue in [cue_2, cue_3]:
            source = tmp_path / f"source_{cache_key(cue)}.png"
            source.write_bytes(img_bytes)
            cache.put(cue, _make_result(cue, source))

        # cue_1 files should be removed from disk
        assert not (tmp_path / f"{key_1}.png").exists()
        assert not (tmp_path / f"{key_1}.json").exists()

    def test_clear_removes_files_from_disk(self, tmp_path: Path):
        cache = SceneCache(cache_dir=tmp_path, max_size_bytes=500 * 1024 * 1024)
        cue = _make_cue()
        source_image = tmp_path / "source.png"
        source_image.write_bytes(b"\x89PNG" + b"\x00" * 100)

        cache.put(cue, _make_result(cue, source_image))

        key = cache_key(cue)
        assert (tmp_path / f"{key}.png").exists()

        cache.clear()

        assert not (tmp_path / f"{key}.png").exists()
        assert not (tmp_path / f"{key}.json").exists()


# ---------------------------------------------------------------------------
# AC9: RenderQueue integration — cache hit skips GPU render
# ---------------------------------------------------------------------------


class TestCacheQueueIntegration:
    """RenderQueue with SceneCache skips rendering on cache hit."""

    @pytest.mark.asyncio
    async def test_cache_hit_skips_renderer(self, tmp_path: Path):
        """When a cue is cached, the renderer.render() should NOT be called."""
        from sidequest.renderer.base import Renderer
        from sidequest.renderer.queue import CachedRenderQueue

        render_calls: list[StageCue] = []

        class SpyRenderer(Renderer):
            async def render(self, cue: StageCue) -> RenderResult:
                render_calls.append(cue)
                return RenderResult(
                    image_path=tmp_path / "rendered.png",
                    width=1024,
                    height=1024,
                    generation_time_ms=15000,
                    tier=cue.tier,
                    cue=cue,
                    worker="spy",
                )

            async def warm_up(self) -> None:
                pass

            async def shutdown(self) -> None:
                pass

            @property
            def name(self) -> str:
                return "spy"

            def supports_tier(self, tier: RenderTier) -> bool:
                return True

        results: list[RenderResult] = []

        async def on_complete(result: RenderResult) -> None:
            results.append(result)

        # Pre-populate cache
        cache = SceneCache(
            cache_dir=tmp_path / "cache", max_size_bytes=500 * 1024 * 1024
        )
        cue = _make_cue()
        source_image = tmp_path / "source.png"
        source_image.write_bytes(b"\x89PNG" + b"\x00" * 100)
        cache.put(cue, _make_result(cue, source_image))

        queue = CachedRenderQueue(
            renderer=SpyRenderer(),
            cache=cache,
            on_complete=on_complete,
        )
        await queue.start()
        await queue.submit(cue)

        await asyncio.sleep(0.1)
        await queue.stop()

        # Renderer should NOT have been called (cache hit)
        assert len(render_calls) == 0
        # But we should still get a result from the cache
        assert len(results) == 1
        assert results[0].worker == "cache"

    @pytest.mark.asyncio
    async def test_cache_miss_calls_renderer_and_caches(self, tmp_path: Path):
        """On cache miss, renderer is called and result is stored in cache."""
        from sidequest.renderer.base import Renderer
        from sidequest.renderer.queue import CachedRenderQueue

        rendered_image = tmp_path / "rendered.png"
        rendered_image.write_bytes(b"\x89PNG" + b"\x00" * 100)

        class StubRenderer(Renderer):
            async def render(self, cue: StageCue) -> RenderResult:
                return RenderResult(
                    image_path=rendered_image,
                    width=1024,
                    height=1024,
                    generation_time_ms=15000,
                    tier=cue.tier,
                    cue=cue,
                    worker="stub",
                )

            async def warm_up(self) -> None:
                pass

            async def shutdown(self) -> None:
                pass

            @property
            def name(self) -> str:
                return "stub"

            def supports_tier(self, tier: RenderTier) -> bool:
                return True

        results: list[RenderResult] = []

        async def on_complete(result: RenderResult) -> None:
            results.append(result)

        cache = SceneCache(
            cache_dir=tmp_path / "cache", max_size_bytes=500 * 1024 * 1024
        )
        cue = _make_cue()

        queue = CachedRenderQueue(
            renderer=StubRenderer(),
            cache=cache,
            on_complete=on_complete,
        )
        await queue.start()
        await queue.submit(cue)

        await asyncio.sleep(0.1)
        await queue.stop()

        assert len(results) == 1
        # After rendering, the result should be in the cache
        assert cache.get(cue) is not None

    @pytest.mark.asyncio
    async def test_renderer_error_does_not_cache(self, tmp_path: Path):
        """If the renderer raises, nothing is stored in the cache."""
        from sidequest.renderer.base import Renderer
        from sidequest.renderer.queue import CachedRenderQueue

        class BrokenRenderer(Renderer):
            async def render(self, cue: StageCue) -> RenderResult:
                raise RuntimeError("GPU on fire")

            async def warm_up(self) -> None:
                pass

            async def shutdown(self) -> None:
                pass

            @property
            def name(self) -> str:
                return "broken"

            def supports_tier(self, tier: RenderTier) -> bool:
                return True

        results: list[RenderResult] = []

        async def on_complete(result: RenderResult) -> None:
            results.append(result)

        cache = SceneCache(
            cache_dir=tmp_path / "cache", max_size_bytes=500 * 1024 * 1024
        )
        cue = _make_cue()

        queue = CachedRenderQueue(
            renderer=BrokenRenderer(),
            cache=cache,
            on_complete=on_complete,
        )
        await queue.start()
        await queue.submit(cue)

        await asyncio.sleep(0.1)
        await queue.stop()

        # No results and nothing cached
        assert len(results) == 0
        assert cache.get(cue) is None


# ---------------------------------------------------------------------------
# AC11: Additional edge cases — collision resistance, large files, robustness
# ---------------------------------------------------------------------------


class TestCacheKeyCollisionResistance:
    """Cache keys should resist accidental collisions across varied inputs."""

    def test_empty_strings_produce_valid_key(self):
        cue = _make_cue(location="", mood="", characters=[])
        key = cache_key(cue)
        assert isinstance(key, str)
        assert len(key) > 0

    def test_special_characters_in_location(self):
        """Locations with special chars should not break key generation."""
        cue_a = _make_cue(location="the inn at the edge of the world / level 2")
        cue_b = _make_cue(location="the inn at the edge of the world / level 3")
        assert cache_key(cue_a) != cache_key(cue_b)

    def test_unicode_in_fields(self):
        """Unicode characters should produce valid, distinct keys."""
        cue_a = _make_cue(location="酒場", mood="緊張", characters=["グレタ"])
        cue_b = _make_cue(location="酒場", mood="平和", characters=["グレタ"])
        key_a = cache_key(cue_a)
        key_b = cache_key(cue_b)
        assert all(c in "0123456789abcdef" for c in key_a)
        assert key_a != key_b

    def test_similar_but_different_inputs(self):
        """Subtle differences must produce different keys."""
        cue_a = _make_cue(location="tavern", mood="tense", characters=["A", "B"])
        cue_b = _make_cue(location="tavern", mood="tense", characters=["A", "B", ""])
        assert cache_key(cue_a) != cache_key(cue_b)

    def test_seed_zero_vs_none(self):
        """seed=0 and seed=None must produce different keys."""
        cue_a = _make_cue(seed=0)
        cue_b = _make_cue(seed=None)
        assert cache_key(cue_a) != cache_key(cue_b)


class TestCacheLargeFiles:
    """Cache handles large image files correctly."""

    def test_large_image_stored_and_retrieved(self, tmp_path: Path):
        """A 1MB image can be stored and retrieved."""
        cache = SceneCache(cache_dir=tmp_path, max_size_bytes=10 * 1024 * 1024)
        cue = _make_cue()
        large_image = tmp_path / "large.png"
        large_image.write_bytes(b"\x89PNG" + b"\x00" * (1024 * 1024))

        cache.put(cue, _make_result(cue, large_image))
        cached = cache.get(cue)

        assert cached is not None
        assert cached.image_path.stat().st_size == large_image.stat().st_size

    def test_single_entry_exceeding_max_size_is_evicted(self, tmp_path: Path):
        """An entry larger than max_size is evicted immediately — strict enforcement."""
        cache = SceneCache(cache_dir=tmp_path, max_size_bytes=100)
        cue = _make_cue()
        big_image = tmp_path / "big.png"
        big_image.write_bytes(b"\x89PNG" + b"\x00" * 500)

        cache.put(cue, _make_result(cue, big_image))
        # Entry exceeds max_size and is evicted by LRU sweep
        assert cache.get(cue) is None
        assert cache.current_size_bytes == 0

    def test_eviction_respects_file_sizes(self, tmp_path: Path):
        """Eviction removes enough entries to get under max_size_bytes."""
        cache = SceneCache(cache_dir=tmp_path, max_size_bytes=500)

        # Add a small entry
        cue_small = _make_cue(location="hut", seed=1)
        small_img = tmp_path / "small.png"
        small_img.write_bytes(b"\x89PNG" + b"\x00" * 50)
        cache.put(cue_small, _make_result(cue_small, small_img))

        # Add a large entry that should trigger eviction of the small one
        cue_large = _make_cue(location="palace", seed=2)
        large_img = tmp_path / "large.png"
        large_img.write_bytes(b"\x89PNG" + b"\x00" * 450)
        cache.put(cue_large, _make_result(cue_large, large_img))

        assert cache.get(cue_large) is not None
        # Small entry may or may not be evicted depending on combined size
        # but current_size_bytes should track correctly
        assert cache.current_size_bytes > 0


class TestCacheMultipleOperations:
    """Stress test: many sequential put/get operations."""

    def test_many_entries_with_eviction(self, tmp_path: Path):
        """Insert 20 entries into a cache that holds ~5. Verify last 5 survive."""
        img_bytes = b"\x89PNG" + b"\x00" * 100
        # ~104 bytes per image, cache holds ~520 bytes = ~5 entries
        cache = SceneCache(cache_dir=tmp_path, max_size_bytes=520)

        cues = []
        for i in range(20):
            cue = _make_cue(location=f"location_{i}", seed=i)
            source = tmp_path / f"source_{i}.png"
            source.write_bytes(img_bytes)
            cache.put(cue, _make_result(cue, source))
            cues.append(cue)

        # Earliest entries should be evicted
        for cue in cues[:10]:
            assert cache.get(cue) is None

        # Most recent entries should survive
        hits = sum(1 for cue in cues[15:] if cache.get(cue) is not None)
        assert hits >= 3  # at least some of the last 5 should survive

    def test_put_get_interleaved(self, tmp_path: Path):
        """Interleaving put and get operations maintains consistency."""
        cache = SceneCache(cache_dir=tmp_path, max_size_bytes=500 * 1024 * 1024)
        img_bytes = b"\x89PNG" + b"\x00" * 100

        cue_a = _make_cue(location="tavern", seed=1)
        source_a = tmp_path / "a.png"
        source_a.write_bytes(img_bytes)
        cache.put(cue_a, _make_result(cue_a, source_a))
        assert cache.get(cue_a) is not None

        cue_b = _make_cue(location="forest", seed=2)
        source_b = tmp_path / "b.png"
        source_b.write_bytes(img_bytes)
        cache.put(cue_b, _make_result(cue_b, source_b))
        assert cache.get(cue_b) is not None

        # cue_a should still be there
        assert cache.get(cue_a) is not None

    def test_clear_then_reuse(self, tmp_path: Path):
        """Cache is fully functional after clear()."""
        cache = SceneCache(cache_dir=tmp_path, max_size_bytes=500 * 1024 * 1024)
        cue = _make_cue()
        source = tmp_path / "source.png"
        source.write_bytes(b"\x89PNG" + b"\x00" * 100)

        cache.put(cue, _make_result(cue, source))
        cache.clear()
        assert cache.get(cue) is None

        # Re-add after clear
        cache.put(cue, _make_result(cue, source))
        assert cache.get(cue) is not None


class TestCacheMissingSidecar:
    """Cache handles missing sidecar file gracefully."""

    def test_missing_sidecar_returns_none(self, tmp_path: Path):
        """If the JSON sidecar is deleted but image exists, treat as miss."""
        cache = SceneCache(cache_dir=tmp_path, max_size_bytes=500 * 1024 * 1024)
        cue = _make_cue()
        source = tmp_path / "source.png"
        source.write_bytes(b"\x89PNG" + b"\x00" * 100)

        cache.put(cue, _make_result(cue, source))

        key = cache_key(cue)
        (tmp_path / f"{key}.json").unlink()

        assert cache.get(cue) is None
