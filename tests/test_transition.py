"""Tests for narrator transition prompt injection — film grammar in system prompt.

Story 18-9: Narrator transition prompt injection (base mechanism)
Story 18-5: Narrator cinematography — full transition vocabulary expansion

TDD RED — all tests MUST fail until implementation exists.

The narrator should think like a film director: a smash cut says something
different than a dissolve. 18-9 created the injection mechanism; 18-5 expands
the selection matrix to the full vocabulary and enriches prompt instructions.

Acceptance criteria covered:
  18-9 AC1: compute_transition_type() selection logic from scene context
  18-9 AC2: _assemble_sections() includes transition_hint in LATE zone with format
  18-9 AC3: All 5 genre packs have transition_hints with entries per TransitionType
  18-9 AC4: transition_hint section omitted when type is none
  18-5 AC1: >= 3 different transition types per session
  18-5 AC2: Smash cuts land mid-action with no bridging narration
  18-5 AC3: Montages compress multi-day stretches into 2-3 sentences
  18-5 AC4: Cold opens start sessions in medias res
  18-5 AC5: No neutral transitions — every transition communicates meaning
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
        time_skip_hours=None,
        is_session_start=True,
    )


@pytest.fixture()
def high_to_low_context() -> SceneContext:
    """Tension dropping from high to low — a tense scene resolves."""
    return SceneContext(
        previous_tension=0.85,
        current_tension=0.15,
        time_skip_hours=None,
        is_session_start=False,
    )


@pytest.fixture()
def low_to_high_context() -> SceneContext:
    """Tension spiking from low to high — sudden danger."""
    return SceneContext(
        previous_tension=0.15,
        current_tension=0.85,
        time_skip_hours=None,
        is_session_start=False,
    )


@pytest.fixture()
def time_skip_context() -> SceneContext:
    """A large time skip between scenes."""
    return SceneContext(
        previous_tension=0.3,
        current_tension=0.3,
        time_skip_hours=12.0,
        is_session_start=False,
    )


@pytest.fixture()
def neutral_context() -> SceneContext:
    """No strong signal — default/none transition expected."""
    return SceneContext(
        previous_tension=0.4,
        current_tension=0.45,
        time_skip_hours=None,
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
        """Session start takes priority even with time_skip_hours=12.0."""
        ctx = SceneContext(
            previous_tension=None,
            current_tension=0.5,
            time_skip_hours=12.0,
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
            time_skip_hours=None,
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
            time_skip_hours=None,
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
            time_skip_hours=None,
            is_session_start=False,
        )
        result = compute_transition_type(ctx)
        assert result == TransitionType.NONE

    def test_small_tension_change_returns_none(self):
        """Small tension changes don't warrant a cinematic transition."""
        ctx = SceneContext(
            previous_tension=0.5,
            current_tension=0.55,
            time_skip_hours=None,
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
            time_skip_hours=12.0,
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
            time_skip_hours=None,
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
            time_skip_hours=None,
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
            time_skip_hours=None,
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
            time_skip_hours=None,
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
            time_skip_hours=None,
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
            time_skip_hours=None,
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
            time_skip_hours=None,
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
            time_skip_hours=None,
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
            time_skip_hours=None,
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
            time_skip_hours=None,
            is_session_start=False,
        )
        result = compute_transition_type(ctx)
        assert result == TransitionType.NONE

    def test_both_tensions_max(self):
        """Max tension both sides — no delta, expect none."""
        ctx = SceneContext(
            previous_tension=1.0,
            current_tension=1.0,
            time_skip_hours=None,
            is_session_start=False,
        )
        result = compute_transition_type(ctx)
        assert result == TransitionType.NONE

    def test_time_skip_with_tension_drop(self):
        """Time skip + tension drop — time skip should still produce montage/fade."""
        ctx = SceneContext(
            previous_tension=0.8,
            current_tension=0.2,
            time_skip_hours=12.0,
            is_session_start=False,
        )
        result = compute_transition_type(ctx)
        assert result in {TransitionType.MONTAGE, TransitionType.FADE_TO_BLACK}

    def test_session_start_with_tension_values(self):
        """Session start with explicit tension values — session start still wins."""
        ctx = SceneContext(
            previous_tension=0.9,
            current_tension=0.1,
            time_skip_hours=None,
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
            time_skip_hours=None,
            is_session_start=False,
        )
        prompt = composer.compose_system_prompt("narrator", game_state, scene_context=ctx)
        assert hint_text in prompt


