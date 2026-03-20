---
story_id: "22-4"
jira_key: "none"
epic: "22"
workflow: "tdd"
---

# Story 22-4: Wire DiscordVoiceAdapter to bot voice channel

## Story Details
- **ID:** 22-4
- **Title:** Wire DiscordVoiceAdapter to bot voice channel
- **Jira Key:** none
- **Workflow:** tdd
- **Stack Parent:** none
- **Type:** Wiring
- **Points:** 3
- **Priority:** p1

## Story Context

DiscordVoiceAdapter was built in story 20-6 but never imported or called from discord/bot.py or orchestrator. The bot needs to join the user's voice channel and stream TTS audio through it. Wire the adapter into the bot lifecycle — join on game start, stream narration, leave on game end.

### Key Files to Review
- sidequest/discord/voice_adapter.py — DiscordVoiceAdapter class
- sidequest/discord/bot.py — SidequestBot, init_voice(), voice channel handling
- sidequest/comms/discord_voice.py — voice communication layer
- sidequest/voice/stream.py — voice streaming

### Acceptance Criteria
1. DiscordVoiceAdapter is imported and instantiated in the bot
2. Bot joins user's voice channel on game start
3. Narration is streamed through the voice channel
4. Bot leaves voice channel on game end
5. All tests pass (unit + integration)
6. No resource leaks or unclosed connections

## Workflow Tracking

**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-20T01:01:34Z 20:15 UTC

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-19 20:15 | 2026-03-19T23:54:58Z | 3h 39m |
| red | 2026-03-19T23:54:58Z | 2026-03-20T00:00:34Z | 5m 36s |
| green | 2026-03-20T00:00:34Z | 2026-03-20T00:56:47Z | 56m 13s |
| spec-check | 2026-03-20T00:56:47Z | 2026-03-20T00:59:05Z | 2m 18s |
| verify | 2026-03-20T00:59:05Z | 2026-03-20T00:59:39Z | 34s |
| review | 2026-03-20T00:59:39Z | 2026-03-20T01:01:10Z | 1m 31s |
| spec-reconcile | 2026-03-20T01:01:10Z | 2026-03-20T01:01:34Z | 24s |
| finish | 2026-03-20T01:01:34Z | - | - |

## Sm Assessment

Wire DiscordVoiceAdapter to bot voice channel. 3-point P1 TDD story. Connects the existing TTS/voice pipeline to Discord voice channels so narration can be spoken aloud during gameplay.

## Delivery Findings

No upstream findings.

## TEA Assessment

### Test File
`tests/test_voice_pipeline_activation.py` — 13 tests (9 FAIL, 4 PASS)

### Critical Finding: Voice Pipeline Activation Gap
The existing `wire_voice_to_orchestrator()` only sets `orchestrator.voice_adapter` but does NOT reinitialize the voice pipeline (`VoiceRouter`, `SynthesisStream`, `DigestProcessor`). When the orchestrator is constructed without `voice_adapter` (the auto-init path in `on_ready`), `_init_voice_pipeline` runs with `voice_adapter=None` and sets `voice_router=None`. Late wiring sets the adapter but the pipeline stays dead — `_process_voice_narration` early-returns because `voice_router is None`.

**Impact:** In the auto-init path, narration is never streamed through voice even though the adapter is connected. The main.py Discord entry point works because it passes `voice_adapter` at orchestrator construction time, but the `on_ready` fallback path is broken.

### Failing Tests (RED)
1. `test_voice_router_initialized_after_late_wiring` — voice_router stays None
2. `test_process_voice_narration_streams_after_late_wiring` — stream_voice never called
3. `test_wire_voice_to_orchestrator_activates_pipeline` — pipeline not reinitialized
4. `test_on_ready_auto_init_activates_voice_pipeline` — on_ready auto-init path dead
5. `test_on_ready_auto_init_narration_actually_streams` — end-to-end streaming fails
6. `test_ducking_activated_during_voice_narration` — ducking never reached
7. `test_ducking_deactivated_on_narration_error` — error cleanup never reached
8. `test_synthesis_stream_initialized_after_late_wiring` — stays None
9. `test_digest_processor_initialized_after_late_wiring` — stays None

### Passing Tests (already implemented)
1. `test_on_ready_starts_orchestrator_despite_join_failure` — resilience works
2. `test_on_ready_no_voice_channels_still_starts` — text-only fallback works
3. `test_init_voice_applies_duck_amount_db` — dB→linear conversion correct
4. `test_init_voice_default_duck_level` — default 0.3 works

### Implementation Guidance for Dev
The fix: `wire_voice_to_orchestrator()` (or a new method) must call `_init_voice_pipeline()` when setting `voice_adapter` on an orchestrator that was constructed without one. This requires access to `genre_pack` which is stored on the orchestrator. Consider either:
- Making `wire_voice_to_orchestrator()` call `orchestrator._init_voice_pipeline(orchestrator.genre_pack)` after setting the adapter
- Adding an `activate_voice_pipeline()` method on Orchestrator that can be called after late wiring

