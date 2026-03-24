"""Action input bar for the game client."""

from PySide6.QtCore import QEvent, Qt, Signal
from PySide6.QtGui import QFontMetrics
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)


class _ActionInput(QTextEdit):
    """Multi-line text input that submits on Enter, newline on Shift+Enter."""

    submitted = Signal()

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Return, Qt.Key_Enter):
            if event.modifiers() & Qt.ShiftModifier:
                super().keyPressEvent(event)  # insert newline
            else:
                self.submitted.emit()
            return
        if event.key() == Qt.Key_Escape:
            self.clear()
            return
        # Emacs keybindings
        if event.modifiers() & Qt.ControlModifier:
            cursor = self.textCursor()
            if event.key() == Qt.Key_K:
                # Kill to end of line
                cursor.movePosition(cursor.MoveOperation.EndOfBlock, cursor.MoveMode.KeepAnchor)
                cursor.removeSelectedText()
                self.setTextCursor(cursor)
                return
            if event.key() == Qt.Key_A:
                # Beginning of line
                cursor.movePosition(cursor.MoveOperation.StartOfBlock)
                self.setTextCursor(cursor)
                return
            if event.key() == Qt.Key_E:
                # End of line
                cursor.movePosition(cursor.MoveOperation.EndOfBlock)
                self.setTextCursor(cursor)
                return
            if event.key() == Qt.Key_U:
                # Kill whole line
                cursor.movePosition(cursor.MoveOperation.StartOfBlock)
                cursor.movePosition(cursor.MoveOperation.EndOfBlock, cursor.MoveMode.KeepAnchor)
                cursor.removeSelectedText()
                self.setTextCursor(cursor)
                return
        super().keyPressEvent(event)


class InputBar(QWidget):
    """Multi-line text input bar with submit button and optional aside field."""

    action_submitted = Signal(str, object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._default_placeholder = "What do you do?"

        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(4)

        row = QHBoxLayout()
        row.setSpacing(4)
        self._action_input = _ActionInput()
        self._action_input.setObjectName("action_input")
        self._action_input.setPlaceholderText(self._default_placeholder)
        self._action_input.setMinimumHeight(60)
        self._action_input.setMaximumHeight(120)
        self._action_input.submitted.connect(self._on_submit)
        row.addWidget(self._action_input)

        self._submit_btn = QPushButton("Send")
        self._submit_btn.setObjectName("send_button")
        self._submit_btn.setFixedWidth(60)
        self._submit_btn.clicked.connect(self._on_submit)
        row.addWidget(self._submit_btn, alignment=Qt.AlignBottom)

        layout.addLayout(row)

        self._aside_input = QLineEdit()
        self._aside_input.setObjectName("aside_input")
        self._aside_input.setPlaceholderText("Aside (secret note to Narrator)")
        self._aside_input.setVisible(False)
        self._aside_input.returnPressed.connect(self._on_submit)
        layout.addWidget(self._aside_input)

        self.show()

    def _toggle_aside(self):
        self._aside_input.setVisible(not self._aside_input.isVisible())

    def _on_submit(self):
        text = self._action_input.toPlainText().strip()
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
