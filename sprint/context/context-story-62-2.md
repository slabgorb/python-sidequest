---
parent: context-epic-62.md
workflow: tdd
---

# Story 62-2: Ability perception narrator format — format_ability_perception() replaces bare bullet list

## Business Context

The narrator currently receives abilities as a bare bullet list:
```
### Abilities
- Shield Bash
- Riposte
```

This tells the narrator *what* abilities exist but nothing about how they work, what they feel like, or how they shape the character's perception of the world. The player with telepathy had to cross their character's eyes to trick the narrator into describing the ability. This story replaces the bare list with a perception-oriented format that treats abilities as sensory lenses.

## Technical Guardrails

- **Key files to modify:**
  - `sidequest/agents/narrator.py` — add `format_ability_perception(character)` function; modify `format_character_context()` to use it instead of the current bare bullet list
  - `sidequest/prompt_builder.py` — ensure the new format is included in `_build_narrator_context()`

- **New narrator format:**
  ```
  ### Character Perception (ability-driven)
  This character has abilities that shape how they perceive the world.
  When the scene contains elements that interact with these abilities,
  describe what the CHARACTER senses — not what a generic observer would see.

  ABILITY: Root Bond
  The character feels root networks the way you feel heat — proximity,
  intensity, direction. When roots are near, their skin prickles.
  LIMITS: Overwhelming networks become noise. Pushing through causes
  nosebleeds and migraine.

  ABILITY: Scrap Sense
  Metallic taste at the back of the tongue near pre-war tech.
  LIMITS: Range about 30 feet. Radiation creates false positives.
  ```

- **Narrator instruction addition** (append to `NARRATOR_SYSTEM_PROMPT`):
  ```
  [CHARACTER PERCEPTION]
  When a CHARACTER PERCEPTION block is present, the character's abilities
  shape what they notice. A root-bonder near roots FEELS them without trying.
  These are involuntary perceptions — the character doesn't activate them.

  Describe these perceptions naturally. The character doesn't think "my Root
  Bond ability is detecting roots." They think "my skin is prickling again."
  ```

- **Fallback:** When abilities have no experience/limits (plain strings from old format), fall back to the current bullet list. Don't break existing genre packs.

- **Do NOT touch:**
  - `format_ability_failure_instructions()` — keep it, it handles a different case (failed attempts)
  - AbilityDefinition model (62-1)
  - Known facts integration (62-6)

## Scope Boundaries

**In scope:**
- `format_ability_perception()` function
- Narrator system prompt CHARACTER PERCEPTION instruction
- Integration into `format_character_context()` replacing bare bullet list
- Fallback to bullet list for plain-string abilities
- Tests: rich format output, fallback for plain strings, perception instruction in prompt

**Out of scope:**
- AbilityDefinition model (62-1, dependency)
- Genre pack content (62-3, 62-4)
- Known facts in prompt (62-6)
- Ability tells (62-8)

## Acceptance Criteria

- [ ] `format_ability_perception()` produces CHARACTER PERCEPTION block for rich abilities
- [ ] Falls back to bullet list for plain-string abilities
- [ ] Narrator system prompt includes CHARACTER PERCEPTION instruction
- [ ] Instruction emphasizes involuntary perception, natural description
- [ ] Integrated into `format_character_context()` in correct position
- [ ] `format_ability_failure_instructions()` still included separately
