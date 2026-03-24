"""Tests for Freeform Creation Agent — maps player concepts to mechanics and lore.

Story 18-12: Freeform creation agent — map player concepts to mechanics and lore.
TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: Agent accepts freeform character description as input
  AC2: System prompt includes genre pack lore (factions, NPCs, locations) and mechanical archetypes
  AC3: Agent maps description to closest existing archetype with justification
  AC4: Agent identifies lore connections with explanations
  AC5: Non-mapping inventions flagged for player canonization (18-3)
  AC6: Rule of Cool consequence engine applies genie-wish treatment to power grabs
  AC7: Agent uses claude subprocess pattern (claude -p), never anthropic SDK
  AC8: Tests cover mapping accuracy, lore integration, and edge cases (power creep detection)
"""

from __future__ import annotations

import asyncio
import inspect
import json
from unittest.mock import AsyncMock, patch

import pytest

from sidequest.game.character import Character
from sidequest.game.consequence import GenieWish, WishConsequenceEngine
from sidequest.genre.models import (
    Faction,
    GenrePack,
    Lore,
    NpcArchetype,
    PackMeta,
    PromptExtensions,
    RulesConfig,
    StatGenMethod,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


def _make_genre_pack() -> GenrePack:
    """Build a genre pack with rich lore for freeform creation testing."""
    return GenrePack(
        meta=PackMeta(name="low_fantasy", version="1.0.0", description="Test pack"),
        lore=Lore(
            world_name="Erathis",
            setting_anchor="Erathis. A crumbling kingdom where magic fades.",
            history="Once a mighty empire, now splintered into feuding provinces.",
            factions=[
                Faction(
                    name="The Iron Circle",
                    description="Mercenary company controlling the western roads",
                    disposition="hostile",
                ),
                Faction(
                    name="Thornwatch",
                    description="Rangers guarding the border forests",
                    disposition="friendly",
                ),
                Faction(
                    name="Order of the Silver Flame",
                    description="Religious knights sworn to purge corruption",
                    disposition="neutral",
                ),
            ],
            geography="Dense forests to the north, arid plains to the south.",
        ),
        rules=RulesConfig(
            stat_generation=StatGenMethod.POINT_BUY,
            point_buy_budget=27,
            allowed_classes=["Fighter", "Ranger", "Rogue", "Cleric", "Barbarian"],
            allowed_races=["Human", "Dwarf", "Elf", "Halfling"],
            default_class="Fighter",
            default_race="Human",
            default_hp=10,
            default_ac=10,
            class_hp_bases={
                "Fighter": 10,
                "Ranger": 10,
                "Rogue": 8,
                "Cleric": 8,
                "Barbarian": 12,
            },
            ability_score_names=["STR", "DEX", "CON", "INT", "WIS", "CHA"],
        ),
        prompts=PromptExtensions(),
        char_creation=[],
        archetypes=[
            NpcArchetype(
                id="grizzled_veteran",
                name="Borin Ironfist",
                description="A retired soldier haunted by the siege of Dawnhall",
                role="quest_giver",
            ),
            NpcArchetype(
                id="forest_warden",
                name="Elara Mosswhisper",
                description="Thornwatch captain who patrols the Greenveil",
                role="ally",
            ),
            NpcArchetype(
                id="shadow_broker",
                name="Vex Nighthollow",
                description="Information dealer in the Undercity markets",
                role="merchant",
            ),
        ],
    )


def _make_agent_response(
    *,
    archetype: str = "Ranger",
    archetype_justification: str = "Wilderness survival skills match the Ranger archetype",
    lore_connections: list[dict] | None = None,
    player_inventions: list[dict] | None = None,
    power_grab: bool = False,
    char_class: str = "Ranger",
) -> dict:
    """Build a mock agent response matching expected schema."""
    if lore_connections is None:
        lore_connections = [
            {
                "type": "faction",
                "name": "Thornwatch",
                "explanation": "Your background as a forest protector aligns with the Thornwatch.",
            },
            {
                "type": "npc_relationship",
                "name": "Elara Mosswhisper",
                "explanation": "As a fellow forest guardian, Elara would be a natural mentor.",
            },
            {
                "type": "location",
                "name": "the Greenveil",
                "explanation": "The northern forests you describe match the Greenveil region.",
            },
        ]
    if player_inventions is None:
        player_inventions = []

    return {
        "archetype": archetype,
        "archetype_justification": archetype_justification,
        "lore_connections": lore_connections,
        "player_inventions": player_inventions,
        "power_grab_detected": power_grab,
        "name": "Kael",
        "race": "Human",
        "char_class": char_class,
        "backstory": "Raised in the northern forests, trained by Thornwatch scouts.",
        "personality": "Quiet, watchful, fiercely loyal",
    }


def _subprocess_json_response(data: dict) -> bytes:
    """Build bytes mimicking claude -p --output-format json envelope."""
    inner = json.dumps(data)
    envelope = json.dumps({"type": "result", "result": inner})
    return envelope.encode()


def _make_completed_process(
    stdout: bytes = b"", stderr: bytes = b"", returncode: int = 0
) -> AsyncMock:
    """Create a mock asyncio subprocess with a completed communicate()."""
    proc = AsyncMock()
    proc.communicate = AsyncMock(return_value=(stdout, stderr))
    proc.returncode = returncode
    return proc


@pytest.fixture
def genre_pack() -> GenrePack:
    return _make_genre_pack()


# ---------------------------------------------------------------------------
# AC1: Agent accepts freeform character description as input
# ---------------------------------------------------------------------------


class TestAgentImportAndSignature:
    """FreeformCreator agent must be importable with the expected interface."""

    def test_importable(self):
        from sidequest.agents.freeform_creator import FreeformCreator

        assert FreeformCreator is not None

    def test_constructor_takes_genre_pack(self, genre_pack: GenrePack):
        from sidequest.agents.freeform_creator import FreeformCreator

        agent = FreeformCreator(genre_pack=genre_pack)
        assert agent.genre_pack is genre_pack

    def test_interpret_is_async(self, genre_pack: GenrePack):
        """interpret() must be async since it calls claude subprocess."""
        from sidequest.agents.freeform_creator import FreeformCreator

        agent = FreeformCreator(genre_pack=genre_pack)
        assert asyncio.iscoroutinefunction(agent.interpret)

    def test_interpret_accepts_freeform_text(self, genre_pack: GenrePack):
        """interpret(text) must accept a freeform description string."""
        from sidequest.agents.freeform_creator import FreeformCreator

        agent = FreeformCreator(genre_pack=genre_pack)
        sig = inspect.signature(agent.interpret)
        params = list(sig.parameters.keys())
        # First param after self is the description text
        assert "description" in params or "text" in params


# ---------------------------------------------------------------------------
# AC7: Agent uses claude subprocess pattern, never anthropic SDK
# ---------------------------------------------------------------------------


class TestSubprocessPattern:
    """FreeformCreator must use claude -p subprocess, not anthropic SDK."""

    def test_no_anthropic_import(self):
        """Module must not import or use the anthropic SDK."""
        import sidequest.agents.freeform_creator as mod

        source = inspect.getsource(mod)
        assert "anthropic" not in source.lower() or "# not anthropic" in source.lower(), (
            "freeform_creator imports/uses the anthropic SDK — "
            "must use claude -p subprocess instead"
        )

    def test_call_claude_is_async(self, genre_pack: GenrePack):
        from sidequest.agents.freeform_creator import FreeformCreator

        agent = FreeformCreator(genre_pack=genre_pack)
        assert asyncio.iscoroutinefunction(agent._call_claude)

    @pytest.mark.asyncio
    async def test_calls_create_subprocess_exec(self, genre_pack: GenrePack):
        """_call_claude must invoke asyncio.create_subprocess_exec."""
        from sidequest.agents.freeform_creator import FreeformCreator

        agent = FreeformCreator(genre_pack=genre_pack)
        response = _make_agent_response()
        proc = _make_completed_process(stdout=_subprocess_json_response(response))

        with patch("asyncio.create_subprocess_exec", return_value=proc) as mock_exec:
            await agent._call_claude("A scarred ranger from the northern woods")
            mock_exec.assert_called_once()

    @pytest.mark.asyncio
    async def test_command_starts_with_claude_p(self, genre_pack: GenrePack):
        """The subprocess command must start with 'claude' and include '-p'."""
        from sidequest.agents.freeform_creator import FreeformCreator

        agent = FreeformCreator(genre_pack=genre_pack)
        response = _make_agent_response()
        proc = _make_completed_process(stdout=_subprocess_json_response(response))

        with patch("asyncio.create_subprocess_exec", return_value=proc) as mock_exec:
            await agent._call_claude("A scarred ranger")
            args = mock_exec.call_args[0]
            assert args[0] == "claude", f"Expected 'claude', got {args[0]}"
            assert "-p" in args, "Expected '-p' flag in subprocess command"

    @pytest.mark.asyncio
    async def test_uses_output_format_json(self, genre_pack: GenrePack):
        """Command must include --output-format json."""
        from sidequest.agents.freeform_creator import FreeformCreator

        agent = FreeformCreator(genre_pack=genre_pack)
        response = _make_agent_response()
        proc = _make_completed_process(stdout=_subprocess_json_response(response))

        with patch("asyncio.create_subprocess_exec", return_value=proc) as mock_exec:
            await agent._call_claude("A scarred ranger")
            args = mock_exec.call_args[0]
            assert "--output-format" in args
            fmt_idx = args.index("--output-format")
            assert args[fmt_idx + 1] == "json"


# ---------------------------------------------------------------------------
# AC2: System prompt includes genre pack lore and mechanical archetypes
# ---------------------------------------------------------------------------


class TestSystemPromptContent:
    """System prompt must include genre pack lore and mechanical options."""

    @pytest.mark.asyncio
    async def test_system_prompt_includes_factions(self, genre_pack: GenrePack):
        """System prompt must list available factions from genre pack."""
        from sidequest.agents.freeform_creator import FreeformCreator

        agent = FreeformCreator(genre_pack=genre_pack)
        response = _make_agent_response()
        proc = _make_completed_process(stdout=_subprocess_json_response(response))

        with patch("asyncio.create_subprocess_exec", return_value=proc) as mock_exec:
            await agent._call_claude("A scarred ranger")
            args = mock_exec.call_args[0]
            # Find --system-prompt value
            if "--system-prompt" in args:
                sp_idx = args.index("--system-prompt")
                system_prompt = args[sp_idx + 1]
            else:
                # Might be embedded in the prompt itself
                p_idx = args.index("-p")
                system_prompt = args[p_idx + 1]

            assert "Iron Circle" in system_prompt, "System prompt missing faction: The Iron Circle"
            assert "Thornwatch" in system_prompt, "System prompt missing faction: Thornwatch"

    @pytest.mark.asyncio
    async def test_system_prompt_includes_npcs(self, genre_pack: GenrePack):
        """System prompt must list named NPCs from genre pack."""
        from sidequest.agents.freeform_creator import FreeformCreator

        agent = FreeformCreator(genre_pack=genre_pack)
        response = _make_agent_response()
        proc = _make_completed_process(stdout=_subprocess_json_response(response))

        with patch("asyncio.create_subprocess_exec", return_value=proc) as mock_exec:
            await agent._call_claude("A scarred ranger")
            args = mock_exec.call_args[0]
            if "--system-prompt" in args:
                sp_idx = args.index("--system-prompt")
                system_prompt = args[sp_idx + 1]
            else:
                p_idx = args.index("-p")
                system_prompt = args[p_idx + 1]

            assert "Borin Ironfist" in system_prompt, "System prompt missing NPC"
            assert "Elara Mosswhisper" in system_prompt, "System prompt missing NPC"

    @pytest.mark.asyncio
    async def test_system_prompt_includes_allowed_classes(self, genre_pack: GenrePack):
        """System prompt must include mechanical archetypes (allowed classes)."""
        from sidequest.agents.freeform_creator import FreeformCreator

        agent = FreeformCreator(genre_pack=genre_pack)
        response = _make_agent_response()
        proc = _make_completed_process(stdout=_subprocess_json_response(response))

        with patch("asyncio.create_subprocess_exec", return_value=proc) as mock_exec:
            await agent._call_claude("A scarred ranger")
            args = mock_exec.call_args[0]
            if "--system-prompt" in args:
                sp_idx = args.index("--system-prompt")
                system_prompt = args[sp_idx + 1]
            else:
                p_idx = args.index("-p")
                system_prompt = args[p_idx + 1]

            for cls in genre_pack.rules.allowed_classes:
                assert cls in system_prompt, f"System prompt missing class: {cls}"

    @pytest.mark.asyncio
    async def test_system_prompt_includes_allowed_races(self, genre_pack: GenrePack):
        """System prompt must include allowed races."""
        from sidequest.agents.freeform_creator import FreeformCreator

        agent = FreeformCreator(genre_pack=genre_pack)
        response = _make_agent_response()
        proc = _make_completed_process(stdout=_subprocess_json_response(response))

        with patch("asyncio.create_subprocess_exec", return_value=proc) as mock_exec:
            await agent._call_claude("A scarred ranger")
            args = mock_exec.call_args[0]
            if "--system-prompt" in args:
                sp_idx = args.index("--system-prompt")
                system_prompt = args[sp_idx + 1]
            else:
                p_idx = args.index("-p")
                system_prompt = args[p_idx + 1]

            for race in genre_pack.rules.allowed_races:
                assert race in system_prompt, f"System prompt missing race: {race}"

    @pytest.mark.asyncio
    async def test_system_prompt_includes_world_lore(self, genre_pack: GenrePack):
        """System prompt must include world name and setting context."""
        from sidequest.agents.freeform_creator import FreeformCreator

        agent = FreeformCreator(genre_pack=genre_pack)
        response = _make_agent_response()
        proc = _make_completed_process(stdout=_subprocess_json_response(response))

        with patch("asyncio.create_subprocess_exec", return_value=proc) as mock_exec:
            await agent._call_claude("A scarred ranger")
            args = mock_exec.call_args[0]
            if "--system-prompt" in args:
                sp_idx = args.index("--system-prompt")
                system_prompt = args[sp_idx + 1]
            else:
                p_idx = args.index("-p")
                system_prompt = args[p_idx + 1]

            assert "Erathis" in system_prompt, "System prompt missing world name"


# ---------------------------------------------------------------------------
# AC3: Agent maps description to closest existing archetype with justification
# ---------------------------------------------------------------------------


class TestArchetypeMapping:
    """Agent must map freeform descriptions to mechanical archetypes."""

    @pytest.mark.asyncio
    async def test_interpret_returns_mapping_result(self, genre_pack: GenrePack):
        """interpret() must return a structured result with archetype mapping."""
        from sidequest.agents.freeform_creator import FreeformCreator

        agent = FreeformCreator(genre_pack=genre_pack)
        response = _make_agent_response(
            archetype="Ranger",
            archetype_justification="Forest survival skills map to Ranger",
        )
        proc = _make_completed_process(stdout=_subprocess_json_response(response))

        with patch("asyncio.create_subprocess_exec", return_value=proc):
            result = await agent.interpret(
                "I grew up alone in the northern forests, tracking wolves and surviving on roots"
            )

        assert result.archetype == "Ranger"
        assert result.archetype_justification != ""

    @pytest.mark.asyncio
    async def test_archetype_must_be_allowed_class(self, genre_pack: GenrePack):
        """Mapped archetype must be in allowed_classes — agent remaps if not."""
        from sidequest.agents.freeform_creator import FreeformCreator

        agent = FreeformCreator(genre_pack=genre_pack)
        # Claude returns Wizard which isn't allowed
        response = _make_agent_response(archetype="Wizard", char_class="Wizard")
        proc = _make_completed_process(stdout=_subprocess_json_response(response))

        with patch("asyncio.create_subprocess_exec", return_value=proc):
            result = await agent.interpret("I am a powerful wizard wielding arcane forces")

        assert result.archetype in genre_pack.rules.allowed_classes
        assert result.archetype != "Wizard"

    @pytest.mark.asyncio
    async def test_archetype_justification_is_present(self, genre_pack: GenrePack):
        """Result must include a justification for why this archetype was chosen."""
        from sidequest.agents.freeform_creator import FreeformCreator

        agent = FreeformCreator(genre_pack=genre_pack)
        response = _make_agent_response()
        proc = _make_completed_process(stdout=_subprocess_json_response(response))

        with patch("asyncio.create_subprocess_exec", return_value=proc):
            result = await agent.interpret("A battle-scarred warrior from the plains")

        assert hasattr(result, "archetype_justification")
        assert len(result.archetype_justification) > 10  # Not just a word


# ---------------------------------------------------------------------------
# AC4: Agent identifies lore connections with explanations
# ---------------------------------------------------------------------------


class TestLoreConnections:
    """Agent must identify connections to existing genre pack lore."""

    @pytest.mark.asyncio
    async def test_result_has_lore_connections(self, genre_pack: GenrePack):
        """Result must include lore_connections list."""
        from sidequest.agents.freeform_creator import FreeformCreator

        agent = FreeformCreator(genre_pack=genre_pack)
        response = _make_agent_response()
        proc = _make_completed_process(stdout=_subprocess_json_response(response))

        with patch("asyncio.create_subprocess_exec", return_value=proc):
            result = await agent.interpret("A ranger who patrols the border forests")

        assert hasattr(result, "lore_connections")
        assert len(result.lore_connections) >= 1

    @pytest.mark.asyncio
    async def test_lore_connection_has_explanation(self, genre_pack: GenrePack):
        """Each lore connection must include an explanation of the link."""
        from sidequest.agents.freeform_creator import FreeformCreator

        agent = FreeformCreator(genre_pack=genre_pack)
        response = _make_agent_response()
        proc = _make_completed_process(stdout=_subprocess_json_response(response))

        with patch("asyncio.create_subprocess_exec", return_value=proc):
            result = await agent.interpret("A ranger who patrols the border forests")

        for conn in result.lore_connections:
            assert conn.explanation != "", f"Lore connection to {conn.name} missing explanation"

    @pytest.mark.asyncio
    async def test_lore_connection_has_type(self, genre_pack: GenrePack):
        """Each connection must specify its type (faction, npc_relationship, location)."""
        from sidequest.agents.freeform_creator import FreeformCreator

        agent = FreeformCreator(genre_pack=genre_pack)
        response = _make_agent_response()
        proc = _make_completed_process(stdout=_subprocess_json_response(response))

        with patch("asyncio.create_subprocess_exec", return_value=proc):
            result = await agent.interpret("A ranger who patrols the border forests")

        valid_types = {"faction", "npc_relationship", "location"}
        for conn in result.lore_connections:
            assert conn.type in valid_types, f"Invalid lore connection type: {conn.type}"

    @pytest.mark.asyncio
    async def test_faction_connection_maps_to_known_faction(self, genre_pack: GenrePack):
        """Faction connections must reference factions that exist in the genre pack."""
        from sidequest.agents.freeform_creator import FreeformCreator

        agent = FreeformCreator(genre_pack=genre_pack)
        response = _make_agent_response(
            lore_connections=[
                {
                    "type": "faction",
                    "name": "Thornwatch",
                    "explanation": "Your forest patrol aligns with Thornwatch's mission.",
                },
            ]
        )
        proc = _make_completed_process(stdout=_subprocess_json_response(response))

        with patch("asyncio.create_subprocess_exec", return_value=proc):
            result = await agent.interpret("A ranger who patrols the border forests")

        faction_names = {f.name for f in genre_pack.lore.factions}
        faction_conns = [c for c in result.lore_connections if c.type == "faction"]
        for conn in faction_conns:
            assert conn.name in faction_names, (
                f"Faction '{conn.name}' not in genre pack factions: {faction_names}"
            )

    @pytest.mark.asyncio
    async def test_npc_connection_maps_to_known_npc(self, genre_pack: GenrePack):
        """NPC connections must reference NPCs that exist in the genre pack."""
        from sidequest.agents.freeform_creator import FreeformCreator

        agent = FreeformCreator(genre_pack=genre_pack)
        response = _make_agent_response(
            lore_connections=[
                {
                    "type": "npc_relationship",
                    "name": "Elara Mosswhisper",
                    "explanation": "Fellow forest guardian and natural mentor.",
                },
            ]
        )
        proc = _make_completed_process(stdout=_subprocess_json_response(response))

        with patch("asyncio.create_subprocess_exec", return_value=proc):
            result = await agent.interpret("A ranger from the Greenveil")

        npc_names = {a.name for a in genre_pack.archetypes}
        npc_conns = [c for c in result.lore_connections if c.type == "npc_relationship"]
        for conn in npc_conns:
            assert conn.name in npc_names, (
                f"NPC '{conn.name}' not in genre pack archetypes: {npc_names}"
            )


# ---------------------------------------------------------------------------
# AC5: Non-mapping inventions flagged for player canonization
# ---------------------------------------------------------------------------


class TestPlayerInventions:
    """Inventions that don't map to lore must be flagged for 18-3 canonization."""

    @pytest.mark.asyncio
    async def test_result_has_player_inventions_field(self, genre_pack: GenrePack):
        """Result must include a player_inventions list."""
        from sidequest.agents.freeform_creator import FreeformCreator

        agent = FreeformCreator(genre_pack=genre_pack)
        response = _make_agent_response(player_inventions=[])
        proc = _make_completed_process(stdout=_subprocess_json_response(response))

        with patch("asyncio.create_subprocess_exec", return_value=proc):
            result = await agent.interpret("A ranger who patrols the border forests")

        assert hasattr(result, "player_inventions")

    @pytest.mark.asyncio
    async def test_unknown_faction_becomes_invention(self, genre_pack: GenrePack):
        """References to non-existent factions should be flagged as inventions."""
        from sidequest.agents.freeform_creator import FreeformCreator

        agent = FreeformCreator(genre_pack=genre_pack)
        response = _make_agent_response(
            lore_connections=[],
            player_inventions=[
                {
                    "type": "faction",
                    "name": "The Moonborn Covenant",
                    "description": "Player-invented secret society of moon worshippers",
                },
            ],
        )
        proc = _make_completed_process(stdout=_subprocess_json_response(response))

        with patch("asyncio.create_subprocess_exec", return_value=proc):
            result = await agent.interpret(
                "I am an agent of the Moonborn Covenant, a secret society of moon worshippers"
            )

        assert len(result.player_inventions) >= 1
        assert any("Moonborn" in inv.name for inv in result.player_inventions)

    @pytest.mark.asyncio
    async def test_invention_has_description(self, genre_pack: GenrePack):
        """Each player invention must include a description for canonization."""
        from sidequest.agents.freeform_creator import FreeformCreator

        agent = FreeformCreator(genre_pack=genre_pack)
        response = _make_agent_response(
            player_inventions=[
                {
                    "type": "location",
                    "name": "The Shattered Spire",
                    "description": "A ruined wizard tower on the edge of the Greenveil",
                },
            ],
        )
        proc = _make_completed_process(stdout=_subprocess_json_response(response))

        with patch("asyncio.create_subprocess_exec", return_value=proc):
            result = await agent.interpret(
                "I lived near the Shattered Spire, a ruined wizard tower"
            )

        for inv in result.player_inventions:
            assert inv.description != "", f"Invention '{inv.name}' missing description"

    @pytest.mark.asyncio
    async def test_inventions_separated_from_lore_connections(self, genre_pack: GenrePack):
        """Known lore connections and player inventions must be in separate lists."""
        from sidequest.agents.freeform_creator import FreeformCreator

        agent = FreeformCreator(genre_pack=genre_pack)
        response = _make_agent_response(
            lore_connections=[
                {
                    "type": "faction",
                    "name": "Thornwatch",
                    "explanation": "Matches your forest patrol background.",
                },
            ],
            player_inventions=[
                {
                    "type": "faction",
                    "name": "The Moonborn Covenant",
                    "description": "Player-invented secret society",
                },
            ],
        )
        proc = _make_completed_process(stdout=_subprocess_json_response(response))

        with patch("asyncio.create_subprocess_exec", return_value=proc):
            result = await agent.interpret(
                "A Thornwatch ranger who secretly serves the Moonborn Covenant"
            )

        lore_names = {c.name for c in result.lore_connections}
        inv_names = {i.name for i in result.player_inventions}
        assert lore_names & inv_names == set(), (
            "Same name appears in both lore_connections and player_inventions"
        )


# ---------------------------------------------------------------------------
# AC6: Rule of Cool — genie-wish treatment for power grabs
# ---------------------------------------------------------------------------


class TestRuleOfCool:
    """Power grabs in freeform descriptions get genie-wish treatment."""

    @pytest.mark.asyncio
    async def test_power_grab_detected(self, genre_pack: GenrePack):
        """Agent must detect power-grab descriptions and flag them."""
        from sidequest.agents.freeform_creator import FreeformCreator

        agent = FreeformCreator(genre_pack=genre_pack)
        response = _make_agent_response(power_grab=True)
        proc = _make_completed_process(stdout=_subprocess_json_response(response))

        with patch("asyncio.create_subprocess_exec", return_value=proc):
            result = await agent.interpret(
                "I am an immortal demigod who can kill anything with one hit "
                "and I have a bag of infinite gold"
            )

        assert result.power_grab_detected is True

    @pytest.mark.asyncio
    async def test_power_grab_generates_consequence(self, genre_pack: GenrePack):
        """Power grabs must produce a GenieWish consequence, not a flat refusal."""
        from sidequest.agents.freeform_creator import FreeformCreator

        agent = FreeformCreator(genre_pack=genre_pack)
        response = _make_agent_response(power_grab=True)
        proc = _make_completed_process(stdout=_subprocess_json_response(response))

        with patch("asyncio.create_subprocess_exec", return_value=proc):
            result = await agent.interpret(
                "I am an all-powerful immortal with unlimited magic"
            )

        assert result.consequence is not None
        assert isinstance(result.consequence, GenieWish)

    @pytest.mark.asyncio
    async def test_normal_description_no_power_grab(self, genre_pack: GenrePack):
        """Normal descriptions should not trigger power-grab detection."""
        from sidequest.agents.freeform_creator import FreeformCreator

        agent = FreeformCreator(genre_pack=genre_pack)
        response = _make_agent_response(power_grab=False)
        proc = _make_completed_process(stdout=_subprocess_json_response(response))

        with patch("asyncio.create_subprocess_exec", return_value=proc):
            result = await agent.interpret(
                "A humble farmer who picked up a sword after bandits burned the village"
            )

        assert result.power_grab_detected is False
        assert result.consequence is None

    @pytest.mark.asyncio
    async def test_power_grab_still_produces_character(self, genre_pack: GenrePack):
        """Even with power grab, agent must still map to a valid archetype (nerfed)."""
        from sidequest.agents.freeform_creator import FreeformCreator

        agent = FreeformCreator(genre_pack=genre_pack)
        response = _make_agent_response(
            power_grab=True,
            archetype="Fighter",
            archetype_justification="Your martial prowess maps to Fighter (powers scaled to mortal level).",
        )
        proc = _make_completed_process(stdout=_subprocess_json_response(response))

        with patch("asyncio.create_subprocess_exec", return_value=proc):
            result = await agent.interpret(
                "I am an immortal warrior who slays dragons with my bare hands"
            )

        # Must still produce a valid archetype even when power grab detected
        assert result.archetype in genre_pack.rules.allowed_classes

    def test_consequence_engine_integration(self):
        """WishConsequenceEngine must detect power-grab keywords."""
        engine = WishConsequenceEngine()
        result = engine.evaluate(
            player_name="TestPlayer",
            action_text="I wish for infinite gold and immortality",
        )
        assert result is not None
        assert isinstance(result, GenieWish)

    def test_consequence_engine_normal_text(self):
        """Normal text should not trigger the consequence engine."""
        engine = WishConsequenceEngine()
        result = engine.evaluate(
            player_name="TestPlayer",
            action_text="I pick up my sword and head to the tavern",
        )
        assert result is None


# ---------------------------------------------------------------------------
# AC3 + AC4: Full interpret() integration
# ---------------------------------------------------------------------------


class TestInterpretIntegration:
    """Full integration tests for interpret() — mapping + lore + inventions."""

    @pytest.mark.asyncio
    async def test_interpret_returns_creation_result(self, genre_pack: GenrePack):
        """interpret() must return a FreeformCreationResult (or equivalent)."""
        from sidequest.agents.freeform_creator import FreeformCreationResult, FreeformCreator

        agent = FreeformCreator(genre_pack=genre_pack)
        response = _make_agent_response()
        proc = _make_completed_process(stdout=_subprocess_json_response(response))

        with patch("asyncio.create_subprocess_exec", return_value=proc):
            result = await agent.interpret("A scarred ranger from the northern forests")

        assert isinstance(result, FreeformCreationResult)

    @pytest.mark.asyncio
    async def test_result_includes_character_fields(self, genre_pack: GenrePack):
        """Result must include basic character fields (name, race, class, backstory)."""
        from sidequest.agents.freeform_creator import FreeformCreator

        agent = FreeformCreator(genre_pack=genre_pack)
        response = _make_agent_response()
        proc = _make_completed_process(stdout=_subprocess_json_response(response))

        with patch("asyncio.create_subprocess_exec", return_value=proc):
            result = await agent.interpret("I am Kael, a ranger from the northern forests")

        assert result.name != ""
        assert result.race in genre_pack.rules.allowed_races
        assert result.char_class in genre_pack.rules.allowed_classes
        assert result.backstory != ""

    @pytest.mark.asyncio
    async def test_result_to_character(self, genre_pack: GenrePack):
        """Result must be convertible to a full Character model."""
        from sidequest.agents.freeform_creator import FreeformCreator

        agent = FreeformCreator(genre_pack=genre_pack)
        response = _make_agent_response()
        proc = _make_completed_process(stdout=_subprocess_json_response(response))

        with patch("asyncio.create_subprocess_exec", return_value=proc):
            result = await agent.interpret("I am Kael, a ranger from the northern forests")

        character = result.to_character(genre_pack)
        assert isinstance(character, Character)
        assert character.name == result.name
        assert character.char_class == result.char_class

    @pytest.mark.asyncio
    async def test_result_to_character_has_lore_anchors(self, genre_pack: GenrePack):
        """Character built from result must carry lore_anchors from lore_connections."""
        from sidequest.agents.freeform_creator import FreeformCreator

        agent = FreeformCreator(genre_pack=genre_pack)
        response = _make_agent_response()
        proc = _make_completed_process(stdout=_subprocess_json_response(response))

        with patch("asyncio.create_subprocess_exec", return_value=proc):
            result = await agent.interpret("A ranger who patrols the Greenveil for Thornwatch")

        character = result.to_character(genre_pack)
        anchor_types = {a["type"] for a in character.lore_anchors}
        assert "faction" in anchor_types or "npc_relationship" in anchor_types


# ---------------------------------------------------------------------------
# Error handling and edge cases
# ---------------------------------------------------------------------------


class TestErrorHandling:
    """Graceful degradation when Claude subprocess fails or returns garbage."""

    @pytest.mark.asyncio
    async def test_subprocess_failure_returns_fallback(self, genre_pack: GenrePack):
        """Non-zero exit code → graceful fallback, not crash."""
        from sidequest.agents.freeform_creator import FreeformCreator

        agent = FreeformCreator(genre_pack=genre_pack)
        proc = _make_completed_process(
            stdout=b"", stderr=b"Error", returncode=1
        )

        with patch("asyncio.create_subprocess_exec", return_value=proc):
            result = await agent.interpret("A scarred ranger from the north")

        # Must still return a usable result, not raise
        assert result is not None
        assert result.archetype in genre_pack.rules.allowed_classes

    @pytest.mark.asyncio
    async def test_malformed_json_returns_fallback(self, genre_pack: GenrePack):
        """Unparseable JSON from Claude → fallback to keyword extraction."""
        from sidequest.agents.freeform_creator import FreeformCreator

        agent = FreeformCreator(genre_pack=genre_pack)
        bad_envelope = json.dumps({"type": "result", "result": "not json at all"}).encode()
        proc = _make_completed_process(stdout=bad_envelope)

        with patch("asyncio.create_subprocess_exec", return_value=proc):
            result = await agent.interpret("I am Kael the ranger")

        assert result is not None
        assert result.name != ""

    @pytest.mark.asyncio
    async def test_timeout_returns_fallback(self, genre_pack: GenrePack):
        """Subprocess timeout → fallback, not crash."""
        from sidequest.agents.freeform_creator import FreeformCreator

        agent = FreeformCreator(genre_pack=genre_pack)

        async def timeout_communicate():
            raise asyncio.TimeoutError("Claude timed out")

        proc = AsyncMock()
        proc.communicate = timeout_communicate
        proc.returncode = -1

        with patch("asyncio.create_subprocess_exec", return_value=proc):
            result = await agent.interpret("A scarred ranger from the north")

        assert result is not None

    @pytest.mark.asyncio
    async def test_empty_description_handled(self, genre_pack: GenrePack):
        """Empty or whitespace-only description should not crash."""
        from sidequest.agents.freeform_creator import FreeformCreator

        agent = FreeformCreator(genre_pack=genre_pack)
        response = _make_agent_response()
        proc = _make_completed_process(stdout=_subprocess_json_response(response))

        with patch("asyncio.create_subprocess_exec", return_value=proc):
            result = await agent.interpret("")

        assert result is not None

    @pytest.mark.asyncio
    async def test_partial_response_fills_defaults(self, genre_pack: GenrePack):
        """Partial response from Claude → fill missing fields with defaults."""
        from sidequest.agents.freeform_creator import FreeformCreator

        agent = FreeformCreator(genre_pack=genre_pack)
        partial = {"archetype": "Fighter", "name": "Grog"}
        proc = _make_completed_process(stdout=_subprocess_json_response(partial))

        with patch("asyncio.create_subprocess_exec", return_value=proc):
            result = await agent.interpret("Me Grog. Grog smash.")

        assert result.name == "Grog"
        assert result.archetype == "Fighter"
        # Missing fields should have defaults, not crash
        assert result.lore_connections is not None
        assert result.player_inventions is not None


# ---------------------------------------------------------------------------
# Result model structure
# ---------------------------------------------------------------------------


class TestResultModel:
    """FreeformCreationResult must be a well-structured Pydantic model."""

    def test_result_model_importable(self):
        from sidequest.agents.freeform_creator import FreeformCreationResult

        assert FreeformCreationResult is not None

    def test_result_model_has_required_fields(self):
        from sidequest.agents.freeform_creator import FreeformCreationResult

        fields = FreeformCreationResult.model_fields
        assert "archetype" in fields
        assert "archetype_justification" in fields
        assert "lore_connections" in fields
        assert "player_inventions" in fields
        assert "power_grab_detected" in fields
        assert "name" in fields
        assert "race" in fields
        assert "char_class" in fields
        assert "backstory" in fields

    def test_lore_connection_model_importable(self):
        from sidequest.agents.freeform_creator import LoreConnection

        assert LoreConnection is not None

    def test_player_invention_model_importable(self):
        from sidequest.agents.freeform_creator import PlayerInvention

        assert PlayerInvention is not None
