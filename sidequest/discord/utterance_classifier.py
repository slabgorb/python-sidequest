"""Three-tier utterance classification.

Story 33-7: Classifies voice transcripts as GAME_ACTION, META_REACTION,
or OFF_TOPIC using Claude CLI subprocess. Only GAME_ACTION utterances
proceed to the orchestrator.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
from enum import Enum

from pydantic import BaseModel

from sidequest.discord.transcript_router import Transcript

logger = logging.getLogger(__name__)

_RESPONSE_TIMEOUT = 15

_SYSTEM_PROMPT = (
    "You are an AI Dungeon Master's assistant. Given a batch of player "
    "utterances from a tabletop RPG session, classify each as:\n"
    "- GAME_ACTION: A player directing their character to do something in the game\n"
    "- META_REACTION: A player reacting to the game experience "
    "(excitement, comments about visuals, etc.)\n"
    "- OFF_TOPIC: Conversation unrelated to the game\n\n"
    "Respond with ONLY a JSON array: "
    '[{"index": 1, "tier": "GAME_ACTION"}, ...]'
)

# Regex to find JSON inside markdown fences
_JSON_FENCE_RE = re.compile(r"```(?:json)?\s*\n?(.*?)\n?\s*```", re.DOTALL)
# Regex to find a JSON array in freeform text
_JSON_ARRAY_RE = re.compile(r"\[.*\]", re.DOTALL)


class UtteranceTier(str, Enum):
    """Classification tier for a player utterance."""

    GAME_ACTION = "GAME_ACTION"
    META_REACTION = "META_REACTION"
    OFF_TOPIC = "OFF_TOPIC"


class ClassifiedUtterance(BaseModel):
    """A transcript with its classification tier attached."""

    transcript: Transcript
    tier: UtteranceTier
    character_name: str | None = None


class UtteranceClassifier:
    """LLM-based three-tier utterance classifier.

    Uses Claude CLI subprocess to classify batches of transcripts.
    Falls back to GAME_ACTION on any error.

    Args:
        resolve_character: Callable mapping user_id -> character name.
    """

    def __init__(self, resolve_character=None) -> None:
        self._resolve_character = resolve_character

    async def classify(
        self,
        transcripts: list[Transcript],
        game_context: str = "",
    ) -> list[ClassifiedUtterance]:
        """Classify a batch of transcripts in a single LLM call.

        Args:
            transcripts: List of transcripts to classify.
            game_context: Brief description of the current scene.

        Returns:
            List of ClassifiedUtterance with tiers assigned.
        """
        if not transcripts:
            return []

        # Build utterance lines for the prompt
        lines = []
        for i, t in enumerate(transcripts, 1):
            char_name = self._get_character_name(t.user_id)
            lines.append(f'{i}. {char_name}: "{t.text}"')

        utterances_block = "\n".join(lines)
        prompt = (
            f"Current game context: {game_context or 'A tabletop RPG session'}\n\n"
            f"Utterances:\n{utterances_block}\n\n"
            f"Classify each utterance. Respond with ONLY JSON."
        )

        try:
            raw = await self._call_claude(prompt)
            tiers = self._parse_response(raw, len(transcripts))
        except Exception:
            logger.warning(
                "Utterance classification failed — defaulting all to GAME_ACTION",
                exc_info=True,
            )
            tiers = [UtteranceTier.GAME_ACTION] * len(transcripts)

        results = []
        for t, tier in zip(transcripts, tiers):
            char_name = self._get_character_name(t.user_id)
            results.append(
                ClassifiedUtterance(
                    transcript=t,
                    tier=tier,
                    character_name=char_name,
                )
            )

        return results

    def _get_character_name(self, user_id: int) -> str:
        """Resolve user ID to character name, fallback to 'Player'."""
        if self._resolve_character is not None:
            name = self._resolve_character(user_id)
            if name:
                return name
        return f"Player {user_id}"

    def _parse_response(
        self, raw: str, expected_count: int
    ) -> list[UtteranceTier]:
        """Parse Claude's JSON response into a list of tiers."""
        data = self._extract_json_array(raw)

        tier_map: dict[int, UtteranceTier] = {}
        for entry in data:
            if not isinstance(entry, dict):
                continue
            idx = entry.get("index")
            tier_str = entry.get("tier", "").upper()
            if idx is not None and tier_str in UtteranceTier.__members__:
                tier_map[int(idx)] = UtteranceTier(tier_str)

        # Build result list, defaulting missing entries to GAME_ACTION
        return [
            tier_map.get(i, UtteranceTier.GAME_ACTION)
            for i in range(1, expected_count + 1)
        ]

    @staticmethod
    def _extract_json_array(raw: str) -> list:
        """Extract a JSON array from Claude's response."""
        if not raw or not raw.strip():
            raise ValueError("Empty response")

        # 1. Direct parse
        try:
            data = json.loads(raw)
            if isinstance(data, list):
                return data
        except (json.JSONDecodeError, TypeError):
            pass

        # 2. Markdown fences
        fence_match = _JSON_FENCE_RE.search(raw)
        if fence_match:
            try:
                data = json.loads(fence_match.group(1))
                if isinstance(data, list):
                    return data
            except (json.JSONDecodeError, TypeError):
                pass

        # 3. Find array in text
        arr_match = _JSON_ARRAY_RE.search(raw)
        if arr_match:
            try:
                data = json.loads(arr_match.group(0))
                if isinstance(data, list):
                    return data
            except (json.JSONDecodeError, TypeError):
                pass

        raise ValueError("No valid JSON array found in response")

    async def _call_claude(self, prompt: str) -> str:
        """Call claude -p subprocess for classification."""
        cmd = [
            "claude",
            "--setting-sources", "user",
            "-p",
            prompt,
            "--system-prompt",
            _SYSTEM_PROMPT,
            "--output-format",
            "json",
            "--permission-mode",
            "bypassPermissions",
        ]

        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await asyncio.wait_for(
            proc.communicate(), timeout=_RESPONSE_TIMEOUT
        )

        if proc.returncode != 0:
            logger.warning(
                "claude -p exited with code %d: %s",
                proc.returncode,
                stderr.decode(errors="replace"),
            )
            raise RuntimeError(f"claude -p failed with exit code {proc.returncode}")

        raw = stdout.decode(errors="replace").strip()

        # Handle JSON-wrapped output from --output-format json
        try:
            wrapper = json.loads(raw)
            if isinstance(wrapper, dict) and "result" in wrapper:
                return wrapper["result"]
        except (json.JSONDecodeError, TypeError):
            pass

        return raw
