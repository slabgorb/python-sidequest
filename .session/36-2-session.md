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
**Phase:** setup
**Phase Started:** 2026-03-22T22:00:00Z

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

## Delivery Findings

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

## Design Deviations

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->
