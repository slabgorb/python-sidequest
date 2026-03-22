# Playtest Resume Prompt — 2026-03-22

**Copy-paste this as your first message after restarting Claude Code in sq-1.**

---

Interactive Discord playtest session. Read this whole prompt before doing anything.

## What we're doing

Shake-out playtest across genre packs. We're testing the Sidequest Discord bot by sending messages as the debug bot, observing responses via screenshots and logs, and cataloging bugs. Score each genre using the format in `.scratch/discord-debug-findings-from-sq2.md`.

## Architecture (two bots, one channel)

- **Sidequest Bot** (game server) — runs via `sidequest --discord --genre <genre>`. Uses `DISCORD_TOKEN`. This is the game.
- **Sidequest Debugger** (our puppet) — controlled via Discord MCP `discord_send_message`. Uses `DISCORD_BOT_TOKEN` (which is set to `DISCORD_DEBUG_TOKEN` in .zshrc). This is how we send player messages.
- Both bots are in `#sidequest` channel (ID: `1483787670369996840`) on the Slabgorb Discord server.

## Debug loop (every turn)

1. Send message as debugger: `mcp__discord__discord_send_message` with channelId `1483787670369996840`
2. Wait 5-10 seconds for bot response
3. Screenshot: `screencapture -l88 -o /tmp/discord-sidequest.png` then `Read /tmp/discord-sidequest.png`
4. Logs: `tmux capture-pane -t %32 -p -S -50` (log tail runs there)
5. Correlate screenshot (what player sees) with logs (what backend did)
6. Note bugs in `.scratch/discord-debug-findings-session2.md`

## MCP limitation

`discord_get_message_history` can NOT read embed content — bot narration is in embeds. You MUST use screenshots to see what the bot actually said. Logs show the backend pipeline.

## Genre packs to test

- `mutant_wasteland` — START HERE (untested)
- `elemental_harmony` — test second (untested)
- `low_fantasy` — tested in session 1, retest to verify fixes

For each genre: play 20+ turns covering narration, combat attempts, NPC interaction, slash commands (/inventory, /character, /help, /map), renders, and music cues.

## Bot startup

```bash
pkill -9 -f sidequest; sleep 2
rm -f ~/.sidequest/saves/state.json    # clean state
sidequest --discord --genre mutant_wasteland > /tmp/sidequest-debug.log 2>&1 &
```

Check startup: `tail -20 /tmp/sidequest-debug.log`
The `start_recording` voice error is expected and non-fatal — ignore it.

## Coordination with SQ2

There is another Claude Code instance running in tmux window "Q2" (the SQ2 repo at `/Users/keithavery/Projects/sq-2`). It has its own SM and is on fix duty — waiting for bugs from us.

### How to send bugs to SQ2

1. **Write to the shared coordination file:** `/Users/keithavery/Projects/sq-bug-coordination.md`
   - Add entries under the Communication Log section at the bottom
   - Format: `- [SQ1 HH:MM] BUG: {description}. File: {file}. Severity: {P0-P4}`
   - For hard bugs, add a section under "SQ2 — CLAIMED" with full reproduction steps

2. **The coordination file is the ONLY way to talk to SQ2.** They poll it. No other mechanism.

