# TODO(wiring-audit): verify superseded by CharacterBuilder, candidate for removal
"""Guided Creation Agent — conversational character building.

Story 18-13: Drives back-and-forth character creation dialogue via claude
subprocess. System proposes concepts based on genre pack scenes, player reacts
and adjusts. Agent maps conversational choices to nearest CharCreationScene
choices and applies mechanical_effects.

Uses claude -p subprocess pattern per project conventions.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re

from pydantic import BaseModel, Field

from sidequest.game.character_builder import CharacterBuilder, BuilderState
from sidequest.genre.models import CharCreationScene, GenrePack

logger = logging.getLogger(__name__)

_RESPONSE_TIMEOUT = 60

# ---------------------------------------------------------------------------
# Result model
# ---------------------------------------------------------------------------


class GuidedTurnResult(BaseModel):
    """Structured result from a single guided creation turn."""

    scene_id: str = ""
    mapped_choice_index: int = -1
    dialogue: str = ""
    personality_notes: str = ""
    confidence: float = 0.0


# ---------------------------------------------------------------------------
# JSON extraction (mirrors freeform_creator pattern)
# ---------------------------------------------------------------------------

_JSON_FENCE_RE = re.compile(r"```(?:json)?\s*\n?(.*?)\n?\s*```", re.DOTALL)
_JSON_OBJECT_RE = re.compile(r"\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}", re.DOTALL)


def _extract_json(raw: str) -> dict:
    """Extract and parse JSON from Claude's response."""
    if not raw or not raw.strip():
        raise ValueError("Empty response")

    try:
        data = json.loads(raw)
        if isinstance(data, dict):
            return data
    except (json.JSONDecodeError, TypeError):
        pass

    fence_match = _JSON_FENCE_RE.search(raw)
    if fence_match:
        try:
            data = json.loads(fence_match.group(1))
            if isinstance(data, dict):
                return data
        except (json.JSONDecodeError, TypeError):
            pass

    obj_match = _JSON_OBJECT_RE.search(raw)
    if obj_match:
        try:
            data = json.loads(obj_match.group(0))
            if isinstance(data, dict):
                return data
        except (json.JSONDecodeError, TypeError):
            pass

    raise ValueError("No valid JSON object found in response")


# ---------------------------------------------------------------------------
# System prompt builder
# ---------------------------------------------------------------------------


def _build_system_prompt(
    genre_pack: GenrePack,
    scene: CharCreationScene,
    conversation_history: list[dict[str, str]],
) -> str:
    """Build the system prompt with scene data, lore, and conversation context."""
    lore = genre_pack.lore

    # Scene choices block
    choices_block = ""
    if scene.choices:
        choice_lines = []
        for i, choice in enumerate(scene.choices):
            effects_str = json.dumps(choice.mechanical_effects) if choice.mechanical_effects else "{}"
            choice_lines.append(
                f"  {i}: \"{choice.label}\" — {choice.description} (effects: {effects_str})"
            )
        choices_block = (
            f"## Current Scene Choices\n"
            + "\n".join(choice_lines)
        )
    else:
        choices_block = "## Current Scene\nThis is a freeform scene with no predefined choices."

    # Conversation history block
    history_block = ""
    if conversation_history:
        history_lines = []
        for turn in conversation_history:
            history_lines.append(f"Player: {turn['player']}")
            history_lines.append(f"Guide: {turn['guide']}")
        history_block = f"## Conversation So Far\n" + "\n".join(history_lines) + "\n"

    freeform_note = ""
    if not scene.choices:
        freeform_note = (
            "\nThis scene has no predefined choices. Set mapped_choice_index to -1 "
            "and focus on extracting personality from the player's response.\n"
        )

    return (
        f"You are a character creation guide for a tabletop RPG set in {lore.world_name}.\n"
        f"{lore.setting_anchor}\n\n"
        f"## World Lore\n"
        f"{lore.history}\n"
        f"Geography: {lore.geography}\n\n"
        f"## Current Scene: {scene.title}\n"
        f"{scene.narration}\n\n"
        f"{choices_block}\n\n"
        f"{history_block}"
        f"{freeform_note}"
        "## Your Task\n"
        "Given the player's message, return a JSON object:\n"
        "{\n"
        f'  "scene_id": "{scene.id}",\n'
        '  "mapped_choice_index": <index of the closest matching choice, or -1 for freeform>,\n'
        '  "dialogue": "<your conversational response to the player>",\n'
        '  "personality_notes": "<personality traits you observed in the player\'s response>",\n'
        '  "confidence": <0.0-1.0 confidence in your choice mapping>\n'
        "}\n\n"
        "Rules:\n"
        "- mapped_choice_index MUST be a valid index into the choices list, or -1 for freeform scenes.\n"
        "- dialogue should be warm, in-character, and guide the player through creation.\n"
        "- personality_notes should capture any personality hints from the player's words.\n"
        "Return ONLY valid JSON."
    )


# ---------------------------------------------------------------------------
# GuidedCreator agent
# ---------------------------------------------------------------------------


