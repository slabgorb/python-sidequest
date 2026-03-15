---
story_id: "3-8"
jira_key: null
epic: "3"
workflow: "tdd"
---
# Story 3-8: Scene cache — hash by location, characters, mood, seed

## Story Details
- **ID:** 3-8
- **Jira Key:** None (no Jira integration)
- **Workflow:** tdd
- **Stack Parent:** none
- **Points:** 2
- **Priority:** p2
- **Epic:** 3 - Art Director (final story)

## Workflow Tracking
**Workflow:** tdd
**Phase:** setup
**Phase Started:** 2026-03-15T21:02:44Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-15T21:02:44Z | - | - |

## Story Context

This is the final story in Epic 3. It implements a scene cache to avoid re-rendering identical scenes based on a hash of location, characters, mood, and seed parameters.

Stories 3-1 through 3-7 are complete. The implementation should cache rendered scene descriptions to optimize performance when the same scene parameters are encountered.

## Delivery Findings

No upstream findings.

## Design Deviations

None at setup.

## Architect Assessment (design)

### Decision: Follow spec design with minor integration adjustments

The story context (E3-8 in `sprint/context/3-stories.md`) provides a near-complete reference implementation. The design is sound and reuses existing patterns well. I confirm the spec's approach with the following observations and one integration adjustment.

### Reuse Audit

**Existing infrastructure leveraged:**
- `hashlib.sha256` — already used in `sidequest/media/prompt_composer.py:112-121` for deterministic seed derivation. Same hashing approach for cache keys.
- `StageCue` model — already carries all four hash inputs (location, characters, mood, seed). No new fields needed.
- `RenderResult` model — unchanged. Cache hits produce a valid `RenderResult` with `generation_time_ms=0`.
- Pydantic `BaseModel` / `dataclass` patterns — consistent with existing models.

**No new dependencies.** Only stdlib (`hashlib`, `json`, `os`, `time`, `pathlib`).

### Integration Point

**Spec says:** Cache check in `Renderer.on_narrative_beat()`.
**Actual codebase:** No `on_narrative_beat` method exists. The render pipeline is:

```
RenderQueue.submit(cue) → RenderQueue._worker() → SubprocessRenderer.render(cue) → RenderResult
```

**Design decision:** Insert the cache check in `RenderQueue._worker()`, wrapping the `self._renderer.render(cue)` call. This is the single chokepoint where all cues pass through before GPU dispatch.

```python
# In RenderQueue._worker():
async def _worker(self) -> None:
    while True:
        cue = await self._queue.get()
        try:
            key = SceneCache.make_key(cue.location, cue.characters, cue.mood, cue.seed or 0)
            cached_path = self._cache.get_path(key)
            if cached_path is not None:
                result = RenderResult(
                    image_path=cached_path,
                    width=0, height=0,  # unknown for cached; display reads from file
                    generation_time_ms=0,
                    tier=cue.tier,
                    cue=cue,
                    worker="cache",
                )
            else:
                result = await self._renderer.render(cue)
                self._cache.put(key, result.image_path.read_bytes(), {...metadata...})
            await self._on_complete(result)
        except Exception:
            pass
        finally:
            self._queue.task_done()
```

**Why RenderQueue and not a CachingRenderer decorator:** The decorator pattern would require the cache to live inside the `Renderer` ABC hierarchy. But the cache is a cross-cutting concern with its own lifecycle (`clear()` on genre change, `stats()` for diagnostics). Keeping it as a standalone class injected into `RenderQueue` is simpler and testable independently.

### API Surface

Per spec, confirmed:

| Method | Signature | Notes |
|--------|-----------|-------|
| `make_key` | `(location, characters, mood, seed) -> str` | Static. SHA-256 truncated to 32 hex chars |
| `get` | `(key) -> bytes \| None` | Reads .png, touches atime for LRU |
| `get_path` | `(key) -> Path \| None` | **Addition.** Returns path without reading bytes. Used by RenderQueue for cache-hit RenderResult construction |
| `get_metadata` | `(key) -> dict \| None` | Reads .json sidecar |
| `put` | `(key, image_data, metadata) -> None` | Writes .png + .json, triggers eviction |
| `clear` | `() -> None` | Wipes all entries |
| `stats` | `() -> CacheStats` | Entry count + byte total |

**`get_path` addition rationale:** The spec defines `get() -> bytes | None`, but the render pipeline works with `Path` objects (`RenderResult.image_path`). Reading image bytes on cache hit only to discard them is wasteful. `get_path` returns the `.png` path if it exists (and touches atime), without reading file contents. `get()` is still needed for the spec's test cases and potential future use (e.g., in-memory image manipulation).

### Cache Key Composition

The spec's `make_key(location, characters, mood, seed)` covers all relevant scene identity:

- **location** — different places produce different scenes
- **characters** — sorted list, order-independent
- **mood** — ominous tavern ≠ cheerful tavern
- **seed** — deterministic generation; same seed + same inputs = same image

Note: `PromptComposer._derive_seed()` already hashes subject+tier+location+characters but **excludes mood**. The cache key correctly includes mood separately, which is why the cache key is NOT simply the derived seed. Two scenes at the same location with same characters but different moods would get the same seed but produce visually different images (different positive prompt). The cache correctly distinguishes them.

### Storage & Eviction

- **Location:** `~/.sidequest/cache/scenes/` — user-scoped, survives session restarts
- **Format:** `{hash}.png` + `{hash}.json` sidecar pair
- **Max size:** 500MB default, configurable via constructor
- **Eviction:** LRU by `os.path.getatime()`, scans on each `put()`. Adequate for <1000 entries.
- **Genre change:** `clear()` wipes entire cache (invalidation rule)

### Risks & Mitigations

| Risk | Severity | Mitigation |
|------|----------|------------|
| `os.path.getatime` unreliable on some filesystems (noatime mount) | Low | `os.utime()` on hit explicitly sets atime. Works regardless of mount options. |
| Race condition if two renders for same key complete simultaneously | Low | Second `put()` overwrites first with identical content. No corruption possible. |
| Cache grows unbounded between `put()` calls | None | Eviction runs on every `put()`. |

### Implementation Guidance for Ponder Stibbons (Dev)

1. **File:** `sidequest/media/cache.py` — new file, follow spec's reference implementation closely.
2. **Integration:** Modify `sidequest/renderer/queue.py` — inject `SceneCache` into `RenderQueue.__init__`, add cache check in `_worker()`.
3. **Constructor wiring:** `GameLoop.__init__` creates `SceneCache()` and passes to `RenderQueue`.
4. **Test file:** `tests/media/test_cache.py` — spec lists 12 test cases. All use `tmp_path` fixture.
5. **No changes needed** to `StageCue`, `RenderResult`, `SubprocessRenderer`, `PromptComposer`, or `SceneInterpreter`.

### Testing Guidance for Igor (TEA)

Follow the spec's test strategy exactly — 12 unit tests in `tests/media/test_cache.py`. Key points:
- All tests use `tmp_path` for isolation
- `test_lru_eviction` needs `max_bytes` set low (e.g., 1024) with known-size test PNGs
- `test_get_path` should be added (not in spec) to cover the new `get_path()` method
- Integration test for RenderQueue cache hit can mock the `Renderer` to verify it's NOT called on cache hit
