# E42: Custom Client: Client Shell & Narrative -- Epic Context

## 1. Epic Overview

E42 builds the player-facing application: a PySide6 desktop client with a `QWebEngineView` narrative panel, a `qasync` event loop bridge, a WebSocket client, a connect screen, a text action input bar, and a genre pack CSS theme engine.

This is Phase 2 of the custom client project. The result is a playable text client: players launch the app, paste a server URL, enter their name, connect, and interact with the game through a themed, scrolling narrative panel. No audio, no character creation flow, no sidebar — those come in E43. Just the core loop: connect → read narration → type action → receive narration.

The design reference is the Young Lady's Illustrated Primer from *The Diamond Age*: each player has their own book, rendered in genre-appropriate CSS, with narration flowing as naturally as a well-designed long-form article. Not a chat app. Not a dashboard. A book.

### What "Done" Looks Like

- `sidequest --client <url>` launches the PySide6 window
- The connect screen shows a URL input and player name field; submitting connects via WebSocket
- Connected state shows the narrative panel (QWebEngineView) themed in the genre's CSS
- `NARRATION` messages from the server appear in the narrative panel as styled HTML blocks, auto-scrolling
- The action input bar at the bottom sends `PLAYER_ACTION` messages on Enter or button press
- Genre CSS is applied on connect — different genre packs look visually distinct

## 2. Dependencies

### Hard Dependencies (Must Exist Before E42 Work Starts)

| Dependency | Source | Status | Why |
|---|---|---|---|
| `GameMessage` / `MessageType` | `sidequest/server/protocol.py` (E50-1) | E50-1 | Client parses these on every WebSocket message |
| WebSocket server running | E50-2 | E50 | Client connects to something; integration tests need the server |
| `GenreTheme` model | `sidequest/genre/models.py` | Done | Theme engine reads `GenreTheme` fields |
| `generate_theme_css()` in `sidequest/ui/theme.py` | Done | Reference pattern for the new web CSS variant |

### Downstream Dependents

| Epic | What It Needs from E42 |
|---|---|
| E43 (Game Flow) | `NarrativeView.append_narration()` and `append_image()` for illustration display; WebSocket connection for character creation messages; `GameClient` message dispatch for new message types |

### External Dependencies

| Dependency | Why |
|---|---|
| `PySide6` | Qt application framework + `QWebEngineView` (Chromium) |
| `qasync` | Bridges Qt event loop with Python asyncio — required for async WebSocket client |
| `aiohttp` (client-side) | WebSocket client (same library as server; reuse the aiohttp client session) |

## 3. Design Decisions

### 3.1. qasync for Event Loop Bridge

PySide6 has its own event loop (`QApplication.exec()`). Asyncio has its own. `qasync` replaces `QApplication.exec()` with an asyncio-compatible event loop that processes Qt events. This is the standard solution — well-documented, actively maintained. All async operations (WebSocket, STT, audio) run as asyncio coroutines within the qasync loop.

**Never call `asyncio.run()` inside a Qt slot.** Use `asyncio.ensure_future()` or `qasync.asyncSlot()` decorator.

### 3.2. QWebEngineView as the Narrative Surface

The narrative panel is not a `QTextEdit` or a Textual widget — it is a full Chromium engine (`QWebEngineView`) rendering HTML. This enables:
- Genre CSS (typography, colors, fonts, textures)
- Inline images with natural flow
- CSS transitions (future)
- Web fonts (Crimson Pro, etc.)

The tradeoff is ~100-200MB binary size for the Chromium engine. Accepted.

### 3.3. Narrative as Append-Only HTML

The narrative document starts with a base HTML skeleton (doctype, head with a `<style id="genre-theme">` tag, empty `<div id="narrative">`). Each `NARRATION` message appends a `<div class="narration-block">` to `#narrative` via `page().runJavaScript()`. Smooth scroll to bottom on each append.

This model is simple, performant, and naturally supports inline images (E43 adds `<img>` tags in the same flow).

### 3.4. No Frontend ABC

Same decision as E9 and E50. The client wraps `GameMessage` dispatch differently from the server. No shared abstraction needed.

### 3.5. generate_web_theme_css() is a New Function, Not a Replacement

`sidequest/ui/theme.py` already has `generate_theme_css()` for Textual CSS. Add `generate_web_theme_css(theme: GenreTheme) -> str` alongside it — a separate function that produces web CSS (CSS custom properties, web font declarations, `.narration-block` styles). The Textual TUI is unaffected.

## 4. Story Breakdown

| Story | Points | Priority | Description |
|---|---|---|---|
| 42-1 | 3 | P1 | PySide6 `QApplication` skeleton, `qasync` event loop bridge, `sidequest/client/` package |
| 42-2 | 3 | P1 | `NarrativeView` (`QWebEngineView`) with base HTML document and `append_narration()` |
| 42-3 | 2 | P1 | `GameClient` WebSocket client; message receive loop dispatching to handlers |
| 42-4 | 1 | P1 | Connect screen widget (URL input, player name field, Connect button) |
| 42-5 | 2 | P1 | Action input bar with submit; sends `PLAYER_ACTION` over WebSocket |
| 42-6 | 2 | P1 | `generate_web_theme_css()` in `sidequest/ui/theme.py`; inject CSS on connect |

**Total: 13 points**

## 5. Risk & Mitigation

| Risk | Severity | Mitigation |
|---|---|---|
| `qasync` + PySide6 version compatibility | Medium | Pin tested version combination. `qasync` 0.23+ supports PySide6 6.x. Test with `pytest-qt`. |
| `QWebEngineView` sandbox restrictions blocking local HTTP image URLs | Medium | Images served from the game server's HTTP endpoint (not `file://`). Tunnel or `localhost` URLs are both fine for Chromium. |
| `runJavaScript()` escaping issues in narration text | Low | Escape HTML entities before injection. Use `QWebEnginePage.runJavaScript` with a function that takes the text as a JS argument, not interpolation. |
| PySide6 not available on Windows (licensing) | Low | PySide6 is LGPL-licensed and freely available on Windows via pip. No issue. |
| `QWebEngineView` unavailable in minimal PySide6 install | Low | Add `PySide6-WebEngine` explicitly to `pyproject.toml` dependencies. |

## 6. Testing Strategy

- **Unit:** `generate_web_theme_css()` — test that CSS output contains expected variable values for a given `GenreTheme`
- **Unit:** `GameClient` — mock aiohttp WebSocket, assert that received JSON messages are dispatched to the correct handler methods
- **Unit:** `NarrativeView.append_narration()` — use `QWebEngineView` test infrastructure (`pytest-qt`) to verify JavaScript execution
- **Unit:** Connect screen validation — empty URL, empty player name, malformed URL all show error states
- **Integration:** Start `GameServer` (E50), connect `GameClient`, send a `PLAYER_ACTION`, verify `NARRATION` handler is called
- **Visual:** Manual verification that genre CSS applies correctly (low fantasy vs. mutant wasteland look different)
- **No changes test:** Existing Textual TUI tests (`sidequest/ui/`) must pass unchanged; `generate_theme_css()` must be unmodified
