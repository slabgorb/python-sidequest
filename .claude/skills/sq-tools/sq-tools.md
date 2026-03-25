---
name: sq-tools
description: |
  Save file toolkit — inspect, manipulate, and repair sidequest game saves.
  List saves, examine state, create/edit characters, copy saves, audit mechanics,
  manage backups, and rename entities. Designed for the World Builder agent.
args: "[list | inspect | copy | character | npc | mechanics | backup | rename | lore] [description...]"
---

# SQ Tools — Save File Toolkit

<run>
A conversational toolkit for examining and manipulating sidequest save files.
The user describes what they want in natural language — you figure out the fields,
validate against the genre pack, and execute.

## Agent Gate

This skill is designed for the **World Builder** agent (SQ Game Master). If you are not
running as World Builder, warn the user:

> "sq-tools works best under the World Builder agent (`/sq-world-builder`). Proceeding, but
> genre-aware validation (classes, races, affinities) won't be available."

Proceed if the user insists.

---

## Spoiler Modes

The user is also a player. Respect the spoiler boundary.

### `open` mode (current default)
Show everything. Use this mode unless the user requests `safe`.

### `safe` mode
Only show `[mechanical]` fields. Hide `[narrative]` fields entirely — do not summarize,
hint at, or reference their contents. When the user asks about narrative state, respond:

> "That information is behind the spoiler curtain. Switch to `open` mode if you need it,
> or describe the problem and I'll diagnose mechanically."

**Spoiler field reference:** See `references/save-schema.md` — every field is tagged
`[mechanical]` or `[narrative]`.

**Switching modes:** The user says "open mode" or "safe mode" at any point. Default is `open`.

---

## Save File Locations

```
~/.sidequest/saves/{genre_slug}/{world_slug}/
├── state.json              # Main game state (Pydantic GameState model)
├── narrative_log.jsonl     # Append-only narrative entries
├── lore.db                 # SQLite RAG database (embeddings + fragments)
├── lore.db-shm             # SQLite shared memory (WAL mode)
├── lore.db-wal             # SQLite write-ahead log
└── backups/
    └── v{N}/
        ├── state.json
        └── metadata.json
```

**Addressing:** The user may say `elemental_harmony`, `elemental_harmony/default`,
`mutant_wasteland/flickering_reach`, or fuzzy descriptions like "the wasteland save."
Resolve to `{genre_slug}/{world_slug}`. If no world slug given, default to the only
world present, or `default` if ambiguous.

---

## Operations

### list

Scan `~/.sidequest/saves/` for all `state.json` files. For each, show:
- Genre / world
- Character names and classes
- Last saved timestamp
- Current location

```bash
# Discovery pattern
find ~/.sidequest/saves -name state.json -type f
```

Then read each file and extract the summary fields.

### inspect

Read the target `state.json` and present a structured overview. In `safe` mode, only
show `[mechanical]` fields. In `open` mode, show everything organized by section:

1. **Header** — genre, world, location, time, last saved
2. **Characters** — name, player, class, race, level, HP, affinities, inventory summary
3. **NPCs** — name, role, location, attitude, disposition
4. **Combat** — active? round? enemies?
5. **Chase** — active? phase?
6. **World** — regions discovered, routes known, axis values
7. **Narrative** (open only) — quest log, stakes, atmosphere, narrative log entry count

### copy

Duplicate a save to a new genre_slug/world_slug slot.

1. Read source `state.json`
2. Create target directory: `~/.sidequest/saves/{new_genre}/{new_world}/`
3. Write `state.json` to target (update `genre_slug` and `world_slug` fields)
4. Copy `narrative_log.jsonl` if it exists
5. Copy `lore.db` if it exists (the RAG database travels with the save)
6. Do NOT copy backups — the new save starts fresh

### character

Conversational character creation and editing. The user describes what they want;
you map it to the Character model.

**Creating a character:**
1. Ask what's needed or accept the user's description
2. Read the genre pack to validate: `genre_packs/{genre_slug}/rules.yaml` for
   `allowed_classes`, `allowed_races`, `class_hp_bases`, `hp_formula`
