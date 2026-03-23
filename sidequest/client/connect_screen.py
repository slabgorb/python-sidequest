"""Connect screen widget for server URL and player name input."""

import uuid

from PySide6.QtCore import QSettings, Signal
from PySide6.QtWidgets import (
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

_DEFAULT_URL = "ws://localhost:8765"


class ConnectScreen(QWidget):
    """Screen for entering server URL and player name before connecting."""

    connect_requested = Signal(str, str)

    def __init__(self, url=None, parent=None):
        super().__init__(parent)
        self.player_id = ""

        layout = QVBoxLayout(self)

        self._url_input = QLineEdit()
        self._url_input.setObjectName("url_input")
        self._url_input.setText(url if url is not None else _DEFAULT_URL)
        layout.addWidget(QLabel("Server URL"))
        layout.addWidget(self._url_input)

        self._settings = QSettings("SideQuest", "GameClient")

        self._name_input = QLineEdit()
        self._name_input.setObjectName("name_input")
        self._name_input.setPlaceholderText("Player name")
        saved_name = self._settings.value("player_name", "")
        if saved_name:
            self._name_input.setText(saved_name)
        layout.addWidget(QLabel("Player Name"))
        layout.addWidget(self._name_input)

        self._error_label = QLabel("")
        layout.addWidget(self._error_label)

        self._connect_btn = QPushButton("Connect")
        self._connect_btn.setObjectName("connect_button")
        self._connect_btn.setEnabled(False)
        layout.addWidget(self._connect_btn)

        self._url_input.textChanged.connect(self._update_button_state)
        self._name_input.textChanged.connect(self._update_button_state)
        self._connect_btn.clicked.connect(self._on_connect)

        self._update_button_state()

    def _update_button_state(self):
        has_url = bool(self._url_input.text().strip())
        has_name = bool(self._name_input.text().strip())
        self._connect_btn.setEnabled(has_url and has_name)

    def _normalize_url(self, url):
        if not url.endswith("/ws"):
            url = url.rstrip("/") + "/ws"
        return url

    def _on_connect(self):
        self._error_label.setText("")
        name = self._name_input.text().strip()
        url = self._url_input.text().strip()

        if not name:
            self._error_label.setText("Player name is required")
            return

        if not (url.startswith("ws://") or url.startswith("wss://")):
            self._error_label.setText("Invalid URL — must start with ws:// or wss://")
            return

        url = self._normalize_url(url)
        self.player_id = str(uuid.uuid4())
        self._settings.setValue("player_name", name)
        self.connect_requested.emit(url, name)
