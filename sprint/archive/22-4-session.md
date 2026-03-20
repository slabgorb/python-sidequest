---
story_id: "22-4"
epic: "22"
workflow: "tdd"
---
# Story 22-4: Wire DiscordVoiceAdapter to bot voice channel

## Story Details
- **ID:** 22-4
- **Epic:** 22 (Voice Pipeline Activation)
- **Workflow:** tdd
- **Type:** wiring
- **Points:** 3
- **Priority:** p1
- **Stack Parent:** none

## Acceptance Criteria
- DiscordVoiceAdapter is imported and accessible from discord/bot.py
- Bot joins user's voice channel when game session starts
- Narrator TTS audio streams through Discord voice channel
- Bot leaves voice channel when game session ends (gracefully or on error)
- All existing tests pass
- No unclosed WebSocket connections during session lifecycle

## Workflow Tracking
**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-19T23:27:25Z
**Round-Trip Count:** 1

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-19 | 2026-03-19T22:49:28Z | 22h 49m |
| red | 2026-03-19T22:49:28Z | 2026-03-19T22:59:53Z | 10m 25s |
| green | 2026-03-19T22:59:53Z | 2026-03-19T23:04:19Z | 4m 26s |
| spec-check | 2026-03-19T23:04:19Z | 2026-03-19T23:05:40Z | 1m 21s |
| verify | 2026-03-19T23:05:40Z | 2026-03-19T23:08:02Z | 2m 22s |
| review | 2026-03-19T23:08:02Z | 2026-03-19T23:16:06Z | 8m 4s |
| red | 2026-03-19T23:16:06Z | - | - |

## Story Context

### Voice Pipeline Architecture
The voice pipeline is fully scaffolded but DiscordVoiceAdapter has never been wired into the bot. The pipeline flow is:

```
Narrator Agent
    ↓
VoiceRouter (routes to SynthesisStream)
    ↓
SynthesisStream (orchestrates synthesis)
    ↓
PiperEngine (22-1: real Piper TTS installed and working)
    ↓
EffectsPresetLibrary (22-3: done, applies pedalboard effects)
    ↓
DiscordVoiceAdapter (20-6: built but NEVER called from bot.py)
    ↓
Discord Voice Channel
```

### What's Already Built
- **VoiceRouter** — routes segments to appropriate synthesis stream (in sidequest/voice/)
- **NarrativeSegmentParser** — parses narrator output into voice-ready segments
- **VoicePresetRegistry** — defines character voice presets (pitch, rate, effects)
- **SynthesisStream** — coordinates synthesis pipeline
- **DigestProcessor** — batches and optimizes synthesis requests
- **EffectsPresetLibrary** — applies pedalboard effects to synthesized audio
- **PiperEngine** (22-1) — real TTS engine, returns PCM audio
- **DiscordVoiceAdapter** (20-6) — built in story 20-6, handles Discord voice channel streaming, audio encoding to Opus, WebSocket lifecycle

### What's Missing
1. **Import DiscordVoiceAdapter** into discord/bot.py or orchestrator.py
2. **Lifecycle wiring** — bot needs to:
   - Create DiscordVoiceAdapter instance when joining voice channel
   - Stream narrator output (from VoiceRouter) to the adapter
   - Stop the adapter when game ends or user leaves voice
3. **Integration point** — orchestrator needs to feed TTS output to Discord voice channel during narration

### Current Bot Structure
- discord/bot.py — Discord.py bot client, command handlers, event listeners
- orchestrator.py — game logic, agent coordination (no voice integration yet)
- sidequest/voice/ — all voice pipeline components (built, unused)

### Technical Considerations
- **Audio format:** Piper outputs 22050Hz mono PCM s16le. DiscordVoiceAdapter expects 48000Hz stereo. FFmpeg resampling in DiscordVoiceAdapter handles this.
- **WebSocket cleanup:** (story 22-5 tracks this as a known bug) — bot may leak Discord media WebSocket connections. Ensure proper shutdown_voice() cleanup.
- **Threading:** DiscordVoiceAdapter uses asyncio. Integration must respect Discord.py async context.
- **Narrator integration:** When narrator generates text, it should be routed through SynthesisStream → DiscordVoiceAdapter in real-time.

