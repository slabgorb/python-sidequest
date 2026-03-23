"""Tests for save/reload game state — full round-trip persist/restore.

Story 7-11: Save and reload game state
TDD RED phase — these tests should FAIL until implementation is complete.

Acceptance criteria:
  AC1: GameState.save() persists all fields to JSON file
  AC2: GameState.load() restores complete state from JSON file
  AC3: Round-trip preserves agent_sessions, combat.active_effects,
       NPC attitudes, character relationships/goals
  AC4: Corrupt/truncated save files produce clear error, don't crash
"""

import json
from pathlib import Path

import pytest

from sidequest.game.character import Character
from sidequest.game.narrative_character import NarrativeState, Relationship
from sidequest.game.npc import NPC, NPCRegistry
from sidequest.game.state import CombatState, GameState


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _rich_game_state() -> GameState:
    """Build a GameState with every field populated for round-trip tests."""
    return GameState(
        characters=[
            Character(
                name="Kael",
                char_class="Ranger",
                race="Elf",
                level=3,
                hp=24,
                max_hp=30,
                ac=14,
                description="A silent tracker",
                backstory="Raised by wolves, literally",
                personality="Stoic and watchful",
                inventory=["Longbow", "Rope", "Rations"],
                relationships=[
                    Relationship(target="Mira", description="Childhood friend"),
                    Relationship(target="Thane", description="Reluctant ally"),
                ],
                narrative_state=NarrativeState(
                    situation="Tracking a beast through the Thornwood",
                    emotional_state="Focused",
                    goals=["Find the beast's lair", "Protect the village"],
                ),
            ),
            Character(
                name="Mira",
                char_class="Wizard",
                race="Human",
                level=3,
                hp=12,
                max_hp=18,
                ac=11,
                personality="Curious and reckless",
                relationships=[
                    Relationship(target="Kael", description="Protective older friend"),
                ],
                narrative_state=NarrativeState(
                    situation="Deciphering an ancient scroll",
                    emotional_state="Excited",
                    goals=["Master fire magic", "Uncover her lineage"],
                ),
                inventory=["Spellbook", "Wand", "Ink"],
            ),
        ],
        npc_registry=NPCRegistry(
            npcs=[
                NPC(
                    id="npc-barkeep",
                    name="Old Tom",
                    role="barkeep",
                    description="A grizzled innkeeper",
                    personality="Gruff but generous",
                    backstory="Former adventurer",
                    dialogue_quirks=["Spits into a mug", "Calls everyone 'friend'"],
                    disposition=15,
                    attitude="friendly",
                    inventory=["Ale keg", "Broom"],
                ),
                NPC(
                    id="npc-thief",
                    name="Shadowfinger",
                    role="thief",
                    disposition=-20,
                    attitude="hostile",
                    stats={"dexterity": 18, "stealth": 16},
                ),
                NPC(
                    id="npc-guard",
                    name="Sergeant Halwick",
                    role="guard",
                    disposition=0,
                    attitude="neutral",
                    level=4,
                    hp=30,
                    max_hp=30,
                    ac=16,
                ),
            ]
        ),
        location="The Thornwood Crossing",
        time_of_day="twilight",
        quest_log={
            "beast_hunt": "active",
            "stolen_amulet": "completed",
            "village_defence": "pending",
        },
        notes=[
            "The beast leaves claw marks on oak trees",
            "Old Tom hinted at a hidden passage",
        ],
        narrative_log=[
            {"timestamp": "T1", "description": "Party departed the village"},
            {"timestamp": "T2", "description": "Encountered a wounded deer"},
        ],
        combat=CombatState(
            in_combat=True,
            turn_order=["Kael", "Shadowfinger", "Mira"],
            current_turn="Kael",
            available_actions=["attack", "dodge", "cast_spell"],
            enemies=[
                {"name": "Shadowfinger", "hp": 15, "max_hp": 15, "ac": 14},
                {"name": "Wolf", "hp": 8, "max_hp": 8, "ac": 12},
            ],
            round_number=3,
            active_effects=[
                {"name": "Bless", "target": "Kael", "duration": 2, "source": "Mira"},
                {"name": "Poison", "target": "Mira", "duration": 1, "source": "Shadowfinger"},
            ],
        ),
        agent_sessions={
            "narrator": "sess-narrator-abc123",
            "combat": "sess-combat-def456",
            "npc": "sess-npc-ghi789",
            "world_state": "sess-ws-jkl012",
        },
    )


