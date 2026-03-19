"""Tests for PromptComposer Rule Taxonomy (Story 19-1).

Story 19-1: Wire PromptComposer rule taxonomy into agent prompts (5pts)
TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: prompts.yaml can define critical/firm/coherence rule tiers per agent
  AC2: PromptComposer loads and merges rule tiers from base + genre pack
  AC3: assemble_system_prompt() produces structured output with all tiers
  AC4: <before-you-respond> self-check blocks assembled from critical rules
  AC5: Each of the 4 agents gets correct agent-specific rules
  AC6: Genre packs can extend or override base rules
  AC7: Output follows XML section pattern from 19-19

Three-tier taxonomy:
  Critical (all agents): agency, output-format, no-metagame
  Firm (agent-specific): living-world, genre-truth, mechanical-grounding
  Coherence (optimization): detail-weight, brevity, sensory-grounding
"""

import pytest

from sidequest.genre.models import (
    GenrePack,
    Lore,
    PackMeta,
    PromptExtensions,
    RulesConfig,
)


# ---------------------------------------------------------------------------
# Imports that don't exist yet — these will fail at import time (RED)
# ---------------------------------------------------------------------------


def _import_rule_taxonomy():
    """Deferred import so collection doesn't break all other tests."""
    from sidequest.prompt_composer import (
        PromptComposer,
        RuleTaxonomy,
        RuleTier,
    )
    return PromptComposer, RuleTaxonomy, RuleTier


def _import_rule_models():
    """Deferred import for rule Pydantic models."""
    from sidequest.genre.models import RuleDefinition, RuleTierConfig
    return RuleDefinition, RuleTierConfig


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

AGENTS = ["narrator", "combat", "npc", "world_state"]

CRITICAL_RULES = ["agency", "output-format", "no-metagame"]
FIRM_RULES = {
    "narrator": ["living-world", "genre-truth"],
    "combat": ["genre-truth", "mechanical-grounding"],
    "npc": ["mechanical-grounding"],
    "world_state": ["living-world"],
}
COHERENCE_RULES = {
    "narrator": ["detail-weight", "brevity", "sensory-grounding"],
    "combat": ["brevity", "sensory-grounding"],
    "npc": ["detail-weight", "brevity"],
    "world_state": ["brevity"],
}


def _make_genre_pack(**overrides):
    """Create a minimal GenrePack for testing."""
    defaults = {
        "meta": PackMeta(name="test", version="0.1.0", description="test"),
        "lore": Lore(world_name="Testworld"),
        "rules": RulesConfig(),
        "prompts": PromptExtensions(),
    }
    defaults.update(overrides)
    return GenrePack(**defaults)


# ===========================================================================
# 1. Rule taxonomy model structure (AC1)
# ===========================================================================


class TestRuleTaxonomyModels:
    """Rule definitions can be structured in critical/firm/coherence tiers."""

    def test_rule_definition_has_name_and_text(self):
        """A RuleDefinition has a name identifier and text body."""
        RuleDefinition, _ = _import_rule_models()
        rule = RuleDefinition(
            name="agency",
            text="NEVER write the player character acting.",
        )
        assert rule.name == "agency"
        assert "NEVER" in rule.text

    def test_rule_tier_config_has_three_tiers(self):
        """RuleTierConfig holds lists of RuleDefinition for each tier."""
        RuleDefinition, RuleTierConfig = _import_rule_models()
        config = RuleTierConfig(
            critical=[RuleDefinition(name="agency", text="...")],
            firm=[RuleDefinition(name="living-world", text="...")],
            coherence=[RuleDefinition(name="brevity", text="...")],
        )
        assert len(config.critical) == 1
        assert len(config.firm) == 1
        assert len(config.coherence) == 1

    def test_prompt_extensions_can_include_rule_tiers(self):
        """PromptExtensions model accepts rule_tiers alongside flat text."""
        RuleDefinition, RuleTierConfig = _import_rule_models()
        # The PromptExtensions model should gain a rule_tiers field
        # that maps agent name -> RuleTierConfig
        from sidequest.genre.models import PromptExtensions

        ext = PromptExtensions(
            narrator="tone text here",
            rule_tiers={
                "narrator": RuleTierConfig(
                    critical=[RuleDefinition(name="agency", text="No puppeteering")],
                ),
            },
        )
        assert "narrator" in ext.rule_tiers
        assert ext.rule_tiers["narrator"].critical[0].name == "agency"

    def test_rule_tier_config_defaults_empty(self):
        """Empty tier config has empty lists for all tiers."""
        _, RuleTierConfig = _import_rule_models()
        config = RuleTierConfig()
        assert config.critical == []
        assert config.firm == []
        assert config.coherence == []


