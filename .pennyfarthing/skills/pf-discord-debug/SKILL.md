---
name: discord-debug
description: |
  Interactive debugging session with the Sidequest Discord bot. Use when testing bot behavior,
  monitoring game sessions, sending test inputs, or diagnosing issues with the Discord integration.
  Opens a live debug loop where you can observe and interact with the bot through Discord.
args: "[start|status|test-turn|inject|tail|webui]"
---

# /pf-discord-debug - Interactive Discord Debug Session

Run an interactive debugging session against your Sidequest Discord bot. Monitor bot output,
send test inputs, and diagnose issues — all from Claude Code while watching Discord.

<run>
Use the Discord MCP tools to observe and interact with the running Sidequest bot:
- `mcp__discord__read-messages` to monitor channels and check bot status
- `mcp__discord__send-message` to inject test inputs and simulate player actions
Combine with `ps aux | grep sidequest` and log tailing for full debug context.
</run>

<output>
Varies by subcommand:
- start: Server discovery, channel list, bot online status
- status: Bot last-seen, active players, session state
- test-turn: Turn submission result, bot response, latency
- inject: Message delivery confirmation
- tail: Recent messages with author, content, timestamps
</output>

<critical>
This skill uses the Discord MCP tools (read-messages, send-message). The Sidequest bot must be
running separately (e.g., `sidequest --discord` or `just discord`). This skill observes and
interacts with the bot through Discord — it does not start the bot.
</critical>

## Two-Bot Architecture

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
- **Debug Bot** — connected via Discord MCP, controlled by Claude Code. Uses `DISCORD_DEBUG_TOKEN`. Appears as a different user in Discord so it can interact with the game bot like a player would.

### Environment Variables

| Variable | Purpose |
|----------|---------|
| `DISCORD_TOKEN` | Game bot token |
| `DISCORD_APP_TOKEN` | Game bot application token |
| `DISCORD_SIDEQUEST_BOT_ID` | Game bot user ID |
| `DISCORD_DEBUG_TOKEN` | Debug bot token |
| `DISCORD_DEBUG_APP_TOKEN` | Debug bot application token |
| `DISCORD_SIDEQUEST_DEBUG_BOT_ID` | Debug bot user ID |

## Commands

| Command | Purpose |
|---------|---------|
| `/pf-discord-debug start` | Start a debug session — discover server, channels, bot status |
| `/pf-discord-debug status` | Check bot presence and recent activity |
| `/pf-discord-debug test-turn` | Send a test `/turn` action via a channel and watch for response |
| `/pf-discord-debug inject <channel> <message>` | Send arbitrary message to a channel |
| `/pf-discord-debug tail <channel> [count]` | Tail recent messages from a channel (like `tail -f`) |
| `/pf-discord-debug webui snapshot` | Accessibility snapshot of Discord tab (reads embed text from DOM) |
| `/pf-discord-debug webui screenshot` | Screenshot the Discord browser tab |
| `/pf-discord-debug webui send <message>` | Type and send a message via the web UI |
| `/pf-discord-debug webui read-embeds` | Extract embed content from the last N messages using DOM queries |

## Debug Session Workflow

### 1. Start a Debug Session

```
/pf-discord-debug start
```

This will:
1. Read messages from common channels (general, bot-testing, party) to discover server layout
2. Look for Sidequest bot messages to confirm the bot is online
3. Report server name, available channels, bot status, and recent activity
4. Set up the debug context for follow-up commands

### 2. Monitor Bot Activity

```
/pf-discord-debug tail party-channel 20
```

Reads the last N messages from a channel and displays them with timestamps, authors,
and embed content. Useful for watching narration delivery, join messages, and error responses.

### 3. Test Turn Submission

```
/pf-discord-debug test-turn
```

Sends a test message to the bot-testing channel simulating player interaction,
then reads back responses to verify the bot handled it correctly. Reports:
- Whether the bot acknowledged the action
- Response latency (approximate)
- Any error messages returned
- Turn resolution status

### 4. Inject Test Messages

```
/pf-discord-debug inject party-channel "React with ⚔️ to join the quest!"
```

