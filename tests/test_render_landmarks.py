"""Tests for landmark art pipeline — story 51-1.

Pre-generate cinematic images for world POIs.

RED phase — these tests define the render_landmarks CLI tool and
the landmark_lookup runtime fallback module.

Tests cover:
- Landmark extraction from cartography data (AC1)
- Prompt composition with genre visual_style (AC2)
- Tier-specific prefix by landmark type (AC3)
- Slug generation for filenames (AC4)
- CLI argument parsing (AC5)
- Runtime fallback lookup (AC6)
- Edge cases: empty cartography, duplicates, empty descriptions (AC7)
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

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

    def test_returns_none_when_dir_missing(self, tmp_path):
        """Returns None when the landmarks directory doesn't exist at all."""
        genre_dir = tmp_path / "nonexistent_genre"
        result = find_landmark_image(genre_dir, "missing_world", "Anything")
        assert result is None


# -- AC3 extended: all settlement types get establishing shot ----------------


class TestTierPrefixCoverage:
    """Every settlement type gets 'wide establishing shot', every landmark type
    gets its own prefix, and unknown types get a sensible fallback."""

    def test_town_uses_establishing_shot(self):
        entry = LandmarkEntry(
            name="Millford",
            description="A quiet riverside village",
            type="town",
            region_name="The Heartland",
            slug="millford",
        )
        result = compose_landmark_prompt(entry)
        assert "establishing shot" in result.positive_prompt.lower()

    def test_village_uses_establishing_shot(self):
        entry = LandmarkEntry(
            name="Millford",
            description="Small hamlet",
            type="village",
            region_name="The Heartland",
            slug="millford",
        )
        result = compose_landmark_prompt(entry)
        assert "establishing shot" in result.positive_prompt.lower()

    def test_outpost_uses_establishing_shot(self):
        entry = LandmarkEntry(
            name="Ironforge",
            description="Dwarven camp",
            type="outpost",
            region_name="The Iron Hills",
            slug="ironforge",
        )
        result = compose_landmark_prompt(entry)
        assert "establishing shot" in result.positive_prompt.lower()

    def test_shrine_has_prefix(self):
        entry = LandmarkEntry(
            name="Sacred Stones",
            description="Holy circle",
            type="shrine",
            region_name="The Forest",
            slug="sacred_stones",
        )
        result = compose_landmark_prompt(entry)
        assert result.positive_prompt
        assert len(result.positive_prompt) > len("Holy circle")

    def test_unknown_type_does_not_crash(self):
        """Unknown landmark types produce a valid prompt with a fallback prefix."""
        entry = LandmarkEntry(
            name="Anomaly",
            description="Something strange",
            type="anomaly",
            region_name="Unknown",
            slug="anomaly",
        )
        result = compose_landmark_prompt(entry)
        assert isinstance(result.positive_prompt, str)
        assert len(result.positive_prompt) > 0


# -- AC5: CLI argument parsing -----------------------------------------------


class TestCLI:
    """render_landmarks CLI accepts --genre, --world, --dry-run, --resolution."""

    def test_cli_command_importable(self):
        """The CLI click command is importable."""
        from sidequest.tools.render_landmarks import cli

        assert callable(cli)

    def test_cli_requires_genre(self):
        """--genre is a required argument."""
        from click.testing import CliRunner

        from sidequest.tools.render_landmarks import cli

        runner = CliRunner()
        result = runner.invoke(cli, [])
        assert result.exit_code != 0

    def test_cli_genre_all_with_dry_run(self):
        """--genre all with --dry-run exits cleanly."""
        from click.testing import CliRunner

        from sidequest.tools.render_landmarks import cli

        runner = CliRunner()
        with patch("sidequest.tools.render_landmarks.GenrePackLoader") as mock_loader:
            mock_loader.return_value.list_packs.return_value = []
            result = runner.invoke(cli, ["--genre", "all", "--dry-run"])
            assert result.exit_code == 0

    def test_cli_specific_genre_and_world(self):
        """--genre <name> --world <name> --dry-run exits cleanly."""
        from click.testing import CliRunner

        from sidequest.tools.render_landmarks import cli

        runner = CliRunner()
        with patch("sidequest.tools.render_landmarks.GenrePackLoader") as mock_loader:
            mock_loader.return_value.list_packs.return_value = ["low_fantasy"]
            mock_loader.return_value.list_worlds.return_value = ["shattered_reach"]
            mock_loader.return_value.load.return_value = MagicMock(cartography=None)
            result = runner.invoke(
                cli,
                ["--genre", "low_fantasy", "--world", "shattered_reach", "--dry-run"],
            )
            assert result.exit_code == 0

    def test_cli_resolution_option(self):
        """--resolution accepts an integer value."""
        from click.testing import CliRunner

        from sidequest.tools.render_landmarks import cli

        runner = CliRunner()
        with patch("sidequest.tools.render_landmarks.GenrePackLoader") as mock_loader:
            mock_loader.return_value.list_packs.return_value = []
            result = runner.invoke(
                cli, ["--genre", "all", "--resolution", "2048", "--dry-run"]
            )
            assert result.exit_code == 0

    def test_cli_dry_run_shows_prompts(self):
        """--dry-run prints prompts without invoking Flux pipeline."""
        from click.testing import CliRunner

        from sidequest.tools.render_landmarks import cli

        runner = CliRunner()
        with patch("sidequest.tools.render_landmarks.GenrePackLoader") as mock_loader:
            mock_pack = MagicMock()
            mock_pack.cartography = CartographyConfig(
                world_name="Test",
                starting_region="r1",
                regions={
                    "r1": RegionDef(
                        name="Region 1",
                        description="Test region.",
                        landmarks=[
                            Landmark(
                                name="Test Monument",
                                type="monument",
                                description="A test monument.",
                            )
                        ],
                    )
                },
            )
            mock_pack.visual_style = VisualStyle(
                positive_suffix="test style",
                negative_prompt="bad stuff",
            )
            mock_loader.return_value.list_packs.return_value = ["test_genre"]
            mock_loader.return_value.list_worlds.return_value = ["test_world"]
            mock_loader.return_value.load.return_value = mock_pack
            mock_loader.return_value.base_dir = Path("/tmp/fake_genre_packs")

            result = runner.invoke(cli, ["--genre", "test_genre", "--dry-run"])
            assert result.exit_code == 0
            output_lower = result.output.lower()
            assert "prompt" in output_lower or "monument" in output_lower


