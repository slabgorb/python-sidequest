---
story_id: "32-7"
jira_key: "none"
epic: "32"
workflow: "tdd"
repos: "sidequest"
---
# Batch: Retro 1-pointers (32-7, 32-8, 32-9, 32-10)

## Story Details
- **ID:** 32-7 (primary), also covers 32-8, 32-9, 32-10
- **Epic:** 32 — Sprint 2611 Retro Follow-ups
- **Workflow:** tdd
- **Total Points:** 4 (4 × 1pt)

## Batched Fixes

### 32-7: Add Character.is_active property (1pt, bug)
PRD references `c.is_active` for filtering dead combatants but Character model has no such property. Add an `is_active` property to `sidequest/game/character.py` that returns True when the character is alive (hp > 0 or no hp tracking).

### 32-8: Fix test_renderer_shutdown_error_is_logged (1pt, bug)
Pre-existing test failure — `MagicMock(spec=Orchestrator)` missing `_progression_events` attribute. Mentioned in stories 25-1, 25-6, 27-4 but never fixed. Find the test, fix the mock setup.

### 32-9: Guard tone command against NaN input (1pt, bug)
`float("nan")` passes range check (`value < 0.0 or value > 1.0` — NaN comparisons return False). Add `math.isfinite()` guard in `sidequest/slash_commands/tone.py` before the range check.

### 32-10: Fix zombie creation flow on dm.start failure (1pt, bug)
If `dm.start()` raises in `sidequest/discord/bot.py`, the creation flow persists in `_creation_flows` in broken state. User permanently stuck. Add try/except to clean up the flow entry on failure.

## Workflow Tracking
**Workflow:** tdd
**Phase:** spec-check
**Phase Started:** 2026-03-21T09:17:15Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-21T07:20:00Z | 2026-03-21T09:13:09Z | 1h 53m |
| red | 2026-03-21T09:13:09Z | 2026-03-21T09:15:49Z | 2m 40s |
| green | 2026-03-21T09:15:49Z | 2026-03-21T09:17:15Z | 1m 26s |
| spec-check | 2026-03-21T09:17:15Z | - | - |

## Sm Assessment

Batching four 1pt retro bug fixes into a single Peloton run. All are isolated fixes in different files — no conflicts. TDD approach: TEA writes tests for all 4, Dev implements all 4.

## Delivery Findings

No upstream findings.

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

## Design Deviations

No design deviations.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->