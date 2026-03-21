"""World Forge generation — LLM + procgen pipeline for creating worlds.

Each generation step calls `claude -p` with a structured prompt and
parses the JSON response into Pydantic models. Procgen names are
blended in via the culture system.
"""

from __future__ import annotations

import json
import logging
import subprocess

from rich.console import Console

from sidequest.genre.models import (
    CultureConfig,
    Faction,
    GenrePack,
    Legend,
    Lore,
    TerrainScar,
)

logger = logging.getLogger(__name__)
console = Console()

_TIMEOUT = 120  # seconds per claude call


def _call_claude(prompt: str, system_prompt: str = "") -> str:
    """Call claude -p synchronously. Returns raw stdout."""
    cmd = ["claude", "-p", prompt]
    if system_prompt:
        cmd.extend(["--system-prompt", system_prompt])
    cmd.extend(["--output-format", "text"])

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=_TIMEOUT,
        )
    except FileNotFoundError:
        logger.error("'claude' CLI not found. Install it to use the forge.")
        raise
    except subprocess.TimeoutExpired:
        logger.error("Claude timed out after %d seconds.", _TIMEOUT)
        raise

    if result.returncode != 0:
        logger.warning("claude -p exited %d: %s", result.returncode, result.stderr[:500])
        raise RuntimeError(f"claude -p failed: {result.stderr[:200]}")

    return result.stdout.strip()


def _extract_json(text: str) -> dict | list:
    """Extract JSON from claude output, handling markdown code fences."""
    # Strip markdown code fences if present
    if "```json" in text:
        start = text.index("```json") + 7
        end = text.index("```", start)
        text = text[start:end].strip()
    elif "```" in text:
        start = text.index("```") + 3
        end = text.index("```", start)
        text = text[start:end].strip()

    return json.loads(text)


def generate_legends(
    genre_pack: GenrePack,
    tone_context: str,
    world_name: str,
    count: int = 3,
) -> list[Legend]:
    """Generate deep history legends via LLM."""
    console.print("  Generating legends...", style="dim")

    cultures_desc = ""
    if genre_pack.cultures:
        cultures_desc = "Available cultures: " + ", ".join(
            f"{c.name} ({c.description})" for c in genre_pack.cultures
        )

    prompt = f"""Generate {count} world-shaping legendary events for a fantasy world called "{world_name}".

These are cataclysmic, history-defining events from centuries or millennia ago. They should:
- Leave physical scars on the landscape (craters, dead zones, rifts, ruins)
- Create lingering cultural grudges between peoples
- Explain why the world is the way it is today
- Reference the available cultures as affected peoples

{cultures_desc}

{tone_context}

Return ONLY valid JSON — an array of legend objects:
[
  {{
    "name": "The Sundering of Kor",
    "era": "800 years ago",
    "summary": "What happened in 2-3 sentences",
    "cultural_impact": "How it affects the present day",
    "affected_cultures": ["culture_name_1", "culture_name_2"],
    "faction_grudges": [{{"from": "group_a", "to": "group_b", "reason": "why"}}],
    "lost_arts": ["things that were lost"],
    "monuments": ["physical evidence that remains"],
    "terrain_scars": [
      {{"type": "crater|dead_zone|rift|ruin|battlefield|cursed_ground", "name": "The God's Eye", "description": "A perfectly circular lake..."}}
    ]
  }}
]"""

    system = (
        "You are a world-builder for a tabletop RPG. Generate rich, internally consistent "
        "legendary history. Every legend should have physical consequences visible in the "
        "present-day world. Return ONLY valid JSON, no commentary."
    )

    raw = _call_claude(prompt, system)
    data = _extract_json(raw)

    legends = []
    for item in data:
        scars = [
            TerrainScar(
                type=s.get("type", "ruin"),
                name=s.get("name", "Unknown"),
                description=s.get("description", ""),
            )
            for s in item.get("terrain_scars", [])
        ]
        legends.append(Legend(
            name=item["name"],
            era=item["era"],
            summary=item["summary"],
            cultural_impact=item.get("cultural_impact", ""),
            affected_cultures=item.get("affected_cultures", []),
            faction_grudges=item.get("faction_grudges", []),
            lost_arts=item.get("lost_arts", []),
            monuments=item.get("monuments", []),
            terrain_scars=scars,
        ))

    console.print(f"  Generated {len(legends)} legends.", style="green")
    return legends


def generate_lore(
    genre_pack: GenrePack,
    tone_context: str,
    world_name: str,
    legends: list[Legend],
) -> Lore:
    """Generate world lore (geography, cosmology, factions) via LLM."""
    console.print("  Generating lore...", style="dim")

    legends_summary = "\n".join(
        f"- {leg.name} ({leg.era}): {leg.summary}" for leg in legends
    )

    prompt = f"""Generate world lore for "{world_name}", a fantasy setting.

The world has this legendary history:
{legends_summary}

{tone_context}

Generate:
1. A 2-paragraph history of the present-day world, informed by the legends
2. A 1-paragraph geography description
3. A 1-paragraph cosmology (what people believe about gods/magic)
4. 3-5 factions that exist in this world today, shaped by the legendary history

Return ONLY valid JSON:
{{
  "history": "...",
  "geography": "...",
  "cosmology": "...",
  "factions": [
    {{"name": "Faction Name", "description": "What they do and want", "disposition": "friendly|neutral|wary|cautious|hostile"}}
  ]
}}"""

    system = (
        "You are a world-builder for a tabletop RPG. Generate rich, evocative lore. "
        "Factions should have conflicting goals that create story hooks. "
        "Return ONLY valid JSON, no commentary."
    )

    raw = _call_claude(prompt, system)
    data = _extract_json(raw)

    factions = [
        Faction(
            name=f["name"],
            description=f["description"],
            disposition=f.get("disposition", "neutral"),
        )
        for f in data.get("factions", [])
    ]

    console.print(f"  Generated lore with {len(factions)} factions.", style="green")

    return Lore(
        world_name=world_name,
        history=data.get("history", ""),
        geography=data.get("geography", ""),
        cosmology=data.get("cosmology", ""),
        factions=factions,
    )


def generate_world(
    genre_pack: GenrePack,
    tone_context: str,
    world_name: str,
    slug: str,
    axis_snapshot: dict[str, float],
) -> tuple[list[Legend], Lore, list[CultureConfig]]:
    """Run the full generation pipeline. Returns (legends, lore, cultures).

    Pipeline order:
    1. Legends (deep history — everything else flows from these)
    2. Lore (world name, geography, factions — informed by legends)
    3. Cultures (genre cultures carried forward, can be extended later)
    """
    console.print("\n[bold]Generating world content...[/bold]")

    # Step 1: Legends
    legends = generate_legends(genre_pack, tone_context, world_name)

    # Step 2: Lore
    lore = generate_lore(genre_pack, tone_context, world_name, legends)

    # Step 3: Cultures — carry forward from genre for now
    # Story 9 will add procgen name wiring here
    cultures = list(genre_pack.cultures)

    return legends, lore, cultures
