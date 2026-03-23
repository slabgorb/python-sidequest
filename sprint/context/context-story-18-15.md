---
parent: 18-context.md
workflow: tdd
---
# Story 18-15: World-shaping integration — connect freeform inventions to canonization

## Business Context

Character creation is the first opportunity for players to shape the world. A Mode 3 (Freeform) player who invents "the Blind Alchemist's Guild" or "the blood-price ritual" has just planted seeds that should grow into persistent world facts. This story wires those inventions into Story 18-3's canonization ladder.

The key insight: freeform character inventions skip the "Mentioned" stage and enter at "Referenced" — the player deliberately created them, so they deserve more persistence than a casual in-game mention.

## Technical Guardrails

### Key Files to Modify

| File | Change |
|------|--------|
| `sidequest/game/character_builder.py` | After freeform concept applied, pass `CharacterConcept.inventions` to world state for canonization |
| `sidequest/agents/world_state.py` | Accept creation-time inventions and insert them at Referenced stage in `player_inventions` |

### Existing State (after 18-3 and 18-12)

- `CharacterConcept.inventions: list[str]` — player-invented details not bound to existing lore (from 18-12)
- `WorldStateAgent.player_inventions` — tracking dict with reference counts and promotion stages (from 18-3)
- Promotion ladder: Mentioned → Referenced → Canonized → Landmark

### Integration Flow

```
Mode 3 Freeform: Player describes character
    ↓
FreeformCreationAgent: Maps concept, identifies inventions
    ↓
CharacterConcept.inventions: ["Blind Alchemist's Guild", "blood-price ritual"]
    ↓
CharacterBuilder.apply_freeform_concept(): Stores inventions
    ↓
build() → passes inventions to WorldStateAgent
    ↓
WorldStateAgent: Inserts at Referenced stage (reference_count=2, stage="referenced")
    ↓
Inventions appear in session world state immediately
    ↓
Narrator can reference them from first narration turn
```

### Why Referenced, Not Mentioned

The promotion ladder's "Mentioned" stage (1 reference, session-only, not persisted) exists for casual in-game mentions that might be throwaway. But character creation inventions are deliberate — the player explicitly described them as part of their character's identity. Starting at Referenced (2 references, session state) ensures they persist within the session and are visible to the narrator immediately.

Canonization (3+ references or NPC engagement) still requires organic gameplay reinforcement.

### Patterns to Follow

- **World state patch pattern:** Inventions are passed as a special patch type during character creation, not through the normal narrator-output parsing
- **Invention metadata:** Each invention should carry `introduced_by: player_id` and `source: "character_creation"` to distinguish from in-game inventions

### What NOT to Touch

- Canonization logic (18-3) — this story inserts inventions, 18-3 handles promotion
- Freeform agent (18-12) — this story consumes its output, doesn't modify it
- Narrator prompts — Referenced inventions are already included by 18-3's narrator integration

## Scope Boundaries

**In scope:**
- Passing `CharacterConcept.inventions` from builder to world state
- Inserting inventions at Referenced stage with proper metadata
- Inventions visible to narrator from first turn
- Tests verifying creation-time inventions appear in world state

**Out of scope:**
- Guided mode (18-13) inventions — could be added later, but guided mode produces fewer inventions
- Quick Start mode — no inventions generated (choices map to existing lore)
- Invention UI (viewing/managing player inventions)
- Automatic promotion beyond Referenced (that's organic gameplay via 18-3)

## AC Context

1. **Freeform inventions enter world state:** After a Mode 3 character is built with `inventions: ["the Blind Alchemist's Guild"]`, the world state's `player_inventions` contains an entry for "the Blind Alchemist's Guild" at Referenced stage.

2. **Referenced stage, not Mentioned:** Creation-time inventions have `reference_count >= 2` and `stage: "referenced"`, skipping the Mentioned stage.

3. **Metadata preserved:** Each invention entry includes `introduced_by` (player ID) and `source: "character_creation"` to distinguish from in-game inventions.

4. **Narrator sees inventions immediately:** On the first narration turn after character creation, the narrator's prompt includes the Referenced inventions as part of the world state context.

5. **No inventions for Quick Start:** A Mode 1 character creation produces no entries in `player_inventions` — all choices map to existing lore.

## Assumptions

- Story 18-3 (canonization ladder) is implemented before this story — the `player_inventions` infrastructure exists
- Story 18-12 (freeform agent) is implemented before this story — `CharacterConcept.inventions` is populated
- The number of inventions per character is small (1-5) — no performance concern with immediate insertion
- Referenced-stage inventions are included in the narrator prompt by 18-3's existing narrator integration
