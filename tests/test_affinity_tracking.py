"""Failing tests for 24-5: affinity tracking — tier advancement, initialization, narration.

These tests are RED — sidequest/game/progression.py exists but does not yet export
AffinityTierUpEvent, initialize_affinities, or check_affinity_thresholds.
All tests are expected to fail at import until GREEN phase.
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
# Fixtures
# ---------------------------------------------------------------------------


def _make_affinity(
    name: str = "Shadow",
    thresholds: list[int] | None = None,
    tier_narration_hints: list[str] | None = None,
) -> AffinityDefinition:
    kwargs: dict = {
        "name": name,
        "description": f"The {name} affinity",
        "triggers": ["sneaking", "hiding"],
        "tier_thresholds": thresholds or [3, 8, 15],
    }
    if tier_narration_hints is not None:
        kwargs["tier_narration_hints"] = tier_narration_hints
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
                _make_affinity("Shadow", [3, 8, 15]),
                _make_affinity("Iron", [5, 12, 20]),
            ],
            milestone_categories=["survival", "discovery"],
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
    name: str = "Test Hero",
    affinities: list[AffinityState] | None = None,
) -> Character:
    char = Character(name=name)
    if affinities is not None:
        char.progression.affinities = affinities
    return char


# ---------------------------------------------------------------------------
# Import test — new symbols must exist in progression.py
# ---------------------------------------------------------------------------


def test_affinity_symbols_importable() -> None:
    """AffinityTierUpEvent, initialize_affinities, check_affinity_thresholds must be exported."""
    from sidequest.game.progression import (  # noqa: F401
        AffinityTierUpEvent,
        check_affinity_thresholds,
        initialize_affinities,
    )


# ---------------------------------------------------------------------------
# AffinityTierUpEvent dataclass / model
# ---------------------------------------------------------------------------


def test_affinity_tier_up_event_fields() -> None:
    """AffinityTierUpEvent must have character_name, affinity_name, old_tier, new_tier, narration_hint."""
    from sidequest.game.progression import AffinityTierUpEvent

    evt = AffinityTierUpEvent(
        character_name="Kira",
        affinity_name="Shadow",
        old_tier=0,
        new_tier=1,
        narration_hint="Her movements have grown quieter.",
    )
    assert evt.character_name == "Kira"
    assert evt.affinity_name == "Shadow"
    assert evt.old_tier == 0
    assert evt.new_tier == 1
    assert evt.narration_hint == "Her movements have grown quieter."


# ---------------------------------------------------------------------------
# initialize_affinities
# ---------------------------------------------------------------------------


def test_initialize_affinities_seeds_from_genre_pack() -> None:
    """Empty character gets one AffinityState per genre pack affinity."""
    from sidequest.game.progression import initialize_affinities

    genre_pack = _make_genre_pack(
        affinities=[
            _make_affinity("Shadow", [3, 8, 15]),
            _make_affinity("Iron", [5, 12, 20]),
            _make_affinity("Lore", [4, 10, 18]),
        ]
    )
    char = _make_character()
    assert char.progression.affinities == []

    initialize_affinities(char, genre_pack)

    assert len(char.progression.affinities) == 3
    names = {a.name for a in char.progression.affinities}
    assert names == {"Shadow", "Iron", "Lore"}


def test_initialize_affinities_sets_tier_zero_progress_zero() -> None:
    """All initialized affinities start at tier=0, progress=0."""
    from sidequest.game.progression import initialize_affinities

    genre_pack = _make_genre_pack()
    char = _make_character()
    initialize_affinities(char, genre_pack)

    for aff in char.progression.affinities:
        assert aff.tier == 0, f"{aff.name} tier should be 0, got {aff.tier}"
        assert aff.progress == 0, f"{aff.name} progress should be 0, got {aff.progress}"


def test_initialize_affinities_idempotent() -> None:
    """Calling initialize_affinities twice does not duplicate or reset entries."""
    from sidequest.game.progression import initialize_affinities

    genre_pack = _make_genre_pack()
    char = _make_character()
    initialize_affinities(char, genre_pack)
    # Simulate some progress to verify it isn't reset on second call
    char.progression.affinities[0].progress = 2
    char.progression.affinities[0].tier = 1

    initialize_affinities(char, genre_pack)

    assert len(char.progression.affinities) == 2
    shadow = next(a for a in char.progression.affinities if a.name == "Shadow")
    assert shadow.progress == 2, "Second call should not reset progress"
    assert shadow.tier == 1, "Second call should not reset tier"


def test_initialize_affinities_no_progression_config_noop() -> None:
    """initialize_affinities is a no-op when genre_pack.progression is None."""
    from sidequest.game.progression import initialize_affinities

    genre_pack = _make_genre_pack(progression=None)
    char = _make_character()
    initialize_affinities(char, genre_pack)  # must not raise

    assert char.progression.affinities == []


def test_initialize_affinities_empty_affinity_list_noop() -> None:
    """initialize_affinities with zero genre pack affinities leaves character list empty."""
    from sidequest.game.progression import initialize_affinities

    genre_pack = _make_genre_pack(affinities=[])
    char = _make_character()
    initialize_affinities(char, genre_pack)

    assert char.progression.affinities == []


# ---------------------------------------------------------------------------
# check_affinity_thresholds — no tier-up cases
# ---------------------------------------------------------------------------


def test_check_thresholds_below_threshold_returns_empty() -> None:
    """Progress below threshold for next tier returns empty list and no mutation."""
    from sidequest.game.progression import check_affinity_thresholds

    genre_pack = _make_genre_pack(affinities=[_make_affinity("Shadow", [3, 8, 15])])
    char = _make_character(
        affinities=[AffinityState(name="Shadow", tier=0, progress=2)]
    )

    result = check_affinity_thresholds(char, genre_pack)

    assert result == []
    assert char.progression.affinities[0].tier == 0
    assert char.progression.affinities[0].progress == 2


def test_check_thresholds_no_affinities_returns_empty() -> None:
    """Character with no affinities returns empty list."""
    from sidequest.game.progression import check_affinity_thresholds

    genre_pack = _make_genre_pack()
    char = _make_character(affinities=[])

    result = check_affinity_thresholds(char, genre_pack)
    assert result == []


def test_check_thresholds_no_progression_config_returns_empty() -> None:
    """Returns empty list gracefully when genre_pack.progression is None."""
    from sidequest.game.progression import check_affinity_thresholds

    genre_pack = _make_genre_pack(progression=None)
    char = _make_character(
        affinities=[AffinityState(name="Shadow", tier=0, progress=10)]
    )

    result = check_affinity_thresholds(char, genre_pack)
    assert result == []


# ---------------------------------------------------------------------------
# check_affinity_thresholds — tier-up cases
# ---------------------------------------------------------------------------


def test_check_thresholds_at_threshold_advances_tier() -> None:
    """Progress exactly at threshold → tier advances by 1."""
    from sidequest.game.progression import check_affinity_thresholds

    genre_pack = _make_genre_pack(affinities=[_make_affinity("Shadow", [3, 8, 15])])
    char = _make_character(
        affinities=[AffinityState(name="Shadow", tier=0, progress=3)]
    )

    result = check_affinity_thresholds(char, genre_pack)

    assert len(result) == 1
    assert result[0].affinity_name == "Shadow"
    assert result[0].old_tier == 0
    assert result[0].new_tier == 1


def test_check_thresholds_at_threshold_resets_progress_to_zero() -> None:
    """Progress exactly at threshold → progress resets to 0 after tier-up."""
    from sidequest.game.progression import check_affinity_thresholds

    genre_pack = _make_genre_pack(affinities=[_make_affinity("Shadow", [3, 8, 15])])
    char = _make_character(
        affinities=[AffinityState(name="Shadow", tier=0, progress=3)]
    )

    check_affinity_thresholds(char, genre_pack)

    assert char.progression.affinities[0].progress == 0


def test_check_thresholds_progress_carries_over_excess() -> None:
    """Progress exceeding threshold carries remainder after tier-up."""
    from sidequest.game.progression import check_affinity_thresholds

    genre_pack = _make_genre_pack(affinities=[_make_affinity("Shadow", [3, 8, 15])])
    char = _make_character(
        affinities=[AffinityState(name="Shadow", tier=0, progress=5)]  # exceeds 3
    )

    check_affinity_thresholds(char, genre_pack)

    assert char.progression.affinities[0].tier == 1
    assert char.progression.affinities[0].progress == 2  # 5 - 3 = 2


def test_check_thresholds_progress_boundary_below_does_not_advance() -> None:
    """Progress at threshold - 1 → no tier-up."""
    from sidequest.game.progression import check_affinity_thresholds

    genre_pack = _make_genre_pack(affinities=[_make_affinity("Shadow", [3, 8, 15])])
    char = _make_character(
        affinities=[AffinityState(name="Shadow", tier=0, progress=2)]  # one short
    )

    result = check_affinity_thresholds(char, genre_pack)

    assert result == []
    assert char.progression.affinities[0].tier == 0


def test_check_thresholds_tier_up_event_carries_character_name() -> None:
    """AffinityTierUpEvent includes the character's name."""
    from sidequest.game.progression import check_affinity_thresholds

    genre_pack = _make_genre_pack(affinities=[_make_affinity("Shadow", [3, 8, 15])])
    char = Character(name="Lyra")
    char.progression.affinities = [AffinityState(name="Shadow", tier=0, progress=3)]

    result = check_affinity_thresholds(char, genre_pack)

    assert len(result) == 1
    assert result[0].character_name == "Lyra"


