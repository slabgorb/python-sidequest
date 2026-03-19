---
story_id: "19-21"
jira_key: "none"
epic: "19"
workflow: "tdd"
---

# Story 19-21: Wire /inventory Discord command — show character items, equipment, and currency inline

## Story Details

- **ID:** 19-21
- **Jira Key:** none (no Jira tracking)
- **Epic:** 19 (Integration Wiring Catch-Up)
- **Workflow:** tdd
- **Title:** Wire /inventory Discord command — show character items, equipment, and currency inline
- **Points:** 2
- **Priority:** p1
- **Stack Parent:** none

## Story Description

Add a new Discord slash command `/inventory` that displays a player's current character inventory. The command should show:

- **Items** in inventory (name, quantity, weight)
- **Equipment** currently equipped (armor, weapon, etc.)
- **Currency** (gold, silver, copper, etc.)

Present this information in a rich Discord embed format for easy readability. The inventory system and character model are already implemented — this story is about wiring the data to a new Discord slash command handler.

## Acceptance Criteria

1. `/inventory` slash command is registered on the Discord bot
2. Command handler retrieves the player's active character from session state
3. Handler extracts inventory, equipment, and currency from the character
4. Response is formatted as a Discord embed with:
   - Character name as title
   - Equipment section (currently equipped items)
   - Inventory section (carried items with quantities)
   - Currency totals (gold, silver, copper)
5. Command handles edge cases: no active character, empty inventory, unequipped slots
6. All test coverage for command handler exists before implementation
7. Integration test verifies embed structure and content

## Technical Context

**Built Components:**
- `sidequest/game/character.py` — Character model with inventory field
- `sidequest/game/inventory_rules.py` — Inventory philosophy and validation
- `genre_packs/low_fantasy/inventory.yaml` — Genre-specific inventory config
- `sidequest/discord/commands/` — Existing slash commands (start, save, map)

**Data Model:**
```python
Character:
  inventory: Inventory  # Contains items, equipment, currency

Inventory:
  items: List[Item]     # Carried items
  equipment: Dict[str, Item]  # Equipped by slot
  currency: Dict[str, int]    # { "gold": N, "silver": N, ... }
```

**Related Code:**
- `sidequest/discord/bot.py` — Bot initialization, command registration
- `sidequest/slash_commands/router.py` — SlashCommandRouter for intent routing
- `sidequest/game/state.py` — GameState with active character access

## Implementation Path

1. **RED (TEA):** Write tests for inventory command handler
   - Test: command exists and is registered
   - Test: handler retrieves active character
   - Test: handler extracts inventory data correctly
   - Test: embed response structure is valid
   - Test: edge cases (no character, empty inventory)

2. **GREEN (Dev):** Implement inventory command handler
   - Create `sidequest/discord/commands/inventory.py`
   - Implement handler function with inventory extraction logic
   - Format response as Discord embed
   - Register command in `discord/commands/__init__.py`
   - Verify bot loads command on startup

3. **SPEC-CHECK (Architect):** Verify spec adherence
   - Check embed structure matches Discord embed standard
   - Verify all inventory types (items, equipment, currency) are shown
   - Confirm edge case handling is complete

4. **VERIFY (TEA):** Quality checks
   - Lint and typecheck pass
   - All tests pass
   - Code follows project patterns

5. **REVIEW (Reviewer):** Code review
   - Feedback on structure, naming, integration
   - Verify against acceptance criteria

## Workflow Tracking

**Workflow:** tdd
**Phase:** red
**Phase Started:** 2026-03-19T11:26:34Z 07:25:33

### Phase History

| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-19 07:25:33 | 2026-03-19T11:26:34Z | 4h 1m |
| red | 2026-03-19T11:26:34Z | - | - |

## Delivery Findings

No upstream findings.

## Sm Assessment

Story 19-21 ready. Wires existing inventory model to Discord slash command. Straightforward integration.

## Design Deviations

No design deviations yet.