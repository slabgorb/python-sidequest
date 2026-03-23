"""Tests for GenrePack.achievements typed field (story 32-12).

Verifies the AchievementDef list is a first-class field on GenrePack,
replacing the previous getattr workaround.
"""

from __future__ import annotations

from sidequest.genre.models import (
    AchievementDef,
    GenrePack,
    Lore,
    PackMeta,
    PromptExtensions,
    RulesConfig,
)


def _minimal_pack(**kwargs) -> GenrePack:
    return GenrePack(
        meta=PackMeta(name="test", version="1.0.0", description="Test"),
        lore=Lore(world_name="Testworld"),
        rules=RulesConfig(),
        prompts=PromptExtensions(),
        **kwargs,
    )


SAMPLE = AchievementDef(
    id="a1",
    name="Test Achievement",
    description="desc",
    trope_id="t1",
    trigger_status="activated",
)


class TestAchievementsField:
    def test_defaults_to_empty_list(self):
        pack = _minimal_pack()
        assert pack.achievements == []

    def test_accepts_achievement_list(self):
        pack = _minimal_pack(achievements=[SAMPLE])
        assert len(pack.achievements) == 1
        assert pack.achievements[0].id == "a1"

    def test_field_in_model_fields(self):
        assert "achievements" in GenrePack.model_fields

    def test_serialization_roundtrip(self):
        pack = _minimal_pack(achievements=[SAMPLE])
        data = pack.model_dump()
        assert len(data["achievements"]) == 1
        restored = GenrePack(**data)
        assert restored.achievements[0].id == "a1"

    def test_empty_achievements_serializes(self):
        pack = _minimal_pack()
        data = pack.model_dump()
        assert data["achievements"] == []

    def test_achievement_def_has_expected_fields(self):
        assert "id" in AchievementDef.model_fields
        assert "name" in AchievementDef.model_fields
        assert "trope_id" in AchievementDef.model_fields
        assert "trigger_status" in AchievementDef.model_fields
        assert "emoji" in AchievementDef.model_fields
