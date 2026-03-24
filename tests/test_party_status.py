"""Tests for party status sidebar — protocol, widgets, and server integration.

Story 43-3: Party status sidebar (portraits, HP, status effects)
TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: Sidebar visible after character selection
  AC2: PARTY_STATUS messages update all cards
  AC3: HP bar shows hp / max_hp ratio
  AC4: Status effect badges display correctly
  AC5: Portrait loads from URL or shows placeholder
  AC6: Collapse/expand works with QSplitter
  AC7: Server sends PARTY_STATUS after narration
"""

import sys
from unittest.mock import MagicMock, patch

import pytest


# ---------------------------------------------------------------------------
# AC2 / AC7: PARTY_STATUS protocol — MessageType and payload format
# ---------------------------------------------------------------------------


class TestPartyStatusMessageType:
    """PARTY_STATUS must exist as a recognized message type."""

    def test_party_status_type_importable(self):
        """MessageType enum is importable from server protocol."""
        from sidequest.server.protocol import MessageType

        assert MessageType is not None

    def test_party_status_enum_member(self):
        """MessageType has a PARTY_STATUS member."""
        from sidequest.server.protocol import MessageType

        assert hasattr(MessageType, "PARTY_STATUS")
        assert MessageType.PARTY_STATUS.value == "PARTY_STATUS"

    def test_game_message_importable(self):
        """GameMessage class is importable from server protocol."""
        from sidequest.server.protocol import GameMessage

        assert GameMessage is not None

    def test_game_message_party_status_construction(self):
        """GameMessage can be constructed with PARTY_STATUS type."""
        from sidequest.server.protocol import GameMessage, MessageType

        msg = GameMessage(type=MessageType.PARTY_STATUS, payload={"members": []})
        assert msg.type == MessageType.PARTY_STATUS

    def test_game_message_serializes_to_dict(self):
        """GameMessage serializes to a dict with type and payload keys."""
        from sidequest.server.protocol import GameMessage, MessageType

        msg = GameMessage(
            type=MessageType.PARTY_STATUS,
            payload={"members": [{"name": "Kael", "current_hp": 8, "max_hp": 10}]},
        )
        d = msg.to_dict()
        assert d["type"] == "PARTY_STATUS"
        assert "payload" in d


class TestPartyStatusPayload:
    """PARTY_STATUS payload format — list of party member data."""

    def _make_payload(self, members=None):
        """Helper to build a PARTY_STATUS payload."""
        if members is None:
            members = [
                {
                    "name": "Kael",
                    "portrait_url": "http://localhost:8080/portraits/kael.png",
                    "current_hp": 8,
                    "max_hp": 10,
                    "status_effects": ["poisoned"],
                },
                {
                    "name": "Lyra",
                    "portrait_url": None,
                    "current_hp": 12,
                    "max_hp": 12,
                    "status_effects": [],
                },
            ]
        return {"members": members}

    def test_payload_has_members_list(self):
        """Payload contains a 'members' key with a list."""
        payload = self._make_payload()
        assert isinstance(payload["members"], list)
        assert len(payload["members"]) == 2

    def test_member_has_required_fields(self):
        """Each member dict has name, portrait_url, current_hp, max_hp, status_effects."""
        payload = self._make_payload()
        required = {"name", "portrait_url", "current_hp", "max_hp", "status_effects"}
        for member in payload["members"]:
            assert required.issubset(member.keys()), (
                f"Missing fields: {required - member.keys()}"
            )

    def test_status_effects_is_list_of_strings(self):
        """status_effects is a list of string labels."""
        payload = self._make_payload()
        effects = payload["members"][0]["status_effects"]
        assert isinstance(effects, list)
        assert all(isinstance(e, str) for e in effects)

    def test_portrait_url_nullable(self):
        """portrait_url can be None (no portrait available)."""
        payload = self._make_payload()
        assert payload["members"][1]["portrait_url"] is None

    def test_empty_party(self):
        """Empty members list is valid for an empty party."""
        payload = self._make_payload(members=[])
        assert payload["members"] == []

    def test_hp_values_are_integers(self):
        """current_hp and max_hp are integers."""
        payload = self._make_payload()
        for member in payload["members"]:
            assert isinstance(member["current_hp"], int)
            assert isinstance(member["max_hp"], int)


