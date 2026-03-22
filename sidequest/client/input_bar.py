"""Action input bar for the game client."""

from PySide6.QtCore import QEvent, Qt, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


class InputBar(QWidget):
    """Text input bar with submit button and optional aside field."""

    action_submitted = Signal(str, object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._default_placeholder = "What do you do?"

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        row = QHBoxLayout()
        self._action_input = QLineEdit()
        self._action_input.setPlaceholderText(self._default_placeholder)
        self._action_input.installEventFilter(self)
        row.addWidget(self._action_input)

        self._submit_btn = QPushButton("Send")
        self._submit_btn.clicked.connect(self._on_submit)
        row.addWidget(self._submit_btn)

        layout.addLayout(row)

        self._aside_input = QLineEdit()
        self._aside_input.setPlaceholderText("Aside (secret note to Narrator)")
        self._aside_input.setVisible(False)
        layout.addWidget(self._aside_input)

        self.show()

    def eventFilter(self, obj, event):
        if obj is self._action_input and event.type() == QEvent.KeyPress:
            if event.key() == Qt.Key_Return:
                if event.modifiers() & Qt.ShiftModifier:
                    self._toggle_aside()
                    return True
                self._on_submit()
                return True
            if event.key() == Qt.Key_Escape:
                self._action_input.clear()
                self._aside_input.clear()
                return True
        return super().eventFilter(obj, event)

    def _toggle_aside(self):
        self._aside_input.setVisible(not self._aside_input.isVisible())

    def _on_submit(self):
        text = self._action_input.text().strip()
        if not text:
            return

        aside = None
        if self._aside_input.isVisible():
            aside_text = self._aside_input.text().strip()
            if aside_text:
                aside = aside_text

        self.action_submitted.emit(text, aside)
        self._action_input.clear()
        self._aside_input.clear()
        self._action_input.setEnabled(False)
        self._action_input.setPlaceholderText("Waiting...")

    def on_narration_received(self):
        """Re-enable input after narration response."""
        self._action_input.setEnabled(True)
        self._action_input.setPlaceholderText(self._default_placeholder)
        self._action_input.setFocus()
