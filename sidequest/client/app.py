"""PySide6 client application window."""

import asyncio

from PySide6.QtCore import QSize
from PySide6.QtWidgets import QMainWindow

from sidequest.client.narrative_view import NarrativeView


class SidequestClientApp(QMainWindow):
    """Main application window for the SideQuest game client."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("SideQuest")
        self.setMinimumSize(QSize(800, 600))

        self.narrative_view = NarrativeView()
        self.setCentralWidget(self.narrative_view)

    def closeEvent(self, event):
        """Cancel all running asyncio tasks on window close."""
        loop = None
        try:
            loop = asyncio.get_event_loop()
        except RuntimeError:
            pass

        if loop and not loop.is_closed():
            for task in asyncio.all_tasks(loop):
                task.cancel()

        event.accept()
