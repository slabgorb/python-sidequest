---
parent: 45-context.md
workflow: tdd
---
# Story 45-1: Audio cue protocol (server sends mood/SFX/music messages over WebSocket)

## Business Context

The server is the only party that knows what just happened narratively — it has the turn result, the narration text, and the genre pack's audio configuration. It must distill that into audio intent and broadcast it to all clients as a typed `AUDIO_CUE` message. Clients are audio-independent; they receive cues and resolve them locally against their genre pack audio files. This story establishes the server-side half of the audio protocol: run `AudioInterpreter` after each turn, package the result into a `AUDIO_CUE` payload, and broadcast it.

## Technical Guardrails

- **Modify:** `sidequest/server/app.py` — `deliver_turn_result()`. After delivering `NARRATION` messages, call `AudioInterpreter.interpret(true_narration, audio_config)` to extract `list[AudioCue]`. Convert to a `AUDIO_CUE` payload and broadcast to all connected clients.
- **`AUDIO_CUE` payload structure** (from ADR): `{"mood": str | None, "sfx_triggers": list[str], "music_track": str | None}`. Map from `AudioCue` objects: music lane cues → `mood` + `music_track`; SFX lane cues → `sfx_triggers` list.
- **`AudioInterpreter` access:** Instantiate once in `GameServer.__init__()` (not per-turn). `AudioInterpreter` is stateless — `interpret()` is a pure function.
- **Audio config source:** `GameServer` has access to the loaded `GenrePack` (via `Orchestrator`). Pass `genre_pack.audio` (the `AudioConfig`) to `AudioInterpreter.interpret()`.
- **Broadcast vs. per-player:** Audio cues are the same for all players. Broadcast to `self.clients.values()`. Use `MessageType.AUDIO_CUE` from `sidequest/server/protocol.py`.
- **`true_narration` for interpretation:** Use `PartyResponse.true_narration` (the canonical unaltered text) for audio interpretation, not per-player versions. The mood of a scene is the same regardless of how any individual player perceives it.
- **Do not modify:** `AudioInterpreter`, `AudioConfig`, `MoodCategory`. These are unchanged.

## Scope Boundaries

**In scope:**
- Server-side `AudioInterpreter` call after each turn
- `AUDIO_CUE` message construction and broadcast
- Unit tests verifying correct payload from various narration samples

**Out of scope:**
- Client-side `AUDIO_CUE` handling (Story 45-3)
- `MusicDirector` agent integration (the `AudioInterpreter` keyword approach is sufficient for MVP)
- Per-player audio cues (all players get the same cue)

## AC Context

1. **Server broadcasts `AUDIO_CUE` after each turn:** After a turn resolves, every connected client's WebSocket receives an `AUDIO_CUE` message. The message type is `MessageType.AUDIO_CUE`.

2. **Mood cue extracted from combat narration:** Given narration containing "The swords clash and the battle intensifies", the `AUDIO_CUE` payload includes `"mood": "combat"` (or equivalent `MoodCategory` value). The `sfx_triggers` list includes `"sword_clash"`.

3. **Exploration narration produces exploration mood:** Given narration containing "You wander the forest path, birdsong in the branches", the payload includes `"mood": "exploration"`, `"sfx_triggers": []`.

4. **No cue on low-signal narration:** Given narration that triggers fewer than 2 mood keyword matches (per `AudioInterpreter`'s `best_score >= 2` threshold), the payload includes `"mood": null` and `"sfx_triggers": []`. An `AUDIO_CUE` message is still sent (so the client can clear a stale mood if needed).

5. **`true_narration` used, not per-player text:** The `AudioInterpreter` is called with `PartyResponse.true_narration`, not any player's perception-altered version. Verify by checking that interpretation does not vary when players have active statuses.

## Assumptions

- `AudioInterpreter` and `AudioConfig` are importable in `sidequest/server/app.py` without circular imports
- `GenrePack.audio` (`AudioConfig`) is accessible from `GameServer` via `self.orchestrator.genre_pack.audio` (or equivalent attribute path)
- `MessageType.AUDIO_CUE` is defined in `sidequest/server/protocol.py` (E41)
- `PartyResponse.true_narration` is present on the turn result returned by `MultiplayerSession`