# ============================================================================
# Story 18-5: Narrator cinematography — full transition vocabulary
# ============================================================================


# ---------------------------------------------------------------------------
# SceneContext expanded fields
# ---------------------------------------------------------------------------


class TestSceneContextExpanded:
    """SceneContext has the expanded fields from 18-5."""

    def test_time_skip_hours_field_accepts_float(self):
        """SceneContext accepts time_skip_hours as a float."""
        ctx = SceneContext(
            previous_tension=0.5,
            current_tension=0.3,
            time_skip_hours=8.0,
            is_session_start=False,
            last_scene_summary=None,
        )
        assert ctx.time_skip_hours == 8.0

    def test_time_skip_hours_none_means_no_skip(self):
        """time_skip_hours=None indicates no time skip."""
        ctx = SceneContext(
            previous_tension=0.5,
            current_tension=0.3,
            time_skip_hours=None,
            is_session_start=False,
            last_scene_summary=None,
        )
        assert ctx.time_skip_hours is None

    def test_last_scene_summary_field_exists(self):
        """SceneContext accepts last_scene_summary string."""
        ctx = SceneContext(
            previous_tension=0.5,
            current_tension=0.3,
            time_skip_hours=None,
            is_session_start=False,
            last_scene_summary="The party left the tavern under a blood-red moon.",
        )
        assert ctx.last_scene_summary == "The party left the tavern under a blood-red moon."

    def test_last_scene_summary_none_allowed(self):
        """last_scene_summary=None is valid (no previous scene)."""
        ctx = SceneContext(
            previous_tension=None,
            current_tension=0.5,
            time_skip_hours=None,
            is_session_start=True,
            last_scene_summary=None,
        )
        assert ctx.last_scene_summary is None


# ---------------------------------------------------------------------------
# fade_to_black selection (>= 24 hours) — currently unreachable
# ---------------------------------------------------------------------------


class TestFadeToBlackSelection:
    """fade_to_black selected for large time skips (>= 24 hours)."""

    def test_24_hour_skip_returns_fade_to_black(self):
        """Exactly 24 hours → fade_to_black."""
        ctx = SceneContext(
            previous_tension=0.3,
            current_tension=0.3,
            time_skip_hours=24.0,
            is_session_start=False,
            last_scene_summary=None,
        )
        result = compute_transition_type(ctx)
        assert result == TransitionType.FADE_TO_BLACK

    def test_multi_day_skip_returns_fade_to_black(self):
        """72 hours (3 days) → fade_to_black."""
        ctx = SceneContext(
            previous_tension=0.5,
            current_tension=0.2,
            time_skip_hours=72.0,
            is_session_start=False,
            last_scene_summary=None,
        )
        result = compute_transition_type(ctx)
        assert result == TransitionType.FADE_TO_BLACK

    def test_fade_to_black_overrides_tension_delta(self):
        """Large time skip takes priority over tension signals."""
        ctx = SceneContext(
            previous_tension=0.1,
            current_tension=0.9,
            time_skip_hours=48.0,
            is_session_start=False,
            last_scene_summary=None,
        )
        result = compute_transition_type(ctx)
        assert result == TransitionType.FADE_TO_BLACK

    def test_session_start_still_overrides_fade(self):
        """Session start takes priority even over large time skip."""
        ctx = SceneContext(
            previous_tension=None,
            current_tension=0.5,
            time_skip_hours=48.0,
            is_session_start=True,
            last_scene_summary=None,
        )
        result = compute_transition_type(ctx)
        assert result == TransitionType.COLD_OPEN


