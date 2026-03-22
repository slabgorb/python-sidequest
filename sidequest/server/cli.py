"""Server CLI — starts GameServer and optional Cloudflare Tunnel."""

import asyncio
import re

from aiohttp import web


async def start_tunnel(port: int = 8765) -> str:
    """Launch cloudflared quick tunnel, return the public URL."""
    try:
        process = await asyncio.create_subprocess_exec(
            "cloudflared", "tunnel", "--url", f"http://localhost:{port}",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        async for line in process.stdout:
            text = line.decode()
            match = re.search(r"(https://[a-zA-Z0-9_-]+\.trycloudflare\.com)", text)
            if match:
                url = match.group(1)
                print(f"Tunnel URL: {url}")
                return url
    except FileNotFoundError:
        print("cloudflared not found — falling back to localhost")
        return f"ws://localhost:{port}"

    return f"ws://localhost:{port}"


async def stop_tunnel(process) -> None:
    """Terminate the cloudflared subprocess."""
    process.terminate()
    await process.wait()


def run_server(args) -> None:
    """Start the aiohttp game server."""
    app = web.Application()
    web.run_app(app, port=args.port)
