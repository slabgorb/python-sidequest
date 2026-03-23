---
story_id: "38-8"
epic: "38"
workflow: "tdd"
---
# Story 38-8: Scene interpreter must distill visual descriptions, not pass narrative text as render prompts

## Story Details
- **ID:** 38-8
- **Epic:** 38 (Render Pipeline Fixes)
- **Workflow:** tdd
- **Type:** bug
- **Priority:** P1
- **Points:** 3
- **Repos:** sidequest
- **Stack Parent:** none

## Workflow Tracking
**Workflow:** tdd
**Phase:** spec-check
**Phase Started:** 2026-03-23T17:12:45Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-23T13:15:00Z | 2026-03-23T16:00:00Z | ~2h45m |
| red | 2026-03-23T16:00:00Z | 2026-03-23T16:55:00Z | ~55m |
| green | 2026-03-23T16:55:00Z | 2026-03-23T17:12:45Z | 17m 45s |
| spec-check | 2026-03-23T17:12:45Z | - | - |

## Story Summary

The narrator writes prose: *"The ancient door groaned open, revealing a vast cavern where stalactites dripped amber light onto the stone floor. 'We shouldn't be here,' whispered Kael."* The SceneInterpreter extracts a subject from this, but the extraction is still too literary — dialogue fragments, emotional language, and abstract concepts leak into the Flux prompt. Flux renders what it reads literally: it tries to paint "shouldn't be here" as visual content, producing confused images.

**The fix:** Distill narrative prose into purely visual descriptions before they reach PromptComposer. The subject should be "vast cavern, stalactites, amber light, stone floor" — what a painter would see, stripped of everything a painter wouldn't.

This is the highest-priority remaining render pipeline fix (P1). It addresses the root cause that made renders feel "off" during the 2026-03-22 playtest.

## Key Changes

### Files to Modify
| File | Change |
|------|--------|
| `sidequest/scene_interpreter.py` | Strengthen regex subject extraction to strip dialogue, emotions, abstractions |
| `sidequest/media/subject_extractor.py` | Make LLM distillation the primary path, not optional; tighten prompt for visual-only output |
| `sidequest/media/prompt_composer.py` | Validate that composed prompts contain no dialogue or emotional language |

### Target Pipeline
```
Narrator prose (3-8 sentences, literary, includes dialogue)
    |
    v
SceneInterpreter._extract_*_subject() — regex cleanup (improved)
    | -- _strip_mechanics() — existing
    | -- _strip_dialogue() — NEW: remove all quoted speech
    | -- _strip_abstractions() — NEW: remove emotional/abstract language
    | -- _extract_visual_nouns() — NEW: keep only concrete visual nouns + adjectives
    |
    v
SubjectExtractor — LLM distillation (promoted to default when available)
    | -- Enhanced prompt: visual nouns only, max 100 chars, no verbs/emotions
    |
    v
StageCue.subject — clean visual description
```

## Acceptance Criteria

1. **Dialogue stripped from subjects:** Given narrator text containing quoted speech and dialogue attribution verbs (whispered, said, muttered), the extracted subject contains none of these.

2. **Emotional/abstract language filtered:** Given narrator text containing "a sense of dread filled the cavern" or "the darkness seemed alive," the extracted subject contains only concrete visual elements.

3. **Visual nouns preserved:** Given narrator text "A vast cavern where stalactites dripped amber light onto the stone floor," the extracted subject retains "vast cavern, stalactites, amber light, stone floor."

4. **SubjectExtractor is default when available:** When SubjectExtractor is initialized (LLM available), `SceneInterpreter.interpret()` always attempts LLM distillation before falling back to regex.

5. **Regex fallback produces clean output:** When SubjectExtractor is unavailable or times out, the regex-only path still strips dialogue and emotional language. The result is less refined but never contains raw prose.

6. **100-char target for distilled subjects:** SubjectExtractor's prompt enforces a maximum of 100 characters for the distilled visual description. Regex fallback truncates to 350 chars (existing behavior, acceptable as fallback).

7. **Diverse narrator styles handled:** Test suite includes at least 5 narrator output samples covering: pure action, dialogue-heavy, atmospheric/mood, combat description, and mixed narration. All produce clean visual subjects.

## Scope Boundaries

**In scope:**
- Dialogue stripping in regex extraction (remove all `"..."` and `'...'` quoted speech)
- Abstract/emotional language filtering (remove words like "whispered," "felt," "seemed," "darkness of the soul")
- Visual noun/adjective extraction (keep concrete, paintable terms)
- SubjectExtractor promotion to default path (when LLM is available)
- SubjectExtractor prompt tightening (100 char max, visual nouns only)
- Test suite with diverse narrator outputs verifying clean distillation

**Out of scope:**
- New render tiers or tier routing changes
- Beat filter adjustments (done in 38-2)
- Genre art style changes (done in 38-1, 38-5)
- Image timing changes (done in 38-4)

## Delivery Findings

No upstream findings at setup phase.

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

### Architect (design)
- **Question** (non-blocking): Story context lists `prompt_composer.py` as a file to modify for validation, but "What NOT to Touch" says don't touch PromptComposer token budget logic. Subject quality is better enforced upstream at creation time. Recommend skipping PromptComposer changes. *Found by Architect during design.*
- **Question** (non-blocking): Need to verify whether SubjectExtractor is already wired as default in the orchestrator for AC4 ("SubjectExtractor is default when available"). If not, that's a one-line wiring change. *Found by Architect during design.*