3. **Bug triage:**
   - **Easy bugs** (typos, wrong strings, simple config): Fix yourself, commit, push develop, note `[PUSHED]` in coord file
   - **Hard bugs** (pipeline breaks, agent logic, multi-file changes): Write full repro to coord file for SQ2
   - **Blocking bugs** (bot crashes, can't continue playtest): Fix yourself if quick, otherwise escalate to SQ2 with `BLOCKING` tag

4. **Git sync protocol:**
   - `git pull --rebase origin develop` BEFORE starting each fix and before restarting bot
   - Feature branches for fixes, merge to develop when done
   - `git push origin develop` immediately after merge
   - Write `[PUSHED]` in coord file so SQ2 knows to pull
   - SQ2 does the same — check for their `[PUSHED]` notes and pull before restarting bot

5. **Bot restart after fixes:**
   - Write `RESTARTING: bot — {reason}` in coord file restart status section
   - `pkill -9 -f sidequest; sleep 2; rm -f ~/.sidequest/saves/state.json`
   - `sidequest --discord --genre <current_genre> > /tmp/sidequest-debug.log 2>&1 &`
   - Verify startup, write `READY: bot` in coord file

6. **Current coord file state:** SQ2 finished ALL available stories, is in playtest fix mode. All their entries show DONE/merged. They're waiting for us to find bugs.

## Previous findings

Read `.scratch/discord-debug-findings-from-sq2.md` for session 1 results:
- Narration: 10/10 (excellent across all genres)
- Crunch: 2/10 (combat agent never triggers, no mechanical HP/XP)
- Renders: 7/10 (genre styles work, characters over-geared)
- Audio: 1/10 (music pipeline works but players hear nothing — DAVE protocol blocks Discord voice)

15 bugs were fixed in session 1. We want to verify those fixes landed and find new bugs across genres.

## Known issues (not bugs, just current state)

- Voice input (`start_recording`) fails — discord.py 2.7 doesn't have py-cord's recording API. Stretch goal.
- Audio delivery to players blocked by DAVE protocol — known, story exists
- Welcome embed says "Dungeon Master" — should say "Narrator"

## Story 37-8 status

Story 37-8 (announce abilities on Discord) is complete — dev work done, 12/12 tests passing, branch `feat/37-8-announce-abilities-discord-v2` pushed. Needs review phase when playtest is done. Don't worry about it during playtest.

## What NOT to do

- Don't activate as SM agent — this is a playtest session, not sprint workflow
- Don't read implementation files to "understand the code" — just play the game and observe
- Don't try to fix voice input — it's a known limitation
- Don't use `discord_get_message_history` to read bot responses — it can't see embeds, use screenshots

## Session context (from conversation before this restart)

- Token was revoked 11 times total. Root cause finally identified and fixed (see below).
- Game is in ~1.5 hours (noon EST 2026-03-22). No time to waste.
- User is frustrated. Do NOT say "hopefully" or hedge. Just verify and go.
- Story 37-8 review can wait. Playtest is the priority.
- If token fails AGAIN: escalate immediately, don't repeat the same cheerful instructions.

## TOKEN REVOCATION ROOT CAUSE — FIXED 2026-03-22

**Problem:** `claude mcp add -e DISCORD_BOT_TOKEN=$VALUE` resolves the env var at add-time and
bakes the LITERAL token into the MCP config JSON. Any inspection of that config — `claude mcp get`,
`claude mcp show`, or Claude reading the config file — dumps the raw token into conversation text.
Discord's automated token scanning detects it and revokes the token. This happened 11 times.

**Fix:** Created `.scratch/discord-mcp-wrapper.sh` — a wrapper script that reads `DISCORD_DEBUG_TOKEN`
from the shell environment at runtime and passes it to discord-mcp. The MCP config now only stores
the path to the wrapper script, never the token value.

**If the token needs to be reset again, the steps are:**
1. User regenerates token at Discord Developer Portal (app ID: `1483972616116244480`)
2. User updates `DISCORD_DEBUG_TOKEN=` in `~/.zshrc`
3. User runs: `! source ~/.zshrc`
4. Restart Claude Code (MCP servers re-launch on startup, wrapper reads fresh env var)

That's it. No `claude mcp remove/add` needed anymore — the wrapper is already configured.

**NEVER run `claude mcp get discord` or any command that prints MCP config details.**
**NEVER use `-e` flag to pass tokens to `claude mcp add`.**
**NEVER print, echo, or log any token value.**

## Start sequence

1. Verify bot is running: `pgrep -f sidequest`
2. If not running, start it (see Bot startup above)
3. **Verify Discord MCP token is valid BEFORE sending any message:**
   ```bash
   # Check token length (do NOT print the actual token value — Discord will revoke it)
   echo $DISCORD_DEBUG_TOKEN | wc -c
   # Verify it works against Discord API
   curl -s -H "Authorization: Bot $DISCORD_DEBUG_TOKEN" https://discord.com/api/v10/users/@me | python3 -c "import json,sys; d=json.load(sys.stdin); print(d.get('username','FAILED: ' + d.get('message','unknown')))"
   ```
   - If it prints "Sidequest Debugger" (or similar): you're good, proceed to step 5
   - If it prints "FAILED: 401: Unauthorized": token is revoked. See step 4
4. **If 401 — token is revoked.** Tell the user:
   - Regenerate token at Discord Developer Portal (debug bot app ID: `1483972616116244480`)
   - Update `DISCORD_DEBUG_TOKEN=` in `~/.zshrc`
   - User runs: `! source ~/.zshrc`
   - Restart Claude Code (wrapper script reads fresh env var on startup)
   - **The wrapper approach (`.scratch/discord-mcp-wrapper.sh`) is already configured — no mcp remove/add needed**
   - **DO NOT** run `claude mcp get discord` — it prints config values and can leak tokens
   - **DO NOT** print/echo/log the token value
5. Send a test message to channel `1483787670369996840`
6. Take initial screenshot to confirm bot is online
7. Begin playtest with: "I look around. Where am I?"
