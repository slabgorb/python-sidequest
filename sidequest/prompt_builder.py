"""PromptBuilder — agent context assembly extracted from Orchestrator.

Builds role-specific context blocks for each game agent (narrator, combat,
NPC, world_state) from game state, genre pack, and per-turn scenario data.

Can be used standalone (dependency injection) or wired into Orchestrator.
"""

from __future__ import annotations

import logging
from typing import Any, TYPE_CHECKING

from sidequest.agents.narrator import (
    format_ability_failure_instructions,
    format_character_context,
    format_hooks_context,
    format_topology_context,
    format_trope_context,
    format_wish_context,
)
from sidequest.agents.combat import format_combat_context
from sidequest.agents.npc import format_npc_context
from sidequest.agents.world_state import (
    format_cartography_context,
    format_world_state_context,
)
from sidequest.genre.axes import format_tone_context
from sidequest.game.shopping import format_merchant_context

if TYPE_CHECKING:
    from sidequest.game.state import GameState
    from sidequest.genre.models import GenrePack

log = logging.getLogger(__name__)


class PromptBuilder:
    """Builds role-specific context for each game agent.

    Extracted from Orchestrator._build_agent_context() and
    Orchestrator._inject_scenario_context().
    """

    def __init__(
        self,
        genre_pack: GenrePack | None = None,
        state: GameState | None = None,
        wish_engine: Any | None = None,
        lore_retriever: Any | None = None,
        npc_prompt_builder: Any | None = None,
        intent_router: Any | None = None,
    ) -> None:
        self.genre_pack = genre_pack
        self.state = state
        self.wish_engine = wish_engine
        self.lore_retriever = lore_retriever
        self.npc_prompt_builder = npc_prompt_builder
        self.intent_router = intent_router

        # Scenario runtime state (set by orchestrator on each turn)
        self.scenario_pack: Any | None = None
        self.scenario_assignment: Any | None = None
        self.pacing_runtime: Any | None = None
        self.placed_evidence: list = []
        self.pending_escalation_beats: list[tuple] = []
        self.continuity_corrections: str = ""
        self.cumulative_dir: Any | None = None

        # Pacing state (mirrored from orchestrator)
        self.quiet_turn_count: int = 0
        self.pacing_threshold: int = 3

    def _resolve_active_character_index(self, player_id: str | None) -> int:
        """Resolve the active character index from player_id."""
        if player_id is not None and self.state and self.state.characters:
            for i, c in enumerate(self.state.characters):
                if getattr(c, "player_name", None) == player_id:
                    return i
        return 0

    def _build_pacing_hint(self) -> str | None:
        """Build a pacing hint when quiet turns reach the threshold."""
        if self.quiet_turn_count < self.pacing_threshold:
            return None

        # Check for active/progressing tropes
        if self.state is not None:
            active_tropes = self.state.get_active_tropes()
            if active_tropes and self.genre_pack is not None:
                trope_defs = {t.id: t for t in self.genre_pack.tropes}
                matched = []
                for ts in active_tropes:
                    td = trope_defs.get(ts.trope_definition_id)
                    if td is not None and td.narrative_hints:
                        matched.append((td.tension_level, td))
                if matched:
                    matched.sort(key=lambda x: x[0], reverse=True)
                    best = matched[0][1]
                    hints = "; ".join(best.narrative_hints)
                    return (
                        f"[PACING] {self.quiet_turn_count} quiet turns detected. "
                        f"Escalate tension using the active trope '{best.name}': {hints}"
                    )

        return (
            f"[PACING] {self.quiet_turn_count} quiet turns detected. "
            f"Introduce a complication, threat, or hook to escalate tension and re-engage the player."
        )

    async def build_context(
        self,
        agent_name: str,
        player_input: str,
        player_id: str | None = None,
    ) -> str:
        """Build role-specific context for the given agent.

        Encapsulates all logic from Orchestrator._build_agent_context().
        """
        if self.state is None:
            return f"<context>\n</context>\n\n<user-input>\n{player_input}\n</user-input>"

        active_idx = self._resolve_active_character_index(player_id)
        char = self.state.characters[active_idx] if self.state.characters else None

        if agent_name == "narrator" and char is not None:
            state_block = await self._build_narrator_context(char, active_idx, player_input, agent_name)
        elif agent_name == "combat" and char is not None:
            state_block = self._build_combat_context(char)
        elif agent_name == "npc":
            state_block = self._build_npc_context(char, player_input)
        elif agent_name == "world_state":
            state_block = self._build_world_state_context(char)
        else:
            state_block = self.state.to_json()

        # Per-turn lore retrieval for non-narrator agents
        if agent_name != "narrator" and self.lore_retriever is not None:
            try:
                fragments = await self.lore_retriever.retrieve(
                    player_input=player_input,
                    game_state=self.state,
                    agent_name=agent_name,
                )
                if fragments:
                    lore_parts = [f.content for f in fragments]
                    lore_block = "<!-- Relevant Lore -->\n" + "\n".join(lore_parts)
                    state_block = state_block + "\n\n" + lore_block
            except Exception as exc:
                log.warning("Per-turn lore retrieval failed for %s: %s", agent_name, exc)

        # Compute tone context from axis values + genre pack axes config
        tone_block = ""
        if (
            self.genre_pack is not None
            and self.genre_pack.axes is not None
            and self.state.axis_values
        ):
            tone_block = format_tone_context(
                self.state.axis_values,
                self.genre_pack.axes.definitions,
                self.genre_pack.axes.modifiers,
            )

        context_parts = []
        if tone_block:
            context_parts.append(tone_block)
        context_parts.append(
            f"<context>\n{state_block}\n</context>\n\n"
            f"<user-input>\n{player_input}\n</user-input>"
        )
        context = "\n\n".join(context_parts)

        # Inject pacing hint for narrator
        if agent_name == "narrator":
            hint = self._build_pacing_hint()
            if hint:
                context = f"{hint}\n\n{context}"

            # Inject pending escalation beats
            if self.pending_escalation_beats:
                for ts, beat in self.pending_escalation_beats:
                    context = (
                        f"[ESCALATION] Trope '{ts.trope_definition_id}' at "
                        f"{beat.at:.0%}: {beat.event}"
                        f"{' (Stakes: ' + beat.stakes + ')' if beat.stakes else ''}"
                        f"\n\n{context}"
                    )
                self.pending_escalation_beats.clear()

        return context

    async def _build_narrator_context(
        self, char: Any, active_idx: int, player_input: str, agent_name: str,
    ) -> str:
        """Build narrator-specific state block."""
        # Power-grab detection
        if self.wish_engine is not None:
            wish = self.wish_engine.evaluate(
                player_name=char.name, action_text=player_input,
            )
            if wish is not None:
                self.state.genie_wishes.append(wish)
                log.info("Power grab detected: %s → %s", wish.wish_text, wish.consequence_category)

        # --- PRIMACY: Active character ---
        corrections_block = ""
        if self.continuity_corrections:
            corrections_block = (
                "<!-- CONTINUITY CORRECTION (from previous response) -->\n"
                + self.continuity_corrections
            )
            self.continuity_corrections = ""

        active_block = format_character_context(char)
        active_hooks = format_hooks_context(char)
        if active_hooks:
            active_block = active_block + "\n" + active_hooks
        if char.player_name:
            active_block = f"<!-- Player: {char.player_name} -->\n" + active_block
        active_block = "<!-- ACTIVE CHARACTER -->\n" + active_block

        # --- EARLY: World situation ---
        world_context_parts = []
        if self.state.location:
            world_context_parts.append(f"Current location: {self.state.location}")
        if self.state.atmosphere:
            world_context_parts.append(f"Atmosphere: {self.state.atmosphere}")
        if self.state.combat.in_combat:
            cb = self.state.combat
            world_context_parts.append(
                f"COMBAT ACTIVE: Round {cb.round_number}, "
                f"Turn order: {', '.join(cb.turn_order)}, "
                f"Current turn: {cb.current_turn}"
            )
            if cb.enemies:
                enemy_status = ", ".join(
                    f"{e.get('name', '?')} HP:{e.get('hp', '?')}/{e.get('max_hp', '?')}"
                    for e in cb.enemies
                )
                world_context_parts.append(f"Enemies: {enemy_status}")
        if self.state.active_stakes:
            world_context_parts.append(f"Active stakes: {self.state.active_stakes}")
        if self.state.points_of_interest:
            poi_names = ", ".join(
                p.get("name", str(p)) if isinstance(p, dict) else str(p)
                for p in self.state.points_of_interest
            )
            world_context_parts.append(f"Points of interest: {poi_names}")
        # Trope context
        if self.genre_pack and self.genre_pack.tropes:
            trope_ctx = format_trope_context(self.state, self.genre_pack.tropes)
            if trope_ctx:
                world_context_parts.append(trope_ctx)
        # Topology context
        if self.genre_pack:
            topo_ctx = format_topology_context(
                self.state, getattr(self.genre_pack, "cartography", None)
            )
            if topo_ctx:
                world_context_parts.append(topo_ctx)

        world_block = "<!-- World State -->\n" + "\n".join(world_context_parts) if world_context_parts else ""

        # --- VALLEY: Other party members ---
        other_blocks = []
        for i, pc in enumerate(self.state.characters):
            if i == active_idx:
                continue
            pc_block = format_character_context(pc)
            pc_hooks = format_hooks_context(pc)
            if pc_hooks:
                pc_block = pc_block + "\n" + pc_hooks
            if pc.player_name:
                pc_block = f"<!-- Player: {pc.player_name} -->\n" + pc_block
            other_blocks.append(pc_block)
        others_block = "\n\n".join(other_blocks) if other_blocks else ""

        # Wish context
        wishes = self.state.genie_wishes
        if wishes:
            wish_ctx = format_wish_context(wishes)
            if wish_ctx:
                others_block = (others_block + "\n\n" + wish_ctx) if others_block else wish_ctx

        # --- VALLEY: Per-turn lore retrieval (RAG) ---
        if self.lore_retriever is not None:
            try:
                fragments = await self.lore_retriever.retrieve(
                    player_input=player_input,
                    game_state=self.state,
                    agent_name=agent_name,
                )
                if fragments:
                    lore_parts = [f.content for f in fragments]
                    lore_block = "<!-- Relevant Lore -->\n" + "\n".join(lore_parts)
                    others_block = (others_block + "\n\n" + lore_block) if others_block else lore_block
            except Exception as exc:
                log.warning("Per-turn lore retrieval failed: %s", exc)

        # --- LATE: Quests ---
        late_parts = []
        if self.state.quest_log:
            quests = ", ".join(f"{k}: {v}" for k, v in self.state.quest_log.items())
            late_parts.append(f"Active quests: {quests}")
        ability_instructions = format_ability_failure_instructions(
            getattr(char, "known_abilities", None)
        )
        if ability_instructions:
            late_parts.append(ability_instructions)
        late_block = "\n".join(late_parts) if late_parts else ""

        # Assemble in zone order
        parts = [p for p in [corrections_block, active_block, world_block, others_block, late_block] if p]
        return "\n\n".join(parts)

    def _build_combat_context(self, char: Any) -> str:
        """Build combat-specific state block."""
        banned_spells = (
            self.genre_pack.rules.banned_spells
            if self.genre_pack and self.genre_pack.rules
            else None
        )
        state_block = format_combat_context(char, banned_spells=banned_spells)
        hooks_block = format_hooks_context(char)
        if hooks_block:
            state_block = state_block + "\n" + hooks_block
        # Inject current combat state
        cb = self.state.combat
        if cb.in_combat:
            combat_lines = [
                f"Round: {cb.round_number}",
                f"Turn order: {', '.join(cb.turn_order)}",
                f"Current turn: {cb.current_turn}",
            ]
            for e in cb.enemies:
                name = e.get("name", "?") if isinstance(e, dict) else getattr(e, "name", "?")
                hp = e.get("hp", "?") if isinstance(e, dict) else getattr(e, "hp", "?")
                max_hp = e.get("max_hp", "?") if isinstance(e, dict) else getattr(e, "max_hp", "?")
                ac = e.get("ac", "?") if isinstance(e, dict) else getattr(e, "ac", "?")
                combat_lines.append(f"Enemy: {name} HP:{hp}/{max_hp} AC:{ac}")
            if cb.drama_weight is not None:
                combat_lines.append(f"Drama weight: {cb.drama_weight}")
            state_block += "\n\n<!-- Combat State -->\n" + "\n".join(combat_lines)
        return state_block

    def _build_npc_context(self, char: Any, player_input: str) -> str:
        """Build NPC-specific state block."""
        # Try to identify target NPC via intent_router if available
        target_npc = None
        if self.intent_router is not None:
            target_npc = self.intent_router._extract_target_npc(
                player_input, self.state
            )

        if target_npc is not None:
            npc_obj = next(
                (n for n in self.state.npc_registry.npcs
                 if n.name == target_npc),
                None,
            )
            if npc_obj is not None:
                state_block = format_npc_context(npc_obj, game_state=self.state)
                if npc_obj.role == "merchant":
                    state_block = state_block + "\n" + format_merchant_context(npc_obj)
                from sidequest.game.dialogue import build_dialogue_context
                state_block = state_block + "\n" + build_dialogue_context(npc_obj)
            else:
                state_block = self.state.to_json()
        else:
            state_block = self.state.to_json()

        if char is not None:
            hooks_block = format_hooks_context(char)
            if hooks_block:
                state_block = state_block + "\n" + hooks_block
        return state_block

    def _build_world_state_context(self, char: Any) -> str:
        """Build world-state-specific state block."""
        state_block = format_world_state_context(self.state)
        carto_block = format_cartography_context(self.state, self.genre_pack) if self.genre_pack else ""
        if carto_block:
            state_block = state_block + "\n" + carto_block
        if char is not None:
            hooks_block = format_hooks_context(char)
            if hooks_block:
                state_block = state_block + "\n" + hooks_block
        return state_block

    def inject_scenario_context(self, agent_name: str, context: str) -> str:
        """Inject scenario-specific context into agent prompts.

        Encapsulates all logic from Orchestrator._inject_scenario_context().
        """
        if self.scenario_pack is None or self.scenario_assignment is None:
            return context

        parts = [context]

        # Pacing status for narrator
        if agent_name == "narrator" and self.pacing_runtime is not None:
            act = self.pacing_runtime.current_act
            parts.append(
                f"\n\n<!-- SCENARIO PACING: scene {self.pacing_runtime.scenes_consumed}"
                f"/{self.pacing_runtime.scenes_consumed + self.pacing_runtime.scenes_remaining}"
                f" | act: {act.name if act else '?'}"
                f" | tone: {act.narrator_tone if act else 'neutral'}"
                f" | progression: {self.pacing_runtime.progression:.0%} -->"
            )
            if self.pacing_runtime.is_finale():
                parts.append("\n<!-- SCENARIO: THIS IS THE FINALE. Maximum dramatic tension. -->")

        # Placed evidence for narrator
        if agent_name == "narrator" and self.placed_evidence:
            obvious = [e for e in self.placed_evidence
                       if e.visibility == "obvious" and not e.is_red_herring]
            if obvious:
                clue_list = "; ".join(f"{e.description} (at {e.location})" for e in obvious[:3])
                parts.append(f"\n<!-- DISCOVERABLE EVIDENCE: {clue_list} -->")

        # Returning investigator context (prior session track record)
        if self.cumulative_dir is not None:
            try:
                from pathlib import Path
                cumulative_path = Path(self.cumulative_dir) if not isinstance(self.cumulative_dir, Path) else self.cumulative_dir
                if cumulative_path.exists():
                    from sidequest.scenario.archiver import SessionArchiver
                    from sidequest.scenario.context import build_returning_investigator_context
                    records = SessionArchiver(cumulative_path).load_archive()
                    returning_ctx = build_returning_investigator_context(records)
                    if returning_ctx:
                        parts.append("\n\n" + returning_ctx)
            except Exception:
                log.warning("SCENARIO: returning investigator context failed (non-fatal)")

        # NPC guilt/innocence context
        if agent_name == "npc" and self.npc_prompt_builder is not None:
            if self.scenario_pack and hasattr(self.scenario_pack, "npcs"):
                for snpc in self.scenario_pack.npcs:
                    if snpc.id == self.scenario_assignment.suspect_id:
                        guilt_ctx = {
                            "truth": snpc.when_guilty.truth,
                            "cover_story": snpc.when_guilty.cover_story,
                            "breaking_point": snpc.when_guilty.breaking_evidence,
                        }
                        npc_dict = {"npc_id": snpc.id, "name": snpc.name,
                                    "archetype_ref": snpc.archetype_ref}
                        parts.append("\n\n" + self.npc_prompt_builder.build_guilty(
                            npc=npc_dict, guilt_context=guilt_ctx))
                        break

        return "\n".join(parts)
