"""Pre-resolve genre pack config into concrete prompt content.

Story 27-8: Agents receive resolved content, not options.
ConfigResolver takes a GenrePack and produces a frozen ResolvedConfig
snapshot with tone, rules, and voice directives pre-baked per agent.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Callable

if TYPE_CHECKING:
    from sidequest.genre.models import AxisValue, GenrePack

_VALID_AGENTS = frozenset({"narrator", "combat", "npc", "world_state", "chase"})


@dataclass(frozen=True)
class ResolvedConfig:
    """Immutable snapshot of resolved genre config for all agents."""

    _tones: dict[str, str] = field(default_factory=dict)
    _rules: dict[str, str] = field(default_factory=dict)
    voice_directive: str = ""
    pacing_threshold: int = 3
    theme: Any = None
    routing_config: Any = None
    _tone_formatter: Callable[..., str] | None = None

    def tone_for(self, agent: str) -> str:
        if agent not in _VALID_AGENTS:
            raise ValueError(f"unknown agent: {agent}")
        return self._tones.get(agent, "")

    def rules_for(self, agent: str) -> str:
        if agent not in _VALID_AGENTS:
            raise ValueError(f"unknown agent: {agent}")
        return self._rules.get(agent, "")

    def format_tone(self, axis_values: list[AxisValue]) -> str:
        if self._tone_formatter is None:
            return ""
        return self._tone_formatter(axis_values)


class ConfigResolver:
    """Resolves a GenrePack into a frozen ResolvedConfig."""

    def __init__(self, genre_pack: GenrePack | None) -> None:
        self._pack = genre_pack

    def resolve(self, *, axis_values: list[AxisValue] | None = None) -> ResolvedConfig:
        if self._pack is None:
            return ResolvedConfig()

        tones = self._resolve_tones(axis_values)
        rules = self._resolve_rules()
        voice = self._resolve_voice()
        pacing = getattr(self._pack, "pacing_threshold", 3) or 3
        theme = self._pack.theme
        routing = self._pack.intent_routing
        tone_formatter = self._build_tone_formatter()

        return ResolvedConfig(
            _tones=dict(tones),
            _rules=dict(rules),
            voice_directive=voice,
            pacing_threshold=pacing,
            theme=theme,
            routing_config=routing,
            _tone_formatter=tone_formatter,
        )

    def _build_tone_formatter(self) -> Callable[..., str] | None:
        pack = self._pack
        assert pack is not None
        if pack.axes is None:
            return None
        from sidequest.genre.axes import make_tone_formatter

        return make_tone_formatter(pack.axes.definitions, pack.axes.modifiers)

    def _resolve_tones(self, axis_values: list[AxisValue] | None) -> dict[str, str]:
        pack = self._pack
        assert pack is not None
        tones: dict[str, str] = {}
        for agent in _VALID_AGENTS:
            base = getattr(pack.prompts, agent, "") or ""
            axis_text = self._resolve_axis_modifiers(axis_values) if axis_values else ""
            if axis_text:
                tones[agent] = f"{base}\n{axis_text}" if base else axis_text
            else:
                tones[agent] = base
        return tones

    def _resolve_axis_modifiers(self, axis_values: list[AxisValue] | None) -> str:
        if not axis_values:
            return ""
        pack = self._pack
        assert pack is not None
        axes_cfg = pack.axes
        if axes_cfg is None:
            return ""

        from sidequest.genre.axes import make_tone_formatter

        formatter = make_tone_formatter(axes_cfg.definitions, axes_cfg.modifiers)
        return formatter(axis_values)

    def _resolve_rules(self) -> dict[str, str]:
        pack = self._pack
        assert pack is not None
        from sidequest.prompt_composer import PromptComposer

        composer = PromptComposer(pack)
        rules: dict[str, str] = {}
        for agent in _VALID_AGENTS:
            tier = composer.get_agent_rules(agent)
            lines: list[str] = []
            for r in tier.firm:
                lines.append(f"- {r.name}: {r.text}")
            for r in tier.coherence:
                lines.append(f"- {r.name}: {r.text}")
            rules[agent] = "\n".join(lines)
        return rules

    def _resolve_voice(self) -> str:
        pack = self._pack
        assert pack is not None
        world = pack.lore.world_name or "the world"
        magic = pack.rules.magic_level or "standard"
        return f"You are narrating in {world}, a {magic}-magic setting."