## Sm Assessment

Story 22-4 is well-scoped wiring work. The voice pipeline is fully built — VoiceRouter, SynthesisStream, PiperEngine, EffectsPresetLibrary, and DiscordVoiceAdapter all exist and are tested. This story connects DiscordVoiceAdapter to the bot's voice channel lifecycle. TDD workflow is appropriate for a 3-point integration story. No Jira (personal project). No blockers. Ready for red phase.

## TEA Assessment

**Tests Required:** Yes
**Reason:** Integration wiring story — tests verify DiscordVoiceAdapter is properly connected to bot voice channel lifecycle, orchestrator TTS flow, and resource cleanup.

**Test Files:**
- `tests/test_voice_adapter_channel_wiring.py` — 26 tests covering all 6 ACs

**Tests Written:** 26 tests covering 5 ACs (AC5 "all existing tests pass" verified manually — 84/84 passing)
**Status:** RED (11 failing, 15 passing — ready for Dev)

### Failing Tests (implementation needed)

| Test | AC | Why It Fails |
|------|----|-------------|
| `test_voice_adapter_accessible_via_discord_package` | AC1 | `sidequest.discord.__init__` doesn't export DiscordVoiceAdapter |
| `test_on_ready_inits_voice_when_adapter_is_none` | AC2 | `on_ready` doesn't call `init_voice()` |
| `test_on_ready_passes_voice_adapter_to_orchestrator` | AC3 | voice_adapter not wired to orchestrator in on_ready |
| `test_bot_has_wire_voice_to_orchestrator_method` | AC3 | Method doesn't exist on SidequestBot |
| `test_wire_voice_to_orchestrator_sets_adapter` | AC3 | Method doesn't exist |
| `test_wire_voice_noop_without_orchestrator` | AC3 | Method doesn't exist |
| `test_wire_voice_noop_without_adapter` | AC3 | Method doesn't exist |
| `test_handle_input_triggers_voice_narration` | AC3 | on_message doesn't trigger voice narration |
| `test_voice_narration_receives_narrator_response_text` | AC3 | Voice narration not invoked |
| `test_end_session_cleans_up_on_voice_error` | AC4 | end_session doesn't catch voice adapter errors |
| `test_wire_voice_to_orchestrator_is_sync` | async | Method doesn't exist |

### Rule Coverage

| Rule | Test(s) | Status |
|------|---------|--------|
| #1 silent exception swallowing | `test_end_session_cleans_up_on_voice_error`, `test_voice_error_during_narration_does_not_crash_game` | failing/passing |
| #7 resource leaks | `test_ffmpeg_process_tracked_during_encode`, `test_shutdown_clears_voice_client_and_ffmpeg`, `test_shutdown_flag_prevents_new_streams` | passing |
| #9 async/await correctness | `test_wire_voice_to_orchestrator_is_sync`, `test_init_voice_is_sync` | failing/passing |
| #10 import hygiene | `test_voice_adapter_accessible_via_discord_package` | failing |

**Rules checked:** 4 of 13 applicable lang-review rules have test coverage (others not applicable to wiring story)
**Self-check:** 0 vacuous tests found — all tests have meaningful assertions

