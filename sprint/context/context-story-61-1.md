---
parent: context-epic-61.md
workflow: tdd
---

# Story 61-1: Scene directive formatter — format_scene_directive() for narrator prompt

## Business Context

The narrator receives trope context (active tropes, tension levels, narrative hints) as optional guidance via `format_trope_context()`. It treats this as flavor it may reference — not as events happening in the world. The result: the world has rich storylines progressing in the background, but the player never sees them unless they stumble into a trigger.

The scene directive changes this. It's a new narrator prompt block that says: "these things are happening *right now*. You MUST weave at least one into your response." This single change transforms passive context into active narration.

## Technical Guardrails

- **Key files to modify:**
  - `sidequest/agents/narrator.py` — add `format_scene_directive(game_state, trope_defs, cartography)` function that composes the directive from fired escalation beats, active trope narrative hints, and active_stakes
  - `sidequest/prompt_builder.py` — call `format_scene_directive()` in `_build_narrator_context()`, insert as a new zone after active character block, before world state block

- **Scene directive format:**
  ```
  <!-- SCENE DIRECTIVE — Things happening in the world right now -->
  The following events are ACTIVE in this scene. You MUST weave at least one
  into your response. These are not optional flavor — they are things the
  character witnesses, hears, or is affected by.

  ESCALATION: [trope name] ([progression]) — [beat event text]

  AMBIENT: [narrative hints at current progression level]
  - [hint 1]
  - [hint 2]

  STAKES: [active_stakes from game state]
  <!-- END SCENE DIRECTIVE -->
  ```

- **Data sources (all existing):**
  - `GameState.check_escalation_beats(trope_defs)` — returns newly fired beats (already exists, returns `list[tuple]`)
  - `TropeDefinition.narrative_hints` — already defined per trope in YAML
  - `GameState.active_stakes` — already maintained by world_state agent
  - `GameState.get_active_tropes()` — returns non-resolved tropes

- **Do NOT touch:**
  - `format_trope_context()` — keep it as-is for backward compatibility. Scene directive is a parallel path, not a replacement.
  - `NARRATOR_SYSTEM_PROMPT` — that's story 61-2
  - World state agent — it already fires escalation beats correctly

- **Empty directive:** When no escalation beats have fired AND no active tropes have narrative hints AND no active_stakes, return empty string. The narrator operates normally without a directive.

## Scope Boundaries

**In scope:**
- `format_scene_directive()` function in narrator.py
- Integration into `_build_narrator_context()` zone ordering
- Tests: directive contains fired beats, directive contains narrative hints, empty when no events, zone ordering in prompt

**Out of scope:**
- Narrator prompt instruction changes (61-2)
- Faction agendas in directive (61-5, depends on 61-4)
- Engagement multiplier (61-3)

## Acceptance Criteria

- [ ] `format_scene_directive()` returns a formatted block when escalation beats have fired
- [ ] Directive includes narrative hints from active tropes at current progression level
- [ ] Directive includes active_stakes when present in game state
- [ ] Returns empty string when no events are active
- [ ] Integrated into prompt builder zone ordering (after active character, before world state)
- [ ] Existing `format_trope_context()` unchanged and still present in prompt
