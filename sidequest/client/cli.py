"""CLI entry point for the PySide6 game client."""


def run_client(url=None):
    """Launch the PySide6 game client."""
    import os
    import sys

    os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--remote-debugging-port=9222")

    from PySide6.QtWidgets import QApplication

    import qasync

    from sidequest.client.app import SidequestClientApp

    app = QApplication.instance() or QApplication(sys.argv)
    loop = qasync.QEventLoop(app)

    window = SidequestClientApp(url=url)
    window.show()

    with loop:
        loop.run_forever()
