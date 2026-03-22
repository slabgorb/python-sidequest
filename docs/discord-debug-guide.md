# Interactive Discord Debugging Guide

How to run an interactive debugging session against the Sidequest Discord bot using Claude Code as the debug operator. You control the debug bot, observe the game bot, read logs, and take screenshots — all from within Claude Code.

## Architecture

Two Discord bots, one channel:

```
┌─────────────────┐         ┌──────────────────┐
│  Sidequest Bot   │◄────────│   Debug Bot       │
│  (game server)   │  sends  │  (MCP / Claude)   │
│                  │ messages │                   │
│  DISCORD_TOKEN   │         │ DISCORD_DEBUG_TOKEN│
└────────┬─────────┘         └───────────────────┘
         │                            ▲
         │ writes                     │ reads
         ▼                            │
  ~/.sidequest/logs/          Discord channel
    discord.log               + screenshots
```

- **Sidequest Bot** — the game server, running `sidequest --discord`. Uses `DISCORD_TOKEN`.
- **Debug Bot** — connected via Discord MCP, controlled by Claude Code. Uses `DISCORD_DEBUG_TOKEN`. Appears as a different user in Discord, so it can interact with the game bot like a player would.

## Environment Variables

These must be set in the shell environment (not just `.env`):

| Variable | Purpose |
|----------|---------|
| `DISCORD_TOKEN` | Game bot token |
| `DISCORD_APP_TOKEN` | Game bot application token |
| `DISCORD_SIDEQUEST_BOT_ID` | Game bot user ID |
| `DISCORD_DEBUG_TOKEN` | Debug bot token |
| `DISCORD_DEBUG_APP_TOKEN` | Debug bot application token |
| `DISCORD_SIDEQUEST_DEBUG_BOT_ID` | Debug bot user ID |
| `DISCORD_CHANNEL` | Game channel name (default: `sidequest`) |
| `DISCORD_GENRE` | Genre pack (default: `low_fantasy`) |

## Setup

### 1. Build and install from develop

```bash
git checkout develop
git pull origin develop
pip install -e .
```

The editable install (`-e`) means code changes are live immediately — no rebuild needed. The startup banner shows the commit hash and dirty marker so you always know what's running.

### 2. Start the game bot

```bash
just discord
```

This kills any existing instance and starts fresh. Equivalent to `sidequest --discord`.

### 3. Open a log tail

In a separate pane:

```bash
tail -f ~/.sidequest/logs/discord.log
```

Log lines show bracketed source names for pipeline tracing:
```
2026-03-19 [sidequest.discord.bot] INFO  Message from user: "I search the room"
2026-03-19 [sidequest.orchestrator] INFO  Routing to narrator agent
2026-03-19 [sidequest.renderer.queue] INFO  Submitting cue: tier=SCENE_ILLUSTRATION
```

### 4. Wipe state for a clean start (optional)

```bash
rm -f ~/.sidequest/saves/state.json
```

The bot auto-saves after every turn. Wipe if the game is stuck in a stale state.

## The Core Debug Loop

```
1. Send message as debug bot    →  Discord MCP send-message
2. Watch the log pane           →  tail -f discord.log
3. Read the Discord response    →  Discord MCP read-messages
4. Take a screenshot            →  screencapture (see below)
5. Correlate and diagnose       →  logs show backend, screenshot shows UX
6. Fix code, restart, repeat    →  just discord
```

### Sending messages (debug bot → game bot)

The Discord MCP `send-message` tool sends as the debug bot. The game bot sees this as a player message and processes it through the full pipeline.

### Reading responses

**MCP limitation:** `read-messages` shows `content` only, not embed descriptions. Bot narration is exclusively in embeds, so MCP shows empty content. Use logs + screenshots for what the bot actually said.

### Correlating with logs

Every message flows through a traceable pipeline:

```
[discord.bot]        → message received, routed to orchestrator
[orchestrator]       → agent selected, prompt composed
[agents.narrator]    → Claude response received
[renderer.queue]     → scene cue submitted (if applicable)
[image_delivery]     → image posted to channel (if applicable)
[discord.bot]        → narration embed delivered
```

