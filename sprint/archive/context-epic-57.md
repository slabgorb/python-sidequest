# E57: React Web Client — Replace PySide6 Desktop Client — Epic Context

## Overview

Replace the PySide6 desktop client with a React web application served from the existing aiohttp game server. Move TTS synthesis to the server (Kokoro streaming over WebSocket binary frames). Keep STT local in the browser (Transformers.js whisper-tiny.en with WebGPU). Preserve the existing WebSocket protocol, game server, Orchestrator, and all game logic unchanged.

The developer's expertise is React. PySide6 wraps Chromium anyway — the shell adds friction without value. A browser client means zero-install distribution (a URL), real CSS, real DevTools, and the component model the developer thinks in.

**33 stories, 97 points.**

See `docs/adr-react-web-client.md` for the full architectural design. See `docs/prd-react-web-client.md` for functional requirements.

### What "Done" Looks Like

**P1 Core (57-1 through 57-11):**
- Vite + React + TypeScript scaffold with WebSocket hook and ConnectScreen (57-1)
- NarrativeView renders scrolling HTML narrative with inline images (57-2)
- InputBar sends PLAYER_ACTION with action text and optional aside (57-3)
- Genre CSS theming loads client_theme.css as real `<link>` tags with CSS variables (57-4)
- Server-side Kokoro TTS streams VOICE_AUDIO binary frames to clients (57-5)
- Web Audio engine with 3-channel mixer, crossfade, and ducking (57-6)
- TTS voice playback decodes VOICE_AUDIO and plays via Web Audio voice channel (57-7)
- Music/SFX playback fetches static genre pack audio, responds to AUDIO_CUE (57-8)
- Local browser Whisper STT via Transformers.js with WebGPU acceleration (57-9)
- Push-to-talk with transcript preview, edit, confirm (57-10)
- Static asset serving for React build and genre pack files (57-11)

**P2/P3 UI Components (57-12 through 57-21):**
- WebRTC group voice with browser peer mesh (57-12)
- PTT mic muting bridges WebRTC and local STT (57-13)
- Character creation flow over WebSocket with genre-themed UI (57-14)
- PartyPanel with character portraits, HP bars, status effects (57-15)
- AudioStatus bar with now-playing, volume sliders (57-16)
- Character sheet and inventory overlays with keyboard toggle (57-17)
- Map overlay with fog of war (57-18)
- Responsive layout with collapsible sidebar (57-19)
- Audio autoplay gate for browser policy compliance (57-20)
- Retire PySide6 client (57-21)

**P1 State Mirror (57-22 through 57-24):**
- Client state mirror caches game state in localStorage (57-22)
- Client-side slash commands resolve from local cache (57-23)
- Handout persistence cached locally, viewable from journal (57-24)

**P1 Wiring (57-25 through 57-33):**
- Server TTS dispatch streams VOICE_AUDIO to clients (57-25)
- Server attaches state_delta to outgoing messages for client mirror (57-26)
- NarrativeView handles all server message types (57-27)
- AudioEngine receives AUDIO_CUE and plays music/SFX (57-28)
- PTT flow end-to-end from key press to PLAYER_ACTION (57-29)
- Genre theme loaded on session join (57-30)
- Character creation messages drive React builder (57-31)
- WebRTC signaling relayed through game server (57-32)
- State mirror populates PartyPanel, map, inventory from cache (57-33)

### Planning Documents

| Document | Purpose |
|----------|---------|
| `docs/adr-react-web-client.md` | Full ADR with architecture, component design, code examples |
| `docs/prd-react-web-client.md` | PRD with functional requirements and success metrics |
| `sprint/epic-57.yaml` | Story breakdown with descriptions and points |

## Background

### Why Now

- PySide6 is functional but fighting the developer's expertise — CSS inheritance leaks, Qt widget quirks, signal/slot mental model mismatch
- QWebEngineView is Chromium in a desktop shell — the shell adds complexity without value
- Distribution requires PyInstaller builds per platform; a web client requires a URL
- The WebSocket protocol is transport-agnostic — the server does not know or care what renders the narration
- Genre pack CSS (`client_theme.css`) was designed for real browsers — injecting via `runJavaScript()` bridges is a workaround

