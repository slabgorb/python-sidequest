"""Failing tests for 24-4: milestone tracking, level-up flow, and AI adjudication.

These tests are RED — sidequest/game/progression.py does not exist yet.
"""

from __future__ import annotations

import pytest

from sidequest.game.character import Character, ProgressionState
from sidequest.genre.models import GenrePack, Lore, PackMeta, ProgressionConfig, PromptExtensions, RulesConfig


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


def _make_genre_pack(
    milestones_per_level: int = 3,
    max_level: int = 5,
    milestone_categories: list[str] | None = None,
) -> GenrePack:
    return GenrePack(
        meta=PackMeta(name="Test Pack", version="1.0", description="test"),
        lore=Lore(world_name="Testworld"),
        rules=RulesConfig(
            default_hp=8,
            class_hp_bases={"Fighter": 10, "Barbarian": 12, "Wizard": 6, "Rogue": 8, "Cleric": 8, "Ranger": 10},
        ),
        prompts=PromptExtensions(),
        progression=ProgressionConfig(
            milestones_per_level=milestones_per_level,
            max_level=max_level,
            milestone_categories=milestone_categories or ["survival", "discovery", "connection"],
        ),
    )


def _make_character(
    char_class: str = "Fighter",
    level: int = 1,
    hp: int | None = None,
    max_hp: int | None = None,
    milestone_count: int = 0,
) -> Character:
    char = Character(name="Test Hero", char_class=char_class, level=level)
    if hp is not None:
        char.hp = hp
    if max_hp is not None:
        char.max_hp = max_hp
    char.progression.milestone_count = milestone_count
    return char


# ---------------------------------------------------------------------------
# Import test — the module must exist for any test to pass
# ---------------------------------------------------------------------------


def test_progression_module_importable() -> None:
    """progression.py must exist and export required symbols."""
    from sidequest.game.progression import (  # noqa: F401
        LevelUpEvent,
        check_milestone_level_up,
        record_milestone,
    )


# ---------------------------------------------------------------------------
# LevelUpEvent dataclass
# ---------------------------------------------------------------------------


def test_level_up_event_fields() -> None:
    """LevelUpEvent must carry old_level, new_level, hp_delta, stat_point."""
    from sidequest.game.progression import LevelUpEvent

    evt = LevelUpEvent(old_level=1, new_level=2, hp_delta=10, stat_point=1)
    assert evt.old_level == 1
    assert evt.new_level == 2
    assert evt.hp_delta == 10
    assert evt.stat_point == 1


# ---------------------------------------------------------------------------
# record_milestone
# ---------------------------------------------------------------------------


def test_record_milestone_appends_formatted_string() -> None:
    """record_milestone appends 'category:justification' to char.progression.milestones."""
    from sidequest.game.progression import record_milestone

    char = _make_character()
    genre_pack = _make_genre_pack()
    record_milestone(char, "survival", "Escaped the Irongate dungeon", genre_pack)
    assert char.progression.milestones[-1] == "survival:Escaped the Irongate dungeon"


def test_record_milestone_increments_count() -> None:
    """record_milestone increments milestone_count by exactly 1 per call."""
    from sidequest.game.progression import record_milestone

    char = _make_character()
    genre_pack = _make_genre_pack()
    assert char.progression.milestone_count == 0
    record_milestone(char, "survival", "Escaped the dungeon", genre_pack)
    assert char.progression.milestone_count == 1
    record_milestone(char, "discovery", "Found the ancient map", genre_pack)
    assert char.progression.milestone_count == 2


def test_record_milestone_empty_justification_still_records() -> None:
    """Empty justification records as 'category:' — no silent drop."""
    from sidequest.game.progression import record_milestone

    char = _make_character()
    genre_pack = _make_genre_pack()
    record_milestone(char, "survival", "", genre_pack)
    assert char.progression.milestones[-1] == "survival:"


def test_record_milestone_invalid_category_raises() -> None:
    """Unknown category raises ValueError listing valid categories."""
    from sidequest.game.progression import record_milestone

    char = _make_character()
    genre_pack = _make_genre_pack()
    with pytest.raises(ValueError, match="survival|discovery|connection"):
        record_milestone(char, "badcategory", "Some event", genre_pack)


def test_record_milestone_at_max_level_skips_level_up_check() -> None:
    """At max level, milestone is still recorded but no level-up mutation occurs."""
    from sidequest.game.progression import record_milestone

    genre_pack = _make_genre_pack(milestones_per_level=1, max_level=3)
    char = _make_character(level=3, milestone_count=0)
    initial_level = char.level

    record_milestone(char, "survival", "Survived the final boss", genre_pack)

    # Milestone was recorded
    assert len(char.progression.milestones) == 1
    # Level did NOT change
    assert char.level == initial_level


# ---------------------------------------------------------------------------
# check_milestone_level_up
# ---------------------------------------------------------------------------


def test_check_level_up_below_threshold_returns_none() -> None:
    """Returns None when milestone_count < milestones_per_level."""
    from sidequest.game.progression import check_milestone_level_up

    genre_pack = _make_genre_pack(milestones_per_level=3)
    for count in (0, 1, 2):
        char = _make_character(milestone_count=count)
        result = check_milestone_level_up(char, genre_pack)
        assert result is None, f"Expected None at count={count}, got {result}"


def test_check_level_up_at_threshold_returns_event() -> None:
    """Returns LevelUpEvent when milestone_count >= milestones_per_level."""
    from sidequest.game.progression import LevelUpEvent, check_milestone_level_up

    genre_pack = _make_genre_pack(milestones_per_level=3)
    char = _make_character(milestone_count=3)
    result = check_milestone_level_up(char, genre_pack)
    assert isinstance(result, LevelUpEvent)


