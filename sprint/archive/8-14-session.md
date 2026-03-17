---
story_id: "8-14"
jira_key: "MSSCI-8-14"
epic: "8"
workflow: "playtest-review"
---
# Story 8-14: TUI integration: image panel renders on scene transitions

## Story Details
- **ID:** 8-14
- **Jira Key:** MSSCI-8-14
- **Workflow:** playtest-review
- **Stack Parent:** 8-12 (feat/8-12-tui-game-loop) - TUI integration: game loop in SidequestApp
- **Points:** 3
- **Priority:** p1

## Workflow Tracking
**Workflow:** playtest-review
**Phase:** finish
**Phase Started:** 2026-03-16T21:25:07Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-16T20:55:22Z | - | - |

## Story Context

Integrate the ImagePanel widget to display images on scene transitions. When the SceneInterpreter generates StageCues (which include image URLs), the ImagePanel should fetch and render those images in the TUI. This story connects the narrative generation (image generation as StageCues) to the visual presentation layer.

### Acceptance Criteria
1. ImagePanel widget is integrated into the SidequestApp game layout
2. ImagePanel correctly receives and displays image URLs from StageCues
3. Images render properly during scene transitions (exploration and combat)
4. Image loading is non-blocking — the game loop continues while images fetch
5. Fallback behavior when image generation fails (e.g., offline, API error)
6. UX Designer playtests the image rendering during scene transitions
7. All tests pass

### Key Files
- sidequest/main.py — SidequestApp layout integration
- sidequest/tui/ — ImagePanel widget and integration
- sidequest/agents/scene_interpreter.py — StageCues generation
- sidequest/game/state.py — GameState for image persistence

### Context from 8-12 (Dependency)
Story 8-12 (TUI integration: game loop in SidequestApp) establishes the core game loop and layout structure in the TUI. This story builds on that to add image panel rendering within that established layout.

### Story Setup Notes
- Parent story 8-12 already merged: feat/8-12-tui-game-loop
- This story stacks on 8-12, so the feature branch will be based on that branch
- ImagePanel may already exist as a widget; integration is the focus
- StageCues should already include image generation; this story connects them to display

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

### UX Designer Playtest — Image Panel (2026-03-16)

**Tests:** 114/114 passing (image_panel: 23, textual_app: 27, responsive_layout: 44, renderer_pipeline: 20)

1. **[Gap / blocking]** Render callback not wired to ImagePanel.
   - `orchestrator.py:291-292`: The `_on_render_complete` callback is a no-op `pass` with comment `# ImagePanel wired at UI layer`.
   - `app.py`: The UI layer **never actually wires it**. `_handle_command()` (line 204-229) gets the orchestrator response and appends narrative, but never calls `scene_interpreter.interpret()` or forwards `RenderResult` to `ImagePanel.display_render_result()`.
   - **Result:** Images will never appear in the TUI during gameplay. The pipeline works up to the render queue callback, but the last mile is disconnected.
   - **Fix needed:** Either (a) pass the app's ImagePanel ref into the orchestrator's render callback, or (b) have `_handle_command` call `scene_interpreter.interpret()` on the response and render images directly via the panel.

