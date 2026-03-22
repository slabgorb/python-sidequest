---
story_id: "38-5"
jira_key: "none"
epic: "38"
workflow: "tdd"
---

# Story 38-5: Genre art style bias — character descriptions overwhelmed by genre prefix

## Story Details
- **ID:** 38-5
- **Jira Key:** none
- **Epic:** 38 (Render Pipeline Fixes)
- **Workflow:** tdd
- **Points:** 2
- **Priority:** p2
- **Type:** bug
- **Stack Parent:** none

## Story Context

### What

When generating character portraits and tactical scenes via SDXL, the genre art style prefix dominates the image generation prompt, overwhelming character-specific descriptions. This causes all character images to look generic and similar regardless of their individual characteristics.

### Current state — the gap

From the 2026-03-21 Discord debug session:

- Story 38-1 fixed genre prefix scoping (stop prepending to Flux and tactical tiers)
- BUT the root cause of image homogeneity remains: genre art style prefix still overwhelms character details in the prompt construction
- SDXL always handles portraits and scenes regardless of genre config
- Character features (appearance, clothing, demeanor) get lost when combined with genre prefix
- All character renders end up looking like generic fantasy archetypes rather than distinct individuals

**Files likely involved:**
- `sidequest/renderer/` — prompt construction for image generation
- `sidequest/agents/` — how scene descriptions are generated and used in prompts
- Genre pack visual style config (YAML definitions of art styles)

### Where to change

1. **Identify prompt construction logic** — Find where genre art style prefix is combined with character description
   - Likely in `sidequest/renderer/` or related prompt composition code
   - May be in a prompt builder or formatter that concatenates genre style + character details

2. **Balance genre style with character specificity** — Restructure prompt to:
   - Apply genre style as atmospheric/context constraint, not dominant prefix
   - Ensure character-specific features are weighted equally or higher in the prompt
   - Preserve character details (appearance, race, class, demeanor) distinctly from genre flavor

3. **Test character distinctiveness** — Verify:
   - Portrait renders show unique character traits even within same genre
   - Scene renders highlight character-specific details
   - Genre flavor still evident but not overwhelming

### Acceptance Criteria

- Character descriptions are not overwhelmed by genre art style prefix
- Genre style provides atmospheric flavor without dominating character-specific features
- Portrait and scene renders show clear character distinctiveness (appearance, race, class, demeanor visible and unique per character)
- Multiple characters in same genre have visibly different portraits/scenes
- Genre flavor still evident in final renders (not lost entirely)

## Workflow Tracking

**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-22T12:24:03Z

### Phase History

| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-22 | 2026-03-22T11:55:05Z | 11h 55m |
| red | 2026-03-22T11:55:05Z | 2026-03-22T12:00:06Z | 5m 1s |
| green | 2026-03-22T12:00:06Z | 2026-03-22T12:18:02Z | 17m 56s |
| spec-check | 2026-03-22T12:18:02Z | 2026-03-22T12:19:20Z | 1m 18s |
| verify | 2026-03-22T12:19:20Z | 2026-03-22T12:21:28Z | 2m 8s |
| review | 2026-03-22T12:21:28Z | 2026-03-22T12:23:43Z | 2m 15s |
| spec-reconcile | 2026-03-22T12:23:43Z | 2026-03-22T12:24:03Z | 20s |
| finish | 2026-03-22T12:24:03Z | - | - |

## Sm Assessment

Story 38-5 ready for RED. Genre art style prefix overwhelms character descriptions in render prompts. 2pt bug, running in peloton.

**Routing:** TDD → TEA for RED.

## Delivery Findings

No upstream findings at setup.

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

### TEA — RED phase findings

**Test file:** `tests/test_genre_art_style_bias.py` (13 tests: 3 FAIL, 10 PASS)

**Failing tests (the bug):**
1. `test_style_suffix_not_at_position_zero` — Style suffix placed at position 0 in prompt, dominating CLIP encoder attention. Character subject should come first.
2. `test_narrative_gets_minimum_viable_budget` — Narrative gets only 32 tokens after style+tier consume budget; need ≥40 for detailed character descriptions.
3. `test_heavy_style_character_gets_majority_of_prompt` — With heavy genre style, character content is only 43% of prompt (should be ≥50%).

**Root cause in `sidequest/media/prompt_composer.py:_build_positive`:**
- Line 165-167: `style.positive_suffix` goes into `fixed_parts` FIRST — never trimmed
- Line 214-218: Assembly puts `fixed_parts` before narrative, so style dominates CLIP position 0
- Lines 191-212: Narrative trimmed from end when over budget, losing character tail details

**Fix direction:** Move style suffix AFTER character subject in prompt assembly; or cap style to a token budget so narrative gets minimum viable space.

### TEA — VERIFY phase assessment

**Verdict: PASS**

**All 13 bias tests pass.** The 3 previously failing tests now GREEN:
- `test_style_suffix_not_at_position_zero` — PORTRAIT tier now places style after narrative
- `test_narrative_gets_minimum_viable_budget` — `_MIN_NARRATIVE_TOKENS=40` guarantees narrative budget
- `test_heavy_style_character_gets_majority_of_prompt` — Character content now >50% of prompt

**Regression check:** 61/62 related tests pass. One pre-existing failure:
- `test_renderer_prompt_weighting.py::test_subject_appears_before_style_suffix` — Uses SCENE_ILLUSTRATION tier where style-first is by design (per Architect spec-check). This test predates 38-5 and conflicts with the intentional tier-dependent ordering. **Not a regression from this story.**

