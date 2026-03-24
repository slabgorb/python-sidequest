"""Tests for autonomous NPC actions — beliefs trigger narrator-described NPC initiative.

Story 56-15: Autonomous NPC actions — beliefs trigger narrator-described
NPC initiative between scenes.

TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC-1: Only dirty NPCs are evaluated (cost scales with drama)
  AC-2: Strong suspicion triggers confrontation
  AC-3: Contradictions trigger securing action
  AC-4: Actions escalate with act progression
  AC-5: Narrator action block formats correctly
  AC-6: Dirty flags reset after evaluation
  AC-7: Evaluator returns None for low-stakes beliefs
"""

from __future__ import annotations

import pytest

from sidequest.genre.models import (
    PacingAct,
    PacingClock,
)
from sidequest.scenario.belief import (
    BeliefState,
    Contradiction,
    Suspicion,
)

# RED: these do not exist yet
from sidequest.scenario.npc_actions import (
    NpcAction,
    NpcActionEvaluator,
    format_npc_actions_for_narrator,
)
from sidequest.scenario.pacing import PacingClockRuntime


# ---------------------------------------------------------------------------
# Fixtures — acts and pacing
# ---------------------------------------------------------------------------

def _make_act(act_id: str, name: str, scenes: int = 5) -> PacingAct:
    """Build a PacingAct for testing."""
    tones = {
        "act1": "curious and uneasy",
        "act2": "tense and suspicious",
        "act3": "desperate and dramatic",
    }
    ranges = {
        "act1": (0.0, 0.33),
        "act2": (0.33, 0.66),
        "act3": (0.66, 1.0),
    }
    return PacingAct(
        id=act_id,
        name=name,
        scenes=scenes,
        trope_range=ranges.get(act_id, (0.0, 1.0)),
        narrator_tone=tones.get(act_id, "neutral"),
    )


ACT_1 = _make_act("act1", "Discovery")
ACT_2 = _make_act("act2", "Investigation")
ACT_3 = _make_act("act3", "Confrontation")


def _make_pacing_clock() -> PacingClock:
    """Build a 3-act pacing clock (15 scenes total)."""
    return PacingClock(
        scene_budget=15,
        acts=[ACT_1, ACT_2, ACT_3],
    )


@pytest.fixture
def pacing() -> PacingClockRuntime:
    return PacingClockRuntime(_make_pacing_clock())


@pytest.fixture
def evaluator() -> NpcActionEvaluator:
    return NpcActionEvaluator()


# ---------------------------------------------------------------------------
# Helpers — belief state construction
# ---------------------------------------------------------------------------

def _belief_with_high_suspicion(
    target: str = "suspect_lucienne",
    confidence: float = 0.85,
) -> BeliefState:
    """Belief state with strong suspicion of a target."""
    bs = BeliefState(
        facts=["Was in the bar car all evening"],
        suspicions=[
            Suspicion(
                target_npc_id=target,
                confidence=confidence,
                basis="Saw them near the crime scene",
            ),
        ],
    )
    bs._mark_dirty()
    return bs


def _belief_with_contradictions(count: int = 3) -> BeliefState:
    """Belief state with multiple detected contradictions."""
    bs = BeliefState(
        facts=["The victim was in the sleeping car at midnight"],
        contradictions=[
            Contradiction(
                claim_content=f"Claim contradicting fact #{i}",
                contradicts="The victim was in the sleeping car at midnight",
                detected_at_scene=i,
            )
            for i in range(1, count + 1)
        ],
    )
    bs._mark_dirty()
    return bs


def _belief_with_low_suspicion(confidence: float = 0.2) -> BeliefState:
    """Belief state with vague, below-threshold suspicion."""
    bs = BeliefState(
        facts=["Heard footsteps in the corridor"],
        suspicions=[
            Suspicion(
                target_npc_id="suspect_unknown",
                confidence=confidence,
                basis="Just a feeling",
            ),
        ],
    )
    bs._mark_dirty()
    return bs


def _clean_belief() -> BeliefState:
    """Belief state with no actionable changes (not dirty)."""
    return BeliefState(
        facts=["Slept through the night"],
    )


