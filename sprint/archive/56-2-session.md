---
story_id: "56-2"
jira_key: "none"
epic: "56"
workflow: "tdd"
---
# Story 56-2: Assignment engine — randomize hidden role, motive, method, and atmosphere at session start

## Story Details
- **ID:** 56-2
- **Epic:** 56 (Scenario Packs: Repeatable Bottle Episodes)
- **Workflow:** tdd
- **Points:** 3
- **Priority:** p1
- **Stack Parent:** none (independent story)

## Story Summary

Implement a combinatorial assignment engine that selects hidden roles at scenario session init. The engine picks one suspect as the hidden role (killer/rat/impostor), assigns valid motive and method combinations from the AssignmentMatrix, and selects atmosphere seed (weather, time, NPC mood baselines). The assignment is stored in GameState but hidden from players. The engine then seeds NPC prompts with role-specific knowledge to support the guilt-aware behavior in story 56-3.

### Acceptance Criteria

1. **Assignment selection** — At session init, engine reads AssignmentMatrix from loaded ScenarioPack and performs combinatorial selection:
   - Pick one suspect (NPC) as hidden role (weighted random or exhaustive valid combinations)
   - Select motive from valid combinations for that suspect
   - Select method from valid combinations for that suspect + motive
   - Select atmosphere seed (weather, time-of-day, concurrent_event)
   - Store in GameState under `scenario_assignment` (not visible to players)

2. **Matrix validation** — AssignmentMatrix has required structure (suspects x roles x motives x methods) with valid_combinations defined
   - Engine gracefully handles missing combinations or malformed matrices
   - Raises clear error if no valid combinations exist for a scenario

3. **Atmosphere composition** — Atmosphere seed selected from AtmosphereMatrix
   - Weather variant applied to Narrator prompts
   - Time-of-day affects scene mood/visibility modifiers
   - Concurrent events added to initial world state

4. **NPC role seeding** — Hidden role assignment feeds into NPC prompts
   - World state agent gets assignment summary (for tracking)
   - Ready for story 56-3 (guilt-aware prompt injection)
   - Test placeholder: verify assignment is stored and accessible, not yet testing Narrator integration

5. **Deterministic seeding** — Session can be replayed by setting random.seed() or passing explicit assignment
   - Tests verify same seed produces same assignment
   - Supports scenario replay and testing

6. **Test coverage** — All paths exercised:
   - Valid single suspect scenario
   - Multiple valid suspect scenarios (weighted random)
   - Invalid scenario (no valid combinations) raises error
   - Atmosphere selection for all variants
   - Round-trip: GameState serialization preserves assignment

## Workflow Tracking

**Workflow:** tdd
**Phase:** setup
**Phase Started:** 2026-03-24T15:30:00Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-24T15:30:00Z | - | - |

## Delivery Findings

No upstream findings at setup phase.

## Design Deviations

No deviations logged at setup phase.

## Notes

- Story 56-1 (ScenarioPack schema) completed 2026-03-23, provides AssignmentMatrix/AtmosphereMatrix models
- Story 56-3 (guilt-aware NPC prompts) depends on this story's assignment storage
- Assignment engine is scenario-agnostic; test with low_fantasy default scenario and verify extensibility
- Consider AssignmentEngine as a service class or method on GameState for composability
