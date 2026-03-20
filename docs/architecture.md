# Architecture

## Overview

SideQuest runs a council of Claude AI agents that collectively act as a Narrator. One human player types actions; the system classifies intent, routes to specialist agents, and returns narration with accompanying visuals, audio, and voice.

```mermaid
graph TD
    Player -->|typed action| CLI[main.py]
    CLI --> TUI[Textual App]
    CLI --> Orchestrator

    subgraph "Agent Council"
        Orchestrator --> IntentRouter[Intent Router]
        IntentRouter -->|exploration, examine| Narrator
        IntentRouter -->|combat| Combat
        IntentRouter -->|dialogue, persuasion| NPC
        Narrator -->|JSON patch| WorldState[World State]
        Combat -->|JSON patch| WorldState
        NPC -->|JSON patch| WorldState
        WorldState -->|updated GameState| Orchestrator
    end

    subgraph "Prompt Assembly"
        PromptComposer[Prompt Composer] -->|system prompts| Orchestrator
        GenrePack -->|rules, tone, lore| PromptComposer
        SOUL[SOUL.md] -->|guiding principles| PromptComposer
    end

    subgraph "Output Pipeline"
        Narrator -->|narrative text| SceneInterpreter[Scene Interpreter]
        Combat -->|narrative text| SceneInterpreter
        NPC -->|narrative text| SceneInterpreter
        SceneInterpreter -->|StageCues| RendererPipeline[Renderer]
        RendererPipeline --> ImageGen[Image Generation]
        MusicDir[Music Director] -->|mood selection| AudioPipeline[Audio Mixer]
        AudioInterp[Audio Interpreter] -->|SFX cues| AudioPipeline
    end

    subgraph "Voice Pipeline"
        VoiceRouter[Voice Router] --> Piper[Piper TTS]
        VoiceRouter --> XTTS[XTTS]
        Piper --> VoiceMixer[Voice Mixer]
        XTTS --> VoiceMixer
    end

    TUI --> NarrativePanel[Narrative Panel]
    TUI --> PartyStatus[Party Status]
    TUI --> QuestLog[Quest Log]
    TUI --> CombatUI[Combat Mode]
    TUI --> ImagePanel[Image Panel]
    TUI --> AudioStatus[Audio Status]
```

## Component Details

### Orchestrator (`orchestrator.py`)

The hub. Receives player input, coordinates agent sessions, and manages game state updates.

- Each agent runs as a `claude` CLI process (Claude Max subscription) in one of two modes:
  - **Headless**: `claude -p` subprocesses for production use
  - **Tmux**: Visible tmux panes for debugging and evaluation
- No API keys needed — runs on the Claude Max subscription
- Manages the game loop lifecycle: startup, per-turn coordination, shutdown

### Intent Router (`agents/intent_router.py`)

LLM-based classifier that examines player input and game context to select the right agent.

| Intent | Routed To |
|--------|-----------|
| `combat` | Combat Agent |
| `dialogue` | NPC Agent |
| `exploration` | Narrator Agent |
| `examine` | Narrator Agent |
| `inventory` | World State Agent |
| `world_query` | World State Agent |
| `meta` | Narrator Agent |

### Agents (`agents/`)

Six specialist agents, each with a focused system prompt:

| Agent | File | Responsibility |
|-------|------|---------------|
| **Narrator** | `narrator.py` | Exploration, description, story progression, narrative hooks |
| **Combat** | `combat.py` | Attacks, spells, tactical decisions, initiative |
| **NPC** | `npc.py` | Dialogue, persuasion, social interaction, faction relationships |
| **World State** | `world_state.py` | State tracking via JSON patches, consistency enforcement |
| **Intent Router** | `intent_router.py` | Classifies player input to select the right agent |
| **Music Director** | `music_director.py` | Selects background music based on scene mood and context |

### Prompt Composer (`prompt_composer.py`)

Assembles structured system prompts using a three-tier rule taxonomy:

