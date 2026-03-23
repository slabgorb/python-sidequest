"""Tests for narrator transition prompt injection — film grammar in system prompt.

Story 18-9: Narrator transition prompt injection
TDD RED — all tests MUST fail until implementation exists.

The narrator should think like a film director: a smash cut says something
different than a dissolve. This story creates the injection mechanism for
transition types in the GamePromptComposer pipeline.

Acceptance criteria covered:
  AC1: compute_transition_type() selection logic from scene context
  AC2: _assemble_sections() includes transition_hint in LATE zone with format
  AC3: All 5 genre packs have transition_hints with entries per TransitionType
  AC4: transition_hint section omitted when type is none
"""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from sidequest.game.transition import (
    SceneContext,
    TransitionType,
    compute_transition_type,
)

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

GENRE_PACK_DIR = Path(__file__).resolve().parent.parent / "genre_packs"
ALL_GENRE_SLUGS = ["low_fantasy", "mutant_wasteland", "neon_dystopia", "pulp_noir", "elemental_harmony"]

# Transition types that represent actual transitions (not "none")
ACTIVE_TRANSITION_TYPES = [t for t in TransitionType if t != TransitionType.NONE]


@pytest.fixture()
def session_start_context() -> SceneContext:
    """Scene context for a brand-new session."""
    return SceneContext(
        previous_tension=None,
        current_tension=None,
        time_skip=False,
        is_session_start=True,
    )


@pytest.fixture()
def high_to_low_context() -> SceneContext:
    """Tension dropping from high to low — a tense scene resolves."""
    return SceneContext(
        previous_tension=0.85,
        current_tension=0.15,
        time_skip=False,
        is_session_start=False,
    )


@pytest.fixture()
def low_to_high_context() -> SceneContext:
    """Tension spiking from low to high — sudden danger."""
    return SceneContext(
        previous_tension=0.15,
        current_tension=0.85,
        time_skip=False,
        is_session_start=False,
    )


@pytest.fixture()
def time_skip_context() -> SceneContext:
    """A large time skip between scenes."""
    return SceneContext(
        previous_tension=0.3,
        current_tension=0.3,
        time_skip=True,
        is_session_start=False,
    )


@pytest.fixture()
def neutral_context() -> SceneContext:
    """No strong signal — default/none transition expected."""
    return SceneContext(
        previous_tension=0.4,
        current_tension=0.45,
        time_skip=False,
        is_session_start=False,
    )


# ============================================================================
# AC1: compute_transition_type() selection logic
# ============================================================================


class TestTransitionTypeEnum:
    """TransitionType enum has all required values."""

    def test_all_transition_types_exist(self):
        """Enum contains all 7 transition types from the spec."""
        expected = {"smash_cut", "dissolve", "match_cut", "fade_to_black",
                    "cold_open", "montage", "none"}
        actual = {t.value for t in TransitionType}
        assert expected == actual

    def test_transition_type_is_str_enum(self):
        """TransitionType values are strings (StrEnum)."""
        for t in TransitionType:
            assert isinstance(t.value, str)
            assert t == t.value  # StrEnum allows direct string comparison


class TestComputeTransitionSessionStart:
    """Session start always produces cold_open."""

    def test_session_start_returns_cold_open(self, session_start_context: SceneContext):
        result = compute_transition_type(session_start_context)
        assert result == TransitionType.COLD_OPEN

    def test_session_start_overrides_time_skip(self):
        """Session start takes priority even with time_skip=True."""
        ctx = SceneContext(
            previous_tension=None,
            current_tension=0.5,
            time_skip=True,
            is_session_start=True,
        )
        result = compute_transition_type(ctx)
        assert result == TransitionType.COLD_OPEN


class TestComputeTransitionHighToLow:
    """High tension → low tension = dissolve or fade."""

    def test_high_to_low_returns_dissolve_or_fade(self, high_to_low_context: SceneContext):
        result = compute_transition_type(high_to_low_context)
        assert result in {TransitionType.DISSOLVE, TransitionType.FADE_TO_BLACK}

    def test_moderate_drop_still_triggers(self):
        """A moderate but clear tension drop should still trigger a soft transition."""
        ctx = SceneContext(
            previous_tension=0.7,
            current_tension=0.25,
            time_skip=False,
            is_session_start=False,
        )
        result = compute_transition_type(ctx)
        assert result in {TransitionType.DISSOLVE, TransitionType.FADE_TO_BLACK}


