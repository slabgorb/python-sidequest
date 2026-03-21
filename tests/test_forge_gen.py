"""Tests for forge generation pipeline — JSON extraction and LLM response parsing."""

import json
from unittest.mock import MagicMock, patch

import pytest

from sidequest.forge_gen import (
    _extract_json,
    generate_legends,
    generate_lore,
)
from sidequest.genre.models import (
    CultureConfig,
    GenrePack,
    Lore,
    PackMeta,
    PromptExtensions,
    RulesConfig,
)


def _genre_pack():
    return GenrePack(
        meta=PackMeta(name="Test", version="1.0.0", description="Test", min_sidequest_version="0.1.0"),
        lore=Lore(world_name="Test"),
        rules=RulesConfig(tone="gritty", lethality="high", magic_level="low"),
        prompts=PromptExtensions(),
        cultures=[
            CultureConfig(name="Brevonne", description="River folk"),
            CultureConfig(name="Nordmark", description="Mountain clans"),
        ],
    )


class TestExtractJson:
    def test_plain_json(self):
        data = _extract_json('[{"name": "test"}]')
        assert data == [{"name": "test"}]

    def test_json_in_code_fence(self):
        text = '```json\n[{"name": "test"}]\n```'
        data = _extract_json(text)
        assert data == [{"name": "test"}]

    def test_json_in_plain_code_fence(self):
        text = '```\n{"key": "value"}\n```'
        data = _extract_json(text)
        assert data == {"key": "value"}

    def test_json_with_surrounding_text(self):
        """Plain JSON without code fences should parse directly."""
        text = '[{"name": "The Sundering", "era": "800 years ago", "summary": "test"}]'
        data = _extract_json(text)
        assert len(data) == 1


class TestGenerateLegends:
    @patch("sidequest.forge_gen._call_claude")
    def test_parses_legend_response(self, mock_claude):
        mock_claude.return_value = json.dumps([
            {
                "name": "The Sundering",
                "era": "800 years ago",
                "summary": "A mage split the world.",
                "cultural_impact": "Trust is scarce.",
                "affected_cultures": ["Brevonne"],
                "faction_grudges": [{"from": "A", "to": "B", "reason": "war"}],
                "lost_arts": ["teleportation"],
                "monuments": ["The Rift"],
                "terrain_scars": [
                    {"type": "rift", "name": "The Great Divide", "description": "A canyon."}
                ],
            },
            {
                "name": "The Plague of Ash",
                "era": "300 years ago",
                "summary": "A volcanic winter killed half the population.",
                "terrain_scars": [],
            },
        ])

        legends = generate_legends(_genre_pack(), "TONE: dark", "Test World", count=2)
        assert len(legends) == 2
        assert legends[0].name == "The Sundering"
        assert len(legends[0].terrain_scars) == 1
        assert legends[0].terrain_scars[0].type == "rift"
        assert legends[1].name == "The Plague of Ash"

    @patch("sidequest.forge_gen._call_claude")
    def test_handles_code_fenced_response(self, mock_claude):
        mock_claude.return_value = '```json\n[{"name": "Event", "era": "ago", "summary": "stuff"}]\n```'
        legends = generate_legends(_genre_pack(), "", "Test")
        assert len(legends) == 1


class TestGenerateLore:
    @patch("sidequest.forge_gen._call_claude")
    def test_parses_lore_response(self, mock_claude):
        mock_claude.return_value = json.dumps({
            "history": "A troubled land.",
            "geography": "Mountains and rivers.",
            "cosmology": "The gods are silent.",
            "factions": [
                {"name": "The Guild", "description": "Merchants.", "disposition": "wary"},
                {"name": "The Order", "description": "Knights.", "disposition": "hostile"},
            ],
        })

        from sidequest.genre.models import Legend

        legends = [Legend(name="Test", era="ago", summary="stuff")]
        lore = generate_lore(_genre_pack(), "TONE: balanced", "Test World", legends)

        assert lore.world_name == "Test World"
        assert lore.history == "A troubled land."
        assert len(lore.factions) == 2
        assert lore.factions[0].name == "The Guild"
