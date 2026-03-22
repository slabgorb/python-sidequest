"""QWebEngineView-based narrative panel for the game client."""

import html
import json

from PySide6.QtWebEngineCore import QWebEnginePage
from PySide6.QtWebEngineWidgets import QWebEngineView


_BASE_HTML = """\
<!DOCTYPE html>
<html>
<head>
<style id="base-styles">
  body { margin: 0; padding: 16px; font-family: sans-serif; }
  .narration-block { margin-bottom: 12px; }
  .image-block { margin-bottom: 12px; }
  .scene-image { max-width: 100%; }
</style>
<style id="genre-theme"></style>
</head>
<body>
<div id="narrative"></div>
</body>
</html>
"""


class _NarrativePage(QWebEnginePage):
    """Page subclass that fixes PySide6 array serialization in runJavaScript.

    PySide6 6.10.x returns empty string for JS arrays in runJavaScript callbacks.
    This wraps the script in JSON.stringify and deserializes in the callback.
    """

    def runJavaScript(self, script, *args):
        if args and callable(args[-1]):
            original_cb = args[-1]
            other_args = args[:-1]
            wrapped = (
                "JSON.stringify((function() { return ("
                + script
                + "); })())"
            )

            def _fixed_cb(val):
                try:
                    original_cb(json.loads(val))
                except (json.JSONDecodeError, TypeError, ValueError):
                    original_cb(val)

            super().runJavaScript(wrapped, *other_args, _fixed_cb)
        else:
            super().runJavaScript(script, *args)


class NarrativeView(QWebEngineView):
    """Scrollable narrative panel that renders narration and images."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setPage(_NarrativePage(self))
        self.setHtml(_BASE_HTML)

    def append_narration(self, text):
        """Append a narration block with HTML-escaped text."""
        safe = json.dumps(html.escape(text))
        js = (
            "var d = document.createElement('div');"
            "d.className = 'narration-block';"
            f"d.textContent = {safe};"
            "document.getElementById('narrative').appendChild(d);"
            "window.scrollTo(0, document.body.scrollHeight);"
        )
        self.page().runJavaScript(js)

    def append_image(self, src, alt):
        """Append an image block with src and alt attributes."""
        safe_src = html.escape(src, quote=True)
        safe_alt = html.escape(alt, quote=True)
        js = (
            "var wrapper = document.createElement('div');"
            "wrapper.className = 'image-block';"
            "var img = document.createElement('img');"
            "img.className = 'scene-image';"
            f"img.setAttribute('src', '{safe_src}');"
            f"img.setAttribute('alt', '{safe_alt}');"
            "wrapper.appendChild(img);"
            "document.getElementById('narrative').appendChild(wrapper);"
            "window.scrollTo(0, document.body.scrollHeight);"
        )
        self.page().runJavaScript(js)

    def set_genre_theme(self, css):
        """Replace the genre-theme style element content."""
        safe = json.dumps(css)
        js = f"document.getElementById('genre-theme').textContent = {safe};"
        self.page().runJavaScript(js)
