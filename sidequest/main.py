"""SideQuest entry point — boots the AI Dungeon Master."""

import argparse

from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt

from sidequest.game.character import Character
from sidequest.game.state import GameState
from sidequest.orchestrator import Orchestrator

console = Console()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="SideQuest — AI Dungeon Master")
    parser.add_argument(
        "--genre",
        default="low_fantasy",
        help="Genre pack to load (default: low_fantasy)",
    )
    return parser.parse_args()


def welcome() -> None:
    console.print(
        Panel(
            "[bold]SideQuest[/bold]\n"
            "An AI Dungeon Master — so you can both be adventurers.",
            title="[red]d20[/red]",
            border_style="bright_magenta",
        )
    )


def character_setup() -> list[Character]:
    """Quick character builder for the players at the table."""
    characters: list[Character] = []
    console.print("\n[bold]Who's playing tonight?[/bold]\n")

    while True:
        name = Prompt.ask("[cyan]Character name[/cyan] (blank to finish)")
        if not name:
            break
        char_class = Prompt.ask("[cyan]Class[/cyan]", default="Fighter")
        race = Prompt.ask("[cyan]Race[/cyan]", default="Human")
        level = int(Prompt.ask("[cyan]Level[/cyan]", default="1"))
        characters.append(
            Character(name=name, char_class=char_class, race=race, level=level)
        )
        console.print(f"  [green]+[/green] {name} the {race} {char_class} (lvl {level})\n")

    return characters


def main() -> None:
    args = parse_args()
    genre = args.genre

    welcome()
    characters = character_setup()

    if not characters:
        console.print("[yellow]No characters — nothing to quest for![/yellow]")
        return

    state = GameState(characters=characters)
    orchestrator = Orchestrator(state=state)

    console.print("\n[bold magenta]Summoning the DM council...[/bold magenta]\n")
    orchestrator.start()

    # Main game loop — players type actions, orchestrator routes to agents
    try:
        while True:
            player_input = Prompt.ask("\n[bold green]> What do you do?[/bold green]")
            if player_input.lower() in ("quit", "exit", "q"):
                break
            response = orchestrator.handle_player_input(player_input)
            console.print(f"\n[bold yellow]DM:[/bold yellow] {response}")
    except KeyboardInterrupt:
        pass
    finally:
        console.print("\n[dim]Ending session...[/dim]")
        orchestrator.stop()
        console.print("[bold]Thanks for playing![/bold]")


if __name__ == "__main__":
    main()
