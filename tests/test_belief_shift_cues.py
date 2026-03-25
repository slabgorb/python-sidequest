"""Tests for belief shift narrator cues — observable NPC behavior changes.

Story 56-16: Belief shift narrator cues — observable NPC behavior changes
signal manipulation worked.

TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC-1: NPC behavior description system exists (behavioral delta tracker)
  AC-2: Narrator cues respond to belief state changes
  AC-3: Observable changes reflect magnitude of belief shift
  AC-4: Integration with autonomous NPC actions — behavior changes in scene narration
  AC-5: Test coverage for narrator cue generation based on belief deltas
"""

from __future__ import annotations

import pytest

from sidequest.genre.models import PacingAct, PacingClock
from sidequest.scenario.belief import (
    BeliefState,
    Claim,
    Contradiction,
    Suspicion,
)

# RED: these modules/classes do not exist yet
from sidequest.scenario.belief_shift_cues import (
    BehavioralDelta,
    BeliefShiftCue,
    BeliefShiftCueGenerator,
    compute_behavioral_delta,
    format_belief_shift_cues_for_narrator,
)


# ---------------------------------------------------------------------------
# Fixtures — acts (reused from test_autonomous_npc_actions pattern)
# ---------------------------------------------------------------------------

def _make_act(act_id: str, name: str, scenes: int = 5) -> PacingAct:
    tones = {
        "act_1": "curious and uneasy",
        "act_2": "tense and suspicious",
        "act_3": "desperate and dramatic",
    }
    ranges = {
        "act_1": (0.0, 0.33),
        "act_2": (0.33, 0.66),
        "act_3": (0.66, 1.0),
    }
    return PacingAct(
        id=act_id,
        name=name,
        scenes=scenes,
        trope_range=ranges.get(act_id, (0.0, 1.0)),
        narrator_tone=tones.get(act_id, "neutral"),
    )


ACT_1 = _make_act("act_1", "Discovery")
ACT_2 = _make_act("act_2", "Investigation")
ACT_3 = _make_act("act_3", "Confrontation")


# ---------------------------------------------------------------------------
# Helpers — belief state snapshots
# ---------------------------------------------------------------------------

def _baseline_belief() -> BeliefState:
    """Neutral starting belief — no suspicions, no claims, no contradictions."""
    return BeliefState(
        facts=["Was in the bar car all evening"],
    )


def _belief_after_trusted_claim() -> BeliefState:
    """Belief state after receiving a believed claim (cooperative shift)."""
    bs = BeliefState(
        facts=["Was in the bar car all evening"],
        player_claims=[
            Claim(
                source="player",
                content="I saw Lucienne near the engine room",
                scene_number=3,
                believed=True,
            ),
        ],
        credibility={"player": 0.6},
    )
    bs._mark_dirty()
    return bs


def _belief_after_contradiction() -> BeliefState:
    """Belief state after detecting a contradiction (suspicious/evasive shift)."""
    bs = BeliefState(
        facts=["The victim was in the sleeping car at midnight"],
        player_claims=[
            Claim(
                source="player",
                content="The victim was in the dining car at midnight",
                scene_number=4,
                believed=False,
            ),
        ],
        contradictions=[
            Contradiction(
                claim_content="The victim was in the dining car at midnight",
                contradicts="The victim was in the sleeping car at midnight",
                detected_at_scene=4,
            ),
        ],
        credibility={"player": 0.35},
    )
    bs._mark_dirty()
    return bs


def _belief_after_major_shift() -> BeliefState:
    """Belief state after major changes — new suspicion + multiple claims."""
    bs = BeliefState(
        facts=[
            "Was in the bar car all evening",
            "Heard raised voices at 23:30",
        ],
        suspicions=[
            Suspicion(
                target_npc_id="suspect_lucienne",
                confidence=0.7,
                basis="Player provided compelling evidence",
            ),
        ],
        player_claims=[
            Claim(source="player", content="I found a bloody glove in Lucienne's berth",
                  scene_number=5, believed=True),
            Claim(source="player", content="The conductor saw her leave at midnight",
                  scene_number=5, believed=True),
        ],
        credibility={"player": 0.7},
    )
    bs._mark_dirty()
    return bs


