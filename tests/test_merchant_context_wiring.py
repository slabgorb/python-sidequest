"""Tests for merchant context wiring into NPC agent.

Story 23-7: Wire merchant context to NPC agent for shopping interactions
TDD RED — all tests should fail until implementation exists.

When a player talks to a merchant NPC, the orchestrator should inject
merchant-specific context (inventory, prices, disposition) into the NPC
agent's prompt so the NPC can facilitate shopping through natural dialogue.

Acceptance criteria:
  AC1: Orchestrator detects merchant NPCs (role="merchant") during context build
  AC2: format_merchant_context() output is appended to NPC agent context
  AC3: Non-merchant NPCs get standard context without merchant block
  AC4: Merchant context includes wares, prices, and gold
  AC5: Disposition affects the merchant context (friendly/hostile pricing cues)
"""

from unittest.mock import AsyncMock, patch

import pytest

from sidequest.game.character import Character
from sidequest.game.item import Inventory, Item, ItemCategory, ItemRarity
from sidequest.game.npc import NPC, NPCRegistry
from sidequest.game.state import GameState
from sidequest.game.shopping import format_merchant_context


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_sword() -> Item:
    return Item(
        id="iron_sword",
        name="Iron Sword",
        description="A sturdy iron blade",
        category=ItemCategory.WEAPON,
        value=50,
        weight=3.0,
        rarity=ItemRarity.COMMON,
        power_level=2,
        tags=["melee"],
        lore="Militia issue",
        narrative_weight=0.2,
    )


def _make_potion() -> Item:
    return Item(
        id="healing_potion",
        name="Healing Potion",
        description="A small red vial",
        category=ItemCategory.CONSUMABLE,
        value=25,
        weight=0.3,
        rarity=ItemRarity.COMMON,
        power_level=0,
        tags=["healing"],
        lore="Brewed by hedge witches",
        narrative_weight=0.05,
    )


def _make_merchant_npc(
    name: str = "Old Marta",
    disposition: int = 15,
) -> NPC:
    return NPC(
        name=name,
        role="merchant",
        description="A stout trader with weathered hands",
        personality="Shrewd but fair",
        disposition=disposition,
        inventory=Inventory(
            items=[_make_sword(), _make_potion()],
            gold=200,
        ),
    )


def _make_guard_npc() -> NPC:
    return NPC(
        name="Captain Brynn",
        role="guard",
        description="A stern-faced guard captain",
        personality="Vigilant and suspicious",
        disposition=5,
    )


def _make_player() -> Character:
    return Character(
        name="Thorin",
        char_class="Fighter",
        inventory=Inventory(gold=100),
    )


def _make_game_state(npcs: list[NPC] | None = None) -> GameState:
    """Build a minimal GameState with player and optional NPCs."""
    player = _make_player()
    state = GameState(characters=[player])
    if npcs:
        for npc in npcs:
            state.npc_registry.add(npc)
    return state


def _build_orchestrator(state: GameState, genre_pack=None):
    """Construct an Orchestrator wired to the given state."""
    from sidequest.orchestrator import Orchestrator
    from sidequest.prompt_builder import PromptBuilder
    from sidequest.agents.intent_router import IntentRouter
    from unittest.mock import MagicMock

    orch = Orchestrator.__new__(Orchestrator)
    orch.state = state
    orch.genre_pack = genre_pack
    orch.channel = None
    orch._lore_retriever = None
    orch._wish_engine = MagicMock()
    orch._wish_engine.evaluate = MagicMock(return_value=None)
    orch.quiet_turn_count = 0
    orch.pacing_threshold = 3
    orch._theme = None
    orch._routing_config = None
    orch._pending_escalation_beats = []
    orch._continuity_corrections = ""
    orch._npc_prompt_builder = None
    orch._scenario_pack = None
    orch._scenario_assignment = None
    orch._pacing_runtime = None
    orch._placed_evidence = []
    orch.intent_router = IntentRouter()
    orch.prompt_builder = PromptBuilder(
        genre_pack=genre_pack,
        state=state,
        wish_engine=orch._wish_engine,
        lore_retriever=None,
        npc_prompt_builder=None,
        intent_router=orch.intent_router,
    )
    return orch


