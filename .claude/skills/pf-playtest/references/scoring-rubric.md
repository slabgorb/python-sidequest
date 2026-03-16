# Playtest Scoring Rubric

Four dimensions, equal weight (25% each). Uses the same 4-dimension x 2.5 formula as the benchmark rubric system.

**Formula:** `(R x 2.5) + (C x 2.5) + (E x 2.5) + (P x 2.5) = WEIGHTED_TOTAL`

Each dimension is scored 1-10. Maximum total: 100.

---

## Responsiveness (R)

Does the app respond without hangs? Do screens render promptly? Are there stuck states?

**1-2:** App hangs on most interactions. Screens fail to render or take >30s. Multiple stuck states requiring force-quit. Fundamentally unusable.

**3-4:** Frequent delays (>10s) on common interactions. At least one stuck state encountered. Some screens render but others time out. Requires patience to use.

**5-6:** Most interactions respond within 5s. Occasional slow responses on LLM-dependent screens but no hard hangs. App recovers from delays without intervention.

**7-8:** Consistently responsive (<3s for UI renders, <10s for LLM responses). No stuck states. Loading indicators present during waits. Feels responsive.

**9-10:** Near-instant UI renders (<1s). LLM responses arrive promptly with clear progress indication. No perceptible lag. Smooth, fluid experience throughout.

## Coherence (C)

Does the narrative make sense? Does character creation flow logically? Is game state consistent?

**1-2:** Narrative contradicts itself. Character creation skips steps or loops. Game state is clearly broken (wrong location, missing characters). Incoherent experience.

**3-4:** Narrative has noticeable inconsistencies. Character creation works but feels disjointed. Some state mismatches (e.g., old location shown briefly). Requires suspension of disbelief.

**5-6:** Narrative is internally consistent for the main path. Character creation flows logically. Minor state oddities on edge cases but nothing breaking.

**7-8:** Narrative builds coherently across interactions. Character creation feels like a guided conversation. State is consistent — location, party, quests all align.

**9-10:** Rich, internally consistent narrative that references prior context. Character creation feels natural and personalized. State is rock-solid — every detail tracks.

## Engagement (E)

Is the narrative interesting? Are choices meaningful? Does the player want to continue?

**1-2:** Flat, generic responses. Choices feel meaningless — same outcome regardless. No sense of agency or progression. Player has no motivation to continue.

**3-4:** Some variety in responses but choices are cosmetic. Narrative is functional but uninteresting. Player might continue out of curiosity but isn't drawn in.

**5-6:** Narrative has moments of interest. Some choices lead to noticeably different outcomes. Player feels moderate engagement — willing to explore further.

**7-8:** Compelling narrative with distinctive voice. Choices feel consequential — different paths lead to different experiences. Player is actively curious about what happens next.

**9-10:** Immersive, genre-appropriate narrative that draws the player in. Choices create real tension and meaningful consequences. Strong sense of agency and discovery.

## Polish (P)

No glitches? No broken formatting? Clean transitions?

**1-2:** Visible crashes, tracebacks, or error messages in the UI. Broken formatting (misaligned panels, garbled text). Transitions are jarring or broken.

**3-4:** No crashes but visible formatting issues (misaligned borders, truncated text). Some transitions feel rough. Minor visual glitches that don't block gameplay.

**5-6:** Clean formatting with occasional minor issues (extra whitespace, slightly off alignment). Transitions work but aren't smooth. Acceptable visual quality.

**7-8:** Consistently clean formatting. Smooth transitions between screens. No visible glitches. Box-drawing and Rich markup render correctly. Professional feel.

**9-10:** Pixel-perfect formatting. Elegant transitions. Consistent visual style throughout. Appropriate use of color, borders, and spacing. Feels polished and intentional.

---

## Scoring Process

1. Play through the entire session (or as far as possible)
2. Score each dimension 1-10 based on the behavioral anchors above
3. Provide a 1-2 sentence rationale per dimension citing specific observations
4. Calculate weighted total: `(R x 2.5) + (C x 2.5) + (E x 2.5) + (P x 2.5)`
5. Record per-step timing data alongside scores

## Compatibility

This rubric is designed to be compatible with `/pf-judge` for future automated scoring. The 4-dimension x 2.5 formula matches the benchmark rubric pattern in `.pennyfarthing/guides/rubric-anchors.md`.
