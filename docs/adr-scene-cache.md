# ADR: Scene Cache — SHA256 Keying with LRU Eviction

**Status:** Accepted
**Date:** 2026-03-21 (retrospective)

## Context

Image generation via SDXL/Flux takes 5-15 seconds per image on M3 Max. Many game situations recur: the player returns to the tavern, re-enters combat with similar enemies, explores a previously visited location. Regenerating images for identical scenes wastes GPU time and breaks visual consistency (the tavern should look the same each visit).

## Decision

**A `SceneCache` stores rendered images on disk, keyed by SHA256 hash of the scene parameters. LRU eviction keeps disk usage bounded. Character order is normalized (sorted) before hashing.**

### Cache Key

```python
key = sha256(f"{tier}:{location}:{sorted(characters)}:{mood}:{seed}")
```

Sorting characters ensures that `["Aldric", "Brin"]` and `["Brin", "Aldric"]` produce the same key — the party's order in the narrative shouldn't trigger a re-render.

### Storage

Each cache entry is two files:
- `{hash}.png` — the rendered image
- `{hash}.json` — metadata sidecar (render tier, generation time, parameters)

### Eviction

LRU via `OrderedDict`. When total cache size exceeds the configured maximum (bytes), the least-recently-accessed entry is evicted. Access (not just creation) refreshes position — frequently revisited locations stay cached.

### Why LRU, Not Other Strategies

| Strategy | Rejected Because |
|----------|-----------------|
| LFU (least frequently used) | Penalizes new locations; early-game scenes dominate |
| Time-based (TTL) | Game sessions vary wildly in length; no good TTL value |
| Importance-based | Would need drama_weight integration; over-engineering for a cache |

LRU is simple, well-understood, and naturally prioritizes "places the player keeps going back to."

## Implementation

`sidequest/media/cache.py` — `SceneCache` class
