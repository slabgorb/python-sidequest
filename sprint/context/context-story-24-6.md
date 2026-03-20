---
parent: context-epic-24.md
workflow: tdd
---

# Story 24-6: Session-end ceremony — Your Journey summary generation

## Business Context

When a SideQuest session ends, players currently get nothing — the game just stops. There is no acknowledgement of what happened, no reflection on growth, no sense of closure. For an AI DM that tracks character progression invisibly, session end is the one moment where the system can surface everything it noticed: the affinity that quietly deepened, the milestone that tipped a level-up, the item that earned a name.

The "Your Journey" ceremony is that moment. It generates a prose narrative — written the way the narrator would say it, not how a spreadsheet would print it — that weaves the session's mechanical progression back into the story. Players hear what changed, grounded in the fiction they lived through, not in numbers. This is the payoff for all the invisible tracking across 24-1 through 24-5.

With real players scheduled for the Sunday 2026-03-22 session, this feature is the capstone of the progression arc. It must ship before that session.

## Technical Guardrails

### Dependency State

This story requires 24-4 (milestone tracking) to be complete. By the time 24-6 starts, the following will exist:

- `ProgressionState` and `AffinityState` on `Character` (from 24-1)
- `GenrePack.progression` with `ProgressionConfig`, `AffinityDefinition`, and milestone config (from 24-2)
- `GameState.apply_patch()` progression branch: affinity progress, milestone append, level-up (from 24-3)
- `progression.py` with `check_affinity_thresholds()` and `check_milestone_level_up()` (from 24-4 / 24-5)

### What This Story Adds

One new function in `sidequest/game/progression.py`:

```python
def generate_journey_summary(
    char: Character,
    session_events: list[ProgressionEvent],
    genre_pack: GenrePack,
) -> str:
```

Where `ProgressionEvent` is a typed record of a progression change that occurred during the session — an affinity tier-up, a milestone earned, an item evolved, or a level-up. These events are accumulated by the caller during play (each `check_affinity_thresholds()` / `check_milestone_level_up()` call returns events; they are queued).

The function must:

1. Accept zero events gracefully (return an empty string or a brief "quiet session" message — no crash, no empty header)
2. Produce narrative prose, not bullet points — the tone matches the genre pack's narrator voice
3. Include the before/after for tier transitions: e.g., "Shadow: Novice → Adept"
4. Weave the character's name and personality into the text
5. Return a plain string — no Rich markup, no Discord formatting. The caller handles presentation.

### Session Persistence

`SessionResult` in `sidequest/game/session.py` already has a `recap: str` field used for "Previously On..." summaries loaded at session start. The journey summary belongs alongside it but is conceptually distinct — it is written at session end, not session start.

`SessionManager` needs a `save_journey_summary(summary: str, session_dir: Path)` method (or equivalent) that writes the summary to `session_dir / "journey_summary.txt"`. This is a plain text file — simple, human-readable, survives the session.

Alternatively: add `journey_summary: str = ""` to `SessionResult` and persist it as part of `state.json` via a new `GameState` field `last_journey_summary`. Either approach is acceptable; choose the one that fits the existing persistence pattern more cleanly. Document the choice in code comments.

### Orchestrator Hook

`Orchestrator.stop()` in `sidequest/orchestrator.py` is the natural session-end point. It currently shuts down audio and the renderer. The ceremony should run before teardown so it can send output to the channel.

The hook must:

1. Call `generate_journey_summary()` for each character that has progression events
2. Emit the summary to the `Channel` (same channel used for all game output) as a formatted block — a simple header like "Your Journey" followed by the prose
3. Persist the summary via `SessionManager`
4. Not block teardown if generation fails — wrap in try/except with a log warning

### ProgressionEvent Accumulation

During play, progression checks produce events. These events need to be collected somewhere. Options:

- Add a `_progression_events: list[ProgressionEvent]` buffer to `Orchestrator` that is appended to after each `apply_patch()` cycle
- Or store events on `GameState` as a transient list (not persisted to disk, cleared on load)

Either approach is acceptable. The key constraint: by the time `stop()` is called, the full list of session events is available to pass to `generate_journey_summary()`.

### Prose Quality Contract

The output must pass a narrative quality bar:

- Opens with the character's name in the first sentence
- Each progression event appears as a natural clause, not a system log line
- Tier transitions include the "before → after" label as a parenthetical (not as the main clause)
- At least one sentence connects the event to what happened in the fiction (even if generic: "...earned through the trials of this night")
- Ends with a forward-looking sentence or resonant close

Example (Shadow affinity tier-up from Novice to Adept):

