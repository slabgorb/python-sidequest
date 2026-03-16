---
story_id: "5-7"
jira_key: SKIP
epic: "5"
workflow: "tdd"
---

# Story 5-7: MusicDirector Claude agent

## Story Details

- **ID:** 5-7
- **Title:** MusicDirector Claude agent
- **Points:** 3
- **Priority:** p2
- **Repos:** pennyfarthing
- **Workflow:** tdd
- **Stack Parent:** 5-6 (Orchestrator audio pipeline hookup)

## Workflow Tracking

**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-16T19:55:00Z

### Phase History

| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-16T15:50:00Z | 2026-03-16T19:51:00Z | ~4h |
| review | 2026-03-16T19:51:00Z | 2026-03-16T19:55:00Z | ~4m |

## Story Context

### Acceptance Criteria

1. **MusicDirector agent initialized** — Create Claude agent in `.pennyfarthing/agents/music-director/` with proper configuration
2. **Genre pack integration** — Connects to Orchestrator to receive narrative context and audio cues
3. **Test coverage** — All agent behavior covered by tests using pytest
4. **Documentation** — Agent doc string and integration guide in docs/

### Related Stories

- Depends on: 5-6 (Orchestrator audio pipeline hookup)
- Unblocks: 5-9 (MusicGen AI generation backend)

### Key References

- Epic 5: Ambiance & Polish
- AudioMixer (5-3), AudioQueue (5-5), Orchestrator (5-6)
- Genre pack system in `sidequest/genre/`

## Delivery Findings

No upstream findings at setup.

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

### Reviewer Findings (2026-03-16)

**Verdict: APPROVED with findings**

All 28 tests pass. Lint clean. Implementation is solid — correct AudioConfig filtering, intensity clamping, mood history bounding, and graceful API error handling.

**Bug (must-fix before merge):**

1. **Uncaught ValueError in `_parse_response`** — `music_director.py:58-59`. If Claude returns `"intensity": "high"` or `"crossfade_ms": "slow"`, `float()`/`int()` raise `ValueError`. `_parse_response` is called on line 46 **outside** both try/except blocks, so the exception propagates uncaught to the caller. This violates the stated contract that `interpret()` returns `[]` on failure. **Fix:** Wrap the `float()`/`int()` calls in individual try/except, or wrap the `_parse_response` call on line 46 in the existing error handling.

**Warnings (address now or as tech debt):**

2. **Client instantiation per call** — `music_director.py:104`. `anthropic.Anthropic()` is created on every `_call_claude` invocation. Should be created once in `__init__` or injected via constructor. Not a correctness issue but wasteful.

3. **Missing test coverage for malformed numeric fields** — No test for `"intensity": "not_a_number"` or `"sfx": "not_a_list"`. These paths exercise the bug in finding #1.

**Nits (non-blocking):**

4. **No `compose_prompt` / system prompt pattern** — Other agents define `*_SYSTEM_PROMPT` constants and `compose_prompt(base, genre_extension)`. MusicDirector builds prompts inline in `_call_claude`. Acceptable for now since it's a different kind of agent (API-calling vs prompt-defining), but orchestrator integration may need this later.

5. **No debug logging on filtered moods/SFX** — When Claude suggests unavailable moods or SFX, they're silently dropped. A `logger.debug()` would help troubleshooting.

## Design Deviations

None logged at setup.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

### Reviewer: Pattern Deviation (accepted)

MusicDirector is the first agent to make direct Claude API calls (via `anthropic.Anthropic()`). All other agents in `sidequest/agents/` are pure prompt/utility modules. This is intentional per the story requirements — MusicDirector is a Claude *agent*, not a prompt template. The orchestrator integration path will differ from other agents.