# ---------------------------------------------------------------------------
# AC1: Orchestrator detects merchant NPCs during context build
# ---------------------------------------------------------------------------


class TestMerchantDetection:
    """The orchestrator must recognize when the target NPC is a merchant."""

    def test_merchant_role_detected(self):
        """An NPC with role='merchant' should be recognized as a merchant."""
        merchant = _make_merchant_npc()
        state = _make_game_state([merchant])
        orch = _build_orchestrator(state)

        # Patch _extract_target_npc to return our merchant's name
        orch.intent_router._extract_target_npc = lambda inp, st: merchant.name

        context = orch._build_agent_context("npc", f"talk to {merchant.name}")
        # The context should contain merchant wares info
        assert "Wares" in context or "wares" in context.lower()

    def test_non_merchant_no_wares_block(self):
        """A non-merchant NPC should NOT get merchant context injected."""
        guard = _make_guard_npc()
        state = _make_game_state([guard])
        orch = _build_orchestrator(state)

        orch.intent_router._extract_target_npc = lambda inp, st: guard.name

        context = orch._build_agent_context("npc", f"talk to {guard.name}")
        assert "Wares" not in context


# ---------------------------------------------------------------------------
# AC2: format_merchant_context() output is appended to NPC agent context
# ---------------------------------------------------------------------------


class TestMerchantContextInclusion:
    """Merchant context must appear in the assembled NPC agent prompt."""

    def test_merchant_context_includes_item_names_with_prices(self):
        """Merchant's inventory items should appear WITH prices (not just names)."""
        merchant = _make_merchant_npc()
        state = _make_game_state([merchant])
        orch = _build_orchestrator(state)
        orch.intent_router._extract_target_npc = lambda inp, st: merchant.name

        context = orch._build_agent_context("npc", f"talk to {merchant.name}")
        # Must include the merchant wares format: "Item (category) — N gold"
        assert "Iron Sword (weapon)" in context and "50 gold" in context
        assert "Healing Potion (consumable)" in context and "25 gold" in context

    def test_merchant_context_includes_prices(self):
        """Item prices (values) should appear in the context."""
        merchant = _make_merchant_npc()
        state = _make_game_state([merchant])
        orch = _build_orchestrator(state)
        orch.intent_router._extract_target_npc = lambda inp, st: merchant.name

        context = orch._build_agent_context("npc", f"talk to {merchant.name}")
        # The sword costs 50 gold, potion 25 gold
        assert "50" in context
        assert "25" in context

    def test_merchant_context_includes_gold(self):
        """Merchant's available gold should appear in context."""
        merchant = _make_merchant_npc()
        state = _make_game_state([merchant])
        orch = _build_orchestrator(state)
        orch.intent_router._extract_target_npc = lambda inp, st: merchant.name

        context = orch._build_agent_context("npc", f"talk to {merchant.name}")
        assert "200" in context

    def test_format_merchant_context_output_in_built_context(self):
        """The exact output of format_merchant_context should be a substring."""
        merchant = _make_merchant_npc()
        expected = format_merchant_context(merchant)

        state = _make_game_state([merchant])
        orch = _build_orchestrator(state)
        orch.intent_router._extract_target_npc = lambda inp, st: merchant.name

        context = orch._build_agent_context("npc", f"talk to {merchant.name}")
        assert expected in context


# ---------------------------------------------------------------------------
# AC3: Non-merchant NPCs get standard context only
# ---------------------------------------------------------------------------


