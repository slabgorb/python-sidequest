"""Party status sidebar — PartyPanel and PartyMemberCard widgets."""

from typing import Any

from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QPixmap, QColor, QPainter
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QScrollArea,
)


class PartyMemberCard(QWidget):
    """Displays a single party member's status: portrait, name, HP bar, badges."""

    def __init__(self, member: dict[str, Any], parent: QWidget | None = None):
        super().__init__(parent)
        self._member = member

        layout = QHBoxLayout(self)

        # Portrait (64x64)
        self.portrait_label = QLabel()
        self.portrait_label.setMaximumSize(QSize(64, 64))
        self.portrait_label.setMinimumSize(QSize(64, 64))
        if member.get("portrait_url"):
            # Real portrait loading would go here; for now placeholder
            self._set_placeholder()
        else:
            self._set_placeholder()
        layout.addWidget(self.portrait_label)

        # Right side: name, HP, statuses
        right = QVBoxLayout()

        self.name_label = QLabel(member["name"])
        right.addWidget(self.name_label)

        self.hp_bar = QProgressBar()
        self.hp_bar.setMaximum(member["max_hp"])
        self.hp_bar.setValue(member["current_hp"])
        right.addWidget(self.hp_bar)

        # Status effect badges
        self._status_labels: list[QLabel] = []
        if member.get("status_effects"):
            status_layout = QHBoxLayout()
            for effect in member["status_effects"]:
                badge = QLabel(effect)
                self._status_labels.append(badge)
                status_layout.addWidget(badge)
            right.addLayout(status_layout)

        layout.addLayout(right)

    def _set_placeholder(self) -> None:
        """Set a grey silhouette placeholder pixmap."""
        pixmap = QPixmap(64, 64)
        pixmap.fill(QColor(128, 128, 128))
        self.portrait_label.setPixmap(pixmap)

    def status_effect_texts(self) -> list[str]:
        """Return list of status effect label texts."""
        return [label.text() for label in self._status_labels]


class PartyPanel(QWidget):
    """Scrollable sidebar showing all party member cards."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)

        outer_layout = QVBoxLayout(self)

        # Collapse/expand button
        self.collapse_btn = QPushButton("\u25c0")
        self.collapse_btn.clicked.connect(self._toggle_collapse)
        outer_layout.addWidget(self.collapse_btn)

        # Scroll area for member cards
        self._scroll_area = QScrollArea()
        self._scroll_area.setWidgetResizable(True)
        outer_layout.addWidget(self._scroll_area)

        # Inner container for cards
        self._container = QWidget()
        self._card_layout = QVBoxLayout(self._container)
        self._card_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self._scroll_area.setWidget(self._container)

        self._cards: list[PartyMemberCard] = []
        self._content_visible = True

    def update_members(self, members: list[dict[str, Any]]) -> None:
        """Replace all cards with new member data."""
        # Clear existing cards
        for card in self._cards:
            self._card_layout.removeWidget(card)
            card.deleteLater()
        self._cards.clear()

        # Add new cards
        for member in members:
            card = PartyMemberCard(member)
            self._cards.append(card)
            self._card_layout.addWidget(card)

    def member_count(self) -> int:
        """Return the number of member cards currently displayed."""
        return len(self._cards)

    def content_visible(self) -> bool:
        """Return whether the scroll area content is visible."""
        return self._content_visible

    def _toggle_collapse(self) -> None:
        """Toggle visibility of the scroll area."""
        self._content_visible = not self._content_visible
        self._scroll_area.setVisible(self._content_visible)
        self.collapse_btn.setText("\u25c0" if self._content_visible else "\u25b6")
