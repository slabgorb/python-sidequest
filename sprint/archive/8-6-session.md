---
story_id: "8-6"
jira_key: "MSSCI-8-6"
epic: "MSSCI-8"
workflow: "playtest-review"
---

# Story 8-6: Playtest review - character creation flow

## Story Details
- **ID:** 8-6
- **Jira Key:** MSSCI-8-6
- **Epic:** MSSCI-8 (Interactive Playtesting & UX Review)
- **Workflow:** playtest-review
- **Stack Parent:** none (standalone)
- **Points:** 3
- **Priority:** p1

## Acceptance Criteria

1. UX Designer runs `/pf-playtest --ux-review` with a character-creation-focused playbook
2. Playtest report produced with per-screen Good/Bad/Ugly assessment
3. Architect triages findings into a prioritized fix plan
4. Dev implements top-priority fixes (code changes to sidequest/)
5. UX Designer re-runs playtest and confirms fixes land (scores should improve)
6. All existing tests still pass after fixes

## Character Creation Flow

The playbook covers:
- App launch → name entry → class/race selection → backstory → confirmation → transition to game loop

Key files:
- `.claude/skills/pf-playtest/playtest.md` — the playtest skill
- `.claude/skills/pf-playtest/references/` — rubrics and schemas
- `sidequest/game/character_builder.py` — character creation state machine
- `sidequest/ui/` — TUI components
- `tests/` — existing test suite

## Workflow Tracking

**Workflow:** playtest-review
**Phase:** setup
**Phase Started:** 2026-03-16T09:35:00Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-16T09:35:00Z | - | - |
| playtest | - | - | - |
| triage | - | - | - |
| fix | - | - | - |
| verify | - | - | - |
| review | - | - | - |
| finish | - | - | - |

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

No upstream findings

## Design Deviations

Agents log spec deviations as they happen — not after the fact.
Each entry: what was changed, what the spec said, and why.

No design deviations yet

## Team Assignments

### Playtest Phase
**Lead:** UX-Designer (Klinger)
**Task:** Run `/pf-playtest --ux-review` with character-creation-focused playbook, capture screens, produce scored report with per-screen findings

### Triage Phase
**Lead:** Architect (Hot Lips)
**Task:** Prioritize findings, design fixes
**Teammates:** UX-Designer (Klinger) — clarify UX intent via SendMessage

### Fix Phase
**Lead:** Dev (Winchester)
**Task:** Implement fixes to sidequest/
**Teammates:** Architect (Hot Lips) — validate approach via SendMessage

### Verify Phase
**Lead:** UX-Designer (Klinger)
**Task:** Re-run playtest to confirm fixes land, compare before/after scores

### Review & Finish
**Lead:** Reviewer (Potter)
**Task:** Code review and approval
