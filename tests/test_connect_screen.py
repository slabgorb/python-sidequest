"""Tests for PySide6 connect screen widget.

Story 42-4: Connect screen (URL input, player name)
TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: Connect screen shown on launch with URL pre-populated from --client
  AC2: Validation rejects empty player name
  AC3: Validation rejects bad URL (must start with ws:// or wss://)
  AC4: Successful connect transitions to game view
  AC5: Player ID is a valid UUID4
  AC6: URL normalized to always end with /ws
"""

import re

import pytest
from PySide6.QtWidgets import QApplication, QLineEdit, QPushButton

pytestmark = pytest.mark.usefixtures("qapp")

UUID4_RE = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$"
)


# ---------------------------------------------------------------------------
# AC1: ConnectScreen exists and has required widgets
# ---------------------------------------------------------------------------


class TestConnectScreenStructure:
    """ConnectScreen widget has URL input, name input, and Connect button."""

    def test_connect_screen_importable(self):
        """ConnectScreen can be imported."""
        from sidequest.client.connect_screen import ConnectScreen

        assert ConnectScreen is not None

    def test_has_url_input(self):
        """ConnectScreen has a QLineEdit for the server URL."""
        from sidequest.client.connect_screen import ConnectScreen

        screen = ConnectScreen()
        url_fields = [
            w for w in screen.findChildren(QLineEdit)
            if "url" in (w.objectName() or "").lower()
            or "ws://" in (w.placeholderText() or "").lower()
            or "ws://" in (w.text() or "").lower()
        ]
        assert len(url_fields) >= 1, "ConnectScreen must have a URL input field"

    def test_has_name_input(self):
        """ConnectScreen has a QLineEdit for the player name."""
        from sidequest.client.connect_screen import ConnectScreen

        screen = ConnectScreen()
        name_fields = [
            w for w in screen.findChildren(QLineEdit)
            if "name" in (w.objectName() or "").lower()
            or "name" in (w.placeholderText() or "").lower()
        ]
        assert len(name_fields) >= 1, "ConnectScreen must have a player name input"

    def test_has_connect_button(self):
        """ConnectScreen has a Connect button."""
        from sidequest.client.connect_screen import ConnectScreen

        screen = ConnectScreen()
        buttons = screen.findChildren(QPushButton)
        button_texts = [b.text().lower() for b in buttons]
        assert any("connect" in t for t in button_texts), (
            f"ConnectScreen must have a Connect button, found: {button_texts}"
        )

    def test_default_url_prefilled(self):
        """URL field has a default value (ws://localhost:8765)."""
        from sidequest.client.connect_screen import ConnectScreen

        screen = ConnectScreen()
        url_fields = screen.findChildren(QLineEdit)
        url_texts = [w.text() for w in url_fields if "ws://" in (w.text() or "")]
        assert len(url_texts) >= 1, "URL field should have a default ws:// value"

    def test_cli_url_prepopulates(self):
        """When a URL is passed, it pre-populates the URL field."""
        from sidequest.client.connect_screen import ConnectScreen

        screen = ConnectScreen(url="wss://my-server.trycloudflare.com/ws")
        url_fields = screen.findChildren(QLineEdit)
        url_texts = [w.text() for w in url_fields]
        assert any("my-server" in t for t in url_texts), (
            f"CLI URL should pre-populate, found: {url_texts}"
        )


# ---------------------------------------------------------------------------
# AC2 + AC3: Validation
# ---------------------------------------------------------------------------


class TestConnectScreenValidation:
    """Connect button validates URL and player name before connecting."""

    def test_empty_name_shows_error(self):
        """Pressing Connect with empty name shows an error message."""
        from sidequest.client.connect_screen import ConnectScreen

        screen = ConnectScreen()
        # Set URL but leave name empty
        for w in screen.findChildren(QLineEdit):
            if "url" in (w.objectName() or "").lower() or "ws://" in (w.text() or ""):
                w.setText("ws://localhost:8765")

        # Click connect
        for b in screen.findChildren(QPushButton):
            if "connect" in b.text().lower():
                b.click()

        QApplication.instance().processEvents()

        # Should show error text somewhere
        all_text = screen.findChild(type(screen), "") or screen
        # Check for error label
        from PySide6.QtWidgets import QLabel
        labels = screen.findChildren(QLabel)
        label_texts = " ".join(l.text() for l in labels)
        assert "name" in label_texts.lower() or "required" in label_texts.lower(), (
            f"Expected name validation error, found labels: {label_texts}"
        )

    def test_invalid_url_shows_error(self):
        """A URL not starting with ws:// or wss:// shows an error."""
        from sidequest.client.connect_screen import ConnectScreen

        screen = ConnectScreen()
        # Set invalid URL and valid name
        for w in screen.findChildren(QLineEdit):
            name = (w.objectName() or "").lower()
            placeholder = (w.placeholderText() or "").lower()
            if "url" in name or "ws://" in w.text():
                w.setText("http://not-a-websocket.com")
            elif "name" in name or "name" in placeholder:
                w.setText("Kael")

        for b in screen.findChildren(QPushButton):
            if "connect" in b.text().lower():
                b.click()

        QApplication.instance().processEvents()

        from PySide6.QtWidgets import QLabel
        labels = screen.findChildren(QLabel)
        label_texts = " ".join(l.text() for l in labels)
        assert "ws://" in label_texts.lower() or "invalid" in label_texts.lower(), (
            f"Expected URL validation error, found labels: {label_texts}"
        )

    def test_connect_button_disabled_when_fields_empty(self):
        """Connect button is disabled until both fields have values."""
        from sidequest.client.connect_screen import ConnectScreen

        screen = ConnectScreen(url="")  # No default URL
        # Clear all line edits
        for w in screen.findChildren(QLineEdit):
            w.clear()
        QApplication.instance().processEvents()

        buttons = screen.findChildren(QPushButton)
        connect_btn = next(b for b in buttons if "connect" in b.text().lower())
        assert not connect_btn.isEnabled(), (
            "Connect button should be disabled when fields are empty"
        )


