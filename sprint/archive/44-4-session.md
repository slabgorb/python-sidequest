---
story_id: "44-4"
jira_key: ""
epic: "44"
workflow: "tdd"
---
# Story 44-4: Whisper TTS — private narration audio to one client

## Story Details
- **ID:** 44-4
- **Title:** Whisper TTS — private narration audio to one client only
- **Points:** 3
- **Priority:** P1
- **Workflow:** tdd
- **Stack Parent:** none
- **Epic:** 44 (Custom Client: Asymmetric Information)

## Story Context

Add TTS audio synthesis for whisper narration segments. When a player receives a whisper text block (from 44-3), the server should also synthesize it as speech and deliver it **only to that player's client** (not broadcast to all players).

### Dependencies
- ✅ 44-2 (NarrationSegment model) — complete
- ✅ 44-3 (Whisper text blocks) — complete

### Key Files
- `sidequest/client/app.py` — handles voice/TTS messages
- `sidequest/voice/` — voice pipeline
- `sidequest/server/app.py` — broadcasts TTS
- `sidequest/game/narration_segment.py` — Audience enum

## Workflow Tracking
**Workflow:** tdd
**Phase:** red
**Phase Started:** 2026-03-23T07:15:52Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-23 | 2026-03-23T07:15:52Z | 7h 15m |
| red | 2026-03-23T07:15:52Z | - | - |

## Delivery Findings

No upstream findings at setup.

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

### TEA Findings (RED phase)

- **Test file:** `tests/test_whisper_tts.py` — 15 tests (12 failing, 3 passing)
- **AC1 (4 tests):** Server needs `broadcast_voice_text()` and `send_whisper_voice_text()` methods that include audience/target_player in VOICE_TEXT payloads
- **AC2 (3 tests):** Client `_on_voice_text` must check audience/target_player before forwarding to `_local_audio.handle_voice_text()` — currently passes all payloads through unfiltered
- **AC3 (3 tests):** Backwards compat — 3 tests pass already (audience=all and no-audience payloads play normally)
- **AC4 (5 tests):** Server needs `send_voice_text_to_player()` and `dispatch_voice_segments()` methods for targeted WebSocket delivery
- **Key design decision:** Server-side routing via `dispatch_voice_segments()` handles mixed segment lists (public + whisper) and routes each appropriately. Client-side filtering is a safety net.
- **Commit:** bafcf25 on `feat/44-4-whisper-tts-private-audio`

## Sm Assessment

Story 44-4 adds targeted TTS for whisper narration. When a player receives a whisper text block, TTS audio should be synthesized and sent only to that player's client. Depends on 44-2 (model) and 44-3 (text blocks), both complete. TDD workflow.

**Routing:** → TEA (Leeloo) for RED phase

### Dev Assessment (GREEN phase)

- **15/15 tests passing** — all AC1–AC4 covered
- **Server changes** (`sidequest/server/app.py`):
  - `broadcast_voice_text(segments)` — sends VOICE_TEXT with `audience="all"` to all clients
  - `send_whisper_voice_text(segment)` — sends to target player only, using segment's `target_player`
  - `send_voice_text_to_player(player_id, segment)` — explicit targeted send by player ID
  - `dispatch_voice_segments(segments)` — routes mixed lists: ALL→broadcast, SPECIFIC_PLAYER→target only
- **Client changes** (`sidequest/client/app.py`):
  - `_on_voice_text` now checks `audience` field — `"player"` / `"specific_player"` payloads are dropped unless `target_player` matches `self._player_id`. Missing audience or `"all"` plays normally (backwards compat).
- **No design deviations** — implementation matches TEA's test expectations exactly
- **Commit:** 82d2811 on `feat/44-4-whisper-tts-private-audio`

## Design Deviations

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

### Reviewer Findings

- **Dead code:** Client checks `audience in ("player", "specific_player")` but `Audience.SPECIFIC_PLAYER.value == "player"` — the `"specific_player"` branch never matches any server-sent payload
- **Method duplication:** `send_whisper_voice_text` and `send_voice_text_to_player` are functionally identical; `dispatch_voice_segments` only calls the latter
- **Silent drops:** `dispatch_voice_segments` has no else branch — `NPC_ONLY` and malformed `SPECIFIC_PLAYER` segments (missing `target_player`) silently dropped without logging
- **Pre-existing security note:** Player ID is self-asserted by client (`msg.player_id`), not server-assigned — whisper routing inherits this trust model

## Reviewer Assessment

**Verdict: APPROVE**

### Subagent Results

| # | Subagent | Status | Key Finding |
|---|----------|--------|-------------|
| 1 | preflight | PASS | 15/15 tests, +442/-1 lines, 0 code smells |
| 2 | type-design | FINDING | `"specific_player"` dead branch — Audience enum value is `"player"` |
| 3 | security | NOTE | Server routing authoritative (good); player ID trust is pre-existing |
| 4 | test-analyzer | FINDING | Shared mock in broadcast test; `>= 1` assertion too weak |
| 5 | simplifier | FINDING | `send_whisper_voice_text` duplicates `send_voice_text_to_player` |
| 6 | edge-hunter | FINDING | No else branch in dispatch; TOCTOU on ws.closed check |
| 7 | comment-analyzer | FINDING | Stale "TDD RED" docstring; missing NPC_ONLY docs |
| 8 | silent-failure-hunter | FINDING | No logging on dropped whispers or malformed segments |

### Tags

- `[TESTS]` 15/15 GREEN — all AC1-AC4 covered
- `[SECURITY]` Server-side routing is authoritative; client filter is defense-in-depth. Pre-existing player ID trust model noted.
- `[BACKWARDS-COMPAT]` Maintained — payloads without audience field or with audience="all" play normally
- `[COMPLEXITY]` Low — 4 new server methods (46 lines), 10-line client filter
- `[DUPLICATION]` `send_whisper_voice_text` duplicates `send_voice_text_to_player` — consolidate in future cleanup
- `[DEAD-CODE]` Client `"specific_player"` check never matches; test `test_send_voice_text_to_player_exists` is redundant hasattr
- `[LOGGING]` No logging on dropped whispers — add warning for malformed SPECIFIC_PLAYER segments
- `[NAMING]` Audience enum value/wire format mismatch is confusing but functional — `"player"` handles the real case