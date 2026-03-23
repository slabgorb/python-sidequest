# Playtest Handoff — Resume Interactive Mutant Wasteland Playtest

## Context

We ran an interactive playtest of the **Mutant Wasteland** genre pack and discovered a critical streaming bug (story 38-10). That bug is now **fixed and merged** — the `send_streaming` method in the orchestrator was missing the `--verbose` flag and parsing the wrong event format. PR #305 merged.

We then installed the **qt-pilot MCP server** to enable AI-controlled interaction with the PySide6 game client. Without it, we could only observe the client via CDP but couldn't type into the native Qt input bar or click the Connect button.

## What's Ready

### qt-pilot MCP Server
- Installed at `~/.claude/plugins/qt-pilot/`
- Project `.mcp.json` configured at repo root
- **Patched for macOS** (2026-03-23): skips Xvfb on Darwin, uses native display
- **Added `--function` flag** to harness so we can call `run_client()` instead of `main()`
- **Fallback launcher** at `.scratch/launch_client.py` if `function` param not in schema
- **Needs MCP server restart** to load patches

### Widget Object Names (committed)
All interactive PySide6 widgets now have `setObjectName()` for qt-pilot discovery:

| Widget | Object Name | Location |
|--------|------------|----------|
| Server URL input | `url_input` | connect_screen.py |
| Player name input | `name_input` | connect_screen.py |
| Connect button | `connect_button` | connect_screen.py |
| Action text input | `action_input` | input_bar.py |
| Send button | `send_button` | input_bar.py |
| Aside (secret note) | `aside_input` | input_bar.py |
| Narrative panel | `narrative_view` | app.py |
| Party sidebar | `party_panel` | app.py |
| Audio controls | `audio_status` | app.py |
| Input bar container | `input_bar` | app.py |
| Connect screen | `connect_screen` | app.py |

### Tmux Panes
- **Worker 1 (%240):** Renderer daemon (running)
- **Worker 2 (%241):** Available for game server (`just server mutant_wasteland`)
- **Mac (%254):** Available for game client (`python -c "from sidequest.client.cli import run_client; run_client('ws://localhost:8765/ws')"`)

## Resume Instructions

### Prerequisites
1. **Restart Claude Code** so the patched qt-pilot MCP server loads
2. Verify `qt-pilot` appears in MCP servers on startup
3. Server in %241 may already be running — check before starting

### Step 1: Start the game server
```bash
# Check if already running
tmux capture-pane -t %241 -p | tail -5
# If not:
pf tmux send %241 "just server mutant_wasteland"
# Wait ~4s, confirm "SideQuest server starting on port 8765"
```

### Step 2: Launch client via qt-pilot
```python
# qt-pilot owns the process — this is how we get widget control
launch_app(module="sidequest.client.cli", function="run_client", working_dir="/Users/keithavery/Projects/sq-2")

# If `function` param not in schema (old server), use script mode:
launch_app(script_path="/Users/keithavery/Projects/sq-2/.scratch/launch_client.py", working_dir="/Users/keithavery/Projects/sq-2")
```

### Step 3: Verify qt-pilot sees the app
```python
find_widgets(name_pattern="*")
# Should list: connect_screen, url_input, name_input, connect_button, etc.
```

### Step 4: Play through the checklist
Each action = type into `action_input` → click `send_button` → `wait_for_idle(timeout=30)` → `capture_screenshot()`

## Playtest Checklist

### Connection & Setup
- [ ] `find_widgets()` returns all named widgets
- [ ] `capture_screenshot()` shows connect screen
- [ ] Click `connect_button` → client connects to server
- [ ] `wait_for_idle(10)` → scene greeting appears with Mutant Wasteland flavor
- [ ] `capture_screenshot()` shows game view (narrative panel, input bar, party sidebar)

### Core Gameplay Loop
- [ ] **"I look around the wasteland"** → narration streams back (expect 10-25s)
- [ ] **"I talk to the nearest person"** → NPC responds in character
- [ ] **"I head north"** → location changes, new description
- [ ] **"I search the rubble"** → finds items, inventory updates

### Media Pipeline
- [ ] Server logs show `render_start` events (scene illustrations)
- [ ] Server logs show `AUDIO_CUE` events
- [ ] Server logs show `VOICE_TEXT` events
- [ ] Check renderer daemon (%240) for render activity
- [ ] TTS voice working (was broken last session — "voice adapter not connected")

### Edge Cases & Quality
- [ ] Try an aside (secret note to narrator via `aside_input`)
- [ ] Party panel shows character info
- [ ] Narration text has no raw markdown artifacts (`**bold**` etc.)
- [ ] Response times reasonable (<25s for narration)
- [ ] No WebSocket disconnections during play

## Known Issues From Last Playtest

1. **TTS says "asterisk asterisk"** — markdown `**bold**` syntax leaking into TTS text. Need to strip markdown before sending to voice.
2. **TTS not connecting on fresh server start** — "voice adapter not connected" in logs. May need explicit adapter initialization.
3. **CDP Page.captureScreenshot not supported** by QWebEngineView — use qt-pilot's `capture_screenshot` instead.
4. **CDPObserver needs Page.enable** before any commands work.
5. **Connect screen has zero genre theming** (UX finding) — plain dark form, no wasteland atmosphere.

## Previous Playtest Results (with streaming fix)

All 4 gameplay steps produced rich narration (12-24 seconds each):
- **Look Around:** Gutted vending machine, three exits, DebugBot beside you (456 chars)
- **Talk to NPC:** Weathered woman, mutant pack hit eastern farms, council in old diner (379 chars)
- **Explore North:** Collapsed building, two figures with lantern, they haven't noticed you (339 chars)
- **Search Rubble:** Canvas satchel with water canteen and burned map, voices heard (343 chars)

Server also produced VOICE_TEXT, render_start (scene_illustration), and AUDIO_CUE events.
