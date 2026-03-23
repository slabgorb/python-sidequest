"""MusicDirector — Claude-powered audio decision agent.

Uses Claude to analyze narrative context and produce intelligent audio
decisions (mood music + SFX), constrained to available AudioConfig entries.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
import uuid

from sidequest.audio.models import AudioCue, AudioLane, MoodCategory
from sidequest.game.state import GameState
from sidequest.genre.models import AudioConfig

logger = logging.getLogger(__name__)

# Valid mood strings that map to MoodCategory
_VALID_MOODS = {m.value for m in MoodCategory}

_RESPONSE_TIMEOUT = 30

_SYSTEM_PROMPT = (
    "You are a music director for a tabletop RPG. Analyze the narrative and "
    "return a JSON object with audio decisions.\n\n"
    "Set play:false for mundane narrative (routine exploration, skill checks, "
    "casual NPC banter). Set play:true only for dramatic moments (combat, "
    "major revelations, emotional beats, danger, discovery).\n\n"
    'Return ONLY valid JSON: {"play": bool, "mood": str|null, "intensity": float, '
    '"crossfade_ms": int, "sfx": [{"sfx_id": str}]}'
)

_DEFAULT_FADE_OUT_MS = 1500

# Regex to find JSON inside markdown ```json ... ``` fences
_JSON_FENCE_RE = re.compile(r"```(?:json)?\s*\n?(.*?)\n?\s*```", re.DOTALL)
# Regex to find a JSON object in freeform text
_JSON_OBJECT_RE = re.compile(r"\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}", re.DOTALL)


def _extract_json(raw: str) -> dict:
    """Extract and parse JSON from Claude's response, tolerating markdown fences and preamble.

    Tries in order:
    1. Direct json.loads (raw is already clean JSON)
    2. JSON inside markdown code fences (```json ... ```)
    3. First JSON object found in freeform text
    """
    if not raw or not raw.strip():
        raise ValueError("Empty response")

    # 1. Try direct parse
    try:
        data = json.loads(raw)
        if isinstance(data, dict):
            return data
    except (json.JSONDecodeError, TypeError):
        pass

    # 2. Try extracting from markdown code fences
    fence_match = _JSON_FENCE_RE.search(raw)
    if fence_match:
        try:
            data = json.loads(fence_match.group(1))
            if isinstance(data, dict):
                return data
        except (json.JSONDecodeError, TypeError):
            pass

    # 3. Try finding a JSON object in freeform text
    obj_match = _JSON_OBJECT_RE.search(raw)
    if obj_match:
        try:
            data = json.loads(obj_match.group(0))
            if isinstance(data, dict):
                return data
        except (json.JSONDecodeError, TypeError):
            pass

    raise ValueError("No valid JSON object found in response")


class MusicDirector:
    """Claude-powered agent that interprets narrative into audio cues."""

    def __init__(
        self, audio_config: AudioConfig, *, mood_cooldown_turns: int = 3
    ) -> None:
        self.audio_config = audio_config
        self.mood_history: list[MoodCategory] = []
        self.session_id: str = str(uuid.uuid4())
        self._session_started: bool = False
        self.mood_cooldown_turns: int = mood_cooldown_turns
        self.mood_last_played: dict[str, int] = {}
        self.turn_count: int = 0

    async def interpret(self, narrative: str, game_state: GameState) -> list[AudioCue]:
        """Analyze narrative text and return audio cues for the mixer."""
        if not narrative or not narrative.strip():
            return []

        self.turn_count += 1

        try:
            raw = await self._call_claude(narrative, game_state)
        except Exception:
            logger.exception("Claude subprocess error in MusicDirector")
            return []

        try:
            data = _extract_json(raw)
        except (json.JSONDecodeError, TypeError, ValueError):
            logger.warning("MusicDirector received malformed JSON from Claude")
            logger.debug("Raw Claude response: %s", raw)
            return []

        return self._parse_response(data)

    def _parse_response(self, data: dict) -> list[AudioCue]:
        """Convert Claude's structured response into validated AudioCues."""
        if not isinstance(data, dict):
            return []

        cues: list[AudioCue] = []
        should_play = data.get("play", True)

        # Parse mood / music cue
        mood_str = data.get("mood")
        if (
            should_play
            and mood_str
            and mood_str in _VALID_MOODS
            and mood_str in self.audio_config.mood_tracks
        ):
            mood = MoodCategory(mood_str)

            # Per-mood cooldown check
            last_turn = self.mood_last_played.get(mood_str)
            if last_turn is not None and (self.turn_count - last_turn) <= self.mood_cooldown_turns:
                # Same mood within cooldown window — suppress
                pass
            else:
                intensity = max(0.0, min(1.0, float(data.get("intensity", 0.5))))
                crossfade_ms = max(0, int(data.get("crossfade_ms", 3000)))
                cues.append(
                    AudioCue(
                        lane=AudioLane.MUSIC,
                        mood=mood,
                        intensity=intensity,
                        crossfade_ms=crossfade_ms,
                    )
                )
                # Reset cooldown for all other moods on mood change
                if self.mood_history and self.mood_history[-1] != mood:
                    self.mood_last_played.clear()
                self.mood_last_played[mood_str] = self.turn_count

                self.mood_history.append(mood)
                if len(self.mood_history) > 10:
                    self.mood_history = self.mood_history[-10:]

        elif not should_play and self.mood_history:
            # Music is playing but Claude says don't play — emit FADE_OUT
            cues.append(
                AudioCue(
                    lane=AudioLane.MUSIC,
                    mood=None,
                    fade_out_ms=_DEFAULT_FADE_OUT_MS,
                    metadata={"fade_out": True},
                )
            )

        # Parse SFX cues (unaffected by play:false)
        for sfx_entry in data.get("sfx", []):
            sfx_id = sfx_entry.get("sfx_id") if isinstance(sfx_entry, dict) else None
            if sfx_id and sfx_id in self.audio_config.sfx_library:
                cues.append(
                    AudioCue(
                        lane=AudioLane.SFX,
                        sfx_id=sfx_id,
                    )
                )

        return cues

    async def _call_claude(self, narrative: str, game_state: GameState) -> str:
        """Call claude -p subprocess with narrative context. Returns raw JSON string."""
        history_str = (
            ", ".join(m.value for m in self.mood_history)
            if self.mood_history
            else "none"
        )

        prompt = (
            f"Analyze this narrative and return a JSON object with audio decisions.\n\n"
            f"Narrative: {narrative}\n\n"
            f"Location: {game_state.location}\n"
            f"Time: {game_state.time_of_day}\n"
            f"Recent mood history: {history_str}\n\n"
            f"Available moods: {list(self.audio_config.mood_tracks.keys())}\n"
            f"Available SFX: {list(self.audio_config.sfx_library.keys())}\n\n"
            f'Return ONLY valid JSON: {{"play": bool, "mood": str|null, "intensity": float, '
            f'"crossfade_ms": int, "sfx": [{{"sfx_id": str}}]}}'
        )

        if not self._session_started:
            cmd = [
                "claude",
                "--setting-sources", "user",
                "-p",
                prompt,
                "--system-prompt",
                _SYSTEM_PROMPT,
                "--session-id",
                self.session_id,
                "--output-format",
                "json",
                "--model", "sonnet",
                "--permission-mode",
                "bypassPermissions",
            ]
            is_first_call = True
        else:
            cmd = [
                "claude",
                "--setting-sources", "user",
                "-p",
                prompt,
                "--resume",
                self.session_id,
                "--output-format",
                "json",
                "--model", "sonnet",
                "--permission-mode",
                "bypassPermissions",
            ]
            is_first_call = False

        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await asyncio.wait_for(
            proc.communicate(), timeout=_RESPONSE_TIMEOUT
        )

        if is_first_call:
            self._session_started = True

        if proc.returncode != 0:
            logger.warning(
                "claude -p exited with code %d: %s",
                proc.returncode,
                stderr.decode(errors="replace"),
            )
            raise RuntimeError(f"claude -p failed with exit code {proc.returncode}")

        try:
            envelope = json.loads(stdout)
            return envelope["result"]
        except (json.JSONDecodeError, KeyError, TypeError):
            logger.warning("MusicDirector: claude -p returned unparseable envelope")
            return "{}"
