"""StateUpdateProcessor — background state processing after each player turn.

Extracted from Orchestrator._bg_state_update() (Story 58-4).
Handles: world_state agent call, patch application, trope ticking,
scenario pacing, achievement checks, session stats, sync, and auto-save.
"""

from __future__ import annotations

import logging
import time as _time
from pathlib import Path
from typing import Any, TYPE_CHECKING

from sidequest.agents.world_state import (
    format_cartography_context,
    format_world_state_context,
    validate_patch,
)
from sidequest.game.achievements import AchievementTracker
from sidequest.game.progression import (
    ProgressionEvent,
    check_affinity_thresholds,
    update_abilities_on_tier_up,
)
from sidequest.game.session_stats import SessionStats

if TYPE_CHECKING:
    from sidequest.agents.claude_agent import ClaudeAgent
    from sidequest.game.state import GameState
    from sidequest.genre.models import GenrePack
    from sidequest.prompt_composer import GamePromptComposer

log = logging.getLogger(__name__)

_TIER_NAMES = ["Unawakened", "Novice", "Adept", "Master"]


def _resolve_tier_label(genre_pack: GenrePack | None, event: Any) -> str:
    """Get a human-readable tier label from unlock data or fallback names."""
    if genre_pack and genre_pack.progression:
        for aff_def in genre_pack.progression.affinities:
            if aff_def.name == event.affinity_name:
                unlocks = getattr(aff_def, "unlocks", None)
                if unlocks is None and hasattr(aff_def, "model_extra"):
                    unlocks = aff_def.model_extra.get("unlocks")
                if unlocks:
                    tier_data = unlocks.get(f"tier_{event.new_tier}", {})
                    name = tier_data.get("name")
                    if name:
                        return name
    if 0 <= event.new_tier < len(_TIER_NAMES):
        return _TIER_NAMES[event.new_tier]
    return f"Tier {event.new_tier}"


