---
name: gm
description: |
  God Mode — repair game state when bugs corrupt saves during playtesting.
  Use when a bug has broken inventory, HP, location, NPCs, or other game state
  and you need to fix the save file directly to continue playing.
args: "<description of what's wrong and what to fix>"
---

# /pf-gm - God Mode (Game State Repair)

Fix broken game state directly in the save file when bugs corrupt things during play.

<run>
1. Find the active save: `ls -lt ~/.sidequest/saves/**/state.json`
2. Read the save file
3. Back up: `cp state.json state.json.bak`
4. Apply the fix by editing the JSON
5. Write it back
6. Report what changed (before → after)
</run>

<output>
A before/after summary of what was fixed in the save file, e.g.:
- Thrain HP: 0 → 12 (was incorrectly zeroed by combat bug)
- Inventory: restored 3 items that were wiped
</output>

## Save File Locations

```
~/.sidequest/saves/state.json                              # Current/default save
~/.sidequest/saves/autosave/state.json                     # Auto-save
~/.sidequest/saves/{genre_slug}/{world_slug}/state.json    # Genre-specific saves
```

Use the most recently modified `state.json` unless the user specifies which one.

## State Structure Reference

### Characters (`characters[]`)
- `name`, `char_class`, `race`, `level`
- `hp`, `max_hp`, `ac` — combat stats
- `inventory.items[]` — structured items: `{id, name, description, category, value, weight, rarity, power_level, tags, lore, narrative_weight}`
- `inventory.unstructured[]` — simple string items
- `inventory.gold` — currency
- `statuses[]` — conditions like "poisoned", "blessed"
- `progression` — `{affinities[], milestones[], milestone_count}`
- `known_abilities[]`
- `relationships[]` — `{target, description}`
- `narrative_state` — `{situation, emotional_state, goals[]}`
- `hooks[]` — `{hook_type, description}`

### World (`top-level fields`)
- `location`, `time_of_day`, `atmosphere`
- `current_region`, `discovered_regions[]`, `discovered_routes[]`
- `quest_log` — `{quest_name: status}`
- `notes[]`, `active_stakes`, `lore_established[]`
- `points_of_interest[]` — `{name, description}`

### NPCs (`npc_registry.npcs[]`)
- `id`, `name`, `role`, `location`, `disposition` (>10=friendly, <-10=hostile)
- `hp`, `max_hp`, `ac`, `level`, `inventory`

### Combat (`combat`)
- `in_combat`, `turn_order[]`, `current_turn`, `round_number`
- `enemies[]`, `active_effects[]`, `drama_weight`

## Rules

1. **Always back up first.** `cp state.json state.json.bak` before writing.
2. **Preserve structure.** Match existing JSON shape exactly.
3. **New item/NPC IDs.** Use `uuid.uuid4().hex[:8]` format.
4. **Report clearly.** Show before → after for every field changed.
5. **Item categories:** WEAPON, ARMOR, CONSUMABLE, TOOL, TREASURE, QUEST, MISC
6. **Item rarities:** COMMON, UNCOMMON, RARE, LEGENDARY