> Kael's comfort in the shadows deepened tonight. Where once he moved cautiously, now he seems to belong to the dark entirely — a shift that showed itself in the Silvermine's dim corridors. (Shadow: Novice → Adept)

This is illustrative, not a template. The actual text is generated by the function and will vary by character, genre, and events.

### Files to Modify

| File | Change |
|------|--------|
| `sidequest/game/progression.py` | Add `ProgressionEvent` dataclass; add `generate_journey_summary()` |
| `sidequest/game/session.py` | Add journey summary persistence (`save_journey_summary()` or `journey_summary` field on `SessionResult`) |
| `sidequest/orchestrator.py` | Add `_progression_events` buffer; call `generate_journey_summary()` and emit/persist in `stop()` |

No changes needed to `character.py`, `state.py`, or `genre/models.py` for this story — all the data is already there from prior stories.

## Scope Boundaries

**In scope:**
- `ProgressionEvent` dataclass with fields: `char_name`, `event_type` (tier_up / milestone / level_up / item_evolved), `detail` (str), `before` (str | None), `after` (str | None)
- `generate_journey_summary(char, session_events, genre_pack) -> str`
- Graceful no-op when `session_events` is empty
- Accumulation of progression events in `Orchestrator` during a session
- `Orchestrator.stop()` hook: generate, emit to channel, persist
- Persistence of the summary to disk (either `journey_summary.txt` or `GameState.last_journey_summary`)
- TDD tests: event accumulation, prose output contract, empty-event handling, persistence, channel emission

**Out of scope:**
- Item evolution events (24-7 is not a dependency; if `item_evolved` events arrive, include them, but do not implement item evolution here)
- Discord-specific rich embeds or emoji formatting in the summary (plain text only; presentation is the channel's concern)
- Multi-character simultaneous summaries merged into one block (each character gets its own summary string; the orchestrator emits them sequentially)
- Retroactive summary generation from prior sessions
- LLM-assisted prose generation — the summary is generated deterministically from events and templates, not by calling a Claude agent (keeps latency and cost zero at session end)

## AC Context

**AC 1 — ProgressionEvent dataclass:** `ProgressionEvent` exists in `sidequest/game/progression.py` with at minimum: `char_name: str`, `event_type: str`, `detail: str`, `before: str | None`, `after: str | None`. It is importable and used by `generate_journey_summary()`.

**AC 2 — generate_journey_summary() exists and produces prose:** Given a `Character`, a non-empty list of `ProgressionEvent` objects, and a `GenrePack`, `generate_journey_summary()` returns a non-empty string that contains the character's name, at least one prose sentence per event, and a parenthetical `before → after` label for tier-up events. No exception is raised.

**AC 3 — Empty event list returns gracefully:** `generate_journey_summary(char, [], genre_pack)` returns either an empty string `""` or a single brief closing line. It does not raise, and it does not return a string with an "Your Journey" header followed by nothing.

**AC 4 — Orchestrator accumulates events:** `Orchestrator` maintains a buffer of `ProgressionEvent` objects populated during the session. The buffer is populated from the return values of progression check calls (from 24-4/24-5). Test confirms events accumulate across multiple turns.

**AC 5 — Orchestrator.stop() triggers ceremony:** Calling `stop()` on an orchestrator with queued progression events causes `generate_journey_summary()` to be called for each affected character, the result to be sent to the `Channel`, and the summary to be persisted to disk. A test patches `Channel.send` and `SessionManager` to confirm both are called with the generated text.

**AC 6 — Failure is non-fatal:** If `generate_journey_summary()` raises (e.g., malformed event data), `stop()` logs a warning and completes teardown normally. The audio mixer shutdown and renderer shutdown are not skipped.

**AC 7 — Tests pass:** All new tests pass. Existing tests remain green. Coverage includes: prose contract assertions (name present, parenthetical label present, at least one sentence per event), persistence call, channel emission call, and graceful empty-event path.

## Workflow: TDD

1. **Red:** Write tests for `ProgressionEvent` construction, `generate_journey_summary()` prose contract, empty-event path, event accumulation in `Orchestrator`, and `stop()` ceremony trigger — all tests fail (module and functions don't exist yet)
2. **Green:** Implement `ProgressionEvent` and `generate_journey_summary()` in `progression.py`; add accumulation buffer to `Orchestrator`; wire `stop()` hook; add persistence to `SessionManager`
3. **Refactor:** Extract prose templates to named constants or a small builder class if `generate_journey_summary()` grows unwieldy; ensure the function is unit-testable without a live `GenrePack` (accept `None` or use a minimal fixture)
4. **Review:** Code review before merge
