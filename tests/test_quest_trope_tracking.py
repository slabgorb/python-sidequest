"""Tests for Pingpong #26: Quest/trope tracking.

Root causes:
  1. Trope trigger matching broken — word-split can't match multi-word phrases
  2. Quest creation not prompted — world_state agent never told to CREATE quests

Fix approach:
  - LLM-based trope activation via `trope_activations` in WorldStatePatch
  - [QUEST TRACKING] prompt section instructs quest creation
  - [TROPE ACTIVATION] prompt section with injected trope definitions
  - Remove broken evaluate_trope_triggers word-split call from StateUpdateProcessor

Acceptance criteria (from PM consultation):
  AC1: When narrator delivers a hook matching a genre trope trigger,
       active_tropes contains that trope by end of turn.
  AC2: When narrator establishes stakes for a named objective,
       quest_log contains a corresponding entry with status "active".
  AC3: Existing passive progression still advances tropes each turn.
  AC4: apply_patch receiving unknown trope_activations key on old-format patch
       does not crash.
  AC5: Available trope definitions (id + triggers) injected into world_state context.
"""

from __future__ import annotations

import asyncio
import json
from unittest.mock import AsyncMock, MagicMock

import pytest

from sidequest.game.character import Character
from sidequest.game.state import GameState, TropeState, TropeStatus
from sidequest.game.session_stats import SessionStats
from sidequest.genre.models import (
    GenrePack,
    Lore,
    PackMeta,
    PromptExtensions,
    RulesConfig,
    TropeDefinition,
    PassiveProgression,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


def _make_character(name: str = "Kael") -> Character:
    return Character(name=name, race="Human", char_class="Fighter", hp=20, max_hp=20)


def _make_state(
    location: str = "The Village Square",
    characters: list[Character] | None = None,
) -> GameState:
    return GameState(
        characters=characters or [_make_character()],
        location=location,
        time_of_day="morning",
    )


def _make_genre_pack(
    tropes: list[TropeDefinition] | None = None,
) -> GenrePack:
    return GenrePack(
        meta=PackMeta(name="test-pack", version="1.0.0", description="Test"),
        lore=Lore(world_name="Testworld"),
        rules=RulesConfig(),
        prompts=PromptExtensions(),
        tropes=tropes or [],
    )


def _make_trope_definition(
    trope_id: str,
    *,
    triggers: list[str] | None = None,
    accelerators: list[str] | None = None,
    decelerators: list[str] | None = None,
) -> TropeDefinition:
    pp = None
    if accelerators or decelerators:
        pp = PassiveProgression(
            accelerators=accelerators or [],
            decelerators=decelerators or [],
        )
    return TropeDefinition(
        id=trope_id,
        name=trope_id.replace("_", " ").title(),
        description=f"Test trope: {trope_id}",
        category="narrative",
        stages=["setup", "rising", "climax", "resolution"],
        triggers=triggers or [],
        passive_progression=pp,
    )


def _make_mock_session(response: str = "{}") -> AsyncMock:
    session = AsyncMock()
    session.send = AsyncMock(return_value=response)
    session.system_prompt = ""
    return session


def _make_mock_composer() -> MagicMock:
    composer = MagicMock()
    composer.compose_system_prompt = MagicMock(return_value="You are the world state agent.")
    return composer


# ===========================================================================
# AC1: LLM-based trope activation via trope_activations in patch
# ===========================================================================


class TestTropeActivationFromPatch:
    """Trope activation must come from the LLM's trope_activations field."""

    def test_patch_schema_accepts_trope_activations(self):
        """WorldStatePatch must accept a trope_activations field."""
        from sidequest.agents.world_state import WorldStatePatch

        patch = WorldStatePatch(trope_activations=["betrayal", "chosen_one"])
        assert patch.trope_activations == ["betrayal", "chosen_one"]

    def test_patch_trope_activations_defaults_none(self):
        """trope_activations defaults to None when not provided."""
        from sidequest.agents.world_state import WorldStatePatch

        patch = WorldStatePatch()
        assert patch.trope_activations is None

    @pytest.mark.asyncio
    async def test_llm_trope_activation_activates_trope(self):
        """When world_state agent returns trope_activations, tropes get activated.

        AC1: active_tropes contains the trope by end of turn.
        """
        from sidequest.state_processor import StateUpdateProcessor

        trope_def = _make_trope_definition(
            "wrongful_accusation",
            triggers=["wrongly accused", "false charges"],
        )
        genre_pack = _make_genre_pack(tropes=[trope_def])
        state = _make_state()

        # LLM returns a patch with trope_activations
        llm_response = json.dumps({
            "location": "The Courthouse",
            "trope_activations": ["wrongful_accusation"],
        })

        processor = StateUpdateProcessor(
            state=state,
            genre_pack=genre_pack,
            composer=_make_mock_composer(),
            sessions={"world_state": _make_mock_session(llm_response)},
        )

        await processor.process_turn(
            "I am wrongly accused of treason",
            "The guards seize you. The magistrate reads false charges.",
        )

        active_ids = [t.trope_definition_id for t in state.active_tropes]
        assert "wrongful_accusation" in active_ids

    @pytest.mark.asyncio
    async def test_llm_trope_activation_unknown_id_skipped(self):
        """Unknown trope IDs from LLM are skipped gracefully.

        AC4: Unknown trope_activations don't crash.
        """
        from sidequest.state_processor import StateUpdateProcessor

        genre_pack = _make_genre_pack(tropes=[])  # No tropes defined
        state = _make_state()

        llm_response = json.dumps({
            "trope_activations": ["nonexistent_trope"],
        })

        processor = StateUpdateProcessor(
            state=state,
            genre_pack=genre_pack,
            composer=_make_mock_composer(),
            sessions={"world_state": _make_mock_session(llm_response)},
        )

        # Should not raise
        await processor.process_turn("I explore", "You see nothing.")
        assert len(state.active_tropes) == 0

    @pytest.mark.asyncio
    async def test_llm_trope_activation_already_active_skipped(self):
        """Already-active tropes from LLM activation don't crash."""
        from sidequest.state_processor import StateUpdateProcessor

        trope_def = _make_trope_definition("betrayal", triggers=["betrayal"])
        genre_pack = _make_genre_pack(tropes=[trope_def])
        state = _make_state()
        state.activate_trope("betrayal")  # Already active

        llm_response = json.dumps({
            "trope_activations": ["betrayal"],
        })

        processor = StateUpdateProcessor(
            state=state,
            genre_pack=genre_pack,
            composer=_make_mock_composer(),
            sessions={"world_state": _make_mock_session(llm_response)},
        )

        # Should not raise, trope count stays at 1
        await processor.process_turn("betrayal!", "More betrayal.")
        active = [t for t in state.active_tropes if t.trope_definition_id == "betrayal"]
        assert len(active) == 1

    @pytest.mark.asyncio
    async def test_multi_word_triggers_work_via_llm(self):
        """Multi-word trigger phrases work because the LLM evaluates semantically.

        This is the regression test for the original bug: word-split couldn't
        match "use of magic" or "player encounters a martial arts school".
        The LLM approach doesn't depend on word-level matching.
        """
        from sidequest.state_processor import StateUpdateProcessor

        trope_def = _make_trope_definition(
            "inquisition_closes_in",
            triggers=["use of magic", "discovery of arcane items", "encounter with hedge witch"],
        )
        genre_pack = _make_genre_pack(tropes=[trope_def])
        state = _make_state()

        # LLM recognizes the semantic match and returns trope activation
        llm_response = json.dumps({
            "location": "The Forest Clearing",
            "notes": "The wizard cast a fireball — magic use detected.",
            "trope_activations": ["inquisition_closes_in"],
        })

        processor = StateUpdateProcessor(
            state=state,
            genre_pack=genre_pack,
            composer=_make_mock_composer(),
            sessions={"world_state": _make_mock_session(llm_response)},
        )

        await processor.process_turn(
            "I cast a fireball at the bandits",
            "Flames erupt from your hands, scattering the bandits.",
        )

        active_ids = [t.trope_definition_id for t in state.active_tropes]
        assert "inquisition_closes_in" in active_ids


# ===========================================================================
# AC2: Quest creation from narrative hooks
# ===========================================================================


class TestQuestCreationFromPatch:
    """World state agent must create quest entries from narrative hooks."""

    @pytest.mark.asyncio
    async def test_quest_created_from_patch(self):
        """quest_updates with new entries populate quest_log.

        AC2: quest_log contains entry with status "active".
        """
        from sidequest.state_processor import StateUpdateProcessor

        state = _make_state()
        genre_pack = _make_genre_pack()

        llm_response = json.dumps({
            "quest_updates": {"clear_false_charges": "active"},
            "notes": "The player has been wrongly accused.",
        })

        processor = StateUpdateProcessor(
            state=state,
            genre_pack=genre_pack,
            composer=_make_mock_composer(),
            sessions={"world_state": _make_mock_session(llm_response)},
        )

        await processor.process_turn(
            "I demand to know why I'm being accused",
            "The magistrate shows you forged documents bearing your seal.",
        )

        assert "clear_false_charges" in state.quest_log
        assert state.quest_log["clear_false_charges"] == "active"

    @pytest.mark.asyncio
    async def test_quest_status_updated(self):
        """Existing quests can be updated to completed/failed."""
        from sidequest.state_processor import StateUpdateProcessor

        state = _make_state()
        state.quest_log["find_the_key"] = "active"
        genre_pack = _make_genre_pack()

        llm_response = json.dumps({
            "quest_updates": {"find_the_key": "completed"},
        })

        processor = StateUpdateProcessor(
            state=state,
            genre_pack=genre_pack,
            composer=_make_mock_composer(),
            sessions={"world_state": _make_mock_session(llm_response)},
        )

        await processor.process_turn(
            "I use the key on the door",
            "The lock clicks open. The key crumbles to dust.",
        )

        assert state.quest_log["find_the_key"] == "completed"


# ===========================================================================
# AC3: Passive progression regression tests
# ===========================================================================


class TestPassiveProgressionRegression:
    """Existing passive progression must still work after the fix."""

    @pytest.mark.asyncio
    async def test_accelerator_keywords_still_work(self):
        """Accelerator keywords in narration still boost trope progression.

        AC3: Existing passive progression unaffected.
        """
        from sidequest.state_processor import StateUpdateProcessor

        trope_def = _make_trope_definition(
            "rising_darkness",
            accelerators=["darkness", "shadow"],
            decelerators=["light"],
        )
        genre_pack = _make_genre_pack(tropes=[trope_def])
        state = _make_state()
        state.activate_trope("rising_darkness")

        processor = StateUpdateProcessor(
            state=state,
            genre_pack=genre_pack,
            composer=_make_mock_composer(),
            sessions={"world_state": _make_mock_session()},
        )

        await processor.process_turn(
            "I enter the shadow realm",
            "Darkness engulfs you.",
        )

        ts = next(t for t in state.active_tropes if t.trope_definition_id == "rising_darkness")
        assert ts.progression > 0.0

    @pytest.mark.asyncio
    async def test_passive_tick_still_advances(self):
        """Passive rate_per_turn still ticks tropes each turn."""
        from sidequest.state_processor import StateUpdateProcessor

        trope_def = _make_trope_definition("slow_burn")
        # Manually set passive progression with rate
        trope_def.passive_progression = PassiveProgression(
            rate_per_turn=0.05,
        )
        genre_pack = _make_genre_pack(tropes=[trope_def])
        state = _make_state()
        state.activate_trope("slow_burn")

        processor = StateUpdateProcessor(
            state=state,
            genre_pack=genre_pack,
            composer=_make_mock_composer(),
            sessions={"world_state": _make_mock_session()},
        )

        await processor.process_turn("I wait", "Time passes.")

        ts = next(t for t in state.active_tropes if t.trope_definition_id == "slow_burn")
        assert ts.progression == pytest.approx(0.05, abs=0.01)


# ===========================================================================
# AC5: Available trope definitions injected into world_state context
# ===========================================================================


class TestTropeDefinitionInjection:
    """World state context must include available trope definitions."""

    def test_available_tropes_in_context(self):
        """format_world_state_context includes available tropes with triggers.

        AC5: The world_state agent can see what tropes exist and when to activate.
        """
        from sidequest.agents.world_state import format_world_state_context

        trope_defs = [
            _make_trope_definition(
                "inquisition_closes_in",
                triggers=["use of magic", "encounter with hedge witch"],
            ),
            _make_trope_definition(
                "heir_resurfaces",
                triggers=["mention of Aldric bloodline"],
            ),
        ]
        state = _make_state()

        context = format_world_state_context(state, available_tropes=trope_defs)

        # Must contain trope IDs and their triggers
        assert "inquisition_closes_in" in context
        assert "use of magic" in context
        assert "heir_resurfaces" in context
        assert "mention of Aldric bloodline" in context

    def test_no_tropes_no_section(self):
        """No trope section when no tropes defined."""
        from sidequest.agents.world_state import format_world_state_context

        state = _make_state()
        context = format_world_state_context(state, available_tropes=[])
        assert "Available Tropes" not in context


# ===========================================================================
# Prompt content tests
# ===========================================================================


class TestWorldStatePromptContent:
    """World state agent prompt must contain quest and trope instructions."""

    def test_prompt_contains_quest_tracking_section(self):
        """WORLD_STATE_SYSTEM_PROMPT must have a [QUEST TRACKING] section."""
        from sidequest.agents.world_state import WORLD_STATE_SYSTEM_PROMPT

        assert "[QUEST TRACKING]" in WORLD_STATE_SYSTEM_PROMPT

    def test_quest_tracking_instructs_creation(self):
        """Quest tracking section must instruct the agent to CREATE new quests."""
        from sidequest.agents.world_state import WORLD_STATE_SYSTEM_PROMPT

        # Find the quest tracking section
        idx = WORLD_STATE_SYSTEM_PROMPT.find("[QUEST TRACKING]")
        assert idx >= 0
        section = WORLD_STATE_SYSTEM_PROMPT[idx:idx + 500]
        # Must mention creating new quests, not just updating
        assert "create" in section.lower() or "new quest" in section.lower()

    def test_prompt_contains_trope_activation_section(self):
        """WORLD_STATE_SYSTEM_PROMPT must have a [TROPE ACTIVATION] section."""
        from sidequest.agents.world_state import WORLD_STATE_SYSTEM_PROMPT

        assert "[TROPE ACTIVATION]" in WORLD_STATE_SYSTEM_PROMPT

    def test_trope_activation_mentions_trope_activations_field(self):
        """Trope activation section must reference the trope_activations output field."""
        from sidequest.agents.world_state import WORLD_STATE_SYSTEM_PROMPT

        idx = WORLD_STATE_SYSTEM_PROMPT.find("[TROPE ACTIVATION]")
        assert idx >= 0
        section = WORLD_STATE_SYSTEM_PROMPT[idx:idx + 500]
        assert "trope_activations" in section

    def test_prompt_schema_example_includes_trope_activations(self):
        """The JSON schema example in the prompt must show trope_activations."""
        from sidequest.agents.world_state import WORLD_STATE_SYSTEM_PROMPT

        assert '"trope_activations"' in WORLD_STATE_SYSTEM_PROMPT
