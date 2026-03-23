"""Unit tests for ability resolution and progression wiring (37-12).

Tests cover:
  1. resolve_abilities — returns correct abilities for a character's affinity tiers
  2. resolve_abilities edge cases — unknown affinity, tier beyond max
  3. update_abilities_on_tier_up — adds new tier abilities to known_abilities
  4. update_abilities_on_tier_up idempotent — no duplicates on repeat call
  5. Character.known_abilities serialization — round-trip save/load
  6. Character.known_abilities default — new character starts empty
  7. check_affinity_thresholds — returns events when progress crosses threshold
  8. Progression event contains new abilities — tier-up event includes abilities gained
"""

from __future__ import annotations

import json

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


# ---------------------------------------------------------------------------
# Helpers — genre pack and character factories
# ---------------------------------------------------------------------------

_IRON_UNLOCKS = {
    "tier_0": {
        "name": "Squire",
        "description": "Basic combat forms",
        "abilities": ["Power strike", "Shield bash"],
    },
    "tier_1": {
        "name": "Warrior",
        "description": "Trained combat",
        "abilities": ["Cleave", "Parry", "Riposte"],
    },
    "tier_2": {
        "name": "Champion",
        "description": "Advanced combat",
        "abilities": ["Whirlwind", "Sundering blow"],
    },
    "tier_3": {
        "name": "Warlord",
        "description": "Masterful combat",
        "abilities": ["Deathstrike", "Unbreakable stance"],
    },
}

_SHADOW_UNLOCKS = {
    "tier_0": {
        "name": "Shade",
        "description": "Basic shadow forms",
        "abilities": ["Shadow step", "Dim vision"],
    },
    "tier_1": {
        "name": "Lurker",
        "description": "Stealth mastery",
        "abilities": ["Vanish", "Shadow cloak"],
    },
    "tier_2": {
        "name": "Phantom",
        "description": "Advanced shadow",
        "abilities": ["Shadow meld", "Fear aura"],
    },
    "tier_3": {
        "name": "Void Walker",
        "description": "Transcendent shadow",
        "abilities": ["Dimension slip", "Soul drain"],
    },
}


def _make_affinity(
    name: str,
    thresholds: list[int] | None = None,
    unlocks: dict | None = None,
) -> AffinityDefinition:
    kwargs: dict = {
        "name": name,
        "description": f"The {name} affinity",
        "triggers": ["combat"],
        "tier_thresholds": thresholds or [3, 8, 15],
    }
    if unlocks is not None:
        kwargs["unlocks"] = unlocks
    return AffinityDefinition(**kwargs)


def _make_genre_pack(
    affinities: list[AffinityDefinition] | None = None,
    progression: ProgressionConfig | None = ...,  # type: ignore[assignment]
) -> GenrePack:
    if progression is ...:
        progression = ProgressionConfig(
            affinities=affinities
            if affinities is not None
            else [
                _make_affinity("Iron", [3, 8, 15], _IRON_UNLOCKS),
                _make_affinity("Shadow", [3, 8, 15], _SHADOW_UNLOCKS),
            ],
            milestone_categories=["mastery", "courage"],
            milestones_per_level=2,
            max_level=5,
        )
    return GenrePack(
        meta=PackMeta(name="Test Pack", version="1.0", description="test"),
        lore=Lore(world_name="Testworld"),
        rules=RulesConfig(),
        prompts=PromptExtensions(),
        progression=progression,
    )


def _make_character(
    name: str = "Aldric",
    affinities: list[AffinityState] | None = None,
    known_abilities: list[str] | None = None,
) -> Character:
    char = Character(name=name)
    if affinities is not None:
        char.progression.affinities = affinities
    if known_abilities is not None:
        char.known_abilities = known_abilities
    return char


# ---------------------------------------------------------------------------
# 1. resolve_abilities — returns correct abilities for affinity tiers
# ---------------------------------------------------------------------------


