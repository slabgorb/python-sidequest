---
parent: context-epic-19.md
workflow: tdd
---

# Story 19-2: Wire format_* context functions into orchestrator

## Business Context

The orchestrator's `_build_agent_context()` is the single point where game state is serialized before being sent to each Claude agent. Right now, the narrator and combat agents receive role-specific formatted context (via `format_character_context` and `format_combat_context`), but the NPC agent falls through to raw `state.to_json()` and the world_state agent already works correctly. The general fallback (`else` branch) also dumps raw JSON. This means the NPC agent receives an unstructured blob instead of the dialogue-optimized format that `format_npc_context()` was designed to produce.

All four `format_*` functions are implemented and individually tested. This story completes the wiring so every agent receives context shaped for its role, reducing token waste and improving response quality.

## Technical Guardrails

- **Touch one method:** All changes are in `Orchestrator._build_agent_context()` (orchestrator.py, lines 613-628). No new classes, no new files.
- **Preserve the contract:** The method must continue to return a string in the format `[GAME STATE]\n{block}\n\n[PLAYER ACTION]\n{input}`. Agents' system prompts already expect this envelope.
- **NPC context is special:** `format_npc_context()` accepts an `NPC | Character` and an optional `game_state` kwarg. The current code passes `char` (the player character) which is wrong -- story 19-11 will fix the NPC identity problem. For this story, the NPC branch should call `format_npc_context()` with whatever data is available, but the primary goal is to stop sending raw JSON. See Scope Boundaries for how to handle the NPC edge case.
- **No signature changes:** `_build_agent_context(self, agent_name: str, player_input: str) -> str` stays as-is. Callers (only `handle_player_input`) must not need changes.
- **Existing tests must pass:** The orchestrator test suite already exercises `handle_player_input` end-to-end. Nothing should regress.

## Scope Boundaries

### In scope

1. Wire `format_npc_context()` into the `agent_name == "npc"` branch, replacing `self.state.to_json()`.
2. Ensure the `else` fallback branch (no matching agent name, or no character available) still produces valid context -- `state.to_json()` is acceptable here as a safety net.
3. Tests: unit tests for `_build_agent_context()` covering all four agent names, plus the fallback case.

### Out of scope (explicitly deferred)

- **NPC identity resolution** (19-11): Determining *which* NPC the player is talking to and passing that NPC object to `format_npc_context()`. For 19-2, passing the player character or falling back to a reasonable default is acceptable -- 19-11 will fix identity routing.
- **Prompt taxonomy / XML rule tags** (19-1): System prompt structure is not touched here.
- **Input sanitization / XML delimiters** (19-19): The `[GAME STATE]` / `[PLAYER ACTION]` envelope is unchanged.
- **Adding new format functions or changing existing ones.**

## AC Context

The story YAML does not list explicit ACs, so these are derived from the description and epic context:

### AC-1: Narrator agent receives `format_character_context()` output
- Already wired (line 618). Verify via test that when `agent_name == "narrator"` and a character exists, the context block contains the character header format (e.g. `## CharName -- Race Class (Level N)`), not raw JSON.

### AC-2: Combat agent receives `format_combat_context()` output
- Already wired (line 620). Verify via test that when `agent_name == "combat"` and a character exists, the context block contains `HP: X/Y | AC: Z` header format, not raw JSON.

### AC-3: NPC agent receives `format_npc_context()` output
- Currently broken -- falls through to `state.to_json()`. Wire `format_npc_context()` into the `agent_name == "npc"` branch.
- `format_npc_context(npc, game_state=state)` accepts an NPC or Character plus optional game_state. For now, pass the player character (same as narrator/combat branches) and `game_state=self.state`. Story 19-11 will fix identity to pass the actual NPC.
- Test: when `agent_name == "npc"`, the returned context must contain structured NPC fields (e.g. `Appearance:`, `Personality:`, `Location:`), not raw JSON.

### AC-4: World State agent receives `format_world_state_context()` output
- Already wired (line 624). Verify via test that when `agent_name == "world_state"`, the context block contains `## World State` and structured fields like `Location:`, `Time:`.

### AC-5: Fallback case produces valid context
- When `agent_name` is unknown or no character exists, `state.to_json()` is used. Verify via test.

### AC-6: All context outputs are wrapped in the standard envelope
- Every return value must match the pattern: `[GAME STATE]\n{block}\n\n[PLAYER ACTION]\n{input}`.

## Assumptions

1. **Player character at index 0:** `self.state.characters[0]` is the active player character. This convention is used throughout the codebase and won't change for single-player.
2. **NPC identity is deferred:** Story 19-2 does not need to resolve which NPC is being addressed. Passing the player character to `format_npc_context()` is a known placeholder. The NPC context will still be better than raw `to_json()` because it surfaces personality, emotional state, and relationships in a structured format the NPC agent's system prompt expects.
3. **`format_npc_context` signature is stable:** `format_npc_context(npc: NPC | Character, *, game_state: GameState | None = None) -> str` -- the keyword-only `game_state` param should be passed when available to include location and time context.
4. **`format_world_state_context` takes `GameState`:** Its signature is `format_world_state_context(state: GameState) -> str`, which matches how it's already called on line 624.
5. **No multi-agent routing yet:** `handle_player_input` sends context to `route.primary_agent` only. The `_build_agent_context` method is called once per turn with a single agent name.
6. **Tests can construct minimal GameState + Character fixtures** without needing a running Claude agent or genre pack.

## Key Source References

| File | What to look at |
|------|-----------------|
| `sidequest/orchestrator.py:613-628` | `_build_agent_context()` -- the method being modified |
| `sidequest/agents/narrator.py:57-91` | `format_character_context(character)` -- already wired |
| `sidequest/agents/combat.py:99-122` | `format_combat_context(character)` -- already wired |
| `sidequest/agents/npc.py:96-135` | `format_npc_context(npc, game_state=None)` -- needs wiring |
| `sidequest/agents/world_state.py:149-217` | `format_world_state_context(state)` -- already wired |
| `sidequest/game/state.py` | `GameState` model, `to_json()`, `characters` list |
| `sidequest/game/character.py` | `Character` model with `narrative_state`, `relationships` |

## Test Strategy

Since this is TDD workflow, write tests first in a new file `tests/test_build_agent_context.py`:

1. **Fixture:** Create a minimal `GameState` with one `Character` (name, race, class, level, HP, AC, personality, backstory, narrative_state).
2. **Test per AC:** One test per agent name verifying the context block contains role-specific markers and does NOT contain raw JSON structure (no `{"location":` etc. for narrator/combat/npc).
3. **Envelope test:** Verify all returns start with `[GAME STATE]\n` and contain `\n\n[PLAYER ACTION]\n`.
4. **Fallback test:** Unknown agent name returns `state.to_json()` wrapped in the envelope.
5. **Empty characters test:** When `state.characters` is empty, all branches fall through to `state.to_json()`.

The implementation change itself is minimal -- roughly 2-3 lines in the NPC branch of `_build_agent_context()`. The value of this story is in the test coverage that locks down the contract for all four agents.
