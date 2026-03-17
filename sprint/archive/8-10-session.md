---
story_id: "8-10"
jira_key: "MSSCI-8-10"
epic: "8"
workflow: "playtest-review"
---

# Story 8-10: Playtest review: full end-to-end coherence

## Story Details
- **ID:** 8-10
- **Jira Key:** MSSCI-8-10
- **Epic:** 8 (Interactive Playtesting & UX Review)
- **Workflow:** playtest-review
- **Points:** 3
- **Priority:** p0
- **Stack Parent:** none (depends on 8-7, 8-8, 8-9 — all completed)

## Story Context

**Goal:** Run a full end-to-end playtest of the sidequest game to assess overall coherence — does the game hold together from character creation through gameplay, combat, NPC interactions, and session persistence?

This is the capstone playtest story for the interactive playtesting epic. Previous stories validated:
- 8-6: Character creation flow (character builder, genre pack integration)
- 8-7: Exploration game loop (intent routing, narrator, world state)
- 8-8: Combat loop (combat agent, turn-based mechanics)
- 8-9: Image generation integration (scene interpretation, visual coherence)

Story 8-10 runs an integrated playtest that exercises ALL subsystems in sequence to identify any integration gaps, state persistence issues, or UX incoherence across the full game lifecycle.

## Workflow Tracking

**Workflow:** playtest-review
**Phase:** setup
**Phase Started:** 2026-03-16T19:07:33Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-16T19:07:33Z | - | - |

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

### UX Designer — E2E Playtest (2026-03-16)

- **[Bug, blocking] F1: Game crashes on transition from character creation to gameplay.** `orchestrator.start()` is a sync method returning `None`, but `main.py:192` calls `await orchestrator.start()`, raising `TypeError: 'NoneType' object can't be awaited`. This blocks ALL gameplay — exploration, combat, NPC, save/load are unreachable.
- **[Gap, non-blocking] F2: No slash commands in game loop.** The game loop (`main.py:204-218`) only checks for quit/exit/q. No `/status`, `/save`, `/load`, `/help` commands exist. Players cannot check inventory or save mid-game.
- **[Improvement, non-blocking] F3: `console.clear()` between creation scenes erases previous context.** `main.py:114` clears screen before each scene. Slow readers lose prior narration. Consider scrolling instead.
- **[Improvement, non-blocking] F4: Character rejection loops awkwardly.** If a player rejects their character, the flow asks "Create another?" instead of re-running creation for the same slot.
- **[Gap, non-blocking] F5: No save on character creation completion.** No state is persisted after character creation. If the game crashes (as it does via F1), all creation work is lost.

**Character creation assessment:** Excellent. Narrative is atmospheric, choices map correctly to stats (Stone Halls → Dwarf, The Blade → Fighter), the old woman framing device maintains coherence across 4 scenes. Score: 9/10.

**Overall score:** 42/100 (heavily penalized by F1 blocking 60%+ of game). Character creation alone: ~80/100.

**Full report:** `.scratch/playtest-reports/2026-03-16T190800Z-low_fantasy-e2e.yaml`

### UX Designer — Verification Playtest (2026-03-16)

**All 3 fixes verified:**
- **F1 FIXED:** `orchestrator.start()` is now async. Game proceeds through opening narration, exploration, and combat without crashing.
- **F3 FIXED:** `console.rule()` separators replace `console.clear()`. Previous scene text preserved in scroll buffer.
- **F5 FIXED:** `~/.sidequest/saves/state.json` created immediately after character creation with correct data.

**Full gameplay walkthrough results:**
- Character creation: PASS (4 scenes, rule separators improve readability)
- Opening narration: PASS (~15s, excellent atmospheric writing)
- Exploration: PASS (~30s, rich NPC detail, scene cues rendered)
- Combat: PASS (~40s, turn-based with dice rolls, HP tracking, status tables)
- Quit: PASS (clean shutdown: "Ending session... Thanks for playing!")

**Post-fix score: 79/100** (up from 42/100)
- Responsiveness: 6/10 (30-45s per turn, architectural)
- Coherence: 9/10 (narrative consistency across all subsystems)
- Engagement: 9/10 (compelling scenarios, player agency)
- Polish: 7/10 (scene cue text truncation, location not updating)

**Minor observations (non-blocking):**
- Scene cue panel text gets truncated mid-sentence
- Location field stays "The crossroads outside a small village" even after entering village (world_state agent not patching location)
- F2 (slash commands) and F4 (character rejection UX) remain deferred

**Test suite: 2664 passed, 0 regressions**

