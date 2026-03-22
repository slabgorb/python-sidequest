---
story_id: "32-13"
jira_key: ""
epic: "32"
workflow: "tdd"
---
# Story 32-13: Fix elemental_harmony media pipeline — audio, dialogue filter, HP, logging

## Story Details
- **ID:** 32-13
- **Epic:** 32 (Sprint 2611 Retro Follow-ups)
- **Workflow:** tdd
- **Stack Parent:** none
- **Type:** bug
- **Points:** 3
- **Priority:** p1

## Context

This is a bug fix story from an interactive Discord debug session. The bugs found are:

1. **Audio pipeline dead** — `genre_packs/elemental_harmony/audio.yaml` has empty `themes: []` and `sfx_library: {}` but 100+ .ogg files exist in `audio/music/`. Need to populate mood_tracks following `genre_packs/low_fantasy/audio.yaml` format. Moods: combat, exploration, rest, sorrow, spirit, teahouse, tension, triumph. Variations: _ambient, _full, _overture, _resolution, _sparse, _tension_build, _3.

2. **Scene interpreter grabs dialogue as render subjects** — SubjectExtractor prompt doesn't exclude quoted speech. Fix: add "IGNORE quoted dialogue" to prompt in `subject_extractor.py`, add post-validation regex in `scene_interpreter.py` to reject dialogue-looking subjects.

3. **HP 0/0** — Default character has zero HP when no character creation happens. Need sensible defaults.

4. **No render delivery logging** — Images deliver to Discord but no log line confirms it. Add logging in image delivery callback.

5. **mutant_wasteland visual_style.yaml** uses wrong field name `style_prompt` instead of `positive_suffix`.

6. **CLIP 77-token truncation** — prompt budget system not catching edge cases, CLIP truncation warnings in daemon logs.

## Acceptance Criteria
- [ ] elemental_harmony audio.yaml populated with mood_tracks
- [ ] SubjectExtractor rejects dialogue as subjects
- [ ] Default character HP is non-zero
- [ ] Render delivery logged
- [ ] mutant_wasteland field name fixed
- [ ] All existing tests pass

## Workflow Tracking
**Workflow:** tdd
**Phase:** red
**Phase Started:** 2026-03-21

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-21 | - | - |

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

### TEA (test design)
- **Gap** (non-blocking): SceneInterpreter dialogue regex uses `re.match` which only checks string start. `said|says|whisper|asks` mid-string won't match. Fix should use `re.search` and expand verb list. Affects `sidequest/scene_interpreter.py:305-308` (regex pattern and match method).

### Reviewer (code review)
- **Improvement** (non-blocking): `apply_genre_defaults()` HP path is now dead code for default characters — `Character.hp` defaults to 10, so the `if self.hp == 0 and self.max_hp == 0` guard in `character.py:110` never fires. Affects `sidequest/game/character.py:110` (consider changing guard to `if self.hp == self.__class__.model_fields['hp'].default`).
- **Gap** (non-blocking): No test coverage for turn-based stale render discard logic in `image_delivery.py:56-68`. The `turn_id > 0` guard and `turn_id < turn_count - 1` comparison are untested. Affects `sidequest/discord/image_delivery.py` (add test for stale turn discard).
- **Improvement** (non-blocking): Audio themes have duplicate `type: full` entries per mood (e.g., `combat.ogg`, `combat_3.ogg`, `combat_full.ogg` all marked `type: full`). The `_3` numbered variants could use a distinct type like `variation` to help the rotator disambiguate. Affects `genre_packs/elemental_harmony/audio.yaml`.
- **Gap** (non-blocking): Sprint YAML `repos: pennyfarthing` should be `repos: sidequest`. Affects `sprint/epic-32.yaml:116`.

## TEA Assessment

**Tests Required:** Yes
**Reason:** 6 bugs from Discord debug session require regression tests

**Test Files:**
- `tests/test_elemental_media_pipeline.py` - 26 tests covering all 6 ACs

**Tests Written:** 26 tests covering 6 ACs
**Status:** RED (5 failing — ready for Dev)

**Failing tests (5):**
1. `test_rejects_subject_with_said_in_middle` — SceneInterpreter regex uses `re.match`, misses `said` mid-string
2. `test_rejects_subject_with_replied` — `replied` not in the regex pattern at all
3. `test_rejects_subject_with_shouted` — `shouted` not in the regex pattern at all
4. `test_default_hp_nonzero` — Character.hp defaults to 0
5. `test_default_max_hp_nonzero` — Character.max_hp defaults to 0

**Passing tests (21):** Audio, visual style, logging, CLIP budget, and some dialogue tests pass because fixes are already in the working tree (unstaged).

**Handoff:** To Dev for implementation

## Reviewer Assessment

**Verdict:** APPROVED
**Data flow traced:** Narrative text → SceneInterpreter.interpret() → dialogue regex filter → StageCue(turn_id) → RenderQueue → DiscordImageCallback → stale check → Discord channel send → logger.info (safe: no user input reaches file paths or commands)
**Pattern observed:** Defense-in-depth for dialogue rejection — LLM prompt instruction + regex post-validation at `scene_interpreter.py:304-310`
**Error handling:** image_delivery.py:109 catches Exception on send failure with `logger.warning(exc_info=True)` — adequate. `apply_genre_defaults` at `character.py:110` silently skips when hp>0 — intentional but now always skips.
**Observations:**

| Severity | Issue | Location | Note |
|----------|-------|----------|------|
| [MEDIUM] | `apply_genre_defaults` HP path dead for default chars | `character.py:110` | Guard checks `hp==0` but hp defaults to 10 now |
| [MEDIUM] | No test for turn-based stale render discard | `image_delivery.py:56-68` | New feature added without test coverage |
| [MEDIUM] | Duplicate `type: full` in audio themes | `audio.yaml` themes | 3 entries per mood marked "full", may confuse rotator |
| [LOW] | Sprint YAML repos field wrong | `epic-32.yaml:116` | `repos: pennyfarthing` should be `repos: sidequest` |
| [LOW] | `turn_id: int = 0` semantic ambiguity | `models.py:38` | 0 is both "unset" and valid turn; mitigated by `>0` guard |

**All 6 ACs addressed.** 26/26 story tests pass. No new lint errors. No regressions in existing tests. All audio file paths verified on disk. Visual style field rename confirmed correct.

**Handoff:** To SM for finish-story

## Design Deviations

Agents log spec deviations as they happen — not after the fact.
Each entry: what was changed, what the spec said, and why.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

### Reviewer (audit)
- **ACCEPTED**: Character HP default changed from 0→10 at model level instead of only via `apply_genre_defaults`. Simpler fix, correctly addresses AC "Default character HP is non-zero". Trade-off: genre-specific HP from `class_hp_bases` bypassed for default characters (gets 10 instead of class-specific value like 8 for Wanderer). Acceptable because character builder overrides this during proper creation.
- **ACCEPTED**: Dialogue regex expanded beyond spec (added `replied`, `shouted`, `muttered`, `grumbled`, `exclaimed`). Broader is better for a rejection filter. TEA tests cover the expanded set.
- **UNDOCUMENTED**: Turn-based stale render discard added in `image_delivery.py` — not in original story scope (bugs 1-6). Useful feature but no AC covers it and no dedicated test exists.
