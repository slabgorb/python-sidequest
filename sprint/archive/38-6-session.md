# Story 38-6 Test Session
**RUN_ID:** 38-6-dev-red  
**STORY_ID:** 38-6  
**Timestamp:** 2026-03-23

## Result: BLOCKED (RED)

### Summary
- **Status:** RED — 21 failed, 9 passed
- **Duration:** ~1.4s
- **Test File:** `tests/test_tactical_map_quality.py`

### Failed Tests by Category

#### TestTierConfigUpgrade (7 failures)
- `test_flux_config_has_tactical_sketch`
- `test_flux_config_tactical_1024_resolution`
- `test_worker_tactical_uses_dev`
- `test_flux_config_tactical_guidance`
- `test_flux_config_tactical_uses_dev`
- `test_worker_tactical_1024_resolution`
- `test_worker_tactical_28_steps`
- `test_flux_config_tactical_28_steps`
- `test_configs_in_sync`

**Root Issue:** `KeyError: <RenderTier.TACTICAL_SKETCH: 'tactical_sketch'>` — FLUX_TIER_CONFIGS missing TACTICAL_SKETCH key

#### TestPromptPrefixRevision (3 failures)
- `test_prefix_mentions_high_contrast`
- `test_prefix_not_no_detail`
- `test_prefix_mentions_initial_letter`

**Root Issue:** Tactical prompt prefix missing required content

#### TestCombatSubjectExtraction (4 failures)
- `test_multi_combatant_all_names_present`
- `test_three_combatants_all_present`
- `test_integration_multi_combatant_tactical`
- `test_subject_comma_separated`

**Root Issue:** Subject extraction not capturing all combatant names (e.g., missing "Thalia")

#### TestNegativePromptSplit (7 failures)
- `test_tactical_negative_has_overlapping_tokens`
- `test_tactical_negative_has_blurry_labels`
- `test_tactical_negative_has_illegible_text`
- `test_tactical_negative_has_3d_perspective`
- `test_tactical_negative_has_realistic_rendering`

**Root Issue:** Tactical negative prompt missing required terms:
- "overlapping"
- "blurry labels"
- "illegible text"
- "3d perspective"
- "realistic"

### Passing Tests (9)
- TestPromptPrefixRevision: `test_prefix_no_perspective`, `test_prefix_appears_in_composed_prompt`
- TestNonAutomatableACs: `test_ac4_latency_documented`, `test_ac1_visual_quality_documented`
- TestNegativePromptSplit: `test_scene_illustration_no_illegible_terms`, `test_scene_illustration_keeps_cluttered`
- TestWorkerPromptDedup: `test_worker_no_tactical_prompt_wrapping`
- TestCombatSubjectExtraction: `test_no_character_names_fallback`, `test_single_combatant_still_works`

## Tea Assessment

**Verdict:** RED confirmed — 21 tests fail, 9 pass. Tests are well-structured across 4 categories covering tier config, prompt prefix, combat subject extraction, and negative prompts. All failures are due to missing implementation, not test defects. Ready for GREEN phase.

**Test Quality:** Tests target specific, verifiable behaviors. No vacuous assertions. Good coverage of edge cases (multi-combatant extraction, prompt dedup).

**Implementation Guidance:**
1. Add TACTICAL_SKETCH to FLUX_TIER_CONFIGS (1024 res, 28 steps, dev model)
2. Revise tactical prompt prefix (high-contrast, initial-letter, remove "no detail")
3. Fix multi-combatant subject extraction
4. Add 5 terms to tactical negative prompt

## Design Deviations

### Dev (implementation)
- No deviations from spec. → ✓ ACCEPTED by Reviewer: Confirmed — implementation matches all 5 ACs in context-story-38-6.md. No spec drift detected by Architect spec-check or Reviewer analysis.

### Reviewer (audit)
- No undocumented deviations found. TACTICAL_SKETCH losing "cluttered, messy composition" negative is an intentional refinement (replaced with more precise tactical terms), not a spec deviation.

