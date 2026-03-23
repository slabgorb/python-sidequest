# Wiring Audit Report — 2026-03-23

> **Auditor:** Leonard of Quirm
> **Purpose:** Pre-playtest connectivity audit — identify built-but-disconnected systems
> **Scope:** Full codebase, prioritized by recency

---

## Executive Summary

The codebase has **191 Python modules** with a clear architecture. The core narrative loop (narrate → render → display) works end-to-end. However, a recurring pattern emerges: **features are built, tested in isolation, and never wired into the live game loop**. The multiplayer stack is the worst offender — six fully-implemented components sit unreachable behind a single-player server path.

**By the numbers:**
- **30 disconnected components** identified across 7 subsystems
- **4 critical gaps** that will visibly break the playtest experience
- **8 major gaps** that silently degrade quality (missing context, lost data)
- **18 minor gaps** (dead code, orphaned fields, missing validations)

---

## CRITICAL — Will Break Playtest

### C1. Narrative Log Never Written to JSONL (Data Loss)

| | |
|---|---|
| **What** | Two narrative log systems exist and are not synchronized |
| **Where** | `game/state.py:447` writes to `state.narrative_log` (in-memory list) |
| | `game/session.py:30-32` reads from `narrative_log.jsonl` (file on disk) |
| **Impact** | "Previously On" recap is **always empty** on session resume — the JSONL file is never written to during gameplay |
| **Fix** | After each turn in orchestrator, append narrative entries to `narrative_log.jsonl`. Or change recap generation to read from `state.narrative_log` as primary source. |

### C2. Character Creation Never Reaches GameState

| | |
|---|---|
| **What** | `CharacterBuilder.build()` produces `Character` objects but no code path adds them to `GameState.characters` |
| **Where** | `game/character_builder.py` → ??? → `game/state.py` |
| | `server/app.py:217` uses a hardcoded default character, bypassing CharacterBuilder entirely |
| **Impact** | Players go through character creation, but the result may not persist or be usable in-game |
| **Fix** | Wire `CharacterBuilder.build()` result into `GameState.characters.append()` and persist. Add integration test for the full roundtrip. |

### C3. Client UI Views Never Instantiated

| | |
|---|---|
| **What** | `MapView`, `CharacterSheetView`, and `InventoryView` are fully implemented with passing tests but **never created** in the PySide6 client |
| **Where** | `client/views.py` (204 lines, complete implementations) |
| | `client/app.py` (no import, no instantiation, no hotkey, no menu) |
| **Impact** | Players cannot view their character sheet, inventory, or map during gameplay |
| **Fix** | Add keyboard shortcuts (M/C/I) or menu buttons in `client/app.py` to toggle these overlays. Wire MAP_UPDATE, CHARACTER_SHEET, INVENTORY message types in protocol. |

### C4. CharacterBuilder State Not Persisted Mid-Creation

| | |
|---|---|
| **What** | `CharacterBuilder.to_dict()` / `from_dict()` exist but are never called by `SessionManager` |
| **Where** | `game/character_builder.py:477-516` |
| **Impact** | If a session drops during character creation, all progress is lost. No resume possible. |
| **Fix** | Wire `SessionManager` to persist `CharacterBuilder` state at each scene transition. |

---

## MAJOR — Silently Degrades Quality

### M1. Narrator Missing 5 Context Functions

| | |
|---|---|
| **What** | Five narrator context formatters are defined but **never imported by orchestrator** |
| **Where** | All in `agents/narrator.py` |
| **Missing** | `format_trope_context()` — active trope progression |
| | `format_topology_context()` — world map/navigation |
| | `format_ability_failure_instructions()` — how to narrate failures |
| | `format_wish_context()` — active genie wishes |
| | `compose_narrator_prompt()` — full prompt assembly |
| **Impact** | Narrator doesn't know about active tropes, map topology, wishes, or how to narrate ability failures. It operates with incomplete world awareness. |
| **Fix** | Import and call these in `orchestrator._build_agent_context()` for narrator routing. |

### M2. Trope Triggers Never Fire

| | |
|---|---|
| **What** | `evaluate_trope_triggers()` in `agents/world_state.py` is defined but never called in production |
| **Where** | `agents/world_state.py` — only called from tests |
| **Impact** | Trope progression (escalation beats, stage advancement) never activates during gameplay. Tropes are loaded but static. |
| **Fix** | Call `evaluate_trope_triggers()` from `orchestrator._bg_state_update()` after each turn. |

