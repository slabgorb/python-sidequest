# Playtest Guide

How to run playtests against sidequest, for humans and agents. Two modes: TUI (terminal) and Discord (multiplayer). Pick whichever matches what you are testing.

| Mode | Best for | Skill |
|------|----------|-------|
| **TUI** | Solo gameplay, character creation, narrative quality, latency | `/pf-playtest` |
| **Discord** | Multiplayer, embeds, image delivery, voice, slash commands | `/pf-discord-debug` |

---

## 1. Prerequisites Checklist

Run these before either mode. Every item should pass.

| Check | Command | Expected |
|-------|---------|----------|
| Python 3.11+ | `python --version` | 3.11.x or higher |
| Package installed | `pip install -e .` | No errors |
| Claude CLI available | `claude --version` | Version string (not "command not found") |
| Genre pack exists | `ls genre_packs/low_fantasy/` | YAML files present |
| tmux running (TUI only) | `tmux list-sessions` | At least one session |
| Renderer daemon (optional) | `ps aux \| grep sidequest-renderer` | Process running for image/audio |
| Discord tokens (Discord only) | `echo $DISCORD_TOKEN` | Non-empty |
| Debug bot token (Discord only) | `echo $DISCORD_DEBUG_TOKEN` | Non-empty |
| Game state clean (optional) | `rm -f ~/.sidequest/saves/state.json` | Removes stale saves |

### Discord Environment Variables

| Variable | Purpose |
|----------|---------|
| `DISCORD_TOKEN` | Game bot token |
| `DISCORD_APP_TOKEN` | Game bot application token |
| `DISCORD_SIDEQUEST_BOT_ID` | Game bot user ID |
| `DISCORD_DEBUG_TOKEN` | Debug bot token (MCP) |
| `DISCORD_DEBUG_APP_TOKEN` | Debug bot application token |
| `DISCORD_SIDEQUEST_DEBUG_BOT_ID` | Debug bot user ID |
| `DISCORD_CHANNEL` | Game channel name (default: `sidequest`) |

---

## 2. TUI Playtest -- Quick Start

The TUI playtest runs sidequest in a tmux pane and interacts with it programmatically using a ReAct (Reason-Act-Observe) loop. The agent reads the screen, decides what to type, sends input, and polls for a response.

### Step-by-step

1. **Start the renderer daemon** (optional, for image/audio testing):
   ```bash
   sidequest-renderer &
   ```

2. **Create a tmux pane:**
   ```bash
   pf tmux create --role script --title "Playtest"
   ```

3. **Launch sidequest:**
   ```bash
   pf tmux send "Playtest" "sidequest --genre low_fantasy"
   ```

4. **Poll for startup** (2s initial wait, then retry up to 10s):
   ```bash
   pf tmux read "Playtest" --history 50
   ```
   Look for a character creation prompt (e.g., "name", "character", "welcome").

5. **Play through the game** using the ReAct loop:
   ```
   REASON:  Read screen output, determine what the app is showing.
   ACT:     Send input via `pf tmux send "Playtest" "your input here"`.
   OBSERVE: Wait 1-2s, then `pf tmux read "Playtest" --history 50`.
            If no response, back off and retry (LLM calls take 10-30s).
   RECORD:  Note pass/fail, timing, any errors.
   ```

6. **Score the experience** across four dimensions (see Section 5).

7. **Cleanup:**
   ```bash
   pf tmux send "Playtest" "/quit"
   # If app doesn't exit:
   pf tmux send "Playtest" "C-c"
   sleep 2
   pf tmux close "Playtest"
   ```
   Pane cleanup must happen even if steps fail.

### Default Playbook

| Step | Input | What to observe |
|------|-------|-----------------|
| Enter character name | `Thrain Ironforge` | Class/race selection or next prompt |
| Make scene choice | `1` | Narrative text, scene description |
| Confirm selection | `yes` or Enter | Game loop begins |
| Look around | `look around` | Environment description |
| Go north | `go north` | Location change |
| Check status | `/status` | Character/party display |
| Quit | `/quit` | Clean exit |

For each step, allow 10-30s for LLM responses. Mark steps as `pass`, `fail`, `warn`, or `skip`.

### TUI-Specific Notes

