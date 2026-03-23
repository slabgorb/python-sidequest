# Epic 52: Multiplayer Pacing & Turn Flow

## Overview

Redesign the multiplayer interaction loop so the custom client feels like a table, not a terminal. Currently every player input triggers a full narrator cycle (8-15 second freeze), only one player can act at a time, and there's no distinction between a solo action and a party movement. This epic introduces action batching, streaming narration, voice input framing, and turn mode switching.

**Priority:** P1
**Repo:** sidequest (standalone)
**Stories:** 8 (28 points)

## Planning Documents

| Document | Relevant Sections |
|----------|-------------------|
| **ADR: Custom PySide6 Game Client** (`docs/adr-custom-game-client.md`) | Architecture diagram, MultiplayerSession/TurnManager/WebSocket integration, FR19 (barrier-sync), walkie-talkie model |
| **ADR: Discord Multiplayer** (`docs/adr-discord-multiplayer.md`) | MultiplayerSession design, TurnManager barrier-sync, MessageComposer prompt formatting |
| **PRD: Custom Game Client** (`sprint/planning/prd-custom-game-client.md`) | FR19-FR20 (turn collection), walkie-talkie model, audio coordination |
| **PRD: Voice Interaction** (`sprint/planning/prd-voice-interaction.md`) | Push-to-talk flow, Whisper STT integration, transcript handling |

## Background

### The Playtest Problem

The 2026-03-22 multiplayer playtest revealed a fundamental interaction design flaw: **the game treats every input as a full narrative turn.** When a player types or speaks, the narrator processes it alone (8-15 seconds), and everyone else waits. This creates three cascading problems:

1. **Participation drops.** The cost of saying anything is a full freeze cycle. Players stop contributing because every input blocks everyone.
2. **No group movement.** When the whole party wants to go somewhere, there's no way to express "we all agree" without four separate narrator calls.
3. **No input classification.** In voice mode (walkie-talkie), the system can't distinguish between a character speaking in-world, a character performing an action, or a player emoting — all voice input looks the same after transcription.

### What a Good DM Does

A tabletop DM doesn't respond to every utterance individually. They:
- Listen to cross-talk and wait for an action to emerge
- Batch simultaneous declarations: "Thrain kicks the door while Elara covers the hallway"
- Respond to the group, not to individuals (in exploration mode)
- Switch to structured turns only for combat or high-stakes negotiation

The custom client needs to replicate this natural pacing.

### Current State

- **`TurnManager`** (`game/turn_manager.py`) implements barrier-sync: waits for ALL players to submit before resolving. Correct for combat, wrong for exploration.
- **`MultiplayerSession`** (`game/multiplayer_session.py`) coordinates turns via `TurnManager` + `MessageComposer`. Not wired into the server — server processes each `PLAYER_ACTION` independently.
- **Server** (`server/app.py`) handles each action immediately via `handle_player_input()`. No batching, no collect window.
- **Narrator response** is bulk delivery — orchestrator waits for full Claude response, sends single `NARRATION` message. No streaming.
- **Voice synthesis** already streams sentence-by-sentence via `SynthesisStream` with 3-sentence lookahead. TTS is ready for streaming; narration text delivery is not.
- **`MicRouter`** (`client/mic_router.py`) captures PTT audio. `WhisperTranscriber` integration (Epic 46) produces text. No framing classification on the transcript.

## Technical Architecture

### The Player Experience Loop

```
HOLD KEY → SPEAK → RELEASE → [transcribe] → [classify] → [preview] → [collect] → [narrate] → [render] → ABSORB
                                  ~2s          ~5ms         2s          3-5s        streaming     2-3s
```

### Component Diagram

```
Player PTT audio
       │
       ▼
  MicRouter → WhisperTranscriber → transcript
       │                                │
       │                          FramingClassifier
       │                          (SPEECH|ACTION|EMOTE|META)
       │                                │
       │                          TranscriptPreview (2s flash confirm)
       │                                │
       ▼                                ▼
  WebRTC voice mesh              CollectWindow (server-side)
  (group chat while               ├── adaptive timer (3-5s)
   PTT not held)                  ├── resets on each new input
                                  ├── broadcasts pending actions
                                  └── fires when timer expires
                                        │
                                        ▼
                                  TurnModeRouter
                                  ├── FREE_PLAY → immediate fire after collect
                                  ├── STRUCTURED → barrier sync (all must submit)
                                  └── CINEMATIC → narrator drives, no player input
                                        │
                                        ▼
                                  MultiplayerSession.resolve_turn()
                                  → MessageComposer.compose(actions)
                                  → Orchestrator.handle_player_input()
                                        │
                                        ▼
                                  StreamingNarrationDelivery
                                  ├── token-level text to WebSocket
                                  ├── sentence-level TTS via SynthesisStream
                                  └── images/audio in background
```