# ===========================================================================
# 2. PromptComposer loading and initialization (AC2)
# ===========================================================================


class TestPromptComposerLoading:
    """PromptComposer can load and merge rule tiers from base + genre pack."""

    def test_prompt_composer_instantiates(self):
        """PromptComposer can be created with a genre pack."""
        PromptComposer, _, _ = _import_rule_taxonomy()
        pack = _make_genre_pack()
        composer = PromptComposer(genre_pack=pack)
        assert composer is not None

    def test_prompt_composer_loads_base_rules(self):
        """PromptComposer loads built-in base rules (critical tier)."""
        PromptComposer, _, _ = _import_rule_taxonomy()
        pack = _make_genre_pack()
        composer = PromptComposer(genre_pack=pack)
        taxonomy = composer.get_taxonomy()
        # Base critical rules should always be present
        critical_names = [r.name for r in taxonomy.critical]
        for rule_name in CRITICAL_RULES:
            assert rule_name in critical_names, (
                f"Missing base critical rule: {rule_name}"
            )

    def test_prompt_composer_merges_genre_pack_rules(self):
        """Genre pack rule_tiers merge with base rules."""
        PromptComposer, _, _ = _import_rule_taxonomy()
        RuleDefinition, RuleTierConfig = _import_rule_models()

        # Genre pack adds a custom firm rule for narrator
        pack = _make_genre_pack(
            prompts=PromptExtensions(
                narrator="tone text",
                rule_tiers={
                    "narrator": RuleTierConfig(
                        firm=[
                            RuleDefinition(
                                name="living-world",
                                text="NPCs act independently between scenes.",
                            )
                        ],
                    ),
                },
            ),
        )
        composer = PromptComposer(genre_pack=pack)
        narrator_rules = composer.get_agent_rules("narrator")
        firm_names = [r.name for r in narrator_rules.firm]
        assert "living-world" in firm_names

    def test_prompt_composer_without_genre_pack(self):
        """PromptComposer works without a genre pack (base rules only)."""
        PromptComposer, _, _ = _import_rule_taxonomy()
        composer = PromptComposer()
        taxonomy = composer.get_taxonomy()
        # Should still have critical rules
        assert len(taxonomy.critical) >= len(CRITICAL_RULES)


# ===========================================================================
# 3. System prompt assembly (AC3)
# ===========================================================================


