---
story_id: "4-10"
jira_key: ""
epic: "4"
workflow: "tdd"
---
# Story 4-10: Combat Mode — Contextual Action Bar and Initiative Tracker

## Story Details
- **ID:** 4-10
- **Title:** Combat Mode — Contextual Action Bar and Initiative Tracker
- **Points:** 5
- **Workflow:** tdd
- **Priority:** p1
- **Repos:** sidequest
- **Stack Parent:** none

## Description

When combat is active, the Textual UI switches to display:
1. **Contextual Action Bar** — Dynamic buttons/slash commands based on available combat actions (attack, defend, cast spell, use item, flee, etc.) from the combat agent
2. **Turn Order Display** — Initiative tracker showing turn sequence, current combatant, and remaining turns
3. **Combat-Specific Narrative Formatting** — Distinct styling for combat events, hit/miss/crit indicators, damage numbers
4. **Integration with Combat Agent** — Wire CombatAgent state into the narrative and UI panels

This story builds on the orchestrator integration (4-5) and party status panel (4-3) that already handle real-time GameState updates.

## Acceptance Criteria

- [ ] Contextual action bar appears when `game_state.combat.in_combat == true`
- [ ] Action bar displays dynamic commands from `game_state.combat.available_actions`
- [ ] Initiative tracker shows turn order from `game_state.combat.turn_order` and highlights current combatant
- [ ] Combat events are styled distinctly in narrative panel (colors, emojis, formatting)
- [ ] Damage/healing numbers display with appropriate formatting (green/red)
- [ ] Crit/miss/dodge indicators shown prominently
- [ ] Action bar disappears when combat ends (`in_combat == false`)
- [ ] All new UI components have Textual Pilot tests
- [ ] Combat agent's action validation integrates seamlessly with UI command handling

## Dependencies

**Builds on:**
- 4-1: Textual App Skeleton (CSS layout foundation)
- 4-5: Orchestrator Integration (game loop wiring)
- 4-3: Party Status Panel (LiveUpdate pattern for GameState)
- 4-2: Narrative Panel (RichLog for combat event formatting)

**Requires:**
- sidequest/agents/combat.py (already implemented)
- GameState.combat model (turn_order, available_actions, in_combat state)

## Workflow Tracking

**Workflow:** tdd
**Phase:** setup
**Phase Started:** 2026-03-15T20:18:10Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-15T20:18:10Z | - | - |

## Delivery Findings

No upstream findings at setup.

## Design Deviations

None at setup.

## Technical Notes

**Contextual Action Bar Implementation:**
- Use Textual's `ComposeResult` to conditionally render action buttons based on `game_state.combat.available_actions`
- Each action maps to a slash command: `/attack`, `/defend`, `/cast`, `/use`, `/flee`
- Validate action availability in orchestrator before passing to UI
- Update action bar reactively when available_actions changes

**Turn Order Display:**
- Create a new widget extending `Static` for turn order visualization
- Parse `game_state.combat.turn_order` (list of actor IDs)
- Current combatant = turn_order[0]; highlight with color + border
- Show remaining turns until next player action (if applicable)

**Combat Event Styling:**
- Use RichLog markup for damage: `[red bold]-12 HP[/red bold]`
- Healing: `[green bold]+8 HP[/green bold]`
- Crit hits: `[yellow]*** CRITICAL HIT ***[/yellow]`
- Misses: `[dim]Miss[/dim]`
- Dodge/evade: `[cyan]Dodged![/cyan]`

**Testing Strategy:**
- Unit tests for action bar state machine (show/hide based on in_combat)
- Integration tests for turn order parsing and rendering
- Textual Pilot tests for UI interactions (click action buttons, verify command sent)
- Mock combat agent for deterministic test scenarios

## Session Notes

Feature branch: `feat/4-10-combat-mode-action-bar`