class TestResolveAbilities:
    """resolve_abilities returns all abilities earned up to character's tier."""

    def test_tier_0_returns_tier_0_abilities(self) -> None:
        """A character at tier 0 gets only tier_0 abilities."""
        from sidequest.game.progression import resolve_abilities

        genre_pack = _make_genre_pack()
        char = _make_character(
            affinities=[AffinityState(name="Iron", tier=0, progress=0)],
        )

        abilities = resolve_abilities(char, genre_pack)

        assert "Power strike" in abilities
        assert "Shield bash" in abilities
        assert len(abilities) == 2

    def test_tier_1_returns_tier_0_and_tier_1_abilities(self) -> None:
        """A character at tier 1 gets tier_0 + tier_1 abilities."""
        from sidequest.game.progression import resolve_abilities

        genre_pack = _make_genre_pack()
        char = _make_character(
            affinities=[AffinityState(name="Iron", tier=1, progress=0)],
        )

        abilities = resolve_abilities(char, genre_pack)

        for a in ["Power strike", "Shield bash", "Cleave", "Parry", "Riposte"]:
            assert a in abilities, f"{a} missing"
        assert len(abilities) == 5

    def test_tier_3_returns_all_abilities(self) -> None:
        """A character at tier 3 (max) gets all tier abilities."""
        from sidequest.game.progression import resolve_abilities

        genre_pack = _make_genre_pack()
        char = _make_character(
            affinities=[AffinityState(name="Iron", tier=3, progress=0)],
        )

        abilities = resolve_abilities(char, genre_pack)

        all_iron = [
            "Power strike", "Shield bash",         # tier_0
            "Cleave", "Parry", "Riposte",          # tier_1
            "Whirlwind", "Sundering blow",          # tier_2
            "Deathstrike", "Unbreakable stance",    # tier_3
        ]
        for a in all_iron:
            assert a in abilities, f"{a} missing"
        assert len(abilities) == len(all_iron)

    def test_multiple_affinities(self) -> None:
        """Abilities from multiple affinities are combined."""
        from sidequest.game.progression import resolve_abilities

        genre_pack = _make_genre_pack()
        char = _make_character(
            affinities=[
                AffinityState(name="Iron", tier=0, progress=0),
                AffinityState(name="Shadow", tier=0, progress=0),
            ],
        )

        abilities = resolve_abilities(char, genre_pack)

        assert "Power strike" in abilities
        assert "Shadow step" in abilities
        assert len(abilities) == 4  # 2 from Iron + 2 from Shadow


# ---------------------------------------------------------------------------
# 2. resolve_abilities edge cases
# ---------------------------------------------------------------------------


class TestResolveAbilitiesEdgeCases:
    """Edge cases: unknown affinity, no progression, no unlocks."""

    def test_unknown_affinity_returns_empty(self) -> None:
        """An affinity not in the genre pack yields no abilities."""
        from sidequest.game.progression import resolve_abilities

        genre_pack = _make_genre_pack()
        char = _make_character(
            affinities=[AffinityState(name="Chaos", tier=2, progress=0)],
        )

        abilities = resolve_abilities(char, genre_pack)

        assert abilities == []

    def test_no_progression_returns_empty(self) -> None:
        """Genre pack with no progression config returns empty."""
        from sidequest.game.progression import resolve_abilities

        genre_pack = _make_genre_pack(progression=None)
        char = _make_character(
            affinities=[AffinityState(name="Iron", tier=1, progress=0)],
        )

        abilities = resolve_abilities(char, genre_pack)

        assert abilities == []

    def test_affinity_without_unlocks_returns_empty(self) -> None:
        """An affinity definition with no unlocks data returns empty."""
        from sidequest.game.progression import resolve_abilities

        genre_pack = _make_genre_pack(
            affinities=[
                AffinityDefinition(
                    name="Lore",
                    description="Knowledge",
                    triggers=["study"],
                    tier_thresholds=[5, 12, 25],
                )
            ]
        )
        char = _make_character(
            affinities=[AffinityState(name="Lore", tier=2, progress=0)],
        )

        abilities = resolve_abilities(char, genre_pack)

        assert abilities == []

    def test_no_affinities_returns_empty(self) -> None:
        """Character with no affinities returns empty."""
        from sidequest.game.progression import resolve_abilities

        genre_pack = _make_genre_pack()
        char = _make_character(affinities=[])

        abilities = resolve_abilities(char, genre_pack)

        assert abilities == []

    def test_tier_beyond_max_unlocks_returns_all_available(self) -> None:
        """If tier exceeds available unlock tiers, returns all that exist."""
        from sidequest.game.progression import resolve_abilities

        # Only define tier_0 and tier_1 unlocks
        partial_unlocks = {
            "tier_0": {"name": "Novice", "abilities": ["Basic hit"]},
            "tier_1": {"name": "Adept", "abilities": ["Strong hit"]},
        }
        genre_pack = _make_genre_pack(
            affinities=[_make_affinity("Test", [3, 8, 15], partial_unlocks)]
        )
        char = _make_character(
            affinities=[AffinityState(name="Test", tier=3, progress=0)],
        )

        abilities = resolve_abilities(char, genre_pack)

        # Should get tier_0 + tier_1 abilities, tier_2 and tier_3 don't exist
        assert "Basic hit" in abilities
        assert "Strong hit" in abilities
        assert len(abilities) == 2


