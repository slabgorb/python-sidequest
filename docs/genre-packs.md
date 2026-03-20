# Genre Packs

A genre pack is a directory of YAML files that configures the game's world, rules, tone, character creation, audio, visuals, and voice. Swap the genre pack to change the entire feel of the game — from gritty low fantasy to cosmic horror to anything you can imagine.

## Quick Start

```bash
sidequest --genre low_fantasy    # default
sidequest --genre cosmic_horror  # load a different pack
```

## How Genre Packs Work

```mermaid
graph TD
    subgraph "Genre Pack (YAML files)"
        Pack[pack.yaml]
        Lore[lore.yaml]
        Rules[rules.yaml]
        Prompts[prompts.yaml]
        CharCreation[char_creation.yaml]
        Archetypes[archetypes.yaml]
        Theme[theme.yaml]
        Audio[audio.yaml]
        Inventory[inventory.yaml]
        Progression[progression.yaml]
        VisualStyle[visual_style.yaml]
        VoicePresets[voice_presets.yaml]
    end

    Pack --> Loader[GenrePackLoader]
    Lore --> Loader
    Rules --> Loader
    Prompts --> Loader
    CharCreation --> Loader
    Archetypes --> Loader
    Theme --> Loader
    Audio --> Loader
    Inventory --> Loader
    Progression --> Loader
    VisualStyle --> Loader
    VoicePresets --> Loader

    Loader --> |validates & assembles| GenrePack[GenrePack Pydantic Model]

    GenrePack --> PromptComposer[Prompt Composer — agent system prompts]
    GenrePack --> CharBuilder[Character Builder — creation scenes]
    GenrePack --> UITheme[UI — color scheme and styling]
    GenrePack --> ImagePipeline[Image Gen — art style directives]
    GenrePack --> AudioPipeline[Audio — music, SFX, mixer config]
    GenrePack --> VoicePipeline[Voice — TTS presets per character]
```

The `GenrePackLoader` discovers packs in `genre_packs/`, validates each YAML file against its Pydantic model, and assembles a `GenrePack` object. Every downstream system — prompt assembly, character creation, UI theming, image generation, audio, and voice — reads from this single model.

## Directory Structure

Each genre pack lives in `genre_packs/<pack_name>/`:

```
genre_packs/low_fantasy/
├── pack.yaml            # Required: name, version, description
├── lore.yaml            # Required: world name, history, factions
├── rules.yaml           # Required: stat generation, allowed classes/races
├── prompts.yaml         # Required: agent prompt extensions
├── archetypes.yaml      # Optional: NPC templates
├── char_creation.yaml   # Optional: scene-driven character creation
├── theme.yaml           # Optional: UI color scheme and styling
├── inventory.yaml       # Optional: item catalog, currency, starting equipment
├── progression.yaml     # Optional: affinities, milestones, leveling
├── audio.yaml           # Optional: mood tracks, SFX library, mixer settings
├── visual_style.yaml    # Optional: image generation art direction
├── voice_presets.yaml   # Optional: TTS voice config per character/narrator
```

## File Reference

### pack.yaml (required)

Pack metadata. Used for discovery and version compatibility.

```yaml
name: Low Fantasy
version: "1.0.0"
description: Gritty, mud-and-blood realism where magic is rare and dangerous
min_sidequest_version: "0.1.0"
refine_hooks: false  # Enable LLM hook refinement during character creation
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

Factions drive NPC behavior and relationship dynamics. Disposition affects how NPCs from that faction initially react to the player.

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

The `magic_level` setting influences how the combat and narrator agents treat magic — in `low`, spells are rare and feared; in `high`, magic is commonplace.

### prompts.yaml (required)

Genre-specific instructions appended to each agent's system prompt via the three-tier prompt composer. Keep these focused on tone and genre rules — the base prompts handle mechanics.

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
- `id` — unique identifier
- `title` — displayed to the player
- `narration` — read aloud or displayed before choices
- `choices` — structured options with `mechanical_effects`
- `allows_freeform` — if true, player can type a custom answer instead of picking a choice

**Mechanical effects** recognized by the CharacterBuilder:
- `race_hint` — suggests a race (validated against `rules.yaml`)
- `class_hint` — suggests a class (validated against `rules.yaml`)
- `personality_trait` — appended to character personality
- `background` — stored in character backstory
- `relationship` — creates a narrative hook of type RELATIONSHIP
- `goals` — creates a narrative hook of type GOAL
- `equipment_hints` — creates a narrative hook of type POSSESSION

### theme.yaml (optional)

UI color scheme for the Textual TUI. Colors are CSS hex values.

```yaml
primary: '#8B7355'      # Main accent color
secondary: '#6B4423'    # Secondary accent
accent: '#CD853F'       # Highlights and interactive elements
background: '#1a1a1a'   # App background
surface: '#2d2d2d'      # Panel/card backgrounds
text: '#d4c5a9'         # Body text color
border_style: heavy     # Border rendering style
```

### inventory.yaml (optional)

Item catalog, currency system, and starting equipment per class.

```yaml
currency:
  name: gold
  denominations: [copper, silver, gold]

