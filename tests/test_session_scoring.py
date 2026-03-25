"""RED-phase acceptance tests for story 56-10: Session scoring.

Tests the detective rating algorithm, newspaper article generation,
and cumulative memory persistence. All imports target modules that
do NOT exist yet -- every test must fail at import time until GREEN.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

# -- existing modules (available) ------------------------------------------
from sidequest.scenario.archiver import SessionArchiver
from sidequest.scenario.engine import ScenarioAssignment

# -- modules-under-test (do NOT exist yet -> RED) --------------------------
from sidequest.scenario.scoring import (
    ScenarioScorer,
    SessionScore,
)
from sidequest.scenario.context import (
    build_returning_investigator_context,
)


# =====================================================================
# Shared helpers
# =====================================================================

def _make_assignment(*, suspect_id: str = "aldric") -> ScenarioAssignment:
    return ScenarioAssignment(
        suspect_id=suspect_id,
        motive="jealousy",
        method="poison",
        opportunity="midnight_shift",
        atmosphere_id="stormy",
        weather="rain",
        mood_baseline="tense",
    )


# =====================================================================
# AC-1: SessionScore model
# =====================================================================

class TestSessionScoreModel:
    """SessionScore Pydantic model shape and constraints."""

    def test_has_required_fields(self):
        score = SessionScore(
            speed=7,
            accuracy=9,
            thoroughness=6,
            overall=7,
            headline="MIDNIGHT MURDER SOLVED",
            article_text="The detective cracked the case.",
        )
        assert score.speed == 7
        assert score.accuracy == 9
        assert score.thoroughness == 6
        assert score.overall == 7
        assert score.headline == "MIDNIGHT MURDER SOLVED"
        assert len(score.article_text) > 0

    def test_speed_must_be_between_1_and_10(self):
        with pytest.raises(ValueError):
            SessionScore(
                speed=0,
                accuracy=5,
                thoroughness=5,
                overall=5,
                headline="X",
                article_text="X",
            )

    def test_speed_must_not_exceed_10(self):
        with pytest.raises(ValueError):
            SessionScore(
                speed=11,
                accuracy=5,
                thoroughness=5,
                overall=5,
                headline="X",
                article_text="X",
            )

    def test_accuracy_must_be_between_1_and_10(self):
        with pytest.raises(ValueError):
            SessionScore(
                speed=5,
                accuracy=0,
                thoroughness=5,
                overall=5,
                headline="X",
                article_text="X",
            )

    def test_thoroughness_must_be_between_1_and_10(self):
        with pytest.raises(ValueError):
            SessionScore(
                speed=5,
                accuracy=5,
                thoroughness=0,
                overall=5,
                headline="X",
                article_text="X",
            )

    def test_overall_must_be_between_1_and_10(self):
        with pytest.raises(ValueError):
            SessionScore(
                speed=5,
                accuracy=5,
                thoroughness=5,
                overall=0,
                headline="X",
                article_text="X",
            )

    def test_model_is_serializable(self):
        score = SessionScore(
            speed=7,
            accuracy=9,
            thoroughness=6,
            overall=7,
            headline="CASE CLOSED",
            article_text="A brilliant deduction.",
        )
        data = score.model_dump()
        assert data["speed"] == 7
        assert "headline" in data


# =====================================================================
# AC-1: ScenarioScorer — speed calculation
# =====================================================================

class TestSpeedScore:
    """Speed: 1-10, inverse of scenes used vs budget."""

    def test_minimum_scenes_gives_max_speed(self):
        """Using 1 scene out of 10 -> speed 10."""
        scorer = ScenarioScorer(scene_budget=10)
        speed = scorer.compute_speed(scenes_used=1)
        assert speed == 10

    def test_all_scenes_gives_min_speed(self):
        """Using all 10 scenes out of 10 -> speed 1."""
        scorer = ScenarioScorer(scene_budget=10)
        speed = scorer.compute_speed(scenes_used=10)
        assert speed == 1

    def test_half_scenes_gives_middle_speed(self):
        """Using 5 of 10 scenes -> speed around 5-6."""
        scorer = ScenarioScorer(scene_budget=10)
        speed = scorer.compute_speed(scenes_used=5)
        assert 4 <= speed <= 7

    def test_speed_never_below_1(self):
        """Even if scenes exceed budget, speed floors at 1."""
        scorer = ScenarioScorer(scene_budget=10)
        speed = scorer.compute_speed(scenes_used=15)
        assert speed == 1

    def test_speed_always_integer(self):
        scorer = ScenarioScorer(scene_budget=10)
        speed = scorer.compute_speed(scenes_used=3)
        assert isinstance(speed, int)


# =====================================================================
# AC-1: ScenarioScorer — accuracy calculation
# =====================================================================

class TestAccuracyScore:
    """Accuracy: 1-10, penalized by false accusations."""

    def test_no_false_accusations_gives_max_accuracy(self):
        """Zero false accusations -> accuracy 10."""
        scorer = ScenarioScorer(scene_budget=10)
        accuracy = scorer.compute_accuracy(false_accusations=0)
        assert accuracy == 10

    def test_one_false_accusation_reduces_accuracy(self):
        scorer = ScenarioScorer(scene_budget=10)
        accuracy = scorer.compute_accuracy(false_accusations=1)
        assert accuracy < 10

    def test_many_false_accusations_floors_at_1(self):
        """Even many false accusations can't go below 1."""
        scorer = ScenarioScorer(scene_budget=10)
        accuracy = scorer.compute_accuracy(false_accusations=20)
        assert accuracy == 1

    def test_accuracy_always_integer(self):
        scorer = ScenarioScorer(scene_budget=10)
        accuracy = scorer.compute_accuracy(false_accusations=2)
        assert isinstance(accuracy, int)

    def test_two_false_accusations_worse_than_one(self):
        scorer = ScenarioScorer(scene_budget=10)
        a1 = scorer.compute_accuracy(false_accusations=1)
        a2 = scorer.compute_accuracy(false_accusations=2)
        assert a2 <= a1