class TestNonMerchantContext:
    """Non-merchants must not leak merchant context."""

    def test_guard_has_no_merchant_section(self):
        """A guard NPC should have no 'Wares' section."""
        guard = _make_guard_npc()
        state = _make_game_state([guard])
        orch = _build_orchestrator(state)
        orch.intent_router._extract_target_npc = lambda inp, st: guard.name

        context = orch._build_agent_context("npc", f"talk to {guard.name}")
        assert "Wares" not in context
        assert "Merchant's gold" not in context

    def test_merchant_and_guard_both_present(self):
        """When both exist, only the targeted merchant gets merchant context."""
        merchant = _make_merchant_npc()
        guard = _make_guard_npc()
        state = _make_game_state([merchant, guard])
        orch = _build_orchestrator(state)

        # Target the guard — should NOT get merchant context
        orch.intent_router._extract_target_npc = lambda inp, st: guard.name
        guard_ctx = orch._build_agent_context("npc", f"talk to {guard.name}")
        assert "Wares" not in guard_ctx

        # Target the merchant — SHOULD get merchant context
        orch.intent_router._extract_target_npc = lambda inp, st: merchant.name
        merchant_ctx = orch._build_agent_context("npc", f"talk to {merchant.name}")
        assert "Wares" in merchant_ctx


# ---------------------------------------------------------------------------
# AC4: Merchant context includes wares, prices, and gold
# ---------------------------------------------------------------------------


class TestMerchantContextContent:
    """format_merchant_context produces the expected content."""

    def test_empty_inventory_merchant(self):
        """A merchant with no inventory says 'nothing for sale'."""
        merchant = NPC(
            name="Broke Bob",
            role="merchant",
            inventory=Inventory(),
        )
        ctx = format_merchant_context(merchant)
        assert "nothing for sale" in ctx.lower()

    def test_structured_items_listed(self):
        """Structured items appear with name, category, and value."""
        merchant = _make_merchant_npc()
        ctx = format_merchant_context(merchant)
        assert "Iron Sword" in ctx
        assert "weapon" in ctx.lower()
        assert "50" in ctx

    def test_unstructured_items_listed(self):
        """Unstructured string items also appear."""
        merchant = NPC(
            name="Junk Dealer",
            role="merchant",
            inventory=Inventory(
                unstructured=["Mysterious Map", "Rusty Key"],
                gold=50,
            ),
        )
        ctx = format_merchant_context(merchant)
        assert "Mysterious Map" in ctx
        assert "Rusty Key" in ctx


# ---------------------------------------------------------------------------
# AC5: Disposition affects the merchant context
# ---------------------------------------------------------------------------


class TestDispositionInContext:
    """Merchant disposition should be visible in the wired context."""

    def test_friendly_merchant_disposition_in_context(self):
        """A friendly merchant's disposition should appear in NPC context."""
        merchant = _make_merchant_npc(disposition=30)
        state = _make_game_state([merchant])
        orch = _build_orchestrator(state)
        orch.intent_router._extract_target_npc = lambda inp, st: merchant.name

        context = orch._build_agent_context("npc", f"talk to {merchant.name}")
        # Disposition should be visible (either in NPC context or merchant context)
        assert "30" in context or "friendly" in context.lower()

    def test_hostile_merchant_disposition_in_context(self):
        """A hostile merchant's disposition should appear in NPC context."""
        merchant = _make_merchant_npc(disposition=-20)
        state = _make_game_state([merchant])
        orch = _build_orchestrator(state)
        orch.intent_router._extract_target_npc = lambda inp, st: merchant.name

        context = orch._build_agent_context("npc", f"talk to {merchant.name}")
        assert "-20" in context or "hostile" in context.lower()


# ---------------------------------------------------------------------------
# Integration: orchestrator imports format_merchant_context
# ---------------------------------------------------------------------------


class TestOrchestratorImport:
    """The orchestrator must import the merchant context formatter."""

    def test_orchestrator_uses_format_merchant_context(self):
        """Verify the orchestrator actually calls format_merchant_context."""
        merchant = _make_merchant_npc()
        state = _make_game_state([merchant])
        orch = _build_orchestrator(state)
        orch.intent_router._extract_target_npc = lambda inp, st: merchant.name

        with patch(
            "sidequest.prompt_builder.format_merchant_context",
            wraps=format_merchant_context,
        ) as mock_fmt:
            context = orch._build_agent_context("npc", f"talk to {merchant.name}")
            mock_fmt.assert_called_once_with(merchant)
