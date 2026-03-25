# ADR: Custom PySide6 Game Client

**Status:** Superseded
**Date:** 2026-03-22
**Superseded by:** [ADR: React Web Client](adr-react-web-client.md) — React replaced PySide6 due to development friction and component model mismatch.
**Spike:** Epic 40, Story 40-3
**Design Reference:** Neal Stephenson, *The Diamond Age* — The Young Lady's Illustrated Primer

## Context

SideQuest has two frontends: a Textual TUI (`sidequest/ui/app.py`) for single-player and a Discord bot (`sidequest/discord/bot.py`) for multiplayer. Two playtesting sessions exposed Discord's structural limitations:

1. **No mic routing control.** The walkie-talkie voice model (hold key to talk to Narrator, release for group chat) requires cutting the local mic from the group audio stream. Discord's API does not expose this. The current `VoicePipeline` captures all voice from all users, requiring an `UtteranceClassifier` to guess intent — rejected as unreliable and incompatible with information isolation.

2. **Narrative delivery breaks immersion.** Discord's 2000-character limit forces paragraph splitting. Scene illustrations are attachments that scroll separately from text. The illustrated-book experience (inline images, genre-themed typography, flowing prose) cannot be reproduced in Discord embeds.

3. **No silent asymmetric information.** `PerceptionRewriter` produces per-player narration, but Discord delivers it via DMs — which feel like leaving the room and leak information through visible DM activity. True silent asymmetry requires each player to have their own rendering surface with no shared channel.

4. **No local audio coordination.** Each player needs local TTS, music, and SFX playback, but Discord's voice channel is a single shared stream. The `DiscordVoiceAdapter` streams TTS into the voice channel, causing double-playback bugs (local + voice, see `cec23a5`) and preventing per-player volume control.

5. **Discord as an operational dependency.** Bot tokens, rate limits, API deprecations, DAVE E2EE handshake issues, Opus library loading on macOS ARM64.

The Orchestrator is already transport-agnostic: `handle_player_input(str) -> str`. `MultiplayerSession` sits between the transport and the Orchestrator, handling turn coordination and perception rewrites. This architecture was designed for frontend swaps.

## Decision

**Replace the Discord bot with a custom PySide6 desktop client connecting to a WebSocket game server. Add WebRTC peer-to-peer voice chat built into the client. Keep all existing game logic, voice synthesis, audio pipeline, and multiplayer coordination unchanged.**

### Design Reference: The Primer

The UI is modeled on the Young Lady's Illustrated Primer from Stephenson's *Diamond Age*:

- Each player has their own Primer (silent asymmetry — different narration per copy)
- The AI Narrator is the ractor — speaks through the book via TTS
- Push-to-talk is speaking to the Primer — you talk to your book
- Illustrations appear inline with narrative text, genre-themed
- The book adapts to each reader's perception and status effects

**Primer, not iBooks.** No skeuomorphism — no fake page textures, leather bindings, or page curl animations. The "book" is the experience model (narrative flow with inline illustrations), not a visual treatment. Think NYT Snowfall: beautiful content flow, invisible container.

### Architecture

```
                     ┌──────────────────────────────┐
                     │    Game Server (M3 Max)       │
                     │                               │
                     │  WebSocket Server (aiohttp)   │
                     │       │                       │
                     │  MultiplayerSession           │
                     │   ├── TurnManager             │
                     │   ├── MessageComposer         │
                     │   └── PerceptionRewriter      │
                     │       │                       │
                     │  Orchestrator                 │
                     │   ├── Agent Council           │
                     │   ├── RenderQueue             │
                     │   └── AudioInterpreter        │
                     │                               │
                     │  WebRTC Signaling (relay)     │
                     └──────────┬────────────────────┘
                                │ ws:// + WebRTC
                                │
                 ┌──────────────┼──────────────┐
                 │              │              │
         ┌───────┴──────┐ ┌────┴───────┐ ┌────┴───────┐
         │  Client A    │ │  Client B  │ │  Client C  │
         │  PySide6     │ │  PySide6   │ │  PySide6   │
         │              │ │            │ │            │
         │ QWebEngine   │ │ QWebEngine │ │ QWebEngine │
         │ (narrative)  │ │ (narrative)│ │ (narrative)│
         │              │ │            │ │            │
         │ Local TTS    │ │ Local TTS  │ │ Local TTS  │
         │ Local Music  │ │ Local Music│ │ Local Music│
         │ Local SFX    │ │ Local SFX  │ │ Local SFX  │
         │              │ │            │ │            │
         │ WebRTC Voice │◄─►WebRTC    │◄─►WebRTC    │
         │ (peer mesh)  │ │ Voice      │ │ Voice      │
         │              │ │            │ │            │
         │ Whisper STT  │ │ Whisper    │ │ Whisper    │
         │ (local)      │ │ STT        │ │ STT        │
         └──────────────┘ └────────────┘ └────────────┘
```

