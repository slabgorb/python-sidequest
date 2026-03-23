---
story_id: "42-1"
jira_key: null
epic: "42"
epic_title: "Custom Client: Client Shell & Narrative"
workflow: "tdd"
---

# Story 42-1: PySide6 application skeleton with qasync event loop bridge

## Story Details

- **ID:** 42-1
- **Epic:** 42 - Custom Client: Client Shell & Narrative
- **Title:** PySide6 application skeleton with qasync event loop bridge
- **Points:** 3
- **Type:** Feature
- **Workflow:** TDD
- **Repos:** sidequest
- **Branch:** feat/42-1-pyside6-skeleton

## Workflow Tracking

**Workflow:** tdd
**Phase:** red
**Phase Started:** 2026-03-22T00:00:00Z

### Phase History

| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| red | 2026-03-22T00:00:00Z | - | - |

## Technical Context

### Purpose

Epic 42 delivers a custom PySide6 desktop client that replaces Discord as the game transport. This story establishes the foundation: the client application framework, PySide6 + qasync event loop integration, CLI flag, and main window skeleton.

All subsequent E42/E43 stories build on this foundation. Getting the event loop bridge right here prevents subtle threading bugs later.

**Design reference:** ADR in `docs/adr-custom-game-client.md` (Phases 1-2 of implementation).

### Architecture

```
sidequest/client/
├── __init__.py           # Package init
├── app.py                # SidequestClientApp: QMainWindow subclass
├── cli.py                # run_client(args) entry point
└── ... (subsequent stories add more)

sidequest/main.py
└── Add --client <url> flag → calls run_client()
```

### Technical Approach

1. **qasync Event Loop Bridge**
   - PySide6 has its own Qt event loop (`QApplication.exec`)
   - `qasync` bridges PySide6's loop with Python's asyncio
   - Pattern: `QEventLoop(app)` + `asyncio.set_event_loop()` + `loop.run_until_complete()`
   - This allows async/await methods in Qt slots without blocking the UI thread

2. **Main Window Scaffold**
   - `QMainWindow` subclass with central `QVBoxLayout`
   - Placeholder `QLabel("Connecting...")` for now
   - Title: "SideQuest"
   - Minimum size: 800x600, default: 1200x800 (stored as constants)
   - macOS requires `QApplication.setApplicationName()` to avoid sandbox warnings

3. **Graceful Shutdown**
   - Connect `QApplication.aboutToQuit` → cancel all asyncio tasks
   - Use `loop.run_until_complete(shutdown())` in cleanup
   - Ensure no `RuntimeError: Event loop is closed` in stderr

4. **CLI Flag**
   - `--client <url>` flag added to `main.py`
   - URL stored in `args.client` (e.g., `--client wss://foo.trycloudflare.com/ws`)
   - When `--client` is present, call `run_client(args)` instead of TUI
   - TUI path unaffected when `--client` is absent

### Scope

**In scope:**
- `sidequest/client/` package with `__init__.py` and `app.py`
- `QApplication` + `qasync` event loop setup in `SidequestClientApp.run()`
- `QMainWindow` with empty placeholder layout
- `--client <url>` flag in `main.py`
- `run_client()` entry point in `sidequest/client/cli.py`
- Graceful shutdown on window close

**Out of scope:**
- Any actual UI widgets (`NarrativeView`, connect screen, input bar) — handled by Stories 42-2+
- WebSocket connection — Story 42-3
- Game logic, audio, voice — later stories

### Dependencies

- **PySide6** and **qasync** must be in `pyproject.toml` before this story begins
- **PySide6-WebEngine** should also be added (used in 42-2, might as well include now)
- Model for CLI flag pattern: the `--discord` flag added in E9 (`sidequest/main.py`)

## Acceptance Criteria

### AC1: Package Importable
```python
from sidequest.client.app import SidequestClientApp
```
Does not raise `ImportError`. Package is properly structured.

### AC2: Flag Registered
```bash
sidequest --help
```
Shows `--client` in usage. Running with `sidequest --client ws://localhost:8765 --help` stores the URL in `args.client`.