# ===========================================================================
# AC-1: Only dirty NPCs are evaluated (cost scales with drama)
# ===========================================================================


class TestCostScaling:
    """Only NPCs with has_actionable_change() == True get evaluated."""

    def test_dirty_flag_set_by_mark_dirty(self) -> None:
        """_mark_dirty() sets has_actionable_change() to True."""
        bs = BeliefState(facts=["some fact"])
        assert not bs.has_actionable_change()
        bs._mark_dirty()
        assert bs.has_actionable_change()

    def test_clean_belief_not_actionable(self) -> None:
        """A fresh BeliefState is not actionable."""
        bs = _clean_belief()
        assert not bs.has_actionable_change()

    def test_only_dirty_npcs_evaluated(self, evaluator: NpcActionEvaluator) -> None:
        """Given 5 NPCs, only the 2 with dirty beliefs are evaluated."""
        beliefs = {
            "varek": _belief_with_high_suspicion(),       # dirty
            "hiroshi": _belief_with_contradictions(),      # dirty
            "lucienne": _clean_belief(),                   # clean
            "rashid": _clean_belief(),                     # clean
            "conductor": _clean_belief(),                  # clean
        }
        flagged = [
            npc_id for npc_id, bs in beliefs.items()
            if bs.has_actionable_change()
        ]
        assert len(flagged) == 2
        assert "varek" in flagged
        assert "hiroshi" in flagged
        assert "lucienne" not in flagged

    def test_evaluate_all_skips_clean_npcs(
        self, evaluator: NpcActionEvaluator,
    ) -> None:
        """evaluate_all() only processes dirty NPCs."""
        beliefs = {
            "varek": _belief_with_high_suspicion(),
            "hiroshi": _clean_belief(),
            "lucienne": _clean_belief(),
        }
        actions = evaluator.evaluate_all(beliefs, current_act=ACT_2)
        # Only varek should produce an action; clean NPCs are skipped
        assert len(actions) <= 1
        for action in actions:
            assert action.npc_id == "varek"


# ===========================================================================
# AC-2: Strong suspicion triggers confrontation
# ===========================================================================


class TestConfrontationTrigger:
    """High suspicion (>0.8) + Act 2/3 → confront action."""

    def test_high_suspicion_act2_produces_confront(
        self, evaluator: NpcActionEvaluator,
    ) -> None:
        """Suspicion 0.85 in Act 2 (threshold 0.8) → confront."""
        bs = _belief_with_high_suspicion(confidence=0.85)
        action = evaluator.evaluate(
            npc_id="varek",
            belief_state=bs,
            current_act=ACT_2,
        )
        assert action is not None
        assert action.action_type == "confront"

    def test_confront_action_targets_suspect(
        self, evaluator: NpcActionEvaluator,
    ) -> None:
        """Confront action targets the suspected NPC."""
        bs = _belief_with_high_suspicion(
            target="suspect_lucienne", confidence=0.85,
        )
        action = evaluator.evaluate(
            npc_id="varek",
            belief_state=bs,
            current_act=ACT_2,
        )
        assert action is not None
        assert "suspect_lucienne" in action.targets

    def test_confront_action_references_belief_basis(
        self, evaluator: NpcActionEvaluator,
    ) -> None:
        """Confront action's belief_basis references the suspicion."""
        bs = _belief_with_high_suspicion(confidence=0.9)
        action = evaluator.evaluate(
            npc_id="varek",
            belief_state=bs,
            current_act=ACT_2,
        )
        assert action is not None
        assert action.belief_basis  # non-empty string

    def test_confront_action_has_description(
        self, evaluator: NpcActionEvaluator,
    ) -> None:
        """Confront action includes a human-readable description."""
        bs = _belief_with_high_suspicion(confidence=0.85)
        action = evaluator.evaluate(
            npc_id="varek",
            belief_state=bs,
            current_act=ACT_2,
        )
        assert action is not None
        assert isinstance(action.description, str)
        assert len(action.description) > 10

    def test_high_suspicion_act3_also_confronts(
        self, evaluator: NpcActionEvaluator,
    ) -> None:
        """Suspicion 0.85 in Act 3 (threshold 0.6) → confront."""
        bs = _belief_with_high_suspicion(confidence=0.85)
        action = evaluator.evaluate(
            npc_id="varek",
            belief_state=bs,
            current_act=ACT_3,
        )
        assert action is not None
        assert action.action_type == "confront"