# ---------------------------------------------------------------------------
# AC1: GameState.save() persists ALL fields to JSON file
# ---------------------------------------------------------------------------


class TestSavePersistsAllFields:
    """AC1: save() must persist every field, not just the basics."""

    def test_save_persists_agent_sessions(self, tmp_path: Path):
        state = GameState(agent_sessions={"narrator": "sess-abc", "combat": "sess-def"})
        save_path = tmp_path / "state.json"
        state.save(save_path)
        data = json.loads(save_path.read_text())
        assert data["agent_sessions"] == {"narrator": "sess-abc", "combat": "sess-def"}

    def test_save_persists_combat_active_effects(self, tmp_path: Path):
        effects = [
            {"name": "Shield", "target": "Kael", "duration": 3, "source": "Mira"},
            {"name": "Haste", "target": "Mira", "duration": 1, "source": "Kael"},
        ]
        state = GameState(combat=CombatState(active_effects=effects))
        save_path = tmp_path / "state.json"
        state.save(save_path)
        data = json.loads(save_path.read_text())
        assert data["combat"]["active_effects"] == effects

    def test_save_persists_npc_registry(self, tmp_path: Path):
        registry = NPCRegistry(
            npcs=[
                NPC(id="npc-1", name="Greta", role="merchant", attitude="friendly"),
                NPC(id="npc-2", name="Vex", role="assassin", attitude="hostile"),
            ]
        )
        state = GameState(npc_registry=registry)
        save_path = tmp_path / "state.json"
        state.save(save_path)
        data = json.loads(save_path.read_text())
        npcs = data["npc_registry"]["npcs"]
        assert len(npcs) == 2
        assert npcs[0]["name"] == "Greta"
        assert npcs[0]["attitude"] == "friendly"
        assert npcs[1]["attitude"] == "hostile"

    def test_save_persists_narrative_log(self, tmp_path: Path):
        state = GameState(
            narrative_log=[
                {"timestamp": "T1", "description": "A door creaked open"},
                {"timestamp": "T2", "description": "Footsteps echoed"},
            ]
        )
        save_path = tmp_path / "state.json"
        state.save(save_path)
        data = json.loads(save_path.read_text())
        assert len(data["narrative_log"]) == 2
        assert data["narrative_log"][0]["description"] == "A door creaked open"

    def test_save_persists_character_relationships(self, tmp_path: Path):
        char = Character(
            name="Zan",
            relationships=[
                Relationship(target="Bria", description="Sworn enemy"),
                Relationship(target="Cael", description="Mentor"),
            ],
        )
        state = GameState(characters=[char])
        save_path = tmp_path / "state.json"
        state.save(save_path)
        data = json.loads(save_path.read_text())
        rels = data["characters"][0]["relationships"]
        assert len(rels) == 2
        assert rels[0]["target"] == "Bria"
        assert rels[1]["description"] == "Mentor"

    def test_save_persists_character_goals(self, tmp_path: Path):
        char = Character(
            name="Lena",
            narrative_state=NarrativeState(
                goals=["Avenge her father", "Find the lost tome"]
            ),
        )
        state = GameState(characters=[char])
        save_path = tmp_path / "state.json"
        state.save(save_path)
        data = json.loads(save_path.read_text())
        goals = data["characters"][0]["narrative_state"]["goals"]
        assert goals == ["Avenge her father", "Find the lost tome"]

    def test_save_persists_full_combat_state(self, tmp_path: Path):
        combat = CombatState(
            in_combat=True,
            turn_order=["A", "B", "C"],
            current_turn="B",
            available_actions=["attack", "flee"],
            enemies=[{"name": "Goblin", "hp": 5, "max_hp": 5}],
            round_number=7,
            active_effects=[{"name": "Rage", "target": "A", "duration": 3, "source": "A"}],
        )
        state = GameState(combat=combat)
        save_path = tmp_path / "state.json"
        state.save(save_path)
        data = json.loads(save_path.read_text())
        c = data["combat"]
        assert c["in_combat"] is True
        assert c["turn_order"] == ["A", "B", "C"]
        assert c["current_turn"] == "B"
        assert c["round_number"] == 7
        assert len(c["active_effects"]) == 1

    def test_save_excludes_on_message_callback(self, tmp_path: Path):
        """The on_message callback is excluded=True and must not appear in JSON."""
        state = GameState(on_message=lambda msg: None)
        save_path = tmp_path / "state.json"
        state.save(save_path)
        data = json.loads(save_path.read_text())
        assert "on_message" not in data


