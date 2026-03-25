---
parent: context-epic-62.md
workflow: tdd
---

# Story 62-9: Wire ability perception end-to-end — orchestrator to narrator response

## Business Context

Stories 62-1 (AbilityDefinition model), 62-2 (ability perception format), 62-5 (KnownFact model), and 62-6 (known facts in prompt) create the individual components. This story wires them end-to-end: the orchestrator ensures rich ability data flows from the genre pack through the character model into the narrator prompt, and known facts from the world state agent flow into the character and back into the narrator.

This is the integration story that makes ability-aware narration actually work in a live game.

## Technical Guardrails

- **Key files to modify:**
  - `sidequest/orchestrator.py` — ensure `resolve_abilities()` produces rich AbilityDefinition objects when available; ensure `apply_patch()` processes `character_knowledge` entries
  - `sidequest/prompt_builder.py` — ensure `_build_narrator_context()` calls `format_ability_perception()` instead of the old bare bullet list; ensure known facts are included in character perception block
  - `sidequest/game/state.py` — verify `apply_patch()` handles `character_knowledge` field

- **Integration flow:**
  1. Genre pack loads with rich ability definitions (from 62-1)
  2. `resolve_abilities()` populates `character.known_abilities` with AbilityDefinition objects
  3. `format_ability_perception()` renders them as CHARACTER PERCEPTION block
  4. World state agent returns `character_knowledge` in patches
  5. `apply_patch()` appends KnownFact entries to character
  6. `format_ability_perception()` includes known facts section
  7. Narrator responds with ability-aware narration

- **Backward compatibility:** When genre pack has plain string abilities (no experience/limits), the old bullet list format should still work. Test with both old and new format packs.

- **Do NOT touch:**
  - Individual component implementations (separate stories)
  - Character builder (chargen flow unchanged)
  - Combat agent ability handling

## Scope Boundaries

**In scope:**
- Orchestrator wiring for rich abilities and known facts
- Prompt builder integration
- End-to-end test: character with rich abilities gets CHARACTER PERCEPTION block; character with plain abilities gets bullet list
- Known facts flow from world_state patch to narrator prompt

**Out of scope:**
- Component implementations (separate stories)
- Client-side character sheet (62-10)
- Ability tell detection (62-8, handled by world_state agent prompt)

## Acceptance Criteria

- [ ] Rich AbilityDefinition data flows from genre pack → character → narrator prompt
- [ ] CHARACTER PERCEPTION block appears in narrator prompt for rich abilities
- [ ] Falls back to bullet list for plain string abilities
- [ ] Known facts from world_state patches appear in character's known_facts
- [ ] Known facts appear in narrator prompt character perception section
- [ ] End-to-end test with low_fantasy pack (has progression) and mutant_wasteland (no progression)
