"""Resolve a GenrePack + WorldConfig into a merged view.

The resolved pack has the same field signature as GenrePack so all
existing consumers continue to work unchanged. World data replaces,
extends, or merges with genre data depending on the field type.
"""

from __future__ import annotations

from sidequest.genre.models import (
    CultureConfig,
    GenrePack,
    NpcArchetype,
    TropeDefinition,
    WorldConfig,
)


def resolve(genre: GenrePack, world: WorldConfig | None = None) -> GenrePack:
    """Merge genre + world into a single GenrePack-compatible view.

    Returns a GenrePack instance with world overrides applied.
    When world is None, returns the genre pack unchanged (backward compat).

    Merge strategy per field:
    - Replace: lore, cartography, history — world wins entirely
    - Extend: cultures, archetypes, tropes — world appends, overrides by name/id
    - Merge: audio, visual_style — world overrides if present
    - Inherit: everything else — genre only
    """
    if world is None:
        return genre

    # Replace fields: world wins
    lore = world.lore
    cartography = world.cartography if world.cartography is not None else genre.cartography
    history = world.history if world.history is not None else genre.history

    # Extend fields: genre + world, world overrides by name/id
    cultures = _merge_by_name(genre.cultures, world.cultures)
    archetypes = _merge_by_name(genre.archetypes, world.archetypes)
    tropes = _merge_by_id(genre.tropes, world.tropes)

    # Merge fields: world overrides if present
    visual_style = world.visual_style if world.visual_style is not None else genre.visual_style
    audio = world.audio if world.audio is not None else genre.audio

    # Build resolved pack — same type as GenrePack for compatibility
    return GenrePack(
        meta=genre.meta,
        lore=lore,
        rules=genre.rules,
        prompts=genre.prompts,
        archetypes=archetypes,
        char_creation=genre.char_creation,
        visual_style=visual_style,
        voice_presets=genre.voice_presets,
        theme=genre.theme,
        intent_routing=genre.intent_routing,
        audio=audio,
        tropes=tropes,
        cultures=cultures,
        inventory=genre.inventory,
        progression=genre.progression,
        cartography=cartography,
        world_map_path=genre.world_map_path,
        axes=genre.axes,
        history=history,
        required_voice_models=genre.required_voice_models,
        refine_hooks=genre.refine_hooks,
    )


def _merge_by_name(
    genre_items: list[CultureConfig] | list[NpcArchetype],
    world_items: list[CultureConfig] | list[NpcArchetype],
) -> list:
    """Merge two lists by name. World items override genre items with same name."""
    if not world_items:
        return list(genre_items)
    if not genre_items:
        return list(world_items)

    world_names = {item.name for item in world_items}
    merged = [item for item in genre_items if item.name not in world_names]
    merged.extend(world_items)
    return merged


def _merge_by_id(
    genre_items: list[TropeDefinition],
    world_items: list[TropeDefinition],
) -> list:
    """Merge two lists by id. World items override genre items with same id."""
    if not world_items:
        return list(genre_items)
    if not genre_items:
        return list(world_items)

    world_ids = {item.id for item in world_items}
    merged = [item for item in genre_items if item.id not in world_ids]
    merged.extend(world_items)
    return merged
