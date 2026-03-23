---
parent: 18-context.md
workflow: tdd
---
# Story 18-3: Player-initiated world building — canonize player inventions into persistent world state

## Business Context

SOUL.md's "Yes, And" principle: when a player introduces a detail into the world — a location, an object, a backstory element — the game should canonize it if it fits the genre truth and doesn't grant mechanical advantage. A player who says "I emerged from a suspension pod" just created a suspension pod facility. Other players can visit it. NPCs can reference it.

Currently, the narrator improvises around player inventions in the moment, but nothing persists. Next session, the suspension pod facility doesn't exist. This story makes player-introduced details durable parts of the world state, with a promotion ladder that escalates details from ephemeral mentions to persistent landmarks based on engagement.

## Technical Guardrails

### Key Files to Modify

| File | Change |
|------|--------|
| `sidequest/agents/world_state.py` | Add `player_inventions` tracker with reference counting and promotion logic |
| `sidequest/game/state.py` | Persist `player_inventions` dict across sessions (save/load) |
| `sidequest/agents/narrator.py` | Reference canonized inventions in future narration prompts |

### Promotion Ladder

| Stage | Threshold | Persistence | Effect |
|-------|-----------|-------------|--------|
| **Mentioned** | 1 reference | Session only | Narrator plays along, not stored |
| **Referenced** | 2 references | Session state | Added to session world state, narrator can reference |
| **Canonized** | 3+ references OR NPC engagement | Persistent | Survives session boundaries, NPCs acknowledge |
| **Landmark** | Recurring + plot-relevant | Persistent + cartography | Gets a cartography entry, visual rendering eligible |

### Existing State

- `WorldStateAgent` processes narrator output and produces state patches
- State patches include: `npc_attitudes`, `character_updates`, `environment_changes`
- `GameState` has save/load via `persistence.py`
- No `player_inventions` tracking exists

### Patterns to Follow

- **World state patch pattern:** Follow existing `character_updates` structure in world state patches. Player inventions are a new patch field
- **Reference counting:** Track `{invention_key: {description, reference_count, stage, introduced_by, first_seen_turn}}`
- **Rule of Cool gate:** Inventions that cross the mechanical advantage line don't get refused — they get the genie wish (see Story 18-7). This story handles canonization; 18-7 handles consequences
- **NPC engagement promotion:** If an NPC references a player invention (detected in world state patch), the invention promotes one stage automatically

### What NOT to Touch

- `Orchestrator` — world state agent already receives narrator output for patch generation
- `CharacterBuilder` — player inventions happen during gameplay, not creation
- Cartography system — Landmark promotion (stage 4) is acknowledged in the model but rendering is out of scope

## Scope Boundaries

**In scope:**
- `player_inventions` data structure in world state
- Reference counting logic in `WorldStateAgent`
- Promotion ladder (Mentioned → Referenced → Canonized → Landmark)
- Persistence of Referenced+ inventions across sessions
- Narrator prompt inclusion of Canonized+ inventions
- NPC engagement detection as promotion trigger

**Out of scope:**
- Genie wish consequences for power-grab inventions (Story 18-7)
- Cartography rendering of Landmark-stage inventions (future story)
- Player UI for viewing/managing their inventions
- Automatic demotion of stale inventions

## AC Context

1. **World state tracks player inventions:** When a player introduces "the old watchtower on the hill" in their action, the world state agent creates an invention entry with `reference_count: 1, stage: "mentioned"`.

2. **References promote inventions:** When the same detail is referenced a second time (by any player), `reference_count` increments to 2 and stage promotes to "referenced." The detail appears in session world state.

3. **Canonization at threshold:** At 3+ references OR when an NPC engages with the detail, stage promotes to "canonized." The detail persists across session save/load.

4. **NPCs reference canonized details:** After "the old watchtower" reaches canonized stage, the narrator prompt includes it as established world detail. NPCs can mention it naturally without player re-introduction.

5. **Rule of Cool gate:** An invention that implies mechanical advantage (e.g., "I have a hidden weapons cache in the watchtower") is accepted and tracked, but flagged for genie-wish consequence handling (Story 18-7 concern, not this story's).

## Assumptions

- The world state agent's LLM call (Claude subprocess) can detect player inventions from narrator output + player actions
- Invention detection is approximate — false positives (tracking a non-invention) are harmless, false negatives (missing an invention) mean slower promotion
- The `player_inventions` dict is small enough to include in full in narrator prompts (unlikely to exceed 20 entries per campaign)
- Promotion thresholds (2 for Referenced, 3 for Canonized) are tunable but these are reasonable defaults