A gap in this chain tells you exactly where the break is.

## Taking Screenshots

Discord is open on this Mac. Screenshots show what MCP can't: rendered images, embed text, formatting, and the full player experience.

### Step 1 — Get the Discord window ID

```bash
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
```

### Step 2 — Capture the window

```bash
screencapture -l<WINDOW_ID> -o /tmp/discord-sidequest.png
```

No space between `-l` and the window ID. `-o` omits the shadow.

### Step 3 — View the screenshot

Claude Code can read images directly:

```
Read /tmp/discord-sidequest.png
```

### When to screenshot

- After sending a message to see the bot's response (embeds, images, formatting)
- To verify image delivery (render pipeline end-to-end)
- To check embed layout (titles, descriptions, footers, tier labels)
- Before/after comparisons when fixing visual issues
- To report what the player actually sees vs what the logs say

## Debugging Patterns

### "Is the pipeline connected?"

Send a simple message and trace through logs:

```
Send:  "I look around. Where am I?"
Watch: [discord.bot] → [orchestrator] → [agents.narrator] → response in channel
```

If orchestrator logs but no Discord response → message delivery broken.
If no orchestrator log → message routing broken.

### "Why aren't images rendering?"

Trace each stage:

```
[orchestrator]      Scene cues extracted: N cues         ← interpreter found something?
[orchestrator]      Submitting cue: tier=LANDSCAPE       ← submitted to render queue?
[renderer.queue]    Processing cue: tier=LANDSCAPE       ← worker picked it up?
[renderer.queue]    Cue complete: path=/tmp/render_xxx   ← GPU finished?
[image_delivery]    Posted image to game channel         ← delivered to Discord?
```

### "Is my code change picked up?"

Check the startup banner:

```
sidequest @ fa62992 (dirty)
```

`(dirty)` = uncommitted changes are live. If the hash is old, restart with `just discord`.

### "Music playing correctly?"

Watch for MusicDirector and audio pipeline logs:

```
[agents.music_director]  Interpreting narrative for cues
[audio.queue]            Playing track: exploration_ambient.ogg
[discord.voice_adapter]  Streaming audio to voice channel
```

Take a screenshot to see the Discord voice channel indicator.

### "Stale agent sessions"

If you see `No conversation found with session ID: xxx`, wipe saves and restart:

```bash
rm -f ~/.sidequest/saves/state.json
just discord
```

## Visual Debugging Checklist

For a full visual audit, screenshot and verify:

- [ ] Narration embeds render with proper formatting
- [ ] Scene illustrations appear with correct tier labels (Battlefield, Scene, Portrait, etc.)
- [ ] Render subjects match the narrative action
- [ ] Character creation DM flow has proper embeds and buttons
- [ ] Voice channel shows the bot connected and streaming
- [ ] `/inventory`, `/character`, `/help` commands produce correct embeds
- [ ] Long narration splits correctly at 4096-char embed limit

## SQ2 Sister Repo

The sister repo at `/Projects/sq-2` runs the same codebase in a parallel tmux window. Useful for:

- Running a second instance for side-by-side comparison
- Testing changes in sq-2 while sq-1 stays on a known-good commit
- Multiplayer testing (two bot instances, two player perspectives)

## Discord Web UI via Playwright

An alternative to screenshots: use the Playwright MCP to drive the Discord web app directly. This lets you read rendered embeds, see images, interact with buttons, and observe the full player experience programmatically.

### Advantages over screenshots

- **Read embed text** — Playwright can snapshot the DOM, giving you actual embed content that Discord MCP's `read-messages` can't see
- **Interact with UI** — click buttons, select options, scroll through history
- **Automated checks** — take snapshots at key moments, compare before/after
- **No window ID hunting** — works regardless of window state

### Setup

Discord must be open in a browser tab (not the desktop app) for Playwright to drive it.

