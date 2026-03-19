---
story_id: "19-8"
jira_key: "none"
epic: "19"
workflow: "tdd"
---

# Story 19-8: Wire Discord character creation and selection flows

## Story Details

- **ID:** 19-8
- **Title:** Wire Discord character creation and selection flows
- **Points:** 3
- **Epic:** 19 — Integration Wiring Catch-Up
- **Jira Key:** none
- **Workflow:** tdd
- **Assignee:** keithavery

## Problem Statement

The Discord character creation and selection flows (CharacterBuilder-driven DM conversations) are fully built and tested but never imported or wired into the Discord bot's message handler. This blocks players from creating characters through Discord.

**Files built but not imported:**
- `sidequest/discord/character_create.py` — Wraps CharacterBuilder, presents genre-defined creation scenes to players via DM
- `sidequest/discord/character_select.py` — CharacterSelector state machine for selecting existing characters or creating new ones

**Integration point:** The `SidequestBot.on_message()` handler in `sidequest/discord/bot.py` currently only handles `/turn` commands in DMs. Need to add routes for:
1. Character creation entry point (detect player wants to create new character)
2. CharacterBuilder scene flow (loop through scenes, collect player input, apply effects)
3. Character confirmation and equipment review
4. Add completed character to GameState

## Acceptance Criteria

- [ ] AC1: Import `character_create.py` and `character_select.py` into bot module
- [ ] AC2: Extend `on_message()` DM handler to detect character creation requests
- [ ] AC3: Wire CharacterBuilder.start() → first scene in DM conversation
- [ ] AC4: Loop through scenes: display prompt → collect response → advance builder
- [ ] AC5: Display starting equipment confirmation embed (format_starting_equipment_embed)
- [ ] AC6: On confirmation, add character to GameState and transition to gameplay
- [ ] AC7: Full flow testable via Discord DM with genre pack integration
- [ ] AC8: No debug output or dead code paths

## Workflow Tracking

**Workflow:** tdd
**Phase:** green
**Phase Started:** 2026-03-19T13:58:02Z

### Phase History

| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-19T13:51:34Z | 2026-03-19T13:52:31Z | 57s |
| red | 2026-03-19T13:52:31Z | 2026-03-19T13:58:02Z | 5m 31s |
| green | 2026-03-19T13:58:02Z | - | - |

## Story Context

**Epic:** 19 — Integration Wiring Catch-Up
**Context:** This story connects two built-but-unused subsystems to the Discord bot. The CharacterBuilder state machine (from story 2-4, fully tested) drives genre-aware character creation through configurable scenes. The character_create.py and character_select.py modules wrap this logic for Discord DM delivery. Currently, these modules exist but are never imported or called by the bot.

**Dependencies:** None. CharacterBuilder is stable and tested.

**Related stories:**
- 2-4 (CharacterBuilder design and implementation)
- 9-6 (Character creation UI in terminal mode)
- 17-6 (Genre pack definition of character creation scenes)

## Delivery Findings

No upstream findings at setup.

## Sm Assessment

Wire CharacterBuilder Discord flows (character_create.py, character_select.py) into bot's DM handler. 3-point story, subsystems are built and tested.

## Design Deviations

No design deviations at setup.