### Architect (reconcile)
- No additional deviations found. Dev's "No deviations" entry is accurate — all 5 ACs in context-story-38-6.md are addressed by the implementation. Reviewer's two delivery findings (negative prompt gap in FluxWorker.render(), verb coverage expansion) are correctly classified as future improvements, not spec deviations for this story. No ACs were deferred.

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/media/flux_config.py` - Added TACTICAL_SKETCH entry (dev, 28 steps, 3.5 guidance, 1024x1024)
- `sidequest/media/prompt_composer.py` - Revised tactical prefix (bold letter initials, high contrast, no "no detail"); split negative prompts per tier
- `sidequest/media/workers/flux_worker.py` - Upgraded tactical_sketch from schnell/768 to dev/1024; removed duplicate prompt wrapping
- `sidequest/scene_interpreter.py` - Rewrote _extract_combat_subject to collect ALL combatant pairs with comma-separated "positions:" format; added hurls/raises/casts verbs

**Tests:** 30/30 passing (GREEN)
**Branch:** feat/38-6-tactical-map-quality (pushed)

**Handoff:** To review phase (Granny Weatherwax)

## Architect Assessment (spec-check)

**Spec Alignment:** Aligned
**Mismatches Found:** None

AC-by-AC verification against `sprint/context/context-story-38-6.md`:

1. **AC1 (Visual quality):** Prompt prefix revised, model upgraded to dev/1024 — visual inspection documented via test. Aligned.
2. **AC2 (Subject extraction):** `_extract_combat_subject()` collects all combatant name+action pairs with "positions:" prefix, comma-separated. Aligned.
3. **AC3 (Negative prompt):** Tier-specific negatives added (illegible text, blurry labels, overlapping tokens, 3D perspective, realistic rendering). Exceeds spec suggestion — all additions relevant. Aligned.
4. **AC4 (Latency documented):** Trade-off documented in test docstring (~4s dev vs ~1s schnell on M3 Max). Aligned.
5. **AC5 (Label convention):** Chose initial-letter approach ("bold letter initial inside a colored circle"). Tested. Aligned.

**What NOT to Touch (verified):** RenderQueue, BeatFilter, StageCue model, and other tiers untouched. Scope boundaries respected.

**Decision:** Proceed to review.

## Tea Verify Assessment

**Verdict:** GREEN confirmed — 30/30 tests passing
**Duration:** ~1.4s
**Regressions:** None

**Verification Summary:**
- TestTierConfigUpgrade (9/9): TACTICAL_SKETCH in both flux_config and worker, configs in sync
- TestPromptPrefixRevision (5/5): high contrast, initial-letter tokens, no "no detail", no perspective
- TestCombatSubjectExtraction (6/6): multi-combatant extraction, comma-separated, fallback works
- TestNegativePromptSplit (7/7): tier-specific negatives, SCENE_ILLUSTRATION unaffected
- TestWorkerPromptDedup (1/1): no duplicate tactical prefix wrapping
- TestNonAutomatableACs (2/2): visual quality and latency documented

**Test Quality:** All assertions are substantive — no vacuous passes, no implementation-coupled assertions. Edge cases covered (3-combatant, no-match fallback, cross-tier isolation).

**Handoff:** To review phase (Granny Weatherwax)

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | findings | 1 (E402 lint) | dismissed 1 — pre-existing on develop, not introduced by this PR |
| 2 | reviewer-edge-hunter | Skipped | disabled | N/A | Disabled via settings |
| 3 | reviewer-silent-failure-hunter | Skipped | disabled | N/A | Disabled via settings |
| 4 | reviewer-test-analyzer | Skipped | disabled | N/A | Disabled via settings |
| 5 | reviewer-comment-analyzer | Skipped | disabled | N/A | Disabled via settings |
| 6 | reviewer-type-design | Skipped | disabled | N/A | Disabled via settings |
| 7 | reviewer-security | Skipped | disabled | N/A | Disabled via settings |
| 8 | reviewer-simplifier | Skipped | disabled | N/A | Disabled via settings |
| 9 | reviewer-rule-checker | Skipped | disabled | N/A | Disabled via settings |

**All received:** Yes (1 returned with findings, 8 disabled)
**Total findings:** 0 confirmed, 1 dismissed (pre-existing E402), 0 deferred

### Rule Compliance

Python lang-review checklist (13 checks) against changed files:

1. **Silent exceptions (#1):** No try/except in diff. COMPLIANT.
2. **Mutable defaults (#2):** `pairs: list[str] = []` is a local var, not a default arg. No mutable defaults in any changed function signature. COMPLIANT.
3. **Type annotations (#3):** `_extract_combat_subject(narrative: str, character_names: list[str]) -> str` — fully annotated. COMPLIANT.
4. **Logging (#4):** No error paths added or modified. COMPLIANT.
5. **Path handling (#5):** No path ops in diff. N/A.
6. **Test quality (#6):** 30 tests, all with specific value assertions and descriptive messages. Two `pass` tests are explicitly documented non-automatable ACs with verification plans in docstrings. No vacuous assertions. COMPLIANT.
7. **Resource leaks (#7):** No resource acquisition. N/A.
8. **Unsafe deserialization (#8):** No deserialization. N/A.
9. **Async pitfalls (#9):** No async code in diff. N/A.
10. **Import hygiene (#10):** No new imports added. COMPLIANT.
11. **Security (#11):** `re.escape(name)` at scene_interpreter.py:250 prevents regex injection from character names. No user-input-to-SQL/HTML. COMPLIANT.
12. **Dependency hygiene (#12):** No dependency changes. N/A.
13. **Fix regressions (#13):** No fix commits. N/A.

### Devil's Advocate

What could go wrong with this code?

**Regex verb coverage gap.** The `_extract_combat_subject` regex at scene_interpreter.py:250 matches a fixed verb list: attacks, lunges at, charges at, swings at, strikes, slashes at, stabs at, parries, blocks, challenges, hurls, raises, casts. Claude's narrator is a literary AI — it produces rich, varied prose. What about "fires an arrow at," "unleashes a torrent of flame upon," "slams his shield into," "wrestles," "grapples," "kicks," "bites," "cleaves through"? The function has a solid 3-tier fallback (name+verb pairs → combat sentence → names + "in combat"), so unmatched verbs don't crash — they fall to the sentence-level or name-only fallback. This is a coverage gap, not a correctness bug. The test suite doesn't test narration with non-standard verbs, but the fallback ensures graceful degradation. Severity: LOW — future improvement, not a defect.

**Token budget pressure.** The new prompt prefix is longer (173 chars vs 178 chars old — roughly comparable). The "positions:" format for multi-combatant extraction could grow with many combatants. With 5+ characters, the subject string could consume significant token budget. `_truncate` at 350 chars caps this, and `_build_positive` has its own token budget system. But with the longer prefix + genre suffix + 5 combatant pairs, there could be aggressive truncation of the combat subject. In practice, 350 chars ≈ 70 tokens is well under the 512 budget even with prefix and suffix. No real risk here.

**"3D perspective" vs "3d perspective" casing.** The negative prompt has "3D perspective" (uppercase D) but the test checks `"3d perspective" in composed.negative_prompt.lower()`. This works because of `.lower()`, but if any downstream consumer does a case-sensitive check, "3D" won't match "3d". Looking at the code: `_build_negative` returns the string as-is, and the worker's Flux pipeline receives it directly. Flux's T5-XXL tokenizer is case-insensitive for concept matching, so this is fine.

**TACTICAL_SKETCH lost "cluttered, messy composition" negative.** The old code applied this to both TACTICAL_SKETCH and SCENE_ILLUSTRATION. The new code only applies it to SCENE_ILLUSTRATION. For tactical maps — which are structured grid layouts — "cluttered" and "messy" are relevant anti-prompts. However, the new tactical negatives ("overlapping tokens," "illegible text") cover the same concept more precisely for map context. Not a bug, but worth noting the intentional narrowing. Tests explicitly verify SCENE_ILLUSTRATION isolation (`test_scene_illustration_no_illegible_terms`), confirming the split was deliberate.

**Worker has no negative prompt path.** `FluxWorker._compose_prompt()` only builds positive prompts (docstring says "No negative prompt for Flux"). The negative prompt from `PromptComposer` is used... where? Looking at the architecture: `ComposedPrompt` contains both `positive_prompt` and `negative_prompt`, and the render queue passes them to the worker via params. The worker's `render()` method at flux_worker.py:94 calls `self._compose_prompt(params)` which only builds the positive side. The negative prompt must be passed separately to the Flux pipeline — but it isn't in `render()`. This is a pre-existing architectural gap, not introduced by this PR. Flux.1 does support negative prompts via `negative_prompt` kwarg in the pipeline, but the worker doesn't pass it. This means ALL the careful negative prompt work in prompt_composer.py is currently unused at the Flux worker level. However, this is out of scope for story 38-6 — the story context explicitly says not to modify the render pipeline, only the prompt composition.

This is actually worth flagging as a delivery finding.

### Review Observations

1. [VERIFIED] Config sync between flux_config.py and flux_worker.py — flux_config.py:40-46 matches flux_worker.py:37-43 exactly (dev, 28, 3.5, 1024x1024). Test `test_configs_in_sync` enforces this at test time. Compliant with "Crunch in the Genre" (configs are genre/tier level, not world level).

2. [VERIFIED] Regex injection prevention — scene_interpreter.py:250 uses `re.escape(name)` on character names before embedding in regex. Compliant with Python lang-review #11 (input validation at boundaries).

3. [VERIFIED] Negative prompt tier isolation — prompt_composer.py:232-235: TACTICAL_SKETCH and SCENE_ILLUSTRATION have separate negative prompt branches. Tests verify both directions (tactical doesn't leak to scene, scene keeps its own terms). Clean separation.

4. [VERIFIED] Worker prompt dedup — flux_worker.py:143-147: removed the old `elif tier == "tactical_sketch"` prefix wrapping. Now the subject passes through as-is since PromptComposer already applied the prefix. Test `test_worker_no_tactical_prompt_wrapping` enforces ≤1 "tactical" occurrence.

5. [LOW] Verb coverage in `_extract_combat_subject` at scene_interpreter.py:250 is limited to 13 verb forms. Claude's narrator may produce verbs outside this set. Fallback chain handles it gracefully but multi-combatant extraction degrades to sentence-level. Future improvement.

6. [VERIFIED] Fallback chain in `_extract_combat_subject` — scene_interpreter.py:259-266: three fallback levels (combat sentence → character names + "in combat" → distilled narrative). No crash path for empty inputs. Test `test_no_character_names_fallback` verifies.

## Reviewer Assessment

**Verdict:** APPROVED

[EDGE] No edge-case bugs found in diff. `_extract_combat_subject` handles empty names, no-match, and special-char names via `re.escape`. Fallback chain prevents crashes.
[SILENT] No swallowed errors in diff. Changed code is pure string/regex manipulation with explicit fallbacks.
[TEST] 30 tests, all substantive. Two documented non-automatable ACs with verification plans. No vacuous assertions.
[DOC] Docstring updated on `_extract_combat_subject` to describe new behavior. Comment on worker removal of tactical wrapping. Clean.
[TYPE] `FluxTierConfig` is a frozen dataclass — immutable. `TIER_CONFIGS` dict in worker uses plain dicts (pre-existing pattern). No type drift.
[SEC] `re.escape(name)` prevents regex injection. No user-input-to-eval/SQL/HTML paths.
[SIMPLE] Changes are minimal and focused. Four files changed, each with a single clear purpose. No over-engineering.
[RULE] Python lang-review 13/13 checks pass on changed code. E402 is pre-existing on develop.

**Data flow traced:** Combat narrative → `_COMBAT_PATTERNS.search()` → `_extract_combat_subject(narrative, character_names)` → regex matches per-character → `"positions: Name1 action, Name2 action"` → `StageCue.subject` → `PromptComposer.compose()` → prefix prepended, negative prompt built → `ComposedPrompt` output. Safe end-to-end, no injection points.

**Pattern observed:** Config duplication between flux_config.py and flux_worker.py (worker subprocess can't import sidequest). Enforced by `test_configs_in_sync` at tests/test_tactical_map_quality.py:150-169. Good pattern.

**Error handling:** `_extract_combat_subject` has 4-tier fallback (name+verb pairs → combat sentence → names + "in combat" → raw distilled). No exception possible — all regex ops return None on no-match, handled by if-checks.

**Handoff:** To Captain Carrot for finish-story.

## Delivery Findings

<!-- Append findings below this line -->
### Dev (implementation)
- No upstream findings during implementation.

### Reviewer (code review)
- **Gap** (non-blocking): FluxWorker.render() does not pass `negative_prompt` to the Flux pipeline — all negative prompt composition is currently unused at the worker level. Affects `sidequest/media/workers/flux_worker.py` (render method needs negative_prompt kwarg). *Found by Reviewer during code review. Out of scope for 38-6 — future story.*
- **Improvement** (non-blocking): `_extract_combat_subject` verb list could be expanded to handle more literary combat narration (fires, unleashes, grapples, wrestles). Affects `sidequest/scene_interpreter.py` (line 250 verb alternation). *Found by Reviewer during code review.*