# ---------------------------------------------------------------------------
# 3. update_abilities_on_tier_up — adds new tier abilities
# ---------------------------------------------------------------------------


class TestUpdateAbilitiesOnTierUp:
    """update_abilities_on_tier_up adds the new tier's abilities."""

    def test_adds_tier_1_abilities(self) -> None:
        from sidequest.game.progression import AffinityTierUpEvent, update_abilities_on_tier_up

        genre_pack = _make_genre_pack()
        char = _make_character(
            affinities=[AffinityState(name="Iron", tier=1, progress=0)],
            known_abilities=["Power strike", "Shield bash"],
        )
        event = AffinityTierUpEvent(
            affinity_name="Iron", old_tier=0, new_tier=1,
            character_name="Aldric", narration_hint="hint",
        )

        new = update_abilities_on_tier_up(char, event, genre_pack)

        assert set(new) == {"Cleave", "Parry", "Riposte"}
        for a in ["Cleave", "Parry", "Riposte"]:
            assert a in char.known_abilities

    def test_preserves_existing_abilities(self) -> None:
        from sidequest.game.progression import AffinityTierUpEvent, update_abilities_on_tier_up

        genre_pack = _make_genre_pack()
        prior = ["Power strike", "Shield bash"]
        char = _make_character(
            affinities=[AffinityState(name="Iron", tier=1, progress=0)],
            known_abilities=list(prior),
        )
        event = AffinityTierUpEvent(
            affinity_name="Iron", old_tier=0, new_tier=1,
            character_name="Aldric", narration_hint="hint",
        )

        update_abilities_on_tier_up(char, event, genre_pack)

        for a in prior:
            assert a in char.known_abilities


# ---------------------------------------------------------------------------
# 4. update_abilities_on_tier_up idempotent
# ---------------------------------------------------------------------------


class TestUpdateAbilitiesIdempotent:
    """Calling update_abilities_on_tier_up twice does not duplicate."""

    def test_no_duplicates_on_double_call(self) -> None:
        from sidequest.game.progression import AffinityTierUpEvent, update_abilities_on_tier_up

        genre_pack = _make_genre_pack()
        char = _make_character(
            affinities=[AffinityState(name="Iron", tier=1, progress=0)],
            known_abilities=["Power strike", "Shield bash"],
        )
        event = AffinityTierUpEvent(
            affinity_name="Iron", old_tier=0, new_tier=1,
            character_name="Aldric", narration_hint="hint",
        )

        first = update_abilities_on_tier_up(char, event, genre_pack)
        second = update_abilities_on_tier_up(char, event, genre_pack)

        assert len(first) == 3
        assert len(second) == 0  # already present, nothing new
        for a in ["Cleave", "Parry", "Riposte"]:
            assert char.known_abilities.count(a) == 1

    def test_second_call_returns_empty(self) -> None:
        from sidequest.game.progression import AffinityTierUpEvent, update_abilities_on_tier_up

        genre_pack = _make_genre_pack()
        char = _make_character(
            affinities=[AffinityState(name="Shadow", tier=1, progress=0)],
            known_abilities=["Shadow step", "Dim vision"],
        )
        event = AffinityTierUpEvent(
            affinity_name="Shadow", old_tier=0, new_tier=1,
            character_name="Aldric", narration_hint="hint",
        )

        update_abilities_on_tier_up(char, event, genre_pack)
        result = update_abilities_on_tier_up(char, event, genre_pack)

        assert result == []