def _belief_with_eroded_trust() -> BeliefState:
    """Belief state where player credibility has dropped significantly."""
    bs = BeliefState(
        facts=["The victim was in the sleeping car at midnight"],
        player_claims=[
            Claim(source="player", content="Lie one", scene_number=2, believed=False),
            Claim(source="player", content="Lie two", scene_number=3, believed=False),
        ],
        contradictions=[
            Contradiction(
                claim_content="Lie one",
                contradicts="The victim was in the sleeping car at midnight",
                detected_at_scene=2,
            ),
            Contradiction(
                claim_content="Lie two",
                contradicts="The victim was in the sleeping car at midnight",
                detected_at_scene=3,
            ),
        ],
        credibility={"player": 0.15},
    )
    bs._mark_dirty()
    return bs


# ===========================================================================
# AC-1: NPC behavior description system exists (behavioral delta tracker)
# ===========================================================================


class TestBehavioralDeltaTracker:
    """BehavioralDelta captures before/after belief snapshots and computes diffs."""

    def test_compute_delta_from_two_states(self) -> None:
        """compute_behavioral_delta() produces a BehavioralDelta from before/after."""
        before = _baseline_belief()
        after = _belief_after_trusted_claim()
        delta = compute_behavioral_delta(
            npc_id="varek",
            before=before,
            after=after,
        )
        assert isinstance(delta, BehavioralDelta)
        assert delta.npc_id == "varek"

    def test_delta_tracks_new_claims(self) -> None:
        """Delta detects new claims added between snapshots."""
        before = _baseline_belief()
        after = _belief_after_trusted_claim()
        delta = compute_behavioral_delta(npc_id="varek", before=before, after=after)
        assert delta.new_claims_count > 0

    def test_delta_tracks_new_contradictions(self) -> None:
        """Delta detects new contradictions added between snapshots."""
        before = _baseline_belief()
        after = _belief_after_contradiction()
        delta = compute_behavioral_delta(npc_id="varek", before=before, after=after)
        assert delta.new_contradictions_count > 0

    def test_delta_tracks_suspicion_changes(self) -> None:
        """Delta detects new or strengthened suspicions."""
        before = _baseline_belief()
        after = _belief_after_major_shift()
        delta = compute_behavioral_delta(npc_id="varek", before=before, after=after)
        assert delta.suspicion_delta > 0.0

    def test_delta_tracks_credibility_changes(self) -> None:
        """Delta tracks credibility shifts for claim sources."""
        before = BeliefState(
            facts=["A fact"],
            credibility={"player": 0.5},
        )
        after = BeliefState(
            facts=["A fact"],
            credibility={"player": 0.2},
        )
        delta = compute_behavioral_delta(npc_id="varek", before=before, after=after)
        assert delta.credibility_shift != 0.0

    def test_delta_magnitude_reflects_total_change(self) -> None:
        """BehavioralDelta.magnitude is a scalar summarizing total belief change."""
        before = _baseline_belief()
        after = _belief_after_major_shift()
        delta = compute_behavioral_delta(npc_id="varek", before=before, after=after)
        assert delta.magnitude > 0.0
        assert isinstance(delta.magnitude, float)

    def test_no_change_produces_zero_magnitude(self) -> None:
        """Identical before/after produces magnitude ~0."""
        bs = _baseline_belief()
        delta = compute_behavioral_delta(npc_id="varek", before=bs, after=bs)
        assert delta.magnitude == pytest.approx(0.0)

    def test_delta_from_none_before(self) -> None:
        """When before is None (first encounter), delta treats everything as new."""
        after = _belief_after_trusted_claim()
        delta = compute_behavioral_delta(npc_id="varek", before=None, after=after)
        assert delta.magnitude > 0.0


# ===========================================================================
# AC-2: Narrator cues respond to belief state changes
# ===========================================================================