# ---------------------------------------------------------------------------
# Tier 3 (Master) cap
# ---------------------------------------------------------------------------


def test_check_thresholds_tier_3_cap_no_advancement() -> None:
    """Character already at tier 3 produces no tier-up event."""
    from sidequest.game.progression import check_affinity_thresholds

    genre_pack = _make_genre_pack(affinities=[_make_affinity("Shadow", [3, 8, 15])])
    char = _make_character(
        affinities=[AffinityState(name="Shadow", tier=3, progress=99)]
    )

    result = check_affinity_thresholds(char, genre_pack)

    assert result == []
    assert char.progression.affinities[0].tier == 3


def test_check_thresholds_tier_3_progress_unchanged_or_clamped() -> None:
    """At tier 3, progress does not increment further (stays as-is or clamped)."""
    from sidequest.game.progression import check_affinity_thresholds

    genre_pack = _make_genre_pack(affinities=[_make_affinity("Shadow", [3, 8, 15])])
    char = _make_character(
        affinities=[AffinityState(name="Shadow", tier=3, progress=50)]
    )

    check_affinity_thresholds(char, genre_pack)

    # Progress should not grow beyond its pre-call value at cap
    assert char.progression.affinities[0].progress <= 50


# ---------------------------------------------------------------------------
# Multiple affinities can tier-up in one call
# ---------------------------------------------------------------------------