2. **[Gap / blocking]** No `SceneInterpreter` usage in TUI path.
   - The CLI `main.py:23-45` calls `display_scene_cues()` which runs `interpreter.interpret()`. The TUI `app.py` has no equivalent — scene cues are never extracted from orchestrator responses in the Textual code path.
   - The orchestrator's `handle_player_input()` does emit cues to the render queue (line 368-375), but the queue's callback is a no-op (finding #1).

3. **[Improvement / non-blocking]** Placeholder text is generic — "No scene image loaded" could be more thematic.
   - Consider genre-aware placeholder text (e.g., "The mists obscure the view..." for low_fantasy) or a dim icon/border treatment to match the game's tone.

4. **[Improvement / non-blocking]** Image panel only visible at WIDE (≥120 cols).
   - `responsive.py:27`: `image-panel` is only in the `WIDE_MIN` tier. Many terminal windows are 80-100 cols wide (MEDIUM tier), so players will rarely see images.
   - Consider adding image-panel to the MEDIUM tier, or making it a collapsible overlay rather than a fixed layout panel.

5. **[Improvement / non-blocking]** No loading/in-progress indicator while images render.
   - Image rendering is async (non-blocking — AC #4 ✓), but the panel shows either the old image or placeholder with no visual feedback that a new image is being generated.
   - Suggestion: Add a `loading` reactive state that shows a spinner or "Rendering scene..." text while the render queue processes a cue.

6. **[Improvement / non-blocking]** CSS `max-height: 10` is very small for image display.
   - `styles.css:34`: 10 rows is sufficient for text fallback descriptions but cramped for imgcat images. iTerm2 imgcat images auto-scale, but 10 rows limits the visual impact.
   - Consider `max-height: 20` or `height: 1fr` with a min-height, especially at WIDE widths where screen real estate allows it.

7. **[Improvement / non-blocking]** No scene transition animation or visual indicator.
   - When a new image arrives, it silently replaces the old one. A brief flash, border color change, or "New scene" label would help players notice the transition.

8. ~~**[Question / non-blocking]** Dual imgcat implementations~~ — **RESOLVED by 2599c80**: Shared `ui/imgcat.py` extracted.

### UX Designer Verification — Post-Fix (2026-03-16, commit 2599c80)

**Tests:** 2676/2676 passing (full suite, zero regressions)

**Resolved by 2599c80:**
- [x] Finding #1: Render callback wired — `RenderResultReady` message + `on_render_result_ready` handler in app.py
- [x] Finding #5: Loading indicator — `loading` reactive state shows "Rendering scene image..."
- [x] Finding #6: CSS max-height bumped to 20
- [x] Finding #8: Shared imgcat utility extracted to `ui/imgcat.py`

**New findings from verification:**

9. **[Gap / blocking]** `render_queue.submit(cue)` not awaited at `orchestrator.py:378`.
   - `submit()` is `async def` but called without `await` on line 378: `self.render_queue.submit(cue)`.
   - This creates a coroutine object that is immediately garbage-collected. Cues are **never enqueued**.
   - Would produce a "RuntimeWarning: coroutine was never awaited" at runtime.
   - **Fix:** Change to `await self.render_queue.submit(cue)`

10. **[Gap / blocking]** `render_queue.start()` never called in TUI path.
    - `orchestrator.start()` at line 319-322 only boots agent sessions. It does NOT call `self.render_queue.start()`.
    - Without `start()`, the background worker task (`_worker`) is never created. Even if cues were enqueued (see #9), nothing would process them.
    - **Fix:** Add `if self.render_queue: await self.render_queue.start()` to `orchestrator.start()`

11. **[Gap / blocking]** Cross-event-loop threading issue.
    - `_handle_command` calls orchestrator via `asyncio.to_thread(lambda: asyncio.run(...))`, creating a **separate temporary event loop** in a worker thread.
    - The render queue's `asyncio.Queue` and worker task live in the Textual app's main event loop.
    - Calling `render_queue.submit()` from the temporary event loop would raise or silently fail because the Queue belongs to a different loop.
    - **Fix:** Either (a) emit `RenderResultReady` directly from `_handle_command` after getting the response (bypassing the queue entirely for TUI), or (b) use `call_soon_threadsafe` to bridge the event loops.

**Summary:** The wiring from commit 2599c80 correctly adds the message→handler path (`RenderResultReady` → `on_render_result_ready` → `ImagePanel.display_render_result`). Findings #9-11 about the render queue are valid bugs in the CLI-path queue code, but **mitigated for the TUI** by `_render_scene_images()` (app.py:242-266) which bypasses the queue entirely and renders directly in the TUI event loop.

**Remaining non-blocking improvements (from original playtest, still open):**
- Finding #3: Genre-themed placeholder text
- Finding #4: Image panel visibility at MEDIUM widths
- Finding #7: Scene transition visual indicator

### UX Designer Exploratory Pass — Broader TUI Experience (2026-03-16)

**Scope:** Everything outside the image pipeline — messages, layout, combat, character creation, narrative, save/load.

#### Character Creation (Strong)
- The genre pack writing is excellent — evocative, immersive, proper low-fantasy tone.
- The 5-scene flow (origins → crucible → companion → the_road → confirmation) is well-paced.
- Scene progress indicator ("Scene 2 of 5") and back navigation work correctly.
- Freeform input respects `allows_freeform` on each scene.
- Confirmation screen properly interpolates {name}, {race}, {class} and shows generated stats.

12. **[Improvement / non-blocking]** Character creation: no keyboard focus on choice buttons.
    - After entering a name, choices render as full-width buttons. The user can click them but there's no keyboard-only way to select a choice without the freeform input. Freeform accepts a number (line 141-147), which is a good workaround, but it's not immediately obvious.
    - Suggest: Focus the first choice button after render, or add a hint like "Type a number or click a choice."

13. **[Improvement / non-blocking]** Character creation: Escape cancels without confirmation.
    - Pressing Escape calls `self.dismiss(None)` instantly (line 277). If the user is 4 scenes deep, they lose all progress with no "Are you sure?" prompt.
    - Minor but could frustrate players who accidentally hit Escape.

#### Narrative Panel (Good, with room for improvement)

14. **[Improvement / non-blocking]** Narrative messages lack visual hierarchy.
    - All messages use the same `[bold]{speaker}:[/bold] {text}` format (app.py:284-285). DM narration, player commands, and system messages look nearly identical.
    - Player input ("you:") should be visually distinct from DM narration ("dm:") — different color, indentation, or styling would make the log much easier to scan.
    - Suggest: `you:` in green, `dm:` in yellow, `system:` in dim/italic.

15. **[Improvement / non-blocking]** "The DM considers..." message never clears.
    - When a command is submitted, `on_command_input_submitted` appends "[dim italic]The DM considers...[/dim italic]" (app.py:206). After the response arrives, the DM narration is appended below it but the "considers" line stays permanently in the log.
    - This clutters the narrative over time. Consider removing or replacing it when the response arrives, or using a status bar/spinner instead of a narrative entry.

16. **[Improvement / non-blocking]** No visual separation between turns.
    - The narrative panel is a continuous RichLog with no dividers between player turns. After several exchanges, it becomes a wall of text.
    - Suggest: Add a dim horizontal rule or blank line between turns for readability.

#### Combat UX (Functional, some gaps)

17. **[Gap / non-blocking]** ActionBar button press uses `input_widget.value` + `action_submit`.
    - `action_bar.py:68-69` sets `input_widget.value = f"/{action}"` then calls `input_widget.action_submit()`. But `CommandInput` doesn't have an `action_submit` method — it's `submit_command()` or relies on the inner Input's submit event.
    - This means clicking combat action buttons may silently fail. Should be `input_widget.submit_command(f"/{action}")`.

18. **[Improvement / non-blocking]** Turn order display lacks visual polish.
    - `turn_order.py:46`: Current combatant marker is `">> "` — functional but basic.
    - Suggest: Bold the current combatant's name, dim inactive combatants, and use a more distinctive marker like `►`.

19. **[Improvement / non-blocking]** No visual feedback for combat outcomes in the narrative.
    - `combat_narrative.py` has well-designed formatters (`format_damage`, `format_healing`, `format_indicator`) but they're not called from the TUI's `_handle_command`. The raw DM response text is appended as-is.
    - The formatted combat events would be much more engaging — red damage numbers, yellow crits, cyan dodges. Worth wiring them in.

#### Party Status Panel (Functional)

20. **[Improvement / non-blocking]** HP bars don't show color coding.
    - `party_status.py:62-65` uses `ProgressBar` but doesn't set a color based on HP percentage. A character at 20% HP looks the same as one at 100%.
    - Suggest: Green ≥50%, yellow 25-50%, red <25%.

#### Session Picker / Save-Load (Functional, one concern)

21. **[Improvement / non-blocking]** Session picker renders session list both as text AND as mounted children.
    - `session_picker.py:215-227` calls `list_widget.update(self._build_session_text())` (sets the Static's text) and then also `list_widget.mount(Static(text, classes="session-item"))` for each session.
    - This creates duplicate content — the parent Static's render text AND mounted child Statics both show.
    - Should pick one approach. Mounted children are better for click handling.

22. **[Improvement / non-blocking]** No selection highlight in session picker.
    - `_selected_index` tracks which session is selected (line 144), but nothing visually highlights the selected entry. Arrow key navigation would update the index but the user can't see which session is selected.
    - The Load button loads `_sessions[_selected_index]` but there's no keyboard nav or visual selection feedback.

#### Layout & Responsive (Solid)

23. **[Observation / non-blocking]** Audio status always shows "■ Stopped" since voice synthesis isn't wired.
    - This is expected for now, but consider hiding the audio status widget entirely when no audio backend is configured, rather than showing a permanently "Stopped" indicator.

24. **[Observation / non-blocking]** `quest-log` empty state "No quests yet" persists even during active gameplay until the world_state agent explicitly pushes quest updates. This is correct behavior but may feel empty early in a session. A genre-themed empty state like "Your story is yet unwritten..." would add flavor.

### Reviewer (code review)

- **Improvement** (non-blocking): Silent exception swallowing in `_render_scene_images` — `except Exception: return` on `interpret()` (app.py:257) and `except Exception: panel.loading = False` on `render()` (app.py:265) provide no logging. Affects `sidequest/ui/app.py` (add `logging.getLogger` calls in both handlers). *Found by Reviewer during code review.*

- **Improvement** (non-blocking): `on_render_complete` callback typed as `Callable[[Any], Awaitable[None]]` — should be `Callable[[RenderResult], Awaitable[None]]` for type safety. Affects `sidequest/orchestrator.py:201` (tighten type annotation). *Found by Reviewer during code review.*

- **Improvement** (non-blocking): No dedicated tests for new `imgcat.py` shared utility module or `_render_scene_images` integration method. Existing component tests pass but wiring-level coverage is absent. Affects `tests/` (add test_imgcat.py and expand test_tui_game_loop.py). *Found by Reviewer during code review.*

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean | 4 unused imports (lint) | confirmed 1 (lint), dismissed 0, deferred 0 |
| 2 | reviewer-edge-hunter | Yes | findings | 5 | confirmed 0, dismissed 4 (see rationale below), deferred 1 |
| 3 | reviewer-silent-failure-hunter | Yes | findings | 5 | confirmed 2, dismissed 3 (pre-existing code), deferred 0 |
| 4 | reviewer-test-analyzer | Yes | findings | 9 | confirmed 3, dismissed 3 (low-value), deferred 3 |
| 5 | reviewer-comment-analyzer | Yes | clean | none | N/A |
| 6 | reviewer-type-design | Yes | findings | 2 | confirmed 1, dismissed 1 (defensive coding, acceptable), deferred 0 |
| 7 | reviewer-security | Yes | clean | none | N/A |
| 8 | reviewer-simplifier | Yes | findings | 3 | confirmed 0, dismissed 2 (intentional architecture), deferred 1 |

**All received:** Yes
**Total findings:** 7 confirmed, 10 dismissed (with rationale), 5 deferred

### Dismissal Rationale

- **[EDGE] Loading never reset on success path**: Loading IS reset via the message chain — `post_message(RenderResultReady)` → `on_render_result_ready` → `display_render_result` → `display_image` which always sets `self.loading = False`. Verified all paths through `display_image` reset loading.
- **[EDGE] query_one unguarded / NoMatches risk**: Textual's `display = False` hides widgets but doesn't remove them from the DOM tree. `query_one` still finds hidden widgets. The responsive layout never removes `#image-panel`.
- **[EDGE] on_render_result_ready handler unguarded**: Same reason — widget is always in DOM.
- **[EDGE] Stale callback race condition**: Render queue is never started in TUI mode; the callback is dead infrastructure (see simplifier). No race possible.
- **[SILENT] orchestrator.py:379 bare except pass**: Pre-existing code, not introduced by this PR.
- **[SILENT] RenderQueue worker bare except**: Pre-existing code.
- **[SIMPLE] render queue created but never started in TUI**: Intentional — TUI bypasses queue via `_render_scene_images`. Queue exists for CLI path.
- **[SIMPLE] _post_render_result is dead code**: Forward-compatible plumbing for when renderer is wired in TUI. Acceptable infrastructure investment.
- **[TYPE] isinstance check in _post_render_result**: Defensive coding against loose `Any` type — acceptable given the callback boundary.
- **[TEST] RenderResultReady message tests, on_render_complete=None tests**: Low value — trivial Textual Message subclass and None-default parameter.

## Design Deviations

Agents log spec deviations as they happen — not after the fact.
Each entry: what was changed, what the spec said, and why.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

### Reviewer (audit)

- **Queue bypass architecture**: AC says "Images render properly during scene transitions" — implementation bypasses the async RenderQueue entirely for TUI, rendering directly in `_render_scene_images`. This is a sound architectural decision given the cross-event-loop threading issue (documented in UX Designer finding #11). → **ACCEPTED by Reviewer: Queue bypass is the correct solution for cross-loop safety. The queue remains available for CLI mode.**

- **No undocumented deviations found.** UX Designer findings #9-11 thoroughly documented the queue-related issues and the bypass rationale.

## Reviewer Assessment

**Verdict:** APPROVED

**Review Checklist:**
- [x] Subagent completion gate passed: All 8 rows filled, all findings decided
- [x] 10+ observations made (see below)
- [x] Data flow traced: narrative text → SceneInterpreter.interpret() → StageCue[] → renderer.render() → RenderResult → post_message(RenderResultReady) → on_render_result_ready → ImagePanel.display_render_result → display_image (safe: all in TUI event loop)
- [x] Wiring: UI→backend connections verified — RenderResultReady message correctly routed via Textual's message system
- [x] Pattern observed: Good — shared imgcat.py extraction eliminates duplication at `sidequest/ui/imgcat.py` (consolidates `renderer/display.py` and `image_panel.py` implementations)
- [x] Error handling: `_render_scene_images` has 3 guard clauses + 2 exception handlers. Failures are silent but non-blocking (AC #4). `display_image` resets loading on all error paths.
- [x] Security analysis: Clean — image data is base64-encoded into escape sequences, no injection vectors. Magic byte validation is standard practice.
- [x] Hard questions: Loading state reset verified through message chain. No race conditions possible (render queue never started in TUI). Responsive layout doesn't remove widgets from DOM.
- [x] Subagent findings incorporated: [SILENT] silent exceptions confirmed, [TYPE] loose callback type confirmed, [TEST] missing coverage confirmed. All tagged.
- [x] Judgment: No Critical/High issues. APPROVE.

**Observations:**

1. [VERIFIED] Data flow from narrative → ImagePanel is end-to-end correct in TUI mode via `_render_scene_images` bypass
2. [EDGE] Loading state reset verified through message chain — `post_message(RenderResultReady)` → `display_render_result` → `display_image` always resets `loading=False`. Fragile implicit coupling but functional. Dismissed as bug — confirmed as design pattern at `image_panel.py:62`.
3. [VERIFIED] imgcat.py consolidation is correct — `validate_image` gained empty-data check that `image_panel._validate_image` lacked
4. [DOC] All comments and docstrings accurate — "bypasses the async render queue" explanation at `app.py:217-218` correctly describes the cross-loop architecture. Clean.
5. [SEC] Security clean — image data base64-encoded into escape sequences at `imgcat.py:42-48`, no injection vectors. Magic byte validation at `imgcat.py:29-33` is standard practice.
6. [SILENT] `_render_scene_images` interpret() exception silently swallowed at `app.py:257` — should log
7. [SILENT] `_render_scene_images` render() exception only resets loading at `app.py:265` — should log
8. [TYPE] `Callable[[Any], Awaitable[None]]` at `orchestrator.py:201` — should be `Callable[[RenderResult], ...]`
9. [TEST] No tests for `imgcat.py` shared utility or `_render_scene_images` integration
10. [SIMPLE] `_post_render_result` callback at `app.py:317-320` is dead infrastructure in TUI mode (render queue never started). Dismissed — intentional forward-compatible plumbing.

| Severity | Issue | Location | Action |
|----------|-------|----------|--------|
| [LOW] | Silent exception in interpret() | app.py:257 | Add logging |
| [LOW] | Silent exception in render() | app.py:265 | Add logging |
| [LOW] | Loose callback type annotation | orchestrator.py:201 | Tighten to RenderResult |
| [MEDIUM] | No tests for imgcat.py shared module | tests/ | Add test_imgcat.py |
| [LOW] | 4 unused imports in test files | tests/ | Lint cleanup |

**No blocking issues.** All confirmed findings are LOW/MEDIUM severity improvements — good candidates for future polish stories.

**Handoff:** To Hawkeye (SM) for finish-story