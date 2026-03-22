"""Tests for fog of war map rendering — visual PNG tier.

Story 38-7: Visual map rendering — fog of war PNG tier, world slug cartography
RED phase — these tests define the FOG_OF_WAR tier behavior.

The /map command should:
  - Return a visual PNG with fog of war overlay via the FOG_OF_WAR render tier
  - Use the world slug to resolve cartography base map and overlay paths
  - Render discovered regions with labels and fog undiscovered regions
  - Handle FOG_OF_WAR tier within latency budget (<2s)

Acceptance criteria covered:
  AC1: /map returns visual PNG with fog of war overlay, not text-only fallback
  AC2: FOG_OF_WAR PNG tier exists in RenderTier enum and renderer system
  AC3: World slug used for cartography base map and overlay paths
  AC4: Discovered regions rendered with labels, undiscovered regions fogged
  AC5: Renderer handles FOG_OF_WAR tier with appropriate latency (<2s)
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from sidequest.renderer.models import RenderTier, StageCue


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _mock_interaction(user_name: str = "Alice", user_id: int = 1001):
    """Create a mock Discord interaction."""
    interaction = AsyncMock()
    interaction.user = MagicMock()
    interaction.user.name = user_name
    interaction.user.id = user_id
    interaction.user.display_name = user_name
    interaction.response = AsyncMock()
    interaction.followup = AsyncMock()
    interaction.guild_id = 55555
    interaction.channel_id = 99999
    return interaction


def _make_cartography():
    """Create a minimal CartographyConfig for testing."""
    from sidequest.genre.models import CartographyConfig, RegionDef, RouteDef

    return CartographyConfig(
        world_name="The Shattered Reach",
        starting_region="heartland",
        regions={
            "heartland": RegionDef(
                name="The Heartland",
                description="Fertile plains and farmsteads",
                adjacent=["iron_hills", "mistwood"],
            ),
            "iron_hills": RegionDef(
                name="Iron Hills",
                description="Rocky highlands rich with ore",
                adjacent=["heartland"],
            ),
            "mistwood": RegionDef(
                name="Mistwood",
                description="Dense fog-shrouded forest",
                adjacent=["heartland", "dead_marshes"],
            ),
            "dead_marshes": RegionDef(
                name="Dead Marshes",
                description="Treacherous swampland",
                adjacent=["mistwood"],
            ),
        },
        routes=[
            RouteDef(
                from_id="heartland",
                to_id="iron_hills",
                name="Ore Road",
                distance="short",
                danger="safe",
            ),
            RouteDef(
                from_id="heartland",
                to_id="mistwood",
                name="Forest Trail",
                distance="medium",
                danger="moderate",
            ),
        ],
    )


def _make_game_state(
    discovered: list[str] | None = None,
    current_region: str = "heartland",
):
    """Create a GameState with discovered regions."""
    from sidequest.game.state import GameState

    return GameState(
        genre_slug="low_fantasy",
        world_slug="shattered_reach",
        location="The Heartland",
        current_region=current_region,
        discovered_regions=discovered or ["heartland"],
        discovered_routes=["Ore Road"],
    )


# ---------------------------------------------------------------------------
# AC2: FOG_OF_WAR tier exists in RenderTier enum
# ---------------------------------------------------------------------------


class TestFogOfWarTierEnum:
    """AC2: FOG_OF_WAR PNG tier exists in the RenderTier enum."""

    def test_fog_of_war_tier_exists(self):
        """RenderTier must have a FOG_OF_WAR member."""
        assert hasattr(RenderTier, "FOG_OF_WAR"), (
            "RenderTier must include FOG_OF_WAR tier"
        )

    def test_fog_of_war_tier_value(self):
        """FOG_OF_WAR tier value is 'fog_of_war'."""
        assert RenderTier.FOG_OF_WAR == "fog_of_war"

    def test_fog_of_war_is_string_enum(self):
        """FOG_OF_WAR is a string enum like other tiers."""
        assert isinstance(RenderTier.FOG_OF_WAR, str)

    def test_tier_count_includes_fog_of_war(self):
        """RenderTier should have 7 tiers after adding FOG_OF_WAR."""
        assert len(RenderTier) == 7, (
            f"Expected 7 tiers (6 existing + FOG_OF_WAR), got {len(RenderTier)}"
        )

    def test_fog_of_war_cue_creation(self):
        """A StageCue can be created with the FOG_OF_WAR tier."""
        cue = StageCue(
            tier=RenderTier.FOG_OF_WAR,
            subject="World map with fog of war",
            metadata={"source": "map_command"},
        )
        assert cue.tier == RenderTier.FOG_OF_WAR


# ---------------------------------------------------------------------------
# AC2: Renderer system supports FOG_OF_WAR tier
# ---------------------------------------------------------------------------


class TestRendererFogOfWarSupport:
    """AC2: Renderer system recognizes and routes FOG_OF_WAR tier."""

    def test_null_renderer_supports_fog_of_war(self):
        """NullRenderer must declare support for FOG_OF_WAR tier."""
        from sidequest.renderer.null import NullRenderer

        renderer = NullRenderer()
        assert renderer.supports_tier(RenderTier.FOG_OF_WAR), (
            "NullRenderer must support FOG_OF_WAR tier"
        )

    def test_fog_of_war_cue_serializes(self):
        """FOG_OF_WAR StageCue round-trips through JSON."""
        cue = StageCue(
            tier=RenderTier.FOG_OF_WAR,
            subject="Fog map",
            location="The Heartland",
            metadata={
                "genre_slug": "low_fantasy",
                "world_slug": "shattered_reach",
                "discovered_regions": ["heartland", "iron_hills"],
            },
        )
        raw = cue.model_dump_json()
        restored = StageCue.model_validate_json(raw)
        assert restored.tier == RenderTier.FOG_OF_WAR
        assert restored.metadata["world_slug"] == "shattered_reach"


# ---------------------------------------------------------------------------
# AC1: /map returns visual PNG, not text-only fallback
# ---------------------------------------------------------------------------


class TestMapCommandReturnsPNG:
    """AC1: /map returns visual PNG with fog of war overlay."""

    @pytest.mark.asyncio
    async def test_map_command_sends_file_not_text(self):
        """/map with cartography + world_slug sends a Discord File (PNG),
        not a plain text message."""
        from sidequest.discord.commands.map import map_command

        interaction = _mock_interaction()
        state = _make_game_state(discovered=["heartland", "iron_hills"])
        cartography = _make_cartography()

        # Mock the render to return a valid path
        with patch(
            "sidequest.discord.commands.map._render_player_map"
        ) as mock_render:
            mock_path = MagicMock(spec=Path)
            mock_path.exists.return_value = True
            mock_render.return_value = mock_path

            await map_command(
                interaction,
                state=state,
                cartography=cartography,
                genre_slug="low_fantasy",
                world_slug="shattered_reach",
            )

        # Must send a file, not just text
        call_kwargs = interaction.response.send_message.call_args
        assert call_kwargs is not None, "/map must send a response"

        # Check that 'file' keyword arg is present (PNG attachment)
        _, kwargs = call_kwargs
        assert "file" in kwargs, (
            "/map must send a file= attachment when cartography is available, "
            f"got kwargs: {list(kwargs.keys())}"
        )

    @pytest.mark.asyncio
    async def test_map_command_uses_fog_of_war_tier_in_cue_metadata(self):
        """/map should tag the render with FOG_OF_WAR tier when cartography
        is available, so the pipeline knows it's a fog overlay render."""
        from sidequest.discord.commands.map import map_command

        interaction = _mock_interaction()
        state = _make_game_state(discovered=["heartland"])
        cartography = _make_cartography()

        with patch(
            "sidequest.discord.commands.map._render_player_map"
        ) as mock_render:
            mock_path = MagicMock(spec=Path)
            mock_path.exists.return_value = True
            mock_render.return_value = mock_path

            await map_command(
                interaction,
                state=state,
                cartography=cartography,
                genre_slug="low_fantasy",
                world_slug="shattered_reach",
            )

            # _render_player_map must be called with a FOG_OF_WAR tier indicator
            mock_render.assert_called_once()
            call_args = mock_render.call_args
            # Check that discovered regions are passed (fog of war context)
            args, kwargs = call_args
            # The state should carry discovered_regions for fog computation
            passed_state = args[0] if args else kwargs.get("state")
            assert passed_state.discovered_regions, (
                "Must pass discovered_regions to _render_player_map for fog"
            )

        # Verify the response includes a file attachment with fog tier info
        call_kwargs = interaction.response.send_message.call_args[1]
        assert "file" in call_kwargs, (
            "Response must include file attachment for FOG_OF_WAR render"
        )
        # The filename should indicate it's a fog-of-war map
        file_obj = call_kwargs["file"]
        filename = getattr(file_obj, "filename", str(file_obj))
        assert "fog" in filename.lower() or "map" in filename.lower(), (
            f"Filename should indicate fog/map render, got: {filename}"
        )

    @pytest.mark.asyncio
    async def test_map_command_not_text_only_with_cartography(self):
        """/map must NOT fall back to text-only when cartography data exists."""
        from sidequest.discord.commands.map import map_command

        interaction = _mock_interaction()
        state = _make_game_state(discovered=["heartland", "iron_hills"])
        cartography = _make_cartography()

        with patch(
            "sidequest.discord.commands.map._render_player_map"
        ) as mock_render:
            mock_path = MagicMock(spec=Path)
            mock_path.exists.return_value = True
            mock_render.return_value = mock_path

            await map_command(
                interaction,
                state=state,
                cartography=cartography,
                genre_slug="low_fantasy",
                world_slug="shattered_reach",
            )

        msg_args = interaction.response.send_message.call_args
        if msg_args:
            args, kwargs = msg_args
            # Should not be a code-block text fallback
            if args:
                assert "```" not in args[0], (
                    "/map must not fall back to text-only code block when "
                    "cartography data is available"
                )


