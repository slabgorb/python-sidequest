# PRD: React Web Client

*The Young Lady's Illustrated Primer was not an application. It was not a device. It was a book that happened to contain a world. The technology was invisible because the story was everything.*

## Problem Statement

The PySide6 custom client (ADR 2026-03-22) was built in 10 days and works: WebSocket connection, QWebEngineView narrative rendering, genre CSS theming, local TTS and audio. But the developer is fighting the tool instead of building the game.

**CSS fights.** QWebEngineView embeds Chromium, but Qt's widget layer interferes with styling. Style inheritance leaks between Qt widgets and the embedded web view. Scoping issues that would be trivial in a real browser require workarounds in Qt. The genre pack CSS system — `client_theme.css` files with CSS variables, custom fonts, texture backgrounds — was designed for real browsers. Injecting it through `runJavaScript()` bridges is duct tape over a mismatch.

**Component model mismatch.** The developer thinks in React: composable components, hooks, declarative state management. PySide6's signal/slot system and QWidget hierarchy require a fundamentally different mental model. Every UI interaction is slower to build, harder to debug, and more fragile than it would be in React.

**QWebEngineView is already Chromium.** The narrative rendering surface is HTML + CSS + JavaScript running inside a Chromium embed. PySide6 is a desktop shell wrapping a browser engine. The question becomes: why maintain the shell?

**Distribution complexity.** PySide6 requires Python 3.11+, torch, PySide6, pygame-ce, sounddevice, mlx-whisper — a dependency tree that must be frozen into per-platform PyInstaller builds. A web client requires a URL.

This violates a core SOUL.md principle:

> **Tabletop First, Then Better.** Design as a tabletop DM would — pacing, ordering, information flow. Then leverage the medium where it exceeds tabletop.

The medium is a browser. The developer's expertise is React. PySide6 is learnable but not leverageable — it consumes time that should go to the game experience. The Primer metaphor (illustrated book, not app chrome) is preserved. The architecture underneath is preserved. The rendering surface changes from a Qt wrapper around Chromium to Chromium itself.

## Target User

**The Operator.** One person — the developer — who runs sessions for his son and friends on an M3 Max (128GB RAM, 80GB ML budget). He needs dev velocity. Every hour debugging Qt style inheritance is an hour not spent on combat pacing, voice pipeline polish, or genre pack content. React is his primary stack. The toolchain (Vite, Chrome DevTools, hot reload) is muscle memory.

**The Players.** His son and 2-3 friends. They need zero-friction join: a URL, not an installer. No Python environment, no PyInstaller binary, no dependency debugging. Open a link. Enter a name. Play.

## Current Architecture

### What Exists

- **WebSocket game server** (`sidequest/server/app.py`) — aiohttp, message dispatch, streaming response relay
- **Message protocol** (`sidequest/server/protocol.py`) — `GameMessage` with 16 `MessageType` variants covering narration, combat, images, audio cues, voice, turns, party status, character creation, and streaming chunks
- **Multiplayer coordination** — `MultiplayerSession`, `TurnManager`, `CollectWindow`, `PerceptionRewriter` delivering per-player narration over WebSocket
- **PySide6 client** (`sidequest/client/`) — QWebEngineView narrative, local TTS (Kokoro/Piper), local music/SFX (pygame), local Whisper STT, WebRTC voice (aiortc)
- **Genre pack CSS** — `client_theme.css` files for all 5 genre packs with CSS variables, custom fonts, textures, pull quotes, drop caps
- **Audio pipeline** — Music Director agent, Audio Interpreter for SFX cues, pre-generated genre pack tracks, crossfade and ducking logic
- **Voice pipeline** — Voice Router, TTS engine selection (Piper/Kokoro), per-character voice presets from genre packs
- **Image pipeline** — Scene Interpreter, Flux Dev + LoRAs, render queue with beat filtering and stale detection

### What's Missing

- **Real CSS.** Genre pack stylesheets loaded as actual `<link>` tags instead of injected through a Qt JavaScript bridge. Real cascade. Real DevTools inspection. Real hot reload.
- **Real React components.** NarrativeView, PartyPanel, InputBar as composable components with hooks, not QWidget subclasses with signal/slot wiring.
- **Browser-native WebRTC.** Battle-tested, standardized, no `aiortc` dependency. STUN/TURN for NAT traversal built into every browser.
- **Browser-native STT.** Transformers.js whisper-tiny.en with WebGPU acceleration, running entirely in the browser. Audio never leaves the client.
- **Zero-install distribution.** A URL instead of a binary.

## Design: Split Audio Architecture

The audio pipeline splits by direction. Player voice stays local (privacy). Game audio comes from the server (simplicity).

### STT: Local in Browser