# =====================================================================
# AC-1: ScenarioScorer — thoroughness calculation
# =====================================================================

class TestThoroughnessScore:
    """Thoroughness: 1-10, based on evidence_completeness percentage."""

    def test_all_evidence_found_gives_max(self):
        """100% evidence completeness -> thoroughness 10."""
        scorer = ScenarioScorer(scene_budget=10)
        thoroughness = scorer.compute_thoroughness(
            clues_found=5, total_clues=5,
        )
        assert thoroughness == 10

    def test_no_evidence_found_gives_min(self):
        """0% evidence -> thoroughness 1."""
        scorer = ScenarioScorer(scene_budget=10)
        thoroughness = scorer.compute_thoroughness(
            clues_found=0, total_clues=5,
        )
        assert thoroughness == 1

    def test_half_evidence_gives_middle(self):
        scorer = ScenarioScorer(scene_budget=10)
        thoroughness = scorer.compute_thoroughness(
            clues_found=3, total_clues=6,
        )
        assert 4 <= thoroughness <= 6

    def test_thoroughness_always_integer(self):
        scorer = ScenarioScorer(scene_budget=10)
        thoroughness = scorer.compute_thoroughness(
            clues_found=2, total_clues=7,
        )
        assert isinstance(thoroughness, int)

    def test_zero_total_clues_gives_max(self):
        """Edge case: no clues exist in scenario -> perfect thoroughness."""
        scorer = ScenarioScorer(scene_budget=10)
        thoroughness = scorer.compute_thoroughness(
            clues_found=0, total_clues=0,
        )
        assert thoroughness == 10


# =====================================================================
# AC-1: ScenarioScorer — overall weighted average
# =====================================================================

class TestOverallScore:
    """Overall: weighted average of speed, accuracy, thoroughness."""

    def test_overall_is_weighted_average(self):
        scorer = ScenarioScorer(scene_budget=10)
        overall = scorer.compute_overall(speed=10, accuracy=10, thoroughness=10)
        assert overall == 10

    def test_overall_all_ones(self):
        scorer = ScenarioScorer(scene_budget=10)
        overall = scorer.compute_overall(speed=1, accuracy=1, thoroughness=1)
        assert overall == 1

    def test_overall_mixed_scores(self):
        scorer = ScenarioScorer(scene_budget=10)
        overall = scorer.compute_overall(speed=8, accuracy=6, thoroughness=4)
        assert 1 <= overall <= 10

    def test_overall_is_integer(self):
        scorer = ScenarioScorer(scene_budget=10)
        overall = scorer.compute_overall(speed=7, accuracy=5, thoroughness=3)
        assert isinstance(overall, int)

    def test_overall_between_min_and_max_components(self):
        """Overall should be between the lowest and highest component."""
        scorer = ScenarioScorer(scene_budget=10)
        overall = scorer.compute_overall(speed=2, accuracy=8, thoroughness=5)
        assert 2 <= overall <= 8