class TestComputeTransitionLowToHigh:
    """Low tension → high tension = smash cut or cold open."""

    def test_low_to_high_returns_smash_cut_or_cold_open(self, low_to_high_context: SceneContext):
        result = compute_transition_type(low_to_high_context)
        assert result in {TransitionType.SMASH_CUT, TransitionType.COLD_OPEN}

    def test_moderate_spike_still_triggers(self):
        """A moderate but clear tension spike should trigger a hard cut."""
        ctx = SceneContext(
            previous_tension=0.2,
            current_tension=0.7,
            time_skip=False,
            is_session_start=False,
        )
        result = compute_transition_type(ctx)
        assert result in {TransitionType.SMASH_CUT, TransitionType.COLD_OPEN}


class TestComputeTransitionTimeSkip:
    """Large time skip = montage or fade_to_black."""

    def test_time_skip_returns_montage_or_fade(self, time_skip_context: SceneContext):
        result = compute_transition_type(time_skip_context)
        assert result in {TransitionType.MONTAGE, TransitionType.FADE_TO_BLACK}


class TestComputeTransitionDefault:
    """No strong signal = none (omit section)."""

    def test_neutral_returns_none(self, neutral_context: SceneContext):
        result = compute_transition_type(neutral_context)
        assert result == TransitionType.NONE

    def test_no_previous_tension_non_session_start(self):
        """First scene transition without session_start flag uses none."""
        ctx = SceneContext(
            previous_tension=None,
            current_tension=0.4,
            time_skip=False,
            is_session_start=False,
        )
        result = compute_transition_type(ctx)
        assert result == TransitionType.NONE

    def test_small_tension_change_returns_none(self):
        """Small tension changes don't warrant a cinematic transition."""
        ctx = SceneContext(
            previous_tension=0.5,
            current_tension=0.55,
            time_skip=False,
            is_session_start=False,
        )
        result = compute_transition_type(ctx)
        assert result == TransitionType.NONE


class TestSceneContextDataclass:
    """SceneContext has the expected fields and types."""

    def test_create_with_all_fields(self):
        ctx = SceneContext(
            previous_tension=0.5,
            current_tension=0.8,
            time_skip=True,
            is_session_start=False,
        )
        assert ctx.previous_tension == 0.5
        assert ctx.current_tension == 0.8
        assert ctx.time_skip is True
        assert ctx.is_session_start is False

    def test_previous_tension_none_allowed(self):
        """previous_tension=None is valid (first scene of a session)."""
        ctx = SceneContext(
            previous_tension=None,
            current_tension=0.3,
            time_skip=False,
            is_session_start=True,
        )
        assert ctx.previous_tension is None


class TestComputeTransitionPureFunction:
    """compute_transition_type is a pure function — no side effects."""

    def test_same_input_same_output(self):
        """Calling twice with identical context returns identical result."""
        ctx = SceneContext(
            previous_tension=0.85,
            current_tension=0.15,
            time_skip=False,
            is_session_start=False,
        )
        result1 = compute_transition_type(ctx)
        result2 = compute_transition_type(ctx)
        assert result1 == result2

    def test_return_type_is_transition_type(self, neutral_context: SceneContext):
        """Return value is always a TransitionType member."""
        result = compute_transition_type(neutral_context)
        assert isinstance(result, TransitionType)


# ============================================================================
# AC2: Narrator prompt includes transition_hint section in LATE zone
# ============================================================================


