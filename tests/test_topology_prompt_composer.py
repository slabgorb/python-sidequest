"""Tests for topology context wiring in GamePromptComposer.

Story 23-5: Wire topology context to narrator via GamePromptComposer.

Acceptance criteria:
  AC1: GamePromptComposer includes a topology section when cartography data exists
  AC2: Topology section is in VALLEY zone with STATE category
  AC3: Topology section content comes from format_topology_context()
  AC4: Topology section absent when no cartography or no current_region
  AC5: Topology section only appears for narrator agent
  AC6: All existing tests pass with no regressions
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


def _sample_cartography() -> CartographyConfig:
    return CartographyConfig(
        world_name="The Shattered Realm",
        starting_region="heartland",
        regions={
            "heartland": RegionDef(
                name="The Heartland",
                description="Rolling farmland scarred by old battlefields",
                origin="origins",
                adjacent=["iron_hills"],
            ),
            "iron_hills": RegionDef(
                name="The Iron Hills",
                description="Rugged hill country rich with ore veins",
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
                description="Decayed highway with ruins.",
            ),
        ],
    )


@pytest.fixture()
def genre_pack_with_cartography() -> GenrePack:
    return GenrePack(
        meta=PackMeta(name="test-pack", version="1.0.0", description="Test"),
        lore=Lore(world_name="Testworld"),
        rules=RulesConfig(),
        prompts=PromptExtensions(narrator="Dark narrator tone."),
        cartography=_sample_cartography(),
    )


@pytest.fixture()
def genre_pack_no_cartography() -> GenrePack:
    return GenrePack(
        meta=PackMeta(name="test-pack", version="1.0.0", description="Test"),
        lore=Lore(world_name="Testworld"),
        rules=RulesConfig(),
        prompts=PromptExtensions(narrator="Dark narrator tone."),
    )


@pytest.fixture()
def game_state_with_region() -> GameState:
    gs = GameState()
    gs.current_region = "heartland"
    gs.discovered_regions = ["heartland", "iron_hills"]
    gs.discovered_routes = ["heartland:iron_hills"]
    return gs


@pytest.fixture()
def game_state_no_region() -> GameState:
    return GameState()


def _extract_sections(prompt: str) -> list[tuple[str, str, str]]:
    pattern = r'<section\s+name="([^"]+)"\s+category="([^"]+)">(.*?)</section>'
    return re.findall(pattern, prompt, re.DOTALL)


def _section_names(prompt: str) -> list[str]:
    return [name for name, _, _ in _extract_sections(prompt)]


# ---------------------------------------------------------------------------
# AC1: Topology section present when cartography exists
# ---------------------------------------------------------------------------


class TestTopologySectionPresent:
    """Topology section appears in narrator prompt when cartography + current_region exist."""

    def test_topology_section_in_narrator_prompt(
        self,
        genre_pack_with_cartography: GenrePack,
        game_state_with_region: GameState,
    ) -> None:
        composer = GamePromptComposer(genre_pack=genre_pack_with_cartography)
        prompt = composer.compose_system_prompt("narrator", game_state_with_region)
        names = _section_names(prompt)
        assert "topology" in names, f"Missing topology section. Sections: {names}"

    def test_topology_content_has_topology_context_header(
        self,
        genre_pack_with_cartography: GenrePack,
        game_state_with_region: GameState,
    ) -> None:
        composer = GamePromptComposer(genre_pack=genre_pack_with_cartography)
        prompt = composer.compose_system_prompt("narrator", game_state_with_region)
        assert "[TOPOLOGY CONTEXT]" in prompt

    def test_topology_content_includes_current_region(
        self,
        genre_pack_with_cartography: GenrePack,
        game_state_with_region: GameState,
    ) -> None:
        composer = GamePromptComposer(genre_pack=genre_pack_with_cartography)
        prompt = composer.compose_system_prompt("narrator", game_state_with_region)
        assert "The Heartland" in prompt


# ---------------------------------------------------------------------------
# AC2: Topology section in VALLEY zone with STATE category
# ---------------------------------------------------------------------------


class TestTopologyZoneAndCategory:
    """Topology section has correct zone and category."""

    def test_topology_in_valley_zone(
        self,
        genre_pack_with_cartography: GenrePack,
        game_state_with_region: GameState,
    ) -> None:
        composer = GamePromptComposer(genre_pack=genre_pack_with_cartography)
        composer.compose_system_prompt("narrator", game_state_with_region)
        sections = composer.manifest("narrator")
        topo = [s for s in sections if s.name == "topology"]
        assert len(topo) == 1
        assert topo[0].zone == SectionZone.VALLEY

    def test_topology_has_state_category(
        self,
        genre_pack_with_cartography: GenrePack,
        game_state_with_region: GameState,
    ) -> None:
        composer = GamePromptComposer(genre_pack=genre_pack_with_cartography)
        composer.compose_system_prompt("narrator", game_state_with_region)
        sections = composer.manifest("narrator")
        topo = [s for s in sections if s.name == "topology"]
        assert len(topo) == 1
        assert topo[0].category == SectionCategory.STATE

    def test_topology_appears_in_valley_zone_order(
        self,
        genre_pack_with_cartography: GenrePack,
        game_state_with_region: GameState,
    ) -> None:
        """Topology section is placed among other VALLEY sections, after game_state."""
        composer = GamePromptComposer(genre_pack=genre_pack_with_cartography)
        prompt = composer.compose_system_prompt("narrator", game_state_with_region)
        names = _section_names(prompt)
        assert "topology" in names
        topo_idx = names.index("topology")
        gs_idx = names.index("game_state")
        # game_state moved to LATE zone; topology stays in VALLEY (before game_state)
        assert topo_idx < gs_idx, "topology (valley) should come before game_state (late)"


# ---------------------------------------------------------------------------
# AC3: Content sourced from format_topology_context
# ---------------------------------------------------------------------------


class TestTopologyContentSourcing:
    """Topology content sourced from narrator.format_topology_context."""

    def test_content_matches_format_topology_context(
        self,
        genre_pack_with_cartography: GenrePack,
        game_state_with_region: GameState,
    ) -> None:
        from sidequest.agents.narrator import format_topology_context

        composer = GamePromptComposer(genre_pack=genre_pack_with_cartography)
        prompt = composer.compose_system_prompt("narrator", game_state_with_region)

        expected = format_topology_context(
            game_state_with_region,
            genre_pack_with_cartography.cartography,
        )
        # The topology section content should contain the format_topology_context output
        sections = _extract_sections(prompt)
        topo = [content for name, _, content in sections if name == "topology"]
        assert len(topo) == 1
        assert expected in topo[0]


# ---------------------------------------------------------------------------
# AC4: Topology absent when no cartography or no current_region
# ---------------------------------------------------------------------------


class TestTopologyAbsentWhenNoData:
    """Topology section absent when data is missing."""

    def test_no_topology_without_cartography(
        self,
        genre_pack_no_cartography: GenrePack,
        game_state_with_region: GameState,
    ) -> None:
        composer = GamePromptComposer(genre_pack=genre_pack_no_cartography)
        prompt = composer.compose_system_prompt("narrator", game_state_with_region)
        names = _section_names(prompt)
        assert "topology" not in names

    def test_no_topology_without_current_region(
        self,
        genre_pack_with_cartography: GenrePack,
        game_state_no_region: GameState,
    ) -> None:
        composer = GamePromptComposer(genre_pack=genre_pack_with_cartography)
        prompt = composer.compose_system_prompt("narrator", game_state_no_region)
        names = _section_names(prompt)
        assert "topology" not in names

    def test_no_topology_with_none_genre_pack(
        self,
        game_state_with_region: GameState,
    ) -> None:
        composer = GamePromptComposer(genre_pack=None)
        prompt = composer.compose_system_prompt("narrator", game_state_with_region)
        names = _section_names(prompt)
        assert "topology" not in names


# ---------------------------------------------------------------------------
# AC5: Topology only for narrator agent
# ---------------------------------------------------------------------------


class TestTopologyNarratorOnly:
    """Topology section only appears for narrator, not other agents."""

    def test_no_topology_for_combat(
        self,
        genre_pack_with_cartography: GenrePack,
        game_state_with_region: GameState,
    ) -> None:
        composer = GamePromptComposer(genre_pack=genre_pack_with_cartography)
        prompt = composer.compose_system_prompt("combat", game_state_with_region)
        names = _section_names(prompt)
        assert "topology" not in names

    def test_no_topology_for_npc(
        self,
        genre_pack_with_cartography: GenrePack,
        game_state_with_region: GameState,
    ) -> None:
        composer = GamePromptComposer(genre_pack=genre_pack_with_cartography)
        prompt = composer.compose_system_prompt("npc", game_state_with_region)
        names = _section_names(prompt)
        assert "topology" not in names

    def test_no_topology_for_world_state(
        self,
        genre_pack_with_cartography: GenrePack,
        game_state_with_region: GameState,
    ) -> None:
        composer = GamePromptComposer(genre_pack=genre_pack_with_cartography)
        prompt = composer.compose_system_prompt("world_state", game_state_with_region)
        names = _section_names(prompt)
        assert "topology" not in names


# ---------------------------------------------------------------------------
# AC6: No regressions — existing section counts still hold
# ---------------------------------------------------------------------------


class TestNoRegressions:
    """Adding topology doesn't break existing section structure."""

    def test_narrator_still_has_all_base_sections(
        self,
        genre_pack_with_cartography: GenrePack,
        game_state_with_region: GameState,
    ) -> None:
        composer = GamePromptComposer(genre_pack=genre_pack_with_cartography)
        prompt = composer.compose_system_prompt("narrator", game_state_with_region)
        names = _section_names(prompt)
        expected_base = [
            "system_preamble",
            "agency_rules",
            "role_definition",
            "genre_tone",
            "lore",
            "geography",
            "other_characters",
            "game_state",
            "active_character",
            "output_format",
            "before_you_respond",
        ]
        for section_name in expected_base:
            assert section_name in names, f"Missing base section: {section_name}"

    def test_section_count_increased_by_one(
        self,
        genre_pack_with_cartography: GenrePack,
        game_state_with_region: GameState,
    ) -> None:
        """Narrator with topology should have 15+ sections (14 base + topology)."""
        composer = GamePromptComposer(genre_pack=genre_pack_with_cartography)
        prompt = composer.compose_system_prompt("narrator", game_state_with_region)
        names = _section_names(prompt)
        assert len(names) >= 15, f"Expected 15+ sections, got {len(names)}: {names}"