```mermaid
graph LR
    subgraph "Rule Tiers"
        Critical["Critical (MUST obey)"]
        Firm["Firm (SHOULD follow)"]
        Coherence["Coherence (style/tone)"]
    end

    Critical --> Assembly[Prompt Assembly]
    Firm --> Assembly
    Coherence --> Assembly

    GenrePack[Genre Pack Overrides] --> Assembly
    SOUL[SOUL.md Principles] --> Assembly
    GameState[Current Game State] --> Assembly

    Assembly --> SystemPrompt["System Prompt with\n&lt;before-you-respond&gt; self-check"]
```

**Critical rules** are universal (player agency, no metagaming, output format). **Firm rules** are agent-specific (living world for narrator, mechanical grounding for combat). **Coherence rules** govern style (detail weight, brevity, sensory grounding). Genre packs can override or extend any tier.

The `GamePromptComposer` adds attention-aware section assembly — positioning high-priority content where LLM attention is strongest.

### SOUL.md Parser (`soul.py`)

Parses bold-header paragraphs from `SOUL.md` into `SoulPrinciple` objects that are injected into agent prompts. Results are cached per file path. This ensures every agent session is grounded in the project's guiding principles:

- **Agency** — the player controls their character
- **Living World** — NPCs act on their own goals
- **Genre Truth** — consequences match the genre
- **Tabletop First, Then Better** — design like a DM, then leverage the medium
- **Cost Scales with Drama** — computational effort follows narrative weight
- **Diamonds and Coal** — detail signals importance

### Scene Interpreter (`scene_interpreter.py`)

Applies pattern-matching rules to narrative text and game state to produce structured `StageCue` objects that downstream pipelines consume.

```mermaid
graph LR
    NarrativeText[Narrative Text] --> SI[Scene Interpreter]
    GameState --> SI
    GenrePack --> SI
    SI --> StageCue1[StageCue: portrait]
    SI --> StageCue2[StageCue: landscape]
    SI --> StageCue3[StageCue: tactical_sketch]
```

Each `StageCue` carries a `RenderTier` that determines quality/latency tradeoffs:

| Tier | Purpose |
|------|---------|
| `tactical_sketch` | Quick combat maps |
| `scene_illustration` | Full scene art |
| `portrait` | Character close-ups |
| `landscape` | Environment panoramas |
| `text_overlay` | Text on image |
| `cartography` | Maps |

---

## Game State

### GameState (`game/state.py`)

The single source of truth for the current session. All agents read from and write patches to it.

```mermaid
classDiagram
    class GameState {
        +characters: List~Character~
        +npc_registry: NPCRegistry
        +location: str
        +time_of_day: str
        +quest_log: Dict
        +combat: CombatState
        +active_tropes: List~TropeState~
        +atmosphere: str
        +narrative_log: List
        +activate_trope()
        +progress_trope()
        +resolve_trope()
    }

    class Character {
        +name: str
        +race: str
        +char_class: str
        +level: int
        +hp / max_hp
        +stats: Dict
        +inventory: Inventory
        +narrative: NarrativeState
        +hooks: List~NarrativeHook~
        +progression: ProgressionState
    }

    class CombatState {
        +in_combat: bool
        +turn_order: List
        +current_turn: str
        +enemies: List
        +round_number: int
    }

    class TropeState {
        +trope_definition_id: str
        +status: TropeStatus
        +progression: float
    }

    GameState --> Character
    GameState --> CombatState
    GameState --> TropeState
    Character --> NarrativeHook
    Character --> ProgressionState
    Character --> Inventory
```

### Character Model (`game/character.py`)

Unified model combining narrative identity and mechanical stats:

- **Narrative hooks** — typed facts from character creation (origin, wound, goal, secret, etc.) that the narrator is authorized to reference
- **Affinity progression** — tier-based advancement (Unawakened → Novice → Adept → Master) tracked per affinity
- **Milestone progression** — narrative milestones that accumulate toward level-ups
- **Inventory** — genre-aware item management with carry limits

