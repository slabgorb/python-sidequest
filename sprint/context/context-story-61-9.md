---
parent: context-epic-61.md
workflow: tdd
---

# Story 61-9: Wire scene directive into orchestrator turn loop

## Business Context

Stories 61-1 (scene directive formatter), 61-3 (engagement multiplier), and 61-5 (faction agendas in directive) create the individual components. This story wires them together end-to-end: the orchestrator computes the engagement multiplier, passes it to the trope tick, calls `format_scene_directive()` with all inputs, and ensures the narrator receives the complete directive every turn.

This is the integration story — it makes everything actually work in a live game.

## Technical Guardrails

- **Key files to modify:**
  - `sidequest/orchestrator.py` — modify `handle_player_input()` (and the streaming variant if it exists) to:
    1. Compute engagement multiplier via `compute_engagement_multiplier(state)`
    2. Pass multiplier to `tick_passive_progression()`
    3. Check for newly fired escalation beats via `check_escalation_beats()`
    4. Pass engagement multiplier and faction agendas to prompt builder
  - `sidequest/prompt_builder.py` — ensure `_build_narrator_context()` receives engagement multiplier and faction agendas, calls `format_scene_directive()` with all inputs

- **Integration points:**
  - `Orchestrator.handle_player_input()` → compute multiplier → `state.tick_passive_progression(multiplier)` → `state.check_escalation_beats(trope_defs)` → `PromptBuilder._build_narrator_context()`
  - `PromptBuilder._build_narrator_context()` → `format_scene_directive(state, trope_defs, faction_agendas, engagement_multiplier)` → insert in zone ordering

- **Faction agendas source:** `genre_pack.worlds[current_world].factions[*].agendas` (or however faction agendas are accessible from the genre pack after 61-4)

- **Do NOT touch:**
  - Individual component implementations (61-1, 61-3, 61-4, 61-5)
  - Combat or chase agent integration
  - TUI path (only server/multiplayer path)

## Scope Boundaries

**In scope:**
- Orchestrator integration of engagement multiplier
- Prompt builder integration of scene directive
- End-to-end test: turn with low engagement produces scene directive, turn with high engagement does not
- Faction agenda retrieval from genre pack

**Out of scope:**
- Component implementations (separate stories)
- Combat mode integration (scene directive pauses during combat)

## Acceptance Criteria

- [ ] Orchestrator computes engagement multiplier each turn
- [ ] Multiplier passed to `tick_passive_progression()`
- [ ] Escalation beats checked and available to scene directive
- [ ] Faction agendas retrieved from genre pack
- [ ] `format_scene_directive()` called with all inputs in prompt builder
- [ ] Scene directive appears in narrator prompt at correct zone position
- [ ] End-to-end: low-engagement state produces directive; high-engagement state produces minimal/no directive
