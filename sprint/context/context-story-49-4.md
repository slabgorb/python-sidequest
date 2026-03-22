---
parent: 49-context.md
workflow: tdd
---
# Story 49-4: STUN/TURN configuration for NAT traversal

## Business Context

The players are at home on standard residential internet connections. Most home routers use full-cone or port-restricted cone NAT — Google's public STUN server handles these transparently. But some routers (and some ISPs) use symmetric NAT, which blocks peer-to-peer connections entirely. Without TURN relay fallback, those players cannot use voice chat.

This story configures the ICE server list (STUN + optional TURN) and ensures the peer mesh works through real home NAT, not just localhost.

## Technical Guardrails

- **Modify:** `sidequest/client/voice_chat.py`
  - Accept an `ice_servers: list[RTCIceServer]` parameter in `VoiceChat.__init__()`.
  - Default: `[RTCIceServer(urls=["stun:stun.l.google.com:19302"])]`.
  - Pass `RTCConfiguration(iceServers=ice_servers)` to each `RTCPeerConnection` at creation time.

- **Create:** `sidequest/client/ice_config.py` — `build_ice_config()` function.
  - Reads from environment variables or a config dict:
    - `SQ_STUN_URL` (default: `stun:stun.l.google.com:19302`)
    - `SQ_TURN_URL` (optional, e.g., `turn:turn.example.com:3478`)
    - `SQ_TURN_USERNAME` (optional)
    - `SQ_TURN_CREDENTIAL` (optional)
  - Returns `list[RTCIceServer]`.
  - If TURN env vars are not set, returns STUN-only config.

- **Modify:** `sidequest/client/app.py`
  - Call `build_ice_config()` at startup and pass result to `VoiceChat`.

- **Modify:** `sidequest/server/app.py` (optional enhancement)
  - Server can expose a `/ice-config` HTTP endpoint returning the configured ICE servers as JSON, so clients automatically pick up the server operator's TURN configuration without manual env var setup on each client.
  - This is optional — env vars are sufficient for MVP.

- **Pattern:** Follow the 12-factor app pattern: config via environment variables, no hardcoded credentials.

## Scope Boundaries

**In scope:**
- `ice_config.py` with `build_ice_config()` reading from env vars
- `VoiceChat` accepts ICE config at construction
- STUN-only config works by default (no env vars required)
- TURN config when env vars are set
- Unit tests for `build_ice_config()` with and without TURN vars
- Manual verification: two machines on different home networks establish voice connection via STUN

**Out of scope:**
- Running a TURN server (operator's responsibility — documented as optional setup)
- ICE restart on connection failure (post-MVP reliability)
- Per-player ICE config (all players use the same ICE config from the server)
- Automated CI test of NAT traversal (requires real network conditions)

## AC Context

1. **Default STUN config:** `build_ice_config()` with no environment variables returns a list containing one `RTCIceServer` with `urls=["stun:stun.l.google.com:19302"]`.

2. **TURN config from env vars:** With `SQ_TURN_URL`, `SQ_TURN_USERNAME`, and `SQ_TURN_CREDENTIAL` set, `build_ice_config()` returns a list containing both the STUN server and a TURN server with the correct credentials.

3. **TURN without username/credential:** If `SQ_TURN_URL` is set but `SQ_TURN_USERNAME` is not, the TURN server is included without credentials (some TURN servers allow anonymous relay). No crash.

4. **VoiceChat uses config:** `VoiceChat(ice_servers=config)` passes the ICE config to each `RTCPeerConnection` via `RTCConfiguration`. Verify via a unit test that mocks `RTCPeerConnection` and asserts the config argument.

5. **STUN-only traversal works (manual):** Two clients on different home networks (not the same LAN) establish a WebRTC peer connection using only STUN. Voice audio flows between them. This is a manual playtest test, not an automated CI test.

6. **TURN fallback works (manual):** When one client is behind symmetric NAT (simulated or real), the connection falls back to TURN relay. Voice audio flows. This is a manual test if a symmetric NAT is available; otherwise document as "tested via Cloudflare TURN config."

## Assumptions

- Google's STUN server (`stun.l.google.com:19302`) is accessible from player home networks. If it is not, the fallback is any other public STUN server — not a code change, just an env var update.
- Cloudflare's free TURN service (if used) handles the symmetric NAT case without requiring Keith to run a VPS.
- `aiortc.RTCIceServer` and `aiortc.RTCConfiguration` accept the standard WebRTC ICE server format.
- Players' gaming PCs allow outbound UDP on the ports required by WebRTC (3478 for STUN/TURN, high-port UDP for SRTP). Standard gaming PC firewall rules allow this.