item_catalog:
  - id: sword_iron
    name: Iron Sword
    description: A sturdy iron longsword, the backbone of any militia.
    category: weapon        # weapon | armor | consumable | tool | treasure
    value: 25
    weight: 2.0
    rarity: common          # common | uncommon | rare | legendary
    power_level: 2
    tags: [melee, blade, one-handed]
    lore: Standard-issue for town guards and travelling sellswords.
    narrative_weight: 0.2   # 0.0–1.0, controls detail level (Diamond/Coal)

starting_equipment:
  fighter: [sword_iron, leather_armor_worn, healing_poultice]
  rogue: [dagger_iron, leather_armor_worn, rope_hemp]

starting_gold:
  fighter: 50
  rogue: 40

philosophy:
  carry_limit: 30
  restricted_categories: []
  progression_gates: {}
```

The `narrative_weight` field implements the Diamond and Coal principle — items with high narrative weight get richer descriptions. A torch (0.0) is mentioned in passing; a mysterious silver amulet (0.6) gets attention.

### progression.yaml (optional)

Leveling and advancement system. SideQuest uses an affinity-based progression where characters grow through what they actually do, not XP tables.

```yaml
affinities:
  - name: "Iron"
    description: "Combat prowess, physical dominance, martial skill"
    triggers:
      - "melee combat"
      - "weapon training"
      - "physical feats of strength"
      - "defending allies in battle"
    tier_thresholds: [5, 12, 25]   # actions needed: Novice, Adept, Master

milestone_categories:
  - "survival"
  - "discovery"
  - "connection"
  - "sacrifice"
  - "triumph"
  - "revelation"

milestones_per_level: 3    # narrative milestones needed to level up
max_level: 10

level_bonuses:
  stat_points: 1
  hp_bonus: "class_based"

wealth_tiers:
  - max_gold: 0
    label: "destitute"
  - max_gold: 50
    label: "modest"
  - max_gold: 200
    label: "comfortable"
  - max_gold: 1000
    label: "wealthy"
```

Affinities advance through tiers (Unawakened → Novice → Adept → Master) as the character performs relevant actions. The AI tracks these naturally — fight enough and your Iron affinity grows.

### audio.yaml (optional)

Music, sound effects, and mixer configuration. See also [genre-pack-audio.md](genre-pack-audio.md) for the full audio guide.

```yaml
mood_tracks:
  exploration:
    - path: audio/music/exploration.ogg
      title: "Wanderer's Path"
      bpm: 90
  combat:
    - path: audio/music/combat.ogg
      title: "Steel and Mud"
      bpm: 140
  tension:
    - path: audio/music/tension.ogg
      title: "Shadows Gather"
      bpm: 70
  tavern:
    - path: audio/music/tavern.ogg
      title: "The Merry Minstrel"
      bpm: 120

sfx_library:
  sword_clash:
    - audio/sfx/sword_clash.ogg
    - audio/sfx/sword_slash.ogg
  door_creak:
    - audio/sfx/door_creak.ogg
    - audio/sfx/door_creak_2.ogg

creature_voice_presets:
  dragon:
    creature_type: dragon
    description: "Deep, rumbling voice with cavernous reverb"
    pitch: 0.6
    rate: 0.8
    effects:
      - type: reverb
        params: { room_size: 0.8 }
      - type: lowpass_filter
        params: { cutoff_frequency_hz: 2000 }

mixer:
  music_volume: 0.4
  sfx_volume: 0.7
  voice_volume: 1.0
  duck_music_for_voice: true
  duck_amount_db: -12.0
  crossfade_default_ms: 3000
```

Provide multiple tracks per mood to avoid repetition — the rotator cycles through variations. SFX entries with multiple paths get random selection for natural variation.

### visual_style.yaml (optional)

Art direction for image generation (SDXL and Flux backends).

```yaml
# Appended to every image generation prompt
positive_suffix: >-
  watercolor painting on rough paper, soft washes,
  visible paper texture, warm muted palette

# Always excluded from generation
negative_prompt: >-
  photorealistic, glossy, 3d render, digital art,
  smooth skin, airbrushed, photograph, sharp focus

