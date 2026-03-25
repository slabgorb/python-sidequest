---
parent: context-epic-62.md
workflow: tdd
---

# Story 62-6: Known facts in narrator prompt — character perception includes accumulated knowledge

## Business Context

Stories 62-2 (ability perception) and 62-5 (KnownFact model) provide the building blocks. This story wires accumulated character knowledge into the narrator prompt so the narrator can reference what the character has learned during play. "You remember the crates from last night. These look the same."

## Technical Guardrails

- **Key files to modify:**
  - `sidequest/agents/narrator.py` — extend `format_ability_perception()` (or create a sibling function) to include a KNOWN FACTS section from `character.known_facts`
  - `sidequest/prompt_builder.py` — ensure known facts are included in the character perception block

- **Format in narrator prompt:**
  ```
  ### Known Facts
  Things this character has learned through play:
  - [observation] The Syndicate is moving sealed crates through the market after dark (observed in market district)
  - [secret] The Greenfolk herbalist is secretly trading with the Dome Syndicate (overheard at the tavern)
  - [relationship] Krel the trader owes you a favor after you warned her about the patrol (session 3)

  Reference these facts when relevant to the current scene. The character
  remembers what they've learned — connect current events to past discoveries.
  ```

- **Token budget:** Cap at ~10 most recent/relevant facts per turn. If a character has 50 known facts, include only those relevant to current location, NPCs present, or active tropes. Simple heuristic: keyword match against current scene context.

- **Do NOT touch:**
  - `KnownFact` model (62-5)
  - `format_ability_perception()` core logic (62-2) — add alongside, don't restructure

## Scope Boundaries

**In scope:**
- Known facts section in narrator prompt
- Relevance filtering (keyword-based, simple)
- Cap on facts per turn
- Tests: facts appear in prompt, filtering works, cap enforced

**Out of scope:**
- Semantic relevance (RAG-based) — lore retriever handles that for world lore
- Known facts in player-facing character sheet (62-7)
- Ability tell special handling (62-8)

## Acceptance Criteria

- [ ] Known facts appear in narrator prompt as structured section
- [ ] Facts include category, content, and source
- [ ] Capped at ~10 facts per turn to manage token budget
- [ ] Simple relevance filtering against current scene context
- [ ] Narrator instruction tells it to connect current events to known facts
- [ ] Empty section omitted when character has no known facts