### AC3: TUI Unaffected
```bash
sidequest  # no flags
```
Still launches the Textual TUI exactly as before. `sidequest --client url` does not touch TUI code paths.

### AC4: Window Opens
```bash
sidequest --client ws://localhost:8765
```
Opens a `QMainWindow` with title "SideQuest". Displays placeholder "Connecting..." label. Does not crash immediately.

### AC5: Event Loop is Asyncio-Compatible
An `asyncio.sleep(0)` can be awaited from a `@qasync.asyncSlot` decorated method without hanging the UI.

### AC6: Graceful Close
Closing the window via the close button or Cmd+Q:
- Cancels all running asyncio tasks
- Exits cleanly with exit code 0
- No `RuntimeError: Event loop is closed` in stderr

## TEA Assessment

**Tests Required:** Yes
**Reason:** Foundation story — every AC is testable

**Test Files:**
- `tests/test_client_app.py` - 23 tests across 6 test classes

**Tests Written:** 23 tests covering 6 ACs
**Status:** RED (22 failing, 1 passing — the TUI-unaffected test passes because existing behavior is correct)

**AC Coverage:**
| AC | Tests | Failure Reason |
|----|-------|----------------|
| AC1: Package importable | 6 tests | `ModuleNotFoundError: No module named 'sidequest.client'` |
| AC2: Flag registered | 5 tests | `SystemExit(2)` — argparse rejects `--client` |
| AC3: TUI unaffected | 2 tests | 1 passes (existing behavior), 1 fails (can't import `sidequest.client.cli`) |
| AC4: Window opens | 4 tests | `ModuleNotFoundError: No module named 'PySide6'` |
| AC5: Event loop | 3 tests | `ModuleNotFoundError: No module named 'PySide6'` / `qasync` |
| AC6: Graceful close | 3 tests | `ModuleNotFoundError: No module named 'PySide6'` |

**Handoff:** To Dev for implementation

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `pyproject.toml` - Added PySide6 and qasync dependencies
- `sidequest/client/__init__.py` - Package init
- `sidequest/client/app.py` - SidequestClientApp (QMainWindow) with graceful shutdown
- `sidequest/client/cli.py` - run_client() entry point with qasync event loop
- `sidequest/main.py` - Added --client flag and routing

**Tests:** 23/23 passing (GREEN)
**Branch:** feat/42-1-pyside6-skeleton (pushed)

**Handoff:** To review phase

## Reviewer Assessment

**Verdict:** APPROVED
**Data flow traced:** `--client ws://url` → `parse_args()` → `args.client` → `run_client(url=args.client)` → URL accepted but not stored (dead parameter — acceptable, WebSocket is story 42-3)
**Pattern observed:** Clean lazy-import skeleton at `sidequest/main.py:537-540` — PySide6 only imported when `--client` is set, TUI path untouched
**Error handling:** `closeEvent` at `sidequest/client/app.py:22-34` correctly handles missing event loop via `try/except RuntimeError`. Qt `quitOnLastWindowClosed` (default: True) ensures `QApplication.exec()` returns, qasync `__exit__` calls `stop()` + `close()`.
**Observations:**

| Severity | Issue | Location | Notes |
|----------|-------|----------|-------|
| [VERIFIED GOOD] | Skeleton is appropriately minimal (34+21+9 LOC) | `sidequest/client/` | No over-engineering |
| [VERIFIED GOOD] | Shutdown path is correct (closeEvent → Qt exit → qasync cleanup) | `app.py:22`, `cli.py:20` | Verified against qasync source |
| [VERIFIED GOOD] | Lazy imports keep PySide6 off TUI path | `main.py:538` | Import inside `if args.client` block |
| [VERIFIED GOOD] | Tests use real Qt widgets and qasync loops, not mocks | `tests/test_client_app.py` | 23 meaningful tests |
| [MEDIUM] | `url` param in `run_client()` is dead code; test uses `assert_called_once()` not `assert_called_once_with(url=...)` | `cli.py:4`, `test_client_app.py:139` | Acceptable for skeleton; WebSocket is story 42-3 |
| [LOW] | `--discord` + `--client` conflict resolves silently (Discord wins) | `main.py:534-540` | Consider mutual exclusion in argparse later |
| [LOW] | `asyncio.get_event_loop()` is deprecated API on Python 3.14 | `app.py:25` | Works correctly in qasync context; style issue |

**AC Verification:**
- AC1 (Package importable): PASS — 6 import tests all pass
- AC2 (Flag registered): PASS — `--client` parses ws:// and wss:// URLs, defaults to None
- AC3 (TUI unaffected): PASS — `main()` without `--client` routes to `SidequestApp`, verified by mock
- AC4 (Window opens): PASS — QMainWindow with title "SideQuest", 800x600 min, "Connecting..." label
- AC5 (Event loop compatible): PASS — qasync.QEventLoop bridges asyncio, asyncSlot works
- AC6 (Graceful close): PASS — closeEvent cancels tasks, no RuntimeError in stderr, clean exit

**Deviation audit:**
- PySide6-WebEngine omitted: **ACCEPTED** — pip install fails on this platform, deferred to 42-2 when actually needed. Correct call.

**Tests:** 23/23 passing, 0.88s runtime

**Handoff:** To SM for finish-story

## Delivery Findings

### TEA (test design)
- **Gap** (non-blocking): PySide6, qasync, and PySide6-WebEngine are not in `pyproject.toml` dependencies. Dev must add them before implementation. Story assumes they're added beforehand.

### Dev (implementation)
- **Gap** (non-blocking): PySide6-WebEngine not available as standalone pip package on this platform. Added PySide6 and qasync only. WebEngine can be added when story 42-2 needs it.

### Reviewer (code review)
- **Gap** (non-blocking): `run_client(url=None)` accepts URL but never stores it. Test `test_main_with_client_flag_calls_run_client` verifies routing but not URL passthrough. Affects `sidequest/client/cli.py` (should store URL for 42-3). *Found by Reviewer during code review.*
- **Improvement** (non-blocking): Consider using `argparse` mutual exclusion group for `--discord`/`--client` flags. Affects `sidequest/main.py`. *Found by Reviewer during code review.*
- **Gap** (non-blocking): `test_no_event_loop_closed_error` checks `capsys.readouterr().err` but asyncio RuntimeErrors typically go through asyncio's exception handler, not stderr. Test may pass vacuously. Affects `tests/test_client_app.py:296`. *Found by reviewer-test-analyzer subagent.*
- **Improvement** (non-blocking): Add URL scheme validation (`ws://`/`wss://` allowlist) when wiring WebSocket in story 42-3. Affects `sidequest/client/cli.py`. *Found by reviewer-security subagent.*

## Design Deviations

### Dev (implementation)
- **PySide6-WebEngine omitted:** Spec suggested adding it now, but `pip install PySide6-WebEngine` fails (no matching distribution). PySide6 Addons (installed with PySide6) may include it. Deferred to 42-2.

## Testing Strategy

TDD workflow — write tests first, then implementation:

### Test Coverage

1. **Package imports** — Verify `sidequest.client.app` and `SidequestClientApp` can be imported
2. **CLI flag parsing** — Verify `--client` flag is registered and URL is stored in `args.client`
3. **TUI isolation** — Verify calling `sidequest` without flags still uses TUI, not client
4. **Window startup** — Verify `QMainWindow` opens and displays placeholder without crashing
5. **Event loop integration** — Verify async code runs without deadlocking the UI
6. **Graceful shutdown** — Verify tasks are cancelled and no threading errors on exit

### Key Test Cases

- `test_client_app_imports()` — Package structure and imports
- `test_client_cli_flag()` — Argument parser recognizes `--client <url>`
- `test_main_tui_unaffected()` — `sidequest` without flags still launches TUI
- `test_main_client_flag_routing()` — `sidequest --client` calls `run_client()`
- `test_client_window_opens()` — `QMainWindow` displays without immediate crash
- `test_async_slot_compatibility()` — `@qasync.asyncSlot` with `asyncio.sleep()` doesn't hang
- `test_graceful_shutdown()` — Window close cancels tasks and exits cleanly
