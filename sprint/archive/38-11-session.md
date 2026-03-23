---
story_id: "38-11"
jira_key: ""
epic: "38"
workflow: "trivial"
---
# Story 38-11: Flux dual encoder prompt split — CLIP style, T5 content

## Story Details
- **ID:** 38-11
- **Jira Key:** (no Jira for this project)
- **Workflow:** trivial
- **Stack Parent:** none

## Workflow Tracking
**Workflow:** trivial
**Phase:** finish
**Phase Started:** 2026-03-23T23:21:28Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-23T23:06:43Z | 2026-03-23T23:07:35Z | 52s |
| implement | 2026-03-23T23:07:35Z | 2026-03-23T23:15:18Z | 7m 43s |
| review | 2026-03-23T23:15:18Z | 2026-03-23T23:21:28Z | 6m 10s |
| finish | 2026-03-23T23:21:28Z | - | - |

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->
### Dev (implementation)
- **Improvement** (non-blocking): 6 pre-existing test failures in test_prompt_composer.py and test_flux_worker.py from prior Flux-only architecture migration (story 38-9). Tests asserted old SDXL-era tier restrictions and prompt patterns. Fixed as part of this story.
  Affects `tests/test_prompt_composer.py`, `tests/test_flux_worker.py` (stale assertions updated).
  *Found by Dev during implementation.*

### Reviewer (code review)
- **Improvement** (non-blocking): `_build_clip()` has no token budgeting for the 77-token CLIP-L limit. TACTICAL_SKETCH prefix is ~44 tokens; with a verbose genre `positive_suffix` and mood, CLIP will silently truncate the tail. Degradation is acceptable (tier prefix at start survives, genre style at end gets trimmed) but a future story could add CLIP-aware truncation.
  Affects `sidequest/media/prompt_composer.py` (add optional CLIP token budget to `_build_clip`).
  *Found by Reviewer during code review.*

## Design Deviations

Agents log spec deviations as they happen — not after the fact.
Each entry: what was changed, what the spec said, and why.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->
### Dev (implementation)
- No deviations from spec.

### Reviewer (audit)
- No undocumented deviations found. Dev correctly reported no deviations — the implementation follows the story spec (CLIP style + T5 content split) faithfully.

## Sm Assessment

**Story:** 38-11 — Flux dual encoder prompt split (CLIP style, T5 content)
**Points:** 2 | **Workflow:** trivial | **Epic:** 38 (Render Pipeline Fixes)

**Summary:** Implement prompt splitting for the Flux dual encoder architecture — route style/aesthetic tokens to the CLIP encoder and content/subject tokens to the T5 encoder. This is a 2-point trivial story focused on improving image generation quality by leveraging both encoders correctly.

