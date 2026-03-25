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
    """Merge genre and world tropes with inheritance resolution.

    1. Index genre tropes by id (slug).
    2. For world tropes with ``extends``, deep-merge parent fields underneath.
    3. Abstract genre tropes that have a world specialization are replaced.
    4. Non-abstract genre tropes without a world override pass through as-is.
    """
    if not world_items:
        return [t for t in genre_items if not t.abstract]
    if not genre_items:
        return list(world_items)

    genre_index: dict[str, TropeDefinition] = {item.id: item for item in genre_items}

    resolved_world: list[TropeDefinition] = []
    for child in world_items:
        if child.extends:
            parent = genre_index.get(child.extends)
            if parent is None:
                raise ValueError(
                    f"Trope '{child.name}' extends '{child.extends}' "
                    f"but no genre trope with that id exists"
                )
            child = _resolve_trope_inheritance(parent, child)
        resolved_world.append(child)

    # Collect world trope ids and which genre tropes they extend
    world_ids = {item.id for item in resolved_world}
    extended_ids = {item.extends for item in world_items if item.extends}

    # Include genre tropes that are: not abstract, not overridden, not extended
    merged = [
        item
        for item in genre_items
        if item.id not in world_ids
        and item.id not in extended_ids
        and not item.abstract
    ]
    merged.extend(resolved_world)
    return merged


# List fields eligible for additive merge
_LIST_FIELDS = (
    "triggers",
    "tags",
    "narrative_hints",
    "resolution_hints",
    "resolution_patterns",
    "escalation",
)


def _resolve_trope_inheritance(
    parent: TropeDefinition, child: TropeDefinition
) -> TropeDefinition:
    """Merge parent fields into child. Child wins for scalars; lists are additive."""
    merged_data: dict = {}

    parent_dict = parent.model_dump(exclude_defaults=False)
    child_dict = child.model_dump(exclude_defaults=False)

    # Start with parent fields
    for key, parent_val in parent_dict.items():
        child_val = child_dict.get(key)

        # Skip meta fields that belong to the child
        if key in ("id", "name", "extends", "abstract"):
            merged_data[key] = child_val if child_val is not None else parent_val
            continue

        # Skip override flags
        if key.endswith("_override"):
            continue

        # List fields: additive unless overridden
        if key in _LIST_FIELDS:
            override_flag = child_dict.get(f"{key}_override", False)
            if override_flag:
                merged_data[key] = child_val
            elif child_val and parent_val:
                # Parent first, then child additions
                merged_data[key] = parent_val + [
                    item for item in child_val if item not in parent_val
                ]
            else:
                merged_data[key] = child_val if child_val else parent_val
            continue

        # Scalar/object fields: child wins if set, else parent
        if child_val is not None and child_val != "" and child_val != 0:
            merged_data[key] = child_val
        else:
            merged_data[key] = parent_val

    # Ensure child identity
    merged_data["abstract"] = False  # world tropes are always concrete
    merged_data["extends"] = child.extends

    return TropeDefinition.model_validate(merged_data)