### Key Files

| File | Status | Purpose |
|------|--------|---------|
| `sidequest/server/app.py` | Existing | `_handle_action()` — replace single-player dispatch with collect window |
| `sidequest/server/protocol.py` | Existing | `MessageType` enum — add `ACTION_QUEUE`, `TURN_MODE` types |
| `sidequest/game/turn_manager.py` | Existing | Barrier-sync state machine — used by STRUCTURED mode only |
| `sidequest/game/multiplayer_session.py` | Existing | Turn coordination — wire into server action handler |
| `sidequest/game/message_composer.py` | Existing | Composes multi-player prompt — used by collect window |
| `sidequest/orchestrator.py` | Existing | `handle_player_input()` — add streaming response support |
| `sidequest/client/mic_router.py` | Existing | PTT capture — transcript feeds into framing classifier |
| `sidequest/client/narrative_view.py` | Existing | `QWebEngineView` — add streaming text append |
| `sidequest/server/collect_window.py` | **New** | Adaptive timer, action queue, broadcast pending actions |
| `sidequest/server/turn_mode.py` | **New** | Turn mode state machine (FREE_PLAY/STRUCTURED/CINEMATIC) |
| `sidequest/game/framing_classifier.py` | **New** | SPEECH/ACTION/EMOTE/META classification on transcripts |
| `sidequest/client/transcript_preview.py` | **New** | Flash-confirm UI widget (2s auto-send with cancel) |

### Collect Window Design

```python
class CollectWindow:
    """Server-side action batcher with adaptive timer."""

    def __init__(self, player_count: int):
        self._actions: dict[str, FramedAction] = {}
        self._timer: asyncio.TimerHandle | None = None
        self._delay = self._adaptive_delay(player_count)

    def submit(self, player_id: str, action: FramedAction) -> None:
        self._actions[player_id] = action
        self._broadcast_queue()    # show pending actions to all clients
        self._reset_timer()        # restart countdown from this input

    def _adaptive_delay(self, n: int) -> float:
        if n <= 1: return 0.0      # solo: fire immediately
        if n <= 3: return 3.0      # small group
        return 5.0                  # large group

    def _on_timer_expire(self) -> None:
        # Collect window closed — resolve the turn
        self._resolve(dict(self._actions))
        self._actions.clear()
```

### Action Framing

Each transcript is classified before entering the collect window:

| Tag | Meaning | Signal Words | Narrator Treatment |
|-----|---------|-------------|-------------------|
| `SPEECH` | Character speaks in-world | "I say", "I tell", "I ask", direct quotes | Narrator quotes the character |
| `ACTION` | Character performs physical act | "I search", "I attack", "I open" | Narrator describes outcome |
| `EMOTE` | Character body language/internal | "I look nervous", "I smile" | Narrator reflects in scene |
| `META` | Player asking about rules | "Can I", "What's my", "How does" | Quick mechanical response, not narration |

Classification can be rule-based for obvious patterns (cheap, <1ms) with a haiku-tier LLM fallback for ambiguous cases.

### Streaming Narration

Replace bulk narrator delivery with token-level streaming:

1. Orchestrator yields partial Claude response as tokens arrive
2. Server sends chunked `NARRATION` messages over WebSocket
3. Client appends text incrementally via `narrative_view.appendMarkdown()`
4. `SynthesisStream` begins TTS on first complete sentence (already supports this)
5. Players see and hear narration 1-2 seconds after action, not 15

### Turn Mode Transitions

The narrator (or intent router) signals mode changes via state patches:

| Transition | Trigger | Effect |
|-----------|---------|--------|
| → `STRUCTURED` | "Roll for initiative" / combat begins | Barrier sync, explicit per-player prompts |
| → `FREE_PLAY` | "The battle ends" / combat resolves | Collect window, any player can act |
| → `CINEMATIC` | Major reveal, NPC monologue | Narrator drives, no player input expected |
| → `FREE_PLAY` | Cinematic ends with prompt | Returns to collect window |

## Cross-Epic Dependencies

**Depends on:**
- Epic 42 (Custom Client) — PySide6 client, WebSocket server, `narrative_view`, `MicRouter`. **Already built.**
- Epic 46 (Voice Input) — `WhisperTranscriber`, push-to-talk wiring. **Partially built** (46-1 done, 46-2/46-3 in backlog).
- Epic 49 (Voice Chat) — WebRTC peer mesh for group voice during collect window. **In backlog.** Not blocking — pacing works without voice chat (text input still batches).

**Depended on by:**
- Epic 53 (RAG Lore Retrieval) — Streaming narration benefits from relevant lore context (less irrelevant content to stream past).
- Any future combat epic — STRUCTURED turn mode provides the framework for combat turn resolution.
