---
story_id: "57-37"
jira_key: ""
epic: "57"
workflow: "tdd"
---
# Story 57-37: Action Preprocessor — Haiku Cleans Speech Input, Reframes Perspective Per Viewer

## Story Details
- **ID:** 57-37
- **Jira Key:** (personal project, no Jira)
- **Workflow:** tdd
- **Points:** 5
- **Stack Parent:** none (root story)

## Workflow Tracking
**Workflow:** tdd
**Phase:** red
**Phase Started:** 2026-03-24T23:27:57Z 14:00 UTC

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-24 14:00 | 2026-03-24T23:27:57Z | 9h 27m |
| red | 2026-03-24T23:27:57Z | - | - |

## Story Context

From `/sprint/context/57-37-context.md`:

### Summary
Players speak casually into a microphone. STT produces raw transcripts full of disfluencies, false starts, and first-person framing. A haiku-class LLM preprocessor cleans the transcript and produces perspective-appropriate versions for display and narrator consumption.

This is a **preprocessor**, not just a display layer. The narrator receives the cleaned output, saving it from parsing speech artifacts.

### Architecture
```
Player speaks → STT → raw transcript
                        |
                  [haiku preprocessor]
                        |
                  clean action text
                 /      |       \
             2nd-p    3rd-p    neutral
             "You"   "{Name}"  (clean intent)
               |        |         |
            → actor  → others  → narrator
```

Three outputs from one call:
- **you**: Second-person version displayed to the acting player ("You approach the rocks")
- **named**: Third-person version displayed to other players ("Aberu Kisu approaches the rocks")
- **intent**: Neutral cleaned version fed to the narrator as input

### Key Design Constraints
- **No embellishment (SOUL agency):** Never add adjectives, adverbs, emotions, or tactical details absent from input
- **Preserve dialogue verbatim:** Clean framing ("I'm like" → says) but keep character's actual words exactly
- **Synonym parity:** Substitutions must match energy and specificity of original
- **No genre tone:** Plain and simple — narrator adds flavor
- **Haiku model only:** If the prompt can't work on haiku, kill the feature. Sonnet acceptable only if it replaces narrator work already budgeted

### Acceptance Criteria
- [ ] Single haiku call produces three versions (you, named, intent) as JSON
- [ ] Disfluencies removed (uh, um, like, false starts, repetitions)
- [ ] Actions reframed to 2nd and 3rd person correctly
- [ ] Mixed action/dialogue handled — dialogue preserved verbatim in quotes
- [ ] No embellishment — output contains no adjectives/adverbs/details absent from input
- [ ] Synonym parity — substitutions match original energy level
- [ ] SOUL agency compliance — no attributed emotions, intentions, or manner
- [ ] Narrator receives cleaned intent version, not raw transcript
- [ ] Graceful handling of ambiguous dialogue boundaries ("I walk up and hey man")
- [ ] Fire-and-forget — no player confirmation step required

### Testing Strategy
- Output contract: valid JSON, correct keys, `named` starts with character name
- Length check: output not longer than 2x input (prevents hallucinated additions)
- Embellishment detection: regex check that output contains no adverbs/adjectives absent from input
- Dialogue preservation: verify quoted text matches input dialogue verbatim
- Speech artifact removal: verify common fillers are stripped

### Key Files to Create
- `sidequest/preprocessor.py` (or similar) — Haiku preprocessor implementation
- `tests/test_action_preprocessor.py` — Test suite with all acceptance criteria

### Wiring Point
- Called via `claude -p` (haiku model) subprocess before orchestrator routing
- Integrated into server action handler in app.py

## Sm Assessment

**Setup Complete:** Yes
**Session File:** .session/57-37-session.md
**Branch:** feat/57-37-action-preprocessor
**Workflow:** tdd (phased)
**Jira:** Skipped (personal project)
**Context:** sprint/context/57-37-context.md (comprehensive spec)

**Handoff:** To Igor (TEA) for red phase — write failing tests.

## Tea Assessment

**Tests Written:** 18 tests across 9 test classes
**Test File:** `tests/test_action_preprocessor.py`
**State:** RED (ModuleNotFoundError — implementation doesn't exist yet)

**Test Coverage by AC:**
- AC-1 (output contract): 3 tests — three fields, named starts with name, you starts with You
- AC-2 (disfluency removal): 1 test — common fillers absent from output
- AC-3 (perspective reframing): 2 tests — 1st→2nd person, 1st→3rd person
- AC-4 (dialogue preservation): 2 tests — verbatim words, framing verb cleaned
- AC-5 (no embellishment): 2 tests — length check (2x), no added adverbs
- AC-7 (SOUL agency): 1 test — no attributed emotions in output
- AC-9 (ambiguous boundaries): 1 test — doesn't crash on unclear speech/action
- AC-10 (fire-and-forget): 1 test — returns concrete object, no confirm step
- Edge cases: 3 tests — invalid JSON, missing keys, exception fallback
- Prompt: 3 tests — includes name, raw transcript, requests JSON

**Module to implement:** `sidequest.action_preprocessor` with `ActionPreprocessor` class and `PreprocessedAction` dataclass.

**Handoff:** To Ponder Stibbons (Dev) for green phase.

## Delivery Findings

No upstream findings at setup.

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

## Design Deviations

None recorded at setup.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->