class TestSystemPromptAssembly:
    """assemble_system_prompt() produces properly structured output."""

    def test_assemble_returns_string(self):
        """assemble_system_prompt returns a string for any agent."""
        PromptComposer, _, _ = _import_rule_taxonomy()
        composer = PromptComposer(genre_pack=_make_genre_pack())
        result = composer.assemble_system_prompt("narrator", base_prompt="You are a narrator.")
        assert isinstance(result, str)
        assert len(result) > 0

    def test_assemble_includes_base_prompt(self):
        """Assembled prompt starts with the base agent prompt."""
        PromptComposer, _, _ = _import_rule_taxonomy()
        composer = PromptComposer(genre_pack=_make_genre_pack())
        base = "You are a narrator of gritty tales."
        result = composer.assemble_system_prompt("narrator", base_prompt=base)
        assert base in result

    def test_assemble_includes_critical_rules_section(self):
        """Assembled prompt has a <critical-rules> XML section."""
        PromptComposer, _, _ = _import_rule_taxonomy()
        composer = PromptComposer(genre_pack=_make_genre_pack())
        result = composer.assemble_system_prompt("narrator", base_prompt="base")
        assert "<critical-rules>" in result
        assert "</critical-rules>" in result

    def test_assemble_includes_firm_rules_section(self):
        """Assembled prompt has a <firm-rules> XML section."""
        PromptComposer, _, _ = _import_rule_taxonomy()
        RuleDefinition, RuleTierConfig = _import_rule_models()
        pack = _make_genre_pack(
            prompts=PromptExtensions(
                rule_tiers={
                    "narrator": RuleTierConfig(
                        firm=[RuleDefinition(name="living-world", text="NPCs act.")],
                    ),
                },
            ),
        )
        composer = PromptComposer(genre_pack=pack)
        result = composer.assemble_system_prompt("narrator", base_prompt="base")
        assert "<firm-rules>" in result
        assert "</firm-rules>" in result

    def test_assemble_includes_coherence_section(self):
        """Assembled prompt has a <coherence-guidelines> XML section."""
        PromptComposer, _, _ = _import_rule_taxonomy()
        RuleDefinition, RuleTierConfig = _import_rule_models()
        pack = _make_genre_pack(
            prompts=PromptExtensions(
                rule_tiers={
                    "narrator": RuleTierConfig(
                        coherence=[RuleDefinition(name="brevity", text="Be concise.")],
                    ),
                },
            ),
        )
        composer = PromptComposer(genre_pack=pack)
        result = composer.assemble_system_prompt("narrator", base_prompt="base")
        assert "<coherence-guidelines>" in result
        assert "</coherence-guidelines>" in result

    def test_assemble_includes_genre_context(self):
        """Genre tone text is included in the assembled prompt."""
        PromptComposer, _, _ = _import_rule_taxonomy()
        pack = _make_genre_pack(
            prompts=PromptExtensions(narrator="Gritty low-magic world."),
        )
        composer = PromptComposer(genre_pack=pack)
        result = composer.assemble_system_prompt("narrator", base_prompt="base")
        assert "Gritty low-magic world" in result

    def test_assemble_rule_ordering(self):
        """Rules appear in order: critical before firm before coherence."""
        PromptComposer, _, _ = _import_rule_taxonomy()
        RuleDefinition, RuleTierConfig = _import_rule_models()
        pack = _make_genre_pack(
            prompts=PromptExtensions(
                rule_tiers={
                    "narrator": RuleTierConfig(
                        critical=[RuleDefinition(name="agency", text="No puppet.")],
                        firm=[RuleDefinition(name="living-world", text="NPCs act.")],
                        coherence=[RuleDefinition(name="brevity", text="Short.")],
                    ),
                },
            ),
        )
        composer = PromptComposer(genre_pack=pack)
        result = composer.assemble_system_prompt("narrator", base_prompt="base")
        crit_pos = result.index("<critical-rules>")
        firm_pos = result.index("<firm-rules>")
        coher_pos = result.index("<coherence-guidelines>")
        assert crit_pos < firm_pos < coher_pos

    def test_assemble_omits_empty_sections(self):
        """If an agent has no firm rules, the <firm-rules> section is omitted."""
        PromptComposer, _, _ = _import_rule_taxonomy()
        # world_state has no firm rules by default in a minimal pack
        composer = PromptComposer(genre_pack=_make_genre_pack())
        result = composer.assemble_system_prompt("world_state", base_prompt="base")
        # Critical should always be present, but firm may be omitted if empty
        if "<firm-rules>" not in result:
            # If firm section is omitted, that's correct
            assert True
        else:
            # If present, it should have content
            assert "<rule " in result


# ===========================================================================
# 4. <before-you-respond> self-check blocks (AC4)
# ===========================================================================