### Key Design Principles

- **Don't Touch the Orchestrator** — Orchestrator, MultiplayerSession, PerceptionRewriter, TurnManager, MessageComposer all unchanged. The React client connects to the same WebSocket endpoint and speaks the same `GameMessage` protocol.
- **Silent Asymmetry is Absolute** — each browser receives only its player's narration stream. No UI indicators of private information.
- **STT Stays Local, TTS Moves to Server** — player voice audio never leaves the browser (privacy by architecture). Server synthesizes TTS via Kokoro and streams binary audio to clients.
- **Voice-Only Communication** — WebRTC peer-to-peer voice in the browser. No text chat between players. Text input is for game actions and Narrator notes only.
- **PTT Lag is a Feature** — the ~1.5s transcription time is consumed by the transcript preview UX. The player reads, edits, confirms during processing time.
- **The Primer Metaphor** — the UI is an illustrated book, not an application. Narrative panel dominates. Genre-themed typography. Inline images. Minimal chrome.

### SOUL.md Alignment

| Principle | Application |
|-----------|-------------|
| Tabletop First, Then Better | Browser is the medium. React is the developer's expertise. Stop fighting the tool. |
| Cut the Dull Bits | Zero-install distribution — URL, not installer. Players join in seconds. |
| Diamonds and Coal | Genre CSS delivered as real stylesheets. Real cascade, real DevTools, real hot reload. |
| Cost Scales with Drama | Local STT puts zero load on server for routine input. Server compute goes to narration, images, TTS. |
| Living World | Audio engine with crossfade, ducking, 3-channel mixing brings the world to life through sound. |

## Wiring Philosophy

Epic 56 taught a painful lesson: building components in isolation and assuming they will "just connect" leads to integration gaps that are invisible until everything is assembled. The Orchestrator handled player input. The NarrativeView rendered narration. But nobody wired the AUDIO_CUE from the AudioInterpreter to the AudioEngine. Nobody wired the CHARACTER_CREATION messages from the server to the React component. Nobody wired the state_delta piggyback from outgoing messages to the client cache.

**Explicit wiring stories exist because implicit wiring does not.** Each wiring story (57-25 through 57-33) names BOTH ends of the connection — which component produces the data and which component consumes it. The story context includes the exact message type, the handler function that sends it, and the React hook or component that receives it. The acceptance criteria verify data flow end-to-end, not component behavior in isolation.

The wiring stories are intentionally small (2-3 points each). They contain no new component logic — just the glue code that connects existing pieces. If a wiring story reveals a missing API or incompatible interface, that is a signal that the component stories need revision, not that the wiring story should grow.

**Rule: if two components need to exchange data, there is a wiring story for that connection.** If there is no wiring story, the connection does not exist and will not work.

## Technical Architecture

### Architecture Diagram

```
Browser (React + Vite)
  ├── React UI
  │   ├── NarrativeView (HTML narrative, inline images)
  │   ├── InputBar (action text + aside toggle)
  │   ├── TranscriptPreview (STT confirmation overlay)
  │   ├── ConnectScreen (server URL + player name)
  │   ├── PartyPanel (character portraits, HP, status)
  │   ├── CharacterCreation (multi-step builder)
  │   ├── OverlayManager (character sheet, inventory, map)
  │   └── AudioStatus (now-playing, volume controls)
  ├── WebSocket client (native WebSocket API)
  ├── Web Audio API
  │   ├── Music channel (crossfade, genre tracks)
  │   ├── SFX channel (combat, environment)
  │   └── Voice channel (narrator TTS playback)
  ├── Client State Mirror (localStorage cache)
  ├── Local Whisper STT (Transformers.js + WebGPU)
  │   └── whisper-tiny.en — 75MB cached in IndexedDB
  ├── WebRTC (peer-to-peer group voice)
  └── MediaStream API (mic capture for PTT)
        │
        ↓ WebSocket (JSON text + binary TTS audio)
        │
Game Server (M3 Max, aiohttp — unchanged)
  ├── Static file serving (React build + genre assets)
  ├── WebSocket handler (GameServer dispatch — augmented with VOICE_SIGNAL relay)
  ├── Server-side Kokoro TTS → stream opus/PCM to client
  ├── State delta piggyback on outgoing messages
  ├── WebRTC signaling relay (VOICE_SIGNAL forwarding)
  └── Renderer daemon connection (Flux, ACE-Step — unchanged)
```