# =====================================================================
# AC-1: ScenarioScorer.score() — full pipeline
# =====================================================================

class TestScenarioScorerFullPipeline:
    """ScenarioScorer.score() produces a complete SessionScore."""

    def test_score_returns_session_score(self):
        scorer = ScenarioScorer(scene_budget=10)
        result = scorer.score(
            scenes_used=4,
            false_accusations=0,
            clues_found=5,
            total_clues=5,
            outcome="solved",
            assignment=_make_assignment(),
        )
        assert isinstance(result, SessionScore)

    def test_score_fields_in_range(self):
        scorer = ScenarioScorer(scene_budget=10)
        result = scorer.score(
            scenes_used=6,
            false_accusations=1,
            clues_found=3,
            total_clues=5,
            outcome="solved",
            assignment=_make_assignment(),
        )
        for field in ("speed", "accuracy", "thoroughness", "overall"):
            val = getattr(result, field)
            assert 1 <= val <= 10, f"{field}={val} out of range"

    def test_score_has_headline(self):
        scorer = ScenarioScorer(scene_budget=10)
        result = scorer.score(
            scenes_used=3,
            false_accusations=0,
            clues_found=5,
            total_clues=5,
            outcome="solved",
            assignment=_make_assignment(),
        )
        assert len(result.headline) > 0

    def test_score_has_article_text(self):
        scorer = ScenarioScorer(scene_budget=10)
        result = scorer.score(
            scenes_used=3,
            false_accusations=0,
            clues_found=5,
            total_clues=5,
            outcome="solved",
            assignment=_make_assignment(),
        )
        assert len(result.article_text) > 0


# =====================================================================
# AC-2: Newspaper article — headline reflects outcome
# =====================================================================

class TestNewspaperHeadline:
    """Headline references solution or unsolved case."""

    def test_solved_case_headline_is_uppercase(self):
        scorer = ScenarioScorer(scene_budget=10)
        result = scorer.score(
            scenes_used=4,
            false_accusations=0,
            clues_found=5,
            total_clues=5,
            outcome="solved",
            assignment=_make_assignment(),
        )
        # Newspaper headlines are traditionally uppercase
        assert result.headline == result.headline.upper()

    def test_unsolved_case_headline_differs_from_solved(self):
        scorer = ScenarioScorer(scene_budget=10)
        solved = scorer.score(
            scenes_used=4,
            false_accusations=0,
            clues_found=5,
            total_clues=5,
            outcome="solved",
            assignment=_make_assignment(),
        )
        unsolved = scorer.score(
            scenes_used=10,
            false_accusations=3,
            clues_found=1,
            total_clues=5,
            outcome="unsolved",
            assignment=_make_assignment(),
        )
        assert solved.headline != unsolved.headline


# =====================================================================
# AC-2: Newspaper article — body content
# =====================================================================

class TestNewspaperArticle:
    """Article text: 2-3 paragraph newspaper summary."""

    def test_article_contains_paragraphs(self):
        scorer = ScenarioScorer(scene_budget=10)
        result = scorer.score(
            scenes_used=5,
            false_accusations=1,
            clues_found=4,
            total_clues=5,
            outcome="solved",
            assignment=_make_assignment(),
        )
        # At least 2 paragraphs (separated by double newline)
        paragraphs = [p.strip() for p in result.article_text.split("\n\n") if p.strip()]
        assert len(paragraphs) >= 2


# =====================================================================
# AC-3: Score persists in session archive
# =====================================================================

class TestScoreArchivePersistence:
    """Score appears in session_archive.jsonl record."""

    def test_archive_record_includes_session_score(self, tmp_path):
        """SessionArchiver.archive() accepts and stores a SessionScore."""
        archiver = SessionArchiver(tmp_path)
        assignment = _make_assignment()
        score = SessionScore(
            speed=8,
            accuracy=9,
            thoroughness=7,
            overall=8,
            headline="CASE CLOSED",
            article_text="The detective solved the mystery.",
        )

        archiver.archive(
            assignment=assignment,
            outcome="solved",
            clues_found=[],
            clues_missed=[],
            npc_interrogation_counts={},
            score=score,
            depth_tracker=None,
        )

        records = archiver.load_archive()
        assert len(records) == 1
        record = records[0]
        # Score data must be present in the archive record
        assert "score" in record
        score_data = record["score"]
        assert score_data["speed"] == 8
        assert score_data["accuracy"] == 9
        assert score_data["thoroughness"] == 7
        assert score_data["overall"] == 8
        assert score_data["headline"] == "CASE CLOSED"

    def test_archive_record_score_is_dict(self, tmp_path):
        """The score field should be a serialized dict, not just an int."""
        archiver = SessionArchiver(tmp_path)
        assignment = _make_assignment()
        score = SessionScore(
            speed=5,
            accuracy=5,
            thoroughness=5,
            overall=5,
            headline="MYSTERY REMAINS",
            article_text="The case goes cold.",
        )

        archiver.archive(
            assignment=assignment,
            outcome="unsolved",
            clues_found=[],
            clues_missed=[],
            npc_interrogation_counts={},
            score=score,
            depth_tracker=None,
        )

        records = archiver.load_archive()
        assert isinstance(records[0]["score"], dict)


