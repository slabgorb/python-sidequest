# ADR: Character Creation as a Genre-Driven State Machine

**Status:** Accepted
**Date:** 2026-03-20 (retrospective)

## Context

Character creation must feel like the opening scene of a story, not a form to fill out. Different genres create characters differently — a low fantasy game might start with "you wake in a cell" while a space opera starts with "your ship drops out of hyperspace." The creation process needs to be:

1. **Narrative** — driven by scenes with choices, not stat allocation screens
2. **Genre-specific** — each genre pack defines its own creation flow
3. **Serializable** — mid-creation saves (the player might close the app)
4. **Mechanical** — choices accumulate real stats, not just flavor

## Decision

**`CharacterBuilder` is a state machine driven by scenes defined in the genre pack's `char_creation.yaml`. Each scene presents narrative text and choices; choices accumulate both mechanical effects and narrative hooks.**

### State Machine

```
IDLE → IN_PROGRESS → AWAITING_FOLLOWUP → IN_PROGRESS → ... → CONFIRMATION → COMPLETE
```

| State | Meaning |
|-------|---------|
| `IDLE` | Not started |
| `IN_PROGRESS` | Walking through scenes |
| `AWAITING_FOLLOWUP` | Player entered freeform text; awaiting LLM resolution |
| `CONFIRMATION` | All scenes complete; player reviews character |
| `COMPLETE` | `build()` called; Character object produced |

### Genre Pack Scene Definition

```yaml
# char_creation.yaml
scenes:
  - id: origin
    narration: "You wake to the sound of chains. Cold stone beneath you..."
    choices:
      - text: "I was a soldier, captured after the last battle"
        effects:
          stats: {strength: 2, constitution: 1}
          class_hint: fighter
        hooks:
          - type: origin
            text: "A captured soldier from the losing side"
      - text: "I was a traveling merchant, robbed on the road"
        effects:
          stats: {charisma: 2, wisdom: 1}
          class_hint: rogue
        hooks:
          - type: origin
            text: "A merchant who lost everything"
    allows_freeform: true

  - id: wound
    narration: "The guard sneers. 'Another one who thinks they're special...'"
    # ... more choices with effects and hooks
```

### Dual Output: Mechanics + Narrative Hooks

Each choice produces two things:

**Mechanical effects** — concrete stat changes, class hints, starting items. These feed the character's mechanical identity (HP, stats, abilities).

**Narrative hooks** — typed text fragments (origin, wound, goal, secret) that the narrator is AUTHORIZED to reference. This solves a critical problem: without hooks, the narrator might invent backstory. With hooks, the narrator has explicit material it's allowed to use — and only that material.

```python
class NarrativeHook:
    type: str   # "origin", "wound", "goal", "secret", etc.
    text: str   # The hook content from the player's choice
```

The prompt composer injects hooks as a CHARACTER HOOKS block:
> "You may reference these established facts about the character. Do NOT invent additional backstory beyond these hooks."

### Freeform Input

Some scenes allow the player to type a custom response instead of picking a choice. When this happens:
1. State transitions to `AWAITING_FOLLOWUP`
2. A Claude call interprets the freeform text against the scene's context
3. The LLM produces appropriate effects and hooks
4. State returns to `IN_PROGRESS`, advances to the next scene

This lets players create unique characters while maintaining mechanical integrity.

### Serialization

The builder serializes its full state via `to_dict()` / `from_dict()`:
- Current scene index
- Accumulated effects and hooks
- Builder state (IDLE, IN_PROGRESS, etc.)
- Player choices so far

This enables mid-creation saves. The session persistence layer calls `to_dict()` on shutdown and `from_dict()` on resume.

## Consequences

**Positive:**
- Character creation feels like gameplay, not admin
- Genre packs own the entire creation experience
- Narrative hooks give the narrator authorized backstory material, preventing invention
- Freeform input allows creative players while maintaining structure
- Full serialization enables mid-creation persistence
- Mechanical effects ensure choices have real consequences

**Negative:**
- Scene authoring is non-trivial — each genre pack needs a carefully designed creation flow
- Freeform input requires an LLM call, adding latency and unpredictability
- The state machine has edge cases (player sends input during AWAITING_FOLLOWUP)
- Hook types are conventions, not enforced — genre packs must coordinate hook types with their prompt extensions
