---
story_id: "19-2"
jira_key: "none"
epic: "19"
workflow: "tdd"
---
# Story 19-2: Wire format_* context functions into orchestrator

## Story Details
- **ID:** 19-2
- **Jira Key:** none
- **Epic:** 19 (Integration Wiring Catch-Up)
- **Workflow:** tdd
- **Points:** 3
- **Status:** backlog → in_progress
- **Stack Parent:** none

## Story Context

### Acceptance Criteria

1. **Replace state.to_json() with format_npc_context()** — In `Orchestrator._build_agent_context()`, the NPC agent path currently falls back to `state.to_json()` (line 710). Change this to call `format_npc_context()` with the NPC being interacted with.
   - *Note:* This is a short-term fix. Long-term (19-11), the intent router will identify which NPC is being addressed.

2. **Verify all format functions are wired** — Confirm that narrator, combat, and world_state agents all receive their respective format functions:
   - `format_character_context(char)` → narrator agent ✓ (already done)
   - `format_combat_context(char)` → combat agent ✓ (already done)
   - `format_npc_context(npc)` → npc agent (this story)
   - `format_world_state_context(state)` → world_state agent ✓ (already done)

3. **Tests verify context functions are called** — Add or update tests to verify that:
   - `_build_agent_context("npc")` calls `format_npc_context()`
   - The context block includes NPC-formatted data (not raw JSON)
   - All role-specific contexts are correctly routed

### Technical Scope

**Files to modify:**
- `sidequest/orchestrator.py` — Update line 710 in `_build_agent_context()` to wire `format_npc_context()` for NPC agent
- `tests/test_orchestrator.py` — Add/update tests for NPC context formatting

**Files already using format functions (verify no changes needed):**
- `sidequest/agents/narrator.py` — Exports `format_character_context()` ✓
- `sidequest/agents/combat.py` — Exports `format_combat_context()` ✓
- `sidequest/agents/npc.py` — Exports `format_npc_context()` ✓
- `sidequest/agents/world_state.py` — Exports `format_world_state_context()` ✓

### Short-Term Limitation (19-11 Followup)

The NPC context routing today does not identify *which* NPC the player is addressing. The intent router classifies the intent (e.g., "dialogue") but does not extract the target NPC from the player's input. Therefore:

- For now, pass the player character (or player state) to `format_npc_context()` as a fallback
- In story 19-11, enhance the intent router to identify the target NPC and pass that to `format_npc_context()`

This story **does not** attempt to solve intent routing. It only wires the format function that's already built.

### Dependencies

- **Depends on:** None (all format functions are built and tested)
- **Blocks:** Story 19-11 (NPC context routing improvements)

## Workflow Tracking

**Workflow:** tdd
**Phase:** red
**Phase Started:** 2026-03-19T13:09:05Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-19 | 2026-03-19T13:09:05Z | 13h 9m |
| red | 2026-03-19T13:09:05Z | - | - |

## Delivery Findings

No upstream findings at setup.

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

## Sm Assessment

Wire format_npc_context() into orchestrator's _build_agent_context(). Small change, format functions already exist. TDD workflow.

## Design Deviations

No spec deviations at setup.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->