Send any message to any channel. Useful for:
- Simulating bot messages to test client rendering
- Posting test embeds
- Triggering bot reactions

### 5. Check Bot Status

```
/pf-discord-debug status
```

Reads recent messages across channels to determine:
- Is the bot posting messages? (last seen timestamp)
- Are there error messages or timeouts?
- How many players are active?
- Is a game session in progress?

## Log-Correlated Debug Loop

The core interactive debugging flow: send a message, watch the backend logs, read the Discord
response, and correlate what happened end-to-end.

### Steps

1. **Capture the tmux pane baseline** (so you can diff later):
   ```bash
   tmux -L pf capture-pane -t '%123' -p -S -5 > /tmp/before.log
   ```

2. **Send a test message via MCP:**
   ```
   mcp__discord__send-message channel=sidequest message="I search the room for clues."
   ```

3. **Wait for the bot to respond** (~30-45s typical), then capture logs:
   ```bash
   tmux -L pf capture-pane -t '%123' -p -S -30 > /tmp/after.log
   ```

4. **Read Discord response:**
   ```
   mcp__discord__read-messages channel=sidequest limit=3
   ```
   Note: Bot responses are embeds — MCP shows empty `content` field. The user sees the
   actual narration in Discord. Logs show what happened on the backend.

5. **Correlate:** Compare the log output (state patches, validation errors, agent responses)
   with the Discord output (timing, presence of response, embed count). Look for:
   - `Failed to apply state update` — WorldStatePatch validation errors
   - `Invalid JSON string` — world_state agent returned garbage
   - Response latency (timestamp delta between MCP send and bot response)
   - Multiple embeds (long response was split at 4096-char limit)

### Key log file
Once file logging is active: `~/.sidequest/logs/discord.log`

### MCP limitation
The Discord MCP `read-messages` tool reads `content` only, not embed descriptions.
Bot narration is exclusively in embeds, so you can confirm *that* it responded but not
*what* it said. Use **Discord screenshots** (see below) + logs for content validation.

### Discord Window Screenshots (macOS)

The MCP can't read embeds, but you can screenshot the Discord window directly to see
rendered images, embed text, and the full player experience. This is critical for
verifying image delivery, scene subjects, and embed formatting.

**Step 1 — Get the Discord window ID:**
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

**Step 2 — Capture the window:**
```bash
screencapture -l<WINDOW_ID> -o /tmp/discord-sidequest.png
```
Note: no space between `-l` and the window ID. The `-o` flag omits the window shadow.

**Step 3 — View the screenshot:**
```
Read /tmp/discord-sidequest.png
```
Claude Code can read images directly — the screenshot will show embeds, rendered images,
captions, and the full Discord UI.

**When to use screenshots:**
- Verifying image delivery (embeds show as empty `content` via MCP)
- Checking embed formatting (titles, descriptions, footers)
- Confirming render subject matches the action
- Debugging NullRenderer fallback behavior
- Before/after comparisons when fixing image pipeline issues

**Tip:** Take a screenshot before and after sending a test message to create a visual diff
of the bot's response.

## Playwright Web UI

An alternative to screenshots: use the Playwright MCP to drive the Discord web app directly. This
lets you read rendered embeds, interact with buttons, and observe the full player experience
programmatically — solving the core MCP limitation of not being able to read embed content.

### Prerequisites

- Discord must be open in a **browser tab** (not the desktop app), logged in
- Navigate to `https://discord.com/channels/<guild-id>/<channel-id>`
- The Playwright MCP must be available in your Claude Code session

### Playwright MCP Tools

| Tool | Purpose |
|------|---------|
| `browser_navigate` | Open the Discord channel URL |
| `browser_snapshot` | Get the accessibility tree — includes embed text, image alt text |
| `browser_take_screenshot` | Full visual capture of the browser tab |
| `browser_click` | Click buttons, reactions, slash command options |
| `browser_evaluate` | Run JS to extract specific DOM content |

### Subcommands

#### `/pf-discord-debug webui snapshot`

Takes an accessibility snapshot of the Discord browser tab. The accessibility tree includes
embed descriptions, image alt text, button labels, and message content that Discord MCP's
`read-messages` cannot see.

