# E49: Custom Client: Voice Chat & Walkie-Talkie -- Epic Context

## 1. Epic Overview

Epic 49 delivers the feature that makes the custom client irreplaceable: **the walkie-talkie voice model**. Players are always connected to each other via always-on WebRTC group voice. When a player holds the push-to-talk key, their mic is silently cut from the group channel and routed to local Whisper STT — their spoken words become a game action. When they release, their mic returns to the group.

Discord cannot do this. Discord's API provides no mechanism to route a single user's local mic away from the voice channel while keeping them connected. The custom client controls the mic directly via `sounddevice` and `aiortc`, making this possible.

The four stories cover the full stack:
1. **Signaling server** — the server relays SDP offers, answers, and ICE candidates between clients. No audio passes through the server.
2. **aiortc peer mesh** — each client establishes N-1 WebRTC peer connections, one per other player.
3. **MicRouter** — the walkie-talkie logic: hold key → mute from WebRTC + capture to Whisper → release → unmute + send transcript as action.
4. **STUN/TURN config** — NAT traversal for home networks.

### The Experience

Players wear noise-cancelling headphones. Group voice chat is always on — casual conversation, combat strategizing, laughing at the Narrator. When a player holds their push-to-talk key:
- Their voice disappears from the group channel (brief silence, indistinguishable from a normal pause).
- They speak their game action.
- They release the key.
- Three seconds later, their book shows the transcript. The Narrator processes it.

No mode-switching. No "I'm going to talk to the Narrator now." The separation is invisible and instantaneous.

### What "Done" Looks Like

- 4 players in a session, all on voice chat, can hear each other clearly.
- Player holds walkie-talkie key, speaks game action, releases.
- 3 seconds later, transcript appears in the narrative view.
- Other players heard brief silence, nothing else.
- The action is processed by the server exactly as a typed action would be.
- Session works through standard home NAT with no port forwarding on player machines.

## 2. Dependencies

### Hard Dependencies

| Dependency | Epic/File | Status | Why |
|---|---|---|---|
| WebSocket game server | Epic 50 | Must exist | Signaling relay runs on the same server process |
| PySide6 client shell | Epic 42 | Must exist | MicRouter and voice chat live in the client |
| Voice input (push-to-talk Whisper) | Epic 46 | Must exist | MicRouter reuses WhisperTranscriber and convert_audio() |
| `sounddevice` dependency | Epic 42 or pyproject | Must exist | Mic capture for both PTT and voice chat |
| `aiortc` dependency | pyproject | Must be added | WebRTC library |

### Downstream Dependents

No epics depend on 49. This is the final post-MVP voice feature.

### External Dependencies

| Dependency | Details |
|---|---|
| `aiortc` | Pure Python WebRTC — SDP, ICE, DTLS, SRTP. `pip install aiortc`. |
| Google STUN server | `stun.l.google.com:19302` — free, public, reliable for most NAT types |
| TURN server (optional) | For symmetric NATs. Cloudflare TURN (free tier) or self-hosted coturn on cheap VPS. |
| `sounddevice` | Already a dependency from Epic 42 |

## 3. Design Decisions

### 3.1. Full Mesh, Not SFU

At 2-5 players, each client has at most 4 peer connections. Modern hardware handles this trivially. An SFU (Selective Forwarding Unit) adds server-side media processing, latency, and architectural complexity for no benefit at this scale. Full mesh is the right choice.

Consequence: the server's only role in voice is signaling relay. It never touches audio data.

### 3.2. aiortc as the WebRTC Library

aiortc is pure Python WebRTC — no browser dependency, works with asyncio, handles SDP negotiation, ICE, DTLS, and SRTP. Less battle-tested than browser WebRTC but sufficient for 4-player LAN/internet sessions. If voice quality issues arise, the fallback is text-only mode (client degrades gracefully if WebRTC fails).

### 3.3. Signaling on the Game Server WebSocket

WebRTC requires a signaling channel to exchange SDP offers/answers and ICE candidates before the peer-to-peer connection is established. The game server already has a WebSocket connection to each client. The signaling relay reuses this connection via a new `VOICE_SIGNAL` message type — no separate signaling server process needed.

### 3.4. Walkie-Talkie: Mute + Capture, Not Stop + Start

When PTT is pressed, the mic is **muted** from the WebRTC audio track (not disconnected). The same audio stream is simultaneously captured to a local buffer for Whisper. This is faster than stopping/starting the WebRTC connection and avoids re-ICE negotiation.

