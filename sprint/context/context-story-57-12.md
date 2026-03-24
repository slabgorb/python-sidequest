---
parent: context-epic-57.md
workflow: tdd
---
# Story 57-12: WebRTC group voice — browser peer mesh, STUN/TURN, always-on group chat

## Business Context

Players need to talk to each other during the game — voice-only, no text chat. This story builds the WebRTC peer-to-peer full mesh in the browser. Each player connects to every other player directly. The game server acts only as a signaling relay for SDP offers, answers, and ICE candidates — no audio passes through it.

At tabletop party sizes (2-5 players), each client has N-1 peer connections — trivial for modern hardware. Browser-native WebRTC is battle-tested and eliminates the `aiortc` Python dependency the PySide6 client used.

After this story, players hear each other in an always-on voice channel when they join the game. PTT mic muting (57-13) and signaling wiring (57-32) are separate stories.

## Technical Guardrails

### Key Files to Create

| File | Purpose |
|------|---------|
| `client/src/hooks/useVoiceChat.ts` | WebRTC peer mesh lifecycle — create/destroy peer connections, manage audio streams |
| `client/src/webrtc/PeerMesh.ts` | RTCPeerConnection wrapper — SDP exchange, ICE handling, audio track management |

### useVoiceChat Hook

```typescript
interface UseVoiceChatOptions {
  localStream: MediaStream | null;  // getUserMedia audio stream
  peers: string[];  // list of other player IDs in the session
  onSignal: (target: string, signal: RTCSignalData) => void;  // send via WebSocket
}

function useVoiceChat(options: UseVoiceChatOptions): {
  peerStreams: Map<string, MediaStream>;  // remote audio streams keyed by player ID
  handleSignal: (from: string, signal: RTCSignalData) => void;  // receive from WebSocket
  muted: boolean;
  setMuted: (muted: boolean) => void;
};
```

### PeerMesh

```typescript
class PeerMesh {
  // Creates RTCPeerConnection per peer
  // ICE servers: public STUN + optional TURN
  // SDP offer/answer exchange via signaling callback
  // Adds local audio track to each peer connection
  // Receives remote audio tracks from peers
  // Handles peer join/leave (create/destroy connections)
}
```

### ICE Configuration

```typescript
const iceConfig: RTCConfiguration = {
  iceServers: [
    { urls: "stun:stun.l.google.com:19302" },
    // Optional TURN for symmetric NAT:
    // { urls: "turn:...", username: "...", credential: "..." }
  ],
};
```

Public STUN servers handle most NAT configurations. TURN is optional and configured via server-sent ICE config in the SESSION_EVENT join payload.

### Signaling Protocol

WebRTC signaling uses the existing `VOICE_SIGNAL` message type:

```typescript
// Outgoing: client → server → target client
{
  type: "VOICE_SIGNAL",
  payload: {
    target: "player_id",
    signal: { type: "offer" | "answer" | "candidate", sdp?: string, candidate?: RTCIceCandidateInit }
  },
  player_id: "sender_id"
}
```

The server relays `VOICE_SIGNAL` messages to the target player. No audio passes through the server.

### Audio Element Playback

Remote peer audio streams are attached to hidden `<audio>` elements with `autoplay` — the user gesture from ConnectScreen satisfies browser autoplay policy for peer audio.

### What NOT to Touch

- `sidequest/server/app.py` — signaling relay wiring is 57-32
- InputBar or NarrativeView — unrelated
- PTT mic muting — that is 57-13
- Any game logic or Orchestrator

## Scope Boundaries

**In scope:**
- `useVoiceChat` hook managing peer connections and remote audio streams
- `PeerMesh` class wrapping RTCPeerConnection lifecycle
- `getUserMedia` audio capture with echo cancellation enabled
- SDP offer/answer creation and handling
- ICE candidate exchange
- Peer join/leave lifecycle (create/destroy connections)
- Mute/unmute local audio track
- Remote audio playback via `<audio>` elements

**Out of scope:**
- Server-side signaling relay wiring (57-32)
- PTT mic muting integration (57-13)
- Video (audio only)
- TURN server provisioning (use public STUN initially)
- Screen sharing

## Integration Point

**Where does this get called?** `useVoiceChat` is called by `App.tsx` after connection. It receives the list of peer player IDs from `SESSION_EVENT` messages (player join/leave). Signaling messages are sent/received via the `useWebSocket` hook — `VOICE_SIGNAL` messages flow through `GameServer._dispatch()` → `_handle_voice_signal()` in `sidequest/server/app.py`, which relays them to the target player's WebSocket. The actual wiring of this relay is story 57-32.

## Dependencies

- **57-1** (React shell + WebSocket hook) — required for signaling transport
- **57-32** (WIRING: signaling relay) — required for end-to-end signaling; this story builds the client-side mesh, 57-32 wires the server relay

## AC Context

### AC-1: Local audio stream captured

**What:** On mount, `useVoiceChat` requests microphone access via `getUserMedia({ audio: { echoCancellation: true } })` and stores the local stream.

**Verify:** Render the hook. Assert `getUserMedia` was called. Assert the local MediaStream has one audio track.

### AC-2: Peer connections created on peer join

**What:** When a new peer ID appears in the peers list, a new `RTCPeerConnection` is created with ICE config, and an SDP offer is generated.

**Verify:** Initialize with empty peers. Add a peer ID. Assert an RTCPeerConnection was created. Assert an SDP offer was generated and passed to `onSignal`.

### AC-3: SDP answer handling completes connection

**What:** When an SDP answer signal arrives via `handleSignal`, the peer connection completes negotiation and remote audio begins flowing.

**Verify:** Create a peer connection. Simulate receiving an SDP answer. Assert `setRemoteDescription` was called. Assert the connection state transitions toward "connected".

### AC-4: Remote audio streams exposed

**What:** When a remote peer's audio track arrives, `peerStreams` map is updated with the remote MediaStream keyed by player ID.

**Verify:** Simulate a remote track event on a peer connection. Assert `peerStreams` contains the new stream keyed by the correct player ID.

### AC-5: Peer connections cleaned up on peer leave

**What:** When a peer ID is removed from the peers list, the corresponding RTCPeerConnection is closed and removed.

**Verify:** Add a peer, then remove it. Assert `RTCPeerConnection.close()` was called. Assert `peerStreams` no longer contains the peer.