class TestNarratorCueGeneration:
    """BeliefShiftCueGenerator produces narrator cues from deltas."""

    @pytest.fixture
    def generator(self) -> BeliefShiftCueGenerator:
        return BeliefShiftCueGenerator()

    def test_trusted_claim_produces_cooperative_cue(
        self, generator: BeliefShiftCueGenerator,
    ) -> None:
        """NPC receiving a believed claim → cooperative/open behavior cue."""
        before = _baseline_belief()
        after = _belief_after_trusted_claim()
        delta = compute_behavioral_delta(npc_id="varek", before=before, after=after)
        cues = generator.generate(delta)
        assert len(cues) >= 1
        assert any(
            cue.behavioral_direction == "cooperative" for cue in cues
        )

    def test_contradiction_produces_suspicious_cue(
        self, generator: BeliefShiftCueGenerator,
    ) -> None:
        """NPC detecting a contradiction → suspicious/evasive behavior cue."""
        before = _baseline_belief()
        after = _belief_after_contradiction()
        delta = compute_behavioral_delta(npc_id="varek", before=before, after=after)
        cues = generator.generate(delta)
        assert len(cues) >= 1
        assert any(
            cue.behavioral_direction in ("suspicious", "guarded", "evasive")
            for cue in cues
        )

    def test_eroded_trust_produces_dismissive_cue(
        self, generator: BeliefShiftCueGenerator,
    ) -> None:
        """NPC whose trust in player drops below threshold → dismissive/hostile cue."""
        before = BeliefState(facts=["A fact"], credibility={"player": 0.5})
        after = _belief_with_eroded_trust()
        delta = compute_behavioral_delta(npc_id="varek", before=before, after=after)
        cues = generator.generate(delta)
        assert len(cues) >= 1
        assert any(
            cue.behavioral_direction in ("dismissive", "hostile", "guarded")
            for cue in cues
        )

    def test_new_suspicion_produces_watchful_cue(
        self, generator: BeliefShiftCueGenerator,
    ) -> None:
        """NPC gaining a new suspicion → watchful/tense behavior cue."""
        before = _baseline_belief()
        after = _belief_after_major_shift()
        delta = compute_behavioral_delta(npc_id="varek", before=before, after=after)
        cues = generator.generate(delta)
        assert any(
            cue.behavioral_direction in ("watchful", "tense", "suspicious")
            for cue in cues
        )

    def test_no_change_produces_no_cues(
        self, generator: BeliefShiftCueGenerator,
    ) -> None:
        """No belief change → no cues generated."""
        bs = _baseline_belief()
        delta = compute_behavioral_delta(npc_id="varek", before=bs, after=bs)
        cues = generator.generate(delta)
        assert len(cues) == 0

    def test_cue_has_required_fields(
        self, generator: BeliefShiftCueGenerator,
    ) -> None:
        """Each BeliefShiftCue has npc_id, description, behavioral_direction."""
        before = _baseline_belief()
        after = _belief_after_trusted_claim()
        delta = compute_behavioral_delta(npc_id="varek", before=before, after=after)
        cues = generator.generate(delta)
        assert len(cues) >= 1
        cue = cues[0]
        assert isinstance(cue, BeliefShiftCue)
        assert cue.npc_id == "varek"
        assert isinstance(cue.description, str)
        assert len(cue.description) > 0
        assert isinstance(cue.behavioral_direction, str)


# ===========================================================================
# AC-3: Observable changes reflect magnitude of belief shift
# ===========================================================================


class TestMagnitudeReflection:
    """Larger belief shifts produce more dramatic/numerous cues."""

    @pytest.fixture
    def generator(self) -> BeliefShiftCueGenerator:
        return BeliefShiftCueGenerator()

    def test_minor_shift_produces_subtle_cue(
        self, generator: BeliefShiftCueGenerator,
    ) -> None:
        """A single believed claim → subtle cue (intensity low)."""
        before = _baseline_belief()
        after = _belief_after_trusted_claim()
        delta = compute_behavioral_delta(npc_id="varek", before=before, after=after)
        cues = generator.generate(delta)
        assert len(cues) >= 1
        assert all(cue.intensity in ("subtle", "moderate") for cue in cues)

    def test_major_shift_produces_dramatic_cue(
        self, generator: BeliefShiftCueGenerator,
    ) -> None:
        """Major belief upheaval → dramatic cue (intensity high)."""
        before = _baseline_belief()
        after = _belief_after_major_shift()
        delta = compute_behavioral_delta(npc_id="varek", before=before, after=after)
        cues = generator.generate(delta)
        assert any(cue.intensity in ("dramatic", "overt") for cue in cues)

    def test_magnitude_ordering(self) -> None:
        """Major shift delta has higher magnitude than minor shift delta."""
        before = _baseline_belief()
        minor_delta = compute_behavioral_delta(
            npc_id="varek", before=before, after=_belief_after_trusted_claim(),
        )
        major_delta = compute_behavioral_delta(
            npc_id="varek", before=before, after=_belief_after_major_shift(),
        )
        assert major_delta.magnitude > minor_delta.magnitude

    def test_cue_intensity_field_is_valid(
        self, generator: BeliefShiftCueGenerator,
    ) -> None:
        """Cue intensity is one of the defined levels."""
        valid_intensities = {"subtle", "moderate", "dramatic", "overt"}
        before = _baseline_belief()
        after = _belief_after_major_shift()
        delta = compute_behavioral_delta(npc_id="varek", before=before, after=after)
        cues = generator.generate(delta)
        for cue in cues:
            assert cue.intensity in valid_intensities, (
                f"Invalid intensity '{cue.intensity}', expected one of {valid_intensities}"
            )

    def test_multiple_change_types_can_produce_multiple_cues(
        self, generator: BeliefShiftCueGenerator,
    ) -> None:
        """A delta with both new suspicion AND credibility drop can produce >1 cue."""
        before = BeliefState(
            facts=["A fact"],
            credibility={"player": 0.6},
        )
        after = BeliefState(
            facts=["A fact"],
            suspicions=[
                Suspicion(
                    target_npc_id="suspect_lucienne",
                    confidence=0.7,
                    basis="New evidence",
                ),
            ],
            contradictions=[
                Contradiction(
                    claim_content="A lie",
                    contradicts="A fact",
                    detected_at_scene=3,
                ),
            ],
            credibility={"player": 0.2},
        )
        after._mark_dirty()
        delta = compute_behavioral_delta(npc_id="varek", before=before, after=after)
        cues = generator.generate(delta)
        # Multiple independent changes should be able to produce multiple cues
        assert len(cues) >= 1


