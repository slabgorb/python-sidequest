---
parent: 42-context.md
workflow: tdd
---
# Story 42-1: PySide6 application skeleton with qasync event loop bridge

## Business Context

Before any UI widget can exist, the application framework must be established. This story creates the `sidequest/client/` package, the `QApplication` + `qasync` event loop setup, the main window shell, and the `--client` CLI flag.

This is the foundation everything else in E42 and E43 builds on. Getting the event loop bridge right here prevents subtle threading bugs in every subsequent story.

## Technical Guardrails

- **Create:** `sidequest/client/__init__.py` — package init (empty)
- **Create:** `sidequest/client/app.py` — `SidequestClientApp`: `QMainWindow` subclass, main window with placeholder layout, `async def run()` entry point
- **Create:** `sidequest/client/cli.py` — `run_client(args)` entry point called from `main.py`
- **Modify:** `sidequest/main.py` — add `--client <url>` flag; when present, call `run_client(args)` instead of TUI
- **qasync pattern:**
  ```python
  import qasync
  app = QApplication(sys.argv)
  loop = qasync.QEventLoop(app)
  asyncio.set_event_loop(loop)
  with loop:
      loop.run_until_complete(run_client_async())
  ```
- **Main window layout:** `QMainWindow` with a central widget containing a `QVBoxLayout`. Placeholder `QLabel("Connecting...")` for now. Title bar: "SideQuest".
- **Window sizing:** Minimum 800x600, default 1200x800. Store in constants, not hardcoded in layout.
- **Graceful shutdown:** Connect `QApplication.aboutToQuit` to cancel all running asyncio tasks. Use `loop.run_until_complete(shutdown())` where `shutdown()` cancels tasks and closes the WebSocket connection.
- **Do not** call `asyncio.run()` anywhere in the client — it creates a new event loop that conflicts with qasync.
- **Pattern:** `--discord` flag addition in E9 context (`sidequest/main.py`) is the model for how to add the `--client` flag.

## Scope Boundaries

**In scope:**
- `sidequest/client/` package skeleton
- `QApplication` + `qasync` event loop setup
- `QMainWindow` with empty placeholder layout
- `--client <url>` flag in `main.py`
- `run_client()` entry point in `sidequest/client/cli.py`
- Graceful shutdown on window close

**Out of scope:**
- Any actual UI widgets (NarrativeView, connect screen, input bar) — subsequent stories
- WebSocket connection — Story 42-3
- Any game logic

## AC Context

1. **Package importable:** `from sidequest.client.app import SidequestClientApp` does not raise `ImportError`.

2. **Flag registered:** `sidequest --client ws://localhost:8765 --help` (or just `--help`) shows `--client` in usage. The URL value is stored in `args.client`.

3. **TUI unaffected:** `sidequest` (no flags) still launches the Textual TUI. `sidequest --client url` does not touch TUI code paths.

4. **Window opens:** Running `sidequest --client ws://localhost:8765` opens a `QMainWindow` with title "SideQuest" and does not crash immediately.

5. **Event loop is asyncio-compatible:** An `asyncio.sleep(0)` can be awaited from a `qasync.asyncSlot` decorated method without hanging the UI.

6. **Graceful close:** Closing the window cancels running tasks and exits cleanly (no `RuntimeError: Event loop is closed` in stderr).

## Assumptions

- `PySide6` and `qasync` are added to `pyproject.toml` before this story begins
- `PySide6-WebEngine` is also added (needed for 42-2; might as well add now)
- On macOS, `QWebEngineView` requires the app to be started with `QApplication.setApplicationName()` to avoid sandbox warnings — add this to `app.py`
- The `--client` flag takes the server URL as its value (e.g., `--client wss://foo.trycloudflare.com/ws`)
