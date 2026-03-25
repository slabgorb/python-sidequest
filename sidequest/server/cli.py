"""Server CLI — starts GameServer with genre pack and optional Cloudflare Tunnel."""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

from aiohttp import web


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="SideQuest Game Server")
    parser.add_argument("--genre", default=None, help="Genre pack name (optional — client picks at connect)")
    parser.add_argument("--world", default=None, help="World within genre pack")
    parser.add_argument("--scenario", default=None, help="Scenario pack name (e.g. midnight_express)")
    parser.add_argument("--port", type=int, default=8765, help="Server port")
    parser.add_argument(
        "--save-dir",
        default=None,
        help="Save directory (default: .sidequest/saves/{genre})",
    )
    parser.add_argument(
        "--no-tts",
        action="store_true",
        default=False,
        help="Disable text-to-speech voice synthesis",
    )
    return parser.parse_args()


def run_server(args=None) -> None:
    """Start the aiohttp game server."""
    logging.basicConfig(level=logging.INFO, format="%(name)s | %(message)s")

    if args is None:
        args = parse_args()

    from sidequest.server.app import GameServer

    raw_save_dir = getattr(args, "save_dir", None)
    save_dir = Path(raw_save_dir) if raw_save_dir else None

    enable_tts = not getattr(args, "no_tts", False)
    scenario = getattr(args, "scenario", None)
    server = GameServer(genre=args.genre, save_dir=save_dir, world=args.world,
                        enable_tts=enable_tts, scenario=scenario)
    app = server.create_app()

    print(f"SideQuest server starting on port {args.port}")
    if args.genre:
        print(f"Genre: {args.genre}")
    else:
        print("Genre: client picks at connect time")
    print(f"Connect: ws://localhost:{args.port}/ws")
    print()

    web.run_app(app, port=args.port, print=None)


if __name__ == "__main__":
    run_server()
