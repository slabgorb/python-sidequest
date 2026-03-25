# Save File Schema Reference

Quick reference for the agent when reading and writing save files.
Each field is tagged `[mechanical]` or `[narrative]` for spoiler filtering.

**Source of truth:** `sidequest/game/state.py`, `sidequest/game/character.py`, `sidequest/game/npc.py`

---

## Save File Location

```
~/.sidequest/saves/{genre_slug}/{world_slug}/state.json
```

Backups: `~/.sidequest/saves/{genre_slug}/{world_slug}/backups/v{N}/state.json`
Narrative log: `~/.sidequest/saves/{genre_slug}/{world_slug}/narrative_log.jsonl`

---

## GameState (root)

| Field | Type | Spoiler Tag | Notes |
|-------|------|-------------|-------|
| `genre_slug` | str | [mechanical] | Genre pack identifier |
| `world_slug` | str | [mechanical] | World within genre |
| `characters` | list[Character] | mixed | See Character below |
| `npc_registry` | NPCRegistry | mixed | See NPC below |
| `location` | str | [mechanical] | Current location name |
| `time_of_day` | str | [mechanical] | Time of day |
| `quest_log` | dict[str, str] | [narrative] | Quest names → descriptions |
| `notes` | list[str] | [narrative] | Session notes |
| `narrative_log` | list[NarrativeEntry] | [narrative] | Full narration history |
| `combat` | CombatState | [mechanical] | Combat encounter state |
| `chase` | ChaseState | [mechanical] | Chase sequence state |
| `agent_sessions` | dict[str, str] | [mechanical] | Agent session IDs |
| `atmosphere` | str | [narrative] | Current scene mood |
| `points_of_interest` | list[dict] | [narrative] | Discoverable locations/things |
| `active_stakes` | str | [narrative] | Current dramatic stakes |
| `lore_established` | list[str] | [narrative] | Lore facts revealed in play |
| `current_region` | str | [mechanical] | Current region |
| `previous_region` | str | [mechanical] | Last region visited |
| `discovered_regions` | list[str] | [mechanical] | Regions the party has visited |
| `discovered_routes` | list[str] | [mechanical] | Known travel routes |
| `active_tropes` | list[TropeState] | [narrative] | Active genre tropes in play |
| `genie_wishes` | list[GenieWish] | [narrative] | Wishes made and consequences |
| `last_saved_at` | datetime | [mechanical] | Timestamp |
| `axis_values` | list[AxisValue] | [mechanical] | Genre axis positions (0.0-1.0) |
| `inventory_philosophy` | InventoryPhilosophy | [mechanical] | Carry limits, restrictions |
| `scenario_assignment` | ScenarioAssignment? | [narrative] | Assigned scenario |
| `npc_beliefs` | dict[str, BeliefState] | [narrative] | What NPCs believe about the world |

---

## Character

| Field | Type | Spoiler Tag | Notes |
|-------|------|-------------|-------|
| `name` | str | [mechanical] | Required, non-blank |
| `player_name` | str | [mechanical] | Real player name |
| `description` | str | [narrative] | Physical/personality description |
| `backstory` | str | [narrative] | Character backstory |
| `personality` | str | [narrative] | Personality summary |
| `char_class` | str | [mechanical] | Class (genre-defined) |
| `race` | str | [mechanical] | Race/species (genre-defined) |
| `level` | int | [mechanical] | Default: 1 |
| `hp` | int | [mechanical] | Current hit points |
| `max_hp` | int | [mechanical] | Maximum hit points |
| `ac` | int | [mechanical] | Armor class |
| `primary_affinity` | str | [mechanical] | Primary elemental/magic affinity |
| `rig_hp` | int | [mechanical] | Vehicle/rig HP (chase system) |
| `rig_max_hp` | int | [mechanical] | Vehicle/rig max HP |
| `inventory` | Inventory | [mechanical] | Items, unstructured, gold |
| `progression` | ProgressionState | [mechanical] | Affinities, milestones |
| `known_abilities` | list[str] | [mechanical] | Unlocked abilities |
| `relationships` | list[Relationship] | [narrative] | NPC/PC relationships |
| `narrative_state` | NarrativeState | [narrative] | Situation, emotional state, goals |
| `statuses` | list[str] | [mechanical] | Active status effects |
| `hooks` | list[NarrativeHook] | [narrative] | Origin/trait/goal hooks from creation |
| `lore_anchors` | list[dict] | [narrative] | Faction/NPC/location connections |
| `portrait_url` | str? | [mechanical] | Portrait image path |
| `voice_id` | int? | [mechanical] | TTS voice identifier |

### ProgressionState

| Field | Type | Notes |
|-------|------|-------|
| `affinities` | list[AffinityState] | Each has: name, tier (0-3), progress |
| `milestones` | list[str] | Named milestones achieved |
| `milestone_count` | int | Total milestone count |

