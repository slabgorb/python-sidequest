"""Tests for story 28-5: World map generation and display.

RED phase — these tests define the behavior for:
  - Map generation script (generate_maps.py) with prompt composition and seeding
  - Genre pack loader integration (world_map_path on GenrePack)
  - /map command enhancement (Rich table with regions, routes, discovery)
  - TUI session-start display (ImagePanel world map at game start)

Acceptance criteria covered:
  AC-1: Map generation script reads cartography.yaml, composes prompt, deterministic seed
  AC-2: Genre pack loader discovers maps/world_map.png, GenrePack.world_map_path
  AC-3: /map command shows Rich table with ★ current region, routes, discovery status
  AC-4: Session-start ImagePanel displays world map with description and fallback
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from sidequest.game.state import GameState
from sidequest.genre.models import (
    CartographyConfig,
    DangerLevel,
    RegionDef,
    RouteDef,
    TravelDistance,
)
from sidequest.renderer.models import RenderTier, StageCue


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def sample_cartography() -> CartographyConfig:
    """Minimal cartography config for testing."""
    return CartographyConfig(
        world_name="The Shattered Realm",
        starting_region="heartland",
        map_style="weathered parchment map with ink borders",
        map_resolution=[1024, 1024],
        regions={
            "heartland": RegionDef(
                name="The Heartland",
                description="Fertile central plains",
                origin="origins",
                adjacent=["iron_hills", "drowned_marches"],
            ),
            "iron_hills": RegionDef(
                name="The Iron Hills",
                description="Rugged hill country",
                origin="origins",
                adjacent=["heartland"],
            ),
            "drowned_marches": RegionDef(
                name="The Drowned Marches",
                description="Fog-shrouded wetland",
                adjacent=["heartland"],
            ),
        },
        routes=[
            RouteDef(
                from_id="heartland",
                to_id="iron_hills",
                name="Old King's Road",
                distance=TravelDistance.MEDIUM,
                danger=DangerLevel.MODERATE,
                description="A well-worn trade road",
            ),
            RouteDef(
                from_id="heartland",
                to_id="drowned_marches",
                name="South Track",
                distance=TravelDistance.MEDIUM,
                danger=DangerLevel.DANGEROUS,
                description="A muddy track into the marshes",
            ),
        ],
    )


@pytest.fixture
def game_state_with_cartography(sample_cartography) -> GameState:
    """GameState with cartography discovery state set up."""
    state = GameState(location="The Heartland")
    state.current_region = "heartland"
    state.discovered_regions = ["heartland", "iron_hills"]
    state.discovered_routes = ["Old King's Road"]
    return state


def _mock_interaction(user_name: str = "Alice", user_id: int = 1001):
    """Create a mock Discord interaction."""
    interaction = AsyncMock()
    interaction.user = MagicMock()
    interaction.user.name = user_name
    interaction.user.id = user_id
    interaction.response = AsyncMock()
    interaction.followup = AsyncMock()
    return interaction


# ===========================================================================
# AC-1: Map Generation Script
# ===========================================================================


class TestMapGenerationPromptComposition:
    """AC-1: generate_maps.py composes a Flux prompt from cartography data."""

    def test_compose_prompt_includes_world_name(self, sample_cartography):
        """Prompt must include the world name from cartography config."""
        from sidequest.tools.generate_maps import compose_map_prompt

        prompt = compose_map_prompt(sample_cartography)
        assert "Shattered Realm" in prompt, (
            f"Prompt must include world name. Got: {prompt[:200]!r}"
        )

    def test_compose_prompt_includes_all_regions(self, sample_cartography):
        """Prompt must reference every region defined in cartography."""
        from sidequest.tools.generate_maps import compose_map_prompt

        prompt = compose_map_prompt(sample_cartography)
        for region_id, region in sample_cartography.regions.items():
            assert region.name in prompt, (
                f"Prompt must include region '{region.name}'. Got: {prompt[:300]!r}"
            )

    def test_compose_prompt_includes_region_descriptions(self, sample_cartography):
        """Prompt must include region descriptions for visual grounding."""
        from sidequest.tools.generate_maps import compose_map_prompt

        prompt = compose_map_prompt(sample_cartography)
        for region in sample_cartography.regions.values():
            assert region.description in prompt or region.description[:20] in prompt, (
                f"Prompt should include region description for '{region.name}'"
            )

    def test_compose_prompt_includes_routes(self, sample_cartography):
        """Prompt must reference route names connecting regions."""
        from sidequest.tools.generate_maps import compose_map_prompt

        prompt = compose_map_prompt(sample_cartography)
        for route in sample_cartography.routes:
            assert route.name in prompt, (
                f"Prompt must include route '{route.name}'. Got: {prompt[:300]!r}"
            )

    def test_compose_prompt_includes_map_style(self, sample_cartography):
        """Prompt must incorporate the map_style from cartography config."""
        from sidequest.tools.generate_maps import compose_map_prompt

        prompt = compose_map_prompt(sample_cartography)
        assert "parchment" in prompt.lower(), (
            f"Prompt must include map style keywords. Got: {prompt[:200]!r}"
        )

    def test_compose_prompt_includes_danger_levels(self, sample_cartography):
        """Prompt should convey route danger for visual tone."""
        from sidequest.tools.generate_maps import compose_map_prompt

        prompt = compose_map_prompt(sample_cartography)
        # At least one danger indicator should appear
        assert any(
            level in prompt.lower()
            for level in ["moderate", "dangerous", "safe", "deadly"]
        ), f"Prompt should reference danger levels. Got: {prompt[:300]!r}"

    def test_compose_prompt_no_cartography_raises(self):
        """compose_map_prompt raises when given None cartography."""
        from sidequest.tools.generate_maps import compose_map_prompt

        with pytest.raises((ValueError, TypeError)):
            compose_map_prompt(None)

    def test_compose_prompt_empty_regions(self):
        """compose_map_prompt handles cartography with no regions gracefully."""
        from sidequest.tools.generate_maps import compose_map_prompt

        empty_carto = CartographyConfig(
            world_name="Empty World",
            starting_region="nowhere",
            regions={},
            routes=[],
        )
        # Should either raise or produce a minimal prompt — not crash
        with pytest.raises((ValueError, TypeError)):
            compose_map_prompt(empty_carto)


class TestMapGenerationSeeding:
    """AC-1: Deterministic seeding — same pack always produces same seed."""

    def test_compute_seed_deterministic(self):
        """Same pack name always produces the same seed."""
        from sidequest.tools.generate_maps import compute_seed

        seed1 = compute_seed("low_fantasy")
        seed2 = compute_seed("low_fantasy")
        assert seed1 == seed2, "Same pack name must produce identical seeds"

    def test_compute_seed_different_packs(self):
        """Different pack names produce different seeds."""
        from sidequest.tools.generate_maps import compute_seed

        seed_lf = compute_seed("low_fantasy")
        seed_hf = compute_seed("high_fantasy")
        assert seed_lf != seed_hf, "Different packs must produce different seeds"

    def test_compute_seed_uses_sha256(self):
        """Seed matches expected SHA-256 derivation."""
        from sidequest.tools.generate_maps import compute_seed

        expected_key = "low_fantasy+world_map"
        expected_digest = hashlib.sha256(expected_key.encode()).hexdigest()
        expected_seed = int(expected_digest[:8], 16)

        actual = compute_seed("low_fantasy")
        assert actual == expected_seed, (
            f"Seed must use sha256(pack_name+world_map). "
            f"Expected {expected_seed}, got {actual}"
        )

    def test_compute_seed_returns_int(self):
        """Seed must be a positive integer (usable as Flux seed)."""
        from sidequest.tools.generate_maps import compute_seed

        seed = compute_seed("test_pack")
        assert isinstance(seed, int)
        assert seed > 0


class TestMapGenerationStageCue:
    """AC-1: generate_maps builds correct StageCue for Flux."""

    def test_build_cue_uses_cartography_tier(self, sample_cartography):
        """The StageCue must use RenderTier.CARTOGRAPHY."""
        from sidequest.tools.generate_maps import build_map_cue

        cue = build_map_cue(sample_cartography, pack_name="low_fantasy")
        assert cue.tier == RenderTier.CARTOGRAPHY, (
            f"Must use CARTOGRAPHY tier, got {cue.tier}"
        )

    def test_build_cue_includes_seed(self, sample_cartography):
        """The StageCue must include a deterministic seed."""
        from sidequest.tools.generate_maps import build_map_cue

        cue = build_map_cue(sample_cartography, pack_name="low_fantasy")
        assert cue.seed is not None, "Cue must include a seed for reproducibility"
        assert isinstance(cue.seed, int)

    def test_build_cue_subject_references_world(self, sample_cartography):
        """The StageCue subject should reference the world name."""
        from sidequest.tools.generate_maps import build_map_cue

        cue = build_map_cue(sample_cartography, pack_name="low_fantasy")
        assert "shattered realm" in cue.subject.lower() or "world map" in cue.subject.lower(), (
            f"Subject should reference world. Got: {cue.subject!r}"
        )

    def test_build_cue_seed_matches_compute(self, sample_cartography):
        """The cue seed must match compute_seed for the same pack."""
        from sidequest.tools.generate_maps import build_map_cue, compute_seed

        cue = build_map_cue(sample_cartography, pack_name="low_fantasy")
        expected = compute_seed("low_fantasy")
        assert cue.seed == expected, (
            f"Cue seed {cue.seed} doesn't match compute_seed {expected}"
        )


class TestMapGenerationDryRun:
    """AC-1: --dry-run prints plan without calling Flux."""

    def test_dry_run_does_not_generate(self, sample_cartography, tmp_path):
        """In dry-run mode, no image file should be created."""
        from sidequest.tools.generate_maps import generate_world_map

        output_dir = tmp_path / "maps"
        output_dir.mkdir()

        generate_world_map(
            cartography=sample_cartography,
            pack_name="low_fantasy",
            output_dir=output_dir,
            dry_run=True,
        )

        png_files = list(output_dir.glob("*.png"))
        assert len(png_files) == 0, (
            f"Dry-run must not create image files. Found: {png_files}"
        )

    def test_dry_run_returns_plan(self, sample_cartography, tmp_path):
        """Dry-run should return the generation plan (prompt, seed, output path)."""
        from sidequest.tools.generate_maps import generate_world_map

        result = generate_world_map(
            cartography=sample_cartography,
            pack_name="low_fantasy",
            output_dir=tmp_path,
            dry_run=True,
        )

        assert result is not None, "Dry-run must return a plan dict"
        assert "prompt" in result, "Plan must include the composed prompt"
        assert "seed" in result, "Plan must include the seed"
        assert "output_path" in result, "Plan must include the output path"


class TestMapGenerationOutputPath:
    """AC-1: Output goes to genre_packs/{pack}/maps/world_map.png."""

    def test_default_output_path(self, sample_cartography, tmp_path):
        """Default output writes to maps/world_map.png inside pack dir."""
        from sidequest.tools.generate_maps import resolve_output_path

        path = resolve_output_path(pack_name="low_fantasy", output_dir=None, pack_dir=tmp_path)
        assert path.name == "world_map.png"
        assert "maps" in path.parts, f"Output should be in maps/ subdir. Got: {path}"

    def test_custom_output_dir(self, sample_cartography, tmp_path):
        """--output-dir override writes to custom directory."""
        from sidequest.tools.generate_maps import resolve_output_path

        custom = tmp_path / "custom_output"
        path = resolve_output_path(pack_name="low_fantasy", output_dir=custom, pack_dir=tmp_path)
        assert str(custom) in str(path), (
            f"Custom output dir should be used. Got: {path}"
        )


# ===========================================================================
# AC-2: Genre Pack Loader Integration
# ===========================================================================


class TestGenrePackWorldMapPath:
    """AC-2: GenrePack gains world_map_path field."""

    def test_genre_pack_has_world_map_path_field(self):
        """GenrePack model must have a world_map_path field."""
        from sidequest.genre.models import GenrePack

        assert "world_map_path" in GenrePack.model_fields, (
            "GenrePack must have a 'world_map_path' field"
        )

    def test_world_map_path_defaults_to_none(self):
        """world_map_path should default to None when no map exists."""
        from sidequest.genre.models import GenrePack, PackMeta, Lore, RulesConfig, PromptExtensions

        pack = GenrePack(
            meta=PackMeta(name="test", version="1.0", description="test"),
            lore=Lore(world_name="Test"),
            rules=RulesConfig(),
            prompts=PromptExtensions(),
        )
        assert pack.world_map_path is None, (
            f"world_map_path should default to None, got {pack.world_map_path!r}"
        )

    def test_world_map_path_accepts_path(self):
        """world_map_path can be set to a Path."""
        from sidequest.genre.models import GenrePack, PackMeta, Lore, RulesConfig, PromptExtensions

        pack = GenrePack(
            meta=PackMeta(name="test", version="1.0", description="test"),
            lore=Lore(world_name="Test"),
            rules=RulesConfig(),
            prompts=PromptExtensions(),
            world_map_path=Path("/tmp/maps/world_map.png"),
        )
        assert pack.world_map_path == Path("/tmp/maps/world_map.png")


class TestLoaderDiscoversWorldMap:
    """AC-2: Loader discovers maps/world_map.png as optional file."""

    def test_loader_sets_world_map_path_when_present(self, tmp_path):
        """When maps/world_map.png exists, loader sets world_map_path."""
        from sidequest.genre.loader import GenrePackLoader

        # Create a minimal genre pack with a world map
        pack_dir = tmp_path / "test_pack"
        pack_dir.mkdir()

        # Create required YAML files
        (pack_dir / "pack.yaml").write_text(
            "name: test_pack\nversion: '1.0'\ndescription: test\n"
        )
        (pack_dir / "lore.yaml").write_text("world_name: Test World\n")
        (pack_dir / "rules.yaml").write_text("{}\n")
        (pack_dir / "prompts.yaml").write_text("{}\n")
        (pack_dir / "audio.yaml").write_text("themes: []\n")

        # Create the world map file (minimal PNG header)
        maps_dir = pack_dir / "maps"
        maps_dir.mkdir()
        png_header = b"\x89PNG\r\n\x1a\n" + b"\x00" * 100
        (maps_dir / "world_map.png").write_bytes(png_header)

        loader = GenrePackLoader(genre_packs_dir=tmp_path)
        pack = loader.load("test_pack")

        assert pack.world_map_path is not None, (
            "Loader must set world_map_path when maps/world_map.png exists"
        )
        assert pack.world_map_path.name == "world_map.png"

    def test_loader_world_map_path_none_when_absent(self, tmp_path):
        """When no maps/ directory exists, world_map_path remains None."""
        from sidequest.genre.loader import GenrePackLoader

        pack_dir = tmp_path / "no_map_pack"
        pack_dir.mkdir()

        (pack_dir / "pack.yaml").write_text(
            "name: no_map_pack\nversion: '1.0'\ndescription: test\n"
        )
        (pack_dir / "lore.yaml").write_text("world_name: Test World\n")
        (pack_dir / "rules.yaml").write_text("{}\n")
        (pack_dir / "prompts.yaml").write_text("{}\n")
        (pack_dir / "audio.yaml").write_text("themes: []\n")

        loader = GenrePackLoader(genre_packs_dir=tmp_path)
        pack = loader.load("no_map_pack")

        assert pack.world_map_path is None, (
            "world_map_path must be None when no map file exists"
        )


# ===========================================================================
# AC-3: /map Command Enhancement — Rich Table with Regions/Routes
# ===========================================================================


class TestMapCommandRegionTable:
    """AC-3: /map outputs Rich table with regions, routes, discovery status."""

    @pytest.mark.asyncio
    async def test_map_command_shows_region_table(
        self, game_state_with_cartography, sample_cartography
    ):
        """When cartography is available, /map shows a table of known regions."""
        from sidequest.discord.commands.map import map_command

        interaction = _mock_interaction()
        state = game_state_with_cartography

        await map_command(
            interaction,
            state=state,
            cartography=sample_cartography,
        )

        interaction.response.send_message.assert_called_once()
        msg = interaction.response.send_message.call_args[0][0]

        # Must show discovered region names
        assert "Heartland" in msg, f"Must show current region. Got: {msg!r}"
        assert "Iron Hills" in msg, f"Must show discovered region. Got: {msg!r}"

    @pytest.mark.asyncio
    async def test_current_region_marked_with_star(
        self, game_state_with_cartography, sample_cartography
    ):
        """Current region is marked with ★ (party position indicator)."""
        from sidequest.discord.commands.map import map_command

        interaction = _mock_interaction()
        state = game_state_with_cartography

        await map_command(
            interaction,
            state=state,
            cartography=sample_cartography,
        )

        msg = interaction.response.send_message.call_args[0][0]
        # The star should appear near the current region (heartland)
        assert "\u2605" in msg, (
            f"Current region must be marked with ★. Got: {msg!r}"
        )

    @pytest.mark.asyncio
    async def test_routes_show_distance_and_danger(
        self, game_state_with_cartography, sample_cartography
    ):
        """Routes display distance (short/medium/long) and danger levels."""
        from sidequest.discord.commands.map import map_command

        interaction = _mock_interaction()
        state = game_state_with_cartography

        await map_command(
            interaction,
            state=state,
            cartography=sample_cartography,
        )

        msg = interaction.response.send_message.call_args[0][0]
        msg_lower = msg.lower()

        # Discovered route should show distance and danger
        assert "medium" in msg_lower or "short" in msg_lower or "long" in msg_lower, (
            f"Route must show distance level. Got: {msg!r}"
        )
        assert "moderate" in msg_lower or "dangerous" in msg_lower or "safe" in msg_lower, (
            f"Route must show danger level. Got: {msg!r}"
        )

    @pytest.mark.asyncio
    async def test_discovery_status_shown(
        self, game_state_with_cartography, sample_cartography
    ):
        """Regions show discovery status (visited, rumors, unknown)."""
        from sidequest.discord.commands.map import map_command

        interaction = _mock_interaction()
        state = game_state_with_cartography
        # heartland and iron_hills are discovered, drowned_marches is not

        await map_command(
            interaction,
            state=state,
            cartography=sample_cartography,
        )

        msg = interaction.response.send_message.call_args[0][0]
        # Undiscovered region should NOT appear or should be marked unknown
        # This tests the progressive reveal
        msg_lower = msg.lower()
        # Drowned Marches should either not appear or be marked as undiscovered
        if "drowned" in msg_lower:
            assert "unknown" in msg_lower or "undiscovered" in msg_lower or "???" in msg, (
                "Undiscovered regions should be marked as unknown"
            )


class TestMapCommandTextFallback:
    """AC-3: Text fallback when no image available."""

    @pytest.mark.asyncio
    async def test_no_cartography_falls_back_to_location(self):
        """Without cartography, /map shows basic location text."""
        from sidequest.discord.commands.map import map_command

        interaction = _mock_interaction()
        state = GameState(location="The Tavern")
        state.current_region = ""

        await map_command(
            interaction,
            state=state,
            cartography=None,
        )

        interaction.response.send_message.assert_called_once()
        msg = interaction.response.send_message.call_args[0][0]
        assert "tavern" in msg.lower(), (
            f"Fallback must show current location. Got: {msg!r}"
        )

    @pytest.mark.asyncio
    async def test_map_command_no_state_still_works(self):
        """Without GameState, /map returns user-friendly error."""
        from sidequest.discord.commands.map import map_command

        interaction = _mock_interaction()

        await map_command(interaction, state=None, cartography=None)

        interaction.response.send_message.assert_called_once()
        msg = interaction.response.send_message.call_args[0][0]
        assert "no active" in msg.lower() or "/start" in msg.lower(), (
            f"Must show no-session error. Got: {msg!r}"
        )


class TestMapCommandRouteDetails:
    """AC-3: Route table shows name, distance, danger for discovered routes."""

    @pytest.mark.asyncio
    async def test_discovered_route_name_shown(
        self, game_state_with_cartography, sample_cartography
    ):
        """Discovered routes appear by name in the table."""
        from sidequest.discord.commands.map import map_command

        interaction = _mock_interaction()
        state = game_state_with_cartography

        await map_command(
            interaction,
            state=state,
            cartography=sample_cartography,
        )

        msg = interaction.response.send_message.call_args[0][0]
        assert "Old King" in msg, (
            f"Discovered route 'Old King's Road' must appear. Got: {msg!r}"
        )

    @pytest.mark.asyncio
    async def test_undiscovered_route_hidden_or_unknown(
        self, game_state_with_cartography, sample_cartography
    ):
        """Undiscovered routes should not reveal details."""
        from sidequest.discord.commands.map import map_command

        interaction = _mock_interaction()
        state = game_state_with_cartography
        # Only "Old King's Road" is discovered, not "South Track"

        await map_command(
            interaction,
            state=state,
            cartography=sample_cartography,
        )

        msg = interaction.response.send_message.call_args[0][0]
        # South Track should not appear with full details
        if "South Track" in msg:
            # If it appears, it should be marked as undiscovered
            assert "unknown" in msg.lower() or "???" in msg, (
                "Undiscovered routes should not reveal full details"
            )


# ===========================================================================
# AC-4: TUI Session-Start Display
# ===========================================================================


class TestSessionStartMapDisplay:
    """AC-4: ImagePanel displays world map at session start."""

    def test_display_world_map_at_start(self, tmp_path):
        """ImagePanel.display_image is called with world map path at session start."""
        from sidequest.ui.image_panel import ImagePanel

        # Create a fake world map PNG
        map_path = tmp_path / "world_map.png"
        # Minimal valid PNG: magic bytes + IHDR + IEND
        png_data = (
            b"\x89PNG\r\n\x1a\n"  # PNG signature
            b"\x00\x00\x00\rIHDR"  # IHDR chunk
            b"\x00\x00\x00\x01"  # width
            b"\x00\x00\x00\x01"  # height
            b"\x08\x02"  # bit depth, color type
            b"\x00\x00\x00"  # compression, filter, interlace
            b"\x90wS\xde"  # CRC
            b"\x00\x00\x00\x0cIDATx"  # IDAT chunk
            b"\x9cc\xf8\x0f\x00\x00\x01\x01\x00\x05"
            b"\x18\xd8N"  # CRC
            b"\x00\x00\x00\x00IEND"  # IEND chunk
            b"\xaeB`\x82"  # CRC
        )
        map_path.write_bytes(png_data)

        panel = ImagePanel()
        # Force non-iTerm2 mode for test
        panel.fallback_mode = True

        panel.display_image(map_path, description="The Shattered Realm — your world awaits")

        assert panel.has_image, "Panel must have image after displaying world map"
        assert "Shattered Realm" in panel.current_description, (
            f"Description must include world name. Got: {panel.current_description!r}"
        )

    def test_session_start_description_format(self):
        """Description follows pattern: 'The {world_name} — your world awaits'."""
        from sidequest.tools.generate_maps import format_map_description

        description = format_map_description("The Shattered Realm")
        assert "Shattered Realm" in description, (
            f"Description must include world name. Got: {description!r}"
        )
        assert "your world awaits" in description.lower(), (
            f"Description must include 'your world awaits'. Got: {description!r}"
        )

    def test_missing_map_falls_back_gracefully(self):
        """When map file doesn't exist, ImagePanel shows fallback text."""
        from sidequest.ui.image_panel import ImagePanel

        panel = ImagePanel()
        panel.fallback_mode = True

        missing_path = Path("/nonexistent/world_map.png")
        panel.display_image(missing_path, description="A world unseen")

        assert not panel.has_image, "Panel should not claim to have image for missing file"
        assert panel.current_description == "A world unseen", (
            "Description should still be set for fallback display"
        )

    def test_invalid_image_falls_back(self, tmp_path):
        """When map file is not a valid image, ImagePanel falls back."""
        from sidequest.ui.image_panel import ImagePanel

        bad_file = tmp_path / "world_map.png"
        bad_file.write_text("this is not a PNG")

        panel = ImagePanel()
        panel.fallback_mode = True

        panel.display_image(bad_file, description="A corrupted world")

        assert not panel.has_image, "Invalid image should not set has_image"