Key URLs:
```
https://discord.com/channels/@me                                    # DMs view
https://discord.com/channels/698945531686420591/1483787670369996840  # #sidequest game channel
https://discord.com/channels/<guild-id>/<channel-id>                # Other channels
```

Navigate to the sidequest game channel before starting a debug session.

### Key Playwright MCP tools

| Tool | Purpose |
|------|---------|
| `browser_navigate` | Open the Discord channel URL |
| `browser_snapshot` | Get the accessibility tree — includes embed text, image alt text |
| `browser_take_screenshot` | Full visual capture of the browser tab |
| `browser_click` | Click buttons, reactions, slash command options |
| `browser_evaluate` | Run JS to extract specific DOM content |

### Example: Read the last bot response

```
1. browser_snapshot     → find the last embed in the accessibility tree
2. browser_evaluate     → document.querySelectorAll('[class*="embed"]') to extract text
3. browser_take_screenshot → visual confirmation
```

### When to use Playwright vs screenshots vs MCP

| Method | Reads embeds | Sees images | Interacts | Speed |
|--------|-------------|-------------|-----------|-------|
| Discord MCP `read-messages` | No (content only) | No | Send only | Fast |
| macOS screenshot | Yes (visual) | Yes | No | Fast |
| Playwright snapshot | Yes (DOM text) | Alt text | Yes | Medium |
| Playwright screenshot | Yes (visual) | Yes | Yes | Medium |

Use MCP for quick send/receive loops. Use screenshots for visual spot checks. Use Playwright when you need to read embed content programmatically or interact with the UI.

## Troubleshooting

### Discord MCP returns 401 Unauthorized

The Discord MCP plugin gets its bot token from its own config file, **not** from your shell environment. Even if `DISCORD_DEBUG_TOKEN` is in `.zshrc`, the MCP server won't see it unless the token is explicitly set in the MCP config.

**Fix:** Add the token to the MCP config's `env` block:

```
File: ~/.claude/plugins/marketplaces/claude-plugins-official/external_plugins/discord/.mcp.json
```

```json
{
  "mcpServers": {
    "discord": {
      "command": "bun",
      "args": ["run", "--cwd", "${CLAUDE_PLUGIN_ROOT}", "--shell=bun", "--silent", "start"],
      "env": {
        "DISCORD_BOT_TOKEN": "<paste DISCORD_DEBUG_TOKEN value here>"
      }
    }
  }
}
```

**After editing:** Restart Claude Code so the MCP server relaunches with the new env.

**Why DISCORD_DEBUG_TOKEN?** The MCP controls the debug bot, not the game bot. If you pointed it at `DISCORD_TOKEN`, the MCP would fight the running game server for control of the same bot.

## Tips

1. **Start simple.** "I look around" before "I charge into battle." Verify narration before testing images.
2. **Trace the full pipeline.** Don't guess — read the log gap.
3. **Wipe saves liberally.** Stale game state causes more confusion than it's worth in debug mode.
4. **Watch logs, not just Discord.** Discord shows UX. Logs show truth.
5. **Cold starts are slow.** SDXL model loading takes 60-90s. Don't assume the render is broken — check if the worker subprocess is running.
6. **Test one thing at a time.** Fix → restart → one message → verify. Don't stack fixes.
7. **Commit milestones.** Every working state gets a commit. If something breaks, you can get back.
8. **Screenshots are your embed reader.** MCP can't read embeds. Screenshots can.

## Team Composition for Debug Sessions

| Role | Purpose |
|------|---------|
| **You** (lead) | Send test messages, observe Discord, direct fixes |
| **Dev** | Fix code issues as discovered |
| **Architect** | Analyze root causes, pipeline architecture |
| **TEA** | Run tests, write coverage for new wiring |

The Architect finds *why* something is disconnected. The Dev fixes it. The TEA keeps tests green.

## Related

- `/pf-discord-debug` — skill for interactive debug commands
- `docs/interactive-debug-session.md` — original session notes
- `sidequest/discord/bot.py` — main bot class
- `sidequest/orchestrator.py` — agent coordination
- `sidequest/logging_config.py` — log configuration
