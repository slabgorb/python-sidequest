---
parent: context-epic-57.md
workflow: tdd
---
# Story 57-32: WIRING: WebRTC signaling through game server — VOICE_SIGNAL relay between browser peers

## Business Context

Story 57-12 built the client-side WebRTC peer mesh that creates RTCPeerConnections and exchanges SDP offers/answers. But the signaling messages (VOICE_SIGNAL) need to pass through the game server to reach the target peer. The server currently has no handler for VOICE_SIGNAL in its dispatch table. This wiring story adds the server-side relay: receive VOICE_SIGNAL from one client, forward it to the target client.

After this story, WebRTC peer connections can negotiate through the server. Voice chat works.

## Technical Guardrails

### Producer: `useVoiceChat` in `client/src/hooks/useVoiceChat.ts`

Sends VOICE_SIGNAL messages via `useWebSocket.send()`:

```typescript
// SDP Offer
send({
  type: MessageType.VOICE_SIGNAL,
  payload: {
    target: "player_2",
    signal: { type: "offer", sdp: localDescription.sdp },
  },
  player_id: "player_1",
});
```

### Relay: `GameServer._dispatch()` in `sidequest/server/app.py`

Add VOICE_SIGNAL to the dispatch table and implement the relay:

```python
async def _dispatch(self, player_id, msg, ws):
    match msg.type:
        case MessageType.PLAYER_ACTION:
            await self._handle_action(player_id, msg, ws)
        case MessageType.SESSION_EVENT:
            await self._handle_session_event(player_id, msg, ws)
        case MessageType.CHARACTER_CREATION:
            await self._handle_character_event(player_id, msg, ws)
        # NEW
        case MessageType.VOICE_SIGNAL:
            await self._handle_voice_signal(player_id, msg, ws)
        case _:
            log.debug("Unhandled message type: %s", msg.type)

async def _handle_voice_signal(self, player_id, msg, ws):
    """Relay WebRTC signaling to the target peer."""
    target = msg.payload.get("target")
    if not target:
        return
    target_ws = self.clients.get(target)
    if target_ws and not target_ws.closed:
        # Forward the signal, replacing player_id with the sender's ID
        await self._send_ws(target_ws, MessageType.VOICE_SIGNAL, {
            "from": player_id,
            "signal": msg.payload.get("signal", {}),
        })
```

### Consumer: `useVoiceChat.handleSignal()` in `client/src/hooks/useVoiceChat.ts`

Receives relayed VOICE_SIGNAL messages and routes them to the appropriate RTCPeerConnection:

```typescript
function handleSignal(msg: GameMessage) {
  const { from, signal } = msg.payload;
  if (signal.type === 'offer') {
    // Create new peer connection for sender, set remote description, create answer
    handleOffer(from, signal);
  } else if (signal.type === 'answer') {
    // Set remote description on existing peer connection
    handleAnswer(from, signal);
  } else if (signal.type === 'candidate') {
    // Add ICE candidate to existing peer connection
    handleCandidate(from, signal);
  }
}
```

### Message Type: `VOICE_SIGNAL` (existing enum value, no protocol change)

```typescript
// Client → Server (send to target)
{ type: "VOICE_SIGNAL", payload: { target: "player_2", signal: {...} }, player_id: "player_1" }

// Server → Client (relayed from sender)
{ type: "VOICE_SIGNAL", payload: { from: "player_1", signal: {...} }, player_id: "server" }
```

### What NOT to Touch

- `useVoiceChat` peer connection logic (57-12) — just wire signaling
- RTCPeerConnection configuration — unchanged
- Audio handling — signaling only, no audio through server
- Other dispatch handlers — just add one new case

## Scope Boundaries

**In scope:**
- Add `VOICE_SIGNAL` case to `GameServer._dispatch()` 
- Implement `_handle_voice_signal()` relay method
- Forward VOICE_SIGNAL to target peer's WebSocket
- Include sender ID so receiver knows who the signal is from
- Handle missing target gracefully (target disconnected)
- Wire `useVoiceChat.handleSignal()` to incoming VOICE_SIGNAL messages in App.tsx
- Tests: signal relay end-to-end, missing target handling

**Out of scope:**
- RTCPeerConnection lifecycle (57-12)
- PTT mic muting (57-13)
- TURN server configuration
- Signal validation or rate limiting

## Dependencies

- **57-12** (WebRTC group voice) — client-side peer mesh that produces/consumes signals
- **57-1** (React shell + WebSocket) — transport for VOICE_SIGNAL messages

## Integration Point

**Where does this get called?** `useVoiceChat` in `client/src/hooks/useVoiceChat.ts` sends VOICE_SIGNAL messages via `useWebSocket.send()`. The server receives them in `GameServer._dispatch()` → `_handle_voice_signal()` in `sidequest/server/app.py`. The relay sends the signal to the target client's WebSocket. The target client's `useWebSocket.onMessage` callback routes VOICE_SIGNAL messages to `useVoiceChat.handleSignal()`.

**Both ends:**
- **Client A produces:** `useVoiceChat` → `useWebSocket.send(VOICE_SIGNAL)` in `client/src/hooks/useVoiceChat.ts`
- **Server relays:** `GameServer._handle_voice_signal()` → `_send_ws(target_ws, VOICE_SIGNAL)` in `sidequest/server/app.py`
- **Client B consumes:** `useVoiceChat.handleSignal()` → `RTCPeerConnection.setRemoteDescription()` / `addIceCandidate()` in `client/src/hooks/useVoiceChat.ts`

## AC Context

### AC-1: Server relays offer to target

**What:** Client A sends a VOICE_SIGNAL offer targeting Client B. The server forwards it to Client B with the sender's ID.

**Verify:** Connect 2 clients. Client A sends VOICE_SIGNAL with target "B". Assert Client B receives VOICE_SIGNAL with `from: "A"` and the SDP offer.

### AC-2: Server relays answer back

**What:** Client B sends a VOICE_SIGNAL answer targeting Client A. The server forwards it.

**Verify:** Client B sends VOICE_SIGNAL answer targeting A. Assert Client A receives it with `from: "B"`.

### AC-3: ICE candidates relayed

**What:** ICE candidates are relayed between peers via the server.

**Verify:** Client A sends VOICE_SIGNAL with signal type "candidate" targeting B. Assert Client B receives the ICE candidate.

### AC-4: Missing target handled gracefully

**What:** If the target player has disconnected, the signal is dropped silently.

**Verify:** Send VOICE_SIGNAL targeting a disconnected player. Assert no error. Assert no message sent.

### AC-5: End-to-end peer connection

**What:** Two clients complete WebRTC negotiation through the server relay and establish a peer connection.

**Verify:** Connect 2 clients. Wait for signaling exchange. Assert both clients report connected peer connections.
