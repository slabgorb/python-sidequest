# ADR: Background-First Pipeline

**Status:** Accepted
**Date:** 2026-03-19

## Context

The orchestrator's `handle_player_input()` currently awaits several subsystems sequentially after the primary agent responds: render pipeline submission, audio pipeline (MusicDirector + AudioInterpreter + enqueue), TTS voice narration, and world state patching. This adds 10-30s to player-perceived response time.

Player latency is the #1 experience killer — especially in combat where pacing should feel snappy. The project principle "Tabletop First, Then Better" means response times should match or exceed a human DM. Future subsystems (trope engine, character progression, session persistence) will only add more per-turn work.

Today, only world state patching is backgrounded via `asyncio.create_task()`. Everything else blocks the response.

## Decision

### Principle: Only the text response is critical path

All non-response-blocking work fires as background tasks via `asyncio.create_task()`. The player sees the narrator's response immediately. Everything else happens after.

### Critical path (MUST await before responding)

| Step | Why |
|------|-----|
| `IntentRouter.classify()` | Determines which agent handles the input |
| Primary agent call (narrator/combat/NPC) | Produces the text the player reads |
| Voice digest summarization | Truncates long responses before TTS — affects displayed text when digest mode is active |

### Backgrounded via `asyncio.create_task()`

| Subsystem | Current state | Change |
|-----------|--------------|--------|
| World state patching | Already backgrounded | No change |
| Render pipeline (SceneInterpreter → RenderQueue) | Awaited inline | Move to background task |
| Audio pipeline (MusicDirector → AudioInterpreter → AudioQueue) | Awaited inline | Move to background task |
| TTS voice narration (VoiceRouter → SynthesisStream → VoiceAdapter) | Awaited inline | Move to background task |
| Session auto-save | Inside world_state background task | No change |
| Trope activation/progression (future — Epic 16) | Not yet built | Build as background task from day one |
| Character progression/XP (future) | Not yet built | Build as background task from day one |

### Error handling

Background tasks must never crash the bot. Each task wraps its work in `try/except`:

- **Failed render:** Logged as warning. Placeholder text already handled by `RenderQueue.on_complete` callback.
- **Failed audio:** Logged as warning. Silence is graceful — players don't notice a missing ambient cue.
- **Failed TTS:** Logged as warning. Ducking state cleaned up in `finally` block (already implemented).
- **Failed world_state patch:** Logged as warning. State divergence self-corrects on the next turn when the agent sees fresh game state.

### Pattern

```python
async def handle_player_input(self, player_input: str) -> str:
    route = self._route(player_input)
    agent_name = route.primary_agent
    context = self._build_agent_context(agent_name, player_input)

    # Critical path — await
    response = await self.sessions[agent_name].send(context)

    # Everything else — background
    asyncio.create_task(self._bg_render(response))
    asyncio.create_task(self._bg_audio(response))
    asyncio.create_task(self._bg_voice(response))
    asyncio.create_task(self._bg_state_update(player_input, response))

    return response
```

Each `_bg_*` method is a self-contained async function with its own `try/except` and logging.

## Consequences

**Positive:**
- Player-perceived latency drops to ~the primary agent call time only (typically 3-8s)
- New subsystems (tropes, progression) get a clear pattern to follow — write a `_bg_*` method
- No change to subsystem internals — render queue, audio queue, and voice pipeline are already async
- Errors in one subsystem don't delay or affect others

**Negative:**
- Background task errors are less visible — must rely on logging and monitoring
- Race conditions become possible if a background task from turn N is still running when turn N+1 starts (e.g., world state patch from the previous turn hasn't applied yet). Mitigation: the world_state agent receives fresh game state each turn, so a stale patch is harmless — it patches state that gets overwritten.
- Harder to debug timing-dependent issues in development — consider a `--sync-pipeline` flag for local debugging that awaits all tasks sequentially

## Implementation Notes

- Refactor `handle_player_input()` to extract `_bg_render()`, `_bg_audio()`, `_bg_voice()` from the current inline blocks
- `_bg_state_update()` already exists as an inline closure — promote to a named method for consistency
- Add `--sync-pipeline` CLI flag (or env var `SIDEQUEST_SYNC_PIPELINE=1`) for debugging — when set, await all tasks instead of backgrounding them
- Future subsystems must follow this pattern: if it doesn't produce text the player reads, it's a background task