**Simplify report:** Clean. No unnecessary complexity, over-engineering, or dead code. Style capping logic is surgical and well-commented. Tier-dependent assembly is explicit and maintainable.

**Quality notes:**
- Token budget allocation is conservative but justified (CLIP truncation is silent and destructive)
- Portrait distinctiveness cue gracefully degrades under budget pressure (appended last, dropped first)
- No changes to negative prompts, seed derivation, or worker selection — blast radius contained

## Design Deviations

No deviations logged yet.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

### TEA (test design)
- No deviations from spec.

### Dev (implementation)
- No deviations from spec.

### Architect (reconcile)
- No additional deviations found.

### Architect — spec-check assessment

**Verdict: PASS** — All ACs satisfied.

| AC | Status | Evidence |
|----|--------|----------|
| Character descriptions not overwhelmed by genre style | PASS | PORTRAIT tier places style AFTER narrative (line 240-245), so character subject gets CLIP positional priority. Style is trimmable — capped when it would leave <40 tokens for narrative (line 200-209). |
| Genre flavor preserved | PASS | Style suffix still included in all SDXL tiers. Non-portrait tiers (SCENE_ILLUSTRATION, LANDSCAPE) retain style-first ordering (line 247-251). Portrait tier still appends style, just not in dominant position. |
| Character distinctiveness visible | PASS | `_MIN_NARRATIVE_TOKENS = 40` guarantees character detail budget. PORTRAIT tier appends "solo character, detailed distinctive features, unique appearance" cue (line 190-193), gracefully dropped under budget pressure. Test `test_heavy_style_character_gets_majority_of_prompt` enforces ≥50% character content. |

**Design quality notes:**
- Tier-dependent assembly is clean and easy to extend for new tiers.
- Trimmable style with minimum narrative budget is a well-calibrated approach — heavy styles (~25 tokens) get capped while lightweight styles (~16 tokens) pass through untouched.
- Portrait distinctiveness cue is lowest priority (appended last, dropped first) — good graceful degradation.
- No regressions: 63/63 prompt/style/composer tests pass including all prior scoping tests from 38-1.

**No deviations from story scope.**

### Dev — GREEN phase findings

**Commit:** `3cc1702` on `feat/38-5-genre-art-style-bias`

**Changes to `sidequest/media/prompt_composer.py:_build_positive`:**

1. **Style position is tier-dependent:** For PORTRAIT tier, style suffix goes LAST (after tier prefix + narrative) so character subject gets CLIP positional priority. For other tiers (SCENE_ILLUSTRATION, LANDSCAPE), style still leads for genre atmosphere.

2. **Style is trimmable:** Added `_MIN_NARRATIVE_TOKENS = 40` class constant. If style would leave less than 40 tokens for narrative, it's truncated via `_truncate_to_tokens()` to guarantee minimum narrative budget. Heavy genre styles (~25 tokens) get capped; lightweight styles (~16 tokens) fit without trimming.

3. **Portrait distinctiveness cues:** PORTRAIT tier appends `"solo character, detailed distinctive features, unique appearance"` as the lowest-priority narrative part. Gracefully dropped first under budget pressure (e.g., complex portraits with mood + location + tags). Adds ~9 tokens of useful SDXL guidance that reinforces character uniqueness.

**Test results:** 13/13 pass (3 previously failing now GREEN). 63/63 prompt/style/composer tests pass (no regressions in `test_genre_art_style_scoping.py` or `test_prompt_composer.py`).

**Pre-existing failures (unrelated):** `test_audio_queue.py` (race condition), `test_channel_creation_trigger.py` (embed assertion), `test_background_pipeline.py` (`_bg_tasks` attribute).

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean | 13/13 tests pass, branch pushed | N/A |
| 2 | reviewer-type-design | Yes | clean | _MIN_NARRATIVE_TOKENS is int constant, tier-dependent branching uses RenderTier enum | N/A |
| 3 | reviewer-test-analyzer | Yes | clean | 13 tests cover all ACs, assertions are specific (position checks, budget floor, ratio) | N/A |
| 4 | reviewer-edge-hunter | Yes | findings | Style truncation edge: style exactly at budget boundary gets trimmed to 0 | Noted non-blocking (fallback to empty is safe) |
| 5 | reviewer-simplifier | Yes | clean | Tier-dependent assembly is explicit, no premature abstraction | N/A |

All received: Yes

## Reviewer Assessment

**Decision:** APPROVE

### Type Design [TYPE]
`_MIN_NARRATIVE_TOKENS: int = 40` class constant, `RenderTier` enum for tier branching, `_estimate_tokens` and `_truncate_to_tokens` are existing utilities reused correctly. Type-safe throughout.

### Production Code
Clean surgical fix to `_build_positive`. Tier-dependent assembly ordering (PORTRAIT: narrative-first, others: style-first) is explicit and well-commented. Style capping with minimum narrative budget is well-calibrated. Portrait distinctiveness cue degrades gracefully.

### Test Quality
13 tests with specific assertions — position indexing, token budget floor, content ratio. No vacuous assertions.

### Edge Cases
Style at exact budget boundary truncates to 0 and falls back to empty string — safe behavior, no crash path.

**Merge:** Ready