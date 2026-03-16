---
name: playtest
description: |
  Launch sidequest in a tmux pane, play through it via a Reason-Act-Observe loop,
  and produce a structured test report with scoring. Optionally spawns a UX Designer
  observer for visual quality assessment.
args: "[--genre <name>] [--ux-review] [--playbook <path>]"
---

# Playtest Skill

<run>
Launch sidequest in a dedicated tmux pane, play through character creation and the game loop using a ReAct (Reason-Act-Observe) cycle, then score the experience and save a structured report.

## Arguments

- `--genre <name>` — Genre pack to test (default: `low_fantasy`)
- `--ux-review` — Spawn a UX Designer teammate to assess visual quality at each step
- `--playbook <path>` — Custom playbook YAML (default: built-in playbook below)

---

## Step 1: Setup

### 1a: Resolve genre

```bash
GENRE="${genre_arg:-low_fantasy}"
```

### 1b: Create the playtest pane

```bash
pf tmux create --role script --title "Playtest"
```

Note the pane reference (use title "Playtest" for subsequent commands).

### 1c: Initialize report data

Create an in-memory structure to track:
- Step results (name, status, timing, screen captures)
- Scores (to be filled after playthrough)
- Errors encountered

### 1d: Record start timestamp

```bash
date -u +%Y-%m-%dT%H:%M:%SZ
```

---

## Step 2: Launch the App

Send the launch command to the playtest pane:

```bash
pf tmux send "Playtest" "sidequest --genre $GENRE"
```

**Poll for startup:**
1. Wait 2s
2. `pf tmux read "Playtest" --history 50`
3. Look for character creation prompt (e.g., "name", "character", "welcome")
4. If not found, wait +1s and retry (max 10s)
5. If timeout: record step as `fail`, capture screen, skip to Step 8

Record timing: `first_response_ms` from send to first meaningful output.

---

## Step 3: Play Through Default Playbook

Execute each step in sequence using the ReAct loop:

### Default Playbook Steps

**Step 3a: Enter Character Name**
- **Reason:** App is prompting for a character name
- **Act:** `pf tmux send "Playtest" "Thrain Ironforge"`
- **Observe:** `pf tmux read "Playtest" --history 50` — look for class/race selection or next prompt
- **Timeout:** 10s (LLM may generate response)
- **Record:** pass/fail, timing, screen capture

**Step 3b: Make Scene Choice**
- **Reason:** App is presenting options (numbered list or descriptive choices)
- **Act:** `pf tmux send "Playtest" "1"` (select first option)
- **Observe:** Look for narrative text, scene description, or next prompt
- **Timeout:** 15s (LLM response)
- **Record:** pass/fail, timing, screen capture

**Step 3c: Confirm Selection**
- **Reason:** App may ask for confirmation
- **Act:** `pf tmux send "Playtest" ""` (press Enter to confirm) or `pf tmux send "Playtest" "yes"`
- **Observe:** Look for game loop prompt or narrative
- **Timeout:** 15s
- **Record:** pass/fail, timing, screen capture

**Step 3d: Game Action — Look Around**
- **Reason:** We're in the game loop, test basic exploration
- **Act:** `pf tmux send "Playtest" "look around"`
- **Observe:** Look for narrative response describing the environment
- **Timeout:** 30s (LLM response with full context)
- **Record:** pass/fail, timing, screen capture

**Step 3e: Game Action — Go North**
- **Reason:** Test movement/progression
- **Act:** `pf tmux send "Playtest" "go north"`
- **Observe:** Look for narrative response with location change
- **Timeout:** 30s
- **Record:** pass/fail, timing, screen capture

**Step 3f: Game Action — Check Status**
- **Reason:** Test state display
- **Act:** `pf tmux send "Playtest" "/status"` or `pf tmux send "Playtest" "check inventory"`
- **Observe:** Look for party/character status display
- **Timeout:** 10s
- **Record:** pass/fail, timing, screen capture

