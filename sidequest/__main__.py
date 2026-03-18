"""Entry point for `python -m sidequest` — launches the Textual UI."""

import argparse
import logging
import sys

from sidequest.genre.loader import GenrePackLoader
from sidequest.ui.app import SidequestApp


def _setup_logging() -> None:
    logging.basicConfig(
        filename="/tmp/sidequest.log",
        level=logging.DEBUG,
        format="%(asctime)s %(name)s %(levelname)s %(message)s",
    )


def main() -> None:
    _setup_logging()
    parser = argparse.ArgumentParser(description="SideQuest — AI Dungeon Master")
    parser.add_argument(
        "--genre",
        default="low_fantasy",
        help="Genre pack to load (default: low_fantasy)",
    )
    args = parser.parse_args()

    loader = GenrePackLoader()
    try:
        genre_pack = loader.load(args.genre)
    except FileNotFoundError:
        print(f"Genre pack '{args.genre}' not found.")
        sys.exit(1)

    genre_pack_dir = loader.base_dir / args.genre
    app = SidequestApp(
        genre_pack=genre_pack,
        genre_theme=genre_pack.theme,
        genre_pack_dir=genre_pack_dir,
    )
    app.run()


if __name__ == "__main__":
    main()
