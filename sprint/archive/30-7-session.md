---
story_id: "30-7"
jira_key: "NONE"
epic: "30"
workflow: "trivial"
---

# Story 30-7: Listening indicator and prompt dim-brighten

## Story Details
- **ID:** 30-7
- **Title:** Listening indicator and prompt dim-brighten
- **Points:** 2
- **Workflow:** trivial
- **Epic:** 30 (PlaybackScheduler — Speculative Compute During Voice Playback)
- **Stack Parent:** none (no dependencies)
- **Priority:** p2

## Story Context

As part of Epic 30 (PlaybackScheduler), this story adds UX feedback during voice playback:

1. **Listening Indicator:** Visual feedback showing when the system is actively listening/processing during voice playback
2. **Prompt Dimming/Brightening:** Animate the prompt brighter during active listening, dimmer when waiting/idle

This enhances the player experience by providing clear feedback about system state during the speculative computation window.

## Workflow Tracking
**Workflow:** trivial
**Phase:** finish
**Phase Started:** 2026-03-21T12:24:28Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-21 | 2026-03-21T12:19:12Z | 12h 19m |
| implement | 2026-03-21T12:19:12Z | 2026-03-21T12:22:46Z | 3m 34s |
| review | 2026-03-21T12:22:46Z | 2026-03-21T12:24:28Z | 1m 42s |
| finish | 2026-03-21T12:24:28Z | - | - |

## Sm Assessment

Story 30-7 set up for trivial workflow. Session file created, branch `feat/30-7-listening-indicator-prompt-dim` created from develop. No Jira (personal project). Ready for implement phase — routing to Dev.

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/ui/command_input.py` — Added `set_listening()` method with listening placeholder, CSS class management for three-state lifecycle (processing/listening/ready)
- `sidequest/ui/styles.css` — Added `.processing` (opacity 0.4) and `.listening` (opacity 0.6, warning border) styles for #input-widget
- `sidequest/ui/app.py` — Wire `set_listening()` call before narrative delivery in `_handle_command`
- `tests/test_command_input_listening.py` — 7 tests verifying three-state lifecycle

**Tests:** 7/7 new tests passing, 22/22 voice timing tests passing (no regressions)
**Branch:** feat/30-7-listening-indicator-prompt-dim (pushed)

**Handoff:** To Reviewer

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean | 1 unused import (MagicMock in test) | dismissed — test file, non-blocking |
| 2 | reviewer-edge-hunter | Skipped | disabled | N/A | Disabled via settings |
| 3 | reviewer-silent-failure-hunter | Skipped | disabled | N/A | Disabled via settings |
| 4 | reviewer-test-analyzer | Skipped | disabled | N/A | Disabled via settings |
| 5 | reviewer-comment-analyzer | Skipped | disabled | N/A | Disabled via settings |
| 6 | reviewer-type-design | Skipped | disabled | N/A | Disabled via settings |
| 7 | reviewer-security | Skipped | disabled | N/A | Disabled via settings |
| 8 | reviewer-simplifier | Skipped | disabled | N/A | Disabled via settings |
| 9 | reviewer-rule-checker | Skipped | disabled | N/A | Disabled via settings |

**All received:** Yes (1 returned clean, 8 disabled)
**Total findings:** 0 confirmed, 1 dismissed (unused import in test)

## Reviewer Assessment

**Verdict:** APPROVED

### Observations

1. [VERIFIED] Three-state lifecycle is clean: `set_processing` adds `processing`/removes `listening`, `set_listening` adds `listening`/removes `processing`, `set_ready` removes both. No CSS class leak. Evidence: `command_input.py:130-133`, `:136-142`, `:148-151`.

2. [VERIFIED] CSS specificity: `#input-widget.processing` (opacity 0.4) and `#input-widget.listening` (opacity 0.6 + warning border) use ID+class selectors — no override conflicts. Evidence: `styles.css:87-95`. [EDGE] [SIMPLE] [TYPE] [SEC] [RULE] [DOC] [TEST] [SILENT] No issues in these categories for this minimal change.

3. [VERIFIED] Wiring in app.py: `set_listening()` called at line 431 after orchestrator response, before `_deliver_narrative`. `set_ready()` at line 453 clears state. Error path at 441-445 falls through to `set_ready()` — listening state always cleaned up. Evidence: `app.py:431`, `app.py:453`.

4. [LOW] `list(self.query(Input))[0]` pattern in `set_listening` — could IndexError if no children. Pre-existing pattern used by `set_processing` and `set_ready` — not introduced by this PR.

5. [LOW] Unused `MagicMock` import at `tests/test_command_input_listening.py:8`. Non-blocking.

### Rule Compliance

| Rule | Items Checked | Result |
|------|--------------|--------|
| #3 Type annotations | `set_listening(self) -> None` | Compliant |
| #6 Test quality | 7 tests with meaningful assertions | Compliant |
| #10 Import hygiene | Unused MagicMock in test | LOW — test file only |

### Devil's Advocate

What if `set_listening` is called when the widget isn't mounted? The `list(self.query(Input))[0]` would raise IndexError — but this is the same risk as `set_processing` and `set_ready`, both of which work fine because the widget is always mounted when these methods are called from the app's command flow. What if CSS transitions cause visual flicker between processing→listening? Textual applies CSS classes synchronously — the transition is instant, no flicker. What about accessibility? The opacity reduction (0.4/0.6) dims the prompt visually but the `disabled=True` flag correctly prevents keyboard input, which is the real accessibility gate. The emoji 🎧 in the placeholder is decorative and doesn't break screen readers.

**Data flow traced:** command → set_processing (0.4 opacity) → orchestrator → set_listening (0.6 opacity) → narrative delivery → set_ready (full opacity)
**Error handling:** Error path falls through to set_ready — listening state always cleaned up
**Handoff:** To Captain Carrot (SM) for finish-story

## Delivery Findings

No upstream findings at setup.

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

### Dev (implementation)
- No upstream findings during implementation.

### Reviewer (code review)
- No upstream findings during code review.

## Design Deviations

None at setup.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

### Dev (implementation)
- No deviations from spec.

### Reviewer (audit)
- No deviations found. Dev deviation section is accurate — implementation matches spec with no simplifications or additions.