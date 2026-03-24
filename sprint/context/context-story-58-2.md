---
parent: context-epic-58.md
workflow: tdd
---
# Story 58-2: Lazy genre binding — Orchestrator constructor genre-agnostic, genre resolved at session start

## Business Context

The Orchestrator currently requires a `GenrePack` at construction time. This blocks two key features: the game lobby (where players pick a genre on connect) and session switching (swap genre between sessions without restarting the server). Lazy genre binding makes the server start genre-agnostic and defer all genre-dependent initialization to a `bind_genre()` call at session start.

This is the architectural linchpin of the decomposition epic — stories 58-5, 58-6, 58-7, and 58-8 all depend on it.

## Technical Guardrails

### Key Files to Modify

| File | Change |
|------|--------|
| `sidequest/orchestrator.py` | Refactor `__init__()` to accept `genre_pack=None` without initializing genre-dependent systems. Add `bind_genre(genre_pack)` method that performs deferred initialization. |
| `sidequest/orchestrator.py` | Guard all genre-dependent paths (`_init_audio_pipeline`, `_init_voice_pipeline`, prompt composition, intent routing config, pacing, theme, achievements) behind `self.genre_pack is not None` checks or move them into `bind_genre()` |
| `sidequest/genre/config_resolver.py` | Ensure `ConfigResolver(None).resolve()` returns safe defaults |
| `sidequest/prompt_composer.py` | Ensure `GamePromptComposer(genre_pack=None, ...)` works without genre |
| Tests | New tests for genre-agnostic construction and `bind_genre()` lifecycle |

### Current Constructor Genre Dependencies (lines 180-370)

The `__init__()` currently does all of this with `genre_pack`:
- `ConfigResolver(genre_pack).resolve()` — pre-resolves genre config
- `GamePromptComposer(genre_pack=...)` — builds system prompts for all agents
- `self.pacing_threshold` — reads from genre pack
- `genre_pack.rules.encounter_base_tension` — logs tension config
- `self._theme` — reads `genre_pack.theme`
- `IntentRouter(llm_enabled=genre_pack is not None)` — enables LLM routing
- `self._routing_config` — reads `genre_pack.intent_routing`
- Scene cache, render queue setup — uses genre pack for subject extractor
- `_init_audio_pipeline(genre_pack, ...)` — audio mixer, queue, music director
- `_init_voice_pipeline(genre_pack)` — voice router, TTS, effects presets
- NPC dispositions — initialized from genre pack NPCs
- Achievement tracker — reads `genre_pack.achievements`

### Design Approach

**Two-phase initialization:**
1. `__init__(state, ...)` — creates the Orchestrator with genre-agnostic defaults (no prompts, no audio, no voice, basic intent routing)
2. `bind_genre(genre_pack)` — performs all genre-dependent initialization, can be called once per session

**Key constraint:** `bind_genre()` must be idempotent for the same genre pack but must cleanly reinitialize when called with a different genre pack (for session switching in 58-7).

**Guard pattern:** Methods that require genre binding should raise a clear error if called before `bind_genre()`:
```python
def _require_genre(self) -> GenrePack:
    if self.genre_pack is None:
        raise RuntimeError("No genre pack bound — call bind_genre() first")
    return self.genre_pack
```

### Critical Constraints

- Existing tests that construct `Orchestrator(state, genre_pack=some_pack)` must continue to work — `__init__` can call `bind_genre()` internally when genre_pack is provided
- No behavioral changes for the happy path (genre provided at construction)
- `bind_genre()` must be callable exactly once per session unless explicitly rebound
- All genre-dependent subsystems must be properly initialized by `bind_genre()`

## Scope Boundaries

**In scope:**
- Refactor `__init__()` to be genre-agnostic
- Add `bind_genre(genre_pack)` method
- Add `_require_genre()` guard
- Auto-call `bind_genre()` when genre_pack is provided to `__init__()` (backward compat)
- Tests for genre-agnostic construction, `bind_genre()` lifecycle, error on premature access

**Out of scope:**
- Session manager (58-7)
- Game lobby (58-8)
- Extracting other services (58-3 through 58-6)
- Actual multi-session support — just the binding mechanism

## AC Context

1. `Orchestrator(state)` succeeds without a genre pack — no crash, no genre-dependent initialization
2. `bind_genre(genre_pack)` initializes all genre-dependent systems (audio, voice, prompts, routing, etc.)
3. Calling genre-dependent methods before `bind_genre()` raises a clear `RuntimeError`
4. `Orchestrator(state, genre_pack=pack)` still works identically to current behavior (calls `bind_genre` internally)
5. All existing tests pass without modification (backward compatibility)
