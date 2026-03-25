# Story 57-32 Session

**Story:** 57-32 — WIRING: WebRTC signaling through game server — VOICE_SIGNAL relay between browser peers
**Epic:** 57 — React Web Client
**Points:** 2
**Status:** in_progress
**Workflow:** tdd
**Phase:** spec-check
**Branch:** feat/57-32-webrtc-signaling-wiring
**Repos:** .
**Context:** sprint/context/context-story-57-32.md

## Summary

Add VOICE_SIGNAL handling to the server dispatch table. Relay WebRTC signaling messages (SDP offers, answers, ICE candidates) between browser peers through the game server. Wire useVoiceChat.handleSignal() to incoming VOICE_SIGNAL messages on the client side.

## Acceptance Criteria

1. Server relays SDP offer to target peer
2. Server relays SDP answer back to originator
3. ICE candidates relayed between peers
4. Missing/disconnected target handled gracefully (silent drop)
5. End-to-end peer connection negotiation through server relay

## Design Deviations

### Dev (implementation)
- No deviations from spec.

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `client/src/App.tsx` - Import useVoiceChat, add VOICE_SIGNAL case to handleMessage (routes to handleSignal with from/signal guard), wire onSignal callback to send VOICE_SIGNAL via WebSocket using sendRef pattern

**Tests:** 9/9 passing (GREEN)
**Branch:** feat/57-32-webrtc-signaling-wiring (pushed)

**Handoff:** To next phase (review)

## Delivery Findings

- No upstream findings during implementation.