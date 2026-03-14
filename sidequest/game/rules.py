"""D&D 5e rules reference — lightweight lookup helpers for agents."""

import random


def roll(notation: str) -> tuple[list[int], int]:
    """Roll dice from standard notation like '2d6+3'.

    Returns (individual_rolls, total).
    """
    modifier = 0
    if "+" in notation:
        notation, mod_str = notation.split("+")
        modifier = int(mod_str)
    elif "-" in notation:
        notation, mod_str = notation.split("-")
        modifier = -int(mod_str)

    count_str, sides_str = notation.lower().split("d")
    count = int(count_str) if count_str else 1
    sides = int(sides_str)

    rolls = [random.randint(1, sides) for _ in range(count)]
    return rolls, sum(rolls) + modifier


def ability_check(modifier: int, dc: int) -> tuple[int, bool]:
    """Make a d20 ability check. Returns (roll_total, success)."""
    _, total = roll("1d20")
    total += modifier
    return total, total >= dc


def attack_roll(attack_bonus: int, target_ac: int) -> tuple[int, bool, bool]:
    """Make an attack roll. Returns (total, hit, critical)."""
    rolls, _ = roll("1d20")
    natural = rolls[0]
    total = natural + attack_bonus
    critical = natural == 20
    hit = critical or total >= target_ac
    return total, hit, critical


# Common DCs for reference
DC_EASY = 10
DC_MEDIUM = 15
DC_HARD = 20
DC_VERY_HARD = 25
DC_NEARLY_IMPOSSIBLE = 30
