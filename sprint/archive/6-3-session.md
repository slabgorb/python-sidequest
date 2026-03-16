---
story_id: "6-3"
jira_key: "null"
epic: "6"
workflow: "tdd"
---
# Story 6-3: Character voice routing — narrative segment parsing and voice presets

## Story Details
- **ID:** 6-3
- **Title:** Character voice routing — narrative segment parsing and voice presets
- **Points:** 3
- **Priority:** p1
- **Jira Key:** null
- **Workflow:** tdd
- **Stack Parent:** none

## Story Context

This story implements character voice routing within the narrative pipeline. It involves:
- Parsing narrative segments to identify speakers (narrator, characters, etc.)
- Mapping characters to voice presets (Piper engine voices)
- Building the foundation for the SynthesisEngine to route speech audio correctly

This work depends on the SynthesisEngine protocol and PiperEngine implementation (story 6-2, completed).

## Workflow Tracking
**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-16T04:49:11Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-16T04:29:28Z | 2026-03-16T04:30:21Z | 53s |
| red | 2026-03-16T04:30:21Z | 2026-03-16T04:38:40Z | 8m 19s |
| green | 2026-03-16T04:38:40Z | 2026-03-16T04:42:24Z | 3m 44s |
| spec-check | 2026-03-16T04:42:24Z | 2026-03-16T04:43:15Z | 51s |
| verify | 2026-03-16T04:43:15Z | 2026-03-16T04:46:26Z | 3m 11s |
| review | 2026-03-16T04:46:26Z | 2026-03-16T04:48:59Z | 2m 33s |
| spec-reconcile | 2026-03-16T04:48:59Z | 2026-03-16T04:49:11Z | 12s |
| finish | 2026-03-16T04:49:11Z | - | - |

## Acceptance Criteria

1. **Narrative Segment Parser**: Parse narrative text to identify speaker segments:
   - Identify narrator vs character speech
   - Extract character names from dialogue tags
   - Handle mixed narration/dialogue passages

2. **Voice Preset Registry**: Map characters to voice presets:
   - Default narrator voice preset
   - Character-to-voice mapping (configurable)
   - Fallback voice for unknown characters

3. **Voice Router**: Route text segments to appropriate SynthesisEngine with correct VoicePreset:
   - Accept narrative text, produce list of (text, VoicePreset) pairs
   - Integrate with SynthesisEngine from story 6-2
   - Support genre pack voice configuration

## TEA Assessment

**Tests Required:** Yes
**Reason:** Story defines three new modules with clear behavioral contracts

**Test Files:**
- `tests/test_voice_routing.py` - Narrative parser, voice preset registry, voice router, genre config

**Tests Written:** 33 tests covering 3 ACs
**Status:** RED (failing - ready for Dev)

**AC Coverage:**
- AC1 (Narrative Segment Parser): 11 tests — model, pure narration, dialogue tags (before/after quote), mixed passages, multiple speakers, empty text, text preservation, unattributed fallback
- AC2 (Voice Preset Registry): 9 tests — default narrator, register/get, fallback, custom narrator/fallback, list characters, case-insensitive lookup
- AC3 (Voice Router + Genre Config): 11 tests — route narration/dialogue/mixed, unknown character fallback, empty text, composition, custom registry, return types, genre config factory, defaults

**Handoff:** To Dev for implementation

## SM Assessment

Story 6-3 builds on the SynthesisEngine foundation from 6-2. Implements the routing layer that parses narrative text into speaker segments and maps them to voice presets. TDD workflow — TEA writes failing tests, then Dev implements. No Jira key; no blockers.

## Delivery Findings

No upstream findings at setup time.

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

### TEA (test design)
- **Improvement** (non-blocking): Genre pack `VoicePresets` model in `sidequest/genre/models.py` is an empty Pydantic model with `extra="allow"`. Tests assume a `from_genre_config(dict)` factory on `VoicePresetRegistry` instead — Dev should decide whether to extend `VoicePresets` model or keep the dict-based factory. *Found by TEA during test design.*
- No upstream findings during test verification.

### TEA Assessment (verify phase)

**Phase:** finish
**Status:** GREEN confirmed

**Quality Checks:** All passing (ruff clean, 1873/1873 tests pass)

### Simplify Report

**Teammates:** reuse, quality, efficiency
**Files Analyzed:** 4

| Teammate | Status | Findings |
|----------|--------|----------|
| simplify-reuse | 8 findings | case-insensitive lookup pattern (medium), registry error handling inconsistency (medium), test fixture opportunities (medium), 5 low-confidence patterns to monitor |
| simplify-quality | 3 findings | bare dict type annotation (medium), runtime validation before unpack (medium), nested dict validation (low) |
| simplify-efficiency | clean | no findings |

**Applied:** 0 high-confidence fixes
**Flagged for Review:** 5 medium-confidence findings (type annotations on `from_genre_config`, registry lookup patterns, test fixture structure)
**Noted:** 6 low-confidence observations (extractable helpers, shared validation patterns)
**Reverted:** 0

