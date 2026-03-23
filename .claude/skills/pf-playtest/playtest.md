---
name: playtest
description: |
  Launch the PySide6 game client and server, play through via CDP observer +
  WebSocket actor in a ReAct loop, take screenshots, and produce a scored report.
args: "[--genre <name>] [--ux-review] [--playbook <path>]"
---

# Playtest Skill

<run>
Launch the game server and PySide6 client, connect via WebSocket (actions) and CDP (observation), play through character creation and the game loop using a ReAct cycle, then score the experience and save a structured report with screenshots.

## Arguments

- `--genre <name>` — Genre pack to test (default: `low_fantasy`)
- `--ux-review` — Spawn a UX Designer teammate to assess screenshots at each step
- `--playbook <path>` — Custom playbook YAML (default: built-in playbook below)

---

## Step 1: Setup

### 1a: Resolve genre

```bash
GENRE="${genre_arg:-low_fantasy}"
```

### 1b: Create output directory

```bash
TIMESTAMP=$(date -u +%Y-%m-%dT%H%M%SZ)
OUTPUT_DIR=".scratch/playtest-reports/${TIMESTAMP}-${GENRE}"
mkdir -p "$OUTPUT_DIR"
```

### 1c: Start the game server

```bash
pf tmux create --role script --title "Server"
pf tmux send "Server" "python -m sidequest.server.cli --genre $GENRE --port 8765"
```

Poll for startup (max 15s):
```bash
# Look for "SideQuest server starting" or "Listening on"
pf tmux read "Server" --history 20
```

### 1d: Start the PySide6 client

```bash
pf tmux create --role script --title "Client"
pf tmux send "Client" "python -m sidequest.client.cli --url ws://localhost:8765/ws"
```

Wait 5s for client window + CDP to come up.

### 1e: Verify CDP is live

```bash
curl -s http://localhost:9222/json | python3 -c "import sys,json; targets=json.load(sys.stdin); print(f'{len(targets)} CDP targets found')"
```

If no targets: record setup failure, skip to Step 7.

### 1f: Record start timestamp

```bash
date -u +%Y-%m-%dT%H:%M:%SZ
```

---

## Step 2: Connect Agent Tools

Create the CDP observer and WebSocket actor using Python:

```python
# In a Bash tool call:
python3 -c "
import asyncio
from sidequest.playtest.cdp_observer import CDPObserver
from sidequest.playtest.ws_actor import WSActor

async def verify():
    # Test CDP connection
    observer = CDPObserver(port=9222)
    await observer.connect()
    text = await observer.get_narrative_text()
    print(f'CDP connected. Narrative: {text[:80]}...' if text else 'CDP connected. Page empty.')
    await observer.disconnect()

    # Test WS connection
    actor = WSActor(url='ws://localhost:8765/ws', player_id='playtest-agent')
    await actor.connect()
    print(f'WS connected as {actor.player_id}')
    await actor.disconnect()

asyncio.run(verify())
"
```

If either connection fails: record as setup error, skip to Step 7.

---

## Step 3: Play Through Default Playbook

Execute each step using the ReAct loop. For each step:

1. **ACT:** Send action via WSActor (`send_action("text")`)
2. **OBSERVE:** Read narrative from WS response + take CDP screenshot
3. **REASON:** Analyze the response — did it match expectations?
4. **RECORD:** Save step result with timing and screenshot

### Default Playbook Steps

Use `PlaytestRunner` from `sidequest.playtest.runner`:

```python
python3 << 'PLAYTEST'
import asyncio, json, yaml
from pathlib import Path
from sidequest.playtest.cdp_observer import CDPObserver
from sidequest.playtest.ws_actor import WSActor
from sidequest.playtest.runner import PlaytestRunner, PlaytestStep

async def run():
    runner = PlaytestRunner(
        genre="${GENRE}",
        player_id="playtest-agent",
        ws_url="ws://localhost:8765/ws",
        cdp_port=9222,
    )
    runner.output_dir = Path("${OUTPUT_DIR}")

    # Connect tools
    runner._cdp = CDPObserver(port=9222)
    await runner._cdp.connect()
    runner._ws = WSActor(url="ws://localhost:8765/ws", player_id="playtest-agent")
    await runner._ws.connect()

    # Define playbook
    steps = [
        PlaytestStep("Enter Name", "Thrain Ironforge", expect="class"),
        PlaytestStep("Scene Choice", "1", expect=""),
        PlaytestStep("Confirm", "yes", expect=""),
        PlaytestStep("Look Around", "look around", expect=""),
        PlaytestStep("Go North", "go north", expect=""),
        PlaytestStep("Check Status", "/status", expect=""),
    ]

    report = await runner.run_playbook(steps)

    # Save report
    out = Path("${OUTPUT_DIR}/report.yaml")
    out.write_text(yaml.dump(report, default_flow_style=False))
    print(json.dumps(report, indent=2, default=str))

    # Cleanup
    await runner._cdp.disconnect()
    await runner._ws.disconnect()

asyncio.run(run())
PLAYTEST
```

### Adaptive Behavior

The agent should adapt to what it sees, not blindly follow the playbook:
- If the narration shows an error, capture it and note it
- If the server asks an unexpected question, answer it reasonably
- If a step doesn't apply (e.g., no confirmation needed), skip it
- Between steps, take a CDP screenshot to capture the visual state