**Routing:** Handoff to Dev (Ponder Stibbons) for implementation.

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/media/prompt_composer.py` - Added `clip_prompt` field to ComposedPrompt, new `_build_clip()` method for CLIP encoder style keywords
- `sidequest/media/renderer.py` - Pass `clip_prompt` through protocol to worker
- `sidequest/media/workers/flux_worker.py` - Dual encoder routing: `prompt=clip_prompt, prompt_2=t5_prompt` when clip_prompt provided
- `tests/test_prompt_composer.py` - Fixed 2 stale assertions, added 9 dual encoder tests
- `tests/test_flux_worker.py` - Fixed 4 stale assertions, added 4 dual encoder tests

**Tests:** 90/90 passing (GREEN)
**Branch:** feat/38-11-flux-dual-encoder-prompt-split (pushed)

**Handoff:** To Granny Weatherwax (reviewer) for review.

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean | Tests GREEN (90/90 changed files), lint clean, 0 smells | N/A |
| 2 | reviewer-edge-hunter | Skipped | disabled | N/A | Disabled via settings |
| 3 | reviewer-silent-failure-hunter | Skipped | disabled | N/A | Disabled via settings |
| 4 | reviewer-test-analyzer | Skipped | disabled | N/A | Disabled via settings |
| 5 | reviewer-comment-analyzer | Skipped | disabled | N/A | Disabled via settings |
| 6 | reviewer-type-design | Skipped | disabled | N/A | Disabled via settings |
| 7 | reviewer-security | Skipped | disabled | N/A | Disabled via settings |
| 8 | reviewer-simplifier | Skipped | disabled | N/A | Disabled via settings |
| 9 | reviewer-rule-checker | Skipped | disabled | N/A | Disabled via settings |

**All received:** Yes (1 returned clean, 8 disabled via settings)
**Total findings:** 0 confirmed, 0 dismissed, 0 deferred

## Reviewer Assessment

**Verdict:** APPROVED

### Observations

1. [VERIFIED] FluxPipeline API usage is correct — `prompt` → CLIP encoder, `prompt_2` → T5 encoder. Confirmed via HuggingFace diffusers documentation. When `prompt_2` is omitted, `prompt` goes to both encoders (backward compatible). Evidence: `flux_worker.py:145-149` correctly branches on `clip_prompt` truthiness.

2. [VERIFIED] Data flow is complete and unbroken — `PromptComposer._build_clip()` → `ComposedPrompt.clip_prompt` → `SubprocessRenderer.render()` sets `params["clip_prompt"]` (renderer.py:74) → JSON-line protocol → `FluxWorker.render()` reads `params.get("clip_prompt", "")` (flux_worker.py:129) → routes to `pipe_kwargs["prompt"]`. No gaps. Complies with existing protocol pattern.

3. [VERIFIED] Backward compatibility — When `_composer is None` (no visual style), `clip_prompt` is never set in params. Worker's `params.get("clip_prompt", "")` returns `""`, `if clip_prompt:` is falsy, falls to single-prompt mode. Evidence: renderer.py:71 guard `if self._composer is not None and self._visual_style is not None`. Empty string also tested: `test_empty_clip_prompt_uses_single`.

4. [VERIFIED] Style/content split is semantically correct — CLIP gets tier prefix (visual framing) + genre style suffix (artistic medium) + mood (aesthetic tone). T5 gets full content (subject, characters, location, tags + style). This follows Flux dual-encoder best practice: CLIP understands short tag-like aesthetic keywords, T5 understands detailed descriptive content. Evidence: `prompt_composer.py:197-212` builds CLIP; `prompt_composer.py:111-196` builds T5.

5. [MEDIUM] No CLIP token budgeting — `_build_clip()` has no truncation logic. CLIP-L has a hard 77-token limit. TACTICAL_SKETCH prefix is ~34 words (~44 tokens). With a verbose `positive_suffix` (~20-30 tokens) and mood, could approach or exceed 77 tokens. Silent truncation drops the tail. Degradation path is acceptable: tier prefix (at start) survives, genre style (appended later) gets trimmed first. Not blocking — this is how CLIP always works. Future improvement: CLIP-aware truncation in `_build_clip`. At `prompt_composer.py:197-212`.

6. [VERIFIED] Test coverage — 13 new tests cover dual encoder behavior: CLIP prompt presence, style content, mood inclusion, narrative exclusion from CLIP, tier prefix routing, empty fallback to single-prompt, portrait handling, dual/single mode switching, and max_sequence_length preservation. Tests at `tests/test_prompt_composer.py:455-522` and `tests/test_flux_worker.py:741-796`.

7. [VERIFIED] Pre-existing test fixes are correct — 6 stale assertions updated to match current Flux-only architecture. All 6 were verified as failing on develop before this branch (git stash + test). Changes: `"tactical map"` → `"tactical battle map"`, clutter → legibility negatives, non-flux tier exclusion → all-tier inclusion, schnell → dev for tactical, portrait → nonexistent_tier for error test.

### Rule Compliance

**Python lang-review checklist (13 checks):**
- #1 Silent exceptions: No try/except in changed code. PASS.
- #2 Mutable defaults: No mutable defaults. `_build_clip` uses no defaults. PASS.
- #3 Type annotations: `_build_clip` has full annotations (`self, cue: StageCue, style: VisualStyle -> str`). `clip_prompt: str` on ComposedPrompt is typed. PASS.
- #4 Logging: No new logging in changed code. Existing log.warning in renderer.py unchanged. PASS.
- #5 Path handling: No path operations in changed code. PASS.
- #6 Test quality: New tests assert specific values, not truthy. Mock targets are correct (pipe.call_args[1]). No vacuous assertions. PASS.
- #7 Resource leaks: No resource acquisition in changed code. PASS.
- #8 Unsafe deserialization: No deserialization in changed code. PASS.
- #9 Async pitfalls: No async code in changed files (flux_worker is sync subprocess). PASS.
- #10 Import hygiene: No new imports added. PASS.
- #11 Security input validation: No user input handling in changed code. PASS.
- #12 Dependency hygiene: No dependency changes. PASS.
- #13 Fix regressions: Test fixes are assertion-only changes, no new code paths. PASS.

[EDGE] No subagent — reviewed manually: empty clip_prompt fallback tested, None clip_prompt (missing key) defaults to "" via `params.get("clip_prompt", "")`.
[SILENT] No subagent — reviewed manually: no error paths in changed code; `_build_clip` is pure string concatenation with no failure modes.
[TEST] No subagent — reviewed manually: 13 new tests, no vacuous assertions, correct mock targeting.
[DOC] No subagent — reviewed manually: `_build_clip` docstring explains CLIP vs T5 role. Comment in flux_worker.py explains dual encoder routing.
[TYPE] No subagent — reviewed manually: `clip_prompt: str` is correct (not Optional — empty string is the no-data sentinel, matching worker's truthiness check).
[SEC] No subagent — reviewed manually: no user input handling, no injection vectors, no auth boundaries in changed code.
[SIMPLE] No subagent — reviewed manually: implementation is minimal — one new method, one new field, one conditional branch. No over-engineering.
[RULE] No subagent — reviewed manually: all 13 Python checklist rules pass (see Rule Compliance above).

### Devil's Advocate

What if this code is broken? Let me argue the case.

**CLIP token overflow is real.** The TACTICAL_SKETCH tier prefix is 34 words. A verbose genre pack like `low_fantasy` has `"oil painting, dramatic lighting, muted earth tones, detailed"` — 8 more words. With mood, we're at ~50 words, ~65 tokens. That's within 77, but barely. A genre pack with a longer suffix (say, "hand-painted watercolor illustration in the style of classical Japanese woodblock prints with bold outlines and limited color palette") would absolutely overflow. The tail gets silently truncated — the CLIP encoder never sees it. Is this a problem? The tier prefix is at the front and survives. Genre style at the end is expendable for TACTICAL_SKETCH (which should be crunchy, not decorated). For PORTRAIT with its shorter prefix (3 words), there's ample room. So the degradation path is actually correct by accident — long prefixes that need precision survive, short prefixes leave room for style.

**What if someone passes clip_prompt with no positive_prompt?** The `_compose_prompt` method checks `params.get("positive_prompt")` — if it's empty/missing, it falls back to building from raw StageCue fields. Then `clip_prompt` is non-empty but `prompt` (T5 content) is built from raw fields without style. This is an unlikely path (SubprocessRenderer always sets both), but if a direct caller sends `{"clip_prompt": "style", "tier": "text_overlay", "subject": "hello"}`, the T5 prompt would be "text reading hello" and CLIP would get "style". That's... actually fine. Not a bug.

**What about the `pipe_kwargs` dict typing?** It's typed as `dict` (bare), not `dict[str, Any]`. This is a minor style issue but doesn't affect correctness since the kwargs are all correctly typed values being passed to an external API.

**Could the dual encoder make images worse?** If CLIP sees only style keywords and T5 sees the full prompt, the two encoders might pull in different directions — CLIP says "oil painting" while T5 says "detailed photograph of a warrior." But the `_build_clip` method only includes the same style tokens that are already in the full prompt (positive_suffix + tier_prefix + mood), so there's no contradiction. The split is additive, not adversarial.

None of these arguments uncover a blocking issue. The CLIP token budget is a genuine observation but the degradation is acceptable and the user confirmed this approach is fine for tactical maps.

**Data flow traced:** StageCue → PromptComposer.compose() → ComposedPrompt{positive_prompt, clip_prompt} → SubprocessRenderer.render() → params dict → JSON protocol → FluxWorker.render() → pipe_kwargs{prompt=clip, prompt_2=t5} → FluxPipeline.__call__() → CLIP encoder + T5 encoder. Safe — no user input in this path, all data originates from StageCue (system-generated).

**Pattern observed:** Clean extension of existing PromptComposer — new method follows same style as `_build_positive` and `_build_negative`. Worker uses kwargs dict pattern for conditional parameters, which is cleaner than the previous positional pattern.

**Error handling:** No new error paths. `_build_clip` is pure string joining — cannot fail. Worker's `params.get("clip_prompt", "")` safely handles missing key.

**Wiring:** SubprocessRenderer correctly passes `clip_prompt` through the JSON-line protocol. Worker receives and routes it. End-to-end tested by existing integration (SubprocessRenderer → MediaWorker → FluxWorker).

**Handoff:** To Captain Carrot (SM) for finish-story.