Transformers.js v3 runs `whisper-tiny.en` with WebGPU acceleration directly in the browser. The model is 75MB, cached in IndexedDB after first download. On the M3 Max with WebGPU, transcription takes ~1.1-1.7 seconds for a 10-second clip. Fallback: WebAssembly CPU execution at ~2-3 seconds — acceptable given the transcript preview UX.

Audio never leaves the client. The player holds PTT, speaks, releases, sees a transcript preview, edits if needed, confirms with Enter. Only the confirmed text is sent to the server as a `PLAYER_ACTION`. The server cannot distinguish voice input from keyboard input. This is privacy by architecture.

> **Cost Scales with Drama.** Computational effort should follow narrative weight. A quiet walk through town is cheap. A charmed player perceiving a false reality, a traitor receiving secret objectives — these earn the extra work.

Local STT puts zero load on the server for routine input. The server's compute budget goes where drama demands it — narration generation, image rendering, TTS synthesis.

### TTS: Server-Side Kokoro

Server runs Kokoro TTS, synthesizes narration per player, streams opus/PCM audio chunks over WebSocket as binary frames. The client plays them via Web Audio API. Kokoro synthesis is fast (~80ms per utterance on M3 Max) and narration is sequential — only one player's narration synthesizes at a time.

The existing `TTSWorker` in the renderer daemon handles synthesis. This extends it to stream audio to individual WebSocket clients instead of local playback.

### Music and SFX: Server-Served Static Files

Genre pack audio files (music tracks, SFX, ambience) are served over HTTP as static assets. The client fetches them with standard `fetch()` calls and plays via Web Audio API. The server sends `AUDIO_CUE` messages with mood changes and SFX triggers; the client maps these to audio file URLs and handles playback, crossfade, and ducking locally.

### WebRTC: Browser-Native Peer-to-Peer Voice

Full mesh topology for group voice chat. At tabletop party sizes (2-5 players), each client has N-1 peer connections — trivial for modern hardware. The server is only a signaling relay for SDP offers, answers, and ICE candidates. No audio passes through the server.

Public STUN servers for most NAT configurations. Optional TURN server for symmetric NATs — Cloudflare's free TURN service or a cheap VPS.

### Push-to-Talk Flow

1. Player holds PTT key (Space)
2. WebRTC voice track is muted (cut from group chat)
3. MediaRecorder captures audio locally
4. Player releases PTT key
5. WebRTC voice track unmutes (rejoin group chat)
6. Captured audio is transcribed locally via Transformers.js Whisper
7. Transcript appears in `TranscriptPreview` component (~1.1-1.7s)
8. Player edits if needed, confirms with Enter
9. Confirmed text sent as `PLAYER_ACTION` — indistinguishable from typing

The processing latency is invisible because it is consumed by the confirmation UX. The player reads, edits, and confirms during the ~1.5 seconds of transcription. Instant STT would actually require an artificial pause for the same confirmation step.

## Design: React Application

### Stack

- **Vite** — fast builds, hot module replacement for rapid iteration
- **React 19** + **TypeScript** — the developer's primary expertise
- **Web Audio API** — three-channel mixer (music, SFX, voice)
- **Transformers.js v3** — local Whisper STT with WebGPU
- **Native WebSocket API** — no socket.io overhead
- **Native WebRTC API** — peer-to-peer voice

### Application Structure

```
client/
├── src/
│   ├── App.tsx                    # Root layout, WebSocket provider
│   ├── components/
│   │   ├── NarrativeView.tsx      # Scrolling narrative with inline images
│   │   ├── PartyPanel.tsx         # Character portraits, HP, status effects
│   │   ├── InputBar.tsx           # Action text + aside toggle
│   │   ├── TranscriptPreview.tsx  # STT confirmation overlay
│   │   ├── AudioStatus.tsx        # Now-playing bar, volume sliders
│   │   ├── ConnectScreen.tsx      # Server URL + player name entry
│   │   └── CharacterCreation/     # Multi-step character builder
│   ├── hooks/
│   │   ├── useWebSocket.ts        # Connection, reconnect, message dispatch
│   │   ├── useAudio.ts            # Web Audio API: music, SFX, voice channels
│   │   ├── useVoiceChat.ts        # WebRTC peer mesh management
│   │   ├── usePushToTalk.ts       # PTT key binding + mic routing
│   │   ├── useWhisper.ts          # Transformers.js local STT
│   │   └── useGameState.ts        # Client-side state from server messages
│   ├── audio/
│   │   ├── AudioEngine.ts         # Web Audio API wrapper (3 channels)
│   │   ├── Crossfader.ts          # Music crossfade via GainNode ramps
│   │   └── Ducker.ts              # TTS-triggers-music-duck policy
│   ├── protocol/
│   │   └── messages.ts            # MessageType enum, GameMessage type (mirrors server)
│   └── theme/
│       └── GenreTheme.ts          # CSS variable injection from server theme data
├── public/
│   └── index.html
├── package.json
├── vite.config.ts
└── tsconfig.json
```