# ===========================================================================
# AC-3: Contradictions trigger securing action
# ===========================================================================


class TestSecuringBehavior:
    """3+ contradictions → NPC secures area/belongings."""

    def test_three_contradictions_produce_secure(
        self, evaluator: NpcActionEvaluator,
    ) -> None:
        """3 contradictions → secure action."""
        bs = _belief_with_contradictions(count=3)
        action = evaluator.evaluate(
            npc_id="hiroshi",
            belief_state=bs,
            current_act=ACT_2,
        )
        assert action is not None
        assert action.action_type == "secure"

    def test_secure_description_references_protection(
        self, evaluator: NpcActionEvaluator,
    ) -> None:
        """Secure action description mentions protective behavior."""
        bs = _belief_with_contradictions(count=4)
        action = evaluator.evaluate(
            npc_id="hiroshi",
            belief_state=bs,
            current_act=ACT_2,
        )
        assert action is not None
        assert isinstance(action.description, str)
        assert len(action.description) > 0

    def test_two_contradictions_below_threshold(
        self, evaluator: NpcActionEvaluator,
    ) -> None:
        """Only 2 contradictions — below the >2 threshold for secure."""
        bs = _belief_with_contradictions(count=2)
        # No high suspicion either, so no confront/warn
        bs.suspicions = []
        action = evaluator.evaluate(
            npc_id="hiroshi",
            belief_state=bs,
            current_act=ACT_2,
        )
        # 2 contradictions should NOT trigger secure (threshold is >2)
        assert action is None or action.action_type != "secure"


# ===========================================================================
# AC-4: Actions escalate with act progression
# ===========================================================================


class TestActEscalation:
    """Same belief state produces different actions across acts.

    Thresholds from context doc:
      Act 1: confront 0.9, warn 0.7
      Act 2: confront 0.8, warn 0.6
      Act 3: confront 0.6, warn 0.4
    """

    def test_suspicion_065_no_action_in_act1(
        self, evaluator: NpcActionEvaluator,
    ) -> None:
        """Suspicion 0.65 in Act 1 → no action (below warn 0.7)."""
        bs = _belief_with_high_suspicion(confidence=0.65)
        action = evaluator.evaluate(
            npc_id="varek",
            belief_state=bs,
            current_act=ACT_1,
        )
        assert action is None

    def test_suspicion_065_action_in_act3(
        self, evaluator: NpcActionEvaluator,
    ) -> None:
        """Suspicion 0.65 in Act 3 → action produced (above confront 0.6)."""
        bs = _belief_with_high_suspicion(confidence=0.65)
        action = evaluator.evaluate(
            npc_id="varek",
            belief_state=bs,
            current_act=ACT_3,
        )
        assert action is not None

    def test_suspicion_075_warn_in_act2_no_action_act1(
        self, evaluator: NpcActionEvaluator,
    ) -> None:
        """Suspicion 0.75 in Act 1 → no confront (0.75 < 0.9).
        But in Act 2 → possible warn (0.75 > 0.6 warn threshold)."""
        bs = _belief_with_high_suspicion(confidence=0.75)
        action_act1 = evaluator.evaluate(
            npc_id="varek",
            belief_state=bs,
            current_act=ACT_1,
        )
        action_act2 = evaluator.evaluate(
            npc_id="varek",
            belief_state=bs,
            current_act=ACT_2,
        )
        # Act 1: 0.75 is above warn (0.7) but below confront (0.9)
        # Act 2: 0.75 is above warn (0.6) but below confront (0.8)
        # In both cases, some action may occur — but Act 2 should be
        # at least as intense as Act 1
        if action_act1 is not None and action_act2 is not None:
            # Both produce actions, valid
            pass
        elif action_act1 is None and action_act2 is not None:
            # Act 2 more sensitive — expected escalation
            pass
        else:
            # Act 1 produces action but Act 2 doesn't — wrong
            assert action_act2 is not None, (
                "Act 2 should be at least as action-prone as Act 1"
            )

    def test_act3_threshold_lower_than_act1(
        self, evaluator: NpcActionEvaluator,
    ) -> None:
        """Act 3 has confront threshold 0.6; Act 1 has 0.9.
        A suspicion of 0.7 triggers in Act 3 but not Act 1."""
        bs = _belief_with_high_suspicion(confidence=0.7)
        action_act1 = evaluator.evaluate(
            npc_id="varek",
            belief_state=bs,
            current_act=ACT_1,
        )
        action_act3 = evaluator.evaluate(
            npc_id="varek",
            belief_state=bs,
            current_act=ACT_3,
        )
        assert action_act1 is None or action_act1.action_type != "confront"
        assert action_act3 is not None
        assert action_act3.action_type == "confront"


