"""Tests for SceneInterpreter — rules-based narrative to StageCue extraction."""

import pytest

from sidequest.game.character import Character
from sidequest.game.state import GameState
from sidequest.renderer.models import RenderTier, StageCue
from sidequest.scene_interpreter import SceneInterpreter


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _state(**overrides) -> GameState:
    """Build a GameState with sensible defaults for testing."""
    defaults = {
        "characters": [Character(name="Aldric", description="A wandering knight")],
        "location": "forest clearing",
        "time_of_day": "dusk",
    }
    defaults.update(overrides)
    return GameState(**defaults)


# ---------------------------------------------------------------------------
# Construction
# ---------------------------------------------------------------------------


class TestSceneInterpreterInit:
    """SceneInterpreter can be constructed with or without a GenrePack."""

    def test_create_without_genre_pack(self):
        si = SceneInterpreter()
        assert si is not None

    def test_create_with_genre_pack_none(self):
        si = SceneInterpreter(genre_pack=None)
        assert si is not None


# ---------------------------------------------------------------------------
# Rule 1 — Location Change Detection → LANDSCAPE
# ---------------------------------------------------------------------------


class TestLocationChangeDetection:
    """Narrative about entering new places produces LANDSCAPE cues."""

    @pytest.mark.parametrize(
        "narrative",
        [
            "You step into the dimly lit tavern, its air thick with pipe smoke.",
            "You arrive at the crumbling watchtower on the hill.",
            "The party emerges into a vast underground cavern.",
            "You enter the merchant's shop.",
            "They come upon an ancient ruin half-swallowed by vines.",
        ],
    )
    def test_location_keywords_produce_landscape(self, narrative):
        si = SceneInterpreter()
        cues = si.interpret(narrative, _state())
        assert len(cues) >= 1
        assert cues[0].tier == RenderTier.LANDSCAPE

    def test_landscape_subject_contains_location_text(self):
        si = SceneInterpreter()
        cues = si.interpret(
            "You step into the dimly lit tavern, its air thick with pipe smoke.",
            _state(),
        )
        assert len(cues) >= 1
        assert "tavern" in cues[0].subject.lower()

    def test_landscape_includes_state_location(self):
        si = SceneInterpreter()
        state = _state(location="The Rusty Nail Tavern")
        cues = si.interpret("You enter the tavern.", state)
        assert len(cues) >= 1
        assert cues[0].location == "The Rusty Nail Tavern"

    def test_landscape_includes_characters_present(self):
        si = SceneInterpreter()
        state = _state(
            characters=[
                Character(name="Aldric"),
                Character(name="Brynn"),
            ]
        )
        cues = si.interpret("You step into the dimly lit tavern.", state)
        assert len(cues) >= 1
        assert "Aldric" in cues[0].characters
        assert "Brynn" in cues[0].characters


# ---------------------------------------------------------------------------
# Rule 2 — Combat Initiation → TACTICAL_SKETCH
# ---------------------------------------------------------------------------


