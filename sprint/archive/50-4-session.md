---
story_id: "50-4"
jira_key: ""
epic: "50"
workflow: "tdd"
---
# Story 50-4: Cloudflare Tunnel setup and server startup CLI (--server flag)

## Story Details
- **ID:** 50-4
- **Title:** Cloudflare Tunnel setup and server startup CLI (--server flag)
- **Jira Key:** (not in use)
- **Workflow:** tdd
- **Stack Parent:** none
- **Points:** 1
- **Priority:** p1

## Story Description
Add --server flag to CLI that starts the WebSocket game server, optionally sets up a Cloudflare Tunnel for remote play, and prints the connection URL. Uses GameServer from 50-2.

## Related Documents
- **PRD:** sprint/planning/prd-custom-game-client.md
- **ADR:** docs/adr-custom-game-client.md

## Workflow Tracking

**Workflow:** tdd
**Phase:** setup
**Phase Started:** 2026-03-22T17:31:00Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-22T17:31:00Z | - | - |

## Acceptance Criteria

### Functional Requirements
1. `sidequest --server` starts WebSocket server on default port (configurable via env var)
2. Interactive prompt: "Set up Cloudflare Tunnel for remote play? [y/n]"
3. If yes: Run `cloudflare-tunnel` CLI commands to:
   - Check if tunnel config exists (~/.cloudflare-tunnel/config.yaml)
   - If missing: Prompt for tunnel name + create via API
   - Start the tunnel daemon
   - Output: `ws://tunnel-url:port` to stdout
4. If no: Output `ws://localhost:port` to stdout
5. Server accepts WebSocket connections from client and routes to GameServer

### Quality
- Tests cover both tunnel and non-tunnel paths
- Error handling for missing cloudflare-tunnel CLI
- Graceful shutdown on Ctrl+C (cleanup tunnel if started)

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

No upstream findings recorded yet.

## Design Deviations

Agents log spec deviations as they happen — not after the fact.
Each entry: what was changed, what the spec said, and why.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

No design deviations recorded yet.
