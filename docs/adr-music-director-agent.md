# ADR: Music Director as a Claude Agent

**Status:** Accepted
**Date:** 2026-03-20 (retrospective)

## Context

The game needs background music that responds to narrative mood — tense music during a chase, tavern music in a pub, silence during a solemn moment. Two approaches: heuristic mood detection (keyword matching on narrative text) or an LLM agent that understands narrative context.

The AudioInterpreter already does keyword-based SFX cue extraction ("a door slams" → play door_slam.ogg). Music is harder — mood is conveyed through narrative tone, not explicit keywords. "The shadows seem to lean closer" should trigger tense music, but no single keyword signals that.

## Decision

**The MusicDirector is a full Claude agent that reads narrative text and game state, then selects appropriate music by mood. It uses the same `claude -p` subprocess pattern as all other agents.**

### Agent Behavior

The MusicDirector receives:
- The narrative text from the current turn
- Current game state (location, combat status, time of day)
- The genre pack's available moods and themes

It returns a structured JSON response:

```json
{
    "play": true,
    "mood": "tension",
    "intensity": 0.7,
    "reason": "The scene builds suspense as the party enters the ruins"
}
```

Key fields:
- `play: false` means "the current music is fine, don't change anything" — this is the cost-scales-with-drama filter
- `mood` maps to theme families in `audio.yaml`
- `intensity` (0.0–1.0) controls which variation types are eligible
- `reason` is for debugging and logging, not consumed by other systems

### Why an LLM Agent, Not Heuristics

**1. Mood is contextual.** "The tavern falls silent" in a social scene means tension. In a post-combat scene, it means relief. Keyword matching can't distinguish these.

**2. The MusicDirector reads the same narrative the player reads.** It has the full context — what was said, who's present, what just happened. Heuristics would need to replicate this understanding from scratch.

**3. Cost is acceptable.** The MusicDirector runs as a background task (see ADR: Background-First Pipeline). It doesn't block the player response. On a Max subscription, the token cost is zero.

**4. Per-mood cooldown prevents over-triggering.** The director tracks which moods have been recently selected and avoids redundant changes. This prevents the "music changing every turn" problem.

### Integration with Theme Families

The MusicDirector's output feeds into the ThemeRotator (see ADR: Thematic Audio Variations):

```
MusicDirector → mood + intensity
    → ThemeRotator picks variation from that mood's family
    → AudioMixer crossfades to the new track
```

### Canonical Implementation

`sidequest/agents/music_director.py` is the reference for the `claude -p` subprocess pattern:

```python
async def _call_claude(self, prompt: str) -> str:
    proc = await asyncio.create_subprocess_exec(
        "claude", "-p", prompt,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await proc.communicate()
    if proc.returncode != 0:
        raise RuntimeError(f"Claude call failed: {stderr.decode()}")
    return stdout.decode().strip()
```

This file is cited in CLAUDE.md as the canonical pattern for all agent implementations.

## Consequences

**Positive:**
- Mood detection understands narrative context, not just keywords
- Background execution means zero impact on player-perceived latency
- Zero marginal cost on Max subscription
- Per-mood cooldown prevents over-triggering
- Same agent pattern as all other game agents — consistent architecture

**Negative:**
- An LLM call for background music selection is arguably over-engineered for most turns
- Failure is silent — if the Claude call fails, there's just no music change (graceful degradation)
- Response parsing (JSON from LLM output) is fragile — the agent might return malformed JSON
- ~2-3s latency before music changes, though this is masked by crossfade transitions