class TestCharacterToPartyMember:
    """Character model can produce party member data for PARTY_STATUS."""

    def test_character_to_party_dict(self):
        """Character has a to_party_status() method returning member dict."""
        from sidequest.game.character import Character

        char = Character(
            name="Kael",
            hp=8,
            max_hp=10,
            statuses=["poisoned", "blessed"],
        )
        data = char.to_party_status()
        assert data["name"] == "Kael"
        assert data["current_hp"] == 8
        assert data["max_hp"] == 10
        assert data["status_effects"] == ["poisoned", "blessed"]

    def test_character_party_dict_portrait_url_default_none(self):
        """Character without portrait_url returns None in party dict."""
        from sidequest.game.character import Character

        char = Character(name="Lyra", hp=12, max_hp=12)
        data = char.to_party_status()
        assert data["portrait_url"] is None

    def test_character_party_dict_with_portrait(self):
        """Character with portrait_url includes it in party dict."""
        from sidequest.game.character import Character

        char = Character(name="Kael", hp=10, max_hp=10)
        char.portrait_url = "http://localhost:8080/portraits/kael.png"
        data = char.to_party_status()
        assert data["portrait_url"] == "http://localhost:8080/portraits/kael.png"

    def test_character_party_dict_empty_statuses(self):
        """Character with no statuses returns empty list."""
        from sidequest.game.character import Character

        char = Character(name="Mira", hp=6, max_hp=6, statuses=[])
        data = char.to_party_status()
        assert data["status_effects"] == []

    def test_character_party_dict_multiple_effects(self):
        """Character with multiple status effects includes all."""
        from sidequest.game.character import Character

        char = Character(
            name="Thane",
            hp=3,
            max_hp=15,
            statuses=["poisoned", "charmed", "blessed"],
        )
        data = char.to_party_status()
        assert set(data["status_effects"]) == {"poisoned", "charmed", "blessed"}


# ---------------------------------------------------------------------------
# AC1 / AC2 / AC3 / AC4 / AC5 / AC6: PartyPanel and PartyMemberCard widgets
# ---------------------------------------------------------------------------


class TestPartyPanelWidget:
    """PartyPanel is a scrollable container of PartyMemberCard widgets."""

    @pytest.fixture(autouse=True)
    def _ensure_qapp(self):
        from PySide6.QtWidgets import QApplication

        self.qapp = QApplication.instance() or QApplication(sys.argv)

    def test_party_panel_importable(self):
        """PartyPanel widget is importable."""
        from sidequest.client.party_panel import PartyPanel

        assert PartyPanel is not None

    def test_party_panel_is_qwidget(self):
        """PartyPanel is a QWidget subclass."""
        from PySide6.QtWidgets import QWidget

        from sidequest.client.party_panel import PartyPanel

        assert issubclass(PartyPanel, QWidget)

    def test_party_panel_instantiates(self):
        """PartyPanel can be instantiated."""
        from sidequest.client.party_panel import PartyPanel

        panel = PartyPanel()
        assert panel is not None

    def test_party_panel_update_members_empty(self):
        """update_members([]) clears the panel — no cards shown."""
        from sidequest.client.party_panel import PartyPanel

        panel = PartyPanel()
        panel.update_members([])
        assert panel.member_count() == 0

    def test_party_panel_update_members_adds_cards(self):
        """update_members() creates one PartyMemberCard per member."""
        from sidequest.client.party_panel import PartyMemberCard, PartyPanel

        panel = PartyPanel()
        members = [
            {
                "name": "Kael",
                "portrait_url": None,
                "current_hp": 8,
                "max_hp": 10,
                "status_effects": [],
            },
            {
                "name": "Lyra",
                "portrait_url": None,
                "current_hp": 12,
                "max_hp": 12,
                "status_effects": ["blessed"],
            },
        ]
        panel.update_members(members)
        assert panel.member_count() == 2

    def test_party_panel_update_replaces_old_cards(self):
        """Calling update_members() again replaces previous cards."""
        from sidequest.client.party_panel import PartyPanel

        panel = PartyPanel()
        panel.update_members(
            [{"name": "Kael", "portrait_url": None, "current_hp": 10, "max_hp": 10, "status_effects": []}]
        )
        assert panel.member_count() == 1

        panel.update_members(
            [
                {"name": "Kael", "portrait_url": None, "current_hp": 10, "max_hp": 10, "status_effects": []},
                {"name": "Lyra", "portrait_url": None, "current_hp": 12, "max_hp": 12, "status_effects": []},
            ]
        )
        assert panel.member_count() == 2

    def test_party_panel_has_scroll_area(self):
        """PartyPanel uses a QScrollArea for overflow."""
        from PySide6.QtWidgets import QScrollArea

        from sidequest.client.party_panel import PartyPanel

        panel = PartyPanel()
        scroll_areas = panel.findChildren(QScrollArea)
        assert len(scroll_areas) >= 1, "PartyPanel should contain a QScrollArea"


