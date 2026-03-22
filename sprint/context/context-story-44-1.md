---
parent: 44-context.md
workflow: tdd
---
# Story 44-1: Per-client narration delivery via PerceptionRewriter

## Business Context

The custom client's foundational promise is that each player's book shows their version of reality. `PerceptionRewriter` already produces that version — it returns `PartyResponse.narration: dict[str, str]` mapping each `player_id` to their personalized narration text. This story wires that output into the WebSocket delivery layer so the server sends each client only its player's slice. Without this, all players see the same narration regardless of status effects — the killer feature is dormant.

## Technical Guardrails

- **Modify:** `sidequest/server/app.py` — `GameServer.deliver_turn_result()`. Replace the current stub that sends the same `text` to all clients. Read `result.narration` (a `dict[str, str]`) and for each `player_id`, send that player's personalized narration text to their WebSocket only.
- **Read:** `sidequest/discord/perception.py` — `PartyResponse` dataclass. The `narration` field is `dict[str, str]`; `true_narration` is the canonical text (server-side only, not sent to clients).
- **Do not modify:** `PerceptionRewriter`, `PartyResponse`, `MultiplayerSession`. The server calls `MultiplayerSession.submit_action()` which already runs `PerceptionRewriter` internally and returns a `TurnResult` that contains `PartyResponse.narration`.
- **Pattern:** Follow the existing `deliver_turn_result` structure in `adr-custom-game-client.md`. The loop is `for player_id, narration in result.narration.items(): await self.send(player_id, MessageType.NARRATION, {"text": narration})`.
- **WebSocket send helper:** Use `GameServer.send(player_id, msg_type, payload)` which already looks up `self.clients[player_id]` — the `dict[str, WebSocketResponse]` map. If a player has disconnected, log a warning and skip.

## Scope Boundaries

**In scope:**
- Wiring `PartyResponse.narration` into per-player WebSocket delivery
- Handling disconnected players gracefully (log + skip, do not raise)
- Test verifying that player A receives player A's narration and player B receives player B's narration

**Out of scope:**
- `NarrationSegment` structured output (Story 44-2)
- Whisper rendering in the client (Story 44-3)
- Whisper TTS delivery (Story 44-4)
- Any change to `PerceptionRewriter` or `MultiplayerSession`

## AC Context

1. **Per-player delivery:** Given two connected players (A and B) where `PerceptionRewriter` produces different narration for each, player A's WebSocket receives a `NARRATION` message with player A's text, and player B's WebSocket receives a `NARRATION` message with player B's text. Neither client receives the other's text.

2. **Unaffected players share narration:** When no players have active status effects, `PerceptionRewriter` returns identical text for all players (the `true_narration`). The server still sends individual `NARRATION` messages per player — it does not broadcast a single message. The text content is identical, but the routing is always per-player.

3. **Disconnected player skipped:** If a player is in `result.narration` but not in `self.clients` (disconnected), the server logs a warning at DEBUG level and continues delivering to remaining connected players without raising an exception.

4. **`true_narration` not sent to clients:** `PartyResponse.true_narration` (the canonical unmodified text) is never sent over any WebSocket. It is server-internal only.

## Assumptions

- `MultiplayerSession.submit_action()` returns a `TurnResult` whose `narration` field is a `PartyResponse` (or equivalent dict-like structure with per-player text)
- `GameServer.clients: dict[str, WebSocketResponse]` is populated when players connect (established in E41)
- The `MessageType.NARRATION` enum value and `GameMessage` structure are established in `sidequest/server/protocol.py` (E41)
