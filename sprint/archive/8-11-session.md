---
story_id: "8-11"
jira_key: "MSSCI-8-11"
epic: "8"
workflow: "playtest-review"
---
# Story 8-11: TUI integration: character creation as Textual screen

## Story Details
- **ID:** 8-11
- **Jira Key:** MSSCI-8-11
- **Workflow:** playtest-review
- **Stack Parent:** 8-10 (feat/8-10-playtest-e2e-coherence) - full end-to-end coherence validation
- **Points:** 5
- **Priority:** p1

## Workflow Tracking
**Workflow:** playtest-review
**Phase:** playtest
**Phase Started:** 2026-03-16

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-16 | - | - |

## Story Context

Replace the CLI-based character creation with a proper Textual TUI screen. The character creation flow currently uses a state machine (CharacterBuilder) that's controlled via CLI prompts. This story integrates it as a full Textual widget/screen within the SidequestApp.

### Acceptance Criteria
1. CharacterBuilder state machine integrated as a Textual Screen or Container widget
2. Character creation flow renders in the main TUI with proper Textual styling
3. Input handling (class, name, attributes, etc.) works through Textual bindings
4. All character validation still works as before
5. UX Designer playtests the new TUI character creation flow
6. Integration produces no regressions — existing character generation still works
7. All tests pass

### Key Files
- sidequest/game/character_builder.py — State machine driving character creation
- sidequest/main.py — SidequestApp (Textual app entry point)
- sidequest/tui/ — Textual UI components (if modularized)
- docs/architecture.md — See "CharacterBuilder" section for design

### Context from 8-10 (Dependency)
Story 8-10 (playtest-review: full end-to-end coherence) validates the entire game flow works after the playtest fixes. This story builds on that stability to integrate character creation as a proper Textual screen.

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

### UX Playtest Results (2026-03-16)

**Score: 91/100 — 43/43 functional checks passed, 4 UX recommendations**

### UX Playtest v2 — Re-verification (2026-03-16)

**Score: 100/100 — 72/72 functional checks passed (43 original + 29 new), 0 issues**

#### Progress Indicator Verification (all pass)
- Progress label hidden during NAME phase
- Shows "Scene 1 of 5" on first scene, visible
- Updates correctly to "Scene 2 of 5", "Scene 3 of 5", "Scene 4 of 5" on transitions
- Hidden during CONFIRMATION phase
- CSS styles present: `#scene-progress` with `text-align: right; color: $text-muted`

#### Back Navigation Verification (all pass)
- Previous button hidden during NAME phase
- Previous button hidden on first scene (cannot go back further)
- Previous button visible on scene 2+
- **Choice revert:** Race reverted from "Dwarf" to "" when going back from scene 2 to scene 1
- **Class revert:** Class reverted from "Rogue" to "" when going back; personality_trait "Cunning" removed
- **Freeform revert:** Backstory fragment removed when going back from freeform scene
- **Forward re-apply:** After going back and picking different choice (Elf instead of Dwarf), new choice applied correctly
- **Full round-trip:** Back → new choice → forward through remaining scenes → CONFIRMATION with correct final character (Elf Fighter)
- **Edge case:** `revert_last_scene()` returns None on scene 0 (no-op, no crash)
- Progress indicator updates correctly after back navigation ("Scene 1 of 5" after going back)

#### Regression Check
- 138 existing tests pass (pytest: 138 passed, 14 warnings)

#### Functional Verification (all pass)
- CharacterCreationScreen launches correctly when no game_state is provided
- Name input visible on launch; choices/freeform/accept/summary all hidden initially
- Name entry transitions to first scene; name input hides after submission
- Empty and whitespace-only names correctly rejected (stays in NAME phase)
- 4 choice buttons rendered for origins scene with correct labels
- Button clicks apply mechanical effects correctly (race, class, personality traits)
- Scene transitions work through all 4 narrative scenes to confirmation
- Freeform input visible for freeform-allowed scenes; stores backstory fragments; clears after submit
- Numeric input in freeform selects the corresponding choice (e.g., "2" = Stone Halls/Dwarf)
- Confirmation phase displays character summary with stats
- Stats generated via point-buy (STR:13, DEX:13, CON:13, INT:12, WIS:12, CHA:12)
- Accept button creates GameState with correct character and returns to main screen
- Escape key dismisses screen (cancel flow works)
- Confirmation narration template substitution works ({name}, {race}, {class})
- All 9 CSS selectors present in DEFAULT_CSS
- Integration with main app: party-status and quest-log refreshed after character creation