### Principle: Don't Touch the Orchestrator (Again)

Same principle as the Discord ADR. The Orchestrator stays unchanged. `MultiplayerSession` stays unchanged. The WebSocket server is a thin transport layer that replaces `SidequestBot` — it receives JSON messages from clients, calls `MultiplayerSession.submit_action()`, and delivers per-player narration back over WebSocket.

### Principle: Silent Asymmetry is Absolute

Each client receives only its player's narration stream. There are no UI indicators of private information — no "[The Narrator shared something with Kael]" signals, no whisper chrome visible to other players, no configurable toggle. Information revelation happens only through in-fiction narration. A charmed player sees charmed narration and has no way to know it differs.

This is already how `PerceptionRewriter` works — it produces a `dict[str, str]` where each player ID maps to their personalized text. The custom client simply renders its own entry.

### Principle: Audio is Local

Each client runs its own TTS engine, music player, and SFX player. The server sends audio *cues* (mood changes, SFX triggers, voice text) over WebSocket, not audio *data*. This eliminates bandwidth concerns, lets each player control their own volume, and reuses the entire `LocalVoiceAdapter` + `AudioMixer` + voice pipeline without modification.

### Principle: Voice-Only Communication

There is no text chat between players. WebRTC voice is the only player-to-player communication channel. Text input is exclusively for game actions and secret notes to the Narrator. Players talk with their voices; the game responds through the book.

## Component Design

### 1. WebSocket Message Protocol (`sidequest/server/protocol.py`)

All client-server communication uses typed JSON over a single WebSocket connection per client.

```python
class MessageType(str, Enum):
    # Client -> Server
    PLAYER_ACTION = "player_action"      # {action: str, aside: str | None}
    SESSION_CONTROL = "session_control"  # {command: "join"|"leave"|"save"|"load"}
    VOICE_SIGNAL = "voice_signal"        # WebRTC signaling (offer/answer/ice)

    # Server -> Client
    NARRATION = "narration"              # {text: str, segments: list[NarrationSegment]}
    COMBAT_EVENT = "combat_event"        # {fields: list, turn_footer: str | None}
    MAP_UPDATE = "map_update"            # {map_data: dict, fog_changes: list}
    AUDIO_CUE = "audio_cue"             # {mood: str, sfx_triggers: list, music_track: str}
    IMAGE = "image"                      # {url: str, description: str}
    VOICE_TEXT = "voice_text"            # {segments: list[VoiceSegment]} (for local TTS)
    TURN_STATUS = "turn_status"          # {status: "waiting"|"resolved", pending: list}
    PARTY_STATUS = "party_status"        # {characters: list[CharacterSummary]}
    SESSION_EVENT = "session_event"      # {event: "player_joined"|"player_left"|...}
    CHARACTER_CREATION = "character_creation"  # {scene: dict, state: str}

@dataclass
class GameMessage:
    type: MessageType
    payload: dict
    player_id: str | None = None
    timestamp: float = field(default_factory=time.time)
```

The server never sends a message to the wrong client — per-player delivery is handled by `MultiplayerSession` and the server routes to the correct WebSocket.

### 2. WebSocket Game Server (`sidequest/server/app.py`)

```python
class GameServer:
    """WebSocket server wrapping MultiplayerSession.

    This is the same role SidequestBot.on_message() plays —
    thin I/O dispatch between transport and game logic.
    """

    def __init__(self, orchestrator: Orchestrator):
        self.session: MultiplayerSession | None = None
        self.clients: dict[str, WebSocketResponse] = {}  # player_id -> ws

    async def dispatch(self, player_id: str, msg: GameMessage):
        match msg.type:
            case MessageType.PLAYER_ACTION:
                result = await self.session.submit_action(
                    player_id, msg.payload["action"],
                    aside=msg.payload.get("aside"),
                )
                if result.status == TurnStatus.RESOLVED:
                    await self.deliver_turn_result(result)
            case MessageType.VOICE_SIGNAL:
                await self.relay_signal(player_id, msg.payload)
            case MessageType.SESSION_CONTROL:
                await self.handle_session_control(player_id, msg.payload)

    async def deliver_turn_result(self, result: TurnResult):
        """Send each player their personalized narration."""
        for player_id, narration in result.narration.items():
            await self.send(player_id, MessageType.NARRATION, {
                "text": narration,
            })
```

