# Features

## AI-Powered Narration

SideQuest runs a council of specialized AI agents that collectively act as a Narrator. Each agent handles a different aspect of the game:

- **Narrator Agent** — Describes the world, drives story progression, and plants narrative hooks that pull you into the next scene
- **Combat Agent** — Manages fights with tactical awareness — initiative, positioning, weapon mechanics, and dramatic pacing
- **NPC Agent** — Voices every character you meet, each with their own personality, goals, and agenda
- **World State Agent** — Keeps the world consistent — tracks locations, time, weather, faction relationships, and consequences
- **Intent Router** — Automatically figures out whether you're exploring, fighting, or talking, and sends your action to the right agent
- **Music Director** — Selects background music that matches the current mood — tense tracks for danger, warm tavern music for rest

You don't need to think about any of this. Just type what your character does. The system handles the routing.

## Genre Pack System

One game engine, infinite worlds. Genre packs are swappable configuration directories that completely change the game's setting, tone, rules, and feel:

- **Lore** — World name, history, geography, factions, cosmology
- **Rules** — Allowed classes and races, magic level, stat generation, banned spells
- **Character Creation** — Narrative scenes that shape your character through story choices
- **NPC Archetypes** — Templates for the kinds of characters you'll meet
- **Items and Inventory** — Weapons, armor, tools, currency, and starting equipment
- **Progression** — How your character grows (affinities, milestones, leveling)
- **Art Style** — Visual direction for generated scene art
- **Music and Sound** — Mood tracks, sound effects, and mixer settings
- **Voice** — TTS voice presets for the narrator and each NPC archetype
- **UI Theme** — Color scheme that matches the genre's aesthetic

Switch genres with `--genre` and the entire game transforms. See [genre-packs.md](genre-packs.md) to create your own.

## Character Creation

Character creation is a narrative experience, not a spreadsheet. The genre pack defines scenes — short story moments where your choices reveal who your character is:

- Pick from offered choices or type your own freeform answers
- Each choice carries mechanical effects (race hints, class hints, personality traits)
- Narrative hooks are extracted from your answers — things like origin stories, personal wounds, goals, debts, and secrets that the narrator can weave into the story later
- Stats are generated based on genre rules (point buy, dice rolls, or standard array)

## Living World

NPCs aren't quest dispensers. They have their own goals, plans, and relationships:

- Faction members act according to their faction's agenda
- NPCs can refuse, lie, leave, attack, or die without asking your permission
- The world advances between scenes — if you rest for three days, things happen without you
- Villain plans progress on their own timeline
- Relationships evolve based on your actions

## Affinity-Based Progression

No XP grind. Characters grow through what they actually do:

- **Affinities** advance through natural play — each genre pack defines its own set (e.g., Iron, Shadow, Lore, Wild, Faith, Silver Tongue in Low Fantasy)
- Perform enough combat actions and your combat affinity grows from Unawakened through Novice, Adept, and Master
- **Milestones** — narrative achievements (survival, discovery, sacrifice, triumph) accumulate toward level-ups
- Items can evolve and gain names through use — a sword used in enough battles earns a title

## Server/Client Architecture

SideQuest runs as a WebSocket server that streams narration, game state updates, and media to connected clients:

- **Streaming narration** — response chunks arrive in real-time as the AI generates them
- **Game view updates** — character sheet, inventory, quest log, and map push to clients after each turn
- **Multiplayer support** — multiple players connect simultaneously with barrier-sync turn coordination
- **Perception rewriting** — each player can receive a different version of narration based on their character's senses (blinded, charmed, etc.)
- **Turn modes** — FREE_PLAY (immediate), STRUCTURED (blind simultaneous for combat), CINEMATIC (narrator-paced)

The React web client (`client/`) provides the game UI — narrative view, character sheet, inventory, party panel, map overlay, and audio controls. Local Whisper STT runs in the browser via Transformers.js + WebGPU for voice input. WebRTC enables peer-to-peer voice chat between players.

## Image Generation

Scene art generated on the fly, styled to match the genre:

