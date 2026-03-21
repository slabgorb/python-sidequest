# ADR: Graceful Degradation — Fallback Chains Across All Subsystems

**Status:** Accepted
**Date:** 2026-03-20 (retrospective)

## Context

SideQuest runs on consumer hardware (M3 Max) with multiple complex subsystems: GPU-based image generation, local TTS engines, AI music selection, and LLM-based scene interpretation. Any of these can fail — model loading errors, GPU memory pressure, subprocess crashes, Claude CLI timeouts.

The game must continue even when subsystems fail. A missing illustration shouldn't stop the story. A TTS engine crash shouldn't silence the game.

## Decision

**Every subsystem has a defined fallback chain. Failures are logged, not thrown. The player experiences graceful degradation: reduced richness, never crashes.**

### Fallback Chains

#### Renderer: Daemon → Subprocess → Null

```
1. DaemonClient (Unix socket to persistent renderer daemon)
   ↓ [Connection failed or socket missing]
2. SubprocessRenderer (spawn SDXL/Flux worker per-session)
   ↓ [Worker crash, GPU OOM, model load failure]
3. NullRenderer (no-op, returns empty results)
```

The `RendererFactory` tries each level and returns the first that works. Development, CI, and headless modes naturally land on NullRenderer without configuration.

#### Audio: MusicDirector → AudioInterpreter → Silence

```
1. MusicDirector (Claude agent selects mood via LLM)
   ↓ [Claude call timeout, JSON parse failure]
2. AudioInterpreter (keyword-based mood detection)
   ↓ [No keywords match, no tracks available]
3. Silence (no music change — current track continues or nothing plays)
```

The orchestrator's `_bg_audio()` tries the MusicDirector first, falls back to AudioInterpreter, and treats any remaining failure as "keep current audio state."

#### Scene Interpretation: LLM → Regex → Skip

```
1. SubjectExtractor (Claude CLI extracts visual subject)
   ↓ [Claude timeout, invalid JSON response]
2. Regex pattern rules (priority-ordered pattern matching)
   ↓ [No patterns match — dialogue-only or unrecognized text]
3. Skip render (no StageCue emitted for this turn)
```

#### Voice: XTTS → Piper → Skip

```
1. XTTS (high-quality voice cloning for important characters)
   ↓ [GPU memory pressure, model load failure]
2. Piper (fast CPU-based TTS)
   ↓ [Model download failure, audio device unavailable]
3. Skip (no voice for this segment — text-only)
```

#### World State Patching: JSON Patch → Regex Location → No Update

```
1. World state agent produces structured JSON patch
   ↓ [Agent returns invalid JSON, validation fails]
2. Regex location extraction from narrative text
   ↓ [No location patterns match]
3. No state update this turn (self-corrects on next turn)
```

### Error Handling Pattern

Every background task follows the same pattern:

```python
async def _bg_render(self, response: str) -> None:
    try:
        cues = self.scene_interpreter.interpret(response, self.state)
        for cue in cues:
            await self.render_queue.submit(cue)
    except Exception:
        logger.warning("Render pipeline failed", exc_info=True)
        # Player never sees this error — they just don't get an image
```

**Key principles:**
- Background task errors are warnings, not exceptions
- The player's narrative response is never delayed or lost due to subsystem failures
- Each fallback level is independently testable
- Degradation is logged for debugging, not surfaced to the player

### The `--sync-pipeline` Debug Flag

For development, `SIDEQUEST_SYNC_PIPELINE=1` or `--sync-pipeline` forces all background tasks to run sequentially and await. This makes errors visible and debugging straightforward. In production mode, errors are silently logged.

## Consequences

**Positive:**
- The game never crashes due to media pipeline failures
- Each subsystem is independently reliable — one failure doesn't cascade
- Development works without GPU, TTS engines, or renderer daemon
- The NullRenderer enables headless testing and CI
- Degradation is progressive — players lose richness, not functionality

**Negative:**
- Silent failures can be hard to diagnose — need to check logs
- Multiple fallback paths means more code to maintain and test
- A player might not realize their renderer is degraded to NullRenderer
- Fallback chains can mask real bugs that should be fixed
