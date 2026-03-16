---
stepsCompleted: ['step-01-init', 'step-02-discovery', 'step-03-success', 'step-04-journeys', 'step-05-domain-skipped', 'step-06-innovation', 'step-07-project-type', 'step-08-scoping', 'step-09-functional', 'step-10-nonfunctional', 'step-11-polish']
inputDocuments:
  - docs/prd.md
  - docs/architecture.md
workflowType: 'prd'
documentCounts:
  briefs: 0
  research: 1
  projectDocs: 2
classification:
  projectType: discord_bot_integration
  domain: gaming
  complexity: medium
  projectContext: brownfield
---

# Product Requirements Document — Discord Multiplayer Integration

**Author:** Keith Avery
**Date:** 2026-03-16

## Executive Summary

SideQuest is an AI Dungeon Master powered by coordinated Claude agents. Currently it runs as a single-operator CLI — one person types for the group while others watch a shared screen. Discord integration makes every player a first-class participant with their own input and their own view of the game.

**The differentiator:** Invisible asymmetric information. The bot sends each player a DM containing shared narration plus optional personal content (secrets, character-specific observations). No player can tell whether another player received extra information. Combined with blind simultaneous action submission (barrier-sync), this creates scenarios impossible at a physical table — genuinely independent decisions with genuinely hidden knowledge.

**Target users:** Keith Avery + son + 2 friends. Sunday sessions, 12-2 PM. Hobby project running on a local Mac with Claude Max Pro.

**Framing:** Discord is the primary multiplayer frontend, not a bolt-on. The TUI remains for solo play. Both are presentation layers over the same game engine.

## Success Criteria

### User Success

| Criterion | Threshold |
|-----------|-----------|
| Independent input | Each player submits actions from their own Discord client without blocking others |
| Asymmetric information | Bot delivers different narrative content to different players via DM, invisible to others |
| Session stability | 2-hour session completes with at most 1 restart |
| Onboarding | New player goes from Discord invite to playing in under 5 minutes |
| Images in Discord | Scene illustrations, thumbnails, and maps appear inline in DMs |
| Barrier-sync turns | Game waits for all players to submit before advancing; no player rushed or forgotten |

### Technical Success

| Criterion | Threshold |
|-----------|-----------|
| Player cap | 4 concurrent players (MVP) |
| Runs locally | Single Mac (Apple Silicon), no cloud infra beyond Claude Max Pro |
| Turn state engine | Tracks per-player submission status; advances only when all ready |
| Image delivery | Scene images, thumbnails, NPC portraits embed in player DMs |
| Map command | `/map` slash command lets any player pull up current map on demand |

### Business Success

| Criterion | Threshold |
|-----------|-----------|
| Personal use | Keith + son + friends enjoy Sunday sessions via Discord |
| No ongoing cost | Runs on existing hardware + existing Claude Max Pro subscription |

## User Journeys

### Journey 1: Host Starts Sunday Game (Host — Happy Path)

Keith opens his Mac at 11:50 AM. He runs `sidequest --discord`. The bot comes online in his Discord server, posting a "SideQuest is ready — react to join" message in `#slabgorb`. His son and two friends react. Keith types `/start` — the bot loads last week's save, sends each player a DM with a "Previously on..." recap and their character confirmation. The game begins.

For two hours, players DM the bot with their actions. The bot sends each player a DM per turn: shared narration with embedded scene images, plus any personal content for that player. When the game needs all players to act, it collects inputs via barrier-sync — nobody sees anyone else's action until all are in. At 2 PM, Keith types `/save`. Session persists.

**Requirements revealed:** Bot startup from CLI, player join flow, session save/load, barrier-sync turns, DM-based narration, image embedding, slash commands.

### Journey 2: Player Receives Secret Information (Player — Asymmetric Info)

The party enters a ruined temple. Each player's DM shows the scene description and a generated image. One player — whose character has arcane knowledge — gets an additional personal block: "You recognize the symbols on the altar. This is a binding circle for a demon, and it's been recently used. The others don't notice."

That player decides: share the info or keep it secret. The other players' DMs contained only the shared block — they have no way to know a personal block was sent.

**Requirements revealed:** Per-player DM routing, narrative context awareness, invisible personal block delivery.

### Journey 3: Bot Crashes Mid-Session (Host — Recovery)

It's 1:15 PM. The bot stops responding. Keith checks his terminal, sees the error. He restarts: `sidequest --discord`. The bot reconnects, loads the auto-saved state, and sends each player a DM: "Sorry about that — where were we?" Players re-react to rejoin. Total downtime: under 2 minutes. No editor opened, no bugs debugged.

**Requirements revealed:** Auto-save after each turn, graceful reconnection, state recovery without data loss, no code fixes required during session.

### Journey 4: New Player Joins (Player — Onboarding)

Keith's friend's kid wants to play. Keith sends a Discord invite. They join the server, react to the join message. The bot DMs them: "Welcome! Let's create your character." The CharacterBuilder runs in DMs — genre-appropriate questions, archetype selection, the twist question. In 3-4 minutes they have a character. The bot announces them to `#slabgorb` with a generated portrait.

