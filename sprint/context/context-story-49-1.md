---
parent: 49-context.md
workflow: tdd
---
# Story 49-1: WebRTC signaling server (relay SDP/ICE between clients)

## Business Context

WebRTC peers cannot connect to each other directly without first exchanging session descriptions (SDP offers/answers) and network candidates (ICE candidates) through a third party. That third party is the signaling server. Since the game server already has a WebSocket connection to every client, it can relay signaling messages without any new infrastructure — just a new message handler.

This story is a prerequisite for all WebRTC voice work. Without signaling, clients cannot establish peer connections.

## Technical Guardrails

- **Modify:** `sidequest/server/voice_signaling.py` (create if not exists).
  - `VoiceSignalingRelay` class.
  - `register(player_id: str, ws: WebSocketResponse)` — register a client's WebSocket.
  - `unregister(player_id: str)` — clean up on disconnect.
  - `relay(from_player_id: str, payload: dict)` — forward the payload to the target player specified in `payload["target_player_id"]`. Drop with a warning if target is not connected.
  - Thread-safe: all operations are async and run on the server's event loop.

- **Modify:** `sidequest/server/app.py`
  - Wire `VoiceSignalingRelay` into `GameServer`.
  - In `dispatch()`, handle `MessageType.VOICE_SIGNAL` by calling `relay.relay(player_id, msg.payload)`.
  - On client disconnect, call `relay.unregister(player_id)`.

- **Modify:** `sidequest/server/protocol.py`
  - `VOICE_SIGNAL` message type already defined in the ADR. Verify it is in the `MessageType` enum.
  - Payload schema: `{"target_player_id": str, "signal_type": "offer"|"answer"|"ice_candidate", "data": dict}`.

- **Do NOT implement:** SDP parsing, ICE negotiation, or audio processing. The relay is dumb — it forwards the JSON payload exactly as received, changing only the routing envelope.

## Scope Boundaries

**In scope:**
- `VoiceSignalingRelay` class with register/unregister/relay
- Wire into `GameServer.dispatch()` for `VOICE_SIGNAL` messages
- Unit tests with mock WebSocket connections
- Unknown target: log warning, drop message silently (no error to sender)

**Out of scope:**
- aiortc client-side implementation (Story 49-2)
- Broadcast (relay is point-to-point, always targeted)
- Any audio data passing through the server
- TURN server (Story 49-4)

## AC Context

1. **Relay forwards correctly:** A `VOICE_SIGNAL` message from player A with `target_player_id: "player_b"` is delivered to player B's WebSocket. Player A does not receive it. Player C (if connected) does not receive it.

2. **Unknown target dropped:** A `VOICE_SIGNAL` targeting a player who is not connected logs a warning and is silently dropped. No error is sent back to the sender.

3. **Unregister on disconnect:** When a client disconnects, `relay.unregister()` is called. Subsequent signals targeting that player are dropped. No `KeyError` or unhandled exception.

4. **All signal types relayed:** `signal_type: "offer"`, `"answer"`, and `"ice_candidate"` are all relayed identically — the relay does not inspect or modify the `data` field.

5. **Integrated into dispatch:** `GameServer.dispatch()` routes `MessageType.VOICE_SIGNAL` through the relay. No other message types are affected.

6. **Concurrent clients safe:** Multiple clients can be registered simultaneously. Relaying from A to B while C is simultaneously relaying to D does not cause data corruption or dropped messages.

## Assumptions

- `GameServer` in `sidequest/server/app.py` is already implemented (Epic 41) and has a `dispatch()` method and a `clients` dict mapping `player_id → WebSocketResponse`.
- `MessageType.VOICE_SIGNAL` is already in the protocol enum from Epic 41.
- `aiohttp.WebSocketResponse.send_json()` is the delivery mechanism — same as all other server-to-client messages.
