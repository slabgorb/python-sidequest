---
parent: context-epic-62.md
workflow: tdd
---

# Story 62-1: AbilityDefinition model — experience and limits fields in genre schema

## Business Context

`known_abilities` is currently `list[str]` — bare names like "Shield Bash" and "Root Bond". The narrator sees a bullet list of names with no context about what these abilities feel like, what they enable, or where their limits are. This story adds a rich ability definition model with experiential descriptions and limits, authored per genre pack.

## Technical Guardrails

- **Key files to modify:**
  - `sidequest/genre/models.py` — add `AbilityDefinition` model (name, experience, limits); update the unlock schema in `AffinityDefinition` to accept both plain strings and rich dicts
  - `sidequest/game/progression.py` — `resolve_abilities()` must return/populate rich ability data when available, plain strings when not
  - `sidequest/game/character.py` — decide on storage: either change `known_abilities: list[str]` to `list[str | AbilityDefinition]`, or add a parallel `known_ability_details: list[AbilityDefinition]` field

- **AbilityDefinition model:**
  ```python
  class AbilityDefinition(BaseModel):
      name: str
      experience: str = ""   # How the ability FEELS to use — first-person sensory
      limits: str = ""       # What happens when you push too hard or try beyond range
  ```

- **Backward compatibility (critical):**
  - If progression.yaml `abilities` contains plain strings → treat as current behavior (name only)
  - If it contains dicts with name/experience/limits → parse as AbilityDefinition
  - Use a Pydantic validator or union type to handle both formats
  - All existing genre packs must continue to load without changes

- **For genre packs without progression.yaml** (like mutant_wasteland): Plan for a standalone `abilities.yaml` that defines class-specific abilities. Don't implement the loader in this story — just ensure the model supports it.

- **Do NOT touch:**
  - `format_character_context()` — that's story 62-2
  - Narrator prompt composition
  - Character builder

## Scope Boundaries

**In scope:**
- `AbilityDefinition` Pydantic model
- Updated unlock schema in `AffinityDefinition`
- `resolve_abilities()` producing rich ability data
- Character model storing rich ability data
- Tests: model validation, backward compat with plain strings, rich format parsing

**Out of scope:**
- Narrator format changes (62-2)
- Genre pack content authoring (62-3, 62-4)
- Narrative character sheet (62-7)

## Acceptance Criteria

- [ ] `AbilityDefinition` model with name, experience, limits fields
- [ ] Unlock schema accepts both plain string and dict format
- [ ] `resolve_abilities()` populates rich ability data when available
- [ ] Plain string abilities continue to work unchanged
- [ ] Character model stores and serializes ability details
- [ ] All existing genre packs load without error