class TestCombatInitiation:
    """Combat-related narrative produces TACTICAL_SKETCH cues."""

    @pytest.mark.parametrize(
        "narrative",
        [
            "The goblin lunges at you with a rusty dagger.",
            "She draws her weapon and charges.",
            "A spell crackles through the air toward the bandit.",
            "The orc attacks with a brutal overhead swing.",
            "Roll for initiative!",
        ],
    )
    def test_combat_keywords_produce_tactical_sketch(self, narrative):
        si = SceneInterpreter()
        cues = si.interpret(narrative, _state())
        assert len(cues) >= 1
        tactical = [c for c in cues if c.tier == RenderTier.TACTICAL_SKETCH]
        assert len(tactical) >= 1

    def test_tactical_sketch_has_combat_tag(self):
        si = SceneInterpreter()
        cues = si.interpret("The goblin lunges at you with a rusty dagger.", _state())
        tactical = [c for c in cues if c.tier == RenderTier.TACTICAL_SKETCH]
        assert len(tactical) >= 1
        assert "combat" in tactical[0].tags

    def test_tactical_sketch_subject_describes_combat(self):
        si = SceneInterpreter()
        cues = si.interpret("The goblin lunges at you with a rusty dagger.", _state())
        tactical = [c for c in cues if c.tier == RenderTier.TACTICAL_SKETCH]
        assert len(tactical) >= 1
        assert "goblin" in tactical[0].subject.lower()

    @pytest.mark.parametrize(
        "narrative",
        [
            "You draw your sword from its scabbard, the steel ringing as it clears the sheath. The scarred man at the bar turns to face you, his one good eye narrowing.",
            "You brandish your blade and the scarred man rises from his stool, a dangerous smile spreading across his ruined face.",
            "Steel sings as you unsheathe your sword, pointing it at the scarred man.",
            "He laughs and draws his own blade, squaring off against you.",
        ],
    )
    def test_second_person_combat_produces_tactical_sketch(self, narrative):
        """Narrator second-person combat descriptions must produce TACTICAL_SKETCH, not PORTRAIT."""
        si = SceneInterpreter()
        cues = si.interpret(narrative, _state())
        tactical = [c for c in cues if c.tier == RenderTier.TACTICAL_SKETCH]
        assert len(tactical) >= 1, f"Expected TACTICAL_SKETCH for: {narrative!r}"

    @pytest.mark.parametrize(
        "narrative",
        [
            "You strike the orc with a heavy blow.",
            "She slashes at the rope binding her wrists.",
            "He parries the thrust and ripostes.",
            "You challenge the stranger to a duel.",
            "The blade flashes in the torchlight as she blocks your swing.",
        ],
    )
    def test_expanded_combat_verbs_produce_tactical_sketch(self, narrative):
        """New combat verbs (strike, slash, parry, challenge, block) are detected."""
        si = SceneInterpreter()
        cues = si.interpret(narrative, _state())
        tactical = [c for c in cues if c.tier == RenderTier.TACTICAL_SKETCH]
        assert len(tactical) >= 1, f"Expected TACTICAL_SKETCH for: {narrative!r}"


# ---------------------------------------------------------------------------
# Rule 3 — Character Introduction → PORTRAIT
# ---------------------------------------------------------------------------


class TestCharacterIntroduction:
    """Detailed character descriptions produce PORTRAIT cues."""

    def test_multi_sentence_description_produces_portrait(self):
        si = SceneInterpreter()
        narrative = (
            "A tall woman in leather armor approaches. "
            "Her scarred face tells of a hundred battles, "
            "and she wears a silver pendant at her throat."
        )
        cues = si.interpret(narrative, _state())
        portraits = [c for c in cues if c.tier == RenderTier.PORTRAIT]
        assert len(portraits) >= 1

    def test_portrait_subject_has_description(self):
        si = SceneInterpreter()
        narrative = (
            "A tall figure steps from the shadows. "
            "He wears a tattered cloak and his eyes glow faintly red."
        )
        cues = si.interpret(narrative, _state())
        portraits = [c for c in cues if c.tier == RenderTier.PORTRAIT]
        assert len(portraits) >= 1
        assert "tattered cloak" in portraits[0].subject

    def test_short_description_does_not_produce_portrait(self):
        si = SceneInterpreter()
        narrative = "A tall woman in armor."
        cues = si.interpret(narrative, _state())
        portraits = [c for c in cues if c.tier == RenderTier.PORTRAIT]
        assert len(portraits) == 0


# ---------------------------------------------------------------------------
# Rule 4 — Mood / Atmosphere Shift → SCENE_ILLUSTRATION
# ---------------------------------------------------------------------------


