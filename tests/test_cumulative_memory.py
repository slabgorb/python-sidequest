"""Tests for cumulative memory layer — cross-session world memory for scenario packs.

Story 56-6: Cumulative memory layer — cross-session NPC enrichment via RAG.

TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC-1: Session archive persists — append JSON records to session_archive.jsonl
  AC-2: NPC depth persists — DepthTracker saves/loads depth_unlocks.yaml
  AC-3: Cumulative fragments indexed into RAG — LoreFragment with source scenario_cumulative
  AC-4: Narrator world-depth context — [WORLD DEPTH] block for enriched NPCs
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml

from sidequest.scenario.engine import ScenarioAssignment
from sidequest.scenario.clue_activation import PlacedEvidence

# RED: these modules do not exist yet
from sidequest.scenario.archiver import SessionArchiver
from sidequest.game.depth_tracker import DepthTracker
from sidequest.scenario.archiver import build_world_depth_context


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _default_assignment(suspect_id: str = "suspect_a") -> ScenarioAssignment:
    """Build a standard assignment for testing."""
    return ScenarioAssignment(
        suspect_id=suspect_id,
        motive="revenge for a stolen heirloom",
        method="poison in the evening wine",
        opportunity="alone in the cellar at midnight",
        atmosphere_id="stormy_night",
        weather="Thunderstorm",
        mood_baseline="Tense and foreboding",
    )


def _sample_clues_found() -> list[PlacedEvidence]:
    """Build a list of discovered clues for archiving."""
    return [
        PlacedEvidence(
            clue_id="broken_watch",
            clue_type="physical",
            location="crime_scene",
            visibility="hidden",
            is_red_herring=False,
            planted_by=None,
            discovery_method="forensic",
            description="A broken pocket watch stopped at 11:47 PM",
        ),
        PlacedEvidence(
            clue_id="muddy_boots",
            clue_type="physical",
            location="garden",
            visibility="obvious",
            is_red_herring=True,
            planted_by="suspect_a",
            discovery_method="search",
            description="Muddy boots outside the kitchen door",
        ),
    ]


def _sample_npc_interrogation_counts() -> dict[str, int]:
    """NPC interrogation counts for a session."""
    return {"marco": 3, "duchess": 1, "father_gregorio": 0}


# ---------------------------------------------------------------------------
# AC-1: Session archive persists across runs
# ---------------------------------------------------------------------------


class TestSessionArchivePersistence:
    """Session records are appended to session_archive.jsonl."""

    def test_archiver_instantiation(self, tmp_path: Path) -> None:
        """SessionArchiver can be created with a cumulative_dir path."""
        archiver = SessionArchiver(cumulative_dir=tmp_path)
        assert archiver is not None

    def test_archive_creates_jsonl_file(self, tmp_path: Path) -> None:
        """archive() creates session_archive.jsonl in cumulative_dir."""
        archiver = SessionArchiver(cumulative_dir=tmp_path)
        assignment = _default_assignment()
        depth_tracker = DepthTracker()
        archiver.archive(
            assignment=assignment,
            outcome="solved",
            clues_found=_sample_clues_found(),
            clues_missed=["fingerprints_on_glass"],
            npc_interrogation_counts=_sample_npc_interrogation_counts(),
            score=85,
            depth_tracker=depth_tracker,
        )
        archive_path = tmp_path / "session_archive.jsonl"
        assert archive_path.exists()

    def test_archive_record_contains_required_fields(self, tmp_path: Path) -> None:
        """Each JSONL record has assignment, outcome, clues, NPC counts, score."""
        archiver = SessionArchiver(cumulative_dir=tmp_path)
        assignment = _default_assignment()
        depth_tracker = DepthTracker()
        archiver.archive(
            assignment=assignment,
            outcome="solved",
            clues_found=_sample_clues_found(),
            clues_missed=["fingerprints_on_glass"],
            npc_interrogation_counts=_sample_npc_interrogation_counts(),
            score=85,
            depth_tracker=depth_tracker,
        )
        archive_path = tmp_path / "session_archive.jsonl"
        record = json.loads(archive_path.read_text(encoding="utf-8").strip())
        assert record["outcome"] == "solved"
        assert record["score"] == 85
        assert "assignment" in record
        assert record["assignment"]["suspect_id"] == "suspect_a"
        assert "clues_found" in record
        assert "clues_missed" in record
        assert "npc_interrogation_counts" in record

    def test_archive_appends_not_overwrites(self, tmp_path: Path) -> None:
        """Two archive() calls produce two records, not one overwritten."""
        archiver = SessionArchiver(cumulative_dir=tmp_path)
        depth_tracker = DepthTracker()

        # Session 1
        archiver.archive(
            assignment=_default_assignment("suspect_a"),
            outcome="solved",
            clues_found=_sample_clues_found(),
            clues_missed=[],
            npc_interrogation_counts={"marco": 2},
            score=90,
            depth_tracker=depth_tracker,
        )
        # Session 2
        archiver.archive(
            assignment=_default_assignment("suspect_b"),
            outcome="unsolved",
            clues_found=[],
            clues_missed=["broken_watch"],
            npc_interrogation_counts={"duchess": 1},
            score=30,
            depth_tracker=depth_tracker,
        )

        archive_path = tmp_path / "session_archive.jsonl"
        lines = archive_path.read_text(encoding="utf-8").strip().split("\n")
        assert len(lines) == 2

        record_1 = json.loads(lines[0])
        record_2 = json.loads(lines[1])
        assert record_1["outcome"] == "solved"
        assert record_2["outcome"] == "unsolved"
        assert record_1["assignment"]["suspect_id"] == "suspect_a"
        assert record_2["assignment"]["suspect_id"] == "suspect_b"

    def test_load_archive_returns_list_of_records(self, tmp_path: Path) -> None:
        """load_archive() returns all session records as a list."""
        archiver = SessionArchiver(cumulative_dir=tmp_path)
        depth_tracker = DepthTracker()
        archiver.archive(
            assignment=_default_assignment(),
            outcome="solved",
            clues_found=_sample_clues_found(),
            clues_missed=[],
            npc_interrogation_counts={"marco": 1},
            score=75,
            depth_tracker=depth_tracker,
        )
        archiver.archive(
            assignment=_default_assignment("suspect_b"),
            outcome="unsolved",
            clues_found=[],
            clues_missed=["broken_watch"],
            npc_interrogation_counts={},
            score=20,
            depth_tracker=depth_tracker,
        )
        records = archiver.load_archive()
        assert isinstance(records, list)
        assert len(records) == 2

    def test_load_archive_empty_dir(self, tmp_path: Path) -> None:
        """load_archive() returns empty list when no archive exists."""
        archiver = SessionArchiver(cumulative_dir=tmp_path)
        records = archiver.load_archive()
        assert records == []

    def test_archive_record_has_timestamp(self, tmp_path: Path) -> None:
        """Each archive record includes a timestamp."""
        archiver = SessionArchiver(cumulative_dir=tmp_path)
        depth_tracker = DepthTracker()
        archiver.archive(
            assignment=_default_assignment(),
            outcome="solved",
            clues_found=_sample_clues_found(),
            clues_missed=[],
            npc_interrogation_counts={},
            score=80,
            depth_tracker=depth_tracker,
        )
        records = archiver.load_archive()
        assert "timestamp" in records[0]

    def test_archive_clues_found_serialized_as_ids(self, tmp_path: Path) -> None:
        """Clues found are stored as clue IDs, not full PlacedEvidence objects."""
        archiver = SessionArchiver(cumulative_dir=tmp_path)
        depth_tracker = DepthTracker()
        clues = _sample_clues_found()
        archiver.archive(
            assignment=_default_assignment(),
            outcome="solved",
            clues_found=clues,
            clues_missed=[],
            npc_interrogation_counts={},
            score=80,
            depth_tracker=depth_tracker,
        )
        records = archiver.load_archive()
        found_ids = records[0]["clues_found"]
        assert "broken_watch" in found_ids
        assert "muddy_boots" in found_ids


# ---------------------------------------------------------------------------
# AC-2: NPC depth persists via DepthTracker
# ---------------------------------------------------------------------------


class TestDepthTrackerPersistence:
    """DepthTracker saves/loads depth unlocks to YAML."""

    def test_depth_tracker_instantiation(self) -> None:
        """DepthTracker can be created with no arguments (empty state)."""
        tracker = DepthTracker()
        assert tracker is not None

    def test_get_depth_default_zero(self) -> None:
        """get_depth() returns 0 for unknown NPCs."""
        tracker = DepthTracker()
        assert tracker.get_depth("marco") == 0

    def test_unlock_sets_depth(self) -> None:
        """unlock() sets an NPC's depth tier."""
        tracker = DepthTracker()
        tracker.unlock("marco", 1)
        assert tracker.get_depth("marco") == 1

    def test_unlock_higher_depth(self) -> None:
        """unlock() can raise an NPC to a higher depth tier."""
        tracker = DepthTracker()
        tracker.unlock("marco", 1)
        tracker.unlock("marco", 2)
        assert tracker.get_depth("marco") == 2

    def test_unlock_does_not_lower_depth(self) -> None:
        """unlock() at a lower tier than current does not reduce depth."""
        tracker = DepthTracker()
        tracker.unlock("marco", 2)
        tracker.unlock("marco", 1)
        assert tracker.get_depth("marco") == 2

    def test_save_creates_yaml_file(self, tmp_path: Path) -> None:
        """save() writes depth_unlocks.yaml."""
        tracker = DepthTracker()
        tracker.unlock("marco", 1)
        save_path = tmp_path / "depth_unlocks.yaml"
        tracker.save(save_path)
        assert save_path.exists()

    def test_save_load_round_trip(self, tmp_path: Path) -> None:
        """save() then load() restores the same depth state."""
        tracker = DepthTracker()
        tracker.unlock("marco", 2)
        tracker.unlock("duchess", 1)
        save_path = tmp_path / "depth_unlocks.yaml"
        tracker.save(save_path)

        loaded = DepthTracker.load(save_path)
        assert loaded.get_depth("marco") == 2
        assert loaded.get_depth("duchess") == 1
        assert loaded.get_depth("unknown_npc") == 0

    def test_load_nonexistent_file_returns_empty(self, tmp_path: Path) -> None:
        """load() on a nonexistent file returns a fresh empty DepthTracker."""
        missing_path = tmp_path / "does_not_exist.yaml"
        loaded = DepthTracker.load(missing_path)
        assert loaded.get_depth("anyone") == 0

    def test_save_yaml_is_valid(self, tmp_path: Path) -> None:
        """Saved YAML is valid and human-readable."""
        tracker = DepthTracker()
        tracker.unlock("marco", 1)
        tracker.unlock("duchess", 2)
        save_path = tmp_path / "depth_unlocks.yaml"
        tracker.save(save_path)
        data = yaml.safe_load(save_path.read_text(encoding="utf-8"))
        assert isinstance(data, dict)
        assert data["marco"] == 1
        assert data["duchess"] == 2

    def test_multiple_npcs_tracked(self) -> None:
        """DepthTracker handles multiple NPCs independently."""
        tracker = DepthTracker()
        tracker.unlock("marco", 1)
        tracker.unlock("duchess", 2)
        tracker.unlock("father_gregorio", 3)
        assert tracker.get_depth("marco") == 1
        assert tracker.get_depth("duchess") == 2
        assert tracker.get_depth("father_gregorio") == 3

    def test_all_depths_returns_mapping(self) -> None:
        """all_depths() returns a dict of all NPC depth tiers."""
        tracker = DepthTracker()
        tracker.unlock("marco", 1)
        tracker.unlock("duchess", 2)
        depths = tracker.all_depths()
        assert isinstance(depths, dict)
        assert depths == {"marco": 1, "duchess": 2}

    def test_archive_saves_depth(self, tmp_path: Path) -> None:
        """archive() persists the depth tracker state to depth_unlocks.yaml."""
        archiver = SessionArchiver(cumulative_dir=tmp_path)
        depth_tracker = DepthTracker()
        depth_tracker.unlock("marco", 1)
        archiver.archive(
            assignment=_default_assignment(),
            outcome="solved",
            clues_found=_sample_clues_found(),
            clues_missed=[],
            npc_interrogation_counts={"marco": 3},
            score=85,
            depth_tracker=depth_tracker,
        )
        depth_path = tmp_path / "depth_unlocks.yaml"
        assert depth_path.exists()
        loaded = DepthTracker.load(depth_path)
        assert loaded.get_depth("marco") == 1


