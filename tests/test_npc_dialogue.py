"""Tests for Disposition-Aware NPC Dialogue.

Story 2-11: Disposition-Aware NPC Dialogue
TDD RED — all tests should fail until implementation exists.

Builds on:
  2-8: NPC model with disposition field, NPCRegistry
  2-9: NPC archetype system with dialogue_patterns
  2-10: Encounter tagging in narrative log

Acceptance criteria:
  AC1: NPC disposition state is tracked in the NPC model alongside archetype
  AC2: Dialogue responses vary based on disposition level (friendly, neutral, hostile)
  AC3: Disposition affects NPC tone, willingness to help, and dialogue option availability
  AC4: Disposition changes are persisted through game sessions
  AC5: Tests verify disposition logic and dialogue variations
"""

from sidequest.game.npc import NPC, NPCRegistry
from sidequest.genre.models import NpcArchetype


# ---------------------------------------------------------------------------
# Imports that MUST fail until implementation exists (RED phase)
# ---------------------------------------------------------------------------

from sidequest.game.dialogue import (
    DispositionLevel,
    classify_disposition,
    get_disposition_tone,
    get_willingness_to_help,
    get_dialogue_options,
    build_dialogue_context,
    modify_disposition,
    DISPOSITION_FRIENDLY_THRESHOLD,
    DISPOSITION_HOSTILE_THRESHOLD,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _friendly_npc(**overrides) -> NPC:
    """NPC with high disposition (friendly)."""
    data = dict(
        id="npc-friend",
        name="Marta",
        role="innkeeper",
        description="A warm-hearted innkeeper",
        personality="Generous, chatty, trusting",
        dialogue_quirks=["laughs easily", "offers food unprompted"],
        disposition=50,
    )
    data.update(overrides)
    return NPC(**data)


def _neutral_npc(**overrides) -> NPC:
    """NPC with middling disposition (neutral)."""
    data = dict(
        id="npc-neutral",
        name="Rolf",
        role="guard",
        description="A bored town guard",
        personality="Indifferent, dutiful, laconic",
        dialogue_quirks=["yawns mid-sentence"],
        disposition=0,
    )
    data.update(overrides)
    return NPC(**data)


def _hostile_npc(**overrides) -> NPC:
    """NPC with low disposition (hostile)."""
    data = dict(
        id="npc-hostile",
        name="Vex",
        role="bandit",
        description="A scarred bandit leader",
        personality="Cruel, suspicious, vindictive",
        dialogue_quirks=["sneers between words", "cracks knuckles"],
        disposition=-50,
    )
    data.update(overrides)
    return NPC(**data)


def _veteran_archetype(**overrides) -> NpcArchetype:
    """Archetype with dialogue patterns for testing."""
    data = dict(
        name="Grizzled Veteran",
        description="A former soldier scarred by war.",
        personality_traits=["stoic", "pragmatic"],
        dialogue_quirks=[
            "speaks in short, clipped sentences",
            "pauses before answering",
        ],
        disposition_default=5,
        stat_ranges={"strength": (14, 18), "constitution": (12, 16)},
    )
    data.update(overrides)
    return NpcArchetype(**data)


# ---------------------------------------------------------------------------
# AC1: Disposition state tracked alongside archetype
# ---------------------------------------------------------------------------


class TestDispositionLevel:
    """AC1: DispositionLevel enum classifies the integer disposition."""

    def test_disposition_level_has_friendly(self):
        assert hasattr(DispositionLevel, "FRIENDLY")

    def test_disposition_level_has_neutral(self):
        assert hasattr(DispositionLevel, "NEUTRAL")

    def test_disposition_level_has_hostile(self):
        assert hasattr(DispositionLevel, "HOSTILE")


class TestClassifyDisposition:
    """AC1: classify_disposition maps integer to DispositionLevel."""

    def test_high_disposition_is_friendly(self):
        assert classify_disposition(50) == DispositionLevel.FRIENDLY

    def test_threshold_disposition_is_friendly(self):
        """At exactly the friendly threshold, classify as friendly."""
        assert (
            classify_disposition(DISPOSITION_FRIENDLY_THRESHOLD)
            == DispositionLevel.FRIENDLY
        )

    def test_zero_disposition_is_neutral(self):
        assert classify_disposition(0) == DispositionLevel.NEUTRAL

    def test_slightly_positive_is_neutral(self):
        """Just below friendly threshold is still neutral."""
        assert (
            classify_disposition(DISPOSITION_FRIENDLY_THRESHOLD - 1)
            == DispositionLevel.NEUTRAL
        )

    def test_slightly_negative_is_neutral(self):
        """Just above hostile threshold is still neutral."""
        assert (
            classify_disposition(DISPOSITION_HOSTILE_THRESHOLD + 1)
            == DispositionLevel.NEUTRAL
        )

    def test_low_disposition_is_hostile(self):
        assert classify_disposition(-50) == DispositionLevel.HOSTILE

    def test_threshold_disposition_is_hostile(self):
        """At exactly the hostile threshold, classify as hostile."""
        assert (
            classify_disposition(DISPOSITION_HOSTILE_THRESHOLD)
            == DispositionLevel.HOSTILE
        )

    def test_extreme_positive(self):
        assert classify_disposition(100) == DispositionLevel.FRIENDLY

    def test_extreme_negative(self):
        assert classify_disposition(-100) == DispositionLevel.HOSTILE


class TestDispositionOnNPC:
    """AC1: NPC disposition integrates with classification."""

    def test_friendly_npc_classified_correctly(self):
        npc = _friendly_npc()
        assert classify_disposition(npc.disposition) == DispositionLevel.FRIENDLY

    def test_neutral_npc_classified_correctly(self):
        npc = _neutral_npc()
        assert classify_disposition(npc.disposition) == DispositionLevel.NEUTRAL

    def test_hostile_npc_classified_correctly(self):
        npc = _hostile_npc()
        assert classify_disposition(npc.disposition) == DispositionLevel.HOSTILE

    def test_archetype_default_disposition_classifies(self):
        """Archetype disposition_default should classify correctly."""
        arch = _veteran_archetype(disposition_default=50)
        npc = arch.instantiate()
        assert classify_disposition(npc.disposition) == DispositionLevel.FRIENDLY


# ---------------------------------------------------------------------------
# AC2: Dialogue responses vary based on disposition level
# ---------------------------------------------------------------------------


class TestDispositionTone:
    """AC2: get_disposition_tone returns a tone descriptor for each level."""

    def test_friendly_tone_is_warm(self):
        tone = get_disposition_tone(DispositionLevel.FRIENDLY)
        assert isinstance(tone, str)
        assert len(tone) > 0

    def test_neutral_tone_is_measured(self):
        tone = get_disposition_tone(DispositionLevel.NEUTRAL)
        assert isinstance(tone, str)
        assert len(tone) > 0

    def test_hostile_tone_is_aggressive(self):
        tone = get_disposition_tone(DispositionLevel.HOSTILE)
        assert isinstance(tone, str)
        assert len(tone) > 0

    def test_tones_are_distinct(self):
        """Each disposition level produces a different tone."""
        friendly = get_disposition_tone(DispositionLevel.FRIENDLY)
        neutral = get_disposition_tone(DispositionLevel.NEUTRAL)
        hostile = get_disposition_tone(DispositionLevel.HOSTILE)
        assert friendly != neutral
        assert neutral != hostile
        assert friendly != hostile

    def test_friendly_tone_from_npc(self):
        """Tone from a friendly NPC's disposition value."""
        npc = _friendly_npc()
        level = classify_disposition(npc.disposition)
        tone = get_disposition_tone(level)
        assert isinstance(tone, str)

    def test_hostile_tone_from_npc(self):
        """Tone from a hostile NPC's disposition value."""
        npc = _hostile_npc()
        level = classify_disposition(npc.disposition)
        tone = get_disposition_tone(level)
        assert isinstance(tone, str)


class TestDialogueContext:
    """AC2: build_dialogue_context produces disposition-aware context."""

    def test_context_includes_disposition_level(self):
        npc = _friendly_npc()
        ctx = build_dialogue_context(npc)
        assert "friendly" in ctx.lower() or "disposition" in ctx.lower()

    def test_context_includes_tone(self):
        npc = _friendly_npc()
        ctx = build_dialogue_context(npc)
        tone = get_disposition_tone(DispositionLevel.FRIENDLY)
        assert tone.lower() in ctx.lower()

    def test_context_includes_npc_name(self):
        npc = _friendly_npc()
        ctx = build_dialogue_context(npc)
        assert npc.name in ctx

    def test_context_includes_personality(self):
        npc = _friendly_npc()
        ctx = build_dialogue_context(npc)
        assert npc.personality in ctx or "personality" in ctx.lower()

    def test_context_includes_dialogue_quirks(self):
        npc = _friendly_npc()
        ctx = build_dialogue_context(npc)
        for quirk in npc.dialogue_quirks:
            assert quirk in ctx

    def test_context_varies_by_disposition(self):
        """Friendly and hostile NPCs produce different dialogue contexts."""
        friendly_ctx = build_dialogue_context(_friendly_npc())
        hostile_ctx = build_dialogue_context(_hostile_npc())
        assert friendly_ctx != hostile_ctx

    def test_context_with_archetype(self):
        """Context can incorporate archetype data."""
        arch = _veteran_archetype()
        npc = arch.instantiate()
        ctx = build_dialogue_context(npc, archetype=arch)
        assert isinstance(ctx, str)
        assert len(ctx) > 0


# ---------------------------------------------------------------------------
# AC3: Disposition affects tone, willingness, and dialogue options
# ---------------------------------------------------------------------------


class TestWillingnessToHelp:
    """AC3: get_willingness_to_help varies by disposition."""

    def test_friendly_npc_willing(self):
        result = get_willingness_to_help(DispositionLevel.FRIENDLY)
        assert result is True

    def test_neutral_npc_conditionally_willing(self):
        """Neutral NPCs are conditionally willing (may need persuasion)."""
        result = get_willingness_to_help(DispositionLevel.NEUTRAL)
        # Neutral returns a conditional value — not fully willing
        assert isinstance(result, bool)

    def test_hostile_npc_unwilling(self):
        result = get_willingness_to_help(DispositionLevel.HOSTILE)
        assert result is False

    def test_willingness_from_npc_disposition(self):
        """Can derive willingness directly from NPC disposition integer."""
        npc = _friendly_npc()
        level = classify_disposition(npc.disposition)
        willing = get_willingness_to_help(level)
        assert willing is True


class TestDialogueOptions:
    """AC3: get_dialogue_options returns available options based on disposition."""

    def test_friendly_has_most_options(self):
        options = get_dialogue_options(DispositionLevel.FRIENDLY)
        assert isinstance(options, list)
        assert len(options) > 0

    def test_hostile_has_fewest_options(self):
        friendly_opts = get_dialogue_options(DispositionLevel.FRIENDLY)
        hostile_opts = get_dialogue_options(DispositionLevel.HOSTILE)
        assert len(hostile_opts) < len(friendly_opts)

    def test_neutral_options_between_friendly_and_hostile(self):
        friendly_opts = get_dialogue_options(DispositionLevel.FRIENDLY)
        neutral_opts = get_dialogue_options(DispositionLevel.NEUTRAL)
        hostile_opts = get_dialogue_options(DispositionLevel.HOSTILE)
        assert len(hostile_opts) <= len(neutral_opts) <= len(friendly_opts)

    def test_all_levels_have_basic_options(self):
        """Even hostile NPCs have at least some dialogue options."""
        for level in DispositionLevel:
            options = get_dialogue_options(level)
            assert len(options) >= 1

    def test_friendly_includes_share_secrets(self):
        """Friendly NPCs should offer options like sharing secrets/rumors."""
        options = get_dialogue_options(DispositionLevel.FRIENDLY)
        option_names = [o.lower() for o in options]
        assert any("secret" in o or "rumor" in o or "share" in o for o in option_names)

    def test_hostile_excludes_share_secrets(self):
        """Hostile NPCs should not volunteer secrets."""
        options = get_dialogue_options(DispositionLevel.HOSTILE)
        option_names = [o.lower() for o in options]
        assert not any("secret" in o or "share" in o for o in option_names)

    def test_hostile_includes_threaten(self):
        """Hostile NPCs include confrontational options."""
        options = get_dialogue_options(DispositionLevel.HOSTILE)
        option_names = [o.lower() for o in options]
        assert any(
            "threaten" in o or "intimidat" in o or "demand" in o for o in option_names
        )


# ---------------------------------------------------------------------------
# AC3 (cont): Disposition modification
# ---------------------------------------------------------------------------


class TestModifyDisposition:
    """AC3: modify_disposition adjusts NPC disposition with clamping."""

    def test_increase_disposition(self):
        npc = _neutral_npc()
        modified = modify_disposition(npc, delta=10)
        assert modified.disposition == 10

    def test_decrease_disposition(self):
        npc = _neutral_npc()
        modified = modify_disposition(npc, delta=-10)
        assert modified.disposition == -10

    def test_disposition_clamped_at_max(self):
        """Disposition should not exceed 100."""
        npc = _friendly_npc(disposition=95)
        modified = modify_disposition(npc, delta=20)
        assert modified.disposition == 100

    def test_disposition_clamped_at_min(self):
        """Disposition should not go below -100."""
        npc = _hostile_npc(disposition=-95)
        modified = modify_disposition(npc, delta=-20)
        assert modified.disposition == -100

    def test_zero_delta_no_change(self):
        npc = _neutral_npc()
        modified = modify_disposition(npc, delta=0)
        assert modified.disposition == npc.disposition

    def test_modify_returns_same_npc(self):
        """modify_disposition mutates and returns the same NPC object."""
        npc = _neutral_npc()
        modified = modify_disposition(npc, delta=10)
        assert modified is npc

    def test_modify_crosses_friendly_threshold(self):
        """Disposition change can shift NPC from neutral to friendly."""
        npc = _neutral_npc(disposition=DISPOSITION_FRIENDLY_THRESHOLD - 5)
        modify_disposition(npc, delta=10)
        assert classify_disposition(npc.disposition) == DispositionLevel.FRIENDLY

    def test_modify_crosses_hostile_threshold(self):
        """Disposition change can shift NPC from neutral to hostile."""
        npc = _neutral_npc(disposition=DISPOSITION_HOSTILE_THRESHOLD + 5)
        modify_disposition(npc, delta=-10)
        assert classify_disposition(npc.disposition) == DispositionLevel.HOSTILE

    def test_large_positive_delta_clamps(self):
        npc = _neutral_npc()
        modify_disposition(npc, delta=999)
        assert npc.disposition == 100

    def test_large_negative_delta_clamps(self):
        npc = _neutral_npc()
        modify_disposition(npc, delta=-999)
        assert npc.disposition == -100


# ---------------------------------------------------------------------------
# AC4: Disposition changes persisted through game sessions
# ---------------------------------------------------------------------------


class TestDispositionPersistence:
    """AC4: Disposition changes survive save/load cycles."""

    def test_disposition_survives_npc_serialization(self):
        """NPC disposition round-trips through JSON."""
        npc = _friendly_npc(disposition=42)
        data = npc.model_dump_json()
        restored = NPC.model_validate_json(data)
        assert restored.disposition == 42

    def test_modified_disposition_persists(self):
        """Disposition after modify_disposition survives serialization."""
        npc = _neutral_npc()
        modify_disposition(npc, delta=35)
        data = npc.model_dump_json()
        restored = NPC.model_validate_json(data)
        assert restored.disposition == 35

    def test_disposition_in_gamestate_round_trip(self, tmp_path):
        """Modified disposition persists through GameState save/load."""
        from sidequest.game.state import GameState

        registry = NPCRegistry()
        npc = _neutral_npc()
        modify_disposition(npc, delta=40)
        registry.add(npc)

        state = GameState(npc_registry=registry)
        save_path = tmp_path / "state.json"
        state.save(save_path)

        restored = GameState.load(save_path)
        restored_npc = restored.npc_registry.get("npc-neutral")
        assert restored_npc.disposition == 40

    def test_multiple_npcs_disposition_persists(self, tmp_path):
        """Multiple NPCs with different dispositions all persist."""
        from sidequest.game.state import GameState

        registry = NPCRegistry()
        registry.add(_friendly_npc(disposition=75))
        registry.add(_neutral_npc(disposition=10))
        registry.add(_hostile_npc(disposition=-60))

        state = GameState(npc_registry=registry)
        save_path = tmp_path / "state.json"
        state.save(save_path)

        restored = GameState.load(save_path)
        assert restored.npc_registry.get("npc-friend").disposition == 75
        assert restored.npc_registry.get("npc-neutral").disposition == 10
        assert restored.npc_registry.get("npc-hostile").disposition == -60

    def test_disposition_classification_stable_after_load(self, tmp_path):
        """Classification is consistent before and after save/load."""
        from sidequest.game.state import GameState

        npc = _friendly_npc(disposition=50)
        before = classify_disposition(npc.disposition)

        registry = NPCRegistry()
        registry.add(npc)
        state = GameState(npc_registry=registry)
        save_path = tmp_path / "state.json"
        state.save(save_path)

        restored = GameState.load(save_path)
        restored_npc = restored.npc_registry.get("npc-friend")
        after = classify_disposition(restored_npc.disposition)
        assert before == after


# ---------------------------------------------------------------------------
# AC5: Integration — archetype + disposition + dialogue context
# ---------------------------------------------------------------------------


class TestArchetypeDialogueIntegration:
    """AC5: Archetype dialogue_quirks integrate with disposition context."""

    def test_archetype_quirks_in_dialogue_context(self):
        """Dialogue quirks from archetype appear in the dialogue context."""
        arch = _veteran_archetype()
        npc = arch.instantiate(name="Borgin")
        ctx = build_dialogue_context(npc, archetype=arch)
        assert "clipped sentences" in ctx or "pauses before answering" in ctx

    def test_archetype_disposition_default_in_context(self):
        """Archetype's default disposition influences the dialogue context."""
        arch = _veteran_archetype(disposition_default=50)
        npc = arch.instantiate()
        level = classify_disposition(npc.disposition)
        assert level == DispositionLevel.FRIENDLY

    def test_instantiated_npc_dialogue_context_complete(self):
        """Full pipeline: archetype → NPC → disposition → context."""
        arch = _veteran_archetype(disposition_default=-40)
        npc = arch.instantiate(name="Grim Harker")
        ctx = build_dialogue_context(npc, archetype=arch)
        level = classify_disposition(npc.disposition)
        tone = get_disposition_tone(level)
        assert level == DispositionLevel.HOSTILE
        assert tone.lower() in ctx.lower()
        assert "Grim Harker" in ctx


class TestDialogueContextEdgeCases:
    """AC5: Edge cases for dialogue context generation."""

    def test_npc_with_no_personality(self):
        """NPC with empty personality still produces valid context."""
        npc = NPC(name="Silent One", role="hermit", personality="", disposition=0)
        ctx = build_dialogue_context(npc)
        assert isinstance(ctx, str)
        assert "Silent One" in ctx

    def test_npc_with_no_dialogue_quirks(self):
        """NPC with no quirks still produces valid context."""
        npc = NPC(name="Plain Jane", role="farmer", dialogue_quirks=[], disposition=0)
        ctx = build_dialogue_context(npc)
        assert isinstance(ctx, str)
        assert "Plain Jane" in ctx

    def test_npc_at_exact_zero_disposition(self):
        """Zero disposition is explicitly neutral."""
        npc = NPC(name="Zero", role="stranger", disposition=0)
        level = classify_disposition(npc.disposition)
        assert level == DispositionLevel.NEUTRAL

    def test_npc_at_max_disposition(self):
        """Max disposition (100) is friendly."""
        npc = NPC(name="BFF", role="ally", disposition=100)
        level = classify_disposition(npc.disposition)
        assert level == DispositionLevel.FRIENDLY

    def test_npc_at_min_disposition(self):
        """Min disposition (-100) is hostile."""
        npc = NPC(name="Nemesis", role="enemy", disposition=-100)
        level = classify_disposition(npc.disposition)
        assert level == DispositionLevel.HOSTILE

    def test_context_without_archetype(self):
        """build_dialogue_context works without an archetype argument."""
        npc = _friendly_npc()
        ctx = build_dialogue_context(npc)
        assert isinstance(ctx, str)
        assert len(ctx) > 0


class TestDispositionThresholdConstants:
    """AC5: Threshold constants are sensible."""

    def test_friendly_threshold_is_positive(self):
        assert DISPOSITION_FRIENDLY_THRESHOLD > 0

    def test_hostile_threshold_is_negative(self):
        assert DISPOSITION_HOSTILE_THRESHOLD < 0

    def test_thresholds_symmetric_or_sensible(self):
        """Thresholds should be roughly symmetric around zero."""
        assert abs(DISPOSITION_FRIENDLY_THRESHOLD + DISPOSITION_HOSTILE_THRESHOLD) <= 20

    def test_thresholds_leave_room_for_neutral(self):
        """There must be a gap between hostile and friendly for neutral."""
        assert DISPOSITION_HOSTILE_THRESHOLD < DISPOSITION_FRIENDLY_THRESHOLD
