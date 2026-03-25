---
story_id: "56-10"
jira_key: "none"
epic: "56"
workflow: "tdd"
---

# Story 56-10: Session scoring — newspaper article writeup and detective rating

## Story Details

- **ID:** 56-10
- **Jira Key:** none
- **Epic:** 56 (Scenario Packs: Repeatable Bottle Episodes)
- **Workflow:** tdd
- **Points:** 2
- **Priority:** p2
- **Stack Parent:** none

## Story Context

### Acceptance Criteria

1. **Post-session summary generator** outputs newspaper-style article framing the session conclusion
   - Headline references the solution (correct culprit) or unsolved case
   - Byline includes "Detective Rating" based on speed, accuracy, and evidence completeness
2. **Detective rating algorithm** scores on three axes:
   - **Speed:** Inverse of scenes used (fewer scenes = higher rating)
   - **Accuracy:** Penalty for false accusations, bonus for correct solution without false leads
   - **Completeness:** Percentage of available clues discovered
3. **Rating feeds cumulative memory** — next run, narrator references prior detective rating in atmosphere
4. **Social sharing incentive** — article is designed to be shareable (tone, length, structure)

### Implementation Plan

- Extract post-game scoring logic from `Orchestrator.end_session()`
- Create `SessionScorer` class with methods for speed/accuracy/completeness rating
- Create `NewspaperFormatter` to render article from session result
- Integrate into game end-of-session flow
- Add tests for scoring algorithm across edge cases
- Add playtest to verify tone and shareability

## Workflow Tracking

**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-25T05:25:56Z

### Phase History

| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-25T01:20:00Z | 2026-03-25T05:19:51Z | 3h 59m |
| red | 2026-03-25T05:19:51Z | 2026-03-25T05:22:51Z | 3m |
| green | 2026-03-25T05:22:51Z | 2026-03-25T05:24:41Z | 1m 50s |
| review | 2026-03-25T05:24:41Z | 2026-03-25T05:25:56Z | 1m 15s |
| finish | 2026-03-25T05:25:56Z | - | - |

## Sm Assessment

Story 56-10 is a 2-point TDD story. Post-session newspaper article generator with detective rating (speed, accuracy, completeness). Feeds cumulative memory for narrator context in future runs. Clear ACs, straightforward scoring + formatting. Ready for RED phase.

**Routing:** TDD workflow → RED phase → TEA (Fezzik).

## Delivery Findings

No upstream findings.

## Design Deviations

No deviations logged.