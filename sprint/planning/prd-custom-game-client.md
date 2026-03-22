---
stepsCompleted: ["step-01-init", "step-02-discovery", "step-03-success", "step-04-journeys", "step-05-domain", "step-06-innovation", "step-07-project-type", "step-08-scoping", "step-09-functional", "step-10-nonfunctional", "step-11-polish", "step-12-complete"]
inputDocuments:
  - docs/adr-custom-game-client.md
  - .session/ux-asymmetric-client-design.md
  - sprint/planning/prd-discord-multiplayer.md
  - sprint/planning/prd-voice-interaction.md
  - sprint/planning/prd-discord-asymmetric-narration.md
documentCounts:
  briefs: 0
  research: 0
  projectDocs: 5
workflowType: 'prd'
classification:
  projectType: desktop_application
  domain: gaming
  complexity: high
  projectContext: brownfield
---

# Product Requirements Document — Custom Game Client

**Author:** Keith Avery
**Date:** 2026-03-22
**Status:** Draft
**Project:** SideQuest (brownfield — custom PySide6 client replacing Discord transport)

## Executive Summary

SideQuest is an AI Narrator powered by coordinated Claude agents. Discord multiplayer works but fights the medium — asymmetric information requires DM workarounds that leak signals, narration competes with noise in a shared channel, and music/TTS requires players to join a separate voice channel. Every workaround adds friction.

The custom game client eliminates that friction. Each player launches an app and connects. Their screen is their own illustrated book — narration flows with inline images, genre-themed typography, and local audio. Asymmetric information is native: the server sends each client only its player's version of reality. Voice chat is always-on; push-to-talk addresses the Narrator. No channels to join, no DMs to check, no bots to configure. The game just starts.

**Design reference:** The Young Lady's Illustrated Primer from Stephenson's *Diamond Age* — each player has their own personalized interactive book. Primer, not iBooks (no skeuomorphism).

**Target users:** Keith Avery + son + 2 friends. Remote sessions via internet.

**Platform:** PySide6 desktop client connecting to a WebSocket game server on Keith's M3 Max, exposed via Cloudflare Tunnel.

## Success Criteria

### The North Star: Zero Friction

Launch the app, connect, play. Audio is playing. Narration is flowing. Your character's perspective is yours. You talk to friends, you hold a key to talk to the Narrator. No setup, no channels, no workarounds.

### User Success

| Criterion | Threshold | Discord Pain It Solves |
|-----------|-----------|----------------------|
| Zero-setup play | Player launches app, enters server URL, plays. No voice channels to join, no DMs to monitor. | Discord requires joining text + voice channels, configuring DM permissions |
| Silent asymmetry | A charmed player sees charmed narration with zero awareness that others see something different | Discord DMs leak signals through visible activity |
| Integrated audio | Music, SFX, and TTS narration play automatically on launch. Per-player volume control. | Discord requires joining a voice channel; shared audio stream, no per-player control |
| Voice interaction | Hold a key to talk to the Narrator (walkie-talkie). Release to chat with friends. No mode-switching. | Discord voice captures everything; utterance classification is unreliable |
| Illustrated book | Narration flows with inline images, genre-themed typography. Not a chat channel. | Discord embeds, 2000-char limits, images as attachments |
| Session stability | 2-hour session with zero restarts | Discord bot tokens, DAVE issues, rate limits |
| Secret notes | Player can privately tell the Narrator something without any other player knowing | Discord DMs are clunky and break context |

### Business Success

| Criterion | Threshold |
|-----------|-----------|
| Personal use | Keith + son + friends enjoy remote sessions via the custom client |
| No ongoing cost | Runs on M3 Max + Claude Max subscription. No cloud infra, no bot tokens. |
| Discord independence | Zero dependency on Discord for gameplay. Discord voice optional for social chat only. |

### Technical Success