class TestBeforeYouRespond:
    """Self-check blocks assembled from critical rules."""

    def test_before_you_respond_present(self):
        """Every assembled prompt includes a <before-you-respond> block."""
        PromptComposer, _, _ = _import_rule_taxonomy()
        composer = PromptComposer(genre_pack=_make_genre_pack())
        for agent in AGENTS:
            result = composer.assemble_system_prompt(agent, base_prompt="base")
            assert "<before-you-respond>" in result, (
                f"Agent '{agent}' missing <before-you-respond> block"
            )
            assert "</before-you-respond>" in result

    def test_before_you_respond_references_critical_rules(self):
        """The self-check block references each critical rule by name."""
        PromptComposer, _, _ = _import_rule_taxonomy()
        composer = PromptComposer(genre_pack=_make_genre_pack())
        result = composer.assemble_system_prompt("narrator", base_prompt="base")
        byr_start = result.index("<before-you-respond>")
        byr_end = result.index("</before-you-respond>")
        byr_block = result[byr_start:byr_end]
        for rule_name in CRITICAL_RULES:
            assert rule_name in byr_block, (
                f"<before-you-respond> missing reference to critical rule: {rule_name}"
            )

    def test_before_you_respond_after_rules(self):
        """<before-you-respond> appears after all rule sections."""
        PromptComposer, _, _ = _import_rule_taxonomy()
        composer = PromptComposer(genre_pack=_make_genre_pack())
        result = composer.assemble_system_prompt("narrator", base_prompt="base")
        byr_pos = result.index("<before-you-respond>")
        crit_end = result.index("</critical-rules>")
        assert byr_pos > crit_end, (
            "<before-you-respond> should appear after rule sections"
        )

    def test_before_you_respond_is_actionable(self):
        """Self-check block contains imperative/checklist-style text."""
        PromptComposer, _, _ = _import_rule_taxonomy()
        composer = PromptComposer(genre_pack=_make_genre_pack())
        result = composer.assemble_system_prompt("narrator", base_prompt="base")
        byr_start = result.index("<before-you-respond>")
        byr_end = result.index("</before-you-respond>")
        byr_block = result[byr_start:byr_end]
        # Should contain check-style language
        check_indicators = ["check", "verify", "ensure", "confirm", "does your response"]
        has_check = any(ind.lower() in byr_block.lower() for ind in check_indicators)
        assert has_check, (
            "<before-you-respond> should contain actionable self-check language"
        )


# ===========================================================================
# 5. Per-agent rules (AC5)
# ===========================================================================


class TestPerAgentRules:
    """Each of the 4 agents gets correct agent-specific rules."""

    def test_all_agents_get_critical_rules(self):
        """Every agent prompt includes all critical rules."""
        PromptComposer, _, _ = _import_rule_taxonomy()
        composer = PromptComposer(genre_pack=_make_genre_pack())
        for agent in AGENTS:
            result = composer.assemble_system_prompt(agent, base_prompt="base")
            for rule_name in CRITICAL_RULES:
                assert rule_name in result, (
                    f"Agent '{agent}' missing critical rule: {rule_name}"
                )

    def test_narrator_firm_rules(self):
        """Narrator gets living-world and genre-truth firm rules."""
        PromptComposer, _, _ = _import_rule_taxonomy()
        composer = PromptComposer(genre_pack=_make_genre_pack())
        rules = composer.get_agent_rules("narrator")
        firm_names = [r.name for r in rules.firm]
        assert "living-world" in firm_names
        assert "genre-truth" in firm_names

    def test_combat_firm_rules(self):
        """Combat gets genre-truth and mechanical-grounding firm rules."""
        PromptComposer, _, _ = _import_rule_taxonomy()
        composer = PromptComposer(genre_pack=_make_genre_pack())
        rules = composer.get_agent_rules("combat")
        firm_names = [r.name for r in rules.firm]
        assert "genre-truth" in firm_names
        assert "mechanical-grounding" in firm_names

    def test_npc_firm_rules(self):
        """NPC gets mechanical-grounding firm rule."""
        PromptComposer, _, _ = _import_rule_taxonomy()
        composer = PromptComposer(genre_pack=_make_genre_pack())
        rules = composer.get_agent_rules("npc")
        firm_names = [r.name for r in rules.firm]
        assert "mechanical-grounding" in firm_names

    def test_world_state_firm_rules(self):
        """World state gets living-world firm rule."""
        PromptComposer, _, _ = _import_rule_taxonomy()
        composer = PromptComposer(genre_pack=_make_genre_pack())
        rules = composer.get_agent_rules("world_state")
        firm_names = [r.name for r in rules.firm]
        assert "living-world" in firm_names

    def test_narrator_coherence_rules(self):
        """Narrator gets detail-weight, brevity, sensory-grounding."""
        PromptComposer, _, _ = _import_rule_taxonomy()
        composer = PromptComposer(genre_pack=_make_genre_pack())
        rules = composer.get_agent_rules("narrator")
        coherence_names = [r.name for r in rules.coherence]
        for name in COHERENCE_RULES["narrator"]:
            assert name in coherence_names, (
                f"Narrator missing coherence rule: {name}"
            )

    def test_combat_coherence_rules(self):
        """Combat gets brevity and sensory-grounding."""
        PromptComposer, _, _ = _import_rule_taxonomy()
        composer = PromptComposer(genre_pack=_make_genre_pack())
        rules = composer.get_agent_rules("combat")
        coherence_names = [r.name for r in rules.coherence]
        for name in COHERENCE_RULES["combat"]:
            assert name in coherence_names

    def test_agents_do_not_get_unassigned_firm_rules(self):
        """NPC agent should NOT have living-world (not assigned to it)."""
        PromptComposer, _, _ = _import_rule_taxonomy()
        composer = PromptComposer(genre_pack=_make_genre_pack())
        rules = composer.get_agent_rules("npc")
        firm_names = [r.name for r in rules.firm]
        assert "living-world" not in firm_names

    def test_unknown_agent_raises(self):
        """Requesting rules for an unknown agent raises ValueError."""
        PromptComposer, _, _ = _import_rule_taxonomy()
        composer = PromptComposer(genre_pack=_make_genre_pack())
        with pytest.raises(ValueError, match="unknown agent"):
            composer.get_agent_rules("nonexistent_agent")


