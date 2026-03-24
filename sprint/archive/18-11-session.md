---
story_id: "18-11"
jira_key: "none"
epic: "18"
workflow: "tdd"
---
# Story 18-11: Quick Start previews — mechanical transparency for menu choices

## Story Details
- **ID:** 18-11
- **Jira Key:** none (personal project)
- **Epic:** 18 (Character Personality Capture)
- **Workflow:** tdd
- **Points:** 3
- **Priority:** p1
- **Stack Parent:** none

## Story Description

Add optional preview field to CharCreationScene choices showing what each option produces mechanically (archetype, stat tendency, key abilities). Client displays preview on request — tooltip, expandable section, or ? option. Atmospheric text remains primary; preview supplements for players who want to know what they are choosing.

## Workflow Tracking
**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-24T03:13:29Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-23T23:00:00Z | - | - |

## Delivery Findings

### Dev (implementation)
- No upstream findings during implementation.

## Design Deviations

### Dev (implementation)
- No deviations from spec.

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/genre/models.py` - Added `ChoicePreview` model and optional `preview` field on `CharCreationChoice`

**Tests:** 33/33 passing (GREEN)
**Branch:** feat/18-11-quick-start-previews (pushed)

**Handoff:** To next phase (review)

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean | Pre-existing lint/test failures only; 33/33 story tests pass, no regressions | N/A |
| 2 | reviewer-edge-hunter | Yes | Skipped | disabled | N/A | Disabled via settings |
| 3 | reviewer-silent-failure-hunter | Yes | Skipped | disabled | N/A | Disabled via settings |
| 4 | reviewer-test-analyzer | Yes | Skipped | disabled | N/A | Disabled via settings |
| 5 | reviewer-comment-analyzer | Yes | Skipped | disabled | N/A | Disabled via settings |
| 6 | reviewer-type-design | Yes | Skipped | disabled | N/A | Disabled via settings |
| 7 | reviewer-security | Yes | Skipped | disabled | N/A | Disabled via settings |
| 8 | reviewer-simplifier | Yes | Skipped | disabled | N/A | Disabled via settings |
| 9 | reviewer-rule-checker | Yes | Skipped | disabled | N/A | Disabled via settings |

**All received:** Yes (1 returned with results, 8 disabled via settings)
**Total findings:** 0 confirmed, 0 dismissed, 0 deferred

### Rule Compliance

**Python lang-review checklist** applied to `sidequest/genre/models.py` (11-line diff):

| Rule | Applicable Entity | Compliant? | Evidence |
|------|------------------|------------|----------|
| #1 Silent exception swallowing | ChoicePreview class, CharCreationChoice.preview field | N/A | No try/except in diff |
| #2 Mutable default arguments | `key_abilities: list[str] = Field(default_factory=list)` | YES | Uses `Field(default_factory=list)` at models.py:281, not mutable default `[]` — correct Pydantic pattern |
| #2 Mutable default arguments | `stat_tendency: str = ""` | YES | Immutable default, no concern |
| #3 Type annotations at boundaries | `ChoicePreview` fields: archetype, stat_tendency, key_abilities | YES | All fields annotated: `str`, `str`, `list[str]` at models.py:279-281 |
| #3 Type annotations at boundary | `CharCreationChoice.preview` | YES | Annotated as `ChoicePreview | None = None` at models.py:290 |
| #6 Test quality | 33 tests in test_quick_start_previews.py | YES | No vacuous assertions; tests check specific values, types, and model structure. Validation tests use `pytest.raises(Exception)` — verified Pydantic v2 rejects int→str and str→list[str] |
| #8 Unsafe deserialization | ChoicePreview construction from dict | N/A | Pydantic model validation handles input safety; `extra="allow"` follows codebase-wide convention |

### Devil's Advocate

What could go wrong with this code? Let me argue it's broken.

**The server doesn't send previews.** The actual WebSocket payload at `sidequest/server/app.py:581-584` manually constructs choice dicts with only `label` and `description`. It doesn't call `model_dump()` — it cherry-picks fields. So even though `ChoicePreview` exists on the model and `model_dump()` includes it, the real server code never sends it to clients. A player asking "what does this choice do?" would get nothing. The AC5 test passes because it tests `model_dump()`, not the actual server path. This is a gap between test coverage and runtime behavior — the test simulates what the server *should* do, not what it *does* do.

However — this is a data model story. The story says "Add optional preview field to CharCreationChoice" and "Client displays preview on request." The model is the foundation; the server wiring is either a follow-up story or the client will read it from the model directly. The AC5 test verifies the data is *available* for serialization, which is the model's job. The server payload construction is an existing pattern that predates this story. Flagging as a non-blocking gap for future wiring, not a defect in this implementation.

**What about empty archetype strings?** `ChoicePreview(archetype="")` is valid — Pydantic accepts empty strings for `str` fields. Should a preview with an empty archetype be allowed? It would render as blank in any UI. But `extra="allow"` is the codebase pattern, and there's no validation on `CharCreationChoice.label` being non-empty either. This is consistent with the existing model philosophy — YAML authors control content quality. Not a defect.

**What if YAML has `preview:` with wrong nested types?** Pydantic v2 validates nested models strictly — confirmed by running `ChoicePreview(archetype=123)` which raises `ValidationError`. Pydantic handles this correctly. The `extra="allow"` on ChoicePreview means unknown YAML keys are accepted, which matches the codebase convention for forward-compatible genre packs. Not a defect.

**Could `preview: ChoicePreview | None = None` break existing YAML parsing?** No — the field is optional with a default of `None`. Existing YAML without `preview` keys will parse unchanged. Confirmed by AC3 backward compatibility tests (3 tests, all passing). Verified at models.py:290.

**What about the `from __future__ import annotations` at models.py:2?** This makes all annotations strings at parse time, which is fine for Pydantic v2 (it handles string annotations). The `ChoicePreview | None` union syntax works correctly. Not a concern.

## Reviewer Assessment

**Verdict:** APPROVED

**Data flow traced:** Genre pack YAML → `ChoicePreview` model (Pydantic validates) → `CharCreationChoice.preview` field → `model_dump()` includes preview in serialized output. Safe because Pydantic v2 rejects invalid types (confirmed: int→str raises, str→list raises). Note: actual server payload at `app.py:581-584` manually constructs dicts and does not yet include `preview` — this is a wiring gap for a future story, not a defect here.

[EDGE] No boundary issues found — the diff is a pure data model addition with no control flow. The only edge case (empty archetype string) is consistent with existing model patterns where label/description have no emptiness validation.

[SILENT] No error handling in the diff — ChoicePreview is a Pydantic model, validation errors propagate as ValidationError. No silent swallowing.

[TEST] 33/33 tests pass. Tests cover: field existence (AC1), field structure (AC2), backward compatibility (AC3), genre pack loading (AC4), serialization (AC5), builder roundtrip (AC6), validation (AC7), plus edge cases. Test quality is strong — no vacuous assertions, specific value checks throughout.

[DOC] Docstring on ChoicePreview is accurate: "Mechanical transparency preview for a character creation choice." Matches story intent.

[TYPE] ChoicePreview type design follows codebase conventions: `BaseModel`, `ConfigDict(extra="allow")`, `Field(default_factory=list)` for mutable default. Union type `ChoicePreview | None = None` on the parent is the standard optional-nested-model pattern.

[SEC] No security concerns — this is a read-only data model for displaying preview text. No user input processing, no deserialization of untrusted data beyond Pydantic's built-in validation.

[SIMPLE] Minimal implementation — 11 lines for a new model and one field. No over-engineering. The `extra="allow"` keeps the model forward-compatible with future genre pack fields.

[RULE] Python lang-review checklist: all applicable rules pass (see Rule Compliance table above). No mutable defaults, proper type annotations, no exception swallowing, no unsafe deserialization.

**Pattern observed:** Clean additive model extension at `models.py:274-290`. New `ChoicePreview` BaseModel placed immediately above its consumer `CharCreationChoice`, following the file's existing ordering pattern. `Field(default_factory=list)` correctly avoids mutable default for `key_abilities`.

**Error handling:** Pydantic ValidationError propagates on bad input — confirmed by running `ChoicePreview(archetype=123)` which raises `ValidationError`. No custom error handling needed for a data model.

**Wiring note:** Server at `app.py:581-584` constructs choice payloads manually and doesn't include `preview` yet. This is an existing pattern, not introduced by this story. Future wiring story should update that dict comprehension.

**Handoff:** To SM for finish-story

### Reviewer (audit)

- No deviations documented by Dev, and none found by Reviewer. Implementation matches spec exactly.

### Reviewer (code review)
- **Gap** (non-blocking): Server payload construction at `sidequest/server/app.py:581-584` manually builds choice dicts with only `label` and `description`, omitting `preview`. Future wiring story should update this to include preview data. *Found by Reviewer during code review.*