def test_check_thresholds_multiple_affinities_tier_up() -> None:
    """Multiple affinities reaching threshold in one call all fire tier-up events."""
    from sidequest.game.progression import check_affinity_thresholds

    genre_pack = _make_genre_pack(
        affinities=[
            _make_affinity("Shadow", [3, 8, 15]),
            _make_affinity("Iron", [5, 12, 20]),
            _make_affinity("Lore", [4, 10, 18]),
        ]
    )
    char = _make_character(
        affinities=[
            AffinityState(name="Shadow", tier=0, progress=3),  # at threshold
            AffinityState(name="Iron", tier=0, progress=2),    # below threshold
            AffinityState(name="Lore", tier=0, progress=4),    # at threshold
        ]
    )

    result = check_affinity_thresholds(char, genre_pack)

    assert len(result) == 2
    event_names = {e.affinity_name for e in result}
    assert event_names == {"Shadow", "Lore"}


def test_check_thresholds_mixed_tiers_multi_affinity() -> None:
    """Affinities at different tier levels all evaluate independently."""
    from sidequest.game.progression import check_affinity_thresholds

    genre_pack = _make_genre_pack(
        affinities=[
            _make_affinity("Shadow", [3, 8, 15]),
            _make_affinity("Iron", [5, 12, 20]),
        ]
    )
    char = _make_character(
        affinities=[
            AffinityState(name="Shadow", tier=1, progress=8),  # tier 1 → 2 threshold=8
            AffinityState(name="Iron", tier=2, progress=20),   # tier 2 → 3 threshold=20
        ]
    )

    result = check_affinity_thresholds(char, genre_pack)

    assert len(result) == 2
    shadow_evt = next(e for e in result if e.affinity_name == "Shadow")
    iron_evt = next(e for e in result if e.affinity_name == "Iron")
    assert shadow_evt.old_tier == 1 and shadow_evt.new_tier == 2
    assert iron_evt.old_tier == 2 and iron_evt.new_tier == 3


# ---------------------------------------------------------------------------
# Narration hint in tier-up event
# ---------------------------------------------------------------------------


def test_check_thresholds_narration_hint_is_string() -> None:
    """AffinityTierUpEvent.narration_hint is a non-empty string."""
    from sidequest.game.progression import check_affinity_thresholds

    genre_pack = _make_genre_pack(affinities=[_make_affinity("Shadow", [3, 8, 15])])
    char = _make_character(
        affinities=[AffinityState(name="Shadow", tier=0, progress=3)]
    )

    result = check_affinity_thresholds(char, genre_pack)

    assert len(result) == 1
    assert isinstance(result[0].narration_hint, str)
    assert len(result[0].narration_hint) > 0


def test_check_thresholds_narration_hint_uses_tier_narration_hints_when_present() -> None:
    """When AffinityDefinition has tier_narration_hints, the matching tier hint is used."""
    from sidequest.game.progression import check_affinity_thresholds

    hints = [
        "She moves like a ghost now.",         # 0→1
        "Even silence seems to follow her.",   # 1→2
        "She is one with the dark.",           # 2→3
    ]
    genre_pack = _make_genre_pack(
        affinities=[_make_affinity("Shadow", [3, 8, 15], tier_narration_hints=hints)]
    )
    char = _make_character(
        affinities=[AffinityState(name="Shadow", tier=0, progress=3)]
    )

    result = check_affinity_thresholds(char, genre_pack)

    assert len(result) == 1
    assert result[0].narration_hint == hints[0]


def test_check_thresholds_narration_hint_fallback_when_no_hints() -> None:
    """When no tier_narration_hints, falls back to generic template referencing character name."""
    from sidequest.game.progression import check_affinity_thresholds

    genre_pack = _make_genre_pack(
        affinities=[_make_affinity("Shadow", [3, 8, 15], tier_narration_hints=None)]
    )
    char = Character(name="Dara")
    char.progression.affinities = [AffinityState(name="Shadow", tier=0, progress=3)]

    result = check_affinity_thresholds(char, genre_pack)

    assert len(result) == 1
    # Fallback must mention the character name and be a non-empty string
    assert "Dara" in result[0].narration_hint
