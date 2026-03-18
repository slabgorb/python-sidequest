# Demo Script — 8-26

**Total runtime: ~4 minutes**

---

**Slide 1 — Title (0:00–0:20)**
Introduce the story: "This is a one-point cleanup story, but it's a good example of how CSS specificity bugs can be invisible until they're not."

---

**Slide 2 — Problem (0:20–1:15)**
Walk through the conflict: "The Party Status and Quest Log panels each had a built-in style rule saying 'fill 100% of my container's height.' The master stylesheet said 'no — be compact, cap at 10 and 8 lines respectively.' The master stylesheet won — but only by luck, and only as long as developers kept using the right IDs."

Point out the specific rule that was removed: `height: 100%` at `party_status.py:29` (before the fix).

Fallback: If live code isn't available, show Slide 2 with the before/after code snippet.

---

**Slide 3 — What We Built (1:15–2:00)**
Show the diff — two lines of code removed, one from each file:

```
- height: 100%;
```

"That's it. One line removed from `party_status.py`, one line removed from `quest_log.py`. The master stylesheet already had correct responsive rules. We just stopped contradicting them."

Run the test suite to show nothing broke:
```bash
python -m pytest --tb=short -q
```
Expected output: `3080 passed` — show the green result.

Fallback: Show Slide 3 with a screenshot of the passing test count.

---

**Slide 4 — Why This Approach (2:00–2:45)**
"We could have left the conflicting rule and accepted that the master stylesheet always wins. We didn't, because that's fragile. Code that says one thing but does another is a future bug waiting to happen. Removing the line makes the widget's intent match its behavior."

Reference the reviewer's data flow trace: `styles.css #party-status { height: auto; max-height: 10 }` → Textual CSS cascade → widget renders at content height, capped at 10 lines.

---

**Before/After slide (2:45–3:15)**
Walk through the comparison (see ## Before/After section below). "Before: two sources of truth for height, one invisible winner. After: one source of truth, the master stylesheet."

---

**Roadmap slide (3:15–3:45)**
Mention the deferred follow-up: "The reviewer flagged that `width: 100%` is also redundant in both widgets — Textual defaults to full width. That's a follow-up chore. The reviewer also found the same pattern in four other widget files. A future cleanup story will sweep the whole UI directory."

---

**Questions (3:45–4:00)**

---