class TestTransitionSectionInPrompt:
    """When transition type != none, a transition_hint section appears in LATE zone."""

    def test_transition_hint_section_present_for_smash_cut(self):
        """Assembled narrator sections include transition_hint when transition is active."""
        from sidequest.game.character import Character
        from sidequest.game.state import GameState
        from sidequest.genre.models import (
            GenrePack,
            Lore,
            PackMeta,
            PromptExtensions,
            RulesConfig,
        )
        from sidequest.prompt_composer import GamePromptComposer, SectionZone

        pack = GenrePack(
            meta=PackMeta(name="test-pack", version="1.0.0", description="Test"),
            lore=Lore(world_name="Testworld", history="Old.", geography="Flat."),
            rules=RulesConfig(),
            prompts=PromptExtensions(
                narrator="You are a test narrator.",
                combat="Combat.",
                npc="NPC.",
                world_state="State.",
                transition_hints={
                    "smash_cut": "Cut hard. No warning.",
                    "dissolve": "Let the scene bleed into the next.",
                },
            ),
        )
        game_state = GameState(
            characters=[
                Character(name="Thorn", race="Human", char_class="Rogue",
                          level=1, hp=10, max_hp=10, ac=12),
            ],
            location="Dark Alley",
            time_of_day="midnight",
        )

        composer = GamePromptComposer(genre_pack=pack)
        # Compose with a smash_cut transition context
        ctx = SceneContext(
            previous_tension=0.1,
            current_tension=0.9,
            time_skip=False,
            is_session_start=False,
        )
        prompt = composer.compose_system_prompt("narrator", game_state, scene_context=ctx)

        # The transition_hint section must be present
        assert "[TRANSITION:" in prompt

        # Verify it's in the LATE zone by checking the section registry
        sections = composer.manifest("narrator")
        transition_sections = [s for s in sections if s.name == "transition_hint"]
        assert len(transition_sections) == 1
        assert transition_sections[0].zone == SectionZone.LATE

    def test_transition_hint_format_includes_type(self):
        """The transition section content includes [TRANSITION: {type}] format."""
        from sidequest.game.character import Character
        from sidequest.game.state import GameState
        from sidequest.genre.models import (
            GenrePack,
            Lore,
            PackMeta,
            PromptExtensions,
            RulesConfig,
        )
        from sidequest.prompt_composer import GamePromptComposer

        pack = GenrePack(
            meta=PackMeta(name="test-pack", version="1.0.0", description="Test"),
            lore=Lore(world_name="Testworld", history="Old.", geography="Flat."),
            rules=RulesConfig(),
            prompts=PromptExtensions(
                narrator="You are a test narrator.",
                combat="Combat.",
                npc="NPC.",
                world_state="State.",
                transition_hints={
                    "cold_open": "Start mid-action. No preamble.",
                },
            ),
        )
        game_state = GameState(
            characters=[
                Character(name="Thorn", race="Human", char_class="Rogue",
                          level=1, hp=10, max_hp=10, ac=12),
            ],
            location="Dark Alley",
            time_of_day="midnight",
        )

        composer = GamePromptComposer(genre_pack=pack)
        ctx = SceneContext(
            previous_tension=None,
            current_tension=None,
            time_skip=False,
            is_session_start=True,
        )
        prompt = composer.compose_system_prompt("narrator", game_state, scene_context=ctx)
        assert "[TRANSITION: cold_open]" in prompt

    def test_transition_section_after_active_character_before_output_format(self):
        """Transition hint is positioned between active_character and output_format."""
        from sidequest.game.character import Character
        from sidequest.game.state import GameState
        from sidequest.genre.models import (
            GenrePack,
            Lore,
            PackMeta,
            PromptExtensions,
            RulesConfig,
        )
        from sidequest.prompt_composer import GamePromptComposer

        pack = GenrePack(
            meta=PackMeta(name="test-pack", version="1.0.0", description="Test"),
            lore=Lore(world_name="Testworld", history="Old.", geography="Flat."),
            rules=RulesConfig(),
            prompts=PromptExtensions(
                narrator="You are a test narrator.",
                combat="Combat.",
                npc="NPC.",
                world_state="State.",
                transition_hints={
                    "dissolve": "Let the scene bleed into the next.",
                },
            ),
        )
        game_state = GameState(
            characters=[
                Character(name="Thorn", race="Human", char_class="Rogue",
                          level=1, hp=10, max_hp=10, ac=12),
            ],
            location="Dark Alley",
            time_of_day="midnight",
        )

        composer = GamePromptComposer(genre_pack=pack)
        ctx = SceneContext(
            previous_tension=0.8,
            current_tension=0.2,
            time_skip=False,
            is_session_start=False,
        )
        composer.compose_system_prompt("narrator", game_state, scene_context=ctx)
        sections = composer.manifest("narrator")
        section_names = [s.name for s in sections]

        assert "transition_hint" in section_names
        hint_idx = section_names.index("transition_hint")
        char_idx = section_names.index("active_character")
        fmt_idx = section_names.index("output_format")
        assert char_idx < hint_idx < fmt_idx

    def test_transition_section_category_is_state(self):
        """Transition hint section has category=STATE."""
        from sidequest.game.character import Character
        from sidequest.game.state import GameState
        from sidequest.genre.models import (
            GenrePack,
            Lore,
            PackMeta,
            PromptExtensions,
            RulesConfig,
        )
        from sidequest.prompt_composer import GamePromptComposer, SectionCategory

        pack = GenrePack(
            meta=PackMeta(name="test-pack", version="1.0.0", description="Test"),
            lore=Lore(world_name="Testworld", history="Old.", geography="Flat."),
            rules=RulesConfig(),
            prompts=PromptExtensions(
                narrator="You are a test narrator.",
                combat="Combat.",
                npc="NPC.",
                world_state="State.",
                transition_hints={
                    "cold_open": "Start mid-action.",
                },
            ),
        )
        game_state = GameState(
            characters=[
                Character(name="Thorn", race="Human", char_class="Rogue",
                          level=1, hp=10, max_hp=10, ac=12),
            ],
            location="Dark Alley",
            time_of_day="midnight",
        )

        composer = GamePromptComposer(genre_pack=pack)
        ctx = SceneContext(
            previous_tension=None,
            current_tension=None,
            time_skip=False,
            is_session_start=True,
        )
        composer.compose_system_prompt("narrator", game_state, scene_context=ctx)
        sections = composer.manifest("narrator")
        transition_sections = [s for s in sections if s.name == "transition_hint"]
        assert len(transition_sections) == 1
        assert transition_sections[0].category == SectionCategory.STATE

    def test_transition_section_narrator_only(self):
        """Transition hint section is NOT included for non-narrator agents."""
        from sidequest.game.character import Character
        from sidequest.game.state import GameState
        from sidequest.genre.models import (
            GenrePack,
            Lore,
            PackMeta,
            PromptExtensions,
            RulesConfig,
        )
        from sidequest.prompt_composer import GamePromptComposer

        pack = GenrePack(
            meta=PackMeta(name="test-pack", version="1.0.0", description="Test"),
            lore=Lore(world_name="Testworld", history="Old.", geography="Flat."),
            rules=RulesConfig(),
            prompts=PromptExtensions(
                narrator="You are a test narrator.",
                combat="Combat.",
                npc="NPC.",
                world_state="State.",
                transition_hints={
                    "cold_open": "Start mid-action.",
                },
            ),
        )
        game_state = GameState(
            characters=[
                Character(name="Thorn", race="Human", char_class="Rogue",
                          level=1, hp=10, max_hp=10, ac=12),
            ],
            location="Dark Alley",
            time_of_day="midnight",
        )

        ctx = SceneContext(
            previous_tension=None,
            current_tension=None,
            time_skip=False,
            is_session_start=True,
        )
        for agent in ("combat", "npc", "world_state"):
            composer = GamePromptComposer(genre_pack=pack)
            composer.compose_system_prompt(agent, game_state, scene_context=ctx)
            sections = composer.manifest(agent)
            transition_names = [s.name for s in sections if s.name == "transition_hint"]
            assert len(transition_names) == 0, f"transition_hint should not appear for {agent}"


