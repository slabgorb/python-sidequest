---
story_id: "56-5"
jira_key: null
epic: "56"
workflow: "tdd"
---

# Story 56-5: Pacing clock — scene budget with act structure

## Story Details
- **ID:** 56-5
- **Jira Key:** Not applicable (personal project)
- **Workflow:** tdd
- **Epic:** 56 (Scenario Packs: Repeatable Bottle Episodes)
- **Stack Parent:** none
- **Points:** 3
- **Priority:** p1

## Specification

Scene budget (12-15 scenes) instead of real-time timer. Three-act structure: Discovery (30min), Investigation (60min), Confrontation (30min). Trope engine fires pressure events when scenes remaining drops below threshold (lights out, evidence disappears, NPC departs, cops closing in). Ticking bomb is narrative, not mechanical.

## Workflow Tracking

**Workflow:** tdd
**Phase:** setup
**Phase Started:** 2026-03-24

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-24 | - | - |

## Context and Dependencies

### Related Stories (Completed)
- 56-1: ScenarioPack schema — assignment matrix, clue graph, atmosphere matrix, pacing clock models (DONE, 2026-03-23)
- 56-2: Assignment engine — randomize hidden role, motive, method, and atmosphere at session start (DONE, 2026-03-24)
- 56-3: Guilt-aware NPC prompts (IN-PROGRESS)
- 56-4: Clue graph activation and evidence placement shuffle (DONE, 2026-03-24)

### Story Dependencies
This story implements the runtime pacing clock model defined in 56-1. Depends on:
- PacingClock Pydantic model (from 56-1)
- GameState integration (merge point after 56-3/56-4)
- Scenario pack loading (56-1)

### Key Files
- `sidequest/genre/models.py` — PacingClock model (already defined from 56-1)
- `sidequest/game/state.py` — GameState integration point
- `sidequest/orchestrator.py` — Trope engine hooks for pressure events
- `sidequest/game/session.py` — Session persistence (scene count tracking)

## Delivery Findings

No upstream findings.

## Design Deviations

No deviations yet.

Co-Authored-By: Claude Opus 4.6 (1M context) <noreply@anthropic.com>