class StateUpdateProcessor:
    """Processes all background state updates after a completed player turn.

    Dependency-injected — no Orchestrator reference needed.
    """

    def __init__(
        self,
        state: GameState,
        genre_pack: GenrePack | None = None,
        composer: GamePromptComposer | None = None,
        sessions: dict[str, ClaudeAgent] | None = None,
        save_dir: Path | None = None,
        *,
        workdir: Path | None = None,
        session_stats: SessionStats | None = None,
        achievement_tracker: AchievementTracker | None = None,
        pacing_runtime: Any | None = None,
        npc_action_evaluator: Any | None = None,
        npc_beliefs: dict | None = None,
    ) -> None:
        self.state = state
        self.genre_pack = genre_pack
        self.composer = composer
        self.sessions = sessions or {}
        self.save_dir = save_dir
        self.workdir = workdir
        self.session_stats = session_stats or SessionStats()
        self.achievement_tracker = achievement_tracker or AchievementTracker(achievements=[])
        self._pacing_runtime = pacing_runtime
        self._npc_action_evaluator = npc_action_evaluator
        self._npc_beliefs = npc_beliefs or {}

        self.turn_count: int = 0
        self.progression_events: list = []
        self._pending_escalation_beats: list = []
        self._pending_npc_actions: list = []
        self._ability_announcements: list = []
        self._narrative_log_hwm: int = len(state.narrative_log)

    async def process_turn(self, player_input: str, response: str) -> None:
        """Run all background state updates for a completed turn."""
        try:
            t0 = _time.monotonic()

            # Refresh world_state system prompt per-turn
            if self.composer and "world_state" in self.sessions:
                self.sessions["world_state"].system_prompt = (
                    self.composer.compose_system_prompt(
                        "world_state", self.state, player_input=player_input,
                    )
                )
                log.info("[BG_STATE] system prompt composed (%.0fms)",
                         (_time.monotonic() - t0) * 1000)

                # Build context matching _build_agent_context("world_state")
                available_tropes = self.genre_pack.tropes if self.genre_pack else None
                state_block = format_world_state_context(
                    self.state, available_tropes=available_tropes,
                )
                if self.genre_pack:
                    carto_block = format_cartography_context(self.state, self.genre_pack)
                    if carto_block:
                        state_block = state_block + "\n" + carto_block

                log.info("[BG_STATE] calling claude -p for world_state (%d char context)...",
                         len(state_block))
                t1 = _time.monotonic()
                state_update = await self.sessions["world_state"].send(
                    f"{state_block}\n\n"
                    f"Given this player action and Narrator response, output ONLY a JSON "
                    f"patch to the game state. Action: {player_input} | "
                    f"Response: {response}"
                )
                log.info("[BG_STATE] world_state responded (%.1fs, %d chars)",
                         _time.monotonic() - t1, len(state_update))
                validated_patch = self._apply_state_update(state_update)
                log.info("[BG_STATE] patch applied: %s", "OK" if validated_patch else "FAILED")

                if not validated_patch:
                    log.warning("State patch failed; location unchanged at %s",
                                self.state.location)

                # LLM-based trope activation from patch
                if (validated_patch
                        and validated_patch.trope_activations
                        and self.genre_pack
                        and self.genre_pack.tropes):
                    known_ids = {t.id for t in self.genre_pack.tropes}
                    for trope_id in validated_patch.trope_activations:
                        if trope_id not in known_ids:
                            log.warning("SKIP: unknown trope_id from LLM: %s", trope_id)
                            continue
                        try:
                            self.state.activate_trope(trope_id)
                            log.info("Trope activated via LLM evaluation: %s", trope_id)
                        except ValueError:
                            log.debug("Trope %s already active — skipping", trope_id)

            # Passive trope tick — pure computation, zero API cost
            self.turn_count += 1

            # Scenario pacing — advance scene counter, fire pressure events
            if self._pacing_runtime is not None:
                pressure_events = self._pacing_runtime.advance_scene()
                if pressure_events:
                    log.info("SCENARIO: pressure events fired at scene %d: %s",
                             self._pacing_runtime.scenes_consumed,
                             [e.event for e in pressure_events])
                beats = self._pacing_runtime.active_escalation_beats()
                if beats:
                    log.info("SCENARIO: escalation beats active: %s",
                             [b.event if hasattr(b, 'event') else str(b) for b in beats])
                log.info("SCENARIO: scene %d/%d (%.0f%% progression, act=%s)",
                         self._pacing_runtime.scenes_consumed,
                         self._pacing_runtime.scenes_consumed + self._pacing_runtime.scenes_remaining,
                         self._pacing_runtime.progression * 100,
                         self._pacing_runtime.current_act.name if self._pacing_runtime.current_act else "?")

                # Evaluate autonomous NPC actions based on beliefs + pacing act
                if self._npc_action_evaluator is not None and self._pacing_runtime.current_act:
                    from sidequest.scenario.npc_actions import format_npc_actions_for_narrator
                    actions = self._npc_action_evaluator.evaluate_all(
                        self._npc_beliefs, self._pacing_runtime.current_act
                    )
                    if actions:
                        self._pending_npc_actions = actions
                        log.info("SCENARIO: %d NPC autonomous actions queued: %s",
                                 len(actions), [a.action_type for a in actions])

            # Session stats — record this turn
            self.session_stats.record_turn(
                actions={"player": player_input}, turn_number=self.turn_count,
            )

            if self.genre_pack and self.genre_pack.tropes:
                # Snapshot trope statuses before mutation for achievement checks
                old_statuses = {ts.trope_definition_id: ts.status
                                for ts in self.state.active_tropes}

                # Accelerator/decelerator keyword matching
                combined_text = (player_input + " " + response).lower()
                for ts in self.state.active_tropes:
                    if ts.status.value in ("resolved", "dormant"):
                        continue
                    td = next(
                        (t for t in self.genre_pack.tropes
                         if t.id == ts.trope_definition_id),
                        None,
                    )
                    if td is None or td.passive_progression is None:
                        continue
                    pp = td.passive_progression
                    for keyword in pp.accelerators:
                        if keyword.lower() in combined_text:
                            ts.progression = min(1.0, ts.progression + pp.accelerator_bonus)
                            break
                    for keyword in pp.decelerators:
                        if keyword.lower() in combined_text:
                            ts.progression = max(0.0, ts.progression - pp.decelerator_penalty)
                            break

                fired = self.state.tick_passive_progression(self.genre_pack.tropes)
                if fired:
                    self._pending_escalation_beats.extend(fired)

                # Achievement checks — fire on any trope status change
                for ts in self.state.active_tropes:
                    old_status = old_statuses.get(ts.trope_definition_id)
                    if old_status is None or ts.status != old_status:
                        earned = self.achievement_tracker.check(ts, old_status=old_status)
                        if earned:
                            self.progression_events.extend(earned)

            # Affinity tier checks
            if self.genre_pack and self.state.characters:
                for char in self.state.characters:
                    tier_events = check_affinity_thresholds(char, self.genre_pack)
                    for evt in tier_events:
                        new_abilities = update_abilities_on_tier_up(
                            char, evt, self.genre_pack
                        )
                        tier_label = _resolve_tier_label(self.genre_pack, evt)
                        from sidequest.orchestrator import AbilityAnnouncement
                        self._ability_announcements.append(
                            AbilityAnnouncement(
                                character_name=evt.character_name,
                                affinity_name=evt.affinity_name,
                                old_tier=evt.old_tier,
                                new_tier=evt.new_tier,
                                tier_label=tier_label,
                                new_abilities=new_abilities,
                            )
                        )
                        self.progression_events.append(
                            ProgressionEvent(
                                char_name=evt.character_name,
                                event_type="affinity_tier_up",
                                detail=f"{evt.affinity_name} tier advanced",
                                before=str(evt.old_tier),
                                after=str(evt.new_tier),
                            )
                        )

            # Milestone level-up checks
            if self.genre_pack and self.state.characters:
                from sidequest.game.progression import check_milestone_level_up

                for char in self.state.characters:
                    level_event = check_milestone_level_up(char, self.genre_pack)
                    if level_event is not None:
                        self.progression_events.append(
                            ProgressionEvent(
                                char_name=char.name,
                                event_type="level_up",
                                detail=f"Reached level {level_event.new_level}",
                                before=str(level_event.old_level),
                                after=str(level_event.new_level),
                            )
                        )
                        log.info(
                            "Level up: %s %d → %d (+%d HP)",
                            char.name,
                            level_event.old_level,
                            level_event.new_level,
                            level_event.hp_delta,
                        )

            self._sync_state()
            self._auto_save()
        except Exception as exc:
            log.warning("Background world_state update failed: %s", exc)

    def _apply_state_update(self, raw_update: str) -> "WorldStatePatch | None":
        """Validate and apply a JSON state patch from the world_state agent.

        Returns the validated patch on success (for trope_activations), None on failure.
        """
        from sidequest.agents.world_state import WorldStatePatch

        try:
            validated = validate_patch(raw_update)
            self.state.apply_patch(
                validated.model_dump(exclude_none=True), genre_pack=self.genre_pack
            )
            return validated
        except Exception as exc:
            log.warning(
                "Failed to apply state update: %s | raw output: %.500s",
                exc,
                raw_update,
            )
            return None

    def _apply_combat_update(self, raw_update: str) -> None:
        """Validate and apply a combat-specific patch."""
        from sidequest.agents.combat import validate_combat_patch

        try:
            patch = validate_combat_patch(raw_update)
            self.state.apply_combat_patch(patch)
        except Exception as exc:
            log.warning("Failed to apply combat update: %s", exc)

    def _sync_state(self) -> None:
        """Write current game state to disk so all agents can reference it."""
        if self.workdir is not None:
            state_file = self.workdir / "game_state.json"
            state_file.write_text(self.state.to_json())

    def _auto_save(self) -> None:
        """Save game state to save_dir after each turn."""
        if self.save_dir is not None:
            self.save_dir.mkdir(parents=True, exist_ok=True)
            self.state.save(self.save_dir / "state.json", backup_dir=self.save_dir)

            # Sync new narrative log entries to JSONL for session recap
            new_entries = self.state.narrative_log[self._narrative_log_hwm:]
            if new_entries:
                from sidequest.game.persistence import NarrativeLog

                jsonl = NarrativeLog(self.save_dir / "narrative_log.jsonl")
                for entry in new_entries:
                    jsonl.append(entry.model_dump() if hasattr(entry, "model_dump") else entry)
                self._narrative_log_hwm = len(self.state.narrative_log)