# ============================================================================
# AC3: Genre packs have transition_hints with entries per TransitionType
# ============================================================================


class TestGenrePackTransitionHints:
    """All 5 genre packs include transition_hints in prompts.yaml."""

    @pytest.mark.parametrize("slug", ALL_GENRE_SLUGS)
    def test_genre_pack_has_transition_hints_key(self, slug: str):
        """prompts.yaml contains a transition_hints key."""
        prompts_path = GENRE_PACK_DIR / slug / "prompts.yaml"
        assert prompts_path.exists(), f"Missing prompts.yaml for {slug}"
        with open(prompts_path, encoding="utf-8") as f:
            data = yaml.safe_load(f)
        assert "transition_hints" in data, f"{slug}/prompts.yaml missing transition_hints key"

    @pytest.mark.parametrize("slug", ALL_GENRE_SLUGS)
    def test_transition_hints_is_dict(self, slug: str):
        """transition_hints is a dict, not a list or scalar."""
        prompts_path = GENRE_PACK_DIR / slug / "prompts.yaml"
        with open(prompts_path, encoding="utf-8") as f:
            data = yaml.safe_load(f)
        hints = data.get("transition_hints", None)
        assert isinstance(hints, dict), f"{slug} transition_hints should be a dict, got {type(hints)}"

    @pytest.mark.parametrize("slug", ALL_GENRE_SLUGS)
    def test_transition_hints_covers_active_types(self, slug: str):
        """transition_hints has an entry for each active TransitionType."""
        prompts_path = GENRE_PACK_DIR / slug / "prompts.yaml"
        with open(prompts_path, encoding="utf-8") as f:
            data = yaml.safe_load(f)
        hints = data.get("transition_hints", {})
        for t in ACTIVE_TRANSITION_TYPES:
            assert t.value in hints, (
                f"{slug}/prompts.yaml transition_hints missing key '{t.value}'"
            )

    @pytest.mark.parametrize("slug", ALL_GENRE_SLUGS)
    def test_transition_hints_values_are_non_empty_strings(self, slug: str):
        """Each transition hint value is a non-empty string."""
        prompts_path = GENRE_PACK_DIR / slug / "prompts.yaml"
        with open(prompts_path, encoding="utf-8") as f:
            data = yaml.safe_load(f)
        hints = data.get("transition_hints", {})
        for key, value in hints.items():
            assert isinstance(value, str), f"{slug} hint '{key}' should be str, got {type(value)}"
            assert len(value.strip()) > 0, f"{slug} hint '{key}' is empty"