# ---------------------------------------------------------------------------
# Montage with time_skip_hours (sub-24-hour skips)
# ---------------------------------------------------------------------------


class TestMontageTimeSkipHours:
    """Montage selected for sub-24-hour time skips."""

    def test_short_skip_returns_montage(self):
        """4 hours → montage."""
        ctx = SceneContext(
            previous_tension=0.3,
            current_tension=0.3,
            time_skip_hours=4.0,
            is_session_start=False,
            last_scene_summary=None,
        )
        result = compute_transition_type(ctx)
        assert result == TransitionType.MONTAGE

    def test_nearly_24h_returns_montage_not_fade(self):
        """23.9 hours → still montage, not fade_to_black."""
        ctx = SceneContext(
            previous_tension=0.3,
            current_tension=0.3,
            time_skip_hours=23.9,
            is_session_start=False,
            last_scene_summary=None,
        )
        result = compute_transition_type(ctx)
        assert result == TransitionType.MONTAGE

    def test_one_hour_skip_returns_montage(self):
        """1 hour skip → montage."""
        ctx = SceneContext(
            previous_tension=0.4,
            current_tension=0.4,
            time_skip_hours=1.0,
            is_session_start=False,
            last_scene_summary=None,
        )
        result = compute_transition_type(ctx)
        assert result == TransitionType.MONTAGE

    def test_zero_hours_is_not_a_time_skip(self):
        """time_skip_hours=0.0 should not trigger montage."""
        ctx = SceneContext(
            previous_tension=0.4,
            current_tension=0.45,
            time_skip_hours=0.0,
            is_session_start=False,
            last_scene_summary=None,
        )
        result = compute_transition_type(ctx)
        assert result == TransitionType.NONE


# ============================================================================
# 18-5 AC 1: At least 3 different transition types per session
# ============================================================================


class TestSessionTransitionDiversity:
    """A realistic session of 10+ narrator invocations should produce >= 3 unique types."""

    def test_varied_session_produces_at_least_3_types(self):
        """Simulate a full session with varied scene contexts."""
        session_contexts = [
            # Scene 1: Session start — cold open
            SceneContext(
                previous_tension=None,
                current_tension=0.6,
                time_skip_hours=None,
                is_session_start=True,
                last_scene_summary=None,
            ),
            # Scene 2: Tension rises slightly — no strong signal
            SceneContext(
                previous_tension=0.6,
                current_tension=0.65,
                time_skip_hours=None,
                is_session_start=False,
                last_scene_summary="The party entered the cursed ruins.",
            ),
            # Scene 3: Sudden combat — tension spikes (smash cut)
            SceneContext(
                previous_tension=0.3,
                current_tension=0.9,
                time_skip_hours=None,
                is_session_start=False,
                last_scene_summary="They were resting by the campfire.",
            ),
            # Scene 4: After combat, tension drops (dissolve)
            SceneContext(
                previous_tension=0.9,
                current_tension=0.2,
                time_skip_hours=None,
                is_session_start=False,
                last_scene_summary="The last goblin fell with a wet thud.",
            ),
            # Scene 5: Short rest, time skip (montage)
            SceneContext(
                previous_tension=0.2,
                current_tension=0.3,
                time_skip_hours=4.0,
                is_session_start=False,
                last_scene_summary="They bandaged their wounds in silence.",
            ),
            # Scene 6: Exploring, neutral
            SceneContext(
                previous_tension=0.3,
                current_tension=0.35,
                time_skip_hours=None,
                is_session_start=False,
                last_scene_summary="Morning light revealed the ruin's full extent.",
            ),
            # Scene 7: Discovery — moderate rise (not enough for smash)
            SceneContext(
                previous_tension=0.35,
                current_tension=0.5,
                time_skip_hours=None,
                is_session_start=False,
                last_scene_summary="A hidden passage led deeper underground.",
            ),
            # Scene 8: Boss encounter — tension spikes (smash cut)
            SceneContext(
                previous_tension=0.3,
                current_tension=0.95,
                time_skip_hours=None,
                is_session_start=False,
                last_scene_summary="The door swung open to reveal the throne room.",
            ),
            # Scene 9: Victory, tension drops (dissolve)
            SceneContext(
                previous_tension=0.95,
                current_tension=0.1,
                time_skip_hours=None,
                is_session_start=False,
                last_scene_summary="The necromancer crumbled to dust.",
            ),
            # Scene 10: Long rest / travel (multi-day fade)
            SceneContext(
                previous_tension=0.1,
                current_tension=0.2,
                time_skip_hours=48.0,
                is_session_start=False,
                last_scene_summary="They left the ruins behind, heading south.",
            ),
        ]
        results = [compute_transition_type(ctx) for ctx in session_contexts]
        unique_types = {r for r in results if r != TransitionType.NONE}
        assert len(unique_types) >= 3, (
            f"Session produced only {len(unique_types)} unique active transition types: "
            f"{unique_types}. Expected >= 3."
        )

    def test_all_none_impossible_with_varied_input(self):
        """A session with tension changes and time skips cannot be all NONE."""
        contexts = [
            SceneContext(
                previous_tension=None, current_tension=0.5,
                time_skip_hours=None, is_session_start=True,
                last_scene_summary=None,
            ),
            SceneContext(
                previous_tension=0.1, current_tension=0.8,
                time_skip_hours=None, is_session_start=False,
                last_scene_summary="Calm before the storm.",
            ),
            SceneContext(
                previous_tension=0.8, current_tension=0.1,
                time_skip_hours=None, is_session_start=False,
                last_scene_summary="The storm passed.",
            ),
            SceneContext(
                previous_tension=0.3, current_tension=0.3,
                time_skip_hours=6.0, is_session_start=False,
                last_scene_summary="They rested.",
            ),
        ]
        results = [compute_transition_type(ctx) for ctx in contexts]
        assert any(r != TransitionType.NONE for r in results)