class TestSessionStartMapWiring:
    """AC-4: Session start wires GenrePack.world_map_path to ImagePanel."""

    def test_display_map_on_session_load(self):
        """App session start should trigger world map display when path exists."""
        # This tests that the wiring function exists and takes correct args
        from sidequest.tools.generate_maps import display_world_map_at_start

        # Mock ImagePanel
        panel = MagicMock()
        panel.display_image = MagicMock()

        map_path = Path("/fake/maps/world_map.png")
        world_name = "The Shattered Realm"

        display_world_map_at_start(panel, map_path, world_name)

        panel.display_image.assert_called_once()
        call_args = panel.display_image.call_args
        assert call_args[0][0] == map_path, "Must pass map path"
        assert "Shattered Realm" in call_args[1].get("description", ""), (
            "Must pass description with world name"
        )

    def test_display_map_skipped_when_no_path(self):
        """When world_map_path is None, no display attempt is made."""
        from sidequest.tools.generate_maps import display_world_map_at_start

        panel = MagicMock()

        display_world_map_at_start(panel, None, "Test World")

        panel.display_image.assert_not_called()


# ===========================================================================
# Integration: Full Flow
# ===========================================================================


class TestMapGenerationIntegration:
    """Integration: cartography.yaml → prompt → cue → display chain."""

    def test_full_prompt_to_cue_pipeline(self, sample_cartography):
        """Compose prompt → build cue → verify cue is well-formed."""
        from sidequest.tools.generate_maps import compose_map_prompt, build_map_cue

        prompt = compose_map_prompt(sample_cartography)
        cue = build_map_cue(sample_cartography, pack_name="low_fantasy")

        # Prompt should be substantial (not empty)
        assert len(prompt) > 100, f"Prompt too short ({len(prompt)} chars)"

        # Cue should reference the right tier
        assert cue.tier == RenderTier.CARTOGRAPHY

        # Cue subject should be populated from the prompt/config
        assert cue.subject, "Cue subject must not be empty"

    def test_cartography_yaml_to_prompt(self):
        """Load actual low_fantasy cartography.yaml and compose prompt."""
        from sidequest.tools.generate_maps import compose_map_prompt

        config = CartographyConfig(
            world_name="The Shattered Realm",
            starting_region="heartland",
            map_style="weathered parchment map with ink borders",
            map_resolution=[1024, 1024],
            regions={
                "heartland": RegionDef(
                    name="The Heartland",
                    description="Fertile central plains",
                    adjacent=["iron_hills", "eastern_coast"],
                ),
                "iron_hills": RegionDef(
                    name="The Iron Hills",
                    description="Rugged hill country rich with ore veins",
                    adjacent=["heartland"],
                ),
                "eastern_coast": RegionDef(
                    name="The Eastern Coast",
                    description="Port towns and fishing villages",
                    adjacent=["heartland"],
                ),
            },
            routes=[
                RouteDef(
                    from_id="heartland",
                    to_id="iron_hills",
                    name="Old King's Road",
                    distance=TravelDistance.MEDIUM,
                    danger=DangerLevel.MODERATE,
                ),
                RouteDef(
                    from_id="heartland",
                    to_id="eastern_coast",
                    name="River Road",
                    distance=TravelDistance.SHORT,
                    danger=DangerLevel.SAFE,
                ),
            ],
        )

        prompt = compose_map_prompt(config)
        # All regions referenced
        assert "Heartland" in prompt
        assert "Iron Hills" in prompt
        assert "Eastern Coast" in prompt
        # Routes referenced
        assert "Old King" in prompt
        assert "River Road" in prompt
        # World name
        assert "Shattered Realm" in prompt


