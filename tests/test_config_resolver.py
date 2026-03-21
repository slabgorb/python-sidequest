"""Tests for pre-resolve config injection — agents receive content, not options.

Story 27-8: Pre-resolve config injection
TDD RED phase — all tests must FAIL until implementation exists.

Acceptance criteria covered:
  AC1: Agents receive resolved content, not raw config options
  AC2: Tone/style settings resolved to specific prompt language
  AC3: Theme resolved to concrete character voice
  AC4: Genre rules flattened to applicable rules only
  AC5: Genre pack resolved at session start
  AC6: Prompt composer assembles from resolved config
"""

from __future__ import annotations

import pytest

from sidequest.game.character import Character
from sidequest.game.state import GameState
from sidequest.genre.models import (
    AxisConfig,
    AxisDefinition,
    AxisPreset,
    AxisValue,
    Faction,
    GenrePack,
    IntentRoutingConfig,
    Lore,
    PackMeta,
    PromptExtensions,
    RuleDefinition,
    RuleTierConfig,
    RulesConfig,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


def _make_genre_pack(**overrides) -> GenrePack:
    """Build a genre pack with tone, rules, and axis config for testing."""
    defaults = dict(
        meta=PackMeta(name="test-pack", version="1.0.0", description="Test genre pack"),
        lore=Lore(
            world_name="Testworld",
            history="Ancient empires rose and fell.",
            geography="Rolling hills and dark forests.",
            factions=[
                Faction(name="The Silver Guard", description="Protectors", disposition="friendly"),
            ],
        ),
        rules=RulesConfig(magic_level="low"),
        prompts=PromptExtensions(
            narrator="You are a gritty storyteller in a low-fantasy world.",
            combat="Combat is brutal and quick.",
            npc="NPCs are suspicious of strangers.",
            world_state="Track all changes with precision.",
            rule_tiers={
                "narrator": RuleTierConfig(
                    critical=[],
                    firm=[
                        RuleDefinition(name="genre-truth", text="Low fantasy — magic is rare and dangerous."),
                    ],
                    coherence=[
                        RuleDefinition(name="detail-weight", text="Describe consequences over spectacle."),
                    ],
                ),
                "combat": RuleTierConfig(
                    critical=[],
                    firm=[
                        RuleDefinition(name="genre-truth", text="Combat is lethal; one wrong move kills."),
                    ],
                    coherence=[],
                ),
            },
        ),
    )
    defaults.update(overrides)
    return GenrePack(**defaults)


def _make_genre_pack_with_axes() -> GenrePack:
    """Build a genre pack that includes axis config for tone resolution."""
    return _make_genre_pack(
        axes=AxisConfig(
            definitions=[
                AxisDefinition(
                    id="gravity",
                    name="Gravity",
                    description="How serious vs comedic",
                    poles=["serious", "comedic"],
                    default=0.3,
                ),
                AxisDefinition(
                    id="magic_level",
                    name="Magic Level",
                    description="Low magic vs high magic",
                    poles=["mundane", "arcane"],
                    default=0.2,
                ),
            ],
            modifiers={
                "gravity": {
                    "serious": "Consequences are real and lasting. Death is permanent.",
                    "comedic": "Pratfalls and puns. Nobody stays dead for long.",
                },
                "magic_level": {
                    "mundane": "Magic is feared and misunderstood. Swords solve problems.",
                    "arcane": "Magic saturates daily life. Every child learns a cantrip.",
                },
            },
        ),
    )


def _make_game_state() -> GameState:
    return GameState(
        characters=[
            Character(
                name="Thorin",
                race="Dwarf",
                char_class="Fighter",
                level=3,
                hp=25,
                max_hp=30,
                ac=16,
            ),
        ],
        location="The Rusty Tankard",
        time_of_day="dusk",
    )


@pytest.fixture()
def genre_pack() -> GenrePack:
    return _make_genre_pack()


@pytest.fixture()
def genre_pack_with_axes() -> GenrePack:
    return _make_genre_pack_with_axes()


@pytest.fixture()
def game_state() -> GameState:
    return _make_game_state()


# ---------------------------------------------------------------------------
# AC5: ConfigResolver exists and resolves at session start
# ---------------------------------------------------------------------------


class TestConfigResolverExists:
    """AC5: ConfigResolver can be imported and instantiated."""

    def test_config_resolver_importable(self) -> None:
        """ConfigResolver class exists in sidequest.config_resolver."""
        from sidequest.genre.config_resolver import ConfigResolver

        assert ConfigResolver is not None

    def test_resolved_config_importable(self) -> None:
        """ResolvedConfig dataclass/model exists."""
        from sidequest.genre.config_resolver import ResolvedConfig

        assert ResolvedConfig is not None

    def test_resolver_accepts_genre_pack(self, genre_pack: GenrePack) -> None:
        """ConfigResolver can be constructed with a GenrePack."""
        from sidequest.genre.config_resolver import ConfigResolver

        resolver = ConfigResolver(genre_pack)
        assert resolver is not None

    def test_resolver_resolve_returns_resolved_config(self, genre_pack: GenrePack) -> None:
        """ConfigResolver.resolve() returns a ResolvedConfig."""
        from sidequest.genre.config_resolver import ConfigResolver, ResolvedConfig

        resolver = ConfigResolver(genre_pack)
        resolved = resolver.resolve()
        assert isinstance(resolved, ResolvedConfig)


# ---------------------------------------------------------------------------
# AC2: Tone/style settings resolved to specific prompt language
# ---------------------------------------------------------------------------


class TestToneResolution:
    """AC2: Tone/style config is resolved to concrete prompt language per agent."""

    def test_resolved_has_tone_per_agent(self, genre_pack: GenrePack) -> None:
        """ResolvedConfig has tone content for each agent."""
        from sidequest.genre.config_resolver import ConfigResolver

        resolved = ConfigResolver(genre_pack).resolve()
        for agent in ("narrator", "combat", "npc", "world_state"):
            tone = resolved.tone_for(agent)
            assert isinstance(tone, str), f"tone_for({agent}) must return str"

    def test_narrator_tone_is_concrete_content(self, genre_pack: GenrePack) -> None:
        """Narrator tone is the resolved prompt string, not a config key."""
        from sidequest.genre.config_resolver import ConfigResolver

        resolved = ConfigResolver(genre_pack).resolve()
        tone = resolved.tone_for("narrator")
        assert "gritty storyteller" in tone
        assert len(tone) > 10

    def test_combat_tone_is_concrete_content(self, genre_pack: GenrePack) -> None:
        """Combat tone is resolved content."""
        from sidequest.genre.config_resolver import ConfigResolver

        resolved = ConfigResolver(genre_pack).resolve()
        tone = resolved.tone_for("combat")
        assert "brutal" in tone

    def test_tone_without_axes_has_no_axis_content(self, genre_pack: GenrePack) -> None:
        """When no axes configured, tone is just the genre prompts text."""
        from sidequest.genre.config_resolver import ConfigResolver

        resolved = ConfigResolver(genre_pack).resolve()
        tone = resolved.tone_for("narrator")
        assert "gritty storyteller" in tone
        # Should not contain axis-specific marker text
        assert "Consequences are real" not in tone


# ---------------------------------------------------------------------------
# AC2 continued: format_tone — dynamic axis values at call time
# ---------------------------------------------------------------------------


class TestFormatTone:
    """AC2: ResolvedConfig.format_tone() pre-binds static axis config, takes dynamic values."""

    def test_format_tone_exists(self, genre_pack_with_axes: GenrePack) -> None:
        """ResolvedConfig has a format_tone method."""
        from sidequest.genre.config_resolver import ConfigResolver

        resolved = ConfigResolver(genre_pack_with_axes).resolve()
        assert callable(resolved.format_tone)

    def test_format_tone_with_axis_values(self, genre_pack_with_axes: GenrePack) -> None:
        """format_tone(axis_values) produces tone text with axis modifiers baked in."""
        from sidequest.genre.config_resolver import ConfigResolver

        resolved = ConfigResolver(genre_pack_with_axes).resolve()
        axis_values = [
            AxisValue(axis_id="gravity", value=0.2),  # serious pole
            AxisValue(axis_id="magic_level", value=0.1),  # mundane pole
        ]
        tone = resolved.format_tone(axis_values)
        # Serious pole modifier should be in output
        assert "Consequences are real" in tone or "Death is permanent" in tone
        # Mundane pole modifier should be in output
        assert "Magic is feared" in tone or "Swords solve problems" in tone

    def test_format_tone_without_axis_values(self, genre_pack_with_axes: GenrePack) -> None:
        """format_tone with empty axis_values returns base tone only."""
        from sidequest.genre.config_resolver import ConfigResolver

        resolved = ConfigResolver(genre_pack_with_axes).resolve()
        tone = resolved.format_tone([])
        assert isinstance(tone, str)
        # Should not contain axis modifier text when no values given
        assert "Consequences are real" not in tone

    def test_format_tone_no_axes_configured(self, genre_pack: GenrePack) -> None:
        """format_tone on a pack with no axes returns empty string."""
        from sidequest.genre.config_resolver import ConfigResolver

        resolved = ConfigResolver(genre_pack).resolve()
        tone = resolved.format_tone([AxisValue(axis_id="gravity", value=0.5)])
        # No axes defined, so axis values are irrelevant
        assert isinstance(tone, str)

    def test_format_tone_high_value_gets_second_pole(self, genre_pack_with_axes: GenrePack) -> None:
        """Axis value > 0.65 gets the second pole modifier."""
        from sidequest.genre.config_resolver import ConfigResolver

        resolved = ConfigResolver(genre_pack_with_axes).resolve()
        axis_values = [AxisValue(axis_id="gravity", value=0.9)]  # comedic pole
        tone = resolved.format_tone(axis_values)
        assert "Pratfalls" in tone or "Nobody stays dead" in tone


# ---------------------------------------------------------------------------
# AC2 continued: make_tone_formatter factory in genre/axes.py
# ---------------------------------------------------------------------------


class TestMakeToneFormatter:
    """AC2: make_tone_formatter() factory in genre/axes.py pre-binds defs + modifiers."""

    def test_make_tone_formatter_importable(self) -> None:
        """make_tone_formatter exists in sidequest.genre.axes."""
        from sidequest.genre.axes import make_tone_formatter

        assert callable(make_tone_formatter)

    def test_make_tone_formatter_returns_callable(self, genre_pack_with_axes: GenrePack) -> None:
        """Factory returns a callable(axis_values) -> str."""
        from sidequest.genre.axes import make_tone_formatter

        formatter = make_tone_formatter(
            genre_pack_with_axes.axes.definitions,
            genre_pack_with_axes.axes.modifiers,
        )
        assert callable(formatter)

    def test_formatter_produces_tone_text(self, genre_pack_with_axes: GenrePack) -> None:
        """Calling the formatter with axis values produces tone text."""
        from sidequest.genre.axes import make_tone_formatter

        formatter = make_tone_formatter(
            genre_pack_with_axes.axes.definitions,
            genre_pack_with_axes.axes.modifiers,
        )
        result = formatter([AxisValue(axis_id="gravity", value=0.2)])
        assert isinstance(result, str)
        assert len(result) > 0

    def test_formatter_none_axes_returns_noop(self) -> None:
        """make_tone_formatter with empty definitions returns a no-op formatter."""
        from sidequest.genre.axes import make_tone_formatter

        formatter = make_tone_formatter([], {})
        result = formatter([AxisValue(axis_id="anything", value=0.5)])
        assert result == ""


# ---------------------------------------------------------------------------
# AC3: Theme resolved to concrete character voice
# ---------------------------------------------------------------------------


class TestThemeResolution:
    """AC3: Theme selection resolved to concrete character voice directives."""

    def test_resolved_has_voice_directives(self, genre_pack: GenrePack) -> None:
        """ResolvedConfig has voice_directive — concrete voice instructions."""
        from sidequest.genre.config_resolver import ConfigResolver

        resolved = ConfigResolver(genre_pack).resolve()
        assert hasattr(resolved, "voice_directive")
        assert isinstance(resolved.voice_directive, str)

    def test_voice_directive_not_empty_with_genre_pack(self, genre_pack: GenrePack) -> None:
        """Voice directive is non-empty when genre pack has tone config."""
        from sidequest.genre.config_resolver import ConfigResolver

        resolved = ConfigResolver(genre_pack).resolve()
        assert len(resolved.voice_directive) > 0

    def test_voice_directive_includes_world_name(self, genre_pack: GenrePack) -> None:
        """Voice directive references the world name for grounding."""
        from sidequest.genre.config_resolver import ConfigResolver

        resolved = ConfigResolver(genre_pack).resolve()
        assert "Testworld" in resolved.voice_directive

    def test_voice_directive_includes_magic_level(self, genre_pack: GenrePack) -> None:
        """Voice directive includes the genre's magic level as concrete text."""
        from sidequest.genre.config_resolver import ConfigResolver

        resolved = ConfigResolver(genre_pack).resolve()
        # Should mention the actual magic level, not "magic_level: low"
        assert "low" in resolved.voice_directive.lower()


# ---------------------------------------------------------------------------
# AC4: Genre rules flattened to applicable rules only
# ---------------------------------------------------------------------------


class TestRuleFlattening:
    """AC4: Genre rules flattened into applicable rules per agent."""

    def test_resolved_has_rules_per_agent(self, genre_pack: GenrePack) -> None:
        """ResolvedConfig has flattened rules for each agent."""
        from sidequest.genre.config_resolver import ConfigResolver

        resolved = ConfigResolver(genre_pack).resolve()
        for agent in ("narrator", "combat", "npc", "world_state"):
            rules = resolved.rules_for(agent)
            assert isinstance(rules, str), f"rules_for({agent}) must return str"

    def test_narrator_gets_narrator_specific_rules(self, genre_pack: GenrePack) -> None:
        """Narrator rules include narrator-specific firm + coherence rules."""
        from sidequest.genre.config_resolver import ConfigResolver

        resolved = ConfigResolver(genre_pack).resolve()
        rules = resolved.rules_for("narrator")
        assert "magic is rare" in rules.lower()
        assert "consequences over spectacle" in rules.lower()

    def test_combat_gets_combat_rules_only(self, genre_pack: GenrePack) -> None:
        """Combat agent only gets combat-applicable rules, not narrator rules."""
        from sidequest.genre.config_resolver import ConfigResolver

        resolved = ConfigResolver(genre_pack).resolve()
        rules = resolved.rules_for("combat")
        assert "lethal" in rules.lower()
        # Narrator-specific detail-weight rule should NOT be here
        assert "consequences over spectacle" not in rules.lower()

    def test_rules_are_text_not_objects(self, genre_pack: GenrePack) -> None:
        """Rules are flattened text, not RuleDefinition objects."""
        from sidequest.genre.config_resolver import ConfigResolver

        resolved = ConfigResolver(genre_pack).resolve()
        rules = resolved.rules_for("narrator")
        assert isinstance(rules, str)
        assert "RuleDefinition" not in rules

    def test_agent_without_pack_rules_gets_base_rules(self) -> None:
        """Agent not mentioned in pack rule_tiers still gets base rules."""
        from sidequest.genre.config_resolver import ConfigResolver

        pack = _make_genre_pack()
        resolved = ConfigResolver(pack).resolve()
        # world_state has no pack-level rule_tiers entry, but should get base rules
        rules = resolved.rules_for("world_state")
        assert isinstance(rules, str)
        assert len(rules) > 0


# ---------------------------------------------------------------------------
# AC1: Agents receive resolved content, not raw config options
# ---------------------------------------------------------------------------


class TestAgentsReceiveResolvedContent:
    """AC1: The composed system prompt contains resolved content, not config keys."""

    def test_composed_prompt_contains_resolved_tone(
        self, genre_pack: GenrePack, game_state: GameState
    ) -> None:
        """System prompt assembled with resolved config has tone content inline."""
        from sidequest.genre.config_resolver import ConfigResolver
        from sidequest.prompt_composer import GamePromptComposer

        resolved = ConfigResolver(genre_pack).resolve()
        composer = GamePromptComposer(genre_pack=genre_pack, resolved_config=resolved)
        prompt = composer.compose_system_prompt("narrator", game_state)
        assert "gritty storyteller" in prompt

    def test_composed_prompt_contains_flattened_rules(
        self, genre_pack: GenrePack, game_state: GameState
    ) -> None:
        """System prompt has flattened rule text, not raw RuleTierConfig."""
        from sidequest.genre.config_resolver import ConfigResolver
        from sidequest.prompt_composer import GamePromptComposer

        resolved = ConfigResolver(genre_pack).resolve()
        composer = GamePromptComposer(genre_pack=genre_pack, resolved_config=resolved)
        prompt = composer.compose_system_prompt("narrator", game_state)
        assert "magic is rare" in prompt.lower()

    def test_composed_prompt_contains_voice_directive(
        self, genre_pack: GenrePack, game_state: GameState
    ) -> None:
        """System prompt includes the resolved voice directive."""
        from sidequest.genre.config_resolver import ConfigResolver
        from sidequest.prompt_composer import GamePromptComposer

        resolved = ConfigResolver(genre_pack).resolve()
        composer = GamePromptComposer(genre_pack=genre_pack, resolved_config=resolved)
        prompt = composer.compose_system_prompt("narrator", game_state)
        assert "Testworld" in prompt

    def test_no_raw_config_keys_in_prompt(
        self, genre_pack: GenrePack, game_state: GameState
    ) -> None:
        """Prompt should not contain config option key names like 'magic_level: low'."""
        from sidequest.genre.config_resolver import ConfigResolver
        from sidequest.prompt_composer import GamePromptComposer

        resolved = ConfigResolver(genre_pack).resolve()
        composer = GamePromptComposer(genre_pack=genre_pack, resolved_config=resolved)
        prompt = composer.compose_system_prompt("narrator", game_state)
        # Config key patterns should be absent
        assert "magic_level:" not in prompt
        assert "stat_generation:" not in prompt
        assert "point_buy_budget:" not in prompt


# ---------------------------------------------------------------------------
# AC6: Prompt composer assembles from resolved config
# ---------------------------------------------------------------------------


class TestComposerUsesResolvedConfig:
    """AC6: GamePromptComposer accepts and uses ResolvedConfig."""

    def test_composer_accepts_resolved_config_kwarg(self, genre_pack: GenrePack) -> None:
        """GamePromptComposer.__init__ accepts resolved_config parameter."""
        from sidequest.genre.config_resolver import ConfigResolver, ResolvedConfig
        from sidequest.prompt_composer import GamePromptComposer

        resolved = ConfigResolver(genre_pack).resolve()
        composer = GamePromptComposer(genre_pack=genre_pack, resolved_config=resolved)
        assert composer is not None

    def test_composer_with_resolved_config_populates_genre_tone_section(
        self, genre_pack: GenrePack, game_state: GameState
    ) -> None:
        """When resolved_config is given, genre_tone section uses resolved content."""
        from sidequest.genre.config_resolver import ConfigResolver
        from sidequest.prompt_composer import GamePromptComposer, SectionCategory

        resolved = ConfigResolver(genre_pack).resolve()
        composer = GamePromptComposer(genre_pack=genre_pack, resolved_config=resolved)
        composer.compose_system_prompt("narrator", game_state)

        genre_sections = composer.get_sections("narrator", category=SectionCategory.GENRE)
        tone_sections = [s for s in genre_sections if s.name == "genre_tone"]
        assert len(tone_sections) == 1
        assert "gritty storyteller" in tone_sections[0].content

    def test_composer_with_resolved_config_populates_genre_rules_section(
        self, genre_pack: GenrePack, game_state: GameState
    ) -> None:
        """When resolved_config is given, genre_rules section uses pre-flattened rules."""
        from sidequest.genre.config_resolver import ConfigResolver
        from sidequest.prompt_composer import GamePromptComposer, SectionCategory

        resolved = ConfigResolver(genre_pack).resolve()
        composer = GamePromptComposer(genre_pack=genre_pack, resolved_config=resolved)
        composer.compose_system_prompt("narrator", game_state)

        genre_sections = composer.get_sections("narrator", category=SectionCategory.GENRE)
        rules_sections = [s for s in genre_sections if s.name == "genre_rules"]
        assert len(rules_sections) == 1
        assert "magic is rare" in rules_sections[0].content.lower()

    def test_different_agents_get_different_resolved_rules(
        self, genre_pack: GenrePack, game_state: GameState
    ) -> None:
        """Each agent gets its own resolved rules, not the same blob."""
        from sidequest.genre.config_resolver import ConfigResolver
        from sidequest.prompt_composer import GamePromptComposer, SectionCategory

        resolved = ConfigResolver(genre_pack).resolve()
        composer = GamePromptComposer(genre_pack=genre_pack, resolved_config=resolved)

        composer.compose_system_prompt("narrator", game_state)
        narrator_rules = [
            s for s in composer.get_sections("narrator", category=SectionCategory.GENRE)
            if s.name == "genre_rules"
        ]

        composer.compose_system_prompt("combat", game_state)
        combat_rules = [
            s for s in composer.get_sections("combat", category=SectionCategory.GENRE)
            if s.name == "genre_rules"
        ]

        assert len(narrator_rules) == 1
        assert len(combat_rules) == 1
        # Content should differ — narrator has detail-weight, combat does not
        assert narrator_rules[0].content != combat_rules[0].content


# ---------------------------------------------------------------------------
# AC5: Orchestrator uses self._resolved instead of raw genre_pack
# ---------------------------------------------------------------------------


class TestOrchestratorUsesResolved:
    """AC5: Orchestrator reads from self._resolved, not raw genre_pack fields."""

    def _make_orchestrator(self, genre_pack: GenrePack | None = None, game_state: GameState | None = None):
        from sidequest.orchestrator import Orchestrator

        state = game_state or _make_game_state()
        return Orchestrator(state=state, genre_pack=genre_pack)

    def test_orchestrator_has_resolved_attr(self, genre_pack: GenrePack, game_state: GameState) -> None:
        """Orchestrator has self._resolved attribute of type ResolvedConfig."""
        from sidequest.genre.config_resolver import ResolvedConfig

        orch = self._make_orchestrator(genre_pack=genre_pack, game_state=game_state)
        assert hasattr(orch, "_resolved")
        assert isinstance(orch._resolved, ResolvedConfig)

    def test_orchestrator_resolved_has_pacing_threshold(self, genre_pack: GenrePack, game_state: GameState) -> None:
        """ResolvedConfig exposes pacing_threshold as a concrete int."""
        from sidequest.genre.config_resolver import ResolvedConfig

        orch = self._make_orchestrator(genre_pack=genre_pack, game_state=game_state)
        assert isinstance(orch._resolved.pacing_threshold, int)

    def test_orchestrator_resolved_has_theme(self, genre_pack: GenrePack, game_state: GameState) -> None:
        """ResolvedConfig exposes theme as a concrete GenreTheme."""
        orch = self._make_orchestrator(genre_pack=genre_pack, game_state=game_state)
        assert orch._resolved.theme is not None

    def test_orchestrator_resolved_has_routing_config(self, genre_pack: GenrePack, game_state: GameState) -> None:
        """ResolvedConfig exposes routing_config."""
        orch = self._make_orchestrator(genre_pack=genre_pack, game_state=game_state)
        assert orch._resolved.routing_config is not None

    def test_orchestrator_resolved_none_pack(self, game_state: GameState) -> None:
        """Orchestrator with no genre pack still has _resolved with safe defaults."""
        from sidequest.genre.config_resolver import ResolvedConfig

        orch = self._make_orchestrator(genre_pack=None, game_state=game_state)
        assert hasattr(orch, "_resolved")
        assert isinstance(orch._resolved, ResolvedConfig)
        assert isinstance(orch._resolved.pacing_threshold, int)


# ---------------------------------------------------------------------------
# AC5 continued: Resolution at session start
# ---------------------------------------------------------------------------


class TestSessionStartResolution:
    """AC5: Genre pack is resolved once at session start, not per-turn."""

    def test_resolver_with_none_genre_pack(self) -> None:
        """ConfigResolver handles None genre pack gracefully."""
        from sidequest.genre.config_resolver import ConfigResolver

        resolver = ConfigResolver(None)
        resolved = resolver.resolve()
        # Should return an empty/default ResolvedConfig
        assert resolved.tone_for("narrator") == ""
        assert resolved.rules_for("narrator") == ""
        assert resolved.voice_directive == ""

    def test_resolved_config_is_immutable_snapshot(self, genre_pack: GenrePack) -> None:
        """ResolvedConfig is a frozen/immutable snapshot — mutating genre pack after resolve has no effect."""
        from sidequest.genre.config_resolver import ConfigResolver

        resolved = ConfigResolver(genre_pack).resolve()
        original_tone = resolved.tone_for("narrator")

        # Mutate the genre pack after resolution
        genre_pack.prompts.narrator = "MUTATED TONE"

        # Resolved config should still have the original
        assert resolved.tone_for("narrator") == original_tone
        assert "MUTATED" not in resolved.tone_for("narrator")

    def test_resolve_called_once_produces_all_agents(self, genre_pack: GenrePack) -> None:
        """A single resolve() call produces content for all four agents."""
        from sidequest.genre.config_resolver import ConfigResolver

        resolved = ConfigResolver(genre_pack).resolve()
        for agent in ("narrator", "combat", "npc", "world_state"):
            assert resolved.tone_for(agent) is not None
            assert resolved.rules_for(agent) is not None


# ---------------------------------------------------------------------------
# Edge cases
# ---------------------------------------------------------------------------


class TestEdgeCases:
    """Edge cases: minimal config, empty prompts, unknown agents."""

    def test_empty_prompts_extensions(self) -> None:
        """Genre pack with empty PromptExtensions resolves to empty tone strings."""
        from sidequest.genre.config_resolver import ConfigResolver

        pack = _make_genre_pack(prompts=PromptExtensions())
        resolved = ConfigResolver(pack).resolve()
        assert resolved.tone_for("narrator") == ""
        assert resolved.tone_for("combat") == ""

    def test_unknown_agent_raises(self, genre_pack: GenrePack) -> None:
        """Requesting resolved content for an unknown agent raises ValueError."""
        from sidequest.genre.config_resolver import ConfigResolver

        resolved = ConfigResolver(genre_pack).resolve()
        with pytest.raises(ValueError):
            resolved.tone_for("nonexistent_agent")
        with pytest.raises(ValueError):
            resolved.rules_for("nonexistent_agent")

    def test_axes_with_no_modifiers_still_resolves(self) -> None:
        """Axes defined but no modifiers — resolves without crashing."""
        from sidequest.genre.config_resolver import ConfigResolver

        pack = _make_genre_pack(
            axes=AxisConfig(
                definitions=[
                    AxisDefinition(
                        id="gravity",
                        name="Gravity",
                        description="seriousness",
                        poles=["serious", "comedic"],
                    ),
                ],
                modifiers={},
            ),
        )
        resolved = ConfigResolver(pack).resolve()
        # Should not crash, tone should still have base genre tone
        assert isinstance(resolved.tone_for("narrator"), str)
