"""Session opener — cinematic entry composition via drop cap + dinkus + pull quote."""

from __future__ import annotations

from enum import Enum
from pathlib import Path

from pydantic import BaseModel

from sidequest.dinkus import DinkusResolver
from sidequest.drop_caps import DropCapResolver
from sidequest.game.narration_segment import Audience, NarrationSegment
from sidequest.genre.models import GenreTheme


class OpenerFormat(str, Enum):
    RECAP = "recap"
    COLD_OPEN = "cold_open"
    WISDOM_QUOTE = "wisdom_quote"


class OpenerResult(BaseModel):
    """Result of composing a session opener."""

    text: str
    format: OpenerFormat
    segments: list[NarrationSegment]


class SessionOpener:
    """Composes drop cap, dinkus, and pull quote into a cinematic session opener."""

    def __init__(self, *, pack_dir: Path, theme: GenreTheme) -> None:
        self.pack_dir = pack_dir
        self.theme = theme

        config = getattr(theme, "session_opener", None) or {}
        self.enabled = config.get("enabled", True)
        self.preferred_format = config.get("preferred_format", None)

        self._drop_cap_resolver = DropCapResolver.from_theme(
            pack_dir=pack_dir, theme=theme
        )
        self._dinkus_resolver = DinkusResolver.from_theme(
            pack_dir=pack_dir, theme=theme
        )

    def compose(
        self,
        *,
        narrative_history: list[dict] | None,
        location: str = "",
    ) -> OpenerResult | None:
        """Compose a session opener from narrative history. Returns None for new sessions."""
        if not self.enabled:
            return None

        if not narrative_history:
            return None

        # Select format based on history
        fmt = self._select_format(narrative_history)
        return self.compose_with_format(
            format=fmt,
            narrative_history=narrative_history,
            location=location,
        )

    def compose_with_format(
        self,
        *,
        format: OpenerFormat,
        narrative_history: list[dict],
        location: str = "",
        quote_text: str | None = None,
    ) -> OpenerResult | None:
        """Compose a session opener with an explicit format."""
        if format == OpenerFormat.RECAP:
            return self._compose_recap(narrative_history, location)
        elif format == OpenerFormat.COLD_OPEN:
            return self._compose_cold_open(narrative_history, location)
        elif format == OpenerFormat.WISDOM_QUOTE:
            return self._compose_wisdom_quote(narrative_history, location, quote_text)
        return None

    def _select_format(self, narrative_history: list[dict]) -> OpenerFormat:
        """Select opener format based on narrative history."""
        if self.preferred_format:
            try:
                return OpenerFormat(self.preferred_format)
            except ValueError:
                pass

        # Heuristic: many entries → recap, few → cold open
        if len(narrative_history) >= 3:
            return OpenerFormat.RECAP
        return OpenerFormat.COLD_OPEN

    def _compose_recap(
        self, history: list[dict], location: str
    ) -> OpenerResult:
        """Compose a recap-style opener."""
        descriptions = [
            e.get("description", "") for e in history if e.get("description")
        ]
        recap_text = "Previously, " + " ".join(descriptions[-3:])
        if location:
            recap_text += f" The scene resumes at {location}."

        segment = NarrationSegment(
            text=recap_text,
            audience=Audience.ALL,
            tags={"session_opener"},
        )

        # Apply drop cap
        self._drop_cap_resolver.maybe_apply(segment, trigger="session_open")
        # Apply dinkus ornament
        self._dinkus_resolver.maybe_apply(segment, trigger="session_open")

        return OpenerResult(
            text=recap_text,
            format=OpenerFormat.RECAP,
            segments=[segment],
        )

    def _compose_cold_open(
        self, history: list[dict], location: str
    ) -> OpenerResult:
        """Compose a cold open — drop into action with drop cap."""
        last = history[-1].get("description", "") if history else ""
        open_text = last if last else f"The scene unfolds at {location}."

        segment = NarrationSegment(
            text=open_text,
            audience=Audience.ALL,
            tags={"session_opener"},
        )

        # Apply drop cap — cold open is cinematic
        self._drop_cap_resolver.maybe_apply(segment, trigger="session_open")
        # Apply dinkus ornament
        self._dinkus_resolver.maybe_apply(segment, trigger="session_open")

        return OpenerResult(
            text=open_text,
            format=OpenerFormat.COLD_OPEN,
            segments=[segment],
        )

    def _compose_wisdom_quote(
        self,
        history: list[dict],
        location: str,
        quote_text: str | None,
    ) -> OpenerResult:
        """Compose a wisdom quote opener — epigraph from the last session."""
        if quote_text:
            text = quote_text
        else:
            # Extract a memorable line from history
            last = history[-1].get("description", "") if history else ""
            text = last if last else "The journey continues."

        segment = NarrationSegment(
            text=text,
            audience=Audience.ALL,
            tags={"session_opener"},
        )

        # Apply drop cap
        self._drop_cap_resolver.maybe_apply(segment, trigger="session_open")
        # Apply dinkus ornament
        self._dinkus_resolver.maybe_apply(segment, trigger="session_open")

        return OpenerResult(
            text=text,
            format=OpenerFormat.WISDOM_QUOTE,
            segments=[segment],
        )