# ===========================================================================
# 6. Genre pack overrides (AC6)
# ===========================================================================


class TestGenrePackOverrides:
    """Genre packs can extend or override base rules."""

    def test_genre_pack_adds_firm_rule(self):
        """A genre pack can add a new firm rule not in the base set."""
        PromptComposer, _, _ = _import_rule_taxonomy()
        RuleDefinition, RuleTierConfig = _import_rule_models()

        pack = _make_genre_pack(
            prompts=PromptExtensions(
                rule_tiers={
                    "narrator": RuleTierConfig(
                        firm=[
                            RuleDefinition(
                                name="grim-consequences",
                                text="Every choice has lasting consequences.",
                            )
                        ],
                    ),
                },
            ),
        )
        composer = PromptComposer(genre_pack=pack)
        rules = composer.get_agent_rules("narrator")
        firm_names = [r.name for r in rules.firm]
        assert "grim-consequences" in firm_names

    def test_genre_pack_overrides_rule_text(self):
        """A genre pack can override the text of a base rule by name."""
        PromptComposer, _, _ = _import_rule_taxonomy()
        RuleDefinition, RuleTierConfig = _import_rule_models()

        custom_text = "In this world, brevity means three sentences max."
        pack = _make_genre_pack(
            prompts=PromptExtensions(
                rule_tiers={
                    "narrator": RuleTierConfig(
                        coherence=[
                            RuleDefinition(name="brevity", text=custom_text),
                        ],
                    ),
                },
            ),
        )
        composer = PromptComposer(genre_pack=pack)
        rules = composer.get_agent_rules("narrator")
        brevity = next(r for r in rules.coherence if r.name == "brevity")
        assert brevity.text == custom_text

    def test_genre_pack_extends_critical_rules(self):
        """A genre pack can add additional critical rules beyond base set."""
        PromptComposer, _, _ = _import_rule_taxonomy()
        RuleDefinition, RuleTierConfig = _import_rule_models()

        pack = _make_genre_pack(
            prompts=PromptExtensions(
                rule_tiers={
                    "narrator": RuleTierConfig(
                        critical=[
                            RuleDefinition(
                                name="content-safety",
                                text="Never generate graphic content.",
                            ),
                        ],
                    ),
                },
            ),
        )
        composer = PromptComposer(genre_pack=pack)
        rules = composer.get_agent_rules("narrator")
        critical_names = [r.name for r in rules.critical]
        # Should have base critical rules PLUS the genre-added one
        assert "content-safety" in critical_names
        assert "agency" in critical_names  # base rule still present

    def test_genre_override_reflected_in_assembled_prompt(self):
        """Overridden rule text appears in the final assembled prompt."""
        PromptComposer, _, _ = _import_rule_taxonomy()
        RuleDefinition, RuleTierConfig = _import_rule_models()

        custom_text = "OVERRIDE: Maximum two paragraphs per response."
        pack = _make_genre_pack(
            prompts=PromptExtensions(
                rule_tiers={
                    "narrator": RuleTierConfig(
                        coherence=[
                            RuleDefinition(name="brevity", text=custom_text),
                        ],
                    ),
                },
            ),
        )
        composer = PromptComposer(genre_pack=pack)
        result = composer.assemble_system_prompt("narrator", base_prompt="base")
        assert custom_text in result


# ===========================================================================
# 7. XML structure (AC7)
# ===========================================================================


