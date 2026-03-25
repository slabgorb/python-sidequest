# ADR: Client-Side State Mirror — Zero Round-Trip UI Commands

**Status:** Accepted
**Date:** 2026-03-25 (retrospective)

## Context

Slash commands like `/inventory`, `/map`, and `/status` are the most frequent player interactions after free-text input. The naive implementation sends a WebSocket request to the server, waits for the server to read GameState, serialize it, and send it back. On a loaded server with LLM calls in flight, this round-trip can take 1-2 seconds — unacceptable for what should feel instant.

## Decision

**The server piggybacks game state updates on every narration message. The React client maintains a local state mirror. Slash commands resolve entirely from the client cache with zero server round-trip.**

### How It Works

1. After each turn, the server includes the updated GameState snapshot (or delta) in the response message alongside narration chunks.
2. The React client stores this in local state (React context / state management).
3. When the player types `/inventory`, the client renders directly from its local copy.
4. The local copy is always fresh because it's updated on every server message.

### What Gets Mirrored

- Character sheet (stats, HP, equipment, affinities)
- Inventory
- Quest log
- Map/cartography (known regions, routes)
- Party status

### What Stays Server-Only

- Full NPC registry (too large, contains hidden information)
- Narrative log history beyond current session
- Pending speculative pregeneration tasks
- Agent session state

## Consequences

- `/inventory`, `/map`, `/status` feel instant — no loading spinner
- Server messages are slightly larger (state payload piggybacked)
- Client state can theoretically drift if a WebSocket message is lost — but WebSocket is reliable-ordered, so this only happens on disconnect/reconnect (which triggers a full state sync)
- The server remains authoritative — the client mirror is read-only
