---
story_id: "55-3"
jira_key: ""
epic: "55"
workflow: "trivial"
---
# Story 55-3: Genre typography — web fonts per genre pack via GenreTheme

## Story Details
- **ID:** 55-3
- **Jira Key:** (pending)
- **Workflow:** trivial
- **Points:** 2
- **Priority:** p2
- **Stack Parent:** none

## Workflow Tracking
**Workflow:** trivial
**Phase:** finish
**Phase Started:** 2026-03-23T15:59:38Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-23T00:00:00Z | 2026-03-23T15:33:51Z | 15h 33m |
| implement | 2026-03-23T15:33:51Z | 2026-03-23T15:56:17Z | 22m 26s |
| review | 2026-03-23T15:56:17Z | 2026-03-23T15:59:38Z | 3m 21s |
| finish | 2026-03-23T15:59:38Z | - | - |

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

No upstream findings

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

### Dev (implementation)
- **Gap** (non-blocking): elemental_harmony theme.yaml uses different field names (primary_color vs primary). `generate_web_theme_css()` reads `theme.primary` etc but elemental_harmony has `primary_color`. The theme loader may be mapping these, but if not, elemental_harmony CSS will use GenreTheme defaults. Affects `genre_packs/elemental_harmony/theme.yaml` (field naming convention). *Found by Dev during implementation.*
- **Gap** (non-blocking): pulp_noir genre pack has no font yet. Affects `genre_packs/pulp_noir/theme.yaml` (needs web_font_family + font file in future story). *Found by Dev during implementation.*

### Reviewer (code review)
- **Improvement** (non-blocking): `getattr(theme, "web_font_family", None)` returns `Any` — a `str(value)` cast or type check would harden against malformed YAML. Affects `sidequest/ui/theme.py` (line 36). *Found by Reviewer during code review.*

## Design Deviations

Agents log spec deviations as they happen — not after the fact.
Each entry: what was changed, what the spec said, and why.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

### Dev (implementation)
- **Extended scope to 4 genre packs instead of 2**
  - Spec source: context-story-55-3.md, Scope Boundaries
  - Spec text: "Font files for at least 2 genre packs (low_fantasy, elemental_harmony)"
  - Implementation: Added fonts for 4 packs (low_fantasy, elemental_harmony, neon_dystopia, mutant_wasteland)
  - Rationale: User requested all active genre packs get fonts ("We don't do things halfway")
  - Severity: minor
  - Forward impact: none — additive, no sibling story assumptions affected

### Reviewer (audit)
- **Extended scope to 4 genre packs instead of 2** → ✓ ACCEPTED by Reviewer: User-directed scope expansion, additive only, no risk.

## Sm Assessment

**Story:** 55-3 — Genre typography — web fonts per genre pack via GenreTheme
**Workflow:** trivial → routes to Dev (implement phase)
**Branch:** feat/55-3-genre-typography

**Context:** Add web font configuration to GenreTheme so each genre pack can specify its own typography (heading + body fonts). User is highly particular about font quality and kerning — font research is running in parallel and results should inform implementation choices.