```
1. browser_snapshot → read the accessibility tree
2. Look for embed text, image descriptions, and button labels in the output
```

#### `/pf-discord-debug webui screenshot`

Screenshots the Discord browser tab via Playwright. Unlike macOS `screencapture`, this does
not require finding a window ID — it captures whatever tab Playwright is driving.

```
1. browser_take_screenshot → saves a visual capture
2. Read the screenshot to see rendered embeds, images, formatting
```

#### `/pf-discord-debug webui send <message>`

Types and sends a message through the Discord web UI input box. Useful when you want to
send as the logged-in user (not the debug bot).

```
1. browser_click → focus the message input box
2. browser_type → type the message
3. browser_press_key → Enter to send
```

#### `/pf-discord-debug webui read-embeds`

Extracts embed content from the last N messages using DOM queries. This is the primary
reason to use Playwright — it reads embed text that MCP cannot access.

```
1. browser_snapshot → find the last embed in the accessibility tree
2. browser_evaluate → document.querySelectorAll('[class*="embed"]') to extract text
3. Return embed titles, descriptions, footers, and image URLs
```

### Example: Reading Embeds That MCP Cannot See

```
1. Send a test message via MCP:
   mcp__discord__send-message channel=sidequest message="I search the room"

2. Wait for the bot to respond (~30-45s)

3. Take a Playwright snapshot to read the embed:
   browser_snapshot → look for embed content in the accessibility tree

4. If more detail needed, extract DOM content:
   browser_evaluate → document.querySelectorAll('[class*="embedDescription"]')

5. Take a screenshot for visual confirmation:
   browser_take_screenshot
```

### When to Use: MCP vs Screenshots vs Playwright

| Method | Reads embeds | Sees images | Interacts | Speed |
|--------|-------------|-------------|-----------|-------|
| Discord MCP `read-messages` | No (content only) | No | Send only | Fast |
| macOS screenshot | Yes (visual) | Yes | No | Fast |
| Playwright snapshot | Yes (DOM text) | Alt text | Yes | Medium |
| Playwright screenshot | Yes (visual) | Yes | Yes | Medium |

Use MCP for quick send/receive loops. Use screenshots for visual spot checks. Use Playwright
when you need to read embed content programmatically or interact with the UI.

## Debugging Patterns

### Pattern: "Bot isn't responding"
1. `/pf-discord-debug status` — Is the bot posting at all?
2. Check if `sidequest --discord` process is running: `ps aux | grep sidequest`
3. `/pf-discord-debug tail bot-testing 10` — Any error messages?
4. Check bot logs: `tail -50 logs/discord.log` (if logging is configured)

### Pattern: "Narration not delivered"
1. `/pf-discord-debug tail party-channel 20` — See what was actually posted
2. `/pf-discord-debug test-turn` — Does a fresh turn resolve?
3. Check DM delivery by reading bot-testing or DM channels

### Pattern: "Turn timeout issues"
1. `/pf-discord-debug tail party-channel 30` — Look for timeout messages
2. Check timing between turn submissions and resolutions
3. `/pf-discord-debug inject bot-testing "/turn I wait and observe"` — Test timeout action

### Pattern: "Character creation flow"
1. `/pf-discord-debug tail bot-testing 50` — Watch the creation flow messages
2. Look for embed formatting, button interactions, selection prompts
3. Verify portrait/thumbnail delivery in messages

## Channel Conventions

Common Sidequest Discord channels:
- **party-channel** / **quest** — Main game narration channel
- **bot-testing** — Test channel for development
- **general** — Server general chat

Adjust channel names to match your server's actual configuration.

## Integration with Bot Code

Key files to reference when debugging:
- `sidequest/discord/bot.py` — Main bot class, message routing, narration delivery
- `sidequest/discord/character_create.py` — Character creation DM flow
- `sidequest/discord/image_delivery.py` — Portrait/map image delivery
- `sidequest/discord/commands/` — Slash commands (start, save, map)
- `sidequest/game/multiplayer_session.py` — Turn collection and resolution