### M3. Narrator Continuity Validator Unused

| | |
|---|---|
| **What** | `NarratorStateValidator` checks narrator output against game state (dead NPCs, wrong locations, inventory inconsistencies) |
| **Where** | `agents/narrator_continuity.py` — never instantiated in production |
| **Impact** | Narrator can reference dead NPCs, wrong locations, or items the player doesn't have with no correction. |
| **Fix** | Instantiate in orchestrator and call after each narration before delivery. |

### M4. Achievements System Wired but Empty

| | |
|---|---|
| **What** | `AchievementTracker` is initialized from `genre_pack.achievements` (orchestrator:543) but no genre pack has `achievements.yaml` |
| **Where** | `genre/models.py:76-86` (model), `genre/loader.py` (no loading code) |
| **Impact** | Achievement system runs but silently tracks zero achievements in every genre. |
| **Fix** | Add `achievements.yaml` to `_FILE_MAP` in loader. Create `achievements.yaml` for at least `low_fantasy`. |

### M5. Voice Assignment Never Called

| | |
|---|---|
| **What** | `voice/assignment.py:assign_voices()` deterministically maps NPCs to Kokoro voices but is never imported |
| **Where** | `voice/assignment.py` — zero imports from any module |
| **Impact** | NPCs may not get assigned distinct voices, falling back to a default or random assignment. |
| **Fix** | Call during NPC initialization in world builder or orchestrator. |

### M6. Intent Routing Config Unpopulatable

| | |
|---|---|
| **What** | `IntentRoutingConfig` model exists, orchestrator reads it (line 480), but no genre pack can populate it |
| **Where** | `genre/models.py:328-333` — no `intent_routing.yaml` in `_FILE_MAP` |
| **Impact** | Every genre uses hardcoded defaults (confidence_threshold=0.4, no overrides). Genre-specific routing tuning is impossible. |
| **Fix** | Add `intent_routing.yaml` to `_FILE_MAP`. Create per-genre routing configs if needed. |

### M7. Voice Presets Bypass Loader

| | |
|---|---|
| **What** | `voice_presets.yaml` is manually loaded in `orchestrator.py:657-670` instead of through `GenrePackLoader` |
| **Where** | Only `low_fantasy` has `voice_presets.yaml`; other genre packs have none |
| **Impact** | Loader abstraction is broken. Other genre packs silently get no voice presets. `_source_dir` attribute is assumed but never formally set by loader. |
| **Fix** | Add `voice_presets` to `_FILE_MAP`. Ensure all packs have voice presets or a graceful default. |

### M8. Genre/World Slug Ignored on Resume

| | |
|---|---|
| **What** | `GameState.genre_slug` and `world_slug` are persisted but `GameServer._init_orchestrator()` loads genre from CLI args, ignoring saved state |
| **Where** | `server/app.py` init vs `game/state.py` save/load |
| **Impact** | If a save file is loaded with a different `--genre` flag, the genre silently mismatches the world state. |
| **Fix** | Validate that loaded state's genre_slug matches the requested genre, or use the saved slug as default. |

---

## MULTIPLAYER — Entire Stack Disconnected

The multiplayer system is the single largest wiring gap. All six components below are **fully implemented and tested** but **unreachable from the server**:

| Component | File | What It Does | Status |
|-----------|------|-------------|--------|
| `MultiplayerSession` | `game/multiplayer_session.py` | Barrier sync, party management | Never instantiated |
| `TurnManager` | `game/turn_manager.py` | 3-phase turn state machine | Never instantiated |
| `TurnReminder` | `game/turn_reminder.py` | 30s idle nudges | Never called |
| `PerceptionRewriter` | `agents/perception_rewriter.py` | Per-player narration filtering | Never called |
| `TurnModeStateMachine` | `server/turn_mode.py` | Free/structured/cinematic modes | Never instantiated |
| `NarrationSegment` | `game/narration_segment.py` | Audience-tagged message routing | Orchestrator returns `str`, not segments |

**Current server behavior:** Each player action is handled independently. Narration streams only to the submitting player. No barrier sync, no broadcast, no perception filtering.

**Note:** Discord transport was fully deleted in commit `dea6e9c` (2026-03-22). The memory note about "Discord multiplayer being wired" is stale.