# ---------------------------------------------------------------------------
# AC-3: Cumulative fragments indexed into RAG
# ---------------------------------------------------------------------------


class TestCumulativeFragments:
    """Discovered clues extracted as LoreFragment with source scenario_cumulative."""

    def test_archive_creates_fragments_file(self, tmp_path: Path) -> None:
        """archive() creates cumulative_fragments.jsonl."""
        archiver = SessionArchiver(cumulative_dir=tmp_path)
        depth_tracker = DepthTracker()
        archiver.archive(
            assignment=_default_assignment(),
            outcome="solved",
            clues_found=_sample_clues_found(),
            clues_missed=[],
            npc_interrogation_counts={},
            score=80,
            depth_tracker=depth_tracker,
        )
        fragments_path = tmp_path / "cumulative_fragments.jsonl"
        assert fragments_path.exists()

    def test_fragments_have_scenario_cumulative_source(self, tmp_path: Path) -> None:
        """Each fragment has source='scenario_cumulative'."""
        archiver = SessionArchiver(cumulative_dir=tmp_path)
        depth_tracker = DepthTracker()
        archiver.archive(
            assignment=_default_assignment(),
            outcome="solved",
            clues_found=_sample_clues_found(),
            clues_missed=[],
            npc_interrogation_counts={},
            score=80,
            depth_tracker=depth_tracker,
        )
        fragments = archiver.load_cumulative_fragments()
        assert len(fragments) > 0
        for frag in fragments:
            assert frag["source"] == "scenario_cumulative"

    def test_fragments_derived_from_clues_found(self, tmp_path: Path) -> None:
        """Fragments are created from discovered clues, not missed ones."""
        archiver = SessionArchiver(cumulative_dir=tmp_path)
        depth_tracker = DepthTracker()
        clues = _sample_clues_found()
        archiver.archive(
            assignment=_default_assignment(),
            outcome="solved",
            clues_found=clues,
            clues_missed=["fingerprints_on_glass"],
            npc_interrogation_counts={},
            score=80,
            depth_tracker=depth_tracker,
        )
        fragments = archiver.load_cumulative_fragments()
        fragment_ids = [f["id"] for f in fragments]
        # Found non-red-herring clues should produce fragments
        assert any("broken_watch" in fid for fid in fragment_ids)
        # Red herrings are excluded (tested separately in test_red_herrings_not_extracted)
        assert not any("muddy_boots" in fid for fid in fragment_ids)
        # Missed clues should NOT produce fragments
        assert not any("fingerprints_on_glass" in fid for fid in fragment_ids)

    def test_fragment_has_content_from_clue_description(self, tmp_path: Path) -> None:
        """Each fragment's content includes the clue description."""
        archiver = SessionArchiver(cumulative_dir=tmp_path)
        depth_tracker = DepthTracker()
        archiver.archive(
            assignment=_default_assignment(),
            outcome="solved",
            clues_found=_sample_clues_found(),
            clues_missed=[],
            npc_interrogation_counts={},
            score=80,
            depth_tracker=depth_tracker,
        )
        fragments = archiver.load_cumulative_fragments()
        watch_frag = next(f for f in fragments if "broken_watch" in f["id"])
        assert "broken pocket watch" in watch_frag["content"].lower()

    def test_fragment_has_token_estimate(self, tmp_path: Path) -> None:
        """Each fragment includes a token_estimate field."""
        archiver = SessionArchiver(cumulative_dir=tmp_path)
        depth_tracker = DepthTracker()
        archiver.archive(
            assignment=_default_assignment(),
            outcome="solved",
            clues_found=_sample_clues_found(),
            clues_missed=[],
            npc_interrogation_counts={},
            score=80,
            depth_tracker=depth_tracker,
        )
        fragments = archiver.load_cumulative_fragments()
        for frag in fragments:
            assert "token_estimate" in frag
            assert isinstance(frag["token_estimate"], int)
            assert frag["token_estimate"] > 0

    def test_load_cumulative_fragments_empty_dir(self, tmp_path: Path) -> None:
        """load_cumulative_fragments() returns empty list when no file exists."""
        archiver = SessionArchiver(cumulative_dir=tmp_path)
        fragments = archiver.load_cumulative_fragments()
        assert fragments == []

    def test_fragments_append_across_sessions(self, tmp_path: Path) -> None:
        """Multiple archive() calls append fragments, not overwrite."""
        archiver = SessionArchiver(cumulative_dir=tmp_path)
        depth_tracker = DepthTracker()

        # Session 1: finds broken_watch
        archiver.archive(
            assignment=_default_assignment(),
            outcome="solved",
            clues_found=[_sample_clues_found()[0]],  # broken_watch only
            clues_missed=[],
            npc_interrogation_counts={},
            score=80,
            depth_tracker=depth_tracker,
        )
        # Session 2: finds a different non-red-herring clue
        session2_clue = PlacedEvidence(
            clue_id="torn_letter",
            clue_type="document",
            location="study",
            visibility="hidden",
            is_red_herring=False,
            planted_by=None,
            discovery_method="search",
            description="A torn letter with a threatening message",
        )
        archiver.archive(
            assignment=_default_assignment("suspect_b"),
            outcome="unsolved",
            clues_found=[session2_clue],
            clues_missed=[],
            npc_interrogation_counts={},
            score=40,
            depth_tracker=depth_tracker,
        )

        fragments = archiver.load_cumulative_fragments()
        fragment_ids = [f["id"] for f in fragments]
        assert any("broken_watch" in fid for fid in fragment_ids)
        assert any("torn_letter" in fid for fid in fragment_ids)

    def test_no_duplicate_fragments_for_same_clue(self, tmp_path: Path) -> None:
        """Archiving the same clue twice does not create duplicate fragments."""
        archiver = SessionArchiver(cumulative_dir=tmp_path)
        depth_tracker = DepthTracker()
        same_clue = [_sample_clues_found()[0]]  # broken_watch

        archiver.archive(
            assignment=_default_assignment(),
            outcome="solved",
            clues_found=same_clue,
            clues_missed=[],
            npc_interrogation_counts={},
            score=80,
            depth_tracker=depth_tracker,
        )
        archiver.archive(
            assignment=_default_assignment("suspect_b"),
            outcome="unsolved",
            clues_found=same_clue,
            clues_missed=[],
            npc_interrogation_counts={},
            score=40,
            depth_tracker=depth_tracker,
        )

        fragments = archiver.load_cumulative_fragments()
        watch_frags = [f for f in fragments if "broken_watch" in f["id"]]
        assert len(watch_frags) == 1, "Same clue should not produce duplicate fragments"

    def test_red_herrings_not_extracted_as_fragments(self, tmp_path: Path) -> None:
        """Red herrings should not become cumulative fragments (they're false leads)."""
        archiver = SessionArchiver(cumulative_dir=tmp_path)
        depth_tracker = DepthTracker()
        # muddy_boots is a red herring
        archiver.archive(
            assignment=_default_assignment(),
            outcome="solved",
            clues_found=_sample_clues_found(),
            clues_missed=[],
            npc_interrogation_counts={},
            score=80,
            depth_tracker=depth_tracker,
        )
        fragments = archiver.load_cumulative_fragments()
        fragment_ids = [f["id"] for f in fragments]
        # Real clue should be a fragment
        assert any("broken_watch" in fid for fid in fragment_ids)
        # Red herring should NOT be a fragment
        assert not any("muddy_boots" in fid for fid in fragment_ids)