**Requirements revealed:** Character creation via DM, new player mid-campaign join, character portrait generation.

### Journey Requirements Traceability

| Capability | Journeys |
|------------|----------|
| Bot startup from CLI with Discord connection | J1, J3 |
| Player join via reaction | J1, J3, J4 |
| Session save/load/auto-save | J1, J3 |
| Barrier-sync turn management | J1 |
| DM-based narration (shared + personal blocks) | J1, J2 |
| Image embedding in DMs | J1, J2 |
| Per-player personal block routing | J2 |
| Graceful crash recovery | J3 |
| Character creation via DM | J4 |
| `/start`, `/save`, `/map` slash commands | J1 |

## Innovation & Novel Patterns

### 1. Invisible Asymmetric Information

Physical tabletop RPGs can pass notes, but the social signal of note-passing is visible. Discord DMs eliminate this signal — players cannot tell whether another player received secret information. No existing Discord RPG bot (Avrae, RPBot, TupperBox) implements narrative-aware per-player information routing.

### 2. Blind Simultaneous Action (Barrier-Sync)

In turn-order systems, "simultaneous" actions are a lie — Player B sees Player A's action before submitting. Barrier-sync collects all inputs blind. When two players reach for the same artifact, or one betrays the party while another covers their back, those decisions are genuinely independent. Like estimation poker — reveal only after everyone commits.

Combined with asymmetric info: Player A knows the artifact is cursed (via personal block), Player B doesn't. Both submit blind. The narration reveals consequences.

### 3. Multi-Agent AI DM via Discord

Existing RPG bots are command-response tools. SideQuest coordinates specialized AI agents (narrator, combat, NPC, world state) behind one bot identity. The player interacts with one bot; the orchestrator routes to the right agent(s).

### Validation & Risk

**Validation:** Weekly Sunday playtesting. Does asymmetric info + blind action create genuinely different player experiences in the same scene?

**Primary risk:** AI must correctly determine which player gets what information based on character state. Mitigation: prompt engineering with full game state context, validated through playtesting.

## Technical Architecture

### Message Delivery Model

Each player's DM is the primary game view. The delivery pipeline per turn:

1. **One LLM call** produces the "true" narration — what actually happened in the scene.
2. **Status check** — each character is checked for perception-altering statuses (blinded, charmed, etc.).
3. **Unaffected players** receive the true narration verbatim (most turns, this is everyone).
4. **Affected players** get a rewritten version via a second LLM call that interprets how their status alters perception. A charmed character sees a different reality, not the same reality with a footnote.

Statuses are open-ended strings on the character model. The rewrite agent interprets them — no hardcoded status logic. Cost scales with drama: most turns are one call; turns with active statuses add one call per affected player.

`#slabgorb` optionally mirrors the true narration for spectators/recap.

### Hosting & Server

- Foreground process with logs: `sidequest --discord`
- Runs on host's Mac (Apple Silicon), no daemon/background service
- Uses existing `#slabgorb` text channel and voice channels — no programmatic channel creation

### Command Interface

- **Slash commands:** `/start`, `/save`, `/map`, dice/random mechanics
- **Natural language via DM:** Player actions ("I search the altar")

### Character Management