| Criterion | Threshold |
|-----------|-----------|
| Narration latency | Player action to narration displayed: < 30 seconds (LLM-dominated) |
| Voice-to-text | Push-to-talk to transcript: < 3 seconds (local Whisper on M3 Max) |
| TTS playback | Narration audio begins within 2 seconds of text arrival |
| Player cap | 4 concurrent remote players |
| Genre theming | Switching genre pack changes the entire visual and audio experience |
| Code reuse | Orchestrator, MultiplayerSession, voice pipeline, audio pipeline unchanged |

### Measurable Outcomes

The "was this worth building" moment: **You run a session. One player is charmed and doesn't know it. Everyone hears narration in character voices with music playing. Nobody had to join a voice channel or check their DMs. It all just happened in their book.**

## Product Scope

### MVP — "The full experience, minus group voice" (Phases 1-3)

The entire audio/voice/TTS/STT pipeline is already built. The Discord-specific piece (`DiscordVoiceAdapter` — resample to Opus, stream to voice channel) is what we're throwing away. `LocalVoiceAdapter` already plays audio locally for the TUI. The gap is wiring, not building.

| Feature | Justification | Gap Size |
|---------|---------------|----------|
| WebSocket game server wrapping MultiplayerSession | Transport layer — replaces Discord bot | New (~500 LOC) |
| PySide6 client with QWebEngineView narrative panel | The illustrated book | New (~1500 LOC) |
| Genre pack CSS theming | Low fantasy looks different from mutant wasteland | New (~200 LOC) |
| Text action input + secret note-to-Narrator | Core game interaction | New (client wiring) |
| Inline scene illustrations | The "illustrated" in illustrated book | New (client wiring) |
| Local TTS narration (Piper/XTTS/Kokoro) | The Narrator speaks — already built | Wiring only |
| Local music + SFX playback | Immersive audio — already built | Wiring only |
| Audio ducking during narration | Already built in AudioMixer | Wiring only |
| Per-player volume control | Local audio makes this trivial | UI sliders |
| Local Whisper STT for text input | Push-to-talk game actions — already built | Wiring only |
| Character creation flow over WebSocket | Onboarding | New (client wiring) |
| Session save/load/auto-save | Crash recovery | Existing |
| Party status sidebar | Know your party | New (client widget) |
| Server exposed via Cloudflare Tunnel | Remote play | Config only |
| Windows + macOS client builds | All players on Windows PCs | PyInstaller |

All existing game mechanics (barrier-sync turns, perception rewrites, agent routing) work unchanged. All existing audio/voice/TTS/STT pipelines work unchanged. The MVP delivers the **full multimedia experience** from day one.

### Post-MVP — "The Primer" (Phases 4-5)

| Feature | Justification |
|---------|---------------|
| WebRTC peer-to-peer voice chat | Always-on group voice — talk to friends |
| Walkie-talkie push-to-talk mic routing | Hold key for Narrator, release for group chat |
| NarrationSegment structured output | Whisper blocks, per-audience narration segments |
| Aside input for secret Narrator notes | Private text alongside public action |

### Future — "Beyond tabletop"

| Feature | Justification |
|---------|---------------|
| Perception-altered illustrations | Charmed player sees warmer scene images |
| Per-player fog-of-war maps | Rogue's map reveals more than party's |
| Client-side image generation | Gaming rigs with CUDA could render locally |

## Functional Requirements

### Session Management

- **FR1:** Host can start a game server from the CLI
- **FR2:** Server generates and displays a shareable connection URL (tunnel)
- **FR3:** Host can save game state via command
- **FR4:** System auto-saves game state after each turn
- **FR5:** Host can load a saved session on server restart
- **FR6:** Server sends a "Previously on..." recap to each client on session load

### Player Onboarding

- **FR7:** Player can connect to a game server by entering a URL
- **FR8:** Player can create a new character through the client UI
- **FR9:** Player can select an existing character at session start
- **FR10:** System announces new characters to all connected clients with a generated portrait
- **FR11:** Client downloads genre pack assets (audio, images) on first connection

### Narrative Delivery

