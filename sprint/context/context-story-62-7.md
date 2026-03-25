---
parent: context-epic-62.md
workflow: tdd
---

# Story 62-7: Narrative character sheet — genre-voiced to_narrative_sheet() on server

## Business Context

Players have no way to review their character during play. At a real table, the character sheet is in front of you. This story creates a genre-voiced character sheet accessible via the server API — the player's identity, abilities, knowledge, and relationships rendered in the genre's narrative voice.

## Technical Guardrails

- **Key files to modify:**
  - `sidequest/game/character.py` — add `to_narrative_sheet(genre_pack) -> dict` method that renders character data in genre-appropriate narrative sections
  - `sidequest/server/app.py` — extend character endpoint to include `narrative_sheet` in response
  - Genre packs — add `sheet_voice.yaml` (or section in `prompts.yaml`) defining narrative tone for character sheet sections

- **Sheet structure:**
  ```python
  def to_narrative_sheet(self, genre_pack) -> dict:
      return {
          "identity": "...",        # Name, race, class, power tier, description
          "abilities": "...",       # Rich ability descriptions (experience + limits)
          "knowledge": "...",       # Hooks + known facts, narratively framed
          "relationships": "...",   # NPCs, faction affiliations
          "history": "...",         # Key session events
      }
  ```

- **Genre voice:** Each genre pack can define tone for sheet sections. Mutant wasteland reads like a wasteland journal. Low fantasy reads like a traveler's memoir. If no sheet_voice config exists, use a sensible default.

- **Template approach (preferred over LLM):** Use string formatting with genre-pack-defined templates. Faster, cheaper, deterministic. Can add optional LLM enrichment later for backstory section.

- **Server integration:** The existing `/api/character/{player_id}` (or equivalent) endpoint returns character data. Add `narrative_sheet` to the response payload.

- **Do NOT touch:**
  - Client rendering (future story, React component)
  - `to_party_status()` (multiplayer status, different purpose)
  - Inventory display (separate concern)

## Scope Boundaries

**In scope:**
- `to_narrative_sheet()` method on Character
- Genre pack sheet_voice config
- Server endpoint extension
- Tests: sheet generation, genre voice variation, empty fields handled

**Out of scope:**
- Client-side rendering (future — React component)
- LLM-generated backstory enrichment (future enhancement)
- Inventory/equipment section (separate concern)

## Acceptance Criteria

- [ ] `to_narrative_sheet()` returns dict with identity, abilities, knowledge, relationships, history sections
- [ ] Abilities section uses rich AbilityDefinition descriptions when available
- [ ] Knowledge section includes hooks and known facts
- [ ] Genre packs can customize sheet voice/tone
- [ ] Sensible default when no sheet_voice config exists
- [ ] Server endpoint returns narrative_sheet in character response
- [ ] Sheet updates reflect current character state (not stale from chargen)
