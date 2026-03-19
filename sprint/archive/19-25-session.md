---
story_id: "19-25"
jira_key: "none"
epic: "19"
workflow: "tdd"
---
# Story 19-25: Port character sheet to Discord embed — /character command

## Story Details
- **ID:** 19-25
- **Jira Key:** none
- **Epic:** 19 (Integration Wiring Catch-Up)
- **Workflow:** tdd
- **Stack Parent:** none
- **Priority:** p2
- **Points:** 2

## Description

Create a Discord `/character` slash command that displays a full character sheet as a rich embed, showing:
- Character name, class, race, level
- HP (current / max) with visual bar
- AC (armor class)
- Stats and abilities (if available)
- Equipment and items (pull from inventory)

This follows the same embed pattern as `/inventory` and `/shop`, reusing the character lookup logic.

## Acceptance Criteria

1. **Command exists:** `/character` slash command registered on bot
2. **Character lookup works:** Command finds player character by Discord username
3. **Full embed display:** Shows name, class, race, level, HP, AC
4. **Equipment display:** Lists equipped weapons and armor
5. **Ephemeral response:** Only visible to the player who invoked it
6. **Error handling:** Graceful messages for no session or no character

## Story Context

### Related Stories
- 19-21: Wire `/inventory` command (reference pattern)
- 19-23: SlashCommandRouter instantiation (command routing infrastructure)
- 19-24: Merchant shopping flow (similar embed + item interaction pattern)

### Key Files
- `sidequest/discord/commands/` — Command handler location
- `sidequest/discord/bot.py` — Bot slash command registration (lines 113-179)
- `sidequest/game/character.py` — Character model (name, class, race, level, hp, max_hp, ac, inventory)
- `sidequest/discord/commands/inventory.py` — Reference implementation for similar command

### Architecture Notes
- Character lookup: iterate `state.characters` to match `player_name` with `interaction.user.name`
- Embed styling: use `nextcord.Embed()` with consistent color (0x3498DB = blue)
- Inventory access: `character.inventory` has `items_by_category()`, `items`, `unstructured`, `gold`
- State access: `self.orchestrator.state` in bot closure

## Workflow Tracking
**Workflow:** tdd
**Phase:** spec-check
**Phase Started:** 2026-03-19T15:40:30Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-19T16:45:00Z | 2026-03-19T15:31:52Z | -4388s |
| red | 2026-03-19T15:31:52Z | 2026-03-19T15:35:26Z | 3m 34s |
| green | 2026-03-19T15:35:26Z | 2026-03-19T15:40:30Z | 5m 4s |
| spec-check | 2026-03-19T15:40:30Z | - | - |

## Delivery Findings

No upstream findings discovered during setup phase.

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

### TEA (test design)
- No upstream findings during test design.

### Dev (implementation)
- No upstream findings during implementation.

## TEA Assessment

**Tests Required:** Yes
**Reason:** New /character slash command needs full test coverage

**Test Files:**
- `tests/discord/test_character_command.py` - Full character sheet embed tests

**Tests Written:** 26 tests covering 8 ACs
**Status:** RED (failing - ready for Dev)

| AC | Tests | Count |
|----|-------|-------|
| AC1: Command exists | importable, exports, bot registration | 3 |
| AC2: Character lookup | by player name, multi-player | 2 |
| AC3: Identity display | name, class, race, level | 4 |
| AC4: Stats display | HP current/max, HP field, AC, AC field | 4 |
| AC5: Equipment | weapon, armor, both, equipment field | 4 |
| AC6: Abilities | statuses shown, empty omitted | 2 |
| AC7: Edge cases | no character, no state, ephemeral errors | 4 |
| AC8: Ephemeral | response is ephemeral | 1 |
| Integration | full embed, consistent color | 2 |

### Rule Coverage

| Rule | Test(s) | Status |
|------|---------|--------|
| #3 type annotations | N/A — test file only, boundary annotations checked at review | exempt |
| #6 test quality | Self-check: all 26 tests have meaningful assertions, no vacuous checks | pass |
| #9 async/await | All async tests use pytest.mark.asyncio + await | pass |
| #10 import hygiene | All imports explicit, no star imports | pass |

**Rules checked:** 4 of 13 applicable (remaining rules apply to implementation, not test code)
**Self-check:** 0 vacuous tests found

**Handoff:** To Dev (Bicycle Repair Man) for implementation

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/discord/commands/character.py` - New character_command handler
- `sidequest/discord/commands/__init__.py` - Export character_command
- `sidequest/discord/bot.py` - Register /character slash command

**Tests:** 26/26 passing (GREEN)
**Branch:** feat/19-25-port-character-sheet-discord (pushed)

**Handoff:** To next phase (verify or review)

## Sm Assessment

2-point story. /character command showing full stats as Discord embed. Follows /inventory pattern.

## Design Deviations

No deviations from spec at setup time.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

### TEA (test design)
- **Abilities mapped to statuses field**
  - Spec source: session 19-25, AC description "Stats and abilities (if available)"
  - Spec text: "Embed shows abilities/skills if any"
  - Implementation: Tests use `character.statuses` list as the abilities data source since Character model has no dedicated abilities/skills field
  - Rationale: `statuses` is the closest existing field; avoids model changes for a display-only feature
  - Severity: minor
  - Forward impact: none — if a dedicated abilities field is added later, tests can be updated

### Dev (implementation)
- No deviations from spec.