# ---------------------------------------------------------------------------
# AC-4: Narrator receives world-depth context
# ---------------------------------------------------------------------------


class TestWorldDepthContext:
    """Narrator gets a [WORLD DEPTH] block listing enriched NPCs."""

    def test_no_depth_produces_empty_string(self) -> None:
        """First run — all NPCs at depth 0 — no world depth block."""
        tracker = DepthTracker()
        context = build_world_depth_context(tracker)
        assert context == ""

    def test_depth_produces_world_depth_block(self) -> None:
        """NPCs with unlocked depth tiers produce a [WORLD DEPTH] block."""
        tracker = DepthTracker()
        tracker.unlock("marco", 1)
        context = build_world_depth_context(tracker)
        assert "[WORLD DEPTH]" in context or "[SCENARIO — WORLD DEPTH]" in context

    def test_block_lists_enriched_npcs(self) -> None:
        """The block lists NPC IDs with their depth tiers."""
        tracker = DepthTracker()
        tracker.unlock("marco", 2)
        tracker.unlock("duchess", 1)
        context = build_world_depth_context(tracker)
        assert "marco" in context.lower()
        assert "duchess" in context.lower()

    def test_block_includes_depth_tiers(self) -> None:
        """The block shows the depth tier number for each NPC."""
        tracker = DepthTracker()
        tracker.unlock("marco", 2)
        context = build_world_depth_context(tracker)
        assert "2" in context

    def test_block_states_npcs_do_not_recognize_player(self) -> None:
        """The block explicitly states NPCs do not recognize the player."""
        tracker = DepthTracker()
        tracker.unlock("marco", 1)
        context = build_world_depth_context(tracker)
        lower = context.lower()
        assert "do not recognize" in lower or "does not recognize" in lower

    def test_block_states_player_is_new(self) -> None:
        """The block states the player character is new."""
        tracker = DepthTracker()
        tracker.unlock("marco", 1)
        context = build_world_depth_context(tracker)
        lower = context.lower()
        assert "new" in lower

    def test_multiple_npcs_listed(self) -> None:
        """Multiple enriched NPCs are all listed in the block."""
        tracker = DepthTracker()
        tracker.unlock("marco", 2)
        tracker.unlock("duchess", 1)
        tracker.unlock("father_gregorio", 3)
        context = build_world_depth_context(tracker)
        lower = context.lower()
        assert "marco" in lower
        assert "duchess" in lower
        assert "father_gregorio" in lower

    def test_depth_zero_npcs_excluded(self) -> None:
        """NPCs at depth 0 are not listed in the world depth block."""
        tracker = DepthTracker()
        tracker.unlock("marco", 1)
        # duchess stays at default 0
        context = build_world_depth_context(tracker)
        lower = context.lower()
        assert "marco" in lower
        # duchess should not appear (depth 0)
        assert "duchess" not in lower


