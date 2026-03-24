"""Action preprocessor — cleans STT transcripts and reframes per viewer.

Story 57-37: A haiku-class LLM preprocessor takes raw speech-to-text,
removes disfluencies, and produces three perspective versions:
  - you: second-person for the acting player
  - named: third-person for other players
  - intent: neutral cleaned version for the narrator
"""

from __future__ import annotations

import asyncio
import json
import logging
from dataclasses import dataclass

log = logging.getLogger(__name__)

PREPROCESSOR_PROMPT = """\
You are a transcript cleaner for a tabletop RPG. You receive raw speech-to-text \
of a player action and their character name.

Character name: {name}
Raw transcript: {raw}

Rules:
- Remove filler words (uh, um, like, you know, I guess, I mean)
- Remove false starts and repetitions
- Convert to complete sentences
- Handle mixed action and dialogue: wrap spoken words in quotes, clean framing \
verbs ("I'm like" → says, "I go" → goes/say)
- Preserve dialogue words EXACTLY — do not clean up what the character says \
in-character
- Do NOT add any detail not in the original
- Do NOT add adjectives, adverbs, or emotions
- Do NOT interpret or elaborate
- Keep it plain and short

Output ONLY a JSON object with these three keys:
{{"you": "You ...", "named": "{name} ...", "intent": "..."}}

- "you": second-person version for the acting player
- "named": third-person version using the character name
- "intent": neutral cleaned version (no pronouns, just the action)
"""


@dataclass
class PreprocessedAction:
    """Three perspective versions of a cleaned player action."""

    you: str
    named: str
    intent: str


class ActionPreprocessor:
    """Cleans raw STT transcripts via haiku and produces perspective variants."""

    def preprocess(self, raw_text: str, character_name: str) -> PreprocessedAction:
        """Clean raw transcript and return three perspective versions.

        Falls back to raw input passthrough if the LLM call fails.
        """
        prompt = PREPROCESSOR_PROMPT.format(name=character_name, raw=raw_text)

        try:
            response = self._call_claude(prompt)
            return self._parse_response(response, raw_text, character_name)
        except Exception as exc:
            log.warning("FALLBACK: action preprocessor failed, using raw input: %s", exc)
            return self._passthrough(raw_text, character_name)

    def _call_claude(self, prompt: str) -> str:
        """Call haiku via claude -p subprocess. Mocked in tests."""
        async def _run() -> str:
            proc = await asyncio.create_subprocess_exec(
                "claude",
                "--setting-sources", "user",
                "-p", prompt,
                "--output-format", "json",
                "--model", "haiku",
                "--permission-mode", "bypassPermissions",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=15)
            if proc.returncode != 0:
                raise RuntimeError(f"claude -p failed with exit code {proc.returncode}")
            envelope = json.loads(stdout)
            return envelope["result"]

        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            loop = None

        if loop is not None and loop.is_running():
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                return pool.submit(asyncio.run, _run()).result()
        else:
            return asyncio.run(_run())

    def _parse_response(
        self, response: str, raw_text: str, character_name: str
    ) -> PreprocessedAction:
        """Parse LLM JSON response, falling back to passthrough on failure."""
        try:
            data = json.loads(response)
        except (json.JSONDecodeError, TypeError):
            log.warning("FALLBACK: preprocessor response not valid JSON")
            return self._passthrough(raw_text, character_name)

        if not isinstance(data, dict):
            return self._passthrough(raw_text, character_name)

        you = data.get("you", "")
        named = data.get("named", "")
        intent = data.get("intent", "")

        # If any key is missing, fill from raw input
        if not you:
            you = f"You {self._strip_first_person(raw_text)}"
        if not named:
            named = f"{character_name} {self._strip_first_person(raw_text)}"
        if not intent:
            intent = raw_text

        return PreprocessedAction(you=you, named=named, intent=intent)

    @staticmethod
    def _strip_first_person(text: str) -> str:
        """Remove leading 'I ' from text if present."""
        for prefix in ("I ", "i "):
            if text.startswith(prefix):
                return text[len(prefix):]
        return text

    @classmethod
    def _passthrough(cls, raw_text: str, character_name: str) -> PreprocessedAction:
        """Build a passthrough result from raw input when LLM fails."""
        stripped = cls._strip_first_person(raw_text)
        return PreprocessedAction(
            you=f"You {stripped}",
            named=f"{character_name} {stripped}",
            intent=raw_text,
        )
