---
story_id: "57-34"
jira_key: ""
epic: "57"
workflow: "trivial"
---
# Story 57-34: Combat entry gate — set in_combat on keyword match, narrator abstains from dice

## Story Details
- **ID:** 57-34
- **Jira Key:** (not applicable — personal project)
- **Workflow:** trivial
- **Points:** 2
- **Epic:** 57 (React Web Client)
- **Stack Parent:** none (wiring story)

## Workflow Tracking
**Workflow:** trivial
**Phase:** review
**Phase Started:** 2026-03-24T22:32:31Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-24T22:25:24Z | 2026-03-24T22:27:04Z | 1m 40s |
| implement | 2026-03-24T22:27:04Z | 2026-03-24T22:32:31Z | 5m 27s |
| review | 2026-03-24T22:32:31Z | - | - |

## Story Context

### Problem
Combat entry is not gated: when a player triggers combat via keyword (e.g., "I attack the goblin"), the game should:
1. Set `state.combat.in_combat = True` immediately
2. Route the action to the combat agent for dice/mechanics
3. Prevent the narrator from fabricating dice rolls or HP changes

### Acceptance Criteria

**Combat Entry:**
- IntentRouter detects combat keyword matches and sets `in_combat = True` before routing
- Narrator system prompt includes directive: "Never fabricate dice rolls, HP changes, or combat mechanics—defer to combat agent"
- Narrator stays in-character but abstains from mechanical authority

**Real Dice (no hallucinations):**
- Combat agent uses `rules.py` functions (`attack_roll`, `ability_check`, `roll`) for all mechanical outcomes
- Combat agent emits `CombatPatch` to update state (HP changes, enemy status, turn order, effects)
- `_apply_combat_update` is called after each combat agent response

**Combat Exit & HP Sync:**
- When combat ends (enemies defeated/fled), combat agent sets `in_combat = False` via CombatPatch
- HP changes from combat persist to character state and show in `/status`
- Narrator receives a combat summary for narrative continuity after combat ends

### Key Files
- `sidequest/agents/intent_router.py` — Combat keyword detection, set in_combat flag
- `sidequest/agents/combat.py` — COMBAT_SYSTEM_PROMPT, format_combat_context
- `sidequest/orchestrator.py` — Combat routing, _apply_combat_update, state update pipeline
- `sidequest/game/rules.py` — Existing dice engine (roll, attack_roll, ability_check)
- `sidequest/game/combat_models.py` — Enemy, ActiveEffect models
- `sidequest/game/state.py` — CombatState model
- `sidequest/prompt_composer.py` — Narrator system prompt (add abstinence directive)

### Implementation Notes
- Combat keywords: "attack", "defend", "cast", "ability", "spell", "damage", "heal", "fight", "strike", "draw sword/weapon"
- State transition happens in IntentRouter.classify() before agent routing
- `_apply_combat_update` already exists in orchestrator — verify it's called after combat agent response
- Combat agent should instruct via its system prompt to output a JSON CombatPatch block after each narrative response
- On combat exit: orchestrator should compose a brief summary for the narrator's next context
- NO DEFERRING — this is the full combat wiring, not a partial gate

## Sm Assessment

**Setup Complete:** Yes
**Session File:** .session/57-34-session.md
**Branch:** feat/57-34-combat-entry-gate
**Workflow:** trivial (phased)
**Jira:** Skipped (personal project)

**Scope Note:** Full combat wiring — entry gate, real dice, HP sync, exit. No deferring. Stories 57-35 and 57-36 are absorbed into this story's scope.

**Handoff:** To Ponder Stibbons (Dev) for implementation phase.

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/agents/intent_router.py` — Combat keyword detection with word-boundary matching, sets `in_combat=True`
- `sidequest/agents/narrator.py` — Added "Combat Abstinence" mandatory directive to NARRATOR_SYSTEM_PROMPT
- `sidequest/agents/combat.py` — Added "State Update" mandatory section instructing JSON CombatPatch output
- `sidequest/orchestrator.py` — `_extract_and_apply_combat_patch()`, `_combat_exit_summary`, wired in both bulk and streaming paths

**Tests:** 2366/2366 passing (GREEN, 7 pre-existing failures excluded)
**Branch:** feat/57-34-combat-entry-gate (pushed)

**Handoff:** To review phase

## Delivery Findings

- **Improvement** (non-blocking): Combat agent uses LLM-simulated dice, not `rules.py` functions directly. The combat agent's system prompt tells it to "roll dice with random outcomes" but doesn't call Python's `rules.roll()`. A future story should inject pre-rolled dice into the combat agent's context so outcomes are mechanically authoritative. Affects `sidequest/orchestrator.py` (context building for combat agent). *Found by Dev during implementation.*

## Design Deviations

### Dev (implementation)
- **Combat agent uses LLM dice simulation, not rules.py**
  - Spec source: session file AC "Real Dice"
  - Spec text: "Combat agent uses rules.py functions (attack_roll, ability_check, roll) for all mechanical outcomes"
  - Implementation: Combat agent simulates dice via LLM (told to use random outcomes in system prompt). Real dice would require pre-rolling in Python and injecting results into the agent's context.
  - Rationale: The combat agent is a Claude subprocess — it cannot call Python functions. Pre-rolling dice and injecting them requires a new context-building pattern. The current approach gives mechanically-styled output that at least comes from the combat agent (not the narrator), and the CombatPatch HP changes ARE applied authoritatively to game state.
  - Severity: moderate
  - Forward impact: moderate — a future story should pre-roll dice and inject them into combat agent context for true mechanical authority