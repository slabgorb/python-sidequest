---
story_id: "19-11"
jira_key: "none"
epic: "19"
workflow: "tdd"
---

# Story 19-11: Fix NPC agent context routing

## Story Details
- **ID:** 19-11
- **Jira Key:** none
- **Workflow:** tdd
- **Points:** 3
- **Type:** Integration Wiring
- **Stack Parent:** none

## Problem Statement

The `_build_agent_context("npc", ...)` method in `orchestrator.py` currently passes the player character to `format_npc_context()` when it should pass the NPC being interacted with. This results in generic context being sent to the NPC agent instead of NPC-specific context (personality, disposition, dialogue history, relationships).

### Current Behavior
```python
# orchestrator.py line 709-710
elif agent_name == "npc" and char is not None:
    state_block = format_npc_context(char)  # ← Wrong: passes player character
```

### Expected Behavior
The NPC agent should receive the context of the specific NPC being addressed, not the player character.

## Acceptance Criteria

1. NPC agent receives the correct NPC's context (personality, disposition, dialogue history, relationships)
2. Short-term fix: Fall back to `state.to_json()` for NPC routes when NPC identification is not available
3. Test coverage for context routing to ensure NPC-specific data is passed
4. No regression in narrator, combat, or world_state agent context routing

## Implementation Strategy

### Phase 1: Short-term Fix (This Story)
1. Modify `_build_agent_context("npc", ...)` to fall back to `state.to_json()` instead of passing player character
2. Add tests to verify NPC context fallback works correctly
3. Document the limitation and note long-term solution needed

### Phase 2: Long-term Solution (Future Story)
1. Enhance IntentRouter to extract NPC identifiers from player input
2. Pass NPC identifier through IntentRoute
3. Lookup NPC in game state by identifier
4. Pass identified NPC to `format_npc_context()`

## Technical Notes

- `format_npc_context()` expects an `NPC | Character` object and optionally `game_state: GameState | None`
- NPC context includes: name, race, role, level, appearance, personality, backstory, relationships, narrative state (situation, emotional state, goals), HP/AC, inventory
- Player character context is formatted via `format_character_context()` which is different
- Short-term fix is valid but means NPC agent sees full state instead of focused NPC context

## Workflow Tracking
**Workflow:** tdd
**Phase:** red
**Phase Started:** 2026-03-19T14:27:15Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-19 | 2026-03-19T14:27:15Z | 14h 27m |
| red | 2026-03-19T14:27:15Z | - | - |

## Delivery Findings

No upstream findings.

## Sm Assessment

Fix NPC context routing — currently passes player character instead of target NPC to format_npc_context(). Need IntentRouter NPC identification + correct context dispatch.

## Design Deviations

No design deviations yet.