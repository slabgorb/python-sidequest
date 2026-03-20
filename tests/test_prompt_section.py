"""Tests for PromptSection model and section registry.

Story 27-1: PromptSection model and section registry
RED phase.

PromptSection is a frozen dataclass representing a named, categorized,
zone-labeled unit of prompt content. GamePromptComposer maintains a section
registry keyed by agent name, with sections stored in zone order.

Acceptance criteria covered:
  AC1: PromptSection dataclass exists with immutable fields
  AC2: Category validation — only 7 allowed categories
  AC3: Zone validation — only 5 allowed zones
  AC4: Zone order enforced in registry
  AC5: GamePromptComposer has section registry
  AC6: Registry accessor method
  AC7: Token estimation via len(content.split())
  AC8: Tests cover construction, validation, ordering, immutability
"""

import dataclasses

import pytest

from sidequest.prompt_composer import (
    GamePromptComposer,
    PromptSection,
    SectionCategory,
    SectionZone,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def sample_section() -> PromptSection:
    """A minimal valid PromptSection."""
    return PromptSection(
        name="agency_rules",
        category=SectionCategory.GUARDRAIL,
        zone=SectionZone.PRIMACY,
        content="NEVER control the player character.",
    )


@pytest.fixture
def composer() -> GamePromptComposer:
    """A GamePromptComposer with no genre pack."""
    return GamePromptComposer()


# ---------------------------------------------------------------------------
# AC1: PromptSection dataclass with immutable fields
# ---------------------------------------------------------------------------


class TestPromptSectionConstruction:
    """PromptSection can be constructed with valid fields."""

    def test_create_with_all_fields(self):
        """All fields populated including optional source."""
        section = PromptSection(
            name="system_preamble",
            category=SectionCategory.IDENTITY,
            zone=SectionZone.PRIMACY,
            content="You are a narrator for a low-fantasy RPG.",
            source="agent_module",
        )
        assert section.name == "system_preamble"
        assert section.category == SectionCategory.IDENTITY
        assert section.zone == SectionZone.PRIMACY
        assert section.content == "You are a narrator for a low-fantasy RPG."
        assert section.source == "agent_module"

    def test_create_without_source(self):
        """Source defaults to None when not provided."""
        section = PromptSection(
            name="genre_tone",
            category=SectionCategory.GENRE,
            zone=SectionZone.EARLY,
            content="Gritty, grounded low-fantasy tone.",
        )
        assert section.source is None

    def test_is_dataclass(self, sample_section: PromptSection):
        """PromptSection is a dataclass."""
        assert dataclasses.is_dataclass(sample_section)

    def test_frozen_immutability(self, sample_section: PromptSection):
        """PromptSection is frozen — attributes cannot be reassigned."""
        with pytest.raises(dataclasses.FrozenInstanceError):
            sample_section.name = "something_else"

    def test_frozen_content_immutability(self, sample_section: PromptSection):
        """Content field cannot be reassigned on a frozen dataclass."""
        with pytest.raises(dataclasses.FrozenInstanceError):
            sample_section.content = "modified content"

    def test_frozen_zone_immutability(self, sample_section: PromptSection):
        """Zone field cannot be reassigned on a frozen dataclass."""
        with pytest.raises(dataclasses.FrozenInstanceError):
            sample_section.zone = SectionZone.RECENCY


# ---------------------------------------------------------------------------
# AC2: Category validation — only 7 allowed categories
# ---------------------------------------------------------------------------


class TestCategoryValidation:
    """Category must be one of the 7 allowed values."""

    @pytest.mark.parametrize(
        "category",
        [
            SectionCategory.IDENTITY,
            SectionCategory.GUARDRAIL,
            SectionCategory.SOUL,
            SectionCategory.GENRE,
            SectionCategory.STATE,
            SectionCategory.ACTION,
            SectionCategory.FORMAT,
        ],
    )
    def test_valid_categories_accepted(self, category: SectionCategory):
        """All 7 defined categories are accepted."""
        section = PromptSection(
            name="test",
            category=category,
            zone=SectionZone.VALLEY,
            content="test content",
        )
        assert section.category == category

    def test_category_enum_has_exactly_seven_members(self):
        """SectionCategory enum has exactly 7 members — no extras."""
        assert len(SectionCategory) == 7

    def test_category_enum_values(self):
        """Category enum string values match the spec."""
        assert SectionCategory.IDENTITY.value == "identity"
        assert SectionCategory.GUARDRAIL.value == "guardrail"
        assert SectionCategory.SOUL.value == "soul"
        assert SectionCategory.GENRE.value == "genre"
        assert SectionCategory.STATE.value == "state"
        assert SectionCategory.ACTION.value == "action"
        assert SectionCategory.FORMAT.value == "format"

    def test_invalid_category_raises_valueerror(self):
        """Invalid category string raises ValueError."""
        with pytest.raises(ValueError):
            PromptSection(
                name="bad",
                category="combat",  # type: ignore[arg-type]
                zone=SectionZone.PRIMACY,
                content="nope",
            )


# ---------------------------------------------------------------------------
# AC3: Zone validation — only 5 allowed zones
# ---------------------------------------------------------------------------


class TestZoneValidation:
    """Zone must be one of the 5 allowed values."""

    @pytest.mark.parametrize(
        "zone",
        [
            SectionZone.PRIMACY,
            SectionZone.EARLY,
            SectionZone.VALLEY,
            SectionZone.LATE,
            SectionZone.RECENCY,
        ],
    )
    def test_valid_zones_accepted(self, zone: SectionZone):
        """All 5 defined zones are accepted."""
        section = PromptSection(
            name="test",
            category=SectionCategory.IDENTITY,
            zone=zone,
            content="test content",
        )
        assert section.zone == zone

    def test_zone_enum_has_exactly_five_members(self):
        """SectionZone enum has exactly 5 members — no extras."""
        assert len(SectionZone) == 5

    def test_zone_enum_values(self):
        """Zone enum string values match the spec."""
        assert SectionZone.PRIMACY.value == "primacy"
        assert SectionZone.EARLY.value == "early"
        assert SectionZone.VALLEY.value == "valley"
        assert SectionZone.LATE.value == "late"
        assert SectionZone.RECENCY.value == "recency"

    def test_invalid_zone_raises_valueerror(self):
        """Invalid zone string raises ValueError."""
        with pytest.raises(ValueError):
            PromptSection(
                name="bad",
                category=SectionCategory.IDENTITY,
                zone="middle",  # type: ignore[arg-type]
                content="nope",
            )


# ---------------------------------------------------------------------------
# AC7: Token estimation via len(content.split())
# ---------------------------------------------------------------------------


class TestTokenEstimation:
    """Token field is auto-populated from content."""

    def test_tokens_auto_calculated(self):
        """tokens field equals len(content.split())."""
        content = "You are a narrator for a low-fantasy RPG"
        section = PromptSection(
            name="preamble",
            category=SectionCategory.IDENTITY,
            zone=SectionZone.PRIMACY,
            content=content,
        )
        assert section.tokens == len(content.split())
        assert section.tokens == 8

    def test_tokens_empty_content(self):
        """Empty content yields 0 tokens."""
        section = PromptSection(
            name="empty",
            category=SectionCategory.STATE,
            zone=SectionZone.VALLEY,
            content="",
        )
        assert section.tokens == 0

    def test_tokens_single_word(self):
        """Single word content yields 1 token."""
        section = PromptSection(
            name="one",
            category=SectionCategory.ACTION,
            zone=SectionZone.RECENCY,
            content="attack",
        )
        assert section.tokens == 1

    def test_tokens_multiline_content(self):
        """Multiline content counts all words across lines."""
        content = "Line one has five words\nLine two has five words"
        section = PromptSection(
            name="multi",
            category=SectionCategory.GENRE,
            zone=SectionZone.EARLY,
            content=content,
        )
        assert section.tokens == len(content.split())
        assert section.tokens == 10

    def test_tokens_not_settable_directly(self):
        """tokens field uses init=False — passing tokens= kwarg raises TypeError."""
        with pytest.raises(TypeError):
            PromptSection(
                name="derived",
                category=SectionCategory.IDENTITY,
                zone=SectionZone.PRIMACY,
                content="three word content",
                tokens=99,  # type: ignore[call-arg]
            )


# ---------------------------------------------------------------------------
# AC5 + AC6: GamePromptComposer section registry
# ---------------------------------------------------------------------------


class TestSectionRegistry:
    """GamePromptComposer maintains per-agent section registries."""

    def test_composer_has_registry(self, composer: GamePromptComposer):
        """GamePromptComposer has a registry method."""
        assert hasattr(composer, "registry")
        assert callable(composer.registry)

    def test_empty_registry_returns_empty_list(self, composer: GamePromptComposer):
        """Registry for an agent with no sections returns empty list."""
        result = composer.registry("narrator")
        assert result == []
        assert isinstance(result, list)

    def test_register_section(self, composer: GamePromptComposer):
        """Registering a section makes it retrievable."""
        section = PromptSection(
            name="system_preamble",
            category=SectionCategory.IDENTITY,
            zone=SectionZone.PRIMACY,
            content="You are a narrator.",
        )
        composer.register_section("narrator", section)
        result = composer.registry("narrator")
        assert len(result) == 1
        assert result[0] is section

    def test_registry_per_agent_isolation(self, composer: GamePromptComposer):
        """Sections registered for one agent don't appear in another's registry."""
        section = PromptSection(
            name="combat_rules",
            category=SectionCategory.GUARDRAIL,
            zone=SectionZone.PRIMACY,
            content="Combat follows initiative order.",
        )
        composer.register_section("combat", section)
        assert len(composer.registry("combat")) == 1
        assert len(composer.registry("narrator")) == 0

    def test_multiple_sections_same_agent(self, composer: GamePromptComposer):
        """Multiple sections can be registered for the same agent."""
        s1 = PromptSection(
            name="preamble",
            category=SectionCategory.IDENTITY,
            zone=SectionZone.PRIMACY,
            content="You are a narrator.",
        )
        s2 = PromptSection(
            name="genre_tone",
            category=SectionCategory.GENRE,
            zone=SectionZone.EARLY,
            content="Low-fantasy tone.",
        )
        s3 = PromptSection(
            name="game_state",
            category=SectionCategory.STATE,
            zone=SectionZone.VALLEY,
            content="The party is in the tavern.",
        )
        composer.register_section("narrator", s1)
        composer.register_section("narrator", s2)
        composer.register_section("narrator", s3)
        result = composer.registry("narrator")
        assert len(result) == 3

    def test_multiple_agents(self, composer: GamePromptComposer):
        """Registry supports multiple agents simultaneously."""
        narrator_section = PromptSection(
            name="narrator_preamble",
            category=SectionCategory.IDENTITY,
            zone=SectionZone.PRIMACY,
            content="You are a narrator.",
        )
        combat_section = PromptSection(
            name="combat_preamble",
            category=SectionCategory.IDENTITY,
            zone=SectionZone.PRIMACY,
            content="You manage combat encounters.",
        )
        composer.register_section("narrator", narrator_section)
        composer.register_section("combat", combat_section)
        assert len(composer.registry("narrator")) == 1
        assert len(composer.registry("combat")) == 1
        assert composer.registry("narrator")[0].name == "narrator_preamble"
        assert composer.registry("combat")[0].name == "combat_preamble"


# ---------------------------------------------------------------------------
# AC4: Zone ordering in registry
# ---------------------------------------------------------------------------


class TestZoneOrdering:
    """Sections in registry are ordered by zone: primacy → early → valley → late → recency."""

    def test_sections_returned_in_zone_order(self, composer: GamePromptComposer):
        """Sections registered out of zone order are returned in zone order."""
        recency = PromptSection(
            name="user_input",
            category=SectionCategory.ACTION,
            zone=SectionZone.RECENCY,
            content="Player says: I attack the goblin.",
        )
        primacy = PromptSection(
            name="system_preamble",
            category=SectionCategory.IDENTITY,
            zone=SectionZone.PRIMACY,
            content="You are a narrator.",
        )
        valley = PromptSection(
            name="game_state",
            category=SectionCategory.STATE,
            zone=SectionZone.VALLEY,
            content="Party is in combat.",
        )
        early = PromptSection(
            name="soul_principles",
            category=SectionCategory.SOUL,
            zone=SectionZone.EARLY,
            content="Genre Truth: consequences match the genre.",
        )
        late = PromptSection(
            name="output_format",
            category=SectionCategory.FORMAT,
            zone=SectionZone.LATE,
            content="Respond in narrative prose.",
        )
        # Register deliberately out of order
        composer.register_section("narrator", recency)
        composer.register_section("narrator", primacy)
        composer.register_section("narrator", valley)
        composer.register_section("narrator", early)
        composer.register_section("narrator", late)

        result = composer.registry("narrator")
        zones = [s.zone for s in result]
        assert zones == [
            SectionZone.PRIMACY,
            SectionZone.EARLY,
            SectionZone.VALLEY,
            SectionZone.LATE,
            SectionZone.RECENCY,
        ]

    def test_same_zone_preserves_registration_order(
        self, composer: GamePromptComposer
    ):
        """Sections in the same zone are returned in registration order."""
        s1 = PromptSection(
            name="agency_rules",
            category=SectionCategory.GUARDRAIL,
            zone=SectionZone.PRIMACY,
            content="NEVER control the player.",
        )
        s2 = PromptSection(
            name="system_preamble",
            category=SectionCategory.IDENTITY,
            zone=SectionZone.PRIMACY,
            content="You are a narrator.",
        )
        s3 = PromptSection(
            name="role_definition",
            category=SectionCategory.IDENTITY,
            zone=SectionZone.PRIMACY,
            content="You narrate scenes.",
        )
        composer.register_section("narrator", s1)
        composer.register_section("narrator", s2)
        composer.register_section("narrator", s3)

        result = composer.registry("narrator")
        names = [s.name for s in result]
        assert names == ["agency_rules", "system_preamble", "role_definition"]

    def test_full_zone_ordering_with_multiple_per_zone(
        self, composer: GamePromptComposer
    ):
        """Full ordering: zone order primary, registration order secondary."""
        sections = [
            PromptSection(name="lore", category=SectionCategory.GENRE, zone=SectionZone.VALLEY, content="Ancient lore."),
            PromptSection(name="preamble", category=SectionCategory.IDENTITY, zone=SectionZone.PRIMACY, content="You are a narrator."),
            PromptSection(name="self_check", category=SectionCategory.GUARDRAIL, zone=SectionZone.RECENCY, content="Check your work."),
            PromptSection(name="genre_tone", category=SectionCategory.GENRE, zone=SectionZone.EARLY, content="Low-fantasy tone."),
            PromptSection(name="agency", category=SectionCategory.GUARDRAIL, zone=SectionZone.PRIMACY, content="No player control."),
            PromptSection(name="format", category=SectionCategory.FORMAT, zone=SectionZone.LATE, content="Narrative prose."),
            PromptSection(name="game_state", category=SectionCategory.STATE, zone=SectionZone.VALLEY, content="In the tavern."),
        ]
        for s in sections:
            composer.register_section("narrator", s)

        result = composer.registry("narrator")
        expected_names = [
            "preamble",       # primacy (registered 2nd)
            "agency",         # primacy (registered 5th)
            "genre_tone",     # early
            "lore",           # valley (registered 1st)
            "game_state",     # valley (registered 7th)
            "format",         # late
            "self_check",     # recency
        ]
        actual_names = [s.name for s in result]
        assert actual_names == expected_names


# ---------------------------------------------------------------------------
# Filtered retrieval
# ---------------------------------------------------------------------------


class TestFilteredRetrieval:
    """get_sections supports optional category and zone filtering."""

    def test_filter_by_category(self, composer: GamePromptComposer):
        """get_sections(category=...) returns only matching sections."""
        s1 = PromptSection(name="preamble", category=SectionCategory.IDENTITY, zone=SectionZone.PRIMACY, content="Narrator.")
        s2 = PromptSection(name="rules", category=SectionCategory.GUARDRAIL, zone=SectionZone.PRIMACY, content="No control.")
        s3 = PromptSection(name="role", category=SectionCategory.IDENTITY, zone=SectionZone.PRIMACY, content="Scenes.")
        composer.register_section("narrator", s1)
        composer.register_section("narrator", s2)
        composer.register_section("narrator", s3)

        result = composer.get_sections("narrator", category=SectionCategory.IDENTITY)
        assert len(result) == 2
        assert all(s.category == SectionCategory.IDENTITY for s in result)

    def test_filter_by_zone(self, composer: GamePromptComposer):
        """get_sections(zone=...) returns only matching sections."""
        s1 = PromptSection(name="preamble", category=SectionCategory.IDENTITY, zone=SectionZone.PRIMACY, content="Narrator.")
        s2 = PromptSection(name="tone", category=SectionCategory.GENRE, zone=SectionZone.EARLY, content="Low-fantasy.")
        s3 = PromptSection(name="rules", category=SectionCategory.GUARDRAIL, zone=SectionZone.PRIMACY, content="No control.")
        composer.register_section("narrator", s1)
        composer.register_section("narrator", s2)
        composer.register_section("narrator", s3)

        result = composer.get_sections("narrator", zone=SectionZone.PRIMACY)
        assert len(result) == 2
        assert all(s.zone == SectionZone.PRIMACY for s in result)

    def test_filter_by_category_and_zone(self, composer: GamePromptComposer):
        """get_sections with both filters returns the intersection."""
        s1 = PromptSection(name="preamble", category=SectionCategory.IDENTITY, zone=SectionZone.PRIMACY, content="Narrator.")
        s2 = PromptSection(name="rules", category=SectionCategory.GUARDRAIL, zone=SectionZone.PRIMACY, content="No control.")
        s3 = PromptSection(name="role", category=SectionCategory.IDENTITY, zone=SectionZone.EARLY, content="Scenes.")
        composer.register_section("narrator", s1)
        composer.register_section("narrator", s2)
        composer.register_section("narrator", s3)

        result = composer.get_sections(
            "narrator",
            category=SectionCategory.IDENTITY,
            zone=SectionZone.PRIMACY,
        )
        assert len(result) == 1
        assert result[0].name == "preamble"

    def test_filter_no_match_returns_empty(self, composer: GamePromptComposer):
        """Filtering with no matches returns empty list."""
        s1 = PromptSection(name="rules", category=SectionCategory.GUARDRAIL, zone=SectionZone.PRIMACY, content="No control.")
        composer.register_section("narrator", s1)

        result = composer.get_sections("narrator", category=SectionCategory.SOUL)
        assert result == []


# ---------------------------------------------------------------------------
# Manifest inspection
# ---------------------------------------------------------------------------


class TestManifest:
    """get_manifest returns all registered sections for inspection."""

    def test_manifest_returns_all_sections(self, composer: GamePromptComposer):
        """Manifest is a dict of agent_name -> list of sections."""
        s1 = PromptSection(name="preamble", category=SectionCategory.IDENTITY, zone=SectionZone.PRIMACY, content="Narrator.")
        s2 = PromptSection(name="combat_rules", category=SectionCategory.GUARDRAIL, zone=SectionZone.PRIMACY, content="Initiative.")
        composer.register_section("narrator", s1)
        composer.register_section("combat", s2)

        manifest = composer.get_manifest()
        assert "narrator" in manifest
        assert "combat" in manifest
        assert len(manifest["narrator"]) == 1
        assert len(manifest["combat"]) == 1

    def test_manifest_empty_when_no_sections(self, composer: GamePromptComposer):
        """Empty manifest returns empty dict."""
        manifest = composer.get_manifest()
        assert manifest == {}

    def test_manifest_sections_in_zone_order(self, composer: GamePromptComposer):
        """Manifest entries are in zone order, same as registry."""
        s1 = PromptSection(name="input", category=SectionCategory.ACTION, zone=SectionZone.RECENCY, content="Attack.")
        s2 = PromptSection(name="preamble", category=SectionCategory.IDENTITY, zone=SectionZone.PRIMACY, content="Narrator.")
        composer.register_section("narrator", s1)
        composer.register_section("narrator", s2)

        manifest = composer.get_manifest()
        zones = [s.zone for s in manifest["narrator"]]
        assert zones == [SectionZone.PRIMACY, SectionZone.RECENCY]


# ---------------------------------------------------------------------------
# Edge cases
# ---------------------------------------------------------------------------


class TestEdgeCases:
    """Edge cases and boundary conditions."""

    def test_empty_name_allowed(self):
        """Empty name string is technically valid (no business rule against it)."""
        section = PromptSection(
            name="",
            category=SectionCategory.STATE,
            zone=SectionZone.VALLEY,
            content="some content",
        )
        assert section.name == ""

    def test_very_long_content_token_count(self):
        """Large content token count is consistent."""
        words = ["word"] * 10000
        content = " ".join(words)
        section = PromptSection(
            name="big",
            category=SectionCategory.GENRE,
            zone=SectionZone.VALLEY,
            content=content,
        )
        assert section.tokens == 10000

    def test_section_equality(self):
        """Two sections with same fields are equal (dataclass __eq__)."""
        kwargs = dict(
            name="test",
            category=SectionCategory.IDENTITY,
            zone=SectionZone.PRIMACY,
            content="same content",
        )
        s1 = PromptSection(**kwargs)
        s2 = PromptSection(**kwargs)
        assert s1 == s2

    def test_section_inequality_different_content(self):
        """Sections with different content are not equal."""
        base = dict(
            name="test",
            category=SectionCategory.IDENTITY,
            zone=SectionZone.PRIMACY,
        )
        s1 = PromptSection(content="content A", **base)
        s2 = PromptSection(content="content B", **base)
        assert s1 != s2

    def test_clear_registry(self, composer: GamePromptComposer):
        """Clearing a registry removes all sections for that agent."""
        section = PromptSection(
            name="preamble",
            category=SectionCategory.IDENTITY,
            zone=SectionZone.PRIMACY,
            content="You are a narrator.",
        )
        composer.register_section("narrator", section)
        assert len(composer.registry("narrator")) == 1

        composer.clear_registry("narrator")
        assert composer.registry("narrator") == []

    def test_clear_registry_does_not_affect_other_agents(
        self, composer: GamePromptComposer
    ):
        """Clearing one agent's registry leaves others intact."""
        s1 = PromptSection(name="n", category=SectionCategory.IDENTITY, zone=SectionZone.PRIMACY, content="Narrator.")
        s2 = PromptSection(name="c", category=SectionCategory.IDENTITY, zone=SectionZone.PRIMACY, content="Combat.")
        composer.register_section("narrator", s1)
        composer.register_section("combat", s2)

        composer.clear_registry("narrator")
        assert composer.registry("narrator") == []
        assert len(composer.registry("combat")) == 1

    def test_clear_registry_nonexistent_agent_no_phantom_key(
        self, composer: GamePromptComposer
    ):
        """Clearing a never-registered agent must not create a phantom key in the manifest."""
        composer.clear_registry("world_state")
        manifest = composer.get_manifest()
        assert "world_state" not in manifest