# ---------------------------------------------------------------------------
# AC2: GameState.load() restores COMPLETE state from JSON file
# ---------------------------------------------------------------------------


class TestLoadRestoresCompleteState:
    """AC2: load() must restore every field back to proper types."""

    def test_load_restores_agent_sessions(self, tmp_path: Path):
        sessions = {"narrator": "sess-abc", "combat": "sess-def"}
        state = GameState(agent_sessions=sessions)
        save_path = tmp_path / "state.json"
        state.save(save_path)
        restored = GameState.load(save_path)
        assert restored.agent_sessions == sessions

    def test_load_restores_combat_state_type(self, tmp_path: Path):
        state = GameState(combat=CombatState(in_combat=True, round_number=5))
        save_path = tmp_path / "state.json"
        state.save(save_path)
        restored = GameState.load(save_path)
        assert isinstance(restored.combat, CombatState)
        assert restored.combat.in_combat is True
        assert restored.combat.round_number == 5

    def test_load_restores_npc_registry_type(self, tmp_path: Path):
        registry = NPCRegistry(
            npcs=[NPC(id="npc-1", name="Jan", role="innkeeper", attitude="neutral")]
        )
        state = GameState(npc_registry=registry)
        save_path = tmp_path / "state.json"
        state.save(save_path)
        restored = GameState.load(save_path)
        assert isinstance(restored.npc_registry, NPCRegistry)
        assert len(restored.npc_registry.npcs) == 1
        assert isinstance(restored.npc_registry.npcs[0], NPC)

    def test_load_restores_character_types(self, tmp_path: Path):
        state = GameState(
            characters=[
                Character(
                    name="Zara",
                    relationships=[Relationship(target="X", description="Friend")],
                    narrative_state=NarrativeState(goals=["Win"]),
                )
            ]
        )
        save_path = tmp_path / "state.json"
        state.save(save_path)
        restored = GameState.load(save_path)
        char = restored.characters[0]
        assert isinstance(char, Character)
        assert isinstance(char.relationships[0], Relationship)
        assert isinstance(char.narrative_state, NarrativeState)

    def test_load_restores_npc_stats_dict(self, tmp_path: Path):
        npc = NPC(
            id="npc-1",
            name="Gareth",
            role="blacksmith",
            stats={"strength": 16, "constitution": 14},
        )
        state = GameState(npc_registry=NPCRegistry(npcs=[npc]))
        save_path = tmp_path / "state.json"
        state.save(save_path)
        restored = GameState.load(save_path)
        assert restored.npc_registry.npcs[0].stats == {
            "strength": 16,
            "constitution": 14,
        }

    def test_load_on_message_is_none(self, tmp_path: Path):
        """on_message is excluded from JSON; restored state should have None."""
        state = GameState(on_message=lambda msg: None)
        save_path = tmp_path / "state.json"
        state.save(save_path)
        restored = GameState.load(save_path)
        assert restored.on_message is None


# ---------------------------------------------------------------------------
# AC3: Round-trip preserves deep nested fields
# ---------------------------------------------------------------------------


