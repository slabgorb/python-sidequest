"""QWebEngineView-based narrative panel for the game client."""

import json

from PySide6.QtWebEngineCore import QWebEnginePage
from PySide6.QtWebEngineWidgets import QWebEngineView


_BASE_HTML = """\
<!DOCTYPE html>
<html>
<head>
<style id="base-styles">
  body { margin: 0; padding: 16px; font-family: Georgia, 'Times New Roman', serif;
         color: #e0d8c8; background: #1a1a2e; line-height: 1.6; }
  .narration-block { margin-bottom: 16px; }
  .narration-block p { margin: 0 0 8px 0; }
  .image-block { margin-bottom: 12px; }
  .scene-image { max-width: 45%; border-radius: 4px; }
  .scene-image.float-left { float: left; margin: 0 16px 12px 0; }
  .scene-image.float-right { float: right; margin: 0 0 12px 16px; }
  .scene-image.float-center { display: block; margin: 12px auto; max-width: 80%; float: none; }
  .narration-block::after, .image-block::after { content: ''; display: table; clear: both; }
  .illustration-placeholder { color: #888; font-style: italic; padding: 8px 0; }
  .illustration-error { color: #c44; font-style: italic; padding: 8px 0; }
</style>
<style id="genre-theme"></style>
</head>
<body>
<div id="narrative"></div>
<script>
function simpleMarkdown(md) {
  md = md.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  md = md.replace(/\\*\\*(.+?)\\*\\*/g, '<b>$1</b>');
  md = md.replace(/\\*(.+?)\\*/g, '<i>$1</i>');
  md = md.replace(/^### (.+)$/gm, '<h3>$1</h3>');
  md = md.replace(/^## (.+)$/gm, '<h2>$1</h2>');
  md = md.replace(/^# (.+)$/gm, '<h1>$1</h1>');
  var parts = md.split('\\n\\n');
  var html = '';
  for (var i = 0; i < parts.length; i++) {
    var p = parts[i].trim();
    if (p) {
      if (p.match(/^<h[1-3]/)) { html += p; }
      else { html += '<p>' + p.replace(/\\n/g, '<br>') + '</p>'; }
    }
  }
  return html;
}
function appendMarkdown(md) {
  var d = document.createElement('div');
  d.className = 'narration-block';
  d.innerHTML = simpleMarkdown(md);
  document.getElementById('narrative').appendChild(d);
  window.scrollTo(0, document.body.scrollHeight);
}
function appendHtml(html) {
  var d = document.createElement('div');
  d.className = 'narration-block';
  d.innerHTML = html;
  document.getElementById('narrative').appendChild(d);
  window.scrollTo(0, document.body.scrollHeight);
}
</script>
</body>
</html>
"""


