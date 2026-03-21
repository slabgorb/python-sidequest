# ADR: World State Management via JSON Patches

**Status:** Accepted
**Date:** 2026-03-20 (retrospective)

## Context

Multiple agents (narrator, combat, NPC) need to update game state after each turn — changing HP, moving NPCs, updating quest progress, establishing new lore. The world_state agent is responsible for reconciling these changes against the authoritative GameState.

Two approaches: agents return a full updated state object, or agents emit patches describing what changed.

## Decision

**Agents emit JSON patches against the GameState. The world_state agent validates and applies them.**

### Patch Structure

The world_state agent receives the narrative output from the primary agent and produces a structured JSON patch:

```python
# World state agent output fields:
{
    "location": "tavern_back_room",           # Override if location changed
    "time_of_day": "evening",                 # Override if time advanced
    "npc_attitudes": {"innkeeper": "wary"},   # Delta — merge into existing
    "npcs_present": ["innkeeper", "stranger"], # Replace list
    "active_stakes": "The stranger watches...", # Current tension summary
    "lore_established": ["The old well is..."], # Append new facts
    "narrative_log_entry": "Player searched...", # Append to log
    "quest_updates": {...},                     # Merge into quest state
    "character_patches": [...]                  # Per-character stat changes
}
```

### Why Patches, Not Full State Replacement

**1. Token efficiency.** A full GameState might be 2000+ tokens. A patch for "the innkeeper is now wary" is ~20 tokens. The world_state agent only describes what changed, not everything that stayed the same.

**2. Conflict safety.** If the agent hallucinates a field, only that field is affected. Full state replacement risks overwriting correct data with hallucinated data.

**3. Audit trail.** Patches are logged in the narrative log, providing a history of what changed and when. Full replacements lose this granularity.

**4. Parallel safety.** Background tasks from the previous turn might still be applying patches when the next turn starts. Patches are additive — a stale patch applies harmlessly because the next turn's agent sees fresh state. Full replacement would overwrite the newer state.

### Application Strategy

```python
async def apply_patch(self, game_state: GameState, patch: dict) -> GameState:
    # 1. Validate patch fields against GameState schema
    # 2. Apply scalar overwrites (location, time_of_day)
    # 3. Merge dicts (npc_attitudes — update keys, don't replace)
    # 4. Append lists (lore_established, narrative_log)
    # 5. Replace lists where appropriate (npcs_present)
    # 6. Apply character_patches to individual Character objects
    # 7. Return updated GameState
```

The distinction between merge, replace, and append is per-field — the schema defines the strategy for each field.

### Self-Correction

If a patch is inconsistent (e.g., references an NPC not in the scene), the world_state agent on the NEXT turn sees the corrected state and can fix it. The system is eventually consistent, not strictly consistent. This is acceptable because:
- The player reads narrative text, not raw state
- Minor state inconsistencies (wrong NPC attitude for one turn) self-correct
- Major inconsistencies (wrong location) are caught by the narrator which reads state each turn

## Consequences

**Positive:**
- Minimal token cost per state update
- Safe against hallucination — bad patches affect only the patched fields
- Composable — multiple patches can apply in sequence
- Backgroundable — patches from previous turns are harmless if stale
- Auditable — patch history shows exactly what changed each turn

**Negative:**
- Schema-dependent — adding new GameState fields requires updating patch handling
- No transactional rollback — a partially-applied patch leaves state in a mixed state
- Merge vs replace vs append semantics per field add complexity
- The world_state agent can produce structurally invalid patches — validation catches most, not all
