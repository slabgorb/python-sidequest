"""Tests for SOUL.md parser and injection into GamePromptComposer.

Story 27-3: SOUL.md parser and injection
RED phase — all tests must FAIL until implementation is complete.

Acceptance criteria covered:
  AC1: parse_soul_md(path) extracts principles from SOUL.md
  AC2: SoulPrinciple model has name + text
  AC3: All 7 principles extracted by name
  AC4: soul_principles section in GamePromptComposer is populated
  AC5: Missing file handled gracefully
  AC6: Parsing is cached (parse once, reuse)
"""

from __future__ import annotations

from pathlib import Path
from textwrap import dedent

import pytest

from sidequest.soul import SoulPrinciple, parse_soul_md
from sidequest.game.state import GameState
from sidequest.genre.models import (
    GenrePack,
    Lore,
    PackMeta,
    PromptExtensions,
    RulesConfig,
)
from sidequest.prompt_composer import GamePromptComposer, SectionZone


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

SOUL_MD_CONTENT = dedent("""\
    # SOUL.md — SideQuest Agent Guidelines

    Rules that govern how all AI agents (narrator, combat, NPC, world state) interact with players.

    **Agency.** The player controls their character — actions, thoughts, feelings. Describe the world, not the player's response to it.

    **Living World.** NPCs act on their own goals — especially villains. They have plans, timelines, and relationships that advance between scenes. They can refuse, leave, attack, lie, or die without player permission. The world doesn't pause when the players leave.

    **Genre Truth.** Consequences follow the genre pack's tone and lethality. Don't soften beyond it, don't escalate beyond it.

    **Tabletop First, Then Better.** Design as a tabletop DM would — pacing, ordering, information flow. Then leverage the medium where it exceeds tabletop: asymmetric message passing (private info per player), simultaneous multi-sensory delivery (map + narration + sound at once), persistent visual state (scrollable battle maps), and per-character voice. The DM is the baseline; the software is the amplifier.

    **Cost Scales with Drama.** Computational effort should follow narrative weight. A quiet walk through town is cheap. A charmed player perceiving a false reality, a traitor receiving secret objectives, a blind character navigating by sound — these earn the extra work. Don't spend cycles on nothing; don't skimp when the story demands it.

    **Diamonds and Coal.** Detail signals importance. If the AI lavishes description on a minor character, players will treat them as significant — that's a Chekhov's gun misfire. Match narrative detail to narrative weight. But stay responsive: if players take genuine interest in a minor character, promote them. Give them a name, a motive, a thread. The medium allows this — coal can become a diamond when the players choose to polish it.

    **The Test.** If a response includes the player doing something they didn't ask to do, it's wrong.
""")

EXPECTED_PRINCIPLES = [
    "Agency",
    "Living World",
    "Genre Truth",
    "Tabletop First, Then Better",
    "Cost Scales with Drama",
    "Diamonds and Coal",
    "The Test",
]


@pytest.fixture()
def soul_md_file(tmp_path: Path) -> Path:
    """Write a SOUL.md to a temp directory and return its path."""
    path = tmp_path / "SOUL.md"
    path.write_text(SOUL_MD_CONTENT)
    return path


@pytest.fixture()
def missing_soul_path(tmp_path: Path) -> Path:
    """Return a path to a SOUL.md that does not exist."""
    return tmp_path / "SOUL.md"


@pytest.fixture()
def genre_pack() -> GenrePack:
    return GenrePack(
        meta=PackMeta(name="test-pack", version="1.0.0", description="Test"),
        lore=Lore(world_name="Testworld"),
        rules=RulesConfig(),
        prompts=PromptExtensions(narrator="Narrator tone."),
    )


@pytest.fixture()
def game_state() -> GameState:
    return GameState()


# ---------------------------------------------------------------------------
# AC1: parse_soul_md extracts principles
# ---------------------------------------------------------------------------


class TestParseSoulMd:
    """AC1: parse_soul_md reads SOUL.md and returns a list of SoulPrinciple."""

    def test_returns_list(self, soul_md_file: Path) -> None:
        result = parse_soul_md(soul_md_file)
        assert isinstance(result, list)

    def test_returns_soul_principles(self, soul_md_file: Path) -> None:
        result = parse_soul_md(soul_md_file)
        assert len(result) > 0
        assert all(isinstance(p, SoulPrinciple) for p in result)

    def test_extracts_correct_count(self, soul_md_file: Path) -> None:
        result = parse_soul_md(soul_md_file)
        assert len(result) == 7