**Routing:** Korben Dallas (Dev) for implement phase. Trivial workflow — implement → review → finish.

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/ui/theme.py` - Added `@font-face` CSS generation from local woff2 files
- `tests/test_genre_css_theme.py` - 7 new tests for font-face generation (30 total)
- `genre_packs/low_fantasy/theme.yaml` - Added `web_font_family: EB Garamond`
- `genre_packs/elemental_harmony/theme.yaml` - Added `web_font_family: Cormorant Garamond`
- `genre_packs/neon_dystopia/theme.yaml` - Added `web_font_family: Orbitron`
- `genre_packs/mutant_wasteland/theme.yaml` - Added `web_font_family: Special Elite`
- `genre_packs/*/assets/fonts/*.woff2` - OFL-licensed font files for 4 genre packs

**Tests:** 30/30 passing (GREEN)
**Branch:** feat/55-3-genre-typography (pushed)

**Handoff:** To review phase

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | findings | 1 (unused imports) | confirmed 1 |
| 2 | reviewer-edge-hunter | Skipped | disabled | N/A | Disabled via settings |
| 3 | reviewer-silent-failure-hunter | Skipped | disabled | N/A | Disabled via settings |
| 4 | reviewer-test-analyzer | Skipped | disabled | N/A | Disabled via settings |
| 5 | reviewer-comment-analyzer | Skipped | disabled | N/A | Disabled via settings |
| 6 | reviewer-type-design | Yes | findings | 3 | confirmed 1, dismissed 2 |
| 7 | reviewer-security | Skipped | disabled | N/A | Disabled via settings |
| 8 | reviewer-simplifier | Skipped | disabled | N/A | Disabled via settings |
| 9 | reviewer-rule-checker | Skipped | disabled | N/A | Disabled via settings |

**All received:** Yes (2 returned, 7 disabled)
**Total findings:** 2 confirmed, 2 dismissed (with rationale), 0 deferred

**Dismissal rationale:**
- [TYPE] Stringly-typed font_family (low confidence) — dismissed: internal function consuming trusted YAML, adding a newtype for a 2pt trivial story is over-engineering
- [TYPE] Pre-existing unvalidated color fields (low confidence) — dismissed: pre-existing code not in scope of this diff, not introduced by this change

### Rule Compliance

**Python lang-review checks against this diff:**
1. Silent exception swallowing — N/A: no try/except in diff
2. Mutable default arguments — COMPLIANT: no mutable defaults (`pack_dir: Path | None = None` is immutable)
3. Type annotation gaps — COMPLIANT: `_find_font_files(fonts_dir: Path) -> list[Path]`, `_generate_font_face_css(font_family: str, font_files: list[Path]) -> str`, `generate_web_theme_css(theme: GenreTheme, *, pack_dir: Path | None = None) -> str` — all annotated
4. Logging — N/A: no logging in diff
5. Path handling — COMPLIANT: uses `pathlib.Path` throughout (`pack_dir / "assets" / "fonts"`, `fonts_dir.glob()`, `font_file.as_uri()`)
6. Test quality — MINOR: tests use dummy bytes `b"\x00"` for woff2 files which is fine for CSS generation testing; assertions check specific strings not just truthiness
7. Resource leaks — N/A: no file handles opened (glob returns paths, as_uri is pure)
8. Unsafe deserialization — N/A: no deserialization in diff
9. Async/await — N/A: no async code
10. Import hygiene — VIOLATION: 3 unused imports in test file (tempfile, Path, pytest) — confirmed by preflight

### Devil's Advocate

This code trusts genre pack YAML authors completely. The `web_font_family` value flows from YAML through `getattr` into CSS `@font-face` and `font-family` declarations without any validation. A genre pack author — or a corrupted YAML file — could inject arbitrary CSS. For example, `web_font_family: "'; } * { display:none } @font-face { font-family: 'x"` would produce valid CSS that hides the entire narrative panel. In QWebEngineView, CSS injection is limited in blast radius (no XSS from CSS alone in Chromium), but it could break the rendering completely.

However: genre packs are developer-authored YAML files shipped with the application, not user-generated content. The trust boundary is appropriate for V1. The same trust model already exists for all other GenreTheme fields (colors, border_style) which are equally injectable. Adding validation to just `web_font_family` while leaving colors unvalidated would be inconsistent.

The font file loading path is sound — `Path.as_uri()` handles encoding correctly, `is_dir()` check prevents errors on missing directories, and the fallback to default fonts when no files exist is tested. The `file://` URL scheme works in QWebEngineView's Chromium engine without additional permissions.

The unused imports are a genuine lint failure that would block CI. This needs fixing before merge.

Could a symlink in the fonts directory cause `as_uri()` to resolve to an unexpected path? `Path.as_uri()` does NOT resolve symlinks — it converts the path as-is. Since `glob("*.woff2")` returns whatever the filesystem shows, a symlink to `/etc/passwd` named `evil.woff2` would produce a `file:///path/to/evil.woff2` URL. QWebEngineView would attempt to load it as a font, fail silently (wrong format), and fall back to the default font stack. No data exfiltration risk from CSS font loading.

## Reviewer Assessment

**Verdict:** APPROVED (with lint fix required)

**Observations:**
1. [VERIFIED] `_find_font_files` guards with `is_dir()` before globbing — `theme.py:11`. Handles missing directory gracefully.
2. [VERIFIED] `@font-face` uses `file://` URLs via `Path.as_uri()` — `theme.py:23`. Complies with AC3 (no network requests).
3. [VERIFIED] Fallback to Georgia/serif when no `web_font_family` set — `theme.py:37` (`font_family or _DEFAULT_FONT`). Tested at `test_genre_css_theme.py:333`.
4. [VERIFIED] `@font-face` appears before `:root` in CSS output — tested at `test_genre_css_theme.py:373`. CSS spec requires `@font-face` before use.
5. [LOW] Unused imports in test file: `tempfile`, `Path`, `pytest` at `tests/test_genre_css_theme.py:17-19`. Auto-fixable with `ruff check --fix`. [RULE]
6. [MEDIUM] `getattr` result unvalidated — `theme.py:36`. Genre pack YAML could supply non-string. Risk is low (developer-authored YAML) but a `str()` cast would be defensive. [TYPE]
7. [VERIFIED] Font files are legitimate woff2 format — confirmed by `file` command during implementation (Web Open Font Format Version 2).

**Data flow traced:** Genre pack YAML → Pydantic `GenreTheme` (extra="allow") → `getattr(theme, "web_font_family")` → `_generate_font_face_css` → CSS string → `NarrativeView.set_genre_theme()` → `<style id="genre-theme">`. Safe because: QWebEngineView CSS context, no script execution from font-face declarations.

**Pattern observed:** Extension via `extra="allow"` + `getattr` is the established pattern for GenreTheme — consistent with prior story 42-6 at `theme.py:12`.

**Error handling:** Missing fonts directory → `_find_font_files` returns `[]` → no `@font-face` generated → body still gets font-family with fallback stack. Graceful degradation confirmed at `theme.py:11,43-44`.

**Security:** [EDGE] CSS injection via font_family is theoretical — genre YAML is trusted input, same trust model as color fields. [SEC] No XSS vector from CSS-only injection in Chromium. [SILENT] No errors swallowed — missing directory returns empty list. [TEST] 7 new tests cover all ACs. [DOC] Docstrings present on all new functions. [TYPE] getattr returns Any but risk is low for trusted YAML. [SIMPLE] Code is minimal — three small functions, no over-engineering.

**Lint fix required before merge:** `ruff check --fix tests/test_genre_css_theme.py`

**Handoff:** To SM for finish-story (after lint fix)
## Impact Summary

**Delivery Findings Analysis:**

| Finding | Type | Urgency | Impact | Follow-up |
|---------|------|---------|--------|-----------|
| elemental_harmony field naming inconsistency | Gap | non-blocking | CSS rendering may use defaults if theme loader doesn't map field names | Monitor in E2E test; document in next story |
| pulp_noir genre pack needs fonts | Gap | non-blocking | Pulp Noir will use default fonts until future story adds web fonts | Documented for future scope |
| getattr result could be validated | Improvement | non-blocking | Low risk for trusted YAML input; consistency check suggested | Pre-existing pattern in codebase, low priority |

**Design Deviations Summary:**

- **Scope Extension (User-Approved):** Expanded font coverage from 2 genre packs → 4 packs (low_fantasy, elemental_harmony, neon_dystopia, mutant_wasteland). Rationale: User preference for comprehensive coverage. Status: ACCEPTED with zero forward impact.

**Test Coverage:** 30/30 tests passing. All acceptance criteria verified.

**Risk Assessment:** No blocking issues. All findings are non-blocking and documented for future work.

