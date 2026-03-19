---
story_id: "14-2"
jira_key: "no-jira"
epic: "14"
workflow: "tdd"
---
# Story 14-2: Shared channel mirror — post shared narration block to #slabgorb

## Story Details
- **ID:** 14-2
- **Jira Key:** no-jira
- **Epic:** 14 (Discord Session Quality of Life)
- **Workflow:** tdd
- **Points:** 2
- **Priority:** p1
- **Stack Parent:** none

## Workflow Tracking
**Workflow:** tdd
**Phase:** setup
**Phase Started:** 2026-03-19T10:57:45Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-19T10:57:45Z | - | - |

## Story Context

**Title:** Shared channel mirror — post shared narration block to #slabgorb

**Description:** Players in the game session see all narration in the game channel. Spectators (including the host's spouse) watch in a read-only mirror channel (#slabgorb). When the Narrator posts a "shared narration block" (marked with a specific indicator), that block should auto-post to #slabgorb so spectators can follow along.

**Reference:** Epic 14 PRD: sprint/planning/prd-discord-multiplayer.md (FR 39 - shared channel mirror for spectators/recap)

## Acceptance Criteria
- [ ] Narrator can mark a narration block as "shared" (via message reaction or command)
- [ ] Marked shared blocks automatically post to #slabgorb mirror channel
- [ ] Posts preserve formatting (markdown, code blocks, embeds if applicable)
- [ ] Spectators see shared blocks in real-time or within reasonable delay
- [ ] Tests cover happy path and error cases (missing channel, permissions, etc.)

## Delivery Findings

No upstream findings

## Design Deviations

(None yet — to be filled as work progresses)

## Next Steps

1. RED phase: Write failing tests for shared block posting logic
2. GREEN phase: Implement shared channel mirror feature
3. Spec-check: Validate against acceptance criteria
4. Code review and merge
