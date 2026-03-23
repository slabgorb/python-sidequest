"""Tests for Story 37-3: resolve_abilities and character creation wiring.

When a character is created, known_abilities should be populated from the genre
pack's progression data based on the character's current affinity tiers.

TDD RED — resolve_abilities() doesn't exist yet. Tests should fail until implemented.
"""

from __future__ import annotations

from unittest.mock import patch

import pytest

from sidequest.game.character import AffinityState, Character, ProgressionState
from sidequest.genre.models import (
    AffinityDefinition,
    GenrePack,
    Lore,
    PackMeta,
    ProgressionConfig,
    PromptExtensions,
    RulesConfig,
)

# TierUnlock may or may not be merged yet — conditional import
try:
    from sidequest.genre.models import TierUnlock
except ImportError:
    TierUnlock = None


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


def _make_tier_unlock(name: str, abilities: list[str]) -> object:
    """Build a TierUnlock if available, else a plain dict."""
    if TierUnlock is not None:
        return TierUnlock(name=name, abilities=abilities)
    return {"name": name, "abilities": abilities}


def _make_affinity_def(
    name: str,
    thresholds: list[int] | None = None,
    unlocks: dict | None = None,
) -> AffinityDefinition:
    kwargs: dict = {
        "name": name,
        "description": f"The {name} affinity",
        "triggers": ["action"],
        "tier_thresholds": thresholds or [6, 15, 30],
    }
    if unlocks is not None:
        kwargs["unlocks"] = unlocks
    return AffinityDefinition(**kwargs)


def _make_genre_pack(
    affinities: list[AffinityDefinition] | None = None,
    progression: ProgressionConfig | None | object = ...,
) -> GenrePack:
    if progression is ...:
        progression = ProgressionConfig(
            affinities=affinities or [],
            milestone_categories=["survival"],
            milestones_per_level=3,
            max_level=10,
        )
    return GenrePack(
        meta=PackMeta(name="Test Pack", version="1.0", description="test"),
        lore=Lore(world_name="Testworld"),
        rules=RulesConfig(),
        prompts=PromptExtensions(),
        progression=progression,
    )


def _make_character(
    name: str = "Korra",
    affinities: list[AffinityState] | None = None,
) -> Character:
    char = Character(name=name)
    if affinities is not None:
        char.progression.affinities = affinities
    return char


# ---------------------------------------------------------------------------
# 1. resolve_abilities — tier_0 abilities for new character
# ---------------------------------------------------------------------------


class TestResolveAbilitiesTier0:
    """New characters at tier 0 get tier_0 abilities."""

    def test_resolve_abilities_importable(self) -> None:
        """resolve_abilities must be importable from sidequest.game.progression."""
        from sidequest.game.progression import resolve_abilities

        assert callable(resolve_abilities)

    def test_tier0_character_gets_tier0_abilities(self) -> None:
        from sidequest.game.progression import resolve_abilities

        fire_unlocks = {
            "tier_0": _make_tier_unlock("Ember", [
                "Produce flame from breath or fist",
                "Heat objects by touch",
                "Light sources at range",
            ]),
        }
        aff_def = _make_affinity_def("Fire", unlocks=fire_unlocks)
        pack = _make_genre_pack(affinities=[aff_def])

        char = _make_character(affinities=[
            AffinityState(name="Fire", tier=0, progress=0),
        ])

        resolve_abilities(char, pack)

        assert "Produce flame from breath or fist" in char.known_abilities
        assert "Heat objects by touch" in char.known_abilities
        assert "Light sources at range" in char.known_abilities

    def test_multiple_affinities_at_tier0(self) -> None:
        """Character with two affinities at tier 0 gets abilities from both."""
        from sidequest.game.progression import resolve_abilities

        fire_unlocks = {
            "tier_0": _make_tier_unlock("Ember", ["Produce flame from breath or fist"]),
        }
        earth_unlocks = {
            "tier_0": _make_tier_unlock("Stone", ["Move loose earth and stone"]),
        }
        pack = _make_genre_pack(affinities=[
            _make_affinity_def("Fire", unlocks=fire_unlocks),
            _make_affinity_def("Earth", unlocks=earth_unlocks),
        ])

        char = _make_character(affinities=[
            AffinityState(name="Fire", tier=0, progress=0),
            AffinityState(name="Earth", tier=0, progress=0),
        ])

        resolve_abilities(char, pack)

        assert "Produce flame from breath or fist" in char.known_abilities
        assert "Move loose earth and stone" in char.known_abilities


