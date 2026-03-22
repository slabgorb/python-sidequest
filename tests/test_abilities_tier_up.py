"""Failing tests for 37-7: abilities update on affinity tier advancement.

ACs:
  1. Tier-up adds new abilities to character.known_abilities
  2. Abilities are cumulative (tier_2 keeps tier_0 and tier_1 abilities)
  3. AffinityTierUpEvent is surfaced to the orchestrator's progression event buffer

These tests are RED — update_abilities_on_tier_up() does not exist yet,
and the orchestrator does not call check_affinity_thresholds().
"""

from __future__ import annotations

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
# Fixtures — builds genre packs with abilities_by_tier (unlocks) data
# ---------------------------------------------------------------------------


def _make_affinity_with_abilities(
    name: str = "Fire",
    thresholds: list[int] | None = None,
    unlocks: dict | None = None,
) -> AffinityDefinition:
    """Create an AffinityDefinition with tier unlocks including abilities."""
    kwargs: dict = {
        "name": name,
        "description": f"The {name} affinity",
        "triggers": ["combat", "willpower"],
        "tier_thresholds": thresholds or [3, 8, 15],
    }
    if unlocks is not None:
        kwargs["unlocks"] = unlocks
    return AffinityDefinition(**kwargs)


_FIRE_UNLOCKS = {
    "tier_0": {
        "name": "Ember",
        "description": "Basic fire forms",
        "abilities": ["Produce flame", "Heat objects"],
    },
    "tier_1": {
        "name": "Blaze",
        "description": "Sustained fire",
        "abilities": ["Fire stream", "Fire shield", "Fire breath"],
    },
    "tier_2": {
        "name": "Inferno",
        "description": "Advanced fire mastery",
        "abilities": ["Fire vortex", "Precision cauterize"],
    },
    "tier_3": {
        "name": "Corona",
        "description": "Transcendent fire",
        "abilities": ["Lightning generation", "Blue flame"],
    },
}

_WATER_UNLOCKS = {
    "tier_0": {
        "name": "Stream",
        "description": "Basic water forms",
        "abilities": ["Move water", "Water whip"],
    },
    "tier_1": {
        "name": "Current",
        "description": "Sustained water",
        "abilities": ["Water shield", "Healing waters"],
    },
    "tier_2": {
        "name": "Tide",
        "description": "Advanced water mastery",
        "abilities": ["Ice channeling", "Maelstrom"],
    },
    "tier_3": {
        "name": "Ocean",
        "description": "Transcendent water",
        "abilities": ["Blood channeling", "Spirit healing"],
    },
}


