---
parent: context-epic-62.md
workflow: tdd
---

# Story 62-10: Wire narrative character sheet to React client

## Business Context

Story 62-7 creates the server-side `to_narrative_sheet()` method and exposes it via the character endpoint. This story builds the React client component that renders the narrative character sheet — the player's in-game reference for who they are, what they can do, and what they know.

## Technical Guardrails

- **Key files to create/modify:**
  - `client/src/components/CharacterSheet.tsx` (new) — React component rendering the narrative sheet
  - `client/src/screens/GameLayout.tsx` — integrate character sheet access (button, panel, or route)
  - `client/src/types/protocol.ts` — add narrative_sheet type if needed

- **Design requirements:**
  - Sheet should feel like a living document, not a stat block
  - Genre-appropriate typography and styling (use genre pack's `client_theme.css`)
  - Sections: Identity, Abilities (with experience/limits), Knowledge, Relationships, History
  - Accessible via a persistent UI element (not buried in a menu)
  - Non-modal — player can reference it without losing game context (slide-out panel or split view)
  - Updates reactively when character state changes (new knowledge, level-up)

- **Data source:** Fetch from character endpoint, which returns `narrative_sheet` dict with section keys

- **UX considerations:**
  - Adora Belle Dearheart (UX Designer) should be consulted on layout
  - Diamond Age Primer aesthetic — this is a page in a book, not a game UI widget
  - No stat blocks, no numbers, no mechanical terms visible
  - Illustrated book feel per project's established visual language

- **Do NOT touch:**
  - Server-side sheet generation (62-7)
  - Character creation flow
  - Inventory display (separate concern)

## Scope Boundaries

**In scope:**
- CharacterSheet React component
- Integration into GameLayout
- Genre-themed styling
- Reactive updates on character state changes
- Tests: component renders sections, handles empty fields, responds to updates

**Out of scope:**
- Server endpoint (62-7)
- LLM-enriched backstory (future)
- Inventory/equipment display
- Print/export functionality

## Acceptance Criteria

- [ ] CharacterSheet component renders all narrative_sheet sections
- [ ] Accessible from game view without breaking immersion
- [ ] Styled with genre-appropriate theme (uses client_theme.css)
- [ ] Updates when character state changes (no stale data)
- [ ] Handles missing sections gracefully (new character with no history)
- [ ] No mechanical terms, stat blocks, or numbers visible
- [ ] Non-modal access — player can reference while game continues