class TestPartyMemberCard:
    """PartyMemberCard displays a single party member's status."""

    @pytest.fixture(autouse=True)
    def _ensure_qapp(self):
        from PySide6.QtWidgets import QApplication

        self.qapp = QApplication.instance() or QApplication(sys.argv)

    def _make_member(self, **overrides):
        defaults = {
            "name": "Kael",
            "portrait_url": None,
            "current_hp": 8,
            "max_hp": 10,
            "status_effects": ["poisoned"],
        }
        defaults.update(overrides)
        return defaults

    def test_member_card_importable(self):
        """PartyMemberCard widget is importable."""
        from sidequest.client.party_panel import PartyMemberCard

        assert PartyMemberCard is not None

    def test_member_card_is_qwidget(self):
        """PartyMemberCard is a QWidget subclass."""
        from PySide6.QtWidgets import QWidget

        from sidequest.client.party_panel import PartyMemberCard

        assert issubclass(PartyMemberCard, QWidget)

    def test_member_card_displays_name(self):
        """Card shows the character name."""
        from sidequest.client.party_panel import PartyMemberCard

        card = PartyMemberCard(self._make_member(name="Kael"))
        assert card.name_label.text() == "Kael"

    def test_member_card_hp_bar_value(self):
        """AC3: HP bar value reflects current_hp / max_hp ratio."""
        from sidequest.client.party_panel import PartyMemberCard

        card = PartyMemberCard(self._make_member(current_hp=8, max_hp=10))
        assert card.hp_bar.maximum() == 10
        assert card.hp_bar.value() == 8

    def test_member_card_hp_bar_full(self):
        """HP bar at full health."""
        from sidequest.client.party_panel import PartyMemberCard

        card = PartyMemberCard(self._make_member(current_hp=10, max_hp=10))
        assert card.hp_bar.value() == card.hp_bar.maximum()

    def test_member_card_hp_bar_zero(self):
        """HP bar at zero (unconscious/dead)."""
        from sidequest.client.party_panel import PartyMemberCard

        card = PartyMemberCard(self._make_member(current_hp=0, max_hp=10))
        assert card.hp_bar.value() == 0

    def test_member_card_status_effects_displayed(self):
        """AC4: Status effect badges are shown."""
        from sidequest.client.party_panel import PartyMemberCard

        card = PartyMemberCard(
            self._make_member(status_effects=["poisoned", "charmed"])
        )
        badge_texts = card.status_effect_texts()
        assert "poisoned" in badge_texts
        assert "charmed" in badge_texts

    def test_member_card_no_status_effects(self):
        """No status badges when status_effects is empty."""
        from sidequest.client.party_panel import PartyMemberCard

        card = PartyMemberCard(self._make_member(status_effects=[]))
        assert card.status_effect_texts() == []

    def test_member_card_portrait_placeholder_when_null(self):
        """AC5: Portrait shows placeholder silhouette when portrait_url is None."""
        from sidequest.client.party_panel import PartyMemberCard

        card = PartyMemberCard(self._make_member(portrait_url=None))
        pixmap = card.portrait_label.pixmap()
        assert pixmap is not None, "Should show placeholder pixmap when no URL"
        assert not pixmap.isNull()

    def test_member_card_portrait_size(self):
        """Portrait label is 64x64 pixels."""
        from sidequest.client.party_panel import PartyMemberCard

        card = PartyMemberCard(self._make_member())
        size = card.portrait_label.maximumSize()
        assert size.width() == 64
        assert size.height() == 64


# ---------------------------------------------------------------------------
# AC6: Collapse / expand sidebar with QSplitter
# ---------------------------------------------------------------------------


