# Genre Packs

A genre pack is a directory of YAML files that configures the game's world, rules, tone, and character creation. Swap the genre pack to change the entire feel of the game.

## Quick Start

```bash
sidequest --genre low_fantasy    # default
sidequest --genre cosmic_horror  # load a different pack
```

## Directory Structure

Each genre pack lives in `genre_packs/<pack_name>/`:

```
genre_packs/low_fantasy/
├── pack.yaml            # Required: name, version, description
├── lore.yaml            # Required: world name, history, factions
├── rules.yaml           # Required: stat generation, allowed classes/races
├── prompts.yaml         # Required: agent prompt extensions
├── archetypes.yaml      # Optional: NPC templates
├── char_creation.yaml   # Optional: character creation scenes
├── visual_style.yaml    # Optional: image generation style (future)
├── voice_presets.yaml   # Optional: TTS voice config (future)
```

## File Reference

### pack.yaml (required)

Pack metadata. Used for discovery and version compatibility.

```yaml
name: Low Fantasy
version: "1.0.0"
description: Gritty, mud-and-blood realism where magic is rare and dangerous
min_sidequest_version: "0.1.0"
```

### lore.yaml (required)

World building. The narrator and NPC agents draw on this for consistency.

```yaml
world_name: The Shattered Reach
history: |
  Three centuries ago, the Reach was one kingdom...
cosmology: |
  The gods are silent...
geography: |
  A fractured coastline of salt marshes...
factions:
  - name: The Iron Compact
    description: Merchant guild controlling river trade
    disposition: neutral
  - name: The Ashen Order
    description: Zealous inquisitors hunting hedge witches
    disposition: hostile
```

### rules.yaml (required)

Mechanical constraints. The CharacterBuilder enforces these during creation.

```yaml
stat_generation: point_buy     # point_buy | 4d6_drop_lowest | standard_array
point_buy_budget: 27
magic_level: low               # low | medium | high
allowed_classes:
  - Fighter
  - Rogue
  - Ranger
  - Cleric
  - Bard
  - Barbarian
  - Druid
  - Monk
allowed_races:
  - Human
  - Dwarf
  - Halfling
  - Half-Elf
banned_spells:
  - Wish
  - Meteor Swarm
  - Gate
```

### prompts.yaml (required)

Genre-specific instructions appended to each agent's system prompt. Keep these focused on tone and genre rules — the base prompts handle mechanics.

```yaml
narrator: |
  You narrate a gritty low fantasy world. Magic is rare and feared.
  Describe mud, cold, hunger. No gleaming towers or benevolent wizards.
combat: |
  Combat is brutal and quick. Wounds fester. Armor dents.
  No flashy spell effects — a fireball is a terrifying anomaly.
npc: |
  NPCs are suspicious of strangers. Trust is earned slowly.
  Dialogue reflects class, education, and regional dialect.
world_state: |
  Track resources: food, water, shelter, coin. Weather matters.
  Disease and infection are real threats.
```

### archetypes.yaml (optional)

NPC templates the NPC agent can draw from. Each archetype defines personality, typical stats, and dialogue quirks.

```yaml
- name: Grizzled Veteran
  description: Scarred soldier who's seen too many campaigns
  personality_traits: [cynical, loyal, practical]
  typical_classes: [Fighter, Ranger]
  dialogue_quirks:
    - Ends sentences with "...not that it matters"
    - References old battles nobody else remembers
```

### char_creation.yaml (optional)

Scenes for the CharacterBuilder state machine. Each scene presents narration and choices that shape the character.

```yaml
- id: origins
  title: Where You Come From
  narration: |
    The smell of salt and rotting fish. Or was it woodsmoke
    and pine resin? Every soul in the Reach has a beginning...
  choices:
    - label: Coastal village
      description: You grew up mending nets and dodging tide.
      mechanical_effects:
        race_hint: Human
        background: fisher
    - label: Mountain hold
      description: Stone and silence. The dwarves taught you patience.
      mechanical_effects:
        race_hint: Dwarf
        background: miner
  allows_freeform: true
```

**Scene fields:**
- `id` — unique identifier, referenced by tests
- `title` — displayed to the player
- `narration` — read aloud or displayed before choices
- `choices` — structured options with `mechanical_effects`
- `allows_freeform` — if true, player can type instead of picking a choice

**Mechanical effects** recognized by the CharacterBuilder:
- `race_hint` — suggests a race (validated against `rules.yaml`)
- `class_hint` — suggests a class (validated against `rules.yaml`)
- `personality_trait` — appended to character personality
- `background` — stored in character backstory

## Creating a New Genre Pack

1. Create a directory: `genre_packs/your_genre/`
2. Add the four required files: `pack.yaml`, `lore.yaml`, `rules.yaml`, `prompts.yaml`
3. Optionally add `archetypes.yaml`, `char_creation.yaml`, `visual_style.yaml`, `voice_presets.yaml`
4. Test it: `python -m pytest -k "genre"` (loader tests validate structure)
5. Run it: `sidequest --genre your_genre`

All models use `extra="allow"`, so you can add custom fields to any YAML file without breaking validation. This lets genre packs carry pack-specific data that custom agents or plugins can read.

## Validation

The `GenrePackLoader` validates:
- Pack name is alphanumeric (no path traversal)
- Required files exist
- YAML parses without errors
- Content matches Pydantic model schemas
- Missing optional files default gracefully (empty lists/objects)

Validation errors name the specific file and field that failed.