preferred_model: sdxl    # sdxl | flux
base_seed: 42            # Combined with scene hash for reproducibility

# Per-location art direction (must fit in CLIP's 77-token budget)
visual_tag_overrides:
  tavern: "low timber beams, tallow candles, scarred tables, hearth shadow"
  forest: "gnarled trees, twisted branches, mist, undergrowth, crows on dead boughs"
  dungeon: "stone corridors, arched ceiling, torchlight, dripping water, iron fixtures"
```

Keep `positive_suffix` under ~40 tokens and `negative_prompt` under ~45 tokens — SDXL uses CLIP with a 77-token limit, and the scene subject needs room.

### voice_presets.yaml (optional)

Text-to-speech voice configuration for the narrator and NPC characters.

```yaml
# Narrator voice — used for all non-dialogue text
narrator:
  model: en_US-lessac-high    # Piper ONNX voice name
  pitch: 1.0
  rate: 0.95
  effects:
    - type: compressor
      params: { threshold_db: -20 }
    - type: reverb
      params: { room_size: 0.15 }

# Per-character voice presets
characters:
  Grizzled Veteran:
    model: en_US-ryan-high
    pitch: 0.85
    rate: 0.9
    effects:
      - type: lowpass_filter
        params: { cutoff_frequency_hz: 5000 }
      - type: compressor
        params: { threshold_db: -15 }

# Reusable effects presets for environment-based audio
effects_presets:
  cavern:
    effects:
      - type: reverb
        params: { room_size: 0.85 }
      - type: lowpass_filter
        params: { cutoff_frequency_hz: 3000 }
  whisper:
    effects:
      - type: highpass_filter
        params: { cutoff_frequency_hz: 300 }
      - type: gain
        params: { gain_db: -4 }
```

Available effect types: `reverb`, `compressor`, `gain`, `lowpass_filter`, `highpass_filter`. The effects chain uses pedalboard for processing.

---

## Creating a New Genre Pack

### Step 1: Create the directory

```bash
mkdir genre_packs/your_genre
```

Pack names must be alphanumeric with underscores/hyphens only (`^[a-zA-Z0-9][a-zA-Z0-9_-]*$`).

### Step 2: Start with the required files

Create these four files first — the game won't load without them:

1. **`pack.yaml`** — Name your pack and describe its tone in one sentence
2. **`lore.yaml`** — Build your world: name, history, geography, factions
3. **`rules.yaml`** — Set mechanical constraints: stat generation, allowed classes/races, magic level
4. **`prompts.yaml`** — Write agent instructions that establish your genre's tone

### Step 3: Add character creation scenes

Write `char_creation.yaml` with scenes that let players discover their character through narrative choices. Each scene should:
- Set the mood with evocative narration
- Offer 2–4 choices with `mechanical_effects`
- Enable `allows_freeform: true` for scenes where creativity matters

### Step 4: Define your aesthetic

- **`theme.yaml`** — Pick colors that match your genre's mood
- **`visual_style.yaml`** — Write art direction prompts for image generation
- **`voice_presets.yaml`** — Configure voice models and effects for your narrator and key NPCs

### Step 5: Add content

- **`archetypes.yaml`** — NPC templates with personality traits and dialogue quirks
- **`inventory.yaml`** — Items, currency, starting equipment appropriate to your setting
- **`progression.yaml`** — Affinities that match your genre (magic schools? combat styles? social skills?)
- **`audio.yaml`** — Music tracks and sound effects for each mood

### Step 6: Test and run

```bash
# Validate the pack loads correctly
python -m pytest -k "genre"

# Play it
sidequest --genre your_genre
```

### Tips for Genre Pack Design

- **Tone consistency** — Every file should reinforce the same mood. If your lore is dark, your prompts should be dark, your music should be dark, your item descriptions should be dark.
- **Use the existing low_fantasy pack as a template** — Copy it and modify rather than starting from scratch.
- **Prompts are the most important optional file** — Even without audio or visuals, good prompts completely change the game's feel.
- **Narrative weight matters** — Use `narrative_weight` on items to tell the AI what deserves attention. A mysterious artifact (0.8) should get more description than a mundane torch (0.0).
- **Voice effects sell the world** — A cavern reverb preset or a whispering effect does more for immersion than paragraphs of description.

## Validation

The `GenrePackLoader` validates:
- Pack name is alphanumeric (no path traversal)
- Required files exist
- YAML parses without errors
- Content matches Pydantic model schemas
- Missing optional files default gracefully (empty lists/objects)

Validation errors name the specific file and field that failed.

All models use `extra="allow"`, so you can add custom fields to any YAML file without breaking validation. This lets genre packs carry pack-specific data that custom agents or plugins can read.