class TestPartySidebarIntegration:
    """PartyPanel integrated into main window via QSplitter."""

    @pytest.fixture(autouse=True)
    def _ensure_qapp(self):
        from PySide6.QtWidgets import QApplication

        self.qapp = QApplication.instance() or QApplication(sys.argv)

    def test_main_window_has_splitter(self):
        """SidequestClientApp uses a QSplitter as central widget."""
        from PySide6.QtWidgets import QSplitter

        from sidequest.client.app import SidequestClientApp

        window = SidequestClientApp()
        splitter = window.findChild(QSplitter)
        assert splitter is not None, "Window should contain a QSplitter"
        window.close()

    def test_splitter_contains_party_panel(self):
        """QSplitter contains a PartyPanel on the right side."""
        from sidequest.client.app import SidequestClientApp
        from sidequest.client.party_panel import PartyPanel

        window = SidequestClientApp()
        panels = window.findChildren(PartyPanel)
        assert len(panels) == 1, "Window should contain exactly one PartyPanel"
        window.close()

    def test_collapse_button_exists(self):
        """PartyPanel has a collapse toggle button."""
        from sidequest.client.party_panel import PartyPanel

        panel = PartyPanel()
        assert hasattr(panel, "collapse_btn"), "PartyPanel should have collapse_btn"
        assert panel.collapse_btn.text() in ("\u25c0", "\u25b6"), (
            "Collapse button should show arrow"
        )

    def test_collapse_hides_content(self):
        """Clicking collapse button hides the member cards area."""
        from sidequest.client.party_panel import PartyPanel

        panel = PartyPanel()
        panel.update_members(
            [{"name": "Kael", "portrait_url": None, "current_hp": 10, "max_hp": 10, "status_effects": []}]
        )
        panel.collapse_btn.click()
        assert not panel.content_visible(), "Content should be hidden after collapse"

    def test_expand_shows_content(self):
        """Clicking collapse button again re-shows the member cards."""
        from sidequest.client.party_panel import PartyPanel

        panel = PartyPanel()
        panel.update_members(
            [{"name": "Kael", "portrait_url": None, "current_hp": 10, "max_hp": 10, "status_effects": []}]
        )
        panel.collapse_btn.click()  # collapse
        panel.collapse_btn.click()  # expand
        assert panel.content_visible(), "Content should be visible after expand"


# ---------------------------------------------------------------------------
# AC7: Server broadcasts PARTY_STATUS after state changes
# ---------------------------------------------------------------------------


class TestServerBroadcastsPartyStatus:
    """Server sends PARTY_STATUS after narration and state changes."""

    def test_server_has_broadcast_party_status_method(self):
        """GameServer has a broadcast_party_status() method."""
        from sidequest.server.app import GameServer

        server = GameServer.__new__(GameServer)
        assert hasattr(server, "broadcast_party_status")
        assert callable(server.broadcast_party_status)

    @pytest.mark.asyncio
    async def test_broadcast_party_status_builds_correct_payload(self):
        """broadcast_party_status() constructs payload from character list."""
        from sidequest.game.character import Character
        from sidequest.server.app import GameServer

        server = GameServer.__new__(GameServer)
        server._characters = [
            Character(name="Kael", hp=8, max_hp=10, statuses=["poisoned"]),
            Character(name="Lyra", hp=12, max_hp=12, statuses=[]),
        ]
        server.orchestrator = None
        # Mock the async broadcast to capture calls
        sent = []

        async def _capture(msg_type, payload):
            sent.append({"type": msg_type.value, "payload": payload})

        server.broadcast = _capture
        server.clients = {}

        await server.broadcast_party_status()

        assert len(sent) == 1
        payload = sent[0]["payload"]
        assert len(payload["members"]) == 2
        assert payload["members"][0]["name"] == "Kael"
        assert payload["members"][0]["current_hp"] == 8
        assert payload["members"][1]["name"] == "Lyra"

    @pytest.mark.asyncio
    async def test_broadcast_party_status_empty_party(self):
        """broadcast_party_status() with no characters sends empty members."""
        from sidequest.server.app import GameServer

        server = GameServer.__new__(GameServer)
        server._characters = []
        server.orchestrator = None
        sent = []

        async def _capture(msg_type, payload):
            sent.append({"type": msg_type.value, "payload": payload})

        server.broadcast = _capture
        server.clients = {}

        await server.broadcast_party_status()

        assert len(sent) == 1
        assert sent[0]["payload"]["members"] == []

    @pytest.mark.asyncio
    async def test_broadcast_type_is_party_status(self):
        """Broadcast message type field is 'PARTY_STATUS'."""
        from sidequest.server.app import GameServer
        from sidequest.server.protocol import MessageType

        server = GameServer.__new__(GameServer)
        server._characters = []
        server.orchestrator = None
        sent = []

        async def _capture(msg_type, payload):
            sent.append({"type": msg_type, "payload": payload})

        server.broadcast = _capture
        server.clients = {}

        await server.broadcast_party_status()

        assert sent[0]["type"] == MessageType.PARTY_STATUS