# ---------------------------------------------------------------------------
# 2. resolve_abilities — cumulative abilities for higher tier
# ---------------------------------------------------------------------------


class TestResolveAbilitiesCumulative:
    """Higher-tier characters get abilities from tier_0 through their current tier."""

    def test_tier1_gets_tier0_and_tier1(self) -> None:
        from sidequest.game.progression import resolve_abilities

        fire_unlocks = {
            "tier_0": _make_tier_unlock("Ember", ["Produce flame"]),
            "tier_1": _make_tier_unlock("Blaze", ["Fire stream"]),
        }
        pack = _make_genre_pack(affinities=[
            _make_affinity_def("Fire", unlocks=fire_unlocks),
        ])

        char = _make_character(affinities=[
            AffinityState(name="Fire", tier=1, progress=0),
        ])

        resolve_abilities(char, pack)

        assert "Produce flame" in char.known_abilities
        assert "Fire stream" in char.known_abilities

    def test_tier2_gets_three_tiers(self) -> None:
        from sidequest.game.progression import resolve_abilities

        fire_unlocks = {
            "tier_0": _make_tier_unlock("Ember", ["Produce flame"]),
            "tier_1": _make_tier_unlock("Blaze", ["Fire stream"]),
            "tier_2": _make_tier_unlock("Inferno", ["Fire vortex"]),
            "tier_3": _make_tier_unlock("Corona", ["Lightning generation"]),
        }
        pack = _make_genre_pack(affinities=[
            _make_affinity_def("Fire", unlocks=fire_unlocks),
        ])

        char = _make_character(affinities=[
            AffinityState(name="Fire", tier=2, progress=0),
        ])

        resolve_abilities(char, pack)

        assert "Produce flame" in char.known_abilities
        assert "Fire stream" in char.known_abilities
        assert "Fire vortex" in char.known_abilities
        # tier_3 should NOT be included
        assert "Lightning generation" not in char.known_abilities

    def test_tier3_gets_all_tiers(self) -> None:
        from sidequest.game.progression import resolve_abilities

        fire_unlocks = {
            "tier_0": _make_tier_unlock("Ember", ["Produce flame"]),
            "tier_1": _make_tier_unlock("Blaze", ["Fire stream"]),
            "tier_2": _make_tier_unlock("Inferno", ["Fire vortex"]),
            "tier_3": _make_tier_unlock("Corona", ["Lightning generation"]),
        }
        pack = _make_genre_pack(affinities=[
            _make_affinity_def("Fire", unlocks=fire_unlocks),
        ])

        char = _make_character(affinities=[
            AffinityState(name="Fire", tier=3, progress=0),
        ])

        resolve_abilities(char, pack)

        assert "Produce flame" in char.known_abilities
        assert "Fire stream" in char.known_abilities
        assert "Fire vortex" in char.known_abilities
        assert "Lightning generation" in char.known_abilities


# ---------------------------------------------------------------------------
# 3. resolve_abilities — empty list for no affinities
# ---------------------------------------------------------------------------


class TestResolveAbilitiesEmpty:
    """Character with no affinities gets empty known_abilities."""

    def test_no_affinities_empty_abilities(self) -> None:
        from sidequest.game.progression import resolve_abilities

        fire_unlocks = {
            "tier_0": _make_tier_unlock("Ember", ["Produce flame"]),
        }
        pack = _make_genre_pack(affinities=[
            _make_affinity_def("Fire", unlocks=fire_unlocks),
        ])

        char = _make_character(affinities=[])

        resolve_abilities(char, pack)

        assert char.known_abilities == []


# ---------------------------------------------------------------------------
# 4. resolve_abilities — genre pack without progression data
# ---------------------------------------------------------------------------


class TestResolveAbilitiesNoProgression:
    """Genre pack with no progression config should not crash."""

    def test_no_progression_returns_empty(self) -> None:
        from sidequest.game.progression import resolve_abilities

        pack = _make_genre_pack(progression=None)
        char = _make_character(affinities=[
            AffinityState(name="Fire", tier=0, progress=0),
        ])

        resolve_abilities(char, pack)

        assert char.known_abilities == []