# ---------------------------------------------------------------------------
# 5. Character.known_abilities serialization round-trip
# ---------------------------------------------------------------------------


class TestKnownAbilitiesSerialization:
    """Round-trip save/load preserves abilities."""

    def test_json_round_trip(self) -> None:
        abilities = ["Power strike", "Shield bash", "Cleave"]
        char = Character(name="Aldric", known_abilities=abilities)

        json_str = char.model_dump_json()
        restored = Character.model_validate_json(json_str)

        assert restored.known_abilities == abilities

    def test_dict_round_trip(self) -> None:
        abilities = ["Shadow step", "Vanish"]
        char = Character(name="Aldric", known_abilities=abilities)

        data = char.model_dump()
        restored = Character.model_validate(data)

        assert restored.known_abilities == abilities

    def test_empty_abilities_round_trip(self) -> None:
        char = Character(name="Aldric")
        data = char.model_dump()
        restored = Character.model_validate(data)

        assert restored.known_abilities == []


# ---------------------------------------------------------------------------
# 6. Character.known_abilities default
# ---------------------------------------------------------------------------


class TestKnownAbilitiesDefault:
    """New character starts with empty abilities list."""

    def test_new_character_empty_abilities(self) -> None:
        char = Character(name="Aldric")
        assert char.known_abilities == []

    def test_is_list_type(self) -> None:
        char = Character(name="Aldric")
        assert isinstance(char.known_abilities, list)

    def test_old_save_without_field_defaults(self) -> None:
        """Loading old save data without known_abilities gets empty list."""
        old_data = {"name": "Aldric", "hp": 10, "max_hp": 10, "level": 1}
        char = Character.model_validate(old_data)
        assert char.known_abilities == []


# ---------------------------------------------------------------------------
# 7. check_affinity_thresholds — tier boundary crossing
# ---------------------------------------------------------------------------


class TestCheckAffinityThresholds:
    """check_affinity_thresholds returns events when progress >= threshold."""

    def test_crosses_tier_0_threshold(self) -> None:
        from sidequest.game.progression import AffinityTierUpEvent, check_affinity_thresholds

        genre_pack = _make_genre_pack()
        char = _make_character(
            affinities=[AffinityState(name="Iron", tier=0, progress=3)],
        )

        events = check_affinity_thresholds(char, genre_pack)

        assert len(events) == 1
        assert isinstance(events[0], AffinityTierUpEvent)
        assert events[0].affinity_name == "Iron"
        assert events[0].old_tier == 0
        assert events[0].new_tier == 1

    def test_below_threshold_no_event(self) -> None:
        from sidequest.game.progression import check_affinity_thresholds

        genre_pack = _make_genre_pack()
        char = _make_character(
            affinities=[AffinityState(name="Iron", tier=0, progress=2)],
        )

        events = check_affinity_thresholds(char, genre_pack)

        assert events == []

    def test_multiple_affinities_both_trigger(self) -> None:
        from sidequest.game.progression import check_affinity_thresholds

        genre_pack = _make_genre_pack()
        char = _make_character(
            affinities=[
                AffinityState(name="Iron", tier=0, progress=5),
                AffinityState(name="Shadow", tier=0, progress=3),
            ],
        )

        events = check_affinity_thresholds(char, genre_pack)

        assert len(events) == 2
        names = {e.affinity_name for e in events}
        assert names == {"Iron", "Shadow"}

    def test_tier_3_does_not_advance(self) -> None:
        """Already at tier 3 (max), no advancement."""
        from sidequest.game.progression import check_affinity_thresholds

        genre_pack = _make_genre_pack()
        char = _make_character(
            affinities=[AffinityState(name="Iron", tier=3, progress=100)],
        )

        events = check_affinity_thresholds(char, genre_pack)

        assert events == []

    def test_progress_reduced_after_tier_up(self) -> None:
        """After tier-up, progress is reduced by the threshold."""
        from sidequest.game.progression import check_affinity_thresholds

        genre_pack = _make_genre_pack()  # thresholds [3, 8, 15]
        char = _make_character(
            affinities=[AffinityState(name="Iron", tier=0, progress=5)],
        )

        check_affinity_thresholds(char, genre_pack)

        aff = char.progression.affinities[0]
        assert aff.tier == 1
        assert aff.progress == 2  # 5 - 3 = 2

    def test_no_progression_returns_empty(self) -> None:
        from sidequest.game.progression import check_affinity_thresholds

        genre_pack = _make_genre_pack(progression=None)
        char = _make_character(
            affinities=[AffinityState(name="Iron", tier=0, progress=10)],
        )

        events = check_affinity_thresholds(char, genre_pack)

        assert events == []


