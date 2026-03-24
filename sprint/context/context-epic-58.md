# E58: Orchestrator Decomposition — Epic Context

## Overview

Extract the 2469-line god object `sidequest/orchestrator.py` into a hierarchical dispatch architecture. The Orchestrator currently owns agent management, prompt building, state processing, media pipelines, scenario initialization, and session management — all in one class. This epic extracts each responsibility into an independent, testable service.

Lazy genre binding is a key enabler: the server starts genre-agnostic and resolves genre at session start, which unblocks the game lobby (players pick genre on connect) and session switching (swap genre pack between sessions without server restart).

**9 stories, 37 points.**

### What "Done" Looks Like

**Extraction stories (58-1 through 58-6):**
- ClaudeAgent extracted to standalone subprocess wrapper at `sidequest/agents/claude_agent.py` (58-1)
- Orchestrator constructor genre-agnostic, genre resolved at session start via `bind_genre()` (58-2)
- PromptBuilder extracts `_build_agent_context` and scenario injection to dedicated class (58-3)
- StateUpdateProcessor extracts `_bg_state_update` with game logic into its own service (58-4)
- MediaPipelineFactory extracts `_init_audio_pipeline` and `_init_voice_pipeline` as lazy factories (58-5)
- ScenarioInitializer extracts `_init_scenario` as standalone lazy service (58-6)

**Session and lobby (58-7, 58-8):**
- Session manager handles load/save/switch games without server restart, genre pack swap at session boundary (58-7)
- Game lobby presents available saves and genre packs, client picks on connect (58-8)

**Integration verification (58-9):**
- Slim orchestrator dispatches through extracted services — all integration points verified (58-9)

### Planning Documents

| Document | Purpose |
|----------|---------|
| `sprint/epic-58.yaml` | Story breakdown with descriptions and points |
| `docs/adr-agent-session-management.md` | ADR for agent session management patterns |

## Background

### Why Now

- The Orchestrator is 2469 lines with 7+ distinct responsibilities — every new feature touches it
- Lazy genre binding is prerequisite for the React client's game lobby (Epic 57, story 58-8)
- Extracted services are independently testable — current orchestrator tests require full integration setup
- Media pipeline and scenario init are expensive; lazy factories avoid paying startup cost for features not used in every session

### Current State

The `Orchestrator` class at `sidequest/orchestrator.py` contains:
- `ClaudeAgent` inner class (lines 200-363) — subprocess wrapper for `claude -p` and tmux modes
- `_build_agent_context()` (line 1222) — prompt composition with genre, character, world state context
- `_bg_state_update()` (line 2162) — background world state processing after each turn
- `_init_audio_pipeline()` (line 627) — AudioMixer, AudioQueue, MusicDirector, AudioInterpreter setup
- `_init_voice_pipeline()` (line 685) — VoiceRouter, TTS, effects preset setup
- `_init_scenario()` (line 1018) — scenario pack initialization for bottle episodes
- Genre pack binding hardcoded in `__init__()` — cannot start without a genre

### Extraction Strategy

Each extraction follows the same pattern:
1. Move the code to a new module with its own class
2. Orchestrator holds a reference to the new service
3. Orchestrator delegates calls — no logic duplication
4. Tests move/split accordingly
5. Story 58-9 (wiring) verifies all integration points work end-to-end

## Technical Architecture

### Target Structure

```
sidequest/
├── agents/
│   └── claude_agent.py          # NEW — ClaudeAgent + ExecutionMode (from orchestrator.py)
├── orchestrator.py              # SLIM — dispatch hub, holds service references
├── prompt_builder.py            # NEW — _build_agent_context extraction (58-3)
├── state_processor.py           # NEW — _bg_state_update extraction (58-4)
├── media/
│   └── pipeline_factory.py      # NEW — lazy audio + voice pipeline init (58-5)
├── game/
│   └── session_manager.py       # NEW — load/save/switch sessions (58-7)
└── scenario/
    └── initializer.py           # NEW — _init_scenario extraction (58-6)
```

### Key Interfaces

Each extracted service receives only the dependencies it needs (constructor injection), not the entire Orchestrator. The Orchestrator becomes a thin dispatch layer that:
1. Holds references to all services
2. Routes player input through IntentRouter
3. Delegates to the appropriate service
4. Returns responses to the transport layer

### Dependency Order

```
58-1 (ClaudeAgent)  ─── no deps, foundation
58-2 (Lazy genre)   ─── no deps, enables 58-7/58-8
58-3 (PromptBuilder) ── depends on 58-1 (uses ClaudeAgent)
58-4 (StateProcessor) ─ depends on 58-1
58-5 (MediaFactory) ── depends on 58-2 (lazy init needs lazy genre)
58-6 (ScenarioInit) ── depends on 58-2
58-7 (SessionMgr)   ── depends on 58-2, 58-5
58-8 (GameLobby)    ── depends on 58-2, 58-7
58-9 (Wiring)       ── depends on all above
```

## Cross-Epic Dependencies

**Depends on:** Nothing — this epic reduces coupling, doesn't add it.

**Depended on by:**
- Epic 57 (React Web Client) — game lobby (57-8/58-8 overlap), lazy genre binding enables client-driven genre selection
- Any future epic touching orchestrator benefits from smaller, focused modules
