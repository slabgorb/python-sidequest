"""Tests for AbilityDefinition model — experience descriptions in genre voice.

Story 62-1: AbilityDefinition model
TDD RED phase — these tests should FAIL until implementation is complete.

Acceptance criteria:
  AC1: AbilityDefinition model with name, experience, limits fields
  AC2: Unlock schema accepts both plain string and dict format
  AC3: resolve_abilities() populates rich ability data when available
  AC4: Plain string abilities continue to work unchanged
  AC5: Character model stores and serializes ability details
  AC6: All existing genre packs load without error
"""

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from sidequest.game.character import Character


# ---------------------------------------------------------------------------
# AC1: AbilityDefinition model with name, experience, limits fields
# ---------------------------------------------------------------------------


class TestAbilityDefinitionModel:
    """AC1: AbilityDefinition is a Pydantic model with name, experience, limits."""

    def test_import_exists(self):
        """AbilityDefinition can be imported from genre models."""
        from sidequest.genre.models import AbilityDefinition

        assert AbilityDefinition is not None

    def test_minimal_construction_name_only(self):
        """name is required; experience and limits default to empty string."""
        from sidequest.genre.models import AbilityDefinition

        ad = AbilityDefinition(name="Shield Bash")
        assert ad.name == "Shield Bash"
        assert ad.experience == ""
        assert ad.limits == ""

    def test_full_construction(self):
        """All fields can be set explicitly."""
        from sidequest.genre.models import AbilityDefinition

        ad = AbilityDefinition(
            name="Root Bond",
            experience="You feel the root network beneath your feet pulse with warmth.",
            limits="Works only on natural ground — stone floors and metal decks are dead zones.",
        )
        assert ad.name == "Root Bond"
        assert "pulse" in ad.experience
        assert "stone floors" in ad.limits

    def test_name_is_required(self):
        """AbilityDefinition without name raises ValidationError."""
        from sidequest.genre.models import AbilityDefinition

        with pytest.raises(ValidationError):
            AbilityDefinition()  # type: ignore[call-arg]

    def test_model_dump_shape(self):
        """model_dump returns dict with all three fields."""
        from sidequest.genre.models import AbilityDefinition

        ad = AbilityDefinition(name="Fire Breath", experience="Heat rises from your core.", limits="")
        dumped = ad.model_dump()
        assert dumped == {
            "name": "Fire Breath",
            "experience": "Heat rises from your core.",
            "limits": "",
        }

    def test_roundtrip_serialization(self):
        """AbilityDefinition survives JSON roundtrip."""
        from sidequest.genre.models import AbilityDefinition

        original = AbilityDefinition(
            name="Tremor Sense",
            experience="The ground speaks in vibrations only you can hear.",
            limits="Rain and heavy footfall create confusing noise.",
        )
        json_str = original.model_dump_json()
        restored = AbilityDefinition.model_validate_json(json_str)
        assert restored.name == original.name
        assert restored.experience == original.experience
        assert restored.limits == original.limits

    def test_empty_experience_and_limits_are_valid(self):
        """Empty strings for experience and limits are explicitly valid — backward compat."""
        from sidequest.genre.models import AbilityDefinition

        ad = AbilityDefinition(name="Lockpick")
        assert ad.experience == ""
        assert ad.limits == ""


# ---------------------------------------------------------------------------
# AC2: Unlock schema accepts both plain string and dict format
# ---------------------------------------------------------------------------


