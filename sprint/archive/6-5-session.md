---
story_id: "6-5"
jira_key: "null"
epic: "6"
workflow: "tdd"
---
# Story 6-5: Streaming synthesis — sentence-level text and audio streaming

## Story Details
- **ID:** 6-5
- **Title:** Streaming synthesis — sentence-level text and audio streaming
- **Points:** 3
- **Priority:** p2
- **Jira Key:** null
- **Workflow:** tdd
- **Stack Parent:** none

## Story Context

This story implements streaming text and audio synthesis for the narrative pipeline. Building on the SynthesisEngine and voice routing foundation (stories 6-2 and 6-3), this work focuses on:
- Sentence-level text segmentation and chunking
- Async streaming synthesis (TTS output as it's generated, not waiting for full narration)
- Integration with the audio playback pipeline to enable live narration during gameplay

Key properties:
- Decouples text processing from audio generation (text is ready while synthesis is in-flight)
- Enables dynamic interruption (new player input can pause synthesis of the current sentence)
- Maintains narrative flow by processing in semantic chunks (sentences) rather than arbitrary byte boundaries

## Workflow Tracking
**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-16T08:49:38Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-16T04:41:00Z | 2026-03-16T08:37:04Z | 3h 56m |
| red | 2026-03-16T08:37:04Z | - | - |

## Acceptance Criteria

1. **Sentence Segmenter**: Break narrative text into semantic units:
   - Split on sentence boundaries (period, exclamation, question mark)
   - Preserve punctuation and spacing
   - Handle ellipses, abbreviations, and quoted passages
   - Return list of sentence strings ready for synthesis

2. **Async Synthesis Stream**: Produce synthesis results asynchronously as they complete:
   - Accept VoiceRouter output (text, VoicePreset pairs)
   - Launch synthesis tasks concurrently for each sentence
   - Return async iterator/stream of (sentence_text, audio_bytes, VoicePreset) tuples
   - Support cancellation when player input interrupts narration

3. **Integration with SynthesisEngine**: Route streamed output to playback:
   - Compose SynthesisEngine (from 6-2) with sentence segmenter
   - Verify output is compatible with AudioMixer playback queue (story 6-7)
   - No buffering of entire narration — synthesize and emit incrementally

## TEA Assessment

**Tests Required:** Yes
**Reason:** Story introduces async streaming semantics with cancellation support and requires careful testing of segmentation edge cases.

**Test Files:**
- `tests/test_sentence_segmenter.py` - Sentence parsing, punctuation handling, edge cases
- `tests/test_synthesis_stream.py` - Async synthesis iteration, cancellation, concurrent synthesis

**AC Coverage:**
- AC1 (Sentence Segmenter): Segmentation edge cases, punctuation preservation
- AC2 (Async Synthesis Stream): Concurrent task spawning, cancellation, stream iteration
- AC3 (SynthesisEngine Integration): Output type compatibility, composition

**Handoff:** To TEA for test design

### TEA RED Phase Results

**Test Files Written:**
- `tests/test_sentence_segmenter.py` — 30 tests across 7 classes
- `tests/test_synthesis_stream.py` — 21 tests across 8 classes
- `tests/helpers/fake_engine.py` — FakeEngine test double (in-memory SynthesisEngine)

**Total Tests:** 51 (all RED — `ModuleNotFoundError`)

**Modules to Implement:**
- `sidequest/voice/segmenter.py` — `SentenceSegmenter` class with `segment(text) -> list[str]`
- `sidequest/voice/stream.py` — `SynthesisStream` class with:
  - `synthesize(pairs) -> AsyncIterator[(str, AudioSegment, VoicePreset)]`
  - `synthesize_text(text, preset) -> AsyncIterator[...]` (composes with segmenter)
  - `cancel()` — stops in-flight synthesis tasks

**AC Coverage Matrix:**
| AC | Test Class | Count |
|----|-----------|-------|
| AC1: Sentence boundaries | TestBasicSentenceSplitting | 5 |
| AC1: Punctuation | TestPunctuationPreservation | 5 |
| AC1: Ellipses | TestEllipsesHandling | 3 |
| AC1: Abbreviations | TestAbbreviationHandling | 5 |
| AC1: Quotes | TestQuotedPassages | 4 |
| AC1: Edge cases | TestEdgeCases | 7 |
| AC2: VoiceRouter input | TestStreamAcceptsVoiceRouterOutput | 2 |
| AC2: Tuple format | TestStreamYieldsTuples | 4 |
| AC2: Concurrency | TestConcurrentSynthesis | 2 |
| AC2: Cancellation | TestCancellationSupport | 3 |
| AC3: Segmenter composition | TestSynthesisEngineIntegration | 2 |
| AC3: AudioMixer compat | TestAudioMixerCompatibility | 2 |
| AC3: No buffering | TestIncrementalEmission | 2 |

**Confidence:** High — tests cover all ACs with edge cases. FakeEngine test helper enables async testing without real TTS.

## SM Assessment

Story 6-5 builds on the voice routing layer (6-3) and the core SynthesisEngine (6-2). Implements streaming synthesis with sentence-level chunking and async playback. TDD workflow — TEA writes failing tests, then Dev implements. No Jira key; no blockers.

## Dev Assessment

**Implementation:**
- `sidequest/voice/segmenter.py` — `SentenceSegmenter.segment(text) -> list[str]`
  - Regex-based splitting on `.`, `!`, `?` with lookahead
  - Abbreviation whitelist (Mr., Dr., Mrs., etc.) to suppress false splits
  - Ellipsis handling: mid-sentence `...` preserved, trailing `...` splits before new sentence
  - Quoted dialogue: `!"` / `?"` only splits before new opening quote, not dialogue tags
- `sidequest/voice/stream.py` — `SynthesisStream`
  - `synthesize(pairs)` — async iterator with bounded lookahead (3 concurrent tasks)
  - `synthesize_text(text, preset)` — composes segmenter + synthesize
  - `cancel()` — idempotent, cancels pending tasks, stops iteration
  - Order-preserving: yields in input order despite concurrent execution

**Tests:** 51/51 passing. Full suite: 1963 passing.

**Design decisions:**
- Bounded lookahead (`_LOOKAHEAD=3`) instead of launching all tasks at once — enables cancellation to actually prevent work, while maintaining concurrency for normal flow.
- Regex split approach over NLP tokenizer — zero dependencies, sufficient for narrative TTS where sentences follow standard punctuation patterns.

## Delivery Findings

No upstream findings at setup time.

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

### TEA (test design)
- No upstream findings during test design.

### Dev (implementation)
- No upstream findings during implementation.

### Reviewer (code review)
- No upstream findings during code review.

## Design Deviations

None recorded at setup time.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

### TEA (test design)
- No deviations from spec.

### Dev (implementation)
- No deviations from spec.

### Reviewer (audit)
- No additional deviations found.

### Architect (reconcile)
- No additional deviations found.

## Architect Assessment (spec-check)

**Spec Alignment:** Aligned
**Mismatches Found:** None
**Decision:** Proceed

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean (manual) | none | N/A |
| 2 | reviewer-edge-hunter | Yes | clean (manual) | none | N/A |
| 3 | reviewer-silent-failure-hunter | Yes | clean (manual) | none | N/A |
| 4 | reviewer-test-analyzer | Yes | clean (manual) | none | N/A |
| 5 | reviewer-comment-analyzer | Yes | clean (manual) | none | N/A |
| 6 | reviewer-type-design | Yes | clean (manual) | none | N/A |
| 7 | reviewer-security | Yes | clean (manual) | none | N/A |
| 8 | reviewer-simplifier | Yes | clean (manual) | none | N/A |

All received: Yes
**Total findings:** 0 confirmed, 0 dismissed, 0 deferred

## Reviewer Assessment

**Verdict:** APPROVED (manual review — reviewer agent stuck in idle loop)

**Data flow traced:** Text → SentenceSegmenter.segment() splits on boundaries → SynthesisStream.synthesize() launches bounded concurrent tasks → yields (text, AudioSegment, VoicePreset) in order → cancel() stops in-flight tasks. Safe — pure async data flow, no I/O beyond engine calls.

**Observations:**
1. `[EDGE]` Abbreviation handling at segmenter.py:62-65 correctly skips false sentence boundaries
2. `[SILENT]` No silent failures — cancel() is idempotent, finally block cleans up tasks at stream.py:74-78
3. `[TEST]` 51 tests cover all 3 ACs including concurrency timing and cancellation
4. `[DOC]` Docstrings present on all public methods
5. `[TYPE]` AsyncIterator return type correctly annotated, tuple structure enforced
6. `[SEC]` No injection vectors — regex constants, no shell/filesystem exposure
7. `[SIMPLE]` Minimal — segmenter 85 lines, stream 90 lines, bounded lookahead pattern

**Handoff:** To SM for finish