**Verification report:** `.scratch/playtest-reports/2026-03-16T192200Z-low_fantasy-e2e-verify.yaml`

## Design Deviations

Agents log spec deviations as they happen — not after the fact.
Each entry: what was changed, what the spec said, and why.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

No design deviations.

## Architect Triage — Playtest Findings (2026-03-16)

### Summary

5 findings from UX Designer playtest. 1 blocking bug, 4 non-blocking improvements/gaps.
**Recommendation:** Fix F1 (blocking) + F3, F5 (low-risk, high-value). Defer F2, F4.

---

### F1: Game crashes on character-creation-to-gameplay transition
- **Severity:** BLOCKING — prevents all gameplay
- **Root cause:** `orchestrator.py:314` — `start()` is sync (returns `None`). `main.py:192` does `await orchestrator.start()`, causing `TypeError: 'NoneType' object can't be awaited`.
- **Why it exists:** `handle_player_input()` (line 356) is already `async`, so `_async_main` was written to await orchestrator methods. But `start()` was left as sync.
- **Fix:** Add `async` keyword to `Orchestrator.start()` → `async def start(self) -> None:`. The method body (iterating sessions, calling `session.start()`) doesn't need changes — it just needs to be awaitable.
- **Risk:** Minimal. `start()` has no callers outside `main.py`. Tests use orchestrator directly without calling `start()`.
- **Scope:** 1-line change in `orchestrator.py:314`.
- **VERDICT: FIX** (blocking, trivial)

### F2: No slash commands in game loop
- **Severity:** Non-blocking gap
- **Root cause:** `main.py:204-218` game loop only checks `quit/exit/q`. No command dispatcher.
- **Assessment:** This is a **feature gap**, not a bug. Adding `/status`, `/save`, `/help` requires designing a command dispatch system, help text, and per-command handlers. Estimated 5+ points of work.
- **VERDICT: DEFER** — out of scope for 3-point coherence story. Log as future backlog item.

### F3: console.clear() erases creation scene context
- **Severity:** Non-blocking UX improvement
- **Root cause:** `main.py:114` — `console.clear()` wipes terminal before each scene. Players who read slowly lose previous narration.
- **Fix:** Remove `console.clear()` and optionally add a `console.rule()` separator instead.
- **Risk:** None. Purely cosmetic. No test coverage on this line.
- **Scope:** 1-line change in `main.py:114`.
- **VERDICT: FIX** (trivial, improves coherence perception)

### F4: Character rejection asks "Create another?" instead of re-creating
- **Severity:** Non-blocking UX quirk
- **Root cause:** `main.py:154-164` — `character_creation_flow` always asks "Create another?" after each attempt. When a character is rejected (returns `None`), the player hasn't successfully created anyone yet, so the question is confusing.
- **Fix:** Only ask "Create another?" after a successful accept. On rejection, loop back silently.
- **Assessment:** Correct fix requires restructuring the while loop logic. Low priority — the current behavior works, it's just slightly awkward.
- **VERDICT: DEFER** — not a coherence issue, cosmetic UX. Low ROI for the refactor complexity.

### F5: No save after character creation
- **Severity:** Non-blocking gap
- **Root cause:** `main.py:187-192` — `GameState` is created with characters but never saved before entering the game loop. `_auto_save()` only triggers after `handle_player_input()`. If the game crashes (as it does via F1), all creation work is lost.
- **Fix:** Add `state.save()` call after `GameState(characters=characters)` in `_async_main()`, before `orchestrator.start()`.
- **Risk:** Minimal. Requires a save directory to be established — may need to create a default `~/.sidequest/saves/` path or pass `--save-dir` arg.
- **Scope:** 3-5 lines in `main.py` (create save dir, call `state.save()`).
- **VERDICT: FIX** (small effort, prevents data loss, directly supports coherence)

---

### Implementation Plan for Dev

**Priority order:**
1. **F1** — Fix `orchestrator.start()` async (MUST — unblocks all gameplay)
2. **F5** — Add post-creation save (prevents data loss)
3. **F3** — Remove `console.clear()` (1-line UX win)

**Files to modify:**
- `sidequest/orchestrator.py` (line 314 only)
- `sidequest/main.py` (lines 114, 187-192)

**Testing notes:**
- F1: The existing test suite (2663 passing) doesn't cover the `main.py` entry point. Dev should add a smoke test that instantiates Orchestrator and awaits `start()`.
- F3/F5: No existing test coverage on these paths. Manual verification via playtest sufficient.

**Deferred to backlog:**
- F2: Slash command system (new feature, ~5pt)
- F4: Character rejection UX (cosmetic, ~1pt)
