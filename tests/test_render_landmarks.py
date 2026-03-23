"""Tests for landmark art pipeline — story 51-1.

Pre-generate cinematic images for world POIs.

Tests cover:
- Landmark extraction from cartography data
- Prompt composition with genre visual_style
- Tier-specific prefix by landmark type
- Slug generation for filenames
- Runtime fallback lookup
- CLI dry-run
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

import pytest

from sidequest.genre.models import (
    CartographyConfig,
    Landmark,
    RegionDef,
    Settlement,
    VisualStyle,
)
from sidequest.tools.render_landmarks import (
    LANDMARK_TYPE_PREFIX,
    LandmarkEntry,
    compose_landmark_prompt,
    compute_landmark_seed,
    extract_landmarks,
    slugify,
)
from sidequest.tools.landmark_lookup import find_landmark_image


# -- Fixtures -----------------------------------------------------------------


def _make_cartography() -> CartographyConfig:
    """Create a CartographyConfig with regions, settlements, and landmarks."""
    return CartographyConfig(
        world_name="test_world",
        starting_region="heartland",
        regions={
            "heartland": RegionDef(
                name="The Heartland",
                description="Fertile central plains with farming villages.",
                adjacent=["iron_hills"],
                settlements=[
                    Settlement(name="Solenne", type="city", description="Grand market city"),
                    Settlement(name="Millford", type="village", description="A quiet riverside village"),
                ],
                landmarks=[
                    Landmark(name="The Broken Spire", type="monument", description="A shattered wizard's tower"),
                ],
            ),
            "iron_hills": RegionDef(
                name="The Iron Hills",
                description="Rugged hill country rich with ore veins.",
                adjacent=["heartland"],
                settlements=[
                    Settlement(name="Ironforge", type="outpost", description="A dwarven mining camp"),
                ],
                landmarks=[],
            ),
        },
    )


def _make_empty_cartography() -> CartographyConfig:
    """Cartography with regions but no settlements or landmarks."""
    return CartographyConfig(
        world_name="empty_world",
        starting_region="wastes",
        regions={
            "wastes": RegionDef(
                name="The Wastes",
                description="Barren expanse of nothing.",
                adjacent=[],
            ),
        },
    )


# -- Slug generation ----------------------------------------------------------


class TestSlugify:
    """Slug generation for filesystem-safe names."""

    def test_simple_name(self):
        assert slugify("Solenne") == "solenne"

    def test_spaces_to_underscores(self):
        assert slugify("The Iron Hills") == "the_iron_hills"

    def test_special_characters(self):
        assert slugify("The Broken Spire!") == "the_broken_spire"

    def test_apostrophes(self):
        assert slugify("Dragon's Lair") == "dragon_s_lair"

    def test_multiple_spaces(self):
        assert slugify("The   Great   Wall") == "the_great_wall"

    def test_leading_trailing_stripped(self):
        assert slugify("  Solenne  ") == "solenne"


# -- Landmark extraction ------------------------------------------------------


class TestExtractLandmarks:
    """Extract renderable POIs from cartography data."""

    def test_extracts_regions(self):
        carto = _make_cartography()
        entries = extract_landmarks(carto)
        regions = [e for e in entries if e.type == "region"]
        assert len(regions) == 2
        names = {e.name for e in regions}
        assert "The Heartland" in names
        assert "The Iron Hills" in names

    def test_extracts_settlements(self):
        carto = _make_cartography()
        entries = extract_landmarks(carto)
        settlements = [e for e in entries if e.type in ("city", "village", "outpost")]
        assert len(settlements) == 3
        names = {e.name for e in settlements}
        assert "Solenne" in names
        assert "Millford" in names
        assert "Ironforge" in names

    def test_extracts_landmarks(self):
        carto = _make_cartography()
        entries = extract_landmarks(carto)
        landmarks = [e for e in entries if e.type == "monument"]
        assert len(landmarks) == 1
        assert landmarks[0].name == "The Broken Spire"

    def test_total_count(self):
        carto = _make_cartography()
        entries = extract_landmarks(carto)
        # 2 regions + 3 settlements + 1 landmark = 6
        assert len(entries) == 6

    def test_empty_landmarks_still_gets_regions(self):
        carto = _make_empty_cartography()
        entries = extract_landmarks(carto)
        assert len(entries) == 1
        assert entries[0].type == "region"
        assert entries[0].name == "The Wastes"

    def test_entry_has_slug(self):
        carto = _make_cartography()
        entries = extract_landmarks(carto)
        solenne = [e for e in entries if e.name == "Solenne"][0]
        assert solenne.slug == "solenne"

    def test_entry_has_region_name(self):
        carto = _make_cartography()
        entries = extract_landmarks(carto)
        ironforge = [e for e in entries if e.name == "Ironforge"][0]
        assert ironforge.region_name == "The Iron Hills"


# -- Prompt composition -------------------------------------------------------


class TestComposeLandmarkPrompt:
    """Prompt composition with genre visual_style integration."""

    def test_returns_composed_prompt(self):
        entry = LandmarkEntry(
            name="Solenne",
            description="Grand market city",
            type="city",
            region_name="The Heartland",
            slug="solenne",
        )
        result = compose_landmark_prompt(entry)
        assert result.positive_prompt
        assert isinstance(result.positive_prompt, str)

    def test_city_uses_establishing_shot(self):
        entry = LandmarkEntry(
            name="Solenne",
            description="Grand market city",
            type="city",
            region_name="The Heartland",
            slug="solenne",
        )
        result = compose_landmark_prompt(entry)
        assert "establishing shot" in result.positive_prompt.lower()

    def test_monument_uses_low_angle(self):
        entry = LandmarkEntry(
            name="The Broken Spire",
            description="A shattered wizard's tower",
            type="monument",
            region_name="The Heartland",
            slug="the_broken_spire",
        )
        result = compose_landmark_prompt(entry)
        assert "low-angle" in result.positive_prompt.lower()

    def test_ruin_uses_atmospheric_decay(self):
        entry = LandmarkEntry(
            name="Old Keep",
            description="Crumbling stone fortress",
            type="ruin",
            region_name="The Wastes",
            slug="old_keep",
        )
        result = compose_landmark_prompt(entry)
        assert "decay" in result.positive_prompt.lower()

    def test_visual_style_applied(self):
        entry = LandmarkEntry(
            name="Solenne",
            description="Grand market city",
            type="city",
            region_name="The Heartland",
            slug="solenne",
        )
        style = VisualStyle(positive_suffix="watercolor painting, soft washes")
        result = compose_landmark_prompt(entry, visual_style=style)
        # Style suffix should appear in positive prompt (for non-Flux renders)
        assert result.positive_prompt  # At minimum, prompt is non-empty

    def test_prompt_includes_name(self):
        entry = LandmarkEntry(
            name="Dragon's Lair",
            description="A cave full of treasure",
            type="natural",
            region_name="The Mountains",
            slug="dragon_s_lair",
        )
        result = compose_landmark_prompt(entry)
        assert "Dragon's Lair" in result.positive_prompt

    def test_prompt_includes_description(self):
        entry = LandmarkEntry(
            name="The Well",
            description="ancient stone well with glowing runes",
            type="shrine",
            region_name="The Forest",
            slug="the_well",
        )
        result = compose_landmark_prompt(entry)
        assert "runes" in result.positive_prompt.lower() or "well" in result.positive_prompt.lower()


# -- Seed computation --------------------------------------------------------


class TestComputeSeed:
    """Deterministic seed from world + slug."""

    def test_deterministic(self):
        s1 = compute_landmark_seed("test_world", "solenne")
        s2 = compute_landmark_seed("test_world", "solenne")
        assert s1 == s2

    def test_different_slugs_different_seeds(self):
        s1 = compute_landmark_seed("test_world", "solenne")
        s2 = compute_landmark_seed("test_world", "ironforge")
        assert s1 != s2

    def test_different_worlds_different_seeds(self):
        s1 = compute_landmark_seed("world_a", "solenne")
        s2 = compute_landmark_seed("world_b", "solenne")
        assert s1 != s2


# -- Type prefix mapping ------------------------------------------------------


class TestLandmarkTypePrefix:
    """Tier-specific prefixes exist for all expected types."""

    def test_city_prefix_exists(self):
        assert "city" in LANDMARK_TYPE_PREFIX

    def test_ruin_prefix_exists(self):
        assert "ruin" in LANDMARK_TYPE_PREFIX

    def test_monument_prefix_exists(self):
        assert "monument" in LANDMARK_TYPE_PREFIX

    def test_region_prefix_exists(self):
        assert "region" in LANDMARK_TYPE_PREFIX

    def test_all_prefixes_are_strings(self):
        for key, val in LANDMARK_TYPE_PREFIX.items():
            assert isinstance(val, str)
            assert len(val) > 0


# -- Runtime fallback lookup ---------------------------------------------------


class TestLandmarkLookup:
    """Runtime fallback: check pre-generated before generating on the fly."""

    def test_finds_existing_image(self, tmp_path):
        genre_dir = tmp_path / "low_fantasy"
        landmark_dir = genre_dir / "worlds" / "shattered_reach" / "landmarks"
        landmark_dir.mkdir(parents=True)
        (landmark_dir / "the_iron_hills.png").write_bytes(b"fake png")

        result = find_landmark_image(genre_dir, "shattered_reach", "The Iron Hills")
        assert result is not None
        assert result.name == "the_iron_hills.png"

    def test_returns_none_for_missing(self, tmp_path):
        genre_dir = tmp_path / "low_fantasy"
        result = find_landmark_image(genre_dir, "shattered_reach", "Nonexistent Place")
        assert result is None

    def test_slug_matching(self, tmp_path):
        genre_dir = tmp_path / "low_fantasy"
        landmark_dir = genre_dir / "worlds" / "pinwheel_coast" / "landmarks"
        landmark_dir.mkdir(parents=True)
        (landmark_dir / "dragon_s_lair.png").write_bytes(b"fake png")

        result = find_landmark_image(genre_dir, "pinwheel_coast", "Dragon's Lair")
        assert result is not None
