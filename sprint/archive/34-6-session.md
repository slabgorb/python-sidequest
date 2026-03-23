---
story_id: "34-6"
jira_key: null
epic: "34"
epic_title: "Voice Pipeline"
workflow: "tdd"
---

# Story 34-6: Tiered TTS engine selector

## Reviewer Assessment

**Verdict:** APPROVED

| Severity | Issue | Location | Note |
|----------|-------|----------|------|
| [LOW] | `shutdown()` doesn't guard against `low_tier.shutdown()` raising — `high_tier.shutdown()` would be skipped | `selector.py:40-44` | Unlikely in practice. Caller can catch. |
| [LOW] | Unused `patch` import in test file | `tests/test_tiered_tts_selector.py:15` | Lint error, trivially fixable. |

**Data flow traced:** Caller provides `drama_weight` float → `select()` → compare against `threshold` → check `_high_tier_available()` → return engine reference. Caller then calls `engine.synthesize(text, preset)` directly on the returned engine. No data transformation — pure routing.

**Pattern observed:** Clean strategy pattern — selector doesn't wrap or proxy the engines, just returns a reference. Caller interacts with engines directly. Minimal surface area.

**Error handling:** None handling for `drama_weight`. None handling for `high_tier` in constructor, warm_up, shutdown. `_available` attribute checked via getattr with safe default.

**AC Verification:**
- AC1 (selects engine based on drama_weight): PASS
- AC2 (low drama → Piper): PASS — tested at 0.0, 0.2, 0.49
- AC3 (high drama → Kokoro): PASS — tested at 0.5, 0.8, 1.0
- AC4 (configurable threshold): PASS — tested at 0.3 and 0.8
- AC5 (fallback to Piper): PASS — None high_tier and unavailable high_tier both fall back
- AC6 (VoiceRouter integration): PASS — warm_up/shutdown delegation, synthesize delegation

**Test results:** 23 passed, 0 failed (0.05s)

**Handoff:** To SM for finish-story.