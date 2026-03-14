"""Player character representation."""

from pydantic import BaseModel


class Character(BaseModel):
    """A player character at the table."""

    name: str
    char_class: str = "Fighter"
    race: str = "Human"
    level: int = 1
    hp: int = 10
    max_hp: int = 10
    ac: int = 10
    inventory: list[str] = []

    def model_post_init(self, __context: object) -> None:
        # Rough HP defaults by class if not set explicitly
        hp_by_class = {
            "Fighter": 10, "Barbarian": 12, "Wizard": 6,
            "Rogue": 8, "Cleric": 8, "Ranger": 10,
            "Paladin": 10, "Bard": 8, "Sorcerer": 6,
            "Warlock": 8, "Druid": 8, "Monk": 8,
        }
        base = hp_by_class.get(self.char_class, 8)
        if self.hp == 10 and self.max_hp == 10:
            self.hp = base * self.level
            self.max_hp = base * self.level
