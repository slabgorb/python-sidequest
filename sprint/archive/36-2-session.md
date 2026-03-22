---
story_id: "36-2"
jira_key: null
epic: "36"
epic_title: "Document Renderer Integration"
workflow: "tdd"
---
# Story 36-2: Wire document renderer into game loop — trigger on in-game document events

## Story Details
- **ID:** 36-2
- **Epic:** 36 — Document Renderer Integration
- **Jira Key:** (none, personal project)
- **Workflow:** tdd
- **Points:** 3
- **Priority:** p2
- **Type:** feature
- **Stack Parent:** none

## Description

Wire the existing document renderer (474 LOC with 59 tests from 36-1) into the game loop. Define when in-game documents (scrolls, letters, terminals) should render and integrate the rendering output into the orchestrator's message flow.

**Goal:** Players discover and interact with documents in-game → renderer automatically produces display-ready images → TUI/client receives rendered output alongside narrative text.

## Acceptance Criteria

1. **Define document event types:**
   - Add `DocumentEvent` model to track when documents should be rendered (title, template type, body text, metadata)
   - Orchestrator recognizes document events in narrative output

2. **Extend orchestrator message flow:**
   - Messages can carry optional `document` payload alongside text
   - Document payload includes: genre, template_name, title, body, output_filename
   - Maintain backwards compatibility with text-only messages

3. **Wire renderer into orchestrator:**
   - When orchestrator detects document event, call `render_document()` synchronously or in background task
   - Rendered image saved to `.sidequest/renders/{session_id}/{uuid}.png`
   - Return message with both narrative text + document reference

4. **Test integration:**
   - Unit tests: `test_document_event_detection.py` — verify orchestrator recognizes document markers in narrator output
   - Integration tests: `test_orchestrator_document_flow.py` — end-to-end orchestrator message flow with documents
   - Fixture: Mock `render_document()` to verify correct parameters passed
   - All tests passing, no coverage regression

5. **No regressions:**
   - Existing orchestrator tests still pass
   - Narrator agent operates unchanged (documents are narrator's responsibility to mention)
   - Text-only messages (99% of game) unaffected

## Workflow Tracking

**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-22T22:24:53Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-22T22:00:00Z | - | - |

## Story Context

**36-1 Status:** DONE (59 tests, document renderer fully tested)
**Renderer location:** `sidequest/tools/document_renderer.py`
**Public functions:** `render_document(genre, template_name, texts, output_path=None)` → returns rendered PIL Image
**Template discovery:** `load_template(genre, template_name)` — loads YAML + PNG pairs from `genre_packs/{genre}/assets/documents/`

## Wiring Plan

The orchestrator currently handles:
- Narrator agent output → narrative text
- Combat agent output → combat state
- NPC agent output → dialogue
- World state patches → JSON state updates

**For 36-2, add:**
1. **DocumentEvent model** (pydantic) in `sidequest/game/document_event.py`
   - Fields: genre, template_name, title, body_text, extra_metadata (dict)
   - Optional field tracking which agent/character spawned the event

2. **SceneInterpreter enhancement** (`sidequest/scene_interpreter.py`)
   - Add `extract_documents()` method to detect document markers in narrator prose
   - Markers: e.g. `[RENDER:scroll:"Royal Decree"]` or narrative text hints like "finds a scroll with the following text"
   - Parse out title, template type, body content

3. **Orchestrator enhancement** (`sidequest/orchestrator.py`)
   - Add method: `_render_document(event: DocumentEvent) → Path` — calls renderer, saves output
   - Modify message handling to preserve document payloads through to client
   - Async task queue for background rendering (optional, but helps pacing)

4. **Message model enhancement** (`sidequest/game/message_composer.py` or new)
   - Extend message structure: `{ text: str, document?: { path, template, title } }`
   - Client/TUI uses document path for inline image display

## Sm Assessment

Setup complete. Story 36-2 is ready for RED phase.

## TEA Assessment

**Tests Required:** Yes
**Test Files:** `tests/test_document_event.py` — 21 tests across 4 ACs
**Status:** GREEN (all 21 pass)
**Handoff:** To Dev for implementation

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/game/document_event.py` — DocumentEvent and DocumentPayload models
- `sidequest/scene_interpreter.py` — extract_documents() and strip_document_markers()
- `sidequest/orchestrator.py` — _render_document() wiring

**Tests:** 21/21 passing (GREEN)
**Branch:** feat/36-2-doc-renderer-game-loop (pushed)

## Architect Assessment (spec-check)

**Spec Alignment:** Aligned (2 trivial cosmetic mismatches)
**Decision:** Proceed to review

## TEA Assessment (verify)

**Phase:** finish
**Status:** GREEN confirmed
**Overall:** simplify: applied 2 fixes

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean | 21/21 pass, ruff clean | N/A |

All received: Yes

## Reviewer Assessment

**Verdict:** APPROVED

No blocking issues. No MEDIUM issues.

| Severity | Issue | Location | Note |
|----------|-------|----------|------|
| [LOW] | `_render_document(self, event)` parameter untyped | `orchestrator.py:1137` | Duck typing avoids circular import |
| [LOW] | `import uuid` inside method body | `orchestrator.py:1143` | Functional |
| [LOW] | Sync `render_document()` in async method | `orchestrator.py:1145` | AC allows sync. PIL ~50ms. |
| [LOW] | Mutable default `{}` on extra_metadata | `document_event.py:37` | Pydantic v2 safe |

**AC Verification:** All 5 ACs PASS
**Test results:** 21 passed, 0 failed (0.12s). 0 lint errors.
**Handoff:** To Captain Carrot for finish-story. Last story of epic 36.

## Delivery Findings

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

### Dev (implementation)
- No upstream findings during implementation.

### TEA (test design)
- **Question** (non-blocking): Wiring plan mentions async task queue as optional. Tests assume sync. *Found by TEA during test design.*

## Design Deviations

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

### Dev (implementation)
- No deviations from spec.

### TEA (test design)
- **Document marker format simplified**
  - Spec source: session file, Wiring Plan item 2
  - Spec text: "Markers: e.g. `[RENDER:scroll:\"Royal Decree\"]` or narrative text hints"
  - Implementation: Tests use `[DOCUMENT:template:"title"] body [/DOCUMENT]` format
  - Rationale: XML-like open/close tags cleanly delimit body text
  - Severity: minor
  - Forward impact: none

### Architect (reconcile)
- No additional deviations found.