---
story_id: "8-23"
jira_key: ""
epic: "8"
workflow: "tdd"
---

# Story 8-23: Standardize save file format across entry points

## Story Details

- **ID:** 8-23
- **Epic:** 8 (Interactive Playtesting & UX Review)
- **Workflow:** tdd
- **Type:** bug
- **Points:** 3
- **Priority:** p1
- **Stack Parent:** none

## Problem Statement

Currently the save file format may differ between the CLI entry point and TUI entry point, causing inconsistencies in serialization, load compatibility, or schema versioning. This story standardizes the save format across both entry points to ensure consistent persistence behavior.

## Workflow Tracking

**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-17T10:48:34Z

### Phase History

| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-17 | - | - |

## Delivery Findings

### TEA (test design)
- **Gap** (non-blocking): CLI saves flat `state.json` with no metadata.json or subdirectory. TUI session picker requires subdirectory + metadata.json to discover saves. CLI saves are invisible to TUI. Affects `sidequest/main.py` and `sidequest/ui/session_picker.py`. *Found by TEA during test design.*
- **Gap** (non-blocking): Orchestrator `_sync_state()` writes `game_state.json` (different filename from `state.json` used by `save()`). Affects `sidequest/orchestrator.py:379-382`. *Found by TEA during test design.*
- **Gap** (non-blocking): No schema version in save format. No migration path for format changes. Affects `sidequest/game/state.py`. *Found by TEA during test design.*
- **Gap** (non-blocking): No genre info or timestamp in save files. Cannot determine which genre pack to reload. Affects `sidequest/game/state.py:48-53`. *Found by TEA during test design.*
- **Gap** (non-blocking): `autosave.json` is a dead path — TUI writes it at `ui/app.py:252` but nothing ever reads it. Affects `sidequest/ui/app.py`. *Found by Architect during analysis.*
- **Gap** (non-blocking): `NarrativeLog` JSONL expected by `SessionManager.load()` but never written during gameplay — dead integration. Affects `sidequest/game/session.py` and `sidequest/game/persistence.py`. *Found by Architect during analysis.*

### Reviewer (code review)
- **Gap** (non-blocking): All save() call sites in `sidequest/ui/app.py` (lines 138, 252, 346) and `sidequest/orchestrator.py` (lines 382, 502) lack error handling. Save failures crash the game loop or TUI silently. Affects `sidequest/ui/app.py` and `sidequest/orchestrator.py` (wrap in try/except, treat as best-effort). *Found by Reviewer during code review.*
- **Gap** (non-blocking): `list_sessions()` flat-file discovery returns `save_name: ""` which works in `_do_load()` only by Python Path coincidence (`Path / "" / x` == `Path / x`). Affects `sidequest/ui/session_picker.py:74,261` (add explicit empty-name handling). *Found by Reviewer during code review.*

## Design Deviations

### Dev (implementation)
- **list_sessions fallback:** Tests expected CLI flat saves to be discoverable by session picker. Instead of changing CLI to use subdirectory format, updated `list_sessions()` to also discover flat `state.json` files. Simpler, backwards-compatible.