# ===========================================================================
# AC-4: Integration with autonomous NPC actions — behavior changes in narration
# ===========================================================================


class TestNarratorIntegration:
    """Belief shift cues format into narrator-injectable blocks."""

    def test_format_cues_produces_narrator_block(self) -> None:
        """format_belief_shift_cues_for_narrator() returns a narrator-ready string."""
        cues = [
            BeliefShiftCue(
                npc_id="varek",
                description="Varek's posture relaxes slightly, and he makes eye contact more readily",
                behavioral_direction="cooperative",
                intensity="subtle",
            ),
        ]
        block = format_belief_shift_cues_for_narrator(cues)
        assert isinstance(block, str)
        assert len(block) > 0

    def test_format_contains_behavior_shift_header(self) -> None:
        """Formatted block includes a recognizable header for the narrator."""
        cues = [
            BeliefShiftCue(
                npc_id="varek",
                description="Varek becomes noticeably more guarded",
                behavioral_direction="guarded",
                intensity="moderate",
            ),
        ]
        block = format_belief_shift_cues_for_narrator(cues)
        assert "[BEHAVIOR SHIFT" in block or "[NPC BEHAVIOR" in block

    def test_format_contains_npc_name(self) -> None:
        """Formatted block includes the NPC name."""
        cues = [
            BeliefShiftCue(
                npc_id="varek",
                description="Varek shifts nervously",
                behavioral_direction="suspicious",
                intensity="subtle",
            ),
        ]
        block = format_belief_shift_cues_for_narrator(cues)
        assert "varek" in block.lower()

    def test_format_contains_behavioral_description(self) -> None:
        """Formatted block includes the behavioral description text."""
        desc = "Varek's hands clench as he avoids your gaze"
        cues = [
            BeliefShiftCue(
                npc_id="varek",
                description=desc,
                behavioral_direction="evasive",
                intensity="moderate",
            ),
        ]
        block = format_belief_shift_cues_for_narrator(cues)
        assert desc in block or "avoids" in block.lower()

    def test_format_instructs_natural_weaving(self) -> None:
        """Block instructs narrator to weave behavior naturally, not as mechanics."""
        cues = [
            BeliefShiftCue(
                npc_id="varek",
                description="Varek seems more open",
                behavioral_direction="cooperative",
                intensity="subtle",
            ),
        ]
        block = format_belief_shift_cues_for_narrator(cues)
        # Should contain instruction to describe naturally
        lower = block.lower()
        assert "natural" in lower or "weave" in lower or "describe" in lower

    def test_format_multiple_npcs(self) -> None:
        """Multiple NPCs' cues all appear in the formatted block."""
        cues = [
            BeliefShiftCue(
                npc_id="varek",
                description="Varek relaxes",
                behavioral_direction="cooperative",
                intensity="subtle",
            ),
            BeliefShiftCue(
                npc_id="hiroshi",
                description="Hiroshi narrows his eyes",
                behavioral_direction="suspicious",
                intensity="moderate",
            ),
        ]
        block = format_belief_shift_cues_for_narrator(cues)
        assert "varek" in block.lower()
        assert "hiroshi" in block.lower()

    def test_format_empty_cues_returns_empty(self) -> None:
        """No cues → empty string (nothing to inject)."""
        block = format_belief_shift_cues_for_narrator([])
        assert block == ""

    def test_format_distinguishes_from_npc_actions(self) -> None:
        """Behavior shift block uses a different header than NPC INITIATIVE.

        NPC INITIATIVE (from 56-15) is for discrete actions (confront, warn).
        Behavior shifts are subtler, ongoing observable changes.
        """
        cues = [
            BeliefShiftCue(
                npc_id="varek",
                description="Varek speaks more carefully now",
                behavioral_direction="guarded",
                intensity="subtle",
            ),
        ]
        block = format_belief_shift_cues_for_narrator(cues)
        # Must NOT use the NPC INITIATIVE header — that's for actions
        assert "[NPC INITIATIVE" not in block