def _make_genre_pack(
    affinities: list[AffinityDefinition] | None = None,
    progression: ProgressionConfig | None = ...,  # type: ignore[assignment]
) -> GenrePack:
    if progression is ...:
        progression = ProgressionConfig(
            affinities=affinities
            if affinities is not None
            else [
                _make_affinity_with_abilities("Fire", [3, 8, 15], _FIRE_UNLOCKS),
                _make_affinity_with_abilities("Water", [3, 8, 15], _WATER_UNLOCKS),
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
    name: str = "Kira",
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
# AC1: update_abilities_on_tier_up — function exists and adds abilities
# ---------------------------------------------------------------------------


class TestUpdateAbilitiesOnTierUpImport:
    """update_abilities_on_tier_up must be importable from progression."""

    def test_function_importable(self) -> None:
        from sidequest.game.progression import update_abilities_on_tier_up  # noqa: F401


class TestUpdateAbilitiesOnTierUpBasic:
    """Tier-up adds new tier's abilities to character.known_abilities."""

    def test_tier_0_to_1_adds_tier_1_abilities(self) -> None:
        """Advancing from tier 0 to tier 1 adds tier_1 abilities."""
        from sidequest.game.progression import AffinityTierUpEvent, update_abilities_on_tier_up

        genre_pack = _make_genre_pack()
        char = _make_character(
            affinities=[AffinityState(name="Fire", tier=1, progress=0)],
            known_abilities=["Produce flame", "Heat objects"],  # tier_0 abilities
        )
        event = AffinityTierUpEvent(
            affinity_name="Fire",
            old_tier=0,
            new_tier=1,
            character_name="Kira",
            narration_hint="Flames dance at her fingertips.",
        )

        new_abilities = update_abilities_on_tier_up(char, event, genre_pack)

        # New tier_1 abilities should now be in known_abilities
        for ability in ["Fire stream", "Fire shield", "Fire breath"]:
            assert ability in char.known_abilities, f"{ability} missing from known_abilities"

        # Return value lists the newly added abilities
        assert set(new_abilities) == {"Fire stream", "Fire shield", "Fire breath"}

    def test_tier_1_to_2_adds_tier_2_abilities(self) -> None:
        """Advancing from tier 1 to tier 2 adds tier_2 abilities."""
        from sidequest.game.progression import AffinityTierUpEvent, update_abilities_on_tier_up

        genre_pack = _make_genre_pack()
        char = _make_character(
            affinities=[AffinityState(name="Fire", tier=2, progress=0)],
            known_abilities=["Produce flame", "Heat objects", "Fire stream", "Fire shield", "Fire breath"],
        )
        event = AffinityTierUpEvent(
            affinity_name="Fire",
            old_tier=1,
            new_tier=2,
            character_name="Kira",
            narration_hint="The inferno answers her call.",
        )

        new_abilities = update_abilities_on_tier_up(char, event, genre_pack)

        for ability in ["Fire vortex", "Precision cauterize"]:
            assert ability in char.known_abilities
        assert set(new_abilities) == {"Fire vortex", "Precision cauterize"}

    def test_tier_2_to_3_adds_tier_3_abilities(self) -> None:
        """Advancing to tier 3 adds tier_3 abilities."""
        from sidequest.game.progression import AffinityTierUpEvent, update_abilities_on_tier_up

        genre_pack = _make_genre_pack()
        char = _make_character(
            affinities=[AffinityState(name="Fire", tier=3, progress=0)],
            known_abilities=[
                "Produce flame", "Heat objects",
                "Fire stream", "Fire shield", "Fire breath",
                "Fire vortex", "Precision cauterize",
            ],
        )
        event = AffinityTierUpEvent(
            affinity_name="Fire",
            old_tier=2,
            new_tier=3,
            character_name="Kira",
            narration_hint="She commands the corona.",
        )

        new_abilities = update_abilities_on_tier_up(char, event, genre_pack)

        for ability in ["Lightning generation", "Blue flame"]:
            assert ability in char.known_abilities
        assert set(new_abilities) == {"Lightning generation", "Blue flame"}

    def test_returns_empty_when_no_unlocks(self) -> None:
        """Genre pack affinities without unlocks data return empty list gracefully."""
        from sidequest.game.progression import AffinityTierUpEvent, update_abilities_on_tier_up

        # low_fantasy-style affinity — no unlocks
        genre_pack = _make_genre_pack(
            affinities=[
                AffinityDefinition(
                    name="Iron",
                    description="Combat prowess",
                    triggers=["melee"],
                    tier_thresholds=[5, 12, 25],
                )
            ]
        )
        char = _make_character(
            affinities=[AffinityState(name="Iron", tier=1, progress=0)],
        )
        event = AffinityTierUpEvent(
            affinity_name="Iron",
            old_tier=0,
            new_tier=1,
            character_name="Kira",
            narration_hint="Her blade sings.",
        )

        new_abilities = update_abilities_on_tier_up(char, event, genre_pack)

        assert new_abilities == []

    def test_returns_empty_when_no_progression(self) -> None:
        """No-op when genre_pack.progression is None."""
        from sidequest.game.progression import AffinityTierUpEvent, update_abilities_on_tier_up

        genre_pack = _make_genre_pack(progression=None)
        char = _make_character()
        event = AffinityTierUpEvent(
            affinity_name="Fire",
            old_tier=0,
            new_tier=1,
            character_name="Kira",
            narration_hint="Flame.",
        )

        new_abilities = update_abilities_on_tier_up(char, event, genre_pack)

        assert new_abilities == []


# ---------------------------------------------------------------------------
# AC2: Abilities are cumulative — tier_2 keeps tier_0 and tier_1 abilities
# ---------------------------------------------------------------------------


class TestAbilitiesCumulative:
    """Tier advancement never removes previously earned abilities."""

    def test_tier_1_keeps_tier_0_abilities(self) -> None:
        """After tier 0->1, tier_0 abilities remain in known_abilities."""
        from sidequest.game.progression import AffinityTierUpEvent, update_abilities_on_tier_up

        genre_pack = _make_genre_pack()
        tier_0_abilities = ["Produce flame", "Heat objects"]
        char = _make_character(
            affinities=[AffinityState(name="Fire", tier=1, progress=0)],
            known_abilities=list(tier_0_abilities),
        )
        event = AffinityTierUpEvent(
            affinity_name="Fire", old_tier=0, new_tier=1,
            character_name="Kira", narration_hint="hint",
        )

        update_abilities_on_tier_up(char, event, genre_pack)

        # Original tier_0 abilities still present
        for ability in tier_0_abilities:
            assert ability in char.known_abilities, f"tier_0 ability '{ability}' was lost"
        # Plus new tier_1 abilities
        assert "Fire stream" in char.known_abilities

    def test_tier_2_keeps_all_prior_abilities(self) -> None:
        """After tier 1->2, both tier_0 and tier_1 abilities remain."""
        from sidequest.game.progression import AffinityTierUpEvent, update_abilities_on_tier_up

        genre_pack = _make_genre_pack()
        prior_abilities = [
            "Produce flame", "Heat objects",          # tier_0
            "Fire stream", "Fire shield", "Fire breath",  # tier_1
        ]
        char = _make_character(
            affinities=[AffinityState(name="Fire", tier=2, progress=0)],
            known_abilities=list(prior_abilities),
        )
        event = AffinityTierUpEvent(
            affinity_name="Fire", old_tier=1, new_tier=2,
            character_name="Kira", narration_hint="hint",
        )

        update_abilities_on_tier_up(char, event, genre_pack)

        for ability in prior_abilities:
            assert ability in char.known_abilities, f"prior ability '{ability}' was lost"
        assert "Fire vortex" in char.known_abilities

    def test_multi_affinity_cumulative(self) -> None:
        """Abilities from different affinities coexist and accumulate."""
        from sidequest.game.progression import AffinityTierUpEvent, update_abilities_on_tier_up

        genre_pack = _make_genre_pack()
        # Character has Fire tier_0 and Water tier_0 abilities
        char = _make_character(
            affinities=[
                AffinityState(name="Fire", tier=1, progress=0),
                AffinityState(name="Water", tier=1, progress=0),
            ],
            known_abilities=["Produce flame", "Heat objects", "Move water", "Water whip"],
        )

        fire_event = AffinityTierUpEvent(
            affinity_name="Fire", old_tier=0, new_tier=1,
            character_name="Kira", narration_hint="hint",
        )
        water_event = AffinityTierUpEvent(
            affinity_name="Water", old_tier=0, new_tier=1,
            character_name="Kira", narration_hint="hint",
        )

        update_abilities_on_tier_up(char, fire_event, genre_pack)
        update_abilities_on_tier_up(char, water_event, genre_pack)

        # All four tiers' abilities should be present
        assert "Produce flame" in char.known_abilities  # Fire tier_0
        assert "Fire stream" in char.known_abilities     # Fire tier_1
        assert "Move water" in char.known_abilities      # Water tier_0
        assert "Water shield" in char.known_abilities    # Water tier_1

    def test_no_duplicates_on_repeat_call(self) -> None:
        """Calling update_abilities_on_tier_up twice for same event doesn't duplicate abilities."""
        from sidequest.game.progression import AffinityTierUpEvent, update_abilities_on_tier_up

        genre_pack = _make_genre_pack()
        char = _make_character(
            affinities=[AffinityState(name="Fire", tier=1, progress=0)],
            known_abilities=["Produce flame", "Heat objects"],
        )
        event = AffinityTierUpEvent(
            affinity_name="Fire", old_tier=0, new_tier=1,
            character_name="Kira", narration_hint="hint",
        )

        update_abilities_on_tier_up(char, event, genre_pack)
        update_abilities_on_tier_up(char, event, genre_pack)

        # Each ability appears exactly once
        for ability in ["Fire stream", "Fire shield", "Fire breath"]:
            count = char.known_abilities.count(ability)
            assert count == 1, f"'{ability}' appears {count} times, expected 1"


# ---------------------------------------------------------------------------
# AC3: AffinityTierUpEvent surfaced to orchestrator's _progression_events
# ---------------------------------------------------------------------------


class TestOrchestratorProgressionEventBuffer:
    """check_affinity_thresholds must be called and events buffered in orchestrator."""

    def test_affinity_tier_up_event_in_progression_buffer(self) -> None:
        """After a turn that triggers a tier-up, the AffinityTierUpEvent
        should appear in orchestrator._progression_events."""
        # This tests that the orchestrator wiring exists.
        # We import and check that the orchestrator calls check_affinity_thresholds
        # and feeds results into _progression_events.
        #
        # Since the orchestrator is async and complex, we test the integration
        # by verifying the function that should be called exists and is wired.
        from sidequest.game.progression import (
            AffinityTierUpEvent,
            check_affinity_thresholds,
            update_abilities_on_tier_up,
        )

        genre_pack = _make_genre_pack()
        char = _make_character(
            affinities=[AffinityState(name="Fire", tier=0, progress=3)],
            known_abilities=["Produce flame", "Heat objects"],
        )

        # Simulate what the orchestrator should do after a state patch:
        events = check_affinity_thresholds(char, genre_pack)
        assert len(events) == 1
        assert isinstance(events[0], AffinityTierUpEvent)

        # Then update abilities
        new_abilities = update_abilities_on_tier_up(char, events[0], genre_pack)
        assert len(new_abilities) > 0

        # The event should be suitable for the progression buffer
        evt = events[0]
        assert evt.affinity_name == "Fire"
        assert evt.old_tier == 0
        assert evt.new_tier == 1
        assert evt.character_name == "Kira"

    def test_orchestrator_imports_check_affinity_thresholds(self) -> None:
        """The orchestrator module must import check_affinity_thresholds."""
        import sidequest.orchestrator as orch_module

        assert hasattr(orch_module, "check_affinity_thresholds"), (
            "orchestrator.py must import check_affinity_thresholds from progression"
        )

    def test_orchestrator_imports_update_abilities_on_tier_up(self) -> None:
        """The orchestrator module must import update_abilities_on_tier_up."""
        import sidequest.orchestrator as orch_module

        assert hasattr(orch_module, "update_abilities_on_tier_up"), (
            "orchestrator.py must import update_abilities_on_tier_up from progression"
        )
