"""World Forge — generate campaign settings from genre building blocks.

Usage:
    sidequest forge --genre low_fantasy [--name "Iron Kingdoms"] [--preset abercrombie]

The forge is an interactive loop: configure axes → generate world → preview → iterate.
LLM writes prose (lore, factions, legends), procgen names everything.
"""

from __future__ import annotations

import argparse
import shutil
from datetime import datetime, timezone
from pathlib import Path

import yaml
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Confirm, Prompt
from rich.table import Table

from sidequest.genre.axes import axis_values_from_preset
from sidequest.genre.loader import GenrePackLoader
from sidequest.genre.models import (
    AxisConfig,
    Legend,
    Lore,
    TerrainScar,
    WorldConfig,
    WorldMeta,
)

console = Console()

DRAFT_BASE = Path.home() / ".sidequest" / "forge"


def parse_forge_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="SideQuest World Forge")
    parser.add_argument(
        "--genre",
        default="low_fantasy",
        help="Genre pack to build a world for",
    )
    parser.add_argument(
        "--name",
        default=None,
        help="World name (or let the forge suggest one)",
    )
    parser.add_argument(
        "--preset",
        default=None,
        help="Axis preset to apply (e.g., pratchett, abercrombie, balanced)",
    )
    return parser.parse_args(argv)


def _slugify(name: str) -> str:
    """Convert a world name to a filesystem slug."""
    return (
        name.lower()
        .replace(" ", "_")
        .replace("'", "")
        .replace('"', "")
        .replace("-", "_")
    )


def _configure_axes(axis_config: AxisConfig | None, preset_name: str | None) -> dict[str, float]:
    """Interactive axis configuration. Returns axis_id -> value dict."""
    if axis_config is None or not axis_config.definitions:
        console.print("[dim]No axes defined for this genre.[/dim]")
        return {}

    # If preset given, apply it directly
    if preset_name:
        vals = axis_values_from_preset(preset_name, axis_config)
        if vals is None:
            names = [p.name for p in axis_config.presets]
            console.print(f"[yellow]Unknown preset '{preset_name}'. Available: {', '.join(names)}[/yellow]")
        else:
            snapshot = {v.axis_id: v.value for v in vals}
            console.print(f"[green]Applied preset: {preset_name}[/green]")
            _display_axes(axis_config, snapshot)
            return snapshot

    # Show presets
    if axis_config.presets:
        table = Table(title="Axis Presets", show_header=True)
        table.add_column("Name", style="bold")
        table.add_column("Description")
        table.add_column("Values", style="dim")
        for p in axis_config.presets:
            vals_str = ", ".join(f"{k}={v}" for k, v in p.values.items())
            table.add_row(p.name, p.description, vals_str)
        console.print(table)

    choice = Prompt.ask(
        "Pick a preset or type 'custom'",
        default="balanced",
    )

    if choice.lower() != "custom":
        vals = axis_values_from_preset(choice, axis_config)
        if vals:
            snapshot = {v.axis_id: v.value for v in vals}
            _display_axes(axis_config, snapshot)
            return snapshot

    # Custom: ask for each axis
    snapshot: dict[str, float] = {}
    for defn in axis_config.definitions:
        val_str = Prompt.ask(
            f"  {defn.name} [{defn.poles[0]} 0.0 ← → 1.0 {defn.poles[1]}]",
            default=str(defn.default),
        )
        try:
            val = float(val_str)
            val = max(0.0, min(1.0, val))
        except ValueError:
            val = defn.default
        snapshot[defn.id] = val

    _display_axes(axis_config, snapshot)
    return snapshot


def _display_axes(axis_config: AxisConfig, snapshot: dict[str, float]) -> None:
    """Show current axis values with visual bar."""
    for defn in axis_config.definitions:
        val = snapshot.get(defn.id, defn.default)
        bar_len = 20
        filled = int(val * bar_len)
        bar = "█" * filled + "░" * (bar_len - filled)
        console.print(
            f"  {defn.poles[0]:>10} [{bar}] {defn.poles[1]:<10}  "
            f"{defn.name} = {val:.2f}"
        )