- **FR12:** Server delivers narration to each client individually via WebSocket
- **FR13:** Client renders narration as flowing rich text in the narrative panel
- **FR14:** Client displays scene illustrations inline within the narrative flow
- **FR15:** Client applies genre pack CSS theme to the entire visual experience
- **FR16:** Client displays party status (characters, HP, active status effects)
- **FR17:** Client displays quest log and active objectives
- **FR18:** Narrative panel scrolls to new content automatically

### Turn Engine

- **FR19:** System collects player actions simultaneously (barrier-sync blind submission)
- **FR20:** System tracks which players have and haven't submitted their action
- **FR21:** System advances narrative only when all active players have submitted
- **FR22:** Player can submit actions via text input
- **FR23:** Player can submit actions via push-to-talk voice (Whisper STT)
- **FR24:** Player can attach a secret note to the Narrator alongside their public action
- **FR25:** Secret notes are visible only to the Narrator, never to other players

### Asymmetric Information

- **FR26:** Players without perception-altering statuses receive identical narration
- **FR27:** Players with active statuses receive narration rewritten to reflect their altered perception
- **FR28:** No client-side indicator reveals that a player's narration differs from others'
- **FR29:** Narrator can deliver whisper narration that only one player sees as text
- **FR30:** Narrator can deliver whisper narration that only one player hears as TTS
- **FR31:** Status effects display using genre-appropriate in-fiction language

### Audio Experience

- **FR32:** Client plays TTS narration locally using the genre pack's voice presets
- **FR33:** Client plays background music locally based on server-sent mood cues
- **FR34:** Client plays sound effects locally based on server-sent SFX cues
- **FR35:** Music ducks automatically when TTS narration plays
- **FR36:** Player can independently control volume for music, SFX, and TTS
- **FR37:** System uses distinct voice presets for different characters (narrator, NPCs)
- **FR38:** Audio playback begins automatically on connection — no setup required

### Voice Input (MVP)

- **FR39:** Player can hold a push-to-talk key to speak game actions
- **FR40:** System transcribes player speech locally via Whisper STT
- **FR41:** Transcribed text is sent to the server as the player's action
- **FR42:** Client displays the transcript for the player to verify

### Voice Chat (Post-MVP)

- **FR43:** Players can communicate via always-on voice chat
- **FR44:** Push-to-talk key cuts player's mic from group voice and routes to STT
- **FR45:** Releasing push-to-talk key returns player's mic to group voice
- **FR46:** Server relays WebRTC signaling between clients (no audio through server)

### Game Commands

- **FR47:** Player can view the current area map
- **FR48:** Player can view their character sheet and inventory
- **FR49:** Player can view party status and other characters' public info

## Non-Functional Requirements

### Performance

- **NFR1:** Player action to narration displayed: < 30 seconds (LLM-dominated)
- **NFR2:** Push-to-talk to transcript displayed: < 3 seconds (local Whisper)
- **NFR3:** TTS audio begins within 2 seconds of narration text arrival
- **NFR4:** Genre pack asset download completes within 60 seconds on first connection
- **NFR5:** Client startup to connected state: < 10 seconds
- **NFR6:** Scene illustration delivery: < 60 seconds (render pipeline)

### Reliability

- **NFR7:** 2-hour session with zero client crashes
- **NFR8:** Auto-save ensures no game state loss on server restart
- **NFR9:** Client reconnects automatically if WebSocket drops (< 30 second recovery)
- **NFR10:** If TTS engine fails, narration still displays as text (graceful degradation)
- **NFR11:** If Whisper STT fails, player can still type actions (fallback input)

### Security

- **NFR12:** Tunnel URL is the only access control needed (no accounts, no passwords)
- **NFR13:** No game data persisted on player clients (state lives on server only)

### Compatibility

- **NFR14:** Client runs on macOS (Apple Silicon) and Windows 10+ (x64)
- **NFR15:** Client works with standard headphones/speakers and microphone
- **NFR16:** Whisper STT operates on CPU (Windows) or Metal (macOS) — no GPU requirement for STT
- **NFR17:** Client operates behind standard home NAT without port forwarding (outbound connections only)

## User Journeys

### Journey 1: Sunday Session (Host — Happy Path)