On release, the buffer is flushed to Whisper, the WebRTC track is unmuted, and the transcript is sent as a player action. The entire hold-release-transcript cycle targets < 3 seconds.

### 3.5. Push-to-Talk Key: Qt QShortcut

The PTT key is configurable but defaults to a function key (F5) or a dedicated button. Qt's `QShortcut` with `Qt.ApplicationShortcut` captures the key globally within the application window. The walkie-talkie indicator (a small icon in the input bar) glows while PTT is held — only the local player sees their own state.

### 3.6. STUN First, TURN Optional

Google's public STUN server handles the majority of home NAT configurations (full cone, port-restricted cone). Symmetric NAT (common on some corporate or ISP routers) requires TURN relay. TURN is configured optionally — if the server URL is not set, the client tries STUN-only. If STUN fails, the client logs a clear error and suggests the host enable TURN.

## 4. Story Breakdown

| Story | Points | Priority | Description |
|---|---|---|---|
| 49-1 | 3 | P1 | WebRTC signaling server — relay SDP/ICE between clients via game server WebSocket |
| 49-2 | 3 | P1 | aiortc peer mesh client — establish peer connections to all other players |
| 49-3 | 3 | P1 | Walkie-talkie MicRouter — mute from WebRTC, capture to Whisper on PTT hold |
| 49-4 | 2 | P1 | STUN/TURN configuration and NAT traversal verification |

**Total: 11 points**

Story ordering: 49-1 (server signaling) → 49-2 (client peer mesh, needs signaling to test) → 49-3 (MicRouter, needs peer mesh to test mute behavior) → 49-4 (STUN/TURN, completes the story with real NAT testing).

49-4 can start in parallel with 49-3 as it's primarily configuration and testing rather than new code.

## 5. Risk & Mitigation

| Risk | Severity | Mitigation |
|---|---|---|
| aiortc voice quality issues | High | Test early (two machines, no NAT) before adding STUN. Fallback: text-only mode if voice fails. |
| NAT traversal fails for some player's network | Medium | TURN server as fallback. Cloudflare's free TURN covers symmetric NAT. Document setup in server README. |
| PySide6 + aiortc asyncio integration | Medium | Both are asyncio-native. Main risk is Qt event loop bridge (`qasync`) blocking on aiortc I/O. Use `asyncio.ensure_future()` for aiortc tasks. |
| Echo between mic and speaker | Medium | Players use headphones (stated assumption). Echo cancellation not required for MVP but note as known issue for speakers. |
| Whisper latency on Windows (CPU) | Medium | `faster-whisper` on gaming-PC CPU should hit < 3 seconds for 5-10 second utterances. Test early with actual Windows hardware. |
| MicRouter mute/unmute leaves WebRTC in bad state | Medium | Unit test the mute/unmute cycle 10x without Whisper — verify audio track state after each cycle. |

## 6. Testing Strategy

**Story 49-1 (signaling server):**
- Unit tests: mock two WebSocket clients, verify that a VOICE_SIGNAL from client A is forwarded to client B (and not back to A), unknown target is dropped with a warning.
- Integration test: two in-process WebSocket clients exchange SDP offer/answer via the signaling relay.

**Story 49-2 (peer mesh):**
- Integration test: two VoiceChat instances connect via the signaling relay, establish a peer connection, exchange a test audio track.
- Test: when a third client joins, both existing clients initiate a new peer connection to the new arrival.
- Test: when a client disconnects, the corresponding peer connection is closed gracefully.

**Story 49-3 (MicRouter):**
- Unit tests: `on_ptt_pressed()` calls `voice_chat.mute_local_mic()` and clears the buffer. `on_ptt_released()` calls `voice_chat.unmute_local_mic()`, passes buffered audio to `transcriber.transcribe()`, and calls `connection.send_action(transcript.text)`.
- Mock `WhisperTranscriber` and `VoiceChat` — test the routing logic without real audio.
- Integration test: simulate a 2-second mic capture, verify transcript is sent as a PLAYER_ACTION WebSocket message.

**Story 49-4 (STUN/TURN):**
- Configuration test: ICE configuration object is built correctly from server environment variables.
- Manual test required: two machines on different home networks establish a WebRTC connection via STUN. Document result.
- TURN fallback test: verify that if TURN URL is configured, it appears in ICE candidate list.