- **Flux Dev + LoRAs** — all image generation uses Flux with genre-specific LoRA adapters
- Seven render tiers with different quality/latency tradeoffs: tactical sketches, scene illustrations, portraits, landscapes, text overlays, maps, and fog-of-war overlays
- **Beat filter** — only generates art for narratively significant moments (location changes, combat, character introductions), skips mundane actions
- Genre packs define art direction (watercolor for low fantasy, neon for cyberpunk, etc.)
- Per-location visual overrides for consistent environmental art
- SHA256-keyed image cache with LRU eviction prevents regenerating identical scenes

## Audio System

Three-channel audio mixer with intelligent music selection:

- **Music** — Genre-appropriate background tracks selected by the Music Director agent based on scene mood (exploration, combat, tension, tavern, mystery, sorrow, rest)
- **Sound Effects** — Triggered by game events (sword clashes, door creaks, footsteps, coin drops) with random variation from multiple sound files
- **Ambience** — Environmental atmosphere loops
- Crossfade between tracks for smooth transitions
- Automatic ducking — music volume drops when voice or important SFX play
- Track rotation to avoid repetition

## Voice / Text-to-Speech

Every character has a unique voice:

- **Kokoro TTS** — Primary engine with 54 built-in voices, 24kHz streaming synthesis, and voice blending for custom characters
- **Piper TTS** — Fast local fallback for graceful degradation
- Per-character voice presets with pitch, rate, and effects (reverb, compression, EQ)
- Environment-aware effects — cavern reverb, outdoor openness, tavern warmth, whisper mode
- Creature voice presets (dragons get deep rumbles, goblins get chittering squeaks)
- Narration voice distinct from dialogue voices
- TTS audio streamed to React client over WebSocket

## Multiplayer

WebSocket-based multiplayer with barrier-sync turns:

- Multiple players connect to the same game server
- **Adaptive batching** — actions collected with a timer that scales by player count (3s for 2-3 players, 5s for 4+)
- **Perception rewriting** — characters with status effects (blinded, charmed, dominated) receive altered narration reflecting what their character actually perceives
- **Turn modes** — narrator can switch between free play, structured (blind simultaneous submissions for combat), and cinematic (narrator-paced scene transitions)

## Cinematic Chase Engine

First-class chase system that treats chases as a primary dramatic engine, not a combat sidebar:

- **Beats, not physics** — decisions resolve chases, not dice loops or distance math
- **Lead as a single transparent variable** — pursuer wants 0, runner wants the goal. Both sides see where they stand.
- **Multi-actor** — driver + crew each act per beat. Gunner fires, mechanic patches, support assists.
- **Rig-as-participant** — vehicle stats (Speed, Armor, HP, Fuel, Maneuver) feed into beat resolution with 4 visible damage tiers (Pristine → Cosmetic → Failing → Skeleton → Wreck)
- **Terrain changes the math** — open road favors speed, cramped streets favor maneuverability
- **Cinematic narration** — camera angles (wide, close, chaos, breath) and lead-aware rendering. A chase at lead 2 narrates differently than the same beat at lead 8.
- **Pacing integration** — chase scenes register as "heavy" in the scene weight system, preventing back-to-back high-intensity scenes. Quiet follows loud.
- **Chase modes** — foot, mounted, and vehicular chases, each with genre-appropriate vocabulary

## Save/Load

Full game persistence:

- Auto-save after every turn with versioned backups (`backups/v1/`, `v2/`, etc.)
- Save and resume sessions via `/save` command
- Game state includes characters, location, quests, combat state, inventory, tropes, cartography, and more
- Append-only narrative log (`narrative_log.jsonl`) for session recaps

## Commands

In-game commands for quick access:

| Command | Description |
|---------|-------------|
| `/status` | View your character sheet and party status |
| `/save` | Save current game state |
| `/map` | Display the world map |
| `/inventory` | View your inventory |
| `/stats` | View character stats |
| `/tone` | Adjust genre alignment axes |
| `/help` | List available commands |
