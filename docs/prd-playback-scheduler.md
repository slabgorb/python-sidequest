# PRD: PlaybackScheduler — Speculative Compute During Voice Playback

*The player thinks they're experiencing content. The system is doing work behind the curtain.*

## Problem Statement

When the narrator speaks (via TTS), the player is listening — not typing, not waiting. This creates a 3-15 second window of voice playback, plus 5-20 seconds of player deliberation afterward. That's 8-35 seconds of idle compute time every single turn.

Currently, the system does nothing during this window. Background tasks (rendering, audio) start after the response is generated but don't coordinate with voice playback timing. The player waits for the next response even though the system had ample time to prepare it.

### SOUL.md Alignment

> **Tabletop First, Then Better.** Design as a tabletop DM would — pacing, ordering, information flow. Then leverage the medium where it exceeds tabletop.

A human DM plans ahead during player deliberation. They mentally prepare NPC reactions, think about the next scene, consider consequences — all while the player is thinking about their action. We formalize this pattern with speculative pre-generation.

> **Cost Scales with Drama.** Computational effort should follow narrative weight.

The PlaybackScheduler uses drama_weight (from the Combat Pacing PRD) to decide *what* to pre-generate. High drama? Spend GPU on a dramatic image. Low drama? Pre-gen text responses (cheap, high value).

## Target User

Invisible to players. The operator sees the effect as reduced response latency and smoother gameplay flow. The system metric is `time_to_next_input` — how long the player waits after acting before seeing a response.

## Current Architecture

### What exists

- **Background pipeline** (`adr-background-first-pipeline.md`) — `asyncio.create_task()` for non-blocking render/audio. Starts after response is generated.
- **Voice pipeline** — `SynthesisStream` with `_LOOKAHEAD` of 3 concurrent synthesis tasks. `cancel()` method for interruption. `AudioSegment.duration_ms` computable.
- **SceneCache** — caches rendered images. Speculative render jobs could be pushed with low priority.
- **CachedRenderQueue** — batches render jobs with priority ordering.
- **MusicDirector** — selects and crossfades pre-generated tracks. Transition is cheap.
- **Trope engine** — lightweight computation, already runs per-turn.

### What's missing

- No coordination between voice playback timing and background task scheduling
- No speculative pre-generation of narrator responses
- No priority queue for background tasks during the playback window
- No cancellation of speculative work when player acts early
- No telemetry for playback window utilization
- No streaming text delivery in the TUI

## Design

### Core: PlaybackScheduler

A coordinator that receives a signal when voice playback starts, estimates the available window, and fires speculative tasks in priority order.

```python
class PlaybackScheduler:
    def __init__(self, composer: GamePromptComposer, state: GameState):
        self._task_group: asyncio.TaskGroup | None = None
        self._speculative_cache: dict[str, str] = {}

    async def on_playback_start(self, duration_ms: int, drama_weight: float):
        """Called when TTS begins. Fires speculative tasks within the window."""

    async def on_player_input(self):
        """Called when player types. Cancels remaining speculative work."""

    def get_cached_response(self, action_key: str) -> str | None:
        """Returns pre-generated response if cache hit, None if miss."""
```

### Speculative Task Priority Queue

Ordered by value. Each task self-cancels if insufficient time remains.

| Priority | Task | Est. Cost | Condition |
|----------|------|-----------|-----------|
| 1 | **Speculative narrator pre-gen** | 1-3s per response | Always in combat |
| 2 | **World state update** | <500ms | Always |
| 3 | **NPC reaction pre-gen** | 1-2s | If NPC speaks next turn |
| 4 | **Image pre-render** | 2-5s | `drama_weight > 0.60` |
| 5 | **Music transition** | <200ms | Always |
| 6 | **Trope progression** | <100ms | Always |

### Speculative Narrator Pre-Generation

The highest-value use of the playback window. Two scenarios:

**NPC/Enemy turns (predictable):** If the combat agent knows turn order, we know whose turn is next. For NPC actions, pre-generate the combat resolution + narration before the player even acts. When combat returns to the player, the enemy's turn narration is already cached. The player experiences zero wait.

**Player turns (branching):** Pre-generate responses for the 3 most likely player actions:
- Attack (most common)
- Defend/dodge
- Flee/disengage

Cache all three. Whichever the player chooses, check the cache first. Cache hit = instant response. Cache miss = normal generation (no worse than today).

**Cost:** ~3 narrator API calls per combat turn = pennies. The player experience of zero-wait response is transformative.

### Drama-Weighted Resource Allocation

`drama_weight` from the Combat Pacing system drives what speculative tasks run:

