#!/usr/bin/env bash
# Wrapper that passes DISCORD_DEBUG_TOKEN to discord-mcp at runtime
# so the literal token is never stored in Claude's MCP config.
export DISCORD_BOT_TOKEN="Bot $DISCORD_DEBUG_TOKEN"
exec npx -y discord-mcp@latest