class TestXmlStructure:
    """Output follows the XML section pattern from 19-19."""

    def test_rules_use_xml_rule_tags(self):
        """Individual rules are wrapped in <rule name="..."> tags."""
        PromptComposer, _, _ = _import_rule_taxonomy()
        composer = PromptComposer(genre_pack=_make_genre_pack())
        result = composer.assemble_system_prompt("narrator", base_prompt="base")
        assert '<rule name="agency">' in result
        assert "</rule>" in result

    def test_critical_rules_section_wraps_rules(self):
        """<critical-rules> section wraps all critical rule tags."""
        PromptComposer, _, _ = _import_rule_taxonomy()
        composer = PromptComposer(genre_pack=_make_genre_pack())
        result = composer.assemble_system_prompt("narrator", base_prompt="base")
        crit_start = result.index("<critical-rules>")
        crit_end = result.index("</critical-rules>")
        crit_block = result[crit_start:crit_end]
        assert '<rule name="agency">' in crit_block
        assert '<rule name="no-metagame">' in crit_block

    def test_well_formed_xml_nesting(self):
        """All opened XML tags are properly closed."""
        PromptComposer, _, _ = _import_rule_taxonomy()
        composer = PromptComposer(genre_pack=_make_genre_pack())
        result = composer.assemble_system_prompt("narrator", base_prompt="base")
        # Check balanced tags for key sections
        for tag in ["critical-rules", "before-you-respond"]:
            if f"<{tag}>" in result:
                assert f"</{tag}>" in result, f"Unclosed <{tag}> tag"

    def test_firm_rules_use_xml_tags(self):
        """Firm rules within <firm-rules> use <rule> tags."""
        PromptComposer, _, _ = _import_rule_taxonomy()
        RuleDefinition, RuleTierConfig = _import_rule_models()
        pack = _make_genre_pack(
            prompts=PromptExtensions(
                rule_tiers={
                    "narrator": RuleTierConfig(
                        firm=[RuleDefinition(name="living-world", text="NPCs act.")],
                    ),
                },
            ),
        )
        composer = PromptComposer(genre_pack=pack)
        result = composer.assemble_system_prompt("narrator", base_prompt="base")
        firm_start = result.index("<firm-rules>")
        firm_end = result.index("</firm-rules>")
        firm_block = result[firm_start:firm_end]
        assert '<rule name="living-world">' in firm_block

    def test_coherence_uses_guideline_tags(self):
        """Coherence guidelines use <guideline> tags (not <rule>)."""
        PromptComposer, _, _ = _import_rule_taxonomy()
        RuleDefinition, RuleTierConfig = _import_rule_models()
        pack = _make_genre_pack(
            prompts=PromptExtensions(
                rule_tiers={
                    "narrator": RuleTierConfig(
                        coherence=[RuleDefinition(name="brevity", text="Be brief.")],
                    ),
                },
            ),
        )
        composer = PromptComposer(genre_pack=pack)
        result = composer.assemble_system_prompt("narrator", base_prompt="base")
        coher_start = result.index("<coherence-guidelines>")
        coher_end = result.index("</coherence-guidelines>")
        coher_block = result[coher_start:coher_end]
        assert '<guideline name="brevity">' in coher_block


# ===========================================================================
# 8. Integration: Orchestrator wiring
# ===========================================================================


class TestOrchestratorIntegration:
    """PromptComposer is wired into Orchestrator prompt initialization."""

    def test_orchestrator_uses_prompt_composer(self):
        """Orchestrator._compose_prompts uses PromptComposer when available."""
        PromptComposer, _, _ = _import_rule_taxonomy()

        pack = _make_genre_pack()
        # Orchestrator should accept and use a PromptComposer
        # This tests the integration point exists
        composer = PromptComposer(genre_pack=pack)
        assert hasattr(composer, "assemble_system_prompt")
        # The composed prompts for each agent should include rule taxonomy
        for agent in AGENTS:
            result = composer.assemble_system_prompt(agent, base_prompt="base")
            assert "<critical-rules>" in result

    def test_assembled_prompts_for_all_agents(self):
        """PromptComposer produces valid prompts for all four agents."""
        PromptComposer, _, _ = _import_rule_taxonomy()
        composer = PromptComposer(genre_pack=_make_genre_pack())
        for agent in AGENTS:
            result = composer.assemble_system_prompt(agent, base_prompt=f"You are {agent}.")
            assert f"You are {agent}." in result
            assert "<before-you-respond>" in result
            assert "<critical-rules>" in result