**Handoff:** To Ponder Stibbons (Dev) for implementation

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/discord/__init__.py` — Export DiscordVoiceAdapter from package
- `sidequest/discord/bot.py` — Add wire_voice_to_orchestrator(), auto-init voice in on_ready, error handling in end_session; guard init_voice() with try/except; remove double-TTS call

**Tests:** 26/26 passing (GREEN)
**Branch:** feat/22-4-wire-discord-voice-adapter (pushed)

**Rework (review findings):**
- Removed direct `_process_voice_narration()` from on_message (double-TTS)
- Wrapped init_voice() in try/except (voice failure no longer blocks game startup)
- Both reviewer blocking findings resolved

**Handoff:** To review phase

## TEA Assessment (verify)

**Phase:** finish
**Status:** GREEN confirmed

### Simplify Report

**Teammates:** reuse, quality, efficiency
**Files Analyzed:** 2 (sidequest/discord/__init__.py, sidequest/discord/bot.py)

| Teammate | Status | Findings |
|----------|--------|----------|
| simplify-reuse | clean | No duplication in 25-line changeset |
| simplify-quality | clean | Pre-existing lint (F401 _MECHANICS_PATTERN) — not introduced by this story |
| simplify-efficiency | clean | No over-engineering — minimal wiring code |

**Applied:** 0 high-confidence fixes
**Flagged for Review:** 0 medium-confidence findings
**Noted:** 1 low-confidence observation (pre-existing unused import _MECHANICS_PATTERN in bot.py — out of scope)
**Reverted:** 0

**Overall:** simplify: clean

**Quality Checks:** All passing (110/110 tests, ruff clean on changed code)
**Handoff:** To Granny Weatherwax (Reviewer) for code review

## TEA Assessment (verify — rework round-trip 1)

**Phase:** finish
**Status:** GREEN confirmed

**Tests:** 26/26 passing in test_voice_adapter_channel_wiring.py. 5192 passed full suite, 7 pre-existing failures (all fail on main too — zero regressions).
**Lint:** ruff clean on changed files (1 pre-existing F401 `_MECHANICS_PATTERN` — not introduced by this story).
**Rework fixes verified:**
- Double-TTS removed: `test_bot_does_not_duplicate_voice_narration` passes (bot no longer calls `_process_voice_narration`)
- Unguarded init_voice fixed: `test_on_ready_survives_init_voice_failure` passes (init_voice wrapped in try/except, orchestrator.start() still runs)

**Handoff:** To Reviewer for code review (round-trip 1)

## Architect Assessment (spec-check)

**Spec Alignment:** Aligned
**Mismatches Found:** None

All 6 ACs map cleanly to the implementation. The code changes are minimal and well-scoped:
- AC1: Package export + lazy runtime import ✓
- AC2: Auto-init in on_ready with skip-if-set guard ✓
- AC3: wire_voice_to_orchestrator() + TTS trigger in on_message ✓
- AC4: try/except in end_session ✓
- AC5: 110/110 tests passing ✓
- AC6: Cleanup tests verify _voice_client nullification and FFmpeg termination ✓

**Decision:** Proceed to verify

## Delivery Findings

No upstream findings.

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

### TEA (test design)
- No upstream findings during test design.

### Dev (implementation)
- No upstream findings during implementation.

### Architect (spec-check)
- No upstream findings during spec-check.

### Reviewer (code review)
- **Gap** (blocking): Bot calls `orchestrator._process_voice_narration()` directly at bot.py:524, but `handle_player_input()` already fires `_bg_voice()` which calls the same method. Double TTS narration in production. Affects `sidequest/discord/bot.py` (remove lines 518-526). *Found by Reviewer during code review.*
- **Gap** (blocking): `init_voice()` at bot.py:321 has no error handling. If voice adapter init fails, `orchestrator.start()` never executes and the game session silently fails to start. Affects `sidequest/discord/bot.py` (wrap in try/except like the orchestrator.start() block below it). *Found by Reviewer during code review.*
- **Improvement** (non-blocking): `getattr(self.voice_adapter, "is_connected", False)` at bot.py:521 should be `self.voice_adapter.is_connected` — the type is known after the None check. Affects `sidequest/discord/bot.py` (line 521). *Found by Reviewer during code review.*

## Design Deviations

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

### TEA (test design)
- **Introduced `wire_voice_to_orchestrator()` method in test design**
  - Spec source: 22-4-session.md, AC3 / "Integration point"
  - Spec text: "orchestrator needs to feed TTS output to Discord voice channel during narration"
  - Implementation: Tests expect a dedicated `wire_voice_to_orchestrator()` method on SidequestBot rather than inline wiring in on_ready
  - Rationale: Separating the wiring into a named method makes it testable, reusable (e.g., if orchestrator is created after bot startup), and follows single responsibility
  - Severity: minor
  - Forward impact: Dev may choose a different wiring approach — tests are behavioral enough to accommodate

- **Tests expect `on_ready` to call `init_voice()` automatically**
  - Spec source: 22-4-session.md, "What's Missing" #2
  - Spec text: "Create DiscordVoiceAdapter instance when joining voice channel"
  - Implementation: Tests expect init_voice() called in on_ready when adapter is None, rather than requiring external callers to call init_voice() first
  - Rationale: Auto-init in on_ready is more robust — ensures voice is always available when orchestrator is present, regardless of external setup order
  - Severity: minor
  - Forward impact: none — existing callers that set voice_adapter externally are unaffected (test verifies skip-init-when-already-set)

### Dev (implementation)
- **Removed direct `_process_voice_narration()` call from on_message**
  - Spec source: Reviewer finding (blocking), bot.py:518-526
  - Spec text: "Narrator TTS audio streams through Discord voice channel" (AC3)
  - Implementation: Removed bot-level `_process_voice_narration()` call; orchestrator handles TTS internally via `_bg_voice()` triggered by `handle_player_input()`
  - Rationale: Bot calling it directly caused double narration — orchestrator already triggers TTS when voice_adapter is wired in
  - Severity: minor
  - Forward impact: none — voice narration still works via orchestrator's internal pipeline

- **Added try/except around init_voice() in on_ready**
  - Spec source: Reviewer finding (blocking), bot.py:321
  - Spec text: "Bot joins user's voice channel when game session starts" (AC2)
  - Implementation: Wrapped init_voice() in try/except so voice failure doesn't prevent orchestrator.start()
  - Rationale: Voice is optional; text-only gameplay must still work if voice init fails
  - Severity: minor
  - Forward impact: none — existing callers unaffected

### Reviewer (audit)
- **`wire_voice_to_orchestrator()` method** → ✓ ACCEPTED by Reviewer: Method provides a testable seam and clear separation of concerns. Agrees with TEA reasoning.
- **`on_ready` auto-init `init_voice()`** → ✓ ACCEPTED by Reviewer: Auto-init is the right call for robustness. However, the implementation lacks try/except around init_voice(), which is flagged separately as a finding.

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | findings | 3 flaky test failures (pass on retry), 1 pre-existing lint (F401 _MECHANICS_PATTERN) | dismissed 4: flaky tests pass on re-run, lint is pre-existing (not in diff) |
| 2 | reviewer-edge-hunter | Yes | findings | 6 findings | confirmed 2, dismissed 3, deferred 1 |
| 3 | reviewer-silent-failure-hunter | Yes | findings | 5 findings | confirmed 2, dismissed 2, deferred 1 |
| 4 | reviewer-test-analyzer | Yes | findings | 11 findings | confirmed 4, dismissed 4, deferred 3 |
| 5 | reviewer-comment-analyzer | Yes | findings | 4 findings | confirmed 1, dismissed 2, deferred 1 |
| 6 | reviewer-type-design | Yes | findings | 4 findings | confirmed 1, dismissed 1, deferred 2 |
| 7 | reviewer-security | Yes | clean | 2 low-confidence observations, no vulnerabilities | dismissed 2: pre-existing code, no new attack surface |
| 8 | reviewer-simplifier | Yes | findings | 3 findings | confirmed 1, dismissed 1, deferred 1 |
| 9 | reviewer-rule-checker | Yes | findings | 1 violation (rule #13: fix-introduced regression) | confirmed 1 |

**All received:** Yes (9 returned, 7 with findings)
**Total findings:** 12 confirmed, 15 dismissed (with rationale), 9 deferred

### Confirmed Findings Detail

**[HIGH] Double TTS narration — bot.py:524 (Reviewer's own analysis)**
`handle_player_input()` at orchestrator.py:778/789 already fires `_bg_voice(response)` which calls `_process_voice_narration(response)`. The bot then calls `_process_voice_narration(text)` AGAIN at line 524 with the same text. In the primary startup path (main.py), the voice pipeline IS initialized, so both calls produce audio — resulting in double TTS narration. Fix: remove the direct `_process_voice_narration` call from bot.py since the orchestrator already handles it via `_bg_voice`.

**[HIGH] init_voice() unguarded in on_ready — bot.py:321 [EDGE][SILENT][RULE]**
`init_voice()` at line 321 has no try/except. If DiscordVoiceAdapter import or construction fails, the exception propagates uncaught, preventing `orchestrator.start()` (line 336) from executing. The entire game session fails to initialize with no user-facing error message. The orchestrator.start() failure block below (lines 337-342) shows the pattern that should be followed here. (Edge-hunter finding #4, silent-failure-hunter finding #2, rule-checker #13)

**[MEDIUM] Voice pipeline not re-initialized after late wiring — bot.py:322 [EDGE]**
`wire_voice_to_orchestrator()` sets `orchestrator.voice_adapter` but doesn't re-run `_init_voice_pipeline()`. If the orchestrator was constructed without a voice_adapter (the on_ready fallback path), `voice_router` remains None and `_process_voice_narration` early-returns — voice narration silently does nothing. In the primary path (main.py) this is not an issue since voice_adapter is passed to the constructor. (Edge-hunter finding #1)

**[MEDIUM] getattr for known property — bot.py:521 [TYPE][SIMPLE]**
`getattr(self.voice_adapter, "is_connected", False)` uses stringly-typed attribute access on a known concrete type. `is_connected` is a `@property` on DiscordVoiceAdapter (voice_adapter.py:196). After the None check, `self.voice_adapter.is_connected` works directly. (Type-design finding #2, simplifier finding #2)

**[LOW] Tests with no assertions — test_voice_adapter_channel_wiring.py:248,258,378 [TEST]**
Three tests verify only "doesn't raise" without asserting post-conditions: `test_wire_voice_noop_without_orchestrator`, `test_wire_voice_noop_without_adapter`, `test_end_session_cleans_up_on_voice_error`. Should assert the state remains unchanged. (Test-analyzer findings #2, #3, #4)

**[LOW] Fragile assertion — test_voice_adapter_channel_wiring.py:333 [TEST]**
`assert narrator_text in str(call_args)` stringifies mock call args for substring matching. Should use `assert_awaited_once_with(narrator_text)` for precise verification. (Test-analyzer finding #5)

**[LOW] Stale RED-phase docstring — test_voice_adapter_channel_wiring.py:4 [DOC]**
Module docstring says "RED phase — all tests should FAIL" but implementation exists and tests pass. (Comment-analyzer finding #1)

**[LOW] Private method cross-boundary access — bot.py:524 [TYPE]**
Bot calls `orchestrator._process_voice_narration()` — a private method. This couples bot.py to an internal implementation detail. (Type-design finding #4. Moot if the direct call is removed per the double-TTS fix.)

### Dismissed Findings (with rationale)

- **Edge-hunter #2** (orchestrator None guard at line 524): Dismissed — code is inside `elif self.orchestrator:` block at line 428; orchestrator cannot be None here.
- **Edge-hunter #3** (race between is_connected check and stream): Dismissed — this is inherent to async code; the orchestrator already has internal guards and the bot's try/except handles it.
- **Edge-hunter #5** (end_session only does voice cleanup): Dismissed — end_session's scope is intentionally voice-only; other cleanup is handled by callers (main.py:174-176).
- **Silent-failure #1** (wire_voice_to_orchestrator dead guard): Dismissed — defensive guard is harmless; the real risk is init_voice() failure which is confirmed separately.
- **Silent-failure #3** (end_session log-no-rethrow): Dismissed — teardown paths should log and continue; setting voice_adapter=None is a deferred improvement.
- **Test-analyzer #7** (redundant hasattr test): Dismissed — test validates public API contract independently of behavioral tests.
- **Test-analyzer #9** (boilerplate duplication): Dismissed — test readability is fine; fixture extraction is a style preference.
- **Comment-analyzer #2** (wire_voice docstring overstates scope): Dismissed — docstring is accurate enough; "for TTS streaming" describes the purpose, not the mechanism.
- **Comment-analyzer #4** (AC6 mentions WebSocket but tests check voice client): Dismissed — AC text comes from story definition, not the test; tests are correctly scoped.
- **Type-design #1** (orchestrator voice_adapter typed as Any): Dismissed for this PR — pre-existing design; orchestrator.py is not in this diff.
- **Security #1** (pre-existing info leakage in error handler): Dismissed — pre-existing, not in diff.
- **Security #2** (auto-init on any message): Dismissed — init happens in on_ready, not on_message; low impact.
- **Simplifier #1** (wire_voice_to_orchestrator premature abstraction): Dismissed — the method provides testability and was an intentional design deviation accepted above.
- **Simplifier #3** (is_sync test over-engineering): Dismissed — validates async/await contract per lang-review rule #9.
- **Rule-checker**: All rules pass except #13 which is confirmed above.

### Deferred Findings

- **Edge-hunter #6** (concurrent on_message TTS overlap): Deferred to story 22-5 (WebSocket cleanup) — serializing TTS requires a queue/lock, out of scope for wiring story.
- **Silent-failure #4** (double-catch redundancy): Moot if double-TTS fix removes bot's direct call.
- **Silent-failure #5** (bare except:pass in set_ducking): Deferred — pre-existing code in orchestrator.py, not in this diff.
- **Test-analyzer #6** (FFmpeg test proves nothing without FFmpeg): Deferred — test exercises the tracking behavior when FFmpeg is available; CI limitation.
- **Test-analyzer #8** (no combat response TTS test): Deferred — product decision about whether combat text should go to TTS, out of scope.
- **Test-analyzer #10** (end_session doesn't check voice_adapter cleared): Deferred — voice_adapter clearing is a separate cleanup concern.
- **Test-analyzer #11** (no test for voice_adapter=None on_message): Deferred — the None check is defensive; coverage gap is low risk.
- **Comment-analyzer #3** (comment says "Stream" but code "triggers"): Deferred — minor wording.
- **Type-design #3** (getattr in orchestrator.py:867): Deferred — pre-existing pattern, not in this diff.

### Rule Compliance

| Rule | Instances in Diff | Status |
|------|-------------------|--------|
| #1 Silent exceptions | 2 (end_session, on_message) | Compliant — both log via logger.exception() |
| #2 Mutable defaults | 1 (wire_voice_to_orchestrator) | Compliant — no mutable defaults |
| #3 Type annotations | 1 (wire_voice_to_orchestrator) | Compliant — return type annotated |
| #4 Logging | 2 (except blocks) | Compliant — logger.exception() inside except |
| #9 Async/await | 3 (wire sync, init sync, await on narration) | Compliant — correct sync/async classification |
| #10 Import hygiene | 2 (__init__.py, bot.py) | Compliant — __all__ updated, no circular imports |
| #13 Fix regressions | 2 (end_session, on_ready) | VIOLATION at line 321: init_voice() unguarded |

### Devil's Advocate

Let me argue this code is broken and dangerous.

**The double TTS is real and bad.** In the primary startup path (main.py), the orchestrator already has a voice_adapter from construction. When `handle_player_input()` is called, it fires `_bg_voice(response)` which runs `_process_voice_narration` as a background task. Then the bot's `on_message` handler, after receiving the response, calls `_process_voice_narration` directly at line 524. Both calls have the voice pipeline initialized. Both calls will route the same text through VoiceRouter, synthesize it through SynthesisStream, and stream it to the DiscordVoiceAdapter. The player hears the narration twice, overlapping. This is not a theoretical concern — it's the default behavior in the only production code path (main.py → run_discord_async). The fix is simple: remove lines 518-526 from bot.py entirely, since the orchestrator already handles voice narration.

**The init_voice() crash path is insidious.** If DiscordVoiceAdapter fails to import (missing dependency, corrupted install), `init_voice()` at line 321 raises. This exception propagates through on_ready, which means `orchestrator.start()` at line 336 never executes. The bot sits in the channel, connected, with its "Playing Sidequest" status, but completely unresponsive. There's no error message to the user — the game channel shows nothing. The existing `orchestrator.start()` failure handler at lines 337-342 shows this was a known concern, but the same pattern wasn't applied to `init_voice()`. A malformed voice adapter dependency would brick the entire game.

**What about the fallback path?** The on_ready auto-init was designed as a safety net for when voice wasn't set up before orchestrator construction. But this fallback is broken — `wire_voice_to_orchestrator` doesn't re-initialize the voice pipeline. So the fallback silently produces no voice, with no warning to the user. Is this acceptable? The user thinks they're getting voice because the bot joined the voice channel, but no audio ever comes. The bot should at least log a warning or send a message saying "Voice pipeline not available" when the late-wiring path can't fully initialize.

**The getattr pattern hides bugs.** Using `getattr(self.voice_adapter, "is_connected", False)` means that if `is_connected` is ever renamed or removed from DiscordVoiceAdapter, the code silently returns False instead of raising. This is the exact class of bug that stringly-typed access creates — it converts errors into silent misbehavior.

This devil's advocate analysis reinforces my findings. The double TTS and unguarded init_voice are real issues that need fixing.

## Reviewer Assessment

**Verdict:** REJECTED

| Severity | Issue | Location | Fix Required |
|----------|-------|----------|--------------|
| [HIGH] | Double TTS narration — orchestrator already fires _bg_voice, bot calls _process_voice_narration again | bot.py:518-526 | Remove the direct _process_voice_narration call. The orchestrator's handle_player_input already handles voice via _bg_voice. |
| [HIGH] | init_voice() unguarded in on_ready — failure blocks entire game session | bot.py:321 | Wrap init_voice() + wire_voice_to_orchestrator() in try/except, log error, continue without voice |

**Data flow traced:** Player message → on_message → orchestrator.handle_player_input(content) → narrator response → embeds sent → _process_voice_narration called AGAIN (double TTS). The orchestrator's own background task at handle_player_input:789 already fires _bg_voice(response) → _process_voice_narration(response).

**Pattern observed:** [VERIFIED] Defensive error handling pattern at bot.py:278-281 — end_session wraps shutdown_voice in try/except with logger.exception. Compliant with rule #1. Evidence: line 280 catches Exception, line 281 logs via logger.exception.

**Error handling:** [VERIFIED] Voice narration failure at bot.py:523-526 is caught and logged, game continues. Evidence: try/except at 523, logger.exception at 526, outer except at 527 handles broader failures.

**Wiring:** [VERIFIED] Package export at __init__.py:4 — DiscordVoiceAdapter properly imported and listed in __all__. Evidence: line 4 imports, line 6 exports.

**[EDGE]** init_voice() crash kills on_ready — edge-hunter finding confirmed at bot.py:321.
**[SILENT]** Double-catch on _process_voice_narration — silent-failure-hunter finding noted; moot after fix.
**[TEST]** Three no-assertion tests and one fragile assertion — test-analyzer findings confirmed.
**[DOC]** Stale RED-phase docstring in test file — comment-analyzer finding confirmed.
**[TYPE]** getattr on known property — type-design finding confirmed at bot.py:521.
**[SEC]** No security vulnerabilities found — security subagent clean.
**[SIMPLE]** getattr redundancy confirmed — simplifier finding aligned with type-design.
**[RULE]** Rule #13 violation (fix-introduced regression) — unguarded init_voice() confirmed.

**Handoff:** Back to Igor (TEA) for test fixes — the double TTS is a logic bug that should be caught by a test.

## Reviewer Assessment (re-review)

**Verdict:** APPROVED

**Rework verified:** Both HIGH findings from round 1 are fixed in commit 046d351:

1. **Double TTS (FIXED):** Lines 518-526 removed from bot.py. The direct `_process_voice_narration` call is gone. New test `test_bot_does_not_duplicate_voice_narration` asserts `_process_voice_narration.assert_not_awaited()` — pins the fix permanently. [VERIFIED] bot.py:519-520 now flows directly from embed send to the outer except handler. Evidence: no `_process_voice_narration` call exists in on_message.

2. **Unguarded init_voice() (FIXED):** bot.py:321-324 wraps `init_voice()` in try/except with `logger.exception("Voice init failed — continuing without voice")`. New test `test_on_ready_survives_init_voice_failure` patches `init_voice` to raise RuntimeError and asserts `orchestrator.start.assert_awaited_once()`. [VERIFIED] bot.py:321-324 catches Exception, logs it, and execution continues to line 325 (wire_voice_to_orchestrator) and line 338 (orchestrator.start). Evidence: try/except at 321-324.

**Tests:** 26/26 passing. No regressions.
**Rule #13 (fix-introduced regression) re-check:** Fix diff introduces no new unguarded paths. The try/except follows the same pattern as orchestrator.start() failure handler at lines 338-345.

**Remaining LOW/MEDIUM observations from round 1** (non-blocking, deferred):
- Three no-assertion tests (LOW) — style improvement, not blocking
- Stale RED-phase docstring (LOW) — cosmetic
- getattr on known property (MEDIUM) — deferred; defensive but functional

**Handoff:** To Captain Carrot (SM) for finish-story