Keith opens his Mac at 11:50 AM. He runs `sidequest --server`. The game server starts, loads last week's save, and prints a tunnel URL: `https://sq-session.trycloudflare.com`. He texts the URL to the group chat.

His son opens the SideQuest app on his laptop, pastes the URL, and connects. His character's illustrated book opens — a "Previously on..." recap scrolls in, with last session's scene illustration and a summary of where the party left off. Background music fades in. Two friends connect the same way.

Keith sees all four players connected in the server log. He types `/start`. Each player's book begins narrating the new session. The Narrator's voice speaks the opening scene through their headphones while the text appears in their book with a generated scene illustration. Keith's son says to the group, "Oh cool, we're back at the tavern." The friends laugh. Nobody joined a channel. Nobody configured anything. The game just started.

For two hours, players hold the walkie-talkie key to speak their actions. The Narrator responds with voiced narration and inline illustrations. Between turns, the group chats and strategizes over the always-on voice channel. At 2 PM, Keith types `/save`. Session persists.

**Requirements revealed:** Server startup from CLI, tunnel URL generation, client connection flow, session save/load, "Previously on..." recap, barrier-sync turns, local TTS + music playback, inline illustrations.

### Journey 2: First Time Player (New Player — Onboarding)

Keith's friend's kid wants to play. Keith texts them: "Download SideQuest from this link. Open it, paste this URL." The kid installs, launches, pastes the URL. The client connects and shows a welcome screen in the genre's visual style.

The Narrator's voice says, "Welcome, traveler. Let's find out who you are." The CharacterBuilder begins — genre-appropriate questions flow through the book, each with illustrations. The kid speaks their choices via push-to-talk or types them. In 3-4 minutes they have a character. A portrait generates inline. The other players' books show: "A new traveler has joined the party" with the portrait.

The kid is playing. Total time from "here's the link" to first in-game action: under 5 minutes.

**Requirements revealed:** App installation/distribution, connect-by-URL, character creation over WebSocket, push-to-talk for creation flow, portrait delivery to all clients.

### Journey 3: The Charmed Player (Player — Silent Asymmetry)

The party enters a merchant's tent. Each player's book shows the same scene description and a generated illustration of the tent interior. One player — whose character was secretly charmed by the merchant two scenes ago — sees a different version of the narration. Where the others read "The merchant's smile doesn't reach her eyes" and see a cold illustration, the charmed player reads "The merchant greets you warmly, her smile genuine and inviting" and sees a warmer-toned illustration.

The charmed player has no idea. There's no indicator, no notification, no UI element suggesting their version differs. Their book just reads differently. They recommend the party trust the merchant. The other players, who read about the cold smile, exchange glances over voice chat. Nobody says "hey, your narration was different" — because they don't know either. Maybe the charmed player is just being trusting. Maybe they're not charmed at all.

Later, when the charm breaks, the Narrator's voice whispers to the charmed player alone — TTS that only plays in their headphones: "The fog lifts from your mind. You see her clearly now. The knife behind her back." The other players hear nothing. The charmed player's book shows the reveal narration with a darker illustration. They gasp on the voice channel. The table erupts.

**This is the moment that proves the custom client was worth building.**

**Requirements revealed:** Per-client narration delivery (PerceptionRewriter), per-client illustration variants, whisper TTS (local audio only to one client), no asymmetric information signals, charm reveal via in-fiction narration.

### Journey 4: The Secret Note (Player — Inbound Asymmetry)

The party finds a cache of gems in a dungeon. One player decides their rogue would pocket one without telling the group. They type their public action: "I help search the room" and expand the secret note field (Shift+Enter): "I'm palming the ruby while pretending to search."

The other players' books show: "Kael helps search the room." Kael's book shows: "You palm the ruby. It disappears into your pouch. No one notices." The Narrator weaves it into the shared narration naturally — "The party searches thoroughly. You find a cache of gems — sapphires and emeralds, but nothing red."

The other players don't know a ruby existed. Kael's player grins. Two sessions later, when the ruby matters, the reveal will be entirely in-fiction.