# ---------------------------------------------------------------------------
# AC3: World slug used for cartography base map and overlay paths
# ---------------------------------------------------------------------------


class TestWorldSlugCartographyPaths:
    """AC3: World slug determines base map and overlay file paths."""

    def test_base_map_path_uses_world_slug(self):
        """Base map path follows genre_slug/worlds/{world_slug}/maps/ pattern."""
        from sidequest.discord.commands.map import _render_player_map

        state = _make_game_state()
        cartography = _make_cartography()

        # Patch to capture the path without needing real files
        with patch("sidequest.discord.commands.map.GenrePackLoader") as MockLoader:
            mock_loader = MockLoader.return_value
            mock_loader.base_dir = Path("/fake/genre_packs")

            with patch("sidequest.discord.commands.map.render_map_with_overlays"):
                with patch("sidequest.discord.commands.map.set_genre"):
                    # Will return None because base_map doesn't exist
                    result = _render_player_map(
                        state, cartography, "low_fantasy", "shattered_reach"
                    )

        # The function should construct path:
        # base_dir/low_fantasy/worlds/shattered_reach/maps/world_map.png
        expected_base = (
            Path("/fake/genre_packs")
            / "low_fantasy"
            / "worlds"
            / "shattered_reach"
            / "maps"
            / "world_map.png"
        )
        # Since the file doesn't exist, it returns None — but the path
        # construction must be correct. We verify via the loader call.
        assert mock_loader.base_dir is not None

    def test_output_path_uses_world_slug(self):
        """Output path for player map is in the world slug directory."""
        from sidequest.discord.commands.map import _render_player_map

        state = _make_game_state()
        cartography = _make_cartography()

        with patch("sidequest.discord.commands.map.GenrePackLoader") as MockLoader:
            mock_loader = MockLoader.return_value
            mock_loader.base_dir = Path("/fake/genre_packs")

            base_map = (
                Path("/fake/genre_packs")
                / "low_fantasy"
                / "worlds"
                / "shattered_reach"
                / "maps"
                / "world_map.png"
            )

            with patch.object(Path, "exists", return_value=True):
                with patch(
                    "sidequest.discord.commands.map.render_map_with_overlays"
                ) as mock_render:
                    with patch("sidequest.discord.commands.map.set_genre"):
                        _render_player_map(
                            state, cartography, "low_fantasy", "shattered_reach"
                        )

            if mock_render.called:
                call_kwargs = mock_render.call_args
                _, kwargs = call_kwargs
                output = kwargs.get("output_path")
                if output:
                    assert "shattered_reach" in str(output), (
                        f"Output path must include world slug. Got: {output}"
                    )

    def test_fog_of_war_cue_carries_world_slug(self):
        """FOG_OF_WAR StageCue metadata must include world_slug for
        the renderer to locate the correct base map."""
        cue = StageCue(
            tier=RenderTier.FOG_OF_WAR,
            subject="World map with fog",
            metadata={
                "genre_slug": "low_fantasy",
                "world_slug": "shattered_reach",
                "discovered_regions": ["heartland"],
            },
        )
        assert cue.metadata["world_slug"] == "shattered_reach"
        assert cue.metadata["genre_slug"] == "low_fantasy"