### Key Components

**NarrativeView** — The Primer. A scrolling HTML narrative flow with inline images, genre-themed typography, whisper blocks with accent borders. Appends narration blocks as they arrive from the server. Supports streaming chunks (`NARRATION_CHUNK` / `NARRATION_END`) for real-time text delivery. CSS is the genre pack's `client_theme.css` loaded as a real `<link>` tag.

**PartyPanel** — Character portraits, HP bars, status effects. Collapsible to icon strip. Updated via `PARTY_STATUS` messages. Only shows what this player is allowed to see (silent asymmetry preserved).

**InputBar** — Primary action input. Secondary aside-to-Narrator input (Shift+Enter to expand). Sends `PLAYER_ACTION` with optional `aside` field. PTT indicator glows when held.

**TranscriptPreview** — Overlay that appears after PTT release showing the Whisper transcript. Editable. Enter to confirm and submit. Escape to discard.

**AudioStatus** — Bottom dock bar. Now-playing track name. Volume sliders for music, SFX, and voice channels. Mute toggles.

**ConnectScreen** — Server URL input, player name entry, "Click to enter the game" button (required for browser audio autoplay policy). Genre crest and world name displayed after connection.

### Key Hooks

**useWebSocket** — Manages WebSocket lifecycle: connect, reconnect with exponential backoff, message serialization/deserialization, binary frame handling for TTS audio. Provides `send()` and message event callbacks typed to `MessageType`.

**useAudio** — Wraps `AudioEngine` for React lifecycle. Handles `AUDIO_CUE` messages (mood changes, SFX triggers), `VOICE_AUDIO` binary frames for TTS playback. Manages audio context resume on user gesture.

**useVoiceChat** — WebRTC peer mesh management. Creates/destroys peer connections as players join/leave. Routes `VOICE_SIGNAL` messages for SDP and ICE exchange. Exposes per-peer audio streams and mute controls.

**usePushToTalk** — Binds Space key. On press: mute WebRTC send track, start MediaRecorder. On release: stop recording, unmute WebRTC, feed audio to `useWhisper`, surface transcript in `TranscriptPreview`.

**useWhisper** — Initializes Transformers.js pipeline on mount (with loading state for first-time 75MB download). Exposes `transcribe(audioBuffer)` that returns text. Detects WebGPU availability, falls back to WASM.

### Genre Theme CSS Injection

Server sends the genre theme CSS URL on session join. Client loads it as a real `<link>` tag — no JavaScript bridge, no `runJavaScript()`, no Qt style leaking.

```typescript
useEffect(() => {
  if (genreThemeUrl) {
    const link = document.createElement('link');
    link.rel = 'stylesheet';
    link.href = genreThemeUrl;
    document.head.appendChild(link);
  }
}, [genreThemeUrl]);
```

Genre packs already ship `client_theme.css` files with CSS variables (`--primary`, `--accent`, `--background`, etc.), custom fonts, texture backgrounds, pull quote styling, dinkus glyphs. In a real browser these work as designed. The five existing genre pack stylesheets require zero modification.

### The Primer Metaphor Preserved

> **Diamonds and Coal.** Detail signals importance. Match narrative detail to narrative weight.

The UI layout preserves the illustrated book metaphor from the PySide6 ADR:

- Narrative panel dominates (~70% horizontal space). The book is the experience.
- Inline images within narrative flow, not separate panels or modals.
- Genre-themed typography: custom fonts, pull quotes, drop caps, dinkus separators.
- Side panel (party, quest log) is collapsible.
- No text chat. Voice-only player communication. Text input is game actions and Narrator notes.
- Audio status docks unobtrusively at bottom.

The container is invisible. The story is everything.

## Functional Requirements

