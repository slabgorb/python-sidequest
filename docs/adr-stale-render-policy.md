# ADR: Stale Render Result Policy

**Status:** Accepted
**Date:** 2026-03-21 (retrospective)

## Context

Image generation runs in the background (see `adr-background-first-pipeline.md`). By the time a render completes (5-15s), the player may have moved on — new location, new combat round, new scene. Should the now-stale image still be displayed?

Some render results are still valid after a scene change (a tactical battle map persists across combat rounds). Others are ephemeral (a text overlay describing the current mood is meaningless after a scene transition).

## Decision

**`is_discardable()` checks the `RenderTier` of a completed render result. Only `TEXT_OVERLAY` tier results are discardable. All other tiers persist.**

### Tier Discardability

| RenderTier | Discardable? | Rationale |
|-----------|-------------|-----------|
| LANDSCAPE | No | Location images are valid until location changes |
| PORTRAIT | No | Character images persist across scenes |
| TACTICAL | No | Battle maps persist across combat rounds |
| TEXT_OVERLAY | Yes | Ephemeral — mood/atmosphere text is scene-specific |

### Why Only TEXT_OVERLAY?

Conservative by design. Discarding a valid image is worse than displaying a slightly stale one. The player can mentally dismiss an image from the previous scene, but a missing image is a gap in the visual narrative.

TEXT_OVERLAY is the only tier that becomes actively misleading after a scene change (e.g., "A sense of dread fills the air" displayed during a cheerful tavern scene).

## Implementation

`sidequest/renderer/stale.py` — `is_discardable()` function with `_DISCARDABLE_TIERS` frozenset
