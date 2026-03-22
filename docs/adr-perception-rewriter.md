# ADR: Perception Rewriter — Per-Player Altered-State Narration

**Status:** Accepted
**Date:** 2026-03-21 (retrospective)

## Context

In multiplayer, status effects create asymmetric information. A charmed player perceives an enemy as a friend. A blinded player can't see the dragon in the room. A deafened player misses the warning shout. The canonical narration — what actually happened — must be rewritten per-player to reflect their perception.

This is one of the capabilities SOUL.md identifies as exceeding tabletop: "asymmetric message passing (private info per player)."

## Decision

**A `PerceptionRewriter` maintains a canonical "true narration" and rewrites it per-player based on active status effects. Only affected players receive rewrites; others get canonical text verbatim. Rewrites run in parallel via `asyncio.gather`.**

### Architecture

```
Canonical Narration (from narrator agent)
  → PerceptionRewriter
    → Player A: charmed → rewrite (enemy appears friendly)
    → Player B: blinded → rewrite (visual descriptions removed)
    → Player C: no effects → canonical text verbatim
  → Discord DMs (per-player delivery)
```

### Rewrite Strategy

Each status effect has a rewrite system prompt that instructs Claude how to alter the narration:

| Effect | Rewrite Rule |
|--------|-------------|
| Charmed | Replace hostile descriptions of charmer with friendly ones |
| Blinded | Remove visual descriptions, enhance audio/tactile/smell |
| Deafened | Remove dialogue and audio cues, enhance visual descriptions |
| Frightened | Amplify threat descriptions, add fear-response language |
| Invisible (self) | Remove mentions of others noticing/reacting to the player |

### Cost Justification

Each affected player requires a separate Claude CLI call (~3-5s). For a party of 4 with 2 affected players, that's 2 additional LLM calls per turn. This aligns with SOUL.md:

> **Cost Scales with Drama.** A charmed player perceiving a false reality [...] these earn the extra work.

Unaffected players receive canonical text with zero additional cost. The expense is proportional to the number of active effects — quiet scenes are free, complex status-effect encounters are expensive, and that's correct.

### Parallel Execution

All rewrites run concurrently via `asyncio.gather`. Two affected players with 3-5s rewrite time each still complete in ~3-5s total, not 6-10s.

## Implementation

`sidequest/discord/perception.py` — `PerceptionRewriter` class
