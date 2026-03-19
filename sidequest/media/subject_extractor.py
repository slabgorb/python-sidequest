"""SubjectExtractor — LLM-based subject extraction for the render pipeline.

Uses Claude API to extract structured visual subjects from narrative text,
producing richer StageCue data than regex rules alone.
"""

from __future__ import annotations

import asyncio
import json
import re
from typing import Any

from sidequest.renderer.models import RenderTier

VALID_TAGS = frozenset(
    {"combat", "magic", "special_effect", "character", "location", "atmosphere"}
)
VALID_MOODS = frozenset(
    {"ominous", "tense", "mystical", "dramatic", "melancholic", "atmospheric"}
)
_VALID_TIER_NAMES = {t.name for t in RenderTier}
_VALID_TIER_VALUES = {t.value for t in RenderTier}
_REQUIRED_FIELDS = {"subject", "tags", "tier", "mood"}

_PROMPT_TEMPLATE = (
    "Extract the visual subject from this narrative for image generation. "
    "Return ONLY valid JSON with these fields:\n"
    '- subject (str, ≤200 chars): visual description for image generation\n'
    "- tags (list of str from: combat, magic, special_effect, character, location, atmosphere)\n"
    "- tier (one of: {tiers})\n"
    "- mood (one of: ominous, tense, mystical, dramatic, melancholic, atmospheric)\n"
    "\nIf the narrative has no visual content, return {{\"subject\": null}}.\n"
    "\nNarrative: {narrative}"
)


class SubjectExtractor:
    """Extract structured visual subjects from narrative text via Claude API."""

    def __init__(self, client: Any = None) -> None:
        self._client = client

    async def extract(self, narrative: str) -> dict | None:
        """Extract visual subject from narrative text.

        Returns a dict with subject, tags, tier, mood — or None on failure.
        Never raises exceptions.
        """
        if not narrative or not narrative.strip():
            return None

        try:
            if self._client is None:
                from anthropic import AsyncAnthropic

                self._client = AsyncAnthropic()

            tier_names = ", ".join(t.name for t in RenderTier)
            prompt = _PROMPT_TEMPLATE.format(tiers=tier_names, narrative=narrative)

            response = await self._client.messages.create(
                model="claude-haiku-4-5-20251001",
                max_tokens=256,
                messages=[{"role": "user", "content": prompt}],
            )

            if not response.content:
                return None

            text = response.content[0].text

            # Handle markdown-wrapped JSON
            md_match = re.search(r"```(?:json)?\s*\n?(.*?)\n?```", text, re.DOTALL)
            if md_match:
                text = md_match.group(1)

            data = json.loads(text)

            # Validate required fields
            if not _REQUIRED_FIELDS.issubset(data.keys()):
                return None

            if data["subject"] is None:
                return None

            # Validate tier
            if data["tier"] not in _VALID_TIER_NAMES and data["tier"] not in _VALID_TIER_VALUES:
                return None

            # Validate mood
            if data["mood"] not in VALID_MOODS:
                return None

            # Truncate subject
            if len(data["subject"]) > 200:
                data["subject"] = data["subject"][:200]

            # Filter invalid tags
            data["tags"] = [t for t in data["tags"] if t in VALID_TAGS]

            return data

        except Exception:
            return None