class TestUnlockSchemaBackwardCompat:
    """AC2: TierUnlock.abilities accepts both plain strings and AbilityDefinition dicts."""

    def test_plain_string_abilities_still_work(self):
        """Existing format: abilities as list[str] continues to parse."""
        from sidequest.genre.models import TierUnlock

        unlock = TierUnlock(
            name="Ember",
            description="Basic fire forms",
            abilities=["Produce flame", "Heat objects by touch"],
        )
        # Plain strings should still be accessible
        assert len(unlock.abilities) == 2

    def test_dict_format_abilities_parse(self):
        """New format: abilities as list[dict] with name/experience/limits."""
        from sidequest.genre.models import TierUnlock

        unlock = TierUnlock(
            name="Ember",
            description="Basic fire forms",
            abilities=[
                {
                    "name": "Produce flame",
                    "experience": "Heat rises from your palm.",
                    "limits": "Extinguishes in rain.",
                },
                "Heat objects by touch",  # mixed: dict and plain string
            ],
        )
        assert len(unlock.abilities) == 2

    def test_mixed_format_preserves_all_entries(self):
        """A mix of plain strings and rich dicts should all be preserved."""
        from sidequest.genre.models import AbilityDefinition, TierUnlock

        unlock = TierUnlock(
            name="Stone",
            description="Basic earth",
            abilities=[
                "Root stance",
                {"name": "Tremor Sense", "experience": "Ground speaks.", "limits": "Not on water."},
            ],
        )
        # All entries should be accessible
        assert len(unlock.abilities) == 2

    def test_rich_ability_has_experience_field(self):
        """When a dict-format ability is parsed, experience is accessible."""
        from sidequest.genre.models import AbilityDefinition, TierUnlock

        unlock = TierUnlock(
            name="Blaze",
            description="Sustained fire",
            abilities=[
                {
                    "name": "Fire stream",
                    "experience": "The flame pours from you like a living river.",
                    "limits": "Exhausting — more than ten seconds and your arms shake.",
                },
            ],
        )
        # The ability should be resolvable to AbilityDefinition with experience
        ability = unlock.abilities[0]
        if isinstance(ability, AbilityDefinition):
            assert ability.experience != ""
            assert ability.limits != ""
        elif isinstance(ability, dict):
            assert ability["experience"] != ""
        else:
            # If it's a string, this test should fail — dict input should preserve richness
            assert isinstance(ability, (dict, AbilityDefinition)), (
                f"Expected dict or AbilityDefinition, got {type(ability)}"
            )


# ---------------------------------------------------------------------------
# AC3: resolve_abilities() populates rich ability data when available
# ---------------------------------------------------------------------------


class TestResolveAbilitiesRich:
    """AC3: resolve_abilities() returns/populates rich ability data."""

    def _make_genre_pack_with_rich_abilities(self):
        """Helper: build a minimal genre pack with rich AbilityDefinition entries."""
        from sidequest.genre.models import (
            AbilityDefinition,
            AffinityDefinition,
            GenrePack,
            Lore,
            ProgressionConfig,
            Rules,
            TierUnlock,
        )

        tier_unlock = TierUnlock(
            name="Ember",
            description="Basic fire",
            abilities=[
                {
                    "name": "Produce flame",
                    "experience": "Heat rises from your core like a second heartbeat.",
                    "limits": "Rain kills it. So does panic.",
                },
            ],
        )
        affinity = AffinityDefinition(
            name="Fire",
            description="Fire mastery",
            triggers=["fire actions"],
            tier_thresholds=[5, 12, 25],
            unlocks={"tier_0": tier_unlock},
        )
        progression = ProgressionConfig(affinities=[affinity])
        return GenrePack(
            name="test_genre",
            genre="test",
            description="test",
            lore=Lore(world_name="Test", summary="Test world"),
            rules=Rules(tone_keywords=[]),
            progression=progression,
        )

    def test_resolve_abilities_returns_rich_data(self):
        """When genre pack has rich abilities, resolve_abilities should return them."""
        from sidequest.game.character import AffinityState, ProgressionState
        from sidequest.game.progression import resolve_abilities

        genre_pack = self._make_genre_pack_with_rich_abilities()
        char = Character(
            name="Testa",
            progression=ProgressionState(
                affinities=[AffinityState(name="Fire", tier=0, progress=0)]
            ),
        )
        resolve_abilities(char, genre_pack)
        # Character should have ability data — not just bare strings
        assert len(char.known_abilities) >= 1
        # The resolved ability should carry experience data somehow
        # (either as AbilityDefinition objects or via a parallel field)
        has_rich_data = False
        for ability in char.known_abilities:
            if hasattr(ability, "experience") or (
                isinstance(ability, dict) and "experience" in ability
            ):
                has_rich_data = True
                break
        # If known_abilities stores rich objects, this passes.
        # If it's still just strings, check for a parallel field.
        if not has_rich_data and hasattr(char, "known_ability_details"):
            has_rich_data = len(char.known_ability_details) > 0
        assert has_rich_data, (
            "resolve_abilities must populate rich ability data (experience/limits) "
            "either in known_abilities or a parallel field"
        )


# ---------------------------------------------------------------------------
# AC4: Plain string abilities continue to work unchanged
# ---------------------------------------------------------------------------


