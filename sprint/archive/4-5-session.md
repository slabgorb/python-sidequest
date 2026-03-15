---
story_id: "4-5"
jira_key: ""
epic: "4"
workflow: "tdd"
---
# Story 4-5: Orchestrator Integration — Wire UI to Game Loop

## Story Details
- **ID:** 4-5
- **Epic:** 4 (Terminal UI)
- **Jira Key:** (no Jira tracking)
- **Workflow:** tdd
- **Points:** 5
- **Priority:** p1
- **Stack Parent:** none (4-1 through 4-4 are dependencies, all complete)

## Story Summary

This story wires the Textual UI to the orchestrator and game loop. Player input from the CommandInput widget flows to the orchestrator, which routes to agents (narrator, combat, NPC, world_state), and responses flow back to the narrative panel. This is the critical integration story that makes the UI functional.

**Acceptance Criteria:**
1. CommandInput widget captures player actions and sends to orchestrator
2. Orchestrator routes player input to appropriate agents (narrator, combat, NPC, world_state)
3. Agent responses are captured and displayed in the narrative panel
4. Game state is updated reactively and reflected in party status panel
5. Integration tests verify the full loop from input → orchestrator → agents → display

**Acceptance Criteria Implementation Notes:**
- Build on completed 4-1 (app skeleton), 4-2 (narrative panel), 4-3 (party status), 4-4 (input widget)
- Integration with sidequest/orchestrator.py (Claude team mode coordination)
- Input flow: CommandInput → orchestrator.process_action() → agent handlers → narrative panel update

## Technical Dependencies
- **Completed Stories:** 4-1, 4-2, 4-3, 4-4 (all done as of 2026-03-15)
- **External Code:** sidequest/orchestrator.py (team mode agent coordination)
- **Key Files to Wire:**
  - sidequest/ui/app.py (Textual app entry point)
  - sidequest/ui/widgets/input_widget.py (CommandInput)
  - sidequest/ui/widgets/narrative_panel.py (RichLog)
  - sidequest/orchestrator.py (agent routing)

## Workflow Tracking
**Workflow:** tdd
**Phase:** red
**Phase Started:** 2026-03-15T19:30:00Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-15T15:30:00Z | 2026-03-15T19:28:00Z | ~4h |
| red | 2026-03-15T19:30:00Z | 2026-03-15T19:45:00Z | ~15m |

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

No upstream findings at setup.

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

## Design Deviations

Agents log spec deviations as they happen — not after the fact.
Each entry: what was changed, what the spec said, and why.

No deviations at setup.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->
