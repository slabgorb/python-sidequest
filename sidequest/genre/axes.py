"""Tone context composition — format_tone_context().

Story 26-3: Translates axis values into natural language [TONE] block
for prompt injection into game agents.
"""

from __future__ import annotations

from sidequest.genre.models import AxisDefinition, AxisValue


def format_tone_context(
    axis_values: list[AxisValue],
    axis_defs: list[AxisDefinition],
    modifiers: dict[str, dict[str, str]],
) -> str:
    """Compose a [TONE] prompt section from axis values and definitions.

    Not yet implemented — stub for RED phase.
    """
    raise NotImplementedError("format_tone_context not yet implemented")
