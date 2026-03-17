# 8-26

## Problem

**Problem:** Two UI panels in the game — the Party Status panel (which shows character health bars) and the Quest Log panel (which tracks active quests) — were fighting against the layout system over how tall they should be, causing them to ignore the height limits set by the app's master stylesheet.

**Why it matters:** When these panels overrode the intended height limits, they could crowd out other parts of the game interface. The game's carefully designed responsive layout — where panels stay compact and don't dominate the screen — was being silently undermined. This would become visually obvious as soon as a party had multiple members or a player accumulated several quests.

---

## What Changed

Every UI widget in this game has two places where it can declare its own style rules: a built-in "default" stylesheet baked into the widget itself, and the app's master stylesheet that controls the overall look of the game screen.

Both the Party Status and Quest Log widgets had a rule in their built-in defaults saying "I want to be 100% of the height of whatever space I'm placed in." The master stylesheet, however, said "no — these panels should only be as tall as their content needs, up to a small maximum."

The problem is that built-in defaults lose when they fight the master stylesheet — but only if the master stylesheet uses a specific enough selector (an ID like `#party-status`). In this case the master stylesheet won correctly, but having the conflicting rule at all was a ticking time bomb: mount either widget without its expected ID and it would silently claim all available vertical space.

The fix was one line removed from each file: delete the `height: 100%` declaration from each widget's built-in defaults, so they defer entirely to the master stylesheet.

---

## Why This Approach

CSS-like systems have a concept called "specificity" — more targeted rules win over more general ones. A rule that says "apply to any widget of this type" (DEFAULT_CSS) will always lose to a rule that says "apply to this one specific widget on screen" (an ID selector in styles.css). So the master stylesheet was technically winning already.

But having the conflicting rule around was still wrong for two reasons:

1. **Fragility:** If a developer ever instantiated either widget without the expected ID, the height override would silently take effect — no error, just broken layout.
2. **Clarity:** Code that says `height: 100%` while the actual effective height is `auto/max-height: 10` is misleading. The next developer to read it will be confused.

Removing the line rather than changing it is the right call — simpler, clearer, and removes the ambiguity entirely. The layout is now fully owned by the master stylesheet, which is where it belongs.

---