### Character Creation (`game/character_builder.py`)

State machine that drives character creation through genre-defined scenes:

```mermaid
stateDiagram-v2
    [*] --> IDLE
    IDLE --> IN_PROGRESS: start()
    IN_PROGRESS --> IN_PROGRESS: advance_scene()
    IN_PROGRESS --> AWAITING_FOLLOWUP: freeform input
    AWAITING_FOLLOWUP --> IN_PROGRESS: followup resolved
    IN_PROGRESS --> CONFIRMATION: all scenes complete
    CONFIRMATION --> COMPLETE: build()
    COMPLETE --> [*]
```

1. Initialize with a `GenrePack` (loads scenes from `char_creation.yaml`)
2. Walk through each scene: player picks a choice or enters freeform text
3. Choices are validated against genre rules (allowed classes, races)
4. Mechanical effects and narrative hooks accumulate
5. At confirmation, `set_name()` and `generate_stats()`, then `build()` produces a `Character`
6. Builder state serializes via `to_dict()`/`from_dict()` for mid-creation saves

---

## Genre System

### Genre Pack Structure

```mermaid
graph TD
    subgraph "Genre Pack (YAML directory)"
        Pack[pack.yaml — metadata]
        Lore[lore.yaml — world, factions, history]
        Rules[rules.yaml — mechanics, stats, classes]
        Prompts[prompts.yaml — agent prompt extensions]
        CharCreation[char_creation.yaml — creation scenes]
        Archetypes[archetypes.yaml — character templates]
        Theme[theme.yaml — UI colors and styling]
        Audio[audio.yaml — music and SFX config]
        Inventory[inventory.yaml — item tables]
        Progression[progression.yaml — leveling rules]
        VisualStyle[visual_style.yaml — image gen directives]
        VoicePresets[voice_presets.yaml — TTS per archetype]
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

    Loader --> GenrePack[GenrePack — Pydantic model]
    GenrePack --> PromptComposer
    GenrePack --> CharacterBuilder
    GenrePack --> UITheme[UI Theme]
    GenrePack --> ImagePipeline[Image Pipeline]
    GenrePack --> AudioPipeline[Audio Pipeline]
    GenrePack --> VoicePipeline[Voice Pipeline]
```

- **`GenrePack`** — Pydantic model aggregating all pack data
- **`GenrePackLoader`** — Discovers packs in `genre_packs/`, validates YAML, returns `GenrePack` instances
- Pack name validation prevents path traversal (`^[a-zA-Z0-9][a-zA-Z0-9_-]*$`)

See [genre-packs.md](genre-packs.md) for the full format and creation guide.

---

## Media Pipeline

### Image Generation (`media/`)

```mermaid
graph LR
    StageCue --> SubjectExtractor[Subject Extractor]
    SubjectExtractor --> PromptComposer2[Media Prompt Composer]
    VisualStyle[visual_style.yaml] --> PromptComposer2
    PromptComposer2 --> RendererFactory[Renderer Factory]
    RendererFactory --> SDXL[SDXL Worker]
    RendererFactory --> Flux[Flux Worker]
    SDXL --> Cache[Image Cache]
    Flux --> Cache
    Cache --> Display[Image Display]
```

- **Subject Extractor** — pulls subjects from narrative text for image prompts
- **Renderer Factory** — selects backend (SDXL or Flux) based on available hardware
- **Image Cache** — avoids regenerating identical scenes
- GPU detection auto-selects the best backend for the hardware

### Audio System (`audio/`)

Three-channel mixer with crossfade and ducking:

| Channel | Purpose |
|---------|---------|
| `music` | Background music (genre-appropriate tracks) |
| `sfx` | Sound effects triggered by game events |
| `ambience` | Environmental atmosphere loops |

- **Music Director** agent selects tracks based on scene mood
- **Audio Interpreter** extracts SFX cues from narrative text
- **Library Backend** manages pre-generated audio assets from genre packs
- **Loudnorm** normalizes volume across tracks
- **Rotator** cycles through track variations to avoid repetition