**Library choice: aiohttp.** Async, lightweight, well-suited for WebSocket servers. Not FastAPI — we are not building a REST API, just a WebSocket endpoint.

### 3. WebRTC Voice Channel (`sidequest/server/voice_signaling.py`)

Voice chat uses WebRTC peer-to-peer in a full mesh topology. The server is only a signaling relay — it forwards SDP offers, answers, and ICE candidates between clients. No audio passes through the server.

**Why full mesh, not SFU:** At tabletop party sizes (2-5 players), each client has N-1 peer connections — trivial for modern hardware. An SFU adds server-side media processing for no benefit at this scale.

**Library choice: aiortc.** Pure Python WebRTC implementation. Handles SDP negotiation, ICE, DTLS, SRTP. Works with asyncio.

**NAT traversal:** Public STUN server (Google's) for most cases. Optional TURN server for players behind symmetric NATs — can be a cheap VPS or Cloudflare's free TURN service.

### 4. PySide6 Client Application (`sidequest/client/`)

```
sidequest/client/
├── __init__.py
├── app.py              # QApplication + main window layout
├── narrative_view.py   # QWebEngineView — the Primer
├── party_panel.py      # Character status sidebar (portraits, HP, status)
├── input_bar.py        # Action input + note-to-Narrator
├── audio_status.py     # Now-playing bar
├── connection.py       # WebSocket client (aiohttp client session)
├── voice_chat.py       # WebRTC voice (aiortc) + peer mesh
├── mic_router.py       # Walkie-talkie push-to-talk routing
├── local_audio.py      # Local TTS + music + SFX via existing pipeline
├── theme_engine.py     # Genre CSS → QWebEngineView stylesheet
└── cli.py              # Entry point: sidequest --client <url>
```

### 5. QWebEngineView Narrative Interior (`narrative_view.py`)

The core of the Primer. A `QWebEngineView` rendering an HTML document themed by genre pack CSS. The client appends narration as HTML blocks as they arrive from the server.

```python
class NarrativeView(QWebEngineView):
    """Renders narrative HTML themed by genre CSS."""

    def set_genre_theme(self, css: str):
        """Inject genre CSS into the narrative document."""
        self._page.runJavaScript(
            f"document.getElementById('genre-theme').textContent = `{css}`;"
        )

    def append_narration(self, html: str):
        """Append narration block and scroll into view."""
        # Creates a div.narration-block, appends to #narrative, smooth-scrolls

    def append_image(self, url: str, alt: str):
        """Insert inline scene illustration within the narrative flow."""
```

This directly implements the illustrated-book model: narration text flows with inline images, themed by genre CSS, scrolling naturally like a well-designed long-form article.

### 6. Walkie-Talkie Push-to-Talk (`mic_router.py`)

The key component Discord could not provide.

```python
class MicRouter:
    """Routes local mic based on push-to-talk state.

    Default: mic → WebRTC group voice (always-on casual chat)
    PTT held: mic cut from WebRTC → local Whisper STT → text action via WebSocket
    """

    def on_ptt_pressed(self):
        self._voice_chat.mute_local_mic()
        self._audio_buffer.clear()

    def on_ptt_released(self):
        self._voice_chat.unmute_local_mic()
        audio = convert_audio(bytes(self._audio_buffer))
        transcript = await self._transcriber.transcribe(audio)
        if transcript.text.strip():
            await self._connection.send_action(transcript.text)
```

This reuses `WhisperTranscriber` and `convert_audio()` from `sidequest/discord/whisper_transcriber.py` with zero changes. The only difference is the audio source: local mic capture via `sounddevice` instead of Discord's `Sink.write()`.

### 7. Genre Pack CSS Theming (`sidequest/ui/web_theme.py`)

A new function alongside the existing `generate_theme_css()`:

```python
def generate_web_theme_css(theme: GenreTheme) -> str:
    """Convert GenreTheme → web CSS for QWebEngineView."""
    return f"""
    :root {{
        --primary: {theme.primary};
        --secondary: {theme.secondary};
        --accent: {theme.accent};
        --background: {theme.background};
        --surface: {theme.surface};
        --text: {theme.text};
    }}
    body {{
        background: var(--background);
        color: var(--text);
        font-family: 'Crimson Pro', Georgia, serif;
        max-width: 48em;
        margin: 0 auto;
        padding: 2em;
        line-height: 1.7;
    }}
    .narration-block {{ margin-bottom: 1.5em; }}
    .whisper {{
        border-left: 3px solid var(--accent);
        padding-left: 1em;
        font-style: italic;
    }}
    .scene-image {{
        max-width: 100%;
        border-radius: 4px;
        margin: 1em 0;
    }}
    """
```

Genre packs can optionally ship a `client_theme.css` file that completely overrides this default. The `GenreTheme` model already has `extra="allow"`, so packs can add web-specific fields (font family, background texture URL, transition style) without model changes.

### 8. UI Layout

```
+------------------------------------------------------------------+
|  [Genre Crest]   World Name              Turn N   |  [Settings]   |
+------------------------------------------------------------------+
|                                                    |              |
|  [QWebEngineView — narrative flow]                 | [Party]      |
|                                                    |  portraits   |
|  Narration text with inline illustrations...       |  HP bars     |
|                                                    |  status      |
|  +------------------------+                        |              |
|  |  [scene illustration]  |                        |--------------|
|  +------------------------+                        | [Quest Log]  |
|                                                    |              |
|  More narration continues below...                 |              |
+------------------------------------------------------------------+
| > action input                                                    |
| [pen] Note to Narrator...                        [walkie-talkie]  |
+------------------------------------------------------------------+
| Now Playing: track name                            [vol] [mute]   |
+------------------------------------------------------------------+
```

**Layout decisions:**

1. **Narrative panel dominates** — ~70% horizontal space. The book is the experience.
2. **Side panel is collapsible** — on smaller screens or by preference, collapses to icon strip.
3. **Whisper blocks are inline** — part of the narrative flow with accent border. Only the recipient sees them.
4. **Note-to-Narrator input is secondary** — collapsed row below main input. Shift+Enter or click to expand.
5. **No text chat** — voice-only player communication. Text input is game actions and Narrator notes.
6. **Audio status docks to bottom** — single-line, unobtrusive.
7. **Push-to-talk indicator** — subtle walkie-talkie icon in input bar glows when PTT is held. Only the active player sees their own state.

### 9. Secret Notes to the Narrator

The `aside` parameter on player actions enables secret communication:

```json
{
    "type": "player_action",
    "action": "I examine the merchant's jars",
    "aside": "I'm secretly palming one of the smaller jars"
}
```

The `MessageComposer` includes asides in a `[PRIVATE NOTES]` section visible only to the Narrator agent. Other players see only the action text. The Narrator incorporates the secret intent into the narration as it sees fit.

### 10. External Hosting

The server runs on the user's M3 Max, exposed via tunnel:

```bash
# Cloudflare Tunnel (preferred — stable, free tier)
cloudflared tunnel --url localhost:8765

# Or ngrok
ngrok http 8765
```

WebSocket and static files work through both tunnels. WebRTC uses STUN for NAT traversal with optional TURN fallback.

## What Changes in Existing Code

| File | Change | Why |
|------|--------|-----|
| `pyproject.toml` | Add `PySide6`, `aiohttp`, `aiortc`, `sounddevice` deps | Client + server libraries |
| `sidequest/main.py` | Add `--server` and `--client` flags | Entry points for new modes |
| `sidequest/ui/theme.py` | Add `generate_web_theme_css()` | Web CSS variant of theme generator |
| `sidequest/game/turn_manager.py` | Add `aside: str | None` to `submit()` | Secret notes to Narrator |
| `sidequest/game/message_composer.py` | Add `[PRIVATE NOTES]` section | Secret notes in composed prompt |

**That's it for existing code.** The server, client, and protocol are entirely new code in `sidequest/server/` and `sidequest/client/`.

## What We Reuse

| Existing Component | Reuse Strategy |
|---|---|
| `Orchestrator.handle_player_input()` | Called by server, unchanged |
| `MultiplayerSession` | Server wraps it directly, unchanged |
| `TurnManager` + `MessageComposer` | Used by MultiplayerSession, unchanged |
| `PerceptionRewriter` | Produces per-player narration, unchanged |
| `CharacterBuilder` | Driven over WebSocket, unchanged |
| `GameState.save()`/`load()` | Same save files, unchanged |
| `SceneInterpreter` + `RenderQueue` | Wire `on_complete` to WebSocket image delivery |
| `MusicDirector` + `AudioInterpreter` | Run server-side, send cues over WebSocket |
| `LocalVoiceAdapter` | Reused directly in client for local TTS |
| `AudioMixer` | Reused directly in client for music/SFX |
| `WhisperTranscriber` + `convert_audio()` | Reused in client for push-to-talk STT |
| `VoiceRouter` + `SynthesisStream` | Reused in client for TTS pipeline |
| `VoicePresetRegistry` + TTS engines | Reused in client |
| Genre pack system | Same packs, same prompts, add CSS theming |

**Components NOT reused (Discord-specific):**

| Component | Why Not |
|---|---|
| `DiscordVoiceAdapter` | Replaced by client-local `LocalVoiceAdapter` (already exists) |
| `VoiceReceiver` (Pycord Sink) | Replaced by local mic capture via `sounddevice` |
| `VoicePipeline` (Discord wiring) | Replaced by `MicRouter` with push-to-talk |
| `UtteranceClassifier` | Eliminated by push-to-talk design |
| `TranscriptRouter` | Server routes from WebSocket player_id instead |
| `ListeningIndicator` | Not needed (push-to-talk is explicit) |
| `ThinkingSounds` | Client handles its own UX cues |

## Consequences

**Positive:**
- Full control over player experience: typography, layout, inline images, genre theming
- Walkie-talkie voice model is implementable (local mic routing control)
- Per-player local audio: independent volume, no double-playback bugs
- Silent asymmetry is native — each WebSocket delivers only its player's stream
- No external service dependency
- Illustrated-book metaphor extends from TUI to rich HTML rendering
- Genre packs gain a powerful theming surface (web CSS, fonts, textures)
- Massive code reuse: Orchestrator, MultiplayerSession, voice pipeline, audio pipeline all unchanged

**Negative:**
- QWebEngineView adds ~100-200MB to application size (Chromium engine)
- Players must install a desktop application (higher friction than joining a Discord server)
- Genre pack audio files must be distributed to clients (bundle, HTTP download, or out-of-band)
- WebRTC NAT traversal may require a TURN server for some network configurations
- Significant new code: server (~500 LOC), client (~2000 LOC), protocol (~200 LOC)

**Risks:**
- **PySide6 + asyncio integration.** PySide6 has its own event loop (`QApplication.exec`). Integration with asyncio requires `qasync` or a similar bridge. Well-trodden but needs care to avoid blocking the UI thread.
- **aiortc maturity.** Less battle-tested than browser WebRTC. Voice quality needs playtesting. Fallback: text-only mode if voice fails.
- **Genre pack distribution.** Audio files are local to the server. Clients need them for local playback. Initial approach: server serves via HTTP on connect.
- **Cross-platform packaging.** Target macOS only initially. Add Windows/Linux later via PyInstaller.

## Implementation Phases

| Phase | Contents | Playable After? | Risk |
|-------|----------|-----------------|------|
| **1: Server** | WebSocket server, message protocol, GameServer dispatch | With wscat | Low |
| **2: Client Shell** | PySide6 app, QWebEngineView, WebSocket client, text I/O, character creation | Yes (text only) | Low |
| **3: Genre Theming** | `generate_web_theme_css()`, genre CSS injection, inline images, party panel | Yes (themed) | Low |
| **4: Local Audio** | Audio cue protocol, client-side TTS + music + SFX | Yes (with sound) | Medium |
| **5: Voice Chat** | WebRTC peer mesh, push-to-talk, Whisper STT, walkie-talkie routing | Yes (full voice) | High |
| **6: Asymmetric UX** | NarrationSegment model, whisper rendering, aside input, sub-turns | Yes (full) | Medium |

Phases 1-2 are the critical path. Phase 5 is highest risk (WebRTC + NAT). Each phase ships a playable improvement.

## UX Design Reference

Full UX design at `.session/ux-asymmetric-client-design.md`:
- 7 interaction patterns (shared stream, perception-altered narration, whispers, secret notes, scouting, status indicators)
- Panel layout wireframes
- WCAG 2.1 AA accessibility requirements
- 6 delivery findings for backend changes

**Override:** Pattern 5 (information signaling / "[The Narrator shared something with X]") was rejected. Silent asymmetry is absolute.
