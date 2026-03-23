---
parent: 18-context.md
workflow: tdd
---
# Story 18-12: Freeform creation agent — map player concepts to mechanics and lore

## Business Context

The anarchist player shows up with "I'm a one-armed alchemist exiled for poisoning a duke." The game's job: say yes, find the nearest mechanical archetype, and weave every invented detail into the world's existing lore. Duke who? Which faction exiled her? What ability does alchemy map to?

This is the most architecturally interesting creation mode. It's pure Yes, And — the freeform agent takes raw player imagination and grounds it in the genre pack's mechanical and narrative reality. The player gets their character concept; the world gets new lore. Everyone wins.

## Technical Guardrails

### Key Files to Create/Modify

| File | Change |
|------|--------|
| `sidequest/agents/freeform_creation.py` | **New.** `FreeformCreationAgent` — Claude subprocess that maps concepts to mechanics + lore |
| `sidequest/game/character_builder.py` | Add `apply_freeform_concept()` method that takes agent output and maps to builder choices |
| Genre pack lore files | No changes — agent reads existing lore as context |

### Agent Design

The `FreeformCreationAgent` receives:
- Player's freeform character description (1-3 paragraphs)
- Genre pack lore: factions, named NPCs, locations, cultural naming patterns
- Genre pack mechanics: stat spreads per archetype, available abilities, hook types
- Conlang corpus for the genre (names must use culture naming patterns, per project rules)

The agent returns a `CharacterConcept`:
```python
@dataclass
class CharacterConcept:
    name: str                          # Conlang-appropriate name
    archetype: str                     # Closest mechanical archetype (maps to class_hint)
    faction: str                       # Existing or new faction connection
    stat_adjustments: dict[str, int]   # Modifications to archetype base stats
    hooks: list[NarrativeHook]         # Extracted from player concept
    lore_connections: list[LoreConnection]  # Ties to existing world elements
    inventions: list[str]             # New details to feed into 18-3 canonization
    explanation: str                   # Player-facing explanation of mapping decisions
```

### Lore Connection Pattern

For each player-invented detail, the agent either:
1. **Binds** it to existing lore: "That duke → Duke Aldren of House Ashworth" (existing NPC/faction)
2. **Extends** existing lore: "The blood-price ritual → a known Thornweave practice" (new detail on existing faction)
3. **Invents** new lore: "The Blind Alchemist's Guild" (new entity, feeds into 18-3 canonization)

The agent explains each connection so the player understands why: "I'm connecting your duke to House Ashworth because they're the Thornweave Circle's primary patrons — your exile from the Circle hits harder if it's their patron you poisoned."

### Patterns to Follow

- **Claude subprocess pattern:** Use `claude -p` with structured JSON output, same as `SubjectExtractor` and `HookRefiner`
- **Conlang names:** All invented names must use the genre pack's culture naming patterns and corpus (per project rules — English descriptive names are forbidden)
- **Rule of Cool gate:** Inventions implying mechanical advantage get accepted but flagged. "I have a legendary sword" → yes, and it's cursed. The agent notes genie-wish candidates in `CharacterConcept.inventions`
- **Closest archetype:** The agent picks the nearest existing mechanical archetype and adapts, never invents new stat spreads or abilities from scratch

### What NOT to Touch

- `CharacterBuilder` scene flow — freeform bypasses scenes, mapping directly to builder state via `apply_freeform_concept()`
- Genre pack files — agent reads them, doesn't modify them
- Other agents (narrator, combat, world_state) — they receive the Character output, not the creation process

## Scope Boundaries

**In scope:**
- `FreeformCreationAgent` with Claude subprocess
- `CharacterConcept` data model
- `CharacterBuilder.apply_freeform_concept()` mapping
- Lore connection explanations (player-facing)
- Invention flagging for 18-3 canonization
- Genie-wish flagging for power-grab concepts
- Tests with diverse freeform inputs (simple, complex, power-grab, lore-aligned)

**Out of scope:**
- Guided mode (18-13) — different agent, different conversation pattern
- Canonization ladder (18-3) — this story flags inventions, 18-3 processes them
- World-shaping integration (18-15) — wiring inventions to canonization
- Multi-turn freeform refinement (V1 is single prompt → concept → confirmation)

## AC Context

1. **Freeform concept maps to valid Character:** Given a freeform description like "a one-armed alchemist exiled for poisoning a duke," the agent produces a `CharacterConcept` that, when applied via `apply_freeform_concept()`, results in a mechanically valid `Character` with stats, abilities, and hooks.

2. **Lore connections reference existing world:** At least one lore connection binds to an existing faction, NPC, or location from the genre pack's lore files. The connection is explained to the player.

3. **Inventions flagged for canonization:** Player details that don't map to existing lore (e.g., "the Blind Alchemist's Guild") appear in `CharacterConcept.inventions` for downstream processing by 18-3/18-15.

4. **Conlang names used:** Character name and any invented NPC/location names use the genre pack's culture naming patterns, not English descriptive names.

5. **Power grabs flagged:** A freeform concept claiming mechanical advantage (e.g., "I have a legendary enchanted sword") is accepted but flagged in the concept, with a genie-wish note explaining the ironic limitation.

6. **Explanation is player-facing:** `CharacterConcept.explanation` is written for the player, not for code — it explains why connections were made and what the character will feel like in play.

## Assumptions

- Single-turn creation: player writes concept, agent maps it, player confirms or adjusts. Not a multi-turn conversation (that's Mode 2/Guided)
- The Claude subprocess call takes 5-15 seconds — acceptable for character creation (one-time cost)
- Genre pack lore is rich enough to find connections for most concepts. If lore is thin, the agent invents more and flags for canonization
- `apply_freeform_concept()` can bypass the normal scene-by-scene flow and set builder state directly
