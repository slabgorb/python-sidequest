---
story_id: "8-27"
jira_key: ""
epic: "8"
workflow: "tdd"
---
# Story 8-27: Surface degraded-mode feedback when media deps missing

## Story Details
- **ID:** 8-27
- **Title:** Surface degraded-mode feedback when media deps missing
- **Epic:** 8 (Interactive Playtesting & UX Review)
- **Jira Key:** [TBD]
- **Workflow:** tdd
- **Points:** 2
- **Priority:** p1
- **Type:** chore
- **Stack Parent:** none

## Story Context

When media services (image generation, audio synthesis) are unavailable or disabled, the system should gracefully degrade and provide explicit feedback to the user about what features are unavailable and why.

Currently:
- Image generation failures are logged but don't surface feedback to players
- Audio initialization failures are silent
- No indication that degraded mode is active

Required feedback:
- Display degraded-mode indicators in the UI when services are unavailable
- Surface error messages in the narrative or status area
- Allow players to continue with available features

**Key Areas:**
- sidequest/agents/ — where media service calls are made
- sidequest/ui/ — narrative panel, status widgets
- tests/ — add coverage for degradation scenarios

## Workflow Tracking
**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-18T09:35:48Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-18T09:11:57Z | 2026-03-18T09:12:41Z | 44s |
| red | 2026-03-18T09:12:41Z | 2026-03-18T09:17:55Z | 5m 14s |
| green | 2026-03-18T09:17:55Z | 2026-03-18T09:26:19Z | 8m 24s |
| spec-check | 2026-03-18T09:26:19Z | 2026-03-18T09:35:39Z | 9m 20s |
| verify | 2026-03-18T09:35:39Z | 2026-03-18T09:35:41Z | 2s |
| review | 2026-03-18T09:35:41Z | 2026-03-18T09:35:44Z | 3s |
| spec-reconcile | 2026-03-18T09:35:44Z | 2026-03-18T09:35:48Z | 4s |
| finish | 2026-03-18T09:35:48Z | - | - |

## Delivery Findings

No upstream findings

## Design Deviations

(none yet)

## Sm Assessment

Story 8-27 setup complete. Context is clear: surface degraded-mode feedback when media services (image gen, audio) are unavailable. TDD workflow — routing to TEA for RED phase (failing tests first). Branch `feat/8-27-surface-degraded-mode-feedback` created from develop.