**Requirements revealed:** Aside parameter on player actions, [PRIVATE NOTES] section in composed prompt, Narrator incorporating secrets into narration, no signal to other players that a note was sent.

### Journey 5: Walkie-Talkie in Action (Player — Voice Model)

Mid-session, the party is in combat. Players are chatting on the always-on voice channel: "I'll take the one on the left." "I'll heal you if you need it." "Watch out for the archer."

Keith's son holds the walkie-talkie key. His voice cuts from the group channel — the others hear a brief silence, indistinguishable from a normal pause. He says, "I want to charge the archer and tackle him off the ledge." He releases the key. His voice returns to the group.

Three seconds later, his book shows the transcript: "I want to charge the archer and tackle him off the ledge." The Narrator processes it. His book narrates the charge — TTS voices the action, music intensifies, a combat illustration generates. The other players' books narrate the scene from their perspectives. The son's friend says on voice, "Dude, did you just tackle him off a cliff?" They all laugh.

Nobody knew what he was going to say until the Narrator described it. The walkie-talkie key made his action private until the game revealed it. And because everyone was wearing noise-cancelling headphones, the brief silence was invisible.

**Requirements revealed:** Push-to-talk mic routing (cut from WebRTC, route to Whisper STT), transcript display, local TTS playback, combat narration with illustrations, voice-to-text latency < 3 seconds.

### Journey Requirements Traceability

| Capability | Journeys |
|------------|----------|
| Server startup + tunnel URL | J1, J2 |
| Client connect-by-URL | J1, J2 |
| Session save/load, "Previously on..." | J1 |
| Character creation over WebSocket | J2 |
| Barrier-sync turns | J1 |
| Per-client narration (PerceptionRewriter) | J3 |
| Whisper TTS (local audio to one client) | J3 |
| Per-client illustration variants | J3 |
| Secret note-to-Narrator (aside) | J4 |
| Narrator incorporates secrets into shared narration | J4 |
| Push-to-talk walkie-talkie (mic routing) | J5 |
| Local Whisper STT | J5 |
| Always-on WebRTC group voice | J1, J5 |
| Local TTS + music + SFX playback | J1, J3, J5 |
| Genre-themed illustrated book UI | J1, J2, J3 |
| Inline scene illustrations | J1, J2, J3, J5 |
| Zero asymmetric information signals | J3, J4 |

## Domain Concerns

### Audio Mixing (Open Design Problem)

Each client runs three independent audio streams:

| Stream | Source | Content |
|--------|--------|---------|
| WebRTC group voice | Network (peer-to-peer) | Friends chatting |
| Narrator TTS | Local synthesis (Piper/XTTS/Kokoro) | Game narration, NPC dialogue, whispers |
| Music + SFX | Local playback (AudioMixer) | Background music, combat SFX, ambient |

The existing `AudioMixer` handles ducking and crossfade between music and TTS. But it wasn't designed to coexist with a WebRTC voice stream it doesn't control. Open questions:

- Does music duck when a friend talks, or only when the Narrator speaks?
- When you hold the walkie-talkie key, does TTS pause? (You're talking, you can't listen simultaneously.)
- How do SFX interact with group voice? (Sword clash during conversation?)
- Volume balance: group voice vs. Narrator TTS vs. music needs per-player tuning.

**Resolution:** Separate story for audio mixing design. Must be resolved during MVP implementation — audio is part of the core experience from day one.

### Technical Constraints

| Concern | Mitigation |
|---------|------------|
| PySide6 + asyncio event loop | `qasync` bridge — well-documented pattern |
| WebRTC NAT traversal | Public STUN server + optional TURN fallback |
| Genre pack audio distribution | Server serves files via HTTP on first connect |
| Cross-platform packaging | macOS + Windows via PyInstaller from MVP; Linux later |
| QWebEngineView binary size | ~100-200MB Chromium engine; acceptable for desktop game client |

## Innovation & Novel Patterns

### 1. Silent Asymmetric Information

