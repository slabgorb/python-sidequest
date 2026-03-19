---
story_id: "19-14"
jira_key: "none"
epic: "epic-19"
workflow: "tdd"
---
# Story 19-14: LLM-based subject extraction for render pipeline

## Story Details
- **ID:** 19-14
- **Jira Key:** none
- **Epic:** epic-19 (Integration Wiring Catch-Up)
- **Workflow:** tdd
- **Points:** 3
- **Priority:** P2
- **Status:** in-progress
- **Stack Parent:** none

## Story Context

**Problem:** The render pipeline currently uses rules-based pattern matching (regex) in `scene_interpreter.py` to extract visual subjects from narrator text. These patterns are brittle — they miss edge cases and can't understand intent well. For example:

- Dialogue-only narration fails to detect visual elements
- Combat descriptions without explicit keywords are missed
- Character descriptions that don't match predefined portrait patterns are ignored
- Complex scenes with multiple visual elements can only extract one subject per rule

This causes mismatched images: the narrator says "a wizard casts a spell" but the render pipeline has already decided to render a LANDSCAPE instead of catching the MAGIC content.

**Solution:** Replace or augment the rule-based subject extraction with LLM-based extraction. The LLM has natural language understanding and can:

1. Identify what the "main visual subject" is from narrative text
2. Tag implicit action/emotion (e.g., "tense combat" from subtle cues)
3. Suggest render tier based on narrative intent
4. Extract concise, image-optimized prompts that match what the narrator intended

**Flow:**
- Narrator generates text
- Text is sent to render pipeline
- SceneInterpreter now calls an LLM extraction function (alongside or instead of rules)
- LLM returns a structured response: `{ "subject", "tags", "tier", "mood" }`
- StageCue is populated with LLM-extracted data
- RenderQueue receives better-aligned visual subjects

## Acceptance Criteria

1. **AC1: Extract visual subject via LLM**
   - Create `SubjectExtractor` class that calls Claude API with narrative text
   - Prompt is genre-agnostic but optimized for image generation (concise, visual, no mechanics)
   - Returns: `{ subject: str, tags: list[str], tier: RenderTier, mood: str }`

2. **AC2: Integrate with SceneInterpreter**
   - Add `SubjectExtractor` as optional parameter to `SceneInterpreter.__init__()`
   - In `interpret()` method, call extractor if available (parallel or sequential to rules)
   - If LLM extraction succeeds, prefer it over rule-based extraction for subject/tags/mood
   - Fall back to rules if LLM extraction fails

3. **AC3: Validate LLM outputs**
   - Extracted subject must be ≤ 200 chars (fits CLIP prompt limit with framing)
   - Tags must be from allowed list: `combat`, `magic`, `special_effect`, `character`, `location`, `atmosphere`
   - Tier must be valid RenderTier value
   - Mood must be one of: `ominous`, `tense`, `mystical`, `dramatic`, `melancholic`, `atmospheric`

4. **AC4: Handle failure gracefully**
   - If LLM call times out (>5s), fall back to rules
   - If LLM returns invalid JSON, log error and fall back to rules
   - If LLM refuses (safety filter), return None and use rules
   - No render pipeline disruption on extraction failure

5. **AC5: Full test coverage**
   - Unit tests for `SubjectExtractor` (mocked API calls)
   - Integration tests for SceneInterpreter + extractor
   - Edge cases: empty narrative, pure dialogue, malformed LLM responses
   - Benchmark: extraction latency (should be <500ms per narrative)

## Technical Notes

### Related Components

- **SceneInterpreter** (`sidequest/scene_interpreter.py`): Current rules engine
  - `interpret(narrative, state) -> list[StageCue]`
  - Uses regex patterns for location, combat, portrait, atmosphere, magic
  - Extracts subject via `_extract_*_subject()` helpers

- **StageCue** (`sidequest/renderer/models.py`): Data structure for render queue
  - Fields: `tier`, `subject`, `tags`, `mood`, `location`, `characters`
  - `tier` is RenderTier enum: LANDSCAPE, TACTICAL_SKETCH, PORTRAIT, SCENE_ILLUSTRATION

- **Orchestrator** (`sidequest/orchestrator.py`): Calls SceneInterpreter
  - In `_bg_render()` method: `cues = self._scene_interpreter.interpret(narrative, state)`
  - Sends cues to render queue

### LLM Prompt Strategy

The extraction prompt should be:
- **Task-focused:** "Extract the main visual subject from this narrative"
- **Constraint-aware:** "Response must be valid JSON, subject ≤ 200 chars"
- **Fallback-safe:** "If unable to extract, return `{ subject: null }`"
- **Concise:** Optimize for fast API calls, not detailed reasoning