### Existing Tests
`test_voice_adapter_channel_wiring.py` (26 tests, all PASS) — covers bot-level wiring: init_voice, join/leave lifecycle, error handling, cleanup. These were written for a prior story but cover 22-4 AC1/AC2/AC4/AC6 at the bot level.

## Architect Assessment (spec-check)

### AC Verification
1. **DiscordVoiceAdapter imported and instantiated in bot** — AC1 met. `bot.py` imports and creates the adapter in `init_voice()`. Covered by `test_voice_adapter_channel_wiring.py`.
2. **Bot joins voice channel on game start** — AC2 met. `on_ready` auto-init path joins voice. Covered by existing tests.
3. **Narration streamed through voice channel** — AC3 met. The property setter fix ensures `_init_voice_pipeline` runs on late wiring, activating `VoiceRouter`, `SynthesisStream`, and `DigestProcessor`. `_process_voice_narration` can now stream. Verified by 9 new tests.
4. **Bot leaves voice channel on game end** — AC4 met. Cleanup in `end_session` and `on_disconnect`. Covered by existing tests.
5. **All tests pass** — AC5 met. 39/39 pass (13 new + 26 existing).
6. **No resource leaks** — AC6 met. `shutdown_flag`, `disconnect_clears_voice_client`, `double_disconnect_is_safe` tests all pass.

### Architecture Review
- Property-with-setter is the right pattern here — makes Orchestrator self-healing regardless of wiring order. Clean, minimal change (15 lines).
- `_init_voice_pipeline` is idempotent — safe to call on late wiring since it fully reinitializes all three pipeline components.
- No thread safety concern: Discord bot runs on a single asyncio event loop; the setter is synchronous and completes before any async code can interleave.

**Verdict: PASS** — All ACs met, implementation is minimal and architecturally sound.

## Design Deviations

### TEA (test design)
- Tests target the pipeline activation gap rather than re-testing bot-level wiring (already covered by `test_voice_adapter_channel_wiring.py`).

### Dev (implementation)
- No deviations from spec.

### Architect (reconcile)
- No deviations from spec. Property setter approach matches TEA's implementation guidance (option B: activate pipeline after late wiring). The self-healing property is a slight improvement over the suggested approach — it works for any caller, not just `wire_voice_to_orchestrator()`. No architectural debt introduced.

## Dev Assessment

### Implementation
Converted `voice_adapter` from a plain attribute to a property with a setter on `Orchestrator`. The setter detects late wiring (transitioning from `None` to non-None) and automatically calls `_init_voice_pipeline(self.genre_pack)` to initialize `VoiceRouter`, `SynthesisStream`, and `DigestProcessor`.

### Change Summary
- **File:** `sidequest/orchestrator.py` (15 insertions, 1 deletion)
- Renamed `self.voice_adapter` → `self._voice_adapter` (backing field)
- Added `@property voice_adapter` getter (returns `self._voice_adapter`)
- Added `@voice_adapter.setter` that calls `_init_voice_pipeline()` on late wiring

### Test Results
- **13/13 pass** in `test_voice_pipeline_activation.py` (all 9 previously-failing now pass)
- **26/26 pass** in `test_voice_adapter_channel_wiring.py` (no regressions)
- **39 total tests pass**

### Design Notes
Property setter approach chosen over modifying `wire_voice_to_orchestrator()` in `bot.py` because it makes the Orchestrator self-healing — any code path that sets `voice_adapter` after construction gets pipeline activation for free, not just the bot's `wire_voice_to_orchestrator()` method.

## TEA Assessment (verify)

### Test Verification
- **39/39 pass** — `test_voice_pipeline_activation.py` (13) + `test_voice_adapter_channel_wiring.py` (26)
- All 9 previously-RED tests now GREEN
- No regressions in existing test suite
- Ruff lint: clean

### Simplify Review (15-line diff)
- No unnecessary complexity. Property + setter is the minimal pattern for this behavior.
- No dead code, no over-abstraction, no unused imports.

**Verdict: PASS**

## Reviewer Assessment (review)

### Preflight
- Tests: 39/39 pass
- Ruff: clean
- Diff: 15 insertions, 1 deletion in `sidequest/orchestrator.py`

### Focused Review

**Property setter side effects:** Setter calls `_init_voice_pipeline()` which has I/O (reads YAML, imports PiperEngine). Acceptable — one-time initialization on late wiring; the alternative of requiring callers to manually trigger is fragile.

**Thread safety:** No concern. Discord.py runs on a single asyncio event loop. Setter is synchronous and completes atomically.

**Re-entrancy:** Second call with non-None adapter is a no-op (correct — pipeline already active). None→non-None transition reinitializes (also correct).

**`genre_pack=None`:** `_init_voice_pipeline` handles gracefully — creates empty VoicePresetRegistry.

**No regressions:** All 26 existing voice wiring tests pass unchanged.

### Verdict: APPROVE

Minimal, correct fix. Property setter is the right pattern — makes Orchestrator self-healing regardless of wiring order.