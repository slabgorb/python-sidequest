---
parent: 18-context.md
workflow: tdd
---
# Story 18-10: Mode selection UI — creation mode prompt before first scene

## Business Context

Before the CharacterBuilder walks through genre-defined scenes, the player needs to choose how they want to create their character. Three player types, three modes: Quick Start for the frozen player who wants guardrails, Guided for the tweaker who wants back-and-forth, Freeform for the anarchist who already has a concept.

This is a 2-point gating story — it adds the mode selection step and the `CreationMode` enum. The actual mode implementations are separate stories (18-11, 18-12, 18-13).

## Technical Guardrails

### Key Files to Modify

| File | Change |
|------|--------|
| `sidequest/game/character_builder.py` | Add `CreationMode` enum, accept `mode` parameter in `__init__`, add mode selection step before first scene |
| `sidequest/game/character.py` | Store `creation_mode` on Character for analytics/debugging (optional) |
| Client entry point | Present mode selection prompt to player |

### CreationMode Enum

```python
class CreationMode(str, Enum):
    QUICK_START = "quick_start"    # Menu-driven with previews (default)
    GUIDED = "guided"              # Conversational back-and-forth
    FREEFORM = "freeform"          # Player writes, system weaves
```

### Patterns to Follow

- **Default to QUICK_START:** Existing behavior is preserved — `CreationMode.QUICK_START` is the default, and without the new mode stories implemented, it behaves identically to current menu-driven creation
- **State machine extension:** Mode selection is a new state before `IN_PROGRESS`. Add `SELECTING_MODE` to `BuilderState` enum
- **Backward compatibility:** All existing callers of `CharacterBuilder(genre_pack)` continue to work — `mode` defaults to `QUICK_START`

### What NOT to Touch

- Scene flow — mode selection happens before scenes, not within them
- `CharCreationScene` model — scenes are mode-agnostic
- Any agent code — this is purely the selection gate

## Scope Boundaries

**In scope:**
- `CreationMode` enum definition
- `mode` parameter on `CharacterBuilder.__init__`
- `SELECTING_MODE` state in `BuilderState`
- Mode selection prompt (text-based for now, client UI later)
- Tests verifying mode selection flows to correct creation path

**Out of scope:**
- Quick Start preview implementation (18-11)
- Freeform agent (18-12)
- Guided agent (18-13)
- Client-specific UI (Rich TUI or PySide6 rendering of mode selector)

## AC Context

1. **Mode selection step exists:** `CharacterBuilder` presents a mode selection prompt before the first `CharCreationScene`. Player chooses 1, 2, or 3.

2. **Default is Quick Start:** `CharacterBuilder(genre_pack)` without a mode argument defaults to `CreationMode.QUICK_START` and behaves identically to current behavior.

3. **Mode stored on builder:** After selection, `builder.mode` is set and accessible. Downstream stories (18-11, 18-12, 18-13) branch on this value.

4. **Guided and Freeform stub gracefully:** Until 18-12 and 18-13 are implemented, selecting Guided or Freeform falls back to Quick Start with a message: "This mode is coming soon — using Quick Start for now."

## Assumptions

- Mode selection is a one-time choice at creation start, not switchable mid-creation (Open Question 1 from PRD deferred)
- The mode prompt is presented by the same mechanism that presents scene choices (text-based, platform-agnostic)
- No genre pack changes needed — modes are a CharacterBuilder concern, not a genre pack concern
