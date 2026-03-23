---
parent: context-epic-56.md
workflow: tdd
---
# Story 56-11: Multiplayer hidden role — assign player as killer/rat via private perception

## Business Context

In multiplayer, one player can be the hidden role instead of an NPC. The perception rewriter sends different narration to the hidden-role player — they see opportunities, escape routes, subtle tells from other NPCs that innocent players miss. The aside parameter lets them send secret instructions to the narrator.

The guest NPC system already supports a player controlling a consequential NPC. This story wires scenario assignment into that system.

## Technical Guardrails

### Key Files

| File | Change |
|------|--------|
| `sidequest/agents/perception_rewriter.py` | Add role-based perception modifiers (guilty_role, investigator_role, rat_role) |
| `sidequest/scenario/assignment.py` | Option to assign a player_id as hidden role instead of NPC |
| `sidequest/scenario/context.py` | Route player's aside to narrator with role context |
| `sidequest/game/multiplayer_session.py` | Wire scenario assignment into perception rewriting |

### Perception Modifiers

```python
_SCENARIO_PERCEPTION = {
    "guilty_role": "You notice details that confirm your cover is holding. When evidence against you is mentioned, you feel a flash of panic. You see opportunities to deflect, misdirect, or destroy evidence that other players don't notice.",
    "investigator_role": "Your trained eye catches details others miss. Body language, micro-expressions, inconsistencies.",
    "rat_role": "You notice which NPCs are watching you. Every conversation feels like it might be your last. You see escape routes others don't.",
}
```

### Assignment Extension

```python
# In AssignmentEngine:
def assign(self, player_as_role: str | None = None, ...) -> ScenarioAssignment:
    """If player_as_role is set, assign that player_id as the hidden role."""
    # player_as_role takes one of the player slots instead of an NPC
```

## Scope Boundaries

**In scope:** Perception modifier extension, player-as-role assignment, aside routing for hidden role player
**Out of scope:** Voting mechanics (future), competing detectives mode (future), guest NPC UI

## AC Context

### AC-1: Hidden-role player receives different narration
**What:** Perception rewriter produces a variant for the hidden-role player that includes role-specific observations invisible to other players.

### AC-2: Aside parameter routes to narrator with role context
**What:** Hidden-role player's aside ("I want to slip away to destroy the evidence") reaches the narrator with role context, not broadcast to other players.

### AC-3: Other players see normal narration
**What:** Innocent players receive standard narration. No leakage of hidden-role perception details.