def test_check_level_up_increments_level() -> None:
    """Level increments by 1 on level-up."""
    from sidequest.game.progression import check_milestone_level_up

    genre_pack = _make_genre_pack(milestones_per_level=3)
    char = _make_character(level=1, milestone_count=3)
    check_milestone_level_up(char, genre_pack)
    assert char.level == 2


def test_check_level_up_resets_milestone_count() -> None:
    """milestone_count resets to 0 after level-up."""
    from sidequest.game.progression import check_milestone_level_up

    genre_pack = _make_genre_pack(milestones_per_level=3)
    char = _make_character(milestone_count=3)
    check_milestone_level_up(char, genre_pack)
    assert char.progression.milestone_count == 0


def test_check_level_up_recalculates_hp_fighter() -> None:
    """Fighter at level 1→2: max_hp goes 10→20, hp gains delta (10)."""
    from sidequest.game.progression import check_milestone_level_up

    genre_pack = _make_genre_pack(milestones_per_level=3)
    char = _make_character(char_class="Fighter", level=1, hp=10, max_hp=10, milestone_count=3)
    check_milestone_level_up(char, genre_pack)
    assert char.max_hp == 20
    assert char.hp == 20


def test_check_level_up_hp_delta_not_full_heal() -> None:
    """Character at 6/10 HP leveling up gains the delta (10), not healed to full."""
    from sidequest.game.progression import check_milestone_level_up

    genre_pack = _make_genre_pack(milestones_per_level=3)
    # Fighter base HP is 10/level; at level 1: max=10; level 2: max=20, delta=10
    char = _make_character(char_class="Fighter", level=1, hp=6, max_hp=10, milestone_count=3)
    check_milestone_level_up(char, genre_pack)
    assert char.max_hp == 20
    assert char.hp == 16  # 6 + delta(10)


def test_check_level_up_hp_capped_at_new_max() -> None:
    """HP cannot exceed new max_hp after level-up."""
    from sidequest.game.progression import check_milestone_level_up

    genre_pack = _make_genre_pack(milestones_per_level=3)
    # Fighter at full HP (10/10); delta=10; new hp=20=new max. Already checked above.
    # Verify hp clamped if somehow above new max (defensive)
    char = _make_character(char_class="Fighter", level=1, hp=10, max_hp=10, milestone_count=3)
    check_milestone_level_up(char, genre_pack)
    assert char.hp <= char.max_hp


def test_check_level_up_unknown_class_defaults_to_8() -> None:
    """Class not in hp_by_class defaults to base 8 (matches model_post_init logic)."""
    from sidequest.game.progression import check_milestone_level_up

    genre_pack = _make_genre_pack(milestones_per_level=3)
    # Use a class not in hp_by_class; manually set HP to match base 8 at level 1
    char = Character(name="Weird Hero", char_class="Mystic", level=1)
    char.hp = 8
    char.max_hp = 8
    char.progression.milestone_count = 3

    check_milestone_level_up(char, genre_pack)
    # base=8, level 1→2: max_hp=16, delta=8
    assert char.max_hp == 16
    assert char.hp == 16


def test_check_level_up_at_max_level_returns_none() -> None:
    """Returns None and does not mutate when already at max_level."""
    from sidequest.game.progression import check_milestone_level_up

    genre_pack = _make_genre_pack(milestones_per_level=3, max_level=5)
    char = _make_character(level=5, milestone_count=3)
    result = check_milestone_level_up(char, genre_pack)
    assert result is None
    assert char.level == 5  # no mutation


def test_check_level_up_no_double_level_per_call() -> None:
    """A single call to check_milestone_level_up only levels up once even with high count."""
    from sidequest.game.progression import check_milestone_level_up

    genre_pack = _make_genre_pack(milestones_per_level=3)
    char = _make_character(level=1, milestone_count=9)  # 3x threshold
    check_milestone_level_up(char, genre_pack)
    assert char.level == 2  # only one level-up per call


def test_check_level_up_event_old_new_level() -> None:
    """LevelUpEvent carries correct old_level and new_level."""
    from sidequest.game.progression import LevelUpEvent, check_milestone_level_up

    genre_pack = _make_genre_pack(milestones_per_level=3)
    char = _make_character(level=2, milestone_count=3)
    result = check_milestone_level_up(char, genre_pack)
    assert isinstance(result, LevelUpEvent)
    assert result.old_level == 2
    assert result.new_level == 3


def test_check_level_up_event_hp_delta() -> None:
    """LevelUpEvent.hp_delta equals the HP increase."""
    from sidequest.game.progression import LevelUpEvent, check_milestone_level_up

    genre_pack = _make_genre_pack(milestones_per_level=3)
    # Fighter: base=10, level 1→2, delta=10
    char = _make_character(char_class="Fighter", level=1, hp=10, max_hp=10, milestone_count=3)
    result = check_milestone_level_up(char, genre_pack)
    assert isinstance(result, LevelUpEvent)
    assert result.hp_delta == 10


def test_check_level_up_no_progression_config_returns_none() -> None:
    """Returns None gracefully when genre_pack.progression is None."""
    from sidequest.game.progression import check_milestone_level_up

    genre_pack = GenrePack(
        meta=PackMeta(name="Old Pack", version="0.1", description="legacy"),
        lore=Lore(world_name="Old World"),
        rules=RulesConfig(
            default_hp=8,
            class_hp_bases={"Fighter": 10, "Barbarian": 12, "Wizard": 6, "Rogue": 8, "Cleric": 8, "Ranger": 10},
        ),
        prompts=PromptExtensions(),
        progression=None,
    )
    char = _make_character(milestone_count=5)
    result = check_milestone_level_up(char, genre_pack)
    assert result is None
