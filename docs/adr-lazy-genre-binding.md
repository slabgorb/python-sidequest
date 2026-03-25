# ADR: Lazy Genre Binding — Runtime Context, Not Construction Dependency

**Status:** Accepted
**Date:** 2026-03-25 (retrospective)

## Context

The original design loaded the genre pack at server startup via `--genre low_fantasy`. The entire system — Orchestrator, agents, prompt composer, media pipeline — was constructed with the genre pack as a dependency. This meant:

1. **Server restart to change genre.** Want to play mutant_wasteland after low_fantasy? Kill the server, relaunch.
2. **No multiplayer genre selection.** The genre was a server-level decision, not a session-level one.
3. **Tight coupling.** Every component that touched genre data held a reference from construction time.

## Decision

**The genre pack is runtime context, not a construction dependency. The server starts genre-agnostic. Players select a genre on connect. The Orchestrator lazy-initializes on first client connection.**

### How It Works

1. Server starts with no genre loaded. WebSocket listener is ready.
2. Client connects and sends a genre selection (or accepts the default).
3. On first game action, the Orchestrator lazy-initializes: loads the genre pack, constructs agent sessions, primes prompt composer.
4. Subsequent clients join the same genre session.

### What This Enables

- **Genre selection UI.** The React client can show available genre packs before starting the game.
- **Hot-swap potential.** The architecture doesn't prevent loading a different genre for a new session without restarting the server (though save compatibility across genres is not supported).
- **Faster server startup.** No heavy model loading until a player actually connects.

## Consequences

- Components must handle the "no genre loaded yet" state gracefully
- The `--genre` CLI flag becomes a default/hint, not a hard requirement
- Genre pack validation happens at bind time, not startup — errors surface later
- Save files are genre-scoped; loading a save from a different genre is undefined behavior
