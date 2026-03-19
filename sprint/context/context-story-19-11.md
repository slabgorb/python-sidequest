---
parent: context-epic-19.md
workflow: tdd
---

# Story 19-11: Fix NPC Agent Context Routing

## Business Context

When a player speaks to an NPC, the orchestrator routes the input to the NPC agent. The NPC agent's system prompt expects a `[NPC CONTEXT]` block with the specific NPC's personality, backstory, relationships, and stats — this is what makes dialogue feel alive and distinct per character. Today, `_build_agent_context("npc")` falls through to `state.to_json()`, dumping the entire game state as raw JSON instead of the focused, formatted NPC context that `format_npc_context()` was built to produce. The NPC agent gets no structured NPC identity, so every NPC sounds the same and has no memory of who they are.

This story fixes the routing so the correct NPC data reaches the NPC agent, enabling personality-driven dialogue as designed.

## Technical Guardrails

- **TDD workflow.** Write failing tests first, then implement.
- **No new agent calls on the critical path.** NPC identification must not add an LLM round-trip. Use heuristic matching (name mention in player input vs. `npc_registry` names, or most-recently-interacted NPC) with LLM-based extraction deferred to a future story.
- **`format_npc_context()` signature is stable.** It accepts `NPC | Character` and optional `game_state`. Do not change the signature — only call it correctly.
- **`IntentRoute` model is frozen for this story.** Do not add fields to IntentRoute. If NPC identification metadata is needed, pass it through a separate mechanism (e.g., a helper function or orchestrator state).
- **Fallback is mandatory.** If no NPC can be identified from player input, fall back to `state.to_json()` (current behavior) so the agent still functions.

## Scope Boundaries

### In Scope

- Add an NPC identification helper that matches player input against `state.npc_registry` NPC names
- Update `_build_agent_context("npc")` to call `format_npc_context(npc, game_state=self.state)` when an NPC is identified
- Include player character context alongside NPC context (the NPC agent prompt says "Read each character's backstory and personality")
- Fall back to `state.to_json()` when no NPC can be matched
- Tests for: NPC matched by name, NPC matched case-insensitively, no match fallback, multiple NPCs in registry

### Out of Scope

- LLM-based NPC identification (future story)
- Changes to IntentRoute or IntentRouter
- Adding NPC tracking/memory across turns (conversation history)
- Changes to `format_npc_context()` itself
- NPC instantiation from genre packs (that is 19-6)

## AC Context

### AC1: NPC agent receives formatted NPC context when NPC is identifiable

When `_build_agent_context("npc")` is called and the player input mentions an NPC name that exists in `state.npc_registry`, the context string must include the output of `format_npc_context(matched_npc, game_state=self.state)` in an `[NPC CONTEXT]` block, matching the format the NPC agent system prompt expects:

```
[GAME STATE]
{formatted context}

[NPC CONTEXT]
{format_npc_context output}

[PLAYER ACTION]
{player input}
```

**Key source:** `sidequest/agents/npc.py:56-67` defines the expected message format with `[NPC CONTEXT]` block.

### AC2: Fallback to full state JSON when no NPC is identifiable

When no NPC name is found in the player input, `_build_agent_context("npc")` must fall back to `state.to_json()` as the `[GAME STATE]` block with no `[NPC CONTEXT]` block. This preserves current behavior and prevents breakage.

### AC3: NPC name matching is case-insensitive and substring-aware

Player input like "talk to the barkeep" should match an NPC named "Barkeep Hilda" or "The Barkeep". Matching should check if any NPC name (case-insensitive) appears as a substring in the player input, or if any word in the player input matches an NPC name.

### AC4: Player character context is included for character-aware dialogue

The NPC agent prompt instructs it to consider the player character's backstory and personality. When an NPC is matched, include `format_character_context(char)` in the `[GAME STATE]` block so the NPC agent has both sides of the interaction.

## Key Files

| File | What to Touch | Lines |
|------|---------------|-------|
| `sidequest/orchestrator.py` | `_build_agent_context()` — NPC case | 613-628 |
| `sidequest/agents/npc.py` | `format_npc_context()` — call target (read-only) | 96-135 |
| `sidequest/agents/intent_router.py` | `IntentRoute` model — read-only reference | 41-69 |
| `sidequest/game/state.py` | `GameState.npc_registry` — NPC lookup source | 57 |
| `sidequest/game/npc.py` | `NPCRegistry`, `NPC` model — lookup methods | 99-174 |

## Assumptions

1. **19-6 (NPC instantiation) is a soft dependency.** The fix works with any NPCs in the registry, whether instantiated from genre packs or added via `apply_patch()`. If the registry is empty, the fallback path handles it. However, for the feature to be useful in practice, 19-6 should land first or concurrently.
2. **19-2 (format context wiring) may overlap.** Story 19-2 wires all four `format_*_context()` functions into the orchestrator. This story specifically fixes the NPC case with NPC identification logic that 19-2 does not cover. If 19-2 lands first, the NPC branch in `_build_agent_context` will already call `format_npc_context` but without proper NPC resolution — this story adds the resolution logic.
3. **NPCRegistry has no `find_by_name()` method.** The registry has `get(id)`, `find_by_role(role)`, and iteration. NPC name matching will need to iterate `npc_registry.npcs` and compare names. Consider adding a `find_by_name()` convenience method to `NPCRegistry` if it simplifies the orchestrator code — keep it minimal.
4. **Single-NPC matching is sufficient for MVP.** If player input mentions multiple NPCs, matching the first one found is acceptable. Multi-NPC scenes are a future concern.

## Dependencies

- **19-6 (NPC archetype instantiation):** Populates `npc_registry` at session start. Without it, the registry may be empty in fresh sessions, making this fix a no-op until NPCs arrive via `apply_patch()`.
- **19-2 (format context wiring):** Wires all four format functions. This story refines the NPC-specific case with identification logic. Coordinate to avoid merge conflicts in `_build_agent_context()`.
