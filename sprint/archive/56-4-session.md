---
story_id: "56-4"
jira_key: "none"
epic: "56"
workflow: "tdd"
---

# Story 56-4: Clue graph activation and evidence placement

## Story Details

- **ID:** 56-4
- **Jira Key:** none (personal project)
- **Epic:** 56 (Scenario Packs)
- **Workflow:** tdd
- **Stack Parent:** 56-3 (guilt-aware NPC prompts)

## Context

Stories 56-1 through 56-3 have established the scenario pack infrastructure:
- **56-1:** ScenarioPack schema models and loader
- **56-2:** AssignmentEngine (randomize hidden role, motive, method, opportunity, atmosphere)
- **56-3:** NpcPromptBuilder (guilt-aware NPC context injection)

This story activates the clue graph from a ScenarioPack and places evidence in the world based on the assignment. The ClueGraph is a DAG of interconnected clues (nodes) with evidence placement rules. Evidence placement should:
- Place physical clues in the world at location nodes
- Activate clue nodes based on assignment (guilty suspect's role)
- Mark clues as accessible or blocked based on discovery method and visibility
- Support red herrings and planted evidence tracks

## Acceptance Criteria

1. Create `ClueGraphActivator` class that reads a ClueGraph and ScenarioAssignment and produces a world state with placed evidence
2. Evidence placement rules: physical clues go to world locations, visibility rules determine discoverability
3. Clue nodes are keyed by `(id, type)` for consistent lookup
4. Red herrings are marked as such in placement output
5. Clues planted by the guilty suspect are tagged with `planted_by=suspect_id`
6. Unit test coverage of all activation and placement scenarios (parametrized by clue visibility, location, red herring flag)

## Workflow Tracking

**Workflow:** tdd
**Phase:** setup
**Phase Started:** 2026-03-24T09:44:55Z

### Phase History

| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-24T09:44:55Z | - | - |

## Delivery Findings

No upstream findings yet.

## Design Deviations

None recorded yet.