| Drama Weight | Strategy |
|-------------|----------|
| < 0.30 | Text pre-gen only (cheap, high value). Skip image. |
| 0.30 - 0.60 | Text pre-gen + world state + music transition. |
| 0.60 - 0.80 | All of above + speculative image render. |
| > 0.80 | Full speculative suite. Dramatic moment earns the compute. |

### Cancellation

If the player types before playback finishes:
1. Cancel all running speculative tasks (reuse `SynthesisStream.cancel()` pattern)
2. Check cache for the player's actual action
3. If cache hit → return instantly
4. If cache miss → generate normally

Cancellation must be fast (<50ms) and not corrupt shared state.

### Streaming Text Delivery

Text in the TUI narrative panel should match voice delivery, not spoil it.

**Implementation:**
- `NarrativePanel` receives text and `drama_weight`
- Low drama (< 0.30): Text appears all at once. Standard behavior.
- Medium drama (0.30-0.70): Text appears in sentence chunks, timed to voice synthesis segment boundaries.
- High drama (> 0.70): Text streams character-by-character, synchronized with TTS audio position. The `SynthesisStream` emits position callbacks that drive text reveal.

**Key insight:** The player's eye reads faster than the voice speaks. Without sync, they read ahead and the voice becomes annoying background noise. WITH sync, the voice and text together create an immersive "performance" — like watching a movie with subtitles that appear in time.

**"Listening..." indicator:**
- During voice playback, dim the input prompt slightly
- Show a subtle indicator (pulsing dot or "listening...")
- When playback ends, prompt brightens and pulses once
- Player's brain registers: "my turn now"
- No instruction needed — purely visual affordance

### Telemetry

Track to measure success:

| Metric | Description | Target |
|--------|-------------|--------|
| `time_to_next_input` | Time from player action to next visible response | < 500ms for cache hits |
| `speculative_cache_hit_rate` | % of player actions that hit speculative cache | > 50% in combat |
| `playback_window_utilization` | % of playback time used for speculative work | > 60% |
| `cancellation_rate` | % of speculative tasks cancelled by early input | Track, no target |
| `npc_turn_pregen_hit_rate` | % of NPC turns with pre-generated narration | > 80% |

## Functional Requirements

| FR | Description | Priority |
|----|-------------|----------|
| FR-1 | `PlaybackScheduler` class with `on_playback_start`, `on_player_input`, `get_cached_response` | P1 |
| FR-2 | Speculative narrator pre-gen for NPC/enemy turns | P1 |
| FR-3 | Speculative narrator pre-gen for 3 most likely player actions | P1 |
| FR-4 | Priority queue with duration-aware self-cancellation | P1 |
| FR-5 | Cache lookup in orchestrator before generating response | P1 |
| FR-6 | Drama-weighted resource allocation for speculative tasks | P2 |
| FR-7 | TUI streaming text — sentence chunks for medium drama | P2 |
| FR-8 | TUI streaming text — character-by-character sync with voice for high drama | P2 |
| FR-9 | "Listening..." indicator with prompt dim/brighten | P2 |
| FR-10 | Speculative image pre-render via SceneCache | P3 |
| FR-11 | Speculative music transition pre-compute | P3 |
| FR-12 | `time_to_next_input` telemetry | P2 |
| FR-13 | Speculative cache hit rate telemetry | P2 |
| FR-14 | Player early-input cancellation (<50ms) | P1 |

## Out of Scope

- Speculative pre-gen outside combat (exploration pacing is different)
- Adaptive prediction model (learning which actions a specific player favors) — future ML work
- Voice synthesis caching across sessions
- Multi-player speculative branching (exponential action space)

## Success Metrics

- `time_to_next_input` for NPC turns < 500ms (pre-gen working)
- `time_to_next_input` for player turns with cache hit < 500ms
- Speculative cache hit rate > 50% in combat
- Playtesters report combat "flows without pauses"
- No observable quality degradation from speculative responses vs. on-demand

## Dependencies

- **Combat Pacing PRD** — `drama_weight` signal drives resource allocation and text streaming behavior
- **Story 25-6 (backlog)** — Voice/TTS integration (needed for playback timing signals)
- **Epic 27 (complete)** — GamePromptComposer with compose_turn_message()
- **Background pipeline ADR** — Existing async task pattern to build on

## Relationship to Combat Pacing PRD

These two PRDs are companions:

- **Combat Pacing PRD** defines the *signal* (drama_weight, tension arc)
- **PlaybackScheduler PRD** defines the *response* (what the system does with idle time)

Combat Pacing is the foundation — it must ship first. PlaybackScheduler consumes drama_weight but also works (at reduced effectiveness) without it, using a flat default.