# ---------------------------------------------------------------------------
# AC4: Connect emits signal with (url, player_name)
# ---------------------------------------------------------------------------


class TestConnectSignal:
    """Connect button emits a signal with connection details."""

    def test_connect_requested_signal_exists(self):
        """ConnectScreen has a connect_requested signal."""
        from sidequest.client.connect_screen import ConnectScreen

        screen = ConnectScreen()
        assert hasattr(screen, "connect_requested"), (
            "ConnectScreen must have a connect_requested signal"
        )

    def test_connect_emits_url_and_name(self):
        """Valid connect emits signal with (url, player_name)."""
        from sidequest.client.connect_screen import ConnectScreen

        screen = ConnectScreen(url="ws://localhost:8765")
        results = []
        screen.connect_requested.connect(lambda url, name: results.append((url, name)))

        # Fill in name
        for w in screen.findChildren(QLineEdit):
            name = (w.objectName() or "").lower()
            placeholder = (w.placeholderText() or "").lower()
            if "name" in name or "name" in placeholder:
                w.setText("Kael")

        # Click connect
        for b in screen.findChildren(QPushButton):
            if "connect" in b.text().lower():
                b.click()

        QApplication.instance().processEvents()

        assert len(results) == 1, f"Expected 1 signal emission, got {len(results)}"
        url, player_name = results[0]
        assert "localhost" in url
        assert player_name == "Kael"


# ---------------------------------------------------------------------------
# AC5: Player ID is a UUID4
# ---------------------------------------------------------------------------


class TestPlayerID:
    """Player ID generated on connect is a valid UUID4."""

    def test_player_id_is_uuid4(self):
        """The player_id generated at connect time matches UUID4 format."""
        from sidequest.client.connect_screen import ConnectScreen

        screen = ConnectScreen(url="ws://localhost:8765")
        # Fill name
        for w in screen.findChildren(QLineEdit):
            if "name" in (w.objectName() or "").lower() or "name" in (w.placeholderText() or "").lower():
                w.setText("Kael")

        for b in screen.findChildren(QPushButton):
            if "connect" in b.text().lower():
                b.click()

        QApplication.instance().processEvents()

        assert hasattr(screen, "player_id"), "ConnectScreen should expose player_id"
        assert UUID4_RE.match(screen.player_id), (
            f"player_id should be UUID4, got: {screen.player_id}"
        )


# ---------------------------------------------------------------------------
# AC6: URL normalization
# ---------------------------------------------------------------------------


class TestURLNormalization:
    """URLs are normalized to always end with /ws."""

    def test_url_without_path_gets_ws_appended(self):
        """wss://foo.trycloudflare.com -> wss://foo.trycloudflare.com/ws"""
        from sidequest.client.connect_screen import ConnectScreen

        screen = ConnectScreen(url="wss://foo.trycloudflare.com")
        results = []
        screen.connect_requested.connect(lambda url, name: results.append(url))

        for w in screen.findChildren(QLineEdit):
            if "name" in (w.objectName() or "").lower() or "name" in (w.placeholderText() or "").lower():
                w.setText("Kael")

        for b in screen.findChildren(QPushButton):
            if "connect" in b.text().lower():
                b.click()

        QApplication.instance().processEvents()

        assert len(results) == 1
        assert results[0].endswith("/ws"), (
            f"URL should be normalized to end with /ws, got: {results[0]}"
        )

    def test_url_already_with_ws_unchanged(self):
        """wss://foo.trycloudflare.com/ws stays unchanged."""
        from sidequest.client.connect_screen import ConnectScreen

        screen = ConnectScreen(url="wss://foo.trycloudflare.com/ws")
        results = []
        screen.connect_requested.connect(lambda url, name: results.append(url))

        for w in screen.findChildren(QLineEdit):
            if "name" in (w.objectName() or "").lower() or "name" in (w.placeholderText() or "").lower():
                w.setText("Kael")

        for b in screen.findChildren(QPushButton):
            if "connect" in b.text().lower():
                b.click()

        QApplication.instance().processEvents()

        assert len(results) == 1
        assert results[0] == "wss://foo.trycloudflare.com/ws"