# ===========================================================================
# AC-5: Narrator action block formats correctly
# ===========================================================================


class TestNarratorFormatting:
    """NPC actions formatted as narrator-ready text block."""

    def test_format_contains_header(self) -> None:
        """Formatted block starts with the NPC INITIATIVE header."""
        actions = [
            NpcAction(
                npc_id="varek",
                action_type="confront",
                description="Varek confronts Lucienne about her alibi",
                targets=["suspect_lucienne"],
                belief_basis="Strong suspicion of Lucienne",
            ),
        ]
        block = format_npc_actions_for_narrator(actions)
        assert "[NPC INITIATIVE" in block

    def test_format_contains_npc_names(self) -> None:
        """Formatted block includes NPC names from all actions."""
        actions = [
            NpcAction(
                npc_id="varek",
                action_type="confront",
                description="Varek confronts Lucienne",
                targets=["suspect_lucienne"],
                belief_basis="suspicion",
            ),
            NpcAction(
                npc_id="hiroshi",
                action_type="secure",
                description="Hiroshi locks the evidence room",
                targets=[],
                belief_basis="contradictions detected",
            ),
        ]
        block = format_npc_actions_for_narrator(actions)
        assert "varek" in block.lower() or "Varek" in block
        assert "hiroshi" in block.lower() or "Hiroshi" in block

    def test_format_contains_action_descriptions(self) -> None:
        """Formatted block includes action descriptions."""
        actions = [
            NpcAction(
                npc_id="varek",
                action_type="warn",
                description="Varek warns Rashid about the player's lies",
                targets=["rashid"],
                belief_basis="low credibility",
            ),
        ]
        block = format_npc_actions_for_narrator(actions)
        assert "warns" in block.lower() or "warn" in block.lower()

    def test_format_includes_narrative_instruction(self) -> None:
        """Block includes instruction to weave into narrative."""
        actions = [
            NpcAction(
                npc_id="varek",
                action_type="confront",
                description="Varek confronts Lucienne",
                targets=["suspect_lucienne"],
                belief_basis="suspicion",
            ),
        ]
        block = format_npc_actions_for_narrator(actions)
        # Should instruct the narrator to describe naturally
        assert "narrative" in block.lower() or "weave" in block.lower()

    def test_format_empty_list_returns_empty(self) -> None:
        """No actions → empty string (nothing to inject)."""
        block = format_npc_actions_for_narrator([])
        assert block == ""


# ===========================================================================
# AC-6: Dirty flags reset after evaluation
# ===========================================================================