**Step 3g: Quit**
- **Reason:** Clean exit
- **Act:** `pf tmux send "Playtest" "/quit"`
- **Observe:** Look for exit confirmation or app termination
- **Timeout:** 5s
- **If no response:** `pf tmux send "Playtest" "C-c"` to force exit
- **Record:** pass/fail, timing, screen capture

### ReAct Loop Pattern (for each step)

```
1. REASON: Read current screen state, determine what the app is showing
   - pf tmux read "Playtest" --history 50
   - Analyze: What screen am I on? What is the app expecting?

2. ACT: Send the appropriate input
   - pf tmux send "Playtest" "{input}"

3. OBSERVE: Poll for response
   - sleep 1-2s (Rich UI render time)
   - pf tmux read "Playtest" --history 50
   - Check: Did the expected output appear?
   - If not: sleep +2s, re-read (backoff up to timeout)
   - If timeout: mark step as fail, capture screen, continue to next step

4. RECORD: Save step results
   - status: pass/fail/warn
   - timing: first_response_ms, total_ms
   - screen_capture: full pane content at this point
   - notes: any observations about behavior
```

### Adaptive Behavior

The agent should adapt to what it sees, not blindly follow the playbook:
- If the app shows an error, capture it and note it
- If the app asks an unexpected question, answer it reasonably
- If the app crashes (traceback visible), record failure and attempt recovery
- If a step doesn't apply (e.g., no confirmation needed), skip it with status `skip`

---

## Step 4: UX Review Mode (if `--ux-review`)

### 4a: Resolve UX Designer persona

```bash
THEME=$(yq '.theme' .pennyfarthing/config.local.yaml 2>/dev/null || echo "mash")
UX_CHARACTER=$(yq '.theme_characters.ux-designer' .pennyfarthing/config.local.yaml 2>/dev/null || echo "UX Designer")
```

### 4b: Create the team

```
TeamCreate:
  team_name: "playtest-ux"
  description: "Playtest with UX observation"
```

### 4c: Spawn UX Observer

```
Agent:
  subagent_type: "UX Designer"
  model: "sonnet"
  team_name: "playtest-ux"
  name: "ux-observer"
  prompt: |
    You are {UX_CHARACTER}, a UX designer reviewing a live terminal game.
    Your job is to assess the visual quality of each screen you're shown.

    For each screen capture I send you, evaluate these 5 categories using
    the Good/Bad/Ugly scale:

    - LAYOUT: Visual hierarchy, grouping, alignment
    - DENSITY: Information quantity vs. available space
    - READABILITY: Text clarity, labels, formatting
    - DECORATION: Purpose of borders, icons, embellishments
    - FLOW: Navigation clarity, next-action obviousness

    Respond with a markdown table per screen:

    | Category | Rating | Finding |
    |----------|--------|---------|
    | LAYOUT | Good/Bad/Ugly | specific observation |
    | ... | ... | ... |

    **Summary:** one-line assessment
    **Priority fix:** single highest-impact issue

    Stay in character as {UX_CHARACTER}. Be specific — reference exact text
    and positions you see in the capture.
```

### 4d: Feed screens to observer

At each playbook step transition (after recording the step result), send the screen capture to the UX observer:

```
SendMessage:
  to: "ux-observer"
  message: |
    ## Screen: {step_name}

    ```
    {screen_capture}
    ```

    Assess this screen.
```

Collect the observer's response for each screen.

### 4e: Team teardown

After all steps complete (or on error):

```
TeamDelete:
  team_name: "playtest-ux"
```

**CRITICAL:** TeamDelete must run even if steps fail. Use try/finally logic.

---

## Step 5: Score the Experience

After completing the playbook, score across 4 dimensions using the rubric in `references/scoring-rubric.md`:

1. **Responsiveness (R):** Based on timing data — how fast did the app respond?
2. **Coherence (C):** Based on narrative quality — did the story make sense?
3. **Engagement (E):** Based on narrative content — was it interesting?
4. **Polish (P):** Based on visual quality — were there glitches?

Score each 1-10 with a 1-2 sentence rationale citing specific observations.

Calculate: `weighted_total = (R + C + E + P) x 2.5`

---

## Step 6: Compile Report

Build the YAML report following the schema in `references/report-schema.md`:

```yaml
metadata:
  timestamp: "{start_timestamp}"
  genre: "{GENRE}"
  duration_seconds: {total_duration}
  ux_review: {true/false}
  playbook: "default"

steps:
  - name: "{step_name}"
    status: {pass/fail/warn/skip}
    action: '{action}'
    expected: "{expected}"
    actual: "{first line of actual output}"
    timing:
      started_at: "{step_start}"
      first_response_ms: {ms}
      total_ms: {ms}
    screen_capture: |
      {captured pane content}
    notes: "{observations}"

scores:
  responsiveness:
    value: {1-10}
    rationale: "{specific observations}"
  coherence:
    value: {1-10}
    rationale: "{specific observations}"
  engagement:
    value: {1-10}
    rationale: "{specific observations}"
  polish:
    value: {1-10}
    rationale: "{specific observations}"
  weighted_total: {float}

timing_summary:
  total_duration_ms: {ms}
  avg_first_response_ms: {ms}
  max_first_response_ms: {ms}
  steps_completed: {n}
  steps_total: {n}

# Only if --ux-review
ux_findings:
  screens:
    - step: "{step_name}"
      layout: "Good/Bad/Ugly"
      density: "Good/Bad/Ugly"
      readability: "Good/Bad/Ugly"
      decoration: "Good/Bad/Ugly"
      flow: "Good/Bad/Ugly"
      finding: "{specific observation}"
      priority_fix: "{highest impact fix}"
  ux_score: {0-10}
  summary: "{overall UX assessment}"

errors: []
```

---

## Step 7: Save Report

```bash
REPORT_DIR=".scratch/playtest-reports"
mkdir -p "$REPORT_DIR"
FILENAME="$(date -u +%Y-%m-%dT%H%M%SZ)-${GENRE}.yaml"
```

Write the YAML report to `$REPORT_DIR/$FILENAME` using the Write tool.

---

## Step 8: Cleanup

Close the playtest pane:

```bash
pf tmux close "Playtest"
```

If the app is still running, send Ctrl+C first:

```bash
pf tmux send "Playtest" "C-c"
sleep 2
pf tmux close "Playtest"
```

**CRITICAL:** Pane cleanup must happen even on error. If any step fails catastrophically, still close the pane.

---

## Step 9: Display Results

Output a summary to the user:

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

{step summary table}

### Timing
- Avg first response: {avg}ms
- Max first response: {max}ms
- Total duration: {duration}s

{if --ux-review}
### UX Score: {ux_score}/10
{ux summary}
{endif}

Report saved to: {report_path}
```

</run>

<output>
A structured YAML playtest report saved to `.scratch/playtest-reports/`, containing:
- Per-step pass/fail results with screen captures and timing
- 4-dimension scores (Responsiveness, Coherence, Engagement, Polish) with rationales
- Weighted total score (0-100)
- UX findings (if `--ux-review` was used)
- Timing summary with per-step and aggregate metrics
</output>

## When to Use

- End-to-end regression testing of the sidequest game
- Evaluating UX quality after UI changes
- Comparing experience across different genre packs
- Pre-release validation
- Gathering metrics for tracking quality over time

## When NOT to Use

- **Unit testing** — use `python -m pytest` for code-level tests
- **Code review** — use `/pf-reviewer` for code quality
- **API testing** — this tests the interactive TUI, not APIs
- **No tmux** — requires tmux session for pane management

## Related

- `references/tmux-behavior.md` — tmux send/read behavior
- `references/playbook-schema.md` — playbook step format
- `references/scoring-rubric.md` — 4-dimension scoring rubric
- `references/ux-rubric.md` — UX assessment categories
- `references/report-schema.md` — output YAML schema
- `.claude/skills/pf-ux-tandem/ux-tandem.md` — standalone UX tandem pattern