# ===========================================================================
# AC-5: Test coverage for narrator cue generation based on belief deltas
# ===========================================================================


class TestCueGenerationCoverage:
    """End-to-end: belief change → delta → cue → narrator block."""

    @pytest.fixture
    def generator(self) -> BeliefShiftCueGenerator:
        return BeliefShiftCueGenerator()

    def test_full_pipeline_trusted_claim(
        self, generator: BeliefShiftCueGenerator,
    ) -> None:
        """Player tells truth → NPC believes → cooperative cue → narrator block."""
        before = _baseline_belief()
        after = _belief_after_trusted_claim()

        delta = compute_behavioral_delta(npc_id="varek", before=before, after=after)
        cues = generator.generate(delta)
        block = format_belief_shift_cues_for_narrator(cues)

        assert len(cues) >= 1
        assert any(c.behavioral_direction == "cooperative" for c in cues)
        assert len(block) > 0
        assert "varek" in block.lower()

    def test_full_pipeline_contradiction(
        self, generator: BeliefShiftCueGenerator,
    ) -> None:
        """Player lies → contradiction detected → suspicious cue → narrator block."""
        before = _baseline_belief()
        after = _belief_after_contradiction()

        delta = compute_behavioral_delta(npc_id="hiroshi", before=before, after=after)
        cues = generator.generate(delta)
        block = format_belief_shift_cues_for_narrator(cues)

        assert len(cues) >= 1
        assert any(
            c.behavioral_direction in ("suspicious", "guarded", "evasive")
            for c in cues
        )
        assert len(block) > 0

    def test_full_pipeline_major_manipulation(
        self, generator: BeliefShiftCueGenerator,
    ) -> None:
        """Player provides compelling evidence → major shift → dramatic cue."""
        before = _baseline_belief()
        after = _belief_after_major_shift()

        delta = compute_behavioral_delta(npc_id="varek", before=before, after=after)
        cues = generator.generate(delta)
        block = format_belief_shift_cues_for_narrator(cues)

        assert delta.magnitude > 0.3  # significant change
        assert len(cues) >= 1
        assert len(block) > 0

    def test_full_pipeline_trust_erosion(
        self, generator: BeliefShiftCueGenerator,
    ) -> None:
        """Repeated lies → trust drops → dismissive behavior cue."""
        before = BeliefState(facts=["A fact"], credibility={"player": 0.5})
        after = _belief_with_eroded_trust()

        delta = compute_behavioral_delta(npc_id="rashid", before=before, after=after)
        cues = generator.generate(delta)
        block = format_belief_shift_cues_for_narrator(cues)

        assert len(cues) >= 1
        assert any(
            c.behavioral_direction in ("dismissive", "hostile", "guarded")
            for c in cues
        )
        assert "rashid" in block.lower()

    def test_receive_claim_then_compute_delta(
        self, generator: BeliefShiftCueGenerator,
    ) -> None:
        """Integration: use receive_claim() to mutate state, then compute delta."""
        before = BeliefState(
            facts=["The door was locked at midnight"],
        )
        # Snapshot before
        before_snapshot = before.model_copy(deep=True)

        # Player makes a claim
        before.receive_claim(
            source="player",
            content="I saw someone unlock the door at 23:50",
            scene_number=4,
        )
        after = before  # mutated in place

        delta = compute_behavioral_delta(
            npc_id="conductor", before=before_snapshot, after=after,
        )
        cues = generator.generate(delta)

        assert delta.new_claims_count >= 1
        assert len(cues) >= 1

    def test_claim_with_contradiction_shifts_to_suspicious(
        self, generator: BeliefShiftCueGenerator,
    ) -> None:
        """A claim that contradicts known facts shifts NPC toward suspicion."""
        before = BeliefState(
            facts=["The victim was alone in compartment 7"],
        )
        before_snapshot = before.model_copy(deep=True)

        # Player lies — contradicts a known fact
        before.receive_claim(
            source="player",
            content="The victim was with companions in compartment 7 at dinner",
            scene_number=5,
        )
        after = before

        delta = compute_behavioral_delta(
            npc_id="lucienne", before=before_snapshot, after=after,
        )
        cues = generator.generate(delta)

        # Should detect contradiction and produce suspicious/guarded cue
        assert delta.new_contradictions_count >= 1
        assert any(
            c.behavioral_direction in ("suspicious", "guarded", "evasive")
            for c in cues
        )