class GuidedCreator:
    """Agent that drives conversational character creation through genre scenes."""

    def __init__(self, *, genre_pack: GenrePack, builder: CharacterBuilder) -> None:
        self.genre_pack = genre_pack
        self.builder = builder
        self._conversation_history: list[dict[str, str]] = []

    def get_greeting(self) -> str:
        """Generate an opening greeting based on the first scene."""
        scene = self.builder.current_scene
        if scene is None:
            return "Welcome, adventurer. Let us shape your story together."

        greeting = (
            f"Welcome to {self.genre_pack.lore.world_name}. "
            f"{scene.narration} {scene.title}"
        )

        if scene.choices:
            options = ", ".join(c.label for c in scene.choices)
            greeting += f" Perhaps you're from: {options}. Or tell me in your own words."

        return greeting

    @property
    def is_complete(self) -> bool:
        """Whether all scenes have been processed."""
        return self.builder.state in (BuilderState.CONFIRMATION, BuilderState.COMPLETE)

    async def run_turn(self, player_message: str) -> GuidedTurnResult:
        """Process one turn of guided character creation dialogue."""
        scene = self.builder.current_scene
        if scene is None:
            return GuidedTurnResult(
                dialogue="Your character's story is complete.",
                confidence=1.0,
            )

        try:
            raw_data = await self._call_claude(player_message, scene)
        except Exception:
            logger.exception("Claude subprocess error in GuidedCreator")
            return self._apply_fallback(player_message, scene)

        if raw_data is None:
            return self._apply_fallback(player_message, scene)

        result = self._parse_response(raw_data, scene)

        # Apply to builder
        self._apply_to_builder(result, player_message, scene)

        # Record conversation history
        self._conversation_history.append({
            "player": player_message,
            "guide": result.dialogue,
        })

        return result

    async def _call_claude(
        self, player_message: str, scene: CharCreationScene
    ) -> dict | None:
        """Call claude -p subprocess and return parsed response dict."""
        system_prompt = _build_system_prompt(
            self.genre_pack, scene, self._conversation_history
        )

        cmd = [
            "claude",
            "--setting-sources", "user",
            "-p",
            player_message,
            "--system-prompt",
            system_prompt,
            "--output-format",
            "json",
            "--model", "sonnet",
            "--permission-mode",
            "bypassPermissions",
        ]

        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await asyncio.wait_for(
                proc.communicate(), timeout=_RESPONSE_TIMEOUT
            )
        except asyncio.TimeoutError:
            logger.warning("GuidedCreator: claude -p timed out")
            raise

        if proc.returncode != 0:
            logger.warning(
                "claude -p exited with code %d: %s",
                proc.returncode,
                stderr.decode(errors="replace"),
            )
            return None

        try:
            envelope = json.loads(stdout)
            result_str = envelope.get("result", "")
            return _extract_json(result_str)
        except (json.JSONDecodeError, KeyError, TypeError, ValueError):
            logger.warning("GuidedCreator: unparseable response from claude -p")
            return None

    def _parse_response(
        self, data: dict, scene: CharCreationScene
    ) -> GuidedTurnResult:
        """Parse Claude's response into a GuidedTurnResult, clamping bounds."""
        mapped_index = data.get("mapped_choice_index", 0)

        # Clamp to valid range for scenes with choices
        if scene.choices:
            if mapped_index < 0 or mapped_index >= len(scene.choices):
                mapped_index = 0
        else:
            mapped_index = -1

        return GuidedTurnResult(
            scene_id=data.get("scene_id", scene.id),
            mapped_choice_index=mapped_index,
            dialogue=data.get("dialogue", ""),
            personality_notes=data.get("personality_notes", ""),
            confidence=max(0.0, min(1.0, float(data.get("confidence", 0.5)))),
        )

    def _apply_to_builder(
        self,
        result: GuidedTurnResult,
        player_message: str,
        scene: CharCreationScene,
    ) -> None:
        """Apply the turn result to the CharacterBuilder."""
        # Add personality notes
        if result.personality_notes:
            self.builder.personality_fragments.append(result.personality_notes)

        # Add player message as backstory
        if player_message.strip():
            self.builder.backstory_fragments.append(player_message)

        if scene.choices and result.mapped_choice_index >= 0:
            # Scene with choices — use apply_choice
            self.builder.apply_choice(result.mapped_choice_index)
        else:
            # Freeform scene — use apply_freeform
            self.builder.apply_freeform(player_message or "No response")

    def _apply_fallback(
        self, player_message: str, scene: CharCreationScene
    ) -> GuidedTurnResult:
        """Build a fallback result when Claude fails, applying default choice."""
        if scene.choices:
            mapped_index = 0
            dialogue = (
                f"I see you have something in mind. "
                f"Let me suggest: {scene.choices[0].label} — {scene.choices[0].description}."
            )
        else:
            mapped_index = -1
            dialogue = "Tell me more about your character's personality and background."

        result = GuidedTurnResult(
            scene_id=scene.id,
            mapped_choice_index=mapped_index,
            dialogue=dialogue,
            personality_notes="",
            confidence=0.0,
        )

        # Apply fallback to builder
        self._apply_to_builder(result, player_message, scene)

        self._conversation_history.append({
            "player": player_message,
            "guide": result.dialogue,
        })

        return result
