# Interactive Debug Session Guide

How to run an interactive debugging session against the Sidequest Discord bot using Claude Code, MCP tools, and a live Discord server. Based on the session that proved the image pipeline end-to-end (2026-03-19).

## Prerequisites

- Discord bot running in a tmux pane (`just discord`)
- Discord MCP server connected (provides `read-messages`, `send-message`)
- `/pf-discord-debug` skill loaded
- Log tail in a visible pane: `tail -f ~/.sidequest/logs/discord.log`

## The Core Loop

```
1. Send a message via MCP       →  mcp__discord__send-message
2. Watch the logs               →  tail discord.log
3. Read the Discord response    →  mcp__discord__read-messages
4. Correlate and diagnose       →  compare logs to Discord output
5. Fix code, restart, repeat    →  just discord
```

This loop is fast. You can go from hypothesis to fix to verification in under 2 minutes.

## Setup

### Start the bot in a dedicated pane

```bash
just discord
```

This kills any existing instance, waits, and starts fresh. The startup banner shows the git commit hash and dirty marker so you always know what code is running.

### Open a log tail alongside

Split a pane next to the bot and tail the log:

```bash
tail -f ~/.sidequest/logs/discord.log
```

Log lines show bracketed source names: `[sidequest.discord.bot]`, `[sidequest.orchestrator]`, `[sidequest.renderer.queue]` — so you can tell at a glance what component generated each line.

### Wipe state for a clean start

```bash
rm -f ~/.sidequest/saves/state.json
```

The bot auto-saves after every turn. If the game is stuck (combat loop, stale sessions), wipe the save and restart.

## Debugging Patterns

### Pattern: "Is the pipeline connected?"

Send a simple message and trace it through the logs:

```
Send:  "I look around. Where am I?"
Watch: [sidequest.discord.bot] → [sidequest.orchestrator] → response
```

If you see the orchestrator log but no response in Discord, the bot's message delivery is broken. If you don't see the orchestrator log, the message isn't reaching the game loop.

### Pattern: "Why aren't images rendering?"

Add diagnostic logging at each pipeline stage and trace the gap:

```
[orchestrator] Render pipeline: render_queue=<CachedRenderQueue>   ← queue exists?
[orchestrator] Scene cues extracted: 1 cues                        ← interpreter found something?
[orchestrator] Submitting cue: tier=SCENE_ILLUSTRATION             ← submitted to queue?
[renderer.queue] RenderQueue processing cue: tier=...              ← worker picked it up?
[renderer.queue] RenderQueue cue complete: path=/tmp/render_xxx    ← GPU finished?
[image_delivery] Posted image to game channel                      ← delivered to Discord?
```

Each missing log line tells you exactly where the break is. In our session:
- First gap: SceneInterpreter returned 0 cues (input too simple)
- Second gap: Image rendered but `players` set was empty (no delivery target)
- Third gap: Image delivered to DMs but bot can't DM another bot

### Pattern: "Is my code change picked up?"

The startup banner shows the commit hash:

```
sidequest @ fa62992 (dirty)
```

If it says `(dirty)`, your editable install has uncommitted changes — they're live. If the hash is old, you're running stale code. `just discord` always restarts fresh.

### Pattern: "Stale agent sessions"

If you see `No conversation found with session ID: xxx`, the Claude CLI sessions have expired or the save was wiped. The auto-reset logic catches this:

```
[orchestrator] Agent 'combat' session xxx is stale — resetting to fresh session
```

If this doesn't fire, wipe saves and restart.

### Pattern: "What prompt is SDXL getting?"

The scene cue subject is logged. Compare it to what appears in Discord. If the image doesn't match the scene, the prompt composition is wrong. Check:
- Is PromptComposer wired? (genre pack art style flowing through)
- Is the subject extraction pulling the right sentence? (not raw narration dump)
- Is the CLIP 77-token limit being respected? (subject truncated to ~40 tokens)

## Team Composition

The most effective debug session used:

| Role | Purpose |
|------|---------|
| **You** (lead) | Send test messages, observe Discord, direct fixes |
| **Dev** | Fix code issues as they're discovered |
| **Architect** | Analyze root causes, review pipeline architecture |
| **TEA** | Run tests, write coverage for new wiring |

The Architect is especially valuable for finding *why* something is disconnected (e.g., "the event loop mismatch means the renderer worker task is orphaned on a dead loop"). The Dev fixes it. The TEA keeps tests green.

## Tips

1. **Start simple.** Send "I look around" before "I charge into battle." Verify basic narration works before testing images.

2. **Trace the full pipeline.** Don't guess where the break is. Add log lines at every stage and let the gap tell you.

3. **Wipe saves liberally.** In debug mode, stale game state causes more confusion than it's worth. Fresh state every restart.

4. **Watch the log pane, not just Discord.** Discord shows the user experience. Logs show what actually happened. The truth is in the logs.

5. **Cold starts are slow.** SDXL model loading takes 60-90 seconds on first render. Don't assume the render is broken — check if the worker subprocess is running and consuming RAM.

6. **MCP limitations.** `read-messages` shows `content` only, not embed descriptions. Bot narration is in embeds, so you'll see empty `content` fields. Logs confirm what was sent.

7. **Test one thing at a time.** After fixing a bug, restart and send one message to verify. Don't stack multiple fixes and hope.

8. **Commit frequently.** Every working milestone gets a commit. If something breaks later, you can always get back to a known-good state.

9. **Fresh agents when context gets high.** If an agent starts repeating itself or making mistakes, shut it down and spawn a fresh one on Opus. Context pressure degrades quality.

10. **The user sees Discord, you see logs.** The best debug sessions have both perspectives — the user reports what looks wrong ("that image is a shield medallion, not a battle scene") and you correlate it with the logs ("CLIP tokenized 'shield' as the dominant noun because the prompt was raw narration").
