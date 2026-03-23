# SideQuest — Product Requirements Document

*An AI Dungeon Master so dad can finally be a player too.*

## Problem Statement

Tabletop RPGs require someone to sacrifice their player experience to be the DM. For small groups, remote friends, or busy parents, finding a dedicated DM is the biggest barrier to playing. Existing AI DM tools are either text-adventure toys or over-engineered platforms that miss the feel of sitting around a table.

SideQuest replaces the DM with a council of coordinated AI agents, letting **everyone** be a player. One person runs the terminal, narrates for the group (via voice or typing), and the AI handles the rest — narration, NPCs, combat resolution, world tracking, and ambiance.

## Target User

**Primary:** A technically savvy tabletop RPG fan who wants to run a game for friends over Discord without being the DM. Comfortable with a terminal. Has a Mac with local ML models (Stable Diffusion, Flux).

**Secondary:** The friends watching the shared screen and participating verbally. They never touch the terminal.

## Core Experience

A **fluid, natural-language RPG session** run from a terminal. One operator dictates or types what the party does. The AI responds with narration, NPC dialogue, combat outcomes, and generated scene art — all in a rich terminal UI. No manual dice rolling, no stat lookups, no mechanical overhead. Randomness happens transparently in the background; players trust the system is fair because outcomes are logged and reviewable.

### What This Is NOT

- Not a video game. No sprites, no tile maps, no real-time anything.
- Not a D&D simulator. Not locked to any single system.
- Not networked multiplayer. One terminal, shared screen.
- Not high fantasy by default. Genre is configurable.

## Genre Agnosticism

SideQuest is not married to D&D or any specific setting. The system should support:

- **Low fantasy** (swords-and-mud, political intrigue, gritty survival)
- **Cosmic horror** (Call of Cthulhu, Lovecraftian investigation)
- **Mystery/detective** (noir, procedural, whodunit)
- **Sci-fi** (space opera, cyberpunk, post-apocalyptic)
- **Historical** (age of sail, Wild West, WWI trenches)

### Storytelling Engine (Not a Rules Engine)

SideQuest is a **collaborative storytelling system**, not an RPG simulator. The players bring the creativity (an ant bard who communicates through pheromones, the last kobold on earth constantly mistaken for a dog). The AI's job is to yes-and it, maintain consistency, and introduce complications that make the story interesting.

Key properties:

- **Narrative-first:** No dice, no stat blocks, no mechanical overhead visible to players. Ever.
- **Characters are fiction, not stats:** A character is defined by who they are, what they want, and what makes them interesting — not by numbers. The system tracks capabilities narratively ("strong but clumsy," "silver-tongued coward")
- **Invisible scaffolding:** Behind the scenes, the system maintains rough narrative weights to keep outcomes fair and surprising. Players should never feel railroaded or that the AI is cheating — but they also never see a die roll
- **Genre packs:** Swappable configuration that adjusts tone, available archetypes, NPC flavor, complication types, and narration style. A low fantasy pack produces different complications than a cosmic horror pack
- **Collaborative, not adversarial:** The AI is a co-author, not an opponent. It follows improv rules — accept what players establish, build on it, raise the stakes

## Character Creation

A blank page is intimidating. A multiple-choice quiz is boring. Character creation should feel like **a conversation with guardrails** — the genre pack provides the scaffolding, the player provides the spark.

### Flow

1. **Genre sets the menu.** The genre pack defines available archetypes, species/origins, and flavor prompts. Low fantasy might offer: Sellsword, Hedge Witch, Disgraced Noble, Wandering Monk, Ratcatcher. Cosmic horror might offer: Professor, Private Eye, Journalist, Alienist, Drifter.

2. **Player picks from a curated list, then customizes.** "You're a Sellsword — what's the one job you regret taking?" This gives structure to players who freeze at open-ended prompts, and a springboard for creative players who'll ignore the template entirely.

3. **The twist question.** Every character gets asked one unexpected question that makes them memorable. "What's the thing you're secretly afraid of?" or "What do people always get wrong about you?" This is where the ant bard and the last kobold come from — not from a stat block.

4. **AI generates a narrative summary.** Based on the player's choices and answers, the system produces a short character description in prose. No numbers. "Kael is a wiry ratcatcher from the docks who talks to his ferret like it's a person. He took this job because he owes money to the wrong people, and he's terrified of open water."

### Genre Pack Templates

