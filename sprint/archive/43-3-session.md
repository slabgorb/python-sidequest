---
story_id: "43-3"
jira_key: ""
epic: ""
workflow: "tdd"
---
# Story 43-3: Party status sidebar (portraits, HP, status effects)

## Story Details
- **ID:** 43-3
- **Jira Key:** (none — auto-create in Jira if needed)
- **Workflow:** tdd
- **Stack Parent:** none

## Workflow Tracking
**Workflow:** tdd
**Phase:** setup
**Phase Started:** 2026-03-22T18:10:00Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-22T18:10:00Z | - | - |

## Story Context Summary

**Business Goal:** Players need to see who is in the party, how they're doing, and what status effects are active. The party sidebar is a glanceable right-side panel (~30% width) showing name, portrait thumbnail, HP bar, and status effect badges.

**Technical Implementation:**
- Create `PartyPanel(QWidget)` — a `QScrollArea` with vertical stack of `PartyMemberCard` widgets
- `PartyMemberCard` contains: portrait (64x64 `QLabel`), name, HP bar (`QProgressBar`), status badges
- Server sends `PARTY_STATUS` after each narration with character state
- Portrait images load from HTTP URLs; placeholder silhouette if null
- Collapse button (`QPushButton("◀")`) on right edge hides sidebar, `QSplitter` adjusts narrative width
- Integrate into `sidequest/client/app.py` as right pane of `QSplitter`

**Key Dependencies:**
- `GameMessage` protocol from 50-1
- `IMAGE` message handling from 50-5
- `Character` model fields: `hp`, `max_hp`, `status_effects`

**Acceptance Criteria:**
1. Sidebar visible after character selection
2. `PARTY_STATUS` messages update all cards
3. HP bar shows `hp / max_hp` ratio
4. Status effect badges display correctly
5. Portrait loads from URL or shows placeholder
6. Collapse/expand works with `QSplitter`
7. Server sends `PARTY_STATUS` after narration

## Delivery Findings

No upstream findings at setup.

## Design Deviations

No deviations logged at setup.
