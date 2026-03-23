"""Tests for the Genie Wish Consequence Engine (Story 18-7).

The consequence engine evaluates player actions that cross the mechanical
advantage line and generates ironic consequences instead of flat refusals.
Per SOUL.md Rule of Cool: "Fun failures are better than flat refusals,
and clever consequences teach better than 'no'."

Consequence categories: Backfire, Attention, Cost, Curse.
"""

from __future__ import annotations

import pytest

from sidequest.game.consequence import (
    ConsequenceCategory,
    GenieWish,
    WishConsequenceEngine,
    WishStatus,
)
from sidequest.game.character import Character
from sidequest.game.item import Inventory, Item
from sidequest.game.state import GameState


# ---------------------------------------------------------------------------
# AC-1: Power-grab inventions receive ironic consequences, never flat refusals
# ---------------------------------------------------------------------------


class TestConsequenceCategories:
    """ConsequenceCategory enum covers all four specified types."""

    def test_backfire_category_exists(self) -> None:
        assert ConsequenceCategory.BACKFIRE == "backfire"

    def test_attention_category_exists(self) -> None:
        assert ConsequenceCategory.ATTENTION == "attention"

    def test_cost_category_exists(self) -> None:
        assert ConsequenceCategory.COST == "cost"

    def test_curse_category_exists(self) -> None:
        assert ConsequenceCategory.CURSE == "curse"

    def test_all_categories_are_strings(self) -> None:
        """All categories should be string enums for JSON serialization."""
        for cat in ConsequenceCategory:
            assert isinstance(cat.value, str)

    def test_exactly_four_categories(self) -> None:
        """Only the four specified categories exist — no extras."""
        assert len(ConsequenceCategory) == 4


class TestWishStatus:
    """WishStatus enum tracks wish lifecycle."""

    def test_pending_status(self) -> None:
        assert WishStatus.PENDING == "pending"

    def test_granted_status(self) -> None:
        assert WishStatus.GRANTED == "granted"

    def test_resolved_status(self) -> None:
        assert WishStatus.RESOLVED == "resolved"


class TestGenieWishModel:
    """GenieWish Pydantic model for tracking wishes and consequences."""

    def test_create_wish_with_required_fields(self) -> None:
        wish = GenieWish(
            wisher_name="Thrain",
            wish_text="I want a fully charged plasma rifle",
        )
        assert wish.wisher_name == "Thrain"
        assert wish.wish_text == "I want a fully charged plasma rifle"
        assert wish.status == WishStatus.PENDING

    def test_wish_has_auto_generated_id(self) -> None:
        wish = GenieWish(
            wisher_name="Thrain",
            wish_text="I want unlimited gold",
        )
        assert wish.id  # non-empty
        assert isinstance(wish.id, str)

    def test_wish_default_status_is_pending(self) -> None:
        wish = GenieWish(
            wisher_name="Elara",
            wish_text="I summon a demon army",
        )
        assert wish.status == WishStatus.PENDING

    def test_wish_stores_consequence_category(self) -> None:
        wish = GenieWish(
            wisher_name="Thrain",
            wish_text="I conjure a magic sword",
            consequence_category=ConsequenceCategory.BACKFIRE,
        )
        assert wish.consequence_category == ConsequenceCategory.BACKFIRE

    def test_wish_stores_consequence_description(self) -> None:
        wish = GenieWish(
            wisher_name="Thrain",
            wish_text="I want to fly",
            consequence_category=ConsequenceCategory.CURSE,
            consequence_description="You can fly, but only downward. Violently.",
        )
        assert "downward" in wish.consequence_description

    def test_wish_serializes_to_dict(self) -> None:
        """Wishes must serialize for persistence in game state."""
        wish = GenieWish(
            wisher_name="Thrain",
            wish_text="I want immortality",
            consequence_category=ConsequenceCategory.COST,
        )
        data = wish.model_dump()
        assert data["wisher_name"] == "Thrain"
        assert data["status"] == "pending"
        assert data["consequence_category"] == "cost"

    def test_wish_round_trips_through_json(self) -> None:
        """Wishes must survive save/load cycle."""
        original = GenieWish(
            wisher_name="Elara",
            wish_text="I wish for time travel",
            consequence_category=ConsequenceCategory.ATTENTION,
            consequence_description="The chronomancers notice you.",
            status=WishStatus.GRANTED,
        )
        data = original.model_dump()
        restored = GenieWish(**data)
        assert restored.wisher_name == original.wisher_name
        assert restored.wish_text == original.wish_text
        assert restored.consequence_category == original.consequence_category
        assert restored.status == original.status