# ===========================================================================
# Edge Cases and Error Handling
# ===========================================================================


class TestMapGenerationEdgeCases:
    """Edge cases for map generation robustness."""

    def test_cartography_without_map_style(self):
        """When map_style is None, compose_prompt uses a sensible default."""
        from sidequest.tools.generate_maps import compose_map_prompt

        config = CartographyConfig(
            world_name="Styleless World",
            starting_region="here",
            map_style=None,
            regions={
                "here": RegionDef(name="Here", description="A place"),
            },
            routes=[],
        )

        prompt = compose_map_prompt(config)
        # Should produce a valid prompt even without explicit map_style
        assert len(prompt) > 20, "Should generate a prompt even without map_style"
        assert "Styleless World" in prompt

    def test_cartography_with_special_characters_in_names(self):
        """Region/route names with special chars don't break prompt composition."""
        from sidequest.tools.generate_maps import compose_map_prompt

        config = CartographyConfig(
            world_name="L'Ancien Monde",
            starting_region="château",
            regions={
                "château": RegionDef(
                    name="Le Château d'Or",
                    description="A golden castle with spires & towers",
                    adjacent=[],
                ),
            },
            routes=[],
        )

        prompt = compose_map_prompt(config)
        assert "Château" in prompt or "château" in prompt.lower()