- Images do not render in tmux. Verify image generation via renderer logs, not the pane.
- The app uses Rich/Textual, so screen output includes ANSI formatting codes.
- If the app crashes (traceback visible), capture the error and attempt recovery.
- Adapt to what you see. If the app asks an unexpected question, answer it. Do not blindly follow the playbook.

### Report Output

Reports save to `.scratch/playtest-reports/<timestamp>-<genre>.yaml`. See the `/pf-playtest` skill for the full YAML schema.

---

## 3. Discord Playtest -- Quick Start

The Discord playtest uses a two-bot architecture: the Sidequest game bot runs the game, and a separate debug bot (controlled via Discord MCP) acts as a player.

```
Sidequest Bot (game server)  <-->  Discord channel  <-->  Debug Bot (MCP / Claude)
    DISCORD_TOKEN                                         DISCORD_DEBUG_TOKEN
    writes to ~/.sidequest/logs/discord.log
```

### Step-by-step

1. **Start the game bot:**
   ```bash
   just discord
   # or: sidequest --discord
   ```

2. **Open a log tail** in a separate pane:
   ```bash
   tail -f ~/.sidequest/logs/discord.log
   ```

3. **Verify the bot is online:**
   ```
   mcp__discord__read-messages channel=sidequest limit=5
   ```
   Look for recent bot messages or join announcements.

4. **Send a test message as the debug bot:**
   ```
   mcp__discord__send-message channel=sidequest message="I look around the room."
   ```

5. **Wait for the bot to respond** (30-45s typical for first message).

6. **Read the response:**
   ```
   mcp__discord__read-messages channel=sidequest limit=3
   ```

7. **Correlate with logs.** The MCP can confirm *that* the bot responded but not *what* it said (see embed limitation below). Check the log tail for the full pipeline trace:
   ```
   [discord.bot]    → message received
   [orchestrator]   → agent selected
   [agents.narrator]→ response generated
   [discord.bot]    → narration embed delivered
   ```

### Reading Embeds (MCP Limitation)

Bot narration lives in Discord embeds. The MCP `read-messages` tool only reads message `content`, not embed descriptions. Three workarounds:

| Method | Reads embeds | Sees images | Speed |
|--------|-------------|-------------|-------|
| macOS screenshot | Yes (visual) | Yes | Fast |
| Playwright snapshot | Yes (DOM text) | Alt text | Medium |
| Server logs | Yes (backend) | No | Fast |

**macOS screenshot** (fastest):
```bash
# Get the Discord window ID:
swift -e '
import Cocoa
let options = CGWindowListOption(arrayLiteral: .optionOnScreenOnly)
if let windowList = CGWindowListCopyWindowInfo(options, kCGNullWindowID) as? [[String: Any]] {
    for window in windowList {
        if let owner = window["kCGWindowOwnerName"] as? String, owner == "Discord" {
            let id = window["kCGWindowNumber"] as? Int ?? 0
            let name = window["kCGWindowName"] as? String ?? "N/A"
            print("ID: \(id), Name: \(name)")
        }
    }
}
'

# Capture (no space between -l and ID):
screencapture -l<WINDOW_ID> -o /tmp/discord-sidequest.png

# View:
Read /tmp/discord-sidequest.png
```

**Playwright** (programmatic, requires Discord open in a browser tab):
```
browser_snapshot  → read embed text from accessibility tree
browser_evaluate  → document.querySelectorAll('[class*="embedDescription"]')
```

### Discord-Specific Notes

- Wipe state for a clean start: `rm -f ~/.sidequest/saves/state.json`
- The debug bot appears as a different user, so the game bot treats its messages as player input.
- Cold starts are slow. SDXL model loading takes 60-90s. Check if the renderer subprocess is running before assuming images are broken.
- See `docs/discord-debug-guide.md` and the `/pf-discord-debug` skill for advanced debugging patterns.

---

## 4. What to Test (Edge Cases Checklist)

### Core Gameplay

- [ ] **Character creation** -- Name entry, class/race selection, confirmation. Does the flow complete without errors?
- [ ] **Basic exploration** -- "look around", "go north", "examine the door". Does the narrator respond coherently?
- [ ] **NPC interaction** -- "talk to the innkeeper", "buy a sword". Does the NPC respond in character?
- [ ] **Combat** -- "attack the goblin", "flee", "use healing potion". Does combat resolve correctly?
- [ ] **Slash commands** -- `/status`, `/save`, `/map`, `/quit`. Do they produce expected output?

