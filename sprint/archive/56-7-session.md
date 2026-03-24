---
story_id: "56-7"
jira_key: null
epic: "56"
workflow: "tdd"
---
# Story 56-7: Accusation mechanic — formal accusation with evidence evaluation and dramatic consequences

## Story Details
- **ID:** 56-7
- **Jira Key:** none (personal project)
- **Epic:** Epic 56 — Scenario Packs: Repeatable Bottle Episodes
- **Workflow:** tdd
- **Stack Parent:** none

## Story Context

### Background
This story completes the core accusation resolution system for the hidden-role scenario engine. Previous stories in Epic 56 built:
- 56-1: ScenarioPack schema (AssignmentMatrix, ClueGraph, AtmosphereMatrix, PacingClock)
- 56-2: AssignmentEngine (role/motive/method randomization)
- 56-3: Guilt-aware NPC prompts (role-specific knowledge injection)
- 56-4: ClueGraphActivator (evidence placement and activation)
- 56-5: PacingClock (scene budgets and pressure events)
- 56-6: SessionArchiver + DepthTracker (cumulative memory across runs)

### Acceptance Criteria
1. **Formal Accusation Interface** - Players can formally accuse a suspect with evidence reasoning
   - Accusation captured: accused_name, reasoning, evidence_cited, confidence_level
   - System validates against discovered clues (cannot cite evidence not yet found)
   - Clue gate: minimum trope progression 0.6 before accusation allowed

2. **Evidence Evaluation** - System evaluates accusation against hidden assignment
   - Correct suspect: confrontation scene triggered, revelation tropes fire, NPC confession
   - Wrong suspect: accused rebuts with new information, real culprit relaxes, NPC cooperation drops
   - Right person, wrong details: partial credit, notes case has evidentiary gaps, investigation continues

3. **Dramatic Consequences** - World state and NPC behavior shift based on accusation outcome
   - Correct: NPCs acknowledge resolution, scene transitions to epilogue/wrap-up
   - Incorrect: NPC morale/suspicion matrices update, scene budget pressure increases
   - Partial: Investigation reopens with new leads from accused's rebuttal

4. **Integration with Existing Systems**
   - ClueGraph evidence validation (cited evidence must be discovered)
   - TropeEngine integration (reveal/confrontation tropes fire on correct accusation)
   - NPC depth layers accessible for confession/rebuttal dialogue
   - GameState tracks accusation history and confidence for session scoring (56-10)

## Workflow Tracking
**Workflow:** tdd
**Phase:** setup
**Phase Started:** 2026-03-24T16:00:00Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-24T16:00:00Z | - | - |

## Delivery Findings

No upstream findings.

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

## Design Deviations

No design deviations yet.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->