class TestPlainStringBackwardCompat:
    """AC4: Plain string abilities continue to work exactly as before."""

    def _make_genre_pack_with_plain_abilities(self):
        """Helper: genre pack with current-format plain string abilities."""
        from sidequest.genre.models import (
            AffinityDefinition,
            GenrePack,
            Lore,
            ProgressionConfig,
            Rules,
            TierUnlock,
        )

        tier_unlock = TierUnlock(
            name="Stone",
            description="Basic earth",
            abilities=["Root stance", "Tremor sense", "Move loose earth"],
        )
        affinity = AffinityDefinition(
            name="Earth",
            description="Earth mastery",
            triggers=["earth actions"],
            tier_thresholds=[5, 12, 25],
            unlocks={"tier_0": tier_unlock},
        )
        progression = ProgressionConfig(affinities=[affinity])
        return GenrePack(
            name="test_genre",
            genre="test",
            description="test",
            lore=Lore(world_name="Test", summary="Test world"),
            rules=Rules(tone_keywords=[]),
            progression=progression,
        )

    def test_plain_string_abilities_resolve(self):
        """Plain string abilities still populate known_abilities."""
        from sidequest.game.character import AffinityState, ProgressionState
        from sidequest.game.progression import resolve_abilities

        genre_pack = self._make_genre_pack_with_plain_abilities()
        char = Character(
            name="Testa",
            progression=ProgressionState(
                affinities=[AffinityState(name="Earth", tier=0, progress=0)]
            ),
        )
        resolve_abilities(char, genre_pack)
        # Should have the three abilities
        ability_names = []
        for a in char.known_abilities:
            if isinstance(a, str):
                ability_names.append(a)
            elif hasattr(a, "name"):
                ability_names.append(a.name)
        assert "Root stance" in ability_names
        assert "Tremor sense" in ability_names
        assert "Move loose earth" in ability_names

    def test_no_progression_returns_empty(self):
        """Genre pack with no progression config returns empty abilities."""
        from sidequest.genre.models import GenrePack, Lore, Rules
        from sidequest.game.progression import resolve_abilities

        genre_pack = GenrePack(
            name="test_genre",
            genre="test",
            description="test",
            lore=Lore(world_name="Test", summary="Test world"),
            rules=Rules(tone_keywords=[]),
            progression=None,
        )
        char = Character(name="Testa")
        resolve_abilities(char, genre_pack)
        assert char.known_abilities == []


# ---------------------------------------------------------------------------
# AC5: Character model stores and serializes ability details
# ---------------------------------------------------------------------------


class TestCharacterAbilityStorage:
    """AC5: Character model stores and serializes rich ability data."""

    def test_character_known_abilities_accepts_strings(self):
        """Backward compat: known_abilities still accepts plain strings."""
        char = Character(name="Testa", known_abilities=["Shield Bash", "Root Bond"])
        assert len(char.known_abilities) == 2

    def test_character_stores_rich_ability_data(self):
        """Character must store rich ability data (AbilityDefinition or parallel field)."""
        from sidequest.genre.models import AbilityDefinition

        rich_ability = AbilityDefinition(
            name="Shield Bash",
            experience="Your arm remembers the motion before your mind does.",
            limits="Only works with a shield equipped — bare arms just bruise.",
        )
        # Either known_abilities accepts AbilityDefinition objects...
        try:
            char = Character(name="Testa", known_abilities=[rich_ability])
            stored = char.known_abilities[0]
            assert hasattr(stored, "experience") or isinstance(stored, dict)
        except (ValidationError, TypeError):
            # ...or there's a parallel field for rich data
            char = Character(name="Testa")
            assert hasattr(char, "known_ability_details"), (
                "Character must have either known_abilities accepting AbilityDefinition "
                "or a known_ability_details field"
            )
            char.known_ability_details.append(rich_ability)
            assert len(char.known_ability_details) == 1

    def test_character_ability_data_survives_json_roundtrip(self):
        """Rich ability data must survive Character serialization."""
        from sidequest.genre.models import AbilityDefinition

        rich_ability = AbilityDefinition(
            name="Root Bond",
            experience="The roots reach back when you reach down.",
            limits="Stone floors are dead — no roots, no bond.",
        )
        # Build character with rich data
        char = Character(name="Testa")

        # Try to store via known_abilities or parallel field
        if hasattr(char, "known_ability_details"):
            char.known_ability_details.append(rich_ability)
            json_str = char.model_dump_json()
            restored = Character.model_validate_json(json_str)
            assert len(restored.known_ability_details) == 1
            detail = restored.known_ability_details[0]
            if isinstance(detail, dict):
                assert detail["name"] == "Root Bond"
                assert detail["experience"] != ""
            else:
                assert detail.name == "Root Bond"
                assert detail.experience != ""
        else:
            # If known_abilities accepts rich objects
            char.known_abilities = [rich_ability]  # type: ignore[list-item]
            json_str = char.model_dump_json()
            restored = Character.model_validate_json(json_str)
            ability = restored.known_abilities[0]
            if isinstance(ability, str):
                pytest.fail(
                    "Rich ability was serialized as bare string — experience data lost"
                )
            assert hasattr(ability, "experience") or isinstance(ability, dict)


