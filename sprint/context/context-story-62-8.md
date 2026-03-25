---
parent: context-epic-62.md
workflow: trivial
---

# Story 62-8: Ability tell persistence — world_state detects and records player ability rituals

## Business Context

During playtesting, a player crossed their character's eyes to focus telepathy. This in-character ritual became their signature way of using the ability — but the system doesn't remember it. Next session, they'd have to establish it again.

This story teaches the world_state agent to detect when a player establishes a physical tell or personal ritual for using an ability, and record it as a KnownFact with category `ability_tell`. The narrator then references it automatically.

## Technical Guardrails

- **Key file to modify:**
  - `sidequest/agents/world_state.py` — add prompt instruction for detecting ability tells

- **World state agent prompt addition:**
  ```
  [ABILITY TELLS]
  When a player establishes a physical ritual, gesture, or tell for using
  an ability — such as crossing eyes to focus telepathy, humming to amplify
  vibrations, clenching fists to activate strength — record it as character
  knowledge with category "ability_tell":

  {"character_knowledge": [
    {"character": "Kael", "fact": "Crosses eyes to focus telepathy",
     "source": "Self-discovered", "category": "ability_tell"}
  ]}

  Only record genuine player-established rituals, not narrator-invented ones.
  Record each tell once — do not duplicate.
  ```

- **Narrator prompt integration:** `format_ability_perception()` (from 62-2) should include ability tells alongside ability descriptions:
  ```
  ABILITY: Telepathy
  [experience description]
  YOUR TELL: You cross your eyes to focus. It's become instinct.
  ```

  This may require a small addition to `format_ability_perception()` to check for `ability_tell` KnownFacts and include them.

- **Do NOT touch:**
  - KnownFact model (62-5)
  - World state agent core logic

## Scope Boundaries

**In scope:**
- World state agent prompt instruction for ability tells
- Ability tells appear in narrator ability perception block
- Tests: tell recorded as KnownFact, tell appears in narrator prompt

**Out of scope:**
- Automated tell detection (LLM detects naturally via prompt instruction)
- Tell validation against known abilities

## Acceptance Criteria

- [ ] World state agent prompt includes ABILITY TELLS instruction
- [ ] Ability tells recorded as KnownFact with category "ability_tell"
- [ ] Narrator ability perception block includes tells when present
- [ ] Tells formatted as "YOUR TELL: [description]" under the relevant ability
- [ ] Duplicate tells not re-recorded
