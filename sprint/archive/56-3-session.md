---
story_id: "56-3"
jira_key: null
epic: "56"
workflow: "tdd"
---

# Story 56-3: Guilt-aware NPC prompts — hidden role knowledge injection into NPC behavior

## Story Details

- **ID:** 56-3
- **Epic:** 56 (Scenario Packs: Repeatable Bottle Episodes)
- **Jira Key:** None (personal project)
- **Workflow:** tdd
- **Points:** 5
- **Stack Parent:** 56-2 (assignment-engine)

## Story Description

NPC agent prompt injection based on assignment. Hidden-role NPC receives:
- what they did (full truth)
- their cover story
- what evidence breaks them

Innocent NPCs receive:
- what they were actually doing (real reason they look suspicious)
- who they suspect and why
- what non-crime secret makes them evasive

Behavioral clues supported for rat-hunt variants (contradictions in testimony, who-knew-what-when).

## Acceptance Criteria

- [ ] NPC prompts are parameterized to accept assignment context (ScenarioAssignment + suspect role)
- [ ] Hidden-role NPC prompt includes: truth, cover story, breaking-point evidence
- [ ] Innocent NPC prompt includes: real alibi, suspicion list, evasion secret
- [ ] Tests validate prompt construction for both guilty and innocent NPCs
- [ ] Prompt injection properly escapes and integrates assignment data without breaking Claude context
- [ ] Session file documents any prompt design decisions or context limits discovered

## Workflow Tracking

**Workflow:** tdd
**Phase:** setup
**Phase Started:** 2026-03-24T09:34:58Z

### Phase History

| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-24T09:34:58Z | - | - |

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

**Upstream context from 56-2 (completed):**
- AssignmentEngine at `sidequest/scenario/engine.py` is stable
- ScenarioAssignment dataclass contains: scenario, player_assignments, npc_assignments, atmosphere_seed
- NPC assignments include: suspect_id, hidden_role (bool), truth_role (killer/rat/innocent), motive, method, alibi, suspicion_list, evasion_secret
- Integration point: NPC agent must accept assignment context during prompt generation

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

## Design Deviations

Agents log spec deviations as they happen — not after the fact.
Each entry: what was changed, what the spec said, and why.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->
