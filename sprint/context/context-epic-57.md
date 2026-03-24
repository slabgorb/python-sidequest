# E57: React Web Client — Replace PySide6 Desktop Client — Epic Context

## Overview

Replace the PySide6 desktop client with a React web application served from the existing aiohttp game server. Move TTS synthesis to the server (Kokoro streaming over WebSocket binary frames). Keep STT local in the browser (Transformers.js whisper-tiny.en with WebGPU). Preserve the existing WebSocket protocol, game server, Orchestrator, and all game logic unchanged.

The developer's expertise is React. PySide6 wraps Chromium anyway — the shell adds friction without value. A browser client means zero-install distribution (a URL), real CSS, real DevTools, and the component model the developer thinks in.

See `docs/adr-react-web-client.md` for the full architectural design. See `docs/prd-react-web-client.md` for functional requirements.

### What "Done" Looks Like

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

## Technical Architecture

### Architecture Diagram

```
Browser (React + Vite)
  ├── React UI
  │   ├── NarrativeView (HTML narrative, inline images)
  │   ├── InputBar (action text + aside toggle)
  │   ├── TranscriptPreview (STT confirmation overlay)
  │   ├── ConnectScreen (server URL + player name)
  │   └── AudioStatus (now-playing, volume controls)
  ├── WebSocket client (native WebSocket API)
  ├── Web Audio API
  │   ├── Music channel (crossfade, genre tracks)
  │   ├── SFX channel (combat, environment)
  │   └── Voice channel (narrator TTS playback)
  ├── Local Whisper STT (Transformers.js + WebGPU)
  │   └── whisper-tiny.en — 75MB cached in IndexedDB
  └── MediaStream API (mic capture for PTT)
        │
        ↓ WebSocket (JSON text + binary TTS audio)
        │
Game Server (M3 Max, aiohttp — unchanged)
  ├── Static file serving (React build + genre assets)
  ├── WebSocket handler (GameServer dispatch — unchanged)
  ├── Server-side Kokoro TTS → stream opus/PCM to client
  └── Renderer daemon connection (Flux, ACE-Step — unchanged)
```

### Directory Structure

```
client/
├── src/
│   ├── App.tsx                 # Root layout, WebSocket provider
│   ├── components/
│   │   ├── NarrativeView.tsx   # Scrolling narrative with inline images
│   │   ├── InputBar.tsx        # Action input + aside toggle
│   │   ├── TranscriptPreview.tsx  # STT confirmation overlay
│   │   ├── ConnectScreen.tsx   # Server URL + player name
│   │   └── AudioStatus.tsx     # Now-playing bar, volume controls
│   ├── hooks/
│   │   ├── useWebSocket.ts     # Connection, reconnect, message dispatch
│   │   ├── useAudio.ts         # Web Audio API: music, SFX, voice
│   │   ├── usePushToTalk.ts    # PTT key binding + mic routing
│   │   ├── useWhisper.ts       # Transformers.js local STT
│   │   └── useGameState.ts     # Client-side state from server messages
│   ├── audio/
│   │   ├── AudioEngine.ts      # Web Audio API wrapper (3 channels)
│   │   ├── Crossfader.ts       # Music crossfade via GainNode ramps
│   │   └── Ducker.ts           # TTS-triggers-music-duck policy
│   ├── protocol/
│   │   └── messages.ts         # MessageType enum, GameMessage type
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
57-1 (React shell) ──┬── 57-2 (NarrativeView)
                      ├── 57-3 (InputBar)
                      ├── 57-6 (Web Audio engine) ──┬── 57-7 (TTS voice playback)
                      │                              └── 57-8 (Music/SFX playback)
                      └── 57-9 (Local Whisper STT) ── 57-10 (PTT + transcript)

57-11 (Static serving) ──┬── 57-4 (Genre CSS theming)
                          └── 57-8 (Music/SFX playback)

57-5 (Server TTS) ── 57-7 (TTS voice playback)
```

**Parallel lanes after 57-1:**
- Lane A: 57-2 (NarrativeView) + 57-3 (InputBar) — text-only gameplay
- Lane B: 57-11 (Static serving) → 57-4 (Genre CSS) — themed gameplay
- Lane C: 57-6 (Web Audio) → 57-7 (TTS playback) + 57-8 (Music/SFX) — full audio
- Lane D: 57-5 (Server TTS) — server work, feeds into 57-7
- Lane E: 57-9 (Local Whisper) → 57-10 (PTT) — voice input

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
