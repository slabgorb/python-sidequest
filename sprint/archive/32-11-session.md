---
story_id: "32-11"
jira_key: null
epic: "32"
workflow: "trivial"
---
# Story 32-11: Consolidate cross-agent formatter duplication — extract shared format helpers

## Story Details
- **ID:** 32-11
- **Jira Key:** N/A (personal project)
- **Workflow:** trivial
- **Type:** refactor
- **Points:** 2
- **Priority:** p3
- **Stack Parent:** none

## Workflow Tracking
**Workflow:** trivial
**Phase:** finish
**Phase Started:** 2026-03-23T07:14:48Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-23 | - | - |

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

## Design Deviations

Agents log spec deviations as they happen — not after the fact.
Each entry: what was changed, what the spec said, and why.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

## Dev Assessment

**Verdict:** COMPLETE

### What was done
- Created `sidequest/agents/format_helpers.py` with 8 shared helpers:
  - `format_character_header()` — `## Name — Race Class (Level N)` (was in 4 agents)
  - `format_stat_line()` — `HP: X/Y | AC: Z` (was in 4 agents)
  - `format_personality()` — personality line with configurable label (was in 4 agents)
  - `format_backstory()` — backstory line (was in 3 agents)
  - `format_relationships()` — comma-separated relationship list (was in 4 agents)
  - `format_narrative_state()` — situation/emotional/goals block (was in 3 agents)
  - `format_bullet_list()` — markdown bullet list (was in 2 agents)
  - `context_boundary()` — HTML comment markers (was in all agents)
  - `append_if()` — utility to conditionally append non-None values

- Updated 4 agent modules to use shared helpers: narrator.py, combat.py, npc.py, world_state.py
- Added 20 unit tests in `tests/test_format_helpers.py` — all pass
- All 5 existing consumer tests pass (boundary markers, format function output)
- Pre-existing test failures confirmed unrelated (lore injection mocks, world builder round-trip)

### Design notes
- Kept agent-specific formatting logic in place (e.g., NPC's disposition/attitude, combat's banned spells)
- Non-duplicated boundary markers (topology, hooks, tropes) left in their original agents
- `format_personality` accepts a `label` kwarg so combat can use "Fighting style/personality"
- `format_narrative_state` accepts `situation_label` kwarg so world_state can use "Situation" vs "Current situation"

## Reviewer Assessment

**Verdict:** APPROVED

### Review summary
Clean refactoring that extracts 8 well-scoped helpers from 4 agent modules. No behavioral changes — output is identical. The helpers are simple, stateless functions with clear signatures.

### Checked
- All 5 existing consumer tests pass (boundary markers validated)
- 20 new unit tests cover each helper including edge cases (empty strings, None returns, custom labels)
- `format_npc_context` preserves NPC-specific logic (descriptor building, disposition/attitude) — not over-extracted
- `combat.py` preserves combat-specific emotional_state-only check — correctly not using full `format_narrative_state`
- `world_state.py` preserves its "Situation" label vs others' "Current situation" via `situation_label` kwarg
- No circular imports (format_helpers uses TYPE_CHECKING for Character/NPC)
- Pre-existing test failures confirmed unrelated (stashed + re-ran)