# ============================================================================
# AC4: transition_hint omitted when type is none
# ============================================================================


class TestTransitionOmittedWhenNone:
    """When compute_transition_type returns none, no transition section appears."""

    def test_no_transition_section_for_none_type(self):
        """Neutral context → no transition_hint section in manifest."""
        from sidequest.game.character import Character
        from sidequest.game.state import GameState
        from sidequest.genre.models import (
            GenrePack,
            Lore,
            PackMeta,
            PromptExtensions,
            RulesConfig,
        )
        from sidequest.prompt_composer import GamePromptComposer

        pack = GenrePack(
            meta=PackMeta(name="test-pack", version="1.0.0", description="Test"),
            lore=Lore(world_name="Testworld", history="Old.", geography="Flat."),
            rules=RulesConfig(),
            prompts=PromptExtensions(
                narrator="You are a test narrator.",
                combat="Combat.",
                npc="NPC.",
                world_state="State.",
                transition_hints={
                    "smash_cut": "Hard cut.",
                    "dissolve": "Soft blend.",
                },
            ),
        )
        game_state = GameState(
            characters=[
                Character(name="Thorn", race="Human", char_class="Rogue",
                          level=1, hp=10, max_hp=10, ac=12),
            ],
            location="Dark Alley",
            time_of_day="midnight",
        )

        composer = GamePromptComposer(genre_pack=pack)
        # Neutral context should yield TransitionType.NONE
        ctx = SceneContext(
            previous_tension=0.4,
            current_tension=0.45,
            time_skip=False,
            is_session_start=False,
        )
        prompt = composer.compose_system_prompt("narrator", game_state, scene_context=ctx)

        # No [TRANSITION:] marker in the prompt
        assert "[TRANSITION:" not in prompt

        # No transition_hint section in the manifest
        sections = composer.manifest("narrator")
        transition_names = [s.name for s in sections if s.name == "transition_hint"]
        assert len(transition_names) == 0

    def test_section_count_unchanged_when_none(self):
        """Section count without scene_context equals section count with none-transition context."""
        from sidequest.game.character import Character
        from sidequest.game.state import GameState
        from sidequest.genre.models import (
            GenrePack,
            Lore,
            PackMeta,
            PromptExtensions,
            RulesConfig,
        )
        from sidequest.prompt_composer import GamePromptComposer

        pack = GenrePack(
            meta=PackMeta(name="test-pack", version="1.0.0", description="Test"),
            lore=Lore(world_name="Testworld", history="Old.", geography="Flat."),
            rules=RulesConfig(),
            prompts=PromptExtensions(
                narrator="You are a test narrator.",
                combat="Combat.",
                npc="NPC.",
                world_state="State.",
            ),
        )
        game_state = GameState(
            characters=[
                Character(name="Thorn", race="Human", char_class="Rogue",
                          level=1, hp=10, max_hp=10, ac=12),
            ],
            location="Dark Alley",
            time_of_day="midnight",
        )

        # Baseline: no scene_context at all
        composer1 = GamePromptComposer(genre_pack=pack)
        composer1.compose_system_prompt("narrator", game_state)
        baseline_count = len(composer1.manifest("narrator"))

        # With explicit none-transition context
        composer2 = GamePromptComposer(genre_pack=pack)
        ctx = SceneContext(
            previous_tension=0.4,
            current_tension=0.45,
            time_skip=False,
            is_session_start=False,
        )
        composer2.compose_system_prompt("narrator", game_state, scene_context=ctx)
        none_count = len(composer2.manifest("narrator"))

        assert baseline_count == none_count

    def test_no_scene_context_means_no_transition(self):
        """When no scene_context is provided, transition_hint is not injected."""
        from sidequest.game.character import Character
        from sidequest.game.state import GameState
        from sidequest.genre.models import (
            GenrePack,
            Lore,
            PackMeta,
            PromptExtensions,
            RulesConfig,
        )
        from sidequest.prompt_composer import GamePromptComposer

        pack = GenrePack(
            meta=PackMeta(name="test-pack", version="1.0.0", description="Test"),
            lore=Lore(world_name="Testworld", history="Old.", geography="Flat."),
            rules=RulesConfig(),
            prompts=PromptExtensions(
                narrator="You are a test narrator.",
                combat="Combat.",
                npc="NPC.",
                world_state="State.",
                transition_hints={
                    "smash_cut": "Hard cut.",
                },
            ),
        )
        game_state = GameState(
            characters=[
                Character(name="Thorn", race="Human", char_class="Rogue",
                          level=1, hp=10, max_hp=10, ac=12),
            ],
            location="Dark Alley",
            time_of_day="midnight",
        )

        composer = GamePromptComposer(genre_pack=pack)
        prompt = composer.compose_system_prompt("narrator", game_state)
        assert "[TRANSITION:" not in prompt
        sections = composer.manifest("narrator")
        assert all(s.name != "transition_hint" for s in sections)