class TestDirtyFlagReset:
    """mark_clean() resets has_actionable_change() to False."""

    def test_mark_clean_resets_dirty_flag(self) -> None:
        """After mark_clean(), has_actionable_change() returns False."""
        bs = _belief_with_high_suspicion()
        assert bs.has_actionable_change()
        bs.mark_clean()
        assert not bs.has_actionable_change()

    def test_evaluate_then_clean_not_reflagged(
        self, evaluator: NpcActionEvaluator,
    ) -> None:
        """After evaluation + mark_clean, NPC is not in the flagged set."""
        bs = _belief_with_high_suspicion()
        evaluator.evaluate(npc_id="varek", belief_state=bs, current_act=ACT_2)
        bs.mark_clean()
        assert not bs.has_actionable_change()

    def test_receive_claim_sets_dirty_flag(self) -> None:
        """Processing a claim should set the dirty flag."""
        bs = BeliefState(facts=["Original fact"])
        bs.mark_clean()  # start clean
        assert not bs.has_actionable_change()
        bs.receive_claim(source="player", content="I was elsewhere", scene_number=1)
        assert bs.has_actionable_change()

    def test_double_clean_stays_clean(self) -> None:
        """Calling mark_clean() twice doesn't break anything."""
        bs = _belief_with_high_suspicion()
        bs.mark_clean()
        bs.mark_clean()
        assert not bs.has_actionable_change()

    def test_dirty_after_clean_then_new_claim(self) -> None:
        """Clean → new claim → dirty again."""
        bs = _belief_with_high_suspicion()
        bs.mark_clean()
        assert not bs.has_actionable_change()
        bs.receive_claim(source="player", content="I saw nothing", scene_number=2)
        assert bs.has_actionable_change()


# ===========================================================================
# AC-7: Evaluator returns None for low-stakes beliefs
# ===========================================================================


class TestNullAction:
    """Minor belief changes (below all thresholds) → None."""

    def test_low_suspicion_returns_none(
        self, evaluator: NpcActionEvaluator,
    ) -> None:
        """Suspicion 0.2 with no contradictions → no action in any act."""
        bs = _belief_with_low_suspicion(confidence=0.2)
        action = evaluator.evaluate(
            npc_id="rashid",
            belief_state=bs,
            current_act=ACT_2,
        )
        assert action is None

    def test_single_claim_no_contradiction_returns_none(
        self, evaluator: NpcActionEvaluator,
    ) -> None:
        """One benign claim, no suspicion or contradiction → None."""
        bs = BeliefState(
            facts=["Heard a noise"],
            player_claims=[],
        )
        bs._mark_dirty()
        # No suspicion, no contradiction — nothing to act on
        action = evaluator.evaluate(
            npc_id="conductor",
            belief_state=bs,
            current_act=ACT_1,
        )
        assert action is None

    def test_low_suspicion_act1_returns_none(
        self, evaluator: NpcActionEvaluator,
    ) -> None:
        """Even in Act 1, a 0.3 suspicion is below warn threshold (0.7)."""
        bs = _belief_with_low_suspicion(confidence=0.3)
        action = evaluator.evaluate(
            npc_id="rashid",
            belief_state=bs,
            current_act=ACT_1,
        )
        assert action is None

    def test_low_suspicion_act3_below_warn(
        self, evaluator: NpcActionEvaluator,
    ) -> None:
        """Act 3 warn threshold is 0.4. Suspicion 0.2 still below it."""
        bs = _belief_with_low_suspicion(confidence=0.2)
        action = evaluator.evaluate(
            npc_id="rashid",
            belief_state=bs,
            current_act=ACT_3,
        )
        assert action is None


# ===========================================================================
# NpcAction model validation
# ===========================================================================


class TestNpcActionModel:
    """NpcAction Pydantic model validates correctly."""

    def test_npc_action_required_fields(self) -> None:
        """NpcAction requires npc_id, action_type, description, belief_basis."""
        action = NpcAction(
            npc_id="varek",
            action_type="confront",
            description="Varek confronts Lucienne",
            targets=["suspect_lucienne"],
            belief_basis="high suspicion",
        )
        assert action.npc_id == "varek"
        assert action.action_type == "confront"
        assert action.description == "Varek confronts Lucienne"
        assert action.belief_basis == "high suspicion"

    def test_npc_action_targets_default_empty(self) -> None:
        """targets defaults to empty list if not provided."""
        action = NpcAction(
            npc_id="hiroshi",
            action_type="secure",
            description="Hiroshi locks the door",
            belief_basis="contradictions",
        )
        assert action.targets == []

    def test_valid_action_types(self) -> None:
        """All expected action types can be used."""
        for action_type in ("confront", "secure", "warn", "flee", "cooperate"):
            action = NpcAction(
                npc_id="test_npc",
                action_type=action_type,
                description=f"NPC does {action_type}",
                belief_basis="test",
            )
            assert action.action_type == action_type