No existing tabletop RPG platform delivers truly invisible per-player narration. Foundry VTT, Roll20, Avrae — all leak signals when private information is sent. The custom client makes asymmetry native: each WebSocket delivers only its player's narration stream. No DMs, no indicators, no awareness of difference. The recipient doesn't know their version differs. Players can betray each other. The charmed player trusts the villain.

**Validation:** Playtest — does the table erupt when the charm breaks?

### 2. Walkie-Talkie Voice Model

Push-to-talk that switches the mic between social voice chat and game input. No other virtual tabletop or voice-enabled bot does this. They either listen to everything (utterance classification — unreliable) or require text. The walkie-talkie is simple, explicit, and preserves information isolation by design. One clean audio stream to the Narrator, no crosstalk to parse.

**Validation:** Playtest — does push-to-talk feel natural within 10 minutes?

### 3. The Primer UI Paradigm

A game client modeled on Stephenson's Young Lady's Illustrated Primer. Each player has their own interactive book that adapts to their perception, speaks in character voices, and responds to their voice. Not a dashboard, not a chat app, not a VTT grid. Genre packs reskin the entire visual and audio experience — low fantasy feels different from mutant wasteland.

**Validation:** Playtest — do players read the narration or skip it? Does genre swap feel like a different game?

### 4. Whisper TTS

The Narrator speaks privately to one player through their headphones. A voice in your ear that nobody else hears. Combined with silent asymmetry, this creates moments physical tabletops can't replicate and no existing digital platform attempts.

**Validation:** Playtest — the charm-break moment from Journey 3.

### 5. Multi-Agent AI with Owned Transport

The multi-agent AI Narrator (narrator, combat, NPC, world_state agents) now has a purpose-built delivery surface. Structured payloads — narration + images + audio cues + combat data — arrive as a single coordinated experience, not scattered across Discord embeds and DMs.

**Future ADRs needed:** Walkie-talkie model, whisper TTS, Primer UI paradigm each warrant their own ADR when implementation begins.

## Desktop Application Requirements

### Platform Support

| Platform | Role | Priority |
|----------|------|----------|
| macOS (Apple Silicon) | Server + client | MVP — Keith's M3 Max hosts the game |
| Windows | Client only | MVP — all players are on Windows PCs |
| Linux | Client only | Future — no current need |

**Cross-platform is not optional.** The server runs on macOS. All player clients run on Windows. Both platforms must be supported from Phase 1.

### Distribution

- **MVP:** Download link (PyInstaller bundle per platform). Keith sends a link, players download and run.
- **Future:** Auto-update mechanism so players don't need to re-download for every fix.
- **No app store:** Not needed for a 4-player group. Direct download.

### Local Resources

Each client needs local copies of:

| Resource | Size (est.) | Distribution Strategy |
|----------|------------|----------------------|
| Genre pack audio (music, SFX) | 50-200MB per pack | Server serves via HTTP on first connect |
| TTS models (Piper) | ~50MB per voice | Bundled with client installer |
| TTS models (XTTS/Kokoro) | ~1-2GB | Optional download on first use |
| Whisper model (STT) | ~1.5GB (large) | Downloaded on first use; CPU/CUDA on Windows (no Metal) |

**First-run experience:** Client connects, downloads genre pack audio in background while character creation runs. TTS models bundled. Whisper model downloads on first push-to-talk use.

### Connection Model

- Player receives a server URL via text message (Cloudflare Tunnel URL)
- Client has a "Connect" screen: paste URL, enter player name, connect
- No lobby, no discovery, no account system — the tunnel URL IS the invite

### Windows-Specific Considerations

| Concern | Approach |
|---------|----------|
| Whisper STT performance | CPU inference via `faster-whisper` (CTranslate2) or CUDA if GPU available. Slower than M3 Max Metal but acceptable for push-to-talk (not real-time streaming). |
| Audio device management | `sounddevice` works on Windows via PortAudio. Push-to-talk key capture via Qt's `QShortcut`. |
| PyInstaller packaging | Separate build for Windows. CI can produce both macOS and Windows bundles. |
| Firewall | Client is outbound-only (WebSocket + WebRTC). No server ports to open on player machines. |