# ============================================================================
# Edge cases and rule-driven tests
# ============================================================================


class TestTransitionEdgeCases:
    """Edge cases that probe boundary conditions."""

    def test_both_tensions_zero(self):
        """Zero tension on both sides — no strong signal, expect none."""
        ctx = SceneContext(
            previous_tension=0.0,
            current_tension=0.0,
            time_skip=False,
            is_session_start=False,
        )
        result = compute_transition_type(ctx)
        assert result == TransitionType.NONE

    def test_both_tensions_max(self):
        """Max tension both sides — no delta, expect none."""
        ctx = SceneContext(
            previous_tension=1.0,
            current_tension=1.0,
            time_skip=False,
            is_session_start=False,
        )
        result = compute_transition_type(ctx)
        assert result == TransitionType.NONE

    def test_time_skip_with_tension_drop(self):
        """Time skip + tension drop — time skip should still produce montage/fade."""
        ctx = SceneContext(
            previous_tension=0.8,
            current_tension=0.2,
            time_skip=True,
            is_session_start=False,
        )
        result = compute_transition_type(ctx)
        assert result in {TransitionType.MONTAGE, TransitionType.FADE_TO_BLACK}

    def test_session_start_with_tension_values(self):
        """Session start with explicit tension values — session start still wins."""
        ctx = SceneContext(
            previous_tension=0.9,
            current_tension=0.1,
            time_skip=False,
            is_session_start=True,
        )
        result = compute_transition_type(ctx)
        assert result == TransitionType.COLD_OPEN

    def test_genre_hint_content_included_in_section(self):
        """The transition section content includes genre-specific hint text."""
        from sidequest.game.character import Character
        from sidequest.game.state import GameState
        from sidequest.genre.models import (
            GenrePack,
            Lore,
            PackMeta,
            PromptExtensions,
            RulesConfig,
        )
        from sidequest.prompt_composer import GamePromptComposer

        hint_text = "The city went dark. Slam to the next scene."
        pack = GenrePack(
            meta=PackMeta(name="test-pack", version="1.0.0", description="Test"),
            lore=Lore(world_name="Testworld", history="Old.", geography="Flat."),
            rules=RulesConfig(),
            prompts=PromptExtensions(
                narrator="You are a test narrator.",
                combat="Combat.",
                npc="NPC.",
                world_state="State.",
                transition_hints={
                    "smash_cut": hint_text,
                },
            ),
        )
        game_state = GameState(
            characters=[
                Character(name="Thorn", race="Human", char_class="Rogue",
                          level=1, hp=10, max_hp=10, ac=12),
            ],
            location="Dark Alley",
            time_of_day="midnight",
        )

        composer = GamePromptComposer(genre_pack=pack)
        ctx = SceneContext(
            previous_tension=0.1,
            current_tension=0.9,
            time_skip=False,
            is_session_start=False,
        )
        prompt = composer.compose_system_prompt("narrator", game_state, scene_context=ctx)
        assert hint_text in prompt
