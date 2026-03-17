---
story_id: "8-9"
jira_key: "MSSCI-8-9"
epic: "MSSCI-8"
workflow: "playtest-review"
---

# Story 8-9: Playtest review - image generation integration

## Story Details
- **ID:** 8-9
- **Jira Key:** MSSCI-8-9
- **Epic:** MSSCI-8 (Interactive Playtesting & UX Review)
- **Workflow:** playtest-review
- **Stack Parent:** 8-6 (feat/8-6-playtest-character-creation)
- **Points:** 2
- **Priority:** p1

## Acceptance Criteria

1. UX Designer tests whether any image/visual content appears during gameplay via `/pf-playtest --ux-review`
2. Architect assesses the renderer pipeline's CLI compatibility (does it fire at all in CLI mode?)
3. Dev implements feasible improvements (could be as simple as printing image descriptions to terminal)
4. Verification confirms improvements work as expected
5. All existing tests still pass

## Image Generation Integration Context

The renderer pipeline was hooked up in story 7-10:
- **SceneInterpreter** interprets narrator responses into StageCues
- **RenderQueue** submits cues to the renderer
- **ImagePanel** is a Textual TUI widget — NOT available in CLI mode
- The CLI game loop in `main.py` doesn't have any image display capability
- The orchestrator DOES call `scene_interpreter.interpret()` and `render_queue.submit()` in `handle_player_input()`
- But the renderer is only passed if one exists — CLI mode may not have one

Key question: Does the image pipeline fire at all in CLI mode, and if not, what would it take to surface images in the terminal?

Key files:
- `sidequest/orchestrator.py` — render_queue usage in handle_player_input
- `sidequest/scene_interpreter.py` — StageCue generation
- `sidequest/renderer/` — renderer pipeline
- `sidequest/ui/image_panel.py` — Textual widget (TUI only)
- `sidequest/main.py` — CLI game loop

## Workflow Tracking

**Workflow:** playtest-review
**Phase:** setup
**Phase Started:** 2026-03-16T12:45:00Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-16T12:45:00Z | - | - |
| playtest | - | - | - |
| triage | - | - | - |
| fix | - | - | - |
| verify | - | - | - |
| review | - | - | - |
| finish | - | - | - |

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

No upstream findings

## Impact Summary

**Upstream Effects:** No upstream effects noted
**Blocking:** None

## Design Deviations

Agents log spec deviations as they happen — not after the fact.
Each entry: what was changed, what the spec said, and why.

No design deviations yet

## Team Assignments

### Playtest Phase
**Lead:** UX-Designer (Klinger)
**Task:** Run `/pf-playtest --ux-review` with gameplay-focused playbook, capture whether any image/visual content appears during scene transitions and narrative moments

### Triage Phase
**Lead:** Architect (Hot Lips)
**Task:** Assess renderer pipeline's CLI compatibility, determine if StageCues are being generated and submitted to RenderQueue
**Teammates:** UX-Designer (Klinger) — clarify what visual output user expects via SendMessage

### Fix Phase
**Lead:** Dev (Winchester)
**Task:** Implement CLI-compatible image output (e.g., image descriptions, ASCII art, or frame-buffer text rendering)
**Teammates:** Architect (Hot Lips) — validate approach via SendMessage

### Verify Phase
**Lead:** UX-Designer (Klinger)
**Task:** Re-run playtest to confirm image output appears during gameplay, no regressions

### Review & Finish
**Lead:** Reviewer (Potter)
**Task:** Code review and approval
