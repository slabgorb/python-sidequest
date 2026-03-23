"""Tests for GamePromptComposer — system prompt assembly with attention-zone ordering.

Story 27-2: GamePromptComposer core and system prompt assembly
RED phase — all tests must FAIL until implementation is complete.

Acceptance criteria covered:
  AC1: GamePromptComposer class exists with compose_system_prompt, manifest, heatmap, compose_turn_message
  AC2: compose_system_prompt assembles 15+ sections in correct zone order
  AC3: Sections map to correct zones (PRIMACY/EARLY/VALLEY/LATE/RECENCY)
  AC4: Content sourcing from specified locations
  AC5: Section registry (manifest) works after compose
  AC6: XML envelope wrapping
  AC7: Per-agent variations (narrator, combat, npc, world_state)
  AC8: Genre rule extraction excludes agency/self-check
  AC9: Stub methods return empty strings
"""

from __future__ import annotations

import re

import pytest

from sidequest.game.character import Character
from sidequest.game.state import GameState, TropeState, TropeStatus
from sidequest.genre.models import (
    Faction,
    GenrePack,
    Lore,
    PackMeta,
    PromptExtensions,
    RulesConfig,
    RuleTierConfig,
    RuleDefinition,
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
def minimal_lore() -> Lore:
    return Lore(
        world_name="Testworld",
        history="Ancient empires rose and fell.",
        geography="Rolling hills and dark forests.",
        factions=[
            Faction(name="The Silver Guard", description="Protectors of the realm", disposition="friendly"),
            Faction(name="The Shadow Court", description="Schemers in the dark", disposition="hostile"),
        ],
    )


@pytest.fixture()
def genre_pack(minimal_lore: Lore) -> GenrePack:
    return GenrePack(
        meta=PackMeta(name="test-pack", version="1.0.0", description="Test genre pack"),
        lore=minimal_lore,
        rules=RulesConfig(),
        prompts=PromptExtensions(
            narrator="You are a gritty storyteller in a low-fantasy world.",
            combat="Combat is brutal and quick. Describe the violence.",
            npc="NPCs are suspicious of strangers and guard their secrets.",
            world_state="Track all changes with precision.",
            rule_tiers={
                "narrator": RuleTierConfig(
                    firm=[RuleDefinition(name="genre-truth", text="Override: low-fantasy means mud and blood.")],
                ),
            },
        ),
    )


@pytest.fixture()
def game_state() -> GameState:
    char = Character(
        name="Thorin",
        race="Dwarf",
        char_class="Fighter",
        level=3,
        hp=25,
        max_hp=30,
        ac=16,
        description="A stout dwarf with a braided beard.",
        personality="Gruff but loyal.",
        backstory="Former miner turned adventurer.",
    )
    state = GameState(
        characters=[char],
        location="The Rusty Tankard",
        time_of_day="dusk",
        quest_log={"find_the_key": "in progress"},
        atmosphere="Dim lamplight flickers.",
    )
    state.active_tropes = [
        TropeState(
            trope_definition_id="reluctant-hero",
            status=TropeStatus.ACTIVE,
        ),
    ]
    return state


@pytest.fixture()
def empty_game_state() -> GameState:
    return GameState()


@pytest.fixture()
def composer(genre_pack: GenrePack) -> GamePromptComposer:
    return GamePromptComposer(genre_pack=genre_pack)


@pytest.fixture()
def composer_no_genre() -> GamePromptComposer:
    return GamePromptComposer(genre_pack=None)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def extract_sections(prompt: str) -> list[tuple[str, str, str]]:
    """Extract (name, category, content) tuples from XML section tags."""
    pattern = r'<section\s+name="([^"]+)"\s+category="([^"]+)">(.*?)</section>'
    return re.findall(pattern, prompt, re.DOTALL)


def section_names(prompt: str) -> list[str]:
    """Extract ordered list of section names from prompt."""
    return [name for name, _, _ in extract_sections(prompt)]


# ---------------------------------------------------------------------------
# AC1: GamePromptComposer class exists with required API
# ---------------------------------------------------------------------------


class TestGamePromptComposerAPI:
    """AC1: GamePromptComposer has the required constructor and methods."""

    def test_constructor_accepts_genre_pack(self, genre_pack: GenrePack) -> None:
        composer = GamePromptComposer(genre_pack=genre_pack)
        assert composer is not None

    def test_constructor_accepts_none(self) -> None:
        composer = GamePromptComposer(genre_pack=None)
        assert composer is not None

    def test_compose_system_prompt_exists(self, composer: GamePromptComposer, game_state: GameState) -> None:
        result = composer.compose_system_prompt("narrator", game_state)
        assert isinstance(result, str)
        assert len(result) > 0

    def test_manifest_returns_list(self, composer: GamePromptComposer, game_state: GameState) -> None:
        composer.compose_system_prompt("narrator", game_state)
        sections = composer.manifest("narrator")
        assert isinstance(sections, list)
        assert all(isinstance(s, PromptSection) for s in sections)

    def test_heatmap_stub_returns_empty_string(self, composer: GamePromptComposer) -> None:
        result = composer.heatmap("narrator")
        assert result == ""

    def test_compose_turn_message_stub_returns_empty_string(self, composer: GamePromptComposer) -> None:
        result = composer.compose_turn_message()
        assert result == ""


# ---------------------------------------------------------------------------
# AC2: compose_system_prompt assembles 15+ sections in correct order
# ---------------------------------------------------------------------------


class TestSectionAssembly:
    """AC2: compose_system_prompt produces all sections in zone order."""

    def test_narrator_has_all_expected_sections(self, composer: GamePromptComposer, game_state: GameState) -> None:
        prompt = composer.compose_system_prompt("narrator", game_state)
        names = section_names(prompt)
        expected = [
            "system_preamble",
            "agency_rules",
            "role_definition",
            "soul_principles",
            "genre_tone",
            "genre_rules",
            "narrative_guidelines",
            "lore",
            "geography",
            "active_tropes",
            "other_characters",
            "game_state",
            "active_character",
            "output_format",
            "before_you_respond",
        ]
        for section_name in expected:
            assert section_name in names, f"Missing section: {section_name}"

    def test_narrator_section_count(self, composer: GamePromptComposer, game_state: GameState) -> None:
        prompt = composer.compose_system_prompt("narrator", game_state)
        names = section_names(prompt)
        assert len(names) >= 14, f"Expected 14+ sections, got {len(names)}: {names}"

    def test_sections_appear_in_zone_order(self, composer: GamePromptComposer, game_state: GameState) -> None:
        """Sections must appear in PRIMACY → EARLY → VALLEY → LATE → RECENCY order."""
        prompt = composer.compose_system_prompt("narrator", game_state)
        names = section_names(prompt)

        # Define which zone each section belongs to
        zone_map = {
            "system_preamble": 0,    # PRIMACY
            "agency_rules": 0,       # PRIMACY
            "role_definition": 0,    # PRIMACY
            "soul_principles": 1,    # EARLY
            "genre_tone": 1,         # EARLY
            "genre_rules": 1,        # EARLY
            "narrative_guidelines": 1,  # EARLY
            "lore": 2,              # VALLEY
            "geography": 2,         # VALLEY
            "factions": 2,          # VALLEY
            "active_tropes": 2,     # VALLEY
            "game_state": 2,        # VALLEY
            "character_context": 2,  # VALLEY
            "output_format": 3,     # LATE
            "before_you_respond": 4,  # RECENCY
        }

        # Verify monotonically non-decreasing zone order
        prev_zone = -1
        for name in names:
            zone = zone_map.get(name)
            if zone is not None:
                assert zone >= prev_zone, (
                    f"Section '{name}' (zone {zone}) appears after zone {prev_zone} — wrong order"
                )
                prev_zone = zone


# ---------------------------------------------------------------------------
# AC3: Sections map to correct zones
# ---------------------------------------------------------------------------


class TestZoneMapping:
    """AC3: Each section is tagged with the correct zone."""

    def test_primacy_sections(self, composer: GamePromptComposer, game_state: GameState) -> None:
        composer.compose_system_prompt("narrator", game_state)
        sections = composer.manifest("narrator")
        primacy = [s for s in sections if s.zone == SectionZone.PRIMACY]
        primacy_names = {s.name for s in primacy}
        assert "system_preamble" in primacy_names
        assert "agency_rules" in primacy_names
        assert "role_definition" in primacy_names

    def test_early_sections(self, composer: GamePromptComposer, game_state: GameState) -> None:
        composer.compose_system_prompt("narrator", game_state)
        sections = composer.manifest("narrator")
        early = [s for s in sections if s.zone == SectionZone.EARLY]
        early_names = {s.name for s in early}
        assert "soul_principles" in early_names
        assert "genre_tone" in early_names
        assert "genre_rules" in early_names
        assert "narrative_guidelines" in early_names

    def test_valley_sections(self, composer: GamePromptComposer, game_state: GameState) -> None:
        composer.compose_system_prompt("narrator", game_state)
        sections = composer.manifest("narrator")
        valley = [s for s in sections if s.zone == SectionZone.VALLEY]
        valley_names = {s.name for s in valley}
        assert "lore" in valley_names
        assert "geography" in valley_names
        assert "active_tropes" in valley_names
        assert "other_characters" in valley_names

    def test_late_sections(self, composer: GamePromptComposer, game_state: GameState) -> None:
        composer.compose_system_prompt("narrator", game_state)
        sections = composer.manifest("narrator")
        late = [s for s in sections if s.zone == SectionZone.LATE]
        late_names = {s.name for s in late}
        assert "output_format" in late_names
        assert "game_state" in late_names
        assert "active_character" in late_names

    def test_recency_sections(self, composer: GamePromptComposer, game_state: GameState) -> None:
        composer.compose_system_prompt("narrator", game_state)
        sections = composer.manifest("narrator")
        recency = [s for s in sections if s.zone == SectionZone.RECENCY]
        recency_names = {s.name for s in recency}
        assert "before_you_respond" in recency_names


# ---------------------------------------------------------------------------
# AC4: Content sourcing
# ---------------------------------------------------------------------------


class TestContentSourcing:
    """AC4: Sections source content from the correct locations."""

    def test_agency_rules_from_base_critical(self, composer: GamePromptComposer, game_state: GameState) -> None:
        """agency_rules must contain the canonical rules from _BASE_CRITICAL."""
        prompt = composer.compose_system_prompt("narrator", game_state)
        # The agency rule about never writing the player character
        assert "NEVER write the player character acting, speaking, thinking, or feeling" in prompt

    def test_genre_tone_from_prompt_extensions(self, composer: GamePromptComposer, game_state: GameState) -> None:
        """genre_tone must come from genre_pack.prompts.{agent}."""
        prompt = composer.compose_system_prompt("narrator", game_state)
        assert "gritty storyteller" in prompt

    def test_before_you_respond_from_prompt_composer(self, composer: GamePromptComposer, game_state: GameState) -> None:
        """before_you_respond must include THE TEST and WRONG/RIGHT examples."""
        prompt = composer.compose_system_prompt("narrator", game_state)
        assert "THE TEST:" in prompt
        assert "WRONG:" in prompt
        assert "RIGHT:" in prompt

    def test_lore_from_genre_pack(self, composer: GamePromptComposer, game_state: GameState) -> None:
        """lore section must include world_name from genre pack."""
        prompt = composer.compose_system_prompt("narrator", game_state)
        assert "Testworld" in prompt

    def test_geography_from_genre_pack(self, composer: GamePromptComposer, game_state: GameState) -> None:
        """geography section must include geography from genre pack."""
        prompt = composer.compose_system_prompt("narrator", game_state)
        assert "Rolling hills and dark forests" in prompt

    def test_character_context_from_game_state(self, composer: GamePromptComposer, game_state: GameState) -> None:
        """character_context must include character names from game state."""
        prompt = composer.compose_system_prompt("narrator", game_state)
        assert "Thorin" in prompt

    def test_game_state_location(self, composer: GamePromptComposer, game_state: GameState) -> None:
        """game_state section must include current location."""
        prompt = composer.compose_system_prompt("narrator", game_state)
        assert "The Rusty Tankard" in prompt

    def test_active_tropes_from_game_state(self, composer: GamePromptComposer, game_state: GameState) -> None:
        """active_tropes section must include trope data from game state."""
        prompt = composer.compose_system_prompt("narrator", game_state)
        assert "reluctant-hero" in prompt

    def test_system_preamble_from_agent_module(self, composer: GamePromptComposer, game_state: GameState) -> None:
        """system_preamble must source from the agent's system prompt constant."""
        prompt = composer.compose_system_prompt("narrator", game_state)
        assert "NARRATOR" in prompt


# ---------------------------------------------------------------------------
# AC5: Section registry (manifest) works
# ---------------------------------------------------------------------------


class TestManifest:
    """AC5: manifest() returns PromptSection objects with correct metadata."""

    def test_manifest_populated_after_compose(self, composer: GamePromptComposer, game_state: GameState) -> None:
        composer.compose_system_prompt("narrator", game_state)
        sections = composer.manifest("narrator")
        assert len(sections) >= 14

    def test_manifest_sections_have_names(self, composer: GamePromptComposer, game_state: GameState) -> None:
        composer.compose_system_prompt("narrator", game_state)
        sections = composer.manifest("narrator")
        for section in sections:
            assert section.name, f"Section missing name: {section}"

    def test_manifest_sections_have_categories(self, composer: GamePromptComposer, game_state: GameState) -> None:
        composer.compose_system_prompt("narrator", game_state)
        sections = composer.manifest("narrator")
        for section in sections:
            assert isinstance(section.category, SectionCategory), f"Bad category on {section.name}"

    def test_manifest_sections_have_zones(self, composer: GamePromptComposer, game_state: GameState) -> None:
        composer.compose_system_prompt("narrator", game_state)
        sections = composer.manifest("narrator")
        for section in sections:
            assert isinstance(section.zone, SectionZone), f"Bad zone on {section.name}"

    def test_manifest_sections_have_nonzero_tokens(self, composer: GamePromptComposer, game_state: GameState) -> None:
        """Sections with actual content must have non-zero token counts."""
        composer.compose_system_prompt("narrator", game_state)
        sections = composer.manifest("narrator")
        # soul_principles is a placeholder (empty); other_characters is empty with 1 char
        content_sections = [s for s in sections if s.name not in ("soul_principles", "other_characters")]
        for section in content_sections:
            assert section.tokens > 0, f"Section '{section.name}' has zero tokens"

    def test_manifest_empty_before_compose(self, composer: GamePromptComposer) -> None:
        sections = composer.manifest("narrator")
        assert sections == []

    def test_manifest_different_agents_independent(
        self, composer: GamePromptComposer, game_state: GameState
    ) -> None:
        composer.compose_system_prompt("narrator", game_state)
        composer.compose_system_prompt("combat", game_state)
        narrator_sections = composer.manifest("narrator")
        combat_sections = composer.manifest("combat")
        narrator_names = {s.name for s in narrator_sections}
        combat_names = {s.name for s in combat_sections}
        # Both should have sections but they may differ
        assert len(narrator_sections) > 0
        assert len(combat_sections) > 0
        # Narrator has narrative_guidelines, combat doesn't
        assert "narrative_guidelines" in narrator_names
        assert "narrative_guidelines" not in combat_names


# ---------------------------------------------------------------------------
# AC6: XML envelope wrapping
# ---------------------------------------------------------------------------


class TestXMLEnvelope:
    """AC6: Each section is wrapped in named XML tags."""

    def test_sections_wrapped_in_xml(self, composer: GamePromptComposer, game_state: GameState) -> None:
        prompt = composer.compose_system_prompt("narrator", game_state)
        sections = extract_sections(prompt)
        assert len(sections) >= 14, f"Expected 14+ XML sections, found {len(sections)}"

    def test_xml_tags_have_name_attribute(self, composer: GamePromptComposer, game_state: GameState) -> None:
        prompt = composer.compose_system_prompt("narrator", game_state)
        sections = extract_sections(prompt)
        for name, category, _ in sections:
            assert name, "Section name attribute is empty"
            assert category, "Section category attribute is empty"

    def test_xml_tags_have_valid_categories(self, composer: GamePromptComposer, game_state: GameState) -> None:
        prompt = composer.compose_system_prompt("narrator", game_state)
        sections = extract_sections(prompt)
        valid_categories = {c.value for c in SectionCategory}
        for name, category, _ in sections:
            assert category in valid_categories, (
                f"Section '{name}' has invalid category '{category}'. Valid: {valid_categories}"
            )

    def test_xml_content_not_empty_for_sourced_sections(
        self, composer: GamePromptComposer, game_state: GameState
    ) -> None:
        prompt = composer.compose_system_prompt("narrator", game_state)
        sections = extract_sections(prompt)
        # soul_principles is a placeholder; other_characters empty with 1 char
        skip_empty = {"soul_principles", "other_characters"}
        for name, _, content in sections:
            if name not in skip_empty:
                assert content.strip(), f"Section '{name}' has empty content"


# ---------------------------------------------------------------------------
# AC7: Per-agent variations
# ---------------------------------------------------------------------------


class TestPerAgentVariations:
    """AC7: Different agents produce different section assemblies."""

    def test_narrator_includes_narrative_guidelines(
        self, composer: GamePromptComposer, game_state: GameState
    ) -> None:
        prompt = composer.compose_system_prompt("narrator", game_state)
        assert "narrative_guidelines" in section_names(prompt)

    def test_narrator_excludes_factions(self, composer: GamePromptComposer, game_state: GameState) -> None:
        """Narrator should NOT include factions — that's NPC-only."""
        prompt = composer.compose_system_prompt("narrator", game_state)
        assert "factions" not in section_names(prompt)

    def test_combat_excludes_factions(self, composer: GamePromptComposer, game_state: GameState) -> None:
        prompt = composer.compose_system_prompt("combat", game_state)
        assert "factions" not in section_names(prompt)

    def test_npc_includes_factions(self, composer: GamePromptComposer, game_state: GameState) -> None:
        prompt = composer.compose_system_prompt("npc", game_state)
        names = section_names(prompt)
        assert "factions" in names

    def test_npc_factions_content(self, composer: GamePromptComposer, game_state: GameState) -> None:
        prompt = composer.compose_system_prompt("npc", game_state)
        assert "The Silver Guard" in prompt
        assert "The Shadow Court" in prompt

    def test_combat_has_combat_specific_preamble(
        self, composer: GamePromptComposer, game_state: GameState
    ) -> None:
        prompt = composer.compose_system_prompt("combat", game_state)
        assert "COMBAT" in prompt

    def test_world_state_has_json_focus(self, composer: GamePromptComposer, game_state: GameState) -> None:
        prompt = composer.compose_system_prompt("world_state", game_state)
        assert "WORLD STATE" in prompt

    def test_npc_has_npc_preamble(self, composer: GamePromptComposer, game_state: GameState) -> None:
        prompt = composer.compose_system_prompt("npc", game_state)
        assert "NPC" in prompt

    def test_all_agents_have_agency_rules(self, composer: GamePromptComposer, game_state: GameState) -> None:
        """All agents must include the canonical agency rules."""
        for agent in ("narrator", "combat", "npc", "world_state"):
            prompt = composer.compose_system_prompt(agent, game_state)
            assert "NEVER write the player character" in prompt, f"{agent} missing agency rules"

    def test_all_agents_have_before_you_respond(
        self, composer: GamePromptComposer, game_state: GameState
    ) -> None:
        for agent in ("narrator", "combat", "npc", "world_state"):
            prompt = composer.compose_system_prompt(agent, game_state)
            assert "before_you_respond" in section_names(prompt), f"{agent} missing before_you_respond"

    def test_genre_tone_varies_per_agent(self, composer: GamePromptComposer, game_state: GameState) -> None:
        narrator_prompt = composer.compose_system_prompt("narrator", game_state)
        combat_prompt = composer.compose_system_prompt("combat", game_state)
        # Narrator tone says "gritty storyteller", combat says "brutal"
        assert "gritty storyteller" in narrator_prompt
        assert "brutal" in combat_prompt


# ---------------------------------------------------------------------------
# AC8: Genre rule extraction excludes agency/self-check
# ---------------------------------------------------------------------------


class TestGenreRuleExtraction:
    """AC8: genre_rules section does not duplicate agency or self-check rules."""

    def test_genre_rules_excludes_agency(self, game_state: GameState) -> None:
        """Genre rules with agency-related names should not appear in genre_rules section."""
        pack = GenrePack(
            meta=PackMeta(name="test", version="1.0.0", description="test"),
            lore=Lore(world_name="Test"),
            rules=RulesConfig(),
            prompts=PromptExtensions(
                narrator="Narrator tone text.",
                rule_tiers={
                    "narrator": RuleTierConfig(
                        critical=[
                            RuleDefinition(name="agency", text="Duplicate agency rule — should be excluded from genre_rules."),
                        ],
                    ),
                },
            ),
        )
        composer = GamePromptComposer(genre_pack=pack)
        prompt = composer.compose_system_prompt("narrator", game_state)
        sections = extract_sections(prompt)
        genre_rules_content = ""
        for name, _, content in sections:
            if name == "genre_rules":
                genre_rules_content = content
                break
        # The agency rule text should NOT appear in genre_rules (it's in agency_rules)
        assert "Duplicate agency rule" not in genre_rules_content


# ---------------------------------------------------------------------------
# Null/empty state handling
# ---------------------------------------------------------------------------


class TestNullGenrePack:
    """Null genre pack still assembles a valid prompt."""

    def test_compose_without_genre_pack(self, composer_no_genre: GamePromptComposer, game_state: GameState) -> None:
        prompt = composer_no_genre.compose_system_prompt("narrator", game_state)
        assert isinstance(prompt, str)
        assert len(prompt) > 0

    def test_genre_sections_empty_without_pack(
        self, composer_no_genre: GamePromptComposer, game_state: GameState
    ) -> None:
        prompt = composer_no_genre.compose_system_prompt("narrator", game_state)
        sections = extract_sections(prompt)
        genre_tone = [c for n, _, c in sections if n == "genre_tone"]
        # Genre tone should exist but have empty content
        assert len(genre_tone) == 1
        assert genre_tone[0].strip() == ""

    def test_lore_empty_without_pack(self, composer_no_genre: GamePromptComposer, game_state: GameState) -> None:
        prompt = composer_no_genre.compose_system_prompt("narrator", game_state)
        sections = extract_sections(prompt)
        lore = [c for n, _, c in sections if n == "lore"]
        assert len(lore) == 1
        assert lore[0].strip() == ""

    def test_still_has_agency_rules(self, composer_no_genre: GamePromptComposer, game_state: GameState) -> None:
        prompt = composer_no_genre.compose_system_prompt("narrator", game_state)
        assert "NEVER write the player character" in prompt

    def test_still_has_before_you_respond(
        self, composer_no_genre: GamePromptComposer, game_state: GameState
    ) -> None:
        prompt = composer_no_genre.compose_system_prompt("narrator", game_state)
        assert "before_you_respond" in section_names(prompt)


class TestEmptyGameState:
    """Empty game state (no characters, no tropes) still assembles cleanly."""

    def test_compose_with_empty_state(self, composer: GamePromptComposer, empty_game_state: GameState) -> None:
        prompt = composer.compose_system_prompt("narrator", empty_game_state)
        assert isinstance(prompt, str)
        assert len(prompt) > 0

    def test_character_context_empty(self, composer: GamePromptComposer, empty_game_state: GameState) -> None:
        prompt = composer.compose_system_prompt("narrator", empty_game_state)
        sections = extract_sections(prompt)
        active_ctx = [c for n, _, c in sections if n == "active_character"]
        assert len(active_ctx) == 1
        assert active_ctx[0].strip() == ""

    def test_active_tropes_empty(self, composer: GamePromptComposer, empty_game_state: GameState) -> None:
        prompt = composer.compose_system_prompt("narrator", empty_game_state)
        sections = extract_sections(prompt)
        tropes = [c for n, _, c in sections if n == "active_tropes"]
        assert len(tropes) == 1
        assert tropes[0].strip() == ""

    def test_still_has_full_section_structure(
        self, composer: GamePromptComposer, empty_game_state: GameState
    ) -> None:
        """Even with empty state, all section slots should be present."""
        prompt = composer.compose_system_prompt("narrator", empty_game_state)
        names = section_names(prompt)
        assert "system_preamble" in names
        assert "agency_rules" in names
        assert "before_you_respond" in names


# ---------------------------------------------------------------------------
# Stub methods
# ---------------------------------------------------------------------------


class TestStubMethods:
    """AC9: Stub methods exist and return empty strings."""

    def test_heatmap_returns_empty(self, composer: GamePromptComposer) -> None:
        assert composer.heatmap("narrator") == ""

    def test_heatmap_accepts_agent_name(self, composer: GamePromptComposer) -> None:
        # Should not raise
        for agent in ("narrator", "combat", "npc", "world_state"):
            result = composer.heatmap(agent)
            assert isinstance(result, str)

    def test_compose_turn_message_returns_empty(self, composer: GamePromptComposer) -> None:
        assert composer.compose_turn_message() == ""


# ---------------------------------------------------------------------------
# Edge cases
# ---------------------------------------------------------------------------


class TestEdgeCases:
    """Edge cases for robustness."""

    def test_invalid_agent_raises(self, composer: GamePromptComposer, game_state: GameState) -> None:
        with pytest.raises((ValueError, KeyError)):
            composer.compose_system_prompt("invalid_agent", game_state)

    def test_recompose_clears_previous_registry(
        self, composer: GamePromptComposer, game_state: GameState
    ) -> None:
        """Calling compose again should replace the previous registry, not append."""
        composer.compose_system_prompt("narrator", game_state)
        first_count = len(composer.manifest("narrator"))
        composer.compose_system_prompt("narrator", game_state)
        second_count = len(composer.manifest("narrator"))
        assert first_count == second_count

    def test_soul_principles_placeholder(self, composer: GamePromptComposer, game_state: GameState) -> None:
        """soul_principles should exist as a section with empty content (27-3 implements parser)."""
        prompt = composer.compose_system_prompt("narrator", game_state)
        sections = extract_sections(prompt)
        soul = [c for n, _, c in sections if n == "soul_principles"]
        assert len(soul) == 1
        assert soul[0].strip() == ""