Example prompt:
```
You are an image prompt optimizer. Given narrative text from a game, extract the main visual subject.

Narrative:
{narrative}

Return JSON (no markdown):
{
  "subject": "<concise visual subject, ≤ 200 chars>",
  "tags": [<list from: combat, magic, special_effect, character, location, atmosphere>],
  "tier": "<one of: LANDSCAPE, TACTICAL_SKETCH, PORTRAIT, SCENE_ILLUSTRATION>",
  "mood": "<one of: ominous, tense, mystical, dramatic, melancholic, atmospheric>"
}

If narrative contains no visual elements, return {"subject": null}.
```

### Implementation Path

1. Create `sidequest/media/subject_extractor.py`:
   - `SubjectExtractor` class with async `extract(narrative: str) -> dict | None` method
   - Uses `anthropic.AsyncAnthropic` client
   - Prompt template with narrative injection
   - JSON validation and fallback

2. Update `sidequest/scene_interpreter.py`:
   - Add `extractor: SubjectExtractor | None` parameter to `__init__`
   - In `interpret()`, if extractor is present:
     - Call `await extractor.extract(narrative)` (may need to refactor to async)
     - Merge LLM results into leading StageCue
     - Or: replace rules entirely if LLM succeeds

3. Update `sidequest/orchestrator.py`:
   - Pass `SubjectExtractor` instance to SceneInterpreter at init

4. Add tests:
   - `tests/test_subject_extractor.py` — unit tests with mocked API
   - `tests/test_scene_interpreter_with_llm.py` — integration tests

## Workflow Tracking
**Workflow:** tdd
**Phase:** spec-check
**Phase Started:** 2026-03-19T15:07:35Z 11:00

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-19 11:00 | 2026-03-19T14:50:48Z | 3h 50m |
| red | 2026-03-19T14:50:48Z | 2026-03-19T14:59:32Z | 8m 44s |
| green | 2026-03-19T14:59:32Z | 2026-03-19T15:07:35Z | 8m 3s |
| spec-check | 2026-03-19T15:07:35Z | - | - |

## Delivery Findings

### TEA (test design)
- No upstream findings during test design.

### Dev (implementation)
- No upstream findings during implementation.

## Sm Assessment

LLM-based subject extraction replacing regex patterns in render pipeline. Creates SubjectExtractor class, integrates with SceneInterpreter. 3-point story.

## Design Deviations

### TEA (test design)
- No deviations from spec.

### Dev (implementation)
- No deviations from spec.

## TEA Assessment

**Tests Required:** Yes
**Reason:** Core feature story — LLM-based subject extraction with API integration, validation, and fallback logic.

**Test Files:**
- `tests/test_subject_extractor.py` — Unit tests for SubjectExtractor (mocked API)
- `tests/test_scene_interpreter_with_llm.py` — Integration tests for SceneInterpreter + extractor

**Tests Written:** 46 tests covering 5 ACs
**Status:** RED (failing - ready for Dev)

### AC Coverage

| AC | Tests | Description |
|----|-------|-------------|
| AC1 | 6 | SubjectExtractor class, async extract(), API call, narrative in prompt, model selection |
| AC2 | 10 | SceneInterpreter accepts extractor, LLM results preferred (subject, mood, tags, tier) |
| AC3 | 9 | Subject ≤200 chars, valid tags filtered, invalid tier/mood → None |
| AC4 | 8 | Timeout, API error, invalid JSON, partial JSON, null subject, empty content, markdown-wrapped |
| AC5 | 10 | Empty/whitespace narrative, dialogue-only, long narrative, reuse, sync compatibility |

### Rule Coverage

| Rule | Test(s) | Status |
|------|---------|--------|
| #2 mutable-defaults | `test_no_mutable_default_arguments` | failing |
| #3 type-annotations | `test_extract_has_return_type_annotation`, `test_init_has_type_annotations` | failing |
| #6 test-quality | Self-check: all tests have meaningful assertions, no vacuous checks | pass |
| #9 async-pitfalls | Tests verify async extract(), timeout handling, no exceptions propagated | failing |

**Rules checked:** 4 of 13 applicable lang-review rules have test coverage (others are implementation-time checks)
**Self-check:** 0 vacuous tests found

**Handoff:** To Dev (Bicycle Repair Man) for implementation

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/media/subject_extractor.py` - New SubjectExtractor class with async extract(), API call, JSON parsing, validation, and graceful fallback
- `sidequest/scene_interpreter.py` - Added optional extractor parameter, LLM result integration with regex fallback
- `sidequest/orchestrator.py` - Wired SubjectExtractor into SceneInterpreter at init

**Tests:** 52/52 passing (GREEN) — 0 regressions in full suite (7 pre-existing failures unchanged)
**Branch:** feat/19-14-llm-subject-extraction-render (pushed)

**Handoff:** To next phase (verify or review)