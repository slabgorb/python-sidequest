# ADR: NPC Disposition System — Numeric Disposition to Qualitative Attitude

**Status:** Accepted
**Date:** 2026-03-20 (retrospective)

## Context

NPCs need to remember how they feel about the player. Simple binary (friendly/hostile) is too coarse — an NPC can warm up gradually or cool off. But exposing a raw number to the narrative agents produces mechanical descriptions ("the innkeeper's disposition is 7"). The agents need qualitative attitudes ("the innkeeper is wary") while the game state tracks precise values.

## Decision

**NPCs have a numeric `disposition` (integer) that maps to a qualitative `attitude` string via threshold ranges. The world_state agent patches disposition; the NPC/narrator agents see attitude.**

### Disposition → Attitude Mapping

| Disposition Range | Attitude |
|-------------------|----------|
| > 10 | `"friendly"` |
| -10 to 10 | `"neutral"` |
| < -10 | `"hostile"` |

### How It Works

```python
class NPC(BaseModel):
    disposition: int = 0          # Numeric, patched by world_state agent
    attitude: str = "neutral"     # Derived, used in agent prompts

    def derive_attitude(self) -> str:
        if self.disposition > 10:
            return "friendly"
        elif self.disposition < -10:
            return "hostile"
        return "neutral"
```

**Patching:** The world_state agent emits disposition deltas: `{"npc_attitudes": {"innkeeper": +5}}`. The patch system applies the delta and re-derives the attitude.

**Prompt injection:** The NPC agent receives `attitude` in its context: "The innkeeper is neutral toward the party." It never sees the raw number.

### Why Not Just Attitudes

**Granularity.** A disposition of -8 is different from -2, even though both are "neutral." The numeric value tracks cumulative interactions. The attitude is a summary for the narrative agents.

**Smooth transitions.** An NPC at disposition 9 who gets +2 from a successful persuasion becomes friendly (11). The threshold crossing creates a meaningful moment without the agent needing to track exact values.

**World_state simplicity.** The world_state agent can emit simple `+3` or `-5` adjustments without knowing the thresholds. The derivation is deterministic.

### Living World Integration

NPC dispositions can change between sessions (via world_state agent or trope escalation beats). An NPC involved in a progressing trope might have their disposition shifted as part of the beat, changing their attitude without the player doing anything — the world moved.

## Consequences

**Positive:**
- Narrative agents see qualitative attitudes, not numbers
- Smooth disposition tracking enables gradual relationship building
- Threshold crossings create natural dramatic moments
- Simple patch model — world_state emits deltas, derivation is automatic
- Compatible with Living World — dispositions shift off-screen

**Negative:**
- Only three attitude levels — could add more (wary, hostile, adversarial) for richer NPC behavior
- Threshold values (±10) are hardcoded — should move to genre pack config
- The jump from neutral to friendly is abrupt — no "warming up" attitude
- Disposition history isn't tracked — can't answer "why does this NPC like me?"