class _NarrativePage(QWebEnginePage):
    """Page subclass that fixes PySide6 array serialization in runJavaScript.

    PySide6 6.10.x returns empty string for JS arrays in runJavaScript callbacks.
    This wraps the script in JSON.stringify and deserializes in the callback.
    """

    _IMG_ERROR_CHECK = (
        "(function(){"
        "var imgs=document.querySelectorAll('.inline-illustration');"
        "for(var i=imgs.length-1;i>=0;i--){"
        "var img=imgs[i];"
        "var age=Date.now()-parseInt(img.dataset.createdAt||'0');"
        "if(age>800&&(img.naturalWidth===0||!img.complete)){"
        "var err=document.createElement('div');"
        "err.className='illustration-error';"
        "err.textContent=img.getAttribute('alt');"
        "var b=img.closest('.narration-block');"
        "if(b){var p=b.querySelector('.illustration-placeholder');if(p)p.remove();}"
        "img.parentNode.replaceChild(err,img);"
        "}}})()"
    )

    def runJavaScript(self, script, *args):
        if args and callable(args[-1]):
            original_cb = args[-1]
            other_args = args[:-1]
            # Prefix every callback-bearing script with an error check for
            # broken inline illustrations so that DOM state is current
            wrapped = (
                self._IMG_ERROR_CHECK + ";"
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
        """Append a narration block with escaped text."""
        safe = json.dumps(text)
        js = (
            "var d = document.createElement('div');"
            "d.className = 'narration-block';"
            f"d.textContent = {safe};"
            "document.getElementById('narrative').appendChild(d);"
            "window.scrollTo(0, document.body.scrollHeight);"
        )
        self.page().runJavaScript(js)

    def append_html(self, html):
        """Append a narration block with pre-formatted HTML (trusted source only)."""
        safe = json.dumps(html)
        self.page().runJavaScript(f"appendHtml({safe})")

    def append_markdown(self, md):
        """Append a narration block, converting markdown to HTML via marked.js."""
        safe = json.dumps(md)
        self.page().runJavaScript(f"appendMarkdown({safe})")

    def _is_safe_url(self, url):
        """Check that a URL is safe for use as an image src (allowlist approach)."""
        if not url:
            return False
        stripped = url.strip().lower()
        return stripped.startswith("http://") or stripped.startswith("https://")

    def append_narration_with_image(self, text, image_url, alt):
        """Append a narration block with text and an optional inline illustration."""
        safe_text = json.dumps(text)

        if image_url and self._is_safe_url(image_url):
            safe_src = json.dumps(image_url)
            safe_alt = json.dumps(alt or "")
            js = (
                "var d = document.createElement('div');"
                "d.className = 'narration-block';"
                "var t = document.createElement('div');"
                "t.className = 'narration-text';"
                f"t.textContent = {safe_text};"
                "d.appendChild(t);"
                # Placeholder
                "var ph = document.createElement('div');"
                "ph.className = 'illustration-placeholder';"
                "ph.textContent = 'Loading illustration\u2026';"
                "d.appendChild(ph);"
                # Image
                "var img = document.createElement('img');"
                "img.className = 'inline-illustration';"
                "img.dataset.createdAt = String(Date.now());"
                f"img.setAttribute('alt', {safe_alt});"
                "img.addEventListener('load', function() {"
                "  var p = d.querySelector('.illustration-placeholder');"
                "  if (p) p.remove();"
                "});"
                "img.addEventListener('error', function() {"
                "  var p = d.querySelector('.illustration-placeholder');"
                "  if (p) p.remove();"
                "  var err = document.createElement('div');"
                "  err.className = 'illustration-error';"
                f"  err.textContent = {safe_alt};"
                "  if (img.parentNode) img.parentNode.replaceChild(err, img);"
                "});"
                "d.appendChild(img);"
                "document.getElementById('narrative').appendChild(d);"
                f"img.src = {safe_src};"
                "window.scrollTo(0, document.body.scrollHeight);"
            )
        else:
            js = (
                "var d = document.createElement('div');"
                "d.className = 'narration-block';"
                "var t = document.createElement('div');"
                "t.className = 'narration-text';"
                f"t.textContent = {safe_text};"
                "d.appendChild(t);"
                "document.getElementById('narrative').appendChild(d);"
                "window.scrollTo(0, document.body.scrollHeight);"
            )
        self.page().runJavaScript(js)

    def append_image(self, src, alt, css_class="float-left"):
        """Append an image into the last narration block so text wraps around it."""
        if not self._is_safe_url(src):
            return
        safe_src = json.dumps(src)
        safe_alt = json.dumps(alt)
        safe_cls = json.dumps(f"scene-image {css_class}")
        js = (
            "var img = document.createElement('img');"
            f"img.className = {safe_cls};"
            f"img.setAttribute('src', {safe_src});"
            f"img.setAttribute('alt', {safe_alt});"
            "var blocks = document.querySelectorAll('.narration-block');"
            "var target = blocks.length > 0 ? blocks[blocks.length - 1] : null;"
            "if (target) {"
            "  target.insertBefore(img, target.firstChild);"
            "} else {"
            "  var wrapper = document.createElement('div');"
            "  wrapper.className = 'image-block';"
            "  wrapper.appendChild(img);"
            "  document.getElementById('narrative').appendChild(wrapper);"
            "}"
            "window.scrollTo(0, document.body.scrollHeight);"
        )
        self.page().runJavaScript(js)

    def set_genre_theme(self, css):
        """Replace the genre-theme style element content."""
        safe = json.dumps(css)
        js = f"document.getElementById('genre-theme').textContent = {safe};"
        self.page().runJavaScript(js)