### Voice Pipeline (`voice/`)

Text-to-speech with per-character voice presets:

```mermaid
graph LR
    NarrativeText[Narrative Text] --> Parser[Voice Parser]
    Parser --> Segmenter[Text Segmenter]
    Segmenter --> Router[Voice Router]
    VoicePresets[voice_presets.yaml] --> Registry[Voice Registry]
    Registry --> Router
    Router --> Piper[Piper TTS — fast, local]
    Router --> XTTS2[XTTS — high quality]
    Piper --> Effects[Audio Effects]
    XTTS2 --> Effects
    Effects --> Mixer[Voice Mixer]
    Mixer --> Stream[Audio Stream]
```

- **Piper** — fast local TTS for responsive narration
- **XTTS** — higher-quality voice cloning for important moments
- **Effects** — pitch, reverb, and other post-processing
- **Voice Registry** — maps character archetypes to voice presets from the genre pack

---

## Communication

### Inter-Agent (`comms/`)

- **Channel** — message bus for agent-to-agent communication
- **Discord Voice** — bridges audio to Discord voice channels

### Discord Integration (`discord/`)

Full Discord bot for multiplayer sessions:

- **Bot** — Nextcord-based Discord bot
- **Channel Mirror** — maps Discord channels to game contexts
- **Perception** — per-player information filtering (asymmetric knowledge)
- **Session Recovery** — reconnects dropped sessions
- **Voice Adapter** — routes TTS output to Discord voice channels
- **Character Create/Select** — Discord UI for character management

---

## Terminal UI (`ui/`)

Textual-based TUI with dedicated widgets:

| Widget | File | Purpose |
|--------|------|---------|
| Narrative Panel | `narrative.py` | Scrolling story output with Rich markup |
| Party Status | `party_status.py` | Live HP bars and character stats |
| Quest Log | `quest_log.py` | Reactive quest tracking |
| Combat Narrative | `combat_narrative.py` | Combat-specific display |
| Turn Order | `turn_order.py` | Initiative tracker |
| Action Bar | `action_bar.py` | Combat action selection |
| Image Panel | `image_panel.py` | Inline scene art |
| Character Sheet | `character_sheet.py` | Detailed character overlay |
| Audio Status | `audio_status.py` | Now-playing music indicator |
| Session Picker | `session_picker.py` | Save/load session selection |
| Command Input | `command_input.py` | Player input with slash commands |

The layout adapts to terminal size via `responsive.py`, collapsing panels gracefully on smaller screens. UI theming is driven by the genre pack's `theme.yaml`.

---

## Render Pipeline (`renderer/`)

Orchestrates image generation with quality/latency tradeoffs:

- **RenderQueue** — async queue that processes `StageCue`s without blocking the game loop
- **Beat Filter** — suppresses redundant renders for rapid-fire actions
- **Stale Detection** — discards renders that are no longer relevant (scene has moved on)
- **Null Renderer** — no-op backend for testing and headless mode

---

## Data Flow: One Turn

```mermaid
sequenceDiagram
    participant Player
    participant Orchestrator
    participant IntentRouter
    participant Agent
    participant WorldState
    participant SceneInterpreter
    participant Renderer
    participant TUI

    Player->>Orchestrator: "I search the old chest"
    Orchestrator->>IntentRouter: classify(input, game_state)
    IntentRouter-->>Orchestrator: Intent.EXPLORATION → narrator
    Orchestrator->>Agent: send to Narrator with system prompt
    Agent-->>Orchestrator: narrative response
    Orchestrator->>WorldState: generate JSON patch
    WorldState-->>Orchestrator: updated GameState
    Orchestrator->>SceneInterpreter: interpret(narrative, state)
    SceneInterpreter-->>Orchestrator: [StageCue: scene_illustration]
    Orchestrator->>Renderer: enqueue(stage_cue)
    Orchestrator->>TUI: display narrative text
    Renderer-->>TUI: display generated image (async)
```