---

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/game/state.py` - Added schema_version, saved_at, genre, entry_point fields; unified save()/to_json() via _stamp() helper
- `sidequest/ui/session_picker.py` - Updated list_sessions() to discover flat state.json files alongside subdirectory saves; broadened except clause; explicit empty save_name handling in _do_load()
- `sidequest/main.py` - Set genre and entry_point="cli" at GameState construction
- `sidequest/ui/app.py` - Set genre and entry_point="tui" at GameState construction
- `tests/test_save_format_standardization.py` - Tightened genre/entry_point assertions to check non-empty values; added genre/entry_point to test helper

**Tests:** 113/113 passing (GREEN) — 21 story tests + 92 save-related regression tests
**Branch:** feat/8-23-standardize-save-format (pushed)

**Reviewer Rejection Fixes (round 2):**
1. [HIGH] Populated genre and entry_point at CLI (main.py) and TUI (app.py) call sites
2. [HIGH] Tightened test assertions from `"genre" in data` to `data.get("genre")` (truthy check)
3. [MEDIUM] Explicit empty save_name handling in _do_load() instead of Path coincidence
4. [MEDIUM] Broadened except clause to catch TypeError/AttributeError in flat-file discovery

**Handoff:** To review phase

---

## TEA Assessment

**Tests Required:** Yes
**Reason:** Multiple format inconsistencies between CLI and TUI save paths

**Test Files:**
- `tests/test_save_format_standardization.py` - 21 tests covering canonical format, cross-entry-point compatibility, format completeness, orchestrator consistency, and edge cases

**Tests Written:** 21 tests covering 4 ACs
**Status:** RED (12 failing, 9 passing — ready for Dev)

**Failing tests require implementation of:**
1. `schema_version` field (integer) in GameState serialization
2. `saved_at` field (ISO timestamp) written on each save
3. `genre` field identifying active genre pack
4. `entry_point` field (cli/tui) for debugging
5. CLI saves using subdirectory structure compatible with session picker
6. `to_json()` including same metadata fields as `save()`

**Handoff:** To Dev for implementation

---

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean | 1 unused import (pytest) | dismissed 1 — unused import is test scaffolding, harmless |
| 2 | reviewer-edge-hunter | Yes | findings | 7 | confirmed 2, dismissed 4 (pre-existing/over-defensive), deferred 1 |
| 3 | reviewer-silent-failure-hunter | Yes | findings | 9 | confirmed 1, dismissed 2 (pre-existing code), deferred 6 (pre-existing save error handling) |
| 4 | reviewer-test-analyzer | Yes | findings | 9 | confirmed 2, dismissed 5 (low-confidence or style), deferred 2 |
| 5 | reviewer-comment-analyzer | Yes | findings | 3 | confirmed 1, dismissed 2 (low-value docstring nits) |
| 6 | reviewer-type-design | Yes | findings | 8 | confirmed 1, dismissed 5 (over-engineering for project stage), deferred 2 |
| 7 | reviewer-security | Yes | findings | 3 | dismissed 3 — local game, save dir is user-controlled, not a web service |
| 8 | reviewer-simplifier | Yes | findings | 3 | confirmed 1, dismissed 1 (docstring already updated), deferred 1 |

**All received:** Yes
**Total findings:** 8 confirmed, 22 dismissed (with rationale), 11 deferred (delivery findings)

### Finding Decisions Detail

**Confirmed:**
1. [EDGE] `genre` and `entry_point` fields declared but never populated by any caller — always empty strings. AC requires "entry_point field (cli/tui) for debugging" and "genre field identifying active genre pack." Empty fields defeat the purpose. `state.py:38-39`
2. [TEST] Tests for genre/entry_point (`test_save_file_contains_genre`, `test_save_file_contains_entry_point`) only assert key existence (`"genre" in data`), not meaningful values. Tests pass with empty strings, masking the implementation gap. `tests/test_save_format_standardization.py:119,129`
3. [EDGE] `list_sessions()` flat-file path: `save_name: ""` feeds into `_do_load()` where `saves_dir / "" / "state.json"` resolves to `saves_dir / "state.json"` by Python Path coincidence, not by design. `session_picker.py:74,261`
4. [SILENT] `list_sessions()` flat-file except clause catches only `json.JSONDecodeError, OSError` — but the character extraction comprehension on line 72 can raise `TypeError`/`AttributeError` if `characters` field is malformed. New code, new vector. `session_picker.py:72,76`
5. [SIMPLE] `_stamp()` uses `json.loads(self.model_dump_json())` — unnecessary JSON round-trip. `model_dump()` returns the same dict without serializing to string first. `state.py:59`
6. [DOC] Module docstring in session_picker.py still references "Story 4-13" only. The new flat-file discovery capability should be mentioned. `session_picker.py:1-5`
7. [TYPE] `saved_at: str = ""` default is empty string, but tests parse it with `datetime.fromisoformat()`. Empty string fails fromisoformat. Inconsistent contract. `state.py:37`
8. [TYPE] `entry_point: str` is stringly-typed — should be `Literal["cli", "tui", "discord", ""]` at minimum to constrain values. `state.py:39`

**Key Dismissals:**
- Security findings (symlinks, DoS via large JSON, path traversal): This is a local single-player game. Save directory is user-controlled. Threat model doesn't warrant these mitigations.
- Pre-existing error handling gaps (orchestrator _sync_state, app.py save calls): Not introduced by this PR. Captured as delivery findings.
- TypedDict for _stamp() return, GenreName newtype, datetime type for saved_at: Over-engineering for current project stage. These are refinements, not bugs.
- Edge-hunter findings about save() not creating parent dirs, saves_dir.is_dir() check: Pre-existing behavior, callers already create dirs.

## Design Deviations

### Reviewer (audit)
- **list_sessions fallback:** Dev chose flat-file discovery in list_sessions() instead of changing CLI to use subdirectory format. → ✓ ACCEPTED by Reviewer: Simpler approach, backwards-compatible with existing saves. The flat-file path works correctly for discovery. The accidental `save_name=""` load path is a minor concern but functional.
- **genre/entry_point not populated:** Spec (TEA assessment items 3-4) said "genre field identifying active genre pack" and "entry_point field (cli/tui) for debugging." Code adds the schema fields but never populates them at call sites. Not documented by TEA/Dev. Severity: HIGH — fields exist but are semantically dead. → ✓ RESOLVED in round 2: Dev populated both fields at CLI and TUI call sites.

## Reviewer Assessment

**Verdict:** REJECTED

| Severity | Issue | Location | Fix Required |
|----------|-------|----------|--------------|
| [HIGH] | [EDGE] `genre` and `entry_point` fields never populated — always empty strings. AC requires functional metadata, not just schema presence. | `state.py:38-39`, `main.py:216`, `app.py:343` | Set `entry_point="cli"` in main.py, `entry_point="tui"` in app.py and __main__.py. Set `genre=args.genre` or `genre=genre_pack.meta.name` at GameState construction. |
| [HIGH] | [TEST] Tests for genre/entry_point are vacuous — assert key existence only, not meaningful values. Tests pass with empty strings. | `tests/test_save_format_standardization.py:119,129` | Assert `data.get("genre")` and `data.get("entry_point")` are non-empty, or assert specific expected values. |
| [MEDIUM] | [EDGE] `_do_load()` relies on `Path / "" / "state.json"` resolving correctly — accidental correctness. | `session_picker.py:261` | Handle `save_name=""` explicitly in `_do_load()`, e.g. `if not save_name: state_file = self.saves_dir / "state.json"` |
| [MEDIUM] | [SILENT] Flat-file except clause doesn't catch TypeError/AttributeError from malformed characters field. | `session_picker.py:72,76` | Add `TypeError, AttributeError` to the except clause on line 76. |

**Data flow traced:** GameState() → _stamp() → json.dumps() → path.write_text() — save path is clean. _stamp() correctly overwrites saved_at on each call. schema_version is pinned to SCHEMA_VERSION constant. BUT genre/entry_point flow from construction → save is broken because no caller sets them.

**Pattern observed:** [SIMPLE] Good: _stamp() unifies save()/to_json() serialization via shared helper. Minor: `json.loads(model_dump_json())` round-trip could use `model_dump()` directly. Bad: metadata fields added to schema without wiring up the callers at `state.py:57`.

**Error handling:** [SILENT] save() has no try/except but this is pre-existing. The new flat-file discovery path has an incomplete except clause at `session_picker.py:76`.

**Type design:** [TYPE] `saved_at: str = ""` default empty string is inconsistent — tests parse it as ISO datetime. `entry_point: str` is stringly-typed, should be `Literal["cli", "tui", "discord", ""]` at minimum. Both at `state.py:37-39`.

**Documentation:** [DOC] Module docstring in `session_picker.py:1-5` still references "Story 4-13" only, should mention flat-file discovery.

**Security:** [SEC] Local single-player game — save directory is user-controlled. Symlink following and unbounded JSON parsing are not relevant to threat model. No security issues in scope.

**Handoff:** Back to Dev (Ponder Stibbons) for fixes — 2 HIGH issues require implementation changes, 2 MEDIUM issues are recommended.

The HIGH fixes are small — roughly 4-6 lines across 3 files for field population, plus tightening 2 test assertions. This should be quick.

---

## Subagent Results (Round 2)

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean | 21/21 tests pass, lint clean | N/A |
| 2 | reviewer-edge-hunter | Yes | findings | 2 | dismissed 1 (genre_pack None is unreachable in practice), dismissed 1 (save_name null from metadata.json is pre-existing) |
| 3 | reviewer-silent-failure-hunter | Yes | findings | 4 | dismissed 2 (broad except is intentional per round 1 fix), dismissed 2 (pre-existing: _do_load ValidationError, silent skip of corrupt metadata) |
| 4 | reviewer-test-analyzer | Yes | findings | 5 | dismissed 3 (helper masking defaults is acceptable — tests verify caller behavior), dismissed 2 (whitelist validation of genre/entry_point is over-engineering for this story) |
| 5 | reviewer-comment-analyzer | Yes | findings | 3 | dismissed 3 (docstring nits — LOW, not blocking) |
| 6 | reviewer-type-design | Yes | findings | 5 | dismissed 5 (stringly-typed findings deferred from round 1 — same assessment: over-engineering for project stage) |
| 7 | reviewer-security | Yes | clean | none | N/A |
| 8 | reviewer-simplifier | Yes | findings | 3 | dismissed 2 (ternary vs if/else is style preference), dismissed 1 (test assertion strictness was requested in round 1) |

**All received:** Yes
**Total findings:** 0 confirmed, 22 dismissed (with rationale), 0 deferred

### Round 2 Verification

All four round 1 HIGH/MEDIUM findings are now resolved:
1. ✓ [HIGH] genre/entry_point populated at CLI (`main.py:216`) and TUI (`app.py:343-344`)
2. ✓ [HIGH] Tests use truthy check `data.get("genre")` instead of key-only `"genre" in data`
3. ✓ [MEDIUM] `_do_load()` uses explicit if/else on save_name (`session_picker.py:261-264`)
4. ✓ [MEDIUM] Except clause broadened to catch TypeError/AttributeError (`session_picker.py:76`)

No new HIGH or CRITICAL issues introduced by the fixes.

## Reviewer Assessment (Round 2)

**Verdict:** APPROVED

**Round 1 findings resolved:**
- [VERIFIED] `genre=args.genre, entry_point="cli"` at `main.py:216`
- [VERIFIED] `genre=genre_pack.meta.name, entry_point="tui"` at `app.py:343-344` with None guard
- [VERIFIED] `data.get("genre")` truthy assertion at `test_save_format_standardization.py:126`
- [VERIFIED] `data.get("entry_point")` truthy assertion at `test_save_format_standardization.py:136`
- [VERIFIED] Explicit `if save_name:` branching at `session_picker.py:261-264`
- [VERIFIED] `TypeError, AttributeError` in except clause at `session_picker.py:76`

**Data flow traced:** GameState(genre=args.genre, entry_point="cli") → _stamp() → json.dumps(data) → path.write_text() — genre/entry_point now flow from construction through serialization to disk. Verified both CLI and TUI paths set these fields before save.

**Pattern observed:** [SIMPLE] Good: _stamp() helper is the single serialization path for both save() and to_json(). The fix correctly populates fields at construction time rather than at save time, which is the right approach — fields are part of the model, not transient metadata. `state.py:57-62`

**Error handling:** [SILENT] Broadened except clause at `session_picker.py:76` now catches TypeError/AttributeError from malformed character data. Pre-existing error handling gaps in orchestrator/app save calls remain as delivery findings from round 1.

**Type design:** [TYPE] entry_point and genre remain bare str — acceptable for a 3pt bug story. Stronger typing (Literal/Enum) is a future refinement, not a blocker.

**Documentation:** [DOC] Module docstring still references Story 4-13. LOW severity, not blocking.

**Security:** [SEC] No security concerns. Local game, user-controlled saves directory.

**Handoff:** To Captain Carrot (SM) for finish-story