### Error Resilience

- [ ] **Gibberish input** -- "asdfghjkl". Does the game handle it gracefully?
- [ ] **Empty input** -- Just pressing Enter. No crash?
- [ ] **Very long input** -- 500+ character message. Truncated or handled?
- [ ] **Rapid repeated input** -- Multiple messages before the first resolves. Queue or reject?

### State and Persistence

- [ ] **Save/load** -- `/save`, quit, relaunch. Does the game resume where you left off?
- [ ] **State consistency** -- After 5+ turns, does `/status` reflect what actually happened?

### Media Pipeline (verify in logs even if not visible in tmux)

- [ ] **Portrait generation** -- Character creation triggers a portrait render cue
- [ ] **Scene illustration** -- Exploration triggers scene render cues
- [ ] **Tactical sketch** -- Combat triggers a tactical map cue
- [ ] **Audio/TTS** -- Music director logs show track selection (if renderer running)

### Discord-Only

- [ ] **Multiplayer turns** -- Two players submit actions, both resolve
- [ ] **DM character creation** -- New player gets a DM flow, completes it, joins the channel
- [ ] **Voice channel** -- Bot joins voice, streams audio
- [ ] **Embed formatting** -- Narration embeds render with titles, descriptions, footers
- [ ] **Long narration split** -- Responses over 4096 chars split into multiple embeds
- [ ] **Image delivery** -- Rendered images appear in embeds with correct tier labels

---

## 5. Interpreting Results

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
| Traceback in pane | Python exception. Read the stack trace -- usually a missing import or bad state. |
| Empty narration | Narrator agent returned empty string. Check orchestrator logs. |
| "No conversation found" | Stale session ID. Wipe `~/.sidequest/saves/state.json` and restart. |
| Image cue logged but no image | Renderer daemon not running, or GPU unavailable. |
| Discord embed empty | Bot sent embed but description was null. Check narrator response in logs. |
| State drift after many turns | WorldStatePatch validation errors. Look for "Failed to apply state update" in logs. |

### YAML Report Structure

TUI playtest reports (saved to `.scratch/playtest-reports/`) contain:

- `metadata` -- timestamp, genre, duration, playbook used
- `steps[]` -- per-step pass/fail, action, timing, screen capture
- `scores` -- four dimensions with rationales
- `timing_summary` -- avg/max response times, steps completed
- `errors[]` -- any exceptions or failures captured
- `ux_findings` -- (only if `--ux-review` was used) per-screen UX ratings

---

## 6. Command Reference

### TUI Commands

| Command | Purpose |
|---------|---------|
| `pf tmux create --role script --title "Playtest"` | Create a playtest pane |
| `pf tmux send "Playtest" "message"` | Send input to the game |
| `pf tmux read "Playtest" --history 50` | Read pane output (last 50 lines) |
| `pf tmux send "Playtest" "C-c"` | Send Ctrl+C to kill the app |
| `pf tmux close "Playtest"` | Close the playtest pane |
| `sidequest --genre low_fantasy` | Launch the game (TUI mode) |
| `sidequest-renderer` | Start the renderer daemon |

### Discord Commands

| Command | Purpose |
|---------|---------|
| `just discord` | Start the game bot (kills existing instance first) |
| `sidequest --discord` | Start the game bot (manual) |
| `mcp__discord__send-message channel=X message="Y"` | Send message as debug bot |
| `mcp__discord__read-messages channel=X limit=N` | Read recent messages |
| `tail -f ~/.sidequest/logs/discord.log` | Follow server logs |
| `screencapture -l<ID> -o /tmp/discord.png` | Screenshot Discord window |
| `browser_snapshot` | Playwright: read DOM accessibility tree |
| `browser_take_screenshot` | Playwright: screenshot browser tab |

### In-Game Commands

| Command | Purpose |
|---------|---------|
| `/status` | Show character/party status |
| `/save` | Save current game state |
| `/map` | Display the world map |
| `/quit` | Exit the game |
| `/help` | List available commands |

---

## Related

- `/pf-playtest` -- Full TUI playtest skill with YAML report schema
- `/pf-discord-debug` -- Interactive Discord debug commands
- `docs/discord-debug-guide.md` -- Deep-dive on Discord debugging
- `docs/how-to-play.md` -- Player-facing guide (not for agents)