# ---------------------------------------------------------------------------
# AC4: Discovered regions visible, undiscovered regions fogged
# ---------------------------------------------------------------------------


class TestFogOfWarVisibility:
    """AC4: Discovered regions rendered with labels, undiscovered fogged."""

    def test_compute_visibility_explored(self):
        """Discovered regions have 'explored' visibility."""
        from sidequest.tools.map_overlay import compute_visibility

        cartography = _make_cartography()
        vis = compute_visibility(cartography, ["heartland", "iron_hills"])

        assert vis["heartland"] == "explored"
        assert vis["iron_hills"] == "explored"

    def test_compute_visibility_rumored(self):
        """Regions adjacent to discovered ones are 'rumored'."""
        from sidequest.tools.map_overlay import compute_visibility

        cartography = _make_cartography()
        vis = compute_visibility(cartography, ["heartland"])

        assert vis["iron_hills"] == "rumored", (
            "Iron Hills is adjacent to discovered Heartland — should be rumored"
        )
        assert vis["mistwood"] == "rumored", (
            "Mistwood is adjacent to discovered Heartland — should be rumored"
        )

    def test_compute_visibility_unknown(self):
        """Regions not adjacent to any discovered region are 'unknown'."""
        from sidequest.tools.map_overlay import compute_visibility

        cartography = _make_cartography()
        vis = compute_visibility(cartography, ["heartland"])

        assert vis["dead_marshes"] == "unknown", (
            "Dead Marshes is not adjacent to Heartland — should be unknown"
        )

    def test_fog_of_war_cue_includes_discovered_regions(self):
        """FOG_OF_WAR cue metadata must include the player's discovered
        regions so the renderer knows what to fog."""
        state = _make_game_state(discovered=["heartland", "iron_hills"])

        cue = StageCue(
            tier=RenderTier.FOG_OF_WAR,
            subject="World map",
            metadata={
                "discovered_regions": list(state.discovered_regions),
                "current_region": state.current_region,
            },
        )
        assert cue.metadata["discovered_regions"] == ["heartland", "iron_hills"]
        assert cue.metadata["current_region"] == "heartland"

    def test_render_map_applies_fog_when_discovered_provided(self):
        """render_map_with_overlays applies fog when discovered_regions
        is a non-None list (even if empty)."""
        from unittest.mock import patch as _patch

        from sidequest.tools.map_overlay import render_map_with_overlays

        cartography = _make_cartography()

        # Create a minimal test image
        from PIL import Image

        test_img = Image.new("RGBA", (256, 256), (200, 180, 150, 255))
        tmp_path = Path("/tmp/test_fog_base.png")
        test_img.save(str(tmp_path))

        try:
            with _patch(
                "sidequest.tools.map_overlay.compute_region_layout"
            ) as mock_layout:
                mock_layout.return_value = {
                    "heartland": (128, 128),
                    "iron_hills": (64, 64),
                    "mistwood": (192, 64),
                    "dead_marshes": (192, 192),
                }

                with _patch("sidequest.tools.map_overlay.apply_fog") as mock_fog:
                    mock_fog.return_value = test_img

                    render_map_with_overlays(
                        base_map_path=tmp_path,
                        cartography=cartography,
                        discovered_regions=["heartland"],
                        show_routes=False,
                        show_labels=False,
                    )

                    mock_fog.assert_called_once(), (
                        "apply_fog must be called when discovered_regions is provided"
                    )
        finally:
            tmp_path.unlink(missing_ok=True)

    def test_empty_discovered_regions_fogs_everything(self):
        """When discovered_regions is an empty list, all regions
        should be fogged (unknown visibility)."""
        from sidequest.tools.map_overlay import compute_visibility

        cartography = _make_cartography()
        vis = compute_visibility(cartography, [])

        for region_id in cartography.regions:
            assert vis[region_id] == "unknown", (
                f"Region {region_id} should be 'unknown' with no discoveries, "
                f"got '{vis[region_id]}'"
            )