# ---------------------------------------------------------------------------
# Integration: end-to-end archive and reload
# ---------------------------------------------------------------------------


class TestArchiveIntegration:
    """End-to-end: archive a session, reload state, verify cumulative data."""

    def test_full_archive_round_trip(self, tmp_path: Path) -> None:
        """Archive a session, then reload all cumulative data."""
        archiver = SessionArchiver(cumulative_dir=tmp_path)
        depth_tracker = DepthTracker()
        depth_tracker.unlock("marco", 1)

        archiver.archive(
            assignment=_default_assignment(),
            outcome="solved",
            clues_found=_sample_clues_found(),
            clues_missed=["fingerprints_on_glass"],
            npc_interrogation_counts=_sample_npc_interrogation_counts(),
            score=85,
            depth_tracker=depth_tracker,
        )

        # Reload everything from disk
        records = archiver.load_archive()
        fragments = archiver.load_cumulative_fragments()
        depth_path = tmp_path / "depth_unlocks.yaml"
        loaded_depth = DepthTracker.load(depth_path)

        # Archive record
        assert len(records) == 1
        assert records[0]["outcome"] == "solved"
        assert records[0]["score"] == 85

        # Depth state
        assert loaded_depth.get_depth("marco") == 1

        # Cumulative fragments exist (at least the non-red-herring clue)
        assert len(fragments) >= 1

        # World depth context reflects the loaded state
        context = build_world_depth_context(loaded_depth)
        assert "marco" in context.lower()

    def test_two_session_progression(self, tmp_path: Path) -> None:
        """Two sessions build on each other's cumulative state."""
        archiver = SessionArchiver(cumulative_dir=tmp_path)

        # Session 1: unlock marco depth 1
        depth_1 = DepthTracker()
        depth_1.unlock("marco", 1)
        archiver.archive(
            assignment=_default_assignment("suspect_a"),
            outcome="solved",
            clues_found=[_sample_clues_found()[0]],
            clues_missed=[],
            npc_interrogation_counts={"marco": 3},
            score=85,
            depth_tracker=depth_1,
        )

        # Session 2: load prior depth, unlock duchess
        depth_2 = DepthTracker.load(tmp_path / "depth_unlocks.yaml")
        assert depth_2.get_depth("marco") == 1  # Carried over
        depth_2.unlock("duchess", 1)
        archiver.archive(
            assignment=_default_assignment("suspect_b"),
            outcome="unsolved",
            clues_found=[_sample_clues_found()[1]],
            clues_missed=["broken_watch"],
            npc_interrogation_counts={"duchess": 2},
            score=40,
            depth_tracker=depth_2,
        )

        # Verify accumulated state
        records = archiver.load_archive()
        assert len(records) == 2

        final_depth = DepthTracker.load(tmp_path / "depth_unlocks.yaml")
        assert final_depth.get_depth("marco") == 1
        assert final_depth.get_depth("duchess") == 1

        context = build_world_depth_context(final_depth)
        lower = context.lower()
        assert "marco" in lower
        assert "duchess" in lower