### AffinityState

| Field | Type | Notes |
|-------|------|-------|
| `name` | str | Affinity name (e.g., "Fire", "Wind") |
| `tier` | int | 0=Unawakened, 1=Novice, 2=Adept, 3=Master |
| `progress` | int | Action counter toward next tier |

### Inventory

| Field | Type | Notes |
|-------|------|-------|
| `items` | list[Item] | Structured items with full metadata |
| `unstructured` | list[str] | Free-text items (coal-to-diamond pattern) |
| `gold` | int | Currency |

### Item

| Field | Type | Notes |
|-------|------|-------|
| `id` | str | UUID, auto-generated |
| `name` | str | Item name |
| `description` | str | Item description |
| `category` | str | weapon, armor, consumable, tool, treasure, quest, misc |
| `value` | int | Gold value |
| `weight` | float | Weight |
| `rarity` | str | common, uncommon, rare, legendary |
| `power_level` | int | 0-10 |
| `tags` | list[str] | Searchable tags |
| `lore` | str | Lore text |
| `narrative_weight` | float | 0.0-1.0 (diamonds and coal) |

---

## NPC

| Field | Type | Spoiler Tag | Notes |
|-------|------|-------------|-------|
| `id` | str | [mechanical] | UUID, immutable after creation |
| `name` | str | [mechanical] | Required, non-blank |
| `role` | str | [mechanical] | Required, non-blank |
| `location` | str | [mechanical] | Current location |
| `pronouns` | str | [mechanical] | Locked on first encounter |
| `appearance` | str | [mechanical] | Locked on first encounter |
| `description` | str | [narrative] | Full description |
| `personality` | str | [narrative] | Personality traits |
| `backstory` | str | [narrative] | Secret backstory |
| `dialogue_quirks` | list[str] | [narrative] | Speech patterns |
| `relationships` | list[Relationship] | [narrative] | NPC relationships |
| `narrative_state` | NarrativeState | [narrative] | Current situation/goals |
| `disposition` | int | [mechanical] | Numeric attitude (>10 friendly, <-10 hostile) |
| `attitude` | str | [mechanical] | friendly, neutral, hostile |
| `level` | int | [mechanical] | NPC level |
| `hp` | int | [mechanical] | Current HP |
| `max_hp` | int | [mechanical] | Max HP |
| `ac` | int | [mechanical] | Armor class |
| `stats` | dict[str, int] | [mechanical] | Ability scores |
| `inventory` | Inventory | [mechanical] | NPC inventory |
| `voice_id` | int? | [mechanical] | TTS voice identifier |

---

## CombatState

All fields are `[mechanical]`.

| Field | Type | Notes |
|-------|------|-------|
| `in_combat` | bool | Whether combat is active |
| `turn_order` | list[str] | Initiative order |
| `current_turn` | str | Who's acting |
| `available_actions` | list[str] | Current actor's options |
| `enemies` | list[Enemy] | Name, hp, max_hp, ac, level |
| `round_number` | int | Current combat round |
| `active_effects` | list[ActiveEffect] | Buffs/debuffs in play |
| `drama_weight` | float? | Narrative weight of this combat |

## ChaseState

All fields are `[mechanical]`.

| Field | Type | Notes |
|-------|------|-------|
| `phase` | str | setup, opening, escalation, climax, resolution |
| `outcome` | str? | escape, caught, crashed, abandoned |
| `events` | list[ChaseEvent] | Chase events log |
| `rig_stats` | RigStats | Vehicle stats |

---

## Lore Database (lore.db)

SQLite database with embedded lore fragments for RAG retrieval.
Located at `~/.sidequest/saves/{genre}/{world}/lore.db`.

| Query | Spoiler Tag | Notes |
|-------|-------------|-------|
| Fragment count | [mechanical] | `SELECT COUNT(*) FROM fragments` |
| Source distribution | [mechanical] | `SELECT DISTINCT source FROM fragments` |
| Fragment content | [narrative] | The actual lore text is spoiler material |
| Embedding vectors | [mechanical] | Float arrays, not human-readable |
| Table schema | [mechanical] | `SELECT sql FROM sqlite_master` |

**Seeded from:** Genre pack YAML (lore, factions, regions, NPCs, cultures)
**Updated during play:** Character lore anchors, established lore, NPC encounters
**Re-seed command:** `python -m sidequest.lore.seed genre_packs/{genre} --db {path}`

---

## Validation Rules

- `Character.name` must not be blank
- `NPC.name` must not be blank
- `NPC.role` must not be blank
- `NPC.attitude` must be one of: friendly, neutral, hostile
- `AffinityState.tier` range: 0-3
- `AxisValue.value` range: 0.0-1.0
- `Item.narrative_weight` range: 0.0-1.0
- Inventory migration: old list[str] format auto-converts to Inventory model
