# Playtest Bugs — 2026-03-24 (Pulp Noir / Annees Folles)

## Session: Joey Francis, smoky jazz bar, Paris

### 1. Greeting loses context on reconnect
- **Severity:** High
- **What:** After server restart, narrator replays introductions that already happened (Henri introduced himself, then acted surprised Joey knew his name)
- **Root cause:** `generate_scene_greeting()` only passes location, atmosphere, notes, and narrative_log. Doesn't include NPC registry, lore_established, or active_stakes
- **Fix:** Enrich greeting prompt with full state — NPCs, lore, stakes, relationships

### 2. Input locked on "Waiting..." after reconnect
- **Severity:** High (fixed mid-session)
- **What:** Input bar stays locked after reconnecting to running server
- **Root cause:** `SESSION_EVENT` with `event: "connected"` didn't call `on_narration_received()`
- **Fix:** Added "connected" to unlock events (committed)

### 3. Input unlocks before greeting arrives
- **Severity:** Low
- **What:** Input bar unlocks on "connected" event, but greeting takes ~22s to generate via claude -p. Player can type before seeing the scene
- **Fix:** Lock until "ready" event fires, or show a loading indicator during greeting generation

### 4. No music playing
- **Severity:** Medium (partially fixed)
- **What:** AudioInterpreter detects mood=tavern but track=None
- **Root cause:** audio.yaml paths wrong (speakeasy.ogg vs speakeasy_full.ogg), keyword threshold too high (2→1), missing genre-specific keywords
- **Fix:** Fixed paths and keywords (committed). Still need to verify tracks actually play on client

### 5. Character lost on server restart
- **Severity:** Medium
- **What:** Restarting server requires re-doing character creation despite save existing
- **Root cause:** Server loads save but chargen state may not persist properly across restarts
- **Status:** Partially working — reconnecting with same player name finds the character

### 6. Default player name "Kael" on connect screen
- **Severity:** Low
- **What:** Client connect screen defaults to "Kael" (low_fantasy character) instead of remembering last player name
- **Fix:** Persist last player name to client prefs

### 7. Server-side TTS "voice adapter not connected" log spam
- **Severity:** Low (fixed)
- **What:** Every turn logs warning about voice adapter — irrelevant for single-player TUI
- **Fix:** Downgraded to debug (committed)

### 8. sentence-transformers not installed
- **Severity:** Medium (fixed mid-session)
- **What:** RAG falls back to static lore because package wasn't installed
- **Fix:** `uv pip install sentence-transformers` — should add to pyproject.toml optional deps

### 9. MoodCategory enum too restrictive
- **Severity:** Medium (workaround in place)
- **What:** Genre-specific moods (speakeasy, intrigue, chase) not in MoodCategory enum — interpreter skips them
- **Workaround:** Added `tavern` alias in audio.yaml mapping to speakeasy tracks
- **Proper fix:** Make interpreter accept any string mood from audio config, let genres define their own keyword maps

### 10. Render placeholder appears then vanishes
- **Severity:** Low — needs investigation
- **What:** Placeholder shimmer appears but sometimes vanishes without showing the final image
- **Possible cause:** Render completes but swap fails, or render_id mismatch between placeholder and result

### 11. TTS reads slash command output including markdown
- **Severity:** Medium (fixed)
- **What:** `/inventory` output gets voice-read including "equals equals equals Inventory"
- **Root cause:** Voice dispatch doesn't distinguish slash command responses from narration
- **Fix:** Skip TTS for any action starting with `/` (committed)

### 12. Broken image renders as alt text inline
- **Severity:** Medium
- **What:** Image alt text "dimly lit staircase, dark doorway..." renders as visible text with `===` instead of showing the image
- **Root cause:** render_id mismatch between placeholder and result, or image swap failed, or image arrived after `/inventory` output pushed it into text flow
- **Fix:** Investigate placeholder swap timing and ensure images don't render as broken `<img>` tags

### 13. Slash command output not formatted properly
- **Severity:** Low
- **What:** `/inventory` output shows raw markdown (===) on a single line instead of formatted display
- **Root cause:** Slash command results sent as NARRATION_CHUNK which renders as markdown prose, not structured data
- **Fix:** Either render slash command output as HTML directly, or use a dedicated message type for structured command responses

### 14. Narrator confuses NPCs with same/similar names
- **Severity:** High — immersion breaking
- **What:** Henri Colbert (veteran in booth) got merged with the barman. Narrator has "Henri" catching coins like a barman when Henri is the war veteran across the table
- **Root cause:** NPC context doesn't clearly distinguish characters. World state has 4 NPCs but narrator context may not include role/disposition clearly enough
- **Fix:** Ensure NPC names + roles are unambiguous in narrator context. Consider adding "Henri Colbert (veteran, booth)" vs "barman (unnamed)" markers

---

## What's working well
- Kokoro TTS — perfect voice for the genre, sounds like a young narrator from the era
- Flux renders — gorgeous 1920s Paris bar scene, cinematic composition
- Narrative quality — French dialogue mixed in naturally, NPC personalities distinct
- Session persistence — NPCs, lore, stakes all surviving across turns
- World state agent — 4 NPCs, 8 lore entries, active stakes tracked after a few turns
- Character creation — smooth flow, good genre-specific scenes
