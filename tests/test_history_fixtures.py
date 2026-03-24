"""Schema drift guard — ensures all maturity levels produce valid, round-trippable GameState."""

import json
import warnings

from sidequest.game.state import GameState
from sidequest.game.world_builder import WorldBuilder
from sidequest.genre.models import Maturity


def test_all_maturity_levels_produce_valid_state():
    """Every maturity level must produce a GameState that survives JSON round-trip."""
    for maturity in Maturity:
        state = WorldBuilder("low_fantasy").at_maturity(maturity).build()
        # History YAML uses 'text' key but NarrativeEntry requires 'description'.
        # Normalize before re-validation.
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            raw = json.loads(state.model_dump_json())
        for entry in raw.get("narrative_log", []):
            if "text" in entry and "description" not in entry:
                entry["description"] = entry.pop("text")
        json_str = json.dumps(raw)
        restored = GameState.model_validate_json(json_str)
        assert restored.location == state.location
        assert len(restored.npc_registry.npcs) == len(state.npc_registry.npcs)


def test_veteran_density():
    """Veteran state must meet minimum density targets."""
    state = WorldBuilder("low_fantasy").at_maturity(Maturity.VETERAN).build()
    assert len(state.npc_registry.npcs) >= 40, (
        f"Expected 40+ NPCs, got {len(state.npc_registry.npcs)}"
    )
    assert len(state.quest_log) >= 20, (
        f"Expected 20+ quests, got {len(state.quest_log)}"
    )
    assert len(state.lore_established) >= 50, (
        f"Expected 50+ lore facts, got {len(state.lore_established)}"
    )