def _build_generation_context(
    axis_config: AxisConfig | None, snapshot: dict[str, float]
) -> str:
    """Turn axis values into generation directives for the LLM."""
    if axis_config is None:
        return ""
    parts = []
    for defn in axis_config.definitions:
        val = snapshot.get(defn.id, defn.default)
        pole_a, pole_b = defn.poles
        if val < 0.35:
            parts.append(f"TONE: Strongly lean toward '{pole_a}' for {defn.name}. {defn.description}")
        elif val > 0.65:
            parts.append(f"TONE: Strongly lean toward '{pole_b}' for {defn.name}. {defn.description}")
        else:
            parts.append(f"TONE: Balance '{pole_a}' and '{pole_b}' for {defn.name}. {defn.description}")
    return "\n".join(parts)


def _preview_world(world: WorldConfig, legends: list[Legend]) -> None:
    """Display a Rich preview of the generated world."""
    console.print()
    console.print(Panel(
        f"[bold]{world.meta.name}[/bold]\n\n{world.meta.description}",
        title="World Preview",
        border_style="green",
    ))

    if world.lore:
        console.print(Panel(
            f"[bold]Geography:[/bold] {world.lore.geography or 'Not set'}\n\n"
            f"[bold]Cosmology:[/bold] {world.lore.cosmology or 'Not set'}",
            title="Lore",
        ))

        if world.lore.factions:
            table = Table(title="Factions", show_header=True)
            table.add_column("Name", style="bold")
            table.add_column("Disposition")
            table.add_column("Description")
            for f in world.lore.factions:
                table.add_row(f.name, f.disposition, f.description[:80] + "..." if len(f.description) > 80 else f.description)
            console.print(table)

    if legends:
        table = Table(title="Legends (Deep History)", show_header=True)
        table.add_column("Era", style="dim")
        table.add_column("Name", style="bold")
        table.add_column("Summary")
        table.add_column("Scars", style="yellow")
        for legend in legends:
            scars = ", ".join(s.name for s in legend.terrain_scars) or "—"
            summary = legend.summary[:60] + "..." if len(legend.summary) > 60 else legend.summary
            table.add_row(legend.era, legend.name, summary, scars)
        console.print(table)

    if world.cultures:
        names = ", ".join(c.name for c in world.cultures)
        console.print(f"\n[bold]Cultures:[/bold] {names}")

    console.print()


def _save_draft(world: WorldConfig, legends: list[Legend], genre_name: str) -> Path:
    """Save draft world files to the forge staging area."""
    draft_dir = DRAFT_BASE / genre_name / "drafts" / world.meta.slug
    draft_dir.mkdir(parents=True, exist_ok=True)

    # world.yaml
    (draft_dir / "world.yaml").write_text(yaml.dump({
        "name": world.meta.name,
        "slug": world.meta.slug,
        "description": world.meta.description,
        "axis_snapshot": world.meta.axis_snapshot,
    }, default_flow_style=False))

    # lore.yaml
    lore_data = world.lore.model_dump(exclude_none=True)
    (draft_dir / "lore.yaml").write_text(yaml.dump(lore_data, default_flow_style=False))

    # legends.yaml
    if legends:
        legends_data = [leg.model_dump(exclude_none=True) for leg in legends]
        (draft_dir / "legends.yaml").write_text(yaml.dump(legends_data, default_flow_style=False))

    # cultures.yaml
    if world.cultures:
        cultures_data = [c.model_dump(exclude_none=True) for c in world.cultures]
        (draft_dir / "cultures.yaml").write_text(yaml.dump(cultures_data, default_flow_style=False))

    return draft_dir


