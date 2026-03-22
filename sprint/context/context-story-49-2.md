---
parent: 49-context.md
workflow: tdd
---
# Story 49-2: aiortc peer mesh client (connect to all other players)

## Business Context

With the signaling server in place (Story 49-1), the client can now establish direct peer-to-peer audio connections. This story implements the aiortc client that creates WebRTC peer connections to every other player in the session and plays their audio through the local speaker.

The result: always-on group voice. Players hear each other without using Discord, without a media server, with no audio passing through the game server.

## Technical Guardrails

- **Create:** `sidequest/client/voice_chat.py` — `VoiceChat` class.
  - `connect_to_peer(peer_id: str)` — initiate WebRTC offer to peer_id via signaling relay.
  - `handle_signal(from_peer_id: str, signal_type: str, data: dict)` — process incoming offer/answer/ICE from a peer.
  - `mute_local_mic()` / `unmute_local_mic()` — pause/resume sending local audio track. Used by MicRouter (Story 49-3).
  - `disconnect_peer(peer_id: str)` — clean up peer connection.
  - `disconnect_all()` — clean up all peer connections on session end.
  - Uses `aiortc.RTCPeerConnection` and `aiortc.MediaStreamTrack`.
  - Local mic captured via `sounddevice` as an `aiortc`-compatible audio track.
  - Received audio decoded and played via `sounddevice` output stream.

- **Modify:** `sidequest/client/connection.py`
  - On receiving a `VOICE_SIGNAL` message from the server, dispatch to `VoiceChat.handle_signal()`.
  - On receiving `SESSION_EVENT: player_joined` with a new `player_id`, initiate `voice_chat.connect_to_peer(player_id)` if we are not the new player.
  - On receiving `SESSION_EVENT: player_left`, call `voice_chat.disconnect_peer(player_id)`.

- **Modify:** `sidequest/client/app.py`
  - Instantiate `VoiceChat` and wire it into the connection event handlers.

- **Pattern:** Use `asyncio.ensure_future()` for all aiortc operations — they must not block the Qt event loop. The `qasync` bridge is already in place from Epic 42.

- **Library:** `aiortc` for WebRTC. `sounddevice` for mic input and audio output (already a dependency).

## Scope Boundaries

**In scope:**
- `VoiceChat` class with peer mesh management
- `mute_local_mic()` / `unmute_local_mic()` methods (used by Story 49-3)
- Audio capture from local mic via `sounddevice`
- Audio playback of received peer streams via `sounddevice`
- Integration with server's `SESSION_EVENT` for peer join/leave
- Wiring `VOICE_SIGNAL` messages from connection to VoiceChat
- Integration tests with two in-process clients

**Out of scope:**
- Walkie-talkie routing (Story 49-3)
- STUN/TURN ICE configuration (Story 49-4) — use default ICE config for now
- Echo cancellation (known limitation; players use headphones)
- Per-peer volume control (post-MVP)
- Voice activity visualization (post-MVP)

## AC Context

1. **Peer connection established:** Two `VoiceChat` instances exchanging signals via the signaling relay establish a WebRTC peer connection. `RTCPeerConnection.connectionState` reaches `"connected"` for both.

2. **Audio flows between peers:** In an integration test, client A plays a sine wave test audio track. Client B receives it. (Verify via audio track `on_track` callback — not speaker output in CI.)

3. **Mute/unmute works:** After `voice_chat.mute_local_mic()`, the local audio track is paused (no audio sent to peers). After `unmute_local_mic()`, audio resumes. The peer connection itself remains intact during mute.

4. **Three-peer mesh:** When a third client connects, both existing clients initiate `connect_to_peer()` for the new arrival. After signaling completes, all three peers have connections to each other (full mesh).

5. **Peer disconnect clean:** When a client sends `player_left`, `disconnect_peer()` is called. The `RTCPeerConnection` is closed. No lingering event handlers or open streams.

6. **No blocking of Qt event loop:** `VoiceChat` operations do not block the main thread. UI (narrative panel, input bar) remains responsive while voice connections are active.

## Assumptions

- The signaling relay from Story 49-1 is available and functional.
- `SESSION_EVENT: player_joined` includes the `player_id` of the new player.
- `sounddevice` can be used both for mic input (async callback) and audio output (async output stream) simultaneously on the same device.
- aiortc's asyncio integration works within `qasync`'s event loop — this is the highest-risk assumption. If not, aiortc may need its own thread with a separate event loop bridged via queues.
- ICE configuration (STUN/TURN) is handled in Story 49-4; for this story, use `aiortc.RTCConfiguration()` with no explicit ICE servers (will work on LAN or same-machine tests).
