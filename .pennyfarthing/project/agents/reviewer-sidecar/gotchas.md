# Reviewer Gotchas

Common pitfalls and edge cases encountered during reviewer work.

---

### Bold Markdown Breaks Gate Validation Regex

**Situation:** When writing the Subagent Results table and summary lines in the session file.

**Problem:** The agent template shows `**All received:** Yes` with bold markdown, but the `complete-phase` gate validator uses regex `r"All received:\s*Yes"` which does NOT match `**All received:** Yes` because the `**` asterisks are literal characters in the file. The gate returns "Subagent Results table is incomplete" even though the content is correct.

**Prevention:** Write `All received: Yes` and `Total findings:` WITHOUT bold markdown formatting. No `**` wrappers on these summary lines.

**Fix:** If you hit this error, edit the session file to remove `**` from around `All received:` and `Total findings:`.

**Example:**
```markdown
# WRONG (gate rejects):
**All received:** Yes
**Total findings:** 1 confirmed, 39 dismissed

# CORRECT (gate accepts):
All received: Yes
Total findings: 1 confirmed, 39 dismissed
```

---

### All 7 Specialist Tags Required in Assessment

**Situation:** Writing the `## Reviewer Assessment` section.

**Problem:** The `complete-phase` gate checks for all 7 bracket tags (`[EDGE]`, `[SILENT]`, `[TEST]`, `[DOC]`, `[TYPE]`, `[SEC]`, `[SIMPLE]`) in the Reviewer Assessment section. If any tag is missing — even for clean/dismissed findings — the gate fails.

**Prevention:** Include all 7 tags in the observations table, even when the finding is "no issues found" or "dismissed." Every specialist category must appear.

**Fix:** Add rows for missing tags with `[VERIFIED]` or `dismissed` status.

**Example:**
```markdown
| [LOW] | [SEC] No security issues — genre packs are trusted local files | `file.py:N` | Clean |
```