**Overall:** simplify: clean (no auto-applied changes — all findings medium/low, flagged for Reviewer)

**Handoff:** To Reviewer for code review

## Design Deviations

None recorded at setup time.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

### TEA (test design)
- No deviations from spec.

### TEA (test verification)
- No deviations from spec.

### Dev (implementation)
- No deviations from spec.

### Reviewer (audit)
- No additional deviations found.

### Architect (reconcile)
- No additional deviations found.

### Reviewer (code review)
- No upstream findings during code review.

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean | none | N/A |
| 2 | reviewer-edge-hunter | Yes | clean | none | N/A |
| 3 | reviewer-silent-failure-hunter | Yes | clean | none | N/A |
| 4 | reviewer-test-analyzer | Yes | clean | none | N/A |
| 5 | reviewer-comment-analyzer | Yes | clean | none | N/A |
| 6 | reviewer-type-design | Yes | clean | none | N/A |
| 7 | reviewer-security | Yes | clean | none | N/A |
| 8 | reviewer-simplifier | Yes | clean | none | N/A |

All received: Yes
**Total findings:** 0 confirmed, 0 dismissed, 0 deferred

## Reviewer Assessment

**Verdict:** APPROVED

**Data flow traced:** Narrative text → `NarrativeSegmentParser.parse()` splits into `NarrativeSegment` list via 4 regex patterns → `VoiceRouter.route()` maps segments through `VoicePresetRegistry.get()` → produces `list[tuple[str, VoicePreset]]` for downstream synthesis. Safe — pure data transformation, no I/O or shell exposure.

**Pattern observed:** `NarrativeSegment` Pydantic model at `parser.py:14` follows project conventions. `VoicePresetRegistry` at `registry.py:12` uses case-insensitive dict pattern. `VoiceRouter` at `router.py:10` composes parser+registry cleanly.

**Error handling:** Parser returns empty list for empty/whitespace input at `parser.py:87-88`. Registry falls back to fallback preset for unknown characters at `registry.py:35`. No exceptions to swallow.

**Security:** No user input flows to shell, filesystem, or network. Regex patterns are compiled constants, not user-supplied. Genre config dict is validated through Pydantic.

**Observations:**
1. `[EDGE]` No edge case issues — empty text, unattributed dialogue, and overlapping patterns all handled correctly
2. `[SILENT]` No silent failures — parser returns narration segments for unmatched text, registry returns fallback
3. `[TEST]` 33 tests cover all ACs thoroughly with meaningful assertions
4. `[DOC]` Docstrings accurate on all public classes and methods
5. `[TYPE]` Pydantic models enforce types, `speaker: str | None` correctly typed
6. `[SEC]` No injection vectors — compiled regex constants, pure data transformation
7. `[SIMPLE]` Minimal implementation — parser (135 lines), registry (54 lines), router (28 lines)

**Handoff:** To SM for finish-story

### Dev Assessment (GREEN phase)

**Tests:** 33/33 passing, 1873 total suite passing, 0 regressions
**Commit:** `feat(6-3): implement character voice routing — parser, registry, router`

**Implementation summary:**
- `sidequest/voice/parser.py` — `NarrativeSegment` (Pydantic model with `is_narration` property) and `NarrativeSegmentParser` using regex patterns for 4 dialogue tag forms: Name-verb, verb-Name, tag-before-quote, and "the name" patterns. Unattributed dialogue falls back to narrator.
- `sidequest/voice/registry.py` — `VoicePresetRegistry` with case-insensitive lookup (stores original-case names for `list_characters()`), customizable narrator/fallback presets, and `from_genre_config()` class method for genre pack integration.
- `sidequest/voice/router.py` — `VoiceRouter` composing parser + registry, exposes both as `.parser` and `.registry`, returns `list[tuple[str, VoicePreset]]`.

**Design decisions:**
- Registry stores `(original_name, preset)` tuples keyed by lowercase name — enables case-insensitive lookup while preserving original names for listing
- Parser uses 4 compiled regex patterns covering common English dialogue tag orderings
- Genre config factory creates presets with `{name.lower()}_voice` naming convention

**No deviations from TEA's test contracts.**

## Architect Assessment (spec-check)

**Spec Alignment:** Aligned
**Mismatches Found:** None

**AC-by-AC verification:**
- **AC1 (Narrative Segment Parser):** `NarrativeSegment` model + `NarrativeSegmentParser` with 4 regex patterns cover narrator/character identification, dialogue tag extraction, and mixed passages. Aligned.
- **AC2 (Voice Preset Registry):** `VoicePresetRegistry` provides default narrator, configurable character mapping, fallback for unknowns, and `from_genre_config()` factory. Aligned.
- **AC3 (Voice Router):** `VoiceRouter.route()` returns `list[tuple[str, VoicePreset]]` composing parser + registry. SynthesisEngine integration is correctly scoped as a routing layer producing inputs for the engine, not calling it directly. Genre config supported via factory method. Aligned.

**Decision:** Proceed to review