# ---------------------------------------------------------------------------
# 8. Progression event contains new abilities
# ---------------------------------------------------------------------------


class TestProgressionEventContainsAbilities:
    """Tier-up event + update_abilities_on_tier_up yields the abilities gained."""

    def test_tier_up_event_yields_abilities_via_update(self) -> None:
        """The full flow: threshold check -> event -> ability update."""
        from sidequest.game.progression import (
            AffinityTierUpEvent,
            check_affinity_thresholds,
            update_abilities_on_tier_up,
        )

        genre_pack = _make_genre_pack()
        char = _make_character(
            affinities=[AffinityState(name="Iron", tier=0, progress=3)],
            known_abilities=["Power strike", "Shield bash"],
        )

        events = check_affinity_thresholds(char, genre_pack)
        assert len(events) == 1

        new_abilities = update_abilities_on_tier_up(char, events[0], genre_pack)

        assert set(new_abilities) == {"Cleave", "Parry", "Riposte"}
        # All abilities now on character
        expected = ["Power strike", "Shield bash", "Cleave", "Parry", "Riposte"]
        for a in expected:
            assert a in char.known_abilities

    def test_event_has_affinity_metadata(self) -> None:
        """The AffinityTierUpEvent carries the right metadata for downstream use."""
        from sidequest.game.progression import check_affinity_thresholds

        genre_pack = _make_genre_pack()
        char = _make_character(
            name="Brynn",
            affinities=[AffinityState(name="Shadow", tier=0, progress=4)],
        )

        events = check_affinity_thresholds(char, genre_pack)

        evt = events[0]
        assert evt.character_name == "Brynn"
        assert evt.affinity_name == "Shadow"
        assert evt.old_tier == 0
        assert evt.new_tier == 1
        assert isinstance(evt.narration_hint, str)
        assert len(evt.narration_hint) > 0

    def test_multi_tier_flow_accumulates_abilities(self) -> None:
        """Simulate two tier-ups in sequence, abilities accumulate correctly."""
        from sidequest.game.progression import (
            AffinityTierUpEvent,
            check_affinity_thresholds,
            update_abilities_on_tier_up,
        )

        genre_pack = _make_genre_pack()

        # Start at tier 0, push past tier 0 threshold
        char = _make_character(
            affinities=[AffinityState(name="Iron", tier=0, progress=3)],
            known_abilities=["Power strike", "Shield bash"],
        )

        # First tier-up: 0 -> 1
        events_1 = check_affinity_thresholds(char, genre_pack)
        assert len(events_1) == 1
        new_1 = update_abilities_on_tier_up(char, events_1[0], genre_pack)
        assert set(new_1) == {"Cleave", "Parry", "Riposte"}

        # Now push progress past tier 1 threshold (8)
        char.progression.affinities[0].progress = 8
        events_2 = check_affinity_thresholds(char, genre_pack)
        assert len(events_2) == 1
        new_2 = update_abilities_on_tier_up(char, events_2[0], genre_pack)
        assert set(new_2) == {"Whirlwind", "Sundering blow"}

        # All abilities present
        all_expected = [
            "Power strike", "Shield bash",
            "Cleave", "Parry", "Riposte",
            "Whirlwind", "Sundering blow",
        ]
        for a in all_expected:
            assert a in char.known_abilities
