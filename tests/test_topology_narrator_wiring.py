"""Tests for wiring topology context into narrator via GamePromptComposer.

Story 23-5: Wire topology context to narrator via GamePromptComposer
RED phase — all tests must FAIL until implementation is complete.

Acceptance criteria covered:
  AC1: GamePromptComposer has register_narrator_topology() wrapping format_topology_context()
  AC2: Narrator agent registers topology section with GamePromptComposer during init
  AC3: GamePromptComposer.get_sections() includes topology when cartography exists in game_state
  AC4: Topology context appears in composed narrator prompts (acceptance test)
  AC5: All existing tests pass with no regressions (backward compat)
"""

from __future__ import annotations

import re

import pytest

from sidequest.game.character import Character
from sidequest.game.state import GameState, TropeState, TropeStatus
from sidequest.genre.models import (
    CartographyConfig,
    DangerLevel,
    Faction,
    GenrePack,
    Lore,
    PackMeta,
    PromptExtensions,
    RegionDef,
    RouteDef,
    RulesConfig,
    TravelDistance,
)
from sidequest.prompt_composer import (
    GamePromptComposer,
    PromptSection,
    SectionCategory,
    SectionZone,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def cartography() -> CartographyConfig:
    """Cartography with three regions and two routes."""
    return CartographyConfig(
        world_name="Testworld",
        starting_region="village",
        regions={
            "village": RegionDef(
                name="Millhaven",
                description="A quiet village nestled in the hills.",
                origin="farmer",
                adjacent=["forest", "ruins"],
            ),
            "forest": RegionDef(
                name="Thornwood",
                description="A dark and tangled forest.",
                adjacent=["village"],
            ),
            "ruins": RegionDef(
                name="Old Keep",
                description="Crumbling stone walls from a forgotten age.",
                adjacent=["village"],
            ),
        },
        routes=[
            RouteDef(
                from_id="village",
                to_id="forest",
                name="The Winding Path",
                distance=TravelDistance.SHORT,
                danger=DangerLevel.SAFE,
                description="A well-worn dirt trail through low brush.",
            ),
            RouteDef(
                from_id="village",
                to_id="ruins",
                name="The Old Road",
                distance=TravelDistance.MEDIUM,
                danger=DangerLevel.DANGEROUS,
                description="An overgrown road leading to the ruins.",
            ),
        ],
    )


@pytest.fixture()
def genre_pack_with_cartography(cartography: CartographyConfig) -> GenrePack:
    return GenrePack(
        meta=PackMeta(name="test-pack", version="1.0.0", description="Test genre pack"),
        lore=Lore(
            world_name="Testworld",
            history="Ancient empires rose and fell.",
            geography="Rolling hills and dark forests.",
            factions=[
                Faction(name="The Silver Guard", description="Protectors", disposition="friendly"),
            ],
        ),
        rules=RulesConfig(),
        prompts=PromptExtensions(
            narrator="You are a gritty storyteller in a low-fantasy world.",
            combat="Combat is brutal and quick.",
        ),
        cartography=cartography,
    )


@pytest.fixture()
def genre_pack_no_cartography() -> GenrePack:
    return GenrePack(
        meta=PackMeta(name="test-pack", version="1.0.0", description="Test genre pack"),
        lore=Lore(world_name="Testworld"),
        rules=RulesConfig(),
        prompts=PromptExtensions(narrator="You are a narrator."),
    )


@pytest.fixture()
def game_state_with_region() -> GameState:
    """GameState with current_region and discovered_regions set."""
    char = Character(
        name="Thorin",
        race="Dwarf",
        char_class="Fighter",
        level=3,
        hp=25,
        max_hp=30,
        ac=16,
    )
    state = GameState(
        characters=[char],
        location="Millhaven",
        current_region="village",
        discovered_regions=["village", "forest"],
    )
    return state


@pytest.fixture()
def game_state_no_region() -> GameState:
    """GameState with no current_region — topology should be skipped."""
    return GameState(
        location="Somewhere",
    )


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def extract_sections(prompt: str) -> list[tuple[str, str, str]]:
    """Extract (name, category, content) tuples from XML section tags."""
    pattern = r'<section\s+name="([^"]+)"\s+category="([^"]+)">(.*?)</section>'
    return re.findall(pattern, prompt, re.DOTALL)


def section_names(prompt: str) -> list[str]:
    return [name for name, _, _ in extract_sections(prompt)]


def get_section_content(prompt: str, section_name: str) -> str:
    """Extract content of a specific section by name."""
    for name, _, content in extract_sections(prompt):
        if name == section_name:
            return content
    return ""


# ---------------------------------------------------------------------------
# AC1: GamePromptComposer has register_narrator_topology()
# ---------------------------------------------------------------------------


class TestRegisterNarratorTopology:
    """AC1: GamePromptComposer wraps format_topology_context in a method."""

    def test_method_exists(self, genre_pack_with_cartography: GenrePack) -> None:
        """register_narrator_topology must exist on GamePromptComposer."""
        composer = GamePromptComposer(genre_pack=genre_pack_with_cartography)
        assert hasattr(composer, "register_narrator_topology")
        assert callable(composer.register_narrator_topology)

    def test_method_returns_prompt_section(
        self,
        genre_pack_with_cartography: GenrePack,
        game_state_with_region: GameState,
    ) -> None:
        """register_narrator_topology should return a PromptSection or register one."""
        composer = GamePromptComposer(genre_pack=genre_pack_with_cartography)
        result = composer.register_narrator_topology(game_state_with_region)
        # Either returns a PromptSection or None (if it registers internally)
        if result is not None:
            assert isinstance(result, PromptSection)

    def test_topology_section_has_correct_metadata(
        self,
        genre_pack_with_cartography: GenrePack,
        game_state_with_region: GameState,
    ) -> None:
        """The topology section must be STATE category, VALLEY zone."""
        composer = GamePromptComposer(genre_pack=genre_pack_with_cartography)
        composer.register_narrator_topology(game_state_with_region)
        sections = composer.get_sections("narrator", category=SectionCategory.STATE)
        topo = [s for s in sections if s.name == "topology"]
        assert len(topo) == 1, f"Expected topology section, got: {[s.name for s in sections]}"
        assert topo[0].zone == SectionZone.VALLEY
        assert topo[0].category == SectionCategory.STATE

    def test_topology_content_includes_region(
        self,
        genre_pack_with_cartography: GenrePack,
        game_state_with_region: GameState,
    ) -> None:
        """Topology content should include the current region name."""
        composer = GamePromptComposer(genre_pack=genre_pack_with_cartography)
        composer.register_narrator_topology(game_state_with_region)
        sections = composer.get_sections("narrator", category=SectionCategory.STATE)
        topo = [s for s in sections if s.name == "topology"]
        assert len(topo) == 1
        assert "Millhaven" in topo[0].content

    def test_topology_content_includes_routes(
        self,
        genre_pack_with_cartography: GenrePack,
        game_state_with_region: GameState,
    ) -> None:
        """Topology content should include route names."""
        composer = GamePromptComposer(genre_pack=genre_pack_with_cartography)
        composer.register_narrator_topology(game_state_with_region)
        sections = composer.get_sections("narrator", category=SectionCategory.STATE)
        topo = [s for s in sections if s.name == "topology"]
        assert len(topo) == 1
        assert "The Winding Path" in topo[0].content
        assert "The Old Road" in topo[0].content


# ---------------------------------------------------------------------------
# AC3: get_sections() includes topology when cartography exists
# ---------------------------------------------------------------------------


class TestTopologyInComposedPrompt:
    """AC3: compose_system_prompt includes topology section for narrator."""

    def test_topology_section_present_in_narrator_prompt(
        self,
        genre_pack_with_cartography: GenrePack,
        game_state_with_region: GameState,
    ) -> None:
        """Narrator prompt must include a 'topology' section when cartography exists."""
        composer = GamePromptComposer(genre_pack=genre_pack_with_cartography)
        prompt = composer.compose_system_prompt("narrator", game_state_with_region)
        names = section_names(prompt)
        assert "topology" in names, f"Missing topology section. Got: {names}"

    def test_topology_section_category_is_state(
        self,
        genre_pack_with_cartography: GenrePack,
        game_state_with_region: GameState,
    ) -> None:
        """The topology section XML must have category='state'."""
        composer = GamePromptComposer(genre_pack=genre_pack_with_cartography)
        prompt = composer.compose_system_prompt("narrator", game_state_with_region)
        sections = extract_sections(prompt)
        topo = [(n, c, content) for n, c, content in sections if n == "topology"]
        assert len(topo) == 1
        assert topo[0][1] == "state"

    def test_topology_in_valley_zone(
        self,
        genre_pack_with_cartography: GenrePack,
        game_state_with_region: GameState,
    ) -> None:
        """Topology section must be in VALLEY zone (between EARLY and LATE)."""
        composer = GamePromptComposer(genre_pack=genre_pack_with_cartography)
        composer.compose_system_prompt("narrator", game_state_with_region)
        sections = composer.manifest("narrator")
        topo = [s for s in sections if s.name == "topology"]
        assert len(topo) == 1
        assert topo[0].zone == SectionZone.VALLEY

    def test_topology_ordered_after_game_state(
        self,
        genre_pack_with_cartography: GenrePack,
        game_state_with_region: GameState,
    ) -> None:
        """Topology should appear after game_state section (both VALLEY)."""
        composer = GamePromptComposer(genre_pack=genre_pack_with_cartography)
        prompt = composer.compose_system_prompt("narrator", game_state_with_region)
        names = section_names(prompt)
        assert "topology" in names
        assert "game_state" in names
        gs_idx = names.index("game_state")
        topo_idx = names.index("topology")
        assert topo_idx > gs_idx, (
            f"topology (idx={topo_idx}) should appear after game_state (idx={gs_idx})"
        )


# ---------------------------------------------------------------------------
# AC4: Topology context content in acceptance test
# ---------------------------------------------------------------------------


class TestTopologyContextContent:
    """AC4: Composed prompt contains actual topology data."""

    def test_current_region_in_prompt(
        self,
        genre_pack_with_cartography: GenrePack,
        game_state_with_region: GameState,
    ) -> None:
        """Narrator prompt should contain current region name from topology."""
        composer = GamePromptComposer(genre_pack=genre_pack_with_cartography)
        prompt = composer.compose_system_prompt("narrator", game_state_with_region)
        topo_content = get_section_content(prompt, "topology")
        assert "Millhaven" in topo_content, "Current region 'Millhaven' not in topology"

    def test_route_names_in_prompt(
        self,
        genre_pack_with_cartography: GenrePack,
        game_state_with_region: GameState,
    ) -> None:
        """Narrator prompt should contain route names."""
        composer = GamePromptComposer(genre_pack=genre_pack_with_cartography)
        prompt = composer.compose_system_prompt("narrator", game_state_with_region)
        topo_content = get_section_content(prompt, "topology")
        assert "The Winding Path" in topo_content
        assert "The Old Road" in topo_content

    def test_narrative_beats_in_prompt(
        self,
        genre_pack_with_cartography: GenrePack,
        game_state_with_region: GameState,
    ) -> None:
        """Narrator prompt should contain narrative beat guidance from routes."""
        composer = GamePromptComposer(genre_pack=genre_pack_with_cartography)
        prompt = composer.compose_system_prompt("narrator", game_state_with_region)
        topo_content = get_section_content(prompt, "topology")
        # short route → "Brief transition" narrative beat
        assert "Brief transition" in topo_content or "Single scene" in topo_content, (
            "Expected narrative beats in topology content"
        )

    def test_discovered_regions_in_prompt(
        self,
        genre_pack_with_cartography: GenrePack,
        game_state_with_region: GameState,
    ) -> None:
        """Topology should indicate which regions are discovered."""
        composer = GamePromptComposer(genre_pack=genre_pack_with_cartography)
        prompt = composer.compose_system_prompt("narrator", game_state_with_region)
        topo_content = get_section_content(prompt, "topology")
        # Thornwood (forest) is discovered
        assert "Thornwood" in topo_content
        # Old Keep (ruins) is undiscovered but adjacent
        assert "Old Keep" in topo_content

    def test_topology_context_uses_format_topology_context(
        self,
        genre_pack_with_cartography: GenrePack,
        game_state_with_region: GameState,
    ) -> None:
        """The topology section content must match format_topology_context output."""
        from sidequest.agents.narrator import format_topology_context

        composer = GamePromptComposer(genre_pack=genre_pack_with_cartography)
        prompt = composer.compose_system_prompt("narrator", game_state_with_region)
        topo_content = get_section_content(prompt, "topology")

        expected = format_topology_context(
            game_state_with_region,
            genre_pack_with_cartography.cartography,
        )
        assert expected.strip() == topo_content.strip(), (
            "Topology section should use format_topology_context() output"
        )


# ---------------------------------------------------------------------------
# AC5: Backward compatibility — no topology when no cartography
# ---------------------------------------------------------------------------


class TestBackwardCompatibility:
    """AC5: When no cartography exists, narrator prompt is unchanged."""

    def test_no_topology_without_cartography(
        self,
        genre_pack_no_cartography: GenrePack,
        game_state_with_region: GameState,
    ) -> None:
        """Without cartography in genre_pack, no topology section should appear."""
        composer = GamePromptComposer(genre_pack=genre_pack_no_cartography)
        prompt = composer.compose_system_prompt("narrator", game_state_with_region)
        names = section_names(prompt)
        assert "topology" not in names

    def test_no_topology_without_current_region(
        self,
        genre_pack_with_cartography: GenrePack,
        game_state_no_region: GameState,
    ) -> None:
        """With cartography but no current_region, topology section is omitted."""
        composer = GamePromptComposer(genre_pack=genre_pack_with_cartography)
        prompt = composer.compose_system_prompt("narrator", game_state_no_region)
        names = section_names(prompt)
        assert "topology" not in names

    def test_existing_sections_unchanged(
        self,
        genre_pack_no_cartography: GenrePack,
        game_state_with_region: GameState,
    ) -> None:
        """All pre-existing sections should still be present without cartography."""
        composer = GamePromptComposer(genre_pack=genre_pack_no_cartography)
        prompt = composer.compose_system_prompt("narrator", game_state_with_region)
        names = section_names(prompt)
        expected_core = [
            "system_preamble",
            "agency_rules",
            "role_definition",
            "genre_tone",
            "genre_rules",
            "output_format",
            "before_you_respond",
        ]
        for name in expected_core:
            assert name in names, f"Core section '{name}' missing after cartography change"

    def test_topology_only_for_narrator(
        self,
        genre_pack_with_cartography: GenrePack,
        game_state_with_region: GameState,
    ) -> None:
        """Topology section should only appear for narrator, not other agents."""
        composer = GamePromptComposer(genre_pack=genre_pack_with_cartography)
        for agent in ("combat", "npc", "world_state"):
            prompt = composer.compose_system_prompt(agent, game_state_with_region)
            names = section_names(prompt)
            assert "topology" not in names, (
                f"Topology should not appear for {agent}"
            )

    def test_no_topology_with_none_genre_pack(
        self,
        game_state_with_region: GameState,
    ) -> None:
        """With genre_pack=None, no topology section should appear."""
        composer = GamePromptComposer(genre_pack=None)
        prompt = composer.compose_system_prompt("narrator", game_state_with_region)
        names = section_names(prompt)
        assert "topology" not in names


# ---------------------------------------------------------------------------
# Edge cases
# ---------------------------------------------------------------------------


class TestTopologyEdgeCases:
    """Edge cases for topology wiring."""

    def test_topology_nonzero_tokens(
        self,
        genre_pack_with_cartography: GenrePack,
        game_state_with_region: GameState,
    ) -> None:
        """Topology section must have non-zero token count."""
        composer = GamePromptComposer(genre_pack=genre_pack_with_cartography)
        composer.compose_system_prompt("narrator", game_state_with_region)
        sections = composer.manifest("narrator")
        topo = [s for s in sections if s.name == "topology"]
        assert len(topo) == 1
        assert topo[0].tokens > 0

    def test_topology_source_tag(
        self,
        genre_pack_with_cartography: GenrePack,
        game_state_with_region: GameState,
    ) -> None:
        """Topology section should have a meaningful source tag."""
        composer = GamePromptComposer(genre_pack=genre_pack_with_cartography)
        composer.compose_system_prompt("narrator", game_state_with_region)
        sections = composer.manifest("narrator")
        topo = [s for s in sections if s.name == "topology"]
        assert len(topo) == 1
        assert topo[0].source is not None
        assert topo[0].source != ""

    def test_recompose_does_not_duplicate_topology(
        self,
        genre_pack_with_cartography: GenrePack,
        game_state_with_region: GameState,
    ) -> None:
        """Composing twice should not duplicate the topology section."""
        composer = GamePromptComposer(genre_pack=genre_pack_with_cartography)
        composer.compose_system_prompt("narrator", game_state_with_region)
        composer.compose_system_prompt("narrator", game_state_with_region)
        sections = composer.manifest("narrator")
        topo = [s for s in sections if s.name == "topology"]
        assert len(topo) == 1

    def test_region_not_in_cartography_skips_topology(
        self,
        genre_pack_with_cartography: GenrePack,
    ) -> None:
        """If current_region doesn't match any cartography region, skip topology."""
        state = GameState(
            current_region="nonexistent_region",
            discovered_regions=["nonexistent_region"],
        )
        composer = GamePromptComposer(genre_pack=genre_pack_with_cartography)
        prompt = composer.compose_system_prompt("narrator", state)
        names = section_names(prompt)
        assert "topology" not in names