### Screenshot Observation

At each step, the agent can also read the visual state:

```python
# Take screenshot and read narrative DOM
screenshot = await runner._cdp.take_screenshot(path=Path("${OUTPUT_DIR}/step_N.png"))
narrative = await runner._cdp.get_narrative_text()
```

Screenshots are actual PNGs from the QWebEngineView — Claude can read them as images for visual quality assessment.

---

## Step 4: UX Review Mode (if `--ux-review`)

### 4a: Spawn UX Observer

Screenshots are now real PNGs, not text captures. The UX Designer receives them as image files and uses multimodal vision:

```
Agent:
  subagent_type: "UX Designer"
  model: "opus"
  name: "ux-observer"
  prompt: |
    You are a UX designer reviewing screenshots of a PySide6 game client.

    For each screenshot I send you, evaluate these 5 categories:
    - LAYOUT: Visual hierarchy, grouping, alignment
    - DENSITY: Information quantity vs. available space
    - READABILITY: Text clarity, fonts, contrast
    - DECORATION: Purpose of visual elements
    - FLOW: Navigation clarity, next-action obviousness

    Respond with a markdown table and one priority fix.
```

### 4b: Feed screenshots

At each step, read the saved PNG screenshot and send it to the UX observer:

```
SendMessage:
  to: "ux-observer"
  message: |
    ## Screen: {step_name}
    [Read the screenshot at ${OUTPUT_DIR}/step_N.png]
    Assess this screen.
```

---

## Step 5: Score the Experience

After completing the playbook, score across 4 dimensions using `references/scoring-rubric.md`:

1. **Responsiveness (R):** Based on timing data
2. **Coherence (C):** Based on narrative quality
3. **Engagement (E):** Based on narrative content
4. **Polish (P):** Based on screenshot visual quality (multimodal assessment)

Score each 1-10 with rationale. Calculate: `weighted_total = (R + C + E + P) x 2.5`

---

## Step 6: Compile Report

The report is already generated by `PlaytestRunner.run_playbook()` and saved as YAML. Enhance it with scores:

```yaml
metadata:
  timestamp: "{start_timestamp}"
  genre: "{GENRE}"
  duration_seconds: {total_duration}
  ux_review: {true/false}

steps:
  - name: "{step_name}"
    status: pass/fail/error
    narration: "{narration text}"
    timing:
      total_ms: {ms}
    screenshot: "{OUTPUT_DIR}/step_NNN_{slug}.png"

scores:
  responsiveness: { value: {1-10}, rationale: "..." }
  coherence: { value: {1-10}, rationale: "..." }
  engagement: { value: {1-10}, rationale: "..." }
  polish: { value: {1-10}, rationale: "..." }
  weighted_total: {float}
```

---

## Step 7: Cleanup

Close server and client panes:

```bash
pf tmux send "Client" "C-c"
sleep 2
pf tmux close "Client"
pf tmux send "Server" "C-c"
sleep 2
pf tmux close "Server"
```

**CRITICAL:** Pane cleanup must happen even on error.

---

## Step 8: Display Results

Output summary to the user:

```markdown
## Playtest Report: {GENRE}

| Dimension | Score | Rationale |
|-----------|-------|-----------|
| Responsiveness | {R}/10 | {rationale} |
| Coherence | {C}/10 | {rationale} |
| Engagement | {E}/10 | {rationale} |
| Polish | {P}/10 | {rationale} |
| **Weighted Total** | **{total}/100** | |

### Steps: {passed}/{total} passed

### Screenshots
Saved to: {OUTPUT_DIR}/

Report saved to: {OUTPUT_DIR}/report.yaml
```

</run>

<output>
A structured YAML playtest report saved to `.scratch/playtest-reports/`, containing:
- Per-step pass/fail results with real PNG screenshots
- 4-dimension scores (Responsiveness, Coherence, Engagement, Polish)
- Weighted total score (0-100)
- UX findings from multimodal screenshot analysis (if `--ux-review`)
- Timing summary
</output>

## When to Use

- End-to-end regression testing of the sidequest game client
- Evaluating UX quality after UI changes (with `--ux-review`)
- Comparing experience across different genre packs
- Pre-release validation with real screenshots
- Gathering metrics for tracking quality over time

## When NOT to Use

- **Unit testing** — use `python -m pytest` for code-level tests
- **Code review** — use `/pf-reviewer` for code quality
- **No game server** — requires a running game server and PySide6 client

## Architecture

```
Playtest Agent (Claude Code)
       |
       +-- WSActor --------→ Game Server (ws://localhost:8765/ws)
       |   send_action()        PLAYER_ACTION → NARRATION
       |
       +-- CDPObserver ----→ QWebEngineView (localhost:9222)
           get_narrative()      Read #narrative DOM
           take_screenshot()    Page.captureScreenshot → PNG
```

## Related

- `sidequest/playtest/cdp_observer.py` — CDP connection to QWebEngineView
- `sidequest/playtest/ws_actor.py` — WebSocket connection to game server
- `sidequest/playtest/runner.py` — Playbook execution engine
- `references/scoring-rubric.md` — 4-dimension scoring rubric
- `references/ux-rubric.md` — UX assessment categories
- `references/report-schema.md` — output YAML schema