- Manual selection at session start — no persistent Discord-user-to-character binding
- One player can run multiple characters (e.g., absent player's character)
- Character state persists in game save; player assignment is ephemeral

### State Persistence

- Game state: existing `GameState` save/load (persists between sessions)
- Discord state: ephemeral per session (DM channel IDs, player-character mapping)

### Audio Infrastructure (Existing)

Built and available for Phase 2 Discord adapter:
- `AudioMixer` — 3-channel pygame.mixer with ducking and crossfade (done)
- `AudioInterpreter` — narrative-to-AudioCue extraction (done)
- `AudioCue` model + genre pack audio schema (done)
- Voice synthesis: Piper TTS + XTTS v2 (zero-shot voice cloning)
- Voice router, streaming synthesis, effects chain, dialogue parser
- Remaining: library backend, audio queue, orchestrator hookup, Discord voice adapter

### Design Decision: Voice Narration Length

Full rich text works in DMs — players read at their own pace. TTS of the same text could take 3-4 minutes per turn.

**Decision:** Try full narration via TTS first. Add "voice digest" mode only if playtesting shows pacing suffers. Don't build the summarizer preemptively.

## Product Scope

### Phase 1: MVP — "Sunday works"

| Feature | Justification |
|---------|---------------|
| Discord bot startup from CLI | Entry point |
| Player join flow (reactions) | Players connect |
| Barrier-sync turn engine | Core mechanic — blind simultaneous action |
| Shared + personal block DM delivery | Primary game view + killer differentiator |
| Image embedding in DMs | Scenes, portraits, maps inline |
| `/start`, `/save`, `/map` slash commands | Session management |
| Character creation via DM | Existing CharacterBuilder, Discord I/O |
| Character selection at session start | Manual pick, multi-character support |
| Auto-save + session load on restart | Crash recovery without code fixes |

All four journeys (J1-J4) supported.

### Phase 2 — "Sunday is amazing"

| Feature | Justification |
|---------|---------------|
| Audio to Discord voice channel | Route AudioMixer → FFmpeg → Opus → voice |
| Full soundscape (music + SFX + TTS) | Voice pipeline mostly built, needs Discord adapter |
| Turn reminders | Quality of life |
| Shared channel mirror | `#slabgorb` shows shared block |
| Voice digest mode (if needed) | Try full narration first |
| Drop-in/drop-out mid-session | Flexibility |

### Phase 3 — "Others can play too"

| Feature | Justification |
|---------|---------------|
| Scale past 4 players | Different session dynamics |
| Multiple concurrent sessions | Multi-campaign support |
| Public bot distribution | Other servers |

### Risk Mitigation

| Risk | Impact | Mitigation |
|------|--------|------------|
| AI routes secrets to wrong player | Breaks asymmetric trust | Prompt engineering + playtesting; full game state context |
| Bot crashes mid-session | Interrupts flow | Auto-save + restart; 1 crash/session acceptable |
| Discord rate limits | Blocks delivery | 4 DMs/turn well within 50 req/sec |
| TTS narration too long | Eats session time | Phase 2; try full, add digest if needed |
| Host debugs code mid-session | Kills the vibe | Pre-session testing; recovery = restart, not fix |

## Functional Requirements

### Session Management

- **FR1:** Host can start a Discord game session from the CLI
- **FR2:** Host can stop/save a game session via slash command
- **FR3:** System auto-saves game state after each turn
- **FR4:** Host can restart the bot and resume from last saved state without data loss
- **FR5:** Bot sends a "Previously on..." recap when loading a saved session

### Player Management

- **FR6:** Players can join a session by reacting to the bot's join message
- **FR7:** Players can select an existing character at session start
- **FR8:** One player can control multiple characters in a session
- **FR9:** Players can create a new character via DM conversation with the bot
- **FR10:** Bot announces new characters to the game channel with a generated portrait

### Turn Engine

- **FR11:** System collects player actions simultaneously via DMs (blind submission)
- **FR12:** System tracks which players have/haven't submitted their action
- **FR13:** System advances the narrative only when all active players have submitted
- **FR14:** Players can submit actions via natural language messages to the bot

### Narrative Delivery

- **FR15:** Bot sends narration to each player's DM
- **FR16:** Players without perception-altering statuses receive identical narration
- **FR17:** Players with active statuses (blinded, charmed, etc.) receive narration rewritten to reflect their altered perception
- **FR18:** Bot splits messages exceeding Discord's 2000-character limit

### Image Delivery

- **FR19:** Bot embeds scene illustrations inline in player DMs
- **FR20:** Bot embeds NPC portraits and thumbnails inline in player DMs
- **FR21:** Players can view the current map via `/map` slash command
- **FR22:** Bot generates a character portrait during character creation

### Commands

- **FR23:** Host can use `/start` to begin or resume a session
- **FR24:** Host can use `/save` to persist the current session
- **FR25:** Any player can use `/map` to view the current area map
- **FR26:** Players can use slash commands for dice/random mechanics

### Game Engine Integration

- **FR27:** Discord bot routes player input to the existing SideQuest orchestrator
- **FR28:** Orchestrator produces a single "true" narration per turn
- **FR29:** A perception rewriter checks each character's statuses and rewrites narration for affected players via a second LLM call
- **FR30:** Character creation uses the existing CharacterBuilder state machine with Discord I/O

### Audio & Voice (Phase 2)

- **FR31:** Bot joins a Discord voice channel and streams mixed audio
- **FR32:** System plays mood-appropriate background music via the voice channel
- **FR33:** System plays sound effects (combat, environment) via the voice channel
- **FR34:** System narrates shared text via TTS through the voice channel
- **FR35:** System uses distinct voice presets for different NPCs/characters
- **FR36:** Music ducks automatically when voice narration or SFX plays
- **FR37:** Audio output responds to genre pack audio configuration

### Session Quality of Life (Phase 2)

- **FR38:** System sends gentle reminders to players who haven't submitted their action
- **FR39:** Bot mirrors the shared narration block to a designated server text channel
- **FR40:** Players can join or leave mid-session without disrupting the game

### Scaling & Distribution (Phase 3)

- **FR41:** System supports more than 4 concurrent players in a session
- **FR42:** Bot can run multiple independent game sessions simultaneously
- **FR43:** Bot can be added to other Discord servers and run independently

## Non-Functional Requirements

### Performance

- **NFR1:** Bot responds to player actions within 30 seconds (LLM processing dominates)
- **NFR2:** Image generation completes within 60 seconds per scene
- **NFR3:** Session startup (bot online + save loaded) completes within 30 seconds

### Reliability

- **NFR4:** At most 1 crash per 2-hour session; no data loss (auto-save recovery)
- **NFR5:** Bot reconnects and resumes session within 2 minutes after restart

### Security

- **NFR6:** Discord bot token never committed to version control
- **NFR7:** Bot token loaded from environment variable or gitignored config file

### Integration

- **NFR8:** Bot uses a maintained Python Discord library compatible with Python 3.11+
- **NFR9:** Bot operates within Discord's standard rate limits without queuing for 4-player sessions
