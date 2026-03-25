---
parent: context-epic-62.md
workflow: tdd
---

# Story 62-5: KnownFact model — play-derived knowledge accumulation

## Business Context

Characters learn things during play — overhearing conversations, discovering locations, meeting NPCs, uncovering secrets. Currently this information exists in the narrative log but isn't structured or surfaced as character knowledge. The result: players ask "what do I know about X?" and the system has no structured answer.

This story adds a `KnownFact` model to the character and teaches the world_state agent to record knowledge as it's acquired.

## Technical Guardrails

- **Key files to modify:**
  - `sidequest/game/character.py` — add `KnownFact` model and `known_facts: list[KnownFact]` field on Character
  - `sidequest/agents/world_state.py` — add `character_knowledge` field to `WorldStatePatch`; add world state agent prompt instruction for knowledge tracking
  - `sidequest/game/state.py` — `apply_patch()` handles `character_knowledge` by appending KnownFact entries to the appropriate character

- **KnownFact model:**
  ```python
  class KnownFact(BaseModel):
      fact: str                          # "The Syndicate is moving crates at night"
      source: str                        # "Overheard at the market"
      session_acquired: int | None = None
      category: str = "observation"      # observation | secret | lore | relationship | ability_tell
  ```

- **WorldStatePatch addition:**
  ```python
  character_knowledge: list[dict[str, str]] | None = None
  # [{"character": "Kael", "fact": "...", "source": "...", "category": "observation"}]
  ```

- **World state agent prompt instruction:**
  ```
  [CHARACTER KNOWLEDGE]
  When the narrative reveals information to a specific character — through
  conversation, observation, discovery, or deduction — record it:
  {"character_knowledge": [{"character": "Kael", "fact": "The Syndicate moves crates at night", "source": "Observed in market"}]}

  Only record facts the CHARACTER would know — not player meta-knowledge.
  Record significant information only — not routine observations.
  ```

- **Do NOT touch:**
  - Narrator prompt (62-6)
  - Narrative log (it serves a different purpose — event history, not character knowledge)
  - Lore retriever (it handles world lore, not character knowledge)

## Scope Boundaries

**In scope:**
- `KnownFact` model
- `known_facts` field on Character
- `character_knowledge` patch field
- World state agent prompt instruction
- `apply_patch()` handler
- Tests: model validation, patch application, deduplication

**Out of scope:**
- Narrator prompt integration (62-6)
- Ability tell detection (62-8)
- Known facts pruning/capping (future)

## Acceptance Criteria

- [ ] `KnownFact` model with fact, source, session_acquired, category fields
- [ ] Character gains `known_facts: list[KnownFact]` field
- [ ] `WorldStatePatch` accepts `character_knowledge` field
- [ ] `apply_patch()` appends KnownFact entries to correct character
- [ ] Duplicate facts not re-added (same fact text for same character)
- [ ] World state agent prompt includes CHARACTER KNOWLEDGE instruction
- [ ] Character serialization includes known_facts (save/load round-trip)