# ---------------------------------------------------------------------------
# AC2: SoulPrinciple model
# ---------------------------------------------------------------------------


class TestSoulPrincipleModel:
    """AC2: SoulPrinciple has name and text fields."""

    def test_has_name(self, soul_md_file: Path) -> None:
        principles = parse_soul_md(soul_md_file)
        for p in principles:
            assert hasattr(p, "name")
            assert isinstance(p.name, str)
            assert len(p.name) > 0

    def test_has_text(self, soul_md_file: Path) -> None:
        principles = parse_soul_md(soul_md_file)
        for p in principles:
            assert hasattr(p, "text")
            assert isinstance(p.text, str)
            assert len(p.text) > 0

    def test_name_does_not_include_bold_markers(self, soul_md_file: Path) -> None:
        """Names should be clean — no ** or . from markdown."""
        principles = parse_soul_md(soul_md_file)
        for p in principles:
            assert "**" not in p.name
            assert not p.name.endswith(".")

    def test_text_does_not_include_name_prefix(self, soul_md_file: Path) -> None:
        """Text should be the body only, not repeat the name."""
        principles = parse_soul_md(soul_md_file)
        for p in principles:
            assert not p.text.startswith(f"**{p.name}.")


# ---------------------------------------------------------------------------
# AC3: All 7 principles extracted by name
# ---------------------------------------------------------------------------


class TestAllPrinciplesExtracted:
    """AC3: All 7 known principles are present with correct names."""

    @pytest.mark.parametrize("name", EXPECTED_PRINCIPLES)
    def test_principle_present(self, soul_md_file: Path, name: str) -> None:
        principles = parse_soul_md(soul_md_file)
        names = [p.name for p in principles]
        assert name in names, f"Missing principle: {name}. Found: {names}"

    def test_agency_text(self, soul_md_file: Path) -> None:
        principles = parse_soul_md(soul_md_file)
        agency = next(p for p in principles if p.name == "Agency")
        assert "player controls their character" in agency.text

    def test_the_test_text(self, soul_md_file: Path) -> None:
        principles = parse_soul_md(soul_md_file)
        the_test = next(p for p in principles if p.name == "The Test")
        assert "player doing something they didn't ask to do" in the_test.text

    def test_living_world_text(self, soul_md_file: Path) -> None:
        principles = parse_soul_md(soul_md_file)
        lw = next(p for p in principles if p.name == "Living World")
        assert "NPCs act on their own goals" in lw.text

    def test_principles_in_document_order(self, soul_md_file: Path) -> None:
        """Principles should be returned in the order they appear in SOUL.md."""
        principles = parse_soul_md(soul_md_file)
        names = [p.name for p in principles]
        assert names == EXPECTED_PRINCIPLES


# ---------------------------------------------------------------------------
# AC4: soul_principles section populated in GamePromptComposer
# ---------------------------------------------------------------------------


class TestSoulInjection:
    """AC4: GamePromptComposer.compose_system_prompt fills soul_principles."""

    def test_soul_principles_not_empty(
        self, genre_pack: GenrePack, game_state: GameState, soul_md_file: Path
    ) -> None:
        composer = GamePromptComposer(genre_pack=genre_pack, soul_path=soul_md_file)
        prompt = composer.compose_system_prompt("narrator", game_state)
        # Extract soul_principles section content
        import re
        match = re.search(
            r'<section name="soul_principles"[^>]*>(.*?)</section>',
            prompt,
            re.DOTALL,
        )
        assert match is not None, "soul_principles section not found"
        content = match.group(1).strip()
        assert len(content) > 0, "soul_principles content is empty"

    def test_soul_principles_contains_agency(
        self, genre_pack: GenrePack, game_state: GameState, soul_md_file: Path
    ) -> None:
        composer = GamePromptComposer(genre_pack=genre_pack, soul_path=soul_md_file)
        prompt = composer.compose_system_prompt("narrator", game_state)
        import re
        match = re.search(
            r'<section name="soul_principles"[^>]*>(.*?)</section>',
            prompt,
            re.DOTALL,
        )
        assert match is not None
        assert "Agency" in match.group(1)

    def test_soul_principles_contains_all_seven(
        self, genre_pack: GenrePack, game_state: GameState, soul_md_file: Path
    ) -> None:
        composer = GamePromptComposer(genre_pack=genre_pack, soul_path=soul_md_file)
        prompt = composer.compose_system_prompt("narrator", game_state)
        for name in EXPECTED_PRINCIPLES:
            assert name in prompt, f"Principle '{name}' not found in composed prompt"

    def test_soul_principles_in_early_zone(
        self, genre_pack: GenrePack, game_state: GameState, soul_md_file: Path
    ) -> None:
        composer = GamePromptComposer(genre_pack=genre_pack, soul_path=soul_md_file)
        composer.compose_system_prompt("narrator", game_state)
        sections = composer.manifest("narrator")
        soul = [s for s in sections if s.name == "soul_principles"]
        assert len(soul) == 1
        assert soul[0].zone == SectionZone.EARLY

    def test_soul_principles_has_nonzero_tokens(
        self, genre_pack: GenrePack, game_state: GameState, soul_md_file: Path
    ) -> None:
        composer = GamePromptComposer(genre_pack=genre_pack, soul_path=soul_md_file)
        composer.compose_system_prompt("narrator", game_state)
        sections = composer.manifest("narrator")
        soul = next(s for s in sections if s.name == "soul_principles")
        assert soul.tokens > 0

    def test_soul_injected_for_all_agents(
        self, genre_pack: GenrePack, game_state: GameState, soul_md_file: Path
    ) -> None:
        """All agents get the same soul principles — they're agent-agnostic."""
        composer = GamePromptComposer(genre_pack=genre_pack, soul_path=soul_md_file)
        for agent in ("narrator", "combat", "npc", "world_state"):
            prompt = composer.compose_system_prompt(agent, game_state)
            assert "Agency" in prompt, f"{agent} missing Agency principle"
            assert "The Test" in prompt, f"{agent} missing The Test principle"