3. Map description to Character fields:
   - `name` (required)
   - `player_name`
   - `char_class` (validate against genre)
   - `race` (validate against genre)
   - `level` (default 1)
   - `hp` / `max_hp` (compute from genre's hp_formula if not specified)
   - `primary_affinity`
   - `progression.affinities` — list of `{name, tier, progress}`
     - Tiers: 0=Unawakened, 1=Novice, 2=Adept, 3=Master
   - `inventory` — items, gold
   - `known_abilities`
   - `backstory`, `personality`, `hooks` (if provided or in open mode)
4. Show the proposed Character JSON
5. On confirmation, read `state.json`, append to `characters[]`, write back atomically

**Editing a character:**
1. Read current state, find character by name (fuzzy match OK)
2. Show current values for the fields being changed
3. Apply changes, show diff
4. On confirmation, write back atomically

**Removing a character:**
1. Confirm the name
2. Back up first (see backup section)
3. Remove from `characters[]`, write back

**Setting power level:**
When the user says "make them level 5" or "power them up to mid-tier":
- Set `level`
- Recompute `hp`/`max_hp` using genre's `hp_formula` and `class_hp_bases`
- Advance affinities to appropriate tiers for that level
- Add abilities appropriate to that level (use genre pack's progression data if available)

### npc

Same conversational pattern as character, but for the NPC registry.

**Key NPC fields:** name, role, location, pronouns, appearance, disposition, attitude,
level, hp, max_hp, ac, stats, inventory.

**Locked fields:** `pronouns` and `appearance` are set-once by design. Warn before
overwriting, but allow it — this is a DM prep tool.

### mechanics

Audit what game systems have been exercised in this save:

| System | How to check |
|--------|-------------|
| **Combat** | `combat.in_combat`, `combat.enemies` non-empty, `combat.round_number > 0` |
| **Chase** | `chase.phase != "setup"`, `chase.events` non-empty |
| **Inventory** | Any `items` in any character's inventory, `gold > 0` |
| **Progression** | Any affinity with `tier > 0` or `progress > 0`, any milestones |
| **NPCs** | `npc_registry.npcs` count, disposition spread |
| **Narrative** | `narrative_log` entry count, encounter tag distribution |
| **Axes** | Any `axis_values` different from genre defaults |
| **Lore RAG** | `lore.db` exists and has fragments |
| **Tropes** | `active_tropes` count, resolution status |
| **Genie Wishes** | `genie_wishes` count |

Present as a checklist: exercised / not exercised / partially exercised.

### backup

**List backups:**
```bash
ls ~/.sidequest/saves/{genre}/{world}/backups/
```
Read each `metadata.json` for version, timestamp, character count, location.

**Create backup:**
1. Find next version number
2. Copy current `state.json` to `backups/v{N}/state.json`
3. Write `metadata.json` with: version, timestamp, genre_slug, world_slug,
   character_count, location, time_of_day

**Restore from backup:**
1. Show the backup's metadata
2. Confirm with user
3. Back up current state first (as next version)
4. Copy backup's `state.json` to the main slot

### rename

Rename entities within a save:
- **Character:** Update `name` field in matching character
- **NPC:** Update `name` field in matching NPC, plus update any references in
  `relationships`, `npc_beliefs` keys
- **Location:** Update `location` field across all characters, NPCs, and the root
  `location`/`current_region`/`previous_region` fields

Always show what will change before writing.

### lore

Inspect and manage the RAG lore database (`lore.db`).

**Inspect:**
```bash
# Count fragments
sqlite3 ~/.sidequest/saves/{genre}/{world}/lore.db "SELECT COUNT(*) FROM fragments;"

# Show sources
sqlite3 ~/.sidequest/saves/{genre}/{world}/lore.db "SELECT DISTINCT source FROM fragments;"

# Sample fragments (first 10)
sqlite3 ~/.sidequest/saves/{genre}/{world}/lore.db "SELECT id, source, substr(content, 1, 80) FROM fragments LIMIT 10;"
```

**Re-seed:** If the lore DB is corrupt or missing, re-seed from the genre pack:
```bash
python -m sidequest.lore.seed genre_packs/{genre_slug} --db ~/.sidequest/saves/{genre}/{world}/lore.db
```

**Copy with save:** When copying a save, always copy `lore.db` — it contains
play-session lore fragments that aren't in the genre pack.

---

## Safety Rules

### Always back up before mutating
Any operation that modifies `state.json` (character edit, remove, rename) MUST create
a backup first. Use the backup pattern above.

### Atomic writes
Never write directly to `state.json`. Write to a temp file in the same directory,
then rename:

```python
import json, tempfile, os

# Read
with open(save_path) as f:
    state = json.load(f)

# Modify state...

# Write atomically
tmp_fd, tmp_path = tempfile.mkstemp(dir=os.path.dirname(save_path), suffix='.json')
with os.fdopen(tmp_fd, 'w') as f:
    json.dump(state, f, indent=2, default=str)
os.replace(tmp_path, save_path)
```

Use Bash for the atomic write — do not use the Write tool directly on state.json,
as a partial write on interruption would corrupt the save.

### Validate before writing
After modifying the state dict, validate it loads cleanly:

```python
python3 -c "
import json, sys
from sidequest.game.state import GameState
with open(sys.argv[1]) as f:
    data = json.load(f)
GameState.model_validate(data)
print('Valid')
" /path/to/tmp_state.json
```

If validation fails, show the error and do not write.

### Genre pack validation
When creating or editing characters, read the genre pack's `rules.yaml` to validate:
- `allowed_classes` — warn if class not in list (allow override, genres are flexible)
- `allowed_races` — warn if race not in list
- `class_hp_bases` + `hp_formula` — compute HP correctly
- Check `genre_packs/{genre_slug}/` exists before operating

---

## Schema Reference

See `references/save-schema.md` for the complete field-by-field reference with types,
defaults, validation rules, and spoiler tags.

Key source files (read these if you need deeper context):
- `sidequest/game/state.py` — GameState model
- `sidequest/game/character.py` — Character model
- `sidequest/game/npc.py` — NPC model
- `sidequest/game/item.py` — Inventory and Item models
- `sidequest/game/combat_models.py` — CombatState, Enemy, ActiveEffect
- `sidequest/game/chase.py` — ChaseState
- `sidequest/game/narrative_models.py` — NarrativeEntry, NarrativeState, Relationship
- `sidequest/genre/models.py` — Genre pack models (RulesConfig, AxisDefinition, etc.)
</run>