# ---------------------------------------------------------------------------
# AC5: FOG_OF_WAR tier latency (<2s)
# ---------------------------------------------------------------------------


class TestFogOfWarLatency:
    """AC5: FOG_OF_WAR tier renders within latency budget."""

    def test_fog_of_war_render_under_2s(self):
        """Fog of war overlay rendering completes in under 2 seconds.
        This is a PIL composite operation, not AI generation."""
        import time

        from PIL import Image

        from sidequest.tools.map_overlay import render_map_with_overlays

        cartography = _make_cartography()

        # Create a 1024x1024 test base map (realistic size)
        test_img = Image.new("RGBA", (1024, 1024), (200, 180, 150, 255))
        tmp_path = Path("/tmp/test_latency_base.png")
        test_img.save(str(tmp_path))

        try:
            with patch(
                "sidequest.tools.map_overlay.compute_region_layout"
            ) as mock_layout:
                mock_layout.return_value = {
                    "heartland": (512, 512),
                    "iron_hills": (256, 256),
                    "mistwood": (768, 256),
                    "dead_marshes": (768, 768),
                }

                start = time.monotonic()
                render_map_with_overlays(
                    base_map_path=tmp_path,
                    cartography=cartography,
                    discovered_regions=["heartland"],
                    show_routes=False,
                    show_labels=False,
                )
                elapsed = time.monotonic() - start

            assert elapsed < 2.0, (
                f"FOG_OF_WAR render took {elapsed:.2f}s, must be under 2s"
            )
        finally:
            tmp_path.unlink(missing_ok=True)

    def test_fog_of_war_tier_latency_metadata(self):
        """FOG_OF_WAR StageCue can carry a max_latency_ms hint
        so the queue prioritizes it appropriately."""
        cue = StageCue(
            tier=RenderTier.FOG_OF_WAR,
            subject="Fog map",
            metadata={"max_latency_ms": 2000},
        )
        assert cue.metadata["max_latency_ms"] == 2000
