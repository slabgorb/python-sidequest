"""Unified player character — narrative identity + mechanical stats."""

from pydantic import BaseModel, field_validator

from sidequest.game.narrative_character import NarrativeState, Relationship


class Character(BaseModel):
    """A player character combining narrative identity and mechanical stats."""

    # Narrative identity
    name: str
    description: str = ""
    backstory: str = ""
    personality: str = ""
    relationships: list[Relationship] = []
    narrative_state: NarrativeState = NarrativeState()

    player_name: str = ""

    # Mechanical stats
    char_class: str = "Fighter"
    race: str = "Human"
    level: int = 1
    hp: int = 10
    max_hp: int = 10
    ac: int = 10
    inventory: list[str] = []

    @field_validator("name")
    @classmethod
    def name_must_not_be_blank(cls, v: str) -> str:
        stripped = v.strip()
        if not stripped:
            raise ValueError("name must not be empty")
        return stripped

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