# ============================================================================
# 18-5 AC 2: Smash cuts land mid-action with no bridging narration
# ============================================================================


class TestSmashCutPromptContent:
    """Smash cut transition_hint must instruct: mid-action, no bridging narration."""

    @pytest.mark.parametrize("slug", ALL_GENRE_SLUGS)
    def test_smash_cut_hint_includes_mid_action(self, slug: str):
        """Genre pack smash_cut hints must contain 'mid-action' directive."""
        prompts_path = GENRE_PACK_DIR / slug / "prompts.yaml"
        with open(prompts_path, encoding="utf-8") as f:
            data = yaml.safe_load(f)
        hint = data["transition_hints"]["smash_cut"].lower()
        assert "mid-action" in hint, (
            f"{slug} smash_cut hint missing 'mid-action' directive. Got: {hint}"
        )

    @pytest.mark.parametrize("slug", ALL_GENRE_SLUGS)
    def test_smash_cut_hint_prohibits_bridging(self, slug: str):
        """Genre pack smash_cut hints must prohibit bridging narration."""
        prompts_path = GENRE_PACK_DIR / slug / "prompts.yaml"
        with open(prompts_path, encoding="utf-8") as f:
            data = yaml.safe_load(f)
        hint = data["transition_hints"]["smash_cut"].lower()
        has_no_bridge = any(
            phrase in hint
            for phrase in [
                "no bridging", "no bridge", "no 'meanwhile'",
                'no "meanwhile"', "no meanwhile",
            ]
        )
        assert has_no_bridge, (
            f"{slug} smash_cut hint must prohibit bridging narration. Got: {hint}"
        )

    def test_smash_cut_prompt_section_content(self):
        """Assembled transition_hint for smash_cut contains mid-action directive."""
        from sidequest.game.character import Character
        from sidequest.game.state import GameState
        from sidequest.genre.models import (
            GenrePack, Lore, PackMeta, PromptExtensions, RulesConfig,
        )
        from sidequest.prompt_composer import GamePromptComposer

        pack = GenrePack(
            meta=PackMeta(name="test-pack", version="1.0.0", description="Test"),
            lore=Lore(world_name="Testworld", history="Old.", geography="Flat."),
            rules=RulesConfig(),
            prompts=PromptExtensions(
                narrator="You are a test narrator.",
                combat="Combat.", npc="NPC.", world_state="State.",
                transition_hints={
                    "smash_cut": "Begin mid-action. No bridging narration. "
                                 "No 'meanwhile' or 'later that day.' "
                                 "The reader is already there.",
                },
            ),
        )
        game_state = GameState(
            characters=[
                Character(name="Thorn", race="Human", char_class="Rogue",
                          level=1, hp=10, max_hp=10, ac=12),
            ],
            location="Dark Alley", time_of_day="midnight",
        )
        composer = GamePromptComposer(genre_pack=pack)
        ctx = SceneContext(
            previous_tension=0.1,
            current_tension=0.9,
            time_skip_hours=None,
            is_session_start=False,
            last_scene_summary="The guard captain smiled and offered them rooms.",
        )
        prompt = composer.compose_system_prompt("narrator", game_state, scene_context=ctx)
        assert "mid-action" in prompt.lower()
        assert "no bridging" in prompt.lower()


