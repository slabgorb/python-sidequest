---
story_id: "19-22"
jira_key: "none"
epic: "19"
workflow: "trivial"
---
# Story 19-22: Starting equipment confirmation in Discord character creation DM

## Story Details
- **ID:** 19-22
- **Title:** Starting equipment confirmation in Discord character creation DM
- **Jira Key:** none
- **Workflow:** trivial
- **Workflow Type:** phased
- **Priority:** p1
- **Points:** 1
- **Stack Parent:** none
- **Repo:** sidequest (currently listed as "pennyfarthing" in YAML, but code is in sidequest/)

## Context

This story connects the existing `CharacterBuilder` class (which completes character creation) to a Discord confirmation flow that shows new characters their starting equipment.

**Current State:**
- Character creation flow exists in `sidequest/discord/character_create.py`
- `CharacterBuilder` state machine runs through all creation scenes
- Starting equipment is assigned during character creation
- No confirmation embed is shown to the player after creation

**Story Goal:**
After character creation completes and a character is created with starting equipment, display a Discord embed in the character creation DM that shows:
1. Character name
2. Starting equipment list (items + gold)
3. Confirmation that they can now use the character

**Acceptance Criteria:**
- When `CharacterBuilder.build()` completes, emit a confirmation event or call a display function
- Create a `format_starting_equipment_embed()` function that builds a Discord embed showing equipment
- The embed displays item name, quantity, and total gold
- Equipment confirmation is shown before returning to main game loop or returning to user

## Workflow Tracking

**Workflow:** trivial
**Phase:** implement
**Phase Started:** 2026-03-19T11:44:28Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-19T11:43:34Z | 2026-03-19T11:44:28Z | 54s |
| implement | 2026-03-19T11:44:28Z | - | - |

## Delivery Findings

No upstream findings at setup phase.

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

## Sm Assessment

1-point trivial story. Wire starting equipment confirmation embed after character creation in Discord. Straight to Dev.

## Design Deviations

None recorded at setup phase.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->