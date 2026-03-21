---
story_id: "29-5"
jira_key: null
epic: "29"
workflow: "trivial"
---
# Story 29-5: Pacing telemetry — time_to_next_input

## Story Details
- **ID:** 29-5
- **Title:** Pacing telemetry — time_to_next_input
- **Workflow:** trivial
- **Points:** 1
- **Epic:** 29 - Combat Pacing — Drama Weight & Tension Arc
- **Stack Parent:** none

## Workflow Tracking
**Workflow:** trivial
**Phase:** implement
**Phase Started:** 2026-03-21T02:34:57Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-20T22:35:00Z | 2026-03-21T02:34:57Z | 3h 59m |
| implement | 2026-03-21T02:34:57Z | - | - |

## Story Context

This story adds telemetry instrumentation to measure `time_to_next_input` as part of the combat pacing system. This metric tracks the time elapsed between when a narrative response completes (narrator finishes speaking/rendering) and when the player provides their next input.

**Purpose:** This telemetry feeds into the pacing dashboard and helps validate that the drama_weight signal is producing the desired narrative pacing effects (e.g., high drama weight should correlate with shorter player reaction times).

**Integration points:**
- Session persistence: store telemetry in session metadata
- Orchestrator: record timestamps at key decision points
- Dashboard/display: surface time_to_next_input metrics

**Related stories:**
- 29-1: TensionTracker — dual-track tension model (done)
- 29-2: CombatPatch drama_weight field (done)
- 29-4: Narrator pacing_hint driven by drama_weight (done)

## Sm Assessment

Setup complete. Story 29-5 is a 1-point trivial story adding time_to_next_input telemetry to the combat pacing system. Routing to dev (Bicycle Repair Man) for implementation. Part of a 5-story batch through the combat pacing epic.

## Delivery Findings

No upstream findings at this time.

## Design Deviations

None at this time.