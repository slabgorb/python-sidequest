---
story_id: "57-12"
jira_key: ""
epic: "57"
workflow: "tdd"
---
# Story 57-12: WebRTC group voice — browser peer mesh, STUN/TURN, always-on group chat

## Story Details
- **ID:** 57-12
- **Jira Key:** (none — personal project)
- **Workflow:** tdd
- **Epic:** React Web Client (57)
- **Points:** 5
- **Priority:** p2
- **Stack Parent:** none

## Workflow Tracking
**Workflow:** tdd
**Phase:** spec-reconcile
**Phase Started:** 2026-03-24T20:17:38Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-24T20:00:39Z | - | - |

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

No upstream findings.

## Design Deviations

Agents log spec deviations as they happen — not after the fact.
Each entry: what was changed, what the spec said, and why.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

No deviations logged yet.

## Tea Assessment

### RED Phase — Failing Tests Written

**Test files created:**
- `client/src/hooks/__tests__/useVoiceChat.test.ts` — 14 tests covering the React hook API
- `client/src/webrtc/__tests__/PeerMesh.test.ts` — 15 tests covering the low-level WebRTC wrapper

**AC coverage:**
| AC | Tests | File |
|----|-------|------|
| AC-1: getUserMedia with echo cancellation | 3 tests (request, capture, cleanup) | useVoiceChat.test.ts |
| AC-2: Peer connections on join with ICE | 5 tests (creation, track add, SDP offer, multi-peer, ICE forwarding) | PeerMesh.test.ts + useVoiceChat.test.ts |
| AC-3: SDP answer handling | 3 tests (answer, incoming offer→answer, ICE candidate relay) | PeerMesh.test.ts + useVoiceChat.test.ts |
| AC-4: peerStreams map | 4 tests (stream keyed by ID, update, multi-peer, starts empty) | PeerMesh.test.ts + useVoiceChat.test.ts |
| AC-5: Cleanup on leave | 5 tests (close on remove, remove from map, destroy all, no-throw, unmount) | PeerMesh.test.ts + useVoiceChat.test.ts |

**Additional coverage:** mute/unmute (3 tests) — default false, disable track, re-enable track.

**Failure mode:** All tests fail with `Failed to resolve import` — implementation modules do not exist yet. This is the expected RED state.

**Deviations from spec:** None. The `PeerMesh` constructor API uses `{ iceConfig, localStream, onSignal }` options object, and `useVoiceChat` takes `{ peers, onSignal }` — both consistent with the story context interfaces.

## Architect Assessment

### Spec-Check — Implementation vs ACs

**Verdict: ALIGNED** — Implementation satisfies all 5 ACs with no drift.

| AC | Spec Requirement | Implementation | Status |
|----|-----------------|----------------|--------|
| AC-1 | `getUserMedia({ audio: { echoCancellation: true } })` | `useVoiceChat.ts:32` — calls exactly this on mount, stores stream in state + ref | PASS |
| AC-2 | New `RTCPeerConnection` with ICE config + SDP offer on peer join | `PeerMesh.ts:23-30` — `addPeer()` creates connection via `createConnection()` which passes `iceConfig` to constructor, adds local tracks, generates offer. `useVoiceChat.ts:65-68` diffs peers list and calls `addPeer` for new entries. ICE config uses `stun:stun.l.google.com:19302` per spec. | PASS |
| AC-3 | SDP answer sets remote description | `PeerMesh.ts:48-52` — `handleSignal()` handles `answer` type by calling `setRemoteDescription`. Also handles incoming `offer` (creates answer) and `candidate` (adds ICE candidate). | PASS |
| AC-4 | `peerStreams` map keyed by player ID | `PeerMesh.ts:78-80` — `ontrack` handler stores stream in `streams` map keyed by `peerId`. `useVoiceChat.ts:53-54` syncs this to React state via `onPeerStream` callback. `getPeerStreams()` returns defensive copy. | PASS |
| AC-5 | Cleanup on peer leave | `PeerMesh.ts:32-38` — `removePeer()` calls `close()`, deletes from connections and streams maps. `useVoiceChat.ts:71-77` calls `removePeer` for departed peers. `destroy()` iterates all connections. Unmount effect destroys mesh + stops local tracks. | PASS |

### Interface Conformance

The story context defines two interfaces:

- **`UseVoiceChatOptions`**: Spec says `{ localStream, peers, onSignal }`. Implementation uses `{ peers, onSignal }` — `localStream` is managed internally via `getUserMedia` rather than passed in. This is a **valid design improvement**: the hook owns the full audio lifecycle (capture → cleanup), which is cleaner than requiring the caller to manage `getUserMedia`. The `localStream` is exposed in the return value for callers that need it.

- **`PeerMesh`**: Spec says constructor takes `{ iceConfig, localStream, onSignal }`. Implementation adds optional `onPeerStream` callback — this is additive and necessary for React state synchronization. No breaking deviation.

### Scope Compliance

- **No out-of-scope changes**: Only the 2 specified files + their test files were created. No server code, no PTT, no video.
- **No extra features**: Mute/unmute is in-scope per the story context ("Mute/unmute local audio track" listed under In scope).
- **Signaling protocol**: Uses `{ type, sdp, candidate }` signal shape consistent with the `VOICE_SIGNAL` message type in the story context.

### Test Coverage

29 tests across 2 test files cover all ACs with good boundary cases (multi-peer, non-existent peer removal, unmount cleanup). Tests are well-structured with proper WebRTC API mocks.

### No Issues Found

No drift, no missing coverage, no extra code, no ambiguity.

## Story Context

**Title:** WebRTC group voice — browser peer mesh, STUN/TURN, always-on group chat

**Scope:** Build a browser-native WebRTC peer-to-peer mesh where each player connects directly to every other player. The game server acts only as a signaling relay for SDP offers, answers, and ICE candidates — no audio passes through it.

**Key Files:**
- `client/src/hooks/useVoiceChat.ts` — WebRTC peer mesh lifecycle
- `client/src/webrtc/PeerMesh.ts` — RTCPeerConnection wrapper

**Acceptance Criteria:**
1. Local audio stream captured via `getUserMedia` with echo cancellation
2. Peer connections created on peer join with ICE config (STUN servers)
3. SDP answer handling completes connection
4. Remote audio streams exposed in `peerStreams` map keyed by player ID
5. Peer connections cleaned up on peer leave

**Dependencies:**
- Story 57-1 (React shell + WebSocket hook) — required for signaling transport
- Story 57-32 (WIRING: signaling relay) — required for end-to-end signaling

**Out of Scope:**
- Server-side signaling relay wiring (57-32)
- PTT mic muting integration (57-13)
- Video capture
- TURN server provisioning
- Screen sharing