# ---------------------------------------------------------------------------
# AC-2: Consequences are fun (generate laughter, not frustration)
# — tested via engine behavior: always produces a consequence, never refuses
# ---------------------------------------------------------------------------


class TestWishConsequenceEngine:
    """WishConsequenceEngine evaluates player actions and classifies them."""

    @pytest.fixture
    def engine(self) -> WishConsequenceEngine:
        return WishConsequenceEngine()

    def test_engine_never_returns_refusal(self, engine: WishConsequenceEngine) -> None:
        """The engine must never return a flat refusal — always a consequence."""
        result = engine.evaluate(
            player_name="Thrain",
            action_text="I pull a fully loaded AK-47 from my backpack",
        )
        assert result is not None
        assert isinstance(result, GenieWish)
        assert result.consequence_category is not None

    def test_engine_returns_none_for_non_power_grab(
        self, engine: WishConsequenceEngine
    ) -> None:
        """Normal actions should not trigger the consequence engine."""
        result = engine.evaluate(
            player_name="Thrain",
            action_text="I walk to the tavern",
        )
        assert result is None

    def test_engine_classifies_weapon_power_grab(
        self, engine: WishConsequenceEngine
    ) -> None:
        """Weapon conjuration is a clear power grab."""
        result = engine.evaluate(
            player_name="Thrain",
            action_text="I pull a magical sword that kills anything in one hit",
        )
        assert result is not None
        assert result.consequence_category in list(ConsequenceCategory)

    def test_engine_classifies_reality_bending(
        self, engine: WishConsequenceEngine
    ) -> None:
        """Reality-bending wishes should trigger consequences."""
        result = engine.evaluate(
            player_name="Elara",
            action_text="I wish to undo the last hour of events",
        )
        assert result is not None
        assert result.consequence_category is not None

    def test_consequence_includes_wish_text(
        self, engine: WishConsequenceEngine
    ) -> None:
        """The consequence should reference what the player asked for."""
        result = engine.evaluate(
            player_name="Thrain",
            action_text="I produce a bag of infinite gold",
        )
        assert result is not None
        assert result.wish_text == "I produce a bag of infinite gold"
        assert result.wisher_name == "Thrain"


# ---------------------------------------------------------------------------
# AC-3: Genie-wished items are flagged to prevent repeated exploitation
# ---------------------------------------------------------------------------


class TestGenieWishItemFlagging:
    """Items created by genie wishes must be tagged to prevent re-exploitation."""

    def test_genie_wished_tag_on_item(self) -> None:
        """Items manifested by genie wishes carry the genie_wished tag."""
        item = Item(
            name="Plasma Rifle",
            tags=["genie_wished"],
            lore="Materialized from a reckless wish. It hums ominously.",
        )
        assert "genie_wished" in item.tags

    def test_inventory_find_genie_wished_items(self) -> None:
        """Inventory.find_by_tag can locate all genie-wished items."""
        inv = Inventory(
            items=[
                Item(name="Normal Sword"),
                Item(name="Cursed Rifle", tags=["genie_wished"]),
                Item(name="Monkey Paw Ring", tags=["genie_wished"]),
            ]
        )
        wished = inv.find_by_tag("genie_wished")
        assert len(wished) == 2
        assert all("genie_wished" in i.tags for i in wished)

    def test_game_state_tracks_active_wishes(self, game_state: GameState) -> None:
        """GameState should track active genie wishes."""
        assert hasattr(game_state, "genie_wishes")
        assert isinstance(game_state.genie_wishes, list)

    def test_game_state_add_wish(self, game_state: GameState) -> None:
        """Can add a genie wish to game state."""
        wish = GenieWish(
            wisher_name="Thrain",
            wish_text="I want a dragon mount",
            consequence_category=ConsequenceCategory.ATTENTION,
        )
        game_state.genie_wishes.append(wish)
        assert len(game_state.genie_wishes) == 1
        assert game_state.genie_wishes[0].wisher_name == "Thrain"

    def test_game_state_wish_persists_through_save_load(
        self, game_state: GameState, tmp_path
    ) -> None:
        """Genie wishes must survive save/load cycle."""
        wish = GenieWish(
            wisher_name="Elara",
            wish_text="I wish for telepathy",
            consequence_category=ConsequenceCategory.CURSE,
            consequence_description="You hear everyone's thoughts. All of them. Always.",
            status=WishStatus.GRANTED,
        )
        game_state.genie_wishes.append(wish)

        # Save and reload
        save_path = tmp_path / "test_save.json"
        save_path.write_text(game_state.model_dump_json(indent=2))
        loaded = GameState.model_validate_json(save_path.read_text())

        assert len(loaded.genie_wishes) == 1
        assert loaded.genie_wishes[0].wish_text == "I wish for telepathy"
        assert loaded.genie_wishes[0].consequence_category == ConsequenceCategory.CURSE
        assert loaded.genie_wishes[0].status == WishStatus.GRANTED

    @pytest.fixture
    def game_state(self) -> GameState:
        return GameState(
            characters=[
                Character(
                    name="Thrain",
                    char_class="Fighter",
                    race="Dwarf",
                    hp=12,
                    max_hp=12,
                ),
                Character(
                    name="Elara",
                    char_class="Wizard",
                    race="Elf",
                    hp=6,
                    max_hp=6,
                ),
            ],
            location="The crossroads outside a small village",
            time_of_day="dusk",
            quest_log={"Find the missing merchant": "active"},
        )


# ---------------------------------------------------------------------------
# AC-4: Genre packs provide tone-appropriate consequence examples
# ---------------------------------------------------------------------------


class TestGenrePackConsequenceConfig:
    """Genre packs should provide consequence examples for the wish engine."""

    def test_prompt_extensions_has_consequence_examples(self) -> None:
        """PromptExtensions model supports genie_wish_examples field."""
        from sidequest.genre.models import PromptExtensions

        ext = PromptExtensions(
            narrator="You are a narrator.",
            genie_wish_examples=[
                {
                    "category": "backfire",
                    "example": "The sword cuts through anything — including its scabbard, your belt, and the floor beneath you.",
                },
                {
                    "category": "attention",
                    "example": "The gold appears — along with the king's seal. The treasury alarm sounds across the city.",
                },
            ],
        )
        assert len(ext.genie_wish_examples) == 2
        assert ext.genie_wish_examples[0]["category"] == "backfire"

    def test_default_prompt_extensions_has_empty_examples(self) -> None:
        """Default PromptExtensions should have empty genie_wish_examples."""
        from sidequest.genre.models import PromptExtensions

        ext = PromptExtensions()
        assert ext.genie_wish_examples == []


# ---------------------------------------------------------------------------
# Narrator context injection — wishes appear in narrator prompt
# ---------------------------------------------------------------------------


class TestNarratorWishContext:
    """Active genie wishes should be formatted into narrator context."""

    def test_format_wish_context_with_active_wishes(self) -> None:
        """Active wishes should produce narrator context text."""
        from sidequest.agents.narrator import format_wish_context

        wishes = [
            GenieWish(
                wisher_name="Thrain",
                wish_text="a bag of infinite gold",
                consequence_category=ConsequenceCategory.ATTENTION,
                consequence_description="The Treasury Guard noticed the surge of gold.",
                status=WishStatus.GRANTED,
            ),
        ]
        context = format_wish_context(wishes)
        assert "Thrain" in context
        assert "infinite gold" in context
        assert "Treasury Guard" in context

    def test_format_wish_context_empty_when_no_wishes(self) -> None:
        """No active wishes should produce empty context."""
        from sidequest.agents.narrator import format_wish_context

        context = format_wish_context([])
        assert context == ""

    def test_format_wish_context_excludes_resolved_wishes(self) -> None:
        """Resolved wishes should not appear in active context."""
        from sidequest.agents.narrator import format_wish_context

        wishes = [
            GenieWish(
                wisher_name="Thrain",
                wish_text="a magic sword",
                consequence_category=ConsequenceCategory.BACKFIRE,
                status=WishStatus.RESOLVED,
            ),
            GenieWish(
                wisher_name="Elara",
                wish_text="telepathy",
                consequence_category=ConsequenceCategory.CURSE,
                status=WishStatus.GRANTED,
            ),
        ]
        context = format_wish_context(wishes)
        assert "magic sword" not in context  # resolved, should be excluded
        assert "telepathy" in context  # granted, still active


# ---------------------------------------------------------------------------
# WorldStatePatch extension for genie wish updates
# ---------------------------------------------------------------------------


class TestWorldStatePatchWishField:
    """WorldStatePatch should support genie_wish updates."""

    def test_patch_accepts_genie_wish_grant(self) -> None:
        from sidequest.agents.world_state import WorldStatePatch

        patch = WorldStatePatch(
            genie_wish=GenieWish(
                wisher_name="Thrain",
                wish_text="I want a magic shield",
                consequence_category=ConsequenceCategory.COST,
                consequence_description="The shield absorbs damage but feeds on your memories.",
                status=WishStatus.GRANTED,
            ).model_dump(),
        )
        assert patch.genie_wish is not None
        assert patch.genie_wish["wisher_name"] == "Thrain"
        assert patch.genie_wish["consequence_category"] == "cost"

    def test_patch_genie_wish_defaults_to_none(self) -> None:
        from sidequest.agents.world_state import WorldStatePatch

        patch = WorldStatePatch()
        assert patch.genie_wish is None


# ---------------------------------------------------------------------------
# Rule-enforcement tests (Python lang-review checklist)
# ---------------------------------------------------------------------------


class TestRuleEnforcement:
    """Tests driven by Python lang-review checklist rules."""

    def test_consequence_category_is_str_enum(self) -> None:
        """Rule: enums should be string enums for JSON safety."""
        import enum

        assert issubclass(ConsequenceCategory, str)
        assert issubclass(ConsequenceCategory, enum.Enum)

    def test_wish_status_is_str_enum(self) -> None:
        """Rule: enums should be string enums for JSON safety."""
        import enum

        assert issubclass(WishStatus, str)
        assert issubclass(WishStatus, enum.Enum)

    def test_genie_wish_has_type_annotations_on_all_fields(self) -> None:
        """Rule #3: Type annotations at boundaries."""
        hints = GenieWish.__annotations__
        assert "wisher_name" in hints
        assert "wish_text" in hints
        assert "status" in hints
        assert "consequence_category" in hints

    def test_engine_evaluate_has_return_type(self) -> None:
        """Rule #3: Public methods must have return type annotations."""
        import inspect

        sig = inspect.signature(WishConsequenceEngine.evaluate)
        assert sig.return_annotation is not inspect.Parameter.empty

    def test_no_mutable_default_on_genie_wish(self) -> None:
        """Rule #2: No mutable defaults in Pydantic models."""
        # Pydantic uses Field(default_factory=...) which is safe,
        # but raw [] or {} defaults would be shared.
        # Verify the model can create two independent instances.
        w1 = GenieWish(wisher_name="A", wish_text="x")
        w2 = GenieWish(wisher_name="B", wish_text="y")
        assert w1.id != w2.id  # unique IDs = no shared state