# ---------------------------------------------------------------------------
# 5. resolve_abilities — affinities with no unlocks (low_fantasy style)
# ---------------------------------------------------------------------------


class TestResolveAbilitiesNoUnlocks:
    """Affinities without unlock data should be skipped gracefully."""

    def test_affinity_no_unlocks_field(self) -> None:
        """AffinityDefinition with empty unlocks dict is handled."""
        from sidequest.game.progression import resolve_abilities

        # No unlocks provided — defaults to {}
        pack = _make_genre_pack(affinities=[
            _make_affinity_def("Iron"),
        ])
        char = _make_character(affinities=[
            AffinityState(name="Iron", tier=0, progress=0),
        ])

        resolve_abilities(char, pack)

        assert char.known_abilities == []

    def test_affinity_missing_tier_key(self) -> None:
        """Affinity with unlocks but missing the character's tier key."""
        from sidequest.game.progression import resolve_abilities

        # Only tier_1 exists, character is at tier_0
        fire_unlocks = {
            "tier_1": _make_tier_unlock("Blaze", ["Fire stream"]),
        }
        pack = _make_genre_pack(affinities=[
            _make_affinity_def("Fire", unlocks=fire_unlocks),
        ])
        char = _make_character(affinities=[
            AffinityState(name="Fire", tier=0, progress=0),
        ])

        resolve_abilities(char, pack)

        # tier_0 key doesn't exist — no abilities for this affinity
        assert char.known_abilities == []

    def test_character_affinity_not_in_genre_pack(self) -> None:
        """Character has an affinity not defined in the genre pack."""
        from sidequest.game.progression import resolve_abilities

        pack = _make_genre_pack(affinities=[
            _make_affinity_def("Fire"),
        ])
        char = _make_character(affinities=[
            AffinityState(name="Water", tier=0, progress=0),
        ])

        resolve_abilities(char, pack)

        assert char.known_abilities == []


# ---------------------------------------------------------------------------
# 6. Character builder build() populates known_abilities
# ---------------------------------------------------------------------------


class TestCharacterBuilderWiring:
    """CharacterBuilder.build() should populate known_abilities."""

    def test_build_populates_known_abilities(self) -> None:
        """After build(), the character should have known_abilities set."""
        from sidequest.game.character_builder import BuilderState, CharacterBuilder

        fire_unlocks = {
            "tier_0": _make_tier_unlock("Ember", [
                "Produce flame from breath or fist",
                "Heat objects by touch",
            ]),
        }
        aff_def = _make_affinity_def("Fire", unlocks=fire_unlocks)
        pack = _make_genre_pack(affinities=[aff_def])

        builder = CharacterBuilder(genre_pack=pack)
        builder.name = "Korra"
        builder.state = BuilderState.CONFIRMATION

        character = builder.build()

        # After build, known_abilities should be populated from tier_0
        assert isinstance(character.known_abilities, list)
        # The character's affinities should be initialized and abilities resolved
        assert "Produce flame from breath or fist" in character.known_abilities


# ---------------------------------------------------------------------------
# 7. Freeform parser _build_character() populates known_abilities
# ---------------------------------------------------------------------------


class TestFreeformParserWiring:
    """freeform_parser._build_character() should populate known_abilities."""

    def test_build_character_populates_known_abilities(self) -> None:
        """After _build_character(), known_abilities should be set."""
        from sidequest.game.freeform_parser import _build_character

        fire_unlocks = {
            "tier_0": _make_tier_unlock("Ember", [
                "Produce flame from breath or fist",
                "Heat objects by touch",
            ]),
        }
        aff_def = _make_affinity_def("Fire", unlocks=fire_unlocks)
        pack = _make_genre_pack(affinities=[aff_def])

        parsed = {
            "name": "Korra",
            "char_class": "",
            "race": "",
            "backstory": "A firebender from the south.",
        }

        character = _build_character(parsed, pack)

        # After creation, known_abilities should be populated
        assert isinstance(character.known_abilities, list)
        assert "Produce flame from breath or fist" in character.known_abilities