def _accept_draft(draft_dir: Path, genre_packs_dir: Path, genre_name: str, slug: str) -> Path:
    """Move accepted draft into the genre pack's worlds/ directory."""
    target = genre_packs_dir / genre_name / "worlds" / slug
    if target.exists():
        if not Confirm.ask(f"World '{slug}' already exists. Overwrite?"):
            return draft_dir
        shutil.rmtree(target)

    shutil.copytree(draft_dir, target)
    console.print(f"[green]World saved to {target}[/green]")
    return target


def forge_main(argv: list[str] | None = None) -> None:
    """Main forge entry point."""
    args = parse_forge_args(argv)

    console.print(Panel(
        "[bold]SideQuest World Forge[/bold]\n"
        "Generate a campaign setting from genre building blocks.",
        border_style="blue",
    ))

    # Load genre pack (genre-level only, no world)
    loader = GenrePackLoader()
    try:
        genre_pack = loader.load(args.genre)
    except FileNotFoundError:
        console.print(f"[red]Genre pack '{args.genre}' not found.[/red]")
        return

    console.print(f"Genre: [bold]{genre_pack.meta.name}[/bold]")

    # Phase 1: Configure axes
    console.print("\n[bold cyan]Phase 1: Configure Tone[/bold cyan]")
    axis_snapshot = _configure_axes(genre_pack.axes, args.preset)

    # Get world name
    world_name = args.name or Prompt.ask("World name", default="The Unnamed Realm")
    slug = _slugify(world_name)

    # Phase 2: Generate
    console.print(f"\n[bold cyan]Phase 2: Generate '{world_name}'[/bold cyan]")
    tone_context = _build_generation_context(genre_pack.axes, axis_snapshot)

    from sidequest.forge_gen import generate_world

    corpus_dir = loader.base_dir / args.genre / "corpus"
    try:
        legends, lore, cultures = generate_world(
            genre_pack, tone_context, world_name, slug, axis_snapshot,
            corpus_dir=corpus_dir if corpus_dir.is_dir() else None,
        )
    except (FileNotFoundError, RuntimeError) as exc:
        console.print(f"[red]Generation failed: {exc}[/red]")
        console.print("[yellow]Falling back to placeholder world.[/yellow]")
        legends = [
            Legend(
                name="The Founding",
                era="Long ago",
                summary=f"The world of {world_name} was shaped by forces beyond mortal comprehension.",
                cultural_impact="The people remember, even if the details have faded.",
                terrain_scars=[
                    TerrainScar(
                        type="ancient_ruin",
                        name="The First Stone",
                        description="A weathered monolith that predates all known civilization.",
                    ),
                ],
            ),
        ]
        lore = Lore(
            world_name=world_name,
            history=f"The history of {world_name} is yet to be written.",
            geography=f"The lands of {world_name} stretch far.",
            cosmology="The gods are silent — or absent.",
        )
        cultures = list(genre_pack.cultures)

    world = WorldConfig(
        meta=WorldMeta(
            name=world_name,
            slug=slug,
            description=lore.history[:200] if lore.history else f"A world forged in the {args.genre} tradition.",
            created_at=datetime.now(tz=timezone.utc),
            axis_snapshot=axis_snapshot,
        ),
        lore=lore,
        legends=legends,
        cultures=cultures,
    )

    # Phase 3: Preview
    console.print("\n[bold cyan]Phase 3: Preview[/bold cyan]")
    _preview_world(world, legends)

    # Phase 4: Iterate
    console.print("[bold cyan]Phase 4: Accept or Iterate[/bold cyan]")
    draft_dir = _save_draft(world, legends, args.genre)
    console.print(f"[dim]Draft saved to {draft_dir}[/dim]")

    action = Prompt.ask(
        "Action",
        choices=["accept", "discard"],
        default="accept",
    )

    if action == "accept":
        _accept_draft(draft_dir, loader.base_dir, args.genre, slug)
        console.print(f"\n[bold green]World '{world_name}' is ready![/bold green]")
        console.print(f"Play it with: sidequest --genre {args.genre} --world {slug}")
    else:
        console.print("[yellow]Draft discarded.[/yellow]")


if __name__ == "__main__":
    forge_main()