Each genre pack provides:
- **Archetypes** (6-10 per genre): Not classes. Narrative starting points with flavor, not mechanics
- **Origins/Species** (where applicable): Human-only for gritty realism, weirder options for gonzo settings
- **Twist prompts** (10-20 per genre): The questions that make characters memorable
- **Tone guidance:** How the AI should voice character introductions ("gritty and terse" vs. "florid and mysterious")

### For Experienced Players

An "I know what I want" escape hatch — type a freeform description and skip the guided flow. The AI parses it into the same narrative character model.

## Architecture

### Agent Council

| Agent | Responsibility |
|-------|---------------|
| **Narrator** | Scene description, exploration, story progression, atmosphere |
| **Conflict** | Any dramatic tension — fights, chases, heists, standoffs. Narrative outcomes, not dice |
| **NPC** | All non-player character voices, social encounters, dialogue |
| **World State** | Bookkeeper — maintains canonical game state as structured data |
| **Music Director** | Ambient music/sound selection based on scene mood |
| **Perception Rewriter** | Per-player narration variants for asymmetric knowledge |

> **Note:** Image generation is handled by the Scene Interpreter + Renderer pipeline, not an agent. The "Art Director" was replaced by pattern-matching rules that produce structured `StageCue` objects.

Agents coordinate via the Orchestrator, which manages persistent `claude -p` subprocess sessions per agent. The orchestrator routes player input to the right agent based on LLM-classified intent.

### Routing

Replace keyword matching with an **LLM-based intent router**. The orchestrator reads the player's input and decides:
- Which agent(s) should handle it
- Whether multiple agents need to collaborate (e.g., combat + narrator for a dramatic fight scene)
- Whether the art director should generate an image for this moment

### State Management

- Game state is the single source of truth (structured JSON)
- World State agent is the only writer; other agents read
- State persists to disk for save/load between sessions
- State includes: characters, location, time, quest log, NPC relationships, inventory, session history

### Client Architecture

WebSocket server (`server/app.py`) streams narration chunks and game state updates to connected clients. A custom PySide6 + QWebEngineView game client is planned — see [adr-custom-game-client.md](adr-custom-game-client.md).

### Voice I/O

- **Input:** Push-to-talk walkie-talkie model planned for custom client
- **Output:** Piper TTS for fast local narration, XTTS for high-quality voice cloning. Per-character voice presets defined in genre packs.

### Image Generation

Local models, no cloud APIs:

- **Flux Dev + LoRAs** — all image generation uses Flux with genre-specific LoRA adapters

Use cases:
- Scene illustrations when entering new locations
- Character portraits during NPC introductions
- Battle scenes during combat
- Custom maps for dungeons/buildings/regions
- Generated on-demand by the Art Director agent, displayed inline in terminal

### Music / Ambiance

- Curate open-source ambient tracks by mood (tavern, combat, wilderness, horror, mystery)
- Play via system audio, switched by the Music Master agent based on scene
- Stretch: AI-generated music if a suitable local model exists

## Session Flow

```
1. Launch: `sidequest`
2. Genre/Setting selection: "Low fantasy, starting in a plague-ridden port city"
3. Character creation: Each player names their character, picks a rough archetype
4. Play begins: Narrator sets the scene, art director generates the opening image
5. Game loop:
   a. Operator dictates/types what the party does
   b. Orchestrator routes to appropriate agent(s)
   c. Agent responds with narration/dialogue/combat outcome
   d. World State updates game state
   e. Art Director generates image if warranted
   f. Music Master adjusts ambiance if mood shifted
   g. Terminal UI updates all panels
6. Save/quit: State persists for next session
```

## MVP Scope (v0.1)

### Must Have

- [ ] Narrative character model (who they are, not what stats they have)
- [ ] At least one genre pack (low fantasy)
- [ ] LLM-based intent routing (replace keyword matching)
- [ ] Narrator, Combat, NPC, World State agents with genre-aware prompts
- [ ] Session save/load (persist state to disk)
- [ ] tmux terminal UI with narrative + party status panels
- [ ] Inline image generation via SD or Flux (art director agent)
- [ ] Single-operator input (dictation via VibeWhisper or typed)
- [ ] Invisible narrative scaffolding (fair outcomes without visible mechanics)

### Should Have

