"""SideQuest entry point — boots the AI Dungeon Master."""

import argparse
import logging

from rich.console import Console

console = Console()
log = logging.getLogger(__name__)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="SideQuest — AI Dungeon Master")
    parser.add_argument(
        "--genre",
        default="low_fantasy",
        help="Genre pack to load (default: low_fantasy)",
    )
    parser.add_argument(
        "--client",
        default=None,
        help="Launch PySide6 game client, connecting to the given WebSocket URL",
    )
    parser.add_argument(
        "--world",
        default=None,
        help="World within the genre pack (e.g., shattered_reach)",
    )
    parser.add_argument(
        "--preset",
        choices=["fresh", "early", "mid", "veteran"],
        default=None,
        help="Start at a campaign maturity level (skips character creation)",
    )
    parser.add_argument(
        "--server",
        action="store_true",
        default=False,
        help="Start the WebSocket game server",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8765,
        help="Port for the game server (default: 8765)",
    )
    parser.add_argument(
        "--no-tts",
        action="store_true",
        default=False,
        help="Disable text-to-speech voice synthesis",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.server:
        from sidequest.server.cli import run_server
        run_server(args)
        return
    if args.client:
        from sidequest.client.cli import run_client
        run_client(url=args.client)
        return

    console.print(
        "[yellow]No client configured. "
        "TUI and Discord have been removed — custom game console coming soon.[/yellow]"
    )


if __name__ == "__main__":
    main()
