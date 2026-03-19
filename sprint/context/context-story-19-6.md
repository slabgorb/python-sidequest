---
parent: context-epic-19.md
workflow: tdd
---

# Story 19-6: Wire NPC archetype instantiation at session start

## Business Context

When a new game session begins, the world should already be populated with genre-appropriate NPCs drawn from the genre pack's archetype definitions. Currently, archetypes are loaded from `genre_packs/low_fantasy/archetypes.yaml` and parsed into `NpcArchetype` models, but `instantiate_npcs_from_genre_pack()` is never called. The `npc_registry` on `GameState` starts empty, meaning the NPC agent has no characters to voice until the world_state agent happens to inject one via `apply_patch()`. This story connects the existing instantiation code to both session-start paths (CLI and Discord) so players encounter a living world from turn one.

This is a prerequisite for story 19-11 (NPC context routing), which needs populated NPCs in the registry to format context for the NPC agent.

## Technical Guardrails

- **Minimal new code.** The instantiation function (`npc.py:82-84`) and the registry's `add()` method (`npc.py:106-110`) already exist and are tested. The work is calling them at the right points and storing results.
- **No agent or orchestrator changes.** This story touches session setup only, not the game loop.
- **Idempotent on resume.** When loading a saved `GameState` (Discord mode, `main.py:137-139`), NPCs are already serialized in the save file. Do not re-instantiate and duplicate them.
- **Archetype metadata preserved.** After instantiation, store the archetype list on `npc_registry.archetypes` via `load_archetypes()` so downstream code (19-11) can look up archetype definitions.
- **Deterministic in tests.** `NpcArchetype.instantiate()` calls `random.randint` for stat generation. Tests must seed or mock randomness for reproducibility.

## Scope Boundaries

### In scope

- Call `instantiate_npcs_from_genre_pack(genre_pack)` after `GameState` creation in `_async_main()` (CLI path, around line 325).
- Call the same function after fresh `GameState` creation in `run_discord_async()` (Discord path, around line 142). Skip when resuming from saved state.
- Register each instantiated NPC via `state.npc_registry.add(npc)`.
- Store archetypes on the registry via `state.npc_registry.load_archetypes(genre_pack.archetypes)`.
- Log the count of instantiated NPCs at INFO level.
- TDD: tests for both fresh-session and resume-session paths.

### Out of scope

- Changing NPC instantiation logic or archetype schema.
- NPC context routing (that is 19-11).
- Dynamic NPC spawning during gameplay.
- Any orchestrator or agent prompt changes.

## AC Context

**AC-1: Fresh CLI session populates npc_registry from genre pack archetypes.**
After `GameState(characters=characters)` in `_async_main()`, call `instantiate_npcs_from_genre_pack(genre_pack)` and add each NPC to `state.npc_registry`. The low_fantasy pack defines 6 archetypes (Grizzled Veteran, Nervous Fence, Hedge Witch, Traveling Merchant, Zealous Inquisitor, Weary Innkeeper), so the registry should contain 6 NPCs.

**AC-2: Fresh Discord session populates npc_registry from genre pack archetypes.**
Same wiring in `run_discord_async()` when `save_file` does not exist (the `else` branch at line 141-142). The default "Adventurer" character path should also get NPCs.

**AC-3: Resumed session does NOT re-instantiate NPCs.**
When `GameState.load(save_file)` is used (Discord resume path, line 138), the registry already contains serialized NPCs. No instantiation call should occur. Test: save a state with NPCs, load it, verify count unchanged.

**AC-4: Archetypes stored on registry for downstream lookup.**
After instantiation, `state.npc_registry.archetypes` should contain the genre pack's `NpcArchetype` objects. This enables 19-11 to look up archetype metadata when building NPC context.

**AC-5: Each NPC has a unique id, correct role, personality, and stats within archetype ranges.**
Verify that `NpcArchetype.instantiate()` produces NPCs with non-empty `id`, `role` matching the archetype, `personality` derived from `personality_traits`, and `stats` values within the declared `stat_ranges`.

## Assumptions

- `GenrePack.archetypes` is reliably populated by the loader when `archetypes.yaml` exists. The low_fantasy pack has this file with 6 entries.
- `NPCRegistry.add()` raises `ValueError` on duplicate `id`, so each instantiated NPC gets a unique UUID from `NPC.model_post_init()`.
- The `NpcArchetype.instantiate()` method handles inventory conversion — it passes `inventory_hints` as a plain list to `NPC(inventory=...)`, which the `_migrate_inventory` validator converts to an `Inventory` object.
- Saved `GameState` JSON round-trips NPC data correctly (NPCRegistry and its NPCs serialize/deserialize via Pydantic).

## Key Files

| File | Relevance |
|------|-----------|
| `sidequest/main.py` | Both session-start paths: `_async_main()` (line 325) and `run_discord_async()` (line 141-142) |
| `sidequest/agents/npc.py` | `instantiate_npcs_from_genre_pack()` (lines 82-84) — the function to wire |
| `sidequest/genre/models.py` | `NpcArchetype.instantiate()` (lines 122-145) — creates NPC from archetype |
| `sidequest/game/npc.py` | `NPC` model, `NPCRegistry.add()`, `NPCRegistry.load_archetypes()` |
| `sidequest/game/state.py` | `GameState.npc_registry` field (line 57) |
| `genre_packs/low_fantasy/archetypes.yaml` | 6 archetype definitions used by the low_fantasy genre pack |

## Workflow: TDD

1. **Red:** Write tests for fresh CLI instantiation, fresh Discord instantiation, resume-skips-instantiation, archetype storage, and NPC field correctness.
2. **Green:** Add the wiring calls in `main.py` at both session-start points.
3. **Refactor:** Extract a shared helper if the CLI and Discord paths share identical logic.
4. **Review:** Code review before merge.
