---
story_id: "42-6"
jira_key: null
epic: "42"
epic_title: "Custom Client: Client Shell & Narrative"
workflow: "tdd"
---

# Story 42-6: Genre pack CSS theme engine

## Reviewer Assessment

**Verdict:** APPROVED

| Severity | Issue | Location | Note |
|----------|-------|----------|------|
| [MEDIUM] | **Theme color values are interpolated into CSS without sanitization** — a crafted color like `red; } body { ... }` injects arbitrary CSS. Not exploitable: genre packs are trusted local YAML, and the same pack can already provide raw CSS via `client_theme.css`. | `theme.py:16-23` | Documented risk. Not a vulnerability given the trust model. |
| [LOW] | 3 unused imports in test file (`tempfile`, `Path`, `pytest`) | `tests/test_genre_css_theme.py:16-19` | Lint errors, trivially fixable. |

**Data flow traced:** Genre pack YAML → Pydantic `GenreTheme` model → `generate_web_theme_css(theme, pack_dir)` → f-string interpolation of 6 color fields into `:root` CSS custom properties → body rule uses `var()` references → font from `getattr(theme, "web_font_family")` with fallback → `client_theme.css` appended if present → CSS string returned for injection into QWebEngineView.

**Pattern observed:** Pure function, no state. GenreTheme field names map 1:1 to CSS custom properties. `client_theme.css` override provides escape hatch for genre-specific styling beyond colors. Clean and minimal.

**Error handling:** `override.exists()` guard before file read. `getattr` with `None` fallback for optional extra field. Pydantic string defaults prevent None colors.

**Security analysis:** CSS injection is theoretically possible via color values, but genre packs are trusted local content — the same pack provides `client_theme.css` which is raw CSS. Trust boundary is at the genre pack level, not individual fields. `pack_dir` is application-controlled, no path traversal risk.

**AC Verification:**
- AC1 (generate_web_theme_css exists): PASS
- AC2 (CSS contains correct color custom properties): PASS — all 6 properties verified
- AC3 (generate_theme_css TUI unaffected): PASS — new function, doesn't touch existing TUI theme
- AC4 (CSS applied matches genre colors): PASS — body uses var() references to :root properties
- AC5 (client_theme.css appended): PASS — after generated CSS, only when present
- AC6 (web_font_family in CSS): PASS — with fallback stack

**Test results:** 23 passed, 0 failed (0.17s)

**Handoff:** To SM for finish-story. Last story of epic 42.
