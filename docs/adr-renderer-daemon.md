# ADR: Renderer Daemon with Unix Domain Socket and Multi-Model Pool

**Status:** Accepted
**Date:** 2026-03-20 (retrospective)

## Context

Image generation workers (SDXL, Flux) load large models into GPU memory (~4-12GB each). The original design started a worker subprocess per game session, loading models from scratch each time — a 30-60 second startup penalty. Workers also competed for GPU memory if multiple game sessions ran simultaneously (e.g., SQ2 debugging alongside SQ1).

The pre-warm optimization (Epic 21) loads SDXL during character creation to hide startup latency, but this only helps the first session. Restarting the game still pays the full load cost.

## Decision

**A persistent renderer daemon runs as a long-lived process, exposes a Unix domain socket, manages a pool of model workers, and serves render requests from any game session.**

### Architecture

```
Game Session 1 ──┐
                  ├── Unix Domain Socket ──→ RendererDaemon
Game Session 2 ──┘                           ├── SDXL Worker (4 tiers)
(SQ2 debug)                                  ├── Flux Worker (2 tiers)
                                             └── Request Queue + Serialization
```

### Key Design Decisions

**1. Unix domain socket, not TCP.**
- Same-machine only — no network exposure
- No port conflicts — socket file in a known path
- Filesystem permissions control access
- Faster than TCP loopback (~30% less overhead)

**2. DaemonClient serializes concurrent requests with `asyncio.Lock`.**
The daemon processes one render at a time per model. The client-side lock prevents request interleaving from multiple background tasks in the same game session. Multiple sessions are serialized at the daemon level.

**3. Multi-model pool with lazy loading.**
SDXL loads at daemon start (most common). Flux loads on first request for its tiers. This keeps memory usage at ~4GB idle (SDXL only) rather than ~16GB (both models).

**4. Graceful fallback when daemon is unavailable.**
If the daemon socket doesn't exist or the connection fails, the game falls back to in-process rendering (original subprocess pattern). This means:
- Development works without starting the daemon
- The daemon is an optimization, not a requirement

**5. Model pre-warming via MPS graph compilation.**
On startup, the daemon runs a dummy inference through each loaded model. This forces MPS (Metal Performance Shaders) to compile the compute graph, so the first real render is fast. Without warming, the first render takes 2-3x longer.

### Tier-Based Quality Scaling

The daemon preserves the tier system from Cost Scales with Drama:

| Tier | Model | Steps | Resolution | Time |
|------|-------|-------|------------|------|
| TACTICAL_SKETCH | SDXL | 10 | 512×512 | ~2s |
| SCENE_ILLUSTRATION | SDXL | 12 | 768×768 | ~3s |
| PORTRAIT | SDXL | 25 | 1024×1024 | ~8s |
| LANDSCAPE | SDXL | 25 | 1024×1024 | ~8s |
| TEXT_OVERLAY | Flux schnell | 4 | 768×512 | ~3s |
| CARTOGRAPHY | Flux dev | 28 | 1024×1024 | ~45s |

### Beat Filter and Stale Detection

The RenderQueue includes two filters that reduce unnecessary renders:

**Beat filter:** If multiple render requests arrive within a short window (rapid player actions), only the last one is processed. This prevents wasting GPU time on renders that would be immediately superseded.

**Stale detection:** Before starting a render, the queue checks if the scene has moved on (new turn started). If the render target is no longer relevant, it's discarded. This saves GPU time for renders the player would never see.

## Consequences

**Positive:**
- Model load cost is paid once, persists across sessions and restarts
- GPU memory is shared, not duplicated across sessions
- Unix socket is secure (same-machine, filesystem permissions)
- Pre-warming eliminates first-render penalty
- Graceful fallback means the daemon is optional
- Beat filter and stale detection reduce wasted GPU work

**Negative:**
- Another process to manage — daemon lifecycle is outside the game
- Unix socket file needs cleanup on crash (stale socket detection)
- Serialized rendering means one session's heavy render blocks another's
- GPU memory is held even when no game is running (daemon stays loaded)