### Directory Structure

```
client/
├── src/
│   ├── App.tsx                 # Root layout, WebSocket provider, session phase routing
│   ├── components/
│   │   ├── NarrativeView.tsx   # Scrolling narrative with inline images
│   │   ├── InputBar.tsx        # Action input + aside toggle
│   │   ├── TranscriptPreview.tsx  # STT confirmation overlay
│   │   ├── ConnectScreen.tsx   # Server URL + player name
│   │   ├── PartyPanel.tsx      # Character cards, HP, status effects
│   │   ├── CharacterCard.tsx   # Individual character card
│   │   ├── AudioStatus.tsx     # Now-playing bar, volume controls
│   │   ├── CharacterSheet.tsx  # Stats, abilities, backstory overlay
│   │   ├── InventoryPanel.tsx  # Item list, equipment overlay
│   │   ├── MapOverlay.tsx      # Cartography with fog of war
│   │   ├── OverlayManager.tsx  # Keyboard shortcut routing for overlays
│   │   ├── JournalView.tsx     # Handout gallery
│   │   ├── VoiceStatus.tsx     # Per-peer WebRTC connection indicators
│   │   └── CharacterCreation/  # Multi-step character builder
│   ├── hooks/
│   │   ├── useWebSocket.ts     # Connection, reconnect, message dispatch
│   │   ├── useAudio.ts         # Web Audio API: music, SFX, voice
│   │   ├── useVoiceChat.ts     # WebRTC peer mesh management
│   │   ├── usePushToTalk.ts    # PTT key binding + mic routing
│   │   ├── useWhisper.ts       # Transformers.js local STT
│   │   └── useGameState.ts     # Client-side state mirror (localStorage)
│   ├── audio/
│   │   ├── AudioEngine.ts      # Web Audio API wrapper (3 channels)
│   │   ├── Crossfader.ts       # Music crossfade via GainNode ramps
│   │   └── Ducker.ts           # TTS-triggers-music-duck policy
│   ├── commands/
│   │   └── slashCommands.ts    # Client-side slash command registry
│   ├── protocol/
│   │   ├── messages.ts         # MessageType enum, GameMessage type
│   │   └── state.ts            # ClientGameState type definitions
│   ├── webrtc/
│   │   └── PeerMesh.ts         # RTCPeerConnection wrapper
│   └── theme/
│       └── GenreTheme.ts       # CSS variable injection from server
├── public/
│   └── index.html
├── package.json
├── vite.config.ts
└── tsconfig.json
```

### Protocol Changes

One new message type added to `sidequest/server/protocol.py`:

- `VOICE_AUDIO` (server → client) — binary opus/PCM frames for TTS playback

One existing message type gains a server handler:

- `VOICE_SIGNAL` — now relayed by `GameServer._handle_voice_signal()` (57-32)

Existing outgoing messages gain an optional `state_delta` piggyback field (57-26).

All existing 17 message types remain unchanged. The React client handles them identically to the PySide6 client. Voice input arrives as `PLAYER_ACTION` — indistinguishable from typed input.

### What We Reuse

| Existing Component | Reuse Strategy |
|---|---|
| `Orchestrator.handle_player_input()` | Called by server, unchanged |
| `MultiplayerSession` | Server wraps it directly, unchanged |
| `PerceptionRewriter` | Per-player narration, unchanged |
| `CharacterBuilder` | Driven over WebSocket, unchanged |
| `GameState.save()`/`load()` | Same save files, unchanged |
| `SceneInterpreter` + `RenderQueue` | Image delivery over WebSocket, unchanged |
| `AudioInterpreter` | Mood/SFX cue detection, unchanged |
| `Kokoro TTS engine` | Move to server-side service (same code, different caller) |
| Genre pack CSS (`client_theme.css`) | Served as real CSS instead of injected via Qt bridge |
| WebSocket protocol (`GameMessage`) | Same format, one new message type |
| WebRTC signaling | Same relay pattern, browser-native WebRTC |