# ============================================================================
# 18-5 AC 3: Montages compress multi-day stretches into 2-3 sentences
# ============================================================================


class TestMontagePromptContent:
    """Montage transition_hint must instruct: compress into 2-3 sentences."""

    @pytest.mark.parametrize("slug", ALL_GENRE_SLUGS)
    def test_montage_hint_includes_compression(self, slug: str):
        """Genre pack montage hints must mention sentence compression."""
        prompts_path = GENRE_PACK_DIR / slug / "prompts.yaml"
        with open(prompts_path, encoding="utf-8") as f:
            data = yaml.safe_load(f)
        hint = data["transition_hints"]["montage"].lower()
        has_compression = any(
            phrase in hint
            for phrase in [
                "2-3 sentences", "two to three", "compress",
                "summarize", "fragments",
            ]
        )
        assert has_compression, (
            f"{slug} montage hint must include compression directive. Got: {hint}"
        )

    def test_montage_prompt_section_content(self):
        """Assembled transition_hint for montage includes compression directive."""
        from sidequest.game.character import Character
        from sidequest.game.state import GameState
        from sidequest.genre.models import (
            GenrePack, Lore, PackMeta, PromptExtensions, RulesConfig,
        )
        from sidequest.prompt_composer import GamePromptComposer

        pack = GenrePack(
            meta=PackMeta(name="test-pack", version="1.0.0", description="Test"),
            lore=Lore(world_name="Testworld", history="Old.", geography="Flat."),
            rules=RulesConfig(),
            prompts=PromptExtensions(
                narrator="You are a test narrator.",
                combat="Combat.", npc="NPC.", world_state="State.",
                transition_hints={
                    "montage": "Days blur. Compress into 2-3 evocative sentences. "
                               "Sensory fragments, not full scenes.",
                },
            ),
        )
        game_state = GameState(
            characters=[
                Character(name="Thorn", race="Human", char_class="Rogue",
                          level=1, hp=10, max_hp=10, ac=12),
            ],
            location="Dark Alley", time_of_day="midnight",
        )
        composer = GamePromptComposer(genre_pack=pack)
        ctx = SceneContext(
            previous_tension=0.3,
            current_tension=0.3,
            time_skip_hours=12.0,
            is_session_start=False,
            last_scene_summary="The party set out from Millhaven at dawn.",
        )
        prompt = composer.compose_system_prompt("narrator", game_state, scene_context=ctx)
        assert "2-3" in prompt or "compress" in prompt.lower()


# ============================================================================
# 18-5 AC 4: Cold opens start sessions in medias res
# ============================================================================