class TestRoundTripDeepFields:
    """AC3: Round-trip preserves agent_sessions, combat.active_effects,
    NPC attitudes, character relationships/goals."""

    def test_round_trip_agent_sessions(self, tmp_path: Path):
        sessions = {
            "narrator": "sess-narrator-abc123",
            "combat": "sess-combat-def456",
            "npc": "sess-npc-ghi789",
            "world_state": "sess-ws-jkl012",
        }
        state = GameState(agent_sessions=sessions)
        save_path = tmp_path / "state.json"
        state.save(save_path)
        restored = GameState.load(save_path)
        assert restored.agent_sessions == sessions

    def test_round_trip_combat_active_effects(self, tmp_path: Path):
        from sidequest.game.combat_models import ActiveEffect
        effects = [
            ActiveEffect(name="Bless", target="Kael", duration=2, source="Mira"),
            ActiveEffect(name="Poison", target="Mira", duration=1, source="Shadowfinger"),
            ActiveEffect(name="Shield of Faith", target="Kael", duration=10, source="Kael"),
        ]
        state = GameState(combat=CombatState(active_effects=effects))
        save_path = tmp_path / "state.json"
        state.save(save_path)
        restored = GameState.load(save_path)
        assert restored.combat.active_effects == effects

    def test_round_trip_npc_attitudes(self, tmp_path: Path):
        registry = NPCRegistry(
            npcs=[
                NPC(
                    id="npc-1",
                    name="Ally",
                    role="guard",
                    attitude="friendly",
                    disposition=15,
                ),
                NPC(
                    id="npc-2",
                    name="Enemy",
                    role="bandit",
                    attitude="hostile",
                    disposition=-25,
                ),
                NPC(
                    id="npc-3",
                    name="Bystander",
                    role="peasant",
                    attitude="neutral",
                    disposition=0,
                ),
            ]
        )
        state = GameState(npc_registry=registry)
        save_path = tmp_path / "state.json"
        state.save(save_path)
        restored = GameState.load(save_path)
        npcs = {n.name: n for n in restored.npc_registry.npcs}
        assert npcs["Ally"].attitude == "friendly"
        assert npcs["Ally"].disposition == 15
        assert npcs["Enemy"].attitude == "hostile"
        assert npcs["Enemy"].disposition == -25
        assert npcs["Bystander"].attitude == "neutral"

    def test_round_trip_character_relationships(self, tmp_path: Path):
        char = Character(
            name="Kael",
            relationships=[
                Relationship(target="Mira", description="Childhood friend"),
                Relationship(target="Thane", description="Reluctant ally"),
                Relationship(target="Shadowfinger", description="Sworn enemy"),
            ],
        )
        state = GameState(characters=[char])
        save_path = tmp_path / "state.json"
        state.save(save_path)
        restored = GameState.load(save_path)
        rels = restored.characters[0].relationships
        assert len(rels) == 3
        assert rels[0].target == "Mira"
        assert rels[0].description == "Childhood friend"
        assert rels[2].target == "Shadowfinger"

    def test_round_trip_character_goals(self, tmp_path: Path):
        char = Character(
            name="Mira",
            narrative_state=NarrativeState(
                situation="Studying ancient runes",
                emotional_state="Anxious",
                goals=[
                    "Master fire magic",
                    "Uncover her lineage",
                    "Survive the Thornwood",
                ],
            ),
        )
        state = GameState(characters=[char])
        save_path = tmp_path / "state.json"
        state.save(save_path)
        restored = GameState.load(save_path)
        ns = restored.characters[0].narrative_state
        assert ns.situation == "Studying ancient runes"
        assert ns.emotional_state == "Anxious"
        assert ns.goals == [
            "Master fire magic",
            "Uncover her lineage",
            "Survive the Thornwood",
        ]

    def test_round_trip_full_state_equality(self, tmp_path: Path):
        """The big one: every field populated, save, reload, compare."""
        original = _rich_game_state()
        save_path = tmp_path / "state.json"
        original.save(save_path)
        restored = GameState.load(save_path)

        # Top-level scalars
        assert restored.location == original.location
        assert restored.time_of_day == original.time_of_day

        # Collections
        assert restored.quest_log == original.quest_log
        assert restored.notes == original.notes
        assert restored.narrative_log == original.narrative_log
        assert restored.agent_sessions == original.agent_sessions

        # Combat — full deep comparison
        assert restored.combat.in_combat == original.combat.in_combat
        assert restored.combat.turn_order == original.combat.turn_order
        assert restored.combat.current_turn == original.combat.current_turn
        assert restored.combat.available_actions == original.combat.available_actions
        assert restored.combat.enemies == original.combat.enemies
        assert restored.combat.round_number == original.combat.round_number
        assert restored.combat.active_effects == original.combat.active_effects

        # Characters
        assert len(restored.characters) == len(original.characters)
        for orig_char, rest_char in zip(original.characters, restored.characters):
            assert rest_char.name == orig_char.name
            assert rest_char.char_class == orig_char.char_class
            assert rest_char.race == orig_char.race
            assert rest_char.level == orig_char.level
            assert rest_char.hp == orig_char.hp
            assert rest_char.max_hp == orig_char.max_hp
            assert rest_char.ac == orig_char.ac
            assert rest_char.inventory == orig_char.inventory
            assert rest_char.personality == orig_char.personality
            assert rest_char.backstory == orig_char.backstory
            # Relationships
            assert len(rest_char.relationships) == len(orig_char.relationships)
            for orig_rel, rest_rel in zip(
                orig_char.relationships, rest_char.relationships
            ):
                assert rest_rel.target == orig_rel.target
                assert rest_rel.description == orig_rel.description
            # Narrative state
            assert (
                rest_char.narrative_state.situation
                == orig_char.narrative_state.situation
            )
            assert (
                rest_char.narrative_state.emotional_state
                == orig_char.narrative_state.emotional_state
            )
            assert rest_char.narrative_state.goals == orig_char.narrative_state.goals

        # NPC registry
        assert len(restored.npc_registry.npcs) == len(original.npc_registry.npcs)
        for orig_npc, rest_npc in zip(
            original.npc_registry.npcs, restored.npc_registry.npcs
        ):
            assert rest_npc.id == orig_npc.id
            assert rest_npc.name == orig_npc.name
            assert rest_npc.role == orig_npc.role
            assert rest_npc.attitude == orig_npc.attitude
            assert rest_npc.disposition == orig_npc.disposition
            assert rest_npc.inventory == orig_npc.inventory
            assert rest_npc.stats == orig_npc.stats

    def test_round_trip_npc_dialogue_quirks(self, tmp_path: Path):
        npc = NPC(
            id="npc-1",
            name="Mumbles",
            role="hermit",
            dialogue_quirks=["Talks to invisible cat", "Ends sentences with 'yes yes'"],
        )
        state = GameState(npc_registry=NPCRegistry(npcs=[npc]))
        save_path = tmp_path / "state.json"
        state.save(save_path)
        restored = GameState.load(save_path)
        assert restored.npc_registry.npcs[0].dialogue_quirks == [
            "Talks to invisible cat",
            "Ends sentences with 'yes yes'",
        ]

    def test_round_trip_npc_ids_preserved(self, tmp_path: Path):
        """NPC IDs must survive round-trip — not regenerated on load."""
        npc = NPC(id="fixed-id-123", name="Keeper", role="librarian")
        state = GameState(npc_registry=NPCRegistry(npcs=[npc]))
        save_path = tmp_path / "state.json"
        state.save(save_path)
        restored = GameState.load(save_path)
        assert restored.npc_registry.npcs[0].id == "fixed-id-123"

    def test_round_trip_empty_collections(self, tmp_path: Path):
        """Empty lists and dicts must survive round-trip, not become None."""
        state = GameState(
            characters=[],
            quest_log={},
            notes=[],
            narrative_log=[],
            agent_sessions={},
            combat=CombatState(
                turn_order=[],
                available_actions=[],
                enemies=[],
                active_effects=[],
            ),
            npc_registry=NPCRegistry(npcs=[]),
        )
        save_path = tmp_path / "state.json"
        state.save(save_path)
        restored = GameState.load(save_path)
        assert restored.characters == []
        assert restored.quest_log == {}
        assert restored.notes == []
        assert restored.narrative_log == []
        assert restored.agent_sessions == {}
        assert restored.combat.turn_order == []
        assert restored.combat.active_effects == []
        assert restored.npc_registry.npcs == []

    def test_round_trip_multiple_saves_last_wins(self, tmp_path: Path):
        """Multiple saves to the same path — last save is what loads."""
        save_path = tmp_path / "state.json"
        state1 = GameState(location="Forest", agent_sessions={"narrator": "old"})
        state1.save(save_path)
        state2 = GameState(location="Cave", agent_sessions={"narrator": "new"})
        state2.save(save_path)
        restored = GameState.load(save_path)
        assert restored.location == "Cave"
        assert restored.agent_sessions["narrator"] == "new"


