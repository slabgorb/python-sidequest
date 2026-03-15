"""Entry point for `python -m sidequest` — launches the Textual UI."""

from sidequest.ui.app import SidequestApp


def main() -> None:
    app = SidequestApp()
    app.run()


if __name__ == "__main__":
    main()
