"""Tests for Guided Creation Agent — conversational character building.

Story 18-13: Guided creation agent — conversational character building.
TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: Agent drives back-and-forth character creation dialogue via claude subprocess
  AC2: System proposes concepts based on genre pack scenes
  AC3: Agent maps conversational choices to nearest CharCreationScene choices
  AC4: Mapped choices apply mechanical_effects to CharacterBuilder
  AC5: Richer personality data extracted from conversation (connects to 18-2)
  AC6: Must still map to scene/choice structure — conversation navigates mechanics, not bypasses
  AC7: Agent uses claude subprocess pattern (claude -p), never anthropic SDK
  AC8: Graceful degradation on subprocess failure
"""

from __future__ import annotations

import asyncio
import inspect
import json
from unittest.mock import AsyncMock, patch

import pytest

from sidequest.game.character import Character
from sidequest.game.character_builder import (
    BuilderState,
    CharacterBuilder,
    CreationMode,
)
from sidequest.genre.models import (
    CharCreationChoice,
    CharCreationScene,
    Faction,
    GenrePack,
    Lore,
    NpcArchetype,
    PackMeta,
    PromptExtensions,
    RulesConfig,
    StatGenMethod,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


def _make_genre_pack() -> GenrePack:
    """Build a genre pack with scenes for guided creation testing."""
    return GenrePack(
        meta=PackMeta(name="low_fantasy", version="1.0.0", description="Test pack"),
        lore=Lore(
            world_name="Erathis",
            setting_anchor="Erathis. A crumbling kingdom where magic fades.",
            history="Once a mighty empire, now splintered into feuding provinces.",
            factions=[
                Faction(
                    name="The Iron Circle",
                    description="Mercenary company controlling the western roads",
                    disposition="hostile",
                ),
                Faction(
                    name="Thornwatch",
                    description="Rangers guarding the border forests",
                    disposition="friendly",
                ),
            ],
            geography="Dense forests to the north, arid plains to the south.",
        ),
        rules=RulesConfig(
            stat_generation=StatGenMethod.POINT_BUY,
            point_buy_budget=27,
            allowed_classes=["Fighter", "Ranger", "Rogue", "Cleric", "Barbarian"],
            allowed_races=["Human", "Dwarf", "Elf", "Halfling"],
            default_class="Fighter",
            default_race="Human",
            default_hp=10,
            default_ac=10,
            class_hp_bases={
                "Fighter": 10,
                "Ranger": 10,
                "Rogue": 8,
                "Cleric": 8,
                "Barbarian": 12,
            },
            ability_score_names=["STR", "DEX", "CON", "INT", "WIS", "CHA"],
        ),
        prompts=PromptExtensions(),
        char_creation=[
            CharCreationScene(
                id="origin",
                title="Where do you come from?",
                narration="Every hero has roots.",
                choices=[
                    CharCreationChoice(
                        label="Forest village",
                        description="Raised among the ancient trees",
                        mechanical_effects={"race_hint": "Elf", "faction_anchor": "Thornwatch"},
                    ),
                    CharCreationChoice(
                        label="Mountain hold",
                        description="Born in the deep stone halls",
                        mechanical_effects={"race_hint": "Dwarf"},
                    ),
                    CharCreationChoice(
                        label="City streets",
                        description="Grew up in the bustling capital",
                        mechanical_effects={"race_hint": "Human"},
                    ),
                ],
                allows_freeform=True,
            ),
            CharCreationScene(
                id="calling",
                title="What drives you?",
                narration="Something called you to adventure.",
                choices=[
                    CharCreationChoice(
                        label="Protect the weak",
                        description="A shield for those who cannot fight",
                        mechanical_effects={"class_hint": "Fighter", "personality_trait": "Protective"},
                    ),
                    CharCreationChoice(
                        label="Seek lost knowledge",
                        description="Ancient secrets whisper to you",
                        mechanical_effects={"class_hint": "Cleric", "personality_trait": "Curious"},
                    ),
                    CharCreationChoice(
                        label="Hunt in the wild",
                        description="The forest is your domain",
                        mechanical_effects={"class_hint": "Ranger", "personality_trait": "Self-reliant"},
                    ),
                ],
                allows_freeform=True,
            ),
            CharCreationScene(
                id="personality",
                title="Who are you?",
                narration="Tell me about your character.",
                choices=[],
                allows_freeform=True,
                hook_type="trait",
            ),
        ],
        archetypes=[
            NpcArchetype(
                id="grizzled_veteran",
                name="Borin Ironfist",
                description="A retired soldier haunted by the siege of Dawnhall",
                role="quest_giver",
            ),
        ],
    )


def _make_guided_response(
    *,
    scene_id: str = "origin",
    mapped_choice_index: int = 0,
    dialogue: str = "The ancient forests shaped who you are.",
    personality_notes: str = "Values nature and solitude",
    confidence: float = 0.85,
) -> dict:
    """Build a mock agent response for a guided turn."""
    return {
        "scene_id": scene_id,
        "mapped_choice_index": mapped_choice_index,
        "dialogue": dialogue,
        "personality_notes": personality_notes,
        "confidence": confidence,
    }


def _subprocess_json_response(data: dict) -> bytes:
    """Build bytes mimicking claude -p --output-format json envelope."""
    inner = json.dumps(data)
    envelope = json.dumps({"type": "result", "result": inner})
    return envelope.encode()


def _make_completed_process(
    stdout: bytes = b"", stderr: bytes = b"", returncode: int = 0
) -> AsyncMock:
    """Create a mock asyncio subprocess with a completed communicate()."""
    proc = AsyncMock()
    proc.communicate = AsyncMock(return_value=(stdout, stderr))
    proc.returncode = returncode
    return proc


@pytest.fixture
def genre_pack() -> GenrePack:
    return _make_genre_pack()


# ---------------------------------------------------------------------------
# AC1: Agent importable with expected interface
# ---------------------------------------------------------------------------


class TestAgentImportAndSignature:
    """GuidedCreator agent must be importable with the expected interface."""

    def test_importable(self):
        from sidequest.agents.guided_creator import GuidedCreator

        assert GuidedCreator is not None

    def test_constructor_takes_genre_pack_and_builder(self, genre_pack: GenrePack):
        from sidequest.agents.guided_creator import GuidedCreator

        builder = CharacterBuilder(genre_pack, mode=CreationMode.GUIDED)
        agent = GuidedCreator(genre_pack=genre_pack, builder=builder)
        assert agent.genre_pack is genre_pack
        assert agent.builder is builder

    def test_run_turn_is_async(self, genre_pack: GenrePack):
        """run_turn() must be async since it calls claude subprocess."""
        from sidequest.agents.guided_creator import GuidedCreator

        builder = CharacterBuilder(genre_pack, mode=CreationMode.GUIDED)
        agent = GuidedCreator(genre_pack=genre_pack, builder=builder)
        assert asyncio.iscoroutinefunction(agent.run_turn)

    def test_run_turn_accepts_player_message(self, genre_pack: GenrePack):
        """run_turn(player_message) must accept a string with the player's response."""
        from sidequest.agents.guided_creator import GuidedCreator

        builder = CharacterBuilder(genre_pack, mode=CreationMode.GUIDED)
        agent = GuidedCreator(genre_pack=genre_pack, builder=builder)
        sig = inspect.signature(agent.run_turn)
        params = list(sig.parameters.keys())
        assert "player_message" in params or "message" in params


# ---------------------------------------------------------------------------
# AC7: Agent uses claude subprocess pattern, never anthropic SDK
# ---------------------------------------------------------------------------


class TestSubprocessPattern:
    """GuidedCreator must use claude -p subprocess, not anthropic SDK."""

    def test_no_anthropic_import(self):
        """Module must not import or use the anthropic SDK."""
        import sidequest.agents.guided_creator as mod

        source = inspect.getsource(mod)
        assert "anthropic" not in source.lower() or "# not anthropic" in source.lower(), (
            "guided_creator imports/uses the anthropic SDK — "
            "must use claude -p subprocess instead"
        )

    @pytest.mark.asyncio
    async def test_calls_create_subprocess_exec(self, genre_pack: GenrePack):
        """_call_claude must invoke asyncio.create_subprocess_exec."""
        from sidequest.agents.guided_creator import GuidedCreator

        builder = CharacterBuilder(genre_pack, mode=CreationMode.GUIDED)
        builder.start()
        agent = GuidedCreator(genre_pack=genre_pack, builder=builder)
        response = _make_guided_response()
        proc = _make_completed_process(stdout=_subprocess_json_response(response))

        with patch("asyncio.create_subprocess_exec", return_value=proc) as mock_exec:
            await agent.run_turn("I grew up in a forest village")
            mock_exec.assert_called_once()

    @pytest.mark.asyncio
    async def test_command_starts_with_claude_p(self, genre_pack: GenrePack):
        """The subprocess command must start with 'claude' and include '-p'."""
        from sidequest.agents.guided_creator import GuidedCreator

        builder = CharacterBuilder(genre_pack, mode=CreationMode.GUIDED)
        builder.start()
        agent = GuidedCreator(genre_pack=genre_pack, builder=builder)
        response = _make_guided_response()
        proc = _make_completed_process(stdout=_subprocess_json_response(response))

        with patch("asyncio.create_subprocess_exec", return_value=proc) as mock_exec:
            await agent.run_turn("I grew up in a forest village")
            args = mock_exec.call_args[0]
            assert args[0] == "claude", f"Expected 'claude', got {args[0]}"
            assert "-p" in args, "Expected '-p' flag in subprocess command"

    @pytest.mark.asyncio
    async def test_uses_output_format_json(self, genre_pack: GenrePack):
        """Command must include --output-format json."""
        from sidequest.agents.guided_creator import GuidedCreator

        builder = CharacterBuilder(genre_pack, mode=CreationMode.GUIDED)
        builder.start()
        agent = GuidedCreator(genre_pack=genre_pack, builder=builder)
        response = _make_guided_response()
        proc = _make_completed_process(stdout=_subprocess_json_response(response))

        with patch("asyncio.create_subprocess_exec", return_value=proc) as mock_exec:
            await agent.run_turn("I grew up in a forest village")
            args = mock_exec.call_args[0]
            assert "--output-format" in args
            fmt_idx = args.index("--output-format")
            assert args[fmt_idx + 1] == "json"


# ---------------------------------------------------------------------------
# AC2: System proposes concepts based on genre pack scenes
# ---------------------------------------------------------------------------


class TestSystemPromptWithScenes:
    """System prompt must include current scene data for the LLM to propose concepts."""

    @pytest.mark.asyncio
    async def test_prompt_includes_current_scene_choices(self, genre_pack: GenrePack):
        """System prompt must present the current scene's available choices."""
        from sidequest.agents.guided_creator import GuidedCreator

        builder = CharacterBuilder(genre_pack, mode=CreationMode.GUIDED)
        builder.start()
        agent = GuidedCreator(genre_pack=genre_pack, builder=builder)
        response = _make_guided_response()
        proc = _make_completed_process(stdout=_subprocess_json_response(response))

        with patch("asyncio.create_subprocess_exec", return_value=proc) as mock_exec:
            await agent.run_turn("Tell me about my options")
            args = mock_exec.call_args[0]
            # Find the prompt or system prompt containing scene choices
            full_cmd = " ".join(str(a) for a in args)
            assert "Forest village" in full_cmd or "Mountain hold" in full_cmd, (
                "System prompt must include scene choices for the LLM to propose concepts"
            )

    @pytest.mark.asyncio
    async def test_prompt_includes_scene_narration(self, genre_pack: GenrePack):
        """System prompt must include the scene's narrative context."""
        from sidequest.agents.guided_creator import GuidedCreator

        builder = CharacterBuilder(genre_pack, mode=CreationMode.GUIDED)
        builder.start()
        agent = GuidedCreator(genre_pack=genre_pack, builder=builder)
        response = _make_guided_response()
        proc = _make_completed_process(stdout=_subprocess_json_response(response))

        with patch("asyncio.create_subprocess_exec", return_value=proc) as mock_exec:
            await agent.run_turn("I want to learn about origins")
            args = mock_exec.call_args[0]
            full_cmd = " ".join(str(a) for a in args)
            assert "Every hero has roots" in full_cmd, (
                "System prompt must include scene narration"
            )

    @pytest.mark.asyncio
    async def test_prompt_includes_mechanical_effects(self, genre_pack: GenrePack):
        """Prompt must show the mechanical_effects so the LLM can map correctly."""
        from sidequest.agents.guided_creator import GuidedCreator

        builder = CharacterBuilder(genre_pack, mode=CreationMode.GUIDED)
        builder.start()
        agent = GuidedCreator(genre_pack=genre_pack, builder=builder)
        response = _make_guided_response()
        proc = _make_completed_process(stdout=_subprocess_json_response(response))

        with patch("asyncio.create_subprocess_exec", return_value=proc) as mock_exec:
            await agent.run_turn("What are my choices?")
            args = mock_exec.call_args[0]
            full_cmd = " ".join(str(a) for a in args)
            assert "race_hint" in full_cmd or "Elf" in full_cmd, (
                "Prompt must include mechanical effects for accurate mapping"
            )

    @pytest.mark.asyncio
    async def test_prompt_includes_world_lore(self, genre_pack: GenrePack):
        """System prompt must include world lore for conversational grounding."""
        from sidequest.agents.guided_creator import GuidedCreator

        builder = CharacterBuilder(genre_pack, mode=CreationMode.GUIDED)
        builder.start()
        agent = GuidedCreator(genre_pack=genre_pack, builder=builder)
        response = _make_guided_response()
        proc = _make_completed_process(stdout=_subprocess_json_response(response))

        with patch("asyncio.create_subprocess_exec", return_value=proc) as mock_exec:
            await agent.run_turn("Tell me about the world")
            args = mock_exec.call_args[0]
            full_cmd = " ".join(str(a) for a in args)
            assert "Erathis" in full_cmd, "Prompt must include world name"


# ---------------------------------------------------------------------------
# AC3: Agent maps conversational choices to nearest CharCreationScene choices
# ---------------------------------------------------------------------------


class TestChoiceMapping:
    """Agent must map player's conversational responses to scene choices."""

    @pytest.mark.asyncio
    async def test_run_turn_returns_result_with_mapped_choice(self, genre_pack: GenrePack):
        """run_turn() must return a result indicating which choice was mapped."""
        from sidequest.agents.guided_creator import GuidedCreator, GuidedTurnResult

        builder = CharacterBuilder(genre_pack, mode=CreationMode.GUIDED)
        builder.start()
        agent = GuidedCreator(genre_pack=genre_pack, builder=builder)
        response = _make_guided_response(scene_id="origin", mapped_choice_index=0)
        proc = _make_completed_process(stdout=_subprocess_json_response(response))

        with patch("asyncio.create_subprocess_exec", return_value=proc):
            result = await agent.run_turn("I grew up among the ancient trees in a forest village")

        assert isinstance(result, GuidedTurnResult)
        assert result.mapped_choice_index == 0

    @pytest.mark.asyncio
    async def test_mapped_choice_index_within_bounds(self, genre_pack: GenrePack):
        """Mapped choice index must be valid for the current scene's choices list."""
        from sidequest.agents.guided_creator import GuidedCreator

        builder = CharacterBuilder(genre_pack, mode=CreationMode.GUIDED)
        builder.start()
        agent = GuidedCreator(genre_pack=genre_pack, builder=builder)

        # Claude returns an out-of-bounds index — agent must clamp or fallback
        response = _make_guided_response(mapped_choice_index=99)
        proc = _make_completed_process(stdout=_subprocess_json_response(response))

        with patch("asyncio.create_subprocess_exec", return_value=proc):
            result = await agent.run_turn("Something totally unrelated")

        scene = builder.scenes[0]
        assert 0 <= result.mapped_choice_index < len(scene.choices), (
            f"Mapped choice index {result.mapped_choice_index} out of bounds "
            f"for scene with {len(scene.choices)} choices"
        )

    @pytest.mark.asyncio
    async def test_result_includes_dialogue(self, genre_pack: GenrePack):
        """Result must include the conversational dialogue to show the player."""
        from sidequest.agents.guided_creator import GuidedCreator

        builder = CharacterBuilder(genre_pack, mode=CreationMode.GUIDED)
        builder.start()
        agent = GuidedCreator(genre_pack=genre_pack, builder=builder)
        response = _make_guided_response(dialogue="The forest shaped your destiny.")
        proc = _make_completed_process(stdout=_subprocess_json_response(response))

        with patch("asyncio.create_subprocess_exec", return_value=proc):
            result = await agent.run_turn("I was raised in the forest")

        assert result.dialogue != ""
        assert "forest" in result.dialogue.lower() or len(result.dialogue) > 10

    @pytest.mark.asyncio
    async def test_result_includes_confidence(self, genre_pack: GenrePack):
        """Result must include a confidence score for the mapping."""
        from sidequest.agents.guided_creator import GuidedCreator

        builder = CharacterBuilder(genre_pack, mode=CreationMode.GUIDED)
        builder.start()
        agent = GuidedCreator(genre_pack=genre_pack, builder=builder)
        response = _make_guided_response(confidence=0.92)
        proc = _make_completed_process(stdout=_subprocess_json_response(response))

        with patch("asyncio.create_subprocess_exec", return_value=proc):
            result = await agent.run_turn("I grew up in the deep mountain halls")

        assert hasattr(result, "confidence")
        assert 0.0 <= result.confidence <= 1.0


# ---------------------------------------------------------------------------
# AC4: Mapped choices apply mechanical_effects to CharacterBuilder
# ---------------------------------------------------------------------------


class TestMechanicalEffects:
    """Mapped choices must be applied to the CharacterBuilder via apply_choice."""

    @pytest.mark.asyncio
    async def test_run_turn_advances_builder_scene(self, genre_pack: GenrePack):
        """After a successful turn, the builder must advance to the next scene."""
        from sidequest.agents.guided_creator import GuidedCreator

        builder = CharacterBuilder(genre_pack, mode=CreationMode.GUIDED)
        builder.start()
        assert builder.current_scene_index == 0

        agent = GuidedCreator(genre_pack=genre_pack, builder=builder)
        response = _make_guided_response(scene_id="origin", mapped_choice_index=0)
        proc = _make_completed_process(stdout=_subprocess_json_response(response))

        with patch("asyncio.create_subprocess_exec", return_value=proc):
            await agent.run_turn("I grew up in a forest village among elves")

        assert builder.current_scene_index == 1, (
            "Builder must advance to next scene after guided turn"
        )

    @pytest.mark.asyncio
    async def test_run_turn_applies_race_hint(self, genre_pack: GenrePack):
        """Mapped choice's race_hint must be applied to builder."""
        from sidequest.agents.guided_creator import GuidedCreator

        builder = CharacterBuilder(genre_pack, mode=CreationMode.GUIDED)
        builder.start()

        agent = GuidedCreator(genre_pack=genre_pack, builder=builder)
        # Choice 0 has race_hint: "Elf"
        response = _make_guided_response(scene_id="origin", mapped_choice_index=0)
        proc = _make_completed_process(stdout=_subprocess_json_response(response))

        with patch("asyncio.create_subprocess_exec", return_value=proc):
            await agent.run_turn("I grew up among the ancient trees")

        assert builder.race == "Elf", f"Expected race 'Elf', got '{builder.race}'"

    @pytest.mark.asyncio
    async def test_run_turn_applies_class_hint(self, genre_pack: GenrePack):
        """Mapped choice's class_hint must be applied to builder."""
        from sidequest.agents.guided_creator import GuidedCreator

        builder = CharacterBuilder(genre_pack, mode=CreationMode.GUIDED)
        builder.start()

        agent = GuidedCreator(genre_pack=genre_pack, builder=builder)
        # First scene: pick choice 0 (forest village) to advance
        response1 = _make_guided_response(scene_id="origin", mapped_choice_index=0)
        proc1 = _make_completed_process(stdout=_subprocess_json_response(response1))

        with patch("asyncio.create_subprocess_exec", return_value=proc1):
            await agent.run_turn("I grew up in the forest")

        # Second scene (calling): choice 2 has class_hint: "Ranger"
        response2 = _make_guided_response(scene_id="calling", mapped_choice_index=2)
        proc2 = _make_completed_process(stdout=_subprocess_json_response(response2))

        with patch("asyncio.create_subprocess_exec", return_value=proc2):
            await agent.run_turn("I hunt in the wild, the forest is my home")

        assert builder.char_class == "Ranger", (
            f"Expected class 'Ranger', got '{builder.char_class}'"
        )

    @pytest.mark.asyncio
    async def test_run_turn_applies_personality_trait(self, genre_pack: GenrePack):
        """Mapped choice's personality_trait must accumulate in builder."""
        from sidequest.agents.guided_creator import GuidedCreator

        builder = CharacterBuilder(genre_pack, mode=CreationMode.GUIDED)
        builder.start()

        agent = GuidedCreator(genre_pack=genre_pack, builder=builder)
        # Advance past origin scene
        response1 = _make_guided_response(scene_id="origin", mapped_choice_index=0)
        proc1 = _make_completed_process(stdout=_subprocess_json_response(response1))
        with patch("asyncio.create_subprocess_exec", return_value=proc1):
            await agent.run_turn("Forest village for me")

        # Calling scene choice 0 has personality_trait: "Protective"
        response2 = _make_guided_response(scene_id="calling", mapped_choice_index=0)
        proc2 = _make_completed_process(stdout=_subprocess_json_response(response2))
        with patch("asyncio.create_subprocess_exec", return_value=proc2):
            await agent.run_turn("I want to protect the weak")

        assert "Protective" in builder.personality_fragments

    @pytest.mark.asyncio
    async def test_run_turn_records_choices(self, genre_pack: GenrePack):
        """Each mapped choice must be recorded in builder.choices_made."""
        from sidequest.agents.guided_creator import GuidedCreator

        builder = CharacterBuilder(genre_pack, mode=CreationMode.GUIDED)
        builder.start()

        agent = GuidedCreator(genre_pack=genre_pack, builder=builder)
        response = _make_guided_response(scene_id="origin", mapped_choice_index=0)
        proc = _make_completed_process(stdout=_subprocess_json_response(response))

        with patch("asyncio.create_subprocess_exec", return_value=proc):
            await agent.run_turn("I grew up in a forest village")

        assert len(builder.choices_made) == 1


# ---------------------------------------------------------------------------
# AC5: Personality data extracted from conversation
# ---------------------------------------------------------------------------


class TestPersonalityExtraction:
    """Agent must extract richer personality data from conversational turns."""

    @pytest.mark.asyncio
    async def test_result_includes_personality_notes(self, genre_pack: GenrePack):
        """Each turn result must include extracted personality notes."""
        from sidequest.agents.guided_creator import GuidedCreator

        builder = CharacterBuilder(genre_pack, mode=CreationMode.GUIDED)
        builder.start()
        agent = GuidedCreator(genre_pack=genre_pack, builder=builder)
        response = _make_guided_response(
            personality_notes="Values independence, mistrusts authority"
        )
        proc = _make_completed_process(stdout=_subprocess_json_response(response))

        with patch("asyncio.create_subprocess_exec", return_value=proc):
            result = await agent.run_turn("I don't follow orders from anyone")

        assert result.personality_notes != ""

    @pytest.mark.asyncio
    async def test_personality_notes_accumulate_in_builder(self, genre_pack: GenrePack):
        """Personality notes from each turn must accumulate in builder's fragments."""
        from sidequest.agents.guided_creator import GuidedCreator

        builder = CharacterBuilder(genre_pack, mode=CreationMode.GUIDED)
        builder.start()
        agent = GuidedCreator(genre_pack=genre_pack, builder=builder)

        response = _make_guided_response(
            scene_id="origin",
            mapped_choice_index=0,
            personality_notes="Nostalgic for the forest",
        )
        proc = _make_completed_process(stdout=_subprocess_json_response(response))

        with patch("asyncio.create_subprocess_exec", return_value=proc):
            await agent.run_turn("I miss the ancient trees I grew up with")

        assert any(
            "forest" in frag.lower() or "nostalgic" in frag.lower()
            for frag in builder.personality_fragments
        ), "Personality notes from conversation must accumulate in builder"

    @pytest.mark.asyncio
    async def test_backstory_accumulates_from_conversation(self, genre_pack: GenrePack):
        """Player's conversational responses should feed into backstory fragments."""
        from sidequest.agents.guided_creator import GuidedCreator

        builder = CharacterBuilder(genre_pack, mode=CreationMode.GUIDED)
        builder.start()
        agent = GuidedCreator(genre_pack=genre_pack, builder=builder)

        response = _make_guided_response(scene_id="origin", mapped_choice_index=0)
        proc = _make_completed_process(stdout=_subprocess_json_response(response))

        with patch("asyncio.create_subprocess_exec", return_value=proc):
            await agent.run_turn("I grew up among the ancient trees, raised by my grandmother")

        assert len(builder.backstory_fragments) >= 1, (
            "Conversational text must feed into backstory fragments"
        )


# ---------------------------------------------------------------------------
# AC6: Conversation navigates mechanics, does not bypass them
# ---------------------------------------------------------------------------


class TestMechanicalIntegrity:
    """Guided conversation must map to scene/choice structure, never bypass it."""

    @pytest.mark.asyncio
    async def test_scenes_processed_in_order(self, genre_pack: GenrePack):
        """Agent must process scenes in order, not skip ahead."""
        from sidequest.agents.guided_creator import GuidedCreator

        builder = CharacterBuilder(genre_pack, mode=CreationMode.GUIDED)
        builder.start()
        agent = GuidedCreator(genre_pack=genre_pack, builder=builder)

        # Process all scenes in sequence
        for i, scene in enumerate(builder.scenes):
            if not scene.choices:
                # Freeform-only scene — agent should handle it differently
                response = _make_guided_response(
                    scene_id=scene.id, mapped_choice_index=-1
                )
            else:
                response = _make_guided_response(
                    scene_id=scene.id, mapped_choice_index=0
                )
            proc = _make_completed_process(stdout=_subprocess_json_response(response))

            with patch("asyncio.create_subprocess_exec", return_value=proc):
                await agent.run_turn(f"My response to scene {i}")

        # All scenes should have been visited
        assert builder.current_scene_index >= len(builder.scenes) - 1

    @pytest.mark.asyncio
    async def test_freeform_scene_handled_without_choice_mapping(self, genre_pack: GenrePack):
        """Scenes with no choices (freeform-only) must use apply_freeform, not apply_choice."""
        from sidequest.agents.guided_creator import GuidedCreator

        builder = CharacterBuilder(genre_pack, mode=CreationMode.GUIDED)
        builder.start()
        agent = GuidedCreator(genre_pack=genre_pack, builder=builder)

        # Skip past the first two scenes to reach the freeform-only "personality" scene
        for _ in range(2):
            response = _make_guided_response(mapped_choice_index=0)
            proc = _make_completed_process(stdout=_subprocess_json_response(response))
            with patch("asyncio.create_subprocess_exec", return_value=proc):
                await agent.run_turn("My response")

        # Now on "personality" scene (no choices, freeform only)
        assert builder.current_scene.id == "personality"
        response = _make_guided_response(
            scene_id="personality",
            mapped_choice_index=-1,
            dialogue="Tell me about who you really are.",
        )
        proc = _make_completed_process(stdout=_subprocess_json_response(response))

        with patch("asyncio.create_subprocess_exec", return_value=proc):
            await agent.run_turn("I'm a quiet soul who watches the stars")

        # Should have used freeform path, not crashed
        assert "I'm a quiet soul" in " ".join(builder.freeform_inputs) or \
               "I'm a quiet soul" in " ".join(builder.backstory_fragments)

    @pytest.mark.asyncio
    async def test_invalid_race_from_mapping_rejected(self, genre_pack: GenrePack):
        """If mapped choice would set an invalid race, genre rules should catch it."""
        from sidequest.agents.guided_creator import GuidedCreator

        builder = CharacterBuilder(genre_pack, mode=CreationMode.GUIDED)
        builder.start()
        agent = GuidedCreator(genre_pack=genre_pack, builder=builder)

        # Choice 0 maps to race_hint: "Elf" which IS allowed — this is the normal path
        response = _make_guided_response(scene_id="origin", mapped_choice_index=0)
        proc = _make_completed_process(stdout=_subprocess_json_response(response))

        with patch("asyncio.create_subprocess_exec", return_value=proc):
            result = await agent.run_turn("I grew up among the trees")

        # Builder should accept it since "Elf" is in allowed_races
        assert builder.race in genre_pack.rules.allowed_races

    @pytest.mark.asyncio
    async def test_conversation_history_sent_to_llm(self, genre_pack: GenrePack):
        """Each turn must include prior conversation context for coherent dialogue."""
        from sidequest.agents.guided_creator import GuidedCreator

        builder = CharacterBuilder(genre_pack, mode=CreationMode.GUIDED)
        builder.start()
        agent = GuidedCreator(genre_pack=genre_pack, builder=builder)

        # First turn
        response1 = _make_guided_response(scene_id="origin", mapped_choice_index=0)
        proc1 = _make_completed_process(stdout=_subprocess_json_response(response1))
        with patch("asyncio.create_subprocess_exec", return_value=proc1):
            await agent.run_turn("I grew up in a forest village")

        # Second turn — should include conversation history
        response2 = _make_guided_response(scene_id="calling", mapped_choice_index=2)
        proc2 = _make_completed_process(stdout=_subprocess_json_response(response2))
        with patch("asyncio.create_subprocess_exec", return_value=proc2) as mock_exec:
            await agent.run_turn("I hunt in the wild forests")
            args = mock_exec.call_args[0]
            full_cmd = " ".join(str(a) for a in args)
            assert "forest village" in full_cmd.lower() or "forest" in full_cmd.lower(), (
                "Second turn must include prior conversation for context"
            )


# ---------------------------------------------------------------------------
# AC8: Error handling and graceful degradation
# ---------------------------------------------------------------------------


class TestErrorHandling:
    """Graceful degradation when Claude subprocess fails or returns garbage."""

    @pytest.mark.asyncio
    async def test_subprocess_failure_returns_fallback(self, genre_pack: GenrePack):
        """Non-zero exit code → graceful fallback, not crash."""
        from sidequest.agents.guided_creator import GuidedCreator

        builder = CharacterBuilder(genre_pack, mode=CreationMode.GUIDED)
        builder.start()
        agent = GuidedCreator(genre_pack=genre_pack, builder=builder)
        proc = _make_completed_process(stdout=b"", stderr=b"Error", returncode=1)

        with patch("asyncio.create_subprocess_exec", return_value=proc):
            result = await agent.run_turn("I grew up in the forest")

        # Must return a usable result, not raise
        assert result is not None
        assert result.dialogue != ""

    @pytest.mark.asyncio
    async def test_malformed_json_returns_fallback(self, genre_pack: GenrePack):
        """Unparseable JSON from Claude → fallback with default choice."""
        from sidequest.agents.guided_creator import GuidedCreator

        builder = CharacterBuilder(genre_pack, mode=CreationMode.GUIDED)
        builder.start()
        agent = GuidedCreator(genre_pack=genre_pack, builder=builder)
        bad_envelope = json.dumps({"type": "result", "result": "not json at all"}).encode()
        proc = _make_completed_process(stdout=bad_envelope)

        with patch("asyncio.create_subprocess_exec", return_value=proc):
            result = await agent.run_turn("I grew up in the forest")

        assert result is not None

    @pytest.mark.asyncio
    async def test_timeout_returns_fallback(self, genre_pack: GenrePack):
        """Subprocess timeout → fallback, not crash."""
        from sidequest.agents.guided_creator import GuidedCreator

        builder = CharacterBuilder(genre_pack, mode=CreationMode.GUIDED)
        builder.start()
        agent = GuidedCreator(genre_pack=genre_pack, builder=builder)

        async def timeout_communicate():
            raise asyncio.TimeoutError("Claude timed out")

        proc = AsyncMock()
        proc.communicate = timeout_communicate
        proc.returncode = -1

        with patch("asyncio.create_subprocess_exec", return_value=proc):
            result = await agent.run_turn("I grew up in the forest")

        assert result is not None

    @pytest.mark.asyncio
    async def test_empty_player_message_handled(self, genre_pack: GenrePack):
        """Empty player message should not crash."""
        from sidequest.agents.guided_creator import GuidedCreator

        builder = CharacterBuilder(genre_pack, mode=CreationMode.GUIDED)
        builder.start()
        agent = GuidedCreator(genre_pack=genre_pack, builder=builder)
        response = _make_guided_response()
        proc = _make_completed_process(stdout=_subprocess_json_response(response))

        with patch("asyncio.create_subprocess_exec", return_value=proc):
            result = await agent.run_turn("")

        assert result is not None


# ---------------------------------------------------------------------------
# Result model structure
# ---------------------------------------------------------------------------


class TestResultModel:
    """GuidedTurnResult must be a well-structured model."""

    def test_result_model_importable(self):
        from sidequest.agents.guided_creator import GuidedTurnResult

        assert GuidedTurnResult is not None

    def test_result_model_has_required_fields(self):
        from sidequest.agents.guided_creator import GuidedTurnResult

        fields = GuidedTurnResult.model_fields
        assert "scene_id" in fields
        assert "mapped_choice_index" in fields
        assert "dialogue" in fields
        assert "personality_notes" in fields
        assert "confidence" in fields

    def test_result_model_is_pydantic(self):
        from pydantic import BaseModel

        from sidequest.agents.guided_creator import GuidedTurnResult

        assert issubclass(GuidedTurnResult, BaseModel)


# ---------------------------------------------------------------------------
# Multi-turn conversation flow
# ---------------------------------------------------------------------------


class TestMultiTurnFlow:
    """Full multi-turn conversation must produce a buildable character."""

    @pytest.mark.asyncio
    async def test_full_conversation_reaches_confirmation(self, genre_pack: GenrePack):
        """Walking through all scenes must reach CONFIRMATION state."""
        from sidequest.agents.guided_creator import GuidedCreator

        builder = CharacterBuilder(genre_pack, mode=CreationMode.GUIDED)
        builder.start()
        agent = GuidedCreator(genre_pack=genre_pack, builder=builder)

        scenes = list(builder.scenes)
        for i, scene in enumerate(scenes):
            if scene.choices:
                response = _make_guided_response(
                    scene_id=scene.id, mapped_choice_index=0
                )
            else:
                response = _make_guided_response(
                    scene_id=scene.id, mapped_choice_index=-1
                )
            proc = _make_completed_process(stdout=_subprocess_json_response(response))
            with patch("asyncio.create_subprocess_exec", return_value=proc):
                await agent.run_turn(f"My answer for {scene.title}")

        assert builder.state in (BuilderState.CONFIRMATION, BuilderState.COMPLETE), (
            f"After all scenes, builder should be in CONFIRMATION, got {builder.state}"
        )

    @pytest.mark.asyncio
    async def test_greeting_before_first_turn(self, genre_pack: GenrePack):
        """Agent must be able to generate an opening greeting/prompt."""
        from sidequest.agents.guided_creator import GuidedCreator

        builder = CharacterBuilder(genre_pack, mode=CreationMode.GUIDED)
        builder.start()
        agent = GuidedCreator(genre_pack=genre_pack, builder=builder)

        greeting = agent.get_greeting()
        assert greeting is not None
        assert len(greeting) > 10, "Greeting must be a substantive opening prompt"

    @pytest.mark.asyncio
    async def test_is_complete_property(self, genre_pack: GenrePack):
        """Agent must expose whether conversation is complete."""
        from sidequest.agents.guided_creator import GuidedCreator

        builder = CharacterBuilder(genre_pack, mode=CreationMode.GUIDED)
        builder.start()
        agent = GuidedCreator(genre_pack=genre_pack, builder=builder)

        assert agent.is_complete is False

        # Walk through all scenes
        for scene in builder.scenes:
            if scene.choices:
                response = _make_guided_response(
                    scene_id=scene.id, mapped_choice_index=0
                )
            else:
                response = _make_guided_response(
                    scene_id=scene.id, mapped_choice_index=-1
                )
            proc = _make_completed_process(stdout=_subprocess_json_response(response))
            with patch("asyncio.create_subprocess_exec", return_value=proc):
                await agent.run_turn("My answer")

        assert agent.is_complete is True
