"""PromptComposer — three-tier rule taxonomy for agent system prompts.

Assembles structured system prompts with critical/firm/coherence rule tiers
and <before-you-respond> self-check blocks. Supports genre pack overrides.

Also defines PromptSection, SectionCategory, SectionZone, and
GamePromptComposer for attention-aware prompt assembly (Epic 27).
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from enum import Enum

from sidequest.genre.models import GenrePack, RuleDefinition, RuleTierConfig


# ---------------------------------------------------------------------------
# Base rule definitions (built-in defaults)
# ---------------------------------------------------------------------------

_BASE_CRITICAL = [
    RuleDefinition(
        name="agency",
        text="NEVER write the player character acting, speaking, thinking, or feeling. The player controls their character.",
    ),
    RuleDefinition(
        name="output-format",
        text="Follow the expected response structure. Do not include system metadata, debug info, or out-of-character commentary.",
    ),
    RuleDefinition(
        name="no-metagame",
        text="Never reference the system, game mechanics, dice rolls, or testing state to the player.",
    ),
    RuleDefinition(
        name="end-at-decision",
        text="End your response at the decision point. Do not narrate what the player does next. Your last sentence should leave space for their next move.",
    ),
    RuleDefinition(
        name="no-invented-history",
        text="Do not invent character history, memories, backstory, feelings, or personality traits the player did not explicitly establish during character creation or narrative play.",
    ),
]

_BASE_FIRM: dict[str, list[RuleDefinition]] = {
    "narrator": [
        RuleDefinition(name="living-world", text="NPCs act independently between scenes; the world moves even when the player is absent."),
        RuleDefinition(name="genre-truth", text="Match consequences and tone to the genre. Low-fantasy means real danger and grounded outcomes."),
        RuleDefinition(name="hook-injection", text="End each response with a compelling choice or unresolved tension that hooks the player into the next scene. Plant adventure hooks through environmental details, NPC behavior, or emerging threats."),
        RuleDefinition(name="forward-momentum", text="NPCs take initiative and the world acts on its own. Don't wait for the player to drive every interaction — introduce complications, NPC agendas, and momentum that pull the story forward."),
    ],
    "combat": [
        RuleDefinition(name="genre-truth", text="Match consequences and tone to the genre. Low-fantasy means real danger and grounded outcomes."),
        RuleDefinition(name="mechanical-grounding", text="All mechanical references (stats, items, abilities) must be valid and consistent with game state."),
    ],
    "npc": [
        RuleDefinition(name="mechanical-grounding", text="All mechanical references (stats, items, abilities) must be valid and consistent with game state."),
    ],
    "world_state": [
        RuleDefinition(name="living-world", text="NPCs act independently between scenes; the world moves even when the player is absent."),
    ],
}

_BASE_COHERENCE: dict[str, list[RuleDefinition]] = {
    "narrator": [
        RuleDefinition(name="detail-weight", text="Match description depth to narrative significance. Important moments get rich detail; routine actions stay brief."),
        RuleDefinition(name="brevity", text="Keep responses concise unless drama demands otherwise."),
        RuleDefinition(name="sensory-grounding", text="Ground descriptions in sensory detail — sight, sound, smell, touch, taste."),
    ],
    "combat": [
        RuleDefinition(name="brevity", text="Keep responses concise unless drama demands otherwise."),
        RuleDefinition(name="sensory-grounding", text="Ground descriptions in sensory detail — sight, sound, smell, touch, taste."),
    ],
    "npc": [
        RuleDefinition(name="detail-weight", text="Match description depth to narrative significance. Important moments get rich detail; routine actions stay brief."),
        RuleDefinition(name="brevity", text="Keep responses concise unless drama demands otherwise."),
    ],
    "world_state": [
        RuleDefinition(name="brevity", text="Keep responses concise unless drama demands otherwise."),
    ],
}

_VALID_AGENTS = {"narrator", "combat", "npc", "world_state"}


# ---------------------------------------------------------------------------
# Public types
# ---------------------------------------------------------------------------

class RuleTier:
    """Enum-like constants for the three rule tiers."""
    CRITICAL = "critical"
    FIRM = "firm"
    COHERENCE = "coherence"


@dataclass
class RuleTaxonomy:
    """The full set of base rules across all tiers."""
    critical: list[RuleDefinition] = field(default_factory=list)
    firm: dict[str, list[RuleDefinition]] = field(default_factory=dict)
    coherence: dict[str, list[RuleDefinition]] = field(default_factory=dict)


# ---------------------------------------------------------------------------
# PromptComposer
# ---------------------------------------------------------------------------

class PromptComposer:
    """Assembles agent system prompts with three-tier rule taxonomy."""

    def __init__(self, genre_pack: GenrePack | None = None) -> None:
        self._genre_pack = genre_pack
        self._taxonomy = self._build_taxonomy()

    def _build_taxonomy(self) -> RuleTaxonomy:
        """Build merged taxonomy from base rules + genre pack overrides."""
        # Start with copies of base rules
        critical = list(_BASE_CRITICAL)
        firm = {agent: list(rules) for agent, rules in _BASE_FIRM.items()}
        coherence = {agent: list(rules) for agent, rules in _BASE_COHERENCE.items()}

        # Merge genre pack rule_tiers
        if self._genre_pack is not None:
            pack_tiers = self._genre_pack.prompts.rule_tiers
            for agent_name, tier_config in pack_tiers.items():
                # Merge critical (applied per-agent but stored globally)
                for rule in tier_config.critical:
                    self._merge_rule(critical, rule)

                # Merge firm
                if agent_name not in firm:
                    firm[agent_name] = []
                for rule in tier_config.firm:
                    self._merge_rule(firm[agent_name], rule)

                # Merge coherence
                if agent_name not in coherence:
                    coherence[agent_name] = []
                for rule in tier_config.coherence:
                    self._merge_rule(coherence[agent_name], rule)

        return RuleTaxonomy(critical=critical, firm=firm, coherence=coherence)

    @staticmethod
    def _merge_rule(target: list[RuleDefinition], rule: RuleDefinition) -> None:
        """Merge a rule into a list: override by name, or append if new."""
        for i, existing in enumerate(target):
            if existing.name == rule.name:
                target[i] = rule
                return
        target.append(rule)

    def get_taxonomy(self) -> RuleTaxonomy:
        """Return the full merged rule taxonomy."""
        return self._taxonomy

    def get_agent_rules(self, agent_name: str) -> RuleTierConfig:
        """Return the merged RuleTierConfig for a specific agent."""
        if agent_name not in _VALID_AGENTS:
            raise ValueError(f"unknown agent: {agent_name}")
        return RuleTierConfig(
            critical=list(self._taxonomy.critical),
            firm=list(self._taxonomy.firm.get(agent_name, [])),
            coherence=list(self._taxonomy.coherence.get(agent_name, [])),
        )

    def assemble_system_prompt(
        self,
        agent_name: str,
        base_prompt: str,
        genre_context: str | None = None,
    ) -> str:
        """Assemble a full system prompt with rule taxonomy sections."""
        if agent_name not in _VALID_AGENTS:
            raise ValueError(f"unknown agent: {agent_name}")

        rules = self.get_agent_rules(agent_name)
        parts: list[str] = [base_prompt]

        # Genre context (tone text from PromptExtensions)
        if genre_context:
            parts.append(f"\n\n[GENRE CONTEXT]\n{genre_context}")
        elif self._genre_pack is not None:
            tone = getattr(self._genre_pack.prompts, agent_name, "")
            if tone and tone.strip():
                parts.append(f"\n\n[GENRE CONTEXT]\n{tone}")

        # Critical rules (always present)
        parts.append(self._format_section("critical-rules", rules.critical, "rule"))

        # Firm rules (omit if empty)
        if rules.firm:
            parts.append(self._format_section("firm-rules", rules.firm, "rule"))

        # Coherence guidelines (omit if empty)
        if rules.coherence:
            parts.append(self._format_section("coherence-guidelines", rules.coherence, "guideline"))

        # <before-you-respond> self-check block
        parts.append(self._format_before_you_respond(rules.critical))

        return "\n".join(parts)

    @staticmethod
    def _format_section(
        section_tag: str,
        rules: list[RuleDefinition],
        item_tag: str,
    ) -> str:
        """Format a list of rules into an XML section."""
        lines = [f"\n<{section_tag}>"]
        for rule in rules:
            lines.append(f'<{item_tag} name="{rule.name}">')
            lines.append(rule.text)
            lines.append(f"</{item_tag}>")
        lines.append(f"</{section_tag}>")
        return "\n".join(lines)

    @staticmethod
    def _format_before_you_respond(critical_rules: list[RuleDefinition]) -> str:
        """Build the <before-you-respond> self-check block with THE TEST and WRONG/RIGHT examples."""
        lines = [
            "\n<before-you-respond>",
            "THE TEST: If your response includes the player character DOING, SPEAKING, THINKING,",
            "or FEELING something they did not explicitly ask to do, it's WRONG. Cut it.",
            "",
            'WRONG: "You draw your sword and charge."',
            'RIGHT: "The merchant\'s hand drifts toward a dagger. You need to act."',
            "",
            'WRONG: "You remember your childhood on the farm and feel a wave of nostalgia."',
            'RIGHT: "The smell of hay and soil fills the air. It reminds you of somewhere."',
            "",
            'WRONG: "You\'re afraid of the dark and hesitate."',
            'RIGHT: "The darkness presses in. What do you do?"',
            "",
            "Remember: Your job is to describe what the player PERCEIVES and what approaches them.",
            "Their job is to CHOOSE and ACT. Stop before their next move.",
            "",
            "Verify each critical rule before responding:",
        ]
        for rule in critical_rules:
            lines.append(f"- Check {rule.name}: does your response comply?")
        lines.append("</before-you-respond>")
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# Section enums and dataclass (Epic 27 — Game Prompt Composer)
# ---------------------------------------------------------------------------


class SectionCategory(Enum):
    """Closed set of prompt section categories."""

    IDENTITY = "identity"
    GUARDRAIL = "guardrail"
    SOUL = "soul"
    GENRE = "genre"
    STATE = "state"
    ACTION = "action"
    FORMAT = "format"


class SectionZone(Enum):
    """Attention zones ordered from primacy to recency."""

    PRIMACY = "primacy"
    EARLY = "early"
    VALLEY = "valley"
    LATE = "late"
    RECENCY = "recency"


_ZONE_ORDER = {zone: i for i, zone in enumerate(SectionZone)}


@dataclass(frozen=True)
class PromptSection:
    """A named, categorized, zone-labeled unit of prompt content."""

    name: str
    category: SectionCategory
    zone: SectionZone
    content: str
    source: str | None = None
    tokens: int = field(init=False)  # word count; rough proxy for token count

    def __post_init__(self) -> None:
        if not isinstance(self.category, SectionCategory):
            raise ValueError(
                f"Invalid category: {self.category!r}. "
                f"Must be a SectionCategory enum member."
            )
        if not isinstance(self.zone, SectionZone):
            raise ValueError(
                f"Invalid zone: {self.zone!r}. "
                f"Must be a SectionZone enum member."
            )
        object.__setattr__(self, "tokens", len(self.content.split()) if self.content else 0)


# ---------------------------------------------------------------------------
# GamePromptComposer — section registry (Epic 27)
# ---------------------------------------------------------------------------


class GamePromptComposer:
    """Prompt composer with per-agent section registries."""

    def __init__(self, genre_pack: GenrePack | None = None) -> None:
        self._genre_pack = genre_pack
        self._sections: dict[str, list[PromptSection]] = defaultdict(list)

    def register_section(self, agent_name: str, section: PromptSection) -> None:
        """Register a section for an agent, maintaining zone order."""
        bucket = self._sections[agent_name]
        # Insert in zone-order position while preserving registration order within zone
        target_order = _ZONE_ORDER[section.zone]
        # Find insertion point: after last section with same or earlier zone
        insert_at = len(bucket)
        for i, existing in enumerate(bucket):
            if _ZONE_ORDER[existing.zone] > target_order:
                insert_at = i
                break
        bucket.insert(insert_at, section)

    def registry(self, agent_name: str) -> list[PromptSection]:
        """Return the ordered section list for an agent."""
        return list(self._sections.get(agent_name, []))

    def get_sections(
        self,
        agent_name: str,
        *,
        category: SectionCategory | None = None,
        zone: SectionZone | None = None,
    ) -> list[PromptSection]:
        """Return sections filtered by optional category and/or zone."""
        result = list(self._sections.get(agent_name, []))
        if category is not None:
            result = [s for s in result if s.category == category]
        if zone is not None:
            result = [s for s in result if s.zone == zone]
        return result

    def get_manifest(self) -> dict[str, list[PromptSection]]:
        """Return all registries as a dict of agent_name -> ordered sections."""
        return {agent: list(sections) for agent, sections in self._sections.items()}

    def clear_registry(self, agent_name: str) -> None:
        """Remove all sections for an agent."""
        self._sections.pop(agent_name, None)