# ===========================================================================
# BeliefShiftCue model validation
# ===========================================================================


class TestBeliefShiftCueModel:
    """BeliefShiftCue Pydantic model validates correctly."""

    def test_required_fields(self) -> None:
        """BeliefShiftCue requires npc_id, description, behavioral_direction, intensity."""
        cue = BeliefShiftCue(
            npc_id="varek",
            description="Varek's demeanor shifts noticeably",
            behavioral_direction="cooperative",
            intensity="moderate",
        )
        assert cue.npc_id == "varek"
        assert cue.behavioral_direction == "cooperative"
        assert cue.intensity == "moderate"

    def test_description_is_nonempty_string(self) -> None:
        """Description must be a non-empty string."""
        cue = BeliefShiftCue(
            npc_id="varek",
            description="A subtle change in posture",
            behavioral_direction="cooperative",
            intensity="subtle",
        )
        assert len(cue.description) > 0

    def test_valid_behavioral_directions(self) -> None:
        """All expected behavioral directions can be used."""
        for direction in (
            "cooperative", "suspicious", "guarded", "evasive",
            "dismissive", "hostile", "watchful", "tense",
        ):
            cue = BeliefShiftCue(
                npc_id="test_npc",
                description=f"NPC becomes {direction}",
                behavioral_direction=direction,
                intensity="moderate",
            )
            assert cue.behavioral_direction == direction

    def test_valid_intensities(self) -> None:
        """All expected intensity levels can be used."""
        for intensity in ("subtle", "moderate", "dramatic", "overt"):
            cue = BeliefShiftCue(
                npc_id="test_npc",
                description="A change",
                behavioral_direction="cooperative",
                intensity=intensity,
            )
            assert cue.intensity == intensity


# ===========================================================================
# BehavioralDelta model validation
# ===========================================================================


class TestBehavioralDeltaModel:
    """BehavioralDelta captures the shape of belief change."""

    def test_delta_has_npc_id(self) -> None:
        """Delta is tagged with the NPC it belongs to."""
        delta = compute_behavioral_delta(
            npc_id="varek",
            before=_baseline_belief(),
            after=_belief_after_trusted_claim(),
        )
        assert delta.npc_id == "varek"

    def test_delta_has_numeric_magnitude(self) -> None:
        """Magnitude is a non-negative float."""
        delta = compute_behavioral_delta(
            npc_id="varek",
            before=_baseline_belief(),
            after=_belief_after_trusted_claim(),
        )
        assert isinstance(delta.magnitude, float)
        assert delta.magnitude >= 0.0

    def test_delta_has_claim_counts(self) -> None:
        """Delta tracks count of new claims."""
        delta = compute_behavioral_delta(
            npc_id="varek",
            before=_baseline_belief(),
            after=_belief_after_trusted_claim(),
        )
        assert isinstance(delta.new_claims_count, int)
        assert delta.new_claims_count >= 0

    def test_delta_has_contradiction_counts(self) -> None:
        """Delta tracks count of new contradictions."""
        delta = compute_behavioral_delta(
            npc_id="varek",
            before=_baseline_belief(),
            after=_belief_after_contradiction(),
        )
        assert isinstance(delta.new_contradictions_count, int)

    def test_delta_has_suspicion_delta(self) -> None:
        """Delta tracks net change in max suspicion confidence."""
        delta = compute_behavioral_delta(
            npc_id="varek",
            before=_baseline_belief(),
            after=_belief_after_major_shift(),
        )
        assert isinstance(delta.suspicion_delta, float)

    def test_delta_has_credibility_shift(self) -> None:
        """Delta tracks net change in player credibility."""
        before = BeliefState(facts=["A fact"], credibility={"player": 0.5})
        after = BeliefState(facts=["A fact"], credibility={"player": 0.3})
        delta = compute_behavioral_delta(npc_id="varek", before=before, after=after)
        assert isinstance(delta.credibility_shift, float)
        assert delta.credibility_shift < 0.0  # trust decreased
