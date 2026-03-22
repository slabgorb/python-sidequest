---
parent: 41-context.md
workflow: tdd
---
# Story 41-4: Cloudflare Tunnel setup and server startup CLI

## Business Context

The host needs to run one command to start the game and get a shareable URL for remote players. This story adds `sidequest --server` to the CLI, wires it to `GameServer`, and wraps `cloudflared` tunnel startup so the URL appears in the terminal automatically.

The success moment: Keith runs `sidequest --server`, sees `wss://something.trycloudflare.com` printed in the terminal, texts it to his son, and the session starts.

## Technical Guardrails

- **Modify:** `sidequest/main.py` — add `--server` flag to `argparse`, same pattern as the existing `--discord` flag (see E9 context for the pattern)
- **Create:** `sidequest/server/cli.py` — `run_server(args)` entry point: loads genre pack, initializes `Orchestrator`, constructs `GameServer`, starts tunnel, runs aiohttp app
- **Tunnel subprocess:** `asyncio.create_subprocess_exec("cloudflared", "tunnel", "--url", f"localhost:{port}", stdout=PIPE, stderr=PIPE)`. Parse lines from stdout for a line matching `https://.*\.trycloudflare\.com`. Print it as the session URL.
- **Graceful missing cloudflared:** If `cloudflared` is not found (`FileNotFoundError`), log "cloudflared not found — players must use the local URL" and continue. Print `ws://localhost:{port}` as the fallback.
- **Port:** Default 8765, overridable with `--port N`
- **Genre pack:** Load via `GenrePackLoader` with `--genre` flag (already exists in `main.py` argparse)
- **Startup sequence log:** Print to stdout: (1) genre pack name loaded, (2) server listening on port, (3) tunnel URL or local URL fallback, (4) "Waiting for players to connect..."
- **Do not** use `cloudflared` as a library — subprocess only. The binary must be installed separately.

## Scope Boundaries

**In scope:**
- `--server` flag in `main.py` argparse
- `sidequest/server/cli.py` entry point
- `cloudflared` subprocess wrapper with URL parsing
- Graceful fallback when `cloudflared` is missing
- Startup logging to stdout
- `--port` flag

**Out of scope:**
- ngrok support (Cloudflare is the primary; ngrok is mentioned in ADR as an alternative but not implemented)
- Daemonization / background process
- Any TURN server setup (WebRTC, post-MVP)
- Windows-specific path handling for `cloudflared.exe` (handle naturally via `shutil.which`)

## AC Context

1. **Flag registered:** `sidequest --server --help` shows `--server` in the usage output.

2. **Server starts:** `sidequest --server` starts `GameServer` on the default port and logs "Waiting for players to connect..." without crashing.

3. **TUI unaffected:** `sidequest` (no flags) still launches the TUI as before. `sidequest --server` does not affect TUI startup.

4. **Tunnel URL printed:** When `cloudflared` is available and produces a `trycloudflare.com` URL, that URL is printed to stdout within 10 seconds of startup.

5. **Graceful missing cloudflared:** When `cloudflared` is not installed, the server still starts and prints a local URL (`ws://localhost:8765`) with a note to install cloudflared for remote access.

6. **Custom port:** `sidequest --server --port 9000` binds to port 9000 and passes `9000` to the tunnel command.

## Assumptions

- `cloudflared` is installed on the host machine for production use; the test suite should not require it
- The `asyncio` event loop is already running when tunnel subprocess is started (aiohttp runs in asyncio)
- Server startup is synchronous enough that URL parsing can happen before accepting the first connection