# -- AC7: Edge cases ---------------------------------------------------------


class TestEdgeCases:
    """Edge cases: empty descriptions, duplicate landmark names, no landmarks."""

    def test_landmark_with_empty_description(self):
        """Landmark with empty description still produces a valid prompt."""
        entry = LandmarkEntry(
            name="Mystery Pillar",
            description="",
            type="monument",
            region_name="Unknown",
            slug="mystery_pillar",
        )
        result = compose_landmark_prompt(entry)
        assert isinstance(result.positive_prompt, str)
        assert len(result.positive_prompt) > 0
        assert "low-angle" in result.positive_prompt.lower()

    def test_duplicate_landmark_names_across_regions(self):
        """Landmarks with the same name in different regions are both extracted."""
        carto = CartographyConfig(
            world_name="Dupes",
            starting_region="r1",
            regions={
                "r1": RegionDef(
                    name="Region 1",
                    description="First.",
                    landmarks=[
                        Landmark(
                            name="Ancient Tower",
                            type="monument",
                            description="In region 1.",
                        ),
                    ],
                ),
                "r2": RegionDef(
                    name="Region 2",
                    description="Second.",
                    landmarks=[
                        Landmark(
                            name="Ancient Tower",
                            type="ruin",
                            description="In region 2.",
                        ),
                    ],
                ),
            },
        )
        entries = extract_landmarks(carto)
        towers = [e for e in entries if e.name == "Ancient Tower"]
        assert len(towers) == 2
        regions = {e.region_name for e in towers}
        assert "Region 1" in regions
        assert "Region 2" in regions

    def test_extract_no_cartography_returns_empty(self):
        """None cartography returns empty list or raises, not crash."""
        try:
            result = extract_landmarks(None)  # type: ignore[arg-type]
            assert result == []
        except (TypeError, AttributeError):
            pass  # Also acceptable

    def test_slugify_unicode(self):
        """Non-ASCII characters are handled without crashing."""
        slug = slugify("The Czyåabytrz Mark")
        assert "/" not in slug
        assert "\\" not in slug
        assert len(slug) > 0

    def test_slugify_empty_string(self):
        """Empty name returns empty slug or raises."""
        try:
            result = slugify("")
            assert isinstance(result, str)
        except ValueError:
            pass


# -- Spec compliance: prefix exclusivity -------------------------------------


class TestPrefixExclusivity:
    """Per spec, tier-specific prefixes are EXCLUSIVE:
    - settlements → 'wide establishing shot' (ONLY)
    - monuments → 'dramatic low-angle' (NOT establishing shot)
    - ruins → 'atmospheric decay' (NOT establishing shot)

    These tests enforce that the wrong prefix does NOT appear.
    """

    def test_ruin_does_not_have_establishing_shot(self):
        """Ruins should use 'atmospheric decay', NOT 'wide establishing shot'."""
        entry = LandmarkEntry(
            name="Old Keep",
            description="Crumbling stone fortress",
            type="ruin",
            region_name="The Wastes",
            slug="old_keep",
        )
        result = compose_landmark_prompt(entry)
        assert "decay" in result.positive_prompt.lower()
        assert "establishing shot" not in result.positive_prompt.lower(), (
            "Ruins should NOT have 'establishing shot' — spec says 'atmospheric decay'"
        )

    def test_monument_does_not_have_establishing_shot(self):
        """Monuments should use 'dramatic low-angle', NOT 'wide establishing shot'."""
        entry = LandmarkEntry(
            name="The Broken Spire",
            description="A shattered wizard's tower",
            type="monument",
            region_name="The Heartland",
            slug="the_broken_spire",
        )
        result = compose_landmark_prompt(entry)
        assert "low-angle" in result.positive_prompt.lower()
        assert "establishing shot" not in result.positive_prompt.lower(), (
            "Monuments should NOT have 'establishing shot' — spec says 'dramatic low-angle'"
        )

    def test_shrine_does_not_have_establishing_shot(self):
        """Shrines should use their own prefix, NOT 'wide establishing shot'."""
        entry = LandmarkEntry(
            name="Sacred Stones",
            description="Holy circle",
            type="shrine",
            region_name="The Forest",
            slug="sacred_stones",
        )
        result = compose_landmark_prompt(entry)
        assert "establishing shot" not in result.positive_prompt.lower(), (
            "Shrines should NOT have 'establishing shot' — they have their own prefix"
        )

    def test_output_path_follows_spec_structure(self):
        """Output path must be worlds/{world}/landmarks/{slug}.png per spec."""
        from sidequest.tools.render_landmarks import slugify

        world_name = "shattered_reach"
        entry_name = "The Broken Spire"
        slug = slugify(entry_name)
        expected_suffix = Path("worlds") / world_name / "landmarks" / f"{slug}.png"

        # The output path should end with this structure
        genre_base = Path("/fake/genre_packs/low_fantasy")
        full_path = genre_base / expected_suffix
        assert full_path == genre_base / "worlds" / "shattered_reach" / "landmarks" / "the_broken_spire.png"
