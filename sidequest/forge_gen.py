"""World Forge generation — LLM + procgen pipeline for creating worlds.

Each generation step calls `claude -p` with a structured prompt and
parses the JSON response into Pydantic models. Procgen names are
blended in via the culture system.
"""

from __future__ import annotations

import json
import logging
import subprocess
from pathlib import Path

from rich.console import Console

from sidequest.genre.models import (
    CartographyConfig,
    CultureConfig,
    Faction,
    GenrePack,
    Legend,
    Lore,
    RegionDef,
    RouteDef,
    TerrainScar,
)
from sidequest.procgen.names import NameGenerator, build_from_culture

logger = logging.getLogger(__name__)
console = Console()

_TIMEOUT = 120  # seconds per claude call


def _call_claude(prompt: str, system_prompt: str = "") -> str:
    """Call claude -p synchronously. Returns raw stdout."""
    cmd = ["claude", "--setting-sources", "user", "-p", prompt]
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
    name_bank_context: str = "",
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

{name_bank_context}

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
    name_bank_context: str = "",
) -> Lore:
    """Generate world lore (geography, cosmology, factions) via LLM."""
    console.print("  Generating lore...", style="dim")

    legends_summary = "\n".join(
        f"- {leg.name} ({leg.era}): {leg.summary}" for leg in legends
    )

    prompt = f"""Generate world lore for "{world_name}", a fantasy setting.

The world has this legendary history:
{legends_summary}

{name_bank_context}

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


def generate_cartography(
    genre_pack: GenrePack,
    tone_context: str,
    world_name: str,
    legends: list[Legend],
    lore: Lore,
    name_bank_context: str = "",
) -> CartographyConfig | None:
    """Generate cartography (regions, routes) via LLM."""
    console.print("  Generating cartography...", style="dim")

    legends_summary = "\n".join(
        f"- {leg.name} ({leg.era}): {leg.summary}" for leg in legends
    )
    terrain_scars = []
    for leg in legends:
        for scar in leg.terrain_scars:
            terrain_scars.append(f"- {scar.name} ({scar.type}): {scar.description}")
    scars_text = "\n".join(terrain_scars) if terrain_scars else "None"
    factions_text = "\n".join(
        f"- {f.name}: {f.description[:100]}" for f in lore.factions
    ) if lore.factions else "None"

    prompt = f"""Generate a cartography configuration for "{world_name}".

World history:
{legends_summary}

Geography: {lore.geography}

Terrain scars from legends:
{scars_text}

Factions:
{factions_text}

{name_bank_context}

{tone_context}

Generate 5-8 regions and 6-10 routes connecting them.

