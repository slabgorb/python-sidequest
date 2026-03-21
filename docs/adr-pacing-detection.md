# ADR: Pacing Detection — Quiet Turn Counting and Escalation Hint Injection

**Status:** Accepted
**Date:** 2026-03-20 (retrospective)

## Context

Long stretches of uneventful exploration are boring. A tabletop DM notices when players are wandering and introduces a complication — a distant sound, an NPC encounter, a weather change. SideQuest's narrator agent processes turns independently; it has no cross-turn awareness of whether the story is stalling.

The trope engine provides long-arc pacing (escalation beats over many turns), but something is needed for turn-to-turn momentum.

## Decision

**The orchestrator counts "quiet turns" and injects pacing hints into the narrator's context when momentum stalls. Trope escalation beats are injected as `[ESCALATION]` blocks when they fire.**

### Quiet Turn Detection

A turn is "quiet" when:
- No location change occurred
- No combat started or resolved
- No new NPCs entered the scene
- No quest status changed

```python
def _is_quiet_turn(self, pre_state, post_state) -> bool:
    return (
        pre_state.location == post_state.location
        and not post_state.combat.in_combat
        and pre_state.npcs_present == post_state.npcs_present
    )
```

When quiet turns exceed a threshold (default: 3), the orchestrator injects a `[PACING]` hint into the narrator's next turn context:

```
[PACING]
The story has been quiet for several turns. Introduce a complication,
threat, opportunity, or narrative hook to pull the player forward.
Consider: NPC initiative, environmental hazard, distant event,
time pressure, or foreshadowing.
```

### Trope-Aware Pacing

When active tropes exist, the pacing hint draws from their narrative hints:

```python
if active_tropes:
    hints = [trope.definition.narrative_hints for trope in active_tropes]
    pacing_text += f"\nActive narrative threads: {hints}"
```

This means the pacing hint is genre-aware — it suggests trope-appropriate complications, not generic ones.

### Escalation Beat Injection

When passive trope progression crosses a beat threshold, the orchestrator injects an `[ESCALATION]` block:

```
[ESCALATION]
Trope: "The Inquisition Closes In" has reached a critical beat.
Beat: "Inquisitor arrives in town, asking questions about the party"
NPCs involved: Inquisitor Valen
Stakes: medium
Weave this development into the current scene naturally.
```

The narrator sees this as an instruction to incorporate the beat. The beat fires once (tracked in `fired_beats`) and doesn't repeat.

### Accelerators and Decelerators

Player actions and narrative text are scanned for keywords that accelerate or decelerate trope progression:

- **Accelerators:** Actions that engage with the trope (fighting inquisition agents, investigating the heir)
- **Decelerators:** Actions that avoid the trope (hiding, fleeing, changing topic)

These adjust the progression rate per-turn, making tropes responsive to player behavior.

## Consequences

**Positive:**
- Story doesn't stall during long exploration stretches
- Trope-aware hints are genre-appropriate, not generic
- Escalation beats fire naturally within ongoing scenes
- Accelerators/decelerators make tropes responsive to player agency
- Zero LLM cost — all done via keyword matching and state comparison

**Negative:**
- Quiet turn detection is simple — it might miss "quiet" turns that have location changes but no real narrative momentum
- Pacing hints are injected into the prompt, not guaranteed to be followed by the narrator
- Escalation beats can feel forced if they fire at dramatically inappropriate moments
- The threshold (3 quiet turns) is hardcoded — should be genre-configurable