# ---------------------------------------------------------------------------
# Edge cases
# ---------------------------------------------------------------------------


class TestEdgeCases:
    """Edge cases and boundary conditions."""

    def test_archive_with_no_clues_found(self, tmp_path: Path) -> None:
        """Archive works when no clues were found."""
        archiver = SessionArchiver(cumulative_dir=tmp_path)
        depth_tracker = DepthTracker()
        archiver.archive(
            assignment=_default_assignment(),
            outcome="unsolved",
            clues_found=[],
            clues_missed=["broken_watch", "muddy_boots"],
            npc_interrogation_counts={},
            score=0,
            depth_tracker=depth_tracker,
        )
        records = archiver.load_archive()
        assert len(records) == 1
        assert records[0]["score"] == 0
        # No fragments should be created
        fragments = archiver.load_cumulative_fragments()
        assert fragments == []

    def test_archive_with_empty_interrogation_counts(self, tmp_path: Path) -> None:
        """Archive works with empty NPC interrogation counts."""
        archiver = SessionArchiver(cumulative_dir=tmp_path)
        depth_tracker = DepthTracker()
        archiver.archive(
            assignment=_default_assignment(),
            outcome="solved",
            clues_found=_sample_clues_found(),
            clues_missed=[],
            npc_interrogation_counts={},
            score=70,
            depth_tracker=depth_tracker,
        )
        records = archiver.load_archive()
        assert records[0]["npc_interrogation_counts"] == {}

    def test_depth_tracker_unlock_negative_raises(self) -> None:
        """unlock() with a negative depth raises ValueError."""
        tracker = DepthTracker()
        with pytest.raises(ValueError):
            tracker.unlock("marco", -1)

    def test_cumulative_dir_created_if_missing(self, tmp_path: Path) -> None:
        """archive() creates cumulative_dir if it doesn't exist."""
        nested = tmp_path / "deep" / "nested" / "cumulative"
        archiver = SessionArchiver(cumulative_dir=nested)
        depth_tracker = DepthTracker()
        archiver.archive(
            assignment=_default_assignment(),
            outcome="solved",
            clues_found=[],
            clues_missed=[],
            npc_interrogation_counts={},
            score=50,
            depth_tracker=depth_tracker,
        )
        assert (nested / "session_archive.jsonl").exists()