Return ONLY valid JSON:
{{
  "starting_region": "region_slug",
  "map_style": "descriptive art style for map generation",
  "regions": {{
    "region_slug": {{
      "name": "Region Display Name",
      "description": "1-2 sentence geography description",
      "adjacent": ["other_region_slug"]
    }}
  }},
  "routes": [
    {{
      "from_id": "region_slug_a",
      "to_id": "region_slug_b",
      "name": "Route Name",
      "distance": "short|medium|long",
      "danger": "safe|moderate|dangerous|deadly",
      "description": "1 sentence route description"
    }}
  ]
}}"""

    system = (
        "You are a world cartographer for a tabletop RPG. Generate a coherent regional map. "
        "Return ONLY valid JSON, no commentary."
    )

    try:
        raw = _call_claude(prompt, system)
        data = _extract_json(raw)
    except Exception as exc:
        console.print(f"  [yellow]Cartography generation failed: {exc}[/yellow]")
        return None

    regions = {}
    for slug, rdata in data.get("regions", {}).items():
        regions[slug] = RegionDef(
            name=rdata.get("name", slug),
            description=rdata.get("description", ""),
            adjacent=rdata.get("adjacent", []),
        )

    routes = []
    for rdata in data.get("routes", []):
        try:
            routes.append(RouteDef(
                from_id=rdata["from_id"],
                to_id=rdata["to_id"],
                name=rdata.get("name", "Unnamed Route"),
                distance=rdata.get("distance", "medium"),
                danger=rdata.get("danger", "moderate"),
                description=rdata.get("description"),
            ))
        except (KeyError, ValueError) as exc:
            logger.warning("Skipping malformed route: %s", exc)

    cartography = CartographyConfig(
        world_name=world_name,
        starting_region=data.get("starting_region", next(iter(regions), "")),
        map_style=data.get("map_style", "fantasy world map, detailed cartography"),
        regions=regions,
        routes=routes,
    )

    console.print(f"  Generated {len(regions)} regions, {len(routes)} routes.", style="green")
    return cartography


def build_name_generators(
    cultures: list[CultureConfig],
    corpus_dir: Path,
) -> dict[str, NameGenerator]:
    """Build a NameGenerator for each culture. Returns culture_name -> generator."""
    generators: dict[str, NameGenerator] = {}
    chain_cache: dict = {}

    for culture in cultures:
        if not culture.person_patterns and not culture.place_patterns:
            continue
        try:
            gen = build_from_culture(culture, corpus_dir, chain_cache=chain_cache)
            generators[culture.name] = gen
        except (FileNotFoundError, RuntimeError) as exc:
            logger.warning("Skipping culture '%s': %s", culture.name, exc)

    return generators


def generate_procgen_names(
    generators: dict[str, NameGenerator],
    count_per_culture: int = 8,
) -> dict[str, dict[str, list[str]]]:
    """Generate a bank of names from each culture's generators.

    Returns: {culture_name: {"people": [...], "places": [...]}}
    """
    results: dict[str, dict[str, list[str]]] = {}
    for culture_name, gen in generators.items():
        people = []
        places = []
        for _ in range(count_per_culture):
            try:
                people.append(gen.generate_person())
            except (ValueError, RuntimeError):
                pass
            try:
                places.append(gen.generate_place())
            except (ValueError, RuntimeError):
                pass
        results[culture_name] = {"people": people, "places": places}
    return results


def _format_name_bank(name_bank: dict[str, dict[str, list[str]]]) -> str:
    """Format the procgen name bank as LLM context.

    Tells the LLM to USE these names for places, people, terrain scars, etc.
    """
    if not name_bank:
        return ""

    lines = [
        "IMPORTANT — Use the following procedurally generated names for places, "
        "people, and landmarks. These names are phonemically tied to their cultures. "
        "Do NOT invent English-language names. Pick from these lists and incorporate "
        "them into your output:\n"
    ]
    for culture_name, names in name_bank.items():
        lines.append(f"\n{culture_name} culture:")
        if names.get("people"):
            lines.append(f"  People: {', '.join(names['people'])}")
        if names.get("places"):
            lines.append(f"  Places: {', '.join(names['places'])}")

    return "\n".join(lines)


def generate_world(
    genre_pack: GenrePack,
    tone_context: str,
    world_name: str,
    slug: str,
    axis_snapshot: dict[str, float],
    corpus_dir: Path | None = None,
) -> tuple[list[Legend], Lore, list[CultureConfig], CartographyConfig | None]:
    """Run the full generation pipeline.

    Pipeline order:
    1. Legends (deep history — everything else flows from these)
    2. Lore (world name, geography, factions — informed by legends)
    3. Cultures (genre cultures + procgen name samples)
    4. Cartography (regions, routes — informed by lore and legends)
    """
    console.print("\n[bold]Generating world content...[/bold]")

    cultures = list(genre_pack.cultures)

    # Step 0: Build procgen name bank FIRST — these feed into LLM prompts
    name_bank_context = ""
    if corpus_dir and cultures:
        generators = build_name_generators(cultures, corpus_dir)
        if generators:
            console.print("  Generating procgen name bank...", style="dim")
            name_bank = generate_procgen_names(generators, count_per_culture=8)
            name_bank_context = _format_name_bank(name_bank)
            for culture_name, names in name_bank.items():
                if names["people"]:
                    console.print(
                        f"    {culture_name}: {', '.join(names['people'][:3])}",
                        style="green",
                    )

    # Step 1: Legends (deep history — uses procgen names)
    legends = generate_legends(
        genre_pack, tone_context, world_name,
        name_bank_context=name_bank_context,
    )

    # Step 2: Lore (geography, factions — uses procgen names)
    lore = generate_lore(
        genre_pack, tone_context, world_name, legends,
        name_bank_context=name_bank_context,
    )

    # Step 3: Cartography
    cartography = generate_cartography(
        genre_pack, tone_context, world_name, legends, lore,
        name_bank_context=name_bank_context,
    )

    return legends, lore, cultures, cartography