# ---------------------------------------------------------------------------
# AC4: Corrupt/truncated save files produce clear error, don't crash
# ---------------------------------------------------------------------------


class TestCorruptFileHandling:
    """AC4: Corrupt or truncated save files must produce clear errors."""

    def test_load_empty_file_raises_clear_error(self, tmp_path: Path):
        save_path = tmp_path / "state.json"
        save_path.write_text("")
        with pytest.raises(Exception) as exc_info:
            GameState.load(save_path)
        # Must not be an opaque crash — error should be understandable
        assert exc_info.type is not SystemExit

    def test_load_truncated_json_raises_clear_error(self, tmp_path: Path):
        """JSON cut off mid-object."""
        save_path = tmp_path / "state.json"
        save_path.write_text('{"location": "The tavern", "time_of_day": "du')
        with pytest.raises(Exception) as exc_info:
            GameState.load(save_path)
        assert exc_info.type is not SystemExit

    def test_load_invalid_json_raises_clear_error(self, tmp_path: Path):
        save_path = tmp_path / "state.json"
        save_path.write_text("this is not json at all!!!")
        with pytest.raises(Exception) as exc_info:
            GameState.load(save_path)
        assert exc_info.type is not SystemExit

    def test_load_valid_json_wrong_structure_raises(self, tmp_path: Path):
        """Valid JSON but not a GameState — e.g. a list instead of an object."""
        save_path = tmp_path / "state.json"
        save_path.write_text("[1, 2, 3]")
        with pytest.raises(Exception) as exc_info:
            GameState.load(save_path)
        assert exc_info.type is not SystemExit

    def test_load_json_with_invalid_field_values(self, tmp_path: Path):
        """Valid JSON object but with field values that violate model constraints."""
        save_path = tmp_path / "state.json"
        # characters expects a list, give it a string
        save_path.write_text('{"characters": "not a list"}')
        with pytest.raises(Exception) as exc_info:
            GameState.load(save_path)
        assert exc_info.type is not SystemExit

    def test_load_missing_file_raises_file_not_found(self, tmp_path: Path):
        save_path = tmp_path / "does_not_exist.json"
        with pytest.raises(FileNotFoundError):
            GameState.load(save_path)

    def test_load_null_bytes_raises_clear_error(self, tmp_path: Path):
        """File with null bytes (binary corruption)."""
        save_path = tmp_path / "state.json"
        save_path.write_bytes(b'\x00\x00\x00{"location": "corrupt"}\x00\x00')
        with pytest.raises(Exception) as exc_info:
            GameState.load(save_path)
        assert exc_info.type is not SystemExit

    def test_load_npc_with_invalid_attitude_raises(self, tmp_path: Path):
        """NPC with attitude not in {friendly, neutral, hostile} should fail."""
        save_path = tmp_path / "state.json"
        data = {
            "npc_registry": {
                "npcs": [
                    {
                        "id": "npc-1",
                        "name": "Bad NPC",
                        "role": "villain",
                        "attitude": "chaotic",  # invalid
                    }
                ],
                "archetypes": [],
            }
        }
        save_path.write_text(json.dumps(data))
        with pytest.raises(Exception) as exc_info:
            GameState.load(save_path)
        assert exc_info.type is not SystemExit

    def test_load_character_with_blank_name_raises(self, tmp_path: Path):
        """Character name validator rejects blank names."""
        save_path = tmp_path / "state.json"
        data = {"characters": [{"name": "  ", "char_class": "Fighter"}]}
        save_path.write_text(json.dumps(data))
        with pytest.raises(Exception) as exc_info:
            GameState.load(save_path)
        assert exc_info.type is not SystemExit