### What We Retire

| Component | Why |
|---|---|
| `sidequest/client/` (entire directory) | PySide6 desktop client replaced by React |
| `PySide6`, `qasync` dependencies | No longer needed |
| `pygame-ce` dependency (client) | Replaced by Web Audio API |
| `sounddevice` dependency | Replaced by MediaStream API |
| `mlx-whisper` (Python client) | Replaced by Transformers.js in browser |
| `aiortc` dependency | Browser-native WebRTC replaces it |

## Story Dependency Graph

```
57-1 (React shell) ──┬── 57-2 (NarrativeView) ── 57-27 (WIRING: all message types)
                      ├── 57-3 (InputBar) ── 57-23 (Slash commands)
                      ├── 57-6 (Web Audio engine) ──┬── 57-7 (TTS voice playback)
                      │                              └── 57-8 (Music/SFX playback)
                      ├── 57-9 (Local Whisper STT) ── 57-10 (PTT + transcript)
                      ├── 57-12 (WebRTC voice) ── 57-13 (PTT mic muting)
                      └── 57-22 (State mirror) ──┬── 57-23 (Slash commands)
                                                  ├── 57-24 (Handout persistence)
                                                  └── 57-33 (WIRING: state → UI)

57-11 (Static serving) ──┬── 57-4 (Genre CSS theming)
                          └── 57-8 (Music/SFX playback)

57-5 (Server TTS) ── 57-7 (TTS voice playback)

WIRING CONNECTIONS (components → wiring → components):

57-5 + 57-7 ── 57-25 (WIRING: TTS dispatch → VOICE_AUDIO → AudioEngine)
57-22 ──────── 57-26 (WIRING: server state_delta → client mirror)
57-2 ──────── 57-27 (WIRING: NarrativeView handles all message types)
57-6 + 57-8 ── 57-28 (WIRING: AUDIO_CUE → AudioEngine)
57-9 + 57-10 + 57-12 + 57-13 ── 57-29 (WIRING: PTT end-to-end)
57-4 + 57-11 ── 57-30 (WIRING: genre theme on join)
57-14 ────────── 57-31 (WIRING: character creation bidirectional)
57-12 ────────── 57-32 (WIRING: WebRTC signaling relay)
57-15 + 57-17 + 57-18 + 57-22 ── 57-33 (WIRING: state mirror → UI panels)
```

**Parallel lanes after 57-1:**
- Lane A: 57-2 (NarrativeView) + 57-3 (InputBar) — text-only gameplay
- Lane B: 57-11 (Static serving) → 57-4 (Genre CSS) — themed gameplay
- Lane C: 57-6 (Web Audio) → 57-7 (TTS playback) + 57-8 (Music/SFX) — full audio
- Lane D: 57-5 (Server TTS) — server work, feeds into 57-7
- Lane E: 57-9 (Local Whisper) → 57-10 (PTT) — voice input
- Lane F: 57-22 (State mirror) → 57-23 (Slash commands) + 57-24 (Handouts) — client state
- Lane G: 57-12 (WebRTC) → 57-13 (PTT mic mute) — group voice

**Wiring lane (after component lanes complete):**
- 57-25 through 57-33 connect components from lanes A-G into working features

## Cross-Epic Dependencies

| Dependency | Epic | Status | Why |
|-----------|------|--------|-----|
| WebSocket game server | Core | Done | React client connects to existing `/ws` endpoint |
| Message protocol | Core | Done | Same `GameMessage` / `MessageType` format |
| Genre pack CSS | Core | Done | `client_theme.css` for all 5 genre packs exists |
| Kokoro TTS engine | Core | Done | Moves to server-side service |
| Audio Interpreter | Core | Done | Mood/SFX cue detection unchanged |
| WebRTC signaling relay | Core | Done | Same relay, browser-native WebRTC |
| Renderer daemon (Flux) | E52 | Done | Image delivery over WebSocket unchanged |
| Music Director | E53 | Done | Audio cue protocol unchanged |
| CharacterBuilder | Core | Done | Driven over WebSocket, unchanged |
| GameState persistence | Core | Done | State deltas read from existing GameState |