# ---------------------------------------------------------------------------
# AC5: Missing file handled gracefully
# ---------------------------------------------------------------------------


class TestMissingFile:
    """AC5: When SOUL.md doesn't exist, behavior is graceful."""

    def test_parse_missing_returns_empty(self, missing_soul_path: Path) -> None:
        result = parse_soul_md(missing_soul_path)
        assert result == []

    def test_composer_with_missing_soul_still_works(
        self, genre_pack: GenrePack, game_state: GameState, missing_soul_path: Path
    ) -> None:
        composer = GamePromptComposer(genre_pack=genre_pack, soul_path=missing_soul_path)
        prompt = composer.compose_system_prompt("narrator", game_state)
        assert isinstance(prompt, str)
        assert len(prompt) > 0

    def test_composer_with_missing_soul_has_empty_section(
        self, genre_pack: GenrePack, game_state: GameState, missing_soul_path: Path
    ) -> None:
        """soul_principles section should exist but be empty when file is missing."""
        composer = GamePromptComposer(genre_pack=genre_pack, soul_path=missing_soul_path)
        composer.compose_system_prompt("narrator", game_state)
        sections = composer.manifest("narrator")
        soul = [s for s in sections if s.name == "soul_principles"]
        assert len(soul) == 1
        assert soul[0].content == ""

    def test_composer_default_soul_path_is_repo_root(
        self, genre_pack: GenrePack,
    ) -> None:
        """When no soul_path is given, should default to SOUL.md at repo/project root."""
        composer = GamePromptComposer(genre_pack=genre_pack)
        # Should not raise — defaults to looking for SOUL.md
        assert composer is not None


# ---------------------------------------------------------------------------
# AC6: Caching — parse once, reuse
# ---------------------------------------------------------------------------


class TestCaching:
    """AC6: The parser caches results — file is read once."""

    def test_same_result_on_repeated_calls(self, soul_md_file: Path) -> None:
        result1 = parse_soul_md(soul_md_file)
        result2 = parse_soul_md(soul_md_file)
        assert result1 == result2

    def test_file_read_once(self, soul_md_file: Path) -> None:
        """After first parse, modifying the file should not change cached result."""
        result1 = parse_soul_md(soul_md_file)
        # Overwrite with different content
        soul_md_file.write_text("# Empty\n")
        result2 = parse_soul_md(soul_md_file)
        # Should still return the cached result (7 principles)
        assert len(result2) == 7
        assert result1 == result2

    def test_composer_reuses_parsed_principles(
        self, genre_pack: GenrePack, game_state: GameState, soul_md_file: Path
    ) -> None:
        """Multiple compose calls should not re-parse the file."""
        composer = GamePromptComposer(genre_pack=genre_pack, soul_path=soul_md_file)
        prompt1 = composer.compose_system_prompt("narrator", game_state)
        prompt2 = composer.compose_system_prompt("combat", game_state)
        # Both should contain soul principles
        assert "Agency" in prompt1
        assert "Agency" in prompt2