class TestColdOpenPromptContent:
    """Cold open transition_hint must instruct: start in medias res."""

    @pytest.mark.parametrize("slug", ALL_GENRE_SLUGS)
    def test_cold_open_hint_references_medias_res(self, slug: str):
        """Genre pack cold_open hints must reference starting mid-action."""
        prompts_path = GENRE_PACK_DIR / slug / "prompts.yaml"
        with open(prompts_path, encoding="utf-8") as f:
            data = yaml.safe_load(f)
        hint = data["transition_hints"]["cold_open"].lower()
        has_medias_res = any(
            phrase in hint
            for phrase in [
                "in medias res", "middle of something", "mid-action",
                "already there", "context comes later",
            ]
        )
        assert has_medias_res, (
            f"{slug} cold_open hint must reference in medias res. Got: {hint}"
        )

    def test_cold_open_prompt_section_content(self):
        """Assembled transition_hint for cold_open includes in medias res."""
        from sidequest.game.character import Character
        from sidequest.game.state import GameState
        from sidequest.genre.models import (
            GenrePack, Lore, PackMeta, PromptExtensions, RulesConfig,
        )
        from sidequest.prompt_composer import GamePromptComposer

        pack = GenrePack(
            meta=PackMeta(name="test-pack", version="1.0.0", description="Test"),
            lore=Lore(world_name="Testworld", history="Old.", geography="Flat."),
            rules=RulesConfig(),
            prompts=PromptExtensions(
                narrator="You are a test narrator.",
                combat="Combat.", npc="NPC.", world_state="State.",
                transition_hints={
                    "cold_open": "Start in the middle of something. "
                                 "The player is already there. Context comes later.",
                },
            ),
        )
        game_state = GameState(
            characters=[
                Character(name="Thorn", race="Human", char_class="Rogue",
                          level=1, hp=10, max_hp=10, ac=12),
            ],
            location="Dark Alley", time_of_day="midnight",
        )
        composer = GamePromptComposer(genre_pack=pack)
        ctx = SceneContext(
            previous_tension=None,
            current_tension=0.7,
            time_skip_hours=None,
            is_session_start=True,
            last_scene_summary=None,
        )
        prompt = composer.compose_system_prompt("narrator", game_state, scene_context=ctx)
        prompt_lower = prompt.lower()
        assert "middle of something" in prompt_lower or "context comes later" in prompt_lower


# ============================================================================
# 18-5 AC 5: No neutral transitions — every transition communicates meaning
# ============================================================================


class TestNoNeutralTransitions:
    """compute_transition_type never returns a 'bridge' or 'neutral' type.

    Only cinematic types or NONE (which means no transition section injected).
    """

    def test_no_bridge_transition_type_in_enum(self):
        """There is no 'bridge', 'neutral', or 'walk' transition type."""
        forbidden = {"bridge", "neutral", "walk", "default", "generic"}
        actual_values = {t.value for t in TransitionType}
        overlap = forbidden & actual_values
        assert not overlap, f"Forbidden transition types found: {overlap}"

    def test_all_active_types_are_cinematic(self):
        """Every non-NONE TransitionType has a distinct cinematic meaning."""
        cinematic_types = {
            "smash_cut", "dissolve", "match_cut", "fade_to_black",
            "cold_open", "montage",
        }
        active = {t.value for t in TransitionType if t != TransitionType.NONE}
        assert active == cinematic_types

    @pytest.mark.parametrize(
        "prev,curr,skip_h,sess",
        [
            (0.4, 0.45, None, False),   # small delta
            (0.5, 0.5, None, False),     # no delta
            (None, 0.3, None, False),    # no previous
            (0.3, 0.5, None, False),     # moderate rise (< threshold)
            (0.7, 0.5, None, False),     # moderate drop (< threshold)
        ],
    )
    def test_weak_signals_produce_none_not_bridge(self, prev, curr, skip_h, sess):
        """Weak signals produce NONE (no section), never a neutral bridge."""
        ctx = SceneContext(
            previous_tension=prev,
            current_tension=curr,
            time_skip_hours=skip_h,
            is_session_start=sess,
            last_scene_summary=None,
        )
        result = compute_transition_type(ctx)
        assert result == TransitionType.NONE, (
            f"Expected NONE for weak signal, got {result}"
        )


