"""PromptComposer — three-tier rule taxonomy for agent system prompts.

Assembles structured system prompts with critical/firm/coherence rule tiers
and <before-you-respond> self-check blocks. Supports genre pack overrides.

Also defines PromptSection, SectionCategory, SectionZone, and
GamePromptComposer for attention-aware prompt assembly (Epic 27).
"""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import TYPE_CHECKING

from sidequest.game.transition import SceneContext, TransitionType, compute_transition_type
from sidequest.genre.models import GenrePack, RuleDefinition, RuleTierConfig
from sidequest.lore.retriever import LoreRetriever

if TYPE_CHECKING:
    from sidequest.game.state import GameState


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
        RuleDefinition(name="genre-truth", text="Match consequences and tone to the active genre pack. Respect the genre's lethality, magic level, and narrative weight."),
        RuleDefinition(name="hook-injection", text="End each response with a compelling choice or unresolved tension that hooks the player into the next scene. Plant adventure hooks through environmental details, NPC behavior, or emerging threats."),
        RuleDefinition(name="forward-momentum", text="NPCs take initiative and the world acts on its own. Don't wait for the player to drive every interaction — introduce complications, NPC agendas, and momentum that pull the story forward."),
    ],
    "combat": [
        RuleDefinition(name="genre-truth", text="Match consequences and tone to the active genre pack. Respect the genre's lethality, magic level, and narrative weight."),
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

_VALID_AGENTS = {"narrator", "combat", "npc", "world_state", "chase"}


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
# Helpers for GamePromptComposer content extraction (Epic 27)
# ---------------------------------------------------------------------------


_AGENT_PROMPT_CACHE: dict[str, str] = {}


def _load_agent_prompts() -> dict[str, str]:
    """Lazy-load agent system prompt constants to avoid circular imports."""
    if not _AGENT_PROMPT_CACHE:
        from sidequest.agents.chase import CHASE_SYSTEM_PROMPT
        from sidequest.agents.combat import COMBAT_SYSTEM_PROMPT
        from sidequest.agents.narrator import NARRATOR_SYSTEM_PROMPT
        from sidequest.agents.npc import NPC_SYSTEM_PROMPT
        from sidequest.agents.world_state import WORLD_STATE_SYSTEM_PROMPT

        _AGENT_PROMPT_CACHE.update({
            "narrator": NARRATOR_SYSTEM_PROMPT,
            "combat": COMBAT_SYSTEM_PROMPT,
            "chase": CHASE_SYSTEM_PROMPT,
            "npc": NPC_SYSTEM_PROMPT,
            "world_state": WORLD_STATE_SYSTEM_PROMPT,
        })
    return _AGENT_PROMPT_CACHE


def _extract_block(text: str, marker: str) -> str:
    """Extract text from *marker* to the next blank line."""
    idx = text.find(marker)
    if idx < 0:
        return ""
    rest = text[idx:]
    m = re.search(r"\n\n", rest)
    if m:
        return rest[: m.start()].strip()
    return rest.strip()


_OUTPUT_FORMATS: dict[str, str] = {
    "narrator": (
        "Respond ONLY with the narrative description. "
        "No meta-commentary, no dice rolls, no mechanical talk. Pure story."
    ),
    "combat": (
        "Respond with narrative combat description "
        "that includes dice rolls and outcomes."
    ),
    "npc": (
        "Respond in character as the NPC, "
        "with brief stage directions in italics."
    ),
    "world_state": (
        "Respond ONLY with the JSON object. "
        "No prose, no markdown fences, no explanation."
    ),
}


# ---------------------------------------------------------------------------
# GamePromptComposer — section registry (Epic 27)
# ---------------------------------------------------------------------------


class GamePromptComposer:
    """Prompt composer with per-agent section registries."""

    def __init__(
        self,
        genre_pack: GenrePack | None = None,
        soul_path: Path | None = None,
        lore_config: dict[str, bool] | None = None,
        resolved_config: object | None = None,
        lore_retriever: LoreRetriever | None = None,
    ) -> None:
        self._genre_pack = genre_pack
        self._sections: dict[str, list[PromptSection]] = defaultdict(list)
        self._prompt_composer = PromptComposer(genre_pack)
        self._soul_path = soul_path
        self._lore_config = lore_config
        self._resolved_config = resolved_config
        if lore_retriever is not None:
            self._lore_retriever = lore_retriever
        elif genre_pack is not None:
            from sidequest.lore.static_retriever import StaticLoreRetriever
            self._lore_retriever = StaticLoreRetriever(genre_pack.lore)
        else:
            self._lore_retriever = None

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

    # ------------------------------------------------------------------
    # compose_system_prompt and stubs (Epic 27-2)
    # ------------------------------------------------------------------

    def compose_system_prompt(
        self,
        agent_name: str,
        game_state: GameState,
        active_character_index: int = 0,
        scene_context: SceneContext | None = None,
        scene_weight: float | None = None,
        player_input: str = "",
    ) -> str:
        """Assemble a full system prompt from named sections in attention-optimal zone order.

        Side-effect: populates ``_sections[agent_name]`` for manifest/heatmap.
        """
        if agent_name not in _VALID_AGENTS:
            raise ValueError(f"unknown agent: {agent_name}")

        self.clear_registry(agent_name)

        sections = self._assemble_sections(
            agent_name, game_state, active_character_index,
            scene_context=scene_context, scene_weight=scene_weight,
            player_input=player_input,
        )
        parts: list[str] = []
        for section in sections:
            self.register_section(agent_name, section)
            parts.append(
                f'<section name="{section.name}" category="{section.category.value}">'
                f"{section.content}"
                f"</section>"
            )
        return "\n\n".join(parts)

    def manifest(self, agent_name: str) -> list[PromptSection]:
        """Return the section registry for *agent_name* (populated by compose_system_prompt)."""
        return self.registry(agent_name)

    def heatmap(self, agent_name: str) -> str:  # noqa: ARG002
        """Placeholder — real implementation in story 27-7."""
        return ""

    def compose_turn_message(self) -> str:
        """Placeholder — real implementation in story 27-6."""
        return ""

    def register_narrator_topology(self, game_state: GameState) -> PromptSection | None:
        """Register a topology section for narrator from format_topology_context().

        Returns the PromptSection if topology data exists, None otherwise.
        """
        content = self._get_topology("narrator", game_state)
        if not content:
            return None
        section = PromptSection(
            name="topology", category=SectionCategory.STATE,
            zone=SectionZone.VALLEY, content=content,
            source="narrator_topology",
        )
        self.register_section("narrator", section)
        return section

    # ------------------------------------------------------------------
    # Private section builders
    # ------------------------------------------------------------------

    def _assemble_sections(
        self,
        agent_name: str,
        game_state: GameState,
        active_character_index: int = 0,
        *,
        scene_context: SceneContext | None = None,
        scene_weight: float | None = None,
        player_input: str = "",
    ) -> list[PromptSection]:
        """Build the full ordered list of PromptSections for *agent_name*."""
        s: list[PromptSection] = []
        prompts = _load_agent_prompts()

        # ---- PRIMACY ----
        s.append(PromptSection(
            name="system_preamble", category=SectionCategory.IDENTITY,
            zone=SectionZone.PRIMACY, content=prompts[agent_name],
            source="agent_module",
        ))
        s.append(PromptSection(
            name="agency_rules", category=SectionCategory.GUARDRAIL,
            zone=SectionZone.PRIMACY, content=self._fmt_agency_rules(),
            source="base_critical",
        ))
        s.append(PromptSection(
            name="role_definition", category=SectionCategory.IDENTITY,
            zone=SectionZone.PRIMACY,
            content=_extract_block(prompts[agent_name], "Your role:"),
            source="agent_module",
        ))

        # ---- EARLY ----
        s.append(PromptSection(
            name="soul_principles", category=SectionCategory.SOUL,
            zone=SectionZone.EARLY, content=self._get_soul_content(),
            source="soul_md",
        ))
        s.append(PromptSection(
            name="genre_tone", category=SectionCategory.GENRE,
            zone=SectionZone.EARLY, content=self._get_genre_tone(agent_name),
            source="genre_pack",
        ))
        s.append(PromptSection(
            name="genre_rules", category=SectionCategory.GENRE,
            zone=SectionZone.EARLY, content=self._fmt_genre_rules(agent_name),
            source="genre_pack",
        ))
        custom_rules_content = self._fmt_custom_rules()
        if custom_rules_content:
            s.append(PromptSection(
                name="custom_rules", category=SectionCategory.GENRE,
                zone=SectionZone.EARLY, content=custom_rules_content,
                source="genre_pack",
            ))
        banned_spells_content = self._fmt_banned_spells()
        if banned_spells_content and agent_name in ("narrator", "combat"):
            s.append(PromptSection(
                name="banned_spells", category=SectionCategory.GENRE,
                zone=SectionZone.EARLY, content=banned_spells_content,
                source="genre_pack",
            ))
        encounter_tension_content = self._fmt_encounter_base_tension()
        if encounter_tension_content and agent_name in ("narrator", "combat"):
            s.append(PromptSection(
                name="encounter_base_tension",
                category=SectionCategory.GENRE,
                zone=SectionZone.EARLY,
                content=encounter_tension_content,
                source="genre_pack",
            ))
        if agent_name == "narrator":
            s.append(PromptSection(
                name="narrative_guidelines", category=SectionCategory.GENRE,
                zone=SectionZone.EARLY,
                content=_extract_block(
                    prompts[agent_name], "Narrative-first guidelines:",
                ),
                source="agent_module",
            ))

        # ---- VALLEY (background reference — low attention) ----
        lore_enabled = self._lore_enabled(agent_name)
        lore_content = ""
        if lore_enabled and self._lore_retriever is not None:
            import inspect
            result = self._lore_retriever.retrieve(
                player_input=player_input,
                game_state=game_state,
                agent_name=agent_name,
            )
            # Async retrievers (EmbeddingLoreRetriever) return coroutines;
            # lore retrieval for those is handled by prompt_builder in async context.
            # Only use sync retrievers (StaticLoreRetriever) here.
            if inspect.isawaitable(result):
                result.close()  # prevent "coroutine never awaited" warning
                fragments = []
            else:
                fragments = result
            if fragments:
                parts_lore: list[str] = []
                if self._genre_pack is not None and self._genre_pack.lore.world_name:
                    parts_lore.append(f"World: {self._genre_pack.lore.world_name}")
                parts_lore.extend(f.content for f in fragments)
                lore_content = "\n".join(parts_lore)
        s.append(PromptSection(
            name="lore", category=SectionCategory.GENRE,
            zone=SectionZone.VALLEY,
            content=lore_content,
            source="genre_pack",
        ))
        s.append(PromptSection(
            name="geography", category=SectionCategory.GENRE,
            zone=SectionZone.VALLEY,
            content=self._get_geography() if lore_enabled else "",
            source="genre_pack",
        ))
        if agent_name == "npc" and lore_enabled:
            s.append(PromptSection(
                name="factions", category=SectionCategory.GENRE,
                zone=SectionZone.VALLEY, content=self._get_factions(),
                source="genre_pack",
            ))
        s.append(PromptSection(
            name="active_tropes", category=SectionCategory.STATE,
            zone=SectionZone.VALLEY, content=self._fmt_tropes(game_state),
            source="game_state",
        ))
        topology_content = self._get_topology(agent_name, game_state)
        if topology_content:
            s.append(PromptSection(
                name="topology", category=SectionCategory.STATE,
                zone=SectionZone.VALLEY, content=topology_content,
                source="narrator_topology",
            ))
        # Other characters stay in valley — background party context
        s.append(PromptSection(
            name="other_characters", category=SectionCategory.STATE,
            zone=SectionZone.VALLEY,
            content=self._fmt_other_characters(game_state, active_character_index),
            source="game_state",
        ))

        # ---- LATE (critical per-turn state — high attention) ----
        npc_content = self._fmt_npcs(game_state)
        if npc_content and agent_name == "narrator":
            s.append(PromptSection(
                name="npcs_present", category=SectionCategory.STATE,
                zone=SectionZone.LATE, content=npc_content,
                source="game_state",
            ))
        s.append(PromptSection(
            name="game_state", category=SectionCategory.STATE,
            zone=SectionZone.LATE, content=self._fmt_game_state(game_state),
            source="game_state",
        ))
        s.append(PromptSection(
            name="active_character", category=SectionCategory.STATE,
            zone=SectionZone.LATE,
            content=self._fmt_active_character(game_state, active_character_index),
            source="game_state",
        ))

        # Scene pacing — narrator only, based on scene weight (18-6)
        is_fast_travel = scene_weight is not None and scene_weight < 0.2
        if agent_name == "narrator" and scene_weight is not None:
            if scene_weight < 0.2:
                s.append(PromptSection(
                    name="scene_pacing", category=SectionCategory.STATE,
                    zone=SectionZone.LATE,
                    content=(
                        "[SCENE PACING: fast_travel]\n"
                        "This is routine travel. Deliver a single-sentence arrival "
                        "establishing location and atmosphere. No dialogue, no description, "
                        "no events. Move on."
                    ),
                    source="scene_weight",
                ))
            elif scene_weight <= 0.5:
                s.append(PromptSection(
                    name="scene_pacing", category=SectionCategory.STATE,
                    zone=SectionZone.LATE,
                    content=(
                        "[SCENE PACING: brief]\n"
                        "Brief scene. One complication, one decision, then move on. "
                        "Keep it tight."
                    ),
                    source="scene_weight",
                ))
            # weight > 0.5 → no pacing section (full narration is the default)

        # Transition hint — narrator only, omitted when type is none
        # Suppressed during fast travel (scene weight < 0.2)
        if agent_name == "narrator" and scene_context is not None and not is_fast_travel:
            transition_type = compute_transition_type(scene_context)
            if transition_type != TransitionType.NONE:
                genre_hint = ""
                if self._genre_pack is not None:
                    hints = getattr(self._genre_pack.prompts, "transition_hints", None) or {}
                    genre_hint = hints.get(transition_type.value, "")
                content = f"[TRANSITION: {transition_type.value}]"
                if scene_context.last_scene_summary:
                    content = f"{content}\nThe previous scene: {scene_context.last_scene_summary}"
                if genre_hint:
                    content = f"{content}\n{genre_hint}"
                s.append(PromptSection(
                    name="transition_hint", category=SectionCategory.STATE,
                    zone=SectionZone.LATE, content=content,
                    source="transition",
                ))

        s.append(PromptSection(
            name="output_format", category=SectionCategory.FORMAT,
            zone=SectionZone.LATE, content=_OUTPUT_FORMATS.get(agent_name, ""),
            source="agent_module",
        ))

        # ---- RECENCY ----
        rules = self._prompt_composer.get_agent_rules(agent_name)
        s.append(PromptSection(
            name="before_you_respond", category=SectionCategory.GUARDRAIL,
            zone=SectionZone.RECENCY,
            content=PromptComposer._format_before_you_respond(rules.critical),
            source="prompt_composer",
        ))

        return s

    # ------------------------------------------------------------------
    # Content formatters
    # ------------------------------------------------------------------

    def _lore_enabled(self, agent_name: str) -> bool:
        """Check if lore injection is enabled for the given agent."""
        if self._lore_config is None:
            return True
        return self._lore_config.get(agent_name, True)

    def _get_soul_content(self) -> str:
        """Format parsed SOUL.md principles, or return empty string."""
        if self._soul_path is None:
            return ""
        from sidequest.soul import parse_soul_md

        principles = parse_soul_md(self._soul_path)
        if not principles:
            return ""
        return "\n".join(f"- {p.name}: {p.text}" for p in principles)

    @staticmethod
    def _fmt_agency_rules() -> str:
        """Format _BASE_CRITICAL rules as a bullet list."""
        return "\n".join(f"- {r.name}: {r.text}" for r in _BASE_CRITICAL)

    def _get_genre_tone(self, agent_name: str) -> str:
        if self._resolved_config is not None:
            return self._resolved_config.tone_for(agent_name)
        if self._genre_pack is None:
            return ""
        return getattr(self._genre_pack.prompts, agent_name, "") or ""

    def _fmt_genre_rules(self, agent_name: str) -> str:
        """Format firm + coherence rules (excludes critical/agency)."""
        if self._resolved_config is not None:
            return self._resolved_config.rules_for(agent_name)
        rules = self._prompt_composer.get_agent_rules(agent_name)
        lines = [f"- {r.name}: {r.text}" for r in rules.firm]
        lines.extend(f"- {r.name}: {r.text}" for r in rules.coherence)
        return "\n".join(lines)

    def _fmt_custom_rules(self) -> str:
        """Format custom_rules from genre pack as bullet list."""
        if self._genre_pack is None:
            return ""
        custom = self._genre_pack.rules.custom_rules
        if not custom:
            return ""
        lines = [f"- {name}: {text}" for name, text in custom.items()]
        return "\n".join(lines)

    def _fmt_banned_spells(self) -> str:
        """Format banned_spells from genre pack as a constraint block."""
        if self._genre_pack is None:
            return ""
        banned = self._genre_pack.rules.banned_spells
        if not banned:
            return ""
        spell_list = ", ".join(banned)
        return (
            "[BANNED SPELLS]\n"
            "The following spells are forbidden in this setting and must NEVER "
            f"be used, cast, or referenced as available: {spell_list}"
        )

    def _fmt_encounter_base_tension(self) -> str:
        """Format encounter_base_tension from genre pack for combat context."""
        if self._genre_pack is None:
            return ""
        tension_map = self._genre_pack.rules.encounter_base_tension
        if not tension_map:
            return ""
        lines = [
            "[ENCOUNTER TENSION LEVELS]",
            "Base tension by encounter type (0.0 = routine, 1.0 = maximum peril):",
        ]
        for etype, val in tension_map.items():
            lines.append(f"- {etype}: {val}")
        return "\n".join(lines)

    def _get_lore(self) -> str:
        if self._genre_pack is None:
            return ""
        from sidequest.genre.lore import format_lore_context

        return format_lore_context(self._genre_pack.lore)

    def _get_geography(self) -> str:
        if self._genre_pack is None:
            return ""
        return self._genre_pack.lore.geography or ""

    def _get_factions(self) -> str:
        if self._genre_pack is None:
            return ""
        from sidequest.genre.lore import format_factions_context

        return format_factions_context(self._genre_pack.lore.factions)

    def _get_topology(self, agent_name: str, game_state: GameState) -> str:
        """Return topology context for narrator only, when cartography exists."""
        if agent_name != "narrator":
            return ""
        if self._genre_pack is None:
            return ""
        cartography = getattr(self._genre_pack, "cartography", None)
        if cartography is None:
            return ""
        from sidequest.agents.narrator import format_topology_context

        return format_topology_context(game_state, cartography)

    @staticmethod
    def _fmt_npcs(game_state: GameState) -> str:
        """Format NPC registry as a bullet list with name, role, pronouns, location, appearance."""
        npcs = game_state.npc_registry.npcs
        if not npcs:
            return ""
        lines = ["### NPCs Present"]
        for npc in npcs:
            parts = [f"- {npc.name} ({npc.role})"]
            if npc.pronouns:
                parts.append(f" [{npc.pronouns}]")
            location = npc.location if npc.location else "location unknown"
            parts.append(f" — at {location}.")
            if npc.appearance:
                parts.append(f" {npc.appearance}")
            lines.append("".join(parts))
        return "\n".join(lines)

    @staticmethod
    def _fmt_tropes(game_state: GameState) -> str:
        active = game_state.get_active_tropes()
        if not active:
            return ""
        lines = []
        for t in active:
            line = f"- {t.trope_definition_id} ({t.status.value})"
            if t.progression > 0:
                line += f" progression: {t.progression}"
            lines.append(line)
        return "\n".join(lines)

    @staticmethod
    def _fmt_game_state(game_state: GameState) -> str:
        lines = []
        if game_state.location:
            lines.append(f"Location: {game_state.location}")
        if game_state.time_of_day:
            lines.append(f"Time: {game_state.time_of_day}")
        if game_state.atmosphere:
            lines.append(f"Atmosphere: {game_state.atmosphere}")
        if game_state.quest_log:
            quests = ", ".join(
                f"{k}: {v}" for k, v in game_state.quest_log.items()
            )
            lines.append(f"Quests: {quests}")
        return "\n".join(lines) if lines else ""

    @staticmethod
    def _fmt_characters(game_state: GameState) -> str:
        if not game_state.characters:
            return ""
        from sidequest.agents.narrator import format_character_context

        return "\n\n".join(
            format_character_context(c) for c in game_state.characters
        )

    @staticmethod
    def _fmt_active_character(game_state: GameState, index: int = 0) -> str:
        """Format the active character for the LATE attention zone."""
        if not game_state.characters:
            return ""
        from sidequest.agents.narrator import format_character_context

        idx = min(index, len(game_state.characters) - 1)
        return format_character_context(game_state.characters[idx])

    @staticmethod
    def _fmt_other_characters(game_state: GameState, active_index: int = 0) -> str:
        """Format non-active characters for the VALLEY attention zone."""
        if len(game_state.characters) <= 1:
            return ""
        from sidequest.agents.narrator import format_character_context

        idx = min(active_index, len(game_state.characters) - 1)
        others = [c for i, c in enumerate(game_state.characters) if i != idx]
        return "\n\n".join(format_character_context(c) for c in others)
