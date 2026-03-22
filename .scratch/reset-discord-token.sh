#!/usr/bin/env bash
# Usage: ./reset-discord-token.sh <new-token>
# Regenerate at: https://discord.com/developers/applications/1483972616116244480/bot
# After running: restart Claude Code
#
# The wrapper script (.scratch/discord-mcp-wrapper.sh) is already configured
# in the MCP config. This script just updates .zshrc and verifies the token.
# No claude mcp remove/add needed — the wrapper reads the env var at runtime.

set -euo pipefail

TOKEN="${1:-}"
if [[ -z "$TOKEN" ]]; then
  echo "Usage: $0 <new-discord-token>"
  exit 1
fi

# Update .zshrc
sed -i '' "s|^export DISCORD_DEBUG_TOKEN=.*|export DISCORD_DEBUG_TOKEN=${TOKEN}|" ~/.zshrc
echo "Updated ~/.zshrc"

# Source it for verification
export DISCORD_DEBUG_TOKEN="$TOKEN"

# Verify token works (without printing it)
RESULT=$(curl -s -H "Authorization: Bot $TOKEN" https://discord.com/api/v10/users/@me | python3 -c "import json,sys; d=json.load(sys.stdin); print(d.get('username','FAILED: ' + d.get('message','unknown')))")
echo "Token check: $RESULT"

if [[ "$RESULT" == FAILED* ]]; then
  echo "Token is bad. Try regenerating again."
  exit 1
fi

echo ""
echo "Done. Now restart Claude Code."
echo "The wrapper script will pick up the new token from DISCORD_DEBUG_TOKEN."
