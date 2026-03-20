"""Tests for LLM-assisted hook refinement.

Story 21-7: LLM-assisted hook refinement (5pts)

Acceptance criteria:
  AC1: HookRefiner class accepts character with raw hooks, produces polished versions via Claude
  AC2: Hook refiner preserves hook type and semantic intent, only rephrases text
  AC3: Integration point in CharacterBuilder.finish() — gate behind refine_hooks in genre config
  AC4: Uses claude -p (persistent session) for consistent refinement style
  AC5: Update low_fantasy genre pack with refine_hooks: false (off by default)
  AC6: All acceptance criteria have test coverage before implementation
"""

import asyncio
import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from sidequest.game.character import Character, HookType, NarrativeHook
from sidequest.game.character_builder import BuilderState, CharacterBuilder
from sidequest.genre.models import (
    CharCreationChoice,
    CharCreationScene,
    GenrePack,
    Lore,
    PackMeta,
    PromptExtensions,
    RulesConfig,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


def _make_hooks() -> list[NarrativeHook]:
    """Sample raw hooks — player-authored, unpolished text."""
    return [
        NarrativeHook(
            type=HookType.ORIGIN,
            source_scene="origins",
            text="i grew up on a farm it was boring",
            mechanical_key="race_hint",
        ),
        NarrativeHook(
            type=HookType.WOUND,
            source_scene="past",
            text="my brother died and i never got over it",
            mechanical_key="freeform",
        ),
        NarrativeHook(
            type=HookType.GOAL,
            source_scene="the_road",
            text="i want to find the magic sword that was stolen",
            mechanical_key="goals",
        ),
    ]


def _make_character(hooks: list[NarrativeHook] | None = None) -> Character:
    """Build a character with raw hooks for refinement testing."""
    return Character(
        name="Gareth",
        hooks=hooks if hooks is not None else _make_hooks(),
    )


def _refiner_genre_pack(
    refine_hooks: bool = True,
    scenes: list[CharCreationScene] | None = None,
) -> GenrePack:
    """Genre pack with refine_hooks config for testing."""
    if scenes is None:
        scenes = [
            CharCreationScene(
                id="origins",
                title="Origins",
                narration="Where do you come from?",
                choices=[
                    CharCreationChoice(
                        label="Farm",
                        description="You grew up on a farm.",
                        mechanical_effects={"race_hint": "Human"},
                    ),
                ],
            ),
            CharCreationScene(
                id="confirmation",
                title="Confirm",
                narration="Done.",
                choices=[],
                allows_freeform=False,
            ),
        ]
    pack = GenrePack(
        meta=PackMeta(name="refiner_test", version="1.0.0", description="Test"),
        lore=Lore(world_name="Testland"),
        rules=RulesConfig(),
        prompts=PromptExtensions(),
        char_creation=scenes,
        refine_hooks=refine_hooks,
    )
    return pack


def _mock_claude_response(refined_hooks: list[dict]) -> MagicMock:
    """Create a mock subprocess that returns refined hooks as JSON."""
    envelope = {"result": json.dumps(refined_hooks)}
    mock_proc = AsyncMock()
    mock_proc.communicate = AsyncMock(
        return_value=(json.dumps(envelope).encode(), b"")
    )
    mock_proc.returncode = 0
    return mock_proc


# ---------------------------------------------------------------------------
# AC1: HookRefiner class — accepts character, produces polished hooks
# ---------------------------------------------------------------------------


class TestHookRefinerClass:
    """HookRefiner should exist and accept a character with raw hooks."""

    def test_hook_refiner_importable(self) -> None:
        """HookRefiner class should be importable from sidequest.agents."""
        from sidequest.agents.hook_refiner import HookRefiner

        assert HookRefiner is not None

    def test_hook_refiner_accepts_hooks_and_genre_pack(self) -> None:
        """HookRefiner constructor takes hooks list and genre_pack."""
        from sidequest.agents.hook_refiner import HookRefiner

        hooks = _make_hooks()
        pack = _refiner_genre_pack()
        refiner = HookRefiner(hooks=hooks, genre_pack=pack)
        assert refiner.hooks == hooks

    def test_refine_returns_list_of_narrative_hooks(self) -> None:
        """refine() should return a list of NarrativeHook objects."""
        from sidequest.agents.hook_refiner import HookRefiner

        hooks = _make_hooks()
        pack = _refiner_genre_pack()
        refiner = HookRefiner(hooks=hooks, genre_pack=pack)

        refined_data = [
            {
                "type": h.type.value,
                "source_scene": h.source_scene,
                "text": f"Polished: {h.text}",
                "mechanical_key": h.mechanical_key,
            }
            for h in hooks
        ]
        mock_proc = _mock_claude_response(refined_data)

        with patch("asyncio.create_subprocess_exec", return_value=mock_proc):
            result = asyncio.get_event_loop().run_until_complete(refiner.refine())

        assert isinstance(result, list)
        assert all(isinstance(h, NarrativeHook) for h in result)

    def test_refine_returns_same_count_as_input(self) -> None:
        """refine() should return exactly as many hooks as were provided."""
        from sidequest.agents.hook_refiner import HookRefiner

        hooks = _make_hooks()
        pack = _refiner_genre_pack()
        refiner = HookRefiner(hooks=hooks, genre_pack=pack)

        refined_data = [
            {
                "type": h.type.value,
                "source_scene": h.source_scene,
                "text": f"Polished: {h.text}",
                "mechanical_key": h.mechanical_key,
            }
            for h in hooks
        ]
        mock_proc = _mock_claude_response(refined_data)

        with patch("asyncio.create_subprocess_exec", return_value=mock_proc):
            result = asyncio.get_event_loop().run_until_complete(refiner.refine())

        assert len(result) == len(hooks)

    def test_refine_with_empty_hooks_returns_empty(self) -> None:
        """refine() with no hooks should return empty list without calling Claude."""
        from sidequest.agents.hook_refiner import HookRefiner

        pack = _refiner_genre_pack()
        refiner = HookRefiner(hooks=[], genre_pack=pack)

        with patch("asyncio.create_subprocess_exec") as mock_exec:
            result = asyncio.get_event_loop().run_until_complete(refiner.refine())

        assert result == []
        mock_exec.assert_not_called()


# ---------------------------------------------------------------------------
# AC2: Preserves hook type and semantic intent, only rephrases text
# ---------------------------------------------------------------------------


class TestHookPreservation:
    """Refined hooks must preserve type, source_scene, mechanical_key — only text changes."""

    def test_refined_hooks_preserve_type(self) -> None:
        """Each refined hook must have the same HookType as the original."""
        from sidequest.agents.hook_refiner import HookRefiner

        hooks = _make_hooks()
        pack = _refiner_genre_pack()
        refiner = HookRefiner(hooks=hooks, genre_pack=pack)

        refined_data = [
            {
                "type": h.type.value,
                "source_scene": h.source_scene,
                "text": f"Refined version of: {h.text}",
                "mechanical_key": h.mechanical_key,
            }
            for h in hooks
        ]
        mock_proc = _mock_claude_response(refined_data)

        with patch("asyncio.create_subprocess_exec", return_value=mock_proc):
            result = asyncio.get_event_loop().run_until_complete(refiner.refine())

        for original, refined in zip(hooks, result):
            assert refined.type == original.type, (
                f"Hook type changed from {original.type} to {refined.type}"
            )

    def test_refined_hooks_preserve_source_scene(self) -> None:
        """source_scene must not change during refinement."""
        from sidequest.agents.hook_refiner import HookRefiner

        hooks = _make_hooks()
        pack = _refiner_genre_pack()
        refiner = HookRefiner(hooks=hooks, genre_pack=pack)

        refined_data = [
            {
                "type": h.type.value,
                "source_scene": h.source_scene,
                "text": f"Refined: {h.text}",
                "mechanical_key": h.mechanical_key,
            }
            for h in hooks
        ]
        mock_proc = _mock_claude_response(refined_data)

        with patch("asyncio.create_subprocess_exec", return_value=mock_proc):
            result = asyncio.get_event_loop().run_until_complete(refiner.refine())

        for original, refined in zip(hooks, result):
            assert refined.source_scene == original.source_scene

    def test_refined_hooks_preserve_mechanical_key(self) -> None:
        """mechanical_key must not change during refinement."""
        from sidequest.agents.hook_refiner import HookRefiner

        hooks = _make_hooks()
        pack = _refiner_genre_pack()
        refiner = HookRefiner(hooks=hooks, genre_pack=pack)

        refined_data = [
            {
                "type": h.type.value,
                "source_scene": h.source_scene,
                "text": f"Refined: {h.text}",
                "mechanical_key": h.mechanical_key,
            }
            for h in hooks
        ]
        mock_proc = _mock_claude_response(refined_data)

        with patch("asyncio.create_subprocess_exec", return_value=mock_proc):
            result = asyncio.get_event_loop().run_until_complete(refiner.refine())

        for original, refined in zip(hooks, result):
            assert refined.mechanical_key == original.mechanical_key

    def test_refined_hook_text_differs_from_original(self) -> None:
        """The text should actually be different after refinement (it was polished)."""
        from sidequest.agents.hook_refiner import HookRefiner

        hooks = _make_hooks()
        pack = _refiner_genre_pack()
        refiner = HookRefiner(hooks=hooks, genre_pack=pack)

        refined_data = [
            {
                "type": h.type.value,
                "source_scene": h.source_scene,
                "text": "You were raised on a quiet farmstead, where the days blurred together.",
                "mechanical_key": h.mechanical_key,
            }
            for h in hooks
        ]
        mock_proc = _mock_claude_response(refined_data)

        with patch("asyncio.create_subprocess_exec", return_value=mock_proc):
            result = asyncio.get_event_loop().run_until_complete(refiner.refine())

        # At least one hook text should differ
        any_changed = any(r.text != o.text for r, o in zip(result, hooks))
        assert any_changed, "Refinement should change at least one hook's text"

    def test_refiner_rejects_response_with_wrong_hook_count(self) -> None:
        """If Claude returns wrong number of hooks, refiner should fall back to originals."""
        from sidequest.agents.hook_refiner import HookRefiner

        hooks = _make_hooks()
        pack = _refiner_genre_pack()
        refiner = HookRefiner(hooks=hooks, genre_pack=pack)

        # Return only 1 hook instead of 3
        refined_data = [
            {
                "type": hooks[0].type.value,
                "source_scene": hooks[0].source_scene,
                "text": "Polished first hook only",
                "mechanical_key": hooks[0].mechanical_key,
            },
        ]
        mock_proc = _mock_claude_response(refined_data)

        with patch("asyncio.create_subprocess_exec", return_value=mock_proc):
            result = asyncio.get_event_loop().run_until_complete(refiner.refine())

        # Should fall back to original hooks
        assert len(result) == len(hooks)
        for original, returned in zip(hooks, result):
            assert returned.text == original.text

    def test_refiner_rejects_response_with_changed_type(self) -> None:
        """If Claude changes a hook type, refiner should fall back to originals."""
        from sidequest.agents.hook_refiner import HookRefiner

        hooks = _make_hooks()
        pack = _refiner_genre_pack()
        refiner = HookRefiner(hooks=hooks, genre_pack=pack)

        refined_data = [
            {
                "type": "secret",  # Changed from ORIGIN!
                "source_scene": hooks[0].source_scene,
                "text": "Polished origin text",
                "mechanical_key": hooks[0].mechanical_key,
            },
            {
                "type": hooks[1].type.value,
                "source_scene": hooks[1].source_scene,
                "text": "Polished wound text",
                "mechanical_key": hooks[1].mechanical_key,
            },
            {
                "type": hooks[2].type.value,
                "source_scene": hooks[2].source_scene,
                "text": "Polished goal text",
                "mechanical_key": hooks[2].mechanical_key,
            },
        ]
        mock_proc = _mock_claude_response(refined_data)

        with patch("asyncio.create_subprocess_exec", return_value=mock_proc):
            result = asyncio.get_event_loop().run_until_complete(refiner.refine())

        # Should fall back to originals because type was changed
        assert result[0].type == HookType.ORIGIN


# ---------------------------------------------------------------------------
# AC3: Integration in CharacterBuilder — gated behind refine_hooks
# ---------------------------------------------------------------------------


class TestBuilderIntegration:
    """CharacterBuilder.build() should call HookRefiner when refine_hooks is True."""

    def test_genre_pack_accepts_refine_hooks_field(self) -> None:
        """GenrePack model should accept a refine_hooks boolean field."""
        pack = _refiner_genre_pack(refine_hooks=True)
        assert pack.refine_hooks is True

    def test_genre_pack_refine_hooks_defaults_false(self) -> None:
        """refine_hooks should default to False when not specified."""
        pack = GenrePack(
            meta=PackMeta(name="default_test", version="1.0.0", description="Test"),
            lore=Lore(world_name="Testland"),
            rules=RulesConfig(),
            prompts=PromptExtensions(),
        )
        assert pack.refine_hooks is False

    def test_build_calls_refiner_when_enabled(self) -> None:
        """When refine_hooks=True, build() should invoke hook refinement."""
        from sidequest.agents.hook_refiner import HookRefiner

        pack = _refiner_genre_pack(refine_hooks=True)
        builder = CharacterBuilder(pack)
        builder.start()
        builder.apply_choice(0)
        builder.set_name("Gareth")
        builder.generate_stats()

        with patch.object(HookRefiner, "refine", new_callable=AsyncMock) as mock_refine:
            mock_refine.return_value = list(builder.hooks)
            character = builder.build()

        mock_refine.assert_called_once()

    def test_build_skips_refiner_when_disabled(self) -> None:
        """When refine_hooks=False, build() should not invoke refinement."""
        pack = _refiner_genre_pack(refine_hooks=False)
        builder = CharacterBuilder(pack)
        builder.start()
        builder.apply_choice(0)
        builder.set_name("Gareth")
        builder.generate_stats()

        with patch(
            "sidequest.agents.hook_refiner.HookRefiner"
        ) as MockRefiner:
            character = builder.build()

        MockRefiner.assert_not_called()

    def test_build_uses_refined_hooks_on_character(self) -> None:
        """Character produced by build() should have refined hook text when enabled."""
        from sidequest.agents.hook_refiner import HookRefiner

        pack = _refiner_genre_pack(refine_hooks=True)
        builder = CharacterBuilder(pack)
        builder.start()
        builder.apply_choice(0)
        builder.set_name("Gareth")
        builder.generate_stats()

        refined_hooks = [
            NarrativeHook(
                type=h.type,
                source_scene=h.source_scene,
                text=f"Polished: {h.text}",
                mechanical_key=h.mechanical_key,
            )
            for h in builder.hooks
        ]

        with patch.object(HookRefiner, "refine", new_callable=AsyncMock) as mock_refine:
            mock_refine.return_value = refined_hooks
            character = builder.build()

        assert all("Polished:" in h.text for h in character.hooks)

    def test_build_falls_back_to_raw_on_refiner_error(self) -> None:
        """If the refiner raises an error, build() should use raw hooks."""
        from sidequest.agents.hook_refiner import HookRefiner

        pack = _refiner_genre_pack(refine_hooks=True)
        builder = CharacterBuilder(pack)
        builder.start()
        builder.apply_choice(0)
        builder.set_name("Gareth")
        builder.generate_stats()
        raw_hooks = list(builder.hooks)

        with patch.object(HookRefiner, "refine", new_callable=AsyncMock) as mock_refine:
            mock_refine.side_effect = RuntimeError("claude -p failed")
            character = builder.build()

        # Should still produce a valid character with raw hooks
        assert len(character.hooks) == len(raw_hooks)
        for raw, built in zip(raw_hooks, character.hooks):
            assert built.text == raw.text


# ---------------------------------------------------------------------------
# AC4: Uses claude -p (persistent session) for consistent refinement
# ---------------------------------------------------------------------------


class TestClaudeIntegration:
    """HookRefiner should use claude -p subprocess with correct arguments."""

    def test_refiner_calls_claude_with_p_flag(self) -> None:
        """The subprocess command should include -p flag."""
        from sidequest.agents.hook_refiner import HookRefiner

        hooks = _make_hooks()
        pack = _refiner_genre_pack()
        refiner = HookRefiner(hooks=hooks, genre_pack=pack)

        refined_data = [
            {
                "type": h.type.value,
                "source_scene": h.source_scene,
                "text": f"Polished: {h.text}",
                "mechanical_key": h.mechanical_key,
            }
            for h in hooks
        ]
        mock_proc = _mock_claude_response(refined_data)

        with patch("asyncio.create_subprocess_exec", return_value=mock_proc) as mock_exec:
            asyncio.get_event_loop().run_until_complete(refiner.refine())

        args = mock_exec.call_args
        cmd_args = args[0] if args[0] else args.args
        assert "claude" in cmd_args[0]
        assert "-p" in cmd_args

    def test_refiner_includes_system_prompt(self) -> None:
        """The claude call should include a system prompt with refinement instructions."""
        from sidequest.agents.hook_refiner import HookRefiner

        hooks = _make_hooks()
        pack = _refiner_genre_pack()
        refiner = HookRefiner(hooks=hooks, genre_pack=pack)

        refined_data = [
            {
                "type": h.type.value,
                "source_scene": h.source_scene,
                "text": f"Polished: {h.text}",
                "mechanical_key": h.mechanical_key,
            }
            for h in hooks
        ]
        mock_proc = _mock_claude_response(refined_data)

        with patch("asyncio.create_subprocess_exec", return_value=mock_proc) as mock_exec:
            asyncio.get_event_loop().run_until_complete(refiner.refine())

        args = mock_exec.call_args
        cmd_args = args[0] if args[0] else args.args
        assert "--system-prompt" in cmd_args

    def test_system_prompt_contains_rephrase_only_instruction(self) -> None:
        """System prompt must include 'Do not add details. Only rephrase.' constraint."""
        from sidequest.agents.hook_refiner import HookRefiner

        hooks = _make_hooks()
        pack = _refiner_genre_pack()
        refiner = HookRefiner(hooks=hooks, genre_pack=pack)

        refined_data = [
            {
                "type": h.type.value,
                "source_scene": h.source_scene,
                "text": f"Polished: {h.text}",
                "mechanical_key": h.mechanical_key,
            }
            for h in hooks
        ]
        mock_proc = _mock_claude_response(refined_data)

        with patch("asyncio.create_subprocess_exec", return_value=mock_proc) as mock_exec:
            asyncio.get_event_loop().run_until_complete(refiner.refine())

        args = mock_exec.call_args
        cmd_args = list(args[0] if args[0] else args.args)
        sys_prompt_idx = cmd_args.index("--system-prompt")
        system_prompt = cmd_args[sys_prompt_idx + 1]
        assert "do not add details" in system_prompt.lower()
        assert "rephrase" in system_prompt.lower()

    def test_refiner_uses_json_output_format(self) -> None:
        """The claude call should request JSON output for structured response."""
        from sidequest.agents.hook_refiner import HookRefiner

        hooks = _make_hooks()
        pack = _refiner_genre_pack()
        refiner = HookRefiner(hooks=hooks, genre_pack=pack)

        refined_data = [
            {
                "type": h.type.value,
                "source_scene": h.source_scene,
                "text": f"Polished: {h.text}",
                "mechanical_key": h.mechanical_key,
            }
            for h in hooks
        ]
        mock_proc = _mock_claude_response(refined_data)

        with patch("asyncio.create_subprocess_exec", return_value=mock_proc) as mock_exec:
            asyncio.get_event_loop().run_until_complete(refiner.refine())

        args = mock_exec.call_args
        cmd_args = list(args[0] if args[0] else args.args)
        assert "--output-format" in cmd_args
        fmt_idx = cmd_args.index("--output-format")
        assert cmd_args[fmt_idx + 1] == "json"

    def test_refiner_handles_claude_failure_gracefully(self) -> None:
        """If claude -p exits non-zero, refiner should return original hooks."""
        from sidequest.agents.hook_refiner import HookRefiner

        hooks = _make_hooks()
        pack = _refiner_genre_pack()
        refiner = HookRefiner(hooks=hooks, genre_pack=pack)

        mock_proc = AsyncMock()
        mock_proc.communicate = AsyncMock(
            return_value=(b"", b"error: something went wrong")
        )
        mock_proc.returncode = 1

        with patch("asyncio.create_subprocess_exec", return_value=mock_proc):
            result = asyncio.get_event_loop().run_until_complete(refiner.refine())

        # Should fall back to original hooks
        assert len(result) == len(hooks)
        for original, returned in zip(hooks, result):
            assert returned.text == original.text

    def test_refiner_handles_malformed_json_gracefully(self) -> None:
        """If Claude returns invalid JSON, refiner should return original hooks."""
        from sidequest.agents.hook_refiner import HookRefiner

        hooks = _make_hooks()
        pack = _refiner_genre_pack()
        refiner = HookRefiner(hooks=hooks, genre_pack=pack)

        mock_proc = AsyncMock()
        mock_proc.communicate = AsyncMock(
            return_value=(b"not valid json at all", b"")
        )
        mock_proc.returncode = 0

        with patch("asyncio.create_subprocess_exec", return_value=mock_proc):
            result = asyncio.get_event_loop().run_until_complete(refiner.refine())

        assert len(result) == len(hooks)
        for original, returned in zip(hooks, result):
            assert returned.text == original.text

    def test_refiner_handles_timeout_gracefully(self) -> None:
        """If claude -p times out, refiner should return original hooks."""
        from sidequest.agents.hook_refiner import HookRefiner

        hooks = _make_hooks()
        pack = _refiner_genre_pack()
        refiner = HookRefiner(hooks=hooks, genre_pack=pack)

        mock_proc = AsyncMock()
        mock_proc.communicate = AsyncMock(side_effect=asyncio.TimeoutError)

        with patch("asyncio.create_subprocess_exec", return_value=mock_proc):
            result = asyncio.get_event_loop().run_until_complete(refiner.refine())

        assert len(result) == len(hooks)
        for original, returned in zip(hooks, result):
            assert returned.text == original.text


# ---------------------------------------------------------------------------
# AC5: Genre pack config — refine_hooks defaults to false
# ---------------------------------------------------------------------------


class TestGenrePackConfig:
    """Genre pack refine_hooks config field."""

    def test_low_fantasy_pack_has_refine_hooks_false(self) -> None:
        """The low_fantasy genre pack should have refine_hooks: false."""
        from sidequest.genre.loader import GenrePackLoader

        loader = GenrePackLoader()
        pack = loader.load("low_fantasy")
        assert pack.refine_hooks is False

    def test_refine_hooks_field_is_bool(self) -> None:
        """refine_hooks must be a boolean, not string or other type."""
        pack = _refiner_genre_pack(refine_hooks=True)
        assert isinstance(pack.refine_hooks, bool)

    def test_genre_pack_serializes_refine_hooks(self) -> None:
        """refine_hooks should appear in model_dump() output."""
        pack = _refiner_genre_pack(refine_hooks=True)
        data = pack.model_dump()
        assert "refine_hooks" in data
        assert data["refine_hooks"] is True


# ---------------------------------------------------------------------------
# Edge Cases and Error Handling
# ---------------------------------------------------------------------------


class TestEdgeCases:
    """Edge cases for hook refinement."""

    def test_single_hook_refinement(self) -> None:
        """Refinement should work with a single hook."""
        from sidequest.agents.hook_refiner import HookRefiner

        hooks = [_make_hooks()[0]]
        pack = _refiner_genre_pack()
        refiner = HookRefiner(hooks=hooks, genre_pack=pack)

        refined_data = [
            {
                "type": hooks[0].type.value,
                "source_scene": hooks[0].source_scene,
                "text": "You were raised on a quiet farmstead.",
                "mechanical_key": hooks[0].mechanical_key,
            },
        ]
        mock_proc = _mock_claude_response(refined_data)

        with patch("asyncio.create_subprocess_exec", return_value=mock_proc):
            result = asyncio.get_event_loop().run_until_complete(refiner.refine())

        assert len(result) == 1
        assert result[0].type == HookType.ORIGIN

    def test_hooks_with_none_mechanical_key(self) -> None:
        """Hooks with mechanical_key=None should refine without error."""
        from sidequest.agents.hook_refiner import HookRefiner

        hooks = [
            NarrativeHook(
                type=HookType.TRAIT,
                source_scene="personality",
                text="im really brave i guess",
                mechanical_key=None,
            ),
        ]
        pack = _refiner_genre_pack()
        refiner = HookRefiner(hooks=hooks, genre_pack=pack)

        refined_data = [
            {
                "type": "trait",
                "source_scene": "personality",
                "text": "A quiet courage runs through you.",
                "mechanical_key": None,
            },
        ]
        mock_proc = _mock_claude_response(refined_data)

        with patch("asyncio.create_subprocess_exec", return_value=mock_proc):
            result = asyncio.get_event_loop().run_until_complete(refiner.refine())

        assert len(result) == 1
        assert result[0].mechanical_key is None

    def test_prompt_includes_all_hook_texts(self) -> None:
        """The prompt sent to Claude should contain all raw hook texts."""
        from sidequest.agents.hook_refiner import HookRefiner

        hooks = _make_hooks()
        pack = _refiner_genre_pack()
        refiner = HookRefiner(hooks=hooks, genre_pack=pack)

        refined_data = [
            {
                "type": h.type.value,
                "source_scene": h.source_scene,
                "text": f"Polished: {h.text}",
                "mechanical_key": h.mechanical_key,
            }
            for h in hooks
        ]
        mock_proc = _mock_claude_response(refined_data)

        with patch("asyncio.create_subprocess_exec", return_value=mock_proc) as mock_exec:
            asyncio.get_event_loop().run_until_complete(refiner.refine())

        args = mock_exec.call_args
        cmd_args = list(args[0] if args[0] else args.args)
        # The prompt (second positional arg after "claude" and "-p") should contain hook texts
        prompt_arg = cmd_args[2]  # claude -p <prompt>
        for hook in hooks:
            assert hook.text in prompt_arg, (
                f"Hook text '{hook.text}' not found in prompt"
            )

    def test_refiner_uses_bypass_permissions(self) -> None:
        """claude -p should use bypassPermissions mode."""
        from sidequest.agents.hook_refiner import HookRefiner

        hooks = _make_hooks()
        pack = _refiner_genre_pack()
        refiner = HookRefiner(hooks=hooks, genre_pack=pack)

        refined_data = [
            {
                "type": h.type.value,
                "source_scene": h.source_scene,
                "text": f"Polished: {h.text}",
                "mechanical_key": h.mechanical_key,
            }
            for h in hooks
        ]
        mock_proc = _mock_claude_response(refined_data)

        with patch("asyncio.create_subprocess_exec", return_value=mock_proc) as mock_exec:
            asyncio.get_event_loop().run_until_complete(refiner.refine())

        args = mock_exec.call_args
        cmd_args = list(args[0] if args[0] else args.args)
        assert "--permission-mode" in cmd_args
        perm_idx = cmd_args.index("--permission-mode")
        assert cmd_args[perm_idx + 1] == "bypassPermissions"


# ---------------------------------------------------------------------------
# Rule Coverage: Python review checklist enforcement
# ---------------------------------------------------------------------------


class TestRuleCoverage:
    """Tests enforcing Python review checklist rules on the hook refiner."""

    def test_hook_refiner_has_type_annotations(self) -> None:
        """Rule #3: HookRefiner public methods must have type annotations."""
        from sidequest.agents.hook_refiner import HookRefiner

        import inspect

        sig = inspect.signature(HookRefiner.__init__)
        for param_name, param in sig.parameters.items():
            if param_name == "self":
                continue
            assert param.annotation != inspect.Parameter.empty, (
                f"HookRefiner.__init__ parameter '{param_name}' missing type annotation"
            )

        sig = inspect.signature(HookRefiner.refine)
        assert sig.return_annotation != inspect.Signature.empty, (
            "HookRefiner.refine() missing return type annotation"
        )

    def test_refiner_instances_dont_share_hooks(self) -> None:
        """Rule #2: Mutable defaults — each refiner instance has its own hooks list."""
        from sidequest.agents.hook_refiner import HookRefiner

        hooks1 = _make_hooks()
        hooks2 = [_make_hooks()[0]]
        pack = _refiner_genre_pack()
        r1 = HookRefiner(hooks=hooks1, genre_pack=pack)
        r2 = HookRefiner(hooks=hooks2, genre_pack=pack)
        assert r1.hooks is not r2.hooks
        assert len(r1.hooks) != len(r2.hooks)
