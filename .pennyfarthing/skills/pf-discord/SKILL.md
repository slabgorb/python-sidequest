---
name: discord
description: |
  Interact with Discord channels via MCP. Use when reading messages from Discord,
  sending messages to channels, or monitoring bot activity in a Discord server.
args: "[read|send|watch]"
---

# /pf-discord - Discord Channel Interaction

Use the Discord MCP tools to interact with your Discord server directly from Claude Code.

<run>
Use the Discord MCP tools directly:
- `mcp__discord__read-messages` with channel name and optional server/limit
- `mcp__discord__send-message` with channel name and message text
</run>

<output>
Read: Returns recent messages with author, content, timestamps, and embeds.
Send: Confirms message delivery to the specified channel.
</output>

## Quick Reference

| Command | Purpose |
|---------|---------|
| `/pf-discord read <channel>` | Read recent messages from a channel |
| `/pf-discord send <channel> <message>` | Send a message to a channel |
| `/pf-discord watch <channel>` | Read the latest messages and summarize activity |

## Tools

Two MCP tools are available:

### Read Messages
```
mcp__discord__read-messages
  channel: "channel-name" or channel ID (required)
  server: "server-name" or server ID (optional)
  limit: number of messages, max 100 (default 50)
```

### Send Message
```
mcp__discord__send-message
  channel: "channel-name" or channel ID (required)
  message: "text to send" (required)
  server: "server-name" or server ID (optional)
```

## Usage Patterns

### Read recent messages
```
/pf-discord read general
```
Reads the last 50 messages from #general. Use `limit` for fewer/more.

### Send a message
```
/pf-discord send bot-testing "Hello from Claude Code!"
```

### Watch a channel
```
/pf-discord watch party-channel
```
Reads recent messages and provides a summary of activity, bot responses, errors, and player interactions.

## Notes

- Channel names should match your Discord server's channel names exactly
- The Discord MCP bot must be running and connected to your server
- If the bot is only in one server, the `server` parameter is optional
- Messages sent via MCP appear as the Discord MCP bot user, not the Sidequest bot
- Bot narration uses embeds — MCP `read-messages` shows empty `content`. Use `screencapture` to see embeds (see `/pf-discord-debug` for full instructions)
