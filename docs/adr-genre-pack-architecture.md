# ADR: Genre Packs — Swappable YAML Directories That Configure Everything

**Status:** Accepted
**Date:** 2026-03-20 (retrospective)

## Context

SideQuest is a genre-agnostic game engine. The same agent council, orchestrator, renderer, and audio pipeline should power low fantasy, space opera, horror, or any other genre. But every genre needs different:
- Lore, factions, history
- Character creation scenes
- Game rules (magic level, combat style)
- Agent prompt extensions (tone, style)
- UI theming (colors, fonts)
- Visual style (image gen prompts)
- Audio (mood tracks, SFX)
- Voice presets (per-archetype TTS)
- Inventory (item tables, carry limits)
- Progression (leveling rules)

This is too much configuration for a single settings file. It's also too coupled to scatter across code.

## Decision

**A genre pack is a directory of YAML files, one per concern, loaded into a unified `GenrePack` Pydantic model by `GenrePackLoader`. The `--genre` CLI flag selects the active pack.**

### Directory Structure

```
genre_packs/low_fantasy/
├── pack.yaml             # Metadata: name, description, version
├── lore.yaml             # World name, history, cosmology, factions
├── rules.yaml            # Mechanics: stats, classes, races, magic level
├── prompts.yaml          # Agent prompt extensions + rule tier overrides
├── char_creation.yaml    # Character creation scenes
├── archetypes.yaml       # Pre-built character templates
├── theme.yaml            # UI colors and styling
├── audio.yaml            # Music themes, SFX library, mixer settings
├── visual_style.yaml     # Image generation style directives
├── voice_presets.yaml    # TTS voice assignments per archetype
├── inventory.yaml        # Item catalog, carry limits
├── progression.yaml      # Leveling rules, affinity tiers
├── topology.yaml         # World map graph (nodes + edges)
├── tropes.yaml           # Genre trope definitions and stages
└── audio/                # Pre-generated audio assets
    ├── music/            # Theme family .ogg files
    └── sfx/              # Sound effect .ogg files
```

### Loading Architecture

```python
class GenrePackLoader:
    def discover(self) -> list[str]:
        """Find pack directories in genre_packs/"""
        # Validates directory names: ^[a-zA-Z0-9][a-zA-Z0-9_-]*$
        # Prevents path traversal attacks

    def load(self, name: str) -> GenrePack:
        """Load and validate a named genre pack"""
        # 1. Read each YAML file (missing files get defaults)
        # 2. Validate against Pydantic models
        # 3. Resolve audio/image asset paths
        # 4. Return unified GenrePack object
```

### Pydantic Model Hierarchy

```
GenrePack
├── PackMetadata (name, description, version)
├── Lore (world_name, history, cosmology, geography, factions, fragments)
├── RulesConfig (stats, classes, races, magic_level, custom_rules)
├── PromptsConfig (agent_prompts, rule_tiers, prompt_weights)
├── CharCreationConfig (scenes with choices, effects, hooks)
├── ArchetypesConfig (pre-built character templates)
├── ThemeConfig (colors, styling)
├── AudioConfig (themes, mood_tracks, sfx_library, mixer settings)
├── VisualStyleConfig (style directives per render tier)
├── VoicePresetsConfig (archetype → voice model + params)
├── InventoryConfig (item catalog, carry limits)
├── ProgressionConfig (levels, affinity tiers, milestones)
├── TopologyConfig (world map nodes + edges)
└── TropesConfig (genre trope definitions)
```

### Consumers

Every major subsystem reads from GenrePack:

| Subsystem | Reads From |
|-----------|------------|
| PromptComposer | `prompts`, `lore`, `rules` |
| CharacterBuilder | `char_creation`, `rules`, `archetypes` |
| SceneInterpreter | `visual_style` |
| Renderer | `visual_style` |
| AudioInterpreter | `audio` (themes, SFX) |
| MusicDirector | `audio` (moods, themes) |
| VoiceRouter | `voice_presets` |
| TUI theming | `theme` |
| Inventory system | `inventory`, `rules` |
| Progression system | `progression` |
| Cartography | `topology` |
| TropeEngine | `tropes` |

### Design Principles

**1. Convention over configuration.** Every YAML file has sensible defaults. A minimal genre pack can be just `pack.yaml` + `lore.yaml` + `rules.yaml`. Everything else is optional.

**2. One file per concern.** Audio config doesn't bleed into rules. Visual style doesn't mix with lore. Each file is independently editable.

**3. Assets live with the pack.** Audio files are in `audio/`, not in a shared asset directory. This makes packs self-contained and distributable.

**4. Validation at load time.** Pydantic catches type errors, missing required fields, and invalid values when the pack loads — not at runtime when the game is in progress.

**5. No code in packs.** Packs are pure data (YAML + assets). Behavioral customization happens through prompt extensions and rule overrides, not Python code.

## Alternatives Considered

**1. Single monolithic config file**
Rejected. A 1000-line YAML file is unmanageable. Separate files per concern enable focused editing.

**2. Python-based pack configuration**
Rejected. Code in packs would be a security risk and make pack creation harder for non-programmers.

**3. Database-backed pack storage**
Rejected. YAML files are version-controllable, diffable, and require no infrastructure.

**4. Pack inheritance (child pack extends parent)**
Considered for future. Would allow "dark fantasy" to extend "low fantasy" and override only what differs. Not implemented yet — current pack count doesn't justify the complexity.

## Consequences

**Positive:**
- Total genre separation — changing the `--genre` flag swaps the entire game personality
- Packs are self-contained and distributable (YAML + assets in one directory)
- Pydantic validation catches errors at load time
- Convention-over-configuration means minimal packs are easy to create
- No code execution risk from packs

**Negative:**
- Many YAML files per pack — new pack creation has a learning curve
- Pydantic model changes require migrating all existing packs
- Binary assets (audio, images) bloat pack size and git history
- No pack inheritance — common elements must be duplicated across packs
