"""SideQuest entry point — boots the AI Dungeon Master."""

import argparse
import asyncio
import logging
import os
from pathlib import Path

from rich.console import Console
from rich.panel import Panel
from rich.prompt import Confirm, Prompt
from rich.table import Table

from sidequest.discord import SidequestBot
from sidequest.game.character import Character
from sidequest.game.character_builder import CharacterBuilder
from sidequest.game.state import GameState, get_save_dir
from sidequest.genre.loader import GenrePackLoader
from sidequest.genre.models import CharCreationScene, GenrePack, Maturity
from sidequest.agents.npc import instantiate_npcs_from_genre_pack
from sidequest.orchestrator import Orchestrator
from sidequest.scene_interpreter import SceneInterpreter
from sidequest.ui.app import SidequestApp

console = Console()
log = logging.getLogger(__name__)


def display_scene_cues(
    response_text: str, interpreter: SceneInterpreter, state: GameState
) -> None:
    """Display SceneInterpreter cues as Rich panels."""
    try:
        cues = interpreter.interpret(response_text, state)
        for cue in cues:
            parts = []
            if cue.subject:
                parts.append(cue.subject)
            if cue.mood:
                parts.append(f"Mood: {cue.mood}")
            if cue.location:
                parts.append(f"Location: {cue.location}")
            if parts:
                scene_text = " — ".join(parts)
                tier_icon = {
                    "landscape": "\U0001f3d4",
                    "portrait": "\U0001f464",
                    "scene_illustration": "\U0001f3a8",
                    "tactical_sketch": "\u2694",
                }.get(cue.tier.value, "\U0001f3ad")
                console.print(
                    Panel(scene_text, title=f"{tier_icon} Scene", border_style="dim")
                )
    except Exception as exc:
        log.warning("Scene cue display failed: %s", exc)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="SideQuest — AI Dungeon Master")
    parser.add_argument(
        "--genre",
        default="low_fantasy",
        help="Genre pack to load (default: low_fantasy)",
    )
    parser.add_argument(
        "--discord",
        action="store_true",
        default=False,
        help="Launch in Discord bot mode",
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
    return parser.parse_args()


def get_discord_token() -> str | None:
    """Read and validate DISCORD_TOKEN from environment."""
    token = os.environ.get("DISCORD_TOKEN", "").strip()
    return token or None


def run_discord(args=None) -> None:
    """Launch the Discord bot with a full game session."""
    from dotenv import load_dotenv

    from sidequest.logging_config import setup_logging

    load_dotenv()
    setup_logging()

    # Guard against duplicate bot instances
    import subprocess as _sp
    import sys

    _pgrep = _sp.run(
        ["pgrep", "-f", "sidequest.*--discord"],
        capture_output=True, text=True,
    )
    other_pids = [
        p for p in _pgrep.stdout.strip().split("\n")
        if p and int(p) != os.getpid()
    ]
    if other_pids:
        log.error(
            "Another sidequest bot is already running (PIDs: %s). Kill it first.",
            ", ".join(other_pids),
        )
        sys.exit(1)

    # Startup banner with commit hash for staleness detection

    repo_root = Path(__file__).parent.parent
    _rev = _sp.run(
        ["git", "rev-parse", "--short", "HEAD"],
        capture_output=True, text=True, cwd=repo_root,
    )
    commit = _rev.stdout.strip() if _rev.returncode == 0 else "unknown"
    _dirty = _sp.run(
        ["git", "diff", "--quiet", "HEAD"], cwd=repo_root,
    )
    dirty_marker = " (dirty)" if _dirty.returncode != 0 else ""
    console.print(f"[dim]sidequest @ {commit}{dirty_marker}[/dim]")

    token = get_discord_token()
    if not token:
        console.print(
            "[red]Error: DISCORD_TOKEN environment variable is required but not set or empty.[/red]"
        )
        raise SystemExit(1)

    # Check renderer daemon is running
    import subprocess as _sp
    _renderer_check = _sp.run(
        ["sidequest-renderer", "--status"], capture_output=True, text=True,
    )
    if _renderer_check.returncode != 0:
        console.print(
            "[red]Error: Renderer daemon not running. "
            "Start it with: sidequest-renderer --warmup[/red]"
        )
        raise SystemExit(1)
    log.info("Renderer daemon: %s", _renderer_check.stdout.strip().split('\n')[0])

    channel_name = os.environ.get("DISCORD_CHANNEL", "sidequest")
    genre_name = (args.genre if args and args.genre else None) or os.environ.get("DISCORD_GENRE", "low_fantasy")
    world_name = (args.world if args and hasattr(args, "world") and args.world else None) or os.environ.get("DISCORD_WORLD", None)
    preset_name = (args.preset if args and hasattr(args, "preset") and args.preset else None) or os.environ.get("DISCORD_PRESET", None)

    # Auto-detect world if not specified and genre pack has exactly one
    if not world_name:
        worlds_dir = Path(f"genre_packs/{genre_name}/worlds")
        if worlds_dir.exists():
            subdirs = [d.name for d in worlds_dir.iterdir() if d.is_dir()]
            if len(subdirs) == 1:
                world_name = subdirs[0]
                log.info("Auto-detected world: %s", world_name)

    # Load genre pack (with optional world)
    loader = GenrePackLoader()
    try:
        genre_pack = loader.load(genre_name, world=world_name)
    except FileNotFoundError:
        console.print(f"[red]Genre pack '{genre_name}' not found.[/red]")
        raise SystemExit(1)

    save_dir = get_save_dir(genre_name, world_name or "default")
    save_dir.mkdir(parents=True, exist_ok=True)

    # Preset bypasses save loading and character creation
    if preset_name:
        from sidequest.game.world_builder import WorldBuilder
        from sidequest.genre.models import Maturity

        maturity = Maturity(preset_name)
        state = WorldBuilder(genre_name).at_maturity(maturity).build()
        state.genre_slug = genre_name
        state.world_slug = world_name or "default"
        log.info("Loaded preset: %s", maturity.value)
    elif (save_dir / "state.json").exists():
        state = GameState.load(save_dir / "state.json")
        # Backfill genre/world slugs for old saves
        if not state.genre_slug:
            state.genre_slug = genre_name
        if not state.world_slug:
            state.world_slug = world_name or "default"
        # Backfill cartography for old saves missing region data
        if genre_pack.cartography and not state.current_region:
            state.seed_discovery_from_origins(genre_pack.cartography)
        # Between-session trope advancement
        if state.last_saved_at is not None and genre_pack.tropes:
            from datetime import datetime, timezone

            now = datetime.now(tz=timezone.utc)
            elapsed_days = (now - state.last_saved_at).total_seconds() / 86400
            if elapsed_days > 0.01:  # >~15 min
                fired = state.advance_between_sessions(genre_pack.tropes, elapsed_days)
                if fired:
                    console.print(
                        f"[dim]{len(fired)} trope escalation(s) occurred while you were away.[/dim]"
                    )
        console.print("[dim]Resumed session from saved state.[/dim]")
    else:
        rules = genre_pack.rules if genre_pack else None
        default_race = rules.default_race if rules and rules.default_race else "Human"
        default_class = rules.default_class if rules and rules.default_class else "Fighter"
        default_char = Character(
            name="Adventurer",
            race=default_race,
            char_class=default_class,
        )
        if genre_pack:
            default_char.apply_genre_defaults(genre_pack)
        state = GameState(
            characters=[default_char],
            genre_slug=genre_name,
            world_slug=world_name or "default",
        )
        # Seed world with genre-appropriate NPCs (fresh sessions only)
        npcs = instantiate_npcs_from_genre_pack(genre_pack)
        for npc in npcs:
            state.npc_registry.add(npc)
        state.npc_registry.load_archetypes(genre_pack.archetypes)
        if genre_pack.cartography:
            state.seed_discovery_from_origins(genre_pack.cartography)
            # Bootstrap initial location from starting region
            sr = genre_pack.cartography.starting_region
            if sr and not state.location:
                region = genre_pack.cartography.regions.get(sr)
                if region:
                    state.location = region.name
                    state.current_region = sr
                    if sr not in state.discovered_regions:
                        state.discovered_regions.append(sr)
                    log.info("Bootstrapped location: %s (region: %s)", region.name, sr)

    import asyncio

    from sidequest.media.renderer_factory import create_renderer
    from sidequest.discord.image_delivery import DiscordImageCallback

    async def run_discord_async() -> None:
        visual_style = genre_pack.visual_style if genre_pack else None
        renderer = await create_renderer(visual_style=visual_style)
        log.info("Renderer type: %s", type(renderer).__name__)

        bot = SidequestBot(game_channel_name=channel_name)
        image_callback = DiscordImageCallback(bot)

        # Initialize voice adapter for audio pipeline
        mixer_settings = genre_pack.audio.mixer if genre_pack and genre_pack.audio else None
        bot.init_voice(mixer_settings)
        log.info("Voice adapter initialized: %s", bot.voice_adapter is not None)

        audio_base_path = loader.base_dir / genre_name

        orchestrator = Orchestrator(
            state=state,
            genre_pack=genre_pack,
            save_dir=save_dir,
            renderer=renderer,
            on_render_complete=image_callback,
            audio_base_path=audio_base_path,
            voice_adapter=bot.voice_adapter,
        )

        bot.orchestrator = orchestrator

        console.print(f"[bold magenta]Starting Discord bot → #{channel_name}[/bold magenta]")
        try:
            await bot.start(token)
        finally:
            await bot.end_session()
            await bot.close()
            await orchestrator.stop()

    asyncio.run(run_discord_async())


def welcome() -> None:
    console.print(
        Panel(
            "[bold]SideQuest[/bold]\n"
            "An AI Dungeon Master — so you can both be adventurers.",
            title="[red]d20[/red]",
            border_style="bright_magenta",
        )
    )


def display_scene(
    scene: CharCreationScene,
    console: Console = console,
    narration_override: str | None = None,
) -> None:
    """Render a scene with narration and numbered choices."""
    text = narration_override or scene.narration.strip()
    console.print(Panel(text, title=scene.title, border_style="cyan"))

    for i, choice in enumerate(scene.choices, 1):
        console.print(
            f"  [bold]{i}.[/bold] [green]{choice.label}[/green] — {choice.description}"
        )

    if scene.choices:
        console.print()


def display_character_summary(character: Character, console: Console = console) -> None:
    """Render a character summary with narrative and mechanical fields."""
    table = Table(title=f"{character.name}", border_style="bright_magenta")
    table.add_column("Field", style="cyan")
    table.add_column("Value")

    table.add_row("Name", character.name)
    table.add_row("Race", character.race)
    table.add_row("Class", character.char_class)
    table.add_row("Level", str(character.level))
    table.add_row("HP", f"{character.hp}/{character.max_hp}")

    if character.backstory:
        table.add_row("Backstory", character.backstory)
    if character.personality:
        table.add_row("Personality", character.personality)

    console.print(table)


def run_single_creation(
    builder: CharacterBuilder, genre_pack: GenrePack
) -> Character | None:
    """Run the creation flow for one character."""
    try:
        # 1. Ask for name (reprompt on empty)
        while True:
            name = Prompt.ask("[cyan]What is your character's name?[/cyan]")
            if name and name.strip():
                builder.set_name(name)
                break

        builder.start()

        # 2. Walk through scenes
        while builder.current_scene:
            console.rule(style="dim")
            scene = builder.current_scene
            if not scene.choices:
                # Confirmation scene — interpolate character details
                narration = scene.narration.format(
                    name=builder.name,
                    race=builder.race or "Human",
                    **{"class": builder.char_class or "Fighter"},
                )
                display_scene(scene, narration_override=narration)
                break

            display_scene(scene)
            response = Prompt.ask("[green]Your choice[/green]")

            if response == "?" and scene.allows_freeform:
                # Freeform escape hatch — prompt for description
                freeform_text = Prompt.ask("[yellow]Describe your answer[/yellow]")
                builder.apply_freeform(freeform_text)
            elif response.isdigit() and 1 <= int(response) <= len(scene.choices):
                builder.apply_choice(int(response) - 1)
            else:
                # Non-numeric text treated as freeform
                builder.apply_freeform(response)

        # 3. Generate stats
        builder.generate_stats()

        # 4. Confirmation
        character = builder.build()
        display_character_summary(character)

        if Confirm.ask("Accept this character?"):
            return character
        return None

    except KeyboardInterrupt:
        return None


def character_creation_flow(genre_pack: GenrePack) -> list[Character]:
    """Scene-based character creation driven by genre pack."""
    characters: list[Character] = []
    while True:
        builder = CharacterBuilder(genre_pack)
        character = run_single_creation(builder, genre_pack)
        if character:
            characters.append(character)
        if not Confirm.ask("Create another player character?"):
            break
    return characters


async def _async_main() -> None:
    """Async entry point — supports concurrent media rendering alongside game loop."""
    args = parse_args()

    welcome()

    # Load genre pack (with optional world)
    loader = GenrePackLoader()
    try:
        genre_pack = loader.load(args.genre, world=args.world)
    except FileNotFoundError:
        console.print(f"[red]Genre pack '{args.genre}' not found.[/red]")
        return

    if args.preset:
        from sidequest.game.world_builder import WorldBuilder

        maturity = Maturity(args.preset)
        console.print(f"[bold cyan]Loading preset: {maturity.value}[/bold cyan]")
        state = WorldBuilder(args.genre).at_maturity(maturity).build()
        if not state.characters:
            console.print("[yellow]Preset produced no characters.[/yellow]")
            return
    else:
        characters = character_creation_flow(genre_pack)

        if not characters:
            console.print("[yellow]No characters — nothing to quest for![/yellow]")
            return

        state = GameState(
            characters=characters,
            genre_slug=args.genre,
            world_slug=args.world or "default",
        )

        # Seed world with genre-appropriate NPCs
        npcs = instantiate_npcs_from_genre_pack(genre_pack)
        for npc in npcs:
            state.npc_registry.add(npc)
        state.npc_registry.load_archetypes(genre_pack.archetypes)

    # Persist state immediately so character creation isn't lost on crash
    save_dir = get_save_dir(args.genre, args.world or "default")
    save_dir.mkdir(parents=True, exist_ok=True)
    state.save(save_dir / "state.json")

    audio_base_path = loader.base_dir / args.genre
    from sidequest.media.renderer_factory import create_renderer

    renderer = await create_renderer()
    orchestrator = Orchestrator(
        state=state,
        genre_pack=genre_pack,
        save_dir=save_dir,
        audio_base_path=audio_base_path,
        renderer=renderer,
    )
    scene_interpreter = orchestrator.scene_interpreter

    # Warm up voice adapter so TTS pipeline is active
    if orchestrator.voice_adapter is not None:
        try:
            await orchestrator.voice_adapter.warm_up()
        except Exception:
            log.warning("Voice adapter warm-up failed — continuing without voice")

    console.print("\n[bold magenta]Summoning the Narrator council...[/bold magenta]\n")
    await orchestrator.start()

    # Generate opening narration before the game loop
    with console.status(
        "[bold magenta]The Narrator council deliberates...[/bold magenta]",
        spinner="dots",
    ):
        opening = await orchestrator.handle_player_input(
            "The adventure begins. Narrate the opening scene — set the atmosphere, "
            "describe where the characters find themselves, and give them a reason to act."
        )
    console.print(
        Panel(
            str(opening).strip(),
            title="[bold yellow]Narrator[/bold yellow]",
            border_style="yellow",
        )
    )
    display_scene_cues(str(opening), scene_interpreter, orchestrator.state)

    # Main game loop — players type actions, orchestrator routes to agents
    try:
        while True:
            player_input = await asyncio.get_event_loop().run_in_executor(
                None, Prompt.ask, "\n[bold green]> What do you do?[/bold green]"
            )
            if player_input.lower().lstrip("/") in ("quit", "exit", "q"):
                break
            try:
                with console.status(
                    "[bold magenta]The Narrator council deliberates...[/bold magenta]",
                    spinner="dots",
                ):
                    response = await orchestrator.handle_player_input(player_input)
                console.print(
                    Panel(
                        str(response).strip(),
                        title="[bold yellow]Narrator[/bold yellow]",
                        border_style="yellow",
                    )
                )
                display_scene_cues(str(response), scene_interpreter, orchestrator.state)
            except Exception as e:
                console.print(f"\n[red]The Narrator council hit a snag: {e}[/red]")
                console.print("[dim]Try again or type 'quit' to exit.[/dim]\n")
    except KeyboardInterrupt:
        pass
    finally:
        console.print("\n[dim]Ending session...[/dim]")
        await orchestrator.stop()
        console.print("[bold]Thanks for playing![/bold]")


def main() -> None:
    args = parse_args()
    if args.discord:
        run_discord(args)
        return
    if args.client:
        from sidequest.client.cli import run_client
        run_client(url=args.client)
        return

    loader = GenrePackLoader()
    try:
        genre_pack = loader.load(args.genre)
    except FileNotFoundError:
        console.print(f"[red]Genre pack '{args.genre}' not found.[/red]")
        raise SystemExit(1)

    genre_pack_dir = loader.base_dir / args.genre
    theme = genre_pack.theme if genre_pack.theme else None

    preset_maturity: Maturity | None = Maturity(args.preset) if args.preset else None

    app = SidequestApp(
        genre_pack=genre_pack,
        genre_pack_dir=genre_pack_dir,
        theme=theme,
        preset_maturity=preset_maturity,
    )
    app.run()


if __name__ == "__main__":
    main()