### Dev (implementation)
- No upstream findings during implementation.

## Architect Assessment

**Decision:** Layer three new regex pre-filters (`_strip_dialogue`, `_strip_abstractions`, `_extract_visual_nouns`) into existing module-level helpers in `scene_interpreter.py`, chain them via `_distill_visual()` wrapper. Tighten SubjectExtractor prompt with examples and comma-separated noun phrase format. No new files or classes.

**Rationale:** Both SceneInterpreter and SubjectExtractor already exist and work. The problem is filter permissiveness, not architecture. New abstractions would be over-engineering for what amounts to regex additions and a prompt edit.

**Alternatives Considered:**
- Separate VisualDistiller class: rejected — unnecessary abstraction for three regex subs
- NLP-based extraction (spaCy/nltk): rejected — heavy dependency, LLM path already handles semantics
- Post-validation in PromptComposer: rejected — validation belongs at subject creation, not prompt assembly

**Implementation Guidance:**
- Add `_DIALOGUE_PATTERN`, `_ABSTRACTION_PATTERN` as compiled regex at module level (follows `_LOCATION_PATTERNS` convention)
- Add `_strip_dialogue()`, `_strip_abstractions()`, `_extract_visual_nouns()` as module-level helpers
- Add `_distill_visual()` that chains: mechanics -> dialogue -> abstractions -> cleanup
- Replace `_strip_mechanics()` calls with `_distill_visual()` in all `_extract_*_subject()` functions
- Tighten SubjectExtractor prompt: add examples, comma-separated format, reinforce 100-char max
- Two files modified: `scene_interpreter.py`, `media/subject_extractor.py`

**Handoff:** To RED phase (TEA writes failing tests)

## TEA Assessment

**Tests Required:** Yes
**Reason:** P1 bug fix with 7 ACs requiring behavioral verification

**Test Files:**
- `tests/test_visual_distillation.py` - 53 tests (20 failing, 33 passing) covering all 7 ACs

**Tests Written:** 53 tests covering 7 ACs
**Status:** RED (20 failing - ready for Dev)

**Failure Categories:**
- 6 ImportError: `_strip_dialogue`, `_strip_abstractions`, `_extract_visual_nouns` don't exist
- 5 dialogue/emotion leakage: regex doesn't strip dialogue or abstractions from subjects
- 4 missing visual content: narratives without existing patterns produce no cues
- 3 diverse narrator style failures: pure action and purple prose don't get clean subjects
- 2 fallback quality: regex path passes through raw prose with emotions

**Handoff:** To Dev for implementation

## Design Deviations

None at setup phase.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

### Dev (implementation)
- **SubjectExtractor prompt not modified**
  - Spec source: context-story-38-8.md, Target Pipeline
  - Spec text: "Enhanced prompt: visual nouns only, max 100 chars, no verbs/emotions"
  - Implementation: SubjectExtractor prompt already contained "<=100 chars", "ONLY describe what a painter would SEE", "NO emotions, motivations, plot, metaphors", and 100-char truncation logic. No changes needed.
  - Rationale: Existing prompt and truncation already satisfy AC6. Adding redundant prompt text would be scope creep.
  - Severity: minor
  - Forward impact: none — prompt was already compliant
- **prompt_composer.py not modified**
  - Spec source: context-story-38-8.md, Key Files to Modify
  - Spec text: "Validate that composed prompts contain no dialogue or emotional language"
  - Implementation: Validation enforced upstream in _distill_visual() at subject creation time, not at prompt assembly
  - Rationale: Architect assessment recommended skipping PromptComposer changes; upstream enforcement is cleaner
  - Severity: minor
  - Forward impact: none — subjects are already clean before reaching PromptComposer
- **Added fallback SCENE_ILLUSTRATION rule**
  - Spec source: context-story-38-8.md, Target Pipeline
  - Spec text: Pipeline shows only existing rules with improved filtering
  - Implementation: Added fallback rule that emits SCENE_ILLUSTRATION when no existing pattern matches but distilled visual content exists (>10 chars)
  - Rationale: Pure action narratives (e.g. "Aldric rolls behind the pillar...") match no existing rules but contain rich visual content. Without fallback, these produce zero render cues.
  - Severity: minor
  - Forward impact: minor — more narratives will now produce render cues, which is desirable behavior

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/scene_interpreter.py` - Added _strip_dialogue, _strip_abstractions, _extract_visual_nouns, _distill_visual; wired into all extraction functions; added fallback rule; fixed location truncation

**Tests:** 53/53 passing (GREEN)
**Branch:** feat/38-8-scene-interpreter-distill (pushed)

**Handoff:** To next phase (review)

## TEA Verify Assessment

**All 53 distillation tests:** PASS (GREEN confirmed)
**Existing scene interpreter tests (112):** PASS (no regressions)
**Existing scene interpreter LLM tests (18):** PASS (1 pre-existing flaky test under xdist, passes in isolation)
**Render pipeline tests:** 13 failures, all pre-existing (identical count before and after Dev's changes)

**Simplify Report:**
- Reuse: Punctuation cleanup pattern duplicated between `_strip_dialogue` and `_strip_abstractions` — minor, acceptable since the functions may diverge
- Quality: Implementation follows existing module-level helper patterns correctly
- Efficiency: No over-engineering detected; `_distill_visual` chain is minimal

**Regression Detection:** Zero regressions. Dev's changes are isolated to `scene_interpreter.py` only.

**Verdict:** PASS — ready for Reviewer

**Handoff:** To review phase