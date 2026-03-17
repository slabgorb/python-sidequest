---
story_id: "9-5"
jira_key: "MSSCI-9-5"
epic: "MSSCI-9"
workflow: "tdd"
---
# Story 9-5: Character selection at session start via DM conversation

## Story Details
- **ID:** 9-5
- **Jira Key:** MSSCI-9-5
- **Title:** Character selection at session start via DM conversation
- **Points:** 2
- **Priority:** p1
- **Workflow:** tdd
- **Epic:** 9 (Discord Bot Foundation)
- **Stack Parent:** 9-3 (completed — SidequestBot core ready)

## Acceptance Criteria
From epic 9 context: When a player joins via Discord, they should be prompted in a DM conversation to select an existing character or create a new one. This implements the first phase of character management.

## Workflow Tracking
**Workflow:** tdd
**Phase:** green
**Phase Started:** 2026-03-17T10:56:41Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-17 | - | - |

## TEA Assessment

### Test Coverage: 20 tests across 6 classes

| AC | Tests | Status |
|----|-------|--------|
| AC1: Bot DMs tracked players after /start | 3 | RED |
| AC2: DM presents available character roster | 4 | RED |
| AC3: Player selects existing character | 4 | RED |
| AC4: Create new character option | 2 | RED |
| AC5: Character assigned to player | 4 | RED |
| Module structure | 3 | RED |

### Implementation Guidance for GREEN Phase

New module needed: `sidequest/discord/character_select.py` with:
- `start_character_selection(bot, guild, state)` — async function that DMs all tracked players
- `CharacterSelector(state, user)` — class handling per-player selection logic
  - `handle_response(text)` — parse player's reply (number, name, or "new")
  - `confirm_selection(character)` — assign character and send confirmation DM
  - `available_characters()` — returns unassigned characters from state

### Key Design Decisions
- Characters are filtered by `player_name == ""` to determine availability
- Selection supports both numeric index and name-based matching (case-insensitive)
- "new" keyword triggers creation flow (returns `"CREATE_NEW"` sentinel)
- Assignment sets `character.player_name` to the Discord user's display name

## Delivery Findings

No upstream findings

## Design Deviations

No design deviations