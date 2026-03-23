# Playtest Guide

How to run playtests against sidequest. The game runs as a WebSocket server with connected clients.

---

## 1. Prerequisites Checklist

Run these before testing. Every item should pass.

| Check | Command | Expected |
|-------|---------|----------|
| Python 3.11+ | `python --version` | 3.11.x or higher |
| Package installed | `pip install -e .` | No errors |
| Claude CLI available | `claude --version` | Version string (not "command not found") |
| Genre pack exists | `ls genre_packs/low_fantasy/` | YAML files present |
| Renderer daemon (optional) | `ps aux \| grep sidequest-renderer` | Process running for image generation |
| Game state clean (optional) | `rm -rf ~/.sidequest/saves/low_fantasy/` | Removes stale saves |

---

## 2. Quick Start

### Start the server

```bash
# Default genre (low_fantasy)
sidequest --server

# Specific genre
sidequest --server --genre mutant_wasteland

# Specific port
sidequest --server --port 8800
```

### Connect a client

```bash
sidequest --client ws://localhost:8765
```

### Automated playtest via tmux

For agent-driven playtesting, use a tmux pane with the ReAct loop:

1. **Create a tmux pane:**
   ```bash
   pf tmux create --role script --title "Playtest"
   ```

2. **Launch the server:**
   ```bash
   pf tmux send "Playtest" "sidequest --server --genre low_fantasy"
   ```

3. **Poll for startup** (2s initial wait, then retry up to 10s):
   ```bash
   pf tmux read "Playtest" --history 50
   ```
   Look for a "Server started" or character creation prompt.

4. **Play through the game** using the ReAct loop:
   ```
   REASON:  Read screen output, determine what the app is showing.
   ACT:     Send input via `pf tmux send "Playtest" "your input here"`.
   OBSERVE: Wait 1-2s, then `pf tmux read "Playtest" --history 50`.
            If no response, back off and retry (LLM calls take 10-30s).
   RECORD:  Note pass/fail, timing, any errors.
   ```

5. **Score the experience** across four dimensions (see Section 4).

6. **Cleanup:**
   ```bash
   pf tmux send "Playtest" "C-c"
   sleep 2
   pf tmux close "Playtest"
   ```

### Default Playbook

| Step | Input | What to observe |
|------|-------|-----------------|
| Enter character name | `Thrain Ironforge` | Class/race selection or next prompt |
| Make scene choice | `1` | Narrative text, scene description |
| Confirm selection | `yes` or Enter | Game loop begins |
| Look around | `look around` | Environment description |
| Go north | `go north` | Location change |
| Check status | `/status` | Character/party display |
| Check map | `/map` | World map display |
| Save game | `/save` | Save confirmation |

For each step, allow 10-30s for LLM responses. Mark steps as `pass`, `fail`, `warn`, or `skip`.

---

## 3. What to Test (Edge Cases Checklist)

### Core Gameplay

- [ ] **Character creation** — Name entry, class/race selection, confirmation. Does the flow complete without errors?
- [ ] **Basic exploration** — "look around", "go north", "examine the door". Does the narrator respond coherently?
- [ ] **NPC interaction** — "talk to the innkeeper", "buy a sword". Does the NPC respond in character?
- [ ] **Combat** — "attack the goblin", "flee", "use healing potion". Does combat resolve correctly?
- [ ] **Slash commands** — `/status`, `/save`, `/map`, `/help`. Do they produce expected output?

### Error Resilience

- [ ] **Gibberish input** — "asdfghjkl". Does the game handle it gracefully?
- [ ] **Empty input** — Just pressing Enter. No crash?
- [ ] **Very long input** — 500+ character message. Truncated or handled?
- [ ] **Rapid repeated input** — Multiple messages before the first resolves. Queue or reject?

### State and Persistence

- [ ] **Save/load** — `/save`, quit, relaunch. Does the game resume where you left off?
- [ ] **State consistency** — After 5+ turns, does `/status` reflect what actually happened?
- [ ] **Narrative log** — Check `narrative_log.jsonl` is being appended

### Media Pipeline (verify in logs even if not visible)

- [ ] **Portrait generation** — Character creation triggers a portrait render cue
- [ ] **Scene illustration** — Exploration triggers scene render cues
- [ ] **Tactical sketch** — Combat triggers a tactical map cue
- [ ] **Audio/TTS** — Music director logs show track selection (if renderer running)
- [ ] **Beat filter** — Mundane actions (dialogue-heavy, walking) should NOT trigger renders

### Multiplayer

- [ ] **Two clients connect** — Both receive narration
- [ ] **Barrier sync** — Both players submit, turn resolves with combined actions
- [ ] **Perception rewriting** — Player with status effects receives altered narration

---

## 4. Interpreting Results

### Score Dimensions

| Dimension | Measures | Score 1-10 |
|-----------|----------|------------|
| **Responsiveness (R)** | How fast did the app respond? | 1 = 60s+, 10 = under 3s |
| **Coherence (C)** | Did the narrative make sense? Consistent world, no contradictions? | 1 = nonsensical, 10 = tight continuity |
| **Engagement (E)** | Was the content interesting? Would a player want to keep going? | 1 = flat/boring, 10 = compelling |
| **Polish (P)** | Visual quality, no glitches, clean formatting? | 1 = broken layout, 10 = polished |

**Weighted total:** `(R + C + E + P) x 2.5` = score out of 100.

### Common Failure Patterns

| Symptom | Likely cause |
|---------|-------------|
| No response after 60s | Claude CLI hung or crashed. Check `ps aux \| grep claude`. |
| Traceback in output | Python exception. Read the stack trace — usually a missing import or bad state. |
| Empty narration | Narrator agent returned empty string. Check orchestrator logs. |
| "No conversation found" | Stale session ID. Wipe `~/.sidequest/saves/` and restart. |
| Image cue logged but no image | Renderer daemon not running, or GPU unavailable. |
| State drift after many turns | WorldStatePatch validation errors. Look for "Failed to apply state update" in logs. |

### YAML Report Structure

Playtest reports (saved to `.scratch/playtest-reports/`) contain:

- `metadata` — timestamp, genre, duration, playbook used
- `steps[]` — per-step pass/fail, action, timing, screen capture
- `scores` — four dimensions with rationales
- `timing_summary` — avg/max response times, steps completed
- `errors[]` — any exceptions or failures captured
- `ux_findings` — (only if `--ux-review` was used) per-screen UX ratings

---

## 5. Command Reference

### Server/Client Commands

| Command | Purpose |
|---------|---------|
| `sidequest --server` | Start the game server |
| `sidequest --server --genre X` | Start with specific genre pack |
| `sidequest --server --port N` | Start on specific port |
| `sidequest --client ws://host:port` | Connect a client |
| `sidequest-renderer` | Start the renderer daemon |

### tmux Commands (for automated playtesting)

| Command | Purpose |
|---------|---------|
| `pf tmux create --role script --title "Playtest"` | Create a playtest pane |
| `pf tmux send "Playtest" "message"` | Send input to the game |
| `pf tmux read "Playtest" --history 50` | Read pane output (last 50 lines) |
| `pf tmux send "Playtest" "C-c"` | Send Ctrl+C to kill the app |
| `pf tmux close "Playtest"` | Close the playtest pane |

### In-Game Commands

| Command | Purpose |
|---------|---------|
| `/status` | Show character/party status |
| `/save` | Save current game state |
| `/map` | Display the world map |
| `/inventory` | View inventory |
| `/stats` | View character stats |
| `/tone` | Adjust genre alignment axes |
| `/help` | List available commands |

---

## Related

- `docs/turn-sequence-diagram.md` — Full sequence diagram of what happens during a turn
- `docs/how-to-play.md` — Player-facing guide (not for agents)
- `docs/wiring-audit-2026-03-23.md` — Known gaps between built and wired systems
