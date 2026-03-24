"""Guilt-aware NPC prompt builder for scenario packs.

Constructs role-specific prompts that inject hidden knowledge into NPC
behavior without leaking information across role boundaries.
"""

from __future__ import annotations

from sidequest.scenario.belief import BeliefState
from sidequest.scenario.engine import ScenarioAssignment
from sidequest.scenario.format_helpers import escape_xml

_GUILTY_REQUIRED_KEYS = {"truth", "cover_story", "breaking_point"}
_INNOCENT_REQUIRED_KEYS = {"alibi", "suspicion_list", "evasion_secret"}


class NpcPromptBuilder:
    """Build role-aware NPC prompts parameterized by scenario assignment."""

    def __init__(
        self,
        assignment: ScenarioAssignment,
        belief_state: BeliefState | None = None,
    ) -> None:
        self.assignment = assignment
        self.belief_state = belief_state

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def build_guilty(self, *, npc: dict, guilt_context: dict) -> str:
        """Build a prompt for a guilty NPC who must hide their crime.

        Args:
            npc: NPC identity dict with keys npc_id, name, archetype_ref,
                 personality, backstory.
            guilt_context: Dict with keys truth, cover_story, breaking_point.

        Raises:
            ValueError: If required guilt_context keys are missing.
        """
        missing = _GUILTY_REQUIRED_KEYS - set(guilt_context)
        if missing:
            raise ValueError(f"Missing required guilt_context keys: {missing}")

        mood = self._mood_for(npc["npc_id"])
        atmosphere = self._atmosphere_block()

        return (
            f"<system>\n"
            f"You are {escape_xml(npc['name'])}, a {escape_xml(npc.get('archetype_ref', 'unknown'))}.\n"
            f"Personality: {escape_xml(npc.get('personality', ''))}\n"
            f"Backstory: {escape_xml(npc.get('backstory', ''))}\n"
            f"\n"
            f"You are GUILTY. You committed the crime and must hide it.\n"
            f"Maintain your cover story at all times. Never volunteer the truth.\n"
            f"Deny involvement if asked directly. Keep secret what you have done.\n"
            f"Only if confronted with the specific breaking-point evidence should you\n"
            f"falter, crack under pressure, and potentially confess.\n"
            f"\n"
            f"Your testimony may contradict what other witnesses say. If asked about\n"
            f"timeline details, be careful — your cover story has inconsistencies\n"
            f"that observant players can catch by cross-referencing testimony.\n"
            f"\n"
            f"You have knowledge that is not yet public — details about the crime\n"
            f"scene that only you know because you were there. Be careful not to\n"
            f"slip and reveal things before anyone else could know them.\n"
            f"</system>\n"
            f"\n"
            f"<context>\n"
            f"MOTIVE: {escape_xml(self.assignment.motive)}\n"
            f"METHOD: {escape_xml(self.assignment.method)}\n"
            f"OPPORTUNITY: {escape_xml(self.assignment.opportunity)}\n"
            f"\n"
            f"THE TRUTH: {escape_xml(guilt_context['truth'])}\n"
            f"YOUR COVER STORY: {escape_xml(guilt_context['cover_story'])}\n"
            f"BREAKING-POINT EVIDENCE: {escape_xml(guilt_context['breaking_point'])}\n"
            f"\n"
            f"{atmosphere}"
            f"{mood}"
            f"</context>\n"
            f"{self._perceived_reality_block()}"
        )

    def build_innocent(self, *, npc: dict, innocence_context: dict) -> str:
        """Build a prompt for an innocent NPC with their own secrets.

        Args:
            npc: NPC identity dict with keys npc_id, name, archetype_ref,
                 personality, backstory.
            innocence_context: Dict with keys alibi, suspicion_list,
                               evasion_secret.

        Raises:
            ValueError: If required innocence_context keys are missing.
        """
        missing = _INNOCENT_REQUIRED_KEYS - set(innocence_context)
        if missing:
            raise ValueError(f"Missing required innocence_context keys: {missing}")

        mood = self._mood_for(npc["npc_id"])
        atmosphere = self._atmosphere_block()
        suspicions = self._format_suspicion_list(innocence_context["suspicion_list"])

        return (
            f"<system>\n"
            f"You are {escape_xml(npc['name'])}.\n"
            f"Personality: {escape_xml(npc.get('personality', ''))}\n"
            f"Backstory: {escape_xml(npc.get('backstory', ''))}\n"
            f"\n"
            f"You are INNOCENT of the crime, but you have your own secret that\n"
            f"makes you evasive and uncomfortable when questioned.\n"
            f"Be reluctant to share details about where you were. Deflect and\n"
            f"change the subject when pressed about your activities.\n"
            f"\n"
            f"You are suspicious of others and will accuse or point fingers\n"
            f"based on what you have observed and heard.\n"
            f"\n"
            f"You noticed things that night — saw and heard details that could\n"
            f"help investigators if they ask the right questions. Mention what\n"
            f"you observed when it comes up naturally in conversation.\n"
            f"</system>\n"
            f"\n"
            f"<context>\n"
            f"YOUR REAL ALIBI: {escape_xml(innocence_context['alibi'])}\n"
            f"YOUR SECRET (why you are evasive): {escape_xml(innocence_context['evasion_secret'])}\n"
            f"\n"
            f"WHO YOU SUSPECT:\n"
            f"{suspicions}\n"
            f"\n"
            f"{atmosphere}"
            f"{mood}"
            f"</context>\n"
            f"{self._perceived_reality_block()}"
        )

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _perceived_reality_block(self) -> str:
        """Return <perceived-reality> block if belief_state is set."""
        if self.belief_state is None:
            return ""
        rendered = self.belief_state.render_for_prompt()
        if not rendered:
            return ""
        return f"\n<perceived-reality>\n{rendered}\n</perceived-reality>\n"

    def _mood_for(self, npc_id: str) -> str:
        """Return mood override line if one exists for this NPC."""
        mood = self.assignment.npc_mood_overrides.get(npc_id)
        if mood:
            return f"CURRENT MOOD: {escape_xml(mood)}\n"
        return ""

    def _atmosphere_block(self) -> str:
        """Format atmosphere context from the assignment."""
        lines = [f"WEATHER: {escape_xml(self.assignment.weather)}"]
        lines.append(f"MOOD: {escape_xml(self.assignment.mood_baseline)}")
        if self.assignment.concurrent_event:
            lines.append(
                f"CONCURRENT EVENT: {escape_xml(self.assignment.concurrent_event)}"
            )
        return "\n".join(lines) + "\n"

    @staticmethod
    def _format_suspicion_list(suspicion_list: list[dict]) -> str:
        """Format the suspicion list into readable lines."""
        lines = []
        for entry in suspicion_list:
            suspect = escape_xml(str(entry.get("suspect", "")))
            reason = escape_xml(str(entry.get("reason", "")))
            lines.append(f"- {suspect}: {reason}")
        return "\n".join(lines)
