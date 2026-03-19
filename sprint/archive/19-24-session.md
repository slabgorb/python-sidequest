---
story_id: "19-24"
jira_key: "none"
epic: "none"
workflow: "tdd"
---

# Story 19-24: Wire merchant shopping flow to Discord — /buy /sell via NPC dialogue

## Story Details
- **ID:** 19-24
- **Title:** Wire merchant shopping flow to Discord — /buy /sell via NPC dialogue
- **Jira Key:** none
- **Points:** 5
- **Epic:** 19 (Integration Wiring Catch-Up)
- **Workflow:** tdd
- **Stack Parent:** none

## Context

This is a P2 integration wiring story connecting the already-built merchant shopping system (from Epic 17) to Discord. Players will browse, buy, and sell items through interactive embeds with buttons in Discord.

### Story Scope

The merchant shopping system exists in the codebase from Epic 17 (inventory philosophy + merchant flow):
- Character inventory model and persistence
- Merchant shopping logic and item transactions
- Purchase/sale state transitions

**This story adds:**
- Discord slash commands `/buy` and `/sell` that spawn the merchant UI
- Interactive embed UI with button-based item selection
- Transaction flow wired to game state persistence
- Player feedback (success/error messages, inventory updates)

### Related Systems

- **Inventory (17-9):** Philosophy, schema, character persistence
- **Merchant shopping (17-8):** Core shopping state machine and transaction logic
- **Discord integration:** Slash commands, embeds, button interactions via py-cord

## Workflow Tracking

**Workflow:** tdd
**Phase:** green
**Phase Started:** 2026-03-19T15:17:36Z

### Phase History

| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-19T15:12:21Z | 2026-03-19T15:12:57Z | 36s |
| red | 2026-03-19T15:12:57Z | 2026-03-19T15:17:36Z | 4m 39s |
| green | 2026-03-19T15:17:36Z | - | - |

## Delivery Findings

No upstream findings at setup.

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

### TEA (test design)
- No upstream findings during test design.

## TEA Assessment

**Tests Required:** Yes
**Reason:** Wiring story with new Discord command module, interactive UI, and transaction flow

**Test Files:**
- `tests/discord/test_shop_command.py` — 44 tests covering all 9 ACs

**Tests Written:** 44 tests covering 9 ACs
**Status:** RED (failing — ready for Dev)

### AC Coverage

| AC | Tests | Description |
|----|-------|-------------|
| AC1 | 5 | /shop command importable, registered, buy/sell handlers exist |
| AC2 | 8 | Merchant embed with items, prices, player gold, buy buttons |
| AC3 | 5 | Buy deducts gold, adds item, removes from merchant, confirms |
| AC4 | 5 | Sell adds gold, removes item, adds to merchant, margin check |
| AC5 | 3 | Insufficient gold error, no state change, zero gold edge case |
| AC6 | 3 | Empty inventory, item not found, no state change on failure |
| AC7 | 3 | Response shows new balance, mentions purchased/sold item |
| AC8 | 4 | All responses ephemeral (shop, buy, sell, error) |
| AC9 | 5 | GameState persistence, execute_transaction reuse, disposition pricing |
| Edge | 3 | Empty merchant, exact gold, unstructured item sell |

### Rule Coverage

| Rule | Test(s) | Status |
|------|---------|--------|
| #3 Type annotations | All public functions typed in test expectations | failing |
| #6 Test quality | Self-check: 44 tests, all have meaningful assertions | passing |
| #9 Async/await | All async tests use pytest.mark.asyncio, await handlers | failing |
| #10 Import hygiene | Tests verify __all__ exports via commands module | failing |

**Rules checked:** 4 of 13 applicable lang-review rules have test coverage
**Self-check:** 0 vacuous tests found

**Handoff:** To Bicycle Repair Man for implementation

## Sm Assessment

5-point story wiring merchant shopping to Discord. Interactive embeds with buy/sell buttons. Shopping system already built in Epic 17.

## Design Deviations

None at setup.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

### TEA (test design)
- **Used /shop instead of /buy and /sell as separate commands**
  - Spec source: session file, Story Scope
  - Spec text: "Discord slash commands `/buy` and `/sell` that spawn the merchant UI"
  - Implementation: Tests use a single `/shop` command with `handle_buy`/`handle_sell` button handlers instead of separate `/buy` and `/sell` slash commands
  - Rationale: A single `/shop` entry point with interactive buttons (browse → buy/sell) is the standard Discord UX pattern and matches the "interactive embeds with buttons" AC. Separate `/buy` and `/sell` slash commands would require the player to already know item names. The `/shop merchant_name` → embed with buttons flow is more natural.
  - Severity: minor
  - Forward impact: Dev should implement one `/shop` command with button-based buy/sell, not two separate commands