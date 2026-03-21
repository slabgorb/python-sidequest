# ADR: WorldBuilder — Campaign Maturity States and In Medias Res

**Status:** Accepted
**Date:** 2026-03-20 (retrospective)

## Context

New games start with empty state — no NPCs know the player, no quests are active, the world feels lifeless. The first few sessions are slow as relationships, conflicts, and lore accumulate from scratch. This is the "cold start" problem.

Tabletop DMs solve this by starting campaigns "in medias res" — the world has history, NPCs have opinions, and conflicts are already in motion. The players step into a living story, not a blank canvas.

## Decision

**The `WorldBuilder` applies cumulative `HistoryChapter` snapshots from the genre pack to seed GameState at different campaign maturity levels. New games can start at any maturity level, skipping the cold start.**

### Maturity Levels

| Level | Session Range | Character |
|-------|--------------|-----------|
| `FRESH` | 0 | Blank slate — character creation only |
| `EARLY` | 1–5 | Established adventurer — has some reputation, basic gear |
| `MID` | 6–15 | Known figure — faction relationships, active quests, real enemies |
| `VETERAN` | 16+ | Legend — deep history, powerful items, complex web of alliances |

### History Chapters (Genre Pack)

```yaml
# In genre pack world history config
chapters:
  - id: early_establishment
    label: "A Foothold in the Reach"
    session_range: [1, 5]
    character:
      level: 3
      stats: {strength: 14, dexterity: 12}
      inventory_additions: ["leather armor", "short sword"]
    npcs:
      - name: "Aldric the Smith"
        disposition: 8
        location: heartland
    quests:
      deliver_letter: "in_progress"
    lore:
      - "The old well in the square is rumored to be haunted"
    tropes:
      - trope_id: reluctant_hero
        status: active
        progression: 0.3

  - id: mid_reputation
    label: "A Name in the Reach"
    session_range: [6, 15]
    character:
      level: 6
      inventory_additions: ["chain mail", "Splinter"]
    npcs:
      - name: "Lady Ashworth"
        disposition: -5
        location: coast
    tropes:
      - trope_id: reluctant_hero
        status: progressing
        progression: 0.6
```

### Cumulative Application

Chapters are applied in order up to the target maturity level:

```python
class WorldBuilder:
    def build(self, game_state, maturity_level):
        for chapter in self.chapters:
            if chapter.session_range[0] <= maturity_level:
                self._apply_chapter(game_state, chapter)
```

Starting at MID applies both the EARLY and MID chapters. This means MID characters have everything EARLY characters have, plus more.

### Fluent API for Development

The WorldBuilder exposes a fluent API for tests and development scenarios:

```python
state = (WorldBuilder(genre_pack)
    .at_maturity(MID)
    .with_active_trope("reluctant_hero", progression=0.5)
    .with_npc("Aldric", disposition=15)
    .build())
```

This makes test setup clean and readable — you describe the world state declaratively, and the builder produces it.

### Integration with Other Systems

**Tropes:** Chapters can seed tropes at specific progression points, so a MID-maturity game starts with narrative tension already in motion.

**NPCs:** Chapters add NPCs with established dispositions, so the player has existing relationships.

**Cartography:** Chapters can pre-discover regions, reflecting the character's travel history.

**Items:** Chapters add inventory items, potentially already "diamond" tier (named, with lore).

## Alternatives Considered

**1. Always start fresh**
Rejected. Cold start is boring. Players who've playtested know the early game and want to skip it.

**2. Save file sharing**
Rejected. Save files are specific to one playthrough. Maturity states are genre-defined templates that work for any character.

**3. Session-count-based unlocks**
Rejected. Tying world state to actual session count means players can't choose their starting point. Maturity levels are a deliberate choice.

## Consequences

**Positive:**
- Eliminates cold start — new games can begin with an established world
- Playtesters can skip early game and test mid/late content directly
- Fluent API makes test setup clean
- Genre packs define what each maturity level feels like
- Cumulative chapters mean later levels include all earlier content

**Negative:**
- Chapter authoring is complex — requires designing convincing world history
- Seeded NPCs, quests, and tropes may conflict with player choices in character creation
- Maturity levels are coarse — no fine-grained "start at session 8" option
- The character's level/stats at maturity might not match the player's preferred build