#### UX Recommendations (non-blocking)
- **Improvement** (non-blocking): No transition animation between scenes — instant content swap may feel abrupt for narrative-heavy creation. Consider a brief fade or slide.
- **Improvement** (non-blocking): No "back" navigation — player cannot revisit previous scenes to change earlier choices. Consider adding a "Previous" button or key binding.
- **Improvement** (non-blocking): No progress indicator — player has no sense of how many scenes remain. A simple "Scene 2 of 5" label or progress bar would help.
- **Improvement** (non-blocking): Freeform input and buttons shown simultaneously — dual input modes may confuse players. Consider showing freeform only after a "Write your own..." button or collapsing it behind a toggle.

#### Architecture Notes
- `CharacterCreationScreen` in `sidequest/ui/character_creation.py` is clean — 248 lines, well-structured phases (NAME → SCENE → CONFIRMATION)
- Uses `Screen.dismiss()` pattern correctly to return Character to the calling app
- `_scene_counter` prefix for button IDs prevents Textual duplicate-ID crashes across re-renders
- `_on_character_created` callback in `app.py` properly wires up GameState + Orchestrator after creation

## Architect Triage (2026-03-16)

**Playtest score: 91/100 — all functional checks pass. 4 UX recommendations triaged below.**

### Finding 1: No progress indicator (Scene X of Y)
- **UX Recommendation:** Player has no sense of how many scenes remain
- **Root Cause:** `CharacterCreationScreen` doesn't track or display scene count. The builder has `current_scene_index` and `len(self.scenes)` available but these aren't surfaced in the UI.
- **Fix:** Add a `Static` widget (e.g. `#scene-progress`) that updates in `_render_scene()` with `f"Scene {self._builder.current_scene_index + 1} of {len(self._builder.scenes)}"`. ~10 lines.
- **Priority:** P1 — high value, low effort. Best UX improvement per line of code.
- **Scope fit:** Yes, well within 5 points.

### Finding 2: No "back" navigation
- **UX Recommendation:** Player cannot revisit previous scenes to change earlier choices
- **Root Cause:** `CharacterBuilder` state machine is forward-only — `_advance_scene()` increments `current_scene_index` and `apply_choice()`/`apply_freeform()` append to `choices_made`/`freeform_inputs` without undo support. Adding back-navigation requires: (a) reverting accumulated effects (race, class, personality_fragments), (b) popping from choices_made/freeform_inputs, (c) decrementing scene index.
- **Fix:** Add `revert_last_scene()` to `CharacterBuilder` that pops the last choice/freeform entry and decrements scene index. Then add a "Previous" button to the screen that calls it. ~30-40 lines across builder + screen.
- **Priority:** P2 — moderate value, moderate effort. State revert logic needs careful testing to avoid corruption.
- **Scope fit:** Borderline. Worth doing if P1 is quick, but could be deferred to a follow-up story if it threatens the 5-point budget.

### Finding 3: No transition animation between scenes
- **UX Recommendation:** Instant content swap may feel abrupt
- **Root Cause:** `_render_scene()` directly updates widget content — no Textual animation or transition.
- **Fix:** Could use Textual's CSS transitions (`opacity` fade) or a brief `set_timer` to fade out/in. However, Textual's animation support is limited and this adds complexity for marginal gain in a terminal UI.
- **Priority:** P3 — low value, moderate complexity. Terminal UIs rarely animate scene transitions. Defer.
- **Scope fit:** Out of scope for 5 points. Recommend deferring.

### Finding 4: Dual input modes (freeform + buttons)
- **UX Recommendation:** Freeform input and buttons shown simultaneously may confuse players
- **Root Cause:** When `scene.allows_freeform` is true, both choice buttons and the freeform input are visible. This is by design — matches the CLI's behavior where typing a number selects a choice and typing text goes freeform.
- **Fix:** Could hide freeform behind a "Write your own..." toggle button. But: (a) the numeric-in-freeform fallback already handles the overlap well, (b) adding a toggle increases click count for freeform users. The current UX is functional and maps to the genre pack's `allows_freeform: true` intent.
- **Priority:** P3 — low value. The dual-mode is intentional design, not a bug. The freeform input's placeholder text ("Or describe your own answer...") already communicates the alternative. Defer.
- **Scope fit:** Could fit, but not worth the effort given the design rationale.

### Triage Summary

| # | Finding | Priority | In Scope? | Est. Lines |
|---|---------|----------|-----------|------------|
| 1 | Progress indicator | P1 | Yes | ~10 |
| 2 | Back navigation | P2 | Borderline | ~40 |
| 3 | Scene transitions | P3 | No | ~20+ |
| 4 | Dual input modes | P3 | No | ~15 |

**Recommendation:** Implement P1 (progress indicator) — clear win. Attempt P2 (back navigation) if time permits, but it requires careful `CharacterBuilder` state revert logic and new tests. Defer P3s to a future UX polish story.

**Blocking issues:** None. All 43 functional checks pass. The implementation meets all 7 acceptance criteria.

## Design Deviations

Agents log spec deviations as they happen — not after the fact.
Each entry: what was changed, what the spec said, and why.

None yet