- [ ] Guided character builder (genre-pack-driven templates + creative prompts)
- [ ] Music Master with curated open-source ambient tracks
- [ ] Multiple genre packs (cosmic horror, detective)
- [ ] Session history/recap ("what happened last time")
- [ ] Custom map generation

### Could Have

- [ ] Piper TTS for narration output
- [ ] Different TTS voices per NPC
- [ ] AI-generated music
- [ ] Campaign management (multiple sessions, story arcs)
- [ ] Player character sheets viewable in side panel

### Won't Have (v0.1)

- Networked multiplayer
- Web or mobile UI
- Cloud-based image/music generation
- VTT (virtual tabletop) features
- Character optimization / build planning tools

## Success Metrics

- **Session viability:** Can a group play for 2+ hours without the system breaking immersion?
- **Genre flexibility:** Can you start a Lovecraft game and a low fantasy game from the same binary?
- **Operator burden:** Does the operator feel like a player, not a tech support person?
- **Onboarding:** Can a new group go from `sidequest` to playing in under 5 minutes?

## Technical Constraints

- macOS (Apple Silicon) — primary development platform
- Python 3.11+
- Claude Max subscription (no API keys, uses `claude` CLI)
- Local ML: Stable Diffusion + Flux via diffusers/torch
- Terminal with image protocol support (iTerm2 or kitty)
- tmux for panel layout

## Design Decisions

### Art Style Consistency

Genre packs include a `style` block with positive/negative prompt suffixes and model preference. Every generated image gets these tokens appended automatically. A session base seed (stored in state) plus scene index gives reproducibility and visual coherence. Character/NPC "visual tags" (short, prompt-friendly descriptions) persist in World State and are pulled verbatim into any image featuring them. No LoRAs needed — artist/style references in the prompt suffix get 80% of the way.

### Agent Memory

Two files per save slot, both human-readable:
- **`state.json`** — structured game state (characters, location, NPCs, quest log). World State agent owns this.
- **`narrative_log.jsonl`** — append-only log of session events. Each entry: session number, acting agent, 2-3 sentence prose summary, characters involved. Cap ~200 entries; oldest compress into a "deep history" summary.

On resume, agents get `state.json` + last ~20 log entries as context. The "Previously on SideQuest..." recap is generated by feeding the last session's log entries to the Narrator. No per-agent memory stores, no vector DB, no RAG.

### Conflict Pacing: The Two-Beat Principle

Conflicts resolve in **two exchanges** by default:
- **Beat 1 — The Clash:** Opening confrontation + immediate consequences, ending with a **pivot** (new complication or forced choice).
- **Beat 2 — The Resolution:** Operator responds to the pivot, Conflict agent narrates outcome and hands back to Narrator.

Stretch to three beats for climactic moments. Compress to one for minor scuffles. The pivot between beats is the key mechanic — it gives the operator exactly one moment to react, keeping the group engaged without solo-narrating a five-round combat.

Genre modifiers: Low fantasy beats are brutal and short, injuries linger. Cosmic horror: Beat 1 is slow dread, Beat 2 is the cost of knowing. Detective: Beat 1 is confrontation, Beat 2 is what the suspect reveals.

### NPC Persistence

Persistent NPC cast inside World State JSON. Each NPC entry: name, one-line sketch, disposition, want, secret, relationships to PCs (as prose), last seen location, status, and running notes array. No stats, no loyalty scores — pure narrative data.

Cap active cast at ~15-20 named NPCs. Minor extras stay ephemeral unless player interaction promotes them. The NPC agent reads the cast and voices them; World State agent is the sole writer. Schema is genre-agnostic — content shifts with the genre pack.

### Player Agency: The "Yes, But" Principle

The AI never says "you can't do that." It says what happens when you try. Three tiers:

1. **Consistent actions (yes-and):** Fits the fiction. Narrate success with texture.
2. **Ambitious actions (yes-but):** Plausible but risky. Honor the attempt, narrate realistic consequences. "You lunge at the king — the nearest guard catches your arm mid-swing."
3. **Fiction-breaking actions (yes-and-reframe):** Contradicts established fiction. Reframe rather than block. "You leap from the rooftop, arms wide — for one terrifying second you're airborne — then you hit the awning and crash into a fish stall."

Genre packs include an **agency dial** — a prompt directive controlling how forgiving the world is. Cosmic horror: severe consequences. Pulp adventure: stunts mostly work. Detective: shortcuts backfire narratively.