# ============================================================================
# Last scene summary in transition_hint content
# ============================================================================


class TestLastSceneSummaryInPrompt:
    """When last_scene_summary is provided, it appears in the transition_hint section."""

    def test_summary_included_in_transition_section(self):
        """The transition_hint content includes the last scene summary text."""
        from sidequest.game.character import Character
        from sidequest.game.state import GameState
        from sidequest.genre.models import (
            GenrePack, Lore, PackMeta, PromptExtensions, RulesConfig,
        )
        from sidequest.prompt_composer import GamePromptComposer

        summary_text = "The merchant revealed the map was a forgery."
        pack = GenrePack(
            meta=PackMeta(name="test-pack", version="1.0.0", description="Test"),
            lore=Lore(world_name="Testworld", history="Old.", geography="Flat."),
            rules=RulesConfig(),
            prompts=PromptExtensions(
                narrator="You are a test narrator.",
                combat="Combat.", npc="NPC.", world_state="State.",
                transition_hints={
                    "smash_cut": "Hard cut. No warning.",
                },
            ),
        )
        game_state = GameState(
            characters=[
                Character(name="Thorn", race="Human", char_class="Rogue",
                          level=1, hp=10, max_hp=10, ac=12),
            ],
            location="Dark Alley", time_of_day="midnight",
        )
        composer = GamePromptComposer(genre_pack=pack)
        ctx = SceneContext(
            previous_tension=0.1,
            current_tension=0.9,
            time_skip_hours=None,
            is_session_start=False,
            last_scene_summary=summary_text,
        )
        prompt = composer.compose_system_prompt("narrator", game_state, scene_context=ctx)
        assert summary_text in prompt
        assert "previous scene" in prompt.lower()

    def test_no_summary_line_when_none(self):
        """When last_scene_summary is None, no 'previous scene' line appears."""
        from sidequest.game.character import Character
        from sidequest.game.state import GameState
        from sidequest.genre.models import (
            GenrePack, Lore, PackMeta, PromptExtensions, RulesConfig,
        )
        from sidequest.prompt_composer import GamePromptComposer

        pack = GenrePack(
            meta=PackMeta(name="test-pack", version="1.0.0", description="Test"),
            lore=Lore(world_name="Testworld", history="Old.", geography="Flat."),
            rules=RulesConfig(),
            prompts=PromptExtensions(
                narrator="You are a test narrator.",
                combat="Combat.", npc="NPC.", world_state="State.",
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
            location="Dark Alley", time_of_day="midnight",
        )
        composer = GamePromptComposer(genre_pack=pack)
        ctx = SceneContext(
            previous_tension=None,
            current_tension=0.5,
            time_skip_hours=None,
            is_session_start=True,
            last_scene_summary=None,
        )
        prompt = composer.compose_system_prompt("narrator", game_state, scene_context=ctx)
        assert "previous scene" not in prompt.lower()


# ---------------------------------------------------------------------------
# fade_to_black genre pack hints
# ---------------------------------------------------------------------------


class TestFadeToBlackPromptContent:
    """fade_to_black transition_hint must convey finality or chapter break."""

    @pytest.mark.parametrize("slug", ALL_GENRE_SLUGS)
    def test_fade_to_black_hint_conveys_finality(self, slug: str):
        """Genre pack fade_to_black hints must reference rest, finality, or time passage."""
        prompts_path = GENRE_PACK_DIR / slug / "prompts.yaml"
        with open(prompts_path, encoding="utf-8") as f:
            data = yaml.safe_load(f)
        hint = data["transition_hints"]["fade_to_black"].lower()
        has_finality = any(
            phrase in hint
            for phrase in [
                "darkness", "time has passed", "chapter", "rest",
                "finality", "silence", "burns low", "fades",
            ]
        )
        assert has_finality, (
            f"{slug} fade_to_black hint must convey finality. Got: {hint}"
        )