class TestMoodAtmosphereShift:
    """Atmospheric descriptions without location change produce SCENE_ILLUSTRATION."""

    @pytest.mark.parametrize(
        "narrative",
        [
            "Fog rolls in from the marshes, swallowing the road ahead.",
            "Darkness falls over the forest as the last light fades.",
            "Torchlight flickers against the damp stone walls.",
        ],
    )
    def test_atmosphere_keywords_produce_scene_illustration(self, narrative):
        si = SceneInterpreter()
        cues = si.interpret(narrative, _state())
        assert len(cues) >= 1
        illustrations = [c for c in cues if c.tier == RenderTier.SCENE_ILLUSTRATION]
        assert len(illustrations) >= 1

    def test_atmosphere_cue_has_mood(self):
        si = SceneInterpreter()
        cues = si.interpret(
            "Fog rolls in from the marshes, swallowing the road ahead.",
            _state(),
        )
        illustrations = [c for c in cues if c.tier == RenderTier.SCENE_ILLUSTRATION]
        assert len(illustrations) >= 1
        assert illustrations[0].mood == "ominous"

    def test_atmosphere_suppressed_when_magic_matches(self):
        si = SceneInterpreter()
        cues = si.interpret(
            "Shadows flicker as arcane runes glow on the dark walls.",
            _state(),
        )
        illustrations = [c for c in cues if c.tier == RenderTier.SCENE_ILLUSTRATION]
        # Special effect (rule 4) takes priority; atmosphere (rule 5) is suppressed
        assert len(illustrations) == 1
        assert "magic" in illustrations[0].tags

    def test_atmosphere_cue_includes_state_location(self):
        si = SceneInterpreter()
        state = _state(location="The Northern Marshes")
        cues = si.interpret(
            "Fog rolls in from the marshes, swallowing the road.",
            state,
        )
        illustrations = [c for c in cues if c.tier == RenderTier.SCENE_ILLUSTRATION]
        assert len(illustrations) >= 1
        assert illustrations[0].location == "The Northern Marshes"


# ---------------------------------------------------------------------------
# Rule 5 — Special Effect → SCENE_ILLUSTRATION with tags
# ---------------------------------------------------------------------------


class TestSpecialEffect:
    """Magic and supernatural events produce tagged SCENE_ILLUSTRATION cues."""

    @pytest.mark.parametrize(
        "narrative",
        [
            "A shimmer of arcane light bursts from your fingertips.",
            "The portal opens with a deafening crack.",
            "Divine radiance pours from the amulet.",
            "The explosion rocks the cavern walls.",
        ],
    )
    def test_magic_keywords_produce_scene_illustration(self, narrative):
        si = SceneInterpreter()
        cues = si.interpret(narrative, _state())
        assert len(cues) >= 1

    def test_magic_cue_has_special_tags(self):
        si = SceneInterpreter()
        cues = si.interpret(
            "A shimmer of arcane light bursts from your fingertips.",
            _state(),
        )
        assert len(cues) >= 1
        tags = cues[0].tags
        assert "magic" in tags or "special_effect" in tags


# ---------------------------------------------------------------------------
# Empty / Dialogue-only → no cues
# ---------------------------------------------------------------------------


class TestDialogueOnly:
    """Pure dialogue without visual action returns no cues."""

    def test_dialogue_only_returns_empty_list(self):
        si = SceneInterpreter()
        cues = si.interpret(
            '"I don\'t trust outsiders," the innkeeper mutters.',
            _state(),
        )
        assert cues == []

    def test_short_dialogue_returns_empty(self):
        si = SceneInterpreter()
        cues = si.interpret('"Hello," she says.', _state())
        assert cues == []

    def test_empty_narrative_returns_empty(self):
        si = SceneInterpreter()
        cues = si.interpret("", _state())
        assert cues == []


# ---------------------------------------------------------------------------
# Multi-match + priority + max cues
# ---------------------------------------------------------------------------


class TestMultiMatchPriority:
    """When multiple rules match, return at most 2 cues in priority order."""

    def test_location_and_combat_returns_two_cues(self):
        si = SceneInterpreter()
        narrative = "You enter the cave. A dragon rises from its hoard and attacks!"
        cues = si.interpret(narrative, _state())
        assert len(cues) == 2

    def test_location_has_higher_priority_than_combat(self):
        si = SceneInterpreter()
        narrative = "You enter the cave. A dragon rises from its hoard and attacks!"
        cues = si.interpret(narrative, _state())
        assert len(cues) == 2
        assert cues[0].tier == RenderTier.LANDSCAPE
        assert cues[1].tier == RenderTier.TACTICAL_SKETCH

    def test_max_two_cues_even_with_three_matches(self):
        si = SceneInterpreter()
        narrative = (
            "You step into the ruined temple. "
            "A skeleton warrior draws its sword. "
            "Arcane glyphs shimmer on the walls."
        )
        cues = si.interpret(narrative, _state())
        assert len(cues) <= 2


# ---------------------------------------------------------------------------
# Variable Substitution
# ---------------------------------------------------------------------------