**Fix:** This is a multi-story epic. The wiring order is:
1. Instantiate `MultiplayerSession` in `GameServer.__init__()`
2. Route `_handle_action()` through `MultiplayerSession.submit_action()`
3. Change orchestrator to return `list[NarrationSegment]` instead of `str`
4. Call `rewrite_for_players()` and broadcast per-player narration
5. Wire `TurnModeStateMachine` with narrator marker extraction
6. Broadcast `TURN_STATUS` messages to all connected clients

---

## MINOR — Dead Code, Orphaned Fields, Missing Validations

| # | Issue | Where | Notes |
|---|-------|-------|-------|
| m1 | `GameState.agent_sessions` field never populated | `game/state.py` | Dead code — remove or implement |
| m2 | `GameState.inventory_philosophy` not applied by CharacterBuilder | `game/state.py` | Only used by WorldBuilder test characters |
| m3 | `GameState.last_saved_at` never read | `game/state.py` | Could drive elapsed-time progression |
| m4 | `pacing_threshold` accessed via `getattr` with fallback | `orchestrator.py:451` | Not in GenrePack model, not in any YAML |
| m5 | `required_voice_models` field never populated | `genre/models.py:914` | Validation runs but always passes (empty list) |
| m6 | `refine_hooks` only loaded from monolith `pack.yaml` | `genre/loader.py:253` | Not in `_FILE_MAP` for split-file packs |
| m7 | `NarrativeHook.mechanical_key` never read after creation | `game/character.py` | Set but unused downstream |
| m8 | `NarrativeHook.source_scene` never referenced downstream | `game/character.py` | Set but unused downstream |
| m9 | `Character.player_name` not validated before persist | `game/character.py` | Could be None, breaking session filtering |
| m10 | `Trope.advance_between_sessions()` never called on load | `game/state.py` | Time-based trope progression is dead |
| m11 | `FOG_OF_WAR` render tier defined, no implementation | `renderer/models.py` | Complete orphan — no backend, no UI |
| m12 | `TEXT_OVERLAY` ephemeral, no re-read mechanism | `renderer/models.py` | Documents vanish if player acts |
| m13 | Discord `__pycache__` remains after deletion | `sidequest/discord/` | Clean up stale bytecode |
| m14 | `game/rules.py` never imported anywhere | `game/rules.py` | Dice roller utility — dead or reference-only |
| m15 | Genre packs inconsistent on optional files | `genre_packs/*/` | `elemental_harmony` missing cartography, history, inventory |
| m16 | Beat filter conservative — no manual render trigger | `renderer/beat_filter.py` | No "draw this scene" player command |
| m17 | Cartography tools standalone, not in game loop | `tools/forge_maps.py` etc. | Maps are pre-gen only, no auto-trigger |
| m18 | Milestone deduplication inconsistent | `game/world_builder.py` vs `state.apply_patch` | Two paths, different dedup logic |

---

## Recommended Fix Priority (for playtest readiness)

### Must-fix before playtest
1. **C1** — Narrative log JSONL sync (recaps will be empty without this)
2. **C2** — Character creation → GameState wiring (characters won't persist)
3. **C3** — Client UI views (players need character sheet + inventory)
4. **M1** — Narrator context functions (narrator quality depends on this)

### Should-fix before playtest
5. **M2** — Trope triggers (tropes are a selling point, currently static)
6. **M3** — Narrator continuity (prevents embarrassing dead-NPC references)
7. **C4** — CharacterBuilder mid-creation persistence (session drop = restart)
8. **M8** — Genre slug validation on resume (prevents silent mismatch)

### Fix when multiplayer is needed
9. **Multiplayer stack** — All six components in order listed above

### Fix when convenient
10. **M4–M7** — Genre loader gaps (achievements, voice presets, intent routing)
11. **m1–m18** — Minor cleanup and dead code removal

---

## Stale Memory Notes

The following memory entries should be updated:

| Memory | Current Claim | Reality |
|--------|--------------|---------|
| `project_multiplayer_status.md` | "Discord multiplayer is built and wired" | Discord deleted 2026-03-22. Multiplayer components built but not wired into server. |

---

*"You see, the fascinating thing about a mechanism is that every gear must connect to another gear, or else it's merely a very pretty ornament collecting dust. I once built twelve components for a device I called the Going-Under-The-Water-Safely-Device and forgot to connect the breathing tube. The test was... memorable."*

— Leonard of Quirm
