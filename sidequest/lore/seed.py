"""Seed lore.db from a genre pack directory — collects all lore-relevant content."""

from __future__ import annotations

import asyncio
import logging
import re
from pathlib import Path
from typing import Any

import yaml

from sidequest.lore.models import LoreFragment
from sidequest.lore.store import LoreStore

logger = logging.getLogger(__name__)


def _estimate_tokens(text: str) -> int:
    return max(1, len(text.split()) * 4 // 3)


def _slug(name: str | None) -> str:
    if not name:
        return "unknown"
    s = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return re.sub(r"-{2,}", "-", s)


def _load_yaml(path: Path) -> Any:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _frag(frag_id: str, source: str, content: str, **meta: Any) -> LoreFragment:
    return LoreFragment(
        id=frag_id,
        source=source,
        content=content,
        token_estimate=_estimate_tokens(content),
        metadata=meta,
    )


def _split_paragraphs(text: str) -> list[str]:
    """Split on double-newlines, merge short chunks."""
    paras = [p.strip() for p in text.split("\n\n") if p.strip()]
    if not paras:
        return [text.strip()] if text.strip() else []
    merged: list[str] = [paras[0]]
    for p in paras[1:]:
        if len(p) < 20:
            merged[-1] = merged[-1] + "\n\n" + p
        else:
            merged.append(p)
    return merged


def collect_genre_pack_lore(genre_pack_dir: Path) -> list[LoreFragment]:
    """Extract all lore-relevant content from a genre pack into LoreFragments."""
    fragments: list[LoreFragment] = []
    pack_dir = Path(genre_pack_dir)

    # --- Genre-level lore ---
    lore_file = pack_dir / "lore.yaml"
    if lore_file.exists():
        lore = _load_yaml(lore_file)
        for field in ("history", "cosmology", "geography"):
            text = lore.get(field, "")
            if text and text.strip():
                for idx, para in enumerate(_split_paragraphs(text)):
                    fragments.append(
                        _frag(f"genre:{field}:{idx}", "genre_pack", para, field=field)
                    )

    # --- Genre-level archetypes ---
    arch_file = pack_dir / "archetypes.yaml"
    if arch_file.exists():
        archetypes = _load_yaml(arch_file)
        if isinstance(archetypes, list):
            for arch in archetypes:
                name = arch.get("name", "unknown")
                desc = arch.get("description", "")
                if desc:
                    slug = _slug(name)
                    content = f"{name}: {desc}"
                    fragments.append(
                        _frag(f"genre:archetype:{slug}", "genre_pack", content, field="archetype")
                    )

    # --- Process each world ---
    worlds_dir = pack_dir / "worlds"
    if worlds_dir.exists():
        for world_dir in sorted(worlds_dir.iterdir()):
            if not world_dir.is_dir():
                continue
            world_slug = world_dir.name
            fragments.extend(_collect_world_lore(world_dir, world_slug))

    return fragments


def _collect_world_lore(world_dir: Path, world_slug: str) -> list[LoreFragment]:
    """Collect lore from a single world directory."""
    fragments: list[LoreFragment] = []

    # --- World description ---
    world_file = world_dir / "world.yaml"
    if world_file.exists():
        world = _load_yaml(world_file)
        if isinstance(world, dict) and world.get("description"):
            fragments.append(
                _frag(
                    f"world:{world_slug}:description",
                    "genre_pack",
                    world["description"],
                    field="world_description",
                    world=world_slug,
                )
            )

    # --- World lore (history, geography, cosmology, factions) ---
    lore_file = world_dir / "lore.yaml"
    if lore_file.exists():
        lore = _load_yaml(lore_file)
        for field in ("history", "cosmology", "geography"):
            text = lore.get(field, "")
            if text and text.strip():
                for idx, para in enumerate(_split_paragraphs(text)):
                    fragments.append(
                        _frag(
                            f"world:{world_slug}:{field}:{idx}",
                            "genre_pack",
                            para,
                            field=field,
                            world=world_slug,
                        )
                    )
        for faction in lore.get("factions", []):
            name = faction.get("name", "unknown")
            desc = faction.get("description", "")
            disp = faction.get("disposition", "neutral")
            if desc:
                slug = _slug(name)
                content = f"{name}: {desc} (disposition: {disp})"
                fragments.append(
                    _frag(
                        f"world:{world_slug}:faction:{slug}",
                        "genre_pack",
                        content,
                        field="faction",
                        disposition=disp,
                        world=world_slug,
                    )
                )

    # --- Legends ---
    legends_file = world_dir / "legends.yaml"
    if legends_file.exists():
        legends = _load_yaml(legends_file)
        if isinstance(legends, list):
            fragments.extend(_collect_legends(legends, world_slug))

    # --- Cartography (regions + routes) ---
    carto_file = world_dir / "cartography.yaml"
    if carto_file.exists():
        carto = _load_yaml(carto_file)
        fragments.extend(_collect_cartography(carto, world_slug))

    # --- History chapters (playtest lore) ---
    history_file = world_dir / "history.yaml"
    if history_file.exists():
        history = _load_yaml(history_file)
        fragments.extend(_collect_chapters(history, world_slug))

    # --- World cultures ---
    culture_file = world_dir / "cultures.yaml"
    if culture_file.exists():
        cultures = _load_yaml(culture_file)
        if isinstance(cultures, list):
            for culture in cultures:
                name = culture.get("name", "unknown")
                desc = culture.get("description", "")
                if desc and len(desc) > 80:
                    slug = _slug(name)
                    fragments.append(
                        _frag(
                            f"world:{world_slug}:culture:{slug}",
                            "genre_pack",
                            f"{name}: {desc}",
                            field="culture",
                            world=world_slug,
                        )
                    )

    # --- World archetypes ---
    arch_file = world_dir / "archetypes.yaml"
    if arch_file.exists():
        archetypes = _load_yaml(arch_file)
        if isinstance(archetypes, list):
            for arch in archetypes:
                name = arch.get("name", "unknown")
                desc = arch.get("description", "")
                if desc:
                    slug = _slug(name)
                    content = f"{name}: {desc}"
                    fragments.append(
                        _frag(
                            f"world:{world_slug}:archetype:{slug}",
                            "genre_pack",
                            content,
                            field="archetype",
                            world=world_slug,
                        )
                    )

    return fragments


def _collect_legends(legends: list[dict], world_slug: str) -> list[LoreFragment]:
    """Extract lore fragments from legends list."""
    fragments: list[LoreFragment] = []
    for legend in legends:
        name = legend.get("name", "unknown")
        legend_slug = _slug(name)
        era = legend.get("era", "")

        for field in ("summary", "cultural_impact"):
            text = legend.get(field, "")
            if text:
                content = f"{name} ({era}) — {field.replace('_', ' ')}: {text}"
                fragments.append(
                    _frag(
                        f"legend:{world_slug}:{legend_slug}:{field}",
                        "genre_pack",
                        content,
                        field="legend",
                        legend=name,
                        world=world_slug,
                    )
                )

        # Faction grudges
        for idx, grudge in enumerate(legend.get("faction_grudges", [])):
            from_f = grudge.get("from", "unknown")
            to_f = grudge.get("to", "unknown")
            reason = grudge.get("reason", "")
            content = f"{name}: {from_f} → {to_f} — {reason}"
            fragments.append(
                _frag(
                    f"legend:{world_slug}:{legend_slug}:grudge:{idx}",
                    "genre_pack",
                    content,
                    field="faction_grudge",
                    legend=name,
                    world=world_slug,
                )
            )

        # Lost arts
        for idx, art in enumerate(legend.get("lost_arts", [])):
            content = f"{name} — lost art: {art}"
            fragments.append(
                _frag(
                    f"legend:{world_slug}:{legend_slug}:lost_art:{idx}",
                    "genre_pack",
                    content,
                    field="lost_art",
                    legend=name,
                    world=world_slug,
                )
            )

        # Monuments
        for idx, monument in enumerate(legend.get("monuments", [])):
            content = f"{name} — monument: {monument}"
            fragments.append(
                _frag(
                    f"legend:{world_slug}:{legend_slug}:monument:{idx}",
                    "genre_pack",
                    content,
                    field="monument",
                    legend=name,
                    world=world_slug,
                )
            )

        # Terrain scars
        for idx, scar in enumerate(legend.get("terrain_scars", [])):
            scar_name = scar.get("name", "unknown") if isinstance(scar, dict) else ""
            desc = scar.get("description", str(scar)) if isinstance(scar, dict) else str(scar)
            scar_type = scar.get("type", "") if isinstance(scar, dict) else ""
            content = f"{name} — terrain scar: {scar_name} ({scar_type}): {desc}"
            fragments.append(
                _frag(
                    f"legend:{world_slug}:{legend_slug}:terrain_scar:{idx}",
                    "genre_pack",
                    content,
                    field="terrain_scar",
                    legend=name,
                    world=world_slug,
                )
            )

    return fragments


def _collect_cartography(carto: dict, world_slug: str) -> list[LoreFragment]:
    """Extract lore fragments from cartography data."""
    fragments: list[LoreFragment] = []

    for region_id, region in carto.get("regions", {}).items():
        name = region.get("name", region_id)
        desc = region.get("description", "")
        if desc:
            content = f"{name}: {desc}"
            fragments.append(
                _frag(
                    f"region:{world_slug}:{region_id}",
                    "genre_pack",
                    content,
                    field="region",
                    world=world_slug,
                )
            )
        # Landmarks within regions
        for idx, landmark in enumerate(region.get("landmarks", [])):
            lm_name = landmark.get("name", "unknown")
            lm_desc = landmark.get("description", "")
            lm_type = landmark.get("type", "")
            if lm_desc:
                content = f"{lm_name} ({lm_type}, {name}): {lm_desc}"
                fragments.append(
                    _frag(
                        f"landmark:{world_slug}:{region_id}:{idx}",
                        "genre_pack",
                        content,
                        field="landmark",
                        world=world_slug,
                    )
                )

    for route in carto.get("routes", []):
        from_id = route.get("from_id", "?")
        to_id = route.get("to_id", "?")
        name = route.get("name", f"{from_id} to {to_id}")
        desc = route.get("description", "")
        danger = route.get("danger", "")
        if desc:
            content = f"{name} (danger: {danger}): {desc}"
            fragments.append(
                _frag(
                    f"route:{world_slug}:{from_id}-{to_id}",
                    "genre_pack",
                    content,
                    field="route",
                    world=world_slug,
                )
            )

    return fragments


def _collect_chapters(history: dict, world_slug: str) -> list[LoreFragment]:
    """Extract lore fragments from history chapter data (playtest-style lore)."""
    fragments: list[LoreFragment] = []

    for chapter in history.get("chapters", []):
        ch_id = chapter.get("id", "unknown")

        # Lore entries (the main playtest lore)
        for idx, entry in enumerate(chapter.get("lore", [])):
            fragments.append(
                _frag(
                    f"chapter:{world_slug}:{ch_id}:lore:{idx}",
                    "lore_established",
                    entry,
                    field="chapter_lore",
                    chapter=ch_id,
                    world=world_slug,
                )
            )

        # NPC descriptions
        for npc in chapter.get("npcs", []):
            name = npc.get("name") or npc.get("archetype") or "unknown"
            archetype = npc.get("archetype", "")
            notes = npc.get("notes", "")
            location = npc.get("location", "")
            slug = _slug(name)
            content = f"{name} ({archetype}), {location}: {notes}"
            fragments.append(
                _frag(
                    f"chapter:{world_slug}:{ch_id}:npc:{slug}",
                    "lore_established",
                    content,
                    field="npc",
                    chapter=ch_id,
                    world=world_slug,
                )
            )

        # Points of interest
        for idx, poi in enumerate(chapter.get("points_of_interest", [])):
            name = poi.get("name", "unknown")
            desc = poi.get("description", "")
            poi_type = poi.get("type", "")
            content = f"{name} ({poi_type}): {desc}"
            fragments.append(
                _frag(
                    f"chapter:{world_slug}:{ch_id}:poi:{idx}",
                    "lore_established",
                    content,
                    field="point_of_interest",
                    chapter=ch_id,
                    world=world_slug,
                )
            )

        # Narrative log entries
        for idx, entry in enumerate(chapter.get("narrative_log", [])):
            text = entry.get("text", "") if isinstance(entry, dict) else str(entry)
            if text:
                fragments.append(
                    _frag(
                        f"chapter:{world_slug}:{ch_id}:narration:{idx}",
                        "lore_established",
                        text,
                        field="narration",
                        chapter=ch_id,
                        world=world_slug,
                    )
                )

    return fragments


async def seed_lore_db(
    genre_pack_dir: Path,
    db_path: Path,
    model_name: str = "all-MiniLM-L6-v2",
) -> int:
    """Seed a lore.db from a genre pack directory. Returns fragment count."""
    try:
        from sentence_transformers import SentenceTransformer
    except ImportError:
        raise RuntimeError("sentence-transformers is required for seeding: pip install sentence-transformers")

    fragments = collect_genre_pack_lore(genre_pack_dir)
    if not fragments:
        logger.warning("No lore fragments found in %s", genre_pack_dir)
        return 0

    logger.info("Collected %d lore fragments, embedding with %s", len(fragments), model_name)
    model = SentenceTransformer(model_name)

    # Batch encode all content
    texts = [f.content for f in fragments]
    embeddings = model.encode(texts, show_progress_bar=True)

    # Store
    db_path.parent.mkdir(parents=True, exist_ok=True)
    async with LoreStore(db_path) as store:
        for frag, emb in zip(fragments, embeddings):
            await store.insert(frag, emb.tolist())

    logger.info("Seeded %d fragments into %s", len(fragments), db_path)
    return len(fragments)


def main() -> None:
    """CLI entry point for seeding lore.db."""
    import argparse
    import sys

    logging.basicConfig(level=logging.INFO, format="%(message)s")

    parser = argparse.ArgumentParser(description="Seed lore.db from a genre pack")
    parser.add_argument("genre_pack", type=Path, help="Path to genre pack directory")
    parser.add_argument(
        "--db",
        type=Path,
        default=Path(".sidequest/lore.db"),
        help="Output database path (default: .sidequest/lore.db)",
    )
    parser.add_argument(
        "--model",
        default="all-MiniLM-L6-v2",
        help="Sentence transformer model name",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Only collect and count fragments, do not embed or store",
    )
    args = parser.parse_args()

    if not args.genre_pack.is_dir():
        print(f"Error: {args.genre_pack} is not a directory", file=sys.stderr)
        sys.exit(1)

    if args.dry_run:
        fragments = collect_genre_pack_lore(args.genre_pack)
        print(f"Collected {len(fragments)} fragments (dry run)")
        sources = {}
        for f in fragments:
            key = f.source
            sources[key] = sources.get(key, 0) + 1
        for src, count in sorted(sources.items()):
            print(f"  {src}: {count}")
        fields = {}
        for f in fragments:
            key = f.metadata.get("field", "unknown")
            fields[key] = fields.get(key, 0) + 1
        for field, count in sorted(fields.items()):
            print(f"  [{field}]: {count}")
        return

    count = asyncio.run(seed_lore_db(args.genre_pack, args.db, args.model))
    print(f"Done. Seeded {count} fragments.")


if __name__ == "__main__":
    main()