class TestVariableSubstitution:
    """Template variables in narrative text are resolved from game state."""

    def test_player_name_substitution(self):
        si = SceneInterpreter()
        state = _state(characters=[Character(name="Gandalf")])
        cues = si.interpret("{player_name} arrives at the gates.", state)
        assert len(cues) >= 1
        # The substituted text should reference Gandalf, not the template
        assert "{player_name}" not in cues[0].subject

    def test_location_substitution(self):
        si = SceneInterpreter()
        state = _state(location="Mirkwood")
        cues = si.interpret(
            "You arrive at {location}, the trees towering overhead.", state
        )
        assert len(cues) >= 1
        assert "{location}" not in cues[0].subject

    def test_time_of_day_substitution(self):
        si = SceneInterpreter()
        state = _state(time_of_day="midnight")
        # A mood-type narrative that uses the variable
        cues = si.interpret(
            "The clock strikes {time_of_day}. Shadows deepen around you.", state
        )
        # Even if no cue, the substitution should happen internally.
        # If a cue is produced, verify no raw template var.
        for cue in cues:
            assert "{time_of_day}" not in cue.subject
            assert "{time_of_day}" not in cue.mood


# ---------------------------------------------------------------------------
# Return type contract
# ---------------------------------------------------------------------------


class TestReturnTypeContract:
    """interpret() always returns list[StageCue]."""

    def test_returns_list(self):
        si = SceneInterpreter()
        result = si.interpret("You enter the town.", _state())
        assert isinstance(result, list)

    def test_all_elements_are_stage_cues(self):
        si = SceneInterpreter()
        result = si.interpret("You enter the cave. A dragon attacks!", _state())
        for cue in result:
            assert isinstance(cue, StageCue)


# ---------------------------------------------------------------------------
# Edge cases
# ---------------------------------------------------------------------------


class TestEdgeCases:
    """Edge cases and boundary conditions."""

    def test_whitespace_only_returns_empty(self):
        si = SceneInterpreter()
        assert si.interpret("   \n\t  ", _state()) == []

    def test_no_characters_in_state(self):
        si = SceneInterpreter()
        state = _state(characters=[])
        cues = si.interpret("You enter the dark forest.", state)
        assert len(cues) >= 1
        assert cues[0].characters == []

    def test_very_long_narrative(self):
        si = SceneInterpreter()
        narrative = "You step into the ancient hall. " + ("The walls echo. " * 200)
        cues = si.interpret(narrative, _state())
        assert len(cues) >= 1
        assert len(cues) <= 2

    def test_unicode_narrative(self):
        si = SceneInterpreter()
        cues = si.interpret(
            "You enter the caf\u00e9 of the \u00e9lven queen.", _state()
        )
        assert len(cues) >= 1

    def test_case_insensitive_keywords(self):
        si = SceneInterpreter()
        cues = si.interpret("YOU ENTER THE GRAND HALL.", _state())
        assert len(cues) >= 1
        assert cues[0].tier == RenderTier.LANDSCAPE

    def test_variable_substitution_with_no_characters(self):
        si = SceneInterpreter()
        state = _state(characters=[])
        cues = si.interpret("{player_name} arrives at the gate.", state)
        # Should not crash; uses fallback name
        assert len(cues) >= 1
        assert "{player_name}" not in cues[0].subject

    def test_multiple_variable_substitutions(self):
        si = SceneInterpreter()
        state = _state(
            characters=[Character(name="Elara")],
            location="Stormhaven",
            time_of_day="dawn",
        )
        cues = si.interpret(
            "{player_name} arrives at {location} as {time_of_day} breaks.",
            state,
        )
        assert len(cues) >= 1
        assert "{player_name}" not in cues[0].subject
        assert "{location}" not in cues[0].subject

    def test_combat_without_location_change(self):
        si = SceneInterpreter()
        cues = si.interpret("The bandit lunges at you from the shadows!", _state())
        assert len(cues) >= 1
        tactical = [c for c in cues if c.tier == RenderTier.TACTICAL_SKETCH]
        assert len(tactical) == 1

    def test_reuse_interpreter_across_calls(self):
        si = SceneInterpreter()
        cues1 = si.interpret("You enter the tavern.", _state())
        cues2 = si.interpret("The goblin attacks!", _state())
        cues3 = si.interpret('"Hello," she says.', _state())
        assert len(cues1) >= 1
        assert len(cues2) >= 1
        assert cues3 == []