# =====================================================================
# AC-3: Returning investigator context
# =====================================================================

class TestReturningInvestigatorContext:
    """Prior scores surfaced in returning investigator context."""

    def test_no_prior_sessions_returns_empty(self):
        """No archive records -> empty context."""
        context = build_returning_investigator_context([])
        assert context == ""

    def test_single_prior_session_produces_context(self):
        """One prior session -> context mentioning the score."""
        record = {
            "outcome": "solved",
            "score": {
                "speed": 8,
                "accuracy": 9,
                "thoroughness": 7,
                "overall": 8,
                "headline": "CASE CLOSED",
                "article_text": "Brilliant work.",
            },
        }
        context = build_returning_investigator_context([record])
        assert len(context) > 0
        assert "8" in context  # overall score referenced

    def test_context_mentions_detective_rating(self):
        """Context should reference the detective's track record."""
        record = {
            "outcome": "solved",
            "score": {
                "speed": 6,
                "accuracy": 7,
                "thoroughness": 5,
                "overall": 6,
                "headline": "KILLER CAUGHT",
                "article_text": "Adequate detective work.",
            },
        }
        context = build_returning_investigator_context([record])
        # Should contain some reference to rating or track record
        lower = context.lower()
        assert any(
            term in lower
            for term in ("rating", "detective", "track record", "reputation", "prior")
        )

    def test_multiple_sessions_averaged_or_listed(self):
        """Multiple prior sessions produce richer context."""
        records = [
            {
                "outcome": "solved",
                "score": {
                    "speed": 9, "accuracy": 10, "thoroughness": 8,
                    "overall": 9, "headline": "X", "article_text": "X",
                },
            },
            {
                "outcome": "unsolved",
                "score": {
                    "speed": 3, "accuracy": 4, "thoroughness": 2,
                    "overall": 3, "headline": "Y", "article_text": "Y",
                },
            },
        ]
        context = build_returning_investigator_context(records)
        assert len(context) > 0
        # Should reflect both sessions somehow
        assert "2" in context or "sessions" in context.lower() or "cases" in context.lower()

    def test_context_is_narrator_block_format(self):
        """Context should be formatted as a narrator context block."""
        record = {
            "outcome": "solved",
            "score": {
                "speed": 7, "accuracy": 8, "thoroughness": 6,
                "overall": 7, "headline": "X", "article_text": "X",
            },
        }
        context = build_returning_investigator_context([record])
        # Should start with a bracketed section marker like other context blocks
        assert context.startswith("[")


# =====================================================================
# Edge cases
# =====================================================================

class TestScoringEdgeCases:
    """Boundary conditions."""

    def test_budget_of_one_scene(self):
        """Scenario with only 1 scene budget."""
        scorer = ScenarioScorer(scene_budget=1)
        speed = scorer.compute_speed(scenes_used=1)
        assert speed == 1  # used all scenes

    def test_budget_of_one_scene_perfect(self):
        """Solved in 1 scene of 1 -> still speed 1 (no room to be fast)."""
        scorer = ScenarioScorer(scene_budget=1)
        # With budget=1 and used=1, there's no faster option
        speed = scorer.compute_speed(scenes_used=1)
        assert 1 <= speed <= 10

    def test_large_budget(self):
        scorer = ScenarioScorer(scene_budget=100)
        speed = scorer.compute_speed(scenes_used=5)
        assert speed >= 8  # used 5% of budget -> very fast

    def test_scorer_accepts_zero_false_accusations(self):
        scorer = ScenarioScorer(scene_budget=10)
        accuracy = scorer.compute_accuracy(false_accusations=0)
        assert accuracy == 10