# ---------------------------------------------------------------------------
# AC6: All existing genre packs load without error
# ---------------------------------------------------------------------------


class TestExistingGenrePacksLoad:
    """AC6: All existing genre packs continue to load with the new schema."""

    def _genre_pack_dirs(self) -> list[Path]:
        """Find all genre pack directories."""
        packs_dir = Path(__file__).parent.parent / "genre_packs"
        return [d for d in packs_dir.iterdir() if d.is_dir() and (d / "genre.yaml").exists()]

    def test_at_least_one_genre_pack_exists(self):
        """Sanity: we have genre packs to test against."""
        dirs = self._genre_pack_dirs()
        assert len(dirs) > 0, "No genre packs found — test infrastructure broken"

    @pytest.mark.parametrize("pack_name", [
        "low_fantasy",
        "mutant_wasteland",
        "elemental_harmony",
        "neon_dystopia",
    ])
    def test_genre_pack_loads_without_error(self, pack_name: str):
        """Each existing genre pack must load without ValidationError."""
        from sidequest.genre.loader import GenrePackLoader

        packs_dir = Path(__file__).parent.parent / "genre_packs"
        pack_dir = packs_dir / pack_name
        if not pack_dir.exists():
            pytest.skip(f"Genre pack {pack_name} not present")

        loader = GenrePackLoader(packs_dir)
        genre_pack = loader.load(pack_name)
        assert genre_pack.name is not None

    def test_low_fantasy_progression_loads(self):
        """low_fantasy progression.yaml (no unlocks/abilities) loads cleanly."""
        from sidequest.genre.loader import GenrePackLoader

        packs_dir = Path(__file__).parent.parent / "genre_packs"
        loader = GenrePackLoader(packs_dir)
        gp = loader.load("low_fantasy")
        assert gp.progression is not None
        assert len(gp.progression.affinities) > 0

    def test_elemental_harmony_abilities_load(self):
        """elemental_harmony has abilities in progression — they must parse."""
        from sidequest.genre.loader import GenrePackLoader

        packs_dir = Path(__file__).parent.parent / "genre_packs"
        if not (packs_dir / "elemental_harmony").exists():
            pytest.skip("elemental_harmony not present")

        loader = GenrePackLoader(packs_dir)
        gp = loader.load("elemental_harmony")
        assert gp.progression is not None
        # Find Fire affinity and check it has abilities
        fire_aff = None
        for aff in gp.progression.affinities:
            if aff.name == "Fire":
                fire_aff = aff
                break
        assert fire_aff is not None, "elemental_harmony should have Fire affinity"
        tier_0 = fire_aff.unlocks.get("tier_0")
        assert tier_0 is not None, "Fire affinity should have tier_0 unlock"
        assert len(tier_0.abilities) > 0, "Fire tier_0 should have abilities"


# ---------------------------------------------------------------------------
# Edge cases and rule-enforcement tests
# ---------------------------------------------------------------------------


class TestEdgeCases:
    """Edge cases that the Igors have seen go wrong before."""

    def test_ability_definition_with_only_name_is_minimal(self):
        """An ability with just a name (no experience/limits) is valid — migration path."""
        from sidequest.genre.models import AbilityDefinition

        ad = AbilityDefinition(name="Shield Bash")
        assert ad.name == "Shield Bash"
        assert ad.experience == ""
        assert ad.limits == ""

    def test_empty_name_is_rejected(self):
        """Empty string name should be rejected — abilities must be identifiable."""
        from sidequest.genre.models import AbilityDefinition

        with pytest.raises(ValidationError):
            AbilityDefinition(name="")

    def test_ability_definition_equality_by_name(self):
        """Two AbilityDefinitions with same name but different experience are not equal."""
        from sidequest.genre.models import AbilityDefinition

        a = AbilityDefinition(name="Fire Breath", experience="Hot.")
        b = AbilityDefinition(name="Fire Breath", experience="Very hot.")
        # They should NOT be considered equal — experience matters
        assert a != b

    def test_tier_unlock_empty_abilities(self):
        """TierUnlock with empty abilities list is valid."""
        from sidequest.genre.models import TierUnlock

        unlock = TierUnlock(name="Dormant", description="Nothing yet", abilities=[])
        assert unlock.abilities == []

    def test_character_with_no_abilities_is_valid(self):
        """Character with empty known_abilities is the default state."""
        char = Character(name="Newbie")
        assert char.known_abilities == []