| FR | Description | Priority |
|----|-------------|----------|
| **FR-1** | WebSocket connection with auto-reconnect and exponential backoff | P1 |
| **FR-2** | Narrative rendering — append `NARRATION` and `NARRATION_CHUNK` messages as styled HTML blocks with auto-scroll | P1 |
| **FR-3** | Text input — send `PLAYER_ACTION` with action text and optional aside | P1 |
| **FR-4** | Genre CSS theming — load `client_theme.css` as real `<link>` tag, CSS variables for all visual properties | P1 |
| **FR-5** | Server TTS playback — receive `VOICE_AUDIO` binary frames, play via Web Audio API voice channel | P1 |
| **FR-6** | Local browser Whisper STT — Transformers.js whisper-tiny.en with WebGPU, fallback to WASM | P1 |
| **FR-7** | Push-to-talk — Space key capture, MediaRecorder, local Whisper transcription, transcript preview with edit/confirm/discard | P1 |
| **FR-8** | Music playback — fetch genre pack tracks via HTTP, play with Web Audio API, respond to `AUDIO_CUE` mood changes | P1 |
| **FR-9** | SFX playback — play sound effects from `AUDIO_CUE` triggers via Web Audio API | P1 |
| **FR-10** | Connect screen — server URL, player name, "click to enter" for audio autoplay policy | P1 |
| **FR-11** | WebRTC group voice — peer-to-peer full mesh, STUN/TURN, via `VOICE_SIGNAL` relay | P2 |
| **FR-12** | PTT mic muting — mute WebRTC send track during PTT recording | P2 |
| **FR-13** | Character creation flow — render `CHARACTER_CREATION` scenes, choice selection, freeform input, name entry | P2 |
| **FR-14** | Party panel — character portraits, HP bars, status effects from `PARTY_STATUS` messages | P2 |
| **FR-15** | Inline images — render `IMAGE` messages within narrative flow | P2 |
| **FR-16** | Volume controls — per-channel sliders (music, SFX, voice), mute toggles, persist in localStorage | P2 |
| **FR-17** | Audio ducking — reduce music volume during TTS voice playback, restore after | P2 |
| **FR-18** | Music crossfade — smooth transition between tracks on mood change | P2 |
| **FR-19** | Streaming text — render `NARRATION_CHUNK` messages as they arrive for real-time text delivery | P2 |
| **FR-20** | Map overlay — render `MAP_UPDATE` messages as fog-of-war tactical map | P3 |
| **FR-21** | Quest log — display active quests and objectives | P3 |
| **FR-22** | Inventory panel — display `INVENTORY` messages with item details | P3 |
| **FR-23** | Responsive layout — usable on tablet-sized screens (1024px+) | P3 |
| **FR-24** | Mobile layout — functional on phone screens with collapsed side panel | P3 |

## Out of Scope

- **Orchestrator changes.** The Orchestrator, MultiplayerSession, PerceptionRewriter, TurnManager, and all game logic remain untouched.
- **Game logic changes.** No changes to agents, combat resolution, NPC behavior, world state, trope engine, or any game mechanics.
- **New message protocol.** The existing `GameMessage` / `MessageType` protocol is reused. One addition: `VOICE_AUDIO` for server-to-client TTS binary frames.
- **Mobile-first design.** The primary target is desktop browsers (1440px+). Responsive/mobile is P3 polish.
- **Offline play.** The game requires a server connection for the Orchestrator, agents, and game state. Offline mode is not a goal.
- **Server-side STT.** Whisper runs locally in the browser. No audio upload, no server STT load.
- **Multi-server deployment.** Single M3 Max server. No horizontal scaling, no cloud deployment.
- **Automated testing infrastructure for the client.** Unit tests for hooks and components are good practice but not gating for initial delivery.

## Success Metrics

| Metric | Target | Timeframe |
|--------|--------|-----------|
| Playable text session (connect, narrate, input, genre CSS) | Working | 1 week |
| Audio pipeline (server TTS playback, music, SFX) | Working | 2 weeks |
| Voice chat (WebRTC group voice, PTT with local STT) | Working | 3 weeks |
| Genre CSS theming quality | Matches or exceeds PySide6 client | 2 weeks |
| Local STT latency (PTT release to transcript display) | < 2 seconds | 3 weeks |
| Python dependencies on client | Zero | Week 1 |
| Player join friction | URL only — no install, no account | Week 1 |
| Client LOC | < 3000 (presentation layer only) | 3 weeks |

## Dependencies

| Dependency | Status | Blocks |
|------------|--------|--------|
| ADR: React Web Client (`docs/adr-react-web-client.md`) | Proposed | Architecture decisions |
| Server-side TTS service (Kokoro streaming over WebSocket) | Needs implementation | FR-5 (TTS playback) |
| Static asset serving (genre pack files over HTTP) | Needs route addition | FR-4 (CSS), FR-8 (music), FR-9 (SFX) |
| WebSocket game server (`sidequest/server/app.py`) | Exists | FR-1 (connection) |
| Message protocol (`sidequest/server/protocol.py`) | Exists, needs `VOICE_AUDIO` addition | FR-5 (TTS binary frames) |
| Genre pack CSS (`client_theme.css` files) | Exists for all 5 packs | FR-4 (theming) |
| WebRTC signaling relay (`sidequest/server/voice_signaling.py`) | Exists